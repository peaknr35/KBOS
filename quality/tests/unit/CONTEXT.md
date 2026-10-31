# quality/tests/unit/ — one file per subsystem

| File | Covers (`app/src/kbos/…`) |
|---|---|
| `test_providers.py` | `providers/`: wire formats, streaming, usage + cost, BYOK, privacy block |
| `test_auth.py` | `api/` auth: token, localhost exemption, tunnel domain without a token refused, public mode, log redaction |
| `test_budget.py` | `budget.py`: daily dollar/token cap pauses workers and resumes, free providers counted by tokens, Today line |
| `test_golden.py` | `evals/golden.py`: right document, facts, abstention on the real database, nothing archived, diff vs last run |
| `test_storage.py` | `storage/`: migrations, read-only start while another process writes |
| `test_storage_remote.py` | `storage_remote/`: Telegram file storage (mocked) |
| `test_knowledge.py` | `knowledge/`: ingest, collections, project labels, secret masking, evidence budget |
| `test_planner.py` | `knowledge/planner.py`: smart import plan (docs always, code budgeted, outside repos as reference) |
| `test_parallel_import.py` | big imports parse in worker processes with results identical to serial |
| `test_search_scale.py` | big-library search reads covering indexes, never passage rows, with results identical to the plain join |
| `test_knowledge_screen.py` | the Knowledge screen's newest-documents list: identical to the old query, reads the ingested_at index |
| `test_brain_item.py` | a clicked brain neuron opens the same item as the ordered list, which reads its index |
| `test_semantic.py` | optional embeddings fused into search + recall |
| `test_memory.py` | `memory/`: admission, Memory Echo, corrections, recall profiles, today |
| `test_claims.py` | `memory/semantic/claims.py`: trust, claims, releases, rollback, recheck |
| `test_importers.py` | `memory/semantic/importers.py`: Claude + Perplexity export import |
| `test_neuro.py` | `neuro/`: sleep, synapses, insights, neuromodulators |
| `test_jobs.py` | `jobs.py`: progress, one-at-a-time lock |
| `test_judge.py` | `judge/`: Jev questions + heuristic fallback |
| `test_tools.py` | `tools/`: calendar, sandbox, HTML sanitizing, SSRF guard, Docs, Notion, WhatsApp |
| `test_verifier_logic.py` | verifier reasoning check: logic/causal fail, assumptions pass and are written into the report |
| `test_delegatable.py` | `schemas.delegatable`: bare specs bounce with what's missing, drafted specs pass, `done_when`/`rubrics` round-trip |
| `test_rubrics.py` | `runtime/rubrics.py`: shipped rubrics load with output contracts, verifier block, `grade` |
| `test_native_connectors.py` | `connectors/gmail.py` (mocked Gmail API: quotes/HTML stripped, login mail skipped + removed, historyId/account watermarks, privacy local) and `claude_code.py` (sample jsonl: trimming, re-read only on change, retention hint) |
| `test_connectors.py` | `connectors/` against a real stdio server (`fake_mcp_server.py`): discovery + approval flags, calls, env keys, gates, sync, Claude import without secrets |
| `test_computer.py` | `computer/`: profile skips private places, scan, suggest, access levels, command allow/deny, files stay inside synced folders, owner-only API |
| `test_memory_trust.py` | claims need your voice (and vouching promotes), board results low trust, matched-only Hebbian, abstained answers wire nothing, decay/prune, inverted index, scopes, non-English admission |
| `test_router_cache.py` | easy → cheap model (reason in ledger), hard stays big; cache hit, miss after ingest, none for abstained/follow-ups/TTL 0 |
| `test_profile_pii.py` | masker round trip + streaming, profile block, competitor flag, cloud masking hides PII from the model, local not masked |
| `test_observability.py` | request id in response/usage/log file, `/metrics` owner-only, 429 + Retry-After, heavy bucket, prompt capture opt-in, eval gate |
| `test_provider_fallback.py` | error classes + cooldowns, auto fallback order, a task moves provider without spending an attempt, all-down fails clearly, chat falls back before the first token, an explicit provider never does |
| `test_specialists.py` | agency-style import (roles by division, integrations skipped, idempotent), stars, role override, the director digest, capped lens, `[role @slug]` round trip, the lens reaches the worker before KBOS's rules |
| `test_teams.py` | a team renders seats with specialist, seat model and files; the team cap; a team run delivers its files with router lines; a seat that skips its files is sent back once then held for you; `write_output` stays in the run; the teams / files / inbox / changelog API |
| `test_team_schedule.py` | schedule parsing and slots, fires once per slot (never twice after a restart, never at once when new), skips under the daily cap or while the last run is going |
| `test_update.py` | versions + changelog, folder and .zip updates that never touch `.env` / `data/` / `settings.toml`, the database copy, rollback, `--check` changes nothing |
| `test_notebooklm.py` | the preset's allowlist hides tools, only vouched reads run alone, `read_only` is what lets a tool sync, setup steps when not installed, notebooks → sources sync (unchanged skipped, the cap), ask, Studio into `data/notebooklm/` + the vault (`fake_notebooklm_server.py`) |
| `test_episodes.py` | the cognitive loop (M29): episodes append-only + purge cascade + `for_task`; feedback grows / shrinks links and helped / hurt, once per answer, corrections saved as your facts; recall abstains below the floor; answers store a trace; lessons need episodes + a test + no counterevidence; 3 bad uses → retirement; every attribution layer |
| `test_lab.py` | the adapter lab (M30): refuses until eligible, behaviour dataset (masks details, never trains corrections), held-out split never leaks, behaviour scoring, a regressing adapter never ships, release + rollback |
| `test_vocab.py` | the business vocabulary (M31): synonyms resolve, one label one meaning, scopes never leak, relations checked against the schema, import tags + proposes with why, approval re-tags, frontmatter links, synonym search, the model sees only the retrieved glossary, the graph, wiki official names |
| `test_admissibility.py` | memory that fits the question (M32): replaced facts only for history questions, expired / not yet / other-scope memories excluded with why, lessons' applies_when / exceptions, the answer trace's excluded + missing |
| `test_evidence_compose.py` | evidence composition (M32): complementary passages beat repeats, missing terms (filler ignored), a wiki page that only repeats its source is dropped, one that adds something is labelled the same source |
| `test_contextlab.py` | Context Lab (M34): each strategy sends exactly what it says, the answer key never reaches a request, an invented quote fails, over budget is infeasible (never cut), the summary only from omitted documents, injection caught, the ICM folder the only difference, the report's best, the packet searches a sandbox |
| `test_unknowns.py` | research that ends in a decision (M35): no decision → later, a decision in words opens a draft, the open queue is capped, answering settles the decision + adds the next step, a decided record is never rewritten, overdue shows on Today |
| `test_blueprint.py` | the business blueprint (M36): decisions.md → draft decisions + unknowns once, both section styles, bad run ids refused, the shipped team's seats and files |
| `test_work_records.py` | capture and recall (M37): a finished run → one searchable record, a failed one isn't kept, verdicts from rubric issues and grades, rubric health, the next similar task sees past work |
| `test_skills_promotion.py` | skills from success (M38): 3 independent passes → one proposal, 2 or one split card don't, unapproved / edited skills unused, approved ones reach the run |
| `test_owner_model.py` | the owner model (M38): evidence required, approved only, append-only log, approved preferences are recall's floor, a line whose evidence is gone is proposed for removal |
| `test_codecheck.py` | the compiler gate (M39): file and line for broken Python / JSON / YAML, ruff's undefined names, missing tools skipped, broken code goes back and gets fixed, clean code passes in one round, code that stays broken is flagged |
| `test_tokens_bench.py` | token counts (M39): no download and the estimate without the encoding, exact with it; `kbos bench` numbers and verdicts that name the real bottleneck |
| `test_brain_tree.py` | a brain of brains (M40): ids and breadcrumbs, the tree follows the folders, events know their brain, a folder's brain has the same numbers limited to its own, a parent hears its child, scoped neuron items |
| `test_spec.py` | the spec pipeline (M42): constitution only at start, all stages end in an acyclic scored task graph, the plan fallback, big tasks must be split, cards wait for dependencies and move on their own, `board.next` |
| `test_security.py` | the security crew (M43): rules find planted problems and skip safe/reviewed ones, secrets masked in reports, variants, the probe refuses other hosts, every KBOS route needs a login |
| `test_build_workflow.py` | M44–M45: the debt ledger and tool, the coder's ladder, the design gate (and codecheck routing UI files to it), diff impact and find_symbol on a built graph, the `--ship` seats |
| `test_brain_senses.py` | senses, nerves, learning, thinking (M41): real items or "nothing yet", nerves from shared terms, insights land in their brain, thinking off by default + local only + labelled |
| `test_station.py` | Station read, a save writes your copy (never factory/) in hallway order, circles / self-hallways / unknown seats / out-of-role tools refused, `grant_ok`, a seat's grant narrows the worker at run time |
| `test_loop.py` | the loop passes after rounds, stops at max rounds or a stall, the judge is never the builder, the judge's reply is checked, files + vault page, the API |
| `test_lessons.py` | scope order + cap, only active lessons reach the prompt (before KBOS's rules), proposals after 3 runs, retire = rollback, `revise --keep`, `team --from-run`, objectives for the director, the API |
| `test_daily_log.py` | the daily note's contents, once per date, rewritten not duplicated |
| `test_notify.py` | Telegram alerts once each, edited when handled, a button answers the right task, forged chat / signature ignored, replies answer questions, quiet hours, no flood |
| `test_remote_auth.py` | the phone door: owner login + tailnet host on the remote port only; the main port unchanged; off by default; `[remote]` saved into settings.toml |
| `test_council.py` | scoring (bands, math, spread, confidence), ruin and one-way-door caps, unanimity + cruxes, card validation, quote removal, a quick council end to end with a decision record, ask mode waits for the owner, roster + lenses |
| `test_durability.py` | atomic writes survive a crash, a timeout kills the process tree, output cap, signed links (no `?token=`) |
| `test_board.py` | `board/`: seeded people, token hashing + revoke, moves, agent-ready + Next, bounce, one run per card, member/viewer limits, claim, card → spec |
| `test_decisions.py` | `memory/semantic/decisions.py`: records, review dates, sleep + briefing surface due ones once, outcome → linked memory, run drafts |
| `test_alphaxiv.py` | `tools/alphaxiv.py`: arguments mapped to alphaXiv tools, results as paper evidence, missing key, approval on save |
| `test_actions.py` | `tools/actions.py` + plugins: http, sheets, sqlite, approvals |
| `test_graphify.py` | `graphify/`: typed edges + provenance on a mixed fixture, skips, cache, explain/path/ask, `--infer`, MCP tools |
| `test_wiki.py` | `wiki/`: compile, lint, log |
| `test_mcp.py` | `mcp/`: tool list, fast start |
| `test_snapshot.py` | `api/snapshot.py`: exact while fast, background refresh once slow, survives a restart |
| `test_prompt_cache.py` | M50: the stable prefix leads and is cached for Anthropic, cached tokens read for both wire formats, cost with and without cached rates |
| `test_scoreboard.py` | M50: pass rate per $, output tokens per task, unpriced models never look free, recommendations, `models use` |
| `test_proactive.py` | M47: the date reader; promises due then slipping; never twice; cap, modes, digests, quiet hours; less of this; tiers; local-only prep; signed Telegram buttons |
| `test_voice.py` | M48: ledger rules and checks, stale versions dropped, stop ≠ cancel, no voice approvals, the API, Telegram voice notes, the wake segmenter, compare |
| `test_architecture.py` | M53: parts and import links, reasons only from ADRs/milestones, the map flags the unexplained |
| `test_small_models.py` | M52: the decision log and its outcomes, no secrets, promotion only with enough labels and a clear win, the prompt-group gate |
| `test_codemode.py` | M51: find_tools by need, catalogs not pasted into prompts, the gateway's refusals, a script returns only its prints + evidence |
| `test_icm_structure.py` | the repo itself: every folder has a contract (`ops/scripts/check_icm.py`) |

Fixtures come from `../conftest.py`. Run one: `.venv/Scripts/python -m pytest -q quality/tests/unit/test_memory.py`
