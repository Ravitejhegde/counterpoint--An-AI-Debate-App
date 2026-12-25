"""Sorts evidence by side without any AI. Used when no AI is available or allowed. It only decides when the wording is clear, and skips the rest."""
import functools
import re

from .names import canonical
from .text import ACTIONS, passive, question, words

GOOD = set(words("benefit advantage improve better best safe safer clean cleaner save efficient reliable success healthy protect gain growth effective win boost fast faster convenient "
                 "popular quieter durable help improvement strengthen solve cheaper cheap affordable lead praise positive"))
BAD = set(words("problem disadvantage worse worst danger dangerous unsafe pollute damage fail failure lose loss harm risk slow slower shortage lack difficult concern expensive costly costlier "
                "drop decline depreciate death injury disease fire accident waste delay limited barrier challenge complaint burden threat criticise unreliable addiction bully distract distraction cheat misuse undermine suffer negative deprivation"))
COSTS = set(words("cost price emission pollution expense accident death risk fee tax bill loss crime waste noise injury maintenance congestion debt referral suspension incident misconduct misbehaviour fight disruption truancy absence complaint"))
GAINS = set(words("score attention learning achievement attainment result grade safety health job employment income access sales output productivity performance focus quality growth speed literacy attendance turnout participation engagement interest awareness trust uptake coverage"))
UNEQUAL = set(words("gap inequality disparity divide"))
COSTS |= UNEQUAL
GOOD, BAD = GOOD - COSTS, BAD - COSTS  # whether a cost is good or bad depends on its direction
DOWN = re.compile(r"\b(less|lower|lowers?|lose|loses|lost|fewer|reduc\w+|cut|cuts|cutting|fall|falls|fell|drop\w*|declin\w+|down|cheaper|cheap|avoid\w*|sav\w+|decreas\w+|halv\w+)\b", re.I)
UP = re.compile(r"\b(more|higher|greater|increas\w+|rise|rises|rising|rose|grew|grow\w*|up to twice|double\w*|triple\w*|costlier|expensive|costly|pricey|extra|additional|improv\w+|gain(s|ed)?)\b", re.I)
NOT = re.compile(r"\b(not|no|never|hardly|fails? to|unable|cannot|can't|doesn't|don't|isn't|aren't)\b", re.I)


BAN = re.compile(r"\b(ban(s|ned|ning)?|prohibit\w*|without|restrict\w*|outlaw\w*|phase[- ]?out|\w+[- ]free)\b", re.I)


# "No difference", "does not improve": a remedy that changes nothing speaks against the remedy.
NOTHING = re.compile(r"\b(no|not any|little|nor|neither|without)\b[^.;]{0,40}\b(differences?|different|effects?|impacts?|changes?|improvements?|gains?|benefits?|positive\w*|affected)\b|\bno different\b|"
                     r"\b(do|does|did|is|are|was|were|has|have) not (\w+ )?(improve|increase|reduce|remove|lower|work|help|raise|stop|prevent|change|affect|enough|sufficient|make)\w*|\b(not|n't) (yet )?(have )?(\w+ )?(enough|sufficient) evidence|\b(no|little|hardly any) (\w+ )?evidence (that|of|for)\b|unaffected|\bregardless of (whether|the|how)\b|\bfails? to\b", re.I)


FORCE = re.compile(r"\b(compulsory|compulsion|mandatory|mandat(e|es|ed|ing)|obligat\w+|required by law|forced|forcing|compel\w*)\b", re.I)
ENDED = re.compile(r"\b(abolish\w*|repeal\w*|scrapp\w+|lifted|ended|removed|withdr[ae]w\w*|abandon\w*)\b", re.I)
JUMP = re.compile(r"\b(jump\w*|surge\w*|boost\w*|record|all-time high|remarkable rise)\b", re.I)
WEAK_LINK = re.compile(r"\b(no|little|small|weak|hardly any)\b[^.;]{0,40}\b(correlation|link|relationship|association)\b", re.I)


def forced(quote):
    """The side of a finding in a debate on making something compulsory, or None."""
    down, up = bool(DOWN.search(quote)), bool(UP.search(quote) or JUMP.search(quote))
    moved = up != down and GAINS & set(words(quote))
    before = re.search(r"\b(before|until|prior to)\b[^.;,]{0,70}", quote, re.I)
    if before and FORCE.search(before[0]) and moved:  # "before voting became compulsory, turnout was lower"
        return "for" if down else "against"
    if not FORCE.search(re.sub(r"\b(without|no|voluntary|not) (\w+ )?(compulsory|mandatory|compulsion)\b", "", quote, flags=re.I)):  # what happens without any force: if it grows by itself, no force is needed
        law = re.search(r"\b(act|law|reform|policy|penalt\w+|fines?)\b", quote, re.I)  # then it did not grow by itself
        return ("against" if up else "for") if moved and not law and not NOT.search(quote) else None
    if ENDED.search(quote) and moved:
        return "for" if down else "against"
    if NOTHING.search(quote) or WEAK_LINK.search(quote) or re.search(r"\bcomes? (with|at) (a|some|high|great) (cost|price)\b", quote, re.I):
        return "against"
    if re.search(r"\b(violat\w+|infring\w+|unconstitutional|undemocratic|impractical|unenforceable|(hard|difficult|struggl\w+|costly|expensive) (\w+ ){0,3}(to )?(enforce|implement|prosecute|punish|consistently))\b|\b(enforc|implement)\w+[^.;,]{0,40}\b(difficult|hard|costly|impractical|impossible)\b", quote, re.I) and not NOT.search(quote):
        return "against"
    if re.search(r"\b(narrow|reduc|clos|shrink)\w* [^.;,]{0,40}\b(gap|inequality|divide)\b", quote, re.I) and not NOT.search(quote):
        return "for"
    return ("for" if up else "against") if moved and not NOT.search(quote) else None


def speaks_of_effect(topic, sentence):
    """True if a sentence tells what the very thing debated does or changes, and not only a fact from its surroundings."""
    ours, rival, sign = subjects(topic)
    have = set(words(sentence))
    outcome_named = have & (GAINS | COSTS | GOOD | BAD | WELL | ILL) or NOTHING.search(sentence) or UP.search(sentence) or DOWN.search(sentence)
    if FORCE.search(topic) and not rival:
        return bool(FORCE.search(sentence) and outcome_named)
    if sign < 0 and BAN.search(re.sub(r"\bwithout\b", "", sentence, flags=re.I)):
        return bool(outcome_named)
    return bool(ours & have and rival & have or (ours | rival) & have and outcome_named)


HURTS = re.compile(r"\b(ruin|harm|hurt|damag|destroy|kill|weaken|threaten|divid|isolat|spoil|undermin|hinder|disrupt|poison|corrupt|erod)\w*$", re.I)
FAULTS = re.compile(r"\b(violen\w+|autism|cancer|obes\w+|laz(y|ier|iness)|lonel\w+|crime|inflation|unemploy\w+|poverty|inequality|deaths?|disease|illness|depress\w+|anxi\w+|stress|addict\w+|pollution|accidents?|harm|damage|problems?|worse|dumb\w*|stupid|selfish|unhappy|"
                    r"unhealthy|sick|corruption|cheating|war|conflict|racism|bullying|discrimination|warming|floods?|droughts?|debt|divorce|dropouts?|jobless\w*|hatred|polari[sz]\w+|misinformation|fake news)\b", re.I)


# What people want to know first: what a rule for schools does to learning, what one for work does to output, and for the rest crime, health, money.
MAIN = ((re.compile(r"school|educat|learn|exam|homework|student|classroom|college|universit|teach", re.I), re.compile(r"achiev|scores?\b|grades?\b|marks?\b|academic|attainment|pass(?:ing|ed)?\b|learning (?:loss|gain|outcome)|completion|retention|dropout|drop out|perform|learn(?:ed|t|ing|s)? (?:more|less|better|faster|worse)\b", re.I)),
        (re.compile(r"\b(work\w*|office|job|employ\w+|week)\b", re.I), re.compile(r"productiv|performance|output|attrition|turnover|promot|profit|sales|innovat|quit|resign", re.I)),
        (re.compile(r"", re.I), re.compile(r"crime|murder|homicid|deaths?\b|died|mortality|turnout|emission|polluti|cheaper|costs?\b|accident|injur|mental health|wellbeing|well-being|depress|anxiety|sleep|suicid|income|growth|poverty|consumption|illness|disease|addict|bully|bullied|safer|violen", re.I)))


@functools.lru_cache(256)
def subjects(topic):
    """The thing being argued for, and what it is compared with, if anything. The last value is -1 when the YES side says that the thing is bad, so that what speaks against the thing speaks for YES."""
    topic = passive(topic).strip(" ?")
    m = re.match(r"\w+\s+(.+?)\s+(better|worse|safer|cheaper|cleaner|healthier|more \w+|less \w+)\s+(?:\w+\s+)?than\s+(.+?)(?:\s+(?:in|for|at|when)\b.*)?$", topic, re.I)
    if m and not re.search(r"more (good|harm) than (good|harm)", topic, re.I) and not re.search(rf"\s({ACTIONS})$", m.group(1), re.I):  # good and harm are not two rivals, nor are jobs created and jobs destroyed
        a, b = set(words(m.group(1))), set(words(m.group(3)))
        if b <= a:  # "better than working in an office": the place is what makes the difference
            b = set(words(topic[m.start(3):]))
        return a - b, b - a, -1 if re.match(r"worse|less", m.group(2), re.I) else 1
    against = re.search(r"\b(ban(ned|ning)?|abolish\w*|stop\w*|end(ed)?|prohibit\w*|scrap\w*|harm(ful)?|bad|dangerous|failure|restrict\w*)\b", topic, re.I) and not re.search(r"more good than harm", topic, re.I)
    main = set(words(re.sub(r"\b(do|does|should|india|more (good|harm) than (good|harm)|ban(ned|ning)?|encourage|allowed?|make|good|bad|abolish(ed|ing)?|closed?|stop(ped)?|end(ed)?|scrap(ped)?|replaced|taxed|restrict(ed)?|limit(ed)?|using|because of|by|india's|the)\b", " ", topic, flags=re.I)))
    asks = question(topic)
    if asks and not against and asks["matter"] == asks["thing"]:
        act, rest = asks["act"], asks["rest"]
        if act == "be":
            against = re.match(r"(closed|shut|removed|eliminated|cancell?ed|withdrawn|dropped|discontinued|replaced|phased out|curbed|limited|reduced|cut|taxed|regulated|controlled|punished|censored|boycotted|avoided|discouraged)\b", rest, re.I)
        else:
            against = HURTS.search(act) and not re.match(r"(poverty|crime|corruption|disease|inequality|unemployment)\b", rest, re.I) or re.match(r"(tak|replac)", act, re.I) and re.search(r"\b(jobs?|work|workers|employment|humans?|teachers|people)\b", rest, re.I) or (
                re.match(r"(caus|creat|mak|made|lead|bring|increas|driv|encourag|promot|rais|spread|produc|generat)", act, re.I) and FAULTS.search(rest))
    if asks and set(words(asks["matter"])) and (not against or asks["act"] != "be"):  # what is done to it, and by whom, is not what the question is about
        main = set(words(asks["matter"]))
    return main, set(), -1 if against else 1


def clear(topic):
    """True if our own code can sort evidence on this topic without an AI: a ban, or one thing against another."""
    _, rival, sign = subjects(topic)
    return bool(rival) or sign < 0


def rivals(topic):
    """The two things compared, in the topic's own words, the one that YES argues for first. None if nothing is compared."""
    _, rival, sign = subjects(topic)
    m = rival and re.match(r"\w+\s+(.+?)\s+(?:better|worse|safer|cheaper|cleaner|healthier|more \w+|less \w+)\s+(?:\w+\s+)?than\s+(.+?)(\s+(?:in|for|at|when)\b.*)?$", topic.strip(" ?"), re.I)
    if not m:
        return None
    one, two = m[1], m[2]
    if re.fullmatch(r"\w+ing", two) and m[3]:  # "better than living in a nuclear family": the place belongs to it
        two += re.match(r"\s+\w+(?:\s+(?!(?:in|for|at|when)\b)\S+)*", m[3])[0]
    return (one, two) if sign > 0 else (two, one)


def helps(topic, yes, no):
    """What counts for each side, in words a small AI can follow."""
    ours, rival, sign = subjects(topic)
    if rival:
        x, y = rivals(topic)
        return f"an advantage of {x} or a problem of {y}", f"a problem of {x} or an advantage of {y}"
    if sign < 0 and re.search(r"\b(ban|abolish|prohibit|restrict|stop|end|scrap)", topic, re.I):
        return "that a ban or limit works, or that the thing to be banned does harm", "that a ban or limit fails, costs too much, does harm or makes no difference, or that the thing to be banned helps"
    return f"a good reason to believe: {yes}", f"a good reason to doubt it, a problem with it, or that it makes no difference: {no}"


SUPPORT = re.compile(r"\b(support(s|ed|ing|ive)?|favou?r\w*|back(s|ed|ing)?|advocat(e|es|ed|ing)|approve\w*|in favou?r of|agree\w* (with|to|on)|want(s|ed)?|call(s|ed)? for)\b", re.I)
OPPOSE = re.compile(r"\b(oppos(e|es|ed|ing)|against|reject\w*|disapprov\w+|disagree\w*|object(s|ed)?)\b", re.I)
USED = re.compile(r"\b(us(e|ed|age|ing)|spen(d|t|ding)|time|sales|consumption|minutes|hours|smok\w+|drink\w*)\b", re.I)
TENTHS = {w: n for n, w in enumerate("zero one two three four five six seven eight nine ten".split())}


ASKED = r"respondents|participants|people|parents|teachers|students|pupils|adults|residents|citizens|voters|workers|employees|principals|doctors|experts|consumers|farmers|owners|americans|indians|britons|australians|europeans"


def shares(text):
    """Every share of people in a poll as a percentage: "74%", "7 in 10", "a majority"."""
    out = [float(n) for n in re.findall(r"(\d+(?:\.\d+)?) ?(?:%|percent|per cent)", text)]
    for a, b in re.findall(r"\b(\d+|two|three|four|five|six|seven|eight|nine|one) (?:in|out of) (\d+|ten|five|four|three)\b", text, re.I):
        a, b = (float(TENTHS.get(v.lower(), v)) if not v.isdigit() else float(v) for v in (a, b))
        if 0 < a <= b:
            out.append(100 * a / b)
    for a, b in re.findall(rf"\b(\d+) of (?:the )?(\d+) (?:\w+ )?(?:{ASKED})\b", text, re.I):
        if 0 < float(a) <= float(b):
            out.append(100 * float(a) / float(b))
    return out or [60.0] * bool(re.search(rf"\b((a|the) (\w+ )?majority|most (of the )?(\w+ )?({ASKED})|({ASKED}) (are|were|indicate[sd]?|said|say|strongly|overwhelmingly|broadly|largely)\b)", text, re.I))


def vote(topic, quote):
    """What an opinion poll about the topic's own action shows: "for", "against", "neutral" when it is split, or None if it is not such a poll."""
    action = set(words(topic)) & set(words("ban abolish prohibit restrict legalise allow tax stop end introduce replace compulsory mandatory lower raise close free"))
    if action & set(words("ban prohibit restrict abolish")):
        action |= set(words("ban prohibit restrict limit reduce"))
    found = shares(quote)
    yes, no = SUPPORT.search(quote), OPPOSE.search(quote)
    if not found or not action & set(words(quote)) or not yes and not no:
        return None
    if yes and no:  # "49% in favour and 41% against"
        return "neutral" if len(found) == 2 and max(found) < 60 else None
    above = {s >= 50 for s in found}
    if len(above) > 1 or not above & {True} and UP.search(quote):  # split, or still a minority but growing
        return "neutral"
    return "for" if above.pop() == bool(yes) else "against"


FEW = re.compile(r"\b(less than|fewer than|only|just|under|barely) (a |one |two )?(quarter|third|half|fifth|tenth|handful|few|\d+ ?%|\d+ percent)\b[^.;]{0,60}\b(have|has|had|adopt\w*|introduc\w+|support\w*)\b", re.I)


ADOPTED = re.compile(r"\b(put|puts|introduced|adopted|passed|enacted|have|has|with)\b[^.;]{0,30}\bbans?\b( in place\b|\.?$)", re.I)


PLACES = re.compile(r"\b(countr(y|ies)|states|schools|governments|cities)\b", re.I)


def is_poll(card):
    """True if a card says how many people are for or against something. That is no result of the thing itself."""
    quote = re.sub(r"\bagainst (?=(about |around |only |just )?(\d|[₹$€£]|rs\b))", " ", card["quote"], flags=re.I)  # "40-55% against 55-65%"
    return bool(shares(quote) and (SUPPORT.search(quote) or OPPOSE.search(quote)))


def counts(card, said):
    """True if a card says how many support or do something, and counts the same kind of thing as the opponent: places, or people."""
    quote = card["quote"]
    if PLACES.search(said):
        return bool(FEW.search(quote) and PLACES.search(quote))
    return is_poll(card)


LINKED = re.compile(r"^(?:[^,;:]{0,60}?\b(?:found|shows?|showed|suggests?|concluded) that )?(?P<way>more|greater|higher|increased|heav(?:y|ier)|longer|frequent|excessive|less|lower|reduced|shorter)\b(?P<what>[^.;:]{3,90}?)"
                    r" (?:(?:is|was|were|are|has been) (?:\w+ )?(?:linked (?:to|with)|associated with|related to|tied to)|leads? to|led to|causes?|caused|results? in|resulted in) (?P<effect>[^.;]{4,})", re.I)
WELL = GAINS | set(words("sleep wellbeing activity exercise memory happiness friendship behaviour concentration earnings life expectancy satisfaction health"))
ILL = BAD | COSTS | set(words("anxiety anxious depression stress obesity loneliness disruptive cyberbullying smoking dropout debt violence suicide mortality cancer sickness absence illness disorder symptoms"))


def outcome(text):
    """1 if what is described is good for people, -1 if it is bad, 0 if that is not clear."""
    votes = set()
    for part in re.split(r",\s*(?:and |or )?|\band\b(?= (?:a |an )?(?:\w+er|more|less|reduced|increased|improved|worse)\b)", text):
        have = set(words(part))
        less = bool(DOWN.search(part) or re.search(r"\b(worse|worst|poor|poorer|weaker|shorter|bad|declining)\b", part, re.I))
        ill = have & (ILL - set(words("worse worst")))
        if ill:
            votes.add(1 if less and not re.search(r"\b(worse|poor|poorer|bad)\b", part, re.I) else -1)
        elif have & (WELL | GOOD):
            votes.add(-1 if less else 1)
    return votes.pop() if len(votes) == 1 else 0


def ruled(topic, quote):
    """The side of a decision or advice by a court, a committee or a public body, or None."""
    ours, rival, sign = subjects(topic)
    yes = re.search(r"\b(recommend\w*|support(s|ed)?|favou?red|backed|endorsed|upheld|called for|urged|approved)\b", quote, re.I)
    no = re.search(r"\b(oppos(ed|es)|reject(s|ed)|dismiss(ed|es)|struck down|refused|ruled out|advised against|recommended against|against|not (to )?recommend\w*|did not (support|favou?r))\b", quote, re.I)
    if rival or bool(yes) == bool(no) and not (no and "against" in no[0]) or not (ours & set(words(quote)) or FORCE.search(topic) and FORCE.search(quote)):
        return None
    if sign < 0 and not BAN.search(quote):  # it judged the thing, not the ban
        return "against" if yes and not no else "for"
    return "against" if no else "for"


def guess(topic, quote):
    """"for", "against" or None when the wording does not say clearly."""
    ours, rival, sign = subjects(topic)
    quote = re.sub(r"^(.{0,80}\bthat )?(although|though|while|even though|whereas) [^,]{10,}, (?!(the|this|that) (figure|number|share|rate|proportion|percentage|total)\b|(it|they)\b)(?=[\w’'-]+ [\w’'-]+ \w)", r"\1", quote.strip(), flags=re.I)  # "although a ban helped a little, guided use helped a lot": the second half is what it says
    link = LINKED.match(quote.strip()) if not FORCE.search(topic) and not NOTHING.search(quote) else None
    if link and ours & set(words(link["what"])) and not rival & set(words(link["what"])):  # "More time on phones was linked to worse sleep"
        good = outcome(link["effect"]) * (-1 if re.match(r"less|lower|reduced|shorter", link["way"], re.I) else 1) * (1 if BAN.search(link["what"]) and sign < 0 else sign)
        if good:
            return "for" if good > 0 else "against"
    quote = re.sub(r"^[^.;,]{0,60}?\b(results?|findings?|data|evidence|analys[ie]s|stud(y|ies)|research|report|survey|we|authors?|researchers)\b[^.;,]{0,40}?\b(find|finds|found|show(s|ed|n)?|suggest(s|ed)?|indicate[sd]?|reveal(s|ed)?|conclude[sd]?|demonstrate[sd]?) (that )?", "", quote, flags=re.I)  # "the results suggest that": this "result" is not a school result
    quote = re.sub(r",? ?\b(while|although|though) not \w+ing [^,]*,", "", quote, flags=re.I)  # "while not demonstrating causality," weakens a finding but does not turn it round
    quote = re.sub(r"\b(compared (to|with)|relative to|than) (?=[^,;]*\b(not|without)\b)[^,;.]*", "", quote, flags=re.I)  # "than schools that did not introduce one": this "not" says nothing about the result
    quote = re.sub(r"\bwithout\b(?=((?: [\w’'-]+){1,4}))", lambda m: m[0] if ours & set(words(m[1])) or re.search(r"\b(effect|impact|change|difference|improve|gain|benefit)", m[1]) else "sans", quote, flags=re.I)  # "without phones" is a ban, "without guidance" is not
    quote = re.sub(r"\b((?:reduc\w+|lower\w*|less|smaller|cut|cuts|limit\w*|slow\w*)\b (?:[\w’'-]+ ){0,3})(?:gains?|improvements?|growth|progress)\b", r"\1results", quote, flags=re.I)  # "reduced their performance gain" went down, not up
    against_ban = re.search(r",? \b(?:compared (?:to|with)|than|relative to|versus)\b[^,;.]*", quote, re.I)
    if sign < 0 and against_ban and BAN.search(against_ban[0]) and not BAN.search(quote.replace(against_ban[0], "")) and ours & set(words(quote.replace(against_ban[0], ""))):
        quote = quote.replace(against_ban[0], "")  # "phones reduced their gain compared with when phones were banned" is about phones, not about the ban
    whole = quote
    quote = re.sub(r"\bif [^,;]*$", "", quote, flags=re.I)  # "can be right if ..." claims nothing about what comes after "if"
    people = r"\b(low(er|est)?|high(er|est)?|top|bottom|poor(er|ly)?|better|under)[- ]?(achiev\w+|performing|performers|attaining|scoring)\b"  # a kind of student, not a result
    found, have = words(re.sub(people, "students", quote, flags=re.I)), set(words(re.sub(people, "students", whole, flags=re.I)))
    if have & UNEQUAL:  # "a smaller achievement gap" is good news, although "achievement" went down with it
        have -= GAINS
    a, b = bool(ours & have) or sign < 0 and bool(BAN.search(quote)), bool(rival & have)
    poll = vote(topic, quote)
    if poll:
        return poll
    if FORCE.search(topic) and not rival:
        return forced(quote)
    if sign < 0 and BAN.search(quote) and FEW.search(quote):
        return "against"  # few have done it
    if sign < 0 and ADOPTED.search(quote) and not (GAINS & have and (UP.search(quote) or DOWN.search(quote))):
        return "neutral"  # that somebody did it does not show that it worked
    if sign < 0 and a and BAN.search(quote) and USED.search(quote) and DOWN.search(quote) and not UP.search(quote) and not NOT.search(quote) and not NOTHING.search(quote) and not GAINS & have:
        return "for"  # the thing to be banned was used less, so the ban did what it is for
    if not a and not b:
        return None
    score = sum(w in GOOD for w in found) - sum(w in BAD for w in found)
    if not NOTHING.search(quote):
        score += len(re.findall(r"\bpositive(?:ly)? (?:\w+ )?(?:impact|effect|affect|influence|relationship|association|link|correlation)", quote, re.I)) - len(re.findall(r"\bnegative(?:ly)? (?:\w+ )?(?:impact|effect|affect|influence)", quote, re.I))
    down, up = bool(DOWN.search(quote)), bool(UP.search(quote))
    if COSTS & have and down != up:  # "lower emissions" is good, "higher cost" is bad
        score += 2 if down else -2
    if GAINS & have and down != up:  # the other way round for things people want more of
        score += 2 if up else -2
    if NOTHING.search(quote) and (sign < 0 and BAN.search(whole) or rival and a and b):
        return "against"
    if sign < 0 and a and NOTHING.search(quote):  # the thing itself makes no difference, so why ban it? Unless it is a benefit that is missing.
        return "for" if re.search(r"\b(no|not|nor|little|without)\b[^.;]{0,30}\b(benefit|improve|gain|help|advantage|positive|better)", quote, re.I) else "against"
    if sign > 0 and not rival and a and NOTHING.search(quote):  # it was said to do some good, and it does not. Unless it is a harm that is missing.
        return "for" if re.search(r"\b(no|not|nor|little|without)\b[^.;]{0,30}\b(harm\w*|worse|negative\w*|adverse|damag\w+|risks?|loss(es)?|declin\w+|detriment\w*|fall|drop|side effects?)", quote, re.I) else "against"
    if sign < 0 and BAN.search(quote):
        sign = 1  # the sentence judges the ban itself, not the thing banned
    if NOT.search(quote):
        return None  # a negation can turn everything round, so do not guess
    head = words(re.split(r"\bthan\b", quote)[0])  # what comes after "than" is only what it is compared with
    if rival & set(head) and (not ours & set(head) or min(head.index(w) for w in rival & set(head)) < min(head.index(w) for w in ours & set(head))):
        score = -score  # the sentence is about the other thing
    first = set(found[:4])
    done = re.search(r"\b(distract|harm|hurt|damag|disturb|bulli|pollut|kill|injur|poison|affect|ruin|weaken|delay)\w*ed by ([^.;,]{3,60})", quote, re.I)
    if done and ours & set(words(done.group(2))):  # "distracted by phones" is about phones, wherever it stands
        first |= ours
    if abs(score) < (1 if not rival and (first & ours or BAN.search(" ".join(quote.split()[:4]))) else 2):  # one clear word is enough when the sentence is about the thing itself
        return None
    return "for" if score * sign > 0 else "against"


HARMS = set(words("bullied bullying bully addicted addiction depressed depression suicide sad anxious anxiety lonely stress cheat cheating cheater distracted distraction lies fake violence violent abuse abused harassed harass porn misinformation insult obesity waste"))
CURES = re.compile(r"\b(reduc\w+|cut|cuts|lowers?|prevents?|stops?|solves?|less|fewer|ends?|avoids?|tackles?|fights?|curbs?|fixe?s?|removes?)\b", re.I)
PLUS = GOOD | set(words("useful learn focus concentrate quickly easily freedom choice talk")) | GAINS
MINUS = BAD | set(words("suicide suicidal bad terrible horrible awful useless hopeless pointless boring tiring hard asthma sick sad anxious pollute dirty cheat bored lazy lonely ugly noisy scam corrupt unfair illegal cruel stress anxiety bullied addicted addict lies fake harassed harass depressed stalked trolled scammed cheater blackmailed blackmail porn violence violent abuse abused ruin ruined spoil spoiled obesity vulgar misinformation insult insulted humiliated")) | COSTS

PEOPLE = set(words("child student teacher parent people person man woman family user worker employee pupil teenager youth"))


# What a thing cannot do without. That it is missing or bad speaks against that thing, whoever says it.
_POWER = r"\bpower (cuts?|failures?|outages?)\b|\bload[- ]?shedding\b|\b(power|electricity|current) (goes|is gone|fails|is not there)\b"
_NEED = ((set(words("online")), r"laptops?|computers?|internet|networks?|devices?|smart ?phones?|connections?|data packs?|wi-?fi|electricity|signal"),
         (set(words("electric EV")), r"charging (?:stations?|points?|facilit\w+|infrastructure)|chargers?|electricity"),
         (set(words("home remote")), r"internet|networks?|wi-?fi|connections?|electricity|separate rooms?|quiet (?:room|place)"))
NEEDS = [(thing, re.compile(rf"\b(?:no|not any|not enough|not many|without|do(?:es)? ?n[o'’]t (?:have|get)|lack(?:s|ing)?(?: of)?|very few|too few|hardly any|cannot (?:get|find|afford)|can[’']?t (?:get|find|afford)|shortage of) (?:\w+ ){{0,2}}(?:{need})\b(?! (?:problems?|issues?|trouble|bills?))|"
                            rf"(?<!\bno )(?<!\bany )(?<!\bwithout )\b(?:{need})\b[^.;,]{{0,30}}\b(?:slow|bad|poor|weak|down|unreliable|unstable|not (?:very |so |always )?(?:reliable|stable|good|available|working|there|enough)|drops?|cuts? out|problems?|issues?|disconnect\w*|fails?|failing|rare|too far)\b|{_POWER}", re.I)) for thing, need in _NEED]
STILL_WORKS = re.compile(r"\b(can(?! ?not)|but|although|though|even|still|solv\w+|no longer|not a|never|growing|increasing|more and more|before|earlier|in the past|nobody|need(s|ed)? no|no need)\b", re.I)


def claims(topic, said):
    """Which side a short spoken claim helps: "for", "against", or None if that is not clear. Wrong is worse than None here."""
    ours, rival, sign = subjects(topic)
    ours = ours - PEOPLE or ours  # "lonely children" says nothing about what is debated
    if sign < 0 and BAN.search(topic):
        said = canonical(said)  # "bullied on Instagram": Instagram is social media
    if re.search(r"\b(no|not any|not a single|without|never any|zero|n't any) (\w+ )?(proof|evidence|stud(y|ies)|data|research|survey)\b", said, re.I):
        return None  # "there is no proof that it helps" says the opposite of "it helps"
    said = re.sub(r"\b(because|since) (?!of\b)", ". ", re.sub(r"^\W*(but|and|so|well|no|yes|also)\b,?", "", said.strip(), flags=re.I), count=1)
    if re.search(r"\bonly (is |are |was )?(for|good for|helps?|benefits?|serves?|used by|suits?) (the )?(very )?(rich|wealthy|privileged|elite|few|cities|upper class)\b", said, re.I):
        said = re.sub(r"\bonly (is |are |was )?(for|good for|helps?|benefits?|serves?|used by|suits?) (the )?(very )?\w+( \w+)?", " bad", said, flags=re.I)
    said = re.sub(r"\b(wears?|worn|wore|breaks?|dies?|ages?|degrad\w+|discharg\w+|drain\w*|rust\w*|fail\w*|deteriorat\w+|depreciat\w+)( out| down| off)? (much |far |a lot |very |too )?(faster|sooner|quicker|earlier|quickly|fast|early)\b", "are bad", said, flags=re.I)
    if re.search(r"\b(government|state|country|centre|exchequer)\b[^.;]{0,20}\b(los\w+|earn\w*|gets?|collect\w*|miss\w*)\b[^.;]*\b(tax\w*|revenue|duty|money|income)\b", said, re.I):
        return None  # what the state earns says nothing about which is better
    if sign < 0 and BAN.search(topic):  # "they talk more when phones are gone"
        said = re.sub(r"\b(?:when|if|once|after|since|because|with|now that) ((?:\w+ ){1,4}?)(?:is|are|were|was|being) (?:gone|away|banned|forbidden|off|out of \w+|switched off|taken (?:away|off)|not (?:there|allowed|around|used)|locked (?:away|up)|removed|put away)\b",
                      lambda m: "after the ban" if set(words(m[1])) & ours else m[0], said, flags=re.I)
    said = re.sub(r"\b(kill|hang|hurt|harm|cut)(s|ed|ing|ting)? (himself|herself|themsel\w+)\b|\bt(ake|ook|akes|aking) (his|her|their) (own )?li(fe|ves)\b", "suicide", said, flags=re.I)
    said = re.sub(r"\b(filled|refuell?ed|charged|full|ready|done)( up)?( again)? (in|within) (just |only |about |under )?(\w+ )?(seconds|minutes)\b", "filled quickly", said, flags=re.I)
    for thing, missing in NEEDS:
        if bool(thing & ours) != bool(thing & rival) and missing.search(said) and not STILL_WORKS.search(said):
            return "against" if bool(thing & ours) == (sign > 0) else "for"
    votes, own = set(), {k for w in topic.split() for k in words(w)} & (GAINS | MINUS | PLUS)  # "online learning is slow": that it is about learning says nothing good
    if FORCE.search(topic):  # here freedom and duty decide, not whether the thing itself is good or bad
        if re.search(r"\b(nobody|no one|not|never|without|doesn't|isn't|don't)\b[^.;,]{0,25}\b(los\w+|tak\w+|violat\w+|remov\w+|restrict\w*|limit\w*|against|harm\w*|less)\b[^.;,]{0,25}\b(choice|freedom|liberty|rights?)\b|\bstill (choose|free|have (a|the) (choice|right))\b", said, re.I):
            return "for"
        free = re.search(r"\b(choice|freedom|liberty|free to|right not to|forc(e|es|ed|ing)|voluntar\w+|optional|against (my|our|the|their|his|her|people's) will|personal (decision|matter)|dictator\w*)\b", said, re.I)
        duty = re.search(r"\b(duty|duties|responsib\w+|obligations?|like (paying )?(a )?tax\w*|owe)\b|\bshould be (made )?(compulsory|mandatory|required)\b", said, re.I)
        if free or duty:
            if free and not duty and re.match(r"forc", free[0], re.I) and set(words(said)) & (PLUS - {"choice", "freedom"} - set(words("choice freedom"))):
                return None  # "forced voters will learn about politics"
            denied = re.search(r"\b(not|no|never|isn't|aren't|nothing|n't)\b[^.;,]{0,12}$", said[:(free or duty).start()], re.I)
            return None if free and duty or denied else "against" if free else "for"
    if re.search(r"\b(death penalty|capital punishment|executions?|hanging)\b", topic, re.I) and not re.search(r"\b(no|not|never|nobody|rare(ly)?|few|hardly|\w+n't)\b", said, re.I):
        fault = re.search(r"\b(innocent\w*|wrongful\w*|wrongly|by mistake|cannot be (undone|reversed)|cannot bring (him|her|them) back)\b", said, re.I)
        due = re.search(r"\b(deserv\w+ (to (die|hang)|to be (hanged|killed)|death|no mercy)|eye for an eye|should (be hanged|hang|die))\b", said, re.I)
        if bool(fault) != bool(due):
            return "for" if bool(fault) == (sign < 0) else "against"
    if sign < 0 and BAN.search(topic) and re.search(r"\b(hide|hiding|sneak\w*|smuggl\w+|ignore|get round|break) (\w+ ){0,2}(phones?|rules?|bans?|it|them)\b|\b(hard|difficult|impossible) to (enforce|control|check|police)\b", said, re.I):
        return "against"  # a ban that does not work
    if sign < 0 and BAN.search(topic) and ours & set(words("phone phones smartphone mobile")) and not re.search(r"\b(no|not|never|hardly|rarely|\w+n't)\b", said, re.I) and re.search(
            r"\bemergenc\w+\b|\b(reach|call|contact) (\w+ ){0,2}(parents?|child(ren)?|kids?|home|famil(y|ies)|mothers?|fathers?|sons?|daughters?)\b|\b(teach|guide|train|educate)\b[^.;]*\bhow to use\b|\buse (it|them|phones?|smartphones?) (well|wisely|properly|responsibly)\b", said, re.I):
        return "against"  # what a phone in school is good for
    if re.search(r"\b(teachers?|adults?|staff|parents|they|you|others|politicians|leaders?) ((also|still) )*(use|have|do|get|drive|smoke)\b.*\b(too|also|as well)\b|\b(teachers?|adults?|staff|parents|others|politicians|leaders?) (also|still) (use|have|do|get|drive|smoke)\b", said, re.I):
        return None  # "teachers use them too, so it is unfair" is about the rule, not about the thing
    if sign < 0 and BAN.search(topic) and set(words(said)) & HARMS and not re.search(r"\b(ban|bans|banned|banning|rule|law)\b", said, re.I):
        apart = re.search(r"\b(?:without|before|outside|even when there (?:is|was) no) (?:any |the |there (?:was|were) )?([^.;,]{2,30})", said, re.I)
        if apart and ours & set(words(apart[1])) or re.search(r"\bnot (?:only|just) (?:on|in|from|because of|through|with|by|at)\b|\b(?:also|too|as well|anyway|everywhere|offline|elsewhere)\W*$", said, re.I) and re.search(r"\b(happen\w*|exist\w*|there|was|were|is|are|get|gets|got)\b", said, re.I):
            return "against"  # "bullying happens in school too": then this is not the cause
    before = re.search(r"\b(were|was|are|is|liv\w+|manag\w+|surviv\w+|learn\w*|grew up|studied|worked|did|passed|succeed\w*)\b[^.;,]{0,40}\b(before|without) ([^.;,]{2,40})", said, re.I)
    if before and sign < 0 and ours & set(words(before[3])) and not re.search(r"\b(not|never|cannot|can't|unsafe|worse|hard|difficult|impossible|n't)\b", said, re.I):
        return "for"  # "children were safe before phones existed"
    no = re.search(r"\b(not|never|nobody|cannot|can't|\w+n't|hardly|without|fail\w*|(give|gave|given|giving) up|stopp?ed|abolish\w*|repeal\w*|scrapp?ed|lifted|dropped|ended|reversed|regret\w*|different|only if|if)\b", said, re.I)
    rule = BAN.search(topic) or FORCE.search(topic)
    if rule and re.match(r"(it|this|that|a ban|bans|(the|this|that|such a) (law|rule|ban|system|policy))\b[^.;,]{0,20}\b(works?|worked|succeeds?|succeeded|is a success)\b", said, re.I):
        return None if no else "for"
    if rule and rule.re.search(said) and re.match(r"(most|many|other|all|several|some|\d+)( other)? (countries|states|nations|places|schools|cities)\b", said, re.I):
        return None if no else "for"
    if rival and not no and re.search(r"\b(everyone|everybody|(most|many|more( and more)?) people) (is |are |has |have )?(now |already )?(buy\w*|us(e|es|ing)|switch\w*|mov(e|ing)|choos\w+|prefers?|wants?)\b|\bfuture\b", said, re.I):
        have = set(words(said))
        if bool(have & ours) != bool(have & rival):
            return "for" if have & ours else "against"
    for part in re.split(r"[.;!?]+\s*|,?\s+(?:and|so|but)\s+(?=\w+ \w+ \w+)", said):
        tokens = part.split()
        if not 2 <= len(tokens) <= 16:
            continue
        banned = bool(BAN.search(part)) and sign < 0
        head = set(words(re.split(r"\bthan\b|\bcompared\b", part)[0]))
        if not ours & head and not rival & head and not banned:
            continue
        score, flip = 0, 1
        for i, w in enumerate(tokens):
            key, falls = set(words(w)) - own, bool(re.search(r"\b(down|falling|falls?|fell|dropp\w+|drops?|declin\w+|decreas\w+|less|lower|nothing|badly|poorly|worse|slowly|very little)\b", " ".join(tokens[i + 1:i + 5]), re.I))
            if re.match(r"(not|no|never|cannot|can't|don't|doesn't|won't|isn't|aren't|without|nothing|hardly)\b", w, re.I) and not (banned and re.match("without", w, re.I)):
                flip, until = -1, i + 4
                continue
            if flip < 0 and i > until:
                flip = 1
            if re.match(r"enough\b", w, re.I) and flip < 0:
                score -= 1
            elif re.match(r"(poor|short|away|worse|worst|too)\b", w, re.I) and not re.search(r"\b(poor|short) (students?|children|people|pupils|kids|countr\w+|famil\w+|trips?)", part, re.I):
                score -= flip
            elif key & COSTS and not key & BAD and not (ours | rival) & set(words(" ".join(tokens[:4]))) and not banned:
                continue  # "it costs a lot to store them": not clear what costs
            elif re.match(r"(costs?|costing|price[ds]?)\b", w, re.I) and re.match(r"(only |just |about |around |roughly |less than |under |below )*(rs\b|₹|rupees?\b|one\b|two\b|three\b|\d)", " ".join(tokens[i + 1:i + 5]), re.I) and not re.search(r"\b(lakhs?|crores?|more|extra)\b", part, re.I):
                continue  # "costs one rupee per km": whether that is much depends on the other one
            elif key & MINUS and not (key & COSTS and key & PLUS):
                cured = falls or any(CURES.fullmatch(t.strip(",")) or re.fullmatch(r"against|limits?|restrict\w*", t, re.I) for t in tokens[max(0, i - 3):i])
                dear = key & COSTS and (re.match(r"cheap|affordable|sav|low", w, re.I))
                score += (1 if cured or dear else -1) * flip
            elif key & PLUS:
                fewer = falls or any(re.fullmatch(r"(less|fewer|lower|lowers?|reduc\w+|lose|loses|lost|hurts?|kills?|ruins?|destroys?|harms?|against|violat\w+|restrict\w*|limits?|takes?|attacks?|den(y|ies))", t.strip(","), re.I) for t in tokens[max(0, i - 3):i])
                score += (-1 if fewer else 1) * flip
        if not score:
            continue
        if rival:
            about = -1 if rival & head and not ours & head else 1 if ours & head else 0
        else:
            about = 1 if banned else sign
        if about:
            votes.add(score * about > 0)
    return None if len(votes) != 1 else "for" if votes.pop() else "against"


def shows(card, topic):
    """The point a finding makes, in a few words, to say before the finding itself. None if our own code cannot tell."""
    quote, against, ban = card["quote"], card["stance"] == "against", BAN.search(topic) and BAN.search(card["quote"])
    if FORCE.search(topic):
        down, up, force = bool(DOWN.search(quote)), bool(UP.search(quote) or JUMP.search(quote)), FORCE.search(quote)
        if GAINS & set(words(card["point"])) and up != down:
            if not force:
                falls = re.search(r"\b(fell|fall(s|ing|en)?|declin\w+|dropp\w+|drops?|shr[aiu]nk\w*)\b", quote, re.I)
                return "It already grows without force." if up and against else "Left to itself, it goes down." if falls and not against else None
            if ENDED.search(quote):
                return "Where it was ended, things got worse." if down and not against else None
            return "Where it is compulsory, it works." if up and not against and not NOTHING.search(quote) else None
        return "Even where it is compulsory, little changes." if against and force and (NOTHING.search(quote) or WEAK_LINK.search(quote)) else None
    if not ban:
        return None
    if against and re.search(r"\b(still|despite|reported using|ignor\w+|smuggl\w+|hid(e|es|den|ing)?|get round|not (widely )?complied|complian\w+)\b", quote, re.I):
        return "A ban is easy to ignore."
    if against and NOTHING.search(quote) and card.get("kind") == "measured":
        return "Where it was measured, little changed."
    have = set(words(card["point"]))
    down, up = bool(DOWN.search(card["point"])), bool(UP.search(card["point"]))
    if against and GAINS & have and down and not up:
        return "A ban can even make things worse."
    if not against and GAINS & have and up and not down:
        return "Bans do work."
    return None
