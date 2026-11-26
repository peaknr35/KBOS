# memory/metamemory/ — decisions about memory

One job: decide what is worth keeping and how much to trust it. `admission.py`: deterministic admission
(explicit / preference / fact / decision / thread), secrets rejected, trust by source, `SCOPE`, the injection gate,
`non_english` (then `Memory._llm_admit` asks the cheap model). `is_request` / `not_a_preference`: questions, requests to
the assistant, reactions ("I hate it"), pasted rules/code and long pastes are never stored as preferences. Later (M29): when recall should abstain, and which
layer failed when an answer was wrong.


## Work here (the contract)
- **Load:** this file, then `admission.py` (what is worth keeping, trust by source), `ladder.py` (the trust level) or `confirm.py` ("Still true?").
- **Skip:** `../retrieval/`; `attribution.py` and `health.py` unless the task is theirs.
- **Process:**
    1. Tune admission rules only against the held-out wordings (`quality/evals/heldout/`), never the batch that reports.
    2. `TRUST_BY_SOURCE` is the trust rule: a new source name is `low` until listed on purpose.
    3. Run `test_memory_trust.py` and the memory evals.
- **Outputs:** code plus a test or a held-out case.
- **Human check:** The owner runs `kbos memory ladder` and `kbos doctor --only "trust"`: the level is the one they chose.
- **System role:** The gate on the memory stock, and the trust ladder. The ladder only suggests moving up, never down, and counts a wrong only when a *proposed* memory is thrown away, so mistakes at `auto` never reach it (audit, 2026-11-10). "Still true?" waits 180 days.
