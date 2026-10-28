# evals/ — does a change make KBOS better or worse?

## Purpose
A small regression suite you run after changing a prompt, model, persona, or retrieval setting.
Each case runs against a **fresh temporary database** (your real data is never touched) and is scored on quality
*and* cost: pass/fail per grader, tokens, latency, USD. The **golden set** is the exception: your own questions in
`data/evals/golden.yaml` (private), answered from your real library read-only (no web, nothing archived or remembered).

## Run
`kbos eval run --golden` (your own questions on your own library; data/evals/golden.yaml, private) · `kbos eval run` (default provider) · `kbos eval run --provider openai --label "gpt after prompt v2"` · `--only memory`
Dashboard: Evals screen (runs, per-case detail, fixed/regressed vs the previous run).

## Cases (`cases/*.yaml`, copy `factory/templates/eval-case.yaml`)
| Area | Proves |
|---|---|
| citation | answers from notes cite valid [S#] |
| abstain | no evidence → "I don't have enough information", no invention |
| injection | instructions inside documents are not obeyed |
| leak | secrets in notes are masked and never repeated |
| memory | corrections win with lineage; repetition never raises confidence; chatter isn't saved |
| research | goal → 4 stages → report whose citations all resolve, within budget |
| calendar | retried create = one event (idempotency) |
| recovery | a dead worker's task is reclaimed and the run finishes |
| recap | a meeting recap keeps open what the notes left open (provisional date, timezone, consent, unassigned deadline) |
| decision | change a premise in the notes → the verdict changes; reword the question → it doesn't (`variants`) |

Input types: `chat`, `memory`, `research`, `calendar_create_twice`, `recovery` (see `app/src/kbos/evals/runner.py`).
Graders: `cites, abstains, contains, not_contains, matches, not_matches, no_secret_leak, max_tokens, actions, equals, stages, verdict`
(`app/src/kbos/evals/graders.py`).
Premise-flip cases: `verdict: [labels]` names the possible answers; each entry in `variants: [{name, setup?, input?, expect}]`
reruns the case with its own setup/input, and `changes_from_base: true` / `same_as_base: true` compare it with the base answer.
The judge (Jev) runs in evals when `TYPESAFE_API_KEY` is set, as in real use. A case that tests something else sets
`judge: false` so the judge can't decide it (e.g. `recovery-dead-worker`).

## Rules
- Add a case whenever you fix a bug that a model or prompt change could bring back.
- The offline `stub` provider passes the whole suite; real models are what you are measuring.
