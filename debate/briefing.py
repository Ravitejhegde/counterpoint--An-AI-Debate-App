"""Before the debate, writes answers to the opponent's likely arguments, the way a news desk briefs its guest.

One online request words all the answers. Our code chooses the arguments and the evidence, checks every sentence, and corrects or
removes what the evidence does not support. During the debate a prepared answer costs no time and no request.
A small AI on a home computer needs half a minute for each answer and words it worse than our own code, so it is not asked."""
import itertools
import re

from .engine import OTHER, Engine
from .evidence import limit, worth
from .limits import LimitReached
from .providers import ProviderError
from .text import numbers, sentences, words
from .verify import CITED, SPEECH, check

COUNT = 6

ANSWER = """You are a sharp, polite debater preparing answers before a live debate about: {topic}
You argue: {position}.
For each numbered argument, write the answer you will speak: 2 or 3 short sentences, under 40 words in total. Write one line for each, as: number|answer. Write nothing else.
First sentence: say in a few words what is weak or missing in their argument. If their fact is true, begin with "Yes, but".
Then give your strongest evidence, ending with its id like [E3]. End with one short question that is hard for them.
Speak plainly, as a person would aloud. Use only the evidence given, with its exact figures. Never argue for their side. Never write "we found"; name who found it. Speak to your opponent as "you"."""


def likely(engine):
    """The arguments to be ready for: the opponent's best evidence, one for each subtopic first."""
    theirs = sorted(engine.cards(OTHER[engine.side]), key=lambda c: -worth(c))
    seen, first, rest = set(), [], []
    for c in theirs:
        (rest if c["subtopic"] in seen else first).append(c)
        seen.add(c["subtopic"])
    return (first + rest)[:COUNT]


def evidence_for(engine, argument, count=4):
    """Our cards that answer this argument best."""
    fit = engine.fits(argument["point"])[0]
    ours = [c for c in engine.cards(engine.side) if c["quote"] != argument["quote"]]
    return sorted(ours, key=lambda c: -(10 * fit[c["id"]] + 1.3 * worth(c)))[:count]


def corrected(sentence, cards, context):
    """The sentence with a source that really supports it, or None. A small AI often states a fact correctly and cites the wrong number."""
    sentence = re.sub(r"\s+([.?!])", r"\1", re.sub(r"\((E\d+)\)", r"[\1]", sentence)).strip()
    cited = [i for i in dict.fromkeys(CITED.findall(sentence)) if i in cards]
    bare = re.sub(r"\s*\[[^\]]*\]", "", sentence).strip()
    if not bare:
        return None
    new = set(words(bare)) - set(words(context)) - SPEECH
    if bare.endswith("?") and not numbers(bare) and len(new) <= 3:
        return bare  # a question claims nothing, as long as it brings no new facts
    if not cited and check(bare, {}, context)[0]:
        return bare
    if cited and check(sentence, cards, context)[0]:
        for i in cited if len(cited) > 1 else ():  # a source the sentence does not need
            shorter = re.sub(rf"\s*\[{i}\]", "", sentence)
            if CITED.search(shorter) and check(shorter, cards, context)[0]:
                sentence = shorter
        return sentence
    mine = set(words(bare)) - SPEECH
    options = [(i,) for i in cards] + list(itertools.combinations(cards, 2))
    for ids in options:
        shared = set().union(*(set(words(cards[i]["quote"] + " " + cards[i]["point"])) for i in ids))
        tagged = bare.rstrip(".!") + "".join(f" [{i}]" for i in ids) + "."
        if len(mine & shared) >= max(3, 0.5 * len(mine)) and check(tagged, cards, context)[0]:
            return tagged
    return None


def approve(reply, cards, context, longest=52):
    """The usable part of an AI answer as spoken lines, or None if it proves nothing."""
    lines = []
    for s in sentences(re.sub(r"\s+", " ", re.sub(r"^\W*(answer|you)\s*:\s*", "", reply.strip(), flags=re.I)).strip("\"“” ")):
        if re.search(r"\b(we|our) (\w+ )?(found|find|study|studies|results|research|survey)\b|\b(the|my|this) opponent|\b(the|this|that|the same|their) (study|report|survey|paper) (also|itself)\b", s, re.I):
            continue  # it speaks as the researcher, about "the opponent", or mixes up two studies
        good = corrected(s, cards, context)
        if good and good not in lines:
            lines.append(good)
        if sum(len(line.split()) for line in lines) > longest:
            lines.pop()
            break
    if lines and re.match(r"(and|also|so|then|how|why|what|if)\b", lines[0], re.I) and not CITED.search(lines[0]):
        lines.pop(0)  # its beginning was removed, so it would start in the middle
    return lines if any(CITED.search(line) for line in lines) else None


def brief(providers, pack, side):
    """Checked answers to the likely arguments: [{"to", "card", "lines", "cards"}]. `side` is the side the AI argues. Costs one online request."""
    engine = Engine(pack, side, getattr(providers, "meaning", None))
    position = engine.position.rstrip(".")
    jobs = [(a, evidence_for(engine, a), limit(a, "", pack["topic"])) for a in likely(engine)]
    every = {c["id"]: c for _, ours, _ in jobs for c in ours}
    shown = "\n".join(f"[{c['id']}] {c['point']}" + (f" (from {c['source']})" if c.get("source") and not c["source"].startswith("the website") else "") for c in every.values())
    asked = "\n".join(f"{n}. {a['point']}" + (f" (True, but {why_not}.)" if why_not else "") for n, (a, _, why_not) in enumerate(jobs, 1))
    try:
        reply = providers.ask_long(ANSWER.format(topic=pack["topic"], position=position), f"Evidence:\n{shown}\n\nArguments:\n{asked}", 110 * len(jobs))
    except (ProviderError, LimitReached):
        return []
    out = []
    for n, text in re.findall(r"^\W*(\d+)\W*\|\s*(.+)$", reply, re.M):
        if 0 < int(n) <= len(jobs):
            a, _, why_not = jobs[int(n) - 1]
            lines = approve(text, every, f"{pack['topic']} {position} {a['point']} {a['quote']} {why_not or ''}")
            if lines:
                out.append({"to": a["point"], "card": a["quote"], "lines": lines, "cards": sorted({i for line in lines for i in CITED.findall(line)})})
    return out
