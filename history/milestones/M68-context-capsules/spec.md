---
id: M68
title: Context capsules — one ID, any AI, a traceable history
status: review
updated: 2026-11-02
---
# M68 — Context capsules

## Goal
The owner's idea: every AI answer gets an ID, like a grocery receipt, and another AI (ChatGPT, Gemini, a local model)
loads the context behind it from that ID instead of copy-paste. This is **context portability**, not a new kind of prompt
engineering, and it has prior work: the Context Transfer Protocol (CTP 0.1, a JSON "context capsule"), and the shared
memory layers of PromptQL and Mnemoverse over MCP. KBOS already had the shared memory part (MCP for every tool, sources,
scopes, grants, erasure). What it lacked was a **saved, versioned snapshot with an ID that another AI can load**.

This milestone is the third exception to the feature freeze after M65, chosen by the owner on 2026-11-02.

## What was built
- **Receipts:** an ID for every Claude Code answer, written by the Stop hook as a pointer only. It records the
  transcript path and size and sha1 digests of the question and the answer, never the text or the database.
  `kbos receipts`, MCP `latest_receipt`.
- **Capsules:** saved context with an ID (`ctx_XXXXXX`), made only when you or the AI says "save this context".
  - **Saving:** the dashboard's Save snapshot, `kbos capsule save --from rcpt_…`, or MCP `save_context`.
  - **Items:** labelled `you_said | ai_suggested | decision | constraint | open_question`.
  - **Versions:** a capsule never changes. An update is a new capsule with `parent_id`, so the history shows which
    model said what, and when.
- **Three ways out:**
  - tagged evidence, where an earlier AI answer is `<prior_ai_suggestion status="unverified">` and the text is escaped;
  - Markdown to paste;
  - CTP 0.1 JSON, valid against the published schema.
- **Loading:**
  - MCP `load_context` / `list_contexts`;
  - the dashboard's "Continue with another model": a new chat that carries the capsule as data, with any model you
    pick.
- **Not memory:** capsules never reach recall, claims or sleep.
  - `promote` puts one item through normal admission.
  - Your words, decisions and constraints from a capsule KBOS read itself count as yours.
  - An AI's suggestion, or a label an AI tool chose, waits for your review.
- **Shares:** a read-only link whose time limit is an M65 grant (`capsule:<id>`, level read).
  - Revoking the capsule ends every share in the same transaction.
  - Erasing a person removes their capsules and their shares.

## The honest test (fixed before the first run)
`quality/benchmarks/portability/cases.yaml` has 6 made-up project handoffs with 20 hard constraints buried in the
conversations. `ops/benchmarks/run_portability.py` runs them on a local model through Ollama ($0).

Three arms, all written by the same model:
- **paste:** a summary to paste, at most 80 words;
- **capsule:** the context saved as labelled items, as `save_context` asks;
- **snapshot:** the whole conversation saved as-is.

It measures:
- the constraints that survive into what the next model is handed;
- the tokens handed over;
- with `--answers`, the constraints the next model's answer breaks and the questions it asks again.

**Decision rule:** the capsule passes only if it keeps at least 20 points more of the constraints than the paste, and
hands over at most 3× the paste's tokens. If it doesn't pass, the spec says so and the pitch line is not used.

Results: see "Results" below. They are recorded as run, pass or fail.

## Results
Run 2026-11-02 on local `qwen2.5:7b-instruct` (temperature 0), with the next model answering each follow-up
(`quality/benchmarks/portability/results/2026-11-02-qwen2.5-7b-instruct.json`):

| Arm | Constraints kept (of 20) | Tokens handed over | Kept per 100 tokens | Broken in the answer | Re-asked | Text moved by hand |
|---|---|---|---|---|---|---|
| paste (≤80 words) | 18 (90%) | 320 | 5.6 | 0 | 0 | 204 words |
| capsule (labelled items) | 18 (90%) | 875 | 2.1 | 0 | 0 | 6 IDs |
| snapshot (whole conversation) | 20 (100%) | 1,573 | 1.3 | 0 | 0 | 6 IDs |

**Verdict: fail.** The capsule kept the same share of constraints as a pasted summary (+0 points, the rule needed
+20) at 2.7× the tokens. So the pitch line "take your project context to any supported AI…" is **not** used for
retention. What the run does show:
- The paste lost "no breaking changes" (Globex) and the trip dates. The capsule lost two of Northwind's three
  constraints: the model's JSON left out the 7am refresh and the colourblind palette.
- Only the whole snapshot kept everything, at about 5× the paste's tokens.
- None of the arms led the next model to break a constraint or ask again. This model, on six short conversations,
  doesn't separate them.
- The difference that holds is effort and provenance, which this test doesn't score: one ID instead of 204 pasted
  words; an earlier AI answer that stays labelled unverified; a history of who said what; revoking.

What would change the verdict (not done here, so the cases stay untouched):
- longer, messier conversations, where an 80-word summary has to drop more;
- a stronger model writing the capsule;
- a capsule that keeps the user's own turns word for word, beside the labelled items.

## Honest notes
- The receipt is Claude Code only: other tools have no per-answer hook. There, the AI calls `save_context`, which
  returns the ID.
- A bare ID pasted into an app that can't reach KBOS does nothing. Those apps get the paste or CTP text instead.
- CTP's schema allows no extra fields and wants a UUID id. So the KBOS id goes in `role`, and each item's label is
  written into its instruction text.
- The hook's message uses Claude Code's `systemMessage` hook output. If a version doesn't show it, `kbos receipts --last`
  and MCP `latest_receipt` give the ID.

## Verify
`pytest -q quality/tests/unit/memory/test_capsules.py quality/tests/unit/memory/test_receipt_hook.py quality/tests/unit/memory/test_portability.py`
· `python ops/benchmarks/run_portability.py --answers --save`
