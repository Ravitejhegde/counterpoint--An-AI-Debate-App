"""Findings of researchers from two free databases: OpenAlex (all subjects) and Europe PMC (health and life sciences).
Neither needs a key or an account, so nothing here can ever cost money. They get a few words of the question and nothing else."""
import concurrent.futures as cf
import html
import json
import re
import urllib.error
import urllib.parse
import urllib.request

from .limits import LimitReached
from .names import also_called
from .sides import BAN, subjects
from .stance import measure, studies_it
from .text import ACTIONS, passive, question, words

OPENALEX = "https://api.openalex.org/works"
EUROPEPMC = "https://www.ebi.ac.uk/europepmc/webservices/rest/search"
KINDS = "article|review|report|preprint"
PATIENCE = 20  # seconds to wait for all of them together

FILLER = set(words("study studies statistics statistic research data figure figures report evidence official survey result results impact effect effects effectiveness analysis number percent rate "
                   "comparison versus better worse best good bad should be is are does do india indian country countries people use using used"))


def _get(url, params, timeout):
    request = urllib.request.Request(url + "?" + urllib.parse.urlencode(params), headers={"User-Agent": "Counterpoint debate app"})
    try:
        with urllib.request.urlopen(request, timeout=timeout) as r:
            return json.load(r)
    except (OSError, ValueError):  # no connection, too slow, or the free share is used up: the web search still works
        return {}


def abstract(index):
    """OpenAlex stores an abstract as {word: [positions]}."""
    at = {i: word for word, places in (index or {}).items() for i in places}
    return " ".join(at[i] for i in sorted(at))


HEADINGS = (r"(?i:background|introduction|aims?|objectives?|purpose|importance|rationale|context|setting|design|participants|interventions?|methods?|materials|methodology|data sources|main outcomes?|measures|outcomes?|results|findings|"
            r"discussions?|conclusions?|relevance|interpretation|implications|significance|originality/value|practical implications|limitations|value|approach|design/methodology/approach|research limitations)")


def tidy(text):
    """An abstract as plain sentences, without its headings and mark-up."""
    text = re.sub(r"</?h\d>", ". ", text or "")
    text = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", text)))
    text = re.sub(r"^\W*(?i:abstract|summary)\b[:.\s]*", "", text)
    text = re.sub(r"\b(Results?|Findings?): (?=(show|indicat|reveal|suggest|found)\w*\b)", r"\1 ", text)
    # "RESULTS: Turnout rose" and "Conclusion Banning phones": the heading is not part of the sentence. "Results showed that" is.
    text = re.sub(rf"(^|[.!?)]\s*){HEADINGS}(?:(?:,| and|/) ?{HEADINGS})*\s*(?:[:.–—-]\s*|\s(?=[A-Z][a-z]))(?=[A-Z0-9“\"])", r"\1 ", text)
    return re.sub(r"\s+", " ", re.sub(r"(\. ?)+(?=\s|$)", ". ", text)).strip(" .") + "."


STORES = re.compile(r"ssrn|arxiv|preprint|repository|archive|zenodo|figshare|research online|e-?books?\b|e-?prints?|repec|econstor|discussion paper|working paper|digital (library|commons)|dissertation|thes[ei]s|proceedings of the \d|"
                    r"open access|publications?\b|data ?base|university of|universit|scholar|doaj|pubmed|hal\b|cite|dspace|@|\bnews\b", re.I)
COUNTRIES = {name: re.compile(rf"\b({forms or re.escape(name)})\b") for name, forms in (line.partition("=")[::2] for line in """the United States=United States|USA|U\\.S\\.|US(?![$ ]?\\d|\\$| dollars?)|American?s?(?= )
the United Kingdom=United Kingdom|UK|U\\.K\\.|Britain|British|Great Britain
England=England|English (?=schools|students|pupils|secondary|primary|hospitals|patients)
Scotland=Scotland|Scottish
Wales=Wales|Welsh
Ireland=(?<!Northern )Ireland|Irish
India=Indian?|Bihar|Kerala|Gujarat|Karnataka|Maharashtra|Tamil Nadu|Uttar Pradesh|West Bengal|Punjab|Delhi|Mumbai|Kolkata|Chennai|Bangalore|Bengaluru
China=China|Chinese
Spain=Spain|Spanish
Norway=Norway|Norwegian
Sweden=Sweden|Swedish
Denmark=Denmark|Danish
Finland=Finland|Finnish
Iceland=Iceland|Icelandic
Germany=Germany|German
France=France|French
Italy=Italy|Italian
Greece=Greece|Greek
Portugal=Portugal|Portuguese
the Netherlands=Netherlands|Dutch
Belgium=Belgium|Belgian
Austria=Austrian?
Switzerland=Switzerland|Swiss
Poland=Poland|Polish
Hungary=Hungary|Hungarian
Romania=Romanian?
Bulgaria=Bulgarian?
Serbia=Serbian?
Croatia=Croatian?
the Czech Republic=Czech
Slovakia=Slovak(?:ia|ian)?
Slovenia=Slovenian?
Ukraine=Ukrain(?:e|ian)
Russia=Russian?
Turkey=Turkey|Türkiye|Turkish
Israel=Israeli?
Iran=Iranian?
Iraq=Iraqi?
Saudi Arabia=Saudi
the United Arab Emirates=Emirates|UAE|Dubai
Jordan=Jordan|Jordanian
Lebanon=Lebanon|Lebanese
Egypt=Egypt|Egyptian
Pakistan=Pakistani?
Bangladesh=Bangladeshi?
Sri Lanka=Sri Lankan?
Nepal=Nepal|Nepalese|Nepali
Japan=Japan|Japanese
South Korea=South Korean?|Korean?
Taiwan=Taiwan|Taiwanese
Hong Kong=Hong Kong
Singapore=Singapore
Malaysia=Malaysian?
Indonesia=Indonesian?
Thailand=Thailand|Thai
Vietnam=Vietnam|Vietnamese
the Philippines=Philippines?|Filipino
Australia=Australian?|New South Wales|Queensland
New Zealand=New Zealand
Canada=Canada|Canadian|Ontario|Quebec
Mexico=Mexico|Mexican
Brazil=Brazil|Brazilian
Argentina=Argentin(?:a|e|ian)
Chile=Chile|Chilean
Peru=Peru|Peruvian
Colombia=Colombian?
Uruguay=Uruguay
South Africa=South African?
Nigeria=Nigerian?
Kenya=Kenyan?
Ghana=Ghana|Ghanaian
Ethiopia=Ethiopian?
Uganda=Ugandan?
Tanzania=Tanzanian?
Rwanda=Rwandan?
Zambia=Zambian?
Zimbabwe=Zimbabwean?""".splitlines())}
WORK = re.compile(r"\b(data|sample|survey(ed)?|participants|respondents|trials?|experiments?|estimat\w+|results?|findings?|we find|found|regressions?|interview(s|ed)|meta-analysis|statistical\w*|measured|cohort|panel|dataset|questionnaires?|simulat\w+|life[- ]cycle)\b", re.I)


def country(title, text=""):
    """The one country a paper is about, or None. A country that the abstract only mentions in passing does not count."""
    text = re.sub(r"\b(Commonwealth|Union|English|French|German|Spanish|Chinese|American) (language|learners|literature|Psych\w+|Association|Academy)\b|\b[A-Z][\w ]{3,40} (University|Press|Journal)\b", " ", text)
    named = [name for name, form in COUNTRIES.items() if form.search(title)]
    if len(named) == 1:
        return named[0]
    if named or re.search(r"\b(countries|cross-(national|country)|nations|around the world|worldwide|international(ly)?|global(ly)?)\b", title + " " + text, re.I):
        return None
    found = {name: len(form.findall(text)) for name, form in COUNTRIES.items() if form.search(text)}
    if len(found) != 1:
        return None
    name = next(iter(found))
    near = re.search(rf"\b([Ii]n|[Aa]cross|[Ff]rom|[Oo]f|[Tt]hroughout) (the |rural |urban |northern |southern |eastern |western |\w+, )?({COUNTRIES[name].pattern[3:-3]})", text)
    return name if near or found[name] > 1 else None


def describe(year, journal, kind, title, text=""):
    """How to name a paper aloud: "a 2022 study from Spain", "a 2024 review in Education Sciences"."""
    what = "review" if kind == "review" or re.search(r"\b(review|meta-analys[ie]s)\b", title, re.I) else "study" if WORK.search(text) and not re.match(r"(debate|editorial|commentary|opinion|viewpoint|comment)\b", title, re.I) else "article"
    if re.search(r"national bureau of economic", journal or "", re.I):
        return f"a {year} {what} by the National Bureau of Economic Research"
    where = country(title, text) if what == "study" else None
    if where:  # tells a listener more than the name of a journal
        return f"a {year} study from {where}"
    journal = re.sub(r"\s*\(.*?\)|\s*:.*$", "", journal or "").strip()
    if not journal or len(journal.split()) > 6 or STORES.search(journal):
        return f"a {year} {what}"
    if len(journal.split()) > 1 and not re.search(r"\s[A-Z]", journal[1:]):  # Europe PMC writes "Child and adolescent mental health"
        journal = " ".join(w if w in ("and", "of", "in", "the", "for", "on", "to", "a") else w[0].upper() + w[1:] for w in journal.split())
    return f"a {year} {what} in " + re.sub(r"^(?=(Journal|British|American|International|European|Indian|Annual|Archives|Proceedings|Bulletin|Quarterly|Review|Australian|Canadian)\b)", "the ", journal)


STATES = re.compile(r"(?<!\bof)(?<!\bby)(?<!\bwith)(?<!\bthe)(?<!\ban)(?<!\ba)(?<!\band)(?<!\bor)(?<!\bfor)(?<!\bto)(?<!\bin)(?<!\bon)(?<!\bfrom)(?<!,)(?<!\bmay)(?<!\bmight)(?<!['’]s) (increases|reduces|improves|lowers|raises|boosts|cuts|decreases|causes|leads to|prevents|harms|undermines|worsens|deters|weakens|strengthens|predicts|"
                    r"increase|reduce|improve|lower|raise|boost|decrease|undermine|worsen|deter|increased|reduced|improved|lowered|raised|boosted|decreased|worsened|led to|(does|do|did) not \w+|(is|are|was|were) (not )?(positively |negatively |strongly |weakly )?(associated|linked|correlated) with)\b(?! (of|in|on|for|and|rates?|risks?)\b)(?= \w)", re.I)


def headline(title, text):
    """The finding that a title states, as a sentence: "A ban on smartphone usage during recess increased children's physical activity." Empty if it states none."""
    parts = [p.strip(" .") for p in re.split(r":\s|\s[–—-]\s|(?<=\?)\s", title) if len(p.split()) > 4 and STATES.search(p)]
    if not parts or parts[0].endswith("?") or re.match(r"(how|why|when|whether|if|what|which|who|do|does|did|is|are|can|could|will|would|should|has|have|evidence|toward|towards|understanding|explaining|exploring|on|in|an? (review|study|analysis))\b", parts[0], re.I):
        return ""
    names = set(re.findall(r"(?<=[a-z,] )[A-Z][\w'’-]+", text))  # what the summary writes with a capital inside a sentence is a name
    said = " ".join(w if i and w in names or re.search(r"[A-Z].*[A-Z]|\d", w) or any(c.search(w) for c in COUNTRIES.values()) else w.lower() for i, w in enumerate(parts[0].split()))
    return said[:1].upper() + said[1:] + ". "


def openalex(query, count=40, timeout=10):
    found = _get(OPENALEX, {"filter": f"title_and_abstract.search:{query},has_abstract:true,language:en,is_retracted:false,type:{KINDS}", "sort": "relevance_score:desc", "per-page": count,
                            "select": "id,doi,title,publication_year,cited_by_count,type,primary_location,abstract_inverted_index"}, timeout)
    out = []
    for w in found.get("results") or []:
        text, title = tidy(abstract(w.get("abstract_inverted_index"))), html.unescape(re.sub(r"<[^>]+>", "", w.get("title") or "")).strip()
        journal = ((w.get("primary_location") or {}).get("source") or {}).get("display_name")
        if title and len(text) > 200 and w.get("publication_year"):
            out.append({"url": w.get("doi") or w["id"], "title": title, "content": headline(title, text) + text, "year": w["publication_year"], "cited": w.get("cited_by_count") or 0, "journal": journal,
                        "source": describe(w["publication_year"], journal, w.get("type"), title, text), "paper": True})
    return out


def europepmc(query, count=25, timeout=12):
    found = _get(EUROPEPMC, {"query": f"(TITLE_ABS:({query})) AND HAS_ABSTRACT:y AND LANG:eng", "format": "json", "resultType": "core", "pageSize": count}, timeout)
    out = []
    for w in (found.get("resultList") or {}).get("result") or []:
        text, title = tidy(w.get("abstractText")), html.unescape(re.sub(r"<[^>]+>", "", w.get("title") or "")).strip(" .")
        journal = ((w.get("journalInfo") or {}).get("journal") or {}).get("title")
        if title and len(text) > 200 and str(w.get("pubYear", "")).isdigit():
            out.append({"url": f"https://doi.org/{w['doi']}" if w.get("doi") else f"https://europepmc.org/article/{w.get('source')}/{w.get('id')}", "title": title, "content": headline(title, text) + text, "year": int(w["pubYear"]),
                        "cited": w.get("citedByCount") or 0, "journal": journal, "source": describe(w["pubYear"], journal, "", title, text), "paper": True})
    return out


def either(phrase):
    """A search term together with other names of the same thing: (smartphone OR "mobile phone" OR "cell phone")."""
    phrase = re.sub(r"^(the|a|an|all|our)\s+", "", phrase.lower().strip())
    key = " ".join(w[:-3] + "y" if w.endswith("ies") else w[:-1] if w.endswith("s") and not w.endswith(("ss", "us", "is")) else w for w in phrase.split())
    names = list(dict.fromkeys([phrase if " " in phrase else key, *(also_called(key) or also_called(phrase))]))[:5]
    return names[0] if len(names) == 1 and " " not in names[0] else "(" + " OR ".join(f'"{n}"' if re.search(r"[ -]", n) else n for n in names) + ")"


def core(text, most=3):
    """The telling words of a phrase, for a database that wants every word to be there."""
    return " ".join([w for w in re.findall(r"[A-Za-z][\w-]+", text) if words(w) and not set(words(w)) & FILLER][:most])


ACTS = {"banned": "(ban OR banning OR bans OR prohibition)", "prohibited": "(ban OR banning OR prohibition)", "outlawed": "(ban OR prohibition)", "restricted": "(restriction OR restricting OR ban)", "abolished": "(abolition OR abolishing OR abolish)",
        "legalised": "(legalisation OR legalization OR legalizing)", "legalized": "(legalisation OR legalization OR legalizing)", "allowed": "(allowing OR legalization OR permission)", "taxed": "(tax OR taxation)", "replaced": "(replace OR replacement OR versus)"}


def queries(topic, issues=()):
    """Searches for the research databases, the most telling first. `issues`: {"name", "keywords"} of what people argue about."""
    topic = passive(topic)
    base = topic.strip(" ?")
    m = re.match(r"(?:should|must|can|could|would|will)\s+(.+?)\s+be\s+(?:completely |fully |totally )?(banned|prohibited|abolished|outlawed|restricted|legalised|legalized|compulsory|mandatory|free|allowed|taxed|replaced)\b(.*)$", base, re.I)
    if m:
        thing, act, rest = re.sub(r"^(the|all|a|an)\s", "", m[1], flags=re.I), m[2].lower(), core(re.sub(r"^\s*(by|with)\b", "", m[3]), 2)
        if act in ("compulsory", "mandatory", "free"):
            other = {"compulsory": "mandatory", "mandatory": "compulsory", "free": "fee-free"}[act]
            names = [f'"{act} {thing}"', f'"{other} {thing}"', *([f'"free {re.sub(" education$", "", thing)}"', '"tuition-free"', '"free tuition"'] if act == "free" and "education" in thing.lower() else ())]
            out = [f"({' OR '.join(names)}) {rest}", f"{act} {either(thing)} {rest}"]
        else:
            out = [f"{either(thing)} {ACTS[act]} {rest}", f"{either(thing)} {rest} (effect OR effects OR impact)"]
        name = out[0] if act in ("compulsory", "mandatory", "free") else f"{either(thing)} {rest}".strip()
    else:
        m = re.match(r"\w+\s+(.+?)\s+(better|worse|safer|cheaper|cleaner|healthier|more \w+|less \w+)\s+(?:\w+\s+)?than\s+(.+?)((?: in| for) .+)?$", base, re.I)
        good = re.match(r"(?:do|does|did|is|are|has|have)\s+(.+?)\s+(?:do|does|doing|done|cause|bring)?\s*more (?:good|harm) than (?:good|harm)(.*)$", base, re.I)
        if m and not good and not re.search(rf"\s({ACTIONS})$", m[1], re.I):
            name, rest = either(m[1]), core(re.sub(r"^\s*(in|for)\s", "", m[4] or ""), 2)
            out = [f"{name} {either(m[3])} {rest}", f"{name} {either(m[3])} (comparison OR compared OR versus)"]
        elif good:
            name, rest = either(good[1]), core(good[2], 2)
            out = [f"{name} {rest} (benefits OR harms OR effects)", f"{name} {rest} (positive OR negative)"]
        else:
            asks = question(topic)
            if asks:
                thing, rest = asks["matter"], re.sub(r"\b(more|less|fewer|based on|other)\b", "", asks["rest"] if asks["matter"] == asks["thing"] else "")
                name = either(thing) if len(thing.split()) < 3 or also_called(re.sub(r"^(the|a|an)\s+", "", thing.lower())) else core(thing, 3)
                out = [f"{name} {core(rest, 2)}", f"{name} (benefits OR harms OR effects OR impact)"]
            else:
                name = core(base, 4)
                out = [name, core(base, 2)]
    if issues:  # what people argue about finds more than "effects" does. Two issues share a search, because the free searches are few.
        pairs = [issues[i:i + 2] for i in range(0, len(issues), 2)]
        out = out[:1] + [f"{name} ({' OR '.join(told)})" for told in ([w for i in pair for w in telling(i, topic, 4)] for pair in pairs) if told] + out[1:]
    return list(dict.fromkeys(re.sub(r"\s+", " ", q).strip() for q in out))


def for_side(topic, side):
    """One more search for the side that has little evidence: what is good about the thing, or what is bad about it."""
    name = queries(topic, [{"name": "x", "keywords": ""}])[0]
    _, rival, sign = subjects(topic)
    m = re.match(r"\(.*?\)|\S+", name)  # the thing itself, with its other names
    if rival or not m:
        return f"{name} ({'better OR improved OR higher' if side == 'for' else 'worse OR lower OR challenges'})"
    rest = re.sub(r"^\s*\((?:ban|abolition|restriction|legali[sz]ation|allowing|tax|replace)\b[^)]*\)", "", name[m.end():])
    good = (side == "for") == (sign > 0)
    return re.sub(r"\s+", " ", f"{m[0]} {rest} ({'benefits OR positive OR improved OR support' if good else 'harm OR risk OR negative OR problems'})").strip()


def telling(issue, topic, most):
    """The words of an issue that a paper on it would use."""
    taken, out = set(words(topic)) | FILLER, []
    for w in re.findall(r"[A-Za-z][A-Za-z-]{3,}", f"{issue['name']} {issue['keywords']}".lower()):
        if words(w) and not set(words(w)) & taken:
            out.append(w)
            taken |= set(words(w))
    return out[:most]


PER_TOPIC = 5  # searches of OpenAlex for one topic, beside one of Europe PMC


def papers(topic, issues, limits=None, side=None):
    """Papers on the topic, one list for each search. Never raises: without papers the web pages still work. `side`: only one more search, for that side."""
    asks = queries(topic, issues)
    allowed = []
    for job in [(openalex, for_side(topic, side))] if side else [(openalex, asks[0]), (europepmc, asks[0]), *((openalex, q) for q in asks[1:PER_TOPIC])]:
        try:
            if limits:
                limits.reserve("papers")
            allowed.append(job)
        except LimitReached:
            break
    pool = cf.ThreadPoolExecutor(3)  # neither likes many requests at once
    jobs = [pool.submit(job[0], job[1]) for job in allowed]
    cf.wait(jobs, PATIENCE)
    pool.shutdown(wait=False, cancel_futures=True)  # one of them may send its answer a few letters at a time
    found = [job.result() if job.done() and not job.cancelled() else [] for job in jobs]
    seen = set()
    found = [[r for r in results if relevant(topic, r) and not (key(r) in seen or seen.add(key(r)))] for results in found]
    for r in (r for results in found for r in results if studies_it(topic, r["title"])):
        r["context"] = measure(topic)
    return found


def key(result):
    return re.sub(r"\W+", "", result["title"].lower())[:80]


# Where or for whom a question asks something. A paper on phones behind the wheel says nothing about phones in schools.
SETTINGS = [re.compile(rf"\b({words})", re.I) for words in ("school|classroom|student|pupil|teacher|educat|learner|kindergarten", "child|adolescen|teen|youth|young|minors?\\b|kids?\\b|student|pupil|under[- ]\\d", "office|work|employ|staff|job",
                                                            "hospital|patient|clinic|medical|health", "prison|inmate|jail|incarcerat|offender", "sports?\\b|athlet|player|cricket|football|olympic", "farm|agricult|crop|rural", "universit|college|campus|higher education|student")]


def in_setting(topic, result):
    """True if the paper is about the place or the people the question names after "in" or "for", or if it names none we know."""
    m = re.search(r"\s(?:in|for|at|among|of) (?:the |all |public |government )?([^?]*)$", topic.strip(" ?"))
    wanted = [s for s in SETTINGS if m and s.match(m[1])]
    return not wanted or any(s.search(result["title"]) or len(s.findall(result["content"])) > 1 for s in wanted)


def relevant(topic, result):
    """The title or the start of the summary has to name what the debate is about, and a comparison needs both things."""
    ours, rival, _ = subjects(topic)
    title, start = set(words(result["title"])), set(words(result["content"][:400]))
    has = lambda side, have: not side or len(side & have) >= (len(side) + 1) // 2
    return in_setting(topic, result) and has(ours, title | start) and has(rival, title | start) and (len((ours | rival) & title) > 0 or bool(BAN.search(result["title"])))
