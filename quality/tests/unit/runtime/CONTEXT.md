# quality/tests/unit/runtime/ — tests for runs, workers, teams, the board, the council, tools, the judge, evals and voice

| File | Covers (`app/src/kbos/…`) |
|---|---|
| `test_budget.py` | `budget.py`: daily dollar/token cap pauses workers and resumes, free providers counted by tokens, Today line |
| `test_golden.py` | `evals/golden.py`: right document, facts, abstention on the real database, nothing archived, diff vs last run |
| `test_planner.py` | `knowledge/planner.py`: smart import plan (docs always, code budgeted, outside repos as reference) |
| `test_jobs.py` | `jobs.py`: progress, one-at-a-time lock |
| `test_judge.py` | `judge/`: Jev questions + heuristic fallback |
| `test_tools.py` | `tools/`: calendar, sandbox, HTML sanitizing, SSRF guard, Docs, Notion, WhatsApp |
| `test_verifier_logic.py` | verifier reasoning check: logic/causal fail, assumptions pass and are written into the report |
| `test_delegatable.py` | `schemas.delegatable`: bare specs bounce with what's missing, drafted specs pass, `done_when`/`rubrics` round-trip |
| `test_rubrics.py` | `runtime/rubrics.py`: shipped rubrics load with output contracts, verifier block, `grade` |
| `test_specialists.py` | agency-style import (roles by division, integrations skipped, idempotent), stars, role override, the director digest, capped lens, `[role @slug]` round trip, the lens reaches the worker before KBOS's rules |
| `test_teams.py` | a team renders seats with specialist, seat model and files; the team cap; a team run delivers its files with router lines; a seat that skips its files is sent back once then held for you; `write_output` stays in the run; the teams / files / inbox / changelog API |
| `test_team_schedule.py` | schedule parsing and slots, fires once per slot (never twice after a restart, never at once when new), skips under the daily cap or while the last run is going |
| `test_lab.py` | the adapter lab (M30): refuses until eligible, behaviour dataset (masks details, never trains corrections), held-out split never leaks, behaviour scoring, a regressing adapter never ships, release + rollback |
| `test_blueprint.py` | the business blueprint (M36): decisions.md → draft decisions + unknowns once, both section styles, bad run ids refused, the shipped team's seats and files |
| `test_work_records.py` | capture and recall (M37): a finished run → one searchable record, a failed one isn't kept, verdicts from rubric issues and grades, rubric health, the next similar task sees past work |
| `test_codecheck.py` | the compiler gate (M39): file and line for broken Python / JSON / YAML, ruff's undefined names, missing tools skipped, broken code goes back and gets fixed, clean code passes in one round, code that stays broken is flagged |
| `test_tokens_bench.py` | token counts (M39): no download and the estimate without the encoding, exact with it; `kbos bench` numbers and verdicts that name the real bottleneck |
| `test_spec.py` | the spec pipeline (M42): constitution only at start, all stages end in an acyclic scored task graph, the plan fallback, big tasks must be split, cards wait for dependencies and move on their own, `board.next` |
| `test_build_workflow.py` | M44–M45: the debt ledger and tool, the coder's ladder, the design gate (and codecheck routing UI files to it), diff impact and find_symbol on a built graph, the `--ship` seats |
| `test_station.py` | Station read, a save writes your copy (never factory/) in hallway order, circles / self-hallways / unknown seats / out-of-role tools refused, `grant_ok`, a seat's grant narrows the worker at run time |
| `test_loop.py` | the loop passes after rounds, stops at max rounds or a stall, the judge is never the builder, the judge's reply is checked, files + vault page, the API |
| `test_lessons.py` | scope order + cap, only active lessons reach the prompt (before KBOS's rules), proposals after 3 runs, retire = rollback, `revise --keep`, `team --from-run`, objectives for the director, the API |
| `test_daily_log.py` | the daily note's contents, once per date, rewritten not duplicated |
| `test_notify.py` | Telegram alerts once each, edited when handled, a button answers the right task, forged chat / signature ignored, replies answer questions, quiet hours, no flood |
| `test_council.py` | scoring (bands, math, spread, confidence), ruin and one-way-door caps, unanimity + cruxes, card validation, quote removal, a quick council end to end with a decision record, ask mode waits for the owner, roster + lenses |
| `test_board.py` | `board/`: seeded people, token hashing + revoke, moves, agent-ready + Next, bounce, one run per card, member/viewer limits, claim, card → spec |
| `test_alphaxiv.py` | `tools/alphaxiv.py`: arguments mapped to alphaXiv tools, results as paper evidence, missing key, approval on save |
| `test_actions.py` | `tools/actions.py` + plugins: http, sheets, sqlite, approvals |
| `test_scoreboard.py` | M50: pass rate per $, output tokens per task, unpriced models never look free, recommendations, `models use` |
| `test_proactive.py` | M47: the date reader; promises due then slipping; never twice; cap, modes, digests, quiet hours; less of this; tiers; local-only prep; signed Telegram buttons |
| `test_voice.py` | M48: ledger rules and checks, stale versions dropped, stop ≠ cancel, no voice approvals, the API, Telegram voice notes, the wake segmenter, compare |
| `test_small_models.py` | M52: the decision log and its outcomes, no secrets, promotion only with enough labels and a clear win, the prompt-group gate |
| `test_codemode.py` | M51: find_tools by need, catalogs not pasted into prompts, the gateway's refusals, a script returns only its prints + evidence |
| `test_audit_fixes.py` | (see the file's docstring) |
| `test_sandbox_group.py` | (see the file's docstring) |
| `test_stage_staleness.py` | (see the file's docstring) |
| `test_troubleshoot.py` | (see the file's docstring) |
| `test_trustbench.py` | (see the file's docstring) |
| `test_voice_live.py` | (see the file's docstring) |

## Work here (the contract)
- **Load:** this file, then the one test file for the code you change (the table says which).
- **Skip:** the other test groups (`../`); other files here unless the table points to them.
- **Process:**
    1. Write the test so it fails without the fix.
    2. After the fix passes, plant the bug back once: the test must go red. Then restore.
    3. Run this folder (`.venv/Scripts/python -m pytest -q quality/tests/unit/runtime`), then the whole suite before finishing.
- **Outputs:** a test file here, and its row in the table above.
- **Human check:** The owner reads the test's name and docstring: it says the behaviour in plain words.
- **System role:** part of the balancing loop on code quality (`../../CONTEXT.md`). It only runs when someone runs it.

## Verify
`.venv/Scripts/python -m pytest -q quality/tests/unit/runtime`
