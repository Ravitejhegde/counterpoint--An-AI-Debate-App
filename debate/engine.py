"""The debating brain. Pure code, no AI: reads the opponent, follows the topic, picks evidence and decides how to answer."""
import math
import re
from collections import Counter
from datetime import date

from .evidence import AGAIN, CITES, FOUND, gap, is_name as always_capital, learned, limit, names_source, origin, places, worth, year_of
from .meaning import ACTORS, related
from .stance import HAPPENED, LAWMAKING
from .reason import DIRECT, EXACT, hints, EXCEPTIONS, FEW_PEOPLE, FIRST, GOALS, INSTEAD, KINDS, MY_VOTE, REMEDY, WEAKNESS, aspects, logic, natural, setting, topic_kind, understand, values_in
from .sides import MAIN, BAN, FEW, rivals, FORCE, NOTHING, WEAK_LINK, claims, counts, is_poll, shows, speaks_of_effect, subjects
from .text import STOP, UNIT_WORDS, VALUE, fix_spelling, has_figure, measures, number_words, numbers, words
from .verify import CITED, SPEECH, SPEECH_WORDS

OTHER = {"for": "against", "against": "for"}
CONCEDES = re.compile(r"\b(i agree|you('re| are) right|fair (point|enough)|i (admit|accept|concede)|good point|that's true)\b|^\W*(yes|ok(ay)?|fine|sure|agreed|correct|true)\W*$", re.I)
SHIFTS = re.compile(r"\b(forget|leave (that|it) aside|anyway|what about|how about|talk(ing)? about|moving on|on the other hand|besides|and also)\b", re.I)
BACK = re.compile(r"\b(that|it|this|they|those|your|you said|same)\b", re.I)
REFERS = re.compile(r"\b(it|they|them|these|those|that|this)\b", re.I)
PROOF = r"(sources?|proofs?|prove|evidence|citations?|references?)"
ASKS_SOURCE = re.compile(rf"\b(any|your|the|have|show|give|what|which|where|no|need|got)\b[^.!?]{{0,30}}\b{PROOF}\b|\b(prove (it|that|this)|says who|who says|"
                         rf"where did you|how do you know|who told you|who (has |have |had )?(measured|found|checked|proved|counted|studied|tested|wrote|published) (it|that|this|so)|where is (it|that|this) from|are you sure|is (it|that|this) (really )?true)\b|^\W*{PROOF}\W*$|"
                         r"^\W*(\w+,? ){0,3}?(show|give|name|tell|send|quote|bring) (me|us) ((a|an|one|any|some|the|your|at least|single|real|good|proper|actual|scientific) )*(stud(y|ies)|research|data|papers?|reports?|figures?|numbers?|statistics|links?|websites?|articles?|surveys?)\W*$", re.I)
PROOF_OF = re.compile(rf"^\W*(?:(?:and|but|so|ok|okay|then|well|now),? )*(?:(?:can|could|will|would) you |please |just )*(?:what|which|any|where(?:'s| is| are)?|show|give|do you have|have you (?:got )?|is there|are there|name|tell)\b[^.?!]{{0,40}}?\b(?:{PROOF}|stud(?:y|ies)|research|data|figures?|numbers?)\b(?: do you have| have you got| is there| exists?)?,? "
                      r"(?:that|of|for|on|about|showing|shows?|which (?:says|shows|proves)|to show|to prove|where|behind)\b (?P<a>.+)$|\bprove (?:to me )?that (?P<b>.+)$|\b(?:how do you know|who (?:told|tells|says|said)(?: you| to you| us)?) (?:that )?(?!(?:so|it|that|this)\W*$)(?P<c>.{12,})$", re.I)
# "You are not understanding, I am saying ...": the argument is what follows.
META = re.compile(r"^\W*(?:(?:no|but|listen|look|hey|sorry|see),? )*(?:you(?:'re| are| r)? (?:not|don't|do not|didn't|did not|never) (?:understand\w*|understood|get(?:ting)?|listen\w*|hear\w*)(?: (?:me|my (?:point|question|argument)|it|what i (?:say|mean|said|am saying|meant)))?|listen(?: to me)?(?: carefully)?|let me (?:explain|repeat|say it again))[.,!:;]*\s+(?=\S+ \S+ \S+)", re.I)
SAYING = re.compile(r"^\W*(?:what )?(?:i am|i'm|i was|i) (?:just |only |not )?(?<!not )(?:saying|said|mean|meant|telling you|trying to say)(?: is)?(?: that)?[,:]?\s+(?=\S+ \S+ \S+)", re.I)
# What a debate comes down to in the end, by its setting.
KINDS_OF_STORY = next(pattern for name, pattern in KINDS if name == "anecdote")
SMALL_TALK = re.compile(r"^\W*(tell|sing|give) (me|us) (a|an|some)\b|^\W*(i|my) (?!(think|believe|say|mean|am sure|know|agree|disagree|doubt|child|children|son|daughter|student|teacher|school|boss|company|office|village|city|country|father|mother|sister|brother|friend|family|parents)\b)|\b(cricket|football|movie|film|song|joke|weather|raining|lunch|dinner)\b", re.I)
CALLED_OPINION = re.compile(r"\byour (own |personal )?(opinion|view|guess|imagination|idea|theory|assumption)\b", re.I)
PRINCIPLE = ("That is a principle, and a fair one.", "I respect that.", "Fine, as a principle.", "I hear that often.")
HARMFUL = re.compile(r"\b(alcohol|drink(?:ing)?|liquor|drugs?|smoking|cigarettes?|tobacco|weapons?|guns?|knives|gambling|fireworks|poison)\b", re.I)
NO = re.compile(r"\b(no|not|never|nobody|nothing|none|cannot|can't|\w+n't|rarely|hardly|seldom|little|few|without|fail\w*|struggle\w*|fell|fall\w*|drop\w*|declin\w*|less|lower|fewer|worse|poorer|reduc\w*)\b", re.I)
ALL_WELL = r"(nothing (bad |wrong |serious |terrible )?(has |ever |will )?(happen\w*|went wrong)|no harm|everything (is|was|went|goes) (fine|ok|okay|well|good|perfect\w*)|no ?(one|body) (was|is|got) (hurt|harmed))"
# "Most parents support it" is about the many who do, not about parents.
BELIEVERS = re.compile(r"\b(most|many|(the |a )?(vast |great )?majority of|nearly all|almost all|all|\d+ ?(%|per ?cent) of)( of)?( the| our)? (\w+ ){0,2}\w+s (also |really |now |still |do not |don[’']?t |did not |didn[’']?t )*(?=(want|support|like|believe|think|agree|accept|oppose|prefer|demand|favou?r|need|are (against|in favou?r|for|with))\b)", re.I)
PRICE = re.compile(r"\b(re-?sale|re-?sell\w*|second[- ]?hand|depreciat\w+|los(e|es|ing|t) (\w+ ){0,4}(price|value|worth)|expensive|costl(y|ier)|price\w*|purchase|upfront|too much to buy|afford\w*)\b", re.I)
PARTS = re.compile(r"\b(batter\w+|charg\w+|electricity|repair\w*|servic\w+|maintenance|spare parts?|fuel|petrol prices?|insurance)\b", re.I)
WHOLE_BILL = re.compile(r"\b(over|after|in|within) (a period of )?((about|roughly|nearly|just|only) )?\w+[- ](years?|months?)\b(?:[^.;]|\.(?=\d))*\b(less|cheaper|sav\w+|recover\w*|lower)\b|\b(less|cheaper|sav\w+|recover\w*|lower)\b(?:[^.;]|\.(?=\d))*\b(over|after|in|within) (a period of )?((about|roughly|nearly|just|only) )?\w+[- ](years?|months?)\b|\btotal cost of ownership\b|\blifetime cost", re.I)
ABSOLUTE = re.compile(rf"\b({ALL_WELL}|zero|never|always|completely|totally|no (pollution|emissions?|cost|risk|problems?))\b|\b100 ?(%|per ?cent)", re.I)

# Moves seen in real debates that carry no argument: an attack on the speaker, or a flat "wrong" with no reason.
PERSONAL = re.compile(r"\b(stupid|idiot|dumb|fool(ish)?|useless|liar|lying|shut up|you('re| are) (just |only )?(an? )?(bot|robot|machine|ai|computer|program|biased|paid))\b", re.I)
DISMISSES = re.compile(r"\b(wrong|nonsense|rubbish|false|not true|untrue|incorrect|disagree|don't (agree|accept|believe)|do not (agree|accept|believe)|lies?|ridiculous)\b|^\W*no( no)*\W*$", re.I)
ACCUSES = re.compile(r"\byou(?:'re| are) (?:just |only |always )?(?:defending|protecting|supporting|helping|siding with|on the side of) (?:the |a )?(?:criminals?|murderers?|rapists?|terrorists?|compan(?:y|ies)|rich|lazy|cheaters?|killers?)\b|\byou (?:have (?:no|zero)|don't have (?:any )?|do not have (?:any )?) ?(?:feelings?|heart|pity|sympathy|shame|humanity|compassion)\b|\byou (?:do not|don't|never) care\b", re.I)
NO_PROOF = re.compile(r"\b(no|not any|without|n't any|never any|zero) (\w+ )?(proof|evidence|stud(y|ies)|data|research)\b (that (?!(is|was)\b)\w+ \w+|which \w+|(for|of) (?!(that|this|it|your|what|any|anything)\b)\w+)|\bno(t a single)? (stud(y|ies)|research|evidence|data|survey) (has |have |had )?(ever )?(show(n|s|ed)?|prov(e|es|ed|en)|found|finds?) ", re.I)  # not "you have no proof for that", which asks for our source
HURT = re.compile(r"\bmy (own |little |best |elder |younger )?(friend|brother|sister|father|mother|uncle|aunt|neighbou?r|cousin|family|grand\w+|son|daughter|wife|husband|child|kids?|children|niece|nephew|student)\b[^.;]{0,40}\b("
                  r"bull(y|ied)|harass\w*|abus\w*|hurt|injur\w+|accident|attack\w*|threaten\w*|blackmail\w*|cheated|robbed|sick|ill|depress\w*|lonely|anxiety|cried|crying|cries|addict\w*|failed|(stopped|quit|gave up) (his |her |the )?(stud(y|ies|ying)|eating|sleeping|talking|playing|school|college|work(ing)?)|lost|suffer\w*|cancer|hospital|unemployed|fired|beaten)\b", re.I)  # somebody who tells this wants to be heard first
IDENTITY = re.compile(r"\bare you (really |actually |even |just )*(an? )?(human|real|person|people|man|woman|robot|bot|machine|ai|computer|program)\b|\bwho are you\b|\b(am i|i am|i'm) (talking|speaking|arguing) (to|with) an? \w+", re.I)
PINS = re.compile(r"^\W*((so|then|ok|okay|and|but|well|now|good|great|thanks?|thank you|finally|at last|at least|in the end|therefore|thus),? )*((do|did) )?you (now |finally |just |also |already |do |then |even )*(accept|agree|admit|concede|accepted|agreed|admitted|conceded)( it| this)?\b", re.I)
WANTS_PLAN = re.compile(r"\bwhat('s| is| are| do you| would you| should we| can we)\b.{0,20}\b(solutions?|alternatives?|suggest\w*|propos\w+|better (idea|plan|way)|do instead|other way|your plan)\b|\b(give|show|tell) (me|us) (a|your|any|another|some) (\w+ )?(solution|alternative|plan|way)\b|"
                        r"\bthen what (should|do|can|will) (we|you|people|they) do\b|\bhow (else )?(would|will|do|can|should) (you|we) (solve|fix|improve|stop|handle) (it|this|that|the)\b|\bwhat else can (we|you|be)\b|\bwhat (\w+ )?(punishment|rule|law|plan|system|method|way)s? (will|would|should|do|can|could) (you|we|they) (give|use|propose|suggest|have|want|put)\b|\bwhat (will|would|do|should) (you|we) (do|put|give|use) (then|instead|in its place)\b", re.I)
PLAN = {("abolish", "against"): "Keep it, and correct what is wrong with it.", ("abolish", "for"): "Nobody says there should be nothing in its place.", ("ban", "against"): "Clear rules, and people who see to it that they are kept. That stops the misuse and keeps the use.", ("force", "against"): "Make it easy and worth doing, and leave the choice to people.",
        ("should", "against"): "Fix what we have first. You want the change, so you have to show that it works.", "for": "It is the one on the table.", "compare": "Take the one that does better on the whole."}
LIFE = "Prison for life. It keeps people safe, and a mistake can still be put right."  # what takes the place of the death penalty
OFFERS_PLAN = re.compile(r"\b(teach\w*|educat\w+|train\w*|guid\w+|inform\w*|regulat\w+|limit\w*|improv\w+|encourag\w+|parental controls?|awareness|better rules?|stricter rules?|time limits?|punish\w*|fine)\b.*\binstead\b(?! of)|\binstead of (a |the |this )?(ban\w*|forc\w+|punish\w*|rule|law)\b|"
                         r"\b(better|enough) to (teach|educate|train|guide|inform|regulate|limit)\b|\b(would|is) (be )?(a )?(much )?better (solution|idea|way|answer)\b", re.I)
# Proof that one thing brings about the other, and not only that they go together.
TRIAL = re.compile(r"\b(randomi[sz]ed|experiment\w*|(?:control(?:led)?|clinical|field) (?:group|trial)|(?:after|since|following) (?:the|a|its|an?) (?:\S+ ){0,6}?(?:ban|law|rule|reform|abolition|introduction|change)|(?:cut|cutting|reduc(?:ed|ing)|limit(?:ed|ing)|giving up|gave up|quit(?:ting)?|stopp(?:ed|ing)) (?:their |the |its )?(?:\S+ ){0,3}?(?:use|usage|time|media|access)|took a break|abstain\w*)\b", re.I)
FOLLOWED = re.compile(r"\b(longitudinal|follow(?:ed|ing)[- ](?:up|them|\d)|over (?:the )?(?:\w+ )?(?:years|months|time)\b|cohort|tracking|tracked|panel (?:data|study)|years later|later in life|twins?)\b", re.I)
WORKS = re.compile(r"\b(work(s|ed|ing)?|succeed\w*|success\w*|fail\w*|useless|(in)?effective|pointless|no (use|effect|point)|chang(e|es|ed) (anything|nothing)|solv\w+|make(s)? (a |any |no )?difference)\b", re.I)
BODIES = re.compile(r"\b(law commission|election commission|supreme court|high court|unesco|unicef|world health organi[sz]ation|world bank|niti aayog|oecd|harvard|stanford|oxford|cambridge|microsoft|google|ncrb|university of [a-z]+)\b", re.I)
SUPPOSES = re.compile(r"^\W*((and|but|so|then),? )*(if|suppose|let us say|imagine)\b|\b(is|are|will be|would be) (more than )?enough\b", re.I)  # figures in these are examples, not claims
TRAGEDY = re.compile(r"\b(suicides?|kill(ed|ing)? (himself|herself|themselves|themself)|murder(s|ed)?|rap(e|es|ed))\b|\b(people|child|children|girls?|boys?|students?|man|men|wom[ae]n|farmers?|workers?|persons?|brother|sister|friend|son|daughter|mother|father|he|she|they|family|families|hundreds|thousands|lakhs|victims?)\b[^.;,]{0,25}\b(died|dies|die|dead|killed|lost (his|her|their) li(fe|ves)|(took|take|taken|taking) (his|her|their) (own )?li(fe|ves))\b", re.I)
ANY_COST = set(words("cost price money expensive cheap save pay afford high low much many more less"))
PEOPLE = re.compile(r"\b(i|we|you|people|students?|children|kids|pupils|workers?|employees?|staff|parents|teachers|everyone|everybody|all of (us|them)|famil(y|ies)|women|men|drivers|users|buyers|owners|patients|customers|indians|voters|citizens)\b", re.I)
AGES = re.compile(r"\b\d{1,2}[- ]?(?:years?|yrs?)[- ]?olds?\b|\bage[ds]?(?: of| between)? \d{1,2}(?:(?: ?- ?| to | and )\d{1,2})?\b|\b(?:class|grade|standard|section|article|under|over|above|below)[- ]\d{1,3}s?\b(?! ?(?:%|per|rs|rupees|lakh|crore|km|kilomet|thousand|million|rupee|minutes|hours|days))|\b\d{1,2}(?:st|nd|rd|th)\b", re.I)  # "a 14 year old boy": his age is no figure that needs a source
STEM = re.compile(r"(?<=\w{3})(?:ing|ers?|ed|es|s|e)$")
DANGER = re.compile(r"\b(fires?|explo\w+|burn\w*|blasts?|accidents?|crash\w*|shocks?|electrocut\w+|dangerous|unsafe)\b", re.I)
HELPS_PLAN = re.compile(r"\b(guid\w+|rules?|teach\w*|train\w*|regulat\w+|voluntar\w+|incentives?|instead|alternatives?|moderate\w*|limits?|awareness|encourag\w+|remind\w*|inform\w*)\b", re.I)
REPEAT = re.compile(r"^\W*(sorry|pardon|what|excuse me)?\W*((can|could) you |please )*(repeat|say (that|it) again|come again|pardon|i (didn't|did not|couldn't) (hear|catch|understand))\b|^\W*((what|sorry|pardon|huh|excuse me)\W*)+$", re.I)
ASKS_WHY = re.compile(r"^\W*(but )?(why|how)( is that| so| do you say( that| so)?| are you saying( that)?| come)?\W*$|\bwhat do you mean\b|\bexplain (that|it|yourself)\b", re.I)
GREETS = re.compile(r"^\W*(hi|hello|hey|good (morning|afternoon|evening)|namaste|can you hear me|are you (there|listening)|hello hello|mic test\w*|testing)\b(?!.*\b(because|should|ban|better)\b)", re.I)
ASKS_POSITION = re.compile(r"\bwhat('s| is| are)? (your|you) (point|argument|arguing|position|side|stand|opinion|view|claim|saying)\b|\bwhat are you (trying to say|arguing|saying)\b|\bwhich side are you\b|^\W*(start|begin|go ahead|you (start|first|go first))\W*$", re.I)
WANTS_HELP = re.compile(r"\bwhat (should|can|do|to) (i|we)? ?(say|answer|reply|ans|tell|argue)\b|\b(help me|give me (a|some) (hint|idea|point|argument)s?|i (don't|do not) know( what)?( to (say|answer))?)\b|\bhow (should|can|do) i (answer|reply|argue)\b", re.I)
LEAVES = re.compile(r"^\W*(thank(s| you)( very much| so much)?|bye|good ?bye|good night|see you|that('s| is) (all|enough))\W*(for (the|this|your) \w+)?\W*(bye|thank you)?\W*$", re.I)
SO_WHAT = re.compile(r"^\W*(so what|so|and|and then|then what|who cares|what next|(why|how) does (it|that|this) matter|what does (it|that|this) (even )?(mean|prove|show|change)|what is the point)\W*$", re.I)
COMPLAINS = re.compile(r"\b(you|u)( are|'re| just| only| always)* (keep(ing)?|repeat(ing)?|saying|say)\b.*\b(same|again|repeat\w*|over and over)\b|\b(say|saying|said|tell|telling|told|repeat\w*|ask|asking|asked)\b[^.]{0,30}\bagain and again\b|^\W*again and again\W*$|\bsame thing (again|every time)\b|\b(stop repeating|you already said|you said (that|this|it) (already|before))\b", re.I)
OTHER_PLACE = re.compile(r"\b(can't|cannot|can not|don't|do not|never|not|how can you|why do you) (you )?(compare|copy)\b|\b(evidence|sources?|proofs?|stud(y|ies)|figures?|numbers?|examples?|data|research) (is|are|comes?|came|was|were) (all |only |just |mostly )*(from|about) [A-Z]?\w+|\bnot (from |about |in )?[Ii]ndia\b|\b(is|are) (a )?(very |totally |completely |quite )?(small|rich|different|developed|foreign|western|tiny)(er)?( and \w+)?( rich| small)? (countr(y|ies)|nations?|places?|cultures?|society)\b|"
                         r"\b([Ww]e are|[Tt]his is|[Ii]ndia is|[Hh]ere it is) (not \w+|(very |totally |completely |quite )?different)\b", re.I)
SELLERS = r"(compan(?:y|ies)|industry|sellers?|blogs?|websites?|lobby\w*|businesses|funded|sponsored|marketing|advertis\w+|agents?|manufacturers?|paid)"
DOUBTS_SOURCE = re.compile(rf"\b(this|that|your|these|those|such) (\w+ )?(stud(y|ies)|sources?|reports?|research|surveys?|data|evidence|figures?|numbers?|proofs?|facts?)\b.{{0,30}}\b{SELLERS}\b|\b(that|it|this) is (only |just )?(one|a single) (company|school|study|city|place|firm|case)\b|" r"\b(this|that|your|the|these|those|such) (\w+ )?(stud(y|ies)|sources?|reports?|research|surveys?|data|evidence|website|figures?|numbers?)\b.{0,30}\b(old|outdated|biased|fake|small|unreliable|wrong|false|foreign|paid|weak|not (reliable|true|real|valid|indian|from india|enough|good)|from (england|america|abroad|another country|uk|us)|only one)\b|"
                           r"\b(this|that|your|the|these|those) (\w+ )?(stud(y|ies)|report|research|survey|data) (is |was |has |have )?(only|just|merely)? ?(looked|looks|covers?|covered|asked|includes?|included|studied|tested|counts?|counted|about|on|in|from) (at |only |just )*\w+|\b(only|just) one (study|report|survey|source)\b|\b(i|we) (don't|do not|can't|cannot) (trust|believe) (that|this|your|the) (\w+ )?(study|source|report|research|survey|data|website|number|figure)", re.I)
QUESTION = re.compile(r"\?\s*$|\b(what|how) about\b|^\W*((and|but|so|ok|okay|yes|no|well|right|then|now|tell me|fine),? )*(what|how|why|when|where|who|which|do|does|did|is|are|can|could|will|would|should|have|has) (you|it|the|that|this|they|about|is|are|do|does|if|we|there)\b", re.I)
EMPTY = set(words("stupid idiot dumb fool foolish useless liar lying lie lies bot robot machine ai computer program biased paid wrong nonsense "
                  "rubbish false true untrue incorrect disagree agree accept believe ridiculous totally completely absolutely talking point"))

TELLING = set(words("slow fast hour minute hard available ignore lose"))  # everyday words that still give a reason: "electric cars are slow"
VAGUE = set(words("model models drive driver drivers happen during school class classroom day week use using used work working start stop help show different like every many new old big small life world problem good bad"))
MANNER = set(words("late early daily nightly often hardly easily badly really even much more most less nowadays today ok okay well yes"))  # how or when, but not what
UNITS = set(words("rs inr usd rupee rupees dollar dollars lakh lakhs crore crores km kilometre kilometres percent year years hour hours minute minutes around about only"))


def kinds(text):
    """What the figures in a text measure. A share and a price must never be compared with each other."""
    found = {"%" for kind, _ in numbers(text) if kind == "%"}
    if re.search(r"[₹$€£]|\b(rs|inr|usd|rupees?|dollars?|lakhs?|crores?)\b", text, re.I):
        found.add("money")
    for unit, name in ((r"km|kilomet(er|re)s?", "distance"), (r"years?", "years"), (r"minutes?|hours?", "time")):
        if re.search(rf"\d\s*(-\s*\d+\s*)?({unit})\b", text, re.I):
            found.add(name)
    return found or {"count"}


def subject(text):
    """What a sentence with a figure is about, without the units."""
    return set(words(text)) - UNITS


def in_sentence(name):
    """A subtopic name inside a sentence: "EV Purchase Cost" becomes "EV purchase cost"."""
    return " ".join(w if w.isupper() else w.lower() for w in name.split())


def why_question(position):
    """Turns the opponent's position into a question they have to answer: "So why should smartphones be banned in schools?"."""
    m = re.match(r"(.+?) (should|must|can|could|will|would|is|are|has|have|do|does) (not )?(.+)$", position.strip().rstrip("."))
    if not m or len(m.group(1).split()) > 6:
        return None
    who, helper, no, rest = m.groups()
    who = who if who.split()[0].isupper() else who[0].lower() + who[1:]
    if helper in ("is", "are", "has", "have") and not no:
        return f"So how {helper} {who} {rest}?"
    return f"So why {helper} {who} {'not ' if no else ''}{rest}?"


class Index:
    """BM25 search over the evidence cards."""

    def __init__(self, cards):
        self.cards = []
        self.df = Counter()
        for card in cards:
            self.add(card)

    def add(self, card):
        # What the listener hears counts fully. The rest of the quote and the subtopic label only help a different wording find it.
        body = Counter(words(card["point"]))
        rest = set(words(card["quote"])) | set(words(card["subtopic"] + " " + card["keywords"]))
        tf = {w: body[w] + (0.5 if w in rest else 0) for w in set(body) | rest}
        self.cards.append((card, tf, sum(tf.values())))
        self.df.update(tf.keys())

    def idf(self, word):
        n = len(self.cards)
        return math.log(1 + (n - self.df[word] + 0.5) / (self.df[word] + 0.5))

    def score(self, weights):
        average = sum(length for *_, length in self.cards) / max(1, len(self.cards))
        out = []
        for card, tf, length in self.cards:
            s = sum(weight * self.idf(w) * tf[w] * 2.2 / (tf[w] + 1.2 * (0.4 + 0.6 * length / average))
                    for w, weight in weights.items() if w in tf)
            out.append((s, card))
        return sorted(out, key=lambda x: -x[0])


class Engine:
    PROVEN = ("measured", "survey")
    LONGEST = 42  # words in a spoken answer, about 16 seconds. Real debaters answered in 24 on average.
    FITS = 0.34  # from comparing real arguments with the evidence they were about, by hand

    def __init__(self, pack, ai_side, meaning=None):
        self.pack, self.side, self.meaning = pack, ai_side, meaning
        self.index = Index(pack["cards"])
        self.topic_words = set(words(pack["topic"]))
        self.spelled = [w for w in re.findall(r"[a-z]{3,}", pack["topic"].lower()) if set(words(w))]  # the topic's words as they are written
        self.actors = ACTORS - {w for w in ACTORS if self.index.df[w] < 0.12 * len(pack["cards"])}  # "women" says little in a debate about women, and a lot elsewhere
        self.issues = set(words(" ".join(pack.get("issues", ())))) - self.topic_words  # what the preparation expected both sides to talk about
        self.used = Counter()
        self.seen = {}           # what each sentence is about, worked out once
        self.phrases = Counter()  # how often each stock wording was used
        self.last = []           # evidence cited in our latest answer
        texts = [f"{c['quote']} {c['point']} {c['subtopic']} {c['keywords']}" for c in pack["cards"]] + [pack["topic"], *pack.get("issues", ())]
        self.vocabulary = {w for t in texts for w in re.findall(r"[a-z]+", t.lower())} | SPEECH_WORDS
        plain_words = {w.capitalize() for t in texts for w in re.findall(r"\b[a-z]+\b", t)}
        self.names = {w for t in texts for w in re.findall(r"(?<=[a-z,;] )[A-Z][\w'’-]+", t)} - plain_words  # words that always have a capital
        self.focus = None        # subtopic being argued now
        self.trail = Counter()   # fading memory of what was discussed
        self.stated = []         # figures the opponent gave: (their words, content words, kinds, values)
        self.arguments = []      # everything the opponent argued so far
        self.ignored = []        # findings of ours that the opponent heard and never dealt with
        self.said = []           # our latest answer, word for word
        self.waiting = None      # our latest point, until the opponent deals with it
        self.turns, self.pressed, self.asked = 0, -2, -9  # nobody has to answer our opening before giving their own first reason
        self.reasoned = False    # True if our last answer was only logic, without evidence
        self.outcome = next(found for about, found in MAIN if about.search(pack["topic"]))
        self.empty = 0           # how many answers in a row had no evidence of ours
        self.measure = topic_kind(pack["topic"]) in ("ban", "force", "should")  # a rule somebody wants to bring in
        self.logic = logic(pack["topic"], ai_side)  # attacks on their logic we have not used yet
        mine = {c["id"] for c in pack["cards"] if c["stance"] == ai_side}
        self.answers = [a for a in (pack.get("answers") or {}).get(ai_side, []) if set(a["cards"]) <= mine]  # written by the AI before the debate and checked by our code
        self.spent = set()       # prepared answers already given
        if meaning:
            meaning.learn([self.core(c["point"]) for c in pack["cards"]] + [c["point"] for c in pack["cards"]] + [pack["topic"]] + [self.core(a["to"]) for a in self.answers], 3)

    @property
    def position(self):
        return self.pack[self.side]

    @property
    def against_us(self):
        return self.pack[OTHER[self.side]]

    def cards(self, side=None):
        return [c for c, *_ in self.index.cards if side in (None, c["stance"])]

    # ---- Reading the opponent ----

    def core(self, text):
        """The text without the topic's own words and without "students", "people" and the like. In a debate about phones in schools,
        every sentence is about phones and schools, so only the rest shows what a sentence is really saying."""
        common = self.topic_words | self.actors
        return re.sub(r"\s+", " ", re.sub(r"[A-Za-z][A-Za-z'’]*", lambda m: "" if set(words(m[0])) & common else m[0], text)).strip(" ,.;:?!") or text

    def why(self, said, core=None):
        """Why the opponent says it, seen in the light of this topic. `core` is the part that carries the argument."""
        why = understand(said, self.topic_words)
        if core and core != said and values_in(core, self.topic_words):
            why["values"] = values_in(core, self.topic_words)
            why["value"] = why["values"][0]
        kind, abroad = why["kind"], places(said) - places(self.pack["topic"]) - {"India"}  # this is where the app is used, so India is never "elsewhere"
        trade = re.search(r"\b(imports?|importing|exports?|exporting|depends? on|buys? (\w+ ){0,3}from|from (other|foreign)|to (other|foreign))\b", said, re.I)  # about dealing with them, not about how they live
        here = re.search(r"\b(but|while|whereas|and)( in)? (we|us|our|here|india\w*)\b", said, re.I)  # "Norway is rich, but we are poor" is about us
        if not trade and not here and kind in ("claim", "cause", "popularity", "principle", "prediction") and (abroad or re.search(r"\b(other|foreign|developed|western|rich) countries\b|\babroad\b", said, re.I)):
            return {**why, "kind": "elsewhere", "place": sorted(abroad)[0] if abroad else "other countries"}
        if kind == "practical" and not (self.measure and self.side == "for"):
            ours, rival, _ = subjects(self.pack["topic"])
            mine, other = (ours, rival) if self.side == "for" else (rival, ours)
            if not (rival and mine & set(words(said)) and not other & set(words(said))):  # "how will you stop cheating in online exams?" asks how to do what we are for
                kind = "claim"
        if self.measure and kind in ("claim", "cause", "prediction") and re.search(r"\b(will|would|going to)\b(?! (you|we)\b)", said, re.I):
            kind = "expectation"
        return {**why, "kind": kind}

    def weakness(self, move, mine=None):
        """What is weak about this kind of argument, or None if there is nothing left to say about it in this debate."""
        why = move["why"]
        if why["kind"] == "elsewhere" and mine and why.get("place") in places(mine["quote"] + " " + mine["point"]):  # their own example speaks for us
            left = [line for line in ("Then look at what happened there.", "And how did that go? Look.") if not self.phrases[line]]
            self.phrases[left[0] if left else ""] += 1
            return left[0] if left else None
        if why["kind"] == "elsewhere" and mine and self._abroad(mine):
            return None  # we cannot say that other countries do not count, and then name one ourselves
        left = [line for line in WEAKNESS.get(why["kind"], ()) if not self.phrases[line]]
        if why["kind"] == "authority" and not re.search(r"\b(stud(y|ies)|research\w*|reports?|surveys?|scientists?)\b", move["said"], re.I):
            left = left[::-1]  # a famous name, not a study
        harmful = why["kind"] == "analogy" and HARMFUL.search(move["said"])
        if why["kind"] == "elsewhere" and re.search(r"\b(gave up|giv(en|ing) up|fail\w*|stopped|dropped|lifted|ended|reversed|did(n't| not) work|abandon\w*|scrapped|regret\w*)\b", move["said"], re.I):
            left = [line for line in ("That it failed there does not mean it has to fail here.",) if not self.phrases[line]]
        if harmful and mine and self._useful(mine):
            left = [f"{'Alcohol' if harmful[0].lower().startswith(('drink', 'liquor')) else harmful[0].capitalize()} can only do harm. This can also be of use."] + left
        if not left:
            return None
        self.phrases[left[0]] += 1
        here = sorted(places(self.pack["topic"]))
        return left[0].format(there=why.get("place"), here=f"in {here[0]}" if here else "everywhere") if why["kind"] == "elsewhere" else left[0]

    def _useful(self, card):
        """True if a finding shows that the very thing they want banned can do good."""
        return subjects(self.pack["topic"])[2] < 0 and card["stance"] == "against" and not NOTHING.search(card["quote"]) and not BAN.search(card["quote"])

    def _abroad(self, card):
        """True if a finding comes from another country than the one we debate about."""
        here = places(self.pack["topic"])
        return bool(here and places(card["quote"] + " " + card["point"]) - here)

    @staticmethod
    def _proof_of(said):
        """What they want to see proved, or None: "Show me a study that office workers do more"."""
        m = PROOF_OF.search(said)
        rest = (m["a"] or m["b"] or m["c"]).strip(" ?.!") if m else ""
        return rest if len(set(words(rest)) - SPEECH) > 1 else None

    def bottom_line(self):
        """An unused result of ours on what the whole question comes down to: marks for a school, output for an office."""
        told = [c for c in self.cards() if self.used[c["id"]]]
        options = [c for c in self.cards(self.side) if not self.used[c["id"]] and c.get("kind", "measured") in self.PROVEN and self._main(c) and len(c["point"].split()) <= 32 and not any(self.same_finding(c, t) for t in told)]
        return max(options, key=lambda c: (not NOTHING.search(c["point"]), worth(c)), default=None)  # "no difference" is a weak answer to somebody who says that all went well

    def _main(self, card):
        return bool(self.outcome.search(card["point"]))

    def _wrong_place(self, said):
        """True if the opponent says that what we told from another country does not count here."""
        ours = [c for c in self.cards(self.side) if self.used[c["id"]]]
        return bool(ours) and bool(places(self.pack["topic"])) and bool(OTHER_PLACE.search(said)) and any(self._abroad(c) for c in ours) and bool(places(said) or re.search(r"\b(foreign|abroad|other countr\w+|western|different|compare)\b", said, re.I))

    def _from_another_place(self, said):
        """The best finding of ours from here, or else from a country they have not ruled out."""
        here, out = places(self.pack["topic"]), places(said) - places(self.pack["topic"])
        told = {p for c in self.cards(self.side) if self.used[c["id"]] for p in places(c["quote"] + " " + c["point"])} - here
        found = {c["id"]: places(c["quote"] + " " + c["point"] + " " + (c.get("source") or "")) for c in self.cards(self.side)}
        options = [c for c in self.cards(self.side) if found[c["id"]] and not found[c["id"]] & (out or told) and not self.used[c["id"]] and c.get("kind", "measured") in self.PROVEN and len(c["point"].split()) <= 30]
        return sorted(options, key=lambda c: (not found[c["id"]] & here, -worth(c)))[:1]

    def _from_here(self, card):
        """True if the topic names no country, or the finding names the same one."""
        here = places(self.pack["topic"])
        return not here or bool(places(card["quote"] + " " + card["point"]) & here)

    def aspects(self, text):
        """What a sentence is about at its core. The topic's own words are left out: in a debate about the death penalty everything is about death."""
        if text not in self.seen:
            self.seen[text] = aspects(re.sub(r"[A-Za-z][A-Za-z'’]*", lambda m: "" if set(words(m[0])) & self.topic_words else m[0], text))
        return self.seen[text]

    def fits(self, said):
        """How well each card fits what was said: {id: score}. About 0.35 and up means it speaks about the same thing."""
        fit, average = self._alike(BELIEVERS.sub("", said))
        about = self.aspects(said)
        if about:
            for c in self.cards():
                other = self.aspects(c["point"])
                if other and not about & other:
                    fit[c["id"]] -= 0.2
        return fit, average

    def _alike(self, said):
        mine = set(words(said)) - self.topic_words - self.actors - SPEECH
        mine -= UNITS if mine - UNITS - ANY_COST else set()  # "a new battery costs 5 lakh" is about the battery, not about lakhs
        shared = {c["id"]: min(3, len(mine & set(words(c["point"])))) for c in self.cards()}
        found = self.meaning.likeness(self.core(said), [self.core(c["point"]) for c in self.cards()]) if self.meaning and mine else None
        if not found:  # words alone: a rare word in common says a lot, a frequent one little
            out = {}
            for c in self.cards():
                body = set(words(c["point"]))
                rare = sum(min(0.3, 0.1 * self.index.idf(w)) for w in (mine & body) - VAGUE)
                out[c["id"]] = rare + 0.09 * min(2, len(mine & set(words(c["subtopic"] + " " + c["keywords"])))) + min(0.46, 0.36 * related(mine - body, body - mine, mine & body)) + 0.4 * len(mine & body) / max(1, len(mine))
            return out, None
        average = sum(found) / len(found)
        return {c["id"]: 1.5 * s - average + 0.1 * shared[c["id"]] + 0.12 * min(2, related(mine, set(words(c["point"])))) for c, s in zip(self.cards(), found)}, average

    def read(self, said):
        """Work out what the opponent did and which evidence it touches."""
        said = fix_spelling(said, self.vocabulary, self.spelled)
        plain_said, corrected = SAYING.sub("", META.sub("", said)), bool(META.match(said))
        said = plain_said[:1].upper() + plain_said[1:] if plain_said != said else said
        content = words(said)
        fresh = [w for w in content if w not in self.topic_words and w not in SPEECH]
        shifting = bool(SHIFTS.search(said))
        weights = Counter()
        # After "forget X", only what follows matters. In "X is true, but Y", the argument is Y.
        parts = []
        spoken = re.split(r"(?<=[.!?])\s+", said)
        turn = next((i for i, sentence in enumerate(spoken) if i and re.match(r"(but|however|still|yet)\b", sentence, re.I)), None)
        for i, sentence in enumerate(spoken):
            if turn and i < turn:  # "You said turnout goes up. But does it make better governments?"
                parts.append((sentence, True))
                continue
            before, but, after = re.match(r"(.*?)(?:,\s*|\s+)(but|however|yet)\s+(.*)|(.*)", sentence, re.S).groups()[:3]
            missing = None if but else re.match(r"(.*\b(?:only|just)\b.+?),?\s+(and not|not|never)\s+(?:about |at |on |for )?(.+)", sentence, re.S)
            if missing:  # "you only care about marks, not about happiness": the argument is happiness
                before, but, after = missing.groups()
            parts += [(before, True), (after, False)] if but and (missing or len(words(before)) > 1 and len(words(after)) > 1) else [(sentence, False)]
        core = []
        for part, granted in parts:
            dismissed = granted or re.search(r"\b(forget|leave)\b", part, re.I) and len(parts) > 1
            if not dismissed:
                core.append(part)
            for w in words(part):
                weights[w] = max(weights[w], 0.15 if dismissed else 0.25 if w in self.topic_words or w in SPEECH else 0.5 if w in self.actors else 1.0)
        # "But that costs too much": a short reply leans on what was being discussed.
        if len(set(fresh)) < 3 and BACK.search(said) and not shifting:
            for w, weight in self.trail.items():
                weights[w] = max(weights[w], 0.45 * weight)
        core = [re.sub(r"\b(?:is|are|it's|life is) not (?:only|just|all) (?:about |for )?\w+\W*$", "", part) or part for part in core]  # "school is not only marks": the argument is not marks
        meaning = hints(" ".join(core) or said)
        fit, average = self.fits(f"{' '.join(core) or said} {meaning}".strip())
        for w in set(words(meaning)) - self.topic_words:
            weights[w] = max(weights[w], 0.6)
        # A card is about what was said if it shares words that carry the point, not just the topic's own words, or if it means nearly the same.
        meant = {w for w, weight in weights.items() if weight >= 0.4 and w not in self.topic_words}
        touched, by_subtopic = [], Counter()
        for score, card in self.index.score(weights):
            in_quote = len((meant - self.actors) & set(words(card["point"])))
            in_label = len((meant - self.actors) & set(words(card["subtopic"] + " " + card["keywords"])))
            if in_quote or in_label or fit[card["id"]] >= self.FITS:
                touched.append((min(6, score) + 8 * fit[card["id"]], card, in_quote))
        touched.sort(key=lambda t: -t[0])
        for score, card, _ in touched[:10]:
            # The best card decides; more cards on the same subtopic add only a little.
            by_subtopic[card["subtopic"]] += 0.3 * score if by_subtopic[card["subtopic"]] else score
        for name in by_subtopic:  # naming the subtopic itself is the clearest sign
            by_subtopic[name] *= 1 + 0.7 * len(meant & set(words(name)))
        focus = by_subtopic.most_common(1)[0][0] if by_subtopic else self.focus
        # Outside the subject being argued, one shared word is weak proof ("charged" in a card about emissions).
        about = [(s, c) for s, c, q in touched if q > 1 or c["subtopic"] == focus or fit[c["id"]] >= self.FITS]
        known = {w for w in fresh if self.index.df[w]}
        coverage = len(known) / len(set(fresh)) if fresh else 1.0
        off = not set(content) & self.topic_words and not REFERS.search(said) and coverage <= 0.34 and not numbers(said) and max(fit.values(), default=0) < self.FITS
        off = off and not re.match(r"^\W*((and|but|so|ok|then),? )*(what|how) about\b", said, re.I)  # that asks for an answer, even in a few strange words
        off = off and not (self.measure and re.search(FEW_PEOPLE, said, re.I))
        off = off and not self._exact({"said": said}) and not set(content) & self.issues  # nor is it off topic if there is an answer to these very words
        off = off and not {STEM.sub("", w) for w in content} & {STEM.sub("", w) for w in self.topic_words}  # "voted" is about voting
        if off:  # nothing in common by words. To call a real argument off topic is the worse mistake, so only what is clearly far away counts.
            near = average is not None and self.meaning.likeness(said, [self.pack["topic"]] + [c["point"] for c in self.cards()])
            off = max(near) < 0.2 if near else bool(QUESTION.search(said) or SMALL_TALK.search(said))
        return {"said": said, "corrected": corrected, "granted": " ".join(part for part, granted in parts if granted), "fresh": fresh, "weights": weights, "about": about, "focus": focus, "fit": fit, "average": average, "coverage": coverage, "off": off,
                "shifted": bool(self.focus and focus != self.focus), "concedes": bool(CONCEDES.search(said)),
                "asks_source": bool(ASKS_SOURCE.search(said)) and not NO_PROOF.search(said) and len(set(fresh)) < 3 and not numbers(said),
                "question": bool(QUESTION.search(said)), "why": self.why(said, f"{' '.join(core)} {meaning}".strip()), "absolute": bool(ABSOLUTE.search(said)),
                "claims": set() if KINDS_OF_STORY.search(said) or SUPPOSES.search(said) else {v for _, v in numbers(AGES.sub(" ", said))} | (number_words(said) if len(said) > 20 else set())}

    def check_claim(self, move):
        """Compare a figure the opponent gave with our sources. Says 'match' only when both number and subject agree."""
        if not move["claims"]:
            return None
        if move["question"] and not has_figure(re.sub(rf"\b(for|in|after|every|within) (\w+ )?{VALUE}[ -](years?|months?|weeks?|days?|hours?|minutes?)\b", " ", move["said"], flags=re.I)):
            return None  # "Why should we feed him for forty years?" gives a time, and claims nothing
        stated, fresh, best = measures(AGES.sub(" ", move["said"])), set(move["fresh"]) - UNIT_WORDS, None
        for score, card in move["about"][:8]:
            told = set(words(card["quote"]))
            own, pairs = fresh & told, [(a, b) for a in stated for b in measures(card["quote"]) if a[0] == b[0]]
            same = [a for a, b in pairs if a[1] <= b[2] and b[1] <= a[2]]
            if same and own and len(own | set(words(move["said"])) & self.topic_words & told) >= 2 and (own - ANY_COST or any(a[0].startswith("money") for a in same)):
                return {"verdict": "match", "card": card}
            # "That is not the figure I have" must be about the very same thing: nearly all their words, or a price per km against a price per km.
            pairs = [(a, b) for a, b in pairs if a != ("%", 50.0, 50.0) or re.search(r"\b(50|fifty)\b", move["said"])]  # "half the lesson" is a way of speaking
            if best is None and card["stance"] != "neutral" and own and pairs and (len(own) >= max(2, 0.6 * len(fresh)) or any("/" in a[0] for a, _ in pairs)):
                best = {"verdict": "differs", "card": card}
        return best or {"verdict": "unknown", "card": None}

    def supported(self, move, claim):
        """The opponent's best evidence for what they just said: a real finding if there is one, else a guess or an opinion. None if they only assert it."""
        if claim and claim["verdict"] == "match" and claim["card"]["stance"] == OTHER[self.side]:
            return claim["card"]
        mine = set(words(move["said"])) - self.topic_words - self.actors - SPEECH - VAGUE - UNITS - MANNER
        known = set(words(" ".join(c["quote"] for c in self.cards())))
        new = [w for w in mine - known if not related({w}, known)]  # words none of the evidence speaks about
        named = set(words(hints(move["said"], True))) - self.topic_words - UNITS  # "resale is bad": a study calls it the price that is retained

        special = (mine | named) - ANY_COST  # what the remark is about, apart from being dear or cheap

        def same_subject(c):  # to say "your source" about a card, it must really be about this: a word in common, or nearly the same meaning
            if self._misses(move, c):
                return False
            point = set(words(c["point"] + " " + c["quote"]))
            if special and not special & point and not related(special - point, point - special, special & point):
                return False  # "the battery is costly to replace" is not proven by a finding on the price of the car
            meant = mine | named if move["why"]["kind"] in ("claim", "cause") and move["why"]["value"] in self.values(c) else mine
            common = len(meant & point) + related(meant - point, point - meant, meant & point)
            return move["fit"][c["id"]] >= self.FITS and (common > bool(new) or not new and move["fit"][c["id"]] >= 0.5)

        near = [c for c in self.cards(OTHER[self.side]) if same_subject(c) and c.get("kind", "measured") != "background"]
        return max(near, key=lambda c: (c.get("kind", "measured") in self.PROVEN, move["fit"][c["id"]] + 0.05 * worth(c)), default=None)

    def attack(self, move, only_exact=False, granted=False):
        """An attack on the logic of what was said, if one is left that fits. Each is used once. One made for these very words comes first.
        `granted`: we have just said "yes, but", so we cannot doubt the very same thing."""
        said, about = move["said"], "remedy" if REMEDY.search(move["said"]) else "problem"
        fitting = [a for a in self.logic if a[0] in (about, "any") and (a[1] is None or a[1].search(said)) and (a[3] is None or a[3](said))]
        if granted:
            fitting = [a for a in fitting if not re.match(r"You praise|Is that so for", a[2])]
        if not PEOPLE.search(said):
            fitting = [a for a in fitting if not a[2].startswith("Is that so for everyone")]
        exact = [a for a in fitting if a[1]]
        share = self._share(said)
        if share:
            self.phrases["the rest"] += 1
            return f"Then {100 - share} percent still do not. Is that a small number?"  # their own figure, seen from the other side
        found = (exact or ([] if only_exact else sorted(fitting, key=lambda a: a[3] is None)) or [None])[0]
        if not found:
            return None
        self.logic = [a for a in self.logic if a[2] != found[2]]
        return found[2]

    def _share(self, said):
        """How many do it already, if they say so against a rule that is to reach everyone: "turnout is already 66 percent". Used once."""
        m = re.search(r"\balready\b.*?\b([4-9]\d) ?(%|per ?cent)|\b([4-9]\d) ?(%|per ?cent).*?\balready\b", said, re.I)
        return int(m[1] or m[3]) if m and self.side == "for" and topic_kind(self.pack["topic"]) in ("force", "should") and not self.phrases["the rest"] else None

    def has_reply(self, move):
        """True if there is something to say to these very words, so that there is no need to go back to our last point."""
        if any(not self.phrases[line] for line in WEAKNESS.get(move["why"]["kind"], ())):
            return True
        return bool(self._exact(move))

    def _exact(self, move):
        """An unused attack made for these very words, or None."""
        about = "remedy" if REMEDY.search(move["said"]) else "problem"
        if self._share(move["said"]):
            return FIRST[0]  # there is one: see attack()
        return next((a[2] for a in self.logic if a[1] and a[0] in (about, "any") and a[1].search(move["said"])), None)

    def contradiction(self, move):
        """The opponent's own earlier sentence, if it gave another figure for the same thing."""
        now, content, measured = move["claims"], subject(move["said"]), kinds(move["said"])
        if len(now) != 1 or len(content) < 2:
            return None
        for text, earlier, kind, values in reversed(self.stated):
            if kind == measured and values != now and len(content & earlier) / len(content | earlier) > 0.75:
                return text
        return None

    def again(self, move):
        """True if the opponent argued the same thing before."""
        mine = set(words(move["said"]))
        if len(mine) < 3 or not self.arguments:
            return False
        if any(len(mine & old) / max(1, len(mine | old)) > 0.8 for old in map(set, map(words, self.arguments))):
            return True
        close = self.meaning.likeness(move["said"], self.arguments[-8:]) if self.meaning else None
        return bool(close) and max(close) > 0.9

    # ---- Choosing evidence ----

    def _choose(self, scored, stance, count, fresh_only=True):
        """Best cards for one side: on the point, and a result before an opinion. Never pairs two on the same subtopic, whose figures may clash."""
        options = [(s + 1.3 * worth(c) + 1.2 * self._names_both(c) - 0.08 * max(0, len(c["point"].split()) - 18) - (0 if fresh_only else 3 * self.used[c["id"]]), c)
                   for s, c in scored if c["stance"] == stance and not (fresh_only and self.used[c["id"]])]
        if fresh_only:
            told = [c for c in self.cards() if self.used[c["id"]]]
            options = [(s - 4 * any(self.same_finding(c, t) for t in told), c) for s, c in options]
        out = []
        for _, c in sorted(options, key=lambda x: -x[0]):
            if all(c["url"] != o["url"] and c["subtopic"] != o["subtopic"] for o in out):
                out.append(c)
            if len(out) == count:
                break
        return out

    def same_finding(self, a, b):
        """True if two sources report the same thing, so that telling both would sound like saying it twice."""
        x, y = set(words(a["point"])) - self.topic_words, set(words(b["point"])) - self.topic_words
        shared = len(x & y) / max(1, min(len(x), len(y)))
        close = self.meaning.likeness(a["point"], [b["point"]]) if self.meaning and shared >= 0.4 else None
        return shared >= 0.4 and close[0] > 0.72 if close else shared >= 0.5

    def _names_both(self, card):
        """How much of the topic the card speaks to. A comparison beats a loose fact."""
        return len(self.topic_words & set(words(card["quote"]))) / max(1, len(self.topic_words))

    def strongest(self, count):
        """Our best unused points overall: first what the rule itself did, then what the question comes down to."""
        def force(c):
            shown = has_figure(c["point"]) or CITES.search(c["point"]) and re.search(FOUND, c["point"], re.I) or NOTHING.search(c["point"])
            close = gap(c["point"])  # "8.7 tons against 9.7" is no way to open a debate
            return c.get("merit", 8) + 2 * self._of_rule(c) + self._main(c) + (0 if shown else -2) - 2 * bool(close and close < 1.2) - 1.5 * bool(re.search(r"\b(small|slight\w*|modest\w*|marginal\w*|minor|some)\b", c["point"], re.I))
        return self._choose([(force(c), c) for c in self.cards()], self.side, count)

    def _of_rule(self, card):
        """True if a finding tells what the rule we debate did or did not do, and not only what is wrong with things as they are."""
        if not self.measure or card.get("kind", "measured") not in self.PROVEN or LAWMAKING.search(card["point"]) and not HAPPENED.search(card["point"]):
            return False
        said, rule = re.sub(r"\bwithout\b", "", card["point"], flags=re.I), FORCE if topic_kind(self.pack["topic"]) == "force" else BAN
        return bool(rule.search(said) or TRIAL.search(said)) and bool(NOTHING.search(said) or speaks_of_effect(self.pack["topic"], said))

    def _denies(self, move):
        """Our finding that looked for the very thing they say and found nothing. No answer is more direct."""
        about, denied = self.aspects(move["said"]), bool(NOTHING.search(move["said"]))  # "there was no difference": then a finding that there was one
        options = [c for c in self.cards(self.side) if not self.used[c["id"]] and not self._misses(move, c) and c.get("kind", "measured") in self.PROVEN and bool(NOTHING.search(c["point"]) or WEAK_LINK.search(c["point"])) != denied and move["fit"][c["id"]] >= self.FITS
                   and about & self.aspects(c["point"]) and len(c["point"].split()) <= 28]
        return max(options, key=lambda c: move["fit"][c["id"]] + 0.05 * worth(c), default=None)

    def _cause(self):
        """Our best finding that shows what leads to what: something was changed, or people were followed over time."""
        options = [c for c in self.cards(self.side) if c.get("kind", "measured") in self.PROVEN and (TRIAL.search(c["quote"]) or FOLLOWED.search(c["quote"])) and len(c["point"].split()) <= 32]
        return max(options, key=lambda c: (not self.used[c["id"]], bool(TRIAL.search(c["quote"])), worth(c)), default=None)

    def reply_with(self, move, theirs=None):
        """The one piece of our evidence that answers this best. There is always one, as long as our side has any evidence at all."""
        if move["why"]["kind"] == "analogy" and HARMFUL.search(move["said"]):  # "alcohol is banned too": what separates the two is that this one can do good
            useful = [c for c in self.cards(self.side) if self._useful(c) and not self.used[c["id"]] and len(c["point"].split()) <= 28]
            if useful:
                return max(useful, key=lambda c: c.get("merit", 8) + worth(c))
        value = move["why"]["value"]
        argued = {c["subtopic"] for c in self.cards() if self.used[c["id"]]}
        quoted = theirs and set(words(theirs["quote"]))
        named = {b.lower() for b in BODIES.findall(move["said"])}  # "the Law Commission rejected it": what the same body says for us is the best answer
        works = self.measure and (WORKS.search(move["said"]) or NO_PROOF.search(move["said"])) and (REMEDY.search(move["said"]) or FORCE.search(move["said"]) or not set(move["fresh"]) - set(words("work fail help useless")))  # "a ban will not work": then what a ban did
        all_well = re.search(ALL_WELL, move["said"], re.I)  # "nothing bad happened": then what came out of it
        dear = PRICE.search(move["said"]) and not PARTS.search(move["said"])  # what it costs to buy or to sell is answered with the whole bill
        scored = []
        for c in self.cards(self.side):
            if theirs and quoted == set(words(c["quote"])):
                continue  # the other half of the very finding we are answering is already in "Yes, but"
            if self._granted(move, c):
                continue
            fit = 10 * move["fit"][c["id"]] + (0 if move["why"]["kind"] != "elsewhere" else 5 * self._of_rule(c) if move["why"].get("place") in places(c["quote"] + " " + c["point"]) else -6 * self._abroad(c)) + 5 * (move["why"]["kind"] == "popularity" and counts(c, move["said"])) + 2 * (c["subtopic"] == move["focus"]) + (2 if value and value in self.values(c) else 0) + (4 if works and self._of_rule(c) else 0) + (4 if all_well and self._main(c) else 0) + (4 if dear and WHOLE_BILL.search(c["point"]) else 0) - (4 if move["why"]["kind"] != "popularity" and is_poll(c) else 0) + (6 if named and named & {b.lower() for b in BODIES.findall(c["point"] + " " + (c.get("source") or ""))} else 0) - (c["subtopic"] in argued) * (1 if move["fit"][c["id"]] >= 0.25 else 2.5)  # with nothing on the point itself, at least say something new
            scored.append((fit, c))
        scored = scored or [(move["fit"][c["id"]], c) for c in self.cards(self.side)]
        fresh = (self._choose(scored, self.side, 1) or [None])[0]
        old = [c for _, c in scored if self.used[c["id"]] == 1 and c not in self.last and move["fit"][c["id"]] >= self.FITS]
        if old and (not fresh or move["fit"][fresh["id"]] < 0.25 or not self.on_point(move, fresh)):  # what we said before answers this better than an unrelated new fact
            return max(old, key=lambda c: move["fit"][c["id"]])
        measured = [c for c in old if c.get("kind", "measured") in self.PROVEN]
        if measured and fresh.get("kind", "measured") not in self.PROVEN:  # and a result, told twice, is better than a guess
            return max(measured, key=lambda c: move["fit"][c["id"]])
        return fresh or (self._choose(scored, self.side, 1, fresh_only=False) or [None])[0]

    def _granted(self, move, card):
        """True if they have granted this already and argue something else: "turnout goes up, but they will press any button" is not answered by "turnout goes up"."""
        if not move["granted"]:
            return False
        granted, told = set(words(move["granted"])), set(words(card["point"])) - self.actors - self.topic_words - SPEECH - VAGUE
        return bool(told & granted) and not told & (set(words(move["said"] + " " + hints(move["said"]))) - granted)

    def values(self, card):
        return values_in(card["point"], self.topic_words)

    def _misses(self, move, card):
        """True if the opponent spoke of something that only a finding on the very same thing can answer, and this is not one."""
        wanted = self.aspects(move["said"]) & EXACT
        return bool(wanted and not wanted & self.aspects(card["point"]))

    def on_point(self, move, card):
        """True if our card speaks about the same thing the opponent did."""
        value = move["why"]["value"]
        if card and (move["why"]["kind"] == "popularity" and counts(card, move["said"]) or self._main(card) and re.search(ALL_WELL, move["said"], re.I)):
            return True
        if not card or self._misses(move, card) and (self.aspects(card["point"]) or move["fit"][card["id"]] < 0.6):
            return False
        top = self.values(card)[:1]
        return move["fit"][card["id"]] >= self.FITS or bool(value) and value in top and move["fit"][card["id"]] >= 0.2 or bool(set(top) & set(move["why"]["values"][:3])) and move["fit"][card["id"]] >= 0.28

    def prepared(self, move, theirs):
        """An answer written before the debate, if it fits what was just said."""
        left = [a for i, a in enumerate(self.answers) if i not in self.spent and not all(self.used[i] for i in a["cards"])]
        if not left:
            return None
        mine = set(words(move["said"])) - self.topic_words - self.actors - SPEECH
        close = self.meaning.likeness(self.core(move["said"]), [self.core(a["to"]) for a in left]) if self.meaning and move["average"] is not None else None
        best, chosen = self.FITS, None
        for n, a in enumerate(left):
            shared = min(3, len(mine & set(words(a["to"]))))
            fit = 1.5 * close[n] - move["average"] + 0.1 * shared if close else 0.17 * shared + 0.1 * related(mine, set(words(a["to"])))
            if theirs and a.get("card") == theirs["quote"]:
                fit += 0.15
            if fit > best:
                best, chosen = fit, a
        return chosen

    @staticmethod
    def about_its_name(card):
        """True if the listener would connect the card with the name of its subtopic."""
        name, point = set(words(card["subtopic"])), set(words(card["point"]))
        return bool(name & point or related(name, point))

    def _unanswered(self, move):
        """Our last point, if the opponent moved on without dealing with it. Asked at most once every four turns."""
        card = self.waiting
        if not card or self.turns - self.pressed < 4 or move["question"]:
            return None
        if f"[{card['id']}]" not in " ".join(self.said) or card.get("kind", "measured") not in self.PROVEN or len(card["point"].split()) > 18:
            return None  # only a result they really heard, and short enough to say again
        return None if self._deals_with(move, card) else card

    @staticmethod
    def _deals_with(move, card):
        """True if what the opponent said has to do with this finding."""
        return card["subtopic"] == move["focus"] or any(c["id"] == card["id"] for _, c in move["about"]) or move["fit"][card["id"]] > 0.25

    def plan(self, said):
        """Decide the answer: strategy, the evidence allowed, and whether a web lookup would help."""
        if self.meaning:
            self.meaning.new_turn()
        move = self.read(said)
        said = move["said"]
        claim = self.check_claim(move)
        unsupported = bool(claim) and claim["verdict"] == "unknown"
        bare = not set(move["fresh"]) - EMPTY and not move["claims"]
        short = len(words(said)) < 4
        clash = self.contradiction(move)
        theirs = ours = answer = unanswered = None
        if IDENTITY.search(said):
            strategy = "identity"
        elif REPEAT.search(said) and self.said:
            strategy = "repeat"
        elif WANTS_HELP.search(said) and not move["claims"]:
            strategy = "help"
        elif GREETS.search(said) and short:
            strategy = "greet"
        elif LEAVES.search(said):
            strategy = "leave"
        elif ASKS_POSITION.search(said) and len(set(move["fresh"]) - EMPTY) < 2:
            strategy = "position"
        elif self._wrong_place(said):
            strategy = "elsewhere"
        elif DOUBTS_SOURCE.search(said) and self.last:
            strategy = "defend"
        elif PINS.search(said) and self.said:
            strategy = "pinned"
        elif self._proof_of(said):
            strategy = "show"
        elif WANTS_PLAN.search(said) and not move["claims"]:
            strategy = "alternative"
        elif move["asks_source"] or CALLED_OPINION.search(said) and len(set(move["fresh"])) < 3 and not ASKS_POSITION.search(said):
            strategy = "source"
        elif COMPLAINS.search(said):
            strategy = "fresh"
        elif SO_WHAT.search(said) and self.said:
            strategy = "so_what"
        elif ASKS_WHY.search(said):
            strategy = "explain"
        elif self.measure and OFFERS_PLAN.search(said):
            strategy = "other_plan"
        elif move["why"]["kind"] == "causation":
            strategy = "cause"
        elif bare and PERSONAL.search(said) or ACCUSES.search(said) and not move["claims"]:
            strategy = "personal"
        elif bare and DISMISSES.search(said) and not move["concedes"]:
            strategy = "dismissed"
        elif clash:
            strategy = "contradiction"
        elif move["concedes"] and not unsupported and (bare or len(set(move["fresh"])) < 4):
            strategy = "press"
        elif not set(move["fresh"]) - EMPTY and not set(words(said)) & TELLING and not move["claims"] and not move["question"] and set(words(said)) & self.topic_words and move["why"]["kind"] == "claim":
            strategy = "bare"  # they only repeat their side of the question
        elif not move["fresh"] and not move["about"] and not move["claims"] and not set(words(said)) & self.topic_words and move["why"]["kind"] != "popularity" or move["off"]:
            strategy = "steer"
        else:
            theirs = self.supported(move, claim)
            if move["absolute"] and not (claim and claim["verdict"] == "match"):
                theirs = None  # "zero", "always": the evidence never goes that far
            if move["why"]["kind"] in ("anecdote", "popularity", "practical", "analogy") and not move["claims"]:
                theirs = None  # one experience, many believers or a comparison is not the finding itself
            stated = claim and claim["card"] and claim["verdict"] != "unknown" and not move["why"]["kind"] in ("anecdote", "popularity")
            if stated:  # they gave a figure for something that a source of ours has measured
                theirs = claim["card"] if claim["card"]["stance"] == OTHER[self.side] else None
            ours = claim["card"] if stated and claim["card"]["stance"] == self.side else self.reply_with(move, theirs)
            denial = None if claim and claim["verdict"] == "match" else self._denies(move)
            if denial and theirs:
                ours, theirs = denial, None  # both sides have a finding on this very thing, so ours comes first
            proves = NO_PROOF.search(said) and ours and ours.get("kind", "measured") in self.PROVEN and (self.on_point(move, ours) or (REMEDY.search(said) or topic_kind(self.pack["topic"]) == "ban" and self.side == "for") and self._of_rule(ours))
            if proves or self._share(said):
                theirs = None  # "there is no proof that it helps": there is, and we have it
            strategy = "again" if self.again(move) else "rebut" if stated and not theirs else "no_source" if self._share(said) else "rebut" if proves or denial and ours is denial else "concede" if theirs else "rebut" if self.on_point(move, ours) else "no_source"
            principle = move["why"]["kind"] == "principle"
            same_goal = ours and move["why"]["value"] and move["why"]["value"] in self.values(ours)
            exact = self._exact(move)
            if strategy == "concede" and exact == MY_VOTE[1]:
                strategy, theirs = "no_source", None
            if strategy == "rebut" and (not claim or claim["verdict"] == "unknown" and exact in FIRST + DIRECT) and (exact and (principle or self.used[ours["id"]] or exact in EXCEPTIONS or exact in FIRST or claim and exact in DIRECT or exact.startswith("Money alone") and "money" not in self.values(ours)) or principle and not same_goal and move["fit"][ours["id"]] < self.FITS + 0.25):
                strategy = "no_source"  # an answer to these very words beats a fact told before, and a principle is not answered with a figure
            if strategy != "again" and exact not in DIRECT and not move["question"] and move["why"]["kind"] not in ("analogy", "practical") and claims(self.pack["topic"], said) == self.side and (not claim or claim["verdict"] == "unknown") and not re.search(r"\b(if|unless|suppose|even)\b", said, re.I):
                strategy, theirs = "own_goal", None  # they have just argued for our side
                ours = None if ours and self.used[ours["id"]] else ours  # nothing to tell twice when they do our work
            if strategy in ("concede", "rebut", "no_source"):
                own = exact in DIRECT or claim and claim["verdict"] != "unknown" or move["why"]["kind"] not in ("claim", "cause")  # our own words fit these better
                answer = None if own else self.prepared(move, theirs)
                direct = strategy in ("rebut", "concede") and not self.used[ours["id"]] and move["fit"][ours["id"]] >= self.FITS
                unanswered = None if answer or direct or strategy == "no_source" and self.has_reply(move) else self._unanswered(move)  # going back to our last point is for when we have nothing better

        if strategy == "source":
            proof = [] if self.reasoned else [c for c in self.last if c["stance"] == self.side]
            cards = [c for c in proof if c.get("kind", "measured") in self.PROVEN] or proof[:1]
            if not any(c.get("kind", "measured") in self.PROVEN for c in cards):
                cards += [c for fresh in (True, False) for c in self._choose([(1 + 4 * (c["subtopic"] == self.focus), c) for c in self.cards()], self.side, 9, fresh) if c.get("kind", "measured") in self.PROVEN][:1]
        elif strategy == "repeat":
            cards = list(self.last)
        elif strategy in ("personal", "dismissed", "identity", "so_what"):
            cards = [c for c in self.last if c["stance"] == self.side][-1:]
        elif strategy == "defend":  # the source they doubt, and a second one that says something for us
            doubted = [c for c in self.last if c["stance"] == self.side][-1:]
            old = bool(re.search(r"\b(old|outdated|before (covid|corona|the pandemic))\b", said, re.I))
            others = [c for c in self._choose([(4 * (c["subtopic"] == doubted[0]["subtopic"]) if doubted else 0, c) for c in self.cards()], self.side, 9)
                      if c.get("kind", "measured") in self.PROVEN and c not in doubted]
            if old:  # too old: then a newer one
                others = sorted(others, key=lambda c: -(year_of(c) or 0))
            elif re.search(rf"\b{SELLERS}\b", said, re.I):  # from people who sell it: then one from people who do not
                others = [c for c in others if learned(c)] or others
            cards = doubted + others[:1]
        elif strategy == "show":
            asked, options = self._proof_of(said), [c for c in self.cards(self.side) if c.get("kind", "measured") in self.PROVEN]
            if self.outcome.search(asked):  # "that they learn more" is about results, so only results prove it
                options = [c for c in options if self._main(c)] or options
            fit = self.fits(asked)[0]
            weak = not NO.search(asked)  # who asks for proof that it is better is not answered with "no difference"
            rule = REMEDY.search(asked) or FORCE.search(asked)  # proof that a ban helps is what a ban did
            cards = sorted(options, key=lambda c: -(10 * fit[c["id"]] + 1.3 * worth(c) + 5 * bool(rule and self._of_rule(c)) + 1.5 * self._main(c) - 2 * bool(self.used[c["id"]]) - 6 * bool(weak and NOTHING.search(c["point"]))))[:1]
            move["fit"] = fit
        elif strategy == "elsewhere":
            cards = self._from_another_place(said)
        elif strategy == "cause":
            cards = [c for c in [self._cause()] if c]
        elif strategy == "other_plan":
            fits = [c for c in self._choose([(1, c) for c in self.cards()], self.side, 9) if HELPS_PLAN.search(c["point"]) and c.get("kind", "measured") in self.PROVEN]
            cards = self.strongest(1) if self.side == "for" else fits[:1]
        elif strategy == "pinned":
            rest = PINS.sub("", said).strip(" ,.?!")
            theirs = self.supported(move, claim) if len(words(rest)) > 1 else None
            cards = [c for c in (theirs, self.reply_with(move, theirs)) if c]
        elif strategy == "alternative":
            fits = [c for c in self._choose([(1, c) for c in self.cards()], self.side, 9) if HELPS_PLAN.search(c["point"]) and c.get("kind", "measured") in self.PROVEN]
            cards = fits[:1] if topic_kind(self.pack["topic"]) in ("ban", "force") and self.side == "against" else [c for c in [self.reply_with(move)] if c] if setting(self.pack["topic"]) == "abolish" else self.strongest(1)
        elif strategy == "fresh":
            cards = self.strongest(1)
        elif strategy in ("press", "position", "greet", "bare"):
            cards = [c for c in [self.reply_with(move)] if c]
        elif strategy == "explain":
            same = [c for c in self.cards(self.side) if self.last and c["subtopic"] == self.last[-1]["subtopic"] and not self.used[c["id"]]]
            cards = sorted(same, key=worth, reverse=True)[:1] or [c for c in [self.reply_with(move)] if c]
        elif answer:
            by_id = {c["id"]: c for c in self.cards()}
            cards = [by_id[i] for i in answer["cards"] if i in by_id]
        else:
            if unanswered:
                ours = unanswered
            cards = [c for c in (theirs, ours) if c]
        if strategy in ("source", "repeat", "personal", "dismissed", "identity", "explain", "help", "greet", "leave", "position", "defend", "fresh", "so_what", "elsewhere", "pinned", "alternative", "show", "cause", "other_plan"):
            claim = None
        if claim and claim["card"] and claim["card"]["id"] not in {c["id"] for c in cards}:
            cards.append(claim["card"])
        bottom = self.bottom_line() if strategy == "no_source" and not unanswered and not answer else None
        if bottom and bottom not in cards:
            cards.append(bottom)
        return {"strategy": strategy, "move": move, "cards": cards, "ours": [c for c in cards if c["stance"] == self.side],
                "theirs": [c for c in cards if c["stance"] == OTHER[self.side]], "claim": claim, "clash": clash, "answer": answer, "true": bool(theirs), "bottom": bottom,
                "limit": theirs and limit(theirs, said, self.pack["topic"]), "unanswered": unanswered,
                "look_up": strategy in ("no_source", "rebut") and move["why"]["kind"] in ("claim", "cause", "authority") and not move["question"]
                and (unsupported or move["coverage"] < 0.5) and len(set(move["fresh"])) > 2}  # searches are limited, so only for a fact that can be checked

    def remember(self, plan, cited, spoken=()):
        self.turns += 1
        strategy, move = plan["strategy"], plan["move"]
        told_again = {c["id"] for c in self.last} if strategy in ("dismissed", "personal", "so_what", "identity", "source", "repeat", "defend") else set()
        if spoken:
            self.said = list(spoken)
        if plan["unanswered"] or strategy in ("dismissed", "personal", "so_what", "repeat"):  # our point was just told again, so leave it for a while
            self.pressed = self.turns - 1
        if plan["answer"]:
            self.spent.add(self.answers.index(plan["answer"]))
        if move["claims"] and move["fresh"]:
            self.stated.append((move["said"].strip(), subject(move["said"]), kinds(move["said"]), move["claims"]))
        if strategy in ("concede", "rebut", "no_source", "again", "cause", "other_plan"):
            self.arguments.append(move["said"])
        for c in self.ignored[:]:
            if self._deals_with(move, c):
                self.ignored.remove(c)
        if self.waiting and self.waiting not in self.ignored and strategy in ("concede", "rebut", "no_source") and not self._deals_with(move, self.waiting):
            self.ignored.append(self.waiting)
        mine = [c for c in plan["ours"] if c["id"] in cited]
        if mine:
            self.waiting = mine[-1]
        elif strategy in ("no_source", "contradiction"):
            self.waiting = None
        if strategy not in ("identity", "repeat", "help", "source", "leave") and any(c["id"] in cited for c in plan["cards"]):
            self.last = [c for c in plan["cards"] if c["id"] in cited]
        if strategy not in ("identity", "repeat", "help", "source", "leave", "personal", "dismissed", "so_what"):
            self.reasoned = not mine
        self.empty = 0 if mine else self.empty + (strategy == "no_source")
        self.focus = move["focus"]
        self.trail = Counter({w: v * 0.5 for w, v in self.trail.items() if v > 0.2})
        for w in move["fresh"]:
            self.trail[w] = 1.0
        for card_id in set(cited) - told_again:  # "my point still stands" is not telling it once more
            self.used[card_id] += 1

    def closing(self, unsourced=()):
        """A short closing statement, as at the end of a formal debate. It adds no new argument: only what was told here and what was left open."""
        if self.turns < 2:
            return []
        strong = lambda cards: sorted((c for c in cards if c.get("kind", "measured") in self.PROVEN), key=lambda c: (len(c["point"].split()) > 22, -worth(c)))  # noqa: E731
        told = strong(c for c in self.cards(self.side) if self.used[c["id"]])
        open_ones = strong(c for c in self.ignored if self.used[c["id"]])
        theirs = strong(c for c in self.cards(OTHER[self.side]) if self.used[c["id"]])
        out = [f"Let me close. I say {self._inside(self.position.rstrip('.'))}."]
        if open_ones:
            out += ["You never answered this.", self.tell(open_ones[0], False)]
        rest = [c for c in told if c not in open_ones[:1] and c["subtopic"] not in {o["subtopic"] for o in open_ones[:1]}] or [c for c in told if c not in open_ones[:1]]
        if rest and (not open_ones or len(open_ones[0]["point"].split()) + len(rest[0]["point"].split()) < 45):
            out += ["And this still stands." if open_ones else "My strongest proof still stands.", self.tell(rest[0], False)]
        if theirs:
            why_not = limit(theirs[0], "", self.pack["topic"])
            out.append(f"You had a real finding too, but {re.sub(r'^your source', 'your own source', why_not) if why_not else 'one finding is not the whole question'} [{theirs[0]['id']}].")
        elif unsourced and len(unsourced[-1].split()) <= 16:
            out.append(f"You said “{unsourced[-1].strip().rstrip('.!?')}”, and I still have no source for that.")
        return out + ["The proof is on your screen, so judge that and not the speaker.", "Thank you for a good debate."]

    # ---- Wording ----

    def pick(self, *options):
        """The wording used least so far in this debate. Real debaters do not repeat a stock phrase every turn."""
        turn = self.turns
        order = options[turn % len(options):] + options[:turn % len(options)]
        choice = min(order, key=lambda o: self.phrases[o])
        self.phrases[choice] += 1
        return choice

    def _inside(self, sentence):
        """The sentence as part of a longer one: without its capital, unless it is a name."""
        first, second = (sentence.split() + ["", ""])[:2]
        is_name = first in self.names or always_capital(first) or sum(ch.isupper() for ch in first) > 1 or second[:1].isupper() and sum(ch.isupper() for ch in second) < 2 and first.lower() not in SPEECH_WORDS | STOP or first == "I"
        return sentence if is_name else sentence[0].lower() + sentence[1:]

    def tell(self, card, intro=True):
        """Our evidence as a person would say it: who found it, then what. The exact quote is on the screen."""
        point = card["point"].rstrip(".")
        source = card.get("source") or ""
        if intro and source and not source.startswith("the website") and not names_source(point) and len(point.split()) <= 24:
            if card.get("own"):
                lead = self.pick("Your own document says it: ", "This is in the document you gave me: ") if source == "your document" else self.pick(f"According to {source}, ", f"Your own document, by {source[13:]}, says " if source.startswith("the study by ") else f"Your own document, from {source}, says ")
            else:
                lead = self.pick(f"According to {source}, ", f"{source[0].upper()}{source[1:]} reports that ")
            point = lead + (point if lead.endswith(": ") else self._inside(point))
        return f"{point} [{card['id']}]."

    def point(self, card):
        """What our evidence shows, said once before the evidence itself. A fact alone does not tell the listener why it matters."""
        text = shows(card, self.pack["topic"])
        if not text or self.phrases[text]:
            return None
        self.phrases[text] += 1
        return text

    def hook(self, plan):
        """A short question that hands the turn back, on two turns out of three."""
        if self.turns - self.asked < 2 and self.turns % 3 == 2:
            return None
        self.asked = self.turns
        whole = why_question(self.against_us)
        if whole and self.turns % 4 == 0:
            return whole
        return self.pick("How do you explain that?", "What is your answer to that?", "If your side is right, why does that happen?", "Which of your facts answers that?")

    def compose(self, plan, ideas=()):
        """The answer in natural speech. The words of the evidence stay exactly as they are."""
        evidence = [c["point"].rstrip(".")[4:44] for c in plan["cards"]] + list(ideas)
        lines = self._compose(plan, ideas)
        said = plan["move"]["said"]
        if plan["strategy"] in ("rebut", "concede", "no_source", "own_goal") and not self.phrases["tragedy"] and not plan["move"]["claims"] and not re.search(r"\b(less|fewer|reduc\w+|sav(e|es|ed|ing)|prevent\w*)\b", said, re.I) and any(
                not set(words(m[0])) & self.topic_words for m in TRAGEDY.finditer(said)):  # nobody answers a death with "yes, but"
            self.phrases["tragedy"] += 1
            measure = {"ban": "a ban", "force": "this rule", "should": "this"}.get(topic_kind(self.pack["topic"]))
            told = [line for line in lines if CITED.search(line) and not re.match(r"(yes|true|granted|i know that one),? but", line, re.I)]
            rest = told[-1:] or [line for line in lines if not line.endswith("?")][-1:] or lines[-1:]
            asks = self.side == "against" and measure and setting(self.pack["topic"]) != "abolish"
            if plan["strategy"] == "own_goal":
                return ["That is terrible.", "And it is just what I am talking about."] + [natural(line) for line in told[-1:] or [self.tell(c) for c in plan["ours"][:1]]]
            lines = ["That is terrible." if rest[0].startswith("Nobody") else "That is terrible, and nobody denies it."] + [f"But would {measure} have prevented it?"] * bool(asks) + rest
        elif plan["strategy"] in ("rebut", "concede", "no_source") and HURT.search(said) and not self.phrases["sorry"]:
            self.phrases["sorry"] += 1
            told = WEAKNESS["anecdote"]
            lines = ["I am sorry to hear that."] + (["But one case does not show what happens to most people."] + lines[1:] if lines[0] in told else lines)
            if sum(len(line.split()) for line in lines) > self.LONGEST + 6 and lines[-1].endswith("?"):
                lines.pop()
        elif plan["strategy"] == "own_goal" and HURT.search(said):  # what happened to them speaks for our side, but nobody is thanked for that
            lines = ["I am sorry to hear that.", "It is just what I am talking about."] + lines[1:]
        if plan["move"].get("corrected") and plan["strategy"] in ("rebut", "concede", "no_source", "own_goal", "steer"):
            lines = [self.pick("I did understand you.", "I heard you the first time.")] + lines
        return [line if line in self.said or any(e in line for e in evidence) else natural(line) for line in lines]

    def _compose(self, plan, ideas=()):
        """Write the answer without any AI, from the checked points. Short, our own evidence always included, and the opponent's never recited."""
        pick, ours, theirs, strategy, claim, move = self.pick, plan["ours"], plan["theirs"], plan["strategy"], plan["claim"], plan["move"]
        why, mine = move["why"], plan["ours"][0] if plan["ours"] else None
        position = self.position.rstrip(".")
        if plan["answer"]:
            lines = list(plan["answer"]["lines"])
            if "[E" not in lines[0] or re.match(r"(yes|true|granted|but|no|not|that|it|even|only|still|fine|sure|agreed|maybe|perhaps)\b", lines[0], re.I):
                return lines  # it begins as a reply does
            return [pick("Yes, but that is only one side of it.", "True, but that does not settle the question.", "Granted, but you are leaving out the other half.") if plan["true"] else pick("I see it differently.", "The evidence points the other way.")] + lines
        if strategy == "identity":
            return ["I am an AI, and I will not pretend otherwise.", "But judge the argument, not who is making it."] + ([f"My point stands: {self._inside(self.tell(mine, False))}"] if mine else [])
        if strategy == "repeat":
            return list(self.said)
        if strategy == "greet":
            return [pick("Yes, I can hear you.", "Hello, I am listening."), f"I say {self._inside(position)}.", "Give me your first reason."]
        if strategy == "leave":
            return ["Thank you, that was a good debate.", "Press End debate to see the evidence for both sides."]
        if strategy == "help":
            return [pick("Here is one you could use against me.", "Try this one on me."), ideas[0] if ideas else "Ask me to prove my last point."]
        if strategy == "position":
            return [f"I say {self._inside(position)}."] + (["My reason is this.", self.tell(mine)] if mine else [])
        if strategy == "source":
            proven = [c for c in ours if c.get("kind", "measured") in self.PROVEN]
            before = [] if self.reasoned else [c for c in proven if c in self.last]
            if before:
                c = before[-1]
                if OTHER_PLACE.search(move["said"]) and places(move["said"]):  # "your evidence is from Switzerland", and it is not
                    return ["No, it is not.", f"It comes from {c.get('source') or c['domain']} [{c['id']}]."]
                asked = re.match(r"^\W*((and|but|so|ok|then),? )*(who|where|which|what|how)\b", move["said"], re.I)  # "yes" is no answer to "who told you that?"
                return ["No, it is not my opinion."] * bool(CALLED_OPINION.search(move["said"])) + [pick("Yes.", "Yes, I can.", "Of course.")] * (not asked and not CALLED_OPINION.search(move["said"])) + [f"It comes from {f'{first}, and I have it from ' if (first := origin(c)) else ''}{c.get('source') or c['domain']} [{c['id']}].", "The exact sentence is on your screen, and you can open it and check me."]
            if ours and ours[0] in self.last and not self.reasoned:
                out = [f"Not fully. {limit_of_ours(ours[0])} [{ours[0]['id']}]."]
            else:
                out = ["No, my last answer was an argument, not a finding."]
            return out + (["But this one is measured.", self.tell(proven[0])] if proven else [])
        if strategy == "explain":
            return [pick("Because of this.", "Here is why.")] + ([self.tell(mine)] if mine else [f"Because I say {self._inside(position)}."])
        if strategy in ("personal", "dismissed"):
            opener = pick("That is about me, not about the question.", "Attack my argument, not me.") if strategy == "personal" else pick("You reject it, but you give no reason.", "Saying no is not an answer.")
            if not mine:
                return [opener, f"The question is: {self.pack['topic']}"]
            if len(mine["point"].split()) > 18:  # nobody wants to hear a long sentence twice
                return [opener, f"My last point still stands, and its source is on your screen [{mine['id']}].", pick("Which part of it is wrong?", "What do you have against it?")]
            return [opener, f"My point stands: {self._inside(self.tell(mine, False))}", pick("Which part of it is wrong?", "What do you have against it?")]
        if strategy == "defend":
            known = [n for kind, n in numbers(ours[0]["quote"]) if kind == "" and 1990 <= n <= 2100] if ours else []
            online = ours and re.search(r"/(20[12]\d)/", ours[0]["url"])
            here = sorted(places(self.pack["topic"]))
            old = re.search(r"\b(old|outdated|before (covid|corona|the pandemic))\b", move["said"], re.I)
            when = year_of(ours[0]) if ours else None
            covid = re.search(r"\bbefore (covid|corona|the pandemic)\b", move["said"], re.I)
            if old and when and ours[0] in self.last and when >= (2021 if covid else date.today().year - 5):
                return [f"It is from {when}{', so after Covid began' if covid else ''} [{ours[0]['id']}].", pick("What in it is out of date?", "What has changed since then?")] + ([self.tell(ours[1])] if len(ours) > 1 and not covid else [])
            if old and len(ours) > 1 and (year_of(ours[1]) or 0) > (year_of(ours[0]) or 9999):
                if ours[0] not in self.last:
                    return ["Then take a newer one."] + [self.tell(ours[0]), "Is that new enough?"]
                return [f"It is from {year_of(ours[0])}, yes [{ours[0]['id']}].", pick(f"Then take a newer one.", f"Then here is one from {year_of(ours[1])}."), self.tell(ours[1]), pick("Is that new enough?", "What do you say to that one?")]
            if re.search(rf"\b{SELLERS}\b", move["said"], re.I) and ours:
                if learned(ours[0]):
                    return [f"This one comes from {ours[0].get('source') or 'a study'}, not from people who sell something [{ours[0]['id']}].", pick("So it still needs an answer.", "Who paid for it changes nothing in the figures. Show me what is wrong with them.")]
                if len(ours) > 1 and learned(ours[1]):
                    return [pick("Then take one from people who sell nothing.", "Then leave that one out, and take this."), self.tell(ours[1]), "What is wrong with that one?"]
            if re.search(r"\bis (only |just )?(one|a single) (company|school|study|city|place|firm|case)\b", move["said"], re.I) and len(ours) > 1:
                return [pick("One is more than you have shown so far.", "Then take a second one.")] + [self.tell(ours[1]), pick("How many do you need?", "And what have you got against it?")]
            if known and old:
                out = [f"It is from {int(max(known))}, and I say so openly [{ours[0]['id']}]."]
            elif online and re.search(r"\b(old|outdated)\b", move["said"], re.I):
                out = [f"It was published in {online[1]} [{ours[0]['id']}]."]
            elif re.search(r"\b(foreign|another country|abroad|other countr(y|ies)|not (from )?(india|indian|here)|from (england|america|europe|the us|the uk|us|uk))\b", move["said"], re.I):
                out = [f"Then show me one from {here[0] if here else 'here'} that says the opposite."]
            else:
                out = [pick("Then show me a better one that says the opposite.", "Every source has limits. Where is yours?")]
            return out + (["And it does not stand alone.", self.tell(ours[1])] if len(ours) > 1 else ["Until then, it stands."])
        if strategy == "elsewhere":
            here = sorted(places(self.pack["topic"]))[0]
            if mine:
                there = sorted(places(mine["quote"] + " " + mine["point"] + " " + (mine.get("source") or "")) - {here})
                return [pick(f"Then take one from {here}.", f"Then let us look at {here}.") if self._from_here(mine) else pick(f"Then take {there[0]}, another country altogether.", f"Then look at {there[0]}."), self.tell(mine), pick("How many countries do you need?", "Is that one also too different?") if not self._from_here(mine) else "What do you say to that one?"]
            return [pick("People are not so different that nothing can be learned from others.", "Every country can learn from another."), f"But you are welcome to show me one from {here} that says the opposite."]
        if strategy == "pinned":
            told = plan["theirs"][0] if plan["theirs"] else None
            if told:
                why_not = limit(told, move["said"], self.pack["topic"])
                out = [pick("I accept what was measured, not what you make of it.", "That one finding, yes. Your conclusion, no.") + f" [{told['id']}]"] + ([f"And {why_not}."] if why_not else [])
            else:
                out = [pick("No, I never said that.", "I have not said that, and you have not proved it.")]
            return out + (["What you still have to answer is this." if self.used[mine["id"]] else pick("Now you: do you accept this?", "But here is something for you to answer."), self.tell(mine)] if mine else [f"I say {self._inside(position)}."])
        if strategy == "show":
            if not mine:
                return ["I have a reason for it, but no study.", "And what is your proof for the opposite?"]
            if self.used[mine["id"]]:
                return [pick("You have had it already. Once more, then.", "I gave it to you, and I give it to you again."), self.tell(mine), "What is wrong with it?"]
            close = move["fit"][mine["id"]] >= self.FITS or bool(REMEDY.search(self._proof_of(move["said"]) or "")) and self._of_rule(mine) or bool(set(words(self._proof_of(move["said"]) or "")) & set(words(mine["point"])) - self.topic_words)
            return [pick("Here it is.", "Gladly.") if close else pick("On exactly that I have nothing, but I have this.", "Not in those words. What I can show you is this."), self.tell(mine), pick("Now show me yours.", "What do you say to that?")]
        if strategy == "alternative":
            kind = setting(self.pack["topic"])
            line = PLAN.get(kind) or PLAN.get((kind, self.side)) or (PLAN["for"] if kind in ("ban", "force", "should") else "The question is what is true, not what to do about it.")
            if kind == "abolish" and self.side == "for" and re.search(r"\b(death penalty|death sentence|capital punishment|hanging|execution)\b", self.pack["topic"], re.I):
                line = LIFE
            close = [self.tell(mine)] if mine else []
            if line == PLAN["for"]:
                return [line, f"I say {self._inside(position)}."] + close
            return [line] + close + ["What is wrong with that?"] * (kind in ("ban", "force"))
        if strategy == "cause":
            if not mine:
                return [pick("Could be. Then what is your other explanation?", "Then what else explains it?"), "Name it, and we can test it."]
            changed = TRIAL.search(mine["quote"])
            return [pick("Then look at what happened when something was changed.", "So take one where something was changed.") if changed else pick("Then take one that followed them over time.", "So take one that did not only ask once.")] + [self.tell(mine), "What else explains that?"]
        if strategy == "other_plan":
            if self.side == "against":  # they want the rule, and name something milder themselves
                milder = {"ban": "Then we agree that there are better ways than a ban.", "force": "Then we agree that there are better ways than force."}.get(topic_kind(self.pack["topic"]), "Then we agree that there is a better way.")
                return [milder] + ([self.tell(mine)] if mine else []) + [why_question(self.against_us) or "So why do you still want it?"]
            return [pick("Why not both? One does not replace the other.", "That can come on top. It does not replace a rule.")] + ([self.tell(mine)] if mine else []) + [pick("What do you say to that?", "And what has your way achieved so far?")]
        if strategy == "fresh":
            return [pick("Because you have not answered it. But here is a new one.", "Then here is something new.")] + ([self.tell(mine)] if mine else []) + ["What do you say to this one?"]
        if strategy == "so_what":
            whole = why_question(self.against_us)
            return [f"It speaks against your side: {self._inside(self.against_us.rstrip('.'))}." if not mine else f"It means your side has to explain this [{mine['id']}]."] + [whole or "So what is your answer?"]
        if strategy == "own_goal":
            near = mine and self.on_point(move, mine)
            whole = why_question(self.against_us)
            return [pick("Exactly, that is my point.", "Thank you, that speaks for my side.") if near else pick("Is that not an argument for my side?", "You are making my case for me.", "That helps my side, not yours.")] + ([self.tell(mine)] if near else []) + [whole or "So why are you on the other side?"]
        if strategy == "contradiction":
            return [f"Earlier you said: “{plan['clash'].rstrip('.')}”.", "Now you give a different figure for the same thing.", "Which one is right, and what is your source?"]
        if strategy == "steer":
            return [pick("I did not catch how that fits our question.", "That is outside this debate."), f"We are asking: {self.pack['topic']}"]
        if strategy == "bare":
            return [pick("That is your side of the question, not a reason for it.", "You tell me what you think, but not why.")] + ([self.tell(mine)] if mine else []) + ["What is your reason?"]
        if strategy == "press":
            return [pick("Good, then we agree on that.", "Then that point is settled.")] + (["Here is my next one.", self.tell(mine)] if mine else ["I rest my case there."])
        if strategy == "again":
            return [pick("You have said that already, so let me add something new.", "We have been there. Here is what you have not answered.")] + ([self.tell(mine)] if mine else []) + ["Do you have another reason?"]
        if not mine:  # our side has no evidence at all, which preparation does not allow
            return ["You say that, but where is the proof?"]

        out = []
        if strategy == "rebut" and claim and claim["verdict"] == "match" and claim["card"] is mine and self.used[mine["id"]]:  # they repeat our own figure to us
            return ["That is what I told you.", why_question(self.against_us) or "So why are you on the other side?"]
        if strategy == "concede":
            card = theirs[0]
            why_not = plan["limit"]
            place = re.match(r"that was in (.+)$", why_not or "")
            if place and self._abroad(mine):  # we cannot say that of theirs and then name another country ourselves
                why_not = place = None
            if place and place[1] in places(move["said"]):  # they named the country themselves
                here = sorted(places(self.pack["topic"]))
                why_not = f"what works in {place[1]} need not work in {here[0] if here else 'every country'}"
            for other in AGAIN.get(why_not, ()):
                why_not = other if self.phrases[why_not] else why_not
            self.phrases[why_not] += 1
            if claim and claim["verdict"] == "differs" and claim["card"] is card:  # first the right figure, then our own evidence if there is room for it
                out = ["That is not the figure I have.", self.tell(card, False), self.tell(mine, False)]
                return out if sum(len(line.split()) for line in out) <= self.LONGEST + 12 else out[:2] + ["Where does yours come from?"]
            if self.used[card["id"]]:
                out.append(f"That is the same source as before [{card['id']}], and {why_not or 'it still does not settle the question'}.")
            elif card.get("kind") in ("guess", "opinion"):
                out.append(f"Even the best source for that {'only says it could be so' if card['kind'] == 'guess' else 'gives a view, not a measurement'} [{card['id']}].")
            elif move["question"]:
                out.append(f"There is a finding on your side, but {why_not or 'it is one finding, not the whole question'} [{card['id']}].")
            elif why_not:
                out.append(f"{pick('Yes, but', 'True, but', 'I know that one, but', 'Granted, but')} {why_not} [{card['id']}].")
            else:
                out.append(f"{pick('Yes, but that is only one side of it', 'True, but that does not settle the question', 'Granted, but you are leaving out the other half')} [{card['id']}].")
            aside = self._exact(move) and self._misses(move, mine)  # our finding is about something else, so an answer to their very words is enough
            point = None if plan["unanswered"] or self.used[mine["id"]] or aside else self.point(mine)
            attack = None if point or plan["unanswered"] or self.on_point(move, mine) else self.attack(move, granted=True)
            if attack and (aside or len(mine["point"].split()) > 20):  # no room for both, and the logic is closer to what they said
                return out + [attack] + ["What do you say to that?"] * (not attack.endswith("?"))
            if attack and attack.endswith("?"):  # a question belongs at the end
                return out + [self.tell(mine), attack]
            if point or attack:
                out.append(point or attack)
            elif mine["subtopic"] != card["subtopic"] and len(mine["point"].split()) < 22 and self.about_its_name(mine):
                out.append(pick(f"You leave out {in_sentence(mine['subtopic'])}.", "Now look at the other side.", f"Set that beside {in_sentence(mine['subtopic'])}."))
        elif strategy == "no_source":
            exact = self._exact(move)
            weak = None if plan["unanswered"] or exact in EXCEPTIONS + FIRST or exact and why["kind"] in ("expectation", "prediction") else self.weakness(move, mine)  # what is wrong with this kind of argument is the attack already
            attack = None if plan["unanswered"] or weak else self.attack(move, self.empty > 1 or why["kind"] == "principle" and not self.used[mine["id"]])
            out += [weak] if weak else [line for line in self._doubt(move, bool(attack), attack) if line]
            if not weak and not exact and re.match(r"^\W*((and|but|so|ok|then),? )*(what|how) about\b", move["said"], re.I):
                return [pick("What about it? Tell me how it helps your side.", "And what does that change, in your view?")]
            if weak and why["kind"] == "elsewhere" and not self._from_here(mine):
                return out + [f"What do you have from {sorted(places(self.pack['topic']))[0]}?"]
            if weak and why["kind"] == "practical" and self._misses(move, mine):
                other = self.attack(move, False) if topic_kind(self.pack["topic"]) == "compare" else None
                return out + [other or pick("What do you say to that?", "Do you have another reason?")]
            if weak and not why["kind"] == "authority" and len(mine["point"].split()) > 30:
                return out + [pick("What do you say to that?", "Do you have another reason?")]  # nobody listens to a long quote after that
            if not weak and not exact and not plan["unanswered"] and why["kind"] in ("claim", "cause", "prediction", "expectation") and not move["question"] and not move["claims"]:
                bottom = plan["bottom"]
                if attack and (DANGER.search(move["said"]) or topic_kind(self.pack["topic"]) == "compare" and not self.empty):
                    bottom = None  # nobody answers "they catch fire" with a figure about costs, and no single result decides which of two things is better
                if bottom:  # no evidence on their detail, but on what it comes down to
                    lead = "That goes too far." if move["absolute"] else pick("Weigh that against this.", "That may be so. Now look at the results.", "And yet, look at the outcome.", "Set that against what was measured.")
                    pair = rivals(self.pack["topic"])
                    if pair:
                        return [lead, self.tell(bottom), pick("What do you say to that?", f"Can {pair[self.side == 'for']} say the same?")]
                    return [lead, self.tell(bottom), pick("How do you explain that?", "What do you say to that?", "So where is the gain?" if NOTHING.search(bottom["point"]) or self.side == "against" and self._of_rule(bottom) else "Why take that away?" if self.side == "against" and topic_kind(self.pack["topic"]) == "ban" else "So what is wrong with it?" if "harm" in bottom["point"] else "So where is the harm?")]
            if attack:  # stay on what they said, instead of jumping to an unrelated fact
                return out + [attack] + ([] if "?" in " ".join(out + [attack]) or self.turns % 3 == 2 else [pick("What do you say to that?", "Or do you see it differently?")])
            if self.empty % 2 and not plan["unanswered"] and why["kind"] != "principle" and not weak:  # nothing twice in a row: ask for their proof
                return out + [pick("What is it based on?", "Who measured it, and where?", "Give me one source for it, and I will answer it.")]
            counted = has_figure(mine["point"]) or re.search(r"\b(found|find|finds|show(s|ed|n)?|study|studies|research|survey|review|analysis|measured|evidence)\b", mine["point"], re.I)
            out.append(self.point(mine) or weak and INSTEAD.get(why["kind"], "Look at what was measured instead." if counted else "What counts is this.") or pick("Let us go back to what has been measured.", "What we do know is this.", "Here is something that was measured."))
        else:
            out.append(self._opener(plan, mine))
            point = self.point(mine)
            if point:
                out.append(point)
        if plan["unanswered"]:
            if strategy != "concede":
                out = [pick("That may be so.", "Perhaps.", "Let us say that is true.")]
            return out[:1] + [f"{pick('And you still have not answered this:', 'You moved on from my last point:')} {self._inside(mine['point'].rstrip('.'))} [{mine['id']}].", pick("Is that wrong, or do you accept it?", "What do you say to it?")]
        if self.used[mine["id"]] and not (claim and claim["verdict"] == "differs" and claim["card"] is mine):
            out[1:] = [pick("I told you this before, and it answers you here as well.", "Remember what I said before.")]
        out.append(self.tell(mine))
        question = self.hook(plan)
        length = sum(len(line.split()) for line in out)
        if length > self.LONGEST and len(out) > 2:
            del out[1]  # the bridge between two points can go first
        if sum(len(line.split()) for line in out) > self.LONGEST:
            out[-1] = self.tell(mine, False)  # then the name of the source, which is on the screen as well
        length = sum(len(line.split()) for line in out)
        return out + [question] * bool(question and length + len(question.split()) <= self.LONGEST + 6)

    def _doubt(self, move, attacking, attack):
        """The first words of an answer to something neither side has shown. Not every plain remark needs to be called unproven."""
        pick, why = self.pick, move["why"]
        if attacking and why["kind"] == "principle" and (attack.startswith("Even if") or attack in FIRST + EXCEPTIONS):
            return []  # that already says it
        if attack and (attack.startswith("Money alone") or attack in DIRECT):
            return []
        if why["kind"] == "principle":
            goal = "goal " + str(why["value"])
            self.phrases[goal] += 1
            return [f"{GOALS[why['value']]}, but that alone does not decide it."] if why["value"] and self.phrases[goal] == 1 else [
                pick(*PRINCIPLE) if attacking and sum(self.phrases[p] for p in PRINCIPLE) < 4 else "" if attacking else pick("That is a principle, and a fair one. But it does not decide this question.", "That says what should be. I ask what really happens.")]
        if attacking and attack.startswith("Then ") and "percent still" in attack:
            return []
        if attack in DIRECT:
            return []
        if move["claims"]:
            return [pick("I have no source for that figure, and you gave none.", "Where does that figure come from?")]
        if attack in FIRST + EXCEPTIONS:
            return []  # an answer to their very words needs no introduction
        if attacking:  # the attack grants the claim for the sake of argument, so there is no need to deny it first
            return [] if attack.startswith(("Even if", "That", "Then", "It can", "An emergency", "Every", "Freedom", "Cheap", "Who", "Nobody", "Of course")) else [pick("Suppose you are right about that.", "Let us say that is true.")]
        if max(move["fit"].values(), default=0) < 0.2:  # only then is it true that neither side has evidence on it
            return [pick("You gave no source for that, and I have none either.", "That is a claim, not proof, and I found nothing that settles it.", "I have no evidence on that, and so far neither do you.")]
        return [pick("You say that, but you have not shown it.", "That is a claim, not proof.", "That is easy to say and hard to prove.")]

    def _opener(self, plan, mine):
        """The first few words of a rebuttal: they answer why the opponent said it, not only what."""
        move, claim, why = plan["move"], plan["claim"], plan["move"]["why"]
        if claim and claim["verdict"] == "differs":
            return "That is not the figure I have."
        if claim and claim["verdict"] == "match" and claim["card"] is mine:
            return self.pick("That is my figure too.", "I have the same figure.")
        if claim and claim["verdict"] == "unknown":
            return self.pick("I have no source for that figure, and you gave none.", "Where does that figure come from?")
        if {b.lower() for b in BODIES.findall(move["said"])} & {b.lower() for b in BODIES.findall(mine["point"] + " " + (mine.get("source") or ""))}:
            return self.pick("The very same source says this.", "Then hear what else they say.")
        if NO_PROOF.search(move["said"]) and not NOTHING.search(mine["point"]):
            return self.pick("There is, and here it is.", "There is proof. Listen to this.")
        if move["absolute"] and why["kind"] != "anecdote":
            return "That goes too far."
        if NOTHING.search(move["said"]) and not NOTHING.search(mine["point"]) and plan["strategy"] == "rebut" and self.on_point(move, mine):
            return self.pick("Others did find one.", "That is not what everyone found.") if re.search(r"\b(no|any|not an?|n[o'’]t (make |have |bring )?an?) (\w+ )?(effects?|differences?|impact|changes?|benefits?|improvements?|results?|gains?)\b", move["said"], re.I) else self.pick("Elsewhere it did.", "That is not what others found.")
        if (NOTHING.search(mine["point"]) or WEAK_LINK.search(mine["point"])) and self.supported(move, None):
            return self.pick("That is far from settled.", "Not everyone found that.")
        if why["kind"] == "popularity" and (FEW.search(mine["quote"]) or is_poll(mine)):
            return "That is not what was counted."
        weak = None if why["kind"] == "elsewhere" and not self._from_here(mine) else self.weakness(move, mine)
        if weak:
            return weak
        if move["question"]:
            return self.pick("Here is what was measured.", "The evidence on that is clear enough.", "Let us look at the facts.")
        if re.search(r"\b(mechanics?|garages?|workshops?|repair shops?|service (cent(er|re)s?|stations?))\b", move["said"], re.I) and re.search(r"\b(maintenance|servic\w+|repairs?)\b", mine["point"], re.I) and not self.phrases["how often"]:
            self.phrases["how often"] += 1
            return "And how often does it need one?"
        options = ["No, and here is why.", "The evidence points the other way.", "I see it differently."]
        if move["fit"][mine["id"]] >= 0.55 and len(NO.findall(move["said"])) % 2 == len(NO.findall(mine["point"])) % 2 and len(set(words(move["said"])) & set(words(mine["point"])) - self.topic_words) > 1:
            options = ["Look at what was found.", "Here is what was measured."]  # both say nearly the same, so "the other way" could be wrong
        if why["value"] and why["value"] in self.values(mine) and mine.get("kind", "measured") in self.PROVEN and not self.phrases["goal " + why["value"]]:
            self.phrases["goal " + why["value"]] += 1
            return f"{GOALS[why['value']]}, so look at what really happens."
        if why["reason"] and not self.phrases["reason"]:
            self.phrases["reason"] += 1
            return f"Your whole case rests on this: {self._inside(why['reason'])}."
        return self.pick(*options)

    def opening(self):
        cards = self.strongest(2)
        cards = cards[:1] if sum(len(c["point"].split()) for c in cards) > 40 else cards
        for c in cards:
            self.used[c["id"]] += 1
        self.last = cards
        self.waiting = cards[-1] if cards else None
        self.said = [f"I say {self._inside(self.position.rstrip('.'))}."]
        for c in cards:
            point = self.point(c)
            self.said += [point] * bool(point) + [self.tell(c)]
        return list(self.said), cards


def limit_of_ours(card):
    return {"guess": "My source says it could happen, not that it did", "opinion": "That is a view, not a measurement", "official": "That is an official view, not a measurement"}.get(card.get("kind"), "That is background, not a result")
