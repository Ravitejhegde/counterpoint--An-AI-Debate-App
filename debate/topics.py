"""Turns what somebody types or says as a topic into exact questions that can be answered with yes or no. Pure code, no AI."""
import re

QUESTION = re.compile(r"^(is|are|was|were|do|does|did|should|can|could|will|would|has|have|must)\b", re.I)
BETTER = r"(?:better|worse|safer|cheaper|cleaner|healthier|faster|stronger|easier|harder|smarter|greener|happier|more \w+|less \w+)"
# Names people type in small letters.
PROPER = {w.lower(): w for w in "India Indian Indians Hindi English Kannada Tamil Telugu Malayalam Marathi Bengali Urdu Sanskrit Diwali Holi Christmas TikTok WhatsApp Instagram Facebook YouTube Netflix Google ChatGPT Android iPhone AI UPI NEET JEE IIT IPL GST EV EVs "
          "BJP China Chinese Russia Pakistan America American USA UK Europe Kashmir Karnataka Kerala Maharashtra Bengaluru Bangalore Mumbai Delhi Chennai Hyderabad Hindu Hindus Muslim Muslims Christian Covid UCC BCCI ISRO NASA PUBG CCTV GM PhD MBA CBSE ICSE WFH TV Bihar Goa Gujarat Punjab Rajasthan Assam Odisha Haryana Telangana Kolkata Pune Mysuru Mysore Messi Ronaldo Kohli Dhoni Sachin Rohit Modi Gandhi Nehru Ambedkar Swiggy Zomato Uber Ola Amazon Flipkart Twitter Telegram Trump Congress Ramayana Mahabharata Bollywood Hollywood Ayurveda Java Python".split()}
DONE = {"ban": "banned", "stop": "stopped", "scrap": "scrapped", "cut": "cut", "end": "ended", "abolish": "abolished", "legalise": "legalised", "legalize": "legalised", "allow": "allowed", "prohibit": "banned", "outlaw": "banned", "close": "closed", "tax": "taxed", "remove": "removed",
        "reduce": "reduced", "increase": "increased", "raise": "raised", "lower": "lowered", "privatise": "privatised", "privatize": "privatised", "nationalise": "nationalised", "restrict": "restricted", "regulate": "regulated", "limit": "limited", "censor": "censored", "replace": "replaced"}
NOUNS = {"abolition": "abolished", "legalisation": "legalised", "legalization": "legalised", "privatisation": "privatised", "privatization": "privatised", "closure": "closed", "prohibition": "banned", "removal": "removed", "regulation": "regulated", "taxation": "taxed"}
VERBS = ("help|reduce|cause|improve|increase|make|harm|create|need|save|damage|affect|protect|encourage|deserve|benefit|prevent|promote|support|hurt|kill|solve|bring|give|destroy|weaken|strengthen|teach|threaten|spread|boost|ruin|divide|unite|waste|spoil|replace|work|lead|"
         "exploit|influence|steal|take|beat|matter|pay|have|get|use|sell|control|rule|fuel|earn|treat|target|favour|favor|ignore|force|shape|rob|cost|lose|win|depend|suffer|want|love|hate|respect|spend|become|remain|exist|fail|deter|undermine|distract")
# Said without an article or in the singular, as people type it.
AS_SAID = {"mobile": "mobile phones", "mobiles": "mobile phones", "mobile phone": "mobile phones", "phone": "phones", "smartphone": "smartphones", "computer": "computers", "video game": "video games", "exam": "exams", "zoo": "zoos", "car": "cars", "school uniform": "school uniforms", "uniform": "uniforms",
           "internet": "the internet", "death penalty": "the death penalty", "monarchy": "the monarchy", "government": "the government", "media": "the media", "police": "the police", "army": "the army", "caste system": "the caste system", "uniform civil code": "a uniform civil code", "voting age": "the voting age",
           "wfh": "working from home", "work from home": "working from home", "wfo": "working in an office", "work from office": "working in an office", "office work": "working in an office"}
COUNTED = re.compile(r"\b(job|degree|teacher|book|laptop|family|marriage|house|flat|city|village|school|college|university|policy|system|camera|tax|law)$", re.I)  # needs "a" in front of it
AFFECTED = re.compile(r"(jobs|employment|children|kids|students|teenagers|teens|youth|young people|women|farmers|society|(mental |public )?health|(the )?environment|education|studies|sleep|relationships|culture|democracy|privacy|the economy|economy|nature)$", re.I)
OLD = re.compile(r"\b(reservations?|quotas?|homework|exams?|examinations?|(school )?uniforms?|zoos?|dowry|caste system|tuitions?|grades?|marks|monarchy|death penalty|capital punishment)\b", re.I)  # these are abolished rather than banned
IDEAS = re.compile(r"\b(one nation,? one election|uniform civil code|basic income|(period|menstrual|paternity) leave|(four|4)[- ]day (work ?)?week|compulsory (voting|military service)|simultaneous elections|population control (law|bill)|prohibition|votes? at 16)\b", re.I)  # not there yet, so the question is whether to have them
PLACE = r"(?: (?:in|on|at|for|during|by|from|under|among|near) .+)?"


def _doing(verb):
    """rent -> renting, live -> living, cut -> cutting"""
    first, *rest = verb.split(" ", 1)
    low = first.lower()
    if low.endswith("ing"):
        done = low
    elif low.endswith("ie"):
        done = low[:-2] + "ying"
    elif low.endswith("e") and not low.endswith("ee") and low != "be":
        done = low[:-1] + "ing"
    elif re.fullmatch(r"[^aeiou]*[aeiou][bdglmnprt]", low):
        done = low + low[-1] + "ing"
    else:
        done = low + "ing"
    return " ".join([done, *rest])


def _many(thing):
    """True for a plural: judged by the word that carries the phrase, "zoos in cities" by "zoos"."""
    head = re.split(r" (?:in|on|at|for|of|from|by|with|to|during|under) ", thing.strip(), maxsplit=1)[0].split()[-1].lower()
    return " and " in f" {thing} " or head in ("people", "children", "women", "men", "police", "teachers", "we", "they", "you", "i") or bool(re.search(r"[^siu]s$", head)) and head not in ("news", "aids", "physics", "politics", "economics", "mathematics", "homeless") and not head.endswith("ics")


def _finish(text):
    """Names with capitals, one space, one question mark."""
    text = re.sub(r"\s+", " ", text).strip(" .?!,;:")
    text = re.sub(r"[A-Za-z]+", lambda m: PROPER.get(m[0].lower(), m[0]) if m[0].islower() else m[0], text)
    text = re.sub(r"^\w+(?=\s+[A-Z][a-z]+\b(?: |$))", lambda m: m[0], text)
    return text[:1].upper() + text[1:] + "?"


def _lower(thing):
    """The first word in small letters, unless it is a name: it now stands inside a sentence."""
    first = thing.split(" ")[0]
    return thing if sum(ch.isupper() for ch in first) > 1 or first.lower() in PROPER or not first[:1].isupper() or re.match(r"[A-Z]\w+ [A-Z]", thing) else thing[0].lower() + thing[1:]


def _said(thing, article=False):
    """As it is said in a sentence: "mobile" as "mobile phones", "death penalty" with its article."""
    thing = AS_SAID.get(thing.lower(), thing)
    if article and COUNTED.search(thing) and not re.match(r"(a|an|the|my|our|their|\w+ing)\b", thing, re.I):
        thing = ("an " if thing[0].lower() in "aeio" else "a ") + _lower(thing)
    return thing


def _whether(thing, where=""):
    """Good or bad on the whole?"""
    thing = _said(thing)
    return f"{'Do' if _many(thing) else 'Does'} {_lower(thing)}{where} do more good than harm"


def _pair(one, two):
    one, two = re.sub(r"^(?:the )?(?:better|best)[:,]? ", "", one).strip(" ,.:-"), two.strip(" ,.:-")
    if len(one.split()) == 1 and len(two.split()) > 1 and not re.match(r"(a|an|the|in|at|on)\b", two, re.I) and re.search(r"(al|ate|ment|line|lic|ric|rol|ged|int|ear|per|tal|nic|ove|vate|ern|ish|tional|ive|ial|ry|old|new)$", one, re.I) and not re.match(rf"{re.escape(one)}\b", two, re.I):
        noun = re.split(r" (?:in|on|at|for|of) ", two)[0].split()[1:]
        if len(two.split()) == 2 or noun:  # "online or offline exams": the first is about exams as well
            one = " ".join([one, *noun])
    if re.fullmatch(r"(?:the )?(?:office|offices)", two, re.I) and _said(one).startswith("working"):
        two = "working in an office"
    place = re.search(r" (?:in|for) (?:india|the .+|\w+)$", two, re.I) if not re.search(r" (?:in|for) ", one) and not re.search(r"\w+ing ", two) else None
    place, two = (place[0], two[:place.start()]) if place else ("", two)
    one, two = _said(one, article=True), _said(two, article=True)
    if two[0].isupper() and " " not in one:  # "Messi or Ronaldo": two names
        return f"Is {one} better than {two}{place}", f"Is {two} better than {one}{place}"
    verb = "Are" if _many(one) else "Is"
    return f"{verb} {_lower(one)} better than {_lower(two)}{place}", f"{'Are' if _many(two) else 'Is'} {_lower(two)} better than {_lower(one)}{place}"


def read_topic(typed):
    """(questions, sure): exact questions for what was typed, best first. `sure` is False if it was only a word or two, so that the question is our guess."""
    text = re.sub(r"\s+", " ", typed.replace("’", "'")).strip(" .?!\"“”'")
    text = re.sub(r"^(?:(?:let'?s|let us|i want to|i would like to|we should|we will|can we|please|topic|today'?s topic|the topic is|my topic is|question)\b[ :,-]*)*(?:(?:debate|discuss|argue|talk|discussion|speech|essay)\b(?: (?:about|on|over|whether|if))?[ :,-]+)?", "", text, flags=re.I) or text
    text = re.sub(r"^(?:do|don't|dont) (?:you|we|people) (?:really )?(?:think|feel|believe|agree)(?: that)? |^(?:i|we|some people|many people) (?:really )?(?:think|feel|believe|say)(?: that)? |^(?:why|how|whether|if) (?=\w+ \w+)", "", text, flags=re.I)
    if not text:
        return [], False
    sure = lambda *asked: ([_finish(q) for q in asked], True)  # noqa: E731
    text = re.sub(r"^(?:nobody|no one|no-one) (?=should|must|can|needs)", "people ", text, flags=re.I)  # which side is chosen next
    m = re.match(r"(?:the )?voting age (?:(?:to|of|at|from) )?(?:(?:be )?(?:lowered|reduced|raised) to )?(\d\d)$|votes? at (\d\d)$", text, re.I)
    if m:
        return sure(f"Should the voting age be {'lowered' if int(m[1] or m[2]) <= 18 else 'raised'} to {m[1] or m[2]}")
    # good or bad, on the whole
    m = re.match(r"(?:the )?(?:pros and cons|advantages and (?:the )?disadvantages|merits and demerits|benefits and (?:risks|harms|drawbacks)|good and bad(?: sides?)?|advantages|benefits|impacts?|effects?|influence) of (.+?)(?: (?:on|for|to) (.+))?$", text, re.I)
    if m:
        return sure(_whether(m[1]) + (f" for {m[2]}" if m[2] else ""))
    m = re.match(r"(?:(?:is|are|was|were) )?(.+?)[ ,:;–-]+(?:is |are )?(?:it |they )?(?:an? )?(?:good or (?:bad|evil|not)|bad or good|boon or (?:an? )?(?:bane|curse)|blessing or (?:an? )?curse|right or wrong|useful or (?:harmful|useless)|helpful or harmful|beneficial or harmful)(?: (?:for|to) (.+))?$", text, re.I)
    if m:
        return sure(_whether(m[1]) + (f" for {m[2]}" if m[2] else ""))
    # one thing against another
    m = re.match(r"is it (better|safer|cheaper|healthier|worse|wiser) (?:for \w+ )?to (.+?),? (?:than|or)(?: to)? (.+)$", text, re.I)
    if m:
        two = m[3]
        if re.match(r"(in|at|on|by|with|from|abroad|alone|online|offline|together|outside|inside|later|early)\b", two, re.I):
            two = f"{m[2].split()[0]} {two}"
        return sure(f"Is {_doing(m[2])} {m[1].lower()} than {_doing(two)}")
    plain = re.sub(r"^(?:which|what|who) (?:one )?(?:is|are) (?:the )?(?:better|best|good|more useful)(?: for \w+)?[,:;-]* |[,:;-]* (?:which|what|who) (?:one )?(?:is|are) (?:the )?(?:better|best|good|more useful)(?: for \w+)?$", "", text, flags=re.I)
    m = re.match(r"(?:should (?:we|people|i|you|students|children|india)|(?:do|should) (?:we|people|you) (?:prefer|choose)) (?:use|choose|prefer|have|take|eat|drink|buy|play|learn|study|adopt) (.+?) or (.+)$", plain, re.I)
    m = m or not QUESTION.match(plain) and re.match(r"(.+?),? (?:vs\.?|v/s|versus|or|against) (.+)$", plain, re.I)
    if m:
        return sure(*_pair(m[1], m[2]))
    m = re.match(rf"(?!(?:is|are|was|were|do|does)\b)(.+?) (?:(is|are|was|were) )?(not )?((?:much |far )?{BETTER} than .+)$", text, re.I)
    if m and not re.search(r"\b(should|must|can|could|will|would)\b", m[1], re.I) and not re.search(r"more (good|harm) than", text, re.I):
        name = re.search(r" than [A-Z]\w+$", m[4]) and " " not in m[1]  # "Messi is better than Ronaldo"
        return sure(f"{'Are' if _many(m[1]) else 'Is'} {m[1] if name else _lower(m[1])} {m[4]}")
    # a measure
    text = re.sub(r"\b(should|must|will|can)(?: not|n't)? (?=(?:banned|allowed|abolished|stopped|closed|legali[sz]ed|taxed|compulsory|mandatory|free|removed|reduced|increased|punished|restricted)\b)", lambda m: m[0] + "be ", text, flags=re.I)  # "phones should banned in schools"
    m = re.match(rf"(?:should |must |can |will )?(?:(?:we|india|the government|government|govt|the state|states|schools|colleges|parents) )?(?:should |must |has to |have to |needs? to )?make (.+?) (free|compulsory|mandatory|legal|illegal)({PLACE})$", text, re.I)
    if m:
        return sure(f"Should {_lower(m[1])} be {m[2].lower()}{m[3]}")
    if QUESTION.match(text):
        return sure(text)
    m = re.match(r"(?:the |a )?(\w+) of (?:the )?(.+)$", text, re.I)
    if m and m[1].lower() in NOUNS:
        thing, where = re.match(rf"(.+?)({PLACE})$", m[2]).groups()
        return sure(f"Should {_lower(thing)} be {NOUNS[m[1].lower()]}{where}")
    m = re.match(rf"(?:an? |the |total |complete |full |nationwide )*ban(?:ning)? (?:on |of )?(?:the )?(?!be\b|is\b|are\b)(.+?)({PLACE})$", text, re.I) or re.match(rf"(.+?) ban({PLACE})$", text, re.I)
    if m:
        return sure(f"Should {_lower(m[1])} be banned{m[2]}")
    m = re.match(rf"({'|'.join(DONE)})(?:ing)? (?:the )?(.+?)({PLACE})$", text, re.I)
    if m and not re.match(r"(is|are|should|was|on|of)\b", m[2], re.I):
        done = "banned" if m[1].lower() == "stop" and re.match(r"\w+ing\b", m[2]) else DONE[m[1].lower()]
        return sure(f"Should {_lower(m[2])} be {done}{m[3]}")
    # a statement
    m = re.match(r"(.{2,90}?) (should|must|cannot|can|could|will|would|has to|have to|needs? to|ought to|shouldn't|can't|won't|mustn't)(?: (?:not|never))? (.+)$", text, re.I)
    if m:
        modal = m[2].lower()
        helper = "Can" if modal.startswith("can") else "Will" if modal in ("will", "won't") else modal.capitalize() if modal in ("could", "would") else "Should"
        return sure(f"{helper} {_lower(_said(m[1]))} {m[3]}")
    m = re.match(r"(?!(?:it|there|this|that|here)\b)(.{2,70}?) (is|are|was|were|isn't|aren't)(?: (?:not|never))? (.+)$", text, re.I)
    if m:
        verb = "Was" if m[2].lower() == "was" else "Were" if m[2].lower() == "were" else "Are" if _many(m[1]) else "Is"
        return sure(f"{verb} {_lower(m[1] if m[1].lower() not in ('internet', 'death penalty', 'caste system') else _said(m[1]))} {m[3]}")
    m = re.match(r"(.{2,60}?) (?:do|does|did)(?: not|n't) (.+)$", text, re.I)
    if m:
        return sure(f"{'Do' if _many(m[1]) else 'Does'} {_lower(m[1])} {m[2]}")
    m = re.match(rf"(?!(?:how|what|who|when|where)\b)(.{{2,50}}?) ({VERBS}|has)(e?s)? (?!of\b|and\b|for\b|in\b|on\b)(.+)$", text, re.I)
    if m and (m[3] or m[2].lower() == "has" or _many(m[1])):
        verb = "have" if m[2].lower() == "has" else m[2].lower()
        return sure(f"{'Do' if _many(m[1]) and not m[3] and m[2].lower() != 'has' else 'Does'} {_lower(m[1])} {verb} {m[4]}")
    # only a name
    m = re.match(r"(?:the )?(.+?) and (.+)$", text, re.I)
    if m and AFFECTED.match(m[2]):  # "AI and jobs"
        return [_finish(f"{_whether(m[1])} for {m[2]}")], False
    thing, where = re.match(r"(.+?)((?: (?:in|on|at|during) .+)?)$", text, re.I).groups()
    thing = _said(thing)
    if re.search(r"\bcapital punishment|death penalty\b", thing, re.I):
        return [_finish(q) for q in (f"Should {_lower(thing)} be abolished{where}", f"Does {_lower(thing)} deter crime{where}")], False
    if IDEAS.search(thing) or re.search(r"\b(policy|bill|law|scheme|code)$", thing, re.I):
        return [_finish(q) for q in (f"Should {'India' if not where else 'we'} adopt {_lower(_said(thing, article=True))}{where}", _whether(thing, where))], False
    asks = [_whether(thing, where), f"Should {_lower(thing)} be {'abolished' if OLD.search(thing) else 'banned'}{where}"]
    return [_finish(q) for q in asks], False


def as_questions(typed):
    return read_topic(typed)[0]
