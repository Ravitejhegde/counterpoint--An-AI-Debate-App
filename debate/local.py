"""An AI running on this computer through Ollama. No daily limit, and nothing you type leaves the machine."""
import json
import math
import os
import re
import shutil
import subprocess
import threading
import time
import urllib.request

from .text import sentences

DIRECT = urllib.request.build_opener(urllib.request.ProxyHandler({}))  # localhost must never go through a proxy
TRIAL = ("You are a debater. Use only the evidence. End each fact with its id, like [E1]. Write 2 short sentences.",
         "Opponent: Electric buses are too expensive for our city.\n\nEvidence:\n[E1] (against you) An electric bus costs about twice as much to buy as a diesel bus.\n"
         "[E2] (for you) The city spends 60% less on energy per km with electric buses than with diesel buses.\n\nHow to answer: Admit the first point, then give your evidence.")


RECOMMENDED = "gemma4:e2b"  # 4.6 GB, the fastest useful one without a graphics card


def program():
    """Where Ollama is installed, or None."""
    home = os.path.join(os.environ.get("LOCALAPPDATA", ""), "Programs", "Ollama", "ollama.exe")
    return shutil.which("ollama") or (home if os.path.exists(home) else None)


class LocalError(Exception):
    pass


class LocalAI:
    FINE = 5.0          # seconds to a first sentence up to which a larger model is preferred, because it judges better
    TOO_SLOW = 25.0     # above this the model is not worth waiting for
    VALID = 7 * 86400   # seconds a speed test counts
    AGAIN = 20          # seconds before a second test, because a computer that was just switched on is slow at everything

    def __init__(self, url=None, model=None):
        self.url = (url or os.environ.get("OLLAMA_URL") or "http://127.0.0.1:11434").rstrip("/")
        self.wanted = model or os.environ.get("LOCAL_MODEL", "")
        self.model, self.first, self.speed = None, None, None
        self.state = "Looking for Ollama on this computer."
        self.need = None    # what the user has to do next: "install", "start" or "model"
        self.memory = None  # a file that keeps the result of the speed test, so that the next start does not have to wait for it
        self.lock, self.helping = threading.Lock(), threading.Lock()

    @property
    def ready(self):
        return self.model is not None

    def _call(self, path, body=None, timeout=5):
        request = urllib.request.Request(self.url + path, None if body is None else json.dumps(body).encode(), {"Content-Type": "application/json"})
        try:
            return DIRECT.open(request, timeout=timeout)
        except OSError as e:
            raise LocalError(str(e)) from e

    def installed(self):
        """Models stored on this computer. Ollama's cloud models are left out, because they have limits and are not private."""
        with self._call("/api/tags") as r:
            models = json.load(r).get("models", [])
        return [m["name"] for m in sorted(models, key=lambda m: -m.get("size", 0))
                if not m.get("remote_host") and not m["name"].endswith("cloud") and not re.search(r"embed|minilm|rerank", m["name"])]

    def stream(self, system, user, model=None, max_tokens=130, temperature=0.3, timeout=60):
        body = {"model": model or self.model, "stream": True, "think": False, "keep_alive": "30m",
                "options": {"num_predict": max_tokens, "temperature": temperature, "num_ctx": 4096},
                "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}]}
        try:
            response = self._call("/api/chat", body, timeout)
        except LocalError as e:
            if "400" not in str(e):
                raise
            del body["think"]  # some models refuse this setting
            response = self._call("/api/chat", body, timeout)
        with response:
            try:
                for line in response:
                    event = json.loads(line)
                    if "error" in event:
                        raise LocalError(event["error"])
                    piece = (event.get("message") or {}).get("content")
                    if piece:
                        yield piece
            except (OSError, ValueError) as e:
                raise LocalError(str(e)) from e

    def odds(self, system, user, options, timeout=60):
        """How sure the model is of each of a few one-word answers, as {option: share}. It writes only the first piece of its answer, which is quick."""
        body = {"model": self.model, "stream": False, "think": False, "keep_alive": "30m", "logprobs": True, "top_logprobs": 12, "options": {"num_predict": 1, "temperature": 0, "num_ctx": 4096},
                "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}]}
        try:
            response = self._call("/api/chat", body, timeout)
        except LocalError as e:
            if "400" not in str(e):
                raise
            del body["think"]
            response = self._call("/api/chat", body, timeout)
        try:
            with response:
                tops = ((json.load(response).get("logprobs") or [{}])[0] or {}).get("top_logprobs") or []
        except (OSError, ValueError) as e:
            raise LocalError(str(e)) from e
        if not tops:  # an older Ollama does not tell, so take its word for it
            said = "".join(self.stream(system, user, max_tokens=3, temperature=0)).strip(" *\"'").lower()
            return {o: float(bool(said) and o.lower().startswith(said[:4])) for o in options}
        pieces = [(t["token"].strip(" *\"'").lower(), math.exp(t["logprob"])) for t in tops]
        own = {o: any(len(p) > 1 and o.lower().startswith(p) for p, _ in pieces) for o in options}
        share = dict.fromkeys(options, 0.0)
        for piece, p in pieces:
            fits = [o for o in options if piece and o.lower().startswith(piece)]
            fits = [o for o in fits if not own[o] or len(piece) > 1] or fits  # "h" is the start of "hurts" if "help" has a piece of its own
            if fits:
                share[fits[0]] += p
        return share

    def measure(self, model):
        """Load the model, then time how long it takes to a first full sentence and how fast it writes."""
        for _ in self.stream("Reply OK.", "OK?", model, 2, timeout=180):  # loading from disk is not counted
            pass
        start, first, text, pieces = time.perf_counter(), None, "", 0
        for piece in self.stream(*TRIAL, model, 70):
            text, pieces = text + piece, pieces + 1
            if first is None and len(sentences(text)) > 1:
                first = time.perf_counter() - start
        total = time.perf_counter() - start
        return {"first": first or total, "speed": pieces / total, "cites": "[E" in text}

    def connect(self):
        """Find the best installed model for this computer. Safe to call again after installing one."""
        with self.lock:
            try:
                names = self.installed()
            except LocalError:
                self.model, self.need = None, "start" if program() else "install"
                self.state = "Ollama is installed but not running." if program() else "Ollama is not running on this computer. It may not be installed."
                return
            if self.wanted:
                names = [n for n in names if n == self.wanted or n.split(":")[0] == self.wanted] or names
            if not names:
                self.model, self.need, self.state = None, "model", "Ollama is running, but no model is installed yet."
                return
            if self.ready and self.model in names:
                return
            self.need = None
            known = self._recall()
            if known and known["names"] == names:
                self._use(known["model"], known)
                if time.time() - known.get("tested", 0) > self.VALID:  # not at every start, because a test keeps the whole computer busy while a debate may begin
                    threading.Thread(target=self._test_again, args=(known["model"], names), daemon=True).start()
                return
            best = self._fastest(names)
            if not best:
                self.state = "The AI on this computer is slow right now. Testing it once more."
                time.sleep(self.AGAIN)
                best = self._fastest(names)
            if not best:
                self.state = "The installed models are too slow on this computer. Try a smaller one."
                return
            self._use(*best, names)

    def _test_again(self, model, names):
        """Load the model while the user picks a topic, and bring its numbers up to date. It worked before, so one slow test does not rule it out."""
        try:
            result = self.measure(model)
        except LocalError:
            return
        if self.model == model and result["first"] <= self.TOO_SLOW:
            self._use(model, result, names)

    def _fastest(self, names):
        """The largest model that is fast enough, or else the quickest one that is still usable. None if there is none."""
        tried = []
        for name in names[:4]:  # largest first
            self.state = f"Testing the speed of {name} on this computer."
            try:
                result = self.measure(name)
            except LocalError:
                continue
            tried.append((name, result))
            if result["cites"] and result["first"] <= self.FINE:
                return name, result
        usable = [t for t in tried if t[1]["first"] <= self.TOO_SLOW]
        return min(usable, key=lambda t: (not t[1]["cites"], t[1]["first"]), default=None)

    def _use(self, model, result, names=None):
        self.first, self.speed, self.model = result["first"], result["speed"], model
        self.state = f"{model} is running on this computer."
        if self.memory and names:
            try:
                self.memory.write_text(json.dumps({"model": model, "names": names, "first": self.first, "speed": self.speed, "tested": time.time()}), encoding="utf-8")
            except OSError:
                pass  # then the next start tests it again

    def _recall(self):
        try:
            known = json.loads(self.memory.read_text(encoding="utf-8")) if self.memory else None
            return known if known and known["model"] in known["names"] and known["first"] > 0 and known["speed"] > 0 else None
        except (OSError, ValueError, KeyError, TypeError):
            return None

    def settle(self, seconds):
        """Wait while the speed test at the start is still running. True if the AI can be used afterwards."""
        if not self.ready and self.lock.acquire(timeout=seconds):
            self.lock.release()
        return self.ready

    def help(self):
        """Do the next step for the user: start Ollama, then download a model. Only runs when the user asks."""
        if not self.helping.acquire(blocking=False):
            return
        try:
            self.connect()
            if self.need == "start":
                self.state = "Starting Ollama."
                subprocess.Popen([program(), "serve"], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                 creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
                for _ in range(20):
                    time.sleep(1)
                    try:
                        self.installed()
                        break
                    except LocalError:
                        continue
                self.connect()
            if self.need == "model":
                self._download(self.wanted or RECOMMENDED)
                self.connect()
        except (LocalError, OSError) as e:
            self.state = f"That did not work: {str(e)[:150]}"
        finally:
            self.helping.release()

    def _download(self, name):
        self.state = f"Downloading {name}."
        with self._call("/api/pull", {"model": name, "stream": True}, 120) as response:
            for line in response:
                event = json.loads(line)
                if "error" in event:
                    raise LocalError(event["error"])
                if event.get("total"):
                    self.state = f"Downloading {name}: {100 * event.get('completed', 0) // event['total']}% of {event['total'] / 1e9:.1f} GB."

    def report(self):
        return {"need": None if self.helping.locked() else self.need, "busy": self.helping.locked(), "model": self.model, "state": self.state, "first": self.first and round(self.first, 1), "speed": self.speed and round(self.speed, 1)}
