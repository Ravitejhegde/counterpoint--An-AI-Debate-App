"""One name for each thing that has several. A debater says "soda", a study says "sugar-sweetened beverages": both mean the same drinks.
Each entry: the name our word lists use, a pattern for its other forms, and the names researchers search by."""
import functools
import re

ALIASES = {
    "smartphone": (r"(?:mobile|cell|cellular|smart) ?-?phones?", ("mobile phone", "cell phone")),
    "death penalty": (r"capital punishments?|death sentences?|(?:judicial |state |public )?executions?(?! (?:of (?:the|this|that|a|an|its|their|our|any) (?!death|law|sentence)|plans?|strateg|times?|phase|speed|risks?|skills?|style))|hangings?(?= (?:is|are|does|do|did|has|will|would|should|can|cannot|alone|people|murderers|rapists|criminals)\b)", ("capital punishment",)),
    "work from home": (r"(?:work(?:ing|ed|s)?|jobs?) (?:from|at) home|(?:work(?:ing|ed|s)?) remotely|remote(?:ly)? work(?:ing|ers?)?|remote (?:staff|employees?|teams?|colleagues|jobs?|arrangements?|days?)|hybrid (?:office )?(?:work(?:ing|ers?)?|employees?|staff|schedules?|arrangements?)|(?:employees|staff|workers|people|those|teams) (?:at|from) home|home[- ](?:workers?|offices?)|tele-?work(?:ing|ers?)?|telecommut\w+|home-?working|home-based work(?:ing|ers?)?|wfh", ("working from home", "remote work", "telework")),
    "online education": (r"(?:online|virtual|remote|distance|web-based|digital|cyberspace) (?:learning|class(?:es)?|classrooms?|courses?|teaching|instruction|schooling|lessons?|education)|e-?learning", ("online learning", "distance learning", "e-learning")),
    "classroom education": (r"(?:face-to-face|in-person|offline|traditional|physical|conventional|on-campus) (?:classroom )?(?:learning|class(?:es)?|classrooms?|courses?|teaching|instruction|schooling|lessons?|education)|classroom (?:learning|teaching|instruction)|face-to-face|in-person(?! (?:work|staff|employees|office|jobs|collaboration|meeting|team))|ftf|f2f",
                            ("face-to-face", "traditional classroom", "in-person")),
    "office": (r"(?:work(?:ing|ed|s)?|days?|being|when) (?:at|in|from) (?:the |an |their )?offices?|(?:come|came|coming|go|going|went|return(?:s|ed|ing)?|back) (?:in)?to (?:the |an |their )?offices?|(?:in-)?office[- ](?:based )?(?:work(?:ers?|ing)?|staff|employees?|colleagues|days?)|in-person (?:work(?:ers?|ing)?|staff|employees?|jobs?)|in-office|wfo|wao|on-?site(?: work(?:ing)?)?", ("on-site",)),
    "alcohol": (r"liquor|alcoholic (?:beverages?|drinks?)|booze", ("liquor",)),
    "nuclear weapon": (r"nuclear (?:weapons?|weaponry|arms|arsenals?|bombs?|deterr\w+)|atomic (?:bombs?|weapons?)|nukes?", ("nuclear weapons", "nuclear deterrence")),
    "nuclear energy": (r"(?:nuclear|atomic) (?:power(?: plants?| stations?)?|plants?|reactors?|energy)", ("nuclear power",)),
    "solar energy": (r"solar (?:power(?: plants?)?|pv|panels?|plants?|photovoltaics?|farms?|energy|cells?)|photovoltaics?(?: (?:cells?|systems?|panels?|power))?|pv (?:systems?|cells?|panels?|power)", ("solar power", "photovoltaic")),
    "wind energy": (r"wind (?:power|energy|farms?|turbines?)", ("wind power", "wind farm")),
    "self-driving car": (r"(?:self-driving|driverless|autonomous) (?:cars?|vehicles?|taxis?)", ("autonomous vehicle", "driverless car")),
    "artificial intelligence": (r"a\.?i\.?(?= )|generative ai|machine learning|robots?|robotics|automation|chatgpt|artificial intelligence", ("automation", "robots")),
    "social media": (r"social media(?: sites?| platforms?| apps?| networks?)?|(?:online )?social networking(?: sites?| platforms?| apps?| services?)?|online social networks?|social networks?(?: (?:sites?|platforms?|apps?|services?)|(?= (?:use|usage|users?|addiction|accounts?|such as|like|bans?)\b))|facebook|instagram|tiktok|snapchat", ("social networking",)),
    "electric vehicle": (r"(?:battery )?electric (?:vehicles?|cars?|automobiles?)|bevs?|evs?", ("electric car",)),
    "petrol vehicle": (r"(?:gasoline|petrol|conventional|combustion|internal combustion(?: engine)?|ice)[- ](?:powered )?(?:vehicles?|cars?)|icevs?", ("gasoline vehicle", "internal combustion")),
    "single-use plastic": (r"(?:single-use|disposable) plastics?|plastic (?:carrier )?bags?", ("plastic bag",)),
    "cannabis": (r"marijuana|weed(?= (?:use|smok|is|was|legal))|cannabis|medical cannabis|ganja", ("marijuana",)),
    "compulsory voting": (r"(?:mandatory|obligatory|compulsory) (?:voting|vote)|compulsory electoral participation", ("mandatory voting",)),
    # food and health
    "sugary drink": (r"sugar[- ]?(?:sweetened|laden) (?:beverages?|drinks?|sodas?)|sugary (?:beverages?|drinks?|sodas?)|(?:sweetened|soft|fizzy|carbonated|aerated) (?:beverages?|drinks?)|sodas?|ssbs?|colas?", ("sugar-sweetened beverages", "soft drinks", "soda")),
    "junk food": (r"junk foods?|fast[- ]?foods?|ultra-?processed foods?|unhealthy foods?|hfss foods?", ("fast food", "ultra-processed food")),
    "vegetarian diet": (r"(?:vegetarian|vegan|plant-based|meat-free|meatless) (?:diets?|foods?|meals?|eating)|vegetarian(?:s|ism)?|vegan(?:s|ism)?", ("vegetarian", "vegan", "plant-based diet")),
    "meat diet": (r"(?:non-vegetarian|omnivor(?:e|ous)|meat|meat-based|carnivor(?:e|ous)|mixed) diets?|meat (?:eaters?|eating|consumption|intake)|(?:red|processed) meats?|omnivores?|non-vegetarians?", ("meat consumption", "red meat", "omnivorous")),
    "organic food": (r"organic(?:ally grown)? (?:foods?|produce|farming|agriculture|products?|crops?)", ("organic farming",)),
    "genetically modified food": (r"gm (?:foods?|crops?)|gmos?|genetically (?:modified|engineered) (?:foods?|crops?|organisms?|plants?)|transgenic (?:crops?|plants?)|biotech crops?", ("genetically modified crops", "GM crops")),
    "vaccine": (r"vaccin(?:es?|ations?|ated|ating)|immuni[sz]ations?|jabs?", ("vaccination", "immunization")),
    "e-cigarette": (r"e-?cig(?:arette)?s?|vap(?:es?|ing)|electronic cigarettes?", ("vaping", "electronic cigarette")),
    "tobacco": (r"cigarettes?(?: smoking)?|(?:tobacco|cigarette) (?:smoking|use)|tobacco products?", ("smoking", "cigarettes")),
    "school meal": (r"mid-?day meals?|school (?:meals?|lunch(?:es)?|feeding|breakfasts?)", ("midday meal", "school feeding", "school lunch")),
    "euthanasia": (r"assisted (?:dying|suicide|deaths?)|mercy killing|euthani[sz]\w+|physician-assisted (?:suicide|death)", ("assisted dying", "assisted suicide")),
    # education
    "exam": (r"examinations?|exams?|high-stakes test(?:s|ing)?|standardi[sz]ed test(?:s|ing)?", ("examinations", "high-stakes testing", "standardized testing")),
    "school uniform": (r"school uniforms?(?: polic(?:y|ies))?|uniform polic(?:y|ies)|(?:mandatory|compulsory) uniforms?", ("uniform policy", "school dress code")),
    "private school": (r"(?:low-fee )?private(?:ly[- ](?:managed|run|funded))?(?: unaided)? (?:schools?|schooling)|independent schools?", ("private schools", "private schooling", "low-fee private schools")),
    "government school": (r"(?:government|public|state|state-run)(?:[- ](?:run|funded|managed))?(?: primary| secondary| high)? (?:schools?|schooling)", ("government schools", "public schools")),
    "co-education": (r"co-?ed(?:ucation(?:al)?)?(?: schools?)?|mixed-(?:sex|gender) (?:schools?|education|classes)", ("coeducational schools", "mixed-sex schools")),
    "single-sex school": (r"single-(?:sex|gender) (?:schools?|education|classes|schooling)|(?:girls|boys)[- ]only schools?|all-(?:girls?|boys?) schools?", ("single-sex schooling", "single-gender education")),
    "homeschooling": (r"home-? ?school(?:ing|ed|ers?)?|home education", ("home schooling", "home education")),
    "coaching": (r"coaching (?:cent(?:er|re)s?|classes|institutes?)|private (?:tuitions?|tutoring|tutors?)|shadow education", ("private tutoring", "shadow education")),
    "mother tongue": (r"mother[- ]tongue(?:-based)?(?: medium| education| instruction)*|vernacular(?:[- ]medium)?|regional languages?(?: medium)?|native languages?", ("mother tongue instruction", "vernacular medium")),
    "english medium": (r"english[- ]medium(?: schools?| education| instruction)*", ("English medium instruction", "English-medium schools")),
    "screen time": (r"screen[- ](?:time|use|based)|time on screens?", ("screen use",)),
    "video game": (r"(?:violent |online |computer |digital |mobile )*(?:video ?games?|computer games?|online games?|digital games?)(?: play(?:ing)?)?|gaming", ("computer games", "gaming")),
    "e-book": (r"e-?books?|(?:digital|electronic) (?:books?|texts?)|screen reading|reading (?:on|from) (?:a )?screens?", ("electronic books", "digital reading", "screen reading")),
    "printed book": (r"print(?:ed)? (?:books?|texts?)|paper books?|physical books?|reading (?:on|from) paper|print reading", ("print books", "reading on paper")),
    # work and money
    "four-day week": (r"(?:four|4)[- ]days?[- ](?:work(?:ing)?[- ]?)?(?:weeks?|schedules?)|compressed (?:work(?:ing)? ?)?(?:weeks?|schedules?)|(?:32|30)-hour (?:work(?:ing)? ?)?weeks?", ("four-day workweek", "4-day week", "compressed workweek", "shorter working week")),
    "five-day week": (r"(?:five|5)[- ]days?[- ](?:work(?:ing)?[- ]?)?(?:weeks?|schedules?)|(?:standard|conventional|normal|40-hour) (?:work(?:ing)? ?)?weeks?", ("five-day workweek", "standard work week")),
    "basic income": (r"(?:(?:universal|unconditional|guaranteed|citizens?'?s?) )*basic income(?: guarantees?| grants?| schemes?)?|ubi|unconditional cash transfers?|guaranteed (?:annual )?income", ("universal basic income", "unconditional cash transfer", "guaranteed income")),
    "digital payment": (r"(?:digital|electronic|online|mobile|cashless|contactless|card|non-cash) (?:payments?|transactions?|money|wallets?)|e-?(?:payments?|wallets?)|upi|cashless(?: (?:economy|society))?", ("electronic payments", "mobile money", "cashless payments")),
    "menstrual leave": (r"(?:menstrual|period|menstruation|menstruating) (?:leaves?|polic(?:y|ies))", ("period leave", "menstrual policy", "menstruation workplace")),
    "cryptocurrency": (r"crypto-?currenc(?:y|ies)|bitcoins?|crypto(?: assets?)?|virtual currenc(?:y|ies)", ("bitcoin", "crypto assets")),
    "online shopping": (r"online (?:shopping|retail(?:ers?|ing)?|stores?|purchas\w+)|e-?commerce|internet shopping", ("e-commerce", "online retail")),
    "local shop": (r"(?:local|physical|brick-and-mortar|offline|neighbou?rhood|small|kirana) (?:shops?|stores?|retail(?:ers?)?)|kiranas?", ("brick-and-mortar stores", "local shops")),
    "gambling": (r"(?:online |sports? )?(?:gambling|betting|wagering)|casinos?|lotter(?:y|ies)|fantasy sports", ("betting", "sports betting")),
    "affirmative action": (r"affirmative action|(?:caste|gender|reservation|job|women'?s?)[- ](?:based )?(?:quotas?|reservations?)|reservation (?:polic(?:y|ies)|system)|quotas? (?:for|in)", ("affirmative action", "caste quota", "reservation policy")),
    "privatisation": (r"privati[sz](?:ations?|ed?|ing)|disinvestment", ("privatization",)),
    # animals, transport, environment, society
    "zoo": (r"zoos?|zoological (?:parks?|gardens?)|zoo-housed|in captivity|captivity|captive (?:animals?|wild\w*)", ("zoological park", "captivity")),
    "animal testing": (r"animal (?:testing|tests?|experiments?|experimentation|trials?|models?)|(?:test(?:s|ed|ing)?|experiment(?:s|ed|ing)?) (?:on|in|with|using) (?:live |laboratory )?animals|vivisection|laboratory animals|animal research", ("animal experiments", "animal experimentation", "laboratory animals")),
    "stray dog": (r"(?:stray|street|free-roaming|community|feral) dogs?", ("street dogs", "free-roaming dogs")),
    "firecracker": (r"fire-?crackers?|fireworks?", ("fireworks",)),
    "public transport": (r"public transport(?:ation)?|mass transit|public transit|metro rail|bus(?:es)? and trains?", ("public transit", "mass transit")),
    "bullet train": (r"bullet trains?|high-?speed (?:rail(?:ways?)?|trains?)|hsr", ("high-speed rail",)),
    "fossil fuel": (r"fossil fuels?|coal(?:-fired)?(?: power(?: plants?)?)?|oil and gas", ("coal power",)),
    "renewable energy": (r"renewables?(?: energy| power| sources?)*|(?:green|clean) (?:energy|power)", ("renewables",)),
    "space exploration": (r"space (?:exploration|research|missions?|programm?e?s?|travel|agenc(?:y|ies))|spaceflight|isro|nasa", ("space programme", "space missions")),
    "voting age": (r"(?:minimum |legal )?voting age(?: limits?)?|votes? at (?:16|sixteen)|vote at 16|(?:enfranchis\w+|franchise) (?:of|for|to|at) (?:16|sixteen|young|youth)\w*", ("votes at 16", "youth enfranchisement")),
    "simultaneous elections": (r"simultaneous (?:elections?|polls)|one nation,? one (?:election|poll)", ("one nation one election",)),
    "uniform civil code": (r"uniform civil codes?|ucc(?= )", ("common civil code",)),
    "military service": (r"(?:compulsory |mandatory |obligatory )?(?:military|national) service|(?:military )?conscription|military draft|conscripts?", ("conscription", "national service")),
    "arranged marriage": (r"(?:family-)?arranged marriages?|parent-arranged marriages?", ("arranged marriages",)),
    "love marriage": (r"love marriages?|love-based marriages?|self-(?:choice|arranged|selected|chosen) marriages?|love matches", ("love marriages", "self-choice marriage")),
    "joint family": (r"(?:joint|extended|multi-?generational) (?:famil(?:y|ies)|households?)", ("joint families", "extended family")),
    "nuclear family": (r"nuclear famil(?:y|ies)|nuclear households?", ("nuclear families",)),
    "gun": (r"(?:hand)?guns?|firearms?", ("firearms",)),
    "surveillance": (r"(?:mass |state |government |video )?surveillance|cctv(?: cameras?)?|facial recognition", ("CCTV", "facial recognition")),
    "nuclear power": (r"nuclear[- ]powered", ()),
}
# Short forms that papers use, in words that a listener understands.
SHORT = {"WFH": "working from home", "WHF": "working from home", "WFO": "working at the office", "WAO": "working at the office", "MSD": "muscle and joint disorder", "MSDs": "muscle and joint disorders", "SNS": "social networks", "SNSs": "social networks",
         "GHG": "greenhouse gas", "GHGs": "greenhouse gases", "ICEV": "petrol vehicle", "ICEVs": "petrol vehicles", "BEV": "electric vehicle", "BEVs": "electric vehicles", "PP100": "problems per 100 vehicles", "HEV": "hybrid", "HEVs": "hybrids", "PHEV": "plug-in hybrid", "PHEVs": "plug-in hybrids", "E2W": "electric two-wheeler", "E2Ws": "electric two-wheelers", "TCO": "total cost of ownership", "LWOP": "life without parole", "UBI": "universal basic income",
         "SSB": "sugary drink", "SSBs": "sugary drinks", "FTF": "face-to-face", "F2F": "face-to-face", "HSR": "high-speed rail", "UCC": "uniform civil code", "SMU": "social media use", "PSU": "problematic smartphone use", "QoL": "quality of life",
         "RCT": "randomised trial", "RCTs": "randomised trials", "CVD": "heart disease", "T2D": "type 2 diabetes", "MVA": "motor accident", "MVAs": "motor accidents", "SUPs": "single-use plastics", "4DWW": "four-day week"}
SHORT_FORM = re.compile(r"\b((?:[Aa]n? )?)(" + "|".join(sorted(SHORT, key=len, reverse=True)) + r")\b")
WORD_BY_WORD = {"smartphone", "electric vehicle", "petrol vehicle", "nuclear power"}  # our word lists handle these themselves
NAMES = [name for name in ALIASES if name not in WORD_BY_WORD]
ANY = re.compile("|".join(rf"(?P<n{i}>\b(?:{ALIASES[name][0]})(?!\w))" for i, name in enumerate(NAMES)))


def spelled_out(text):
    """The text with the short forms of papers in full: "MSDs rose during days WFH" becomes "muscle and joint disorders rose during days working from home"."""
    text = re.sub(r"\b(?:ICE|internal combustion(?: engine)?)[- ](?=(?:powered )?(?:vehicle|car|bus|buse|truck|engine|counterpart|model|version|variant|option|equivalent|two-wheeler|scooter)s?\b)", "petrol ", text)
    text = re.sub(r"(?<![\w-])ICE([’']?s)\b(?! ?(?:raid|agent|officer|detention|arrest))", "petrol vehicles", text)
    text = re.sub(r"\bFTF\b(?! (?:class|teach|learn|instruct|educat|method|course|session|group|format|mode|lesson|student))", "face-to-face classes", text)
    text = re.sub(r"\bProblems Per (?=\d)", "problems per ", text)

    def full(m):
        name = SHORT[m[2]]
        return (re.sub(r"[Nn] ?$", " ", m[1]) if name[0] not in "aeio" else re.sub(r"^([Aa]) $", r"\1n ", m[1])) + name if m[1] else name

    return SHORT_FORM.sub(full, re.sub(r"\b([Aa])n (?=petrol )", r"\1 ", text))


@functools.lru_cache(20000)
def canonical(text):
    """The text in small letters, with one name for each thing that has several. Only for comparing: it is never shown or spoken."""
    text = re.sub(r"\bJustice (?=[A-Z])", "Judge ", text)  # a person, not what is just
    text = re.sub(r"\b(?:trouble|difficult(?:y|ies)|problems?) (?:with |in )?(?:falling asleep|sleeping)\b", "insomnia", text, flags=re.I)
    text = re.sub(r"\b(?:trouble|difficult(?:y|ies)|problems?) (?:with |in )?(?:concentrating|focus+ing|paying attention)\b", "distraction", text, flags=re.I)
    text = re.sub(r"\bcrimes? (?:involving|such as|like) [^.;,]{0,20}?\b(?:killing|murder)(?: of (?:another|others|a person|people))?\b", "serious crimes", text, flags=re.I)
    return ANY.sub(lambda m: NAMES[int(m.lastgroup[1:])], spelled_out(text).lower().replace("’", "'"))


def also_called(phrase):
    """The other names of a thing, for a search: [] if we know none."""
    phrase = phrase.lower().strip()
    if phrase in ALIASES:
        return list(ALIASES[phrase][1])
    for name, (pattern, others) in ALIASES.items():
        if phrase in [o.lower() for o in others] or re.fullmatch(rf"(?:{pattern})", phrase):
            return [name, *others]
    return []
