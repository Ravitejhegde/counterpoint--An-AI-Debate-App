"""The only file that talks to the internet: OpenRouter for wording and labels, Tavily for search.
It also decides when the AI on this computer is used instead."""
import json
import os
import threading
import time
import urllib.error
import urllib.request

from .local import LocalAI, LocalError
from .meaning import Meaning

AI_URL = "https://openrouter.ai/api/v1"
SEARCH_URL = "https://api.tavily.com"


class ProviderError(Exception):
    pass


def _open(url, key, body=None, timeout=30):
    request = urllib.request.Request(url, data=None if body is None else json.dumps(body).encode(),
                                     headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json",
                                              "User-Agent": "debate-app"})
    try:
        return urllib.request.urlopen(request, timeout=timeout)
    except urllib.error.HTTPError as e:
        raise ProviderError(f"{e.code}: {e.read()[:200].decode(errors='replace')}") from e
    except OSError as e:
        raise ProviderError(str(e)) from e


class Providers:

    def __init__(self, limits, main_model="nvidia/nemotron-3.5-super-vl:free", backup_model="nvidia/nemotron-3.5-lightning:free"):
        for model in (main_model, backup_model):
            if not model.endswith(":free"):
                raise ValueError(f"{model} is not a free model. Only models ending in :free are allowed.")
        self.local = LocalAI()
        self.meaning = Meaning(self.local)
        self.limits, self.main, self.backup = limits, main_model, backup_model
        self.ai_key = os.environ.get("OPENROUTER_API_KEY", "")
        self.search_key = os.environ.get("TAVILY_API_KEY", "")
        self.problems = {"ai": "Checking today's usage.", "search": "Checking this month's usage."}
        self.synced_at, self.syncing = 0, threading.Lock()

    def stream(self, system, user, model=None, max_tokens=220, temperature=0.4, timeout=10):
        """Yield pieces of text as the model writes them. `timeout` is the longest silence allowed."""
        self._reserve("ai")
        body = {"model": model or self.main, "stream": True, "max_tokens": max_tokens, "temperature": temperature,
                "reasoning": {"enabled": False},
                "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}]}
        with _open(AI_URL + "/chat/completions", self.ai_key, body, timeout) as response:
            try:
                for line in response:
                    if not line.startswith(b"data: ") or line.strip() == b"data: [DONE]":
                        continue
                    chunk = json.loads(line[6:])
                    if "error" in chunk:
                        raise ProviderError(str(chunk["error"])[:200])
                    piece = ((chunk.get("choices") or [{}])[0].get("delta") or {}).get("content")
                    if piece:
                        yield piece
            except (OSError, ValueError) as e:
                raise ProviderError(str(e)) from e

    def can_write(self, private=False):
        """`private` work may use only the AI on this computer."""
        return self.local.ready or not private and self.ready("ai")

    def ask_long(self, system, user, max_tokens, private=False):
        """Topic preparation. Online first, because a small computer can need minutes for this. Local if the online limit is reached."""
        if self.ready("ai") and not private:
            try:
                return self.ask(system, user, max_tokens)
            except ProviderError:
                if not self.local.ready:
                    raise
        if not self.local.ready:
            raise ProviderError("No AI is available for this right now.")
        try:
            return "".join(self.local.stream(system, user, max_tokens=max_tokens, temperature=0.1, timeout=300))
        except LocalError as e:
            raise ProviderError(str(e)) from e

    def odds(self, system, user, options):
        """How sure the AI on this computer is of each one-word answer."""
        try:
            return self.local.odds(system, user, options)
        except LocalError as e:
            raise ProviderError(str(e)) from e

    def ask(self, system, user, max_tokens=2000, timeout=40):
        """One complete answer. Tries the backup model once if the main one fails."""
        try:
            return "".join(self.stream(system, user, self.main, max_tokens, 0.2, timeout))
        except ProviderError:
            return "".join(self.stream(system, user, self.backup, max_tokens, 0.2, timeout))

    def search(self, query, exclude=(), max_results=8, timeout=12):
        """Search the web. Each result comes with the text of its page, up to about 10,000 letters, at no extra cost."""
        self._reserve("search")  # a basic search costs one credit, however much text it returns
        body = {"query": query[:380], "search_depth": "basic", "max_results": max_results, "exclude_domains": list(exclude), "include_raw_content": "text"}
        with _open(SEARCH_URL + "/search", self.search_key, body, timeout) as response:
            results = json.load(response).get("results", [])
        return [{**r, "content": (r.get("content") or "") + "\n\n" + (r.pop("raw_content", None) or "")} for r in results]

    def sync_usage(self):
        """Read the real usage from both providers. Costs nothing. Until this works, `ready` blocks that service."""
        with self.syncing:
            self.synced_at = time.time()
            for service, url, key, name, count in (
                    ("ai", AI_URL + "/key", self.ai_key, "OpenRouter", lambda d: d["data"]["free_model_daily_requests"]["used"]),
                    ("search", SEARCH_URL + "/usage", self.search_key, "Tavily", lambda d: d["account"]["plan_usage"] or 0)):
                if not key:
                    self.problems[service] = f"No {name} key. Paste it into keys.txt, save, and restart the app."
                    continue
                try:
                    with _open(url, key, timeout=8) as r:
                        self.limits.sync(service, count(json.load(r)))
                    self.problems[service] = None
                except ProviderError as e:
                    self.problems[service] = (f"{name} rejected the key. Check it in keys.txt and restart the app." if str(e)[:3] in ("401", "403")
                                              else f"Could not reach {name} to check today's usage.")
                except (KeyError, TypeError, ValueError):
                    self.problems[service] = f"{name} did not report its usage, so the app will not use it."

    def refresh(self, max_age=60):
        """Read the usage again if our last reading is old. An unconfirmed service is retried sooner."""
        if time.time() - self.synced_at > (10 if any(self.problems.values()) else max_age):
            self.sync_usage()

    def ready(self, service):
        """True if this service may be used now: its real usage is known and requests are left."""
        return not self.problems[service] and self.limits.left(service) > 0

    def _reserve(self, service):
        if self.problems[service]:
            raise ProviderError(self.problems[service])
        self.limits.reserve(service)
