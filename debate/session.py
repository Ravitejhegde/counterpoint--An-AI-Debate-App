"""Runs a debate, turn by turn. Our own engine chooses and words every reply, so nobody waits for an AI and no request is spent on it.
An AI only helps before that: with the topic, and with the answers to the likely arguments (briefing.py)."""
import re
import threading
import time

from . import ethics
from .briefing import brief
from .engine import OTHER, Engine
from .evidence import grade, limit, plain, source_name, worth
from .limits import LimitReached
from .prep import BLOCKED, domain, own_view, pick_sentences
from .providers import ProviderError
from .reason import natural
from .sides import guess
from .text import numbers, speakable, words
from .verify import CITED


class Session:
    MAX_LOOKUPS = 5  # web searches per debate

    def __init__(self, providers, pack, user_side):
        self.providers, self.pack = providers, pack
        self.engine = Engine(pack, OTHER[user_side], getattr(providers, "meaning", None))
        self.heard, self.turn, self.lookups = [], 0, 0  # what the opponent said so far
        self.unsourced = []     # what the opponent said with a figure no source supports
        self.lock, self.gate = threading.Lock(), threading.Lock()
        self.private = bool(pack.get("private"))  # the user's documents may not reach an online AI
        self.stopped = threading.Event()          # belongs to the newest turn; set when the opponent interrupts or speaks again
        self.to_check = {}                        # claims the web may settle: {turn: (what was said, plan)}

    def open(self):
        lines, _ = self.engine.opening()
        return lines, [c for c in self.engine.last]

    def prepare_answers(self):
        """Our answers to the opponent's likely arguments, worded with one online request while the debate already runs. For our side, not for the one the user chose."""
        answers = brief(self.providers, self.pack, self.engine.side)
        self.engine.answers += answers
        return answers

    def ideas(self, count=3):
        """What the user could say next. First the weak spot of our last evidence, then their own evidence nearest to it. Uses no AI."""
        engine, side = self.engine, OTHER[self.engine.side]
        ours = [c for c in engine.last if c["stance"] == engine.side][-1:]
        out = []
        for c in ours:
            why_not = limit(c, "", self.pack["topic"])
            if why_not:
                out.append(f"Yes, but {re.sub(r'^your source', 'your own source', why_not)}.")
        said = " ".join(self.heard)
        near = engine.fits(ours[0]["point"])[0] if ours else {c["id"]: 0 for c in engine.cards()}
        subtopics = set()
        for c in sorted(engine.cards(side), key=lambda c: -(3 * near[c["id"]] + worth(c))):
            if c["subtopic"] not in subtopics and c["point"] not in said and not engine.used[c["id"]] and len(c["point"]) <= 200:
                subtopics.add(c["subtopic"])
                out.append(c["point"])
        return out[:count]

    def stop(self):
        self.stopped.set()

    def say(self, said):
        """Answer the opponent. Yields events for the page. An earlier turn that is still waiting is dropped."""
        start = time.perf_counter()
        with self.gate:
            self.stopped.set()
            stopped = self.stopped = threading.Event()
        with self.lock:
            if stopped.is_set():  # an even newer turn is waiting
                return
            yield from self._answer(said, start)

    def _answer(self, said, start):
        now = lambda: round(time.perf_counter() - start, 2)  # noqa: E731
        stop_line = ethics.turn_problem(said)
        if stop_line:  # not something to argue about, and nothing to send to an AI or a search engine
            for line in stop_line[1]:
                yield {"type": "sentence", "text": line, "say": line, "cards": [], "at": now()}
            yield {"type": "done", "author": "engine", "paused": True, "seconds": 0}
            yield {"type": "ideas", "ideas": self.ideas()}
            return
        engine = self.engine
        plan = engine.plan(said)
        cards = {c["id"]: c for c in plan["cards"]}
        self.turn += 1
        turn, claim, strategy = self.turn, plan["claim"], plan["strategy"]
        yield {"type": "plan", "turn": turn, "strategy": strategy, "focus": plan["move"]["focus"], "shifted": plan["move"]["shifted"],
               "claim": claim and {"verdict": claim["verdict"], "card": claim["card"] and claim["card"]["id"]}}
        if claim and claim["verdict"] == "unknown":
            self.unsourced.append(said)
        spoken = []

        def speak(sentence):
            spoken.append(sentence)
            return {"type": "sentence", "text": sentence, "say": speakable(sentence), "cards": [cards[i] for i in dict.fromkeys(CITED.findall(sentence)) if i in cards], "at": now()}

        for line in engine.compose(plan, self.ideas(1) if strategy == "help" else ()):
            yield speak(line)
        engine.remember(plan, {i for s in spoken for i in CITED.findall(s)}, spoken)
        self.heard.append(said)
        lookup = plan["look_up"] and self.lookups < self.MAX_LOOKUPS and self.providers.ready("search")
        if lookup:
            self.to_check = {turn: (said, plan)}
        show = CITED.findall(spoken[1]) if strategy == "source" and len(spoken) > 1 else []
        yield {"type": "done", "author": "prepared" if plan["answer"] else "engine", "seconds": now(), "check": turn if lookup else None, "show": show[0] if show else None}
        yield {"type": "ideas", "ideas": self.ideas()}

    def look_up(self, turn):
        """Search the web once for a claim our evidence did not cover. Runs beside the debate, so nobody waits for it."""
        said, plan = self.to_check.pop(turn, (None, None))
        if not plan or self.lookups >= self.MAX_LOOKUPS:
            return {"text": None, "note": None}
        self.lookups += 1
        try:
            results = self.providers.search(re.sub(r"\s+", " ", f"{plan['move']['said']} {self.pack['topic']}"), BLOCKED)
        except (ProviderError, LimitReached) as e:
            return {"text": None, "note": str(e) if isinstance(e, LimitReached) else "The web search did not respond."}
        subject = set(plan["move"]["fresh"])
        best = [(s, q, r) for s, q, r in pick_sentences(results, plan["move"]["said"]) if len(subject & set(words(q))) >= max(2, min(3, len(subject)))]
        if not best:
            return {"text": None, "note": "I searched the web and found no source that settles this."}
        claims = plan["move"]["claims"]
        exact = [b for b in best if claims & {v for _, v in numbers(b[1])}] if claims else []
        _, quote, result = (exact or best)[0]
        site, title = domain(result["url"]), result.get("title") or domain(result["url"])
        source = source_name(title, site)
        with self.lock:
            engine = self.engine
            stance = own_view(self.pack["topic"], quote) or guess(self.pack["topic"], quote) or "neutral"
            card = {"id": f"E{len(engine.index.cards) + 1}", "quote": quote, "point": plain(quote, source) or quote, "stance": stance, "kind": grade(quote) or "background",
                    "subtopic": plan["move"]["focus"] or "live lookup", "keywords": "", "url": result["url"], "title": title, "domain": site, "source": source, "strong": False}
            engine.index.add(card)
            if exact and said in self.unsourced:
                self.unsourced.remove(said)
        return {"text": quote, "card": card, "note": "I found a source that gives your figure." if exact else "I looked it up. This is the closest source I found."}

    def close(self):
        """The closing. As in formal debates, it adds no new argument for the AI's side: only what was already said, weighed for both sides."""
        self.stop()
        with self.lock:
            engine = self.engine
            used = [c for c in engine.cards() if engine.used[c["id"]]]
            mine = [c for c in used if c["stance"] == engine.side][-3:]
            yours = [c for c in used if c["stance"] == OTHER[engine.side]]
            missed = engine._choose([(1, c) for c in engine.cards()], OTHER[engine.side], 2)
            unsourced = list(dict.fromkeys(self.unsourced))[-3:]
            lines = [natural(line) for line in engine.closing(unsourced)]
            return {"lines": lines, "say": [speakable(line) for line in lines], "ai": mine, "you": yours, "missed": missed, "unsourced": unsourced}
