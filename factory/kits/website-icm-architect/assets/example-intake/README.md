# Worked Intake examples

Two ways the same Intake pipeline runs, on two non-restaurant businesses — showing the "no middleman" flow both with and without a client transcript.

## `church-from-transcript/`
The **transcript** path. A messy pastor intro-call (`transcript.md`) is ingested into a structured `extraction.md` — business type detected (church), pages/integrations pulled from what was said, only 3 gap questions left. This is "the client talked, I dropped it in."

## `hardware-store-from-presence/`
The **research** path — *no transcript needed*. A real business (Northwind Hardware, Lakeside MO) is researched from its **online presence**: current site, reviews/reputation, listings, competitors (`research.md`), then ingested into `extraction.md`. Findings are sorted AMPLIFY / FIX / CARRY / DIFFERENTIATE and drive the redesign. This is "here's my client's business — build from the full picture."

In real use you'll usually have **both**: a transcript *and* research, fused in one extraction. See `references/research.md` and Intake mode in `SKILL.md`.
