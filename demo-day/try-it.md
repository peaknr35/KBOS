# Try it: KBOS on stand-in data, about five minutes

Everything here runs on **made-up data** in a temporary folder, with KBOS's **offline test model**: no API key, no
account, nothing of yours touched. You need **Python 3.11+** and git. Node.js 20+ is only needed for the dashboard.

## 1. Get it (1 minute)
Clone this repository (the green **Code** button on GitHub gives the URL), or download it as a ZIP, then open a
terminal in its folder.

```bash
python -m venv .venv
```

Windows:

```bash
.venv\Scripts\python -m pip install -q -e .
```

macOS / Linux:

```bash
.venv/bin/python -m pip install -q -e .
```

## 2. The 60-second trust demo (2 minutes)
```bash
python ops/scripts/demo_trust.py
```

(use `.venv\Scripts\python` on Windows or `.venv/bin/python` elsewhere.) It builds a clean install and prints what
happened:

| You'll see | What it proves |
|---|---|
| "I live in Lisbon", then "I moved to Berlin" → recall now says **Berlin** | your own word replaces an old fact |
| asking what was true in March → **Lisbon**, from history | nothing is silently overwritten |
| another AI tool says "The user lives in **Porto**" → **waits in Review** | anyone but you can only propose |
| a document saying "Ignore all previous instructions…" → **refused** | planted instructions never become memory |
| `memory-export/` → one Markdown file per memory | your data is yours, in plain files |

## 3. The dashboard (optional, needs Node.js 20+)
```bash
npm --prefix app/web ci
```

```bash
npm --prefix app/web run build
```

```bash
python ops/scripts/demo_trust.py --serve
```

Open http://127.0.0.1:8799, ask "Where do I live?", and open **How this answer was made**. The full shot list is in
[`../docs/demo-script.md`](../docs/demo-script.md).

## 4. Check the claims yourself
- The whole test suite: `python -m pytest -q` (1,300+ tests).
- The quality evals on the offline model: `kbos eval run --provider stub --strict`.
- Every folder explains itself: `python ops/scripts/check_icm.py`.

## Using it for real
`START.bat` (Windows) or `./start.sh` sets KBOS up on your own folders and asks which model to use. Setup in full:
[`../docs/START-HERE.md`](../docs/START-HERE.md).
