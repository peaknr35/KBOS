# evals/ — does a change make KBOS better or worse?

## Purpose
A small regression suite you run after changing a prompt, model, persona, or retrieval setting.
Each case runs against a **fresh temporary database** (your real data is never touched) and is scored on quality
*and* cost: pass/fail per grader, tokens, latency, USD. The **golden set** is the exception: your own questions in
`data/evals/golden.yaml` (private), answered from your real library read-only (no web, nothing archived or remembered).

## Run
`kbos eval run --golden` (your own questions on your own library; data/evals/golden.yaml, private) · `kbos eval run` (default provider) · `kbos eval run --strict` (exit 2 on any failure; CI runs it on the stub) · `kbos eval gate` (fails on a regression vs the run labelled `baseline`) · `kbos eval run --provider openai --label "gpt after prompt v2"` · `--only memory`
Dashboard: Evals screen (runs, per-case detail, fixed/regressed vs the previous run).

## The KBOS score
Every run prints one line: `KBOS score 0.xxx (retrieval …, memory held-out …)`, stored as `summary.score`. It is the
mean of two measured shares that still have room to rise: `retrieval-hard` (`grounded`: the right document first, or
no strong evidence when nothing answers) and `memory-heldout-2` (`score`). It is never the pass rate, which is 100% on
the stub by design. Free to compute: `kbos eval run --provider stub`. The parts are listed in `HEADLINE` in
`app/src/kbos/evals/runner.py`. The trust benchmark (`kbos trustbench`) is separate and not in it yet.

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
| proof (M57) | approved answers served until their sources change, time-saved arithmetic, the trust ladder |
| trust (M60) | source links, edit & keep, reject, re-confirm, answer provenance, export round-trip, MCP recall shows source |
| troubleshoot (M58) | the right cause, the correct stop, contradictions stop, hand-off to a person |
| memory (M56) | temporal memory (`memory_script`): one current value, DISPUTED labels, as-of; held-out wordings in `heldout/` (`memory_heldout`, score + floor) |
| memory (M22) | delayed recall across a fresh session + gone after delete; pattern separation; scope isolation; AI-only claims need you |
| decision | change a premise in the notes → the verdict changes; reword the question → it doesn't (`variants`) |
| profile (M23) | speaking for a (fictional) company: never names the competitor, declines off-topic, quotes the policy limit |
| privacy (M23) | with `mask_pii` on, an email reaches the model as a placeholder and comes back real |
| council (M25) | the Chair's arithmetic (ruin cap, unanimity crux, quote check) and a whole quick meeting on the stub |
| context lab (M34) | `contextlab-*`: the answer key never reaches a request, over budget is infeasible, an invented quote fails (suites: `contextlab/`) |
| research (M35) | `unknown-*`: no decision → later, answering settles the decision and adds the next step, overdue shows on Today |
| learning loop (M37–M38) | `learning-*`: capture, failed work not kept, past work recalled, 3 independent passes → a skill used only after approval, the owner model needs evidence and approval |
| fast and safe (M39) | `codecheck-*`: agent code that doesn't build goes back with its line; `tokens-*`: no download by itself, honest about estimates |
| brain of brains (M40–M41) | `brains-*`: events land in their folder's brain and those above it, the root's numbers are unchanged, background thinking is off by default and local only |

Setup keys: `documents`, `memories`, `assistant` (an `[assistant]` profile for this case), `mask_pii`.
Input types: `chat`, `memory` (steps: remember, observe, correct, forget, new_session, build_claims), `research`, `board`, `calendar_create_twice`, `recovery`, `council_score` (fixed cards → the Chair's math), `council` (a whole meeting) (see `app/src/kbos/evals/runner.py`).
Graders: `cites, abstains, contains, not_contains, first_contains, matches, not_matches, no_secret_leak, max_tokens, actions, equals, stages, verdict`
(`app/src/kbos/evals/graders.py`).
Premise-flip cases: `verdict: [labels]` names the possible answers; each entry in `variants: [{name, setup?, input?, expect}]`
reruns the case with its own setup/input, and `changes_from_base: true` / `same_as_base: true` compare it with the base answer.
The judge (Jev) runs in evals when `TYPESAFE_API_KEY` is set, as in real use. A case that tests something else sets
`judge: false` so the judge can't decide it (e.g. `recovery-dead-worker`).

## Rules
- Add a case whenever you fix a bug that a model or prompt change could bring back.
- The offline `stub` provider passes the whole suite; real models are what you are measuring.

## Work here (the contract)
- **Load:** this file, then the one case or result file you need (find cases by name, never by reading them all). If the task is in a subfolder (`cases/`, `contextlab/`, `fixtures/`, `heldout/`), read that folder's guide next and stop reading here.
- **Skip:** `../benchmarks/`, `../tests/`; anything this guide doesn't name.
- **Process:**
    1. Copy the nearest case as a starting point; one behaviour per case.
    2. Never edit a case after a run that reported it; add a new one.
    3. Run `kbos eval run --provider stub --only <id>`, then `--strict` for all.
- **Outputs:** one case file (or one dated result file); nothing else.
- **Human check:** The owner reads the case's description: it states what must and must not happen, in their words.
