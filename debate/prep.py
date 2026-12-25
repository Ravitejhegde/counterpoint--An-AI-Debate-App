"""Prepares a topic the way a news desk would: plan subtopics, search, pick sentences, sort them by side.

The AI plans search queries and labels sentences. Our code picks the sentences word for word from the sources and
rejects any rewording that does not match, so evidence can never be invented here.
"""
import concurrent.futures as cf
import datetime
import re
import time
import urllib.parse

from .docs import results_from
from .evidence import CITES, FOUND, LEAD, TECHNICAL, VERB, WE_FIND, WORTH, grade, halves, in_context, is_fragment, plain, said_of, same_finding, source_name, worth
from .limits import LimitReached
from .meaning import ACTORS, related
from .names import spelled_out
from .providers import ProviderError
from .research import papers
from .sides import BAN, MAIN, NOTHING, guess, helps, rivals, ruled, speaks_of_effect, subjects, vote
from .stance import HAPPENED, LAWMAKING, measure, no_change, read, speaks_of, undecided
from .text import ACTIONS, clean, DOING, has_figure, is_headline, numbers, passive, sentences, words
from .topics import BETTER
from .verify import check

MAX_EVIDENCE = 48  # small enough to sort in one AI request
VERSION = 9         # topics prepared by an older version are prepared again when asked for

PLAN = """You plan research for a live debate. Write exactly {lines} lines and nothing else: YES, NO, then {n} numbered lines, one for each issue people argue about, as
name | web search query that finds studies or official figures | 8 words an opponent might use
Lines 1 to {half} help YES, lines {next} to {n} help NO. Each name is different and says in 1 to 3 words what the issue is. Include nearby issues an opponent could jump to.
YES and NO only turn the topic into a statement. They give no reasons.

Example for another topic, "Should zoos be closed?":
YES: Zoos should be closed
NO: Zoos should not be closed
{example}"""
EXAMPLE = ("animal stress | zoo animals stress behaviour study | captivity, cage, pacing, suffering, bored, space, wild, cruel",
           "animal lifespan | elephants lifespan zoo versus wild study | die, age, years, health, disease, breeding, old, young",
           "animal escapes | zoo accidents attacks statistics | danger, injury, keeper, visitor, tiger, safety, fence, death",
           "visitor learning | do zoo visitors learn survey results | education, children, school, teach, fun, know, signs, trip",
           "endangered species | species saved by zoo breeding programmes number | extinct, conservation, rare, protect, release, panda, forest, poaching",
           "research funding | zoo spending on conservation research figures | money, science, donate, budget, ticket, fund, field, project",
           "local jobs | zoo economic impact jobs tourism report | work, income, city, tourists, business, tax, hotel, salary",
           "care standards | accredited zoo welfare standards inspection report | vet, food, rules, license, inspect, space, modern, law")


def plan_prompt(n):
    """The planning request for `n` issues, half of them for each side."""
    half = n // 2
    example = EXAMPLE[:half] + EXAMPLE[4:4 + half]
    return PLAN.format(lines=n + 2, n=n, half=half, next=half + 1, example="\n".join(f"{i}. {line}" for i, line in enumerate(example, 1)))


LABEL = """You sort evidence for a debate. For each numbered sentence write one line:
number|for|point   or   number|against|point   or   number|skip
"for" means it shows {yes}. "against" means it shows {no}. Use skip if it is off topic, vague, an advert, or only describes how a study was done.
"point" restates the sentence as one clear spoken sentence under 28 words, using only its own facts and numbers. Name who found it only if the sentence does. Keep limits such as "up to" and dates.
Write nothing else."""

ASK = """You sort facts for a debate on the question: {topic}
Speaker A says: {a}.
Speaker B says: {b}.
For each fact, say which speaker would use it as proof: A or B. Say N if it proves nothing for either, is off topic, or only tells how a study was done.
Answer with one letter: A, B or N."""
SORT_TIME = 180  # seconds a small AI may spend on sorting. The most relevant sentences come first.

STRONG = re.compile(r"(\.gov|\.gov\.\w+|\.nic\.in|\.edu|\.ac\.\w+|\.int|europa\.eu|oecd\.org|iea\.org|worldbank\.org|theicct\.org|ceew\.in|"
                    r"nature\.com|science\.org|sciencedirect\.com|springer\.com|thelancet\.com|bmj\.com|arxiv\.org|pewresearch\.org|"
                    r"reuters\.com|apnews\.com|bbc\.(com|co\.uk)|ourworldindata\.org)$")
# A sentence that leans on the one before it makes no sense when quoted alone.
DANGLING = re.compile(r"^(their|its|his|her|my|your)\b|^at (the|that) time\b|^in (this|that) case\b|\b(prior to|at|until|before|since|by) that (time|point|date)\b|^once so\b|\btoday (approved|voted|passed|signed|announced|rejected|ruled|launched|introduced)\b|\b(of|for|to|on|behind) this (impact|effect|increase|decline|difference|association|relationship|change|gap|variation|link|rise|fall)\b|^(the |these )?(gains?|effects?|improvements?|benefits?|increases?|declines?|reductions?|differences?|changes?|impacts?) (was|were|is|are|remained) |^(given|with|based on|despite|because of|due to|in light of|under|from|after|using) (this|these|those|that|such)\b|^((over |more than |about |around |nearly |almost |roughly |just |at least |fewer than |less than |the |a )*(half|most|many|some|all|both|one|two|few|quarter|third|majority|\d+ ?%?) )?of (those|these|them|which|whom)\b(?! (who|that|with|whose|in)\b)|^in (this|that) way\b|^(accepting|considering|following|unlike|assuming) (this|these|those|such)\b|^(while|although|though|if|when|because|since) [\w ,]{0,40}\b(these|those|such) (?!who\b|that\b)[a-z]+\b(?! as)|^(this|these|those|that|it|they|he|she|such|however|but|and|also|moreover|furthermore|therefore|thus|hence|"
                      r"meanwhile|similarly|additionally|the (study|report|survey|authors?|researchers|findings|paper|company|results))\b|"
                      r"^\w+ of (these|those|them)\b|^[^,.;]{3,30}, (this|these|those|such|it|they) |^.{0,80}\b(in|for|by|to|across) all other \w+\b|^.{0,60}\b(of|for|to|from|with) such [a-z]+\b(?! as)", re.I)
# Social posts and forums are not evidence.
BLOCKED = ["facebook.com", "instagram.com", "x.com", "twitter.com", "linkedin.com", "quora.com", "reddit.com", "youtube.com",
           "pinterest.com", "tiktok.com", "threads.net", "medium.com", "scribd.com",
           "slideshare.net", "issuu.com", "coursehero.com", "studocu.com", "prezi.com", "brainly.in", "brainly.com", "gradesfixer.com", "studymoose.com", "bartleby.com", "123helpme.com", "papersowl.com", "edubirdie.com", "ipl.org", "debate.org", "kialo.com"]  # uploads and essays that nobody checked
ESSAY = re.compile(r"essay|paragraph[-_]on|speech[-_](on|for|topic)|group[-_]discussion|gd[-_]topic", re.I)  # model answers for school, found by their address
JUNK = re.compile(r"(click here|subscribe|cookie|sign up|read more|our (app|calculator|website|blog|guide)|book a|contact us|"
                  r"learn more|download|key takeaway|©|https?://|\|)", re.I)




def page_title(result):
    """The title of a page, or something readable made from its address when it has none."""
    title = (result.get("title") or "").strip()
    if len(re.findall(r"\b(?:[A-Z]+\d+|\d{6,}|[A-Z]{3,})\b", title)) > 1 and not re.search(r"\b[a-z]{2,}\b", title):  # "HHRG 119 ED14 Wstate" is a file number
        name = source_name(title, domain(result["url"]))
        return name[:1].upper() + name[1:]
    if title and not re.match(r"(https?:|www\.)", title):
        return title
    name = re.sub(r"[-_+]+|%20", " ", re.sub(r"\.\w{2,5}$", "", result["url"].split("?")[0].rstrip("/").split("/")[-1])).strip()
    return name[:1].upper() + name[1:90] if len(name.split()) > 2 else domain(result["url"])


def domain(url):
    host = urllib.parse.urlsplit(url).hostname or ""
    return host[4:] if host.startswith("www.") else host


VERBS = ("help|reduce|cause|improve|increase|make|lead|harm|create|need|work|save|cost|damage|affect|protect|encourage|deserve|have|benefit|prevent|promote|support|hurt|kill|solve|bring|give|get|matter|pay|belong|"
         "outweigh|destroy|weaken|strengthen|teach|learn|beat|win|lose|exist|raise|lower|change|threaten|spread|slow|boost|ruin|divide|unite|do|earn|perform|influence|exploit|contribute|play|provide|limit|stop")


MORE_VERBS = ("build|open|close|leave|join|start|spend|hire|buy|sell|import|export|host|hold|lead|abolish|privatise|privatize|nationalise|nationalize|accept|reject|cut|legalise|legalize|require|recognise|switch|move|shift|send|focus|ensure|"
              "charge|fund|subsidise|subsidize|punish|test|wear|eat|drink|drive|travel|study|choose|elect|vote|speak|follow|apply|form|merge|split|withdraw|return|repeal|scrap|expand|develop|produce|launch|explore|go|live|marry|retire|sleep|"
              "watch|regulate|censor|monitor|track|share|rely|trust|treat|become|remain|stay|keep|put|set|run|try|reserve|rewrite|censure|prioritise|prioritize|depend|grow|win")


def positions(question):
    """Turn "Are EVs better than petrol cars" into its yes and no statements, without an AI."""
    m = re.match(rf"(is|are|was|were)\s+(.+)\s+((?:much |far |really )?(?!more (?:good|harm)\b){BETTER}\s+(?:\w+\s+)?than\s+.+)$", question, re.I)
    if m:
        who, helper = m[2][0].upper() + m[2][1:], m[1].lower()
        return f"{who} {helper} {m[3]}", f"{who} {helper} not {m[3]}"
    m = re.match(r"(is|are|was|were|should|can|could|will|would|must|has|have)\s+(.+)$", question, re.I)
    helper, rest = (m.group(1).lower(), m.group(2)) if m else ("", "")
    if m:
        # The helper goes before the first word that can start what is said about the subject.
        does = helper in ("should", "can", "could", "will", "would", "must")
        cut = does and re.search(r"(?<!\bto)\s(?=be\s)", rest, re.I) or re.search((rf"\s(?=({VERBS}|{MORE_VERBS}|" if does else r"\s(?=(") + r"better|worse|safer|cheaper|more|less|good|bad|be|ban|allow|encourage|make|have|a|an|the|safe|dangerous|harmful|necessary|worth|stop|legal\w*|replace|adopt|support|tax|pay|invest|continue|end|get|give|use|introduce|raise|as|take|made|become|led|created|increased|reduced|improved|harmed|failed|helped|ruined|changed|caused|too|still|mandatory|compulsory|necessary|effective|ready|possible|fair|unfair|justified|overrated|essential|needed|required|man[- ]made)\b)", rest, re.I)
        if not does and re.match(r"(it|there|this|that)\s", rest, re.I):  # "Is it right to eat meat"
            cut = re.search(r"\s", rest)
        elif not does and not cut and helper not in ("has", "have") and not re.search(rf"\s{DOING}\b", rest, re.I):  # "Is homework useless": what is said is the last word
            cut = re.search(r"\s(?=\S+$)", rest)
        if cut:
            a, b = rest[:cut.start()], rest[cut.end():]
            return f"{a[0].upper()}{a[1:]} {helper} {b}", f"{a[0].upper()}{a[1:]} {helper}{'' if helper == 'can' else ' '}not {b}"
    m = re.match(r"(do|does)\s+(.+?)\s+(?:do|cause|bring) more (good|harm) than (?:good|harm)(.*)$", question, re.I)
    if m:
        who, one, other = m.group(2)[0].upper() + m.group(2)[1:], m.group(3).lower(), "harm" if m.group(3).lower() == "good" else "good"
        return f"{who} {m.group(1).lower()} more {one} than {other}{m.group(4)}", f"{who} {m.group(1).lower()} more {other} than {one}{m.group(4)}"
    m = re.match(rf"(do|does|did)\s+(.+?)\s+(?=({VERBS}|{MORE_VERBS}|measure|predict|reflect|show|prove|deter|respect|represent|discourage|undermine)\b)(.+)$", question, re.I)
    if m:
        who, helper, rest = m.group(2)[0].upper() + m.group(2)[1:], m.group(1).lower(), m.group(4)
        verb, _, after = rest.partition(" ")
        verb = verb if helper == "do" else "has" if verb == "have" else verb[:-1] + "ies" if re.search(r"[^aeiou]y$", verb) else verb + ("es" if re.search(r"(s|sh|ch|x|z|o)$", verb) else "s")
        return f"{who} {helper} {rest}" if helper == "did" else f"{who} {verb} {after}".strip(), f"{who} {helper} not {rest}"
    m = re.match(rf"(is|are|was|were|has|have)\s+(.+?)\s+(?={DOING}\b)(.+)$", question, re.I)  # "Is cricket ruining other sports"
    if m:
        who, helper, rest = m.group(2)[0].upper() + m.group(2)[1:], m.group(1).lower(), m.group(3)
        return f"{who} {helper} {rest}", f"{who} {helper} not {rest}"
    return None


def one_sentence(text):
    """A position as the AI wrote it, without a second sentence or a stray number at its end."""
    return re.sub(r"[\s\d.]+$", "", sentences(text)[0] if sentences(text) else text).strip(" \"*")


GENERIC = set(words("evidence study research statistics data figure official report support impact effect result yes no subtopic name point argument"))


def named(subtopics, topic):
    """Give each subtopic a name of its own that a listener would recognise. A small AI often calls all of them "Evidence"."""
    common, seen = set(words(topic)) | GENERIC, set()
    for s in subtopics:
        if set(words(s["name"])) <= common or s["name"].lower() in seen or len(s["name"].split()) > 4:
            for option in [k.strip() for k in re.split(r"[,;]", s["keywords"])] + [" ".join(w for w in s["query"].split() if not set(words(w)) & common)]:
                option = " ".join(option.split()[:2]).lower()
                if option and not set(words(option)) <= common and option not in seen:
                    s["name"] = option
                    break
        seen.add(s["name"].lower())
    return subtopics


def fallback_plan(topic):
    base = topic.rstrip("?. ")
    yes, no = positions(base) or (f"The answer to \"{base}\" is yes", f"The answer to \"{base}\" is no")
    ideas = [("benefits", "benefits study statistics"), ("drawbacks", "problems disadvantages statistics"),
             ("cost", "cost economic impact figures"), ("health and safety", "health safety research findings"),
             ("environment", "environmental impact study"), ("public opinion", "survey percent of people"),
             ("official data", "government report data"), ("experts", "experts criticism evidence")]
    return {"for": yes, "against": no,
            "subtopics": [{"name": n, "query": f"{base} {q}", "keywords": n} for n, q in ideas]}


def own_queries(topic, plan):
    """Web searches in our own words, for each side in turn, because an AI's plan sometimes serves only one of them. The first two matter most."""
    base = passive(topic).strip(" ?")
    tidy = lambda queries: [re.sub(r"\s+", " ", q) for q in queries]
    m = re.match(r"(?:should|must|can|could|would|will)\s+(.+?)\s+be\s+(?:completely |fully )?(banned|prohibited|abolished|outlawed|restricted|legalised|legalized|compulsory|mandatory|free|allowed)\b(.*)$", base, re.I)
    if m:
        thing, act, rest = m[1], m[2].lower(), m[3].strip()
        name = {"banned": f"{thing} ban", "prohibited": f"{thing} ban", "outlawed": f"{thing} ban", "restricted": f"{thing} restrictions", "abolished": f"abolishing {thing}", "legalised": f"legalising {thing}",
                "legalized": f"legalizing {thing}", "allowed": f"allowing {thing}"}.get(act, f"{act} {thing}")
        wide = re.sub(r"^in (?:the )?[A-Z].*", "", rest)  # what a law does has mostly been studied in other countries
        first = [f"{name} {wide} study found improved results", f"{name} {wide} study found no effect or problems"]
        if act in ("banned", "prohibited", "outlawed", "restricted", "abolished"):
            return tidy(first + [f"harms of {thing} {rest} study found", f"benefits of {thing} {rest} study found"])
        return tidy(first + [f"effects of {name} {rest} statistics", f"{name} {rest} criticism cost evidence"])
    m = re.match(r"\w+\s+(.+?)\s+(better|worse|safer|cheaper|cleaner|healthier|more \w+|less \w+)\s+(?:\w+\s+)?than\s+(.+?)((?: in| for) .+)?$", base, re.I)
    if m and not re.search(r"more (good|harm) than", base, re.I) and not re.search(rf"\s({ACTIONS})$", m[1], re.I):
        one, how, other, place = m[1], m[2], m[3], m[4] or ""
        return tidy([f"{one} {how} than {other} {place} study found", f"problems of {one} compared with {other} {place} study found", f"{one} versus {other} {place} statistics comparison", f"advantages of {other} over {one} {place} study"])
    m = re.match(r"(?:do|does|did)\s+(.+?)\s+(?:do|cause|bring) more (?:good|harm) than (?:good|harm)(.*)$", base, re.I)
    if m:
        both = [f"benefits of {m[1]} {m[2]} study found", f"harms of {m[1]} {m[2]} study found", f"{m[1]} {m[2]} positive effects statistics", f"{m[1]} {m[2]} negative effects statistics"]
        return tidy(both if re.search(r"more good", base, re.I) else [both[1], both[0], both[3], both[2]])
    return [f"{plan[side]} {ending}" for ending in ("evidence study results", "statistics report") for side in ("for", "against")]


def more_queries(topic, plan, side):
    """Two more web searches for a side that came off badly in the first round."""
    m = re.match(r"(?:should|must|can|could|would|will)\s+(?:the |an? |all )?(.+?)\s+be\s+(?:completely |fully )?(\w+)\b(.*)$", passive(topic).strip(" ?"), re.I)
    done = measure(topic)
    if m and done:
        thing, bad = m[1] + " " + re.sub(r"\bin (?:the )?[A-Z].*", "", m[3]).strip(), subjects(topic)[2] < 0
        about = thing.strip() if bad else done
        return [f"{about} {'risks harm' if bad else 'benefits'} percent study found", f"{done} worked results evidence"] if side == "for" else [f"{about} {'benefits' if bad else 'problems'} percent study found", f"{done} failed unintended consequences evidence"]
    pair = rivals(topic)
    if pair:
        one, other = pair if side == "for" else pair[::-1]
        place = re.search(r" in (?:the )?[A-Z]\w+(?: [A-Z]\w+)?$", topic.strip(" ?"))
        return [f"{other} problems disadvantages{place[0] if place else ''} percent statistics", f"{one} outperform {other} study percent"]
    if plan[side].startswith("The answer to"):  # a question we could not turn into a statement
        base = re.sub(r"^(is|are|do|does|did|can|could|should|will|would|has|have) (it (right|good|wrong|bad|better|okay|ethical|fair) to )?", "", topic.strip(" ?"), flags=re.I)
        return [f"{base} {'benefits' if side == 'for' else 'problems'} study found percent", f"{base} {'support' if side == 'for' else 'criticism'} evidence statistics"]
    return [f"{plan[side]} study found percent", f"{plan[side]} research evidence statistics"]


def read_plan(reply):
    """Parse the plan lines. Returns None if too few issues are there."""
    yes, no = (re.search(rf"^\W*{side}\W*:\W*(.+)$", reply, re.M | re.I) for side in ("YES", "NO"))
    subtopics = []
    for line in reply.splitlines():
        parts = [re.sub(r"^[\d.)*\s-]+", "", p).strip(" *\"") for p in line.split("|")]
        if len(parts) == 3 and all(parts) and parts[0].lower() != "name":
            subtopics.append({"name": parts[0][:40], "query": parts[1][:200], "keywords": parts[2][:200]})
    if len(subtopics) < 4:
        return None
    return {**{side: one_sentence(m.group(1))[:200] if m else None for side, m in (("for", yes), ("against", no))}, "subtopics": subtopics[:8]}


def make_plan(providers, topic, issues=8):
    try:
        plan = read_plan(providers.ask_long(plan_prompt(issues), "Topic: " + topic, 900))
    except (ProviderError, LimitReached):
        plan = None
    if not plan:
        return fallback_plan(topic)
    clear = positions(topic.rstrip("?. "))  # our own wording never sneaks a reason into a position
    if clear or not plan["for"] or not plan["against"]:
        plan["for"], plan["against"] = clear or (fallback_plan(topic)["for"], fallback_plan(topic)["against"])
    plan["subtopics"] = named(plan["subtopics"], topic)
    return plan


# "Here are the top 12 benefits of office working" announces something and says nothing. "improved a Published by ..." is a sentence with the foot of a page in it.
HEADING = re.compile(r"^(here(['’]s| (are|is|we))|below (are|is)|the following|this (article|blog|post|page|guide|section|video) (will|aims|explains?|describes?|discuss(es)?|covers?|looks?|explores?|provides?|gives?|lists?|outlines?|presents?|compares?|is)|in this (article|post|blog|guide|video)|let['’]?s |read (on|more)|(the )?top \d+|\d+ (key |main |top |big )?(benefits|advantages|disadvantages|reasons|ways|tips|pros|cons|facts)\b(?! (were|was|are|is|have|has)))\b|\b(a|an|the|of|and|in|to|for|with|by|that) (published by|copyright|downloaded from|retrieved from|issn|volume \d)\b", re.I)


def stands_alone(sentence):
    """False if the sentence only makes sense after the one before it. "We find that these increases ..." does not.
    "The study found that ..." does, because the source is named when it is quoted."""
    sentence = re.sub(r"^(indeed|in fact|overall|in general|however|moreover|furthermore|additionally|alternatively|in addition), ", "", sentence, flags=re.I)
    if HEADING.search(sentence) or is_headline(sentence) or re.match(r"(County|State|District|City|Local|School|Government) (office|department|board|council|government|district|ministry) ", sentence):
        return False  # the last: "County office of education was required to ...", the end of a list
    return (not DANGLING.match(sentence) or bool(WE_FIND.match(sentence))) and not DANGLING.match(WE_FIND.sub("", LEAD.sub("", sentence)))


def names_subject(topic, sentence):
    """True if the sentence speaks of what the debate is about, and not only of something near it."""
    return speaks_of(topic, re.sub(r"\bvot(e|es|ing|er)[- ]by[- ](mail|post|phone|proxy)\b", " ", sentence, flags=re.I))  # a way to vote, not a duty to


SETTINGS = [(set(words(place)), set(words(kin))) for place, kin in (
    ("school schools class classroom college university", "student pupil teacher education academic exam test learning lesson grade score homework recess campus attainment achievement curriculum distraction children"),
    ("office workplace work job", "worker employee employer staff productivity company firm wage career"),
    ("hospital clinic", "patient doctor nurse health treatment care medical"),
    ("prison jail", "prisoner inmate crime offender sentence"))]


def elsewhere(topic, sentence):
    """True if the question is about one setting, such as schools, and the sentence has nothing to do with it: "teens say their parents look at the phone too much"."""
    asked, have = set(words(topic)), set(words(sentence))
    return any(place & asked and not (place | kin) & have for place, kin in SETTINGS)


OUTCOME = re.compile(  # a sentence of a summary that reports what the measure in its title did, without naming it again
    r"^(however, |overall, |in addition, |moreover, |furthermore, |the |our |these |its |overall |main |key )*(results?|findings?|analys[ie]s|estimates|data|evidence|authors?|researchers|we|i)\b[^.;]{0,40}\b(show|find|found|indicat|suggest|reveal|demonstrat|conclud|point)|\breported\b|"
    r"\b(this|the|such an?|these) (polic(y|ies)|interventions?|reforms?|laws?|measures?|legislation|regulations?|programmes?|programs?)\b|\btreated\b|\bsignificant(ly)?\b|\bno (clear |measurable |detectable |average |overall )?(effects?|differences?|impacts?|changes?|evidence)\b", re.I)


def pick_sentences(results, about, per_source=4, topic=""):
    """Choose quotable sentences from search results, best first. `about` is the subtopic text. The user's own documents need no figure to count."""
    target, picked, seen = set(words(about)), [], set()
    for result in results:
        mine = []
        if not result.get("own") and ESSAY.search(result.get("url") or ""):
            continue
        for block in re.split(r"\[\.\.\.\]|\n+|\s?[•▪●◦►➢]\s", clean(result.get("content") or "")):
            if block.lstrip().startswith(("#", "|")):
                continue
            for s in sentences(re.sub(r"^(image|figure|fig\.|table|photo|chart)\s*\d+\s*[:.-]\s*", "", block.strip().lstrip("*-•▪●◦‣∙■□►➢✓ ").replace("**", ""), flags=re.I)):
                if not 45 <= len(s) <= 330 or JUNK.search(s) or not stands_alone(s) or s.endswith(("?", ":")) or not re.match(r"[\"“A-Z0-9₹$]", s):
                    continue
                if not result.get("own") and not re.search(r"[.!][\"”’')\]]*$", s):  # a menu, a heading or a line that was cut off
                    continue
                kind = grade(s)
                if not kind or kind == "background":  # says nothing that can prove a point
                    continue
                content = words(s)
                key = " ".join(content[:12] + content[-3:])  # points of one list begin alike and end differently
                if len(content) < 6 or key in seen or re.search(r"\brespectively\b", s, re.I):  # nobody can follow that by ear
                    continue
                if re.search(r"\b(rates?|share|proportion|turnout|percentage)\b", s, re.I) and any(kind == "%" and 100 < value and not re.search(r"\b(increas|rose|grew|more|higher|up)\w*\b", s, re.I) for kind, value in numbers(s)):
                    continue  # "turnout of 402%": a footnote number has stuck to the figure
                told = s  # with what the paper's title adds, when the sentence leaves it out
                if result.get("context") and not names_subject(topic, s) and OUTCOME.search(s) and result["content"].find(s[:40]) > 0.3 * len(result["content"]):
                    told = in_context(result["context"], s)
                overlap = len(target & set(words(told)))
                if not overlap:
                    continue
                if topic and not result.get("own") and elsewhere(topic, told):
                    continue
                years = [value for kind, value in numbers(s) if kind == "" and 1800 <= value <= 2100]
                if topic and years and max(years) < datetime.date.today().year - 25 and not speaks_of_effect(topic, told):  # how things were long ago, unless it shows what the measure did
                    continue
                on_topic = not topic or names_subject(topic, told)
                if not on_topic and not result.get("own"):  # "27% of students were bullied" says nothing about phones
                    continue
                strong = bool(result.get("paper") or STRONG.search(domain(result["url"])))
                sourced = has_figure(s) or result.get("own") or kind == "official" or NOTHING.search(s) or CITES.search(s) and re.search(FOUND, s, re.I) or strong and speaks_of_effect(topic, told)
                if not sourced:  # what a website merely claims is not evidence
                    continue
                score = 1.5 * WORTH[kind] + 0.5 * min(4, overlap) + (2 if has_figure(s) else 0) + 2 * float(result.get("score") or 0) - 0.08 * max(0, len(s.split()) - 30)
                score += (2 if strong else 0) + (3 if topic and speaks_of_effect(topic, told) else 0) + (1 if CITES.search(s) and re.search(FOUND, s, re.I) or NOTHING.search(s) else 0)
                if result.get("paper"):  # what came out of the study counts, and it stands near the end of a summary
                    score += (4 if read(topic, told) else 0) + 1.5 * (result["content"].find(s[:40]) / max(1, len(result["content"]))) + min(1.5, len(str(result.get("cited") or 0)) / 2 - 0.5)
                if result.get("own"):  # a long paper has many sentences with figures. Those on its method do not name the subject, and its summary matters most.
                    score += result.get("weight", 0) + (1.5 if NOTHING.search(s) or re.search(FOUND, s, re.I) else 0)
                score -= 0 if on_topic else 4
                seen.add(key)
                mine.append((score, s, result))
        picked += sorted(mine, key=lambda x: -x[0])[:per_source]
    return sorted(picked, key=lambda x: -x[0])


def repeats(quote, others):
    """True if another quote is nearly the same sentence. The same finding in other words is merged later, once its side is known."""
    def same(other):
        a, b = quote, other
        head, _, item = a.rpartition(": ")
        if head and b.startswith(head + ": "):  # two points of one list differ only in what follows the colon
            a, b = item, b[len(head) + 2:]
        a, b = set(words(a)), set(words(b))
        return len(a & b) / max(1, min(len(a), len(b))) > 0.8
    return any(same(other) for other in others)


def own_view(topic, sentence):
    """The side of a sentence by our own rules, or None if its wording leaves it open."""
    polled = vote(topic, sentence)
    if polled:
        return None if polled == "neutral" else polled
    return grade(sentence) == "official" and ruled(topic, sentence) or read(topic, sentence)


def label(providers, topic, plan, candidates, report, private=False):
    """Sort all sentences. An online AI does it in one request. A small AI on this computer mixes up the sides when it is given a list,
    so our own code sorts every sentence whose wording is clear, and the AI is asked about the rest one at a time."""
    if providers.ready("ai") and not private:
        out = label_group(providers, topic, plan, candidates)
        if out:
            for i, c in candidates:  # "a petrol car costs Rs 7 per km" alone helps nobody, and where the AI and our own rules disagree, neither is trusted
                ours = own_view(topic, c["judged"])
                if i in out and out[i][0] in ("for", "against") and (undecided(topic, c["judged"]) or ours and ours != out[i][0]):
                    out[i] = "neutral", out[i][1]
            return out
    ours = {i: own_view(topic, c["judged"]) or own_view(topic, plain(c["judged"], c.get("source"), True) or "") for i, c in candidates}
    if not providers.local.ready:  # with no AI at all, the unclear ones stay in view but take no side
        return {i: (ours[i] or "neutral", "") for i, _ in candidates}
    leans = ask_both_ways(providers, topic, plan, [x for x in candidates if not ours[x[0]] and not undecided(topic, x[1]["judged"])], [x for x in candidates if ours[x[0]]], report)
    return {i: (settle(ours[i], leans.get(i), guess(topic, c["judged"]), no_change(c["judged"])) or ("neutral" if c.get("own") or ours[i] or undecided(topic, c["judged"]) else "skip"), "") for i, c in candidates}


def settle(ours, lean, loose=None, null=False):
    """The side of a finding, from our own rules and from the small AI's answers: (how far it leans to YES, how sure it is that the finding proves nothing).
    On 72 findings that were not used to build the rules, 35 of the 40 that got a side were right. Our older, looser rules only support the AI, they decide nothing.
    `null`: the finding is that something changed nothing."""
    if lean is None:
        return ours
    leaning, idle = lean
    side = "for" if leaning > 0 else "against"
    if null and ours:
        return ours  # a small AI is misled by "no change": it hears what the measure was for
    if ours:  # a small AI that takes the other side has mostly missed a "not", an "abolished" or a "since"
        return None if idle > 0.85 else ours
    return side if idle <= 0.5 and abs(leaning) >= (0.3 if loose == side else 0.6) else None


def ask_both_ways(providers, topic, plan, unclear, clear, report):
    """Ask a small AI which speaker would use each fact, once with YES as speaker A and once with YES as speaker B, and note how sure it is.
    The facts that our rules leave open come first, then it checks the others while time lasts. Returns {index: (leaning to YES from -1 to 1, share of "proves nothing")}."""
    fits = {i: worth({**c, "point": c["judged"]}) / 10 for i, c in unclear + clear}
    meaning = getattr(providers, "meaning", None)
    texts = [c["judged"] for _, c in unclear]
    for side in ("for", "against"):
        close = meaning.likeness(plan[side], texts, 30) if meaning and texts else None
        for (i, c), near in zip(unclear, close or []):
            fits[i] = max(fits[i], near + (0.1 if c.get("own") else 0))
    everything = sorted(unclear, key=lambda x: -fits[x[0]]) + sorted(clear, key=lambda x: -fits[x[0]])
    out, began, size = {}, time.time(), 8
    for start in range(0, len(everything), size):
        if time.time() - began > SORT_TIME:
            break
        report(f"Sorting on this computer: {start} of {len(everything)} done")
        group, said = everything[start:start + size], {}
        for a, b in (("for", "against"), ("against", "for")):  # one order at a time, so that the AI has to read the question only once
            for i, c in group:
                try:
                    said.setdefault(i, []).append(providers.odds(ASK.format(topic=topic, a=plan[a].rstrip("."), b=plan[b].rstrip(".")), "Fact: " + c["judged"], ("A", "B", "N")))
                except (ProviderError, LimitReached):
                    return out
        for i, (one, two) in said.items():
            out[i] = ((one["A"] + two["B"] - one["B"] - two["A"]) / 2, (one["N"] + two["N"]) / 2)
    return out


def label_group(providers, topic, plan, batch):
    """Ask the online AI which side each sentence helps. Returns {index: (stance, point)}."""
    listing = "\n".join(f"{i}. {c['judged']}" for i, c in batch)
    yes, no = helps(topic, plan["for"], plan["against"])
    try:
        reply = providers.ask_long(LABEL.format(yes=yes, no=no), f"Topic: {topic}\nYES position: {plan['for']}\nNO position: {plan['against']}\n\nSentences:\n{listing}", 60 * len(batch) + 40)
    except (ProviderError, LimitReached):
        return {}
    out = {}
    for m in re.finditer(r"^[ \t]*(\d+)\.?[ \t]*\|[ \t]*(for|against|skip)\b[ \t]*\|?[ \t]*(.*)$", reply, re.M | re.I):
        out[int(m.group(1))] = (m.group(2).lower(), re.sub(r"^point\W+", "", m.group(3)).strip())
    return out


def safe_point(point, quote, name=None, own=False):
    """What to say aloud. The AI's shorter wording is used only if it says nothing the quote does not. None if the quote cannot be said by someone else."""
    card = {"quote": quote, "point": ""}
    if point and len(point) < 260 and not is_fragment(point) and check(point.rstrip(".") + ". [E0]", {"E0": card})[0]:
        lost = len(set(words(point)) - set(words(quote)))
        if lost <= 2 and len(set(words(quote)) - set(words(point))) < 0.6 * len(set(words(quote))):
            point = plain(point, name, own)
            if point:
                return point
    return plain(quote, name, own)


# What findings are about, whatever the topic: a name that can be said aloud, words to find it by, and how it is recognised.
ISSUES = [(name, keywords, re.compile(rf"\b(?:{pattern})\b", re.I)) for name, keywords, pattern in (
    ("turnout", "turnout, participation, election", r"turnouts?|electoral participation|voter participation|participation in (?:the )?elections?|abstention"),
    ("invalid votes", "invalid, spoilt, random, ballot", r"(?:invalid|spoil(?:t|ed)|blank|random|informal|null) (?:votes?|ballots?|voting)|donkey vot\w+"),
    ("corruption", "bribe, corruption, fraud, money", r"vote[-‐ ]buying|buy(?:ing)? votes|brib\w+|corrupt\w*|fraud\w*|rigg\w+"),
    ("wrongful convictions", "innocent, wrongful, error, mistake", r"innocen\w+|wrongful\w*|exonerat\w+|miscarriages?|serious errors?|reversals?|retrials?"),
    ("crime", "crime, murder, violence, deter", r"crimes?|criminal\w*|homicid\w+|murder\w*|violen\w+|deter(?:s|red|rence|rent)?|thefts?|robber\w+|reoffend\w*|recidivism"),
    ("mental health", "anxiety, depression, stress, wellbeing", r"mental|depress\w+|anxi\w+|stress\w*|well-?being|self-harm|suicid\w+|self-esteem|happi\w+|mood|burnout|emotional\w*|life satisfaction"),
    ("sleep", "sleep, rest, tired", r"sleep\w*|slept"),
    ("bullying", "bullying, harassment, abuse, threat", r"bull(?:y|ies|ied|ying)|cyberbull\w+|harass\w*|harmful messages|predators?|abus\w+|sexual messages|online harms?"),
    ("attention", "focus, concentration, distraction", r"attention|concentrat\w+|distract\w*|off-task|focus(?:ed|ing)? (?:on|in)"),
    ("results", "grades, scores, marks, exams", r"grades?|scores?|marks?|exams?|achievement|attainment|academic\w*|passing rates?|pass rates?|learning outcomes?|retention rates?|completion|drop(?:ped|ping)? ?outs?|dropouts?"),
    ("productivity", "productivity, output, performance", r"productiv\w+|output|job performance|calls per|efficien\w+"),
    ("work-life balance", "family, commute, time, flexible", r"work[-–‐ ]?(?:life|family|to-life|nonwork|non-work)|commut\w+|flexib\w+|childcare|family (?:time|conflicts?|life)"),
    ("teamwork", "team, colleague, collaboration", r"collaborat\w+|teams?|teamwork|cohesion|colleagues?|cross-group|mentor\w*|innovation"),
    ("social contact", "friends, peers, interaction, loneliness", r"interact\w+|friend\w*|peers?|social skills?|isolat\w+|lonel\w+|sense of community|belonging"),
    ("equality", "gap, poor, women, minorities", r"inequalit\w+|equality|equity|(?:gender|achievement|attainment|pay|learning|education(?:al)?|class|income|wealth|digital|turnout) (?:gaps?|divide)|gaps? between|disparit\w+|disadvantaged|(?:poor(?:er|est)?|rich(?:er|est)?) (?:and|students|pupils|families|people|children|voters|households|women|workers)|low[- ]income|minorit\w+|discriminat\w+|stratification|overrepresent\w+"),
    ("knowledge", "informed, knowledge, awareness", r"informed|knowledge|awareness|literacy|comprehension"),
    ("freedom", "freedom, liberty, rights, choice", r"freedoms?|libert(?:y|ies)|rights|autonomy|coerc\w+|constitution\w*"),
    ("enforcement", "enforce, police, fine, comply, loophole", r"enforc\w+|compl(?:y|ies|iance)|prosecut\w+|fines|logistic\w*|loopholes?|black market|bypass\w*|get(?:ting)? around|still (?:use|using|had|have|access)\w*"),
    ("health", "illness, disease, body, activity", r"health\w*|illness\w*|diseases?|obes\w+|injur\w+|accidents?|deaths?|mortality|cancer|pain|disorders?|ergonomic\w*|physical activity|sedentary|diabetes"),
    ("environment", "emissions, pollution, climate, waste", r"emissions?|pollut\w+|climate|carbon|greenhouse|litter\w*|landfills?"),
    ("jobs", "jobs, unemployment, staff leaving", r"jobs?|unemploy\w+|employment|layoffs?|attrition|quit\w*|resign\w*"),
    ("cost", "cost, price, money, savings", r"costs?|pric(?:e|es|ed|ing)|expens\w+|cheap\w*|sav(?:e|es|ed|ing|ings)|afford\w*|income|wages?|salar\w+|revenue|profits?"),
    ("privacy", "privacy, data, surveillance", r"privacy|data (?:protection|collection|breach\w*)|surveill\w+"),
    ("internet access", "internet, connection, device", r"internet (?:access|connection|connectivity)|connectivity|bandwidth|technical (?:problems?|issues?|difficult\w+)"))]


# A verb that says what it does to something: what follows is the outcome. "Turnout increased among women" is not such a use.
DOES = re.compile(r"\b(?:increas(?:e|es|ed|ing)|rais(?:e|es|ed|ing)|reduc(?:e|es|ed|ing)|lower(?:s|ed|ing)?|improv(?:e|es|ed|ing)|boost(?:s|ed|ing)?|cut(?:s|ting)?|prevent\w*|caus(?:e|es|ed|ing)|lead(?:s|ing)? to|led to|result(?:s|ed|ing)? in|"
                  r"widen\w*|narrow\w*|harm(?:s|ed|ing)?|hurts?|damag(?:e|es|ed|ing)|deter(?:s|red|ring)?|(?:linked|tied|related) to|associated with)\b(?! (?:in|among|by|from|after|to|for|since|when|over|during|and|,|\d))", re.I)


def issue(quote, topic):
    """What a finding is about: the first outcome after its verb. "Weakly enforced fines increase turnout" is about turnout, not about enforcement."""
    asked = set(words(topic))
    text = " ".join(w for w in spelled_out(quote).split() if not words(w) or not set(words(w)) <= asked)
    starts = [m.end() if m else 10 ** 6 for m in (DOES.search(text), VERB.search(text))] + [0]
    best = None
    for name, keywords, pattern in ISSUES:
        for m in pattern.finditer(text):
            key = next((rank, m.start()) for rank, start in enumerate(starts) if m.start() >= start)
            if not best or key < best[0]:
                best = key, name, keywords, pattern
    return best and best[1:]


def nearest(quote, subtopics, topic, other=None):
    """The subtopic a quote fits best. If the plan has none for it, one of our own. If that cannot be told either, the one whose search found it."""
    ours = issue(quote, topic)
    if ours:
        name, keywords, pattern = ours
        planned = next((s for s in subtopics if pattern.search(s["name"])), None) or next((s for s in subtopics if len(pattern.findall(s["keywords"])) > 1), None)
        return planned or {"name": name, "keywords": keywords, "query": ""}
    have = set(words(quote)) - set(words(topic)) - ACTORS
    fit = [2 * len(have & set(words(s["name"]))) + len(have & set(words(s["keywords"]))) + related(have, set(words(s["name"] + " " + s["keywords"]))) for s in subtopics]
    return subtopics[fit.index(max(fit))] if max(fit) else other or subtopics[0]


def from_documents(docs, plan, topic, limit=26):
    """The most useful sentences of the user's documents, each tied to the subtopic it fits best. The documents take turns, so a long one cannot crowd out a short one."""
    about = topic + " " + " ".join(s["name"] + " " + s["keywords"] for s in plan["subtopics"])
    lists = [pick_sentences(results_from([d]), about, per_source=6 if len(d["pages"]) > 6 else 24, topic=topic) for d in docs]
    out, quotes = [], []
    for rank in range(max(map(len, lists), default=0)):
        for picked in lists:
            if rank >= len(picked) or len(out) >= limit:
                continue
            _, quote, r = picked[rank]
            if repeats(quote, quotes):
                continue
            sub = nearest(quote, plan["subtopics"], topic)
            quotes.append(quote)
            out.append({"quote": quote, "subtopic": sub["name"], "keywords": sub["keywords"], "url": r["url"], "title": r["title"],
                        "domain": "your document", "source": r["source"], "strong": False, "own": True})
    return out


def findings(candidates, topic):
    """One entry for each finding. A sentence that reports two, one for each side, is split, but its full quote stays on record."""
    about, out = set(words(topic)), []
    for c in candidates:
        parts = halves(c["quote"])
        judged = None
        if len(parts) == 2:
            if not about & set(words(parts[1])):
                parts = [c["quote"]]
            elif not about & set(words(parts[0])):  # its first half says what happened, only the second says to what
                judged = parts[0].rstrip(".") + " with " + " ".join(w for w in re.findall(r"[A-Za-z]+", parts[1]) if set(words(w)) & about) + "."
                parts[0] = c["quote"]
        if c.get("context"):
            judged = in_context(c["context"], c["quote"])
        out += [{**c, "part": part, "judged": judged if judged and part == c["quote"] else part} for part in parts]
    return out


def ready_to_sort(candidates, meaning, reworded=False):
    """Only what can be said aloud, and each finding once, because a small AI needs seconds for each sentence.
    `reworded`: an online AI will word the points, so a quote that we cannot word ourselves may stay."""
    out = []
    for c in candidates:
        c["source"] = c.get("source") or source_name(c.get("title"), c["domain"])
        said = said_of(c, plain(c["part"], c["source"], bool(c.get("own"))))
        if said or reworded:
            out.append({**c, "point": said or c["part"], "stance": None})
    if meaning:
        meaning.learn([c["point"] for c in out])
    return [{**c, "point": ""} for c in merge(out, meaning)]


TALLY = re.compile(r"\b(\d{2,3}) (?:\w+ ){0,2}(countries|states|nations)\b[^.;]{0,60}?\b(?:have|had|has) (?:now |already |since |so far |completely |fully )*(\w{4,})", re.I)


def newest_tally(cards):
    """"44 countries have abolished it" and "140 countries have abolished it" are the same count at different times: only the highest is told."""
    best = {}
    for c in cards:
        m = TALLY.search(re.sub(r"\s*\([^()]*\)", "", c["quote"]))
        if m:
            key = c["stance"], m[3].lower()[:5]
            if key not in best or int(m[1]) > best[key][0]:
                best[key] = int(m[1]), id(c)
            c["tally"] = key
    kept = [c for c in cards if "tally" not in c or best[c["tally"]][1] == id(c)]
    for c in cards:
        c.pop("tally", None)
    return kept


def merge(cards, meaning=None):
    """Keep one card for each finding on each side. The same result is often quoted by several websites."""
    kept, cards = [], newest_tally(cards)
    for c in sorted(cards, key=lambda c: -worth(c)):
        close = meaning.likeness(c["point"], [k["point"] for k in kept], 5) if meaning and kept else None
        twin = next((k for i, k in enumerate(kept) if k["stance"] == c["stance"] and same_finding(k["point"], c["point"], close and close[i], k["url"].split("#")[0] == c["url"].split("#")[0])), None)
        if twin:
            if c["source"] not in [twin["source"], *twin.get("also", [])]:
                twin.setdefault("also", []).append(c["source"])
        else:
            kept.append(c)
    order = {id(c): i for i, c in enumerate(cards)}
    return sorted(kept, key=lambda c: order[id(c)])


def telling(topic, point, quote, name=None, own=False):
    """A shortened wording must still prove what the quote proves. If the telling part was cut off, tell that part, or the whole quote. None if both are too long to follow by ear."""
    side = own_view(topic, quote)
    if not side or not point or own_view(topic, point) == side:
        return point
    whole = plain(quote, name, own, 99)
    if not whole or whole == point or own_view(topic, whole) != side:
        return point  # another wording does not help our reader
    if len(whole.split()) <= 32:
        return whole
    lead = re.match(r"(.{4,70}? (?:found|showed|shows|suggests|saw|reports|concluded|revealed)(?: that)?) (?=.{40})", whole)
    rest = whole[lead.end():] if lead else whole
    for part in sorted((p.strip(" ,;.") for p in re.split(r";\s+|,\s+and\s+|,\s+(?=\d)", rest)), key=len):
        if 7 <= len(part.split()) <= 26 and not is_fragment(part) and own_view(topic, part) == side and names_subject(topic, part):
            return f"{lead[1]} {part}." if lead else part[0].upper() + part[1:] + "."
    return whole if len(whole.split()) <= 40 else None


def finish(cards, meaning=None, topic=""):
    """Grade, word and number the cards."""
    out = []
    for c in cards:
        c["source"] = c.get("source") or source_name(c.get("title"), c["domain"])
        c.pop("judged", None)
        c["kind"] = grade(c["part"] if "part" in c else c["quote"]) or grade(c["quote"])
        part = c.pop("part", c["quote"])
        c["point"] = said_of(c, telling(topic, safe_point(c.get("point"), part, c["source"], bool(c.get("own"))), part, c["source"], bool(c.get("own"))) if topic else safe_point(c.get("point"), part, c["source"], bool(c.get("own"))))
        if c["kind"] and c["point"]:
            out.append(c)
    return [{**c, "id": f"E{i}", **({"merit": round(merit(topic, c), 1)} if topic else {})} for i, c in enumerate(merge(out, meaning), 1)]


def upgrade(pack, meaning=None):
    """Bring a topic saved by an older version up to today's rules: no title pages, no broken sentences, no finding stored twice."""
    if pack.get("version", 0) >= VERSION:
        return pack
    cards = [{**c, "quote": next((s for s in sentences(clean(c["quote"])) if stands_alone(s) and grade(s)), None), "point": clean(c["point"])} for c in pack["cards"]]
    cards = findings([c for c in cards if c["quote"]], pack["topic"])
    for c in cards:
        whole = c["part"] == c["quote"]
        c["stance"] = own_view(pack["topic"], c["judged"]) or (c["stance"] if whole else "neutral")
        c["point"] = c["point"] if whole else ""
    cards = finish(cards, meaning, pack["topic"])
    if min(sum(c["stance"] == s for c in cards) for s in ("for", "against")) < 2:
        return pack
    return {**{k: v for k, v in pack.items() if k != "answers"}, "cards": cards}  # prepared answers name the old numbers


# Whom a finding is about. What holds for brands, for teachers or for the old says little about the children a question asks about.
CROWDS = {"young": re.compile(r"\b(child(ren|hood)?|kids?|teen\w*|adolescen\w*|pupils?|(?<!college )(?<!university )(?<!graduate )students?|minors?|under[- ]?1\d\w*|youths?|young(er|est)? (people|users?|persons?|ones|girls|boys)|girls|boys|schoolchildren|youngsters|1\d[- ](to 1\d[- ])?year[- ]olds?|schools?|classrooms?)\b", re.I),
          "workers": re.compile(r"\b(workers?|employees?|staff|teleworkers?|managers?|workforce|job seekers?|labou?rers?)\b", re.I),
          "voters": re.compile(r"\b(voters?|electorates?|citizens?|turnout)\b", re.I),
          "others": re.compile(r"\b(brands?|marketers?|advertis\w+|retailers?|caregivers?|older (adults?|people|users)|elderly|seniors|professionals|nurses|doctors|physicians|college students|university students|undergraduates|young adults|influencers|athletes|farmers|tourists)\b", re.I)}
LEAST = 5.5  # a finding with less merit than this only fills the screen
FEW = re.compile(r"\b(autis\w+|adhd|diabet\w+|refugees|veterans|pregnan\w+|transgender|lgbt\w*|schizophreni\w*|psychiatric|inpatients?|patients with|survivors|toddlers|infants|preschool\w*|pre-?school\w*|kindergart\w*|[2-5][- ]year[- ]olds?|dyslex\w*|disabled|disabilit\w+|special needs|asd)\b", re.I)
SPOKEN = re.compile(r"\b(minister|mp|senator|premier|spokes\w+|president|campaigners?|activists?|ceo|founder|lawyer|chairman|chairperson|secretary)\b[^.;]{0,80}\b(said|says|told|added|argued|claimed|warned|insisted)\b|[\"”],? (he|she|they|\w+ \w+) (said|says|told|added)\b", re.I)


def merit(topic, c):
    """How much a finding would do for a side in this debate. First what the measure itself did, then a clear result on what people argue about, from a study that can be named, on the people the question is about."""
    said = c.get("judged") or c["quote"]
    kind = grade(said) or c.get("kind") or grade(c["quote"]) or "background"
    outcome = next(found for about, found in MAIN if about.search(topic))
    score = WORTH[kind] + (2 if speaks_of_effect(topic, said) else 0) + (2 if own_view(topic, said) else 0)
    if subjects(topic)[2] < 0 and BAN.search(re.sub(r"\bwithout\b", "", said, flags=re.I)) and speaks_of_effect(topic, said):
        score += 2  # what the ban did, and not only what is wrong with the thing
    score += (1.2 if outcome.search(said) else 0) + (0.8 if has_figure(said) else 0) + (1 if CITES.search(said) and re.search(FOUND, said, re.I) or c.get("paper") or c.get("own") else 0) + (0.5 if c.get("strong") else 0)
    asked = {name for name, crowd in CROWDS.items() if crowd.search(topic)}
    speaks = {name for name, crowd in CROWDS.items() if crowd.search(said)}
    if asked:
        score += 1.2 if asked & speaks else -2 if speaks else -0.6
    if LAWMAKING.search(said) and not HAPPENED.search(said):
        score -= 3
    if TECHNICAL.search(said):
        score -= 1.5
    if undecided(topic, said):
        score -= 2.5  # how many were sold, or what one of the two costs
    shares = [value for sort, value in numbers(said) if sort == "%"]
    if kind == "survey" and shares and max(shares) < 50:
        score -= 1.5  # "34% found it more engaging" is what a minority thinks
    if FEW.search(said) and not FEW.search(topic):
        score -= 2.5
    return score - (1.5 if SPOKEN.search(said) else 0) - 0.1 * max(0, len((c.get("point") or said).split()) - 28)


def lined_up(lists, topic, plan, quotes, most=100):
    """The sentences to sort, the strongest first. Each side, as far as our own rules can tell, and those they leave open take turns,
    so what speaks for the weaker side is not lost among the rest, and no single website runs the debate."""
    queues = {"for": [], "against": [], None: []}
    for sub, picked in lists:
        place = {side: 0 for side in queues}
        for score, quote, r in picked:
            unnamed = r.get("context") and not names_subject(topic, quote)
            told = in_context(r["context"], quote) if unnamed else quote
            side = own_view(topic, told)
            rank = merit(topic, {"quote": quote, "judged": told, "paper": r.get("paper"), "strong": STRONG.search(domain(r["url"]))}) - 0.3 * place[side]
            queues[side].append((-rank, -score, len(queues[side]), sub, quote, r, unnamed))
            place[side] += 1
    for queue in queues.values():
        queue.sort(key=lambda x: x[:3])
    out, per_site = [], {}
    while any(queues.values()) and len(out) < most:
        for queue in queues.values():
            while queue:
                *_, sub, quote, r, unnamed = queue.pop(0)
                site = r["url"] if r.get("paper") else domain(r["url"])
                if repeats(quote, quotes) or per_site.get(site, 0) >= (2 if r.get("paper") else 6 if STRONG.search(site) else 3):
                    continue
                per_site[site] = per_site.get(site, 0) + 1
                quotes.append(quote)
                sub = nearest(quote, plan["subtopics"], topic, sub if sub["name"] else None)
                card = {"quote": quote, "subtopic": sub["name"], "keywords": sub["keywords"], "url": r["url"]}
                if r.get("paper"):
                    card.update(title=r["title"], domain=(r.get("journal") or "research paper")[:60], source=r["source"], strong=True, paper=True)
                    if r.get("context"):
                        card["measure"] = r["context"]
                        if unnamed:
                            card.update(context=r["context"], source=f"{r['source']} on {r['context']}")
                else:
                    card.update(title=page_title(r), domain=site, strong=bool(STRONG.search(site)))
                out.append(card)
                break
    return out


def balanced(candidates, topic, limit):
    """At most `limit` findings to sort: up to three eighths for each side as our own rules see it, and the best of those that they leave open. The strongest come first, but no issue and no website may fill a side."""
    sides = {"for": [], "against": [], None: []}
    for c in candidates:
        sides[own_view(topic, c["judged"])].append(c)
    kept = [c for c in candidates if c.get("own")]
    for side, share in (("for", limit * 3 // 8), ("against", limit * 3 // 8), (None, limit)):
        left, issues, sites = [(merit(topic, c), -i, c) for i, c in enumerate(sides[side]) if not c.get("own")], {}, {}
        left = [x for x in left if x[0] >= LEAST]
        for _ in range(min(share, len(left))):
            best = max(left, key=lambda x: (x[0] - 0.5 * issues.get(x[2]["subtopic"], 0) - 0.7 * sites.get(x[2]["url"], 0), x[1]))
            left.remove(best)
            kept.append(best[2])
            issues[best[2]["subtopic"]] = issues.get(best[2]["subtopic"], 0) + 1
            sites[best[2]["url"]] = sites.get(best[2]["url"], 0) + 1
    chosen = {id(c) for c in kept[:limit]}
    spare = [c for side in ("for", "against") for c in sides[side] if id(c) not in chosen]
    chosen |= {id(c) for c in spare[:max(0, limit - len(chosen))]}
    return [c for c in candidates if id(c) in chosen]


ENOUGH = 9  # points a side needs, so that it does not have to repeat itself


def second_look(providers, topic, plan, side, have, meaning, missing):
    """More evidence for a side that has little of it. Only what our own rules clearly give to that side is taken, so no AI has to sort it."""
    def look_up(query):
        try:
            return providers.search(query, BLOCKED)
        except (ProviderError, LimitReached):
            return []

    with cf.ThreadPoolExecutor(3) as pool:
        research = pool.submit(papers, topic, plan["subtopics"], getattr(providers, "limits", None), side)
        pages = list(pool.map(look_up, more_queries(topic, plan, side)))
        studies = research.result()
    lists = [({"name": None}, pick_sentences(results, topic, topic=topic)) for results in pages] + [({"name": None}, pick_sentences(results, topic, per_source=2, topic=topic)) for results in studies]
    found = ready_to_sort(findings(lined_up(lists, topic, plan, [c["quote"] for c in have]), topic), meaning)
    found = [c for c in found if own_view(topic, c["judged"]) == side and merit(topic, c) >= LEAST]
    return [{**c, "stance": side} for c in sorted(found, key=lambda c: -merit(topic, c))[:missing]]


def prepare(providers, topic, report=lambda text: None, docs=(), private=False):
    """Build a topic pack. Costs 10 searches, up to 4 more if a side has little evidence, and usually 2 AI requests. The web and the research databases never see the documents, only the topic's search words.
    `private` keeps the documents away from the online AI as well."""
    report("Planning what both sides will argue")
    online = providers.ready("ai") and not private
    plan = make_plan(providers, topic, 8 if online else 6)
    report("Searching: " + ", ".join(s["name"] for s in plan["subtopics"]))

    def look_up(sub):
        try:
            return sub, providers.search(sub["query"], BLOCKED), None
        except (ProviderError, LimitReached) as e:
            return sub, [], str(e)

    own_searches = [{"name": None, "query": q} for q in own_queries(topic, plan)[:max(2, 10 - len(plan["subtopics"]))]]
    with cf.ThreadPoolExecutor(5) as pool:
        research = pool.submit(papers, topic, plan["subtopics"], getattr(providers, "limits", None))
        found = list(pool.map(look_up, plan["subtopics"] + own_searches))
        studies = research.result()
    own = from_documents(docs, plan, topic) if docs else []
    if not own and not any(results for _, results, _ in found) and not any(studies):
        raise ProviderError(next((e for _, _, e in found if e), None) or "The searches returned nothing. Try wording the topic differently.")

    lists = [(sub, pick_sentences(results, f"{topic} {sub['name']} {sub['keywords']}" if sub["name"] else topic, topic=topic)) for sub, results, _ in found]
    about = " ".join([topic, *(f"{s['name']} {s['keywords']}" for s in plan["subtopics"])])
    lists += [({"name": None}, pick_sentences(results, about, per_source=2, topic=topic)) for results in studies]
    candidates = own + lined_up(lists, topic, plan, [c["quote"] for c in own])
    meaning = getattr(providers, "meaning", None)
    candidates = balanced(ready_to_sort(findings(candidates, topic), meaning, online), topic, MAX_EVIDENCE)
    candidates = list(enumerate(candidates, 1))
    report(f"Sorting {len(candidates)} pieces of evidence by side")
    labels = label(providers, topic, plan, candidates, report, private)
    cards = []
    for i, c in candidates:
        stance, point = labels.get(i, ("skip", ""))
        if stance != "skip":
            cards.append({**c, "stance": stance, "point": point})
    for side in ("for", "against"):
        missing = ENOUGH - sum(c["stance"] == side and grade(c["part"] if "part" in c else c["quote"]) not in ("opinion", "guess") for c in cards)
        if missing > 0:
            report(f"Searching again for evidence {side}")
            cards += second_look(providers, topic, plan, side, cards, meaning, missing)
    cards = finish(cards, meaning, topic)
    sides = {s: sum(c["stance"] == s for c in cards) for s in ("for", "against")}
    if min(sides.values()) < 2:
        raise ProviderError("Not enough evidence for both sides was found. Try again, reword the topic, or add a document for the other side." if providers.can_write(private) else
                            "Without an AI, too little of the evidence could be sorted by side. Switch on the AI on this computer, or try again after the online limit resets at 05:30 India time.")
    report(f"Ready: {sides['for']} points for, {sides['against']} against")
    return {"topic": topic, "for": plan["for"], "against": plan["against"], "cards": cards, "issues": [f"{s['name']} {s['keywords']}" for s in plan["subtopics"]], "private": bool(docs) and private, "version": VERSION}
