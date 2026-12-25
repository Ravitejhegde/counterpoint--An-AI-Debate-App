"""Checks one spoken sentence against the evidence it cites. Pure code, no AI."""
import re
from .text import numbers, number_words, stem, words

# Words that carry no fact in a debate, so they need no evidence.
SPEECH_WORDS = set("""point argument argue debate opponent side claim fact figure number data evidence source verified verify
study studies review research report show shows shown find found finds suggest note according cite support supports true
fair right wrong agree concede grant accept admit granted yes however though although therefore thus instead rather
better best worse good bad strong weak matter matters mean means overall case question answer problem issue concern real
simply clear clearly important compare compared comparison than less more lower higher fewer greater point look see take give
make makes made need needs want choose choice reason even whole picture still remain remains stand stands way thing things
people person year years today current currently already far much many lot major main key big small average around about
nearly roughly over under least most up down per percent part time times hour hours minute minutes change changes provide provided cover covers
confirm confirms deny ignore ignores consider keep keeps win wins lose loses cannot every one two three first second
large huge significant significantly total benefit advantage disadvantage topic subject motion position rest alone available everywhere easy easily hard fast slow high low good
normal really happen happens zero never always""".split())
SPEECH = {stem(w) for w in SPEECH_WORDS}
NO_SOURCE = re.compile(r"\b(no|not|without|don't|do not|haven't|have not)\b[^.]*\b(verified|source|evidence|data|study|confirm)", re.I)
UP = {"more", "higher", "increase", "increased", "increases", "rise", "rises", "rising", "rose", "greater", "grew", "costlier"}
DOWN = {"less", "lower", "decrease", "decreased", "decreases", "fall", "falls", "falling", "fell", "fewer", "reduce", "reduces",
        "reduced", "cut", "cuts", "cheaper", "drop", "dropped"}
CITED = re.compile(r"\[(E\d+)\]")


def _direction(text):
    found = set(re.findall(r"[a-z]+", text.lower()))
    return bool(found & UP), bool(found & DOWN)


def card_text(card):
    return card["quote"] + " " + card["point"]


def check(sentence, cards, context=""):
    """Return (ok, reason). `cards` maps id to evidence shown to the writer; `context` is the topic plus what the opponent said."""
    ids = CITED.findall(sentence)
    if any(i not in cards for i in ids):
        return False, "cites evidence that was not given"
    if re.search(r"\[(?!E\d+\])", sentence):
        return False, "malformed citation"
    stated = numbers(sentence) | {("", n) for n in number_words(sentence)}
    said = numbers(context) | {("", n) for n in number_words(context)}
    known_values = {v for _, v in said}
    if not ids:
        if NO_SOURCE.search(sentence):
            extra = {v for _, v in stated} - known_values
            return (False, "new number without evidence") if extra else (True, "")
        if stated:
            return False, "number without evidence"
        allowed = set(words(context)) | SPEECH
        content = set(words(sentence))
        new = content - allowed
        if len(new) > 1 and len(new) / max(1, len(content)) > 0.25:
            return False, "claim without evidence: " + ", ".join(sorted(new))
        return True, ""
    cited = " ".join(card_text(cards[i]) for i in dict.fromkeys(ids))
    evidence_numbers = numbers(cited) | {("", n) for n in number_words(cited)}
    values = {v for _, v in evidence_numbers}
    for kind, value in stated:
        if value not in values:
            return False, f"{value:g} is not in the cited evidence"
        if kind == "%" and ("%", value) not in evidence_numbers:
            return False, f"{value:g}% is not a percentage in the cited evidence"
    up, down = _direction(sentence)
    cited_up, cited_down = _direction(cited)
    if (up and not down and cited_down and not cited_up) or (down and not up and cited_up and not cited_down):
        return False, "says the opposite direction to the evidence"
    content = set(words(sentence))
    known = set(words(cited)) | set(words(context)) | SPEECH
    new = content - known
    if len(new) > 3 or len(new) > 1 and len(new) / max(1, len(content)) > 0.25:
        return False, "adds details not in the evidence: " + ", ".join(sorted(new))
    if not content & (set(words(cited)) - SPEECH):
        return False, "does not use the cited evidence"
    return True, ""
