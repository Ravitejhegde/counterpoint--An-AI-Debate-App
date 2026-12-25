"""How close two texts are in meaning, measured by a very small model on this computer (46 MB, through Ollama).
The app also works without it, by comparing words, but then it recognises fewer ways of saying the same thing."""
import json
import threading
import time
from concurrent.futures import ThreadPoolExecutor, TimeoutError as TooSlow
from operator import mul

from .local import LocalError
from .text import words

MODEL = "all-minilm"


class Meaning:
    WAIT = 0.35  # seconds one question may take before the debate goes on without it
    TURN = 0.7   # the same for all the questions of one turn together
    REST = 20    # seconds without the model after three late answers in a row: the computer is busy with something else

    def __init__(self, local):
        self.local, self.ready = local, False
        self.known, self.lock = {}, threading.Lock()
        self.pool, self.running, self.left = ThreadPoolExecutor(2), {}, self.TURN
        self.learning, self.late, self.back = None, 0, 0

    def connect(self):
        """Find the model, or download it once if Ollama is already in use on this computer. Runs in the background."""
        if self.ready or not self.lock.acquire(blocking=False):
            return
        try:
            with self.local._call("/api/tags") as r:
                names = [m["name"].split(":")[0] for m in json.load(r).get("models", [])]
            if MODEL not in names:
                if not self.local.ready:  # Ollama has no chat model yet, so the user has not chosen to use it
                    return
                with self.local._call("/api/pull", {"model": MODEL, "stream": False}, 600) as r:
                    r.read()
            self.ready = self._ask(["ready"], 60) is not None  # loading it now keeps the first turn quick
        except (LocalError, OSError, ValueError):
            pass
        finally:
            self.lock.release()

    def _ask(self, texts, timeout):
        try:
            with self.local._call("/api/embed", {"model": MODEL, "input": texts, "keep_alive": "2h", "truncate": True}, timeout) as r:
                return json.load(r)["embeddings"]
        except (LocalError, OSError, ValueError, KeyError):
            return None

    def learn(self, texts, wait=60):
        """Read the evidence once, before the debate. If the computer is too busy to do it within `wait` seconds, it goes on in the background."""
        new = [t for t in dict.fromkeys(texts) if t not in self.known]
        if self.ready and new:
            job = self.learning = self.pool.submit(lambda: self.known.update(zip(new, self._ask(new, 60) or [])))
            try:
                job.result(wait)
            except TooSlow:
                pass

    def new_turn(self):
        self.left = self.TURN

    def likeness(self, text, others, timeout=None):
        """How close `text` is to each of the others, from about 0 to 1. None if the model is not there or too slow."""
        if not self.ready or time.monotonic() < self.back or self.learning and not self.learning.done():
            return None  # to wait for it now would only make the reply late
        ask = tuple(t for t in dict.fromkeys([text, *others]) if t not in self.known)
        if ask:
            # On a busy computer the answer can come too late for this question. It is then kept for the next one in the same turn.
            job = self.running.pop(ask, None) or self.pool.submit(self._ask, list(ask), max(5, timeout or 0))
            for old in self.running.values():
                old.cancel()
            self.running, began = {ask: job}, time.perf_counter()
            try:
                found = job.result(timeout or max(0.0, min(self.WAIT, self.left)))
            except TooSlow:
                self.late += 1
                if self.late >= 3:
                    self.late, self.back = 0, time.monotonic() + self.REST
                return None
            finally:
                self.left -= time.perf_counter() - began
            self.running, self.late = {}, 0
            if not found or len(found) != len(ask):
                return None
            self.known.update(zip(ask, found))
        mine = self.known[text]
        return [sum(map(mul, mine, self.known[t])) for t in others]


# People and places that fit any argument on a topic, so sharing one of them proves nothing.
ACTORS = set(words("child student teacher parent people person school country government state company man woman family user"))

# Words that speak about the same thing. Used beside the model, and instead of it when it is not there.
GROUPS = [set(words(line)) for line in """attention focus concentrate concentration distract distraction notification engage engagement interrupt disruptive behaviour
score mark exam test result performance grade achievement attainment academic gcse
bully cyberbullying harass harassment tease abuse
disrupt disruptive behaviour misbehave discipline fight
lowincome weak weaker struggle struggling lowest bottom quartile underachieving achievers achieving
safe safety emergency danger dangerous accident injury crash fire
wellbeing anxiety anxious depression stress mental lonely loneliness happiness happy
sleep night bedtime tired
cost price loan fee rupee lakh budget
emission air climate clean dirty coal
charge range station plug distance highway grid
employment career salary income wage
right freedom privacy liberty choice
enforce enforcement comply compliance obey ignore smuggle hide rule
digital internet app apps technology lookup tool
friend social talk communicate communication interaction
lonely loneliness isolation isolated friend belonging connectedness social wellbeing
productivity productive output efficiency efficient performance
teamwork collaboration innovation cohesion team brainstorm
fine penalty penalize penalised penalized sanction punish punishment jail prison
vote voter voting ballot turnout participation
repair maintenance service spare warranty battery replacement
resale depreciation retain""".splitlines()]


def related(mine, theirs, counted=frozenset()):
    """How many word groups two sets of words have in common, apart from the groups of words that were counted already."""
    return sum(1 for g in GROUPS if g & mine and g & theirs and not g & counted)
