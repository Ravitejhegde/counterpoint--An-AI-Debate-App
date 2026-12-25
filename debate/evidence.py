"""Judges a sentence as evidence: does it state a result, an opinion, a guess, or nothing at all? It also finds what a result does
not prove, and words it for speech. Pure code, no AI."""
import datetime
import math
import re

from .names import spelled_out
from .sides import DOWN, ENDED, NOTHING, UP
from .stance import HAPPENED, LAWMAKING
from .text import COMMON as SPOKEN_WORDS, has_figure, numbers, words
from .topics import PROPER

FOUND = r"\b(found|finds?|show(s|ed|n)?|reveal(s|ed)?|conclude[sd]?|confirm(s|ed)?|demonstrate[sd]?|no (significant |clear |overall )?difference|no different)\b"
RESULT = re.compile(
    r"\b(improv\w+|increas\w+|decreas\w+|reduc\w+|rais(e|es|ed|ing)|lower(s|ed|ing)?|higher|fell|falls?|rose|rises?|rising|gain(s|ed)?|declin\w+|drop(s|ped)?|doubl\w+|halv\w+|tripl\w+|"
    r"grew|grow(s|n|ing)?|associated with|linked (to|with)|correlat\w+|caus(e|es|ed)|led to|leads? to|result(s|ed) in|no different|"
    r"(no|not|little|without|nor|neither)\b[^.;]{0,40}\b(difference|differ\w*|effect|affect\w*|change|impact|improve\w*|gain|link|association|relationship|evidence|benefit)|"
    r"(did|does|do|was|were|is|are|has|have) not (\w+ )?(improv|increas|reduc|remov|affect|chang|lead|caus|differ|work|help|rais|lower|result|mak|prevent|associat|link|enough)\w*|account(s|ed)? for|costs?|spen(d|ds|t)|sav(e|es|ed)|more than|less than|fewer|compared (with|to)|outperform\w*|better|worse\w*|"
    r"prevent\w*|kill\w*|emit\w*|reach(es|ed)?|exceed\w*|lost|contribut\w+|help(s|ed)?|harm(s|ed)?|hurts?|distract\w*|impair\w*|boost\w*|damag\w+|benefit(s|ed)?|"
    r"(impact|push|distort|undermine|weaken|strengthen|encourage|discourage|ensure)(s|es|d|ed)(?! by)|records? (very |a )?(high|low))\b", re.I)

ABOUT = r"(paper|study|article|report|brief|section|chapter|review|survey|project|analysis|research|work|thesis|document|trial|team|researchers|authors?|scientists|academics|findings|results)"
AIMS = r"(investigat|examin|explor|aim|describ|present|discuss|assess|review|look|address|consider|compar|propos|seek|attempt|outlin|exploit|ask|focus|cover|evaluat|set out|provid|offer|draw|us(e|es|ed)\b|includ|track|follow|analy[sz]|survey|organi[sz]|structur|identif|will\b)"
STUDY_ONLY = re.compile(  # how a study was done, not what it found
    r"\b(surge|wave|body|flood|lot|number|range|series|amount|deal) of (?:\w+ )?(research|studies|papers|work|literature) (?:has been |is |was )?(examining|exploring|investigating|looking at|focus\w+ on|devoted to|dedicated to|on the (effects?|impacts?))\b|"
    rf"^(in )?(this|these|the( [\w'’-]+){{0,4}}|our|a( [\w'’-]+){{0,2}}) {ABOUT}s?\b(,[^,;]{{0,110}},)?( (also|then|first|thus|further|only|now|will|would|was|were|is|are|has|have|had|been|be|being|to|based on|by))* {AIMS}|"
    rf"\b(we|researchers|(the )?authors?|(the )?team)( are| have| had| also| then| first| will| would)* ({AIMS[1:-1]}|collect|estimat|employ|defin|control|match|merg|construct|restrict|interview|recruit|measur|combin|assign|select|cho[os]|do(ing)?\b(?! not)|obtain|gather|deliver|develop|design|create|run|tested|pilot|implement)|"
    r"\bthey( then| also| first)? (identified|compared|surveyed|interviewed|collected|examined|analy[sz]ed|studied|looked at|recruited)\b|"
    r"\b(was|were|is|are|been|being)( then| also| first)? (recruited|surveyed|interviewed|selected|chosen|sampled|collected|asked|invited|randomi[sz]ed|conducted|carried out|obtained|gathered|drawn from|taken from|coded|due to complete)\b|"
    r"\b(has|have) been (previously |widely |extensively |well )?(examined|studied|investigated|explored)\b|"
    r"\b(introduced|tabled|proposed|drafted|moved) (the|a|an|his|her|their) [^.;]{0,50}\b(bill|proposal|amendment|motion)\b|"
    rf"\bcolleagues,? [^.;]{{0,90}}\b{AIMS}\w*|\black of (research|studies|evidence|data) (that|on|about|into)\b|"
    r"\bresearch (on|into|about)\b[^.;]{0,90}\b(is|remains?) (still |very )?(limited|scarce|sparse|lacking)\b|"
    r"\b(findings?|results?|data) (come|comes|came|are drawn|were drawn|are based|were based|is based) (from|on)\b|"
    r"\b(potential|possible|main|final) (threats?|bias|limitations?|concerns?) (arises?|remains?|is|are|to (the )?(validity|identification|our))\b|"
    r"\b(will (provide|help|examine|explore|study|publish)|due to (complete|finish|report))\b", re.I)
COUNT = r"(\d[\d,]*|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|(twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety)(-\w+)?|hundred|(one|two|three|four|five) hundred( and \w+(-\w+)?)?)"
PERSONS = r"(students?|pupils|learners|adults|children|people|participants|respondents|workers|employees|teachers|patients|women|men|adolescents|households|schools|drivers|users|voters|parents|mothers|interviews|individuals|subjects)"
ABSTRACT_ONLY = re.compile(  # the parts of a research summary that report no result: how it was done, why it matters, what it will speak about
    r"\b(design|methods?|methodology|approach|technique|sampling|questionnaires?|scale|instrument|framework|algorithm|procedure|strategy|interviews?|model) (was|were|is|are) (also |then |first )?(used|employed|applied|adopted|introduced|constructed|validated|administered|developed|utili[sz]ed|chosen|based on)\b|"
    rf"\b{COUNT}\b [^.;]{{0,60}}\b{PERSONS}\b[^.;]{{0,90}}\b(participated|took part|completed|answered|filled (out|in)|were (enrolled|included|examined|assessed|assigned)|(are|were) (asked|given)|wore|enrolled in|exploring)\b(?![^.;]*\b(more|less|higher|lower|better|worse|fewer)\b)|"
    rf"\b(survey|questionnaire)\b[^.;]{{0,40}}\b(answered|completed|filled|of) (in |out )?(by )?{COUNT}\b(?![^.;]*\b(more|less|higher|lower|better|worse|fewer|found|showed)\b)|"
    r"\b(was|were) (randomly |then |first )?(assigned|categori[sz]ed|allocated|divided|grouped|quantified|calculated|analy[sz]ed|computed|classified|stratified|estimated (based|using|from|on))\b|"
    r"\b(this|the present|the current|present|current|the) (paper|study|article|research|work|book|chapter|thesis)\b,? (\w+ )?(estimates|contributes|draws|builds|gets?|synthesi[sz]es|uses|used|titled|entitled|addresses|traces|offers|extends|fills|adds)\b|"
    r"\b(purpose|interest|aims?|objectives?|goal|focus|scope|contributions?) (of|in) (this|the|our) (present |current )?(paper|study|article|research|work|review|analysis)\b|\bin (the|this) (present|current) (study|paper|article|work)\b|\bthree main findings\b|"
    r"^(Part|Section|Chapter|Phase) [IVX\d]+\b|^(Using|Employing|Drawing on|Based on|Informed by|Through|By means of|Utili[sz]ing|Applying) (a |an |the )?[^.;]{0,120}\b(design|approach|method|methods|methodology|framework|theory|literature|lens|data)\b(?![^.;]*\b(found|finds?|shows?|showed|shown|reveals?|conclude)\b)|"
    r"\b(arguments?|issues|questions|topics|problems|definitions|implications|suggestions|benefits|differences|theories|strategies|alternatives|perspectives|aspects|recommendations|challenges)\b[^.;]{0,170}\b(is|are|were|was) (also |then |all |briefly |critically )*(examined|addressed|discussed|covered|presented|explored|identified|described|"
    r"outlined|provided|considered|given|reviewed|compared|made|offered)\b|\b(is|are) (also )?(explored|discussed|presented|outlined|compared with regard)\b|"
    r"^(What|How|Why|Which|Does|Do|Is|Are|Can|Should)\b[^.]*\?|"
    r"\b(future|further|more|additional) (stud(y|ies)|work|research|investigations?)\b|\b(little|limited|scant|no|few) (empirical |previous |prior )?(work|research|studies|attention|literature)\b (on|about|into|has|have|exists?|ha(s|d) been)|\blargely unexplored\b|"
    r"\b(are|is) (often )?(claimed|said|believed|assumed|supposed|thought) to\b|\braised (serious |some )?concerns\b|\b(opinions?|views|scholars|experts|evidence) (is|are|remains?) (deeply |still |highly )?(divided|mixed|split|inconclusive|scarce)\b|"
    r"\bis (?:often |sometimes |commonly |frequently |usually |widely )?(?:suggested|proposed|seen|promoted|offered|recommended|touted|mooted) as (?:an? |the )?(?:\w+ ){0,2}(?:solution|remedy|way|means|answer|cure|tool)\b|^(?:An?|One|Another) (?:[\w-]+ ){0,3}(?:measure|way|option|tool|method|solution|approach|strategy|means) (?:to|of|for) [^.;\d]{5,70} (?:is|are|would be|could be) [^.;\d]{3,60}\.?$|"
    r"\ba (?:\w+ and )?(?:vital|crucial|key|important|pivotal|significant|major|central|essential|critical) role (?:in|to|for|of|as|when|during)\b(?![^.;]*\d)|\breaders?( will)? (learns?|finds?|how)\b|\bhow[- ]to[- ]guide\b|\b(is|are) of (great|vital|crucial|utmost|growing|increasing|high) (importance|interest)\b|\b(is|are) (thus |therefore |also |very |extremely |highly |particularly |especially |quite |so )*(essential|crucial|vital|important|imperative|critical),? (for|to|in|that|as)\b|\b(scholarly|academic|media|research|policy) attention\b|\b(studies|research|work) (on|of|about) [^.;]{0,60} (is|are) (rare|scarce|needed|lacking)\b|"
    r"\b(use|popularity|adoption|proliferation|spread|rise|demand|attention|interest)\b[^.;]{0,60}\b(has|have) (grown|increased|risen|expanded|surged|intensified|exploded|reshaped|become|received|attracted)\b(?![^.;]*\d)|"
    r"\b(has|have) (grown|risen|increased|gained) (\w+ ){0,2}in (popularity|importance|prominence)\b(?![^.;]*\d)|^Over the (past|last|recent) (few |several |two |three )?(years|decades?)\b(?![^.;]*(\d|\b(found|shows?|showed|reveals?)\b))|"
    r"^(The )?(rapid|increasing|growing|widespread|renewed|recent) (\w+ )?(use|popularity|adoption|proliferation|spread|rise|demand|growth|interest)\b[^.;]*\b(has|have|is|are)\b(?![^.;]*\d+(\.\d+)?%)|\bgrowing up (surrounded|with)\b|"
    r"\b(is|are|was|were) (used as background|on file with)\b|\bon file with\b|\bunpublished data\b|"
    r"\bwith the (aim|goal|intention|purpose|hope) of\b|\b(was|were|is|are) (originally )?(meant|designed|intended|supposed) to\b|\b(is|are) equipped with\b|\b(study|theory|review|history|model) [^.;]{0,60}\bis (demonstrated|linked|illustrated|applied) (in|with|by)\b|"
    r"\b(help|helps|will|may|can|could) (to )?determine (if|whether|how|who|what)\b|\b[Oo]ne of (the )?(\w+ ){0,2}(solution|method|reason|factor|problem|way|result|effect|cause)\b|"
    r"\b(study|project|trial|review|experiment|analysis)\b[^.;]{0,170}\bcompar(ed|es|ing) (the )?(process|processes|outcomes?|effects?|effectiveness|results?|performance|experiences?|perceptions?|impact)\b(?![^.;]*\b(found|show\w*|higher|lower|better|worse|more|less|no (significant )?differences?|reveal\w*)\b)|"
    rf"\b(found|identified|located|included|contained|covered|selected|looked at) {COUNT} (\w+ ){{0,3}}(studies|papers|articles|trials|experiments|reports|comparisons|publications)\b(?![^.]*\b(that (the|there|most|on|in|\w+ (is|are|was|were|has|have))|found|show\w*|conclud\w+|suggest\w*|better|higher|lower|more|less|improv\w+|reduc\w+|increas\w+)\b)|"
    r"\b(Proposition|Prop\.?|Measure|Initiative|Referendum) [\dA-Z]+\b[^.;]{0,20}\b(would|will|was|is|sought|asked|proposed)\b|\b[Aa] [“\"']?(yes|no|Yes|No|YES|NO)[”\"']? vote\b|\b[Vv]ot(ing|e) [“\"'](yes|no)\b|^(One|Another|A) (method|way|approach) (to|of) (analy|measur|test|assess|evaluat|study|examin|determin)\w+|"
    r"\b[A-Z][a-z]+ [A-Z][a-z]+,?( who| \d+,?)? (was|were|had been|has been) (convicted|sentenced|arrested|charged|indicted|executed|acquitted|found guilty|hanged|tried)\b|\b(key|defining|pivotal|important) moment in\b|"
    r"\b(associations?|correlations?|relationships?|differences?|associated|correlated|related)\b[^.;]{0,40}\b(age|sex|gender|year of study|marital status|education level|income|residence|age range|age group)\b[^.;]{0,60}\b(perceptions?|attitudes?|awareness|knowledge|opinions?)\b|"
    r"\bconclud\w+ (with|by)\b|\bno ([\w-]+ ){0,3}evidence (as to|on|about) (who|whether|how|what|why)\b|"
    rf"\b(identified|included|retrieved|yielded|analy[sz]ed|screened) {COUNT} (relevant |eligible |primary |empirical |published )?(studies|papers|articles|records|publications)\b|\b(inclusion|eligibility|exclusion) criteria\b|\bguided by the\b|"
    r"^(The |Some |Many |Common |Main |Key |Other )*(arguments?|reasons|reasoning|case|objections?) (for|against|in favou?r of|to) [^.;]{3,90}\b(falls?|includes?|centres?|centers?|ranges?|rests?|revolves?|var(y|ies)|can be (divided|grouped|summari[sz]ed))\b|"
    r"\b([Bb]ill|[Aa]ct|[Ll]aw|[Aa]mendment|[Pp]rogram(me)?|[Pp]olicy) (is|was|were) (called|titled|entitled|named|known as|dubbed)\b|"
    r"\b(a|the) (topic|subject|matter) of (discussion|debate|interest)\b|\b(aim|purpose|goal) of (a|an|the) [^.;]{0,50}\bshould be\b|\bcontributing to a (deeper|better)\b|\b(informs?|inform) the development\b|\bcontributed (two|three|four|\d+) [^.;]{0,40}\b(case studies|interviews|focus groups)\b|"
    r"\b(politicians|critics|advocates|proponents|opponents|supporters|commentators) (often |frequently |usually |sometimes )?(argue|claim|say|believe|assert|contend|insist)\b(?![^.;]*\d+(\.\d+)?%)|"
    r"\b(has|have) (gained|attracted|drawn|received|garnered) (\w+ )?(attention|interest|popularity|traction)\b|\bimplementation strategy (was|is) to\b|"
    rf"^(There were|A total of) {COUNT} (\w+ )?{PERSONS}\b(?![^.;]*\b(more|less|higher|lower|better|worse|fewer|died|killed|injured)\b)|^The number of (participants|respondents|subjects)\b|"
    r"^(During|In|From) [^.;]{0,60}\bfor (a |an )?[\w-]+[- ](week|month|day)s?( period)?\.$|"
    r"\b(chain-mediated|mediating (effect|role)|moderating (effect|role)|boosting algorithm|classifier|electrolyte|nanoparticles?|catalyst|precipitating|lignin|teratogens?|in vitro)\b", re.I)
ADVICE = re.compile(  # what somebody sells or tells the reader to do
    r"\b(help|helps|allow|allows|enable|enables|let|lets|give|gives|make|makes|save|saves|show|shows|teach|teaches) you\b|\b(you|you're|you'll|you’re|you’ll|you've|you’ve|yourself)\b|\b(work|works|working) for you\b|\b[Yy]our (own |team|staff|business|company|organi[sz]ation|child|children|kids|students?|teachers?|school|learners?|employees|workers|career|home)\b|"
    r"\b(a|the|one) (better|best|good|great|ideal|simple|easy|smart) (way|idea|approach|option|strategy|solution|practice) (is|would be|may be|might be|to)\b|\b(can't|cannot|can’t) (just|simply|merely)\b|^(Try|Make sure|Remember|Ensure|Avoid|Choose|Keep|Start|Don't|Never|Always|Be sure|Let us|Let's|Set|Create|Establish|Encourage|Consider)\b(?! (of|the \w+ (is|are|was|were)))", re.I)
CONTENTS = re.compile(r"\b[A-Z][\w’'-]+ [A-Z][\w’'-]+ \d{1,2}\.$|\b[A-Z][\w’'-]+, [A-Z]\. ?[A-Z]?\.?$")  # a line of a list of chapters: "... Andrew Coyle 5."
PAPERWORK = re.compile(  # parts of a document, not of an argument
    r"\b(tables?|figures?|fig\.|columns?|appendix|sections?|chapter|equation|panel|chart|image|graph|annex|exhibit|footnote) (\d|[ivx]+\b|[A-Z]\b|show|present|report|below|above)|"
    r"\b(doi|isbn|issn|https?|www)\b|\bvol(ume)?\. ?\d|\bpp?\. ?\d|\buniversity press\b|working paper|©|copyright|all rights reserved|acknowledge?ment|corresponding author|\S+@\S+|"
    r"\bAbstract\b|\bkeywords?:|\bJEL\b|\bgrant (number|no)\b|\bfunded by\b|\bdiscussion paper\b", re.I)
JARGON = re.compile(
    r"\b(specifications?|coefficients?|regressions?|covariates?|standard errors?|fixed effects?|difference-in-differences?|heterogene\w+|robustness|endogen\w+|instrumental variables?|p-values?|"
    r"confidence intervals?|dumm(y|ies)|placebo|estimators?|logit|probit|interaction terms?|counterfactual|parallel trends?|peer effects?|treatment effects?|identif(ying|ication) (assumption|strategy)|"
    r"model \(|pre-trends?|clustered|r-squared|statistical power|nonresponse|imputation|quintiles?|deciles?|quasi-experimental|meta-regression|odds ratio|hazard ratio|post-ban|pre-ban|"
    r"95% ?ci|n ?= ?\d|p ?[<=] ?0?\.\d|(our|the|this) (full |final |whole |main |total )?(sample|dataset|data set)|sampled|(responding|participating) (schools|firms|households)|response rate|"
    r"intake|indicator variable|variables|key stage|completed surveys|characteristics\b[^.;]{0,90}\bof (the )?\w+ enrol\w+|different from zero|(year|time) effects?|captured by|previously (been )?(examined|studied)|own(s|ed)? an? (\w+ )?(phone|smartphone|car|computer)|ownership (rates?|levels?)|ownership is|"
    r"(in|of) this (paper|article|chapter|thesis)|so far in|standardi[sz]ed (point )?scores?)\b|σ", re.I)
OPINION = re.compile(
    r"\bthere(?: is|['’]s| was) no (?:good |real )?(?:reason|need|point|excuse)\b|"
    r"\b(?:is|are) (?:rational|fair|just|justified|justifiable|legitimate|reasonable|desirable|unjust|unfair|immoral|barbaric|cruel|inhuman|wrong)\b(?! (?:as|when|to say))|"
    r"\b(?:respondents|participants|students|teachers|parents|people|workers|employees|users|adults|customers|patients) (?:who \w+ )?found (?:it |them |this |[\w -]{3,40} )?(?:more|less|easier|harder|better|worse|too|very|difficult|easy|useful|helpful|boring|engaging|enjoyable)\b|"
                     r"\b(believ\w+|think(s|ing)?|thought|feel(s|ing)?|felt|argu(e|es|ed)|claim(s|ed)?|perceiv\w+|(is|are|be|been|was|were) (often |widely |commonly |generally |usually )?(seen|viewed|regarded|considered (a|an|the|to be|as)\b)|support(s|ed|ing)?|"
    r"favou?r(s|ed)?|oppos\w+|prefer(s|red)?|agree(s|d)?|recommend\w*|advocat\w+|urg(e|es|ed)|hop(e|es|ed)|worr(y|ies|ied)|want(s|ed)?|call(s|ed)? for|critici[sz]\w+|warn(s|ed)?|should|must|"
    r"needs? to|ought|concern(s|ed)?|view(s|ed)? (that|this))\b", re.I)
GUESS = re.compile(
    r"\b(with (a )?(fully|entirely|completely|100 ?%|100 per ?cent) (renewable|green|clean|solar|decarboni[sz]ed)|could|may|might|possibl[ey]|perhaps|potential(ly)?|(?<!more )(?<!less )likely|unlikely|would|expected to|projected|forecast\w*|predict(s|ed)?|estimated to|set to|early indications?|promising|if (they|it|we|this)|aims? to|plans? to)\b", re.I)
OFFICIAL = re.compile(  # what a court, a committee or a public body decided or advised. It proves no effect, but it carries weight.
    r"\b((Supreme|High|Constitutional|Federal) Court|(Law|Election|Planning|Human Rights|European) Commission|NITI Aayog|Reserve Bank|Parliament|World Health Organi[sz]ation|UNESCO|UNICEF|WHO|OECD|World Bank|"
    r"[A-Z][a-z]+ [A-Z]\w+ (Committee|Commission)|(American|Indian|British|Royal|National) (Academy|Association|College|Council|Medical|Institute)( of)? [A-Z]\w+)\b"
    r"[^.;]{0,120}\b(oppos(ed|es)|reject(ed|s)|(did|does) not (favou?r|support|recommend)|recommend(ed|s)|advis(ed|es)|warn(ed|s)|urg(ed|es)|call(ed|s) for|ruled|held|struck down|upheld|endors(ed|es)|supported|favou?red|back(ed|s))\b")
BACKGROUND = re.compile(
    r"\b((is|are) (often|usually|commonly|typically|sometimes|frequently|generally) (justified|defended|criti[cs]i[sz]ed|supported|opposed|promoted|portrayed|presented|described|discussed) (by|on|with|as|in|for)|in recent years|increasingly|play(s|ed)? an? (\w+ )?role|(is|are) defined as|refers? to|has become|have become|debate (about|over|on|exists)|it is (important|worth|clear)|little is known|"
    r"\bone (would|might|could|may) (\w+ )?expect\b|there (may|might|could) be (a |some |any )?(\w+ )?concerns?\b|"
    r"there (is|are) (a |an )?(\w+ )?(debates?|disagreements?|discussions?)|some (\w+ )?(advocate|argue|believe|say|think)\b.{5,90}\bothers|(needs? to|should|must) be (linked|accompanied|addressed|considered|involved|supported|combined|embedded|explored)|"
    r"more research|further research|further study|remains? (unclear|unknown|debated)|promote (interaction|collaboration)|facilitat\w+)\b", re.I)
WORTH = {"measured": 2.0, "survey": 0.7, "official": 0.5, "guess": -0.4, "opinion": -0.6, "background": -1.2}


DOES = re.compile(r"\b(?:is|are|was|were|be|been|being|has|have|had|do|does|did|can|could|will|would|may|might|must|should|shall|cannot|[a-z]+(?:n't|n’t)|[a-z]{2,}ed|[a-z]{3,}(?:ates?|izes?|ises?|ifies|ify)|"
                  r"(?:show|find|found|see|saw|rise|rose|fell|fall|grow|grew|make|made|take|took|give|gave|get|got|go|went|come|came|say|said|tell|told|cost|cut|put|set|let|hit|hurt|win|won|lose|lost|keep|kept|leave|left|lead|led|mean|meant|need|help|cause|work|pay|paid|spend|spent|sell|sold|buy|bought|"
                  r"build|built|become|became|begin|began|bring|brought|hold|held|run|ran|stand|stood|learn|learnt|teach|taught|think|thought|feel|felt|know|knew|write|wrote|speak|spoke|drive|drove|eat|ate|drink|drank|sleep|slept|break|broke|beat|bear|bore|draw|drew|choose|chose|suffer|report|"
                  r"reduce|improve|increase|decrease|remain|appear|seem|suggest|indicate|reveal|contain|include|provide|offer|require|produce|emit|use|allow|enable|support|protect|prevent|deter|save|waste|earn|gain|drop|raise|lower|benefit|harm|kill|affect|influence|depend|vary|differ|change|start|stop|end|"
                  r"add|account|represent|achieve|reach|receive|perform|score|spread|matter|exist|live|die|stay|turn|face|play|serve|share|charge|convert|retain|outperform|outnumber|outweigh|exceed|undermine|worsen|weaken|strengthen|encourage|discourage|promote|threaten|damage|destroy|create|generate|deliver|drive|average|total|enjoy|want|like|love|hate|fear|"
                  r"prefer|support|oppose|favou?r|agree|believe|claim|argue|warn|admit|call|ask|answer|try|fail|succeed|pass|vote|join|own|carry|travel|move|return|follow|meet|met|expect|compare|measure|test|range|weigh|last|rank|boast|attract|enhance|exacerbate|contribute|consume|burn|release|absorb|store|feed|fed|grow|recover|overestimate|underestimate)s?|"
                  r"[a-z]{3,}(?:sses|shes|ches|xes|zes))\b", re.I)


def is_fragment(text):
    """Half a sentence, a title or a heading. Reading one of these aloud makes the whole debate look broken."""
    text = text.strip()
    if re.match(r"\d[\d.,]*\s+(increase|decrease|reduction|rise|fall|gain|drop|improvement|change|points?|standard|and|or|to|of the|in the|[A-Z][a-z]+ [A-Z]\w*)\b", text):
        return True  # the rest of a number that was cut in two, or the number of a heading or a footnote
    if re.search(r"\b(resulted|led|due|such as|including|because|and|or|of|to|the|a|an|for|with|(?<!\bafter )(?<!\bbefore )(?<!\blike )(?<!\babout )that|by|also|as|from|into|than|which|who|were|was|is|are|namely|e\.g|i\.e)\W*$", text):
        return True  # it stops in the middle
    long = [w for w in re.findall(r"[A-Za-z][A-Za-z'-]+", text) if len(w) > 3]
    if len(long) > 4 and sum(w[0].isupper() for w in long) / len(long) > 0.6:
        return True  # a title or a list of names
    if re.match(r"\d{1,3} (?!(?:[A-Z][a-z]+(?:an|ish|ese|s)|French|Dutch|Czech|Swiss|Greek|Thai|Iraqi|Pakistani|Bangladeshi|Israeli|Nordic|Islamic|Slavic|Baltic|Hispanic|Catholic|Nepali|Punjabi)\b)[A-Z][a-z]+ (?!(?:and|of|or|per)\b)[a-z]+", text) and not re.match(r"\d+ (?:US|UK|EU|Indian?)\b", text):
        return True  # "2 Ehrlich criticizes ...": a footnote
    if re.search(r"[“\"]\s*(…|\.\.\.)", text):
        return True  # a quotation that starts in the middle
    if re.search(r"\b[A-Z]{3,} (?:(?:[A-Z]{2,}|&) ){1,}[A-Z]{3,}\b", text):
        return True  # a heading in capital letters
    if text.count("(") != text.count(")") or text.count("“") != text.count("”") or text.count('"') % 2:
        return True
    if re.search(r"[a-z]{3}\. [a-z]{3,} [a-z]{2,}", text) and not re.search(r"\b(?:vs|etc|approx|govt|dept|no|avg|max|min|per|cent|resp|incl|excl|ltd|inc|est)\. [a-z]", text):
        return True  # "efficient. emissions per kilometre ...": pieces of a table that ran together
    if len(text.split()) > 7 and not re.search(r"\d ?(?:%|per ?cent)", text) and not DOES.search(re.sub(r"\([^)]*\)|\b(?:the|an?|of|and|with|in|by) \w+ed\b", "", text, flags=re.I)):
        return True  # no verb, so it says nothing: "Two emissions regulations, fuel standards, and the phase-out of petrol cars."
    figures = re.findall(r"\d[\d.,]*(?:\s?[–-]\s?\d[\d.,]*)?", text)
    return len(figures) > 8 or len(figures) > 4 and len(figures) > 0.3 * len(text.split())


# Sentences that look like findings, but prove nothing: a plan for a law, a part of the method, a paper that only says what it is about.
EMPTY = re.compile(
    r"\b(?:a|the) (?:smart|great|wise|perfect|ideal|excellent|sensible|compelling) (?:choice|option|pick|investment|solution) for\b|\bpay (?:close )?attention to\b|\b(?:check|see|read) (?:out )?our\b|\bour (?:earlier|previous|other) (?:posts?|articles?|guides?)\b|\bif you(?:['’]?re| are) (?:exploring|planning|looking)\b|\bmatters? (?:far |much |even )?more than it does\b|\bfor more (?:context|information|details) on\b|\b(?:dataset|data set|database)\b[^.;]{0,60}\bcomes? from\b|\bissued (?:\w+ ){0,3}(?:guidelines|guidance|standards|rules|norms|notifications?|advisor(?:y|ies))\b|\b(?:our|the) (?:best|top) \w+(?: \w+){0,3} (?:under|below) (?:₹|rs)|\bpalys\b|\bin the rhetoric of\b|\b(?:cleaner|greener|brighter|better|sustainable|healthier) (?:future|tomorrow)\b|\bwhile (?:focus|emphasis|attention) on\b|\b(?:ambitions?|targets?|goals?|aims?) (?:of|to|for) [^.;,]{0,40}\d ?(?:%|per ?cent)[^.;]{0,40}\bby 20[2-9]\d\b|\b(?:gives?|saves?|lets?|helps?|offers?|allows?|gets?) you\b|\byou(?:['’]ll| can| will| get| may| might| should| want| need)\b|\bheadlines? (?:suggest|claim|say)ing\b|"  # advertising and advice speak to a reader
    r"^To (?:compare|assess|evaluate|examine|investigate|explore|determine|identify|analy[sz]e|study|describe|test|measure|understand)\b|\b(?:also known as|is defined as|refers to|can be defined as)\b[^.;]*\b(?:is|are|as) an? (?:\w+ ){0,2}(?:method|practice|process|form|type|kind|term|system|way|sentence|punishment|tax|law|diet|device)\b|^(?:The |An? )?[\w -]{4,40} (?:is|are|refers to) an? (?:\w+ ){0,2}(?:method|practice|process|form|type|term|system) (?:in which|where|by which|whereby|of|that)\b|"
    r"\b(?:suggested|proposed|recommended|preferred|possible) (?:measures|solutions|steps|actions|strategies|interventions|remedies) (?:include|included|were|are)\b|^By (?:leverag|foster|adopt|embrac|harness|combin|work|engag|implement|promot|integrat)ing\b[^.;]*\bcan\b|\bcompleted (?:a |an |the )?(?:[\w-]+ ){0,3}(?:questionnaires?|surveys?|scales?|interviews?|assessments?)\b|\bwere examined in relation to\b|"
    r"\b(?:were|was) (?:also |then |all )?(?:included|excluded|eligible|enrolled|recruited|screened|retrieved|searched|extracted|invited)\b[^.;]{0,25}\.?$|\b(?:provid|serv|act)\w+ (?:as )?(?:a |the )?baseline\b|\bbaseline for comparison\b|\bare twofold\b|\b(?:have|has|had) (?:also )?been (?:critically )?examined\b|\bhave (?:also )?(?:looked at|examined|explored|studied|investigated) (?:how|whether|what|why|the)\b|"
    r"\braises? (?:\w+ ){0,2}(?:questions?|issues|concerns) (?:on|about|regarding|as to|that remain)\b|\b(?:is|are|has become) (?:of|a) (?:growing|increasing) (?:popularity|phenomenon|trend|interest|concern)\b|\bappears? to be shaped by\b|\bhas implications for\b|\baligns? with (?:the |a )?(?:\w+ ){0,2}(?:movements?|trends?|efforts?|goals?|vision|policy|policies|calls?)\b|"
    r"^(?:in|for|during|under) (?:intervention|group|phase|model|condition|arm|cohort|table|section|chapter|panel|stage|scenario|sample) (?:\d|[A-Z]\b|one|two|three)|\bPublisher['’]s (?:official )?version\b|\bOpen Access version\b|^Retrieved (?:from|on)\b|[—–-]\s*covering \w+|\bthe consultation\b|\bnotices? of (?:contravention|violation|breach)\b|"
    r"\b(?:is|are|was|were) (?:pushing|pressing|campaigning|lobbying|advocating|preparing|debating|drafting|discussing|weighing|mulling)\b|\b(?:initiative|proposal|bill|draft law|plan)\b[^.;]{0,50}\b(?:aims?|seeks?|intends?|hopes?|wants?|plans?) to\b|\bmediat(?:ion|ed|or|ors|es|ing)\b(?! (?:service|process|cell))|\bon a (?:micro|macro|meso)[- ]level\b|\bfiled (?:a )?lawsuits?\b|\bbrought (?:a )?lawsuits?\b|"
    r"\b(?:type|kind|pattern|status|form|sex|gender|age|race|income|education|marital status|ethnicity) (?:was|were|is|are) (?:also )?(?:significantly |strongly |positively |negatively )?(?:associated|correlated|related) (?:with|to)\b", re.I)


def grade(text):
    """"measured" (a result), "survey" (opinions, counted), "official" (a public body's decision or advice), "guess" (could, may), "opinion", "background", or None if it is not evidence at all."""
    if is_fragment(text) or PAPERWORK.search(text) or JARGON.search(text):
        return None
    if STUDY_ONLY.search(text) and not re.search(FOUND, text, re.I):
        return None
    if EMPTY.search(text):
        return None
    if ADVICE.search(text) and not has_figure(text):
        return None
    if CONTENTS.search(text) or ABSTRACT_ONLY.search(text) or re.search(r"(?:\b[A-Z]{3,} (?:[A-Z]{2,} )*){3,}", text):
        return None
    counted = any(kind == "%" for kind, _ in numbers(text)) or bool(re.search(r"\b(\d+|one|two|three|four|five|six|seven|eight|nine) (in|out of) (\d+|five|ten|four|three)\b|\bquarter|\bhalf|\bmajority|\bthird", text, re.I))
    if BACKGROUND.search(text) and not counted:
        return "background"
    asked, found = OPINION.search(text), re.search(FOUND, text, re.I)
    if asked and counted and re.search(r"\b(percent|%|majority|people|parents|teachers|students|adults|americans|indians|principals|respondents|residents|voters|public|users|owners|buyers|supporters|quarter|half|third|in \d+)", text, re.I):
        return "survey"
    if OFFICIAL.search(text) and not (found and has_figure(text)):
        return "official"
    guess = GUESS.search(OUTLOOK.sub("", text))
    if guess and not re.search(r"\b(found|showed|recorded|measured|observed)\b", text[:guess.start()], re.I):
        return "guess"
    if asked and not (found and found.start() < asked.start()):
        return "opinion"
    return "measured" if RESULT.search(text) or has_figure(text) else "background"


# A year in a text. "2,000 parts", "200 - 2000", "Rs 2000" and "2000 students" are quantities.
A_YEAR = r"(?:19[5-9]\d|20[0-4]\d)(?![\d%]|[.,]\d)"
YEAR = re.compile(rf"(?:(?<=\bin )|(?<=\bby )|(?<=\bsince )|(?<=\bfrom )|(?<=\bduring )){A_YEAR}|(?<![\d.,₹$£€])(?<!\brs )(?<!\brs\. )(?<!\binr )(?<!\b\d{{3}}[-–])(?<!\b\d{{3}} [-–])(?<!\b\d{{3}} [-–] ){A_YEAR}"
                  r"(?! ?(?:percent|per cent|kms?|kg|kilomet\w+|rupees|rs|crore|lakh|euros|dollars|hours|minutes|calories|parts|people|persons|adults|children|students|pupils|teen\w*|youths?|parents|teachers|employees|workers|participants|respondents|"
                  r"patients|voters|men|women|households|schools|firms|companies|vehicles|cars|buyers|owners|murders|deaths|cases)\b)", re.I)


def year_of(card):
    """The year a finding was published, as far as we know it."""
    found = [int(y) for y in re.findall(r"\b(19[5-9]\d|20[0-4]\d)\b", f"{card.get('year') or ''} {card.get('source') or ''}")] or [int(y) for y in re.findall(r"/(20[012]\d)/", card.get("url") or "")] or [
        int(y) for y in YEAR.findall(card["quote"])]
    return max(found) if found else None


def learned(card):
    """True if the finding comes from a study, a university or a public body, not from somebody who may sell something."""
    return bool(card.get("paper") or card.get("strong") or card.get("own") or re.match(r"(a |an )?(\d{4} |published |medical |research |university )*(study|article|review|paper)\b|an? (published|university|research|official)\b|(the )?(University|Institute|World|UN|OECD|Ministry|GOV|OHCHR|Pew)", card.get("source") or ""))


# A sentence that speaks of a study or of data.
CITES = re.compile(r"\b(research|stud(y|ies)|meta-analysis|review|survey|experiment|trial|data|evidence|researchers|economists|scholars|academics|scientists|journal)\b", re.I)
# Words only the authors of a paper understand.
TECHNICAL = re.compile(r"\b(segmentation|(?:year|time|school|fixed|random|cohort) effects|trends in the type|parallel trends|definitions? of|specifications?|coefficients?|covariates?|regressions?|estimators?|adherence|subsamples?|negative binomial|least squares|endogen\w+|instrumental variables?|robustness|mixed models?|indirect (?:effects?|relationships?|associations?))\b", re.I)


GAP = re.compile(r"(?<![\w.,])(\d[\d,]*(?:\.\d+)?)(?: ?(?:-|–|to|and) ?(?:₹|rs\.? ?|\$|£|€)?(\d[\d,]*(?:\.\d+)?))?(?![\d.,]*\d)[^\d;]{0,70}?\b(?:compared (?:to|with)|versus|vs\.?|while|whereas|against|than)\b[^\d;]{0,60}?(?!(?:19|20)\d\d\b)(\d[\d,]*(?:\.\d+)?)(?: ?(?:-|–|to|and) ?(?:₹|rs\.? ?|\$|£|€)?(\d[\d,]*(?:\.\d+)?))?", re.I)


def gap(text):
    """How many times one of two compared figures is as large as the other: 7.0 for "Rs 1 against Rs 7". None if no two figures are compared."""
    m = GAP.search(re.sub(r"\bCO(?:2|₂)", "CO", text))
    if not m:
        return None
    low, high = sorted(sum(n) / len(n) for n in ([float(x.replace(",", "")) for x in pair if x] for pair in (m.groups()[:2], m.groups()[2:])))
    return high / low if low > 0 else None


def worth(card):
    """How much a card is worth as proof, whatever it is about."""
    kind = card.get("kind") or grade(card["quote"]) or "background"
    length = len(card["point"].split())
    hard = len(re.findall(r"\b(?!UNESCO|OECD|NITI|NDTV|GCSE)[A-Z]{3,}s?\b|\b\w{14,}\b", card["point"]))  # a listener cannot look words up
    shares = [float(n) for n in re.findall(r"(\d+(?:\.\d+)?) ?(?:%|percent\b|per cent\b)", card["point"], re.I)]
    few = kind == "survey" and shares and max(shares) < 50  # "27% feel" is what a minority thinks
    far = gap(card["point"])
    both = min(0.9, 1.5 * math.log2(far)) if far else 0  # "Rs 1 per km against Rs 7 for petrol": nobody has to look up the other figure
    return WORTH[kind] + both - (0.8 if few else 0) - (3 if TECHNICAL.search(card["point"]) else 0) - (2.5 if LAWMAKING.search(card["point"]) and not HAPPENED.search(card["point"]) else 0) - 0.3 * min(3, hard) + (0.7 if has_figure(card["point"]) else 0) + (0.5 if card.get("strong") or card.get("own") else 0) - max(0, length - 24) * 0.09


# ---- What a result does not prove. Each line comes from the evidence's own words, so it needs no other source. ----

PLACES = {"England": ("", "england|english"), "the United Kingdom": (r"U\.?K\.?", "united kingdom|britain|british"), "the United States": (r"U\.?S\.?(A\.?)?", "united states|america|americans?"), "China": ("", "china|chinese"),
          "Norway": ("", "norway|norwegian"), "Spain": ("", "spain|spanish"), "Sweden": ("", "sweden|swedish"), "Denmark": ("", "denmark|danish"), "Germany": ("", "germany|german"), "France": ("", "france|french"),
          "Japan": ("", "japan|japanese"), "Australia": ("", "australian?"), "Canada": ("", "canada|canadian"), "Europe": ("EU", "european?"), "Brazil": ("", "brazil|brazilian"), "South Korea": ("", "south korean?"),
          "India": ("", "indian?|indians"), "Pakistan": ("", "pakistan"), "Bangladesh": ("", "bangladesh"), "Sri Lanka": ("", "sri lanka"), "South Africa": ("", "south africa"), "Kenya": ("", "kenya"),
          "Singapore": ("", "singapore"), "Italy": ("", "italy|italian"), "the Netherlands": ("", "netherlands|dutch"),
          "Belgium": ("", "belgium|belgian"), "Switzerland": ("", "switzerland|swiss"), "Austria": ("", "austrian?"), "Argentina": ("", "argentina|argentine|argentinian"), "Greece": ("", "greece|greek"), "Turkey": ("", "turkish|türkiye"), "Nepal": ("", "nepal|nepalese"), "Indonesia": ("", "indonesian?"), "Malaysia": ("", "malaysian?"), "Taiwan": ("", "taiwan|taiwanese"), "Israel": ("", "israeli?"), "Iran": ("", "iranian?"), "Saudi Arabia": ("", "saudi( arabian?)?"), "Nigeria": ("", "nigerian?"), "Ghana": ("", "ghana|ghanaian"), "Egypt": ("", "egypt|egyptian"), "Russia": ("", "russian?"), "Mexico": ("", "mexico|mexican"), "Chile": ("", "chile|chilean"), "Finland": ("", "finland|finnish"), "Poland": ("", "poland|polish"), "New Zealand": ("", "new zealand(ers?)?"), "Ireland": ("", "ireland|irish"), "Scotland": ("", "scotland|scottish"), "the Philippines": ("", "philippines|filipino"), "Vietnam": ("", "vietnam|vietnamese"), "Thailand": ("", "thailand|thai"), "Portugal": ("", "portugal|portuguese"), "Peru": ("", "peru|peruvian"), "Colombia": ("", "colombian?")}
PEOPLE = r"(students?|pupils|children|people|achievers|women|men|girls|boys|workers|farmers|patients|households|famil(y|ies)|users|drivers|buyers|owners|teenagers|adolescents|adults|voters|companies|firms|schools|countries|cities|states|districts)"
PART = r"(low(er|est)?|high(er|est)?|top|bottom|disadvantaged|poor(er|est)?|weak(er|est)?|struggling|rural|urban|young(er|est)?|old(er|est)?|elderly|first-time|small(er)?|large(r)?|rich(er|est)?|wealthy|middle|primary|secondary|elementary|female|male|heavy|light)"


def places(text):
    return {name for name, (short, names) in PLACES.items() if short and re.search(rf"\b({short})(?!\w)", text) or re.search(rf"\b({names})\b", text, re.I)}


def _tidy(people):
    return re.sub(r"\s+", " ", people.strip().lower())


def limit(card, said="", topic=""):
    """A true reason why the evidence does not settle the question, to follow "Yes, but". None if there is no clear one."""
    whole = card["quote"]
    text = whole if len(halves(whole)) < 2 else card.get("point") or whole  # of a finding with two sides, only the side that was told
    own = re.search(rf"\b(especially|particularly|mainly|mostly|largely|only)\s+((for|among|in|the)\s+([\w-]+\s+){{0,3}}?{PEOPLE})\b", said, re.I)
    if own:
        return f"by your own words that is mainly {re.sub(r'^the', 'for the', own.group(2).lower())}"
    m = re.search(r"\b(while|whilst|whereas|but|although|though|except that|however),? ((?:[^.;]|\.(?=\d))*\b(neither|not|no|nor|little|without|fell|decreas\w+|declin\w+|worse|unchanged|unaffected|insignificant)\b(?:[^.;]|\.(?=\d))*)", text, re.I)
    relief = m and re.search(r"\b(distract\w+|costs?|prices?|emissions?|pollution|risks?|crimes?|deaths?|injur\w+|accidents?|stress|anxiety|depression|bullying|noise|waste|absen\w+|suspensions?|smoking)\b[^,;]{0,30}\b(fell|decreas\w+|declin\w+)\b|\b(fell|decreas\w+|declin\w+) in (distract\w+|costs?|emissions?|risks?|crimes?|deaths?)\b", m.group(2), re.I)  # "while distraction fell" takes nothing back
    if m and not relief and len(m.group(2).split()) <= 18 and not is_fragment(m.group(2)):
        return f"in that same finding, {m.group(2).strip()}"
    m = re.search(rf"\b(especially|particularly|mainly|mostly|largely|driven by|concentrated|greatest|biggest|largest|strongest|most)\b([\w\s,]{{0,30}}?)\b(for|among|in|by)\s+((the\s+)?(most\s+)?((?!(?:where|when|who|whose|which|that|as)\b)[\w-]+\s+){{0,3}}?{PEOPLE})\b", text, re.I)
    if m:
        return f"the biggest effect was among {_tidy(m.group(4))}"
    m = re.search(r"\b(?:in|for|among) [\w ]{3,30}? (where (?!there)[^.;,]{8,60})", text)
    if m and re.search(r"\b(weak|low|poor|high|strict|strong|loose)\w*\b", m.group(1)):
        return f"that is only {m.group(1).strip()}"
    m = re.search(rf"\bin (\d+ |the )?(surveyed|studied|participating|sampled|selected) {PEOPLE}\b", text, re.I)
    if m:
        return f"that covers only {re.sub(r'^in ', '', m.group(0).lower())}"
    m = re.search(rf"\b({PART}[- ]([\w-]+\s+){{0,2}}?{PEOPLE})\b", text, re.I)
    if m and len([n for n in numbers(text) if n[0] in ("%", "")]) <= 1:
        return f"that was only {_tidy(m.group(1))}, not everyone"
    m = re.search(r"\b(slight(ly)?|modest(ly)?|small|marginal(ly)?|limited|minor)\s+(\w+\s+)?(increas|decreas|effect|improv|gain|drop|difference|reduc|impact|benefit|declin|rise|better|worse|higher|lower|link|chang)", text, re.I)
    if m:
        return f"your source itself calls it {re.sub(r'ly$', '', m.group(1).lower())}"
    m = re.search(r"([\d.]+) ?(%|percent|per cent) of a standard deviation", text, re.I)
    if m:
        return f"{m.group(1)}% of a standard deviation is not {m.group(1)}% more marks"
    if re.search(r"\b(associated with|linked (to|with)|correlat\w+|not demonstrating causality)\b", text, re.I):
        return "that shows a link, not a cause"
    if re.search(r"\bup to (\d|₹|Rs|\$|£|half|a (third|quarter)|one|two|three)", text, re.I):
        return "“up to” is the best case, not the usual one"
    kind = card.get("kind") or grade(text)
    if kind == "guess":
        m = GUESS.search(text)
        word = m.group(1).lower() if m else "may"
        return f"your source only says it {word}" if word in ("could", "may", "might") else "that is an estimate, not a result"
    if kind == "survey":
        return "that counts opinions, not results"
    if kind == "official":
        return "that is an official view, not a measured result"
    whole += f" ({card['source']})" if card.get("paper") else ""  # "a 2022 study from Spain"
    here = places(topic)
    there = places(whole) - here
    if here and there and not (here & places(whole)) and "India" not in there:
        return f"that was in {sorted(there)[0]}"
    years = [int(y) for y in YEAR.findall(whole)]
    if years and max(years) <= datetime.date.today().year - 6:
        return f"that is from {max(years)}"
    return None


# The same limit in other words, for when it comes up again in one debate.
AGAIN = {"that shows a link, not a cause": ("two things going together does not mean one causes the other", "it cannot say which came first"),
         "that counts opinions, not results": ("a poll shows what people think, not what works", "being popular is not being right"),
         "that is an estimate, not a result": ("nobody has measured that yet", "an estimate can be wrong")}


# ---- Wording for speech ----

LEAD = re.compile(r"^((?:more |most )?recently|as well as this|on the (?:one |other )?hand|on top of (?:this|that)|besides(?: this| that)?|what is more|what's more|that said|even so|in turn|at the same time|because of this|for this reason|as such|however|likewise|alternatively|by comparison|on the other hand|on average|generally|in general|moreover|furthermore|in addition|additionally|overall|specifically|interestingly|importantly|notably|similarly|in fact|indeed|also|for example|for instance|in particular|in contrast|by contrast|"
                  r"meanwhile|finally|consequently|accordingly|altogether|as expected|as a consequence|first(ly)?|second(ly)?|third(ly)?|in other words|in short|in summary|in conclusion|taken together|as a result|therefore|thus|hence|nevertheless|nonetheless|still|yet|and|but|so|then)\b,?\s+", re.I)
SAYS = {"find": "found", "finds": "found", "show": "showed", "shows": "showed", "suggest": "suggests", "suggested": "suggests", "indicate": "indicates", "indicated": "indicates", "reveal": "revealed", "reveals": "revealed",
        "conclude": "concluded", "concludes": "concluded", "demonstrate": "showed", "demonstrates": "showed", "demonstrated": "showed", "estimate": "estimated", "estimates": "estimated", "observe": "saw", "observed": "saw",
        "confirm": "confirmed", "confirms": "confirmed"}
WE_FIND = re.compile(r"^(?:here,?\s+)?(?:we|i|they|our (?:main |key |own |overall )?(?:results?|findings?|analys[ie]s|estimates?|research|study|data|evidence|work)|(?:the |these |this |its )?(?:main |key |overall )?(?:(?:collected |obtained |present |current |statistical |survey |empirical )*(?:results?|findings?|outcomes|analys[ie]s|estimates?|evidence|data)|study|paper|"
                     r"report|review|authors?|researchers?))(?: of (?:this|the|our) (?:study|paper|report|analysis|survey))?\s+(?:also |further |thus |therefore |consistently |clearly |strongly |have |has |had )*(find|found|finds|show|shows|showed|shown|suggest|suggests|suggested|"
                     r"indicate|indicates|indicated|reveal|reveals|revealed|conclude|concludes|concluded|demonstrate|demonstrates|demonstrated|estimate|estimates|estimated|observe|observed|confirm|confirms|confirmed)\s+(?:that\s+)?", re.I)
US = re.compile(r"\b(we|our|ours|us|i|my)\b", re.I)
NAMED = re.compile(r"\b(according to|stud(y|ies)|survey(ed)?|report(ed)?|research(ers)?|review|analysis|universit(y|ies)|institute|academics|scientists|poll|census|ministry|data from|found|unesco|who|oecd|world bank)\b", re.I)


VERB = re.compile(r"\b(is|are|was|were|has|have|had|do|does|did|can|could|may|might|will|would|should|must|\w{3,}ed|made|led|fell|rose|got|saw|felt|slept|kept|lost|won|grew|spent|cost|went|came|gave|took|hurt|cut|put|let|"
                  r"increases?|reduces?|improves?|causes?|leads?|helps?|harms?|makes?|gives?|shows?|costs?|works?|leaves?|prevents?|deters?|saves?|remains?|becomes?|say|says|use|uses|need|needs|want|wants|feel|feels|think|thinks|support|supports|oppose|opposes)\b", re.I)


def _whole(kept, cut):
    """False if the part to be cut holds what the sentence is about: the verb of a list ("50% of girls, 40% of boys, and 24% of users slept less") or the ban itself."""
    lead = [m.end() for m in re.finditer(r"\b(?:found|shows?|showed|reports?|reported|reveals?|revealed|says?|said|indicates?|indicated)\b(?: that)?", kept)]
    if lead and has_figure(kept[lead[-1]:]) and not VERB.search(kept[lead[-1]:]):
        return False
    return bool(re.search(r"\bban(s|ned|ning)?\b", kept, re.I)) or not re.search(r"\bban(s|ned|ning)?\b", cut, re.I)


def shorten(text, most=26):
    """Leave out the last details of a long sentence. Never a part that takes something back, and never the only figure."""
    while len(text.split()) > most:
        cuts = [m.start() for m in re.finditer(r"(;|,)\s+(with|which|suggesting|indicating|highlighting|making|and|rather than|including|especially|particularly|compared|a (sharp|stark|clear|marked|big) \w+)\b|;", text)]
        cuts = [c for c in cuts if len(text[:c].split()) >= 9 and (text[c] == ";" or has_figure(text[:c]) >= has_figure(text)) and _whole(text[:c], text[c:]) and (DOES.search(text[:c]) or not DOES.search(text)) and
                not re.search(r"\b(not|no|only|except|unless|but|however|if|when|neither|nor|although|though)\b", text[c:], re.I)]
        if not cuts:
            break
        text, cut = text[:cuts[-1]], text[cuts[-1]:]
        last = re.search(r", ((?:[\w'’-]+ ?){1,4})$", text)
        if last and re.match(r",\s+and\b", cut) and not VERB.search(last[1]) and not re.search(r"\band\b", last[1]):
            text = text[:last.start()] + " and " + last[1]  # "A, B, and C" without C is "A and B"
    return text


def _direct(text, name=None):
    """Say the finding itself, without the way reports lead up to it. Every word that limits the finding stays."""
    lead = re.match(r"(?:[A-Z][\w-]* funded )?([^.;:]{0,150}?)\b(research(?:ers)?|study|analysis|report|survey|review|academics|scientists)\b([^.;:]{0,110}?) (?:has |have )?(?:also )?(?:identified|found|shown|showed|concluded|revealed|demonstrated|established|discovered) that ", text, re.I)
    if lead and name and len(text) - lead.end() > 40:
        named = set(re.findall(r"\b[A-Z][a-z]{3,}", lead.group(0))) - {"This", "These", "Their", "Research", "Study", "Recent", "Analysis", "Report", "Survey", "Review", "Based", "University", "School", "Researchers", "Academics", "Scientists"}
        if not re.search(r"\b(not|no|only|if|unless|early|small|pilot|animal|mice)\b", lead.group(0), re.I) and named and all(n in name for n in named):
            text = text[lead.end():]  # the source is named anyway
            text = text[0].upper() + text[1:]
    text = re.sub(r"^One (?:possible |likely )?(?:explanation|reason) for [^.;:]{5,90}? is that (?=[a-z]+ [\w ]+ (?:did|do|does|was|were|is|are|has|have)\b)", "", text)
    m = re.match(r"For ([^,;:]{8,110}?),? compared (?:to|with) ([^,;:]{8,110}), (?:[^,;:]{0,40}?\b(?:found|finds|shows?|showed) |there (?:is|was|were|are) )(no|little) (?:significant |clear )?differences? (?:in )?(?:outcomes? )?(?:for|in|on|between)?:? ?(.{4,})$", text)
    if m:
        text = f"There was {m[3]} difference in {_lower(m[4].rstrip('.'))} between {m[1]} and {m[2]}."
    m = re.match(r"(?:The |Our |This )?(?:analys[ie]s|results?|data|study|research|findings?)(?: did| do| does)? (?:show(?:s|ed)?|found|finds|reveal(?:s|ed)?) an? (?:\w+ )?(?:connection|link|association|relationship|correlation) between (increased|more|higher|greater|less|lower) ([^;:]{5,90}?) and ((?:(?:several |many |a number of |various )?(?:negative |poor |worse |adverse |harmful |positive |better )?(?:outcomes?|effects?|results?|consequences?)\b|(?![^;]* and [^;]*(?:outcomes|effects|results|consequences)\b))[^;]{8,})$", text, re.I)
    if m:
        effect = re.sub(r"^(?:several |many |a number of |various )?(?:negative |poor |worse |adverse |harmful |positive |better )?(?:outcomes?|effects?|results?|consequences?),? (?:including|such as):? ", "", m[3], flags=re.I)
        text = f"{'More' if m[1].lower() == 'increased' else m[1].capitalize()} {m[2]} was linked to {_lower(effect)}"
    text = re.sub(r"\b(for|including|that|on|in|of|by|to|are|is|such as): (\w)(?=[a-z ])", lambda m: f"{m[1]} {m[2].lower()}", text)  # the head of a list and one of its items
    text = re.sub(r"\bwho attend(?:ed)? (?=(?:\w+ )?(?:schools|universities|colleges)\b)", "in ", text)
    return re.sub(r"\bthe use of (?=(?:mobile |smart|cell ?)?phones\b)", "", text)


def in_context(measure, sentence):
    """A result whose sentence leaves out what brought it about, because the title of the paper says it: "After banning smartphones in schools, bullying fell"."""
    return f"{'With' if re.match(r'(compulsory|mandatory|free) ', measure) else 'After'} {measure}, {_lower(sentence)}"


def said_of(card, text):
    """The spoken form of such a result names the study and what it was about."""
    if text and card.get("measure"):  # "this intervention increases turnout": which one?
        text = re.sub(r"\b(this|the|such an?|that) (new |same )?(intervention|policy|reform|policy change|rule change)\b(?! (of|on|to|for)\b)", card["measure"], text, count=1)
        text = text[:1].upper() + text[1:]
    name = card["source"][:1].upper() + card["source"][1:]
    if not card.get("context") or not text or card["source"] in text or name in text:
        return text
    nil = re.match(r"No ([^.;]{3,60}?) (?:was|were) (?:found|observed|detected|seen|identified)\b", text)
    return f"{name} found no {nil[1]}{text[nil.end():]}" if nil else f"{name} found that {_lower(text)}"


def _lower(text):
    return text if re.match(r"[A-Z]{2}|I\b", text) or is_name(text) else text[:1].lower() + text[1:]


def is_name(text):
    """True if it starts with a word that always has a capital, such as "Indian" or "Kerala's"."""
    first = re.match(r"[A-Z][A-Za-z]*", text)
    return bool(first and (PROPER.get(first[0].lower()) == first[0] or places(first[0])))


# Short forms that need no explanation.
COMMON = set("""US UK EU UN USA UAE WHO UNICEF UNESCO OECD NATO NASA BBC CNN NBC CBS ABC NPR PBS NHS CDC FBI CIA TV AI IT ICT HR CEO CEOs GDP GPA GPAs PISA SAT GCSE GCSEs IQ HIV AIDS COVID DNA MRI PTSD ADHD BMI PhD PhDs MBA SMS PC PCs EV EVs SUV
SUVs CNG LPG LNG LED NGO NGOs LGBT LGBTQ NCR IIT IITs IIM IIMs NITI BJP CBSE ICSE UPI GST RBI SC ST OBC OBCs NCERT NCRB NEET JEE UPSC SIM USB GPS VPN VPNs VR AR ID IDs ATM ATMs OTT PUBG WWF IPCC IEA ICCT CEEW WRI ACLU NAACP NBER MIT UCLA LSE NYU THC GM GMO
GMOs MP MPs MLA MLAs II III IV VI VII XVI ASEAN BRICS SAARC AAP INC CCTV PETA FDA EPA OK MORI SNAP ISRO AIIMS RTE NEP STEM MOOC MOOCs CO""".split())


def unexplained(text, quote):
    """A short form that a listener cannot know, such as "STS" or "the SB of workers". Names of organisations are fine."""
    if re.search(r"\b[A-Z]{2,}_[A-Z0-9]+\b|[σβχηρΔλμ]|\bR2\b|R²", text):
        return "a code"  # "the HE_O group"
    for m in re.finditer(r"\b(?:[A-Z][a-zA-Z]?[A-Z]{1,5}|[A-Z]{2,7})s?\b", text):
        x = m[0]
        if x in COMMON or x.rstrip("s") in COMMON or re.search(rf"\w \({x}\)|\b{x} \([\w -]{{6,}}\)", quote):
            continue
        if re.match(r"(?:['’]s?\b|[/-]\w+|\s+International\b)|(?:\s+[\w-]+){0,3}?\s+(?:study|report|survey|data|research|poll|analysis|trial|review|researchers|figures|statistics|experts|scientists)\b|\s+(?:platform|portal|scheme|programme|app|mission|website)\b", text[m.end():]):
            continue
        if re.search(r"\b(?:by|from|according to|in|study of|survey of|report of)(?: the)? $", text[:m.start()]) and not re.search(r"\b(?:increase|decrease|rise|fall|reduction|differences?|changes?) in $", text[:m.start()]):
            continue
        return x
    return None


OUTLOOK = re.compile(r",? (?:and )?(?:a|an) (?:trend|shift|change|move|step|development|figure|finding|result|gap|difference) (?:that|which) (?:could|may|might|will|would|can|is (?:likely|expected|set) to)\b[^.;]*(?=\.?$)")  # what it might lead to one day is not the finding


WEEKDAY = r"(?:Mon|Tues|Wednes|Thurs|Fri|Satur|Sun)day\b"
NOT_A_HABIT = r"(?! (?:mornings?|afternoons?|evenings?|nights?|schools?|classes|prayers?|shifts?|markets?)\b)"


def plain(quote, name=None, own=False, most=26):
    """The quote as a person would say it: no brackets, no "we find". Returns None if it cannot be said by someone else.
    `own`: it comes from the user's document, so "the study" in it is that document."""
    text = re.sub(r"\s*\[[\d,\s–-]+\]", "", quote.strip())
    text = re.sub(r"^(?:DISCUSSIONS?|RESULTS?|CONCLUSIONS?|FINDINGS?|BACKGROUND|OBJECTIVES?|METHODS?|INTRODUCTION|ABSTRACT|INTERPRETATION|SUMMARY|Results?|Conclusions?|Findings?|Interpretation|Discussion)(?:(?<=[A-Z]{4})\s+(?=[A-Z][a-z]|\d)|\s?[:.]\s*)(?:(?:showed|show|shows|found|find|indicated?|revealed) that )?", "", text)  # a heading inside a summary
    text = re.sub(r"\s*\((?![^()]*(%|percent|₹|Rs|\$))[^()]*(\d|see|e\.g\.|i\.e\.|et al|=|[A-Z]{2,}|such as|for example|including)[^()]*\)", "", text)  # citations and asides
    text = re.sub(r"\s*[(\[][^()\[\]]*(\b(p|n|r|b|d|t|f|or|hr|rr|sd|se|m|β|χ2?|ci) ?[<>=≤≥]|\bCI\b|confidence interval)[^()\[\]]*[)\]]", "", text, flags=re.I)  # statistics nobody can follow by ear
    text = re.sub(r"(?<=[a-z] )(Working|Learning|Teaching|Voting|Studying|Training)\b(?! [A-Z])", lambda m: m[0].lower(), text)
    text = re.sub(r"^(?:Introduction|Background|Objectives?|Purpose|Abstract|Aims?) (?=[A-Z][a-z]+ [a-z])", "", text)
    text = re.sub(r",? in this (?:regard|respect)\b|^In this (?:regard|respect), ", "", text)
    text = re.sub(r"\b(?:today|yesterday|tonight|this (?:week|morning|month)|last (?:week|month|night)|earlier this (?:week|month|year)) (?=(?:approved|said|announced|released|published|passed|voted|found|launched|rejected|adopted|unveiled|reported)\b)", "", text)
    text = re.sub(r"\b(approved|said|announced|released|published|passed|voted|launched|rejected|adopted|unveiled|reported) (?:today|yesterday|tonight|this (?:week|morning|month)|last (?:week|month|night)|earlier this (?:week|month|year))\b", r"\1", text)
    text = re.sub(rf"^(?:On |Last |This )?{WEEKDAY}{NOT_A_HABIT},? (?=(?:[\w’'-]+ ){{1,8}}?(?:said|announced|published|released|reported|unveiled|approved|voted|passed)\b)", "", text)  # "On Friday the ministry said": nobody knows which one
    text = re.sub(rf"\b(said|says|told \w+|reported|announced|warned|(?:was|were|been) (?:presented|published|released|issued|announced|unveiled)) (?:on |this |last |late )?{WEEKDAY}{NOT_A_HABIT}", r"\1", text)
    text = re.sub(rf",? (?:being |to be )?(?:presented|published|released|issued|announced|unveiled) (?:on |this |last |next )?{WEEKDAY}{NOT_A_HABIT}(?:,(?= (?:found|finds|show|reveal|suggest|report|says?|said)))?", "", text)
    text = re.sub(r"\s[–—-]\s[A-Z][^.;–—]{8,90}, [A-Z][^.;,–—]{3,40} (?:19|20)\d\d\.?$", ".", text)  # the title and year of a source at the end
    text = re.sub(r"\s*≥ ?(?=\d)", " at least ", text)
    text = re.sub(r"\s*≤ ?(?=\d)", " at most ", text)
    text = re.sub(r"^The (?:first|second|third|fourth|other|latter|former|present|current) (study|survey|experiment|trial) (?=(?:showed|shows|found|finds|revealed|reveals|suggest|indicat|report)\w*)", r"One \1 ", text)
    text = re.sub(r"^There (are|is) also ", r"There \1 ", text)
    text = re.sub(r"\b(have|has|had|found|finds?|showed|shows?|produced?) (?:an? )?(?:(?:precisely|tightly|statistically)[- ]?(?:estimated )?|precise |clear )?(?:null|zero) effects?\b", r"\1 no effect", text)
    text = re.sub(r"^((?:UK|US|U\.S\.|EU|British|American|Indian|Australian|Norwegian|Swedish|Spanish|Chinese|Danish|Finnish|Dutch|German|French|Recent|Separate|Large|Small) (?:\w+ )?(?:study|survey|review|trial|report|analysis))\b", lambda m: ("An " if m[1][0] in "AIO" or m[1].startswith("EU") else "A ") + m[1], text)
    text = re.sub(r"\b(?:upstream (?:and|or) downstream|downstream (?:and|or) upstream) ", "", text)
    text = re.sub(r"^(?:Contrary to|In contrast (?:to|with)|Unlike|Consistent with|In line with|In keeping with|In agreement with|Similar to) (?=[^,;.]{0,70}\b(?:findings?|results?|stud(?:y|ies)|research|hypothes[ie]s|expectations?|literature|reports?|work|beliefs?)\b)[^,;.]{5,110}, (?=\w)", "", text)
    if len(re.findall(r"(?<!\w)['‘](?=\w)", text)) > len(re.findall(r"(?<=[\w.,!?])['’](?!\w)", text)):
        text = re.sub(r"(?<!\w)['‘](?=\w)", "", text)  # a quotation that was cut off before its end
    text = re.sub(r"\bnegative affect\b", "low mood", re.sub(r"\bpositive affect\b", "good mood", text))
    text = re.sub(r"(?<=\w,) \d{1,2} (?=(?:had|have|has|was|were|is|are|found|did)\b)", " ", text)  # the number of a footnote
    text = re.sub(r" -(?=\w)[^-.;]{10,120}\w-(?=(?:have|has|had|is|are|was|were|found|show)\b)", " ", text)  # an aside between dashes
    text = text if re.search(r"(?<!\w)['‘]\w", text) else re.sub(r"([.!?])['’]\.?$", r"\1", text)
    year = re.search(r"\b(1[89]\d\d|20\d\d)\b", name or "")
    if year and int(year[1]) < datetime.date.today().year - 3:  # what an old paper calls "today"
        text = re.sub(r"^(?:Today|Currently|At present|Nowadays|As of today|Now),? ", f"By {year[1]}, ", text)
        text = re.sub(r"\b([Dd]uring|[Ii]n|[Oo]ver) the (?:last|past) (\w+) (years|decades|year|decade)\b", lambda m: f"{'In' if m[1][0].isupper() else 'in'} the {m[2]} {m[3]} before {year[1]}", text)
    text = re.sub(r"(?<=[a-z]{4})(?=\d[\d.,]*(?:[–-]\d+)? ?%)", " ", text)  # "achieve50%"
    text = re.sub(r"\bUSD ?(?=\d)", "$", spelled_out(re.sub(r"^\d{1,2}(?=[A-Z][a-z]{2,})", "", text)))  # "3Microsoft's study": the number of a footnote
    text = re.sub(r"^(?:The )?(?:MANOVA|ANOVA|ANCOVA|MANCOVA|(?:\w+ )?[Rr]egression|[Tt]-test|[Cc]hi-square|[Cc]orrelation|[Pp]ath|SEM|[Ss]tatistical|[Mm]ultivariate) (?:results?|analys[ie]s|tests?|models?) (?:showed|shows?|revealed|reveals?|indicated?s?|demonstrated?s?|found|suggest(?:ed|s)?) that ", "One study found that ", text)
    if not own and unexplained(text, quote):
        return None
    text = re.sub(r"^(?:Central|Key|Related|Linked|Relevant|Important|Crucial) to [^,;.]{5,110}, (?:the|this|a|one) (study|report|survey|review|analysis) (found|showed|shows|finds|revealed) ", r"One \1 \2 ", text)
    text = re.sub(r"\b(showed|shows|found|had|reported) (?:very |quite )?similar (?:results|findings), citing (?=(?:an? |the )?(?:\w+ ){0,2}(?:increase|decrease|gain|rise|fall|drop|improvement|reduction)s?\b)", r"found ", text)
    text = re.sub(r"\bet al\b\.?,?", "and others", text)
    text = re.sub(r"^(?:His|Her|Their|Its) (?:own |later |recent )?(examination|study|analysis|research|review|survey)\b(?: of [^.;,]{3,70}?)? (found|showed|shows|concluded|revealed) that ", r"One \1 \2 that ", text)
    text = re.sub(r"^((?:A|One|Another) (?:new |recent )?(?:survey|study|poll|report)) (?:backs up|supports|confirms|echoes) (?:this|that|these) \w+, (?:highlighting|showing|finding|revealing)(?: how| that)? ", r"\1 shows that ", text)
    text = re.sub(r"^(?:A|One|Another|The) (?:follow-up |later |second |separate |subsequent |recent |new |newer )*(study|survey|trial|experiment|report|review) (?:found|showed|saw) (?:an? )?(?:even |much |far )*(?:bigger|larger|greater|similar|stronger|smaller) (?:difference|effect|result|gain|impact|drop|pattern)s?(?: still)?\s?[—–:-]+\s?", r"One \1 found that ", text)  # bigger than what?
    text = re.sub(r"^([A-Z][\w’'-]+(?: and others| and [A-Z][\w’'-]+)?) (?:conduct|analy[sz]e|use|examine|stud(?:y|ie)|compare|survey|look at|run|ran|review)(?:s|d|ed)?\b[^.;]{5,190}? and (?:find|found|show|showed|conclude|concluded)s? that ", r"\1 found that ", text)  # how they did it is on the screen
    text = re.sub(r"\btreated (regions?|schools?|areas?|states?|countries|districts|municipalities|cities)\b", r"\1 that tried it", text)
    text = re.sub(r"^(?:Introduction|Conclusions?|Overview|Discussion|Summary) (?=(?:The|A|An|In|This|These|It|There|As|While|We|Our|Since|For|With|On|At|By|Most|Many)\b)", "", text)
    text = re.sub(r"(?<=[\w\"”])\?(?=[a-z])", ", ", text)  # a dash that was lost on the way
    text = re.sub(r"^(?:While|Whereas) (?=(?:for|in|at|the|among)\b[^,;]{30,}$)", "", text)
    text = _direct(text, name)
    said = re.match(r"^[“\"](.+?),?[”\"],?\s+(?:said|says|according to)\s+((?:(?:Dr|Prof|Mr|Mrs|Ms)\. )?[A-Z][\w.'’-]*(?: [A-Z][\w.'’-]*){0,3})", text)
    if said:
        return f"{said.group(2)} put it this way: {said.group(1).strip()}."
    text = re.sub(r"^[“\"](.*)[”\"]\.?$", r"\1", text).strip()
    told = re.match(r"(?=[^“\"]*\b(report|study|review|survey|analysis|paper|meta-analysis)\b)[^“\"]{20,240}\b(?:conclusions?|findings?|results?|concluded|found|says|said|states|stated|reads|writes|wrote)\b(?: that)?[:,]? [“\"]([^”\"]{30,})[”\"]\.?$", text, re.I)
    if told and len(text.split()) > 24:  # 'A 93-page report has an intriguing conclusion: "..."'
        text = f"One {told[1].lower()} found that {_lower(told[2])}"
    text = re.sub(r"([.!?][”\"’'])\.$", r"\1", text)
    text = re.sub(r"\b([A-Za-z]+)-([a-z]+)\b", lambda m: m[1] + m[2] if (m[1] + m[2]).lower() in SPOKEN_WORDS and not {m[1].lower(), m[2]} <= SPOKEN_WORDS and len(m[1]) + len(m[2]) > 6 and m[1].lower() not in ("co", "re", "non", "pre", "anti", "self", "ex", "e") else m[0], text)  # "dis-cussion", cut at the end of a line
    text = re.sub(r",?[”\"]?,? (the |they |these )?(academics|researchers|authors?|scientists|experts|they|team|study|report|paper)?\s*(found|said|says?|concluded|suggest(s|ed)?|writes?|wrote|noted?|added|explained|reported)( on page \d+| in \d{4})?\.?$", "", text) if re.search(r"[,”\"] ?(the|they|these|said|says|wrote)?[^,”\"]{0,30}$", text) else text
    if text.count("“") != text.count("”") or text.count('"') % 2:
        text = re.sub(r"[“”\"]", "", text)
    text = re.sub(r", (?:according to )?(?:an?|the) (?:[\w-]+ ){0,2}(?:study|survey|report|analysis|poll|review) (?:by|from|of) [^.;\d]{0,20}[^.;]{3,80}?(?:,? (?:has|have|had))?$", "", text) if re.search(r"\b(?:has|have|had)$", text) else text
    text = re.sub(r"^([^.;]{5,60}\b(?:teenagers|children|students|pupils|people|users|teens|kids|adults|workers|employees)) still (using|smoking|drinking|buying|working|having)\b", lambda m: m[0] if re.search(r"\b(is|are|was|were|found|shows?|showed|said|say)\b", m[1]) else f"{m[1]} are still {m[2]}", text)
    text = re.sub(r"^(?:Rather|Instead|Lastly|Finally|Furthermore|Similarly), (?=[a-z])", "", text)
    text = re.sub(r"^(?:their|its) (?:data|results?|findings?|analysis|figures) (?:shows?|showed|suggests?|suggested|indicates?|indicated) that ", "one study found that ", text, flags=re.I)
    for _ in range(2):
        text = LEAD.sub("", text)
    tail = re.match(r"([^:]{20,90}): (.{40,})$", text)
    if tail and has_figure(tail.group(2)) and not has_figure(tail.group(1)) and len(text.split()) > 26:
        where = re.match(r"([A-Z][a-z]+(?: [A-Z][a-z]+)?) (?:illustrates|shows|is|was|offers|provides|demonstrates|proves|has|remains|makes)\b", tail.group(1))
        text = f"In {where.group(1)}, {_lower(tail.group(2))}" if where and where.group(1) not in tail.group(2) else tail.group(2)  # "Bans do not work on their own: 29% of students ..." is said by its figure
    m = re.match(r"(?:Based on|Using|Drawing on|By \w+ing|In) ([^;]{10,120}?), (?:the|this|a|one) (study|paper|report|survey|analysis) (found|finds|showed|shows|concluded|concludes) (?:that )?", text)
    if m:  # "Based on an experiment in the Indian state of Karnataka, the study found ..."
        where = re.search(r"\b[Ii]n (?:the )?(?:[A-Z]\w+ (?:state|city|province|county|region|district) of )?[A-Z]\w+(?: [A-Z]\w+)?\b", m.group(0))
        text = f"{'I' + where.group(0)[1:] + ', one' if where else 'One'} {m.group(2)} {SAYS.get(m.group(3), m.group(3))} that {text[m.end():]}"
    text = re.sub(r"^(?:In|For) (?:Study|Experiment|Model|Survey|Wave|Phase|Sample) (?:\d+|[IVX]+|one|two|three),? (?:[^.;]{5,170}? (?:shows?|showed|finds?|found|reveals?|revealed|indicates?|indicated|demonstrates?|demonstrated) (?:that )?)?(?=.{30})", "", text)  # which of its studies is on the screen
    text = text if re.search(r"\bthat\b.* and that ", text) else text.replace(" and that ", " and ", 1)
    m = WE_FIND.match(text)
    if not m:  # "By surveying schools in four cities, we find that ..."
        m = re.match(r"[^.;]{0,170}?,? \bwe (?:also |thus |then )?(find|found|show|showed|estimate|conclude|concluded) (?:that\s+|(?=(?:a|an|no|little|larger|smaller|stronger|weaker|similar|significant) ))", text)
        m = m if m and not re.search(r"\b(not|no|only|if|when|unless|except|but|until)\b", m.group(0), re.I) else None
    if m:
        verb, found = m.group(1).lower(), text[m.end():]
        thing = re.match(r"(a|an|no|little|larger|smaller|stronger|weaker|similar|significant) (\w+ ){0,3}(relationship|effect|impact|increase|decrease|improvement|differences?|evidence|association|link|reduction|gains?|effects|impacts)\b", found, re.I) or (
            not re.search(r"\bthat\s+$", m.group(0)) and re.match(r"(?!(this|these|the|that|it|its|our)\b)([\w-]+ ){1,5}(relationships?|effects?|impacts?|increases?|decreases?|improvements?|differences?|evidence|associations?|links?|reductions?|gains?|declines?|drops?|benefits?)\b(?! (is|are|was|were|has|have|had|can|may|could|in \w+ (is|are|was|were)|of \w+ (is|are|was|were))\b)", found, re.I))
        if not own and name and not re.match(r"(?:here,? )?(?:we|i|our|(?:the |these |this |its )?(?:\w+ )?(?:results?|findings?|analys[ie]s|estimates?|data|evidence))\b", m.group(0), re.I) and not re.match(r"an? (published|university|research|\d{4})\b", name):
            name = None  # a news page that writes "the study found" speaks of somebody else's study
        text = f"{name or 'One study'} {SAYS.get(verb, verb)} {'' if thing and SAYS.get(verb, verb) in ('found', 'showed', 'saw', 'revealed') else 'that '}{found}"
    if US.search(re.sub(r"\bUS\b", " ", re.sub(r"[“\"][^”\"]*[”\"]", " ", text))):
        return None
    text = re.sub(r"^(?:Take|Consider|Look at) ([A-Z][\w ]+?),? for (?:example|instance),? where ([^;]+); ", r"In \1, where \2, ", text)
    text = re.sub(r"^[A-Z\d][\w’'-]+(?: (?:[A-Z\d][\w’'-]+,?|in|of|and|the|on|for|to|with|by|a|vs)){0,6}(?::| [-–—]) (?=[A-Z][a-z]* [a-z]|(?:The|An?|In|One|Its|This) [A-Z])", "", text)  # a heading in front of its paragraph
    text = re.sub(r",\s+(?:the )?[A-Z][\w’']+(?: [\w’']+){0,5} (?:has |have )?(?:said|says|reported|announced|confirmed)\.?$", "", text)  # the source is named anyway
    text = re.sub(r"(that|found|says|shows?|showed),? as well as [^,.;]{5,60}, ", r"\1 ", text)
    text = re.sub(r",? (?:thus |thereby |further )?(?:solidifying|underscoring|underlining|highlighting|reinforcing|emphasi[sz]ing|suggesting|demonstrating|illustrating|showcasing|signall?ing|proving|raising questions|making (?:the|a) case|strengthening the (?:case|argument))\b(?![^.;]*\b(?:not|no|only|but|however|little)\b)[^.;\d]*(?=\.?$)", "", text) if len(text.split()) > 14 else text  # what the writer makes of it is not the finding
    text = re.sub(r"^(?:Part of the|One|The main|The key|A key|Another|The) reason (?:for this |for that )?(?:is|was) [^:.;]{3,40}: (?=\w)", "", OUTLOOK.sub("", text))
    text = shorten(text, most)
    text = re.sub(r"\balso (?=(seems?|appears?|found|shows?|saw|reports?|had|have|has|was|were|is|are)\b)", "", text)
    text = re.sub(r"\s+([,.;:])", r"\1", re.sub(r"\s+", " ", text)).strip(" ,;:")
    if not text:
        return None
    return text[0].upper() + text[1:] + ("" if re.search(r"[.!?][”\"’']?$", text) else ".")


KNOWN = {"bbc.com": "the BBC", "bbc.co.uk": "the BBC", "reuters.com": "Reuters", "apnews.com": "the Associated Press", "pewresearch.org": "Pew Research", "who.int": "the World Health Organization", "unesco.org": "UNESCO",
         "worldbank.org": "the World Bank", "oecd.org": "the OECD", "iea.org": "the International Energy Agency", "theicct.org": "the ICCT", "wri-india.org": "WRI India", "wri.org": "the World Resources Institute", "pib.gov.in": "the Press Information Bureau",
         "niti.gov.in": "NITI Aayog", "thehindu.com": "The Hindu", "timesofindia.indiatimes.com": "the Times of India", "economictimes.indiatimes.com": "the Economic Times", "indianexpress.com": "the Indian Express", "hindustantimes.com": "the Hindustan Times",
         "ndtv.com": "NDTV", "aljazeera.com": "Al Jazeera", "theguardian.com": "the Guardian", "nytimes.com": "the New York Times", "pmc.ncbi.nlm.nih.gov": "a published medical study", "pubmed.ncbi.nlm.nih.gov": "a published medical study",
         "sciencedirect.com": "a published study", "link.springer.com": "a published study", "tandfonline.com": "a published study", "arxiv.org": "a research paper", "semanticscholar.org": "a published study", "pdfs.semanticscholar.org": "a published study",
         "ourworldindata.org": "Our World in Data", "en.wikipedia.org": "Wikipedia", "forbes.com": "Forbes", "cnn.com": "CNN", "ceew.in": "the CEEW", "tes.com": "the Times Educational Supplement"}


SCHOOLS = {"lse.ac.uk": "the London School of Economics", "ox.ac.uk": "the University of Oxford", "cam.ac.uk": "the University of Cambridge", "ucl.ac.uk": "University College London", "imperial.ac.uk": "Imperial College London",
           "kcl.ac.uk": "King's College London", "birmingham.ac.uk": "the University of Birmingham", "manchester.ac.uk": "the University of Manchester", "ed.ac.uk": "the University of Edinburgh", "bristol.ac.uk": "the University of Bristol",
           "uwe.ac.uk": "the University of the West of England", "ids.ac.uk": "the Institute of Development Studies", "warwick.ac.uk": "the University of Warwick", "nottingham.ac.uk": "the University of Nottingham", "leeds.ac.uk": "the University of Leeds",
           "harvard.edu": "Harvard University", "stanford.edu": "Stanford University", "mit.edu": "MIT", "yale.edu": "Yale University", "princeton.edu": "Princeton University", "columbia.edu": "Columbia University", "cornell.edu": "Cornell University",
           "upenn.edu": "the University of Pennsylvania", "uchicago.edu": "the University of Chicago", "berkeley.edu": "the University of California, Berkeley", "ucla.edu": "UCLA", "umich.edu": "the University of Michigan", "jhu.edu": "Johns Hopkins University",
           "nyu.edu": "New York University", "duke.edu": "Duke University", "northwestern.edu": "Northwestern University", "brown.edu": "Brown University", "uga.edu": "the University of Georgia", "rutgers.edu": "Rutgers University", "usc.edu": "the University of Southern California",
           "washington.edu": "the University of Washington", "utexas.edu": "the University of Texas", "psu.edu": "Penn State University", "msu.edu": "Michigan State University", "wisc.edu": "the University of Wisconsin", "georgetown.edu": "Georgetown University",
           "iitb.ac.in": "IIT Bombay", "iitd.ac.in": "IIT Delhi", "iitm.ac.in": "IIT Madras", "iitk.ac.in": "IIT Kanpur", "iisc.ac.in": "the Indian Institute of Science", "iimb.ac.in": "IIM Bangalore", "iima.ac.in": "IIM Ahmedabad", "du.ac.in": "the University of Delhi",
           "jnu.ac.in": "Jawaharlal Nehru University", "ashoka.edu.in": "Ashoka University", "tiss.edu": "the Tata Institute of Social Sciences", "anu.edu.au": "the Australian National University", "unimelb.edu.au": "the University of Melbourne",
           "sydney.edu.au": "the University of Sydney", "monash.edu": "Monash University", "nus.edu.sg": "the National University of Singapore", "utoronto.ca": "the University of Toronto", "ubc.ca": "the University of British Columbia", "mcgill.ca": "McGill University"}


_WHO = r"(?:(?:e-)?[A-Z][\w’'&.-]*[\w’'])(?: (?:(?:of|for|and|the|on|in|&) (?=[A-Z])|)(?:(?:e-)?[A-Z][\w’'&.-]*[\w’']))*"
_WORK = r"(?:study|report|survey|analysis|review|poll|trial|research|data|paper|experiment)"
ORIGIN = [re.compile(p) for p in (
    rf"\b[Aa]ccording to (?:cost |consumer cost |figures |data )?(?:reported by |from )?((?:(?:a|an|the) )?(?:(?:19|20)\d\d |new |recent )?{_WHO}(?: (?:{_WORK}|platform|portal|website|database))?)(?=[,.;]|$| (?:published|from|in|that|which)\b)",
    rf"\b((?:[Aa]|[Aa]n|[Tt]he) (?:(?:19|20)\d\d |[a-z][a-z-]+ ){{0,3}}{_WORK},? (?:by|from) (?:the )?(?:[a-z]+ (?:firm|company|institute|group|agency) )?{_WHO})(?=[,.;]| (?:found|finds|show|reveal|highlight|report|suggest|say|conclude|estimate|indicate)\w*\b)",
    rf"^((?:A|An|The) (?:(?:19|20)\d\d |new |recent )?{_WHO} {_WORK})\b",
    rf"^({_WHO})(?:, which [^,]{{5,90}},)? (?:reports|reported|estimates|estimated|calculated|calculates)\b")]


def origin(card):
    """Who found it, if the sentence itself names somebody else than the page we read it on."""
    for pattern in ORIGIN:
        m = pattern.search(card["quote"])
        if m and not re.match(r"(?:the |a |an )?(?:Government|Researchers|Studies|This|These|That|It|They|We|Experts|Critics|Proponents|Data|Research)\b|.*\b(?:Assessment|Scale|Questionnaire|Inventory|Test|Act|Law|Constitution)$", m[1], re.I):
            name = re.sub(r"^(A|An|The) ", lambda a: a[0].lower(), re.sub(r", (by|from) ", r" \1 ", m[1]))
            known = set(words(f"{card.get('source') or ''} {card.get('domain') or ''}"))
            return None if set(words(re.sub(rf"\b{_WORK}\b|\b(?:19|20)\d\d\b", "", name))) <= known else name
    return None


def source_name(title, domain):
    """What to call a source when speaking, taken from its page title or address."""
    if domain in KNOWN or " " in domain:
        return KNOWN.get(domain, domain)
    if re.search(r"(^|\.)(congress|house|senate)\.gov$", domain) and re.search(r"\bwstate|testimony|witness", title or "", re.I):
        return "testimony given to the US Congress"  # one expert's view, which is not the same as the government's
    school = next((name for site, name in SCHOOLS.items() if domain == site or domain.endswith("." + site)), None)
    if school:
        return school
    title = re.sub(r"^\W*(?:DOC|PDF|PPT|DOCX|PPTX)\W+|\W+(?:DOC|PDF|PPT|DOCX|PPTX)\W*$", "", title or "")
    parts = re.split(r"\s+[|–—:-]{1,2}\s+", title or "")
    site = parts[-1].strip() if len(parts) > 1 else ""
    letters = re.sub(r"[^a-z]", "", domain.lower())
    if 0 < len(site.split()) <= 6 and not re.search(r"\d|\?|\.\.\.|…", site) and (
            any(len(w) > 3 and w.lower() in letters for w in re.findall(r"[A-Za-z]+", site)) or "".join(w[0] for w in site.split() if w.lower() not in ("of", "the", "and", "for")).lower() in letters):
        return ("the " if re.match(r"(University|College|Institute|Ministry|Department|Cent(re|er)|Office|Commission|Council|Society|Association) (of|for|on)\b", site) else "") + site
    m = re.search(r"\b((?:University|College) of [A-Z]\w+( [A-Z]\w+)?|[A-Z]\w+ University|(?!(?:High|Middle|Primary|Secondary|Elementary|Public|Private|Law|Medical|Business|Graduate|The|Your|My|Our|After|In|At|Do|Does|Did|Can|Should|Will|Is|Are|How|Why|What|Which|When|Could|Would|Has|Have|New|Every|One|Each|Some|All|More|Most|No|For|Of|On|From|With) School)[A-Z]\w+ (Institute|Foundation|Council|School|Commission|Ministry)( of [A-Z]\w+( [A-Z]\w+)?)?)\b", title or "")
    if m:
        return ("the " if m.group(1).startswith(("University", "College")) else "") + m.group(1)
    if re.search(r"\.gov(\.\w+)?$|\.nic\.in$|\.mil$", domain):
        return "an official government page"
    if re.search(r"\.edu(\.\w+)?$|\.ac\.\w+$", domain):
        return "a university study" if re.search(r"stud(y|ies)|research|effects?|impacts?|evidence|analysis|et[ -]al|\.pdf|journal|trial", title or "", re.I) else "a university page"
    parts = domain.split(".")
    return "the website " + ".".join(parts[-3 if len(parts) > 2 and len(parts[-1]) == 2 and len(parts[-2]) < 4 else -2:])  # "files.assets.example.com" is example.com


def names_source(text):
    return bool(NAMED.search(text))


# ---- The same finding told twice ----

def _close(a, b):
    """6.4 and 6.41 are the same figure, rounded differently."""
    if a == b:
        return True
    short, long = sorted((a, b), key=lambda v: len(f"{v:g}".partition(".")[2]))
    places_kept = len(f"{short:g}".partition(".")[2])
    return places_kept > 0 and round(long, places_kept) == short


def _apart(a, b):
    """True if two sentences are built alike but speak of different things: "no difference in sleep between ..." and "no difference in marks between ..."."""
    a, b = (re.findall(r"[\w%.’'-]+", t.lower()) for t in (a, b))
    start = next((i for i, (p, q) in enumerate(zip(a, b)) if p != q), min(len(a), len(b)))
    end = next((i for i, (p, q) in enumerate(zip(a[start:][::-1], b[start:][::-1])) if p != q), 0)
    x, y = (set(words(" ".join(t[start:len(t) - end]))) for t in (a, b))
    return start + end >= 6 and min(len(x), len(y)) >= 2 and not x & y


TOP = re.compile(r"\b((top|best|strong(er|est)?|bright(er|est)?|high(er|est)?)[- ](quartile|quintile|achiev\w+|performing|performers|attaining|scoring|students?|pupils)|top (quarter|group|set))\b", re.I)
BOTTOM = re.compile(r"\b((bottom|weak(er|est)?|struggling|low(er|est)?)[- ](quartile|quintile|achiev\w+|performing|performers|attaining|scoring|students?|pupils)|bottom (quarter|group|set))\b", re.I)


TAX = re.compile(r"\bGST\b|\bgoods and services tax\b|\bVAT\b|\b(?:tax|duty|cess) (?:rate|of|on)\b", re.I)


def same_finding(a, b, likeness=None, one_source=False):
    """True if two quotes report the same finding. `likeness` is how close they are in meaning, from 0 to 1, if known.
    `one_source`: both come from one study, which often gives the same result with slightly different figures."""
    ways = [(bool(DOWN.search(t)), bool(UP.search(t))) for t in (a, b)]
    if set(ways) == {(True, False), (False, True)} or bool(ENDED.search(a)) != bool(ENDED.search(b)) or places(a) and places(b) and not places(a) & places(b):
        return False  # one went up and the other down, or it happened somewhere else
    x, y = set(words(a)), set(words(b))
    shared = len(x & y) / max(1, min(len(x), len(y)))
    fa = {n for n in numbers(a) if not 1900 <= n[1] <= 2100}
    fb = {n for n in numbers(b) if not 1900 <= n[1] <= 2100}
    common = [(p, q) for p in fa for q in fb if p[0] == q[0] and _close(p[1], q[1])]
    telling = [p for p, _ in common if p[1] != int(p[1]) or p[1] > 100]  # 6.41 is telling, 20 is not
    if (telling or len({p for p, _ in common}) > 1) and len(x & y) >= 2 or common and (shared > 0.45 or shared > 0.3 and any(p[1] % 5 for p, _ in common)):
        return True
    if common and TAX.search(a) and TAX.search(b):
        return True  # a tax rate is one fact, however it is told
    if _apart(a, b):
        return False
    if NOTHING.search(a) and NOTHING.search(b) and any(g.search(a) and g.search(b) for g in (TOP, BOTTOM)) and x & y or one_source and likeness is not None and likeness > 0.8:
        return True  # "no impact on high achievers" and "students in the top quartile were not affected"
    if fa and fb and not common:
        return False  # two measurements with different results
    if shared > 0.8 or likeness is not None and likeness > 0.9:
        return True
    return (shared > 0.66 and likeness is None or likeness is not None and likeness > 0.8 and shared > 0.5)


def halves(quote):
    """Split "low achievers gained, while top students were unaffected" into its two findings, because each helps another side."""
    text = quote.strip().rstrip(".")
    m = re.match(r"(?P<who>[A-Z][^,.;:]{4,60}?) (?P<does>improves?|improved|increase[sd]?|reduce[sd]?|raise[sd]?|lower(?:s|ed)?|help(?:s|ed)?|benefit(?:s|ed)?|boost(?:s|ed)?|harm(?:s|ed)?|hurts?|has|have|had|was|were|is|are|led)"
                 r" (?P<what>.{15,}?),? (?:and|but|yet) (?P<none>(?:has|have|had|did|does|do|was|were|is|are) (?:no|not|little|neither)\b.{8,})$", text, re.S)
    if m and RESULT.search(m["does"] + " " + m["what"]) and NOTHING.search(m["none"]) and not NOTHING.search(m["what"]):  # "A ban helps weak students and has no effect on strong ones"
        return [f"{m['who']} {m['does']} {m['what']}.", f"{m['who']} {m['none']}."]
    m = re.match(r"(?P<a>.{35,}) compared (?:to|with) (?P<them>[^,;]{10,80}), where there (?P<is>is|was|were|are) (?P<none>(?:no|little)\b[^,;]*?\b(?:impact|effect|difference|change|improvement|gain)s?)(?P<rest>[^,;]*)$", text, re.S)
    if m:  # "larger effects in schools that keep to a ban, compared to schools where compliance is weak, where there is no impact"
        thing = re.search(r"\b(?:a|the) (?:\w+ ){0,2}?(ban|rule|law|policy|tax|programme|program)\b", m["a"])
        return [m["a"] + ".", f"There {m['is']} {m['none']}{' of ' + thing.group(0) if thing else ''}{m['rest']} in {m['them']}."]
    m = re.match(r"(?:[A-Z]\w+, )?(?:while|although) (.{35,}?), (?:the|this|that) (?:figure|number|share|rate|proportion|percentage|total) \w+ ", text, re.I | re.S)
    if m and (RESULT.search(m[1]) or has_figure(m[1])):  # "while 83% paid more attention, the figure was highest among the youngest": the first part is the news
        return [m[1][0].upper() + m[1][1:] + "."]
    m = re.match(r"(?:Although|Though|While|Whereas|Even though) (?P<a>[^,]{35,}), (?P<b>(?!(?:it|they|this|these|that|those|there|he|she|the (?:study|authors?|research|results?|effects?|findings))\b).{35,})$", text, re.S)
    if m and all(RESULT.search(part) and not NOTHING.search(part) and len(part.split()) >= 7 for part in (m["a"], m["b"])):  # "Although a ban helped a little, guided use helped a lot"
        return [part[0].upper() + part[1:].strip(" ,;") + "." for part in (m["a"], m["b"])]
    m = re.match(r"(.{35,}?),? (?:while|whilst|whereas|but|although),? (.{30,})$", text, re.S)
    if not m:
        return [quote]
    a, b = m.group(1).strip(" ,;"), m.group(2).strip(" ,;")
    if not NOTHING.search(a) and not NOTHING.search(b):
        return [quote]  # a comparison needs both of its parts
    alone = all(len(part.split()) >= 6 and (RESULT.search(part) or NOTHING.search(part)) and not is_fragment(part) for part in (a, b))
    if not alone or re.match(r"(it|they|this|these|that|he|she|there|only|not|still|also|just|did|does|do|is|are|was|were|has|have|\d)\b", b, re.I) or re.search(r"\b(if|when|although|while|because)\b[^,]*$", a, re.I):
        return [quote]
    return [a + ".", b[0].upper() + b[1:] + "."]
