"""Reads one finding the way a listener does: what does it speak about, which way did things go, and is that good or bad for people?
Together that tells which side of the debate it helps. It answers only when the wording is clear. Pure code, no AI."""
import functools
import re

from .sides import ILL as HARMS, MAIN, WELL as GAINS, rivals, subjects
from .names import canonical
from .text import passive, question, stem, words

# Things people want more of, and things they want less of, whatever the debate is about.
GOOD = set(words("""score grade mark achievement attainment learning performance productivity attention concentration focus engagement participation turnout attendance enrolment completion graduation retention literacy
numeracy ability capacity knowledge understanding comprehension skill creativity motivation satisfaction happiness wellbeing health sleep fitness exercise safety security trust equality equity access accessibility inclusion representation
mentoring mentorship feedback teamwork camaraderie
freedom autonomy independence privacy flexibility convenience quality efficiency reliability durability lifespan longevity expectancy growth income wage salary earning employment revenue profit profitability investment innovation export output
yield biodiversity recycling conservation connectedness belonging cohesion friendship resilience efficacy maturity empathy oxytocin confidence esteem mood memory cognition survival recovery nutrition vaccination coverage affordability
transparency accountability responsiveness awareness competitiveness compliance interaction communication collaboration cooperation legitimacy democracy justice rehabilitation deterrence deterrent benefit advantage improvement progress success
opportunity demand uptake adoption sale prosperity peace hygiene discipline lifetime mileage range approval effectiveness
pleasure enjoyment comfort convenience appetite immunity fertility enthusiasm curiosity responsibility honesty kindness punctuality reputation willingness"""))
BAD = set(words("""cost price expense expenditure debt tax poverty unemployment inequality gap disparity divide inflation loss crime violence homicide murder theft robbery assault arrest corruption bribery fraud discrimination harassment bullying
cyberbullying abuse addiction dependence dependency misuse overuse drinking drunkenness intoxication smoking obesity overweight disease illness cancer infection morbidity mortality death suicide injury accident crash fatality depression anxiety
absenteeism overwork overtime commute commuting micromanagement
stress distress loneliness isolation burnout fatigue exhaustion boredom anger aggression aggressiveness conflict divorce dropout absence absenteeism truancy failure distraction disruption misconduct misbehaviour cheating plagiarism error
mistake delay congestion noise pollution emission waste litter contamination toxicity toxin microplastic warming deforestation extinction risk danger threat harm damage burden shortage scarcity barrier misinformation disinformation polarisation polarization
pandemic epidemic outbreak virus covid coronavirus extremism hate hatred radicalisation pain symptom disorder headache sedentary sitting smuggling bootlegging turnover attrition backlash problem limitation differential disadvantage drawback downside weakness complaint concern fear worry disturbance ideation hypertension cholesterol cortisol glucose incidence deficit decrement invalid spoiled informal caries fluorosis injured
insomnia impulsivity procrastination laziness dissatisfaction displacement redundancy layoff debt bankruptcy hardship deprivation hunger malnutrition starvation homelessness vulnerability exploitation cruelty injustice arbitrariness negative
penalty punishment killing killer victim terrorism war casualty theft vandalism delinquency offence offending recidivism reoffending prejudice stigma racism sexism exclusion inefficiency breakdown repair downtime degradation depreciation
fear intimidation hopelessness drinker smoker addict offender exoneration tco stratification dioxide neglect sexting pornography overdose hospitalisation hospitalization reliance overhead overload strain tension fight impairment hyperactivity eyestrain obesity sugar"""))
GOOD, BAD = GOOD - BAD | {"health"}, BAD - {"health"} | {"illness"}  # our word lists take health and illness for one subject, but not here
# Words that are part of the name of something, but say nothing when they stand alone: "social" of "social media".
PARTS = set(words("age voting vote leave menstrual income basic payment digital test testing animal drink sugary game video diet meat organic public private government uniform_ civil code nuclear family joint marriage love arranged online shopping local shop english medium mother tongue space exploration military service simultaneous election one nation affirmative action school high low free trade minimum wage climate foreign language water river tree plant book printed e use single social media death artificial intelligence day four work week education energy public high free time game video fast food medium instruction climate change big data self driving car vehicle power health private system"))
SETTING = set(words("school college university classroom class office workplace country state city india government child student teacher parent people person company worker employee family woman man girl boy teenager youth"))
USE = re.compile(r"(sales?|sold|consumption|consumed|use|uses|used|usage|using|purchas\w+|intake|availability|available|demand|production|imports?|possession|ownership|litter|littering|waste|drinking|time|users?|dependency|addiction)$", re.I)
OWN_BAN = re.compile(r"(the|a|an|this|that|these|those|such|any|no|of|and|or|new|recent|total|complete|full|partial|outright|blanket|strict|stricter|strictest|nationwide|national|state|statewide|city|local|federal|school|schools|college|classroom|government|legal|official|existing|current|proposed|"
                     r"under-\d+s?|over-\d+s?|landmark|world-first|flagship|controversial|so-called|sweeping|ambitious|temporary|permanent|successful|effective|for|by|to|on|in|under|after|before|during|following|with|without|since|when|where|if|whether|has|have|had|be|been|being|was|were|is|are|already|also|should|could|would|will|can|not|both|total|different|similar|other|their|its|our|his|"
                     r"implementing|introducing|imposing|enforcing|introduced|imposed|enforced|implemented|enacted|lifting|supporting|opposing|support|favou?r|between|among|completely|fully|effectively|recently|all|most|many|some|several|\d[\d.,%]*|[.,;:!?]|bihar|gujarat|kerala|australian|indian|american|chinese)$", re.I)
BAD -= set(words("claim"))
BAD |= set(words("overreporting misreporting"))

UP = re.compile(r"(more|higher|highest|greater|increas\w*|rises?|risen|rising|rose|grows?|grew|grown|growing|raises?|raised|raising|boost\w*|doubl\w+|tripl\w+|surg\w+|jump\w*|soar\w*|climb\w*|longer|larger|bigger|elevat\w+|expand\w*|"
                r"widen\w*|broaden\w*|accelerat\w+|extend\w*|gained|gains?|excess|excessive|heavier|spur\w*|fuell?ed|fuels|stronger|strengthen\w*|exceeds?|exceeded|surpass\w*|promot\w+|enhanc\w+|maximi[sz]\w+|encourag\w+|foster\w*|lengthen\w*|prolong\w*|enlarg\w+|multipl\w+)$", re.I)
DOWN = re.compile(r"(less|lower\w*|lowest|fewer|reduc\w+|decreas\w+|declin\w+|falls?|fallen|falling|fell|drop|drops|dropped|dropping|cuts?|cutting|shr[aiu]nk\w*|diminish\w*|loses?|losing|lost|shorter|smaller|halv\w+|curb\w*|prevent\w*|avoid\w*|deters?|deterred|deterring|"
                  r"mitigat\w+|alleviat\w+|eliminat\w+|combat\w*|narrow\w*|minimi[sz]\w+|lessen\w*|eas(?:e|es|ed|ing)|reliev\w+|limits?|limited|limiting|weaker|slower|slows?|slowed|slowing|tackl\w+|address(?:es|ed|ing)?|lacks?|lacked|lacking|suppress\w*|stops?|stopped|"
                  r"low|restrict\w*|depriv\w+|decrements?|deficits?|impairments?|down|shorten\w*|curtail\w*|rarer|less-common)$", re.I)
SPOILS = re.compile(r"(weaken\w*|displac(?:e[sd]?|ing)|substitut(?:e[sd]?|ing)|replac(?:e[sd]?|ing)|impair\w*|hinder\w*|hamper\w*|imped\w+|undermin\w+|erod\w+|disrupt(?:s|ed|ing|ive)?|threaten\w*|compromis\w+|depress(?:es|ed|ing)|destroy\w*|destruct\w+|sacrific\w+|degrad\w+|deplet\w+)$", re.I)
WELL = re.compile(r"(improv\w+|better|best|practical|benefit(?:s|ed|ing)?|beneficial|helps?|helped|helpful|helping|effective|effectively|efficient|positive|positively|successful|successfully|valuable|healthy|healthier|safe|safer|safest|clean|cleaner|cleanest|cheap|cheaper|cheapest|"
                  r"affordable|happier|happy|faster|convenient|reliable|superior|outperform\w*|protect(?:s|ed|ing|ive)?|sav(?:e|es|ed|ing)|empower\w*|favou?rabl[ey]|advantageous|useful|productive|satisfied|enjoy(?:s|ed|able)?|thriv\w+|flourish\w*|viable|"
                  r"sustainable|economical|feasible|attractive|preferable|competitive|humane|fair|fairer|resilient|excellent|necessity|imperative|justified|justifiable|legitimate|indispensable|invaluable|cost-effective|environmentally-friendly|eco-friendly)$", re.I)
ILL = re.compile(r"(harm(?:s|ed|ful|ing)?|hurts?|hurting|damag(?:e[sd]?|ing)|worsen\w*|worse|worst|exacerbat\w+|jeopardi[sz]\w+|distract(?:s|ed|ing)?|detrimental\w*|negative|negatively|adverse|adversely|ineffective\w*|inefficient|dangerous|unsafe|costly|expensive|costlier|"
                 r"inferior|poorer|poor|poorly|injured|infring\w+|contradict(?:s|ed)?|contraven\w+|breach(?:es|ed)?|suffer(?:s|ed|ing)?|struggl(?:e[sd]?|ing)|violat\w+|unfair|cruel|inhumane|inhuman|degrading|disproportionate|addictive|addicted|counterproductive|burdensome|deadly|lethal|toxic|hazardous|risky|unreliable|unhealthy|unequal|unjust|"
                 r"deteriorat\w+|arbitrary|irreversible|barbaric|brutal\w*|challenging|difficult|problematic|troublesome|unconstitutional|undemocratic|unenforceable|impractical|kill(?:s|ed|ing)?|die[sd]?|dying|bull(?:y|ies|ied)|abus(?:e[sd]|ive|ing)|pollut(?:e[sd]?|ing)|wrongful|wrongfully|wrongly|erroneous\w*|lonely|lonelier|anxious|"
                 r"depressed|stressed|stressful|sleepless|obese|violent|aggressive|criminal|fails?|failed|failing|inadequate|insufficient|unaffordable|unsustainable|inconvenient|dissatisfied|unhappy|discriminatory|racist|biased|coercive|perverse|flawed|siloed|static|rigid|fragmented|disconnected|disengaged|non-?functional|out-of-order|faulty|defective|malfunction\w*|stranded|shortages?|unproductive|overworked|underpaid|isolated|sat|sit|sits)$", re.I)
CAUSE = re.compile(r"(caus(?:e[sd]?|ing)|leads?|led|leading|results?|resulted|resulting|contribut\w+|creat(?:e[sd]?|ing)|associated|linked|correlated|correlates?|related|tied|predict(?:s|ed|or|ors)?|dr[io]v(?:e|es|en|ing)|drove|trigger(?:s|ed|ing)?|bring(?:s|ing)?|brought|"
                   r"generat(?:e[sd]?|ing)|produc(?:e[sd]?|ing)|provid(?:e[sd]?|ing)|offer(?:s|ed|ing)?|pos(?:e[sd]?|ing)|carr(?:y|ies|ied)|entail(?:s|ed)?|impos(?:e[sd]?|ing)|deliver(?:s|ed|ing)?|gives?|gave|yield(?:s|ed|ing)?|ensur(?:e[sd]?|ing)|account(?:s|ed)?|responsible|"
                   r"faces?|faced|experienc(?:e[sd]?|ing)|includ(?:e[sd]?|ing)|has|have|had|show(?:s|ed|n)?|report(?:s|ed)?|exhibit(?:s|ed)?|display(?:s|ed)?|suffer(?:s|ed)?)$", re.I)
BREAK = re.compile(r"([.;:!?]|but|while|whilst|whereas|although|though|however|yet|than|compared|relative|versus|vs|when|if|because|unless|after|before|since|until|despite|though|where|who|which|that|suggesting|indicating|unlike|except)$", re.I)
STOPS = re.compile(r"([.;:!?]|but|while|whilst|whereas|although|though|however|yet|than|compared|relative|versus|vs|if|because|unless|despite|unlike|except)$", re.I)
AFTER = re.compile(r"(than|versus|vs|unlike|compared|relative|contrast|opposed|instead|rather|exceeds?|exceeded|surpass\w*|outperform\w*|outweigh\w*)$", re.I)
NEVER = re.compile(r"(disagree[sd]?|den(?:y|ies|ied)|not|not-find|no|never|neither|nor|cannot|hardly|little|scarcely|n't|without|fails?|failed|failing|unable|lacks?|lacked|insufficient|unlikely|zero|minimal|negligible|none|don't|doesn't|didn't|isn't|aren't|wasn't|weren't)$", re.I)
BANS = re.compile(r"(ban|bans|banned|banning|prohibit\w*|outlaw\w*|abolish\w*|abolition|abolitionist|moratorium|criminali[sz]\w+|phase-?outs?|phasing|restrict\w*|crackdown|abstain\w*|abstinence|abstention|quit|quitting|non-?users?|detox|\w+-free)$", re.I)
UNDONE = re.compile(r"(without|no|non|lack\w*|absence|abolish\w*|abolition|end(?:ed|ing|s)?|remov\w*|repeal\w*|scrap\w*|lift(?:ed|ing|s)?|withdr\w+|abandon\w*|revok\w*|revers\w*|before|never|prior|loosen\w*|relax\w*|overturn\w*)$", re.I)
CUTS = re.compile(r"(less|fewer|fewest|least|lowest|reduc\w+|limit(?:s|ed|ing)?|shorter|without|cutting|decreas\w+|lower|avoid\w*|absence|stopp\w+|removing|removal|giving|low)$", re.I)
OPPOSITE = {"compulsory": r"(voluntary|optional)$", "mandatory": r"(voluntary|optional)$", "free": r"(fees?|tuition-paying|loans?|privati[sz]\w+|unaffordable)$", "legalised": r"(prohibit\w*|criminali[sz]\w+|illegal\w*|banned)$", "legalized": r"(prohibit\w*|criminali[sz]\w+|illegal\w*|banned)$",
            "allowed": r"(prohibit\w*|banned|ban|bans)$"}
UNSURE = re.compile(r"\battribut\w+ [\w ]{0,20}\bto (the |a )?(self-?select\w*|selection|confound\w*|background|prior|pre-existing)\b|\b(lowest|highest|first|largest|smallest) [^.;,]{0,40}\bsince\b|\b(faster than|ahead of|outpac\w+|before) the (evidence|science|research)\b|\bhow (these|this|such|their|the|its) [^.;,]{0,40}\b(can|could|may|might)\b|\bnot\b[^.;]{0,25}\b(equally|uniformly|in the same way|alike)\b|\b(is|are|was|were|remains?|remained) (still |highly |rather |largely |hotly |very )?(inconclusive|disputed|contested|unclear|uncertain|controversial|debatable|unsettled|unproven|unresolved|in doubt|questionable|debated|ambiguous)\b|\b(trying|seeking|striving|attempting|planning|hoping|working|tries|tried|seeks?|sought) to\b(?! (work|get|go|learn|study))|\bexpect(s|ed|ing)? (the same|better|to|that|more|it)\b|\b(can't|cannot|can’t|shouldn't|should not|do not|don't) (just|simply|merely)\b|\bcall(s|ed|ing)? (for|to|on)\b|\bevidence\b[^.;]{0,80}\b(is|are|was|were|remains?) (still |rather |very |quite )?(weak|thin|limited|mixed|inconclusive|scarce|lacking|sparse|unclear)\b|\b(hypothes\w+|proposed|considered for|if|unless|whether|would (need|have to|require)|(is|are|was|were) (still |also |therefore |urgently )?(needed|required|necessary)|needs? to|need for|should|must|ought|aim(s|ed)? (to|at)|intend(s|ed)? to|(is|are|was|were) (meant|designed|supposed|intended) to|in order to|with the (aim|goal|hope) of|"
                    r"hop(e|es|ed|ing) to|in an (effort|attempt) to|(?<!fails )(?<!failed )(?<!failure )(?<!not )to (determine|examine|explore|investigate|assess|understand|address|analy[sz]e|evaluate|test|find out|see))\b", re.I)
VICES = re.compile(r"\b(cannabi\w*|alcohol|tobacco|smok\w+|gambling|gun|firearm|drugs?|cocaine|opioids?|heroin|porn\w*|betting|e-cigarette|junk food|sugary drink|firecracker|plastic)\b", re.I)  # more use of these is bad news, whatever the question
RESULTS_IN = re.compile(r"(lead|leads|led|found|shown|show|able|tend|tends|tended|likely|appear|appears|appeared|seem|seems|seemed|continue|continues|continued|help|helps|helped|linked|related|associated|due|compared|relative|prone|known|proven|proved|observed|reported|estimated|"
                        r"willing|contribute|contributes|contributed|began|begun|and|or|began|enough|exposed|equal|prefer|preferred|ability|tendency|allows?|allowed|enables?|enabled|causes?|caused|encourages?|encouraged)$", re.I)


FALLS = re.compile(r"(fell|rose|grew|declined|dropped|climbed|jumped|soared|surged|shrank|plunged|fallen|risen|grown|increased|decreased|doubled|tripled|halved)$", re.I)
LIKES = re.compile(r"(prefer|prefers|preferred|preferring|favou?r|favou?rs|favou?red|like|likes|liked)$", re.I)
CURES = re.compile(r"(cures?|remed(?:y|ies)|solutions?|antidotes?|answer)$", re.I)
WEAK = re.compile(r"(has|have|had|shows?|showed|shown|reports?|reported|includ(?:e[sd]?|ing)|provid(?:e[sd]?|ing)|offer(?:s|ed|ing)?|gives?|gave|account(?:s|ed)?|related|tied|exhibit\w*|display\w*|faces?|faced|experienc\w+|ensur\w+|produc\w+|generat\w+)$", re.I)
WITH = re.compile(r"(with|by|from|since|following|under|among|during|when|through|via|after|without|where|using|to)$", re.I)
VERBS = re.compile(r"(is|are|was|were|has|have|had|did|does|do|can|will|may|might|could|seems?|appears?|remains?|becomes?|became)$", re.I)
MIXED = re.compile(r"\b(?:only|just|merely) [\d.,]+(?: ?(?:-|–|to) ?[\d.,]+)? ?(?:%|per ?cent) (?:cheaper|better|safer|faster|lower|less|fewer|higher|more|cleaner)\b|"  # a gain, but a small one
                   r"\bcan be (?:further |significantly |greatly |substantially )?(?:reduced|improved|lowered|cut|mitigated|overcome|addressed|solved|offset|minimi[sz]ed) (?:by|through|with|if|via)\b(?! (?:\w+ly )?(?:reducing|cutting|avoiding|limiting|stopping|ending|banning|restricting|abolishing|less|fewer)\b)|"  # a proposal
                   r"\bthan (those |that |students |workers |people |ones )?(in|of|with|using|from) (a |an |the )?(non|un)-?[a-z]{4,}|\b(?P<less>\w{4,}) less\b[^.;]*\b(while|whereas|but|and)\b[^.;]*\b(?P=less) more\b|\b(?P<more>\w{4,}) more\b[^.;]*\b(while|whereas|but|and)\b[^.;]*\b(?P=more) less\b|\battribut\w+ [\w ]{0,20}\bto (the |a )?self-?select\w*|\b(court|judges?|jury|bench)\b[^.;]{0,30}\b(upheld|confirmed|commuted|overturned|imposed|awarded) (the |a |his |her )?(death )?(sentence|penalty|conviction)\b|\b(benefits?|advantages?|positives?|opportunit\w+|positive (and|or|as well as))\b[^.;]{0,60}\b(harms?|risks?|disadvantages?|negatives?|challenges?|drawbacks?|problems?|threats?)\b|\b(harms?|risks?|disadvantages?|negative|challenges?|drawbacks?|problems?|failures?)\b[^.;]{0,25}\b(benefits?|advantages?|positive|opportunit\w+|successes)\b|"
                   r"\b(success\w*)\b[^.;]{0,30}\bfailures?\b|double-?d?-?edged|\bvar(y|ies|ied)\b[^.;]{0,30}\b(across|between|among|by|with|according|depending|from)\b", re.I)
MANY = re.compile(r"\b(\d{2,3}|most|many|more than half( of)?|two[- ]thirds( of)?|(the |a )?majority of|a growing number of|over half( of)?)\b[^.;]{0,30}\b(countries|states|nations|jurisdictions|cities)\b[^.;]{0,30}\b(have|had|has|already)\b[^.;]{0,20}\b(\w+ed|ban|bans|laws?)\b|"
                  r"\bnumber of (countries|states|nations|cities)\b[^.;]{0,60}\b(increas\w+|grew|grown|risen|rose|doubled)\b", re.I)


TIMES = r"(?:(?:almost|nearly|about|roughly|around|approximately|more than|over|up to|some) )?(?:double|twice|triple|(?:two|three|four|five|six|ten|[\d.]+) ?(?:times|x))"
WRITTEN = [(re.compile(form, re.I), simple) for form, simple in (
    (r"\bg?co(?:₂|2)(?:e|eq)?(?:/km)?\b", "CO2"),
    (r"\b(?:catch|catches|catching|caught)(?: on)? fire (?:far |much |\d[\d.]* times )?less (?:often|frequently|likely)\b(?:[^.;,]{0,20} than)?", "have fewer accidents than"),
    (r"\babout \d[\d.]* times less often than\b", "less often than"),
    (r"\bonly (\d[\d,.]*) (?:out )?of (?:every )?(\d[\d,]*) ([a-z -]*?(?:vehicles|cars|evs|scooters|bikes)) (?:caught|catch) fire\b", r"\3 had \1 accidents per \2"),
    (r"\b(?:all|fully|purely|battery|pure)[- ]electric\b", "electric"),
    (r",? (?:over|across|during|throughout|in|through) (?:their|its|the|an?|his|her) (?:whole |entire |full |total |average |typical )?(?:useful )?life(?:[- ]?(?:time|cycle|span))?\b(?! (?:of|in|expectancy|after|sentence))(?=[^.;]*\bthan\b)", ""),
    (r"\b(emit(?:s|ted|ting)?) ((?:far |much |slightly |significantly |\d[\d.]*(?: ?%| per ?cent| times) )?)(more|less)\b(?= (?:over|than|per|in|during|when|overall|throughout|on|across)\b)", r"\1 \2\3 CO2"),
    (r"\bbreak(?:s|ing)? down ((?:far |much |slightly |significantly )?)(more|less)(?: often| frequently)?\b", r"have \1\2 failures"),
    (r"\bfires(?= per\b)", "accidents"),
    (r"(\d[\d,.]*) (accidents|deaths|crimes|murders|injuries|problems|failures|breakdowns) per \d[\d,]*(?: (?:vehicles|cars|people|users|students|workers|residents|inhabitants|population))?\b", r"\1 \2"),
    (r"\b(?:lose|loses|lost|losing|loss of) (?:only|just|a mere|as little as) (?:about |around |approximately )?\d[\d.]* ?(?:%|percent|per cent)(?: of)? (?:its |their |the )?(?:capacity|range|battery capacity)\b", "keeps most of its improved capacity"),
    (r"\blos(?:e|es|ing) (?:[^.;]|\.\d){0,60}\bnot the [^;]{0,20}\b(?:fear|think|believe|expect)\w*", "keeps most of its improved capacity"),
    (r"\bcapacity loss of (?:only|just) \w+ ?(?:%|percent|per cent)", "improved capacity"),
    (r"\b(?:retain|retains|retained|retaining|keep|keeps|kept|keeping)\b(?=[^.;,]{0,30}\b[89]\d(?:\.\d+)?\+? ?(?:%|percent|per cent))", "reliable at keeping"),
    (r"(?: ?[-\u2013\u2014,] ?)?\bwell within the (?:range|reach)\b", " is convenient , the range"),
    (r"^(?:less than|under|only|just|fewer than|below) (?:\d|10)(?:\.\d+)? ?(?:%|percent|per cent) of (.{3,40}?) (?:have |has |had )?(?:ever )?(?:needed|need|required|require|suffered|reported|experienced|had) (?:a |an |any )?((?:\w+ )?)(replacement|repair|failure|fault|fire|problem|breakdown|defect)s?\b", r"\1 have fewer \2failures"),
    (r"\bno longer (?:exclusive|limited|restricted|reserved|confined) (?:to|for)\b", "improved beyond"),
    (rf"\b(is|are|was|were) {TIMES} (?:(?:as (?:high|much|large|expensive|costly) as|higher than|more than|that of|those of|the) )", r"\1 higher than "),
    (r"\bcosts? [^.;]{3,50}?,? which is (?:about |approximately |almost |nearly |around |roughly )?[\d.]* ?(?:times|percent|per cent|%)? ?(higher|more|lower|less)(?: expensive| costly)? than\b", r"costs \1 than"),
    (r"\b(?:lose|loses|losing|depreciat\w+|degrad\w+|age|ages|wear|wears|break|breaks|deteriorat\w+)\b (?:out |down |value |its value |their value )?[^.;,]{0,20}?\b(?:faster|quicker|sooner|more quickly|more rapidly|more often)\b", "suffer more damage"),
    (r"\b(?:insurance|price|cost|upfront|purchase) premiums?\b", "cost"),
    (r"^according to (?:a|an|the|one|another|recent) [^,;]{5,110}, (?=.{25})", ""),  # who found it: the "Energy Saving Trust" saves nothing here
    (r"\b(costs?|prices?|fares?|fees?|bills?|expenses?)\b([^.;,]{0,25}?) (?:of|is|are|at|to) (?:just|only|as little as|as low as|barely|merely)(?= ?(?:rs|inr|₹|\$|€|£|\d))", r"low \1\2 of"),
    (r"\b(costs?) ([^.;]{3,45}?), (?:which is )?(?:about |roughly |nearly |almost )?(?:less|lower|cheaper) than (?:a |one[- ])?(?:half|third|quarter|tenth)(?:, (?:and|or) [^.;,]{3,30}?)? (?:of|the (?:cost|price) of) ", r"is cheaper than "),
    (r"\b(costs?) ([^.;]{3,45}?)[,—–-]+ ?(?:which is )?(?:about |roughly |nearly |almost |just )?(?:a )?(?:half|a third|a quarter|a tenth|a fraction) (?:of )?(?:the (?:cost|price) of |that of )?", r"is cheaper than "),
    *((rf"\bcost(?:s|ing)? (?:(?:about|around|approximately|roughly|nearly|almost|up to|over|more than|at least|some|an estimated) )?(?:(?:rs\.?|inr|₹|\$|€|£) ?)?(?:[\d.,]+ ?(?:(?:-|–|to) ?)?[\d.,]* ?(?:%|per ?cent|lakhs?|crores?|thousand|million|times)? ?)?(?:much |far |significantly |considerably |slightly |a lot )?{less}\b(?! than (?:about |around )?(?:rs|inr|₹|\$|€|£|\d))", cheap)
      for less, cheap in (("less", "is cheaper"), ("(?:more|extra)", "is costlier"))),
    (r"\b(less|more|lower|higher|fewer|little|minimal|much) (?:regular |routine |frequent |scheduled )?(?:maintenance|servicing|upkeep)\b", r"\1 repair"),
    (r"\b(?:recovers?|recoups?|earns? back|makes? up for|offsets?|pays? back) (the |its |their )?((?:[\w-]+ ){0,3})(?:higher |extra |initial |upfront |purchase )*(?:costs?|price|difference|investment|outlay)\b", r"save money with \1\2"),
    (r"\b(is|are|was|were|be|been|gets?) (?:fully |completely |quickly |soon |more than |largely |usually |generally )?(?:compensated(?: for)?|offset|paid back|cancelled out|canceled out|made up for|neutrali[sz]ed)\b", r"\1 reduced"),
    (r"\b((?:\d[\d,]*|one|two|three|dozens of|hundreds of) (?:[\w-]+ ){1,2})(?:per |(?:for|to) (?:every |each |one |a |1 ))(?:public )?(charger|charging (?:station|point)|doctor|teacher|(?:hospital )?bed|nurse|counsell?or|toilet|judge|psychiatrist)\b", r"\1suffering from a shortage of \2s"),
    (r"\b(?:only |just )?(?:one|1|a single) (?:public )?(charger|charging (?:station|point)|doctor|teacher|(?:hospital )?bed|nurse|counsell?or|toilet|judge|psychiatrist) (?:for|per|to) (?:every |each )?(\d[\d,]+ [\w-]+)", r"\2 suffering from a shortage of \1s"),
    (r"\bsits? (?:at|between|around)\b", "stands at"),
    (r",? depending (?:up)?on (?:the |your |how |where |which |what )?[^.;,]*", ""),
    (r"\b([a-z]{3,})-(driven|powered|fuell?ed|run|engined|based)\b", r"\1 \2"),
)]


def simpler(text):
    for form, simple in WRITTEN:
        text = form.sub(simple, text)
    return text


STAFF = re.compile(r"((co-?)?workers?|employees?|employers?|learners?|earners?)", re.I)  # "a study of 60,000 employees" is no gain in employment


def tokens(text):
    """The words and stops of a sentence as (word, stem) pairs."""
    text = re.sub(r"[\u2010\u2011\u2012\u2212]", "-", re.sub(r"\([^)]*\)|\[[^\]]*\]", " ", text))
    text = re.sub(r"\b([A-Z])\.\s?([A-Z])\.(?:([A-Z])\.)?", lambda m: "".join(p for p in m.groups() if p), text)
    text = re.sub(r"\b(?:is|are|was|were) (?:wrong|mistaken|incorrect) (?:to (?:think|claim|argue|say|believe|suggest|assume)|in (?:thinking|claiming|arguing|saying|believing|suggesting|assuming)) that\b", ": there is no evidence that", text, flags=re.I)
    text = re.sub(r"\bthe (?:more|greater|higher|longer|stronger) ([^,;.]{3,80}), (?:the )+(?:more |greater |further |faster )?(\w+) (?:decreas\w*|fall\w*|fell|declin\w*|drop\w*)\b", r"\1 led to a drop in \2", text, flags=re.I)  # "the more publicity, the more homicides decrease"
    text = re.sub(r"\bnot limited to\b", "also", text, flags=re.I)
    text = simpler(text)
    text = re.sub(r"\b(is|are|was|were|stood at|remained|had been|averaged)( \w+ly)? (less than|under|below|only|just|barely|no more than) (?=\d)", r"\1 low ", text, flags=re.I)  # "turnout was only 60%"
    text = re.sub(r"\bvot(e|es|ing|er)[- ]by[- ](mail|post|phone|proxy)\b|\bmail[- ]in (vot\w+|ballots?)\b", "postal ballots", text, flags=re.I)
    text = re.sub(r"\b(?!(?:tuition|fees?|cost|charge|tax|duty|risk|error|interest|hands|stress|debt|scot|care|trouble|toll|worry|pain|disease|symptom)-)([a-z]+)-free\b", r"without \1", text, flags=re.I)  # "smartphone-free schools"
    text = re.sub(r"\b(go|goes|went|going|gone|become|became|stay|stayed) (\w*phone|smoke|car|plastic|meat|alcohol|sugar|gadget|screen|device|homework) free\b", r"\1 without \2", text, flags=re.I)
    text = re.sub(r"\b(?:feel(?:s|ing)?|felt|stay(?:s|ed|ing)?|be|being|are|is|keep(?:s|ing)?|kept|remain(?:s|ed)?) (?:more |better |closer |closely |socially |well )?connected (?:to|with)\b", "improve friendship with", text, flags=re.I)
    text = re.sub(r"\b(?:dropp(?:ed|ing)|gave up|giving up|did away with|doing away with|threw out|ditch(?:ed|ing)|rolled back|rolling back) (the|its|their|an?|all|his|her) ((?:[\w-]+ ){0,3}(?:bans?|restrictions?|prohibitions?))\b", r"lifted \1 \2", text, flags=re.I)
    text = re.sub(r"\b(?:went|shot|gone|goes|going|moved|crept|ticked) (?:back |right |sharply |steadily )?(up|down)\b", lambda m: "rose" if m[1].lower() == "up" else "fell", text, flags=re.I)
    text = re.sub(r"(?<!feel )(?<!feels )(?<!felt )(?<!more )(?<!stay )(?<!keep )(?<!remain )(?<!better )\bconnected (to|with)\b", r"linked \1", text, flags=re.I)
    text = re.sub(r"\b(?:(?:psychological|mental|physical|primary|specialist)[- ])?health[- ]?(?:care|service) (?:use|usage|visits?|utili[sz]ation|consultations?|appointments?|costs?|needs?|demand)\b", "illness", text, flags=re.I)
    text = re.sub(r"(?<!mental )(?<!mental-)\bhealth (?:problems?|issues?|conditions?|complaints?|risks?|concerns?|symptoms?|hazards?|disorders?)\b", "illness", text, flags=re.I)
    text = re.sub(r"\bmental[- ]health (?:conditions?|symptoms?|problems?|issues?|disorders?|difficult\w+|cris[ie]s|concerns?|challenges?|illness(?:es)?|diagnos[ie]s|struggles?|complaints?)\b", "mental illness", text, flags=re.I)
    text = re.sub(r"\b(?:attempts?|efforts?|moves?|laws?|policy|policies|rules?|legislation|initiatives?|drive|regulations?|measures?) (?:to|aimed at|for) (?:curb|limit|restrict|ban|stop|block|prohibit|outlaw|control|clamp down on|crack down on)(?:ing)? ", "ban on ", text, flags=re.I)  # "Australia's attempt to curb social media access"
    text = re.sub(r"(?<=[a-z,] )(?:Better|Good|Safe|Safer|Healthy|Happy|Best|Great|Clean|Smart|Free)(?: [A-Z][a-z]+| for(?= [A-Z])| of(?= [A-Z])| the(?= [A-Z])| and(?= [A-Z])){1,6}", "REPORT", text)  # "the Better Internet for Kids report": a name, not a judgement
    text = re.sub(r"(?<=\bexcessive )((?:[\w-]+ ){1,9}?)(?:is |are |was |were )?(?:also |not only |badly |seriously )?affect(?:s|ed|ing)?\b", r"\1harms", text, flags=re.I)
    text = re.sub(r"\bpre[- ]ban\b", "before the ban", re.sub(r"\bpost[- ]ban\b", "after the ban", text, flags=re.I), flags=re.I)
    text = re.sub(r"\b(ban|bans|prohibition|polic(?:y|ies)|law|laws|measure|restrictions)['’]s?(?= )", r"\1", text, flags=re.I)
    text = re.sub(r"\bnull (effects?|relationships?|results?|findings?|associations?|impacts?)\b", "no effect", text, flags=re.I)
    text = re.sub(r"\b(more|less|fewer|higher|greater|lower|larger|smaller) than (?=(\d|half|a (quarter|third|half|dozen|hundred|thousand|decade|year)|one|two|three|four|five|ten|twice|double|\$|₹|£|€|rs)\b|[\$₹£€\d])|\bin excess of (?=\d)|\bup to (?=\d)|\bmore (and more|often than not)\b", "", text, flags=re.I)  # how many, not which way
    text = re.sub(r"\b(fail(s|ed|ing)?|failure|unable) to (find|detect|show|provide|support|establish|demonstrate|reveal|identify|confirm)\b", "not-find", text, flags=re.I)
    text = re.sub(r"\b(takes?|took|taking|needs?|needed|requires?|required) [^.;,]{0,25}?\b(less|half the|a third of the) time\b", "is efficient", text, flags=re.I)  # "takes 40% less time to learn the same"
    text = re.sub(r"\b(takes?|took|taking|needs?|needed|requires?|required) [^.;,]{0,25}?\b(more time|longer)\b", "is inefficient", text, flags=re.I)
    text = re.sub(r"\b(more|greater|larger|bigger|steeper|sharper|further|higher|significant|substantial|stronger) (?=(declines?|drops?|reductions?|decreases?|losses|cuts?|falls)\b)", "", text, flags=re.I)  # "more declines in achievement" are not "more achievement"
    text = re.sub(r"\b(smaller|less|fewer|lower|slower|shallower) (declines?|drops?|reductions?|decreases?|losses|cuts?|falls)\b", "increase", text, flags=re.I)
    text = re.sub(r"\b(?:do|does|did|is|are|was|were|has|have) not (?:yet )?(?:have |been )?(?:enough|sufficient|adequate|any|clear|strong|good) (?:evidence|proof|data) (?:to (?:conclude|say|show|prove|suggest|know|determine|claim) )?that\b", "there is no evidence that", text, flags=re.I)
    text = re.sub(r"\b(?:wait(?:ed|ing)?|held off|hold(?:ing)? off) until (?:at least |after )?[^,.;]{2,25}? (?=(?:for|to|before)\b)", "delayed ", text, flags=re.I)
    text = re.sub(r"\bawareness[- ]raising\b|\braising awareness\b", "campaigns", text, flags=re.I)
    text = re.sub(r"\b(nowhere|never|not) (has|have|had) it (ever )?been (shown|proven|proved|demonstrated|established) that\b|\bit (has|had) (never|not|nowhere) been (shown|proven|proved|demonstrated|established) that\b", "there is no evidence that", text, flags=re.I)
    text = re.sub(r"\brais(e[sd]?|ing) (\w+ ){0,2}(questions?|issues?)\b|\b(increas\w+|more|higher|excessive\w*|heavy|frequent) (use|usage|exposure|time) (of|to|on|with|spent)\b", " ", text, flags=re.I)
    text = re.sub(r"\b(in|since|during|by|this|last|next|the) fall\b(?= of (19|20)\d\d|,| (19|20)\d\d)", r"\1 autumn", text)
    text = re.sub(r"\b(pm ?\d*\.?\d*|co2|carbon dioxide|pollutants?|particulate( matter)?|dust|no2|ozone|lead|blood alcohol) (concentrations?|levels?|exposure)", "pollution", text, flags=re.I)
    for form, simple in ((r"\bcost of ownership\b", "cost"), (r"\bdropp?(ed|ing|s)?[- ]out(s)?\b", "dropout"), (r"\b(pass|passing|completion|graduation|retention|success) rates?\b", "attainment"), (r"\bvote[- ]?buying\b|\bbuying (of )?votes\b", "bribery"), (r"\bphysical(ly)? activ(e|ity)\b|\bwalking( frequency)?\b", "fitness"), (r"\bblack[- ]market\b|\billicit (trade|liquor|alcohol)\b", "smuggling"),
                         (r"\bclass divides?\b", "inequality"), (r"\bharm[- ]reduction\b", "safety"), (r"\bnegative binomial\b", " "), (r"\bcriminal (law|code|justice|procedure|courts?|cases?|appeals?|investigation|proceedings|trials?|records?)\b", "legal"), (r"\bsick (days?|leaves?|notes?)\b|\bdays off sick\b", "absenteeism"), (r"\b(promotion (rates?|chances?|prospects?|opportunit\w+)|career (growth|progress\w*|advancement|prospects?))\b", "progress"), (r"\b(was|were|are|be|been|being|get|got|gets) promoted\b", r"\1 successful"),
                         (r"\bblur(s|red|ring)? (the )?(lines?|boundar\w+|separation)\b", "harms the balance"), (r"\bwork(s|ed|ing)? (\d+(\.\d+)?%? |an? \w+ |\w+ )?(longer|more|extra|additional)( working| work)? hours\b|\b(longer|excessive) (work(ing)? |office )?hours\b(?! (of|per) )", "caused overwork"), (r"\bglobal warming potential\b", "emissions"), (r"\b(short(er)?|poor(er)?) sleep\b", "insomnia"), (r"\bsocial support\b", "friendship"), (r"\bwork[- –]life balance\b", "wellbeing"),
                         (r"\bquality of life\b|\bhrqol\b|\bmental health\b", "wellbeing"), (r"\bat least\b|\bat most\b", " "), (r"\b(systolic |diastolic |high |elevated |raised )*blood pressure\b", "hypertension"), (r"\btest(ed|s|ing)? positive\b|\bpositive (for|tests?|samples?|cases?)\b", " "), (r"\b(discipline|disciplinary|behaviou?r|misconduct) (referrals?|incidents?|actions?|problems?|reports?)\b|\bsuspensions?\b", "misconduct"), (r"\bpolitical (interest|engagement|knowledge|participation)\b|\binterest in politics\b", "engagement"),
                         (r"\b(neutral|negligible|insignificant|non-?significant) (effects?|impacts?|influence)\b", "no effect"), (r"\bwithout effect\b", "no effect")):
        text = re.sub(form, simple, text, flags=re.I)
    text = re.sub(r"\bn't\b", " not", re.sub(r"\bnot (only|just|merely)\b", "both", re.sub(r"\bno longer\b", "stopped", text)))
    return [(w, "illness" if re.match(r"(illness|disease)", w) else "person" if STAFF.fullmatch(w) else stem(w.lower()) if w[0].isalpha() else w) for w in re.findall(r"[A-Za-z][\w’'-]*|[.,;:!?](?=\s|$)|\d[\d.,]*%?", canonical(text))]


DID = {"legalised": r"(legali[sz]\w+|decriminali[sz]\w+|legal)", "legalized": r"(legali[sz]\w+|decriminali[sz]\w+|legal)", "banned": r"(?!)", "taxed": r"(tax\w*|lev(y|ies)|dut(y|ies)|excise)", "free": r"(?!)", "compulsory": r"(compulsory|mandatory|obligatory)", "mandatory": r"(compulsory|mandatory|obligatory)",
       "abolished": r"(aboli\w+|abandon\w*|scrapp\w+|eliminat\w+)", "closed": r"(clos(e|ed|ing|ure|ures)|shut\w*)", "given": r"(?!)", "allowed": r"(allow\w*|permit\w*)", "replaced": r"(replac\w+)", "privatised": r"(privati[sz]\w+)", "privatized": r"(privati[sz]\w+)"}
# What a question of fact asks about: in "Do video games cause violence?" a study of surgeons' skills proves nothing.
OUTCOMES = (r"violen\w*|aggress\w*|crim\w+|hostil\w*|assault\w*|murder\w*|fight\w*|angr?\w*|bull(y|ies|ied|ying)", r"jobs?|employ\w*|unemploy\w*|workers?|work ?force|labou?r|layoffs?|wages?|displac\w*|redundan\w*|occupations?|automat\w*",
            r"lonel\w*|isolat\w*|friend\w*|connected\w*|social(ly)? (support|contact|ties)", r"obes\w*|overweight|weight|bmi|fat", r"povert\w*|poor\w*|incomes?|inequal\w*", r"econom\w*|growth|gdp|investment|productiv\w*",
            r"intelligen\w*|smart\w*|dumb\w*|stupid\w*|cogniti\w*|memory|attention|iq|thinking|brain", r"depress\w*|anxi\w*|mental|wellbeing|well-being|stress\w*|suicid\w*|happi\w*|unhapp\w*", r"laz(y|ier|iness)|sedentary|physical\w*|exercise|inactiv\w*",
            r"corrupt\w*|brib\w*|fraud\w*", r"divorc\w*|marriages?|relationships?", r"pollut\w*|emission\w*|warming|climate|environment\w*", r"cancer\w*|disease\w*|mortal\w*|deaths?|illness\w*|health\w*")


def asked(topic):
    """The outcome that a question of fact is about, as a pattern, or None."""
    asks = question(passive(topic))
    if not asks or asks["act"] == "be" or asks["matter"] != asks["thing"] or not re.match(r"\s*(do|does|did|is|are|will|has|have|can|could|would)\b", topic, re.I):
        return None
    groups = [g for g in OUTCOMES if re.search(rf"\b({g})\b", asks["rest"], re.I)]
    return re.compile(r"\b(" + "|".join(groups) + r")\b", re.I) if groups else None


@functools.lru_cache(64)
def frame(topic):
    """Who plays which part in this question."""
    topic = passive(topic)
    ours, rival, sign = subjects(topic)
    asks = question(topic)
    act = re.match(r"\w+", asks["rest"])[0].lower() if asks and asks["act"] == "be" and re.match(r"\w+", asks["rest"]) else ""
    measure = bool(re.search(r"\b(taxed|fined|regulated|curbed|punished|discouraged|phased out|shut|censored|controlled|ban|banned|abolish\w*|prohibit\w*|outlaw\w*|restrict\w*|closed|scrapped|stopped|ended|limited|removed|replaced)\b", topic, re.I))
    return {"ours": ours - SETTING or ours, "rival": rival - SETTING or rival, "sign": sign, "ban": sign < 0 and measure, "act": act, "did": re.compile(DID.get(act) or (re.escape(re.sub(r"(ed|en|n|d)$", "", act)) + r"\w*" if len(act) > 4 else r"(?!)"), re.I), "vice": bool(VICES.search(canonical(topic))), "replaces": bool(re.search(r"\b(replac|substitut)", topic, re.I)), "asked": asked(topic), "opposite": re.compile(OPPOSITE[act], re.I) if act in OPPOSITE else None}


def is_named(f, toks, i, side):
    """True if the word at this place names the thing. One half of a name in two parts is not enough when it is a common word."""
    s = toks[i][1]
    if s == "classroom" and i + 1 < len(toks) and re.match(r"(time|hours?|size|sizes|management|door|walls?|space|furniture|temperature|noise)$", toks[i + 1][0]):
        return False
    return s in f[side] and (len(f[side]) == 1 or s not in PARTS or any(toks[j][1] in f[side] and toks[j][1] != s for j in range(max(0, i - 2), min(len(toks), i + 3))))


def mentions(f, toks):
    """Every place where the sentence names one of the parts: (position, role). Role 1: what is good about it helps YES. Role -1: what is good about it helps NO."""
    out, used = [], set()
    link = r"(relationships?|associations?|correlations?|links?|effects?|impacts?|influence|differences?|evidence|changes?|significant|clear|causal|measurable|statistically)$"

    def undone(i):
        """True for "without a ban", "after the ban was lifted", "abolished compulsory voting"."""
        for j in range(i - 1, max(-1, i - 5), -1):
            if STOPS.match(toks[j][0]) or toks[j][0] == ",":
                break
            if UNDONE.match(toks[j][0]) and not re.match(link, toks[j + 1][0]) and not any(re.match(r"(evidence|proof|reason|doubt|indications?|signs?|stud(y|ies)|research|data|that|whether)$", toks[k][0]) for k in range(j + 1, i)):  # "no relationship between" denies the link, not the thing
                return True
        over = r"(lifted|repealed|removed|scrapped|reversed|overturned|ended|abandoned|withdrawn|revoked|relaxed|dropped|cancelled" + ("" if f["ban"] else "|abolished") + ")$"
        return any(re.match(over, toks[j][0]) for j in range(i + 1, min(len(toks), i + 5)) if not any(STOPS.match(toks[k][0]) for k in range(i + 1, j)))

    def less_of(i):
        """True if the sentence speaks of less of the thing, or of doing without it: "reducing phone use", "limits on the use of phones", "after phones were removed"."""
        for j in range(i - 1, max(-1, i - 13), -1):
            if BREAK.match(toks[j][0]) and toks[j][0] not in ("which", "that") or toks[j][0] == ",":
                break
            if f["sign"] < 0 and (re.match(r"(waited|waiting|wait|delayed|delaying|delay|postponed|postponing)$", toks[j][0]) or CUTS.match(toks[j][0]) and all(FILLER.match(toks[k][0]) for k in range(j + 1, i - 1))):
                return True
            if i - j > 8 and not toks[j][0].endswith("ing"):
                continue
            if CUTS.match(toks[j][0]) and (i - j <= 3 or toks[j][0].endswith("ing")) or NEVER.match(toks[j][0]) and i - j <= 4 and not re.match(r"(fail|lack|little|minimal|no$)", toks[j][0]) and not re.match(link, toks[j + 1][0]):
                return True
        gone = next((j for j in range(i + 1, min(len(toks), i + 6)) if re.match(r"(removed|confiscated|locked|absent|withheld|away|forbidden|unavailable|disallowed)$", toks[j][0])), None)
        return bool(f["sign"] < 0 and gone and any(VERBS.match(toks[k][0]) or toks[k][0] in ("been", "being") for k in range(i + 1, gone)) and not any(BREAK.match(toks[k][0]) for k in range(i + 1, gone)))

    for i, (w, s) in enumerate(toks):
        alone = re.match(r"\w+[ai]tion$", w) and not (i + 1 < len(toks) and toks[i + 1][0] == "of")  # "after legalisation" needs no more words in a debate on it
        if f["did"].match(w) and (alone or any(is_named(f, toks, j, "ours") for j in range(max(0, i - 4), min(len(toks), i + 6)))):
            near = [j for j in range(max(0, i - 4), min(len(toks), i + 6)) if is_named(f, toks, j, "ours")]
            out.append((i, -1 if undone(i) else 1))  # "closing zoos", "after legalisation": what YES asks for has been done here
            used |= {i, *near}
            continue
        if BANS.match(w) and f["sign"] < 0 or f["opposite"] and f["opposite"].match(w):
            near = [j for j in range(max(0, i - 3), min(len(toks), i + 7)) if is_named(f, toks, j, "ours")]
            if not near and f["sign"] < 0 and i and not OWN_BAN.match(toks[i - 1][0]):
                continue  # "smoking bans" in a debate on alcohol
            if not near and re.match(r"(ban|bans|prohibition|restrictions?)$", w) and i + 2 < len(toks) and toks[i + 1][0] in ("on", "of") and toks[i + 2][0] not in ("the", "their", "it", "them", "all", "such"):
                continue
            out.append((i, (1 if f["sign"] < 0 else -1) * (-1 if undone(i) else 1)))
            used |= {i, *near}  # "phone ban", "ban on the use of phones": the thing named here is part of the ban
    for i, (w, s) in enumerate(toks):
        if i in used:
            continue
        if i + 1 < len(toks) and re.match(r"(scores?|performance|grades?|marks?|results?|questions?|preparation|completion|papers?|halls?|submissions?)$", toks[i + 1][0]) and s in ("exam", "homework", "school", "test"):
            continue  # an exam score is how something was measured
        side = 1 if is_named(f, toks, i, "ours") else -1 if is_named(f, toks, i, "rival") else 0
        if side:
            out.append((i, side * f["sign"] * (-1 if less_of(i) else 1)))
    return sorted(out), used


WHO = r"(famil(y|ies)|households?|children|students?|pupils|people|persons|areas?|regions?|schools?|countries|states|parents|patients|workers|adults|teens|teenagers|adolescents|individuals|communities|voters|those|men|women|girls|boys)"


def effects(f, toks, banned):
    """Every change or judgement in the sentence, as a dict. good: 1 is good for people, -1 is bad, 0 is mixed. missing: the sentence says that it did not happen. weak: it says little.
    use: only that there was more or less of the thing itself."""
    out, taken = [], set()

    def thing(j):
        return is_named(f, toks, j, "ours") and j not in banned

    def group(j):
        """True for "poorer and wealthier voters", "disadvantaged students": who they are, not what became of them."""
        return bool(re.match(r"(poor(er|est)?|disadvantaged|deprived|vulnerable)$", toks[j][0])) and j + 1 < len(toks) and (
            bool(re.match(WHO + "$", toks[j + 1][0])) or toks[j + 1][0] in ("and", "or", "than") and any(re.match(r"(rich|wealth|affluent|better-off|advantaged|privileged)", toks[k][0]) for k in range(j + 1, min(len(toks), j + 4))))

    def value(j):
        w, s = toks[j]
        if (f["ban"] or f["vice"]) and (thing(j) or USE.match(w) and any(k >= 0 and is_named(f, toks, k, "ours") for k in (j - 1, j - 2))):
            return -1  # less of the very thing a ban is about is what the ban is for
        if j in banned:
            return 0
        if s in f["ours"] | f["rival"] or re.match(r"(claims?|employe[er]s?)$", w):
            return 0
        if group(j):
            return 0
        if j + 1 < len(toks) and TITLE.match(toks[j + 1][0]):
            return 0  # "a privacy law", "mental health advocates": the name of something, not a result
        if s in BAD and WELL.match(w) or s in GOOD and ILL.match(w):
            return 1 if WELL.match(w) else -1  # "affordable" and "costly" share a subject, not a judgement
        last = stem(w.lower().split("-", 1)[1]) if re.match(r"(self|cyber|co|e)-\w", w.lower()) else s  # "self-esteem"
        return 1 if s in GOOD or last in GOOD else -1 if s in BAD or last in BAD else 1 if WELL.match(w) else -1 if ILL.match(w) else 0

    def noun(j):
        """A word such as "harm" can be the thing that fell, a word such as "harmful" cannot."""
        return toks[j][1] in GOOD | BAD or not WELL.match(toks[j][0]) and not ILL.match(toks[j][0])

    def objects(i, back=True, far=6, through=False, amount=False):
        """What an "increase" or a "lower" is about: the next telling words, or the ones just before. Of "wage inequality" only the last word counts."""
        found, gap = [], 0
        if (FALLS.match(toks[i][0]) or re.match(r"(decrease|rise|fall|grow|drop|decline|increase|climb)s?$", toks[i][0]) and toks[i - 1][0] not in ("a", "an", "the", "of", "to", "no", "any", "this") or re.match(r"(reduced|lowered|cut|increased|raised|doubled|halved)$", toks[i][0]) and i and re.match(r"(is|are|was|were|be|been)$", toks[i - 1][0]) or re.match(r"(higher|lower|greater|smaller|larger|longer|shorter)$", toks[i][0]) and toks[i - 1][0] in ("is", "are", "was", "were", "much", "far", "significantly", "considerably", "slightly", "also", "even")) and i + 1 < len(toks) and (re.match(r"(by|to|from|among|amongst|when|once|after|thereafter|during|under|sharply|steadily|immediately|following|significantly|slightly|where|for|in|as|with|over|[.,;]|\d)", toks[i + 1][0]) and toks[i + 1][0] != "in" or toks[i + 1][0] == "in" and not any(value(j) for j in range(i + 2, min(len(toks), i + 6)))):
            for j in range(i - 1, max(-1, i - 9), -1):  # "attrition fell by 33% among those who worked from home": what fell stands before it
                if BREAK.match(toks[j][0]):
                    break
                if value(j) and j not in taken and noun(j):
                    return [j]
        for j in range(i + 1, min(len(toks), i + 22)):
            if j == i + 1 and toks[j][0] in ("and", "but", "while") and re.search(r"(ed|fell|rose|grew|dropped|stopped)$", toks[i][0]):
                break  # "protests stopped and trust rose"
            w = toks[j][0]
            if STOPS.match(w) or w == "without" or w == "," and not found or w == "that" and toks[j - 1][0] == "and" or toks[i][0] == "lack" and VERBS.match(w):
                break
            if not through and j > i + 1 and (UP.match(w) or DOWN.match(w) or SPOILS.match(w) or re.match(r"(improv|worsen|adversely|negatively|positively|harm(s|ed)$|damag(es|ed)$|hurts$|benefit(s|ed)$)", w) or CAUSE.match(w) and toks[j - 1][0] not in ("in", "of", "the")):
                break
            if amount and not found and not (f["ban"] or f["vice"]) and is_named(f, toks, j, "ours") and j not in banned:
                return [j]  # more or less of the thing itself: that says who did it, not what came of it
            if value(j) and j not in taken:
                if found and value(j) == -value(found[-1]) and any(toks[k][0] == "and" for k in range(found[-1] + 1, j)):
                    break  # "lower self-esteem and body dissatisfaction": the second is news of its own
                if found and found[-1] == j - 1:
                    found.pop()
                found.append(j)
                gap = 0
            else:
                gap += w not in (",", "and", "or", "both", "the", "of", "in", "as", "well", "their", "its", "by")
                if gap > (3 if found else far) or found and w in ("due", "through", "via", "because", "by", "from", "based", "among", "amongst", "across", "between", "of", "at", "during", "regarding"):
                    break
        if not found and back:
            for j in range(i - 1, max(-1, i - (16 if i + 1 < len(toks) and toks[i + 1][0] == "than" else 9)), -1):
                if BREAK.match(toks[j][0]):
                    break
                if value(j) and j not in taken and not WELL.match(toks[j][0]) and not ILL.match(toks[j][0]):
                    return [j]
        return found

    doubted = set()  # everything in "there is little evidence that bans reduce screen time or improve sleep"
    for i, (w, _) in enumerate(toks[:-2]):
        if re.match(r"(evidence|proof|indications?|support|sign|signs|links?|relationships?|associations?|correlations?|connections?)$", w) and (toks[i + 1][0] in ("that", "of", "for", "between") or re.match(r"(linking|connecting|tying|relating|associating|supporting|showing|suggesting|indicating)$", toks[i + 1][0])) and any(re.match(r"(no|little|limited|insufficient|scant|without|lack|weak|not-find|hardly)$", toks[j][0]) for j in range(max(0, i - 4), i)):
            stop = next((j for j in range(i + 2, len(toks)) if toks[j][0] in (",", ";", ".", "but", "however", "although", "while")), len(toks))
            doubted |= set(range(i + 2, stop))

    def denied(i):
        if i in doubted:
            return True
        for j in range(i - 1, max(-1, i - 8), -1):
            if STOPS.match(toks[j][0]) or toks[j][0] == "," and not any(NEVER.match(toks[k][0]) for k in range(max(0, j - 3), j)):
                return False
            if re.match(r"lack", toks[j][0]) and any(VERBS.match(toks[k][0]) for k in range(j + 1, i)):
                continue  # "a lack of discipline was named as a disadvantage"
            if NEVER.match(toks[j][0]) and any(toks[k][0] in ("who", "that", "which", "those") for k in range(max(0, j - 3), j)) and any(is_named(f, toks, k, side) for k in range(j + 1, i) for side in ("ours", "rival")):
                return False  # "students who did not come to the classroom performed worse": only the coming is denied
            if NEVER.match(toks[j][0]) and (toks[j][0].lower() != "without" or i - j == 1 or i - j == 2 and re.match(r"(any|a|an|the|much|further|significantly|necessarily|also)$", toks[j + 1][0])):
                return True
        return False

    def purpose(i):
        if i > 1 and toks[i - 1][0] == "to" and (toks[i][0].endswith("ed") or any(re.match(r"(links?|linked|linking|ties|tied|connect(s|ed)?|attribut(es|ed)|leads?|led|contribut\w+)$", toks[k][0]) and not any(STOPS.match(toks[n][0]) or toks[n][0] == "," for n in range(k, i)) for k in range(max(0, i - 14), i - 1))):
            return False  # "research links the ban to improved focus"
        return i > 0 and toks[i - 1][0] == "for" and toks[i][0].endswith("ing") or i > 0 and toks[i - 1][0] == "to" and not (i > 1 and RESULTS_IN.match(toks[i - 2][0]))

    def add(i, good, about=(), weak=False):
        taken.update({i, *about})
        out.append({"at": i, "good": good, "missing": denied(i) or any(NEVER.match(toks[j][0]) for j in range(i + 1, max(about, default=i))), "weak": weak, "about": tuple(about),
                    "use": bool(about) and all(is_named(f, toks, j, "ours") or USE.match(toks[j][0]) and any(k >= 0 and is_named(f, toks, k, "ours") for k in (j - 1, j - 2)) for j in about)})

    def total(way, about):
        values = {way * value(j) for j in about}
        return values.pop() if len(values) == 1 else 0

    for i, (w, _) in enumerate(toks):
        if re.match(r"(protect|shield|safeguard|sav(e|es|ed|ing)$|spar(e|es|ed|ing)$|prevent|guard|insulat)", w):
            danger = next((j for j in range(i + 1, min(len(toks), i + 7)) if toks[j][0] in ("from", "against")), None)
            for j in range(danger + 1 if danger else len(toks), min(len(toks), (danger or 0) + 9)):
                if STOPS.match(toks[j][0]):
                    break
                if value(j) < 0:
                    taken.add(j)  # what they are kept safe from is no harm that was done

    for i, (w, s) in enumerate(toks):
        if i in taken or i in banned or purpose(i) or group(i):
            continue
        if w == "effectively" and i and i + 1 < len(toks) and not STOPS.match(toks[i + 1][0]) and not re.match(r"(work|function|perform|act|operat|respond|teach|learn)", toks[i - 1][0]):
            continue  # "how they can effectively use it"
        if re.match(r"(problematic|excessive|compulsive|addictive|inappropriate|pathological)$", w) and any(thing(j) for j in range(i + 1, min(len(toks), i + 3))):
            continue  # "problematic phone use" names a kind of use, it reports nothing
        way = 1 if UP.match(w) else -1 if DOWN.match(w) else 0
        if way and i + 1 < len(toks) and re.match(r"(effects?|impacts?|influences?)$", toks[i + 1][0]):
            continue  # "less impact on learning": how much, but not which way
        if w in ("make", "makes", "made", "making") and i + 2 < len(toks) and toks[i + 1][0] == "it" and re.match(r"(much|a|far|even|more|less|easier|possible|simpler|harder|tougher|difficult|impossible)$", toks[i + 2][0]):
            how = next((j for j in range(i + 2, min(len(toks), i + 6)) if re.match(r"(easier|easy|possible|simpler|harder|hard|tougher|difficult|impossible)$", toks[j][0])), None)
            if how:
                good = 1 if re.match(r"(eas|poss|simp)", toks[how][0]) else -1
                later = next((j for j in range(how + 1, min(len(toks), how + 10)) if value(j) and not thing(j) and j not in banned or STOPS.match(toks[j][0])), None)
                add(i, -good if later and value(later) < 0 else good)  # "easier to cheat" is bad news
                taken.add(how)
                continue
        if re.match(r"(small|minimal|negligible|minor|tiny|trivial)$", w) and i and re.match(r"(is|are|was|were|remains?|remained)$", toks[i - 1][0]):  # "the cost is small"
            about = objects(i)
            if about:
                add(i, total(-1, about), about)
            continue
        if w == "challenging" and not (i and re.match(r"(is|are|was|were|be|been|more|most|very|as|it|highly|particularly|find|found|especially|too)$", toks[i - 1][0])):
            continue  # "challenging the law" is not a hardship
        if way and i > 1 and toks[i - 1][0] == "with" and re.match(WHO + "$", toks[i - 2][0]):
            continue  # "families with fewer resources": who they are, not what happened to them
        ahead = [toks[j][0] for j in range(i + 1, min(len(toks), i + 6))]
        if re.match(r"(negative|negatively|inverse|inversely|positive|positively)$", w) and any(re.match(r"(relationships?|correlations?|associations?|links?|associated|correlated|related|linked)$", a) for a in ahead[:4]):
            tie = next(j for j in range(i + 1, min(len(toks), i + 6)) if re.match(r"(relationships?|correlations?|associations?|links?|associated|correlated|related|linked)$", toks[j][0]))
            by = next((j for j in range(tie + 2, min(len(toks), tie + 10)) if is_named(f, toks, j, "ours") or is_named(f, toks, j, "rival")), None) if toks[min(tie + 1, len(toks) - 1)][0] == "between" else None
            joined = next((j for j in range(by + 1, min(len(toks), by + 7)) if toks[j][0] in ("and", "with")), None) if by else None
            if joined:  # "a positive association between remote work and productivity": of the two only the second is news
                end = next((j for j in range(joined + 1, min(len(toks), joined + 12)) if STOPS.match(toks[j][0]) or toks[j][0] == ","), min(len(toks), joined + 12))
                about = [j for j in range(joined + 1, end) if value(j) and not (j + 1 < end and value(j + 1))]
                if about:
                    add(i, total(-1 if w[0] in "ni" else 1, about), about)
                    out[-1]["by"] = by
                continue
            about = [j for j in objects(i, False, 14, True) if not is_named(f, toks, j, "ours")]
            if about:
                add(i, total(-1 if w[0] in "ni" else 1, about), about)
            continue
        if re.match(r"(replac\w+|substitut\w+|match|rival)$", w) and i and re.match(r"(cannot|never|not)$", toks[i - 1][0]) and not f["replaces"]:
            add(i, -1)  # "it cannot replace the classroom": it is not as good
            out[-1]["missing"] = False
            continue
        if way or SPOILS.match(w):
            if ahead[:1] and ahead[0] in ("than", "often", "frequently") and w in ("more", "less") and out and not any(BREAK.match(toks[k][0]) or toks[k][0] == "," and value(i - 1) < 0 for k in range(out[-1]["at"], i)):
                if w == "less":  # "students struggled less than"
                    out[-1]["good"] = -out[-1]["good"]
                continue
            about = objects(i, bool(way) and not re.match(r"lack", w), amount=bool(way))
            if about:
                add(i, total(way or -1, about), about)
            elif not way:
                add(i, -1)
            continue
        if re.match(r"(barriers?|obstacles?|hurdles?|drawbacks?|disadvantages?|downsides?|limitations?|problems?|weakness(es)?|challenges?|risks?|dangers?|harms?|concerns?|failures?|shortcomings?|flaws?|ineffectiveness|futility|advantages?|benefits?|strengths?|merits?|gains?)$", w) and not (i and (UP.match(toks[i - 1][0]) or DOWN.match(toks[i - 1][0]))):
            by = next((j for j in range(i + 1, min(len(toks), i + 9)) if is_named(f, toks, j, "ours") and j not in banned or is_named(f, toks, j, "rival") or j in banned and BANS.match(toks[j][0])), None)
            falls = next((j for j in range(by + 1, min(len(toks), by + 5)) if FALLS.match(toks[j][0]) or toks[j][0] == "reduced"), None) if by else None  # "failures in electric cars fell by 12%": the verb tells the news
            if by and not falls and re.match(r"(to|of|for|with|in|from|associated|linked|posed|caused|related|using)$", ahead[0]) and not any(STOPS.match(toks[j][0]) or toks[j][0] in ("is", "are", "was", "were") for j in range(i + 1, by)):
                good = 1 if re.match(r"(advantage|benefit|strength|merit|gain)", w) else -1
                add(i, good)
                out[-1]["by"] = by
                if i and re.match(r"(few|fewer|no|little|minimal)$", toks[i - 1][0]):
                    out[-1]["missing"] = True
                continue
        if (s in GOOD or s in BAD) and ahead and re.match(r"(effects?|impacts?|influence)$", ahead[0]) and not (WELL.match(w) or ILL.match(w)):  # "a deterrent effect"
            add(i, 1 if s in GOOD else -1)
            continue
        if re.match(r"(negative|positive|adverse|harmful|detrimental|beneficial)$", w) and re.match(r"(effects?|impacts?|influences?|consequences?)$", (ahead + [""])[0]) and ahead[1:2] in (["of"], ["from"]) and not any(
                is_named(f, toks, j, side) or BANS.match(toks[j][0]) or re.match(r"(this|these|such|it|them)$", toks[j][0]) for j in range(i + 3, min(len(toks), i + 9)) for side in ("ours", "rival")):
            add(i, 0)  # "the negative effects of a low turnout": something else did it
            continue
        if re.match(r"(sources?|causes?|roots?|drivers?)$", w) and ahead[:1] == ["of"]:  # "a key source of online course dissatisfaction"
            worst = next((j for j in range(i + 2, min(len(toks), i + 8)) if value(j) or STOPS.match(toks[j][0]) or toks[j][0] == ","), None)
            if worst is not None and value(worst) and not thing(worst):
                add(i, value(worst), [worst])
                by = next((j for j in range(i + 2, worst) if is_named(f, toks, j, "ours") or is_named(f, toks, j, "rival")), None)
                if by is not None:
                    out[-1]["by"] = by
                continue
        if re.match(r"(correlations?|associations?|links?|relationships?|connections?)$", w) and ahead[:1] == ["between"] and not denied(i) and not any(re.match(r"(negative|positive|inverse|significant-negative|direct)$", toks[k][0]) for k in range(max(0, i - 3), i)):
            by = next((j for j in range(i + 2, min(len(toks), i + 9)) if is_named(f, toks, j, "ours") or is_named(f, toks, j, "rival")), None)
            joined = next((j for j in range((by or i) + 1, min(len(toks), i + 12)) if toks[j][0] in ("and", "with")), None)
            if by and joined and not any(UP.match(toks[j][0]) or DOWN.match(toks[j][0]) for j in range(joined + 1, min(len(toks), joined + 4))):
                about = next((j for j in range(joined + 1, min(len(toks), joined + 8)) if value(j) and not thing(j) or STOPS.match(toks[j][0]) or toks[j][0] == ","), None)
                if about is not None and value(about) and about not in taken:
                    while about + 1 < len(toks) and value(about + 1):
                        about += 1
                    add(i, value(about), [about])
                    out[-1]["by"] = by
                    continue
        if CURES.match(w) and ahead and ahead[0] in ("for", "to", "against"):
            about = objects(i, False)
            if about:
                add(i, 1, about)
            continue
        if s in GOOD | BAD and any(FALLS.match(toks[j][0]) and not any(BREAK.match(toks[k][0]) or toks[k][0] == "," for k in range(i + 1, j)) for j in range(i + 1, min(len(toks), i + 9))):
            continue  # "online harm against children has declined": the verb tells the news
        if WELL.match(w) or ILL.match(w):
            good = 1 if WELL.match(w) else -1
            about = []
            if re.match(r"(negative|positive)$", w) and any(re.match(r"(effects?|impacts?|influences?)$", a) for a in ahead):
                about = objects(i, False, 14)
                if about and {value(j) for j in about} == {-1}:  # a negative effect on crime is good news
                    good = -good
            elif re.match(r"(improv\w+|better|worse|worsen\w*|poor(er)?|poorly|harm\w*|damag\w+|adversely|negatively|positively|protect\w*|hurts?|benefit\w*|help\w*|inadequate|insufficient|sav(e|es|ed|ing)|effective\w*|best)$", w):
                about = objects(i, False)  # "improved test scores" is one piece of news, not two
                if re.match(r"(help\w*|effective\w*)$", w) and any(DOWN.match(a) or UP.match(a) for a in ahead[:3]):
                    continue  # "helps reduce crime": the next word tells the news
            add(i, good, about)
        elif re.match(r"(caused|created|brought|triggered|induced|posed|driven|produced)$", w) and ahead and (ahead[0] == "by" or ahead[:2] == ["about", "by"]):  # "distractions caused by phones"
            before = next((j for j in range(i - 1, max(-1, i - 5), -1) if value(j) or STOPS.match(toks[j][0]) or toks[j][0] == ","), None)
            by = next((j for j in range(i + 1, min(len(toks), i + 8)) if is_named(f, toks, j, "ours") or is_named(f, toks, j, "rival") or j in banned), None)
            if before is not None and value(before) and before not in taken and by:
                add(i, value(before), [before])
                out[-1]["by"] = by
        elif re.match(r"(shows?|showed|suggests?|suggested|indicates?|indicated)$", w) and ahead[:1] == ["that"]:
            continue  # it reports, it does not bring anything about
        elif CAUSE.match(w) and not (re.match(r"causes?$", w) and ahead and ahead[0] == "of"):
            for j in range(i + 1, min(len(toks), i + 7)):
                if STOPS.match(toks[j][0]) or toks[j][0] == "," or any(g.match(toks[j][0]) for g in (UP, DOWN, WELL, ILL, SPOILS)):
                    break
                if value(j) and j not in taken and not is_named(f, toks, j, "ours"):
                    while j + 1 < len(toks) and value(j + 1):  # "job loss" is a loss
                        j += 1
                    add(i, value(j), [j], bool(WEAK.match(w)))
                    break
    return out


def nothing(toks):
    """True for "no difference", "no effect", "did not differ": a finding that nothing happened."""
    text = " ".join(w for w, _ in toks)
    if re.search(r"\b(effects?|impacts?|success|influence|benefits?|results?)\b (\w+ ){0,4}(has|have|had|is|are|was|were|remains?|remained|proved) (been |so far |still )*(very |quite |rather |only |extremely )?(limited|minimal|negligible|modest|disappointing|insignificant|marginal|tiny|nil)\b|\blimited (success|impact|effects?|results?)\b", text):
        return True  # "its impact has been limited"
    return bool(re.search(r"\b(no|not any|little|nor|neither|without|not(?! (uniformly|only|necessarily|always|equally|directly|merely|just))|hardly any|not-find)\b[^.;,]{0,70}\b(differences?|differ|different|effects?|impacts?|changes?|affect(s|ed)?|influences?|influenced|associations?|associated|relationships?|correlations?|correlated|link|linked)\b", text))


def matters(toks):
    """True if it names something that people care about: health, marks, safety. That early accounts did not change "the choice of a later school type" proves nothing."""
    text = " ".join(w for w, _ in toks)
    return any(s in GOOD | BAD | GAINS | HARMS for _, s in toks) or any(yes.search(text) for _, yes in MAIN) or bool(re.search(r"\b(harm\w*|damag\w+|problems?|danger\w*|risks?|effects?|outcomes?|differences?) *(\.|,|$|(on|in|among|for|between|from) (the |these |those |any )?(children|students|teens|teenagers|adolescents|people|adults|pupils|users|adjustment|development|behaviou?r|brain))", text))


def no_change(sentence):
    """True for a finding that nothing happened. It proves something, though a small AI says that it "proves nothing"."""
    return nothing(tokens(sentence))


FURTHER = re.compile(r"(.{20,}?)[,;] (?:while|whereas|but|and) (.{3,70}?),? (?:is|are|was|were|has|have|had|remains?|remained|did|do|does|showed|scored|reported|performed|fared)? ?(?:been )?(?:much |far |significantly |considerably |even |a lot |slightly |somewhat |substantially |markedly )*"
                     r"(lower|less|worse|fewer|smaller|poorer|weaker|higher|better|greater|more|stronger)\b(?! than)", re.I)


def by_contrast(f, sentence):
    """"Classroom courses reach 70% completion, while online courses are much lower": the side that comes out better, or None."""
    m = FURTHER.match(sentence)
    if not m or not f["rival"]:
        return None
    (one, _), (two, _) = (mentions(f, tokens(part)) for part in (m[1], m[2]))
    one, two = {r for _, r in one}, {r for _, r in two}
    if len(one) != 1 or len(two) != 1 or one == two:
        return None
    word, nouns = m[3].lower(), {1 if s in GOOD else -1 for _, s in tokens(m[1]) if s in GOOD | BAD and s not in f["ours"] | f["rival"]}
    if word in ("better", "worse", "poorer"):
        good = 1 if word == "better" else -1
    elif len(nouns) == 1:
        good = nouns.pop() * (1 if word in ("higher", "greater", "more", "stronger") else -1)
    else:
        return None
    return "for" if two.pop() * good > 0 else "against"


MONEY = r"(?:rs\.? ?|inr ?|₹ ?|\$ ?|€ ?|£ ?|usd ?)"
AMOUNT = re.compile(rf"(?<!per )(?<![\d.,])(?P<money>{MONEY})?(?P<low>\d[\d,]*(?:\.\d+)?)(?![\d]|[.,/]\d)(?: ?(?:-|–|—|to) ?{MONEY}?(?P<high>\d[\d,]*(?:\.\d+)?)(?![\d]|[.,]\d))? ?(?P<scale>lakhs?|crores?|million|billion|thousand)?(?P<share> ?(?:%|per ?cent))?(?! ?(?:years?|km range|people|respondents|cities|states|vehicles)\b)", re.I)
SCALES = {"thousand": 1e3, "lakh": 1e5, "million": 1e6, "crore": 1e7, "billion": 1e9}
COMPARES = re.compile(r",? (?:while|whereas|versus|vs\.?|as against|against|(?:in|by|as|when) compar\w+ (?:to|with)|compared (?:to|with)|in (?:stark |sharp )?contrast (?:to|with)|and|but|than) ", re.I)
LESS_IS_GOOD = re.compile(r"\b(costs?|costing|costlier|cheaper|pric\w+|premiums?|emit\w*|emissions?|co2|carbon|pollut\w+|maintenance|servic\w+|repairs?|spen[dt]\w*|fees?|tax(es)?|gst|problems?|faults?|fail(?:s|ed|ing|ures?)?|breakdowns?|deaths?|accidents?|injur\w+|crash\w*|fires?|errors?|(?:re)?(?:fuel|charg)\w* time|moving parts|depreciat\w+|"
                          r"los(?:e|es|s|ses|ing)|drop-?outs?|absen\w+|sick (?:days?|leaves?)|days off|charge[sd]? (?=(?:\w+ ){0,3}(?:rs|₹|inr|\$|€|£))|(?:needs?|needed|takes?|took|requires?|required) (?:\w+ ){0,2}\d[\d –-]*(?:to \d+ )?(?:\w+ )?(?:seconds|minutes|hours|days|weeks|months)|(?:refuell?ed|charged|recharged|filled|completed|finished|done) in)\b", re.I)
MORE_IS_GOOD = re.compile(r"\b(retain\w*|resale|(?:hold|keep)s? (?:their |its )?value|range|completion|scor\w+|marks|productiv\w*|output|satisf\w+|incomes?|salar\w+|wages?|earn\w*|surviv\w+|efficien\w+|convert\w*|profit\w*|sav(?:e|es|ing|ings)|speed|pass(?:ed|ing)?|attendance|accura\w+|returns?|"
                          r"attainment|retention|turnout|yields?|attention|life ?span|last(?:s|ed)?|could (?:read|write|solve|pass|answer|do|subtract|divide|name|explain)|remember\w*|recall\w*|learn(?:ed|t)?|understood|graduat\w+|recovered|"
                          r"found (?:a |good |better )?(?:jobs?|work)|zinc|iron|protein|calcium|vitamins?|nutrients?|fib(?:re|er)|capacity factor)\b", re.I)


def by_figures(f, sentence):
    """"An electric car costs Rs 1 per km, while a petrol car costs Rs 7": the side with the better figure, or None. Both things have to be named, each with a figure of the same kind."""
    if not f["rival"]:
        return None
    sentence = simpler(re.sub(r"\([^)]*\)", " ", sentence))
    for m in COMPARES.finditer(sentence):
        left = re.split(r"[.;:] |, (?:and|but|so) ", sentence[:m.start()])[-1]
        right = re.split(r"[.;:] |—|, (?:and|but|so|since|because|resulting|making|with|which|according|mainly|due|thanks|saving|giving|even) | (?:since|because|resulting|according to) ", sentence[m.end():])[0]
        one, two = ({r for _, r in mentions(f, tokens(part))[0]} for part in (left, right))
        a, b = [re.sub(r"\bCO2\b", "", part) for part in (left, right)]
        a, b = [x for x in AMOUNT.finditer(a)], [x for x in AMOUNT.finditer(b)]
        if len(one) != 1 or len(two) != 1 or one == two or not a or not b:
            continue
        def unit(text, x):
            word = re.match(r"\s*([a-z]{2,})", text[x.end():], re.I)
            return word and word[1].lower()[:3]
        far = ("km", "mil", "kil", "met")
        b = next((x for x in b if unit(right, x) not in far), b[0])  # "53 tons over 300,000 km": the tons are compared
        a = [x for x in a if bool(x["share"]) == bool(b["share"]) and bool(x["money"]) == bool(b["money"]) and (x["share"] or x["money"] or not re.search(r"\b(?:class|grade|standard|aged?|year) $", left[:x.start()], re.I) and not re.match(r"(?:19|20)\d\d\b(?! [a-z]*(?:rupees|dollars|hours|minutes))", x[0].strip()))]
        if not a:
            continue
        a = next((x for x in reversed(a) if unit(left, x) and unit(left, x) == unit(right, b)), None) or next((x for x in reversed(a) if unit(left, x) not in far), a[-1])
        more, less = (p.search(left) or p.search(right[:b.end() + 40]) for p in (MORE_IS_GOOD, LESS_IS_GOOD))
        if re.search(r"\b(retain\w*|resale|efficien\w+)\b|\b(?:hold|keep)s? (?:their |its )?value\b", left, re.I):
            less = None  # "keeps 50% of its price" is about what is kept
        if bool(more) == bool(less):
            continue
        size = [sum(float(x[k].replace(",", "")) for k in ("low", "high") if x[k]) / (2 if x["high"] else 1) * SCALES.get((x["scale"] or "").lower().rstrip("s"), 1) for x in (a, b)]
        if size[0] != size[1]:
            ahead = one.pop() if (size[0] > size[1]) == bool(more) else two.pop()
            return "for" if ahead > 0 else "against"
    return None


def by_number(f, toks, who, yardstick):
    """"The passing rate was 81% in class and 60% online": the side with the better figure, or None."""
    if not f["rival"]:
        return None
    def pairs(places):
        out = []
        for i, r in who:
            figure = next((toks[j][0] for j in places(i) if 0 <= j < len(toks) and re.match(r"\d", toks[j][0])), None)
            if figure and (not out or out[-1][0] != r):
                out.append((r, figure))
        return out

    seen, ahead = pairs(lambda i: range(i + 1, i + 12)), pairs(lambda i: range(i - 1, i - 5, -1))  # "online 60%" or "60% of those online"
    if len(ahead) == 2 and ahead[0][1] != ahead[1][1]:
        if len(seen) == 2 and seen[0][1] != seen[1][1]:
            return None
        seen = ahead
    elif len(seen) == 1 and len(ahead) == 1 and seen[0][0] != ahead[0][0]:  # "online 40%, compared with 15% in the classroom"
        seen += ahead
    nouns = {1 if s in GOOD else -1 for w, s in toks if s in GOOD | BAD and not s in f["ours"] | f["rival"]}
    if len(seen) != 2 or seen[0][0] == seen[1][0] or len(nouns) != 1 or ("%" in seen[0][1]) != ("%" in seen[1][1]):
        return None
    a, b = (float(re.sub(r"[^\d.]", "", n).strip(".") or 0) for _, n in seen)
    if a == b:
        return None
    return "for" if (seen[0][0] if a > b else seen[1][0]) * nouns.pop() > 0 else "against"


def elsewhere(f, toks):
    """True for "no effect of advertising on alcohol sales": what had no effect is not what we speak of."""
    for i, (w, _) in enumerate(toks[:-1]):
        if re.match(r"(effects?|impacts?|influences?|associations?|relationships?|links?|correlations?|differences?)$", w) and toks[i + 1][0] in ("of", "between"):
            return not any(is_named(f, toks, j, side) or BANS.match(toks[j][0]) for j in range(i + 2, min(len(toks), i + 9)) for side in ("ours", "rival"))
    return False


TITLE = re.compile(r"(laws?|acts?|bills?|polic(y|ies)|regulations?|settings?|commissioners?|commission|ministry|department|authority|council|agency|foundation|institute|cent(er|re)|organi[sz]ations?|advocates?|experts?|professionals?|officials?|campaigners?|services?|sector|industry|toolkit|curriculum|courses?|classes|lessons?|care)$", re.I)
FILLER = re.compile(r"(on|in|of|the|use|usage|using|time|daily|spent|spend|amount|access|to|their|his|her|exposure|consumption|hours|screen|your|children's|child's)$", re.I)
FAMILY = {"free": r"free|tuition|fees?|costs?|loans?|debts?|afford\w*|subsid\w*|scholarships?|waivers?|grants?|aid|promise", "compulsory": r"compuls\w*|mandat\w*|obligat\w*|requir\w*|enforc\w*|forced|voluntary|optional|conscript\w*|draft\w*",
          "paid": r"paid|pay\w*"}
FAMILY.update(mandatory=FAMILY["compulsory"])
FORWARD = re.compile(r"(leads?|led|leading|results?|resulted|resulting|prompt\w*|caus(?:e|es|ed|ing)|encourag\w+|introduc\w+|trigger\w*|motivat\w+|forc(?:e|es|ed|ing)|driv\w+|drove|adopt\w*|justif\w+|catalyz\w+|catalys\w+)$", re.I)


TOLD = re.compile(r".{0,300}?\b(?:finds?|found|shows?|showed|suggests?|suggested|concludes?|concluded|reports?|reported|indicates?|indicated|reveals?|revealed|demonstrates?|demonstrated|confirms?|confirmed) that ((?:while|although|though|even though|whereas) .{40,})$")
ASIDE = re.compile(r"(?:While|Although|Though|Even though|Whereas|Despite|In spite of|Alongside|Besides|Aside from|Apart from) ([^;]{10,200}?), (?=(?:there|it|they|this|these|the|no|most|many|we|[a-z]+s?)\b)(.+)$")
CLAUSES = re.compile(r"(?:,? and|,|;) (?=(?:[\w'’-]+ ){1,6}(?:was|were|is|are|has|have|had) (?:[\w-]+ ){0,2}(?:correlated|associated|related|linked)\b)")
HALVES = re.compile(r"(.{25,}?)[,;] (?:but|whereas) (.{12,})$")


TOGETHER = re.compile(r"\b(prefer\w*|demand|desire|wish|call\w*|support) (for |of )?(a |the |some )?(more )?(hybrid|blended|mixed)\b|\b(us(e|es|ing)|combin(e|es|ing|ation of)|mix(es|ing|ture of)?|blend(s|ing)?|integrat(e|es|ing)|balanc(e|es|ing)|alternat(e|es|ing)( between)?|mix of|blend of) (of )?(both|the two)\b|\bboth (methods|modes|formats|approaches|options|ways|systems)? ?(together|combined|side by side)\b|\b(a|the) (combination|mix|blend|mixture) of (both|the two)\b", re.I)


STOPPED = r"(?:abolished|stopped|halted|suspended|ended|paused|discontinued|scrapped|repealed|lifted|withdrawn|dropped|removed|reversed|relaxed|struck down|done away with|taken away|given up)"


def _over(topic, sentence):
    """"After executions were stopped", "after Chile dropped compulsory voting": the many ways to say that a measure ended, said in one way."""
    f = frame(topic)
    if f["rival"] or not (f["act"].startswith("aboli") or f["act"] in FAMILY):
        return sentence  # "after the phone ban was lifted" is read as it stands
    kept = re.sub(r"^\w+ing ", "", measure(topic) or "")  # "abolishing death penalty": what ends is the death penalty
    thing = re.escape(kept)
    if not kept:
        return sentence
    said = canonical(sentence)
    said = re.sub(rf"({thing}.{{10,160}}?\b(?:when|once|after)) it (?=(?:was|were|had been|is) )", rf"\1 {kept} ", said, count=1, flags=re.I)
    out = re.sub(rf"\b(after|since|when|once|where|until|before) (?:the |its |their |all |public )*({thing})(?: (?!and\b|or\b|which\b|that\b)[a-z]+){{0,3}}? (?:was|were|had been|has been|have been|is|are|got) (?:\w+ly )?{STOPPED}\b", r"\1 the abolition of \2", said, flags=re.I)
    out = re.sub(rf"\b(after|since|when|once) (?:the |its |their |all |public )*({thing}) (?:\w+ly )?(?:ended|stopped|ceased|came to an end|came to a halt)\b", r"after the abolition of \2", out, flags=re.I)
    out = re.sub(rf"\b(?:when|once) (?=the abolition of)", "after ", out, flags=re.I)
    out = re.sub(rf"\b(?:stopped|halted|suspended|ended|paused|discontinued|dropped|scrapped|repealed|lifted|gave up|did away with|struck down|withdrew) (?:the |its |their |all )*(?:use of )?(?:the )?(?={thing}\b)", "abolished ", out, flags=re.I)
    return out if out != said else sentence


COMPARED = re.compile(r".{0,260}?\b(?:compar(?:ed|ing|es?)|surveyed|studied|examined|analy[sz]ed|looked at|tracked|followed)\b[^.;]{5,220}? and (?:\w+ )?(?:found|finds?|showed|shows?|concluded|concludes?|reported|saw) that (.{30,})$")
REMARK = re.compile(r"\s?[—–]\s?(?:despite|although|though|while|even|in spite of)\b[^—–]{5,90}[—–]\s?")
SO = re.compile(r"(.{50,}?), (?:thus |thereby |therefore )?(?:suggesting|indicating|implying|highlighting|underscoring|underlining|emphasi[sz]ing|reinforcing|raising)\b[^.;]*(?=\.?$)")


def _whole(sentence):
    """What was found, without how: "They compare 36 countries and find that while ..."."""
    sentence = REMARK.sub(" ", sentence)
    told = TOLD.match(sentence) or COMPARED.match(sentence)
    return told[1][:1].upper() + told[1][1:] if told else sentence


def _parts(m):
    return [part[:1].upper() + part[1:] for part in m.groups()]


def speaks_of(topic, sentence):
    """True if the sentence names what the debate is about. "Social skills" is not "social media", and "a ban on gambling adverts" is another ban."""
    return bool(mentions(frame(topic), tokens(sentence))[0])


USAGE = re.compile(r"\b(\d[\d.]* ?(%|per ?cent)|\d+ (in|out of) \d+|most|majority of|half of|a third of|a quarter of|two[- ]thirds of)(?!\w)[^.;]{0,80}\b(use|uses|used|using|own|owns|owned|have|has|had|access(ed)?|watch(ed)?|spend|spent|play(ed)?|drink|drank|smoke[ds]?)\b", re.I)


COUNTED = re.compile(r"\b(having|with|without|have|had) (a |an |their own )?(dedicated|separate|suitable|proper|private) (home )?(office|work ?spaces?|work ?stations?|rooms?)\b|\b(proportion|share|number|percentage) of (the )?(all )?(employees|workers|people|students|pupils|adults|users|jobs|companies|buyers|households)\b[^.;]{0,80}\b(reached|rose to|grew to|stands? at|stood at|increased to|has reached) (about |around |over |nearly )?\d", re.I)  # how many do it says nothing about which is better


CHOSEN = re.compile(r"\bdeterminants? of (\w+ ){0,3}(adoption|purchas\w+|choice|uptake)\b|\b(likelihood|probability|intentions?|willingness|odds|chances?|decisions?) (of|to|for) (\w+ ){0,3}(adopt\w*|buy\w*|purchas\w+|switch\w*|uptake|choos\w+)\b", re.I)  # what makes people choose it says nothing about which is better


SALES = re.compile(r"\b(registrations?|sales|units|market share|penetration|adoption|fleet|chargers|charging (stations|points))\b[^.;]{0,90}\b(reach\w*|grew|grow\w*|rose|risen|cross\w*|growth|up|increas\w+|account\w*|touch\w*|jump\w*|surg\w+|doubled|tripled|stood|allocat\w+|earmarked|sanctioned|registered|installed|operational|recorded|incentivi[sz]ed|funded)\b|\bgrowth was \d|\ballocat\w+ (?:about |around |over |nearly )?(?:₹|rs|inr|\$|€|£)|\b(record|sold|sell|regist|cross|touch)\w*\b[^.;]{0,40}\b(sales|units|registrations|evs|vehicles|cars|scooters|phones)\b|\bhad (?:over|about|around|more than|nearly) [\d,]+ (?:public )?", re.I)  # how many are sold is not how good they are
ONE_PRICE = re.compile(r"\b(cost(s|ing)?|priced?|charges?|range[sd]?|starts?)\b[^.;]{0,40}(rs|inr|₹|\$|€|£) ?\d", re.I)
JUDGED = re.compile(r"\b(less|lower|cheap\w*|low|(only|just)(?= (about |around |a |rs|inr|₹|\$|€|£|\d))|half|third|quarter|fraction|sav(e|es|ed|ing|ings)|afford\w*|econom\w+|more|higher|expensive|costl\w+|dear\w*|than|times|versus|vs|compared|while|whereas|against|high|reduc\w+|cut|drop\w*|fall\w*|premium)\b", re.I)
VARIES = re.compile(r"\b(los(e|es|ing|s of)|degrad\w+|decline\w*)\b[^.;]{0,40}\d[\d.]* ?(%|per ?cent)[^.;]{0,40}\b(per|a|each|every) (year|month)\b(?![^.;]*\b((fast|slow|low|high|less)(er)? than|compared|not the)\b)|\b(can|could|may|might) (swing|vary|differ|fluctuate|range)\b|\b(varies|vary|differs?|depends?) (widely |greatly |a lot |heavily |strongly |largely )?(by|on|upon|across|between|with|from)\b[^.;]*\.?$|\b(contributes?|accounts?|makes? up) (for )?(about |around |roughly |nearly |up to |more than |over |approximately )?\d[\d.–-]* ?(%|per ?cent) (to|of) (the |its |an? )?(total |overall )?(costs?|price|value)\b", re.I)


def undecided(topic, sentence):
    """True if a sentence gives something to both sides, or asks, or only counts the users. Nobody needs to be asked which side it takes."""
    sentence = _whole(sentence)
    if frame(topic)["rival"] and len({r for _, r in mentions(frame(topic), tokens(sentence))[0]}) < 2 and (SALES.search(sentence) or ONE_PRICE.search(sentence)) and not JUDGED.search(sentence):
        return True  # "A petrol car costs Rs 7 per km": is that much or little? Nobody can tell without the other one
    if frame(topic)["ban"] and USAGE.search(sentence) and not HAPPENED.search(sentence):
        toks = tokens(sentence)
        who, banned = mentions(frame(topic), toks)
        if who and not banned and not any(s in GOOD | BAD | GAINS | HARMS and i not in {j for j, _ in who} for i, (_, s) in enumerate(toks)):
            return True  # "95% of teenagers use social media"
    parts = ASIDE.match(sentence) or HALVES.match(sentence)
    if frame(topic)["rival"] and (TOGETHER.search(sentence) or COUNTED.search(sentence) or CHOSEN.search(sentence)):
        return True
    return bool(MIXED.search(sentence) or VARIES.search(sentence)) or sentence.rstrip().endswith("?") or bool(parts) and len({read(topic, part) for part in _parts(parts)}) == 2


LAWMAKING = re.compile(r"\b(legally |by law )?(required|obliged|asked|told) (by law )?to (have|adopt|write|make|draw up) (a |an |their own )?(\w+ )?(policy|policies|bans?|rules?|plans?)\b|\bpropos(ed|es|ing|al) (a |the |to )?(ban\w*|restrict\w*|prohibit\w*|limit\w*|rais(e|ing))\b|\b(pass(ed|es|ing)?|introduc(ed|es|ing)|propos(ed|es|ing)|adopt(ed|s|ing)|enact(ed|s|ing)|sign(ed|s)|approv(ed|es)|draft(ed|s|ing)|amend(ed|s)|consider(s|ed|ing)?) (\w+ ){0,3}(legislation|laws?|bills?|acts?|amendments?)\b", re.I)
HAPPENED = re.compile(r"\b(after|since|following|led|resulted?|fell|rose|declin\w+|increas\w+|reduc\w+|dropp\w+|improv\w+|worsen\w*|no (change|effect|difference|impact))\b", re.I)
AS_BEFORE = re.compile(r"\b(just |still |about )?as (often|frequently|much|many|likely|common|high|low|active\w*)\b[^.;]{0,60}\bas (they |it |he |she )?(had |did |was |were |have )?(been )?(before|prior to|in the past)\b|\b(still (had|have|has|use[ds]?|using|access\w*|able to|buy|bought|smok\w+|dr[aiu]nk\w*|own\w*|active|on)|continu(ed|e|ing) (to use|using|to access|accessing|to buy|to smoke|to drink))\b[^.;]{0,60}\b(after|despite|under|since|in spite of) (the |a |its )?(\w+ ){0,2}ban\b|\b(unchanged|the same) (as|since|after|despite)\b[^.;]{0,30}\bban\b", re.I)


AROUND = re.compile(r"\b(get(s|ting)? (a)?round|got (a)?round|gotten (a)?round|bypass\w*|circumvent\w*|evad(e|es|ed|ing)|sidestep\w*|dodg(e|es|ed|ing)|work(ed|ing)? (a)?round|flout\w*|ignor(e|es|ed|ing)|defy|defied|defying) (the |these |this |its |their |such |any )?(\w+ ){0,2}(bans?|restrictions?|rules?|limits?|age (checks?|verification|limits?))\b", re.I)
NOT_ENOUGH = re.compile(r"\b(is|are|was|were|be|been|proved|will be|would be)( (simply|clearly|just|still|probably|likely|by (itself|themselves)))? ?(not|n't|never) (been )?(enough|sufficient|the (answer|solution|whole answer))\b|\b(is|are|was|were|proved) insufficient\b", re.I)
HARDER = re.compile(r"\b(cannot|can't|could not|couldn't|unable|hard(er)?|difficult|impossible|fail(ed|s)?|few|fewer|only|unless|if|prevent\w*|stop\w*|without|no|not|never|less)\b", re.I)


def read(topic, sentence):
    """"for", "against", or None if the wording is not clear enough."""
    sentence = re.sub(r",? such as (those|the ones|ones) (that|who|which|with|without|in)\b[^.;,]*", "", sentence)  # an example in passing
    if frame(topic)["rival"]:  # "the move from home to the office brought more stress": that is what the office does
        sentence = re.sub(r"(?<=\w{4}),? unless [^.;,]{5,100}\.?$", ".", sentence)  # the exception does not change who is ahead
        sentence = re.sub(r"\b(transition(?:s|ing|ed)?|return(?:s|ing|ed)?|shift(?:s|ing|ed)?|mov(?:e|es|ing|ed)|switch(?:es|ing|ed)?|chang(?:e|es|ing|ed)|go(?:es|ing)? back|went back) from [^,;.]{3,60}? (?:back )?to ", r"\1 to ", sentence, count=1, flags=re.I)
    if UNSURE.search(sentence) or sentence.rstrip().endswith("?") or MIXED.search(sentence) or VARIES.search(sentence):
        return None
    if AROUND.search(sentence) and frame(topic)["ban"] and not HARDER.search(sentence):
        return "against"  # "70% of those still using said getting around the ban was easy"
    enough = NOT_ENOUGH.search(sentence)
    if enough and not frame(topic)["rival"]:  # "banning phones is not enough to tackle the harm"
        who, banned = mentions(frame(topic), tokens(sentence[:enough.start()]))
        roles = {r for i, r in who if not frame(topic)["ban"] or i in banned}
        if roles == {1}:
            return "against"
    if LAWMAKING.search(sentence) and not HAPPENED.search(sentence):
        return None  # that a law was made says nothing about what it does
    if AS_BEFORE.search(sentence) and frame(topic)["ban"] and BANS.search(sentence.split()[-1]) is None and re.search(r"\bban(s|ned|ning)?\b", sentence, re.I):
        return "against"  # "they use it just as often as before the ban"
    sentence = _over(topic, _whole(sentence))
    moral = SO.match(sentence)
    if moral and not frame(topic)["rival"] and read(topic, moral[1] + "."):
        return read(topic, moral[1] + ".")  # what the writer makes of it changes nothing
    reason = re.match(r"(.{25,}?),? because (?!of\b).{10,}$", sentence)
    if reason and read(topic, reason[1] + "."):
        return read(topic, reason[1] + ".")  # why it happened does not change what happened
    clauses = CLAUSES.split(sentence)
    if len(clauses) > 1 and all(re.search(r"\b(correlated|associated|related|linked)\b", part) for part in clauses):  # "sport was positively linked to X, and phone addiction was negatively linked to Y"
        told = {read(topic, part[:1].upper() + part[1:].rstrip(" .") + ".") for part in clauses if mentions(frame(topic), tokens(part))[0]}
        return told.pop() if len(told) == 1 else None
    if frame(topic)["rival"]:
        if TOGETHER.search(sentence) or CHOSEN.search(sentence):
            return None  # "use both": that is no victory for either
        same = re.match(r"(.{30,}?),? (?:thus |thereby |therefore )?(?:suggesting|indicating|implying|which (?:suggests|indicates|implies|means)|demonstrating|showing) (?:that )?", sentence)
        if same and nothing(tokens(same[1])) and len({r for _, r in mentions(frame(topic), tokens(same[1]))[0]}) == 2:
            sentence = same[1]  # the finding is that they do not differ, whatever the authors make of it
    if by_contrast(frame(topic), sentence):
        return by_contrast(frame(topic), sentence)
    if by_figures(frame(topic), sentence):
        return by_figures(frame(topic), sentence)
    if frame(topic)["rival"]:
        favours = re.search(r"\b(?:costs?|ownership|economics|numbers|figures|evidence|data|comparison|results?|balance|maths?)\b[^.;,]{0,30}\bfavou?r(?:s|ed|ing)? (.{3,40})", sentence, re.I)
        liked = favours and [r for _, r in mentions(frame(topic), tokens(favours[1]))[0]]
        if liked:  # "the total cost now favours electric cars"
            return "for" if liked[0] > 0 else "against"
        gap = re.match(r"(.{12,}?\b(?:lower|higher|less|more|fewer|better|worse|cheaper|safer|faster|slower|cleaner|greater) )(?:than|compared (?:to|with)) (?!(?:about |around |nearly |just )?(?:\d|[\$₹£€]|rs\b|half\b|one\b|two\b|three\b|four\b|five\b|ten\b|an? (?:third|quarter|half|dozen|hundred|thousand|million|decade|year)\b))(.+)$", sentence)
        if gap and not mentions(frame(topic), tokens(gap[1]))[0] and len({r for _, r in mentions(frame(topic), tokens(gap[2]))[0]}) == 1 and rivals(topic):
            sentence = f"With {rivals(topic)[0 if mentions(frame(topic), tokens(gap[2]))[0][0][1] < 0 else 1]}, {sentence[0].lower()}{sentence[1:]}"  # "emissions are 30% lower than with petrol cars": of two things, the other one is meant
    aside = ASIDE.match(sentence)
    if aside:  # what is granted first is not what the sentence says
        f = frame(topic)
        toks = tokens(aside[1])
        who, banned = mentions(f, toks)
        main = _parts(aside)[1]
        if who and not mentions(f, tokens(main))[0]:
            main = re.sub(r"\b(they|it|these|this)\b", "the ban" if banned else toks[who[0][0]][0], main, count=1, flags=re.I)
        if who or mentions(f, tokens(main))[0]:
            return read(topic, main)
    late = re.match(r"(.{40,}?), (?:although|though|even though|while) (.{12,})$", sentence)
    if late:  # "most noticed no change, although one in four did"
        first, second = read(topic, late[1].rstrip(",") + "."), read(topic, late[2][:1].upper() + late[2][1:])
        if not first and second and not mentions(frame(topic), tokens(late[1]))[0]:
            return second  # "bullying hurts grades, while more phone use was linked to bullying"
        return first if first and second in (first, None) else None
    halves = HALVES.match(sentence)
    if halves:  # "it goes far, but it costs Rs 55 lakh": both halves have to be understood
        parts = _parts(halves)
        f = frame(topic)
        toks = tokens(parts[0])
        who, banned = mentions(f, toks)
        if who and not mentions(f, tokens(parts[1]))[0]:  # "the ban is a bold experiment, but its impact has been limited"
            parts[1] = re.sub(r"^(Its?|Their|They|This|These)\b", lambda m: ("The ban" if banned else toks[who[0][0]][0]) + ("'s" if m[1] in ("Its", "Their") else ""), parts[1], count=1)
        first, second = (read(topic, half) for half in parts)
        return first if first and first == second else second if second and not first else None
    found = re.match(r".{0,260}?\bwe (?:also |then |thus )?(?:find|found|show|showed|conclude|concluded|observe|observed) (?:that )?(.{30,})$", sentence)
    if found and mentions(frame(topic), tokens(found[1]))[0]:
        sentence = found[1][:1].upper() + found[1][1:]  # how they went about it may name things that did nothing
    sentence = re.sub(r"^As (the number|the share|more)\b[^,]{5,140}, ", "", sentence)
    f = frame(topic)
    toks = tokens(sentence)
    if f["act"] in FAMILY and not re.search(rf"\b({FAMILY[f['act']]})\b", canonical(sentence), re.I):
        return None  # "students with a college education" says nothing about free college
    who, banned = mentions(f, toks)
    if not who and f["sign"] < 0 and f["ban"]:  # "the policy", "the regulation": in a debate on a ban that is the ban
        who = [(i, 1) for i, (w, _) in enumerate(toks) if re.match(r"(policy|policies|regulations?|law|laws|legislation|levy|measures?|intervention)$", w)][:1]
    elif f["ban"] and not banned and all(any(k in range(i - 3, i + 1) and USE.match(toks[k][0]) for k in range(len(toks))) or any(USE.match(toks[k][0]) for k in range(i, min(len(toks), i + 2))) for i, _ in who):
        rule = [i for i, (w, _) in enumerate(toks) if re.match(r"(policy|policies|regulations?|law|laws|legislation|levy|intervention)$", w)][:1]
        if rule and rule[0] < who[0][0]:
            who, banned = [(rule[0], 1)] + who, {rule[0]}
    if not who:
        return None
    if MANY.search(sentence) and f["act"] and not re.search(r"\b(only|just|few|fewer|less|no|not) ", sentence):
        return "for" if {r for _, r in who} == {1} else None  # many countries have done it already
    if f["rival"] and {r for _, r in who} == {1, -1}:  # "82% prefer working from home to working in an office"
        likes = next((i for i, (w, _) in enumerate(toks) if re.match(r"prefer", w, re.I) or LIKES.match(w) and any(t[0] in ("over", "than", "rather", "better") for t in toks[i:i + 12])), None)
        if likes is not None and not any(NEVER.match(toks[j][0]) for j in range(max(0, likes - 4), likes)):
            by = toks[likes + 1][0] == "by" if likes + 1 < len(toks) else True
            order = [r for i, r in who if i < likes][-1:] if by else [r for i, r in who if i > likes][:1]
            if order:
                return "for" if order[0] > 0 else "against"
    # What comes after "than" or "compared with" is only the yardstick, up to the next comma or the verb it stands before.
    yardstick = set()
    for i, (w, _) in enumerate(toks):
        if AFTER.match(w):
            relative = False
            for j in range(i + 1, len(toks)):
                t = toks[j][0]
                relative = relative or t in ("who", "that", "which", "where", "when", "those")
                if t in (",", ";", ".", "because", "due") or t == "account" and toks[j - 1][0] == "on" or t == "and" and j + 1 < len(toks) and any(g.match(toks[j + 1][0]) for g in (UP, DOWN, VERBS)) or not relative and j > i + 2 and VERBS.match(t):
                    break
                yardstick.add(j)
    if f["rival"] and len({r for _, r in who}) == 1 and any(i in yardstick and toks[i - 1][0] not in ("not", "non", "never", "without", "no") for i, _ in who) and any(i not in yardstick for i, _ in who):
        return None  # "well-made online classes do better than other online classes"
    news = [e for e in effects(f, toks, banned) if e["at"] not in yardstick]
    if f["asked"] and not f["asked"].search(sentence):
        return None
    why = next((j for j, (w, _) in enumerate(toks) if w in ("due", "owing") or w == "because" or w == "account" and j and toks[j - 1][0] == "on"), None)
    if why and any(i < why for i, _ in who) and not any(i > why for i, _ in who) and news and all(e["at"] > why for e in news):
        return None  # "states keep it because of their higher crime rates": the crime is the reason, not the result
    idle = set()
    if any(not e["use"] for e in news):
        idle = {j for e in news if e["use"] and not banned for j in range(min(e["about"]) - 1, max(e["about"]) + 2)}  # "a low phone dependency"
        news = [e for e in news if not e["use"]]  # "more time on phones" is who did it, not what came of it
    part = {j + k for e in news for j in e["about"] for k in (0, -2, -1, 1) if not j + k < e["at"] < j}  # "alcohol sales fell", "the use of plastic bags fell": what changed is not what changed it
    named = [(i, r) for i, r in who if i not in yardstick]
    everyone = {r for _, r in who}
    other = -who[0][1] if not named and len(everyone) == 1 and (f["opposite"] or banned) else None  # "higher than under voluntary voting" speaks of the other case
    compared = len(everyone) == 2 and bool(yardstick)

    def between(a, b):
        return [toks[k][0] for k in range(min(a, b) + 1, max(a, b))]

    def doer(e):
        """The role of what brought this about: 1, -1, or None if it cannot be told."""
        at = e["at"]
        if other:
            return other
        if e.get("by") is not None:
            return dict(who).get(e["by"], min(who, key=lambda x: abs(x[0] - e["by"]))[1])
        if e["use"] and (f["ban"] or f["vice"]):
            return 1 if any(i in banned for i, _ in named) else None
        effect = next((j for j in range(at + 1, min(len(toks) - 1, at + 4)) if re.match(r"(effects?|impacts?|influences?|power|value|benefits?)$", toks[j][0]) and toks[j + 1][0] in ("of", "from")), None)
        if effect:  # "a deterrent effect of capital punishment", "a small positive average effect of working from home"
            of = [r for i, r in named if effect + 1 < i <= effect + 8]
            if of:
                return of[0]
        for place in [j for j in range(at + 1, min(len(toks), at + 13)) if toks[j][0] in ("in", "among", "at") and not any(STOPS.match(w) or w == "," for w in between(at, j))]:
            if any(re.match(r"(that|which|where|who|with|without)$", toks[k][0]) for k in range(place + 1, min(len(toks), place + 5))):  # "safer in states that have abolished it"
                there = {r for i, r in named if i > place and not any(STOPS.match(w) for w in between(place, i))}
                if len(there) == 1:
                    return there.pop()
        before = [(i, r) for i, r in named if i < at and (i not in part or i in banned) and not (i in idle and any(r != q and j not in idle for j, q in named))]
        close = [(i, r) for i, r in before if not any(STOPS.match(w) for w in between(i, at))]
        after = [(i, r) for i, r in named if i > at and i not in part and not any(STOPS.match(w) for w in between(at, i)) and
                 any(WITH.match(toks[j][0]) or toks[j][0] == "between" or toks[j][0] in ("in", "of", "for") and (compared or toks[j][0] == "in" and re.match(r"\w*(er|more|less|better|worse)$", toks[at][0])) for j in range(max(0, i - 4), i))]
        for group in (close, after, before):
            roles = {r for _, r in group}
            if len(roles) == 1:
                return roles.pop()
            if len(roles) == 2 and group is not before:
                near = max(group, key=lambda x: -abs(x[0] - at))
                return near[1] if group is close and any(w in (",", "and") for w in between(min(i for i, _ in group), near[0])) and near[0] in banned | {i for i, _ in who} and len(between(near[0], at)) < 5 else None
        if len(everyone) == 1 and named and named[0][0] > at and not any(i in part for i, _ in named):  # only one thing is spoken of, further on
            way = between(at, named[0][0])
            if any(re.match(r"(coincid\w+|alongside|amid)$", w) for w in way):
                return named[0][1]
            if any(re.match(r"(with|by|from|in|under|through|due|because|account|as|after|since|once|when|following|,)$", w) for w in way) and not any(FORWARD.match(w) or re.match(r"(on|about|towards?)$", w) and way[k - 1:k] != ["account"] for k, w in enumerate(way)):
                return named[0][1]
        return None

    signs, unknown = set(), False
    for e in news:
        role = doer(e)
        if e["good"] == 0:
            return None
        if role is None:
            unknown = True
        elif not e["weak"]:
            signs.add(role * (-e["good"] if e["missing"] else e["good"]))
    if len(signs) > 1 or unknown and signs and len(news) > 2:
        return None
    if signs:
        return "for" if signs.pop() > 0 else "against"
    same = nothing(toks)
    if same and f["ban"] and {r for _, r in named} == {1, -1} and any(r < 0 and BANS.match(toks[i][0]) for i, r in named) and all(e["missing"] or e["weak"] for e in news):
        return "against"  # places with and without the ban did not differ
    if same and banned and f["ban"] and f["act"].startswith("aboli") and any(r > 0 and i in banned for i, r in named) and all(e["missing"] or e["weak"] for e in news) and any(re.search(a, topic, re.I) and re.search(b, sentence, re.I) for a, b in PURPOSE):
        return "for"  # without the death penalty murder did not go up
    if same and banned and f["ban"] and any(r > 0 and i in banned for i, r in named) and all(e["missing"] or e["weak"] for e in news) and not elsewhere(f, toks):
        return "against"  # "academics investigating the ban found that most experienced no change in their access to social media"
    if same and banned and f["ban"] and re.search(r"\b(allow|permit|without)\w*\b", sentence, re.I) and re.search(r"\bbetween\b|\bcompared\b", sentence, re.I) and all(e["missing"] or e["weak"] for e in news):
        return "against"  # the same, in the words "between schools that ban phones and schools that allow them"
    if news and not (all(e["weak"] for e in news) and (f["rival"] or same and all(e["missing"] for e in news))):
        return None
    roles = {r for i, r in named}
    if same and not elsewhere(f, toks):
        if f["rival"] and re.search(r"\bbefore and after\b|\b(in|for|with|under|across|within) (both|either|each)\b", sentence, re.I):
            return None  # nothing changed in either of them: they were not set against each other
        if f["rival"] and len(everyone) == 2:
            return "against"  # the two are the same, and YES says that one is better
        if roles == {1} and not f["rival"]:
            return "against"  # what YES asks for changes nothing
        if roles == {-1} and f["ban"] and PURPOSE and any(re.search(a, topic, re.I) and re.search(b, sentence, re.I) for a, b in PURPOSE):
            return "for"  # what is to go does not even do what it is there for
        if roles == {-1} and f["ban"] and not any(re.search(a, topic, re.I) for a, _ in PURPOSE) and matters(toks):
            return "against"  # no harm was found
    return by_number(f, toks, who, yardstick)


GERUND = {"banned": "banning", "prohibited": "prohibiting", "outlawed": "outlawing", "restricted": "restricting", "abolished": "abolishing", "legalised": "legalising", "legalized": "legalizing", "allowed": "allowing", "taxed": "taxing", "replaced": "replacing",
          "closed": "closing", "regulated": "regulating", "privatised": "privatising", "privatized": "privatizing", "lowered": "lowering", "raised": "raising", "censored": "censoring", "scrapped": "scrapping", "limited": "limiting"}


@functools.lru_cache(64)
def measure(topic):
    """What a question asks for, in words that can follow "a study on": "banning smartphones in schools", "compulsory voting". None if it asks for no measure."""
    m = re.match(r"(?:should|must|can|could|would|will)\s+(?:the |an? |all )?(.+?)\s+be\s+(?:completely |fully |totally )?(\w+)\b(.*)$", passive(topic).strip(" ?"), re.I)
    if not m:
        return None
    if m[2].lower() in ("compulsory", "mandatory", "free"):
        return f"{m[2].lower()} {m[1]}"
    where = re.sub(r"\s+in (?:the )?[A-Z].*", "", m[3])
    return f"{GERUND[m[2].lower()]} {m[1]}{where}" if m[2].lower() in GERUND else None


def studies_it(topic, title):
    """True if the title of a paper names just what YES asks for: "Banning mobile phones in schools: evidence from Spain". Its results are then results of that measure."""
    f = frame(topic)
    if not measure(topic) or f["rival"]:
        return False
    toks = tokens(title)
    who, banned = mentions(f, toks)
    if f["ban"]:
        acts = [r for i, r in who if i in banned and BANS.match(toks[i][0])]
    elif f["act"] in FAMILY:
        acts = [r for _, r in who] if re.search(rf"\b({FAMILY[f['act']]})\b", canonical(title), re.I) else []
    else:
        acts = [r for i, r in who if f["did"].match(toks[i][0])]
    return set(acts) == {1} and not any(UNDONE.match(w) or re.match(r"(end|repeal|lift)", w, re.I) for w, _ in toks if not BANS.match(w))


PURPOSE = ((r"penalty|punishment|prison|jail|execution", r"crim|murder|homicid|deter|violen|killing"), (r"homework|exams?|examination|testing|uniform|private school|tuition|coaching", r"learn|achiev|score|grade|perform|attain|result|disciplin|behavio"),
           (r"zoo", r"conserv|educat|learn|species"), (r"nuclear|coal", r"cost|price|emission|climate"), (r"tax|quota|reservation|subsid", r"inequal|poverty|growth|employ|econom"))
