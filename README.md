# Counterpoint

Debate an AI on any topic, out loud or by typing. It reads your documents and the web first, agrees the exact question and side with you, then answers with a source for each fact.

## Start on Windows

1. Install Python 3.11 or newer from python.org. Nothing else is needed.
2. On the GitHub page, press Code, then Download ZIP, and extract it. Open the extracted folder, the one that holds `server.py`, in File Explorer, click the address bar, type `cmd` and press Enter.
3. In the black window, type `py server.py` and press Enter. The page opens at http://localhost:8765.
4. The first start creates `keys.txt` in the folder. Paste your OpenRouter and Tavily keys into it, save, and start again.

To update, copy the new files over the old folder. Your keys, saved topics and usage count stay.

Keep that window open while you debate. Press Ctrl+C in it to stop. There is no file to double-click, because Windows Smart App Control
blocks downloaded script files. You do not need to turn it off.

On Mac or Linux, run `python3 server.py` in the folder.

## A debate, step by step

1. Type a topic, add documents (PDF, Word, text, CSV or HTML), or both. A few loose words are enough: "mobile is good or bad for students" becomes an exact question.
   Press "Read and continue". It searches the web and two research databases, and reads the whole text of every page it finds.
   This usually takes one to three minutes, and up to about five when only the AI on your computer can sort the evidence.
2. Check the exact question, or pick another one, and choose the side you will argue. The AI takes the other side.
3. Allow the microphone when the browser asks. Use Chrome or Edge.
4. Speak. When you pause, it answers aloud. Press Interrupt or the space bar to cut in. Tick "I use headphones" in Voice settings to cut in just by speaking.
   As soon as you say something new, it drops whatever it was still saying or looking up.
5. Say "end the debate" or press End debate. It sums up its case in a few sentences, then shows both sides' evidence. "Copy debate" copies the whole conversation, for example to report a weak answer.

**How it argues.** It answers with its own side's evidence first. When yours is good, it says "Yes, but", gives a true limit of that finding in a few words, and goes on with its own.
Without evidence on your point it does not jump to another subject. It says what is weak in the logic, or asks for your source.
It also answers what is not a fact: a personal story, "everyone does it", "the future is electric", "what is your solution then?", "your study is wrong".
If you argue for its side by mistake, it tells you so.
Ask "prove that" and it names the source. If its last answer was only an argument or a guess, it says so.

**Privacy.** Files are read on your computer. By default a few sentences from them go to the free online AI, whose providers may keep what they receive.
Choose the private option on the first page to prevent that. Speech recognition belongs to the browser, and Chrome and Edge may send your voice to Google or Microsoft.

## Run the AI on your own computer (no daily limit)

1. Install Ollama from https://ollama.com/download. It needs no administrator rights.
2. On the app's first page, press the button in the "AI on this computer" box. It starts Ollama and downloads the model (4.6 GB).
   To do it by hand, type `ollama pull gemma4:e2b` in a command window.
3. The top of the page shows the model name once its speed test is done.

The first time, the app also downloads `all-minilm` (46 MB) through Ollama. It only compares meanings, so that "marks" is recognised as "test scores".
Without it, the app falls back to our own list of related words.

If you install more models, the app tests each one and uses the largest that is fast enough. To force one, add a line such as
`LOCAL_MODEL=gemma4:e4b` to `keys.txt`. The speed test of a model is remembered, so later starts are quicker.
In the debate itself no AI is asked, so a slow one never keeps you waiting. Our own code chooses and words every reply.
Preparing a new topic uses the online AI first, because it is much faster, and moves to your computer when the online limit is reached.
A small model puts many findings on the wrong side when it sorts a whole list. So our own rules sort every sentence whose wording is clear (`debate/sides.py` and `debate/stance.py`),
and the AI on your computer is asked about the others one at a time, from both sides. Its answer counts only when both answers agree.
If neither AI is ready, the app says so before it spends any search.
Web searches always count against Tavily's 1,000 a month.

## What is ours and what is the AI's

| Part | Done by |
|---|---|
| Finding sources | Tavily web search, and the free research databases OpenAlex and Europe PMC (`debate/research.py`) |
| Turning a loosely typed topic into an exact question (`debate/topics.py`) | Our code |
| Planning searches | Free models on OpenRouter or the AI on your computer, plus our own search words |
| Sorting evidence by side | Free models on OpenRouter, checked by our code. Without them our code sorts, and the AI on your computer helps with unclear sentences |
| Wording replies in the debate (`Engine.compose`) | Our code |
| Preparing answers to your likely arguments (`debate/briefing.py`) | One request to a free model on OpenRouter for each topic and side, checked by our code |
| Following topic shifts, choosing evidence and strategy (`debate/engine.py`) | Our code |
| Reading documents and finding the topic (`debate/docs.py`) | Our code, with an AI to word the question |
| Working out why the opponent says something (`debate/reason.py`) | Our code |
| Judging evidence: measured result, guess or opinion, and what limits it (`debate/evidence.py`) | Our code |
| Reading which side a finding supports (`debate/stance.py`, `debate/sides.py`), also when it only compares two figures | Our code |
| Knowing other names and short forms of a thing, such as WFH or BEV (`debate/names.py`) | Our code |
| Putting the strongest findings first and searching again for a side with little evidence (`debate/prep.py`) | Our code |
| Checking every sentence against its source (`debate/verify.py`) | Our code |
| Staying inside the free limits (`debate/limits.py`) | Our code |

## Conduct

The app says it is an AI, refuses topics that attack a community or judge a person's guilt, and adds a caution on sensitive ones (`debate/ethics.py`).
"End debate" shows the evidence of both sides and names no winner. `debate-rules.md` lists the rulebooks behind this.

## Free limits

The app stops at 48 of 50 AI requests a day and 950 of 1,000 searches a month (at most 60 a day). It refuses any model that is not free.
It reads the real usage from both providers when it starts and as you debate, and uses neither until it has that number.
Tavily can report its count late, so the app also keeps its own and trusts the higher one.
A new topic costs 10 searches, or up to 14 if one side has little evidence, and usually 2 or 3 AI requests.
The research databases need no key. The app asks them at most 80 times a day, about 6 times for a new topic, and does without them when they do not answer.
A reply costs none. The first debate on a topic costs 1 more for each side, to prepare answers. After the AI limit, saved topics still work.

## Limits to know

- A side with little evidence on the web repeats itself sooner. Add a document for that side, or word the question more broadly.
- The checker confirms that a sentence matches its source. It cannot tell whether the source itself is right.
- It leaves out model essays for school, social networks and pages where anybody can upload a file. Other weak pages can still get through.
- It follows English wording by our own rules, so an unusual sentence can be misread.
- Sources can disagree. Open the link before relying on a figure.

Tests: `python -m unittest tests.test_app`

`vendor/pypdf` reads PDF files. It is the open-source pypdf library, BSD-3-Clause licence, copied unchanged.
