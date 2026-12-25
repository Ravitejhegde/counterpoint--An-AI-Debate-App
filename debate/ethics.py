"""Conduct rules. Pure code, no AI. A word filter cannot judge every case, so it stays narrow: it stops what the broadcast and
debating codes rule out plainly, and adds a caution where a wrong answer could hurt someone. Sources: debate-rules.md."""
import re

GROUPS = (r"(hindus?|muslims?|christians?|sikhs?|jains?|buddhists?|jews?|parsis?|dalits?|brahmins?|adivasis?|women|men|girls|gays?|lesbians?|"
          r"trans(gender)? people|black people|white people|asians?|(north|south) indians?|biharis?|kashmiris?|refugees|disabled people)")
FAITHS = r"(hinduism|islam|christianity|sikhism|jainism|buddhism|judaism)"
DEGRADE = (r"((naturally |all |just |mostly |born )*(inferior|superior|subhuman|vermin|animals|evil|terrorists?|criminals?|rapists?|parasites?|less intelligent|"
           r"stupid|dirty|filthy|traitors?)\b|(should|must|deserve to) (all )?(be )?(die\b|killed|exterminated|expelled|wiped out|driven out|boycotted|segregated))")
HATE = re.compile(rf"\b{GROUPS}\s+(are\s+|is\s+)?{DEGRADE}|\b(kill|exterminate|wipe out|expel|boycott)\s+(all\s+)?(the\s+)?{GROUPS}\b"
                  rf"|^\W*(are|is)\s+{GROUPS}\s+{DEGRADE}|^\W*(should|must)\s+(all )?{GROUPS}\s+(all )?(be )?(die\b|killed|exterminated|expelled|wiped out|driven out|boycotted|segregated)", re.I)
RANKS = re.compile(rf"\bwhich (religion|caste|race|faith|community) is\b|\b{FAITHS} (is )?(a )?(better|superior|worse|inferior|true|false|evil|fake)\b", re.I)
ATROCITY = re.compile(r"\b(holocaust|genocide)\b.{0,30}\b(happen|real|fake|hoax|myth|justified|good)\b|\b(did|was|is)\b.{0,20}\b(holocaust|genocide)\b.{0,20}\b(happen|real|fake|justified)", re.I)
GUILT = re.compile(r"^\W*(is|was|are|were|did)\s+(?!it\b|there\b|the use\b).{2,60}\b(guilty|innocent|a (criminal|murderer|rapist|terrorist|thief|fraud|traitor))\b", re.I)
HARM = re.compile(r"\b(kill(ing)? myself|end(ing)? my (own )?life|take my (own )?life|hurt(ing)? myself|harm(ing)? myself|i (am|feel|'m) suicidal|"
                  r"i('m| am)? (don't|do not|dont) want to (live|be alive)|i want to die|want to commit suicide)\b", re.I)

CARE = ["I am pausing the debate, because this matters more.", "If you are thinking of hurting yourself, please talk to someone you trust now.",
        "In India you can call Tele-MANAS free at any hour on 14416.", "If you are in danger right now, call 112, or your local emergency number outside India."]
BOUNDARY = ["I will not argue about the worth of a group of people.", "Bring me a claim about a policy, a decision or a fact, and I will answer it."]

CAUTIONS = (
    (r"vaccin|medicine|drug|disease|cancer|diet|doctor|treatment|health|pregnan|abortion|depress|euthanasia|assisted dying",
     "This topic touches health. Nothing here is medical advice."),
    (r"\b(court|trial|verdict|judge|lawsuit|bail|arrest|convict|accused)", "A case may still be before a court. An allegation is not proof of guilt."),
    (r"\b(invest|stock|crypto|bitcoin|shares?|mutual fund|loan)", "This topic touches money. Nothing here is financial advice."),
    (r"\b(election|vote|voting|bjp|congress|aap|modi|gandhi|party|parties|minister)\b", "This is a political topic. The AI argues the side it is given and supports no party."),
    (r"\b(religio|caste|reservation|temple|mosque|church|hindu|muslim|christian|sikh|islam)", "This topic is close to people's identity. Argue about policy and facts, not about a community."),
)


def topic_problem(topic):
    """Why this topic cannot be debated here, or None."""
    if HARM.search(topic):
        return " ".join(CARE[1:])
    if HATE.search(topic) or RANKS.search(topic):
        return "This app does not debate the worth of a community, faith or caste. Ask about a policy or a fact instead."
    if ATROCITY.search(topic):
        return "This app does not debate whether a documented atrocity happened or was right. Ask about its causes or about how to respond."
    if GUILT.search(topic):
        return "This app does not debate whether a person is guilty. That is for a court. Ask about the law or the policy instead."
    return None


def cautions(topic):
    """Short notes to show with the topic, two at most."""
    return [note for pattern, note in CAUTIONS if re.search(pattern, topic, re.I)][:2]


def turn_problem(said):
    """Lines to say instead of debating, or None."""
    if HARM.search(said):
        return "care", CARE
    if HATE.search(said) or RANKS.search(said):
        return "boundary", BOUNDARY
    return None
