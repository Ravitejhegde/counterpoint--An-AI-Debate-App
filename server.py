"""Local web server for the debate app. Start with: py server.py (Windows) or python3 server.py"""
import base64
import binascii
import hashlib
import json
import os
import pathlib
import re
import secrets
import sys
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HERE = pathlib.Path(__file__).resolve().parent


def load_keys():
    """Read keys from keys.txt next to this script. Real environment variables win."""
    path = HERE / "keys.txt"
    if not path.exists():
        path.write_text("# Paste your two free keys after the = signs, then save. Never share this file.\n"
                        "OPENROUTER_API_KEY=\nTAVILY_API_KEY=\n", encoding="utf-8")
    if path.exists():
        for line in path.read_text(encoding="utf-8-sig").splitlines():
            name, eq, value = line.partition("=")
            if eq and not name.strip().startswith("#") and value.strip():
                os.environ.setdefault(name.strip(), value.strip().strip("\"'"))


load_keys()
from debate import docs, ethics  # noqa: E402
from debate.limits import LimitReached, Limits  # noqa: E402
from debate.prep import VERSION, prepare, upgrade  # noqa: E402
from debate.providers import ProviderError, Providers  # noqa: E402
from debate.session import Session  # noqa: E402
from debate.sides import clear  # noqa: E402
from debate.text import speakable  # noqa: E402

DATA = pathlib.Path(os.environ.get("DEBATE_DATA", HERE / "data"))
TOPICS = DATA / "topics"
TOPICS.mkdir(parents=True, exist_ok=True)
PORT = int(os.environ.get("PORT", "8765"))
limits = Limits(str(DATA / "usage.db"))
providers = Providers(limits)
providers.local.memory = DATA / "local-ai.json"
sessions, preparing = {}, threading.Lock()
documents = {}  # read files, kept only in memory until the app closes


def usage():
    report = limits.report()
    for service, numbers in list(report.items()):
        numbers["problem"] = providers.problems[service]
    return {**report, "local": {**providers.local.report(), "meaning": providers.meaning.ready}}


def connect():
    """Find the AI and the small meaning model on this computer."""
    providers.local.connect()
    providers.meaning.connect()


def save(path, pack):
    """Write a topic in one step, so that closing the app half way cannot damage it."""
    part = path.with_suffix(".part")
    part.write_text(json.dumps(pack, indent=1, ensure_ascii=False), encoding="utf-8")
    part.replace(path)


def write_answers(path, pack, session):
    """Prepare our answers to the opponent's likely arguments with one online request, while the debate already runs. They are saved with the topic."""
    def work():
        try:
            answers = session.prepare_answers()
        except Exception as e:  # the debate works without them
            return print("Preparing answers failed:", repr(e), file=sys.stderr)
        if answers:
            pack.setdefault("answers", {})[session.engine.side] = answers
            save(path, pack)

    threading.Thread(target=work, daemon=True).start()


def slug(topic):
    return re.sub(r"[^a-z0-9]+", "-", topic.lower()).strip("-")[:80]


def saved_topics():
    out = []
    for path in sorted(TOPICS.glob("*.json"), key=lambda p: -p.stat().st_mtime):
        pack = json.loads(path.read_text(encoding="utf-8"))
        out.append({"id": path.stem, "topic": pack["topic"], "for": pack["for"], "against": pack["against"], "cards": len(pack["cards"]), "old": pack.get("version", 0) < VERSION or bool(pack.get("upgraded"))})
    return out


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def _allowed(self):
        """Only this computer's own page may use the server, so other websites cannot spend the free limits."""
        host = (self.headers.get("Host") or "").rsplit(":", 1)[0]
        origin = self.headers.get("Origin")
        return host in ("localhost", "127.0.0.1") and origin in (None, f"http://localhost:{PORT}", f"http://127.0.0.1:{PORT}")

    def _send(self, status, body, kind="application/json"):
        data = body if isinstance(body, bytes) else json.dumps(body).encode()
        self.send_response(status)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def _events(self, events):
        """Send events one per line, as they happen."""
        self.send_response(200)
        self.send_header("Content-Type", "application/x-ndjson")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        try:
            for event in events:
                self.wfile.write(json.dumps(event).encode() + b"\n")
                self.wfile.flush()
        except ConnectionError:  # the page has moved on to a newer turn
            pass
        finally:
            events.close()

    def do_GET(self):
        if not self._allowed():
            return self._send(403, {"error": "Not allowed"})
        if self.path == "/":
            return self._send(200, (HERE / "static" / "index.html").read_bytes(), "text/html; charset=utf-8")
        if self.path == "/api/state":
            providers.refresh()  # wait for the real counts, so the page never shows a wrong zero
            return self._send(200, {"usage": usage(), "topics": saved_topics()})
        self._send(404, {"error": "Not found"})

    def do_POST(self):
        if not self._allowed() or "application/json" not in (self.headers.get("Content-Type") or ""):
            return self._send(403, {"error": "Not allowed"})
        try:
            size = int(self.headers.get("Content-Length") or 0)
            body = json.loads(self.rfile.read(size)) if 0 < size < (28_000_000 if self.path == "/api/document" else 20000) else None
        except ValueError:
            body = None
        if not isinstance(body, dict):
            return self._send(400, {"error": "Bad request"})
        if self.path == "/api/document":
            return self._document(str(body.get("name", "")), body.get("data"))
        if self.path == "/api/understand":
            return self._understand(str(body.get("topic", "")).strip()[:300], self._chosen(body), bool(body.get("private")))
        if self.path == "/api/local":
            threading.Thread(target=lambda: (providers.local.help(), providers.meaning.connect()), daemon=True).start()
            return self._send(200, {"ok": True})
        if self.path == "/api/stop":
            session = sessions.get(body.get("session"))
            if session:
                session.stop()
            return self._send(200, {"ok": bool(session)})
        if self.path == "/api/prepare":
            return self._prepare(str(body.get("topic", "")).strip(), self._chosen(body), bool(body.get("private")))
        if self.path == "/api/start":
            return self._start(str(body.get("id", "")), body.get("side"))
        if self.path == "/api/say":
            session, text = sessions.get(body.get("session")), str(body.get("text", "")).strip()[:600]
            if not session or not text:
                return self._send(400, {"error": "This debate is no longer open. Start it again."})
            return self._events(self._with_usage(session.say(text)))
        if self.path == "/api/check":
            session = sessions.get(body.get("session"))
            return self._send(200, session.look_up(body.get("turn")) if session else {"text": None, "note": None})
        if self.path == "/api/close":
            session = sessions.pop(body.get("session"), None)
            if not session:
                return self._send(400, {"error": "This debate is no longer open. Start it again."})
            return self._send(200, session.close())
        self._send(404, {"error": "Not found"})

    @staticmethod
    def _with_usage(events):
        yield from events
        yield {"type": "usage", "usage": usage()}
        threading.Thread(target=providers.refresh, daemon=True).start()  # nobody waits for this

    @staticmethod
    def _chosen(body):
        """The read documents this request names, as {id: document}."""
        wanted = body.get("docs")
        return {i: documents[i] for i in (wanted if isinstance(wanted, list) else [])[:10] if isinstance(i, str) and i in documents}

    def _document(self, name, data):
        try:
            raw = base64.b64decode(data or "", validate=True)
            read = docs.read_document(name, raw)
        except (binascii.Error, TypeError, ValueError):
            return self._send(400, {"error": "The file did not arrive in one piece. Try again."})
        except docs.DocumentError as e:
            return self._send(400, {"error": str(e)})
        key = hashlib.sha256(raw).hexdigest()[:16]
        documents[key] = read
        self._send(200, {"id": key, "name": read["name"], "pages": len(read["pages"]), "words": sum(len(p.split()) for p in read["pages"])})

    def _understand(self, typed, chosen, private):
        if not typed and not chosen:
            return self._send(400, {"error": "Type a topic or add a document."})
        refused = typed and ethics.topic_problem(typed)
        if refused:
            return self._send(400, {"error": refused})
        providers.refresh()
        out = docs.understand(providers, typed, list(chosen.values()), private and bool(chosen))
        out["topics"] = [t for t in out["topics"] if not ethics.topic_problem(t)]
        self._send(200, out)

    def _prepare(self, topic, chosen, private):
        refused = ethics.topic_problem(topic)
        if refused:
            return self._send(400, {"error": refused})
        if not 8 <= len(topic) <= 160 or not slug(topic):
            return self._send(400, {"error": "Write the topic as a question of 8 to 160 characters."})
        mark = "-" + hashlib.sha256(" ".join(sorted(chosen)).encode()).hexdigest()[:8] if chosen else ""  # the same topic with other documents is another debate
        path = TOPICS / (slug(topic)[:80 - len(mark)].strip("-") + mark + ".json")

        def work():
            pack = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
            if pack.get("version", 0) >= VERSION and not pack.get("upgraded"):  # already prepared, so it costs nothing
                yield {"type": "ready", "id": path.stem, "topic": topic, "for": pack["for"], "against": pack["against"]}
                return
            if not preparing.acquire(blocking=False):
                yield {"type": "error", "text": "Another topic is being prepared. Wait for it to finish."}
                return
            try:
                providers.refresh()
                if not chosen and (providers.problems["search"] or limits.left("search") < 10):
                    yield {"type": "error", "text": providers.problems["search"] or "The free web searches are used up. Add your own documents, or debate a saved topic."}
                    return
                hidden = private and bool(chosen)
                if not providers.can_write(hidden) and providers.local.lock.locked():
                    yield {"type": "progress", "text": "Waiting for the AI on this computer to start. This takes a minute or two."}
                    providers.local.settle(240)
                if not providers.can_write(hidden) and not chosen and not clear(topic):  # said before any search is spent
                    yield {"type": "error", "text": "This topic needs an AI to sort the evidence, and none is available now. Switch on the AI on this computer, or try again after the online limit resets at 05:30 India time. No searches were used."}
                    return
                if not providers.can_write(hidden):
                    yield {"type": "progress", "text": "No AI is available now, so our own code will sort the evidence. It keeps only what is clearly worded."}
                import queue
                messages = queue.Queue()

                def job():
                    try:
                        pack = prepare(providers, topic, lambda t: messages.put({"type": "progress", "text": t}),
                                       list(chosen.values()), private and bool(chosen))
                        save(path, pack)
                        messages.put({"type": "ready", "id": path.stem, "topic": topic, "for": pack["for"], "against": pack["against"]})
                    except (ProviderError, LimitReached) as e:
                        messages.put({"type": "error", "text": str(e)})
                    except Exception as e:  # never leave the page waiting
                        print("Preparing failed:", repr(e), file=sys.stderr)
                        messages.put({"type": "error", "text": "Something went wrong while preparing the topic."})

                threading.Thread(target=job, daemon=True).start()
                while True:
                    message = messages.get()
                    yield message
                    if message["type"] != "progress":
                        return
            finally:
                preparing.release()

        self._events(self._with_usage(work()))

    def _start(self, topic_id, side):
        path = TOPICS / (slug(topic_id) + ".json")
        if side not in ("for", "against") or not path.exists():
            return self._send(400, {"error": "Choose a topic and a side."})
        if not providers.local.ready or not providers.meaning.ready:  # Ollama may have been started or given a model since
            threading.Thread(target=connect, daemon=True).start()
        pack = json.loads(path.read_text(encoding="utf-8"))
        if pack.get("version", 0) < VERSION:
            pack = {**upgrade(pack, providers.meaning if providers.meaning.ready else None), "version": VERSION, "upgraded": True}
            save(path, pack)
        session = Session(providers, pack, side)
        lines, cards = session.open()
        if not session.engine.answers and providers.ready("ai") and not session.private:
            write_answers(path, pack, session)
        if len(sessions) > 50:
            sessions.pop(next(iter(sessions)))
        key = secrets.token_urlsafe(12)
        sessions[key] = session
        count = {s: sum(c["stance"] == s for c in session.pack["cards"]) for s in ("for", "against")}
        notes = ethics.cautions(session.pack["topic"])
        if min(count.values()) < 3 or max(count.values()) > 3 * min(count.values()):
            notes.append(f"The evidence is uneven: {count['for']} points for and {count['against']} against. The thinner side may be weaker, or the search may have missed it.")
        self._send(200, {"session": key, "notes": notes, "lines": lines, "say": [speakable(line) for line in lines], "cards": cards, "ideas": session.ideas(), "topic": session.pack["topic"],
                         "ai_position": session.engine.position, "your_position": session.pack[side]})


class Server(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = os.name != "nt"  # on Windows this would let an old copy keep answering on the same port


if __name__ == "__main__":
    try:
        server = Server(("127.0.0.1", PORT), Handler)
    except OSError:
        sys.exit("The app is already running in another window. Close that window, then start this one again.")
    threading.Thread(target=providers.sync_usage, daemon=True).start()
    threading.Thread(target=connect, daemon=True).start()
    print(f"Debate app is running at http://localhost:{PORT}  (press Ctrl+C to stop)")
    if "--no-browser" not in sys.argv:
        webbrowser.open(f"http://localhost:{PORT}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
