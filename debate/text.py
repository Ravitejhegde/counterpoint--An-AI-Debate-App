"""Small text helpers: words, sentences and numbers. No dependencies."""
import difflib
import html
import re
from pathlib import Path

from .names import canonical

STOP = set("""a an the and or but if so of to in on at by for from with without into onto over under than then that this
these those it its is are was were be been being am do does did done doing have has had having i you he she we they me him
her us them my your his our their as not no nor yes can could will would shall should may might must just very too also
about there here what which who whom whose when where why how all any both each few more most other some such only own same
s t don now ll re ve d m o y let's lets get got go going say says said tell think know really actually even still yet
because while during before after again once out up down off per via etc""".split())

# Different words an opponent may use for the same idea.
SYNONYMS = {
    "ev": "electric", "evs": "electric", "bev": "electric", "bevs": "electric", "gasoline": "petrol", "ice": "petrol", "engine": "petrol", "engines": "petrol",
    "car": "vehicle", "cars": "vehicle", "automobile": "vehicle", "automobiles": "vehicle",
    "pollution": "emission", "polluting": "emission", "pollute": "emission", "pollutes": "emission", "co2": "emission",
    "co2e": "emission", "carbon": "emission", "ghg": "emission", "greenhouse": "emission", "ghgs": "emission", "emit": "emission", "emits": "emission", "emitted": "emission",
    "run": "operating", "running": "operating", "runs": "operating", "operate": "operating",
    "smoke": "emission", "savings": "save", "saving": "save", "saves": "save", "saved": "save",
    "price": "cost", "prices": "cost", "pricey": "cost", "priced": "cost", "expensive": "cost", "expense": "cost",
    "costly": "cost", "costlier": "cost", "cheap": "cost", "cheaper": "cost", "afford": "cost", "affordable": "cost",
    "money": "cost", "buy": "purchase", "buying": "purchase", "upfront": "purchase", "bought": "purchase", "sticker": "purchase", "charger": "charge", "chargers": "charge", "charging": "charge", "children": "child", "kids": "child",
    "kid": "child", "teens": "teenager", "jobs": "employment", "job": "employment", "employ": "employment",
    "workers": "employment", "illness": "health", "disease": "health",
    "phone": "phone", "phones": "phone", "smartphone": "phone", "smartphones": "phone", "mobile": "phone", "mobiles": "phone", "cellphone": "phone", "cellphones": "phone",
    "pupil": "student", "pupils": "student", "marks": "score", "grades": "score", "scores": "score", "attainment": "score", "achievement": "score",
    "banned": "ban", "banning": "ban", "bans": "ban", "prohibit": "ban", "prohibited": "ban", "prohibiting": "ban", "prohibition": "ban",
    "underprivileged": "lowincome", "disadvantaged": "lowincome", "studying": "study", "studies": "study", "learning": "learn", "learned": "learn", "learnt": "learn",
}


# What one thing can do to another. "Will robots create more jobs than they destroy" compares two results, not two rivals.
ACTIONS = ("create|cause|bring|destroy|take|replace|make|lead to|produce|generate|kill|help|harm|hurt|improve|reduce|increase|deter|prevent|stop|save|protect|affect|damage|change|solve|need|use|adopt|encourage|support|promote|"
           "benefit|have|give|join|ban|abolish|introduce|lead|tax|subsidise|subsidize|privatise|privatize|build|open|close|host|leave|require|limit|restrict|end|start|continue|win|lose|beat|shape|control|influence|undermine|hinder|divide|provide|ruin|weaken|strengthen|invest in|spend|raise|lower|cut|build|teach|allow|accept|pay|legalise|legalize|boost|drive|threaten")
DOING = r"(?:creat|caus|bring|destroy|tak|replac|mak|lead|produc|kill|help|harm|hurt|improv|reduc|increas|damag|chang|ruin|weaken|strengthen|boost|driv|threaten|divid|isolat|spoil|shap|affect|undermin)ing|made|ruined|changed|improved|destroyed|caused|helped|harmed|killed|created|increased|reduced"


# Who acts in a question. "Should India adopt a four-day week" is about the week, not about India.
WHO = re.compile(r"^(?:the |our |all |indian |every )?(?:india|indians?|governments?|central government|state|states|countr(?:y|ies)|nations?|we|you|people|society|world|schools?|teachers?|parents?|children|kids|students|colleges|universities|compan(?:y|ies)|employers?|"
                 r"firms|businesses|workers|men|women|citizens|voters|everyone|everybody|adults|teenagers|teens|young people|humans?|humanity|police|courts|judges|parliament|politicians|cities|farmers|doctors|hospitals|consumers|users|families)$", re.I)


def passive(topic):
    """"Should the government ban online gaming?" is the same question as "Should online gaming be banned?"."""
    m = re.match(r"(should|must|can|could|will|would)\s+(.{2,40}?)\s+(ban|prohibit|abolish|outlaw|restrict|legalise|legalize|allow|tax|close|scrap|limit|regulate|stop|end)\s+(.+?)((?: in| for| by| under| during) .+)?$", topic.strip(" ?"), re.I)
    if not m or not WHO.match(m[2]) or m[3].lower() in ("stop", "end") and re.match(r"\w+ing\b", m[4]):
        return topic
    act = m[3].lower()
    done = act + ("d" if act.endswith("e") else "ned" if act == "ban" else "ped" if act == "scrap" else "ped" if act == "stop" else "ed")
    return f"{m[1]} {re.sub(r'^(the|a|an) ', '', m[4], flags=re.I)} be {done}{m[5] or ''}?"


def question(topic):
    """The parts of "Does X harm Y", "Should India adopt X" and "Should X be closed": who, what is done, and to what. None for other questions."""
    base = topic.strip(" ?")
    m = re.match(rf"(?:do|does|did|will|would|can|could|should|must|has|have|is|are|was|were)\s+(?P<thing>.{{2,60}}?)\s+(?:be \w+ing\s+|been \w+ing\s+)?(?P<act>{ACTIONS}|{DOING})\s+(?!be\b|been\b)(?P<rest>.+)$", base, re.I)
    m = m or re.match(r"(?:should|must|can|could|would|will)\s+(?P<thing>.+?)\s+(?P<act>be)\s+(?P<rest>.+)$", base, re.I)
    if not m or re.search(r"more (good|harm)\b", m["rest"], re.I) or re.search(r"\bmore (good|harm) than\b", base, re.I):
        return None
    strip = lambda t: re.sub(r"^(the|a|an|all|our|its|their)\s+", "", re.sub(r"\s+in (?:the )?[A-Z][\w ]*$", "", re.sub(r"\bthan\b.*", "", t)).strip(), flags=re.I)
    thing, rest = strip(m["thing"]), strip(m["rest"])
    return {"thing": thing, "act": m["act"].lower(), "rest": rest, "matter": rest if WHO.match(thing) and rest else thing}


def stem(word):
    word = SYNONYMS.get(word, word)
    for suffix, keep in (("ations", 4), ("ation", 4), ("ingly", 4), ("ments", 4), ("ment", 4), ("ings", 4), ("ing", 4),
                         ("ies", 3), ("ers", 4), ("ed", 4), ("er", 4), ("ly", 4), ("es", 4), ("s", 3)):
        if word.endswith(suffix) and len(word) - len(suffix) >= keep and not word.endswith("ss"):
            word = word[: -len(suffix)] + ("y" if suffix == "ies" else "")
            break
    return word[:-1] if len(word) > 4 and word.endswith("e") else word


def words(text):
    """Content words, stemmed, in order."""
    text = canonical(re.sub(r"\[E\d+\]", " ", text))
    text = re.sub(r"\be-(?=[a-z]{3})", "e", text)  # an e-book is no book, and an e-bike no bike
    text = re.sub(r"\bnoise pollution\b", "noise", text)
    text = re.sub(r"\b(?:battery|all|fully|pure)[- ]electric\b", "electric", text)  # the kind of car, not its battery
    text = re.sub(r"\b(on the books|by the book|in the long run|at the end of the day|on the other hand|in the first place)\b", " ", text)  # sayings, which are not about books, days or hands
    text = re.sub(r"\bmobile (network|operator|provider|company|firm|carrier|plan)", r"\1", text)  # a company, not a phone
    text = re.sub(r"\b(classrooms?|lessons?|in class|during class)\b", "classroom", text)
    text = re.sub(r"\b(poor(er|est)?|low[- ]income) (?=(and \w+ )?(students?|pupils|child|kids|famil|people|household|countr|farmer|women|girls|patients|areas?|villages?))", "lowincome ", text)
    return [stem(w) for w in re.findall(r"[a-z][a-z0-9]*", text) if w not in STOP and len(w) > 1]


LIGATURES = str.maketrans({"\ufb00": "ff", "\ufb01": "fi", "\ufb02": "fl", "\ufb03": "ffi", "\ufb04": "ffl", "\u00a0": " ", "\u2009": " ", "\u202f": " ",
                           "\u00ad": None, "\u200b": None, "\ufeff": None, "\u2212": "-"})


PIECES = "ple|ples|tion|tions|ation|ations|sion|sions|ment|ments|ing|ings|ity|ities|ness|able|ible|ably|ibly|ance|ence|ous|ive|ives|ical|ally|ture|tures|ists?|isms?|ers?|ed|est"  # never words of their own


def clean(text):
    """Undo what web pages and PDF files do to sentences: HTML codes, joined letters, footnote marks and split decimals."""
    text = re.sub("\u00ad\\s*", "", re.sub(r"</?(sup|sub|em|strong|i|b|u|s|mark|small|font|span|a)\b[^>]*>", "", html.unescape(text))).translate(LIGATURES)  # a soft hyphen marks a word cut at the end of a printed line
    text = re.sub(r"\s?\[\\?\[?\d{1,3}\\?\]?\]\([^)\s]*\)|\s?\[\\\[\d{1,3}\\\]\]|\s?\\\[\d{1,3}\\\]", "", text)  # "[\[5\]](#_ftn5)"
    text = re.sub(r"(?<=[a-z]{3}) \d{1,3}(\.\d+)?(?=(U\.S\.|U\.K\.|[A-Z][a-z]+ (v\.|Law|Code|Rev\.)))[^.]{0,3}\.[^ ]{0,3}", ".", text)  # "race 0.11U.S. Government ..."
    text = re.sub(r"(?<=[a-z]{3}[.!?][’'”\"])(?=[A-Z][a-z]* [a-z])", " ", text)  # "imprisonment.'A recent study"
    text = re.sub(r"(?:(?<=^)|(?<=[.!?] ))\d{1,3}(?:, ?\d{1,3})+ (?=[A-Z][a-z]+ [a-z])", "", text)  # "68, 72 Small studies have shown"
    text = re.sub(r"(?<![\w?])\?(?=\d[\d,.]* ?(?:crore|lakh|per |/|billion|million))", "₹", text)  # the sign for rupees, lost on the way
    text = re.sub(r"(?<![\d.])0\.\s+(?=\d)", "0.", text)                              # "0. 9" is always 0.9
    text = re.sub(r"(?<=[a-z]{2}[.!?”\"])\d{1,3}([-–,]\s?\d{1,3})*\.?(?=\s+[A-Z“\"(]|\s*$)", "", text)     # "students.12 Similarly", "tanked.14-18."
    text = re.sub(r"(?<=[a-z]{3}),\d{1,2}(,\s?\d{1,2})+(?=\s[a-z])", "", text)            # "learn material,2,4,5 in the pace"
    text = re.sub(r"(?<=[a-z]{3},)\d{1,2}(?=\s(and|or|but|which|while|as|in|with)\b)", "", text)  # "learn material,2 and"
    text = re.sub(r"(?<=[a-z)%]\.)\d{1,3}\s*(?=[A-Z][a-z]|[A-Z] )", " ", text)           # "by 40%.3University", "30%.10 One study"
    text = re.sub(r"(?<=\d{4}\))\d{1,2}(?=\s)|(?<=[a-z]{3}ly)\s\d{1,2}(?=\.(\s|$))", "", text)  # "(1992)1 conclude", "deliberately 2."
    text = re.sub(r"(?<=[a-z ])\.(?=\d)", lambda m: " 0." if text[m.start() - 1] != " " else "0.", text)  # "1.25 and.79" and "rose .79"
    text = re.sub(r"\bmodem (?=(?!router|connection|speed|cable|pool)[a-z]|[A-Z])", "modern ", text)  # "modem Chinese law": letters read wrongly from an old print
    text = re.sub(r"\s+\.(?=[a-z]{2,}\s)", " ", text)                                    # "the level .of enforcement"
    text = re.sub(rf"\b([a-z]{{2,}})-({PIECES})\b", r"\1\2", text)                      # "exam-ple", cut at the end of a printed line
    return re.sub(r"(?<=[a-z]{4})(?<!covid)\d{1,2}(?=[\s,;:.)])", "", text)            # "a review13 found"


# The headline of a page that runs into its first sentence: "Senate Approves Abolition Bill 21 to 16 After hours of debate, the Senate ...".
_TITLE_WORD = r"(?:[–—-]|[A-Z][\w’'&-]*|\d[\d,.%]*|to|of|the|for|and|in|on|a|an|with|from|by|at|as|vs)"
HEADLINE = re.compile(rf"^((?:{_TITLE_WORD}\s+){{5,24}}?)(?=(?:After|In|The|A|An|On|When|For|This|These|According|As|While|Researchers|Students|Teachers|Most|It|We)\s+(?:[a-z][\w’'-]*|\d+|[A-Z][\w’'-]+,? [a-z]+)[\s,])")
ALL_TITLE = re.compile(rf"^(?:{_TITLE_WORD}[:,|–—-]?\s*)+[.!?]?$")


def is_headline(text):
    return bool(ALL_TITLE.match(text)) and len(re.findall(r"\b[A-Z][a-z]", text)) >= 5


def sentences(text):
    text = re.sub(r"\s+", " ", text).strip()
    if not text:
        return []
    marked = re.sub(r"\b(Rs|Dr|Mr|Ms|Mrs|St|vs|approx|e\.g|i\.e|U\.S|U\.K|U\.N|Inc|Ltd|Jr|Prof|Fig|est|al|cf|pp|v(?=\. [A-Z])|Vol|Eq|Dept|Univ|No(?=\. ?\d))\.", r"\1<dot>", text)
    marked = re.sub(r"(?<=[a-z]{4}[.!?]) (?=[a-z]{3,} [a-z]+ (?:of|in|for|on|to|is|are|was|were)\b)(?<!approx\. )(?<!incl\. )(?<!dept\. )(?<!govt\. )(?<!spec\. )(?<!resp\. )", "  <low>", marked)  # a careless page: "... interactive. major disadvantages of ..."
    parts = re.split(r"(?:(?<=[.!?])|(?<=[.!?][”\"’']))((?:\s*\[E\d+\])*)\s+(?=<low>|[\"'“(₹$]?[A-Z0-9₹$])", marked)
    out = []
    for i in range(0, len(parts), 2):
        tail = parts[i + 1] if i + 1 < len(parts) else ""
        piece = (parts[i] + tail).replace("<dot>", ".").replace("<low>", "").strip()
        title = HEADLINE.match(piece)
        if title and is_headline(title[1].strip()):
            out.append(title[1].strip())
            piece = piece[title.end():]
        if piece:
            out.append(piece)
    return out


SCALE = {"thousand": 1e3, "lakh": 1e5, "lakhs": 1e5, "million": 1e6, "mn": 1e6, "crore": 1e7, "crores": 1e7,
         "billion": 1e9, "bn": 1e9, "trillion": 1e12}
NUMBER_WORDS = {w: float(i) for i, w in enumerate(
    "zero one two three four five six seven eight nine ten eleven twelve".split())}
NUMBER_WORDS.update({"twenty": 20.0, "thirty": 30.0, "forty": 40.0, "fifty": 50.0, "sixty": 60.0, "seventy": 70.0,
                     "eighty": 80.0, "ninety": 90.0, "half": 50.0, "double": 2.0, "twice": 2.0, "triple": 3.0})


def numbers(text):
    """Values stated in the text. '1.32 million' gives 1320000. Percentages are kept apart from plain numbers."""
    text = re.sub(r"\[E\d+\]", " ", text).lower()
    text = re.sub(r"\bco2e?\b|\bpm ?2\.5\b|\bpm ?10\b|\bcovid-19\b", " ", text)
    found = set()
    for m in re.finditer(r"(?<![a-z\d.])(\d[\d,]*(?:\.\d+)?)\s*(%|per ?cent|percent)?(?:\s*(?:-|–|to)\s*\d[\d,.]*\s*(%|per ?cent))?"
                         r"\s*(thousand|lakhs?|million|mn|crores?|billion|bn|trillion)?(?![a-z])", text):
        value = float(m.group(1).replace(",", "").rstrip(".") or 0)
        if m.group(4):
            value *= SCALE[m.group(4)]
        found.add(("%" if m.group(2) or m.group(3) else "", round(value, 4)))
    for m in re.finditer(r"(?:-|–|\bto\b)\s*(\d[\d,]*(?:\.\d+)?)\s*(%|per ?cent)", text):
        found.add(("%", float(m.group(1).replace(",", ""))))
    return found


def number_words(text):
    """Counts written as words. 'one' is left out because it is rarely a count in speech."""
    return {NUMBER_WORDS[w] for w in re.findall(r"[a-z]+", text.lower()) if w in NUMBER_WORDS and w not in ("one", "zero")}


COIN = r"(?:₹|\brs\.? ?|\binr ?|\$|€|£)"
VALUE = r"(?:\d[\d,]*(?:\.\d+)?|\b(?:" + "|".join(w for w in NUMBER_WORDS if w not in ("zero", "one", "half", "double", "twice", "triple")) + r")\b)"
MEASURE = re.compile(rf"(?<![\w.])(?P<coin>{COIN})?\s?(?P<low>{VALUE})(?:\s?(?:-|–|\bto\b)\s?{COIN}?\s?(?P<high>{VALUE}))?\s?(?P<share>%|per ?cent\b)?\s?(?P<scale>\b(?:{'|'.join(SCALE)})\b)?"
                     r"[\s-]?(?P<unit>\b(?:rupees?|rs|dollars?|euros?|pounds?|kms?|kilomet(?:er|re)s?|minutes?|mins?|hours?|hrs?|days?|weeks?|months?|years?|yrs?|tonnes?|tons?|kg|kilos?)\b)?"
                     r"(?:\s?(?:/|\bper\b|\ba\b|\ban\b|\bevery\b|\beach\b)\s?(?P<per>(?:km|kilomet(?:er|re)|litre|liter|unit|kwh|month|year|annum|day|week|hour|kilo|kg)\b))?")
UNITS = {"rupee": ("money", 1), "rs": ("money", 1), "dollar": ("money", 1), "euro": ("money", 1), "pound": ("money", 1), "km": ("km", 1), "kilometer": ("km", 1), "kilometre": ("km", 1), "minute": ("minutes", 1), "min": ("minutes", 1),
         "hour": ("minutes", 60), "hr": ("minutes", 60), "day": ("days", 1), "week": ("days", 7), "month": ("months", 1), "year": ("months", 12), "yr": ("months", 12), "tonne": ("kg", 1000), "ton": ("kg", 1000), "kg": ("kg", 1), "kilo": ("kg", 1)}
UNIT_WORDS = {stem(w) for w in [*UNITS, *(u + "s" for u in UNITS), *SCALE, *NUMBER_WORDS, "percent", "percentage", "around", "about", "nearly", "almost", "only"]}


def measures(text):
    """The figures of a text with what they measure, as (unit, lowest, highest): "₹4–₹8 lakh" is ("money", 400000, 800000) and "Rs 7 per km" ("money/km", 7, 7)."""
    text = re.sub(r"\[E\d+\]|\bco2e?\b|\bpm ?2\.5\b|\bpm ?10\b|\bcovid-19\b", " ", text.lower())
    text = re.sub(rf"\bbetween ({COIN}?\s?{VALUE}[^,;.]{{0,12}}?) and (?={COIN}?\s?{VALUE})", r"\1 to ", text)
    out = [("%", 50.0, 50.0)] if re.search(r"\bhalf (?:of |the |their |its |as )", text) else []
    for m in MEASURE.finditer(text):
        low, high = (NUMBER_WORDS[x] if x in NUMBER_WORDS else float(x.replace(",", "").rstrip(".")) for x in (m["low"], m["high"] or m["low"]))
        unit, times = UNITS.get((m["unit"] or "").rstrip("s") or ("rs" if m["unit"] else ""), ("", 1)) if m["unit"] != "rs" else ("money", 1)
        times *= SCALE.get(m["scale"], 1)
        unit = "%" if m["share"] else "money" if m["coin"] else unit or ("money" if m["scale"] and re.search(r"\b(cost|pric|pay|paid|sav|spend|spent|cheap|expens|worth|salar|earn|fee|tax)", text) else "")
        if not unit and 1900 <= low <= 2100:
            continue  # a year
        out.append((unit + (f"/{m['per'].replace('kilometer', 'km').replace('kilometre', 'km').replace('annum', 'year')}" if m["per"] and unit in ("money", "km", "kg") else ""), min(low, high) * times, max(low, high) * times))
    return out


def has_figure(text):
    """True if the text gives a real figure, not only a year."""
    text = re.sub(r"\b(ages?|aged|grades?|class(es)?|years?|k) ?-?\d+(( ?(-|–|to|and|or|,) ?\d+)+)?( year)?|\b\d+(-|–| to )?\d*[- ]years?[- ]olds?\b", " ", text, flags=re.I)  # "ages 8 to 12" measures nothing
    text = re.sub(r"\b(articles?|sections?|clauses?|schedule|chapter|form|table|figure|rule|phase|part|no\.|page|amendment|covid)[ -]\d+\w*(\(\w+\))*|\b\d+(st|nd|rd|th)\b|\([^()]*\b(19|20)\d\d[^()]*\)", " ", text, flags=re.I)  # nor do the numbers of laws, ranks and citations
    return any(not (kind == "" and 1900 <= value <= 2100) for kind, value in numbers(text))


COMMON = frozenset((Path(__file__).parent / "common.txt").read_text(encoding="utf-8").split())  # words of five letters and more that were spoken in 108 real debates


def fix_spelling(text, vocabulary, topic=()):
    """Correct likely typos ("polution", "engin") to words we know, and words a microphone misheard ("band") to the topic's own ("ban").
    Known words, common words and short words are left alone: "engineers" is not a misspelt "engines"."""
    known = vocabulary | set(SYNONYMS) | STOP
    known_stems = {stem(w) for w in known}
    by_letter = {}
    for w in known:
        if len(w) > 4:
            by_letter.setdefault(w[0], []).append(w)

    def fix(match):
        word = match.group(0).lower()
        if len(word) > 3 and word not in known and stem(word) not in known_stems:
            near = difflib.get_close_matches(word, [w for w in topic if w[0] == word[0] and (word not in COMMON or abs(len(w) - len(word)) < 2)], 1, 0.85)
            if near:
                return near[0]
        if len(word) < 5 or word in known or word in COMMON or stem(word) in known_stems:
            return match.group(0)
        near = difflib.get_close_matches(word, by_letter.get(word[0], ()), 1, 0.86)
        return near[0] if near else match.group(0)

    return re.sub(r"[A-Za-z]+", fix, text)


def speakable(text):
    """The sentence as a person would say it aloud: no source ids, and symbols as words."""
    text = re.sub(r"\s*\[E\d+\]", "", text)
    text = re.sub(r"[“”\"]", "", text)
    text = re.sub(r"(?<=[A-Za-z])–(?=[A-Za-z])", "-", text)  # "parent–child" is no pause
    text = re.sub(r"(?<!\.)([.!?])['’]?\.(?=\s|$)", r"\1", text)  # a quotation that brought its own full stop
    text = re.sub(r"(?<=\d)\s?%(?=\s*[-–—]\s*\d[\d.,]*\s?%)", "", text)  # "33%-55%"
    text = re.sub(r"(?<=\d)\s?°\s?[CF]?(?=\s*[-–—]\s*\d)", "", text)
    text = re.sub(r"(?<=\d)\s*[-–—]\s*(?=[₹$]?\d)", " to ", text)
    text = re.sub(r"\b(\d[\d,.]*)(\s?%|\s?percent)?\+(?=[\s.,;)]|$)", r"more than \1\2", text)
    text = re.sub(r"(\bto )[₹$]", r"\1", text) if re.search(r"[₹$][\d.,]+ to [₹$]", text) else text
    amount = r"([\d,]+(?:\.\d+)?(?: to [\d,]+(?:\.\d+)?)?(?:\s*(?:lakh|crore|thousand|million|billion|trillion)\b)?)"
    text = re.sub(r"(?:₹|\bRs\.?)\s*" + amount, r"\1 rupees", text)
    text = re.sub(r"\$\s*" + amount, r"\1 dollars", text)
    text = re.sub(r"\b(between \d[\d,.]*) to (?=\d)", r"\1 and ", text)
    text = re.sub(r"(?<![\d:])(\d{1,3}):1\b(?!:)", r"\1 to 1", text)
    text = re.sub(r"(\d)\.00\b", r"\1", text)
    text = re.sub(r"(\d\.\d)0\b", r"\1", text)
    for pattern, spoken in ((r"\bkm/h\b", "kilometres per hour"), (r"/\s*(litre|liter|km|kWh|unit|hour|week|year|month|day)\b", r" per \1"), (r"\bkm\b", "kilometres"), (r"per kilometres", "per kilometre"),
                            (r"\bper kWh\b", "per kilowatt hour"), (r"\bkWh\b", "kilowatt hours"), (r"\s?°\s?C\b|\s?°(?!\s?F)", " degrees"), (r"\s?°\s?F\b", " degrees Fahrenheit"), (r"\bCO[2₂]e?(?!\w)", "C O 2"), (r"(\d)x\b", r"\1 times"), (r"(\d)\s*pc\b", r"\1 percent"),
                            (r"%", " percent"), (r"\bv/s\b|\bvs\b\.?", "against"), (r"&", " and "), (r"\s*[—–]\s*", ", "), (r"\s*\([A-Z]{2,6}s?\)", "")):
        text = re.sub(pattern, spoken, text)
    return re.sub(r"\s+", " ", text).strip()
