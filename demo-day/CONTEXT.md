# demo-day/ — KBOS for Lyceum Demo Day (judges start here)

## Purpose
Everything a Demo Day judge needs, in reading order, scored against the five Session 9 lines. It explains and links;
the product itself lives in `app/`, and its proof in `quality/` and `history/`.

## File map
| File | Owns |
|---|---|
| `README.md` | the start page: the 5-minute tour, one page |
| `flow-on-one-page.md`, `flow.svg` | the flow on one page (a hand-in item): input, process, output, and where the human stays |
| `receiver-and-evidence.md` | who uses KBOS, and the evidence that it works (a hand-in item) |
| `the-ask.md` | the ask: a free 2-week KBOS Starter pilot |
| `judging-map.md` | each of the five judging lines → where its proof is in this repo |
| `try-it.md` | run KBOS on stand-in data in about five minutes, no API key |
| `written-answers.md` | the five exam questions answered about KBOS |
| `built-with-icm.md` | the Lyceum lessons, and where each shows up in KBOS |
| `video-script.md` | the 5-minute video script (problem, solution, build and evidence, the ask) |

## Work here (the contract)
- **Load:** `README.md`, then the one page a judge or the owner asks about.
- **Skip:** `app/` internals unless a page links to a file; `data/` never ships.
- **Process:** every number here must trace to a file in this repo or to a dated count the owner approved; stand-in
  names only; a claim that isn't measured says so.
- **Outputs:** these pages and their links.
- **Human check:** the owner reads each page aloud once and it sounds like them, and every link opens on GitHub.
- **System role:** the catalog for an outside reader: it routes a judge to the evidence instead of making them search.
