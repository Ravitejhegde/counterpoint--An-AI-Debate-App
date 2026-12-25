"""Works out why the opponent says something: the reason they give, what they care about, and the kind of argument it is. Pure code, no AI."""
import re

from .sides import rivals
from .text import words

# What an argument appeals to. The same value can then be used against it.
VALUES = {
    "money": "cost save money price tax salary income loan debt profit loss budget fee subsidy resale depreciate afford wage economy economic rupee lakh crore expense purchase bill",
    "safety": "safe safety danger dangerous risk accident fire crash injury death crime attack explode burn protect",
    "health": "health disease hospital doctor illness cancer asthma lung sleep stress mental medicine obesity depression anxiety happiness happy wellbeing mood loneliness lonely",
    "the environment": "emission climate environment coal pollution green clean waste recycle forest water renewable solar warming planet nature",
    "fairness": "fair unfair equal equality poor rich discrimination privilege access caste gender minority",
    "justice": "justice revenge deserve guilty guilt innocent convict conviction wrongful wrongfully court judge trial verdict punish punishment",
    "freedom": "freedom free liberty rights privacy ban force choice censorship surveillance speech",
    "jobs": "job employment industry factory unemployment labour skill",
    "good work": "productivity productive output performance efficient efficiency",
    "convenience": "wait queue easy convenient charge charging range distance speed quick slow available station",
    "learning": "school learn education exam marks classroom class lesson reading attention focus concentrate concentration homework university grade score attainment academic",
    "the country's interest": "import export security border defence foreign nation national independence oil",
}
VALUES = {name: set(words(text)) for name, text in VALUES.items()}

# Who is spoken of ("students", "workers") is not what somebody cares about, so those words are not in the list.

# The same goal, shared by both sides. A debater who grants the goal can attack the way to it.
GOALS = {
    "money": "We both want to save money", "safety": "We both want people to be safe", "health": "We both care about health", "the environment": "We both want cleaner air",
    "fairness": "We both want this to be fair", "justice": "We both want justice", "freedom": "We both care about freedom", "jobs": "We both want people to have jobs", "convenience": "We both want something practical",
    "good work": "We both want the work to be done well", "learning": "We both want students to learn", "the country's interest": "We both want what is good for the country",
}

KINDS = (  # checked in this order
    ("causation", r"\b(correlation|causation|causality|cause and effect|reverse cause|other way (a)?round|not the other way|which (one )?came first|(just|only|mere(ly)?|a) (a )?coincidence)\b"),
    ("practical", r"^\W*((but|and|so|then|ok|well),? )*how (will|would|can|could|do|does|are|is) (you|we|they|the \w+|a \w+|schools?|teachers?|parents?|police|anyone|somebody|it)\b|^\W*((but|and|so|then|ok|well),? )*what (will|would) (you|we|they|the \w+) do (with|about|to|if|when)\b"),
    ("analogy", r"(?<!\bi )\b(can|may|could) (\w+ ){1,8}but (not|can'?t|cannot|never)\b|\b(we|they|you|parents|india|the (law|society|government)) (already |also )?(do not|don't|never|cannot|can't) (allow|let|permit|give|sell)\b.*\bwhy\b|\b(then|also) (we should |you should |they should )?(also )?ban (?!on\b)\w+( \w+)?( also| too| as well)?\W*$|\bwhy not (also |then |just )*(?!you\b)\w+|\bjust like\b|\bthe same (as|way)\b|\bsimilar to\b|\b(is|are) (also|already) (compulsory|banned|allowed|legal|illegal)\b|\b(we|they|you) (don't|do not|did not|didn't) ban\b"),
    ("anecdote", r"\b(my (own )?((electric|petrol|diesel|new|old|first|second[- ]?hand) )*(ev|e-?bike|scooter|scooty|vehicle|friend|brother|sister|father|mother|uncle|aunt|neighbou?r|cousin|family|grand(father|mother|pa|ma)|son|daughter|wife|husband|boss(?! (can ?not|can ?n[’']?t|does ?n[’']?t|do ?n[’']?t|does not|will not|won[’']?t|never))|colleague|teacher|car|bike|phone|experience)|i (have|had|own|bought|saw|drive|drove|used|tried|save|spend|spent|earn|earned|waste|wasted|lost|get up|work|studied|live|travel|passed|failed)|when i (work|study|travel|go|went|was|am|use|used|vote|voted|drive)|in my (experience|village|city))\b"),
    ("sales", r"\b(sales|demand)( of (\w+ ){1,3}| for (\w+ ){1,3}| )(is |are |has |have |had )?(been |also |now |still )?(go(es|ing|ne)? |on the )?(up|down|fall\w*|fell|ris(e|es|ing|en)|rose|drop\w*|declin\w*|grow\w*|grew|increas\w*|decreas\w*|slow\w*|crash\w*|collaps\w*|low|high)\b"),
    ("popularity", r"(?<!if )(?<!that )\bevery(one|body)\b (already |now |else |here |around \w+ |today )?(is|are|was|were|uses?|used|using|does|did|says?|said|knows?|thinks?|believes?|likes?|loves?|wants?|wanted|supports?|prefers?|agrees?|buys?|bought|goes|went|watch\w*|play\w*|drives?|works?|worked|studied|smokes?|drinks?|accepts?)\b|\b(most (people|countries|states|schools|parents|teachers|students|doctors)|many (people|countries|states|schools)|so many|(sells?|sold|selling|buys?|buying) (very |so |too )?(many|more|a lot|well|like)|best[- ]?sell\w+|sales (are|have|keep) (up|rising|growing|good|high|increas\w+|doubled|grown|going up)|(very |so |more |most )popular|people (say|think|believe|prefer|buy|want|like)|the majority|(the )?(whole|entire) (country|nation|world|village|city|society) (want\w*|support\w*|demand\w*|agree\w*|know\w*|say\w*|believ\w*)|so many (people|countries)|all (countries|experts) (are|have))\b"
     r"|\b(most|many|(the |a )?(vast |great )?majority of|nearly all|almost all|all|\d+ ?(%|per ?cent) of)( of)?( the| our)? (\w+ ){0,2}\w+s (also |really |now |still |do not |don[’']?t |did not |didn[’']?t )*(want|support|like|believe|think|agree|accept|oppose|prefer|demand|favou?r|need|are (against|in favou?r|for|with))\b"),
    ("authority", r"\b(elon musk|bill gates|zuckerberg|ambani|adani|modi|gandhi|ambedkar|einstein|kalam|nehru|trump|obama|google|amazon|apple|microsoft|tesla|infosys|tcs|wipro|jp ?morgan)\b(?!['’]s (study|report))|\b((law|election|planning|human rights) commission|supreme court|high court|committee|parliament|united nations|unicef|unesco|world bank|niti aayog)\b[^.;]{0,20}\b(said|says|reject\w*|oppos\w*|recommend\w*|warn\w*|against|support\w*|advis\w*)\b|\b(experts?|scientists?|doctors?|researchers?|stud(y|ies)|the government|reports?) (say|says|said|show|shows|prove|proves|agree|believe|think|found)\b"),
    ("prediction", r"\b(will (be|become|get|have|improve|fall|rise|replace|happen)|in (the )?(near )?future|the future (is|belongs|will)|soon|one day|by 20[2-9]\d|going to)\b"),
    ("tradition", r"\b(always (been|had|done|used)|for (many |hundreds of |generations|centuries)|traditional(ly)?|since (long|ages|childhood))\b"),
    ("principle", r"^(?!.*\b(because|since)\b)(?!.*\bshould (not )?be (banned|allowed|legal|made|stopped)\b).*\b(should|ought to|must|needs? to|have to|has to|rights?|freedom|duty|responsib\w+|job of|unfair|fair|deserves?|trust|let (them|people|us|children)|undemocratic|unjust|immoral|dictator\w*|against (the )?(democracy|freedom|constitution|human rights))\b"),
    ("cause", r"\b(because|since|so|therefore|that'?s why|leads? to|causes?|results? in|due to)\b"),
)
KINDS = [(name, re.compile(pattern, re.I)) for name, pattern in KINDS]
FLIP = {"i": "you", "my": "your", "me": "you", "mine": "yours", "we": "you", "our": "your", "you": "I", "your": "my", "am": "are"}

# What is weak about each kind of argument. Logic only, so none of these needs a source. Each wording is used once in a debate.
WEAKNESS = {
    "anecdote": ("That is one experience. It does not show what happens to most people.", "One story is not proof for everyone."),
    "sales": ("How many are sold does not show which one is better.", "Sales go up and down. That does not make the thing itself better or worse."),
    "popularity": ("That many do it or believe it does not make it right.", "Being popular is not the same as being right."),
    "authority": ("Which study, and what did it measure?", "A name is not a proof. What did they find?"),
    "prediction": ("That is about the future. The question is what holds today.", "Maybe one day. We are talking about now."),
    "expectation": ("That is what you expect, not what was found.", "You expect that, but has it been shown?"),
    "tradition": ("Doing it for years does not make it the better choice.",),
    "analogy": ("Those are two different things. One does not prove the other.", "That is a comparison, not a proof."),
    "practical": ("That is a problem to solve, not a reason to give up.", "That is a question of how, not of whether.", "First we decide if it is right. Then we can talk about how."),
    "elsewhere": ("What is right for {there} need not be right {here}.", "What works in {there} need not work {here}."),
}
INSTEAD = {  # how to go on from there to our own evidence
    "authority": "Here is mine.", "prediction": "What we know today is this.", "expectation": "Here is what was found.", "practical": "And this is why it is worth doing.",
}


def values_in(text, ignore=()):
    """What a text appeals to, strongest first. The topic's own words are left out, because they say nothing about the speaker."""
    text = re.sub(r"\b(like|as) (paying |a |the |your |our )*(tax\w*|jury (duty|service)|a seat ?belts?|helmets?|seat ?belts?)\b", " ", text, flags=re.I)  # a comparison, not what they care about
    text = re.sub(r"\b(co-?)?(workers?|employees?|employers?|learners?|earners?)\b", " ", text, flags=re.I)  # who it is about is not what they care about
    text = re.sub(r"\b(the|their|your|our|his|her|a|parents'?) job (of|to)\b", "duty of", text, flags=re.I)  # "it is the job of parents" is not about employment
    text = re.sub(r"\b(is|are|was|not) (not |only |also )?(the |their |your |our |his |her |a |my )?(\w+['’]?s?['’]? )?job\b", "duty", text, flags=re.I)
    found = [w for w in words(text) if w not in ignore]
    scores = {name: sum(w in lexicon for w in found) for name, lexicon in VALUES.items()}
    return [name for name, score in sorted(scores.items(), key=lambda x: -x[1]) if score]


SHORT = (("that is", "that's"), ("it is", "it's"), ("what is", "what's"), ("here is", "here's"), ("there is", "there's"), ("let us", "let's"), ("we are", "we're"), ("you are", "you're"), ("do not", "don't"),
         ("does not", "doesn't"), ("did not", "didn't"), ("cannot", "can't"), ("is not", "isn't"), ("are not", "aren't"), ("have not", "haven't"), ("has not", "hasn't"), ("will not", "won't"), ("would not", "wouldn't"))


def natural(line):
    """Our own wording the way people say it: "That's one side of it". Evidence is never touched, and "I am an AI" stays in full."""
    for full, short in SHORT:
        line = re.sub(rf"(?<!of )(?<!in )(?<!on )(?<!about )(?<!for )(?<!to )(?<!with )(?<!here )(?<!there )\b{full}\b(?= [\w“])", lambda m: short[0].upper() + short[1:] if m.group(0)[0].isupper() else short, line, flags=re.I)
    return re.sub(r"\bthere does not\b", "there doesn't", line)


def turn_round(clause):
    """Say the opponent's own words back to them: "my car is old" becomes "your car is old"."""
    return " ".join(FLIP.get(w.lower(), w) for w in clause.split())


def reason_in(said):
    """The part of the sentence that is meant to carry the claim, or None."""
    m = re.search(r"\b(?:because|since|due to|as)\s+(?!of\b)(.+?)(?:[.,;!?]|$)", said, re.I) if re.search(r"\b(because|since|due to)\b", said, re.I) else None
    clause = m.group(1) if m else None
    if not clause:
        m = re.match(r"\W*(.+?),?\s+(?:so|therefore|that'?s why)\s+\w+", said, re.I)
        clause = re.split(r"\b(?:but|and)\b|[,.;]", m.group(1))[-1] if m else None
    clause = (clause or "").strip(" ,.;")
    # Quoting back only works for a short clause that says something by itself.
    if not 3 <= len(clause.split()) <= 14 or len(words(clause)) < 2 or re.match(r"(it|they|this|that|he|she|which|then)\b", clause, re.I):
        return None
    return turn_round(clause)


# What a sentence is about at its core. A price does not answer a remark about time, however alike the words are: "charging takes too long", "fast charging costs 3 rupees".
ASPECTS = {
    "time": "long hour minute wait waiting slow slowly delay duration queue overnight",
    "money": "cost costly price cheap cheaply expensive rupee lakh crore money pay save fee tax afford affordable resale depreciate depreciation income salary wage bill loan budget profit",
    "supply": "station shortage infrastructure available availability",
    "air": "emission pollution pollute carbon climate ghg co2 smoke warming coal recycle landfill",
    "danger": "fire accident crash explode injury burn kill death dead",
    "sales": "sale popular popularity demand",
    "cheating": "cheat fraud scam corrupt corruption bribe fake rig steal theft",
    "learning": "attention focus concentrate concentration distract distraction learn learning score mark exam test grade attainment achievement homework discipline behaviour disrupt disruptive",
    "bullying": "bully cyberbullying harass harassment tease abuse",
    "body": "sleep tired exercise obesity physical disease asthma health",
    "mind": "anxiety anxious depression depressed stress lonely loneliness happy happiness mental wellbeing mood health",
    "punishment": "penalty punish punishment penalise jail prison prosecute",
    "noise": "noise noisy quiet loud",
    "jobs": "job employment unemployment worker labour",
    "trade": "import export",
    "crime": "crime criminal murder murderer homicide theft robbery violence violent offence offense",
    "privacy": "privacy aadhaar aadhar identity surveillance spy spying",
}
ASPECTS = {name: set(words(text)) for name, text in ASPECTS.items()}


EXACT = {"time", "supply", "danger", "sales", "cheating", "bullying", "punishment", "noise", "privacy"}  # only a finding on the very same thing answers these


def aspects(text):
    text = re.sub(r"\b(an?|the|no|small|heavy|big|high|low|enforced|pay|paid|pays|paying) fines?\b|\bfined\b", " penalty ", text, flags=re.I)  # not "that is fine"
    found = set(words(re.sub(r"\b(fast|quick)[- ]charg\w+|\b(long|short)[- ](term|distance|range|trips?)\b|\bas long as\b", " ", text, flags=re.I)))
    late = {"time"} if re.search(r"\b(tak(e|es|ing)|need(s|ing)?|wait\w*)\b[^.;,]{0,20}\b(long|hours?|ages|forever|time)\b|\blong time\b", text, re.I) else set()
    if found & ASPECTS["cheating"]:
        found -= {"exam", "test", "grade"}  # "they cheat in exams" is not about what they learn
    return late | {name for name, lexicon in ASPECTS.items() if found & lexicon}


# "Nobody will repair my car" is a fear, not an experience.
FORESEEN = re.compile(r"\b(will|would|won[’']?t|could|might|going to) (\w+ ){0,3}my\b", re.I)


def understand(said, ignore=()):
    kind = next((name for name, pattern in KINDS if pattern.search(said) and not (name == "anecdote" and FORESEEN.search(said))), "claim")
    values = values_in(said, ignore)
    return {"kind": kind, "reason": reason_in(said), "value": values[0] if values else None, "values": values}


# What everyday words mean in the language of the studies. "Nobody is working, they watch TV" is about output, although it does not say so.
HINTS = [(re.compile(pattern, re.I), meaning) for meaning, pattern in (
    ("productivity output performance", r"\b(nobody|no ?one|not|n[’']t|never|hardly|pretend\w*)\b[^.;,]{0,14}\bwork(s|ing|ed)?\b|\bwatch\w* (tv|television|netflix|movies?|cricket|films?)\b|\blaz(y|iness)\b|\b(wast\w+|kill\w*) time\b|\b(boss|manager|employer)s? (can ?not|can ?n[’']?t|does ?n[’']?t|do ?n[’']?t) (see|check|know|watch|control)\b|\bgossip\w*\b"),
    ("work-life balance conflict stress", r"\b(until|till) (midnight|late|night)\b|\b(line|border|boundar(y|ies)) between\b|\bno (family|personal|private|free) (time|life)\b|\btime (for|with) (the |my |their |your )?(family|children|kids)\b"),
    ("collaboration innovation team", r"\b(tea|coffee|canteen|water cooler)\b|\bin person\b|\bbrainstorm\w*\b|\bideas (come|grow|start)\b"),
    ("training mentoring", r"\b(freshers?|new (employees|joiners|recruits|staff|people)|juniors?|trainees?|seniors)\b"),
    ("childcare family balance", r"\b(small|young|little) (children|kids)\b|\bhousewi(fe|ves)\b|\bmothers\b"),
    ("commute travel time", r"\b(commut\w+|traffic|metro|hours? of travel\w*|travel\w* (time|to (the )?(office|work|school|college)))\b"),
    ("distraction focus", r"\b(disturb\w*|interrupt\w*|noisy?|noise)\b"),
    ("attention engagement", r"\bplay\w* (video )?games\b|\bswitch\w* off (the |their )?camera\b|\bsleep\w* (in|during) (the )?class\w*\b|\bmute\b"),
    ("feedback teacher support interaction", r"\b(not|n[’']t|nobody|hardly) (\w+ )?(understand\w*|follow\w*)\b|\bdoubts?\b"),
    ("dropout completion", r"\b(give up|gave up|quit|leave (it |the course )?(half|in the middle))\b"),
    ("deterrent effect on crime and murder", r"\b(fear of (death|the law|law|punishment)|afraid of|scared of|teach (them|him) a lesson|set an example|lesson for)\b"),
    ("wrongful conviction error", r"\b(innocent|wrong (man|person)|framed|false (case|evidence|charge)\w*|bring (him|her|them) back)\b"),
    ("voter turnout participation", r"\b(nobody|people|they|youth|many|half)\b[^.;,]{0,20}\b(do ?n[’']?t|do not|does not|never|not) vot\w+|\bstay\w* (at )?home\b|\bholiday\b"),
    ("spent minutes hours", r"\b(us(e|es|ed|ing)|look\w* at|scroll\w*|on) (\w+ ){0,3}(phones?|smartphones?|mobiles?|screens?|instagram|facebook|social media)\b[^.;]{0,20}\b(as much|as before|the same|anyway|all day|whole day|day and night|all the time|constantly|non-?stop)\b"),
    ("+recover premium payback ownership", r"\b((too|very|so|more) (expensive|costly)|high(er)? (price|cost)s?|(price|cost)s? (is|are) (too |very |so )?high|costs? (too|so) much|afford|up ?front)\b"),
    ("+cost save money", r"\b(only|just) (is |are |meant )?(for |the )*(very )?(rich|wealthy|elite)\b|\b(we|india|indians|most of us) (is|are) (a |still |very |so |too |all )*poor\b|\bpoor (country|nation)\b"),
    ("depression depressive anxiety mental health", r"\b(suicid\w*|kill(s|ed|ing)? (himself|herself|themsel\w+)|t(ake|akes|ook|aking) (his|her|their) (own )?li(fe|ves)|self[- ]harm\w*)\b"),
    ("flexible flexibility schedule pace", r"\b((at|till|until) midnight|any ?time|whenever|late (at )?night|on weekends?|own (time|pace|speed|hours))\b"),
    ("retain price value depreciation", r"\b(re-?sale|re-?sell\w*|second[- ]?hand|sell it (later|after|again)|los(e|es|ing|t) (\w+ ){0,4}(price|value|worth))\b"),
    ("servicing maintenance moving parts", r"\b(mechanics?|garages?|repair\w*|spare parts?|service cent(re|er)s?|(break(s|ing)?|broken?|breaking) down|breakdowns?|(un)?reliab(le|ility)|faulty|defect(s|ive)?|(technical|software|mechanical) (problem|issue|fault|bug)s?)\b"),
    ("+emissions coal fossil fuels", r"\b(pollut\w+|smoke|dirty|green(er)?|environment\w*|climate|global warming)\b"),
    ("invalid votes", r"\b(any button|random(ly)?|blank vote|without thinking|nota)\b"),
)]


def hints(said, same=False):
    """The words a study would use for what was said in everyday words, or nothing. `same`: only those that mean the same, not those (marked +) that lead to our answer."""
    return " ".join(meaning.lstrip("+") for pattern, meaning in HINTS if pattern.search(said) and not (same and meaning.startswith("+")))


# Attacks on the logic of an argument. They state no fact, so they need no source. Used when our evidence does not speak to what was said.
# "remedy" answers a claim about the measure itself ("a ban helps"), "problem" a claim about what it is meant to solve ("phones distract").
# Each line is (what the opponent must have talked about, or None for anything, the attack).
HARD = r"\b(hard|difficult|enforc\w+|hid(e|es|ing)|ignor\w+|sneak\w*|impossible|anyway|follow\w*|obey|cannot control)\b"
MONEY = r"\b(cost\w*|tax(es|payers?)|money|expensive|price\w*|budget|pay|spend\w*|afford\w*|cheap\w*|fund\w*|sav(e|es|ing))\b"
FREE = r"\b(freedom|rights?|choice|choose|liberty|forc(e|ed|ing)|privacy|control\w*)\b"
OTHERS = r"\b(countr(y|ies)|states?|unesco|who|government|others|everywhere|already|world)\b"
POOR, SPARE = r"\b(can(no|')?t (pay|afford)|poor (people|famil\w+|man|men|women)|the poor)\b", "Then the rule can spare those who cannot. That is no reason to drop it."
FEW_PEOPLE = r"\b(old (people|man|men|woman|women|age)|elderly|sick|ill|disabled|disabilit\w+|pregnant|patients?|migrants?|hospital|blind|deaf|diabet\w+|insulin|asthma\w*|epilep\w+|allerg\w+|autis\w+|dyslexi\w+|wheelchair|medical|medicines?|illness|special needs)\b"
EXCEPTIONS = ("Of course there must be an exception for that. A rule can have exceptions.", "Then make room for them. That is no reason to drop the rule for everyone else.")
# Answers to things people say in many debates. Each is logic, not a fact.
COMPANY = r"\b(compan(y|ies)|corporat\w+|big tech|tech giants?|platforms?|manufacturers?|industry|facebook|meta|google|zuckerberg)\b.*\b(money|profits?|greed\w*|earn\w*|business|advertis\w+|ads|addict\w*|hook\w*|don'?t care|do not care|responsib\w+|algorithms?)\b|\b(money|profits?) (for|of) (the )?(big )?(compan(y|ies)|corporations)\b"
PRIVACY = (r"\b(privacy|aadha+r|pan card|id (proof|card|check)|personal (data|details|information)|(data|details) (leak\w*|theft|stolen|misuse\w*)|surveillance|spy(ing)?|identity (proof|card|check))\b", "Then the data has to be protected. That is a question of how, not of whether.")
PARENTS_JOB = r"\b(parents?|famil(y|ies)|mothers?|fathers?)\b('s?|’s?)?.{0,30}\b(job|duty|duties|responsib\w+|role|decide|choice|control|manage|handle|teach|guide|task)\b|\b(job|duty|responsibility|task|role) (of|for) (the )?(parents?|famil(y|ies))\b"
HELPLESS = r"\b(parents?|famil(y|ies)|mothers?|fathers?|teachers?|schools?)\b.{0,30}\b(can ?n[o'’]?t|cannot|unable|helpless|alone|struggl\w+|too busy|no time|do(n[o'’]?t| not) (know|understand))\b"
AGES = r"\b(can|may|could|allowed to) (\w+ ){0,4}(work|job|drive|marry|vote|drink|smoke|fight|travel|cycle)\b.*\bbut (not|can'?t|cannot|never)\b"
THEM_TOO = (r"\b(teachers?|adults?|staff|parents|ministers?|politicians|leaders?|bosses|the rich) ((also|still|themselves|all) )+(use|have|do|need|get|break|drive|smoke)\b|\b(teachers?|adults?|staff|parents|ministers?|politicians|leaders?|bosses|the rich) (use|have|do|need|get|break|drive|smoke)\b.*\b(too|also|as well|themselves)\b|\bhypocri\w+|\bdouble standards?\b", "Then let the rule hold for them too. That is no reason to drop it.")
WHO = (r"\b(government|state|parliament|law|minister)\b.*\b(should ?n.t|should not|not|never|no|interfer\w*|business|force)\b|\bnot (the |by the )?(government|state|parliament|minister)\b|\bdecide (it )?(for )?themselves\b|\bup to (the )?(schools?|parents|teachers|people|famil\w+|them)\b|\b(schools?|parents|teachers|people) (should|must|can) decide\b", "Who decides is the second question. The first is whether it is right.")
YOURS = (r"\bif (it|he|she|this|that) (was|were|is|had been|happen(s|ed) to) (your|you)\b|\bif (your|you had an?) (own )?(daughter|son|child|children|kids?|mother|father|sister|brother|wife|husband|family|friend)\b|\bput yourself in\b", "Anyone would be upset then. But a rule is made for everyone, not out of one case.",
         "Anyone would want revenge then. That is why a judge decides, and not the family.")
UNAWARE = (r"\b(know(s|ing)? (nothing|little)|do(n.t| not|es not|esn.t) (know|understand)|ignoran\w+|uninformed|uneducated|illiterate|random(ly)?|any button|blind(ly)?|without thinking)\b", "That is a reason to inform people, not to leave things as they are.")
THERE_BEFORE = (r"\b(bull(y|ied|ying)|cheat\w*|distract\w*|depress\w+|suicides?|addict\w*|violence|anxi\w+|lonel\w+|lies|fake news|abuse\w*|harass\w*|crimes?|waste|pollution|accidents?)\b[^.;]*\b(before|without|also|too|as well|anyway|offline|elsewhere|outside)\b", "Of course it was there before. The question is what makes it worse.")
AGE_LIMIT = "Adults may do many things that a child may not. That is the whole point of an age limit."
WAY_ROUND = (r"\b(vpns?|fake (age|account|id|profile|birthday|date)s?|false (age|name|account)|lie about (their|his|her|the) age|(another|a second|a different) (account|phone|app|way)|other ways|find (a |some )?ways?|(get|go|getting|going) (a)?round|bypass\w*|work ?arounds?|loopholes?|secretly|in secret|hid(e|es|ing)|sneak\w*|smuggl\w*)\b", "Some will. Some also drive without a licence, and we still ask for one.")
TAKEN_HOME = (r"\b(bull(y|ied|ying)|harass\w*|teas(e|ed|ing)|insult\w*|abus\w*)\b[^.;]*\b(in|at) (the |our |every )?(schools?|class\w*|playgrounds?|college)\b", "At school it ends with the last bell. The phone takes it home.")
ONE_FAMILY = (r"\b(steve jobs|bill gates|zuckerberg|elon musk|ambani|tendulkar|celebrit\w+|famous (people|person|man|woman|actors?)|film stars?|rich (people|parents)|tech (bosses|leaders|people))\b[^.;]*\b(child(ren)?|kids?|sons?|daughters?|home|famil(y|ies))\b", "What one famous family does at home is no rule for everyone else.")
SCREENS = r"\b(social media|internet|instagram|tiktok|(smart|mobile|cell)?[ -]?phones?|video games?|gaming|apps?|tablets?|laptops?|ai|chatgpt|online)\b"
FREE_TIME = (r"\bwhat (will|would|can|could|should|do) (\w+ ){1,4}do\b[^.;]*\b(free time|breaks?|break time|recess|lunch|without|instead|all day|evenings?)\b|\bbored\b", "What children did before there were phones. Talk, play, and read.")
MODERN = (r"\b(stop|fight|avoid|escape|run (away )?from|against) (the |new )?(technology|progress|future|digital\w*|modern\w*|internet)\b|\b(digital (age|world|era|india|generation)|21st century|modern (world|times|age|era)|times have changed|world is changing|(move|go|keep up) with the times?|old[- ]fashioned|backwards?)\b", "Nobody wants to stop it. The question is where it belongs.")
MY_VOTE = (r"\b(my|one|a single|single|your) (own |single |one )?vote\b[^.;]*\b(not|never|nothing|no|n[o'’]t|hardly|useless|waste\w*)\b[^.;]*|\bvot(e|ing) (changes|does|brings|is|makes) (nothing|no (use|difference|change)|useless|pointless|a waste|not (worth|useful|important))\b", "If everybody thinks so, the others decide for you.")
WHERE = (r"\b(know|track|check|see|find out) where (their|the|my|our|your|his|her) (child(ren)?|kids?|sons?|daughters?|boys?|girls?) (is|are|goes|go)\b|\bgps\b", "During school hours the child is at school, and the school knows it.")
FIRST = (*YOURS[1:], MY_VOTE[1], WHERE[1], FREE_TIME[1], MODERN[1], ONE_FAMILY[1], UNAWARE[1], AGE_LIMIT, WAY_ROUND[1], TAKEN_HOME[1], "Nobody takes it away at home. This is only about school hours.", "Nobody takes it away at home.", THEM_TOO[1], WHO[1], SPARE, PRIVACY[1], "Different risks get different ages.", "That is exactly why a rule is needed. They will not stop by themselves.",
         "Parents cannot be everywhere. A rule helps them to say no.", "Then put the rules on the companies, not on the ones who use it.", "Then help them. That is not the same as a ban.", "And what will you ban after that?", "An emergency is an exception, and a rule can have exceptions.")  # these answer the very words better than a finding does
LOGIC = {
    ("ban", "against"): {
        "any": [ONE_FAMILY, (COMPANY, "Then put the rules on the companies, not on the ones who use it."), (HELPLESS, "Then help them. That is not the same as a ban."), (r"\bban (the |all )?\w+ (also|too|as well)\b|\b(also|then) (we (can|should|must) )?ban\b", "And what will you ban after that?")],
        "problem": [(r"\b(bull\w+|cheat\w*|harass\w*|misus\w+|gam(e|es|ing)|social media|wast\w+|abus\w+|addict\w*|porn\w*|watch\w*)\b", "That is about misuse, and we do not ban everything that can be misused."),
                    (None, "Even if that is true, it is a reason for better rules, not for a ban."), (None, "A ban also punishes the ones who do nothing wrong."),
                    (None, "Take it away, and is the problem gone, or only out of sight?")],
        "remedy": [(r"\b(some|poor\w*|weak\w*|only|mainly|especially|low\w*)\b", "If only some of them gain, why ban it for everyone?"), (OTHERS, "That others do it does not show that it works."),
                   (None, "And who makes sure a ban is followed, every single day?"), (None, "A good aim does not make every means right.")]},
    ("ban", "for"): {
        "any": [WAY_ROUND, THERE_BEFORE, THEM_TOO, (AGES, "Different risks get different ages."), (COMPANY, "That is exactly why a rule is needed. They will not stop by themselves."), PRIVACY, (PARENTS_JOB, "Parents cannot be everywhere. A rule helps them to say no."), WHO],
        "problem": [(POOR, SPARE), *[(FEW_PEOPLE, line) for line in EXCEPTIONS], (r"\b(emergenc\w+|safety|safe|reach|contact|urgent)\b", "An emergency is an exception, and a rule can have exceptions."), (FREE, "Every rule takes a little freedom. The question is what it gives back."), (FREE, "Freedom has never meant having no rules at all."),
                    (None, "It can be useful and still do more harm than good."), (None, "An inconvenience for some is no reason to accept harm for many."),
                    (None, "Would you accept that reason for anything else that does harm?")],
        "remedy": [(HARD, "That a rule is hard to keep is no reason to have none."), (FREE, "Every rule takes a little freedom. The question is what it gives back."), (FREE, "Freedom has never meant having no rules at all."),
                   (MONEY, "Everything costs something. What does it cost to leave things as they are?"),
                   (None, "Leaving things as they are is also a decision, and it has a price."), (None, "If softer rules were enough, we would not be having this debate.")]},
    ("abolish", "against"): {"any": [
        (r"\b(innocent|mistakes?|errors?|wrong(ly|ful\w*)|misus\w+|abus\w+|poor|rich|unfair|bias\w*|discriminat\w*|corrupt\w*|slow|delays?|years|decades|pressure|stress\w*|cop(y|ied|ying)|cheat\w*)\b", "Then correct how it is used. That is no reason to abolish it."),
        (r"\b(countr(y|ies)|nations?|others|everywhere|world|abroad)\b", "That others have done it does not show that it was right."), (MONEY, "Money alone cannot decide a question like this."),
        (None, "Even if that is true, it is a reason to improve it, not to abolish it."), (None, "And what do you put in its place?"),
        (None, "To take something away is easy. Is anything better afterwards?"), (None, "One weak point does not make the whole thing wrong.")]},
    ("abolish", "for"): {"any": [
        (MONEY, "Money alone cannot decide a question like this."),
        (r"\b(rap(e|es|ed|ing|ists?)|murder\w*|killers?|terroris\w+|criminals?)\b", "Nobody says they should go free. The question is which punishment is right."),
        (r"\b(only|just) (used |done |given |applied )?(in |for |on )?(the |a )?(rar\w+|few|exceptional|extreme|special|worst)\b|\brarest\b", "If it is that rare, what do we need it for?"),
        (r"\b(without it|in its place|then how|how (else|will|would)|who will|what (will|would) (happen|come|stop))\b", "Nobody says there should be nothing in its place."),
        (None, "That says it has a purpose. It does not say that it works."), (None, "Is there really no better way to get there?"), (None, "That we are used to it does not make it right."),
        (None, "If it did what you say, would we still be arguing about it?")]},
    ("force", "against"): {"any": [(r"\b(country|duty|society|everyone|everybody|vot\w+)\b", "A duty that has to be forced is no longer done out of conviction."), (None, "Even if it is a good thing, that does not mean everyone must be forced."),
                                   (None, "A good aim does not make every means right."), (None, "And what happens to those who refuse?")]},
    ("force", "for"): {"any": [THEM_TOO, PRIVACY, WHO, UNAWARE, (POOR, SPARE), *[(FEW_PEOPLE, line) for line in EXCEPTIONS], (MONEY, "Everything costs something. What does it cost to leave things as they are?"), (FREE, "Every rule takes a little freedom. The question is what it gives back."), (FREE, "Freedom has never meant having no rules at all."), (HARD, "That a rule is hard to keep is no reason to have none."),
                               (None, "If everyone did it by themselves, nobody would have to ask."), (None, "Leaving it open is also a decision, and it has a price."), (None, "What is your better plan?")]},
    ("should", "against"): {"any": [(OTHERS, "That others do it does not show that it works."), (None, "A good aim does not make this the right way to reach it."), (None, "Even if that is true, is there no simpler way?"),
                                    (None, "And who carries the risk if it goes wrong?")]},
    ("should", "for"): {"any": [PRIVACY, UNAWARE, (POOR, SPARE), *[(FEW_PEOPLE, line) for line in EXCEPTIONS], (HARD, "That it is hard is no reason not to do it."), (MONEY, "Everything costs something. What does it cost to do nothing?"), (None, "Doing nothing is also a decision, and it has a price."),
                                (None, "If waiting solved it, it would be solved by now."), (None, "What is your better plan?")]},
    "compare": {"any": [(r"\b(can ?not|can ?n[’']?t|impossible for|not (possible|suitable|meant) for|not everyone|not for everyone)\b[^.;]{0,30}\b(from home|online|remotely|at home|do (it|this|that)|afford|use it)\b|\bnot (possible|suitable|meant) for\b|\bnot (for )?everyone\b", "Then it is not for them. The question is what is better where both are possible."), (r"\b(subsid\w+|incentives?|tax (cut|break|benefit)s?|government (gives|helps|pays|supports?))\b", "If it needs help from the government to compete, it is not better on its own."),
                        (MONEY, "Cheap in one place can be dear in another. What does the whole bill look like?"), (None, "You praise {theirs}. But {is_mine} {mine} any worse at that?", "theirs"),
                        (None, "And {is_theirs} {theirs} free of that problem?", "mine"), (None, "Is that enough to make {theirs} better as a whole?"), (None, "Is that so for everyone, or only for some?"),
                        (None, "One point does not decide it. We have to look at the whole."), (None, "That is one point for {theirs}. What do you say to its weak points?")]},
    "other": {"any": [(None, "Even if that is true, it answers a smaller question than ours."), (None, "Could something else explain that just as well?"), (None, "One point does not settle the whole question.")]},
}
REMEDY = re.compile(r"\b(ban(s|ned|ning)?|prohibit\w*|abolish\w*|outlaw\w*|end(ed|ing)?|stop(ped|ping)?|phas(e|ed|ing) out|rules?|law|without)\b", re.I)


FOR_ALL = (r"\bnot (every|all) (\w+ ){1,3}(misus\w*|abus\w*|cheat\w*|do(es)?|is|are|will|waste)\b|\b(only|just) (a )?(few|some) (\w+ )?(misuse|abuse|cheat|do (it|that|this))\b|\b(suffer\w*|punish\w*|blam\w+)\b[^.;]{0,30}\b(because of|for) (a |the )?(few|some|others)\b|\bgood (students?|people|citizens|children|boys|girls)\b[^.;]{0,20}\b(suffer\w*|punish\w*)\b", "A rule holds for everyone, or it is no rule at all.")
NOTA = (r"\bnota\b|\b(candidates?|part(y|ies)|politicians|leaders)\b[^.;]{0,20}\b(bad|corrupt|useless|criminals?|thie(f|ves)|the same)\b|\b(do not|do ?n[’']?t|not) (like|trust|want|support) (any|all|these|them|anyone)\b|\bno (good|honest|right) (candidates?|leaders?|part(y|ies)|choice)\b", "Then press NOTA. That is a vote too.")
FIRST += (THERE_BEFORE[1], FOR_ALL[1], NOTA[1], "And does a petrol pump work without power?", "A small loudspeaker solves that. And what solves the smoke?", "Fun does not pay the petrol bill.",
          "Then they need the equipment. That does not make the lesson itself any worse.", "That was an emergency, and nobody was prepared. Judge it by how it works when it is planned.", "Then take breaks from the screen. That is no reason to give it up.",
          "You save the road. But you also lose the people at the end of it.", "Then go to the office on that day. That is no reason to go there every day.", "Then that part stays in the classroom. And all the rest?",
          "Then charge where you work or shop. A petrol car is not filled at home either.", "That must be stopped, wherever it happens. And is oil a clean business?", "Not everyone fills petrol on the same evening. Why would everyone charge on the same night?",
          "There were few petrol models once as well. You need one good car, not fifty.", "Then you want the electric half already. Why stop at half?", "And who controls the oil?", "A government can tax other things. That is no reason to burn petrol.",
          "A set of tyres against years of petrol. Which one costs you more?", "How many days a year do you need that?", "Nobody wants that air. But how much of it comes from cars, and how much from power stations?", "And where do you need that in city traffic?",
          "And who pays for the panels, and is the car at home when the sun shines?", "Then you do not trust the battery alone either.")
# Answers that fit only one of two compared things: (what we argue for, what the opponent must have said, the answer).
# Each is a question or plain sense, so it needs no source.
FOR_ONE = [(re.compile(mine, re.I), trigger, line) for mine, trigger, line in (
    (r"\belectric\b", r"\b(long (trip|distance|drive|journey|way)s?|far( away)?|\d{3,} ?km)\b", "How many days a year do you drive that far?"),
    (r"\belectric\b", r"\bcharg\w+\b[^.;]{0,40}\b(long|hours?|slow|time|wait\w*)\b|\b(fill\w*|refuel\w*|tank)\b", "How often does that matter, if the car charges at home while you sleep?"),
    (r"\belectric\b", r"\b(fires?|explo\w+|burn\w*|blasts?)\b", "And what is in the tank of a petrol car?"),
    (r"\belectric\b", r"\b(fun|thrill\w*|sporty|roar\w*|engine sound|sound of)\b", "Fun does not pay the petrol bill."),
    (r"\belectric\b", r"\b(no|without( any)?|not make( any| a)?|makes no|low|less) (sound|noise)\b[^.;]*\b(accidents?|danger\w*|hit|unsafe|pedestrians?|hear|blind)\b|\b(silent|quiet)\b[^.;]*\b(accidents?|danger\w*|hit|unsafe|pedestrians?|hear|blind)\b", "A small loudspeaker solves that. And what solves the smoke?"),
    (r"\belectric\b", r"\brange\b", "How many kilometres do you really drive in a day?"),
    (r"\belectric\b", r"\b(new|young|recent|immature) technolog\w*\b|\b(too|still|very|so) (new|young)\b|\bnot (yet )?(ready|mature|proven)( yet)?\b", "The petrol car was new once too. What counts is how it does today."),
    (r"\belectric\b", r"\b(apartments?|flats?|tenants?|rented|street parking)\b|\bno (parking|garage|space|place)\b", "Then charge where you work or shop. A petrol car is not filled at home either."),
    (r"\belectric\b", r"\b(lithium|cobalt|mining|mined|miners|child labou?r|rare earths?)\b", "That must be stopped, wherever it happens. And is oil a clean business?"),
    (r"\belectric\b", r"\b(grid|power (stations?|plants?|supply)|electricity (supply|demand|system|network|board))\b[^.;]*\b(fail\w*|collaps\w*|crash\w*|overload\w*|can ?not|can[’']?t|not enough|cope|handle|burden|pressure|load|break\w*)\b|\bnot enough (electricity|power|current)\b", "Not everyone fills petrol on the same evening. Why would everyone charge on the same night?"),
    (r"\belectric\b", r"\b(few|no|not many|less|limited|hardly any) (\w+ )?(models?|options?|choices?|variety)\b|\b(models?|choices?|options?) (is|are) (few|limited|less)\b", "There were few petrol models once as well. You need one good car, not fifty."),
    (r"\belectric\b", r"\bhybrids?\b", "Then you want the electric half already. Why stop at half?"),
    (r"\belectric\b", r"\b(chin(a|ese)|foreign (compan(y|ies)|brands?|firms?|countries))\b[^.;]*\b(control\w*|dominat\w+|depend\w*|rule|own|flood\w*|captur\w*|monopol\w+|rely|reliance)\b|\b(depend\w*|rely|reliance) on (china|chinese|foreign\w*|other countries)\b", "And who controls the oil?"),
    (r"\belectric\b", r"\b(government|state|centre|country)\b[^.;]*\b(tax\w*|revenue|duty|excise|income)\b", "A government can tax other things. That is no reason to burn petrol."),
    (r"\belectric\b", r"\bt[yi]res?\b", "A set of tyres against years of petrol. Which one costs you more?"),
    (r"\belectric\b", r"\b(tow\w*|trailers?|hills?|mountains?|heavy (loads?|luggage|weight))\b", "How many days a year do you need that?"),
    (r"\b(petrol|diesel|gasoline)\b", r"\b(delhi|city|cities|bangalore|bengaluru|mumbai)\b[^.;]*\b(air|smog|smoke|pollut\w+|breath\w*)\b|\b(air|smog|smoke|fumes|exhaust|pollution)\b[^.;]*\b(kill\w*|lungs?|die|dying|deaths?|sick|asthma|breath\w*)\b", "Nobody wants that air. But how much of it comes from cars, and how much from power stations?"),
    (r"\b(petrol|diesel|gasoline)\b", r"\b(accelerat\w+|pick ?up|0 to 100|torque|sporty)\b", "And where do you need that in city traffic?"),
    (r"\b(petrol|diesel|gasoline)\b", r"\b(solar|roof ?top|sunlight|sunshine)\b", "And who pays for the panels, and is the car at home when the sun shines?"),
    (r"\b(petrol|diesel|gasoline)\b", r"\bhybrids?\b", "Then you do not trust the battery alone either."),
    (r"\belectric\b", r"\bpower (cut|failure|outage)s?\b|\bno (electricity|power|current)\b|\bload[- ]?shedding\b|\b(electricity|power|current) (goes|is gone|fails)\b", "And does a petrol pump work without power?"),
    (r"\b(petrol|diesel|gasoline)\b", r"\b(at home|overnight|every night|at night)\b[^.;]{0,40}\bcharg\w+|\bcharg\w+\b[^.;]{0,40}\b(at home|overnight|every night|at night)\b", "And where does a family in a third-floor flat plug it in?"),
    (r"\b(petrol|diesel|gasoline)\b", r"\b(import\w*|from (other|foreign|arab|gulf)|foreign)\b", "And where do the batteries come from?"),
    (r"\b(electric|petrol|diesel)\b", r"\b(improving|improves?|getting (better|cheaper)|developing|evolving)\b[^.;]{0,30}$|\b(improving|getting (better|cheaper))\b", "If it is still getting better, then it is not there yet."),
    (r"\b(petrol|diesel|gasoline)\b", r"\b(quiet\w*|silent|noise|noisy|smooth\w*)\b", "Would you pay lakhs more for a quieter car?"),
    (r"\b(classroom|offline|face[- ]to[- ]face|school) (education|learning|teaching|class\w*)\b", r"\b(record\w*|replay|pause|rewind|watch (it )?again)\b", "Who really watches the recording again? And whom do you ask when you do not understand it?"),
    (r"\b(classroom|offline|face[- ]to[- ]face|school) (education|learning|teaching|class\w*)\b", r"\b(travel\w*|commut\w*|bus|traffic)\b", "You save the journey. Do you also save the friends you meet there?"),
    (r"\bonline (education|learning|teaching|class\w*)\b", r"\b(friends?|social\w*|play(ground|ing)?|lonely|alone)\b", "Is a class the only place to have friends?"),
    (r"\b(classroom|offline|face[- ]to[- ]face|school) (education|learning|teaching|class\w*)\b", r"\b(any ?time|whenever|(at|till|until) midnight|at night|late (at )?night|on weekends?|own (time|pace|speed)|flexib\w+)\b", "You can. But do you, week after week, when nobody is waiting for you?"),
    (r"\bonline (education|learning|teaching|class\w*)\b", r"\b(experiments?|practicals?|lab(s|orator(y|ies))?|sports?|dance|surgery|swimming|workshops?)\b", "Then that part stays in the classroom. And all the rest?"),
    (r"\bonline (education|learning|teaching|class\w*)\b", r"\b(no|not|without|n[o'’]t|lack\w*|cannot|poor|villages?|rural)\b[^.;]*\b(laptops?|computers?|internet|networks?|devices?|smart ?phones?|connections?|data packs?|wi-?fi|electricity|signal)\b|\b(internet|network|wi-?fi|signal|connection)\b[^.;]*\b(slow|bad|poor|weak|down|drops?|cuts?|problems?|issues?|unreliable|unstable|not (very |so |always )?(reliable|stable|good|available|working|there)|disconnect\w*|fails?|goes|stops?)\b", "Then they need the equipment. That does not make the lesson itself any worse."),
    (r"\b(online (education|learning|teaching|class\w*)|from home|remote\w*)\b", r"\b(eyes?|headaches?|back ?(pain|ache)|neck (pain|ache)|screen time)\b", "Then take breaks from the screen. That is no reason to give it up."),
    (r"\b(online (education|learning|teaching|class\w*)|from home|remote\w*)\b", r"\b(covid|corona|lockdowns?|pandemic)\b", "That was an emergency, and nobody was prepared. Judge it by how it works when it is planned."),
    (r"\b(from home|remote\w*)\b", r"\b(power|electricity|current|internet|network|wi-?fi)\b[^.;]*\b(cuts?|goes|gone|fails?|slow|down|problems?|bad|poor|weak|off)\b|\bno (power|electricity|internet|network)\b", "Then go to the office on that day. That is no reason to go there every day."),
    (r"\b(from home|remote\w*)\b", r"\b(factor(y|ies)|machines?|nurses?|drivers?|cooks?|constructions?|shopkeepers?|police|waiters?)\b", "Then that part stays at the workplace. And all the rest?"),
    (r"\boffice\b", r"\b(travel\w*|commut\w*|bus|traffic|metro|journey|hours? on the road)\b", "You save the road. But you also lose the people at the end of it."),
    (r"\boffice\b", r"\b(flexib\w+|any ?time|whenever|own (time|pace|schedule|hours))\b", "And when does your working day end, if the office is at home?"),
    (r"\boffice\b", r"\b(pets?|sleep more|wake up late|pyjamas?|pajamas?|comfort\w*|sofa|bed)\b", "That is good for your comfort. Is it good for the work?"),
    (r"\b(from home|remote\w*)\b", r"\b(boss|manager|watch\w* (them|us|people|over|the staff)|supervis\w+|control\w*|check on)\b", "Is trust only possible while the boss can see you?"),
)]

DIRECT = tuple(line for _, _, line in FOR_ONE)  # said straight away, without "Suppose you are right about that"


def topic_kind(topic):
    """What kind of question is debated: "compare", "ban", "force", "should" or "other"."""
    if re.search(r"\bthan\b|\bas \w+ as\b|\bversus\b|\bvs\b", topic, re.I):
        return "compare"
    if re.search(r"\b(ban(s|ned|ning)?|prohibit\w*|abolish\w*|outlaw\w*|end(ed)?|stop(ped)?|phase[d]? out)\b", topic, re.I):
        return "ban"
    if re.search(r"\b(mandatory|compulsory|required?|must|force[d]?|obligat\w+)\b", topic, re.I):
        return "force"
    return "should" if re.match(r"should\b", topic, re.I) else "other"


def setting(topic):
    """Like topic_kind, but "abolish" when something that exists is to be ended: there nobody needs to see that a ban is kept."""
    kind = topic_kind(topic)
    return "abolish" if kind == "ban" and not re.search(r"\b(ban(s|ned|ning)?|prohibit\w*|outlaw\w*)\b", topic, re.I) else kind


def logic(topic, side):
    """The logical attacks that fit this kind of topic, best first, as [(what they answer, words the opponent must have used, attack, which of two compared things they must have named)]."""
    kind = setting(topic)
    lists = LOGIC.get(kind) or LOGIC.get((kind, side)) or LOGIC["other"]
    if kind == "ban" and side == "for" and re.search(r"\b(in|at|from) (the )?(schools?|class(rooms?|es)?|colleges?|offices?|work)\b", topic, re.I):
        lists = {**lists, "any": lists.get("any", []) + [(r"\b(at|from) home\b|\b(only|no other) (device|computer|laptop|phone)\b|\bafter school\b|\bhomework\b|\bevenings?\b|\bonline class\w*", "Nobody takes it away at home. This is only about school hours." if "school" in topic.lower() else "Nobody takes it away at home.")]}
        if re.search(r"\bschools?\b", topic, re.I):
            lists = {**lists, "any": [WHERE] + lists["any"]}
    if kind == "ban" and side == "for" and re.search(SCREENS, topic, re.I):
        lists = {**lists, "any": [MODERN] + [FREE_TIME] * bool(re.search(r"\b(school\w*|class\w*|children|child|minors?|teen\w*|kids|students?|under[- ]?(the age of )?\d+)\b", topic, re.I)) + lists.get("any", [])}
    if kind == "ban" and side == "for" and re.search(r"\b(children|child|minors?|teen\w*|kids|under[- ]?(the age of )?\d+)\b", topic, re.I):
        lists = {**lists, "any": [TAKEN_HOME] * bool(re.search(r"\b(social media|internet|instagram|tiktok|phones?|smartphones?)\b", topic, re.I)) + [(line[0], AGE_LIMIT) if line == THEM_TOO else line for line in lists.get("any", [])]}
    lists = {**lists, "any": [(YOURS[0], YOURS[2 if re.search(r"\b(death penalty|capital punishment|executions?|hanging)\b", topic, re.I) else 1])] + lists.get("any", [])}
    if side == "for" and kind in ("ban", "force"):
        lists = {**lists, "any": lists.get("any", []) + [FOR_ALL] + [NOTA, MY_VOTE] * bool(re.search(r"\bvot(e|es|ing)\b", topic, re.I))}
    pair = rivals(topic)
    named = {}
    if pair:
        lists = {**lists, "any": [(trigger, line) for mine, trigger, line in FOR_ONE if mine.search(pair[side != "for"])] + lists.get("any", [])}
        named = dict(zip(("mine", "theirs"), pair if side == "for" else pair[::-1]))
        named |= {f"is_{who}": "are" if re.search(r"[a-z]{2,}(?<!s)s$", name.split(" in ")[0].strip()) and not name.lower().endswith("ics") else "is" for who, name in list(named.items())}
        only = {who: set(words(named[who])) - set(words(named[other])) for who, other in (("mine", "theirs"), ("theirs", "mine"))}
    out = []
    for what, lines in lists.items():
        for trigger, line, *who in lines:
            if "{" in line and not named:
                continue
            about = (lambda said, w=who[0], o={"mine": "theirs", "theirs": "mine"}[who[0]]: bool(only[w] & set(words(said))) and not only[o] & set(words(said))) if who else None
            out.append((what, trigger and re.compile(trigger, re.I), line.format(**named) if named else line, about))
    return out
