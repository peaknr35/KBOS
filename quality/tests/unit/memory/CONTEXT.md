# quality/tests/unit/memory/ — tests for what KBOS keeps, recalls and learns: admission, trust, time, claims, decisions, capsules, receipts, the session brief and observer

| File | Covers (`app/src/kbos/…`) |
|---|---|
| `test_semantic.py` | optional embeddings fused into search + recall |
| `test_memory.py` | `memory/`: admission, Memory Echo, corrections, recall profiles, today |
| `test_claims.py` | `memory/semantic/claims.py`: trust, claims, releases, rollback, recheck |
| `test_importers.py` | `memory/semantic/importers.py`: Claude + Perplexity export import |
| `test_neuro.py` | `neuro/`: sleep, synapses, insights, neuromodulators |
| `test_memory_trust.py` | claims need your voice (and vouching promotes), board results low trust, matched-only Hebbian, abstained answers wire nothing, decay/prune, inverted index, scopes, non-English admission |
| `test_episodes.py` | the cognitive loop (M29): episodes append-only + purge cascade + `for_task`; feedback grows / shrinks links and helped / hurt, once per answer, corrections saved as your facts; recall abstains below the floor; answers store a trace; lessons need episodes + a test + no counterevidence; 3 bad uses → retirement; every attribution layer |
| `test_admissibility.py` | memory that fits the question (M32): replaced facts only for history questions, expired / not yet / other-scope memories excluded with why, lessons' applies_when / exceptions, the answer trace's excluded + missing |
| `test_unknowns.py` | research that ends in a decision (M35): no decision → later, a decision in words opens a draft, the open queue is capped, answering settles the decision + adds the next step, a decided record is never rewritten, overdue shows on Today |
| `test_skills_promotion.py` | skills from success (M38): 3 independent passes → one proposal, 2 or one split card don't, unapproved / edited skills unused, approved ones reach the run |
| `test_owner_model.py` | the owner model (M38): evidence required, approved only, append-only log, approved preferences are recall's floor, a line whose evidence is gone is proposed for removal |
| `test_decisions.py` | `memory/semantic/decisions.py`: records, review dates, sleep + briefing surface due ones once, outcome → linked memory, run drafts |
| `test_approved_answers.py` | (see the file's docstring) |
| `test_capsules.py` | (see the file's docstring) |
| `test_correction_trust.py` | (see the file's docstring) |
| `test_counterfactual.py` | (see the file's docstring) |
| `test_m59_summary_decay.py` | (see the file's docstring) |
| `test_m60_trust.py` | (see the file's docstring) |
| `test_memory_rest_writer.py` | (see the file's docstring) |
| `test_memory_temporal.py` | (see the file's docstring) |
| `test_memory_time_history.py` | (see the file's docstring) |
| `test_observer.py` | (see the file's docstring) |
| `test_portability.py` | (see the file's docstring) |
| `test_preference_admission.py` | (see the file's docstring) |
| `test_proof.py` | (see the file's docstring) |
| `test_receipt_hook.py` | (see the file's docstring) |
| `test_session_brief.py` | (see the file's docstring) |
| `test_stale_recall.py` | `memory/retrieval/recall.py`: a current sentence that names the value it replaced comes back with that value left out (whole for a history question); "my new <single-value fact> is" is a stated change |

## Work here (the contract)
- **Load:** this file, then the one test file for the code you change (the table says which).
- **Skip:** the other test groups (`../`); other files here unless the table points to them.
- **Process:**
    1. Write the test so it fails without the fix.
    2. After the fix passes, plant the bug back once: the test must go red. Then restore.
    3. Run this folder (`.venv/Scripts/python -m pytest -q quality/tests/unit/memory`), then the whole suite before finishing.
- **Outputs:** a test file here, and its row in the table above.
- **Human check:** The owner reads the test's name and docstring: it says the behaviour in plain words.
- **System role:** part of the balancing loop on code quality (`../../CONTEXT.md`). It only runs when someone runs it.

## Verify
`.venv/Scripts/python -m pytest -q quality/tests/unit/memory`
