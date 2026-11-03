# memory/metamemory/ — decisions about memory

One job: decide what is worth keeping and how much to trust it. `admission.py`: deterministic admission
(explicit / preference / fact / decision / thread), secrets rejected, trust by source, `SCOPE`, the injection gate,
`non_english` (then `Memory._llm_admit` asks the cheap model). `is_request` / `not_a_preference`: questions, requests to
the assistant, reactions ("I hate it"), pasted rules/code and long pastes are never stored as preferences. Later (M29): when recall should abstain, and which
layer failed when an answer was wrong. M68: where you live is the `primary_residence` slot (migration 0043 renamed `residence`); preferences store `polarity` (+1/-1). `MemoryCfg.auto_accept` defaults to False (gated with no settings file; the template sets `review`).

- **Human check:** `kbos recall` / the Memory screen show trust and source for every memory.
- **Load / Skip:** load when changing what gets remembered; skip `retrieval/`.
