# The 5-minute Demo Day video

Session 9 asks for four things, in any order, in up to 5 minutes: the problem, how you and your build solve it, the
build running with evidence it works, and the numbers or the ask. At about 140 words a minute this is ~650 words.
Record on stand-in data only (`python ops/scripts/demo_trust.py --serve`).

| Time | On screen | Say |
|---|---|---|
| **0:00–0:45 · The problem** | three AI tools answering the same question differently | "Every AI tool I use keeps its own memory. When it doesn't know, it guesses, and it can't tell me where a 'fact' came from. For a business it's worse: the workflows and knowledge live in people's heads and chats, and they leave when people do. And if you work with several clients, their information must never mix." |
| **0:45–1:45 · The solution** | [`flow.svg`](flow.svg), stage by stage | "I built KBOS: one trusted memory underneath every AI tool, on my own computer. Everything I import is mapped with ICM, the method from this course: every file gets a role. Then a gate decides what can become true. My own word replaces an old fact; another AI tool, a document or an email can only propose, and waits for my yes. Planted instructions are refused. Every answer cites its sources, or says 'I don't know'. And each company gets its own workspace, so client data never mixes." |
| **1:45–3:30 · The build running** | the trust demo: ask "Where do I live?" → Berlin, then **How this answer was made**; `--as-of` March → Lisbon; Review: "lives in Porto" waits → Reject; the refused planted instruction; the Markdown export | "Here it is on made-up data. I told it I live in Lisbon, then that I moved to Berlin. It says Berlin, with the source, and keeps Lisbon as history. Another AI tool claims I live in Porto; that waits for me, and I reject it. A document tries to plant an instruction; it never gets in. And it's all mine, as plain files." |
| **3:30–4:15 · Evidence it works** | the benchmark table; the test run; the receiver page | "I use it every day: 830 memories and about 63,000 documents in the first three weeks. On a trust benchmark with a held-out set, KBOS scores 81% where a memory that keeps everything scores 39%, and it keeps out every planted instruction. Over 1,300 tests run on every change, and an independent bug hunt fixed 24 bugs, each behind a test that failed first." |
| **4:15–5:00 · The ask** | [the ask](the-ask.md) | "I built this for myself first. Now I'm offering KBOS Starter to owners who run several companies or serve several clients: a free two-week pilot. I set it up on your computer, one workspace per company, and we measure your slowest recurring question before and after. The repo is linked below: start with the demo-day folder. I'm `[your name]`, and this is KBOS." |

**Before recording:** say `[your name]` your way; keep the browser and terminal free of your real folders, paths and
notifications; stop at 5:00.
