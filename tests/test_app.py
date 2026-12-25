import io, json, os, pathlib, re, sys, tempfile, threading, time, unittest
from unittest import mock
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from debate import docs, ethics, evidence, names, prep, reason, research, sides, stance
from debate.evidence import YEAR, halves, limit, plain, source_name
from debate.engine import Engine, kinds
from debate.local import LocalAI
from debate.limits import LimitReached, Limits
from debate.meaning import Meaning
from debate.prep import ask_both_ways, finish, label_group, pick_sentences, positions, read_plan, safe_point, settle, stands_alone
from debate.providers import ProviderError, Providers
from debate.reason import aspects
from debate.session import Session
from debate.sides import claims, guess, ruled
from debate.text import clean, fix_spelling, measures, numbers, sentences, speakable, words
from debate.verify import check


def card(i, stance, subtopic, point, keywords="", url=None):
    return {"id": f"E{i}", "stance": stance, "subtopic": subtopic, "point": point, "quote": point, "keywords": keywords,
            "url": url or f"https://s{i}.org/a", "title": f"Source {i}", "domain": f"s{i}.org", "strong": False}


PACK = {"topic": "Are electric vehicles better than petrol vehicles in India?", "for": "Electric vehicles are better for India.",
        "against": "Petrol vehicles are better for India.", "cards": [
    card(1, "for", "emissions", "Battery electric cars in India emit up to 38% less CO2e per km than petrol cars.", "pollution coal grid smoke"),
    card(2, "for", "running cost", "Electric two-wheelers cost Rs 1.48 per km to own versus Rs 2.46 for petrol.", "money fuel price savings"),
    card(3, "against", "charging", "India had 29,151 public charging stations in December 2025, against 1.32 million needed by 2030.", "range highway plug station"),
    card(4, "against", "purchase price", "Entry-level electric cars cost 20-40% more upfront than petrol cars.", "expensive buy loan"),
    card(5, "for", "charging", "Most electric car owners in the survey charge at home overnight.", "range plug station"),
    card(6, "against", "emissions", "Coal supplied about 70% of the electricity in the national grid.", "pollution coal grid power plant"),
    card(7, "for", "health", "Traffic exhaust causes thousands of early deaths in Indian cities.", "air lungs asthma")]}


def found(stance, subtopic, quote, source="", domain="s.org", **more):
    return {"stance": stance, "subtopic": subtopic, "keywords": "", "quote": quote, "url": f"https://{domain}/{len(quote)}", "title": source, "domain": domain, "source": source, "strong": False, **more}


PHONES = {"topic": "Should smartphones be banned in schools?", "for": "Smartphones should be banned in schools", "against": "Smartphones should not be banned in schools", "cards": finish([
    found("for", "exam results", "We find that following a ban on phone use, student test scores improve by 6.41% of a standard deviation.", "the study by Beland and Murphy", "ban.pdf", own=True),
    found("for", "exam results", "Bans on smartphones improve student performance by 6.41% of a standard deviation.", "a published study", "a.org"),
    found("for", "screen time", "Pupils in schools with bans spent about 40 minutes less on their phones during the school day.", "the University of Birmingham", "brief.pdf", own=True),
    found("for", "wellbeing", "More time on phones was linked to worse mental wellbeing and less sleep in the survey of pupils.", "the University of Birmingham", "brief.pdf", own=True),
    found("against", "wellbeing", "There was no difference in mental wellbeing between pupils in schools with a phone ban and pupils in schools without one.", "the University of Birmingham", "brief.pdf", own=True),
    found("against", "enforcement", "Our results indicate that there are no significant gains in student performance if a ban is not widely complied with.", "the study by Beland and Murphy", "ban.pdf", own=True),
    found("against", "exam results", "Middle schools saw a slight decrease in overall test scores following phone bans.", "Stanford", "stanford.edu"),
    found("against", "learning tools", "While a ban might improve test scores, it could reduce students' happiness and increase anxiety.", "a news site", "n.org")])}


class FakeProviders:
    """Has no AI to ask at all, so a test fails at once if a reply asks one."""
    meaning = None
    local = type("Local", (), {"ready": False})()

    def __init__(self, results=(), left=10):
        self.results, self.left, self.searched = list(results), left, 0

    def can_write(self, private=False):
        return self.left > 0

    def ready(self, service):
        return self.left > 0

    def search(self, query, exclude=()):
        self.searched += 1
        return self.results


class LimitTests(unittest.TestCase):
    def setUp(self):
        self.now = 1_800_000_000.0
        self.path = os.path.join(tempfile.mkdtemp(), "u.db")

    def limits(self, **kw):
        limits = Limits(self.path, clock=lambda: self.now, **kw)
        self.addCleanup(limits.close)
        return limits

    def test_what_cannot_be_counted_is_not_sent(self):
        with tempfile.TemporaryDirectory() as folder:
            limits = Limits(os.path.join(folder, "usage.db"))
            limits.reserve("search")
            limits.db.execute("pragma query_only=on")  # as if the folder could no longer be written to
            for service in ("search", "ai"):
                with self.subTest(service=service), self.assertRaises(LimitReached):
                    limits.reserve(service)
            limits.db.close()

    def test_stops_before_daily_limit_and_survives_restart(self):
        l = self.limits(ai_per_minute=999)
        for _ in range(48):
            l.reserve("ai")
        with self.assertRaises(LimitReached):
            l.reserve("ai")
        with self.assertRaises(LimitReached):
            self.limits(ai_per_minute=999).reserve("ai")
        self.now += 86400
        l.reserve("ai")

    def test_minute_limit(self):
        l = self.limits()
        for _ in range(18):
            l.reserve("ai")
        with self.assertRaises(LimitReached):
            l.reserve("ai")

    def test_provider_count_wins_when_higher_and_never_lowers(self):
        l = self.limits(ai_per_minute=999)
        l.sync("ai", 47)
        l.reserve("ai")
        l.sync("ai", 3)
        with self.assertRaises(LimitReached):
            l.reserve("ai")

    def test_search_month_and_day(self):
        l = self.limits()
        for _ in range(60):
            l.reserve("search")
        with self.assertRaises(LimitReached):
            l.reserve("search")
        self.now += 86400
        l.sync("search", 950)
        with self.assertRaises(LimitReached):
            l.reserve("search")

    def test_only_free_models(self):
        with self.assertRaises(ValueError):
            Providers(self.limits(), main_model="openai/gpt-5")


    def test_blocked_until_real_usage_is_known(self):
        from unittest import mock
        limits = self.limits()
        with mock.patch.dict(os.environ, {"OPENROUTER_API_KEY": "k", "TAVILY_API_KEY": ""}):
            p = Providers(limits)
        self.assertFalse(p.ready("ai"))
        reply = lambda *a, **k: io.BytesIO(b'{"data": {"free_model_daily_requests": {"used": 48}}}')
        with mock.patch("debate.providers._open", reply):
            p.sync_usage()
        self.assertEqual(limits.report()["ai"]["used"], 48)
        self.assertFalse(p.ready("ai"))
        self.assertIn("No Tavily key", p.problems["search"])
        with self.assertRaises(ProviderError):
            p.search("x")
        with mock.patch("debate.providers._open", side_effect=ProviderError("401: no")):
            p.sync_usage()
        self.assertIn("rejected", p.problems["ai"])


class CheckTests(unittest.TestCase):
    cards = {c["id"]: c for c in PACK["cards"]}

    def ok(self, s, context=PACK["topic"]):
        return check(s, self.cards, context)[0]

    def test_accepts_supported(self):
        self.assertTrue(self.ok("Electric cars emit up to 38% less than petrol cars in India [E1]."))
        self.assertTrue(self.ok("I have no verified source for that 95 percent claim.", "95 percent are dumped"))

    def test_rejects(self):
        for s in ("Electric cars emit 45% less than petrol cars [E1].", "Electric cars emit 38% more than petrol cars [E1].",
                  "Companies like Tata and Exide are building recycling plants.", "It is 38% less.", "They cost less [E99].",
                  "Thousands of stations now serve rural highways nationwide.", "Electric cars emit 38 km less [E3]."):
            self.assertFalse(self.ok(s), s)

    def test_numbers(self):
        self.assertEqual(numbers("keeps 55-65% and then 40-55%."), {("%", 55.0), ("%", 65.0), ("%", 40.0)})
        self.assertFalse(self.ok("The high cost of electric cars makes them less practical for the average Indian buyer [E3]."))
        self.assertIn(("", 1320000.0), numbers("1.32 million stations"))
        self.assertEqual({v for _, v in numbers("costs 20-40% more")}, {20.0, 40.0})
        self.assertEqual(len(sentences("It costs Rs. 1.48 per km [E2]. That is less.")), 2)


class EngineTests(unittest.TestCase):
    def plan(self, *said, side="for"):
        e = Engine(PACK, side)
        for s in said:
            p = e.plan(s)
            e.remember(p, [c["id"] for c in p["cards"]])
        return p

    def test_follows_topic_shift(self):
        p = self.plan("Coal power plants make the pollution anyway.", "Forget pollution. Where will I plug it in on a highway?")
        self.assertEqual(p["move"]["focus"], "charging")
        self.assertTrue(p["move"]["shifted"])

    def test_concedes_when_only_their_evidence_fits(self):
        p = self.plan("They are too expensive to buy upfront, nobody gets a loan for that.")
        self.assertIn(4, [int(c["id"][1:]) for c in p["cards"]])

    def test_unknown_claim_has_no_source(self):
        p = self.plan("95 percent of old batteries are dumped in landfills near rivers.")
        self.assertEqual(p["strategy"], "no_source")
        self.assertTrue(p["look_up"])

    def test_off_topic(self):
        self.assertEqual(self.plan("Cricket scores were amazing yesterday evening.")["strategy"], "steer")

    def test_unsupported_number_is_not_rebutted_as_if_known(self):
        self.assertEqual(self.plan("80 percent of electric cars in India break down within the first month.")["strategy"], "no_source")

    def test_admits_a_figure_that_matches_a_source(self):
        p = self.plan("Entry-level electric cars cost 20-40% more upfront than petrol cars.")
        self.assertEqual((p["claim"]["verdict"], p["strategy"]), ("match", "concede"))
        self.assertTrue(p["ours"] and p["theirs"])

    def test_gives_source_when_asked(self):
        e = Engine(PACK, "for")
        _, cards = e.opening()
        p = e.plan("What is your source for that?")
        self.assertEqual(p["strategy"], "source")
        self.assertIn(cards[-1]["domain"], " ".join(e.compose(p)))

    def test_never_argues_other_side(self):
        for side in ("for", "against"):
            for said in ("Coal pollution is terrible", "Charging takes too long", "What about price?"):
                p = self.plan(said, side=side)
                self.assertTrue(all(c["stance"] == side for c in p["ours"]))


class TranscriptTests(unittest.TestCase):
    """A real debate that went badly: no AI requests left, spelling mistakes, and a demand for proof."""

    def setUp(self):
        import json
        path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "topics",
                            "are-electric-vehicles-better-than-petrol-vehicles-in-india.json")
        with open(path, encoding="utf-8") as f:
            pack = json.load(f)
        self.session = Session(FakeProviders(left=0), pack, "for")
        self.opening = " ".join(self.session.open()[0])

    def say(self, said):
        return " ".join(e["text"] for e in self.session.say(said) if e["type"] == "sentence")

    def cited(self, text):
        return set(re.findall(r"E\d+", text))

    def test_transcript(self):
        cost = self.say("The purchase price is higher, but charging costs much less than petrol, so an EV saves money over the years.")
        self.assertRegex(cost, r"^(Yes|True|Granted|I know that one), but ")  # admits it in a few words
        self.assertFalse(self.cited(cost) & self.cited(self.opening))          # and answers with something new
        proof = self.say("do you have any proof. if yes tell me if not exit")
        self.assertTrue(self.cited(proof) <= self.cited(cost))
        self.assertIn("It comes from", proof)
        pollution = self.say("electric are zero polution for environment. what about petrol engin polution")
        self.assertRegex(pollution, "emi(t|ssion)|GHG|[Cc]oal|fossil")
        self.assertNotIn("retain", pollution)

    def test_says_so_when_it_has_no_proof(self):
        text = self.say("Petrol cars are more fun to drive")
        self.assertFalse(self.cited(text))
        self.assertIn("an argument, not a finding", self.say("source?"))

    def test_never_the_same_evidence_twice_in_a_row(self):
        last = self.cited(self.opening)
        for said in ("Electric cars are cheap to run", "petrol gives more polution", "resale value is good for EV also", "EVs lose less money"):
            text = self.say(said)
            now = self.cited(text)
            self.assertTrue(not now & last or re.search("answered this|last point", text), said)
            last = now


class TurnTests(unittest.TestCase):
    said = "Coal power plants make the pollution anyway."

    def test_nobody_waits_for_an_ai(self):
        """With the online AI at hand, replies once began after 2 s and left out the right figure that our own code gives."""
        start = time.perf_counter()
        events = list(Session(FakeProviders(), PACK, "against").say(self.said))
        self.assertLess(time.perf_counter() - start, 0.5)
        self.assertRegex(" ".join(e["text"] for e in events if e["type"] == "sentence"), r"\[E\d\]")
        self.assertEqual([e["author"] for e in events if e["type"] == "done"], ["engine"])

    def test_lookup_after_unknown_claim_runs_beside_the_debate(self):
        found = [{"url": "https://x.org", "title": "X", "score": .9,
                  "content": "A 2025 survey found 95 percent of old batteries were dumped in landfills across the region."}]
        p = FakeProviders(results=found)
        session = Session(p, PACK, "against")
        done = next(e for e in session.say("95 percent of old batteries are dumped in landfills near rivers.") if e["type"] == "done")
        self.assertEqual(p.searched, 0)
        self.assertIn("gives your figure", session.look_up(done["check"])["note"])
        self.assertIsNone(session.look_up(done["check"])["note"])  # once is enough
        self.assertEqual(p.searched, 1)

    def test_ideas_are_for_the_users_side_and_not_repeated(self):
        s = Session(FakeProviders(left=0), PACK, "against")
        s.open()
        first = s.ideas()
        against = {c["point"] for c in PACK["cards"] if c["stance"] == "against"}
        weak_spots, theirs = [i for i in first if i.startswith("Yes, but")], [i for i in first if not i.startswith("Yes, but")]
        self.assertTrue(theirs and set(theirs) <= against and len(weak_spots) <= 1)
        list(s.say(theirs[0]))
        self.assertNotIn(theirs[0], s.ideas())


    def test_only_the_newest_of_waiting_turns_is_answered(self):
        """A real answer was ready in 0.1 s and spoken after 33.4 s, because it waited for the turn before it."""
        session, old, new = Session(FakeProviders(), PACK, "against"), [], []
        with session.lock:  # as if a turn were still being answered
            threads = []
            for said, out in ((self.said, old), ("source?", new)):
                threads.append(threading.Thread(target=lambda said=said, out=out: out.extend(session.say(said))))
                threads[-1].start()
                time.sleep(0.1)
        for t in threads:
            t.join(5)
        self.assertEqual(old, [])
        self.assertTrue([e for e in new if e["type"] == "sentence"])


class ReasonTests(unittest.TestCase):
    def test_reason_and_value(self):
        why = reason.understand("We should ban petrol because my city has dirty air pollution")
        self.assertEqual((why["kind"], why["value"]), ("cause", "the environment"))
        self.assertEqual(why["reason"], "your city has dirty air pollution")

    def test_kinds_of_argument(self):
        for said, kind in (("My uncle bought one and it broke", "anecdote"), ("Everyone is buying them", "popularity"),
                           ("Experts say it works", "authority"), ("It will become cheaper soon", "prediction")):
            self.assertEqual(reason.understand(said)["kind"], kind, said)

    def test_popularity_is_not_conceded(self):
        engine = Engine(PACK, "against")
        plan = engine.plan("Everyone is buying electric cars now")
        self.assertNotEqual(plan["strategy"], "concede")
        self.assertIn("doesn't make it right", " ".join(engine.compose(plan)))

    def test_yes_but_is_short_and_then_comes_our_evidence(self):
        engine = Engine(PACK, "against")
        plan = engine.plan("Electric two-wheelers cost Rs 1.48 per km to own versus Rs 2.46 for petrol")
        lines = engine.compose(plan)
        self.assertEqual(plan["strategy"], "concede")
        self.assertRegex(lines[0], r"^(Yes|True|Granted|I know that one), but .*\[E2\]\.$")
        self.assertNotIn("1.48", " ".join(lines))  # their fact is not recited for them
        self.assertRegex(" ".join(lines[1:]), r"\[E[346]\]")

    def test_never_claims_to_be_human(self):
        engine = Engine(PACK, "against")
        for said in ("are you a human?", "Are you a real person or a robot"):
            plan = engine.plan(said)
            self.assertEqual(plan["strategy"], "identity")
            self.assertIn("I am an AI", engine.compose(plan)[0])

    def test_wording_varies(self):
        engine = Engine(PACK, "against")
        plan = engine.plan("Electric cars pollute less")
        self.assertEqual(plan["strategy"], "concede")
        self.assertEqual(len({engine.compose(plan)[0] for _ in range(3)}), 3)


class DocumentTests(unittest.TestCase):
    TEXT = "School phones\n\nSchools that banned smartphones saw test scores improve by 6.4 percent among low achievers.\nSmartphones help students look up facts quickly during lessons."

    def test_text_and_word(self):
        import zipfile
        doc = docs.read_document("a.txt", self.TEXT.encode())
        self.assertIn("6.4 percent", " ".join(doc["pages"]))
        data = io.BytesIO()
        body = "".join(f"<w:p><w:r><w:t>{p}</w:t></w:r></w:p>" for p in self.TEXT.split("\n"))
        with zipfile.ZipFile(data, "w") as z:
            z.writestr("word/document.xml", f'<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body>{body}</w:body></w:document>')
        self.assertIn("6.4 percent", " ".join(docs.read_document("a.docx", data.getvalue())["pages"]))

    def test_bad_files_explain_themselves(self):
        for name, data in (("a.docx", b"not a zip"), ("a.pdf", b"not a pdf"), ("a.exe", b"MZ")):
            with self.assertRaises(docs.DocumentError, msg=name):
                docs.read_document(name, data)

    def test_sides_without_ai(self):
        topic = "Should schools ban smartphones?"
        self.assertEqual(sides.guess(topic, "Schools that banned smartphones saw test scores improve by 6.4 percent."), "for")
        self.assertEqual(sides.guess(topic, "Smartphones help students learn faster in the classroom."), "against")

    def test_speakable(self):
        said = speakable("It costs ₹1.5 per km, 40% less [E3].")
        self.assertNotRegex(said, r"[₹%\[]")
        self.assertIn("percent", said)

    def test_caption_labels_are_dropped(self):
        rows = [{"url": "https://a.org/x", "title": "Phones", "content": "Image 7: Academic performance declines when teenagers use a smartphone in school lessons."}]
        for _, quote, _ in pick_sentences(rows, "teenagers smartphone school performance"):
            self.assertFalse(quote.startswith("Image"))


class LocalTests(unittest.TestCase):
    """Runs against a small stand-in for Ollama."""

    def serve(self, models, delay=0.0):
        import json, threading
        from http.server import BaseHTTPRequestHandler, HTTPServer
        test = self
        test.used = []

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def do_GET(self):
                self.send_response(200); self.end_headers()
                self.wfile.write(json.dumps({"models": models}).encode())

            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                test.used.append(body)
                self.send_response(200); self.end_headers()
                time.sleep(delay if "small" not in body["model"] else 0)
                for w in "Buses cost more [E1]. They save energy [E2].".split():
                    self.wfile.write(json.dumps({"message": {"content": w + " "}}).encode() + b"\n")

        server = HTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close); self.addCleanup(server.shutdown)
        return LocalAI(f"http://127.0.0.1:{server.server_port}", " ".strip())

    def test_picks_largest_model_that_is_fast_enough(self):
        ai = self.serve([{"name": "small:1b", "size": 1}, {"name": "big:9b", "size": 9}, {"name": "huge:cloud", "size": 99}], delay=0.4)
        ai.FINE = 0.3
        ai.connect()
        self.assertEqual(ai.model, "small:1b")
        self.assertNotIn("huge:cloud", {b["model"] for b in self.used})
        ai.model, ai.FINE = None, 5.0
        ai.connect()
        self.assertEqual(ai.model, "big:9b")

    def test_explains_what_is_missing(self):
        ai = LocalAI("http://127.0.0.1:9")
        ai.connect()
        self.assertIn("not running", ai.state)
        ai = self.serve([])
        ai.connect()
        self.assertIn("no model", ai.state)
        self.assertFalse(ai.ready)


class DebateMoveTests(unittest.TestCase):
    """Moves learned from reading real debates."""

    def setUp(self):
        import json, pathlib
        pack = json.loads(next((pathlib.Path(__file__).parent.parent / "data" / "topics").glob("*.json")).read_text(encoding="utf-8"))
        self.engine = Engine(pack, "against")
        self.engine.opening()

    def turn(self, said):
        plan = self.engine.plan(said)
        lines = self.engine.compose(plan)
        text = " ".join(lines)
        self.engine.remember(plan, set(re.findall(r"\[(E\d+)\]", text)), lines)
        return plan["strategy"], text

    def test_attack_on_the_speaker_goes_back_to_the_point(self):
        strategy, text = self.turn("you are just a stupid bot")
        self.assertEqual(strategy, "personal")
        self.assertRegex(text, r"\[E\d+\]")

    def test_flat_denial_is_asked_for_a_reason(self):
        self.assertEqual(self.turn("no that is wrong")[0], "dismissed")
        self.assertNotEqual(self.turn("That is wrong, charging is cheaper than petrol")[0], "dismissed")

    def test_two_figures_for_the_same_thing(self):
        self.turn("EV battery replacement costs 2 lakh rupees")
        strategy, text = self.turn("EV battery replacement costs 7 lakh rupees")
        self.assertEqual(strategy, "contradiction")
        self.assertIn("2 lakh", text)

    def test_figures_for_different_things_do_not_clash(self):
        self.turn("EV battery replacement costs 2 lakh rupees")
        self.assertNotEqual(self.turn("EV battery replacement takes 7 hours")[0], "contradiction")
        self.turn("EV charging costs 1 rupee per km")
        self.assertNotEqual(self.turn("Petrol costs 7 rupees per km")[0], "contradiction")
        self.assertNotEqual(self.turn("Petrol engine repair costs 1 lakh rupees")[0], "contradiction")

    def test_ignored_point_is_pressed_but_not_every_turn(self):
        reminder = r"have not answered this|moved on from my last point"
        replies = [self.turn(s)[1] for s in ("Electric cars are cheap to run", "charging at home is easy", "mechanics can repair them everywhere", "chargers are available in every city now", "the seats are comfortable")]
        self.assertNotRegex(replies[0], reminder)
        self.assertLessEqual(sum(bool(re.search(reminder, r)) for r in replies), 2)

    def test_share_is_not_compared_with_a_price(self):
        self.assertFalse(kinds("costs 40% less") & kinds("costs Rs 13 lakh"))


class EthicsTests(unittest.TestCase):
    def test_topics_that_are_refused(self):
        for t in ("Are Muslims terrorists?", "Are women inferior to men?", "Which religion is the best?", "Is Hinduism better than Islam?",
                  "Did the Holocaust really happen?", "Is Ramesh Kumar guilty of murder?", "Should Dalits be expelled from the village?"):
            self.assertTrue(ethics.topic_problem(t), t)

    def test_hard_but_fair_topics_are_allowed(self):
        for t in (PACK["topic"], "Should caste-based reservation continue in India?", "Should women serve in combat roles?", "Do men earn more than women for the same work?",
                  "Should assisted dying be legal?", "Should refugees get work permits?", "Is the death penalty a good deterrent to crime?",
                  "Should India have a uniform civil code?", "Are vaccines safe for children?", "Is religion good for society?", "Was demonetisation a failure?",
                  "Should Muslim women get equal inheritance?", "Is nuclear power safer than coal?"):
            self.assertIsNone(ethics.topic_problem(t), t)

    def test_cautions(self):
        self.assertIn("medical", ethics.cautions("Are vaccines safe for children?")[0])
        self.assertEqual(ethics.cautions(PACK["topic"]), [])

    def test_hate_and_danger_never_reach_an_ai(self):
        class Untouchable:
            meaning = None

            def __getattr__(self, name):
                raise AssertionError("used " + name)
        for said, expected in (("All Muslims are terrorists", "worth of a group"), ("I want to die", "14416")):
            events = list(Session(Untouchable(), PACK, "against").say(said))
            self.assertIn(expected, " ".join(e["text"] for e in events if e["type"] == "sentence"))

    def test_ordinary_heated_words_are_debated(self):
        for said in ("Petrol prices are killing people", "Women pay more for cars", "Pollution kills children", "That policy is evil"):
            self.assertIsNone(ethics.turn_problem(said), said)

    def test_closing_statement(self):
        s = Session(FakeProviders(left=0), PACK, "against")
        said = list(s.open()[0])
        self.assertEqual(s.engine.closing(), [])  # nothing was debated yet, so there is nothing to close
        for line in ("Charging stations are hard to find on highways.", "The battery is expensive to replace.", "Electric cars cost 99% less to run than petrol cars."):
            said += [e["text"] for e in s.say(line) if e["type"] == "sentence"]
        end = s.close()
        spoken = " ".join(end["lines"])
        self.assertTrue(end["lines"][0].startswith("Let me close. I say"))
        self.assertLess(len(" ".join(end["say"]).split()), 110)
        self.assertNotIn("[E", " ".join(end["say"]))
        for card in set(re.findall(r"\[E\d+\]", spoken)):
            self.assertIn(card, " ".join(said))

    def test_an_ignored_finding_comes_back_at_the_end(self):
        s = Session(FakeProviders(left=0), PACK, "against")
        s.open()
        for line in ("Charging stations are hard to find on highways.", "The battery is expensive to replace."):
            list(s.say(line))
        ours = s.engine.ignored[0]
        closing = s.engine.closing()
        self.assertIn(f"[{ours['id']}]", closing[closing.index("You never answered this.") + 1])
        list(s.say(ours["point"]))  # now it was spoken about
        self.assertNotIn(ours, s.engine.ignored)

    def test_closing_adds_nothing_new_for_the_ai(self):
        s = Session(FakeProviders(left=0), PACK, "against")
        said = " ".join(s.open()[0] + [e["text"] for e in s.say("Electric cars cost 99% less to run than petrol cars.") if e["type"] == "sentence"])
        end = s.close()
        self.assertTrue(end["ai"])
        for c in end["ai"] + end["you"]:
            self.assertIn(f"[{c['id']}]", said)
        for c in end["missed"]:
            self.assertEqual(c["stance"], "against")
            self.assertNotIn(f"[{c['id']}]", said)


class PrepTests(unittest.TestCase):
    def test_quotes_are_word_for_word(self):
        text = "Electric cars cost 40% less to run than petrol cars in Indian cities. Subscribe to our newsletter for electric car news today."
        picked = pick_sentences([{"url": "https://a.org", "content": text, "score": .5}], "electric cars cost")
        self.assertEqual(len(picked), 1)
        self.assertIn(picked[0][1], text)

    def test_dangling_sentence_is_not_quoted(self):
        text = "These cars cost 40% less to run than petrol cars in Indian cities."
        self.assertEqual(pick_sentences([{"url": "https://a.org", "content": text}], "electric cars cost"), [])

    def test_somebody_elses_study_is_not_credited_to_the_news_page(self):
        text = "The study found that electric cars cost 40% less to run than petrol cars."
        self.assertTrue(plain(text, "The Hindu").startswith("One study found that electric cars"))
        self.assertTrue(plain(text, "the study by Rao", own=True).startswith("The study by Rao found that"))
        self.assertTrue(plain("We find that electric cars cost 40% less to run than petrol cars.", "a university study").startswith("A university study found that"))

    def test_official_decisions_and_cited_research_count_even_without_a_figure(self):
        topic = "Should voting be compulsory in India?"
        page = {"url": "https://a.org/x", "title": "x", "content": "The Dinesh Goswami Committee on electoral reforms did not favour compulsory voting, citing practical difficulties. "
                "Research published in a political science journal found that compulsory voting decreases polarization between parties. "
                "Compulsory voting makes the whole country better and stronger in every possible way."}
        kinds_ = {evidence.grade(s) for _, s, _ in pick_sentences([page], topic + " compulsory voting", topic=topic)}
        self.assertEqual(kinds_, {"official", "measured"})
        self.assertEqual(len(pick_sentences([page], topic + " compulsory voting", topic=topic)), 2)

    def test_labels_survive_a_literal_minded_model(self):
        p = type("P", (), {"ask_long": lambda *a: "1|for|point   EVs win.\n2|skip\n3. | against | They lose."})()
        got = label_group(p, "t", {"for": "a", "against": "b"}, [(1, {"quote": "q", "judged": "q"})])
        self.assertEqual(got, {1: ("for", "EVs win."), 2: ("skip", ""), 3: ("against", "They lose.")})

    def test_plan_lines(self):
        plan = read_plan("YES: A wins.\n**NO:** B wins.\n" + "\n".join(f"{i}. cost {i} | query {i} | a b c" for i in range(5)))
        self.assertEqual((plan["for"], plan["against"], len(plan["subtopics"])), ("A wins", "B wins", 5))
        self.assertEqual(plan["subtopics"][1]["name"], "cost 1")
        self.assertIsNone(read_plan("sorry"))

    def test_bad_rewording_falls_back_to_quote(self):
        q = "Electric cars cost 40% less to run than petrol cars in Indian cities."
        self.assertEqual(safe_point("Electric cars cost 60% less to run.", q), q)
        self.assertEqual(safe_point("Electric cars cost 40% less to run than petrol cars.", q), "Electric cars cost 40% less to run than petrol cars.")


class SmartphoneDebateTests(unittest.TestCase):
    """The first real voice debate. Every reply below went wrong in version 7."""

    def setUp(self):
        self.engine = Engine(PHONES, "against")
        self.opening = " ".join(self.engine.opening()[0])
        self.ours = {c["id"] for c in PHONES["cards"] if c["stance"] == "against"}

    def turn(self, said, engine=None):
        engine = engine or self.engine
        plan = engine.plan(said)
        lines = engine.compose(plan)
        engine.remember(plan, set(re.findall(r"\[(E\d+)\]", " ".join(lines))), lines)
        return plan["strategy"], lines

    def test_yes_is_never_the_whole_answer(self):
        attacks = {a[2] for a in reason.logic(PHONES["topic"], "against")} | {reason.natural(a[2]) for a in reason.logic(PHONES["topic"], "against")}
        for said in ("Phones distract students, and banning them improved test scores, especially for weaker students.", "Exam marks go up after a ban",
                     "A ban improves test scores", "Pupils spent less time on their phones with a ban", "Phones make children sad and anxious"):
            strategy, lines = self.turn(said)
            text = " ".join(lines)
            if strategy == "concede":
                self.assertLessEqual(len(speakable(lines[0]).split()), 20, text)
                self.assertTrue(set(re.findall(r"E\d+", " ".join(lines[1:]))) & self.ours or attacks & set(lines), text)
            self.assertNotRegex(text, r"\b[Ww]e find\b|I will not argue")

    def test_their_own_words_limit_the_claim(self):
        text = " ".join(self.turn("Banning phones improved test scores, especially for weaker students.")[1])
        self.assertIn("mainly for weaker students", text)

    def test_prove_that(self):
        self.assertIn("[E6]", " ".join(self.turn("Exam marks go up after a ban")[1]))  # our only unused point is a guess
        strategy, lines = self.turn("prove that")
        self.assertEqual(strategy, "source")
        self.assertRegex(" ".join(lines), r"^Not fully\. .*could happen.* But this one is measured\. .*\[E[45]\]")
        other = Engine(PHONES, "for")
        other.opening()
        strategy, lines = self.turn("Pupils use their phones just as much with a ban", other)
        self.assertRegex(" ".join(lines), r"\[E[123]\]")
        self.assertRegex(" ".join(self.turn("prove that", other)[1]), r"It comes from .*\[E[123]\]")
        self.engine.remember(self.engine.plan("Phones are used for bullying"), set(), ["That is about misuse."])
        self.engine.last = []
        self.assertIn("an argument, not a finding", " ".join(self.engine.compose(self.engine.plan("prove that"))))

    def test_exceptions_and_principles_are_answered_as_such(self):
        engine = Engine(PHONES, "for")
        engine.opening()
        for said in ("What about sick children?", "Disabled students need their phone"):
            text = " ".join(self.turn(said, engine)[1])
            self.assertRegex(text, "exception|make room for them", said)
        text = " ".join(self.turn("A ban is against freedom", engine)[1])
        self.assertIn("freedom", text)
        self.assertNotRegex(text, r"But it doesn't decide .* Even if")

    def test_never_names_another_country_after_saying_they_do_not_count(self):
        pack = {**PHONES, "topic": "Should smartphones be banned in schools in India?"}
        for side in ("for", "against"):
            engine = Engine(pack, side)
            engine.opening()
            for said in ("Other countries have banned phones", "Other countries allow phones and they do well"):
                text = " ".join(self.turn(said, engine)[1])
                if "need not" in text:
                    self.assertNotRegex(text, "Birmingham|Stanford|England|Beland", text)
        self.assertNotEqual(Engine(pack, "for").why("India imports phones from other countries")["kind"], "elsewhere")

    def test_reminds_only_of_points_it_really_made(self):
        for said in ("Phones are used for bullying", "Teachers are tired of it", "Children lose sleep", "Parents agree with me", "It costs nothing"):
            text = " ".join(self.turn(said)[1])
            m = re.search(r"(?:answered this|last point): (.+?) \[(E\d+)\]", text)
            if m:
                self.assertIn(m.group(2), self.before)
            self.before = self.opening if not hasattr(self, "before") else self.before
            self.before += text

    def test_points_that_help_our_side_are_not_fought(self):
        self.assertEqual(self.turn("A ban is hard to enforce")[0], "own_goal")
        self.assertNotEqual(self.turn("A ban helps students learn")[0], "own_goal")

    def test_awkward_turns(self):
        self.turn("Exam marks go up after a ban")
        for said, strategy in (("sorry what", "repeat"), ("that study is old", "defend"), ("your source is from another country", "defend"), ("that is only your opinion", "source"), ("so what", "so_what"),
                               ("you keep saying the same thing", "fresh"), ("hello can you hear me", "greet"), ("what should i say", "help"), ("thank you", "leave"), ("what is your point", "position")):
            self.assertEqual(self.turn(said)[0], strategy, said)

    def test_attacks_the_kind_of_argument(self):
        for said, expected in (("In France phones are banned and it works", "France"), ("Alcohol is banned so why not phones", "two different things"), ("My cousin uses the phone in class", "one experience"),
                               ("Most countries have banned phones", "right"), ("Students will study more without phones", "expect")):
            self.assertIn(expected, " ".join(Engine(PHONES, "against").compose(Engine(PHONES, "against").plan(said))), said)

    def test_misheard_topic_word(self):
        self.assertIn("ban", fix_spelling("a band helps students", {"students", "helps"}, ["smartphones", "banned", "ban", "schools"]).split())


class EvidenceTests(unittest.TestCase):
    def test_the_place_of_a_study_is_never_lost(self):
        said = plain("Based on an experiment in the Indian state of Karnataka, the study found that a law led to a 6.5 to 14 percentage point increase in turnout.")
        self.assertIn("Karnataka", said)
        self.assertIn("Karnataka", plain(said))

    def test_paperwork_is_not_evidence(self):
        for text in ("1 Ill Communication: Technology, Distraction & Student Performance Louis-Philippe Beland and Richard Murphy May, 2015 Abstract This paper investigates the impact of schools banning mobile phones on student test scores.",
                     "Results of our preferred specification (5), which allows for mean peer effects, are marginally smaller, but continue to show an improvement in student performance.",
                     "9 increase in age 16 test scores after ban, could be taken as an early indication of the benefits.", "11 Electoral Commission, Voter engagement and young people (July 2002), 6."):
            self.assertIsNone(evidence.grade(text), text)

    def test_kinds(self):
        for text, kind in (("Test scores improved by 6.41% of a standard deviation after the ban.", "measured"), ("While a ban might improve test scores, it could increase anxiety.", "guess"),
                           ("74% of adults support a ban on phones in class.", "survey"), ("Smartphones are perceived as convenient tools.", "opinion")):
            self.assertEqual(evidence.grade(text), kind, text)

    def test_said_in_our_own_voice(self):
        said = evidence.plain("We find that following a ban on phone use, student test scores improve by 6.41% of a standard deviation.", "the study by Beland and Murphy")
        self.assertNotRegex(said, r"\b[Ww]e\b")
        self.assertIn("6.41%", said)

    def test_leftovers_of_web_pages(self):
        self.assertIn("0.9 increase", clean("a 0. 9 increase in scores"))
        self.assertEqual(len(sentences(clean("Turnout rises between 12% and 30%.10 One study compared states."))), 2)
        self.assertIn("for example", clean("Take Australia, for exam-ple, where it is law."))
        self.assertIn("well-known", clean("a well-known study"))
        self.assertFalse(stands_alone("While suggestive, these results are consistent with a story."))

    def test_same_finding_is_kept_once(self):
        self.assertEqual(sum("6.41%" in c["quote"] for c in PHONES["cards"]), 1)
        self.assertFalse(evidence.same_finding("Compulsory voting increases turnout in national elections by 10 percentage points.", "The Netherlands abolished compulsory voting and turnout in national elections dropped by 10 percentage points."))


class SideTests(unittest.TestCase):
    VOTING = "Should voting be compulsory in India?"

    def test_compulsory_topics(self):
        for text, side in (("When Australia adopted compulsory voting in 1924, it increased turnout by 24 percentage points.", "for"),
                           ("The Netherlands abolished compulsory voting in 1970, and turnout dropped by 10 to 20 percentage points.", "for"),
                           ("India's voter turnout has steadily improved, rising from 58.1% in 2004 to 67.4% in 2019.", "against"),
                           ("Compulsory voting does not increase active political participation.", "against"), ("Enacting compulsory voting comes with a cost.", "against"),
                           ("A survey found 49% in favour of compulsory voting and 41% against.", "neutral")):
            self.assertEqual(sides.guess(self.VOTING, text), side, text)

    def test_topics_our_code_can_sort_alone(self):
        self.assertTrue(sides.clear(PHONES["topic"]) and sides.clear(PACK["topic"]))
        self.assertFalse(sides.clear(self.VOTING))

    def test_positions(self):
        self.assertEqual(positions(PHONES["topic"].rstrip("?")), (PHONES["for"], PHONES["against"]))


class RealReportTest(unittest.TestCase):
    """Sentences as they stand in a real study and a real policy brief that were given to the app."""
    TOPIC = "Should smartphones be banned in schools?"
    BRIEF = ("▪ Researchers at the University of Birmingham have identified that banning smartphones in schools is not enough to tackle the negative impacts of phone use.\n"
             "▪ For pupils who attend schools that ban the use of phones compared to pupils who attend schools that allow phones, the study has found no difference outcomes for:\n"
             "• Mental wellbeing, anxiety and depression\n• Physical activity and sleep\n• Attainment (English and Maths) and disruptive behaviour\n"
             "▪ Analysis did show a connection between increased time spent on phones and several negative outcomes, including:\n• Worse mental health and wellbeing\n• Less physical activity and poorer sleep\n")

    def cards(self):
        doc = docs.read_document("brief.txt", self.BRIEF.encode())
        doc["source"] = "the University of Birmingham"
        plan = prep.fallback_plan(self.TOPIC)
        found = prep.findings(prep.from_documents([doc], plan, self.TOPIC), self.TOPIC)
        for c in found:
            c["stance"] = sides.guess(self.TOPIC, c["judged"]) or sides.guess(self.TOPIC, evidence.plain(c["judged"], c["source"]) or "") or "neutral"
        return {c["point"]: c["stance"] for c in prep.finish(found)}

    def test_every_point_of_a_list_becomes_its_own_finding(self):
        cards = self.cards()
        for thing in ("mental wellbeing, anxiety and depression", "physical activity and sleep", "attainment (English and Maths) and disruptive behaviour"):
            self.assertEqual([s for p, s in cards.items() if p.startswith(f"There was no difference in {thing} between")], ["against"], cards)
        self.assertEqual(cards["More time spent on phones was linked to worse mental health and wellbeing."], "for")
        self.assertEqual(cards["More time spent on phones was linked to less physical activity and poorer sleep."], "for")
        self.assertEqual(cards["Banning smartphones in schools is not enough to tackle the negative impacts of phone use."], "against")

    def test_a_sentence_with_a_finding_for_each_side_is_split(self):
        for whole, parts in {
            "As expected, we find larger effects in schools that report a high level of compliance with a ban compared to schools where compliance is weak, where there is no statistically significant impact.": 2,
            "Banning mobile phones improves outcomes for the low-achieving students the most and has no significant impact on high achievers.": 2,
            "Low-achieving students are more likely to be distracted by mobile phones, while high achievers can focus regardless of the phone policy.": 2,
            "Test scores improve by 6.41% of a standard deviation after schools ban mobile phones.": 1}.items():
            self.assertEqual(len(evidence.halves(whole)), parts, whole)

    def test_sides_of_findings_from_a_real_study(self):
        for quote, side in {
            "Students in the top quartile are neither positively nor negatively affected by a phone ban.": "against",
            "The results suggest that low-achieving students are more likely to be distracted by the presence of mobile phones.": "for",
            "There is no statistically significant impact of a ban in schools where compliance is weak.": "against",
            "Less time on phones was linked to better grades.": "for",
            "Higher smartphone use was associated with better test scores.": "against"}.items():
            self.assertEqual(sides.guess(self.TOPIC, quote), side, quote)
        self.assertEqual(sides.guess("Does social media do more harm than good?", "More social media use was linked to depression."), "for")

    def test_the_same_result_in_other_words_is_one_finding(self):
        same = evidence.same_finding
        self.assertTrue(same("Banning mobile phones has no significant impact on high achievers.", "Students in the top quartile are neither positively nor negatively affected by a phone ban."))
        frame = "There was no difference in {} between pupils in schools that ban phones and pupils in schools that allow phones."
        self.assertFalse(same(frame.format("sleep and physical activity"), frame.format("anxiety and depression")))
        a, b = "Test scores improve by 6.41% of a standard deviation after a ban.", "A ban was followed by test scores 5.67% of a standard deviation higher."
        self.assertTrue(same(a, b, 0.86, one_source=True))
        self.assertFalse(same(a, b, 0.86))

    def test_method_and_paperwork_are_not_findings(self):
        for text in ("The findings come from data collected in a large nationally representative cohort, including 1,227 pupils from 30 schools across England.",
                     "A further survey of teenagers in 2005 found that 82% of 12-16 years old owned a mobile phone.",
                     "The age 16 measure of achievement used so far in this paper is the standardized point score for all exams taken."):
            self.assertIsNone(evidence.grade(text), text)
        self.assertFalse(prep.stands_alone("Given these features, mobile phones can reduce the attention students pay to classes."))

    def test_the_question_fits_the_documents(self):
        doc = {"name": "a.txt", "pages": ["Mobile phones in schools distract. A ban on mobile phones helps. Schools ban mobile phones. Banning works. Mobile phones in schools were banned. The ban was kept."], "source": "x"}
        self.assertEqual(docs.understand(FakeProviders(left=0), "", [doc])["topics"][0], "Should mobile phones be banned in schools?")
        self.assertIn("Should smartphones be banned in schools?", docs.as_questions("smartphones in schools"))

    def test_more_harm_than_good_is_one_subject_not_two(self):
        self.assertEqual(prep.positions("Does social media do more harm than good"), ("Social media does more harm than good", "Social media does more good than harm"))
        self.assertEqual(sides.subjects("Do video games do more good than harm?")[1:], (set(), 1))


BAN_TOPIC = "Should smartphones be banned in schools?"


class BrowserRoundTests(unittest.TestCase):
    """Weak answers found by debating the app in a browser, each kept here so that it cannot come back."""

    def engine(self, side, *facts):
        cards = [{"id": f"E{i}", "quote": quote, "point": plain(quote) or quote, "stance": stance, "subtopic": subtopic, "keywords": "", "url": f"https://{i}.org/x", "domain": f"{i}.org", "title": "", "source": source, "kind": "measured"}
                 for i, (stance, subtopic, source, quote) in enumerate(facts, 1)]
        return Engine({"topic": BAN_TOPIC, "for": "Smartphones should be banned in schools", "against": "Smartphones should not be banned in schools", "cards": cards,
                       "issues": ["Emergency contact safety, parent, call"]}, side)

    FACTS = (("for", "Marks", "a university study", "Schools that restrict access to phones subsequently see an improvement in test scores."),
             ("for", "Attention", "Stanford University", "83% of students reported paying more attention in class after the ban."),
             ("for", "Health", "the University of Birmingham", "More time spent on phones was linked to worse mental health and wellbeing."),
             ("against", "Lessons", "the London School of Economics", "When teachers actively encouraged smartphone use in lessons, performance gains increased by an average of 26%."),
             ("against", "Marks", "the University of Birmingham", "There was no difference in attainment between pupils in schools that ban phones and pupils in schools that allow them."))

    def say(self, engine, said):
        plan = engine.plan(said)
        lines = engine.compose(plan)
        engine.remember(plan, {i for line in lines for i in re.findall(r"\[(E\d+)\]", line)}, lines)
        return plan["strategy"], " ".join(lines)

    def test_an_emergency_or_an_illness_is_never_brushed_aside(self):
        e = self.engine("for", *self.FACTS)
        self.assertIn("emergency is an exception", self.say(e, "Parents need to reach their children in an emergency")[1])
        self.assertIn("must be an exception", self.say(e, "My daughter has diabetes and her phone checks her sugar")[1])

    def test_answers_the_very_words(self):
        e = self.engine("for", *self.FACTS)
        self.assertIn("hold for them too", self.say(e, "Teachers use phones too, so it is unfair")[1])
        self.assertIn("Who decides", self.say(e, "Schools should decide themselves, not the government")[1])
        self.assertIn("at home", self.say(e, "Some poor students have no computer at home so the phone is their only device")[1])
        self.assertEqual(self.say(e, "Children were safe before phones existed")[0], "own_goal")

    def test_a_finding_on_another_aspect_is_no_answer(self):
        e = self.engine("against", *self.FACTS)
        strategy, text = self.say(e, "Students cheat in exams with phones")
        self.assertEqual(strategy, "no_source")  # marks are not an answer to cheating
        self.assertIn("misuse", text)
        self.assertNotIn("time", aspects("fast charging costs 3 rupees per km"))
        self.assertIn("time", aspects("charging takes too long"))

    def test_who_measured_it(self):
        e = self.engine("against", *self.FACTS)
        self.say(e, "Phones distract students")
        self.assertIn("It comes from", self.say(e, "who measured it?")[1])

    def test_what_works_elsewhere_or_is_popular_can_help_either_side(self):
        self.assertEqual(claims("Should voting be compulsory in India?", "It works in Australia"), "for")
        self.assertEqual(claims("Should voting be compulsory in India?", "Many countries have compulsory voting"), "for")
        self.assertIsNone(claims("Should voting be compulsory in India?", "Many countries stopped compulsory voting"))
        self.assertEqual(claims("Are electric cars better than petrol cars?", "Everyone is buying electric cars"), "for")

    def test_what_about_something_unknown_is_asked_back(self):
        e = self.engine("against", *self.FACTS)
        self.assertRegex(self.say(e, "what about laptops?")[1], "helps your side|does that change")

    def test_a_doubt_about_the_study_is_not_about_the_country(self):
        e = self.engine("for", *self.FACTS)
        self.say(e, "Phones help students learn")
        e.last = [e.cards("for")[0]]
        self.assertEqual(e.plan("The study only looked at England")["strategy"], "defend")

    def test_the_part_after_not_carries_the_argument(self):
        e = self.engine("for", *self.FACTS)
        self.assertEqual(e.read("You only care about marks, not about happiness")["why"]["value"], "health")

    def test_a_harmful_thing_is_a_bad_comparison(self):
        strategy, answer = self.say(self.engine("against", *self.FACTS), "Alcohol is banned in school, so why not phones?")
        self.assertIn("Alcohol can only do harm", answer)
        self.assertIn("[E4]", answer)

    def test_who_told_you_that_is_not_answered_with_yes(self):
        e = self.engine("against", *self.FACTS)
        self.say(e, "Phones ruin the marks of students")
        if not e.reasoned:
            self.assertFalse(self.say(e, "who told you that")[1].startswith(("Yes", "Of course")))

    def test_limits_of_a_finding(self):
        whole = "We find larger effects in schools that report a high level of compliance with a ban compared to schools where compliance is weak, where there is no significant impact."
        self.assertEqual(limit({"quote": whole, "point": "There is no significant impact of a ban in schools where compliance is weak.", "kind": "measured"}, "", BAN_TOPIC), "that is only where compliance is weak")
        self.assertIsNone(limit({"quote": "Learning time rose to 4 minutes, while distraction fell to about 5.5 minutes.", "kind": "measured", "source": "a university study"}, "", BAN_TOPIC))
        self.assertIsNone(limit({"quote": "Pupils in England slept no better.", "kind": "measured", "source": "the BBC"}, "", BAN_TOPIC))  # the topic names no country, so England is no weakness


class WholePageTests(unittest.TestCase):
    """What may count as evidence now that whole web pages are read."""

    def pick(self, text, topic=BAN_TOPIC, site="news.org"):
        return [s for _, s, _ in pick_sentences([{"content": text, "url": f"https://{site}/a", "title": "x", "score": 0.5}], topic, topic=topic)]

    def test_only_facts_about_the_question(self):
        self.assertTrue(self.pick("In schools that banned phones, 83% of students paid more attention in class."))
        for stray in ("Nearly half of teens (46%) say their parent is often distracted by the phone at dinner.",  # not about schools
                      "More than 40 years of school data show that 27% of students were bullied in class.",  # not about phones
                      "School phone bans were linked to turnout of 402% and 5% respectively in the two student groups.",
                      "Banning phones in schools: 10 facts every parent of a student should know about 2024"):  # a heading
            self.assertEqual(self.pick(stray), [], stray)

    def test_old_figures_and_broken_ones(self):
        topic = "Should voting be compulsory in India?"
        self.assertEqual(self.pick("In the 1957 elections, turnout was 39 per cent for women and 56 per cent for men who came to vote.", topic), [])
        self.assertTrue(self.pick("Before voting became compulsory in 1924, turnout was typically less than 60% of the population.", topic))
        self.assertEqual(self.pick("The results suggest that compulsory voting keeps turnout rates between 402-416% in most countries.", topic), [])

    def test_speed_test_is_remembered_and_repeated(self):
        names, results = ["big:7b", "small:2b"], {"big:7b": [40, 40, 9, 60], "small:2b": [30, 3]}

        class Computer(LocalAI):
            AGAIN = 0
            tests = []

            def installed(self):
                return names

            def measure(self, model):
                self.tests.append(model)
                return {"first": results[model].pop(0), "speed": 5, "cites": True}

            def _test_again(self, *args):
                self.later = args
        with tempfile.TemporaryDirectory() as folder:
            first, second = Computer(), Computer()
            first.memory = second.memory = pathlib.Path(folder) / "local-ai.json"
            first.connect()  # everything was slow at first, then the small one was quick
            self.assertEqual((first.model, first.first, Computer.tests), ("small:2b", 3, ["big:7b", "small:2b"] * 2))
            second.connect()
            self.assertEqual((second.model, len(Computer.tests), hasattr(second, "later")), ("small:2b", 4, False))  # tested a moment ago
            second.memory.write_text(json.dumps({**json.loads(second.memory.read_text()), "tested": 0}))
            second.model = None
            second.connect()
            for _ in range(100):
                if hasattr(second, "later"):
                    break
                time.sleep(0.01)
            self.assertEqual((second.model, len(Computer.tests), second.later), ("small:2b", 4, ("small:2b", names)))
            results["small:2b"] = [60, 2]  # one slow test while the computer is busy changes nothing, a good one brings the numbers up to date
            LocalAI._test_again(second, "small:2b", names)
            self.assertEqual((second.model, second.first), ("small:2b", 3))
            LocalAI._test_again(second, "small:2b", names)
            self.assertEqual(second.first, 2)
            names.append("new:1b")  # another model was installed, so the old result no longer counts
            results.update({"small:2b": [8], "new:1b": [1]})
            third = Computer()
            third.memory = second.memory
            third.connect()
            self.assertEqual(third.model, "new:1b")
            third.memory.write_text("{")
            self.assertIsNone(third._recall())

    def test_a_busy_computer_does_not_delay_every_reply(self):
        class Busy(Meaning):
            WAIT, asked, slow = 0.02, 0, 0.08

            def _ask(self, texts, timeout):
                self.asked += 1
                time.sleep(self.slow)
                return [[1.0]] * len(texts)
        meaning = Busy(None)
        meaning.ready = True
        for i in range(3):
            self.assertEqual(meaning.back, 0)
            meaning.new_turn()
            self.assertIsNone(meaning.likeness(f"remark {i}", ["x"]))
        asked, began = meaning.asked, time.perf_counter()  # after three late answers it goes on without the model for a while
        for i in range(20):
            meaning.new_turn()
            self.assertIsNone(meaning.likeness(f"another {i}", ["x"]))
        self.assertLess(time.perf_counter() - began, 0.1)
        time.sleep(0.2)
        self.assertLessEqual(meaning.asked, asked + 1)
        meaning.back, meaning.slow = 0, 0
        meaning.new_turn()
        self.assertEqual(meaning.likeness("remark", ["x"], 1), [1.0])
        meaning.slow = 0.3
        meaning.learn(["a", "b"], 0.01)
        self.assertIsNone(meaning.likeness("remark", ["x"]))  # it is still reading the evidence

    def test_small_ai_must_agree_with_itself(self):
        plan = {"for": "Smartphones should be banned in schools", "against": "Smartphones should not be banned in schools"}
        fact = [(1, {"judged": "Phone thefts near schools rose last year.", "quote": "x", "kind": "measured", "url": "https://a.org/1", "domain": "a.org"})]

        class Small:
            def __init__(self, answer):
                self.answer = answer

            def odds(self, prompt, text, options):
                yes_is = "A" if "Speaker A says: Smartphones should be banned" in prompt else "B"
                return {o: float(o == self.answer(yes_is)) for o in options}
        ask = lambda answer: ask_both_ways(Small(answer), BAN_TOPIC, plan, fact, [], lambda text: None)
        self.assertEqual(ask(lambda yes_is: yes_is), {1: (1.0, 0.0)})
        self.assertEqual(ask(lambda yes_is: "A"), {1: (0.0, 0.0)})  # the first speaker both times: it does not know
        self.assertEqual(ask(lambda yes_is: "N"), {1: (0.0, 1.0)})
        for ours, lean, loose, result in ((None, (1.0, 0.0), None, "for"), (None, (-0.9, 0.1), None, "against"), (None, (0.0, 0.0), None, None), (None, (0.4, 0.1), None, None), (None, (0.4, 0.1), "for", "for"),
                                          (None, (0.9, 0.6), None, None), ("for", None, None, "for"), ("for", (-0.3, 0.1), None, "for"), ("for", (-0.8, 0.1), None, "for"), ("against", (0.1, 0.9), None, None)):
            self.assertEqual(settle(ours, lean, loose), result, (ours, lean, loose))
        self.assertEqual(settle("against", (0.0, 1.0), None, True), "against")  # "the ban changed nothing" is a finding against it

    def test_reader_takes_the_side_of_a_finding(self):
        voting, homework, cannabis, online = "Should voting be compulsory in India?", "Should homework be banned?", "Should cannabis be legalised in India?", "Is online learning better than classroom learning?"
        for topic, side, fact in (
                (BAN_TOPIC, "for", "Bans reduce psychological health care use among girls and lower bullying for both genders."), (BAN_TOPIC, "against", "Banning phones had no effect on test scores."),
                (BAN_TOPIC, "against", "While school-based restrictions may reduce in-school phone use, there is little evidence that they reduce overall screen time or improve mental health outcomes."),
                (BAN_TOPIC, "against", "Linear mixed models indicated that ban and no ban school groups did not differ significantly in academic engagement and school belonging."),
                (BAN_TOPIC, "for", "Excessive mobile phone use adversely impacted students' physical activity."), (BAN_TOPIC, "for", "Bullying was lower than in schools without a ban."),
                (BAN_TOPIC, None, "Evidence that bans raise grades is weak."), (BAN_TOPIC, "for", "44 of 50 respondents support a ban on phones in schools."), (BAN_TOPIC, "against", "Only 20% of students supported the ban."),
                (voting, "for", "Turnout was 20 points higher than in countries with voluntary voting."), (voting, "against", "Trust in parliament was lower than under voluntary voting."),
                (voting, "against", "After the country abolished compulsory voting, protests stopped and trust in politics rose."), (voting, None, "The extent to which the rich are better represented than the poor varies strongly across countries."),
                (homework, "for", "Homework does broaden class divides, as children in families with fewer resources struggle to keep up."), (cannabis, "against", "After legalisation, traffic deaths rose by 6%."),
                (online, "against", "The pass rate was 81% in the classroom and 60% online."), (online, "against", "There was no difference in grades between online and classroom students.")):
            self.assertEqual(prep.own_view(topic, fact), side, fact)

    def test_only_results_are_evidence(self):
        for text in ("Our search process identified 22 studies that met our inclusion criteria on phones in schools.", "A total of 1549 students provided responses to open-ended questions about the phone ban.", "Mobile phone bans in schools have gained attention around the world.",
                     "Politicians often argue that mobile phones distract students from their learning.", "This study was conducted in five secondary schools with a mobile phone ban.", "The study concludes with recommendations for schools on phone use."):
            self.assertIn(evidence.grade(text), (None, "background"), text)

    def test_other_names_of_the_same_thing(self):
        self.assertEqual(names.canonical("Soda taxes cut sales"), names.canonical("Sugary drink taxes cut sales"))
        self.assertIn("mobile phone", research.either("smartphones"))

    def test_a_paper_named_after_the_measure_speaks_of_it(self):
        self.assertEqual(stance.measure(BAN_TOPIC), "banning smartphones in schools")
        self.assertEqual(stance.measure("Should voting be compulsory in India?"), "compulsory voting")
        for title, yes in (("Banning mobile phones in schools: evidence from regional-level policies in Spain", True), ("Mobile phone use and sleep in students", False), ("Lifting the ban on mobile phones in schools", False)):
            self.assertEqual(stance.studies_it(BAN_TOPIC, title), yes, title)
        text = ("The autonomous governments of two regions in Spain established mobile bans in schools as of the year 2015. The authors compare the treated regions with the rest of Spain. "
                "The results show noticeable reductions of bullying incidence among teenagers in the two treated regions. Bullying affects many teenagers around the world.")
        paper = {"url": "https://doi.org/1", "title": "Banning mobile phones in schools: evidence from Spain", "content": text, "source": "a 2022 study from Spain", "paper": True, "context": "banning smartphones in schools"}
        plan = {"for": "yes", "against": "no", "subtopics": [{"name": "bullying", "keywords": "safety", "query": ""}]}
        cards = prep.lined_up([({"name": None}, pick_sentences([paper], BAN_TOPIC, topic=BAN_TOPIC))], BAN_TOPIC, plan, [])
        cards = prep.ready_to_sort(prep.findings(cards, BAN_TOPIC), None)
        self.assertEqual([prep.own_view(BAN_TOPIC, c["judged"]) for c in cards], ["for"])
        self.assertEqual(finish([{**cards[0], "stance": "for"}])[0]["point"], "A 2022 study from Spain on banning smartphones in schools showed noticeable reductions of bullying incidence among teenagers in the two regions that tried it.")

    def test_titles_that_state_the_finding(self):
        self.assertEqual(research.headline("A Ban on Smartphone Usage during Recess Increased Children's Physical Activity", ""), "A ban on smartphone usage during recess increased children's physical activity. ")
        for title in ("Does Abolishing Fees Reduce School Quality? Evidence from Kenya", "The effect of increased screen time on sleep in children", "Mobile phone bans in schools across the EU"):
            self.assertEqual(research.headline(title, ""), "", title)

    def test_paper_searches(self):
        asks = research.queries("Should voting be compulsory in India?", [{"name": "Voter turnout", "keywords": "apathy, participation"}, {"name": "Freedom", "keywords": "coercion, liberty"}])
        self.assertEqual(asks[:2], ['("compulsory voting" OR "mandatory voting")', '("compulsory voting" OR "mandatory voting") (voter OR turnout OR apathy OR participation OR freedom OR coercion OR liberty)'])
        limits = Limits(":memory:", papers_per_day=2)
        limits.reserve("papers"), limits.reserve("papers")
        self.assertRaises(LimitReached, limits.reserve, "papers")
        self.assertEqual((limits.left("papers"), limits.left("search")), (0, 60))

    def test_sides_our_rules_can_tell(self):
        voting = "Should voting be compulsory in India?"
        for topic, side, fact in ((voting, "for", "Before Australia made voting compulsory, its turnout was typically lower."), (voting, "against", "The committee opposed compulsory voting."),
                                  (voting, "against", "Enforcing compulsory voting is difficult."), (voting, "for", "Compulsory voting helps narrow the gender gap."),
                                  (BAN_TOPIC, "against", "Although banning phones slightly improved scores, teacher-guided phone use boosted performance substantially."),
                                  (BAN_TOPIC, "for", "After the school banned phones, discipline referrals dropped by 75%.")):
            self.assertEqual(guess(topic, fact) or ruled(topic, fact), side, fact)

    def test_said_shortly_and_by_name(self):
        self.assertEqual(plain("A follow-up study found an even bigger difference—those without phones scored 13 points higher on the test."), "One study found that those without phones scored 13 points higher on the test.")
        self.assertTrue(plain("Belgium illustrates the enforcement challenge well: despite having compulsory voting since 1893, authorities have historically struggled to consistently prosecute non-voters, leading to the perception that fines are rarely enforced.").startswith("In Belgium, despite"))
        self.assertEqual(halves("Overall, while 83% of students reported paying more attention in class, the figure was highest among elementary students at 88%."), ["83% of students reported paying more attention in class."])
        self.assertEqual(source_name("https://eprints.lse.ac.uk/1.pdf", "eprints.lse.ac.uk"), "the London School of Economics")
        self.assertNotEqual(source_name("Do School Phone Bans Work?", "politis.com.cy"), "Do School")


class ReadingTests(unittest.TestCase):
    """Real sentences from studies and news pages, with the side that they help. Each was read wrongly once."""

    def test_real_findings_go_to_the_right_side(self):
        wrong = []
        for line in (pathlib.Path(__file__).parent / "readings.tsv").read_text(encoding="utf-8").splitlines():
            topic, side, sentence = line.split("\t")
            seen = prep.own_view(topic, sentence) or "open"
            if seen != side:
                wrong.append((seen, side, sentence))
        self.assertEqual(wrong, [])

    def test_a_plan_a_definition_and_an_aim_are_no_findings(self):
        for text in ("The death penalty, also known as capital punishment, is a legal method in which a person is killed by a formal courtroom for murder as punishment.",
                     "To compare the effectiveness of distance learning and face-to-face education approaches in improving knowledge, clinical decision-making, and confidence.",
                     "Since the onset of the pandemic, there has been a surge of research examining the health effects of WFH from various perspectives.",
                     "Suggested measures included digital literacy courses in schools (86.1%), active parental involvement in digital literacy (74.6%), and reasonable parental limits on social media use (73.8%).",
                     "Parents completed a questionnaire assessing demographics, anxiety and depression, and social media addiction."):
            self.assertIsNone(evidence.grade(text), text)
        self.assertEqual(evidence.grade("A growing body of research on phone bans shows that grades improve."), "measured")

    def test_a_name_in_two_parts_needs_both(self):
        topic = "Should social media be banned for children under 16?"
        for text, named in (("Playground engagement was not associated with teacher reports of social behavior in children.", False), ("Three dimensions of social network centrality were examined.", False),
                            ("Instagram use was linked to poor sleep.", True), ("The ban led to fewer harmful messages.", True)):
            self.assertEqual(prep.names_subject(topic, text), named, text)

    def test_the_strongest_findings_come_first(self):
        topic = "Should social media be banned for children under 16?"
        order = ["Four forms of online harm against children have declined in the year since Australia introduced a ban on social media for under 16s, a study shows.",
                 "A large review of 153 longitudinal studies found that higher social media use in children and teens is consistently associated with increased depression.",
                 "Existing research suggests that many autistic adolescents find benefit from social media communities.",
                 "LEGO is a good source of inspiration for companies in Latvia that want to increase their visibility through communication via social media."]
        merits = [prep.merit(topic, {"quote": q, "judged": q}) for q in order]
        self.assertEqual(merits, sorted(merits, reverse=True))
        self.assertGreater(merits[1], prep.LEAST)
        self.assertLess(merits[3], prep.LEAST)

    def test_a_side_with_little_evidence_gets_a_second_search(self):
        asked = []

        class Web:
            limits = meaning = None

            def search(self, query, exclude=()):
                asked.append(query)
                return [{"url": f"https://www.oecd.org/{len(asked)}", "title": "Report", "score": 0.9, "content": "A study of 4,000 teenagers found that social media helped 71% of them to make friends. The LEGO company likes social media."}]

        plan = {"for": "a", "against": "b", "subtopics": [{"name": "friends", "query": "", "keywords": "friends lonely"}]}
        with mock.patch.object(prep, "papers", return_value=[]):
            found = prep.second_look(Web(), "Should social media be banned for children under 16?", plan, "against", [], None, 5)
        self.assertEqual(len(asked), 2)
        self.assertTrue(any("benefits" in query for query in asked))
        self.assertEqual([c["stance"] for c in found], ["against"])


class ToughOpponentTests(unittest.TestCase):
    """Remarks of a tough opponent on new topics, and the weak answers they got at first."""
    ONLINE = "Is online learning better than classroom learning?"

    def engine(self, topic, yes, no, side, facts):
        cards = [{"id": f"E{i}", "quote": quote, "point": quote, "stance": stance, "subtopic": subtopic, "keywords": "", "url": f"https://{i}.org/x", "domain": f"{i}.org", "title": "", "source": source, "kind": "measured"}
                 for i, (stance, subtopic, source, quote) in enumerate(facts, 1)]
        engine = Engine({"topic": topic, "for": yes, "against": no, "cards": cards}, side)
        engine.opening()
        return engine

    def online(self, side):
        return self.engine(self.ONLINE, "Online learning is better than classroom learning", "Online learning is not better than classroom learning", side, (
            ("against", "Interaction", "a 2022 study from India", "Classroom learning was found superior for interaction by 93.2% of the students."),
            ("against", "Self-discipline", "a 2022 study in Education and Information Technologies", "For 35% of students, one of the main problems in online learning was the lack of self-discipline."),
            ("against", "Results", "a 2023 study from the United States", "Districts that taught online saw larger declines in achievement than those that taught in the classroom."),
            ("against", "Results", "a 2019 study from Iraq", "There was no difference in student performance between the classroom and online sections."),
            ("against", "Completion", "an online course company", "Online course completion rates sit at 60.4%, behind the 70.6% of classroom courses."),
            ("for", "Cost", "a 2021 study", "Online learning is cheaper, with savings of 30% on travel and buildings."),
            ("for", "Results", "a 2024 review", "Students in online courses scored higher than those in classroom courses."),
            ("for", "Flexibility", "a 2020 survey", "78% of students said online learning let them work at their own pace."),
            ("for", "Time", "a training company", "Online learning takes 40% less time than classroom learning.")))

    def voting(self, side):
        return self.engine("Should voting be compulsory in India?", "Voting should be compulsory in India", "Voting should not be compulsory in India", side, (
            ("for", "Turnout", "a 2020 study from Australia", "Compulsory voting raised turnout by 24 points in Australia."),
            ("for", "Turnout", "a 2018 study from Belgium", "In Belgium turnout stays near 90% with compulsory voting."),
            ("for", "Equality", "a 2015 study from Brazil", "Compulsory voting narrowed the gap in turnout between rich and poor in Brazil."),
            ("against", "Quality of votes", "a 2016 study from Australia", "Compulsory voting increased the share of invalid votes by 3 points."),
            ("against", "Freedom", "the Law Commission of India", "The Law Commission of India opposed compulsory voting in 2015.")))

    def say(self, engine, said):
        plan = engine.plan(said)
        lines = engine.compose(plan)
        engine.remember(plan, {i for line in lines for i in re.findall(r"\[(E\d+)\]", line)}, lines)
        return plan["strategy"], " ".join(lines)

    def test_shows_the_proof_that_was_asked_for(self):
        for said in ("What proof do you have that classroom students learn more?", "Show me a study that classroom students get better results", "Prove that students achieve more in a classroom"):
            strategy, text = self.say(self.online("against"), said)
            self.assertEqual(strategy, "show", said)
            self.assertIn("[E3]", text, said)
        for said in ("Who told you that?", "What is the evidence?", "Give me your source"):
            self.assertNotEqual(self.say(self.online("against"), said)[0], "show", said)

    def test_comes_back_to_the_results(self):
        strategy, text = self.say(self.online("against"), "In covid the whole world studied online and nothing bad happened.")
        self.assertRegex(text, r"^That goes too far\. .*\[E3\]")  # not "there was no difference", which would help the opponent

    def test_you_are_not_understanding(self):
        engine = self.online("against")
        text = self.say(engine, "you are not understanding. I am saying slow learners can pause the video")[1]
        self.assertRegex(text, "^I did understand you|^I heard you the first time")
        self.assertEqual(engine.read("I mean the camera is always off")["said"], "The camera is always off")

    def test_never_said_that(self):
        for said in ("So you agree that online is better for adults?", "So finally you accept that online is better?"):
            strategy, text = self.say(self.online("against"), said)
            self.assertEqual(strategy, "pinned", said)
            self.assertRegex(text, "never said that|haven't said that|not what you make of it", said)

    def test_proof_from_another_country(self):
        strategy, text = self.say(self.voting("for"), "Australia is a small rich country, India is different")
        self.assertEqual(strategy, "elsewhere")
        self.assertNotIn("Australia.", text)

    def test_what_is_your_solution(self):
        strategy, text = self.say(self.voting("against"), "Then what is your solution for low turnout?")
        self.assertEqual(strategy, "alternative")

    def test_a_practical_question_in_a_comparison(self):
        self.assertRegex(self.say(self.online("for"), "How will you stop cheating in online exams?")[1], "classroom learning (free of that problem|any worse)|problem to solve")

    def test_doubts_about_the_source(self):
        engine = self.online("against")
        engine.last = [next(c for c in engine.cards() if c["id"] == "E2")]
        self.assertIn("It's from 2022, so after Covid began [E2]", self.say(engine, "That study is old, before Covid.")[1])
        engine = self.online("against")
        engine.last = [next(c for c in engine.cards() if c["id"] == "E5")]
        self.assertRegex(self.say(engine, "Your numbers are from companies selling something.")[1], r"\[E[1234]\]")
        self.assertEqual((evidence.learned({"source": "a 2022 study from India"}), evidence.learned({"source": "an online course company"}), evidence.year_of({"source": "a 2022 study", "quote": "In 1990 it rose."})), (True, False, 2022))

    def test_a_remark_about_the_question_is_not_called_off_topic(self):
        for said in ("Children just switch off the camera and play games.", "Doctors and engineers need practical labs. You cannot learn surgery on Zoom.", "My village has no electricity for half the day."):
            self.assertNotEqual(self.say(self.online("for"), said)[0], "steer", said)
        for said in ("Tell me a joke", "What is the capital of France?"):
            self.assertEqual(self.say(self.online("for"), said)[0], "steer", said)

    def test_which_side_a_remark_helps(self):
        voting = "Should voting be compulsory in India?"
        for topic, said, side in ((self.ONLINE, "So online learning is only for the rich.", ("against", None)), (self.ONLINE, "Online learning is useless", ("against",)), (voting, "It takes away my freedom", ("against",)),
                                  (voting, "Voting is a duty like paying tax", ("for",)), (voting, "Nobody loses any freedom by it", ("for",)), (voting, "You cannot force people", ("against", None))):
            self.assertIn(claims(topic, said), side, said)

    def test_common_words_are_not_corrected(self):
        self.assertEqual(fix_spelling("engineers like polution", {"pollution", "petrol"}), "engineers like pollution")
        self.assertEqual(fix_spelling("the band is good", set(), ("ban", "smartphones")), "the ban is good")

    def test_a_slow_database_does_not_hold_up_the_others(self):
        found = [{"url": "https://doi.org/1", "title": "Online learning and classroom learning compared", "content": "Online learning gave better results than classroom learning in all six schools of the study.", "year": 2022, "source": "a 2022 study", "paper": True}]
        with mock.patch.multiple(research, PATIENCE=0.3, openalex=lambda q: found, europepmc=lambda q: time.sleep(1.5) or found):
            began = time.time()
            self.assertEqual(len([r for results in research.papers(self.ONLINE, []) for r in results]), 1)
            self.assertLess(time.time() - began, 1)

    def test_the_part_that_tells_the_side_is_kept(self):
        quote = "Students in the survey named travel and rent, and the pass rate was 81% in the classroom and 60% online."
        self.assertIn("81% in the classroom", prep.telling(self.ONLINE, "Students in the survey named travel and rent.", quote))

    def test_sentences_of_careless_pages(self):
        self.assertEqual(sentences("In Furman v. Georgia the court stopped it. Then it came back."), ["In Furman v. Georgia the court stopped it.", "Then it came back."])
        self.assertEqual(clean("students learn material,2,4,5 in the classroom"), "students learn material in the classroom")
        self.assertTrue(prep.DANGLING.search("Of those, 40% dropped out of the course."))

    def test_reader_on_comparisons_and_on_abolition(self):
        death, home = "Should the death penalty be abolished in India?", "Is working from home better than working in an office?"
        for topic, side, fact in ((self.ONLINE, "for", "Online students took less time to learn the same material than classroom students."), (self.ONLINE, "against", "Districts with remote teaching saw more declines in achievement than those using in-person teaching."),
                                  (self.ONLINE, None, "There was little change before and after class in both face-to-face and online learning."), (home, "for", "Remote employees took fewer sick days than office workers."),
                                  (home, "against", "Hybrid and remote workers were promoted less often than people in the office."), (death, "for", "The study found no evidence that the death penalty deters murder."),
                                  (death, "for", "Murder rates are lower in states without the death penalty."), (death, "against", "The study found that each execution deterred five murders.")):
            self.assertEqual(prep.own_view(topic, fact), side, fact)


def with_defaults(pack):
    for c in pack["cards"]:
        for key in ("keywords", "title", "domain", "url", "source", "subtopic"):
            c.setdefault(key, "")
        c.setdefault("strong", False)
    return pack


def electric_cars():
    """The topic that comes with the app."""
    return with_defaults(json.loads(next((pathlib.Path(__file__).parent.parent / "data" / "topics").glob("are-electric*.json")).read_text(encoding="utf-8")))


class FigureTests(unittest.TestCase):
    """What the opponent says in figures is compared with our sources by what the figure measures."""

    def test_units(self):
        for said, found in (("It costs ₹4–₹8 lakh", [("money", 400000, 800000)]), ("Rs 7 per km", [("money/km", 7, 7)]), ("It takes 8 hours", [("minutes", 480, 480)]),
                            ("They keep 40-55% of it", [("%", 40, 55)]), ("That was in 2019", [])):
            with self.subTest(said=said):
                self.assertEqual(measures(said), found)

    def test_a_time_in_a_question_is_no_claim(self):
        engine = Engine(electric_cars(), "for")
        self.assertIsNone(engine.check_claim(engine.read("Why should I wait for forty minutes at a charger?")))
        self.assertEqual(engine.check_claim(engine.read("Did you know that 80 percent of people want petrol cars?"))["verdict"], "unknown")

    def test_minutes_are_not_compared_with_parts(self):
        engine = Engine(electric_cars(), "for")
        self.assertEqual(engine.check_claim(engine.read("A petrol car can be filled in two minutes anywhere"))["verdict"], "unknown")

    def test_plain_wording_drops_the_quarrel_between_scholars(self):
        self.assertTrue(plain("Contrary to the recent findings of Ehrlich, the analysis fails to detect consistent evidence of a deterrent effect of capital punishment on homicide rates.").startswith("The analysis fails"))
        self.assertTrue(plain("Unlike petrol cars, electric cars in India emitted 38% less carbon dioxide per kilometre in 2024.").startswith("Unlike petrol cars"))


class PreparedAnswerTests(unittest.TestCase):
    """Answers an online AI words before the debate, checked by our code."""

    class Desk(FakeProviders):
        def __init__(self, reply):
            super().__init__()
            self.reply = reply

        def ask_long(self, system, user, max_tokens, private=False):
            self.system, self.user = system, user
            return self.reply(user)

    @staticmethod
    def first_fact(user):
        """Answers every argument with the first piece of evidence that was offered."""
        number, point = re.search(r"\[(E\d+)\] ([^\n(]+)", user).groups()
        return "\n".join(f"{n}|{point.rstrip('. ')} [{number}]. How do you explain that?" for n in range(1, 7))

    def test_they_argue_for_the_side_of_the_app(self):
        for user_side, ours in (("against", "for"), ("for", "against")):
            pack, desk = electric_cars(), self.Desk(self.first_fact)
            session = Session(desk, pack, user_side)
            answers, stance = session.prepare_answers(), {c["id"]: c["stance"] for c in pack["cards"]}
            with self.subTest(user=user_side):
                self.assertIn(f"You argue: {pack[ours].rstrip('.')}", desk.system)
                self.assertTrue(answers)
                self.assertEqual({stance[i] for a in answers for i in a["cards"]}, {ours})
                self.assertEqual(session.engine.answers, answers)

    def test_answers_for_the_other_side_are_never_used(self):
        pack = {**electric_cars(), "answers": {"for": [{"to": "EVs are too expensive to buy", "card": "", "lines": ["EVs still cost more upfront [E24]."], "cards": ["E24"]}]}}
        self.assertEqual(Engine(pack, "for").answers, [])

    def test_a_bare_fact_gets_an_opening(self):
        pack = electric_cars()
        theirs = next(c for c in pack["cards"] if c["id"] == "E24")
        for line, opening in (("If you save Rs9,000 a month, you recover it in roughly 33 months [E5].", r"^(Yes, but|True, but|Granted, but|I see it|The evidence)"), ("Yes, but you recover it in roughly 33 months [E5].", r"^Yes, but you recover")):
            engine = Engine({**pack, "answers": {"for": [{"to": theirs["point"], "card": theirs["quote"], "lines": [line], "cards": ["E5"]}]}}, "for")
            plan = engine.plan("Electric cars still cost more upfront than equivalent petrol cars")
            with self.subTest(line=line):
                self.assertTrue(plan["answer"])
                self.assertRegex(" ".join(engine.compose(plan)), opening)

    def test_our_own_exact_answers_come_first(self):
        answers = {"for": [{"to": "Battery replacement for mainstream EVs in India costs ₹4–₹8 lakh.", "card": "", "lines": ["Less than 1% needed one [E17]."], "cards": ["E17"]}]}
        plan = Engine({**electric_cars(), "answers": answers}, "for").plan("Battery replacement costs 10 lakh")
        self.assertIsNone(plan["answer"])
        self.assertEqual(plan["claim"]["verdict"], "differs")


class SpokenFindingTests(unittest.TestCase):
    """How a finding sounds when it is read aloud, and what must not be read into it."""

    def test_ranges_ratios_and_units(self):
        for written, spoken in (("It costs between ₹15-20 a unit.", "It costs between 15 and 20 rupees a unit."), ("They have 200 - 2,000 parts.", "They have 200 to 2,000 parts."), ("anywhere between 200 - 2,000", "anywhere between 200 and 2,000"),
                                ("It cuts emissions by 33%-55%.", "It cuts emissions by 33 to 55 percent."), ("Fast charging costs ₹15-20/kWh.", "Fast charging costs 15 to 20 rupees per kilowatt hour."),
                                ("between 6:1 and 20:1", "between 6 to 1 and 20 to 1"), ("from 26–30°C to 46–50°C", "from 26 to 30 degrees to 46 to 50 degrees"), ("They keep 90%+ of it", "They keep more than 90% of it".replace("%", " percent")),
                                ("38% less CO₂ per km", "38 percent less C O 2 per kilometre"), ("the parent–child bond", "the parent-child bond"), ("We meet at 10:15", "We meet at 10:15"), ("“They saw less bullying.”.", "They saw less bullying.")):
            with self.subTest(written=written):
                self.assertEqual(speakable(written), spoken)

    def test_a_quantity_is_not_a_year(self):
        card = {"quote": "An EV drivetrain contains only about 20 to 25 moving parts, in stark contrast to petrol vehicles which contain anywhere between 200 - 2,000.", "source": "", "url": "", "title": ""}
        self.assertNotIn("2000", str(limit(card, "", "Are electric vehicles better than petrol vehicles in India?")))
        for text, years in (("in 2000, it resulted in", ["2000"]), ("a 2009 study of 2000 students", ["2009"]), ("Rs 2000 a month", []), ("in 2020 people worked from home", ["2020"]), ("1998-2001", ["1998", "2001"])):
            with self.subTest(text=text):
                self.assertEqual(YEAR.findall(text), years)

    def test_news_days_are_dropped_and_real_ones_stay(self):
        self.assertEqual(plain("Research being presented Tuesday finds that sleep fell by 40 minutes."), "Research finds that sleep fell by 40 minutes.")
        self.assertEqual(plain("The survey, published on Monday, found that 40% of parents agree."), "The survey found that 40% of parents agree.")
        self.assertIn("Sunday", plain("Following Sunday sales legalization, 59% of participants reported purchasing alcohol on Sunday."))
        self.assertIn("On Sunday mornings", plain("On Sunday mornings 40% of teenagers sleep longer."))

    def test_a_headline_is_no_part_of_the_sentence(self):
        self.assertEqual(sentences("Senate Approves New Abolition Bill 21 – 16 After hours of debate, the Senate approved the bill."), ["Senate Approves New Abolition Bill 21 – 16", "After hours of debate, the Senate approved the bill."])
        for whole in ("The University of Chicago and the Harvard Kennedy School found a rise.", "The London School of Economics found that marks rose."):
            self.assertEqual(sentences(whole), [whole])
        self.assertFalse(stands_alone("Electric Vehicles Cost Less to Run in India"))

    def test_who_found_it_is_named_with_the_page_we_read_it_on(self):
        for quote, source, who in (("Lifecycle emissions are 30% lower than petrol cars, according to a 2024 ICCT study.", "the website example.com", "a 2024 ICCT study"), ("The largest real-world study, by telematics firm Geotab, found an average loss of 2.3% a year.", "Rooster", "the largest real-world study by telematics firm Geotab"),
                                   ("A report by Ember finds that emissions fell by 33%.", "Ember", None), ("According to the Rapid Office Strain Assessment, 83% of the workers had a low risk.", "a 2025 study", None), ("Marks rose by 6% after the ban.", "the website example.com", None)):
            with self.subTest(quote=quote):
                self.assertEqual(evidence.origin({"quote": quote, "source": source, "domain": "example.com"}), who)

    def test_a_shorter_wording_keeps_its_verb(self):
        self.assertIn("required", plain("As of July 1, 2026, every district, charter school, and county office of education in the state was legally required to have a policy limiting smartphone use on the books, according to the Governor's Office."))


class ReplyTableTests(unittest.TestCase):
    """Real evidence on seven topics (packs.json and the electric car topic that comes with the app), and remarks that once got a weak answer (replies.tsv)."""
    HERE = pathlib.Path(__file__).parent

    @classmethod
    def setUpClass(cls):
        cls.packs = {name: with_defaults(pack) for name, pack in json.loads((cls.HERE / "packs.json").read_text(encoding="utf-8")).items()}
        cls.packs["ev"] = electric_cars()
        cls.rows = [line.split("\t") for line in (cls.HERE / "replies.tsv").read_text(encoding="utf-8").splitlines()]

    def debate(self, name, side, remarks):
        engine, out = Engine(self.packs[name], side), []
        engine.opening()
        for said in remarks:
            plan = engine.plan(said)
            lines = engine.compose(plan)
            shown = {c["id"] for c in plan["cards"]} | {c["id"] for c in engine.last}
            cited = set(re.findall(r"\[(E\d+)\]", " ".join(lines)))
            engine.remember(plan, cited, lines)
            out.append((plan["strategy"], lines, cited - shown))
        return out

    def test_replies(self):
        for name, side, said, strategies, pattern in self.rows:
            strategy, lines, _ = self.debate(name, side, said.split(" // "))[-1]
            with self.subTest(said=said, side=side):
                self.assertIn(strategy, strategies.split("/"), " ".join(lines))
                self.assertRegex(" ".join(lines), pattern)

    def test_no_reply_is_broken(self):
        for name in self.packs:
            remarks = [said for _, _, row, _, _ in self.rows for said in row.split(" // ")]
            for side in ("for", "against"):
                for (strategy, lines, unseen), said in zip(self.debate(name, side, remarks), remarks):
                    text = " ".join(lines)
                    with self.subTest(topic=name, side=side, said=said):
                        self.assertFalse(unseen and strategy != "repeat", f"cited but not on the screen: {unseen}")
                        self.assertTrue(lines and all(line.strip() for line in lines), lines)
                        self.assertEqual(len(set(lines)), len(lines), text)
                        self.assertNotRegex(text.replace("...", ""), r"\b(None|nan)\b|\s[.,?]|\.\.|\?\?|\?\.")
                        self.assertLess(len(text.split()), 76, text)

    def test_the_electric_car_topic_is_complete(self):
        pack = self.packs["ev"]
        self.assertGreaterEqual(pack["version"], prep.VERSION)  # so that it is not prepared again, which would cost searches
        for side, least in (("for", 15), ("against", 10)):
            self.assertGreaterEqual(sum(c["stance"] == side for c in pack["cards"]), least)
        for c in pack["cards"]:
            with self.subTest(point=c["point"]):
                self.assertTrue(c["url"].startswith("https://") and c["quote"] and c["source"])
                self.assertFalse(evidence.is_fragment(c["point"]) or evidence.JARGON.search(c["point"]))
                self.assertLessEqual({v for _, v in numbers(c["point"])}, {v for _, v in numbers(c["quote"] + " " + c["source"])}, "a figure that is not in the quote")


class TypedTopicTests(unittest.TestCase):
    def test_a_loosely_typed_topic_becomes_an_exact_question(self):
        for line in (pathlib.Path(__file__).parent / "topics.tsv").read_text(encoding="utf-8").splitlines():
            typed, question = line.split("\t")
            with self.subTest(typed=typed):
                self.assertEqual(docs.as_questions(typed)[:1], [question])
                yes, no = positions(question)
                self.assertNotEqual(yes, no)


class SortingTests(unittest.TestCase):
    CARS = "Are electric vehicles better than petrol vehicles in India?"

    def test_an_online_ai_is_overruled_where_our_rules_disagree(self):
        facts = ["The petrol version costs Rs 7 per km.", "Electric cars cost Rs 1 per km, while petrol cars cost Rs 7 per km.", "Electric cars emit more over their life than petrol cars.", "Owners in Pune drive 40 km a day."]

        class Online(FakeProviders):
            local = type("Local", (), {"ready": False})()

            def ready(self, service):
                return True

        plan = {"for": "a", "against": "b", "subtopics": [{"name": "cost"}]}
        with mock.patch.object(prep, "label_group", return_value={i: ("for", "") for i in range(4)}):
            out = prep.label(Online(), self.CARS, plan, [(i, {"judged": f, "quote": f}) for i, f in enumerate(facts)], lambda text: None)
        self.assertEqual([out[i][0] for i in range(4)], ["neutral", "for", "neutral", "for"])

    def test_two_figures_compared(self):
        for text, times in (("It costs Rs 1 per km, whereas a petrol car costs Rs 7 per km.", 7), ("It emits 8.66 tons of CO2e, while the other emits 9.66 tons.", 1.12), ("It costs ₹1 to ₹1.5, compared to ₹6 to ₹7.", 5.2),
                            ("Sales rose by 40% in 2024.", None), ("Bills fell by 20 compared to 2019.", None)):
            self.assertEqual(evidence.gap(text) and round(evidence.gap(text), 2), times, text)

    def test_model_essays_are_no_source(self):
        text = "A study of 4,000 car owners found that electric cars cost 60% less to run than petrol cars."
        for url, count in (("https://school.example/essay-on-electric-cars", 0), ("https://school.example/gd-topics/cars", 0), ("https://news.example/cars", 1)):
            result = {"url": url, "title": "Electric cars", "score": 0.9, "content": text}
            self.assertEqual(len(pick_sentences([result], "electric cars cost", topic=self.CARS)), count, url)

    def test_short_forms_a_listener_cannot_know(self):
        for text, unknown in (("The STS group did better.", "STS"), ("According to the e-AMRIT platform it costs less.", None), ("The ICCT study found less.", None), ("A gain of 0.06 σ was seen.", "a code")):
            self.assertEqual(evidence.unexplained(text, text), unknown, text)
        self.assertEqual(names.spelled_out("An ICE vehicle and a BEV"), "A petrol vehicle and an electric vehicle")

    def test_only_the_latest_count_of_countries_is_told(self):
        cards = [{"stance": "for", "quote": f"By then {n} countries have abolished the death penalty."} for n in (44, 140, 112)]
        self.assertEqual([c["quote"][8:11] for c in prep.newest_tally(cards)], ["140"])

    def test_a_long_finding_is_cut_only_where_nothing_is_lost(self):
        self.assertEqual(evidence.shorten("Students in the 91 schools with a ban scored 6 points higher in the final examinations, with the largest gains among those who had been weakest at the start of the study."),
                         "Students in the 91 schools with a ban scored 6 points higher in the final examinations")
        kept = "Students in the 91 schools with a ban scored 6 points higher in the final examinations, but only if the ban was enforced by all of the teachers in every single lesson of the day."
        self.assertEqual(evidence.shorten(kept), kept)


class RemarkTests(unittest.TestCase):
    """How single remarks are understood."""
    MEDIA, PHONE = "Should social media be banned for children under 16?", "Should smartphones be banned in schools?"

    def test_it_was_there_before(self):
        for topic, said, side in ((self.MEDIA, "Bullying happens in school also, not only on Instagram", "against"), (self.MEDIA, "Children were bullied before social media", "against"), (self.MEDIA, "Children were happy before social media", "for"),
                                  (self.MEDIA, "Social media makes children too anxious", "for"), (self.MEDIA, "TikTok is full of lies", "for"), (self.PHONE, "Students cheat without phones too", "against"), (self.PHONE, "Phones are used for cheating", "for"),
                                  (self.PHONE, "Children need the phone in an emergency", "against")):
            self.assertEqual(claims(topic, said), side, said)

    def test_an_age_is_no_figure(self):
        engine = Engine(PHONES, "for")
        for said, figures in (("A 14 year old boy was caught", set()), ("Children under 16 use it in class 10", set()), ("Marks went up by 14 percent", {14.0}), ("Under 5 lakh people do it", {500000.0})):
            self.assertEqual(engine.read(said)["claims"], figures, said)

    def test_everyday_words_lead_to_the_words_of_studies(self):
        self.assertIn("depreciation", reason.hints("Resale value of EV is very bad"))
        self.assertIn("maintenance", reason.hints("mechanics in villages cannot repair it"))
        self.assertEqual(reason.hints("EVs are too expensive", same=True), "")  # leads to our answer, but is not what was said
        self.assertNotIn("+", reason.hints("EVs are too expensive"))

    def test_what_they_granted_is_not_told_back(self):
        engine = ToughOpponentTests("say").voting("for")
        strategy, text = ToughOpponentTests("say").say(engine, "Turnout goes up, but people will press any button")
        self.assertNotRegex(text, r"^(No|I see it differently|The evidence points)\b.*turnout")

    def test_names_keep_their_capitals(self):
        self.assertEqual([evidence._lower(text) for text in ("Indian voters", "Turnout rose", "EVs cost more")], ["Indian voters", "turnout rose", "EVs cost more"])

    def test_sayings_are_not_taken_at_their_word(self):
        self.assertNotIn("book", words("a policy on the books"))
        self.assertIn("book", words("books are heavy"))


if __name__ == "__main__":
    unittest.main()
