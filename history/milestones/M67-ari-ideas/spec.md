---
id: M67
title: Five borrowed ideas — a reasoning gate, context packs with needles, stages that go stale, counterfactual memories, an observer that watches the session
status: review
updated: 2026-11-01
---
# M67 — Five borrowed ideas

## Goal
The owner compared a set of published essays and context packs about thinking with AI (a "sixty-second gate",
context-pack dispatch, stage owners, generative memories, an active brain) against KBOS and chose five gaps to close.
Like M66, this milestone is a deliberate exception to the feature freeze that started after M65; the freeze holds
after it. Nothing here adds paid model calls: the extractors and the counterfactual writer are deterministic, and the
observer uses the local embedder that is already configured.

Gaps found in the code before building:
- Workers get upstream output pasted in full; nothing knows a model's context window.
- No per-prompt hook; memory goes quiet once a session is under way.
- Council keeps losing options in one JSON list, and none of it reaches memory.
- Artifacts have a content hash but no record of the inputs they were made from, and nothing goes stale.
- Neither the verifier nor `kbos review` separates observed from inferred, or flags work nobody asked for.

## Deliverables
- **1D — the reasoning gate:**
  - `factory/rubrics/voice.md` gains six flattening tells and a one-shot rewrite rule (at most two retries).
  - `publish-safety.md` gains a silhouette gate; `completeness.md` gains a kill-condition and an honest close
    (observed / inferred / residual, residuals binned `verification` or `irreducible`).
  - New `factory/rubrics/reasoning-gate.md` (the eight questions, runnable by `kbos grade`) and
    `factory/playbooks/ship-gate.md` (the seven habits plus the gate).
  - The verifier: issue types `scope` and `missing_output` (the scheduler already sent `missing_output`, and
    `coerce` dropped it), an optional `close`, a parent check against the spec's out-of-scope list, residuals
    appended to the report.
  - `kbos review`: categories `scope` (changes nobody asked for) and `unverified` (tests or migrations claimed but
    not in the diff); the JSON contract is unchanged otherwise.
  - Sleep synthesis insights say they are a synthesis, not a stated fact.
- **1B — context packs:** `context/needles.py` (verbatim ids, paths, long numbers, hard constraints),
  `context/pack.py` (decode header, task, needles, gist, file index), model context windows in settings, a pack only
  when pasted upstream text would pass half the window, `prompt_tokens` / `pack_applied` in the manifest, and
  `[routes]` routing by task shape (seat model, then route, then role, then run, then persona, then default).
- **1E — stages that go stale:** migration `0042_artifact_inputs.sql`; each artifact records the inputs (id, hash) it
  was made from; a newer artifact for the same task marks its dependants stale (kept, never deleted or rerun);
  `artifact_stale` events; a relationship check before a task's result is used; `check` events with a tier
  (structure, relationship, outcome).
- **1C — counterfactual memories:** each council option that lost becomes a note (`subject = counterfactual`) with
  six sections and the first line `SYNTHETIC COUNTERFACTUAL // this option was never shipped`; never a rival, never
  in claims, never in the session brief or nudges; recall labels it `[note, COUNTERFACTUAL]`.
- **1A — the observer:** `app/src/kbos/observer/` — a prompt hook that only reads a small offer file, and a
  background loop in `kbos up` that tracks drift and stalls per session and prepares offers, one from outside the
  dominant scope. Starts log-only; `kbos observer speak` refuses until 50 labelled offers are at least 70% useful.
  `kbos connect claude-code --hook` installs both hooks.

## Results (measured 2026-11-01, stub provider, no model)
- Whole suite: 907 passed, 2 skipped (`pytest -q quality/tests`, 5 min). New tests: `test_reasoning_gate.py`,
  `test_context_pack.py`, `test_stage_staleness.py`, `test_counterfactual.py`, `test_observer.py` (45 in all).
- `check_icm.py`: clean. `ruff check` on every changed Python file: clean.
- The observer hook: about 0.22 s per prompt on the owner's machine, of which about 0.10 s is Python starting. The plan
  aimed for 0.1 s in total; that isn't reachable while bare Python takes 0.1 s here. The hook itself adds about 0.12 s,
  about 0.07 s of it imports. It makes no model call, embedding or database query.
- **Not measured yet:** the observer's usefulness (it ships log-only; `kbos observer speak` needs 50 labelled offers at
  70%), the needle extractor's recall on real material (the tests use made-up lines), and context packs on a real
  long run (no run in the tests passes half a window). Not run: a live `kbos up` with the observer on, or a council
  against a real model.
- Thresholds are one set in `[observer]`, not one per mode as first planned.

## Not adopted
- Throwaway "ghost builds" of rejected designs on a timer: paid runs on a schedule go against the spending cap.
- Pixel quarantine as code: it stays a habit in the ship-gate playbook.
- A cross-drive symlink farm and the public read-only consult brain: not needed until a pilot asks.

## Checks
`pytest -q`, `python ops/scripts/check_icm.py`, and the hook timed by hand (`python -m kbos observe --for-hook`).
