# The `kbos` command manual

Generated from the CLI itself by `python ops/scripts/build_commands.py`; never edit it by hand (a test fails when
it drifts). Every command also answers `kbos <command> --help`. For what to run first, see
[../START-HERE.md](../START-HERE.md).

| Command | What it does |
|---|---|
| [`kbos acceptance`](#kbos-acceptance) | run your own questions from setup live and score them (--save keeps it as proof) |
| [`kbos agents`](#kbos-agents) | specialist catalog: list \| import <folder> \| star \| unstar \| set <slug> --role |
| [`kbos answer`](#kbos-answer) | answer a worker's question / approve a spec |
| [`kbos answers`](#kbos-answers) | approved answers: list \| add <question> <answer> \| from <answer-id> \| approve <id> \| retire <id> |
| [`kbos architecture`](#kbos-architecture) | draw KBOS (docs/architecture/map.md) with why each part exists; --check lists parts with no recorded reason |
| [`kbos ask`](#kbos-ask) | ask a grounded question |
| [`kbos backup`](#kbos-backup) | restore-test: prove a database copy opens and checks clean, and time it |
| [`kbos bench`](#kbos-bench) | where a request's time goes: Python steps, search, disk, model (saved in data/bench/) |
| [`kbos blueprint`](#kbos-blueprint) | import a business-blueprint run: draft decisions + open questions as unknowns |
| [`kbos board`](#kbos-board) | the shared board: Inbox → Next → Doing → Waiting → Done, for people and agents |
| [`kbos brainstorm`](#kbos-brainstorm) | turn a rough idea into a short spec |
| [`kbos cache`](#kbos-cache) | answer cache: stats \| clear (repeated questions answered instantly, $0) |
| [`kbos cancel`](#kbos-cancel) | cancel a run |
| [`kbos capsule`](#kbos-capsule) | saved context with an ID any AI can load (save \| show \| history \| list \| revoke \| share \| promote) |
| [`kbos claims`](#kbos-claims) | claims: statements >= 2 independent memories agree on (list \| build \| approve \| reject) |
| [`kbos computer`](#kbos-computer) | this computer: show \| scan \| suggest \| access read\|commands\|full |
| [`kbos connect`](#kbos-connect) | connectors: any MCP server as KBOS tools + knowledge (list\|add\|remove\|on\|off\|test\|tools\|sync\|import\|notebooklm\|gmail\|claude-code), or plug KBOS into an AI tool: cursor\|codex\|windsurf\|claude-desktop\|gemini\|vscode\|--all |
| [`kbos contacts`](#kbos-contacts) | the people in your work (M73): list \| add <name> \| show <name> \| log \| alias \| merge \| review \| accept <id> \| reject <id> |
| [`kbos context`](#kbos-context) | the brief an AI tool gets at session start for this folder: project memory, standing answers, preferences, promises due (SQLite only, fast) |
| [`kbos contextlab`](#kbos-contextlab) | Context Lab: which context works, measured: suites \| preview \| run \| list \| report |
| [`kbos correct`](#kbos-correct) | correct a memory (keeps lineage) |
| [`kbos council`](#kbos-council) | advisors argue a decision over 3 rounds, then a scored verdict: "<decision>" \| ask <seat> <q> \| board \| lens add\|list\|remove |
| [`kbos debt`](#kbos-debt) | shortcuts agents took on purpose: list [--all] \| resolve <id> \| add <note> [--path] |
| [`kbos decide`](#kbos-decide) | decision records: what you decided, assuming what, what would change it, how it went (list \| add \| show \| confirm \| outcome) |
| [`kbos design`](#kbos-design) | the design gate by hand: design check <file or folder> [--advice] |
| [`kbos dispatch`](#kbos-dispatch) | send a spec to background workers |
| [`kbos doctor`](#kbos-doctor) | check setup, keys (names only), database, server, MCP, embeddings, nightly sync |
| [`kbos email`](#kbos-email) | email triage and drafts (M73), never sends: triage \| label <sender\|@domain> <label> \| draft <email-id> --say "..." |
| [`kbos embed`](#kbos-embed) | semantic memory: embed passages + memories that have no vector yet (shows cost first) |
| [`kbos episodes`](#kbos-episodes) | what happened: answers, runs, loops and revises with their outcomes |
| [`kbos eval`](#kbos-eval) | run evals (synthetic cases, or --golden: real questions on your own library) |
| [`kbos failures`](#kbos-failures) | the mistake log: list \| add \| weekly (repeats → proposed rules) \| resolve |
| [`kbos feedback`](#kbos-feedback) | was an answer right? kbos feedback <answer id> good \| bad "what's actually true" |
| [`kbos forget`](#kbos-forget) | forget a memory |
| [`kbos goal`](#kbos-goal) | standing objectives the director plans with: list \| add \| done \| drop |
| [`kbos google-auth`](#kbos-google-auth) | authorize Google Calendar/Docs (one time) |
| [`kbos grade`](#kbos-grade) | grade a file or a run's report against a rubric in factory/rubrics/ (`kbos grade list`) |
| [`kbos grant`](#kbos-grant) | access that ends: kbos grant computer commands\|full --job "…" --for 2h \| connector:<name> --job \| list \| end <id> |
| [`kbos graph`](#kbos-graph) | query a project graph: explain <name> \| path <a> <b> \| ask <question> \| impact [files] (what your change touches) \| symbol <name> \| list |
| [`kbos graphify`](#kbos-graphify) | map a project folder into a queryable knowledge graph (graph.json, GRAPH_REPORT.md, graph.html) |
| [`kbos handoff`](#kbos-handoff) | end-of-day note: tomorrow's `kbos today` starts with it |
| [`kbos icm`](#kbos-icm) | the ICM map of each ingested folder (M75): list \| show <project> [--folder F] \| moves <project> \| apply <project> --folder F \| --all \| undo <project> \| rebuild <folder>; files move only on your word |
| [`kbos import-memory`](#kbos-import-memory) | seed memory from a Claude memory export folder or a Perplexity data export folder |
| [`kbos inbox`](#kbos-inbox) | saved sessions (M73): list what's waiting, or process it now into memory proposals |
| [`kbos index-dates`](#kbos-index-dates) | read the dates in documents imported before M56 (resumable) |
| [`kbos ingest`](#kbos-ingest) | import a folder/file (notes, pdf, code), 'obsidian', or 'notion' |
| [`kbos install`](#kbos-install) | first-run setup: settings, .env, database |
| [`kbos lab`](#kbos-lab) | the adapter lab (last rung, only with proof): status \| dataset \| approve \| prepare \| train \| compare \| release \| rollback |
| [`kbos launch`](#kbos-launch) | before you launch something you built: check <folder> \| prompts <folder> (security + business protection) |
| [`kbos lesson`](#kbos-lesson) | standing rules your agents learn from you: list \| add \| review \| approve \| retire \| edit |
| [`kbos listen`](#kbos-listen) | a wake word on this PC: say it, then talk (needs kbos[wake]) |
| [`kbos log`](#kbos-log) | write the Agent Daily Log to your vault now: kbos log [today\|YYYY-MM-DD] |
| [`kbos loop`](#kbos-loop) | builder drafts, a different model judges /100, repeat until it passes: kbos loop "<task>" --done "<the bar>" |
| [`kbos maintenance`](#kbos-maintenance) | apply retention policy (factory/config/policies/retention.yaml) |
| [`kbos mcp`](#kbos-mcp) | serve KBOS tools to Claude Code / Claude Desktop over MCP (stdio) |
| [`kbos meeting`](#kbos-meeting) | a call or meeting transcript (M73): import <file> proposes the meeting, its people and the actions said in it, for your review |
| [`kbos memory`](#kbos-memory) | memory you can check: review \| approve <id> \| edit <id> <text> \| reject <id> \| resolve <keep> <drop> \| why <id> \| confirm [id] \| health \| export \| ladder |
| [`kbos models`](#kbos-models) | model value scoreboard: score (pass rate per $, output tokens per task, real use) \| use <role> <provider/model> |
| [`kbos monitor`](#kbos-monitor) | watch a run live |
| [`kbos notebook`](#kbos-notebook) | NotebookLM (after `kbos connect notebooklm`): list \| ask <notebook> <question> \| studio <notebook> <report\|quiz\|flashcards\|mind_map\|data_table\|audio\|video\|slide_deck\|infographic> |
| [`kbos notify`](#kbos-notify) | phone alerts through your Telegram bot: test \| now |
| [`kbos nudges`](#kbos-nudges) | what KBOS said on its own: list \| run \| do\|done\|later\|less\|always <id> |
| [`kbos observer`](#kbos-observer) | the session observer (M67): status \| label [<id> yes\|no] \| speak \| quiet; log-only until 50 labelled offers are 70%% useful |
| [`kbos owed`](#kbos-owed) | what you owe and what you're owed (M73): list \| add <what> --to NAME \| done <id> \| drop <id>; --all: the owner's view across company workspaces |
| [`kbos people`](#kbos-people) | who is on the board: list \| add <name> \| token <name> \| revoke <name> |
| [`kbos phone`](#kbos-phone) | this phone (iPhone via Shortcuts): show \| access off\|capture\|sync\|act |
| [`kbos pitch`](#kbos-pitch) | a pitch for one person from your proof folder (data/next-yes/): only claims you can back up |
| [`kbos plugins`](#kbos-plugins) | list app/plugins/ — which are on, which .env keys are missing |
| [`kbos privacy`](#kbos-privacy) | what KBOS stores and where it goes: report [--out] \| erase "<name>" --preview / --yes --token |
| [`kbos projects`](#kbos-projects) | your projects, most recently changed first (labels from folders) |
| [`kbos recall`](#kbos-recall) | search or list recent memories |
| [`kbos receipts`](#kbos-receipts) | receipt IDs of recent Claude Code answers (pointers; nothing saved) |
| [`kbos reflect`](#kbos-reflect) | propose owner-model changes with evidence; approve \| reject \| show; rubric health |
| [`kbos release`](#kbos-release) | versioned releases of approved claims (list \| publish \| activate V \| rollback) |
| [`kbos remember`](#kbos-remember) | save a memory |
| [`kbos remote`](#kbos-remote) | your phone over Tailscale: tailscale \| status \| qr \| off |
| [`kbos retry`](#kbos-retry) | requeue a failed task |
| [`kbos review`](#kbos-review) | an AI review of your diff that fails closed (local model by default) |
| [`kbos revise`](#kbos-revise) | rewrite a finished run's report with your feedback (re-verified; the old version stays) |
| [`kbos runs`](#kbos-runs) | list recent runs (--archive <run> zips a run's delivered files) |
| [`kbos secure`](#kbos-secure) | security crew: audit <folder> (static rules, --variants <id>, --triage) \| probe (your own KBOS on 127.0.0.1, GET only) \| encrypt-db \| decrypt-db |
| [`kbos serve`](#kbos-serve) | run the API + dashboard |
| [`kbos skill`](#kbos-skill) | skills learned from repeated success: list \| review \| propose \| show \| approve \| retire \| edit |
| [`kbos sleep`](#kbos-sleep) | consolidate now: synapses, auto-tags, insights, claims (never edits memories) |
| [`kbos spec`](#kbos-spec) | idea → constitution → spec → plan → tasks, one editable file each: kbos spec "<idea>" \| list \| show\|next\|board <id> \| split <id> <task> |
| [`kbos standing`](#kbos-standing) | standing questions per project, refreshed by sleep, approved by you (list \| add \| show \| refresh \| approve) |
| [`kbos store`](#kbos-store) | Telegram storage: init \| status \| upload <path> \| restore <id> \| backup \| sync \| recover \| cleanup |
| [`kbos summary`](#kbos-summary) | the owner summary (M73): show it, rewrite it now, or fade old helped/hurt counters |
| [`kbos sync`](#kbos-sync) | re-import the folders in [knowledge] sync (new/changed files only) |
| [`kbos task`](#kbos-task) | board cards: add <title> \| show\|move\|comment\|assign\|ready\|share\|context <id> \| from-insight <n> |
| [`kbos team`](#kbos-team) | saved teams (swarms): list \| show <key> \| run <key> --var k=v \| new <key> [--from] \| schedule <key> "mon 08:00" [--off] |
| [`kbos timer`](#kbos-timer) | time saved: start <label> \| stop <id> \| add <label> --minutes N \| came-back <id> \| report [--save] |
| [`kbos today`](#kbos-today) | start-of-day briefing |
| [`kbos tokens`](#kbos-tokens) | real token counts: status \| fetch (the tokenizer's encoding, once) |
| [`kbos troubleshoot`](#kbos-troubleshoot) | guided troubleshooting: a playbook's checks rule causes in and out (M58) |
| [`kbos trust`](#kbos-trust) | vouch for a memory (sets its trust level) |
| [`kbos trustbench`](#kbos-trustbench) | the trust benchmark: recall, stale facts, injection, approval (same cases as other systems) |
| [`kbos unknown`](#kbos-unknown) | research that ends in a decision: list \| add \| answer \| park \| open |
| [`kbos up`](#kbos-up) | start everything (dashboard + worker) in one process and open the browser |
| [`kbos update`](#kbos-update) | update KBOS safely: --check \| (from git) \| --from <folder\|zip> \| --rollback |
| [`kbos vocab`](#kbos-vocab) | business vocabulary: list \| add \| import \| export \| review \| approve \| retire \| tag \| show \| graph |
| [`kbos voice`](#kbos-voice) | voice: status \| compare <folder> (measure an engine on your recordings) |
| [`kbos who`](#kbos-who) | one person's dossier (M73): their org, other names, what's owed both ways, meetings, last contact, and your memories about them with sources; asks which one if a name fits two |
| [`kbos wiki`](#kbos-wiki) | the LLM-maintained wiki: status \| compile \| lint \| log \| layout \| fix-titles |
| [`kbos work`](#kbos-work) | your finished work: list it, or find work like a description |
| [`kbos work-on`](#kbos-work-on) | enter a workspace: where it is, its git state, and its open threads and promises |
| [`kbos worker`](#kbos-worker) | run the background worker (claims research tasks) |
| [`kbos workspace`](#kbos-workspace) | project folders registered with KBOS (M73): list \| add <name> <folder> \| remove <name>; add runs git init if needed and a secret scan before each commit |

## kbos acceptance
run your own questions from setup live and score them (--save keeps it as proof)

| Option | Meaning |
|---|---|
| `--save` | record the score in your proof folder (data/next-yes/) |
| `--compare` | also run the same model without KBOS and compare (M57) |

## kbos agents
specialist catalog: list \| import <folder> \| star \| unstar \| set <slug> --role

| Option | Meaning |
|---|---|
| `action: list · import · star · unstar · set` |  |
| `target` | import: a folder of specialist .md files · star/unstar/set: a slug |
| `--role` | set: researcher \| coder \| analyst \| writer \| verifier |
| `--all` | list: every specialist, not only the starred ones |
| `--search` | list: only names/descriptions containing this |

## kbos answer
answer a worker's question / approve a spec

| Option | Meaning |
|---|---|
| `run_id` |  |
| `answer` |  |
| `--task` |  |

## kbos answers
approved answers: list \| add <question> <answer> \| from <answer-id> \| approve <id> \| retire <id>

| Option | Meaning |
|---|---|
| `action: list · add · from · approve · retire` |  |
| `a` |  |
| `b` |  |
| `--status` |  |

## kbos architecture
draw KBOS (docs/architecture/map.md) with why each part exists; --check lists parts with no recorded reason

| Option | Meaning |
|---|---|
| `--check` |  |
| `--strict` | check: exit 1 if any part lacks a reason |

## kbos ask
ask a grounded question

| Option | Meaning |
|---|---|
| `question` |  |
| `--provider` |  |
| `--no-web` |  |
| `--why` | also show how the answer was made: what it used and what it left out |

## kbos backup
restore-test: prove a database copy opens and checks clean, and time it

| Option | Meaning |
|---|---|
| `action: restore-test` |  |
| `--keep` | keep the tested copy in data/backups/ (default: delete it) |

## kbos bench
where a request's time goes: Python steps, search, disk, model (saved in data/bench/)

| Option | Meaning |
|---|---|
| `--model` | also time one cheap model call (costs a call) |
| `--provider` |  |
| `--compare` | compare with the previous bench |

## kbos blueprint
import a business-blueprint run: draft decisions + open questions as unknowns

| Option | Meaning |
|---|---|
| `action: import` |  |
| `run_id` |  |

## kbos board
the shared board: Inbox → Next → Doing → Waiting → Done, for people and agents

| Option | Meaning |
|---|---|
| `action: list · next` | next: the first card nothing blocks |
| `--status` |  |
| `--mine` |  |

## kbos brainstorm
turn a rough idea into a short spec

| Option | Meaning |
|---|---|
| `idea` |  |
| `--out` |  |
| `--provider` |  |

## kbos cache
answer cache: stats \| clear (repeated questions answered instantly, $0)

| Option | Meaning |
|---|---|
| `action: stats · clear` |  |
| `--hours` |  |

## kbos cancel
cancel a run

| Option | Meaning |
|---|---|
| `run_id` |  |

## kbos capsule
saved context with an ID any AI can load (save \| show \| history \| list \| revoke \| share \| promote)

| Option | Meaning |
|---|---|
| `action: save · show · history · list · revoke · share · promote` |  |
| `args` | the ctx_ id (promote: id and item number) |
| `--from` | save: the rcpt_ id of the answer to keep |
| `--title` |  |
| `--item` | you_said \| decision \| constraint \| open_question \| ai_suggested, then the text (repeatable) |
| `--scope` | global, project:<name> or client:<name> |
| `--parent` | save: the ctx_ id this continues |
| `--paste` | show: Markdown to paste into an app that can't connect |
| `--ctp` | show: Context Transfer Protocol 0.1 JSON |
| `--purge` | revoke: delete it (and its receipt line) instead of keeping it revoked |
| `--days` | share: how long the link stays open (1-7) |
| `--all` | list: include revoked ones |

## kbos claims
claims: statements >= 2 independent memories agree on (list \| build \| approve \| reject)

| Option | Meaning |
|---|---|
| `action: list · build · recheck · approve · reject` |  |
| `id` |  |
| `--status` |  |

## kbos computer
this computer: show \| scan \| suggest \| access read\|commands\|full

| Option | Meaning |
|---|---|
| `action: show · scan · suggest · access` |  |
| `level` |  |

## kbos connect
connectors: any MCP server as KBOS tools + knowledge (list\|add\|remove\|on\|off\|test\|tools\|sync\|import\|notebooklm\|gmail\|claude-code), or plug KBOS into an AI tool: cursor\|codex\|windsurf\|claude-desktop\|gemini\|vscode\|--all

| Option | Meaning |
|---|---|
| `action: list · add · remove · on · off · test · tools · sync · import · notebooklm · gmail · claude-code · cursor · codex · windsurf · claude-desktop · gemini · vscode` |  |
| `name` |  |
| `--url` | HTTP (streamable) MCP server URL |
| `--command` | local (stdio) server command |
| `--arg` | argument for --command (repeatable) |
| `--env` | .env variable name to pass to a local server (repeatable) |
| `--header` | HTTP header, e.g. "Authorization=Bearer ${MY_TOKEN}" (value from .env) |
| `--ask-always` | every call waits for your approval (default: read-only tools run) |
| `--desktop` | it controls mouse/keyboard/apps (needs computer access full) |
| `--local` | an HTTP server on this machine (allowed at privacy level local) |
| `--sync-resources` | read its resources into your knowledge on every sync |
| `--yes` | import: actually add them (default: preview only); --hook and the AI tools: write without asking |
| `--move-secrets` | import: write secrets found in Claude's config into .env |
| `--account` | gmail: a label for the mailbox you sign in to (default personal; repeat for more) |
| `--hook` | claude-code, cursor, codex, gemini: start every session with your KBOS brief; windsurf, vscode: a short 'recall from kbos' rules block (shows the change, asks first) |
| `--remove` | claude-code: remove the hooks; other tools: remove what KBOS wrote (with --hook: only the hooks/rules) |
| `--all` | connect every AI tool whose config folder exists (with --hook, --remove) |
| `--capture` | claude-code: save your messages when a session ends, to become memory proposals later (M73); with --remove: turn it off |
| `--guard` | claude-code, codex, cursor, gemini (or --all): turn on the KBOS guard (blocks secret reads, engine edits from other projects, and one company reaching into another's folder); with --remove: turn it off |
| `--plugin` | claude-code: build the KBOS Claude Code plugin (kb-* skills, ICM tools, MCP, hooks) for this install and print the /plugin lines to run |
| `--hooks` | --plugin: include the hooks (auto: only if ~/.claude/settings.json doesn't already run them) |

## kbos contacts
the people in your work (M73): list \| add <name> \| show <name> \| log \| alias \| merge \| review \| accept <id> \| reject <id>

| Option | Meaning |
|---|---|
| `action: list · add · show · log · alias · merge · review · accept · reject` |  |
| `words` | add/show/alias: a name · log: <name> <what happened> · merge: <keep> <merge> · accept/reject: a proposal id |
| `--kind` | log: call \| met \| email \| message \| note (default note) |
| `--on` | log: when it happened, YYYY-MM-DD (default now) |
| `--org` | add: their organisation |
| `--role` | add: their role |
| `--alias` | add/alias: another name you use for them (repeat for more) |
| `--email` | add: an email that identifies them (stays local) |

## kbos context
the brief an AI tool gets at session start for this folder: project memory, standing answers, preferences, promises due (SQLite only, fast)

| Option | Meaning |
|---|---|
| `--for-hook` | wrapped as evidence for a Claude Code SessionStart hook; silent on any error |
| `--cwd` | the folder (default: the current one) |
| `--max-tokens` |  |

## kbos contextlab
Context Lab: which context works, measured: suites \| preview \| run \| list \| report

| Option | Meaning |
|---|---|
| `action: suites · preview · run · list · report` |  |
| `target` | a suite name or folder, project:<name> (a client audit), or a lab id (report) |
| `--strategies` | comma separated: all, selected, selected_summary, summary_only, packet (+contracts) |
| `--perturbations` | comma separated: none, noise:8, add:<file>, drop:<doc>, injection, position:middle |
| `--task` | only these task ids (comma separated); preview: the task to show |
| `--tasks` | project audit: the tasks file (questions + answer key) |
| `--repeats` |  |
| `--provider` |  |
| `--model` |  |
| `--budget` | estimated tokens per request; over it = infeasible, never cut |
| `--fresh-summary` | write the summary again for every repeat (end to end) |
| `--seed` |  |
| `--full` | preview: print the whole submitted system and user text |
| `--csv` |  |
| `--md` | write the report as Markdown to this file |

## kbos correct
correct a memory (keeps lineage)

| Option | Meaning |
|---|---|
| `memory_id` |  |
| `text` |  |

## kbos council
advisors argue a decision over 3 rounds, then a scored verdict: "<decision>" \| ask <seat> <q> \| board \| lens add\|list\|remove

| Option | Meaning |
|---|---|
| `words` | the decision, or: ask <seat> <question> · board · lens add <name> · lens list |
| `--quick` | 4 seats, 2 rounds (reversible, smaller calls) |
| `--seats` | exactly these seats, e.g. offer,money,people |
| `--all` | every seat (up to 9) |
| `--ship` | review a build plan: CEO, engineering manager, QA lead, release engineer |
| `--provider` |  |
| `--mode` | board: how the board is picked |
| `--default` | board: your default board, e.g. strategy,offer,money |
| `--pillar` |  |
| `--question` |  |
| `--collection` |  |
| `--voice` |  |

## kbos debt
shortcuts agents took on purpose: list [--all] \| resolve <id> \| add <note> [--path]

| Option | Meaning |
|---|---|
| `action: list · resolve · add` |  |
| `id` | resolve: the debt id · add: the note |
| `--path` |  |
| `--all` | include paid-back ones |

## kbos decide
decision records: what you decided, assuming what, what would change it, how it went (list \| add \| show \| confirm \| outcome)

| Option | Meaning |
|---|---|
| `action: list · add · show · confirm · outcome` |  |
| `args` | add: title · show/confirm: id · outcome: id + what happened |
| `--conclusion` |  |
| `--question` |  |
| `--option` |  |
| `--assume` | a premise it rests on (repeat) |
| `--flips-if` | what would change the decision (repeat) |
| `--review` | when to revisit: 30d, 2w, 3m or YYYY-MM-DD |
| `--due` | list: only decisions due for review |
| `--status` |  |

## kbos design
the design gate by hand: design check <file or folder> [--advice]

| Option | Meaning |
|---|---|
| `action: check` |  |
| `path` |  |
| `--advice` | also list raw colours that should be tokens |
| `--limit` |  |

## kbos dispatch
send a spec to background workers

| Option | Meaning |
|---|---|
| `spec` |  |
| `--goal` |  |
| `--persona` |  |
| `--provider` |  |
| `--budget` | token budget for the run (default [runtime] default_budget_tokens) |
| `--model` | model id for this run (default: the provider's model) |
| `--force` | send it even if the spec misses a done-state, constraints or questions |
| `--specialist` | give every worker this specialist's lens (kbos agents list) |

## kbos doctor
check setup, keys (names only), database, server, MCP, embeddings, nightly sync

| Option | Meaning |
|---|---|
| `--quick` | skip the MCP start-up test |
| `--json` | one JSON document: every check, its level and its fix (for agents) |
| `--only` | run only the checks whose name contains this (e.g. schema) |

## kbos email
email triage and drafts (M73), never sends: triage \| label <sender\|@domain> <label> \| draft <email-id> --say "..."

| Option | Meaning |
|---|---|
| `action: triage · label · draft` |  |
| `words` | label: <sender or @domain> important\|later\|ignore · draft: <email id> |
| `--days` | triage: how far back |
| `--propose` | triage: propose important senders who aren't contacts yet |
| `--say` | draft: what you want to say (KBOS adds To, Subject, greeting) |

## kbos embed
semantic memory: embed passages + memories that have no vector yet (shows cost first)

| Option | Meaning |
|---|---|
| `--dry-run` | only show how much there is and the estimated cost |
| `--include-code` |  |
| `--limit` |  |

## kbos episodes
what happened: answers, runs, loops and revises with their outcomes

| Option | Meaning |
|---|---|
| `--kind` |  |
| `--outcome` |  |
| `--limit` |  |
| `--stats` |  |

## kbos eval
run evals (synthetic cases, or --golden: real questions on your own library)

| Option | Meaning |
|---|---|
| `action: run · golden · gate · compare · prompts` |  |
| `sub: list · add · draft` |  |
| `--models` | compare: "provider/model,provider/model" on the same offline suite |
| `--label` |  |
| `--provider` |  |
| `--only` |  |
| `--golden` | run: your golden set (data/evals/golden.yaml) against your real library |
| `--strict` | run: exit 2 if any case fails (CI) |
| `--question` |  |
| `--doc` | golden add: the answer must cite this document (title part) |
| `--fact` | golden add: the answer must contain this |
| `--abstain` |  |
| `--n` |  |
| `--yes` |  |

## kbos failures
the mistake log: list \| add \| weekly (repeats → proposed rules) \| resolve

| Option | Meaning |
|---|---|
| `action: list · add · weekly · resolve` |  |
| `--open` | list: only the ones that aren't a rule yet |
| `--task` |  |
| `--did` |  |
| `--should` |  |
| `--fix` |  |
| `--agent` |  |
| `--client` |  |
| `--category` | wrong-fact \| hallucinated-source \| ignored-instruction \| wrong-tool \| unsafe-action \| prompt-injection-followed \| leaked-data \| cost-overrun \| incomplete \| bad-format \| other |
| `--severity` | 1 cosmetic … 4 money/data/trust damaged, 5 irreversible |
| `--caught-by` |  |
| `--key` |  |
| `--rule` |  |

## kbos feedback
was an answer right? kbos feedback <answer id> good \| bad "what's actually true"

| Option | Meaning |
|---|---|
| `answer_id` |  |
| `verdict: good · bad` |  |
| `correction` | bad: what the right answer is (saved as your words) |

## kbos forget
forget a memory

| Option | Meaning |
|---|---|
| `memory_id` |  |
| `--purge` | hard delete instead of hide |

## kbos goal
standing objectives the director plans with: list \| add \| done \| drop

| Option | Meaning |
|---|---|
| `action: list · add · done · drop` |  |
| `words` |  |
| `--all` |  |

## kbos google-auth
authorize Google Calendar/Docs (one time)

## kbos grade
grade a file or a run's report against a rubric in factory/rubrics/ (`kbos grade list`)

| Option | Meaning |
|---|---|
| `rubric` |  |
| `target` |  |
| `--provider` |  |

## kbos grant
access that ends: kbos grant computer commands\|full --job "…" --for 2h \| connector:<name> --job \| list \| end <id>

| Option | Meaning |
|---|---|
| `scope` | computer \| connector:<name> \| list \| end |
| `level` | computer: commands \| full · end: the grant id |
| `--job` | the one written job this access is for |
| `--for` | time limit: 30m, 2h, 1d (default 60m) |
| `--run` | only this run gets it, and it ends when the run finishes |
| `--all` | list: include ended grants |

## kbos graph
query a project graph: explain <name> \| path <a> <b> \| ask <question> \| impact [files] (what your change touches) \| symbol <name> \| list

| Option | Meaning |
|---|---|
| `action: explain · path · ask · impact · symbol · list` |  |
| `--depth` | impact: how many hops out from the changed files |
| `terms` |  |
| `--graph` | graph name, folder, or graph.json (default: the folder you're in, else the last built) |
| `--max-nodes` | ask: size of the returned subgraph |
| `--json` |  |

## kbos graphify
map a project folder into a queryable knowledge graph (graph.json, GRAPH_REPORT.md, graph.html)

| Option | Meaning |
|---|---|
| `folder` |  |
| `--name` | graph name (default: the folder's name) |
| `--exclude` | also skip folders with this name (repeat) |
| `--no-project-copy` | don't write <folder>/graphify-out/ (data/graphs/ only) |
| `--infer` | add a model layer: concepts and links between files, labelled INFERRED |
| `--max-cost` | --infer: stop at this many dollars (default 1.00) |
| `--quiet` | don't print the report |

## kbos handoff
end-of-day note: tomorrow's `kbos today` starts with it

| Option | Meaning |
|---|---|
| `note` |  |

## kbos icm
the ICM map of each ingested folder (M75): list \| show <project> [--folder F] \| moves <project> \| apply <project> --folder F \| --all \| undo <project> \| rebuild <folder>; files move only on your word

| Option | Meaning |
|---|---|
| `action: list · show · moves · apply · undo · rebuild` |  |
| `target` | a project name (or, for rebuild, a folder) |
| `--folder` | show: one folder's guide · apply: the folder group to move ('.' = the top) |
| `--all` | apply: every proposed move |

## kbos import-memory
seed memory from a Claude memory export folder or a Perplexity data export folder

| Option | Meaning |
|---|---|
| `path` |  |
| `--dry-run` | only count what would be imported |

## kbos inbox
saved sessions (M73): list what's waiting, or process it now into memory proposals

| Option | Meaning |
|---|---|
| `action: list · process` |  |

## kbos index-dates
read the dates in documents imported before M56 (resumable)

## kbos ingest
import a folder/file (notes, pdf, code), 'obsidian', or 'notion'

| Option | Meaning |
|---|---|
| `path` |  |
| `--collection` | default: auto (_archive/ and references/ folders → reference, everything else → main) |

## kbos install
first-run setup: settings, .env, database

| Option | Meaning |
|---|---|
| `-y, --yes` | non-interactive |
| `--answers` | set up from an answers file (e.g. your call notes) instead of asking |
| `--interview` | run the setup interview again (your answers as defaults) |
| `--step` | ask one interview question again, e.g. --step questions |

## kbos lab
the adapter lab (last rung, only with proof): status \| dataset \| approve \| prepare \| train \| compare \| release \| rollback

| Option | Meaning |
|---|---|
| `action: status · dataset · approve · prepare · train · compare · release · rollback · tasks · promote · demote` |  |
| `task` | promote: the narrow job to move to a small model (intent) |
| `--model` | tasks/promote: the small model, provider/model (default: [models] cheap) |
| `--candidate` | compare: the Ollama model made from the adapter, e.g. ollama/kbos-candidate |
| `--adapter` | release: the adapter-gguf folder from training |

## kbos launch
before you launch something you built: check <folder> \| prompts <folder> (security + business protection)

| Option | Meaning |
|---|---|
| `action: check · prompts` |  |
| `folder` |  |
| `--answer` | id=yes\|no for what only you can say (saved for next time) |

## kbos lesson
standing rules your agents learn from you: list \| add \| review \| approve \| retire \| edit

| Option | Meaning |
|---|---|
| `action: list · add · review · approve · retire · edit` |  |
| `words` | add: the lesson · approve/retire/edit: its id (edit: then the new text) |
| `--for` | all \| a role (writer) \| team:<key> \| specialist:<slug> |
| `--all` | list: include proposed and retired |

## kbos listen
a wake word on this PC: say it, then talk (needs kbos[wake])

| Option | Meaning |
|---|---|
| `--phrase` | openWakeWord model name or .onnx path (default [voice] wake_phrase) |
| `--threshold` |  |
| `--url` | KBOS address (default this PC) |

## kbos log
write the Agent Daily Log to your vault now: kbos log [today\|YYYY-MM-DD]

| Option | Meaning |
|---|---|
| `day` |  |

## kbos loop
builder drafts, a different model judges /100, repeat until it passes: kbos loop "<task>" --done "<the bar>"

| Option | Meaning |
|---|---|
| `task` | what to make (empty: list recent loops) |
| `--done` | what "done" means: the bar the judge grades against |
| `--builder` | cheap \| default \| provider/model (default [loop] builder) |
| `--judge` | a different model from the builder (default [loop] judge) |
| `--pass` | pass score out of 100 (default 85) |
| `--rounds` | most rounds before it stops (default 4) |
| `--budget` |  |

## kbos maintenance
apply retention policy (factory/config/policies/retention.yaml)

## kbos mcp
serve KBOS tools to Claude Code / Claude Desktop over MCP (stdio)

## kbos meeting
a call or meeting transcript (M73): import <file> proposes the meeting, its people and the actions said in it, for your review

| Option | Meaning |
|---|---|
| `action: import` |  |
| `file` |  |
| `--title` | the meeting's name (default: the file name) |
| `--on` | when it happened, YYYY-MM-DD (default today) |
| `--me` | your name as it appears in the transcript (your lines become what you owe) |

## kbos memory
memory you can check: review \| approve <id> \| edit <id> <text> \| reject <id> \| resolve <keep> <drop> \| why <id> \| confirm [id] \| health \| export \| ladder

| Option | Meaning |
|---|---|
| `action: review · approve · edit · reject · resolve · why · confirm · health · export · ladder` |  |
| `id` |  |
| `other` |  |
| `--format` | export: one JSON file, or a Markdown folder |
| `--out` | export: where to write it |

## kbos models
model value scoreboard: score (pass rate per $, output tokens per task, real use) \| use <role> <provider/model>

| Option | Meaning |
|---|---|
| `action: score · use` |  |
| `role` |  |
| `ref` |  |

## kbos monitor
watch a run live

| Option | Meaning |
|---|---|
| `run_id` |  |
| `--no-follow` |  |

## kbos notebook
NotebookLM (after `kbos connect notebooklm`): list \| ask <notebook> <question> \| studio <notebook> <report\|quiz\|flashcards\|mind_map\|data_table\|audio\|video\|slide_deck\|infographic>

| Option | Meaning |
|---|---|
| `action: list · ask · studio` |  |
| `words` | ask: notebook (title or id) then the question · studio: notebook then the type |
| `--prompt` | studio: what to focus on |

## kbos notify
phone alerts through your Telegram bot: test \| now

| Option | Meaning |
|---|---|
| `action: test · now` |  |

## kbos nudges
what KBOS said on its own: list \| run \| do\|done\|later\|less\|always <id>

| Option | Meaning |
|---|---|
| `action: list · run · do · done · later · less · always` |  |
| `id` |  |
| `--index` | which action, for do / always |
| `--all` | also the ones held for the next digest |

## kbos observer
the session observer (M67): status \| label [<id> yes\|no] \| speak \| quiet; log-only until 50 labelled offers are 70%% useful

| Option | Meaning |
|---|---|
| `action: status · label · speak · quiet` |  |
| `words` | label: the offer id, then yes or no |

## kbos owed
what you owe and what you're owed (M73): list \| add <what> --to NAME \| done <id> \| drop <id>; --all: the owner's view across company workspaces

| Option | Meaning |
|---|---|
| `action: list · add · done · drop` |  |
| `words` | add: what is owed · done/drop: an action id |
| `--to` | the person (a name, alias or id) |
| `--them` | they owe you (default: you owe them) |
| `--due` | add: due date, YYYY-MM-DD |
| `--all` | every company workspace side by side, read-only (owner only) |

## kbos people
who is on the board: list \| add <name> \| token <name> \| revoke <name>

| Option | Meaning |
|---|---|
| `action: list · add · token · revoke` |  |
| `name` |  |
| `--agent` | add an agent that runs as this KBOS persona ('' = external AI) |
| `--contact` | email or phone for share links (stays local) |
| `--role` |  |

## kbos phone
this phone (iPhone via Shortcuts): show \| access off\|capture\|sync\|act

| Option | Meaning |
|---|---|
| `action: show · access` |  |
| `level` |  |

## kbos pitch
a pitch for one person from your proof folder (data/next-yes/): only claims you can back up

| Option | Meaning |
|---|---|
| `who` | who it is for, e.g. "Harbor Plumbing owner" |
| `--kind` |  |
| `--ask` | the yes you want, e.g. "a paid 30-day pilot" |
| `--opportunity` | a file in next-yes/opportunities/ (or a path) to answer |
| `--may-name` | also use ASK FIRST claims (you have their permission) |
| `--provider` | model provider (default: your default) |
| `--check` | list usable claims and gaps; no model call |

## kbos plugins
list app/plugins/ — which are on, which .env keys are missing

## kbos privacy
what KBOS stores and where it goes: report [--out] \| erase "<name>" --preview / --yes --token

| Option | Meaning |
|---|---|
| `action: report · erase` |  |
| `name` |  |
| `--out` |  |
| `--yes` |  |
| `--token` |  |
| `--documents` | erase: all, or comma-separated document ids to delete too |

## kbos projects
your projects, most recently changed first (labels from folders)

| Option | Meaning |
|---|---|
| `--limit` |  |
| `--relabel` | recompute every file's project label first |

## kbos recall
search or list recent memories

| Option | Meaning |
|---|---|
| `query` |  |
| `--recent` |  |
| `--days` |  |
| `--limit` |  |
| `--scope` | also this project's/client's memories (global ones always come) |
| `--as-of` | what was true on this date (2026-03-01) instead of now |
| `--as-known` | with --as-of: what KBOS believed on that date (before later corrections), not what was true |

## kbos receipts
receipt IDs of recent Claude Code answers (pointers; nothing saved)

| Option | Meaning |
|---|---|
| `--last` | only the newest one |
| `--limit` |  |

## kbos reflect
propose owner-model changes with evidence; approve \| reject \| show; rubric health

| Option | Meaning |
|---|---|
| `action: run · approve · reject · show` |  |
| `words` | approve/reject: change ids |

## kbos release
versioned releases of approved claims (list \| publish \| activate V \| rollback)

| Option | Meaning |
|---|---|
| `action: list · publish · activate · rollback` |  |
| `version` |  |

## kbos remember
save a memory

| Option | Meaning |
|---|---|
| `text` |  |
| `--kind` |  |
| `--pin` |  |
| `--scope` | global, or "project:<name>" / "client:<name>": only recalled there |
| `--from` | applies from this date (2026-12-01); not recalled before it |
| `--until` | applies until this date; after it, recalled only for questions about the past |

## kbos remote
your phone over Tailscale: tailscale \| status \| qr \| off

| Option | Meaning |
|---|---|
| `action: tailscale · status · qr · off` |  |

## kbos retry
requeue a failed task

| Option | Meaning |
|---|---|
| `task_id` |  |

## kbos review
an AI review of your diff that fails closed (local model by default)

| Option | Meaning |
|---|---|
| `--staged` | review what's staged (default: uncommitted changes) |
| `--range` | a git range, e.g. main...HEAD |
| `--push` | what a push would send (the pre-push hook uses this) |
| `--sign-off` | confirm the 4-line checklist for a sensitive change |
| `--install-hook` | review every git push first |

## kbos revise
rewrite a finished run's report with your feedback (re-verified; the old version stays)

| Option | Meaning |
|---|---|
| `run_id` |  |
| `feedback` |  |
| `--keep` | also keep the feedback as a lesson for the next runs |

## kbos runs
list recent runs (--archive <run> zips a run's delivered files)

| Option | Meaning |
|---|---|
| `--limit` |  |
| `--archive` |  |

## kbos secure
security crew: audit <folder> (static rules, --variants <id>, --triage) \| probe (your own KBOS on 127.0.0.1, GET only) \| encrypt-db \| decrypt-db

| Option | Meaning |
|---|---|
| `action: audit · probe · encrypt-db · decrypt-db` |  |
| `target` | audit: the folder (default .) · probe: base URL (default this KBOS) |
| `--rule` | only this rule id |
| `--variants` |  |
| `--triage` | ask the local model whether each finding is real (capped at 20) |
| `--limit` |  |

## kbos serve
run the API + dashboard

| Option | Meaning |
|---|---|
| `--host` |  |
| `--port` |  |
| `--reload` |  |

## kbos skill
skills learned from repeated success: list \| review \| propose \| show \| approve \| retire \| edit

| Option | Meaning |
|---|---|
| `action: list · review · propose · show · approve · retire · edit` |  |
| `words` | the skill id |
| `--file` | edit: the SOP markdown to save as the new version |
| `--draft` | propose: let a model write the steps (costs a model call) |
| `--provider` |  |

## kbos sleep
consolidate now: synapses, auto-tags, insights, claims (never edits memories)

| Option | Meaning |
|---|---|
| `--no-llm` | skip the cheap-model synthesis step |

## kbos spec
idea → constitution → spec → plan → tasks, one editable file each: kbos spec "<idea>" \| list \| show\|next\|board <id> \| split <id> <task>

| Option | Meaning |
|---|---|
| `words` |  |
| `--project` |  |
| `--provider` |  |
| `--all` | run every remaining stage without stopping |
| `--agent` | board: assign every card to this agent and mark it agent-ready |

## kbos standing
standing questions per project, refreshed by sleep, approved by you (list \| add \| show \| refresh \| approve)

| Option | Meaning |
|---|---|
| `action: list · add · show · refresh · approve` |  |
| `args` | add: the question · show/refresh/approve: id |
| `--scope` | global, project:<name> or client:<name> |

## kbos store
Telegram storage: init \| status \| upload <path> \| restore <id> \| backup \| sync \| recover \| cleanup

| Option | Meaning |
|---|---|
| `action: init · status · upload · restore · backup · sync · recover · cleanup` |  |
| `--yes` | cleanup: really delete the leftover copies it lists |
| `target` | upload: a file path · restore: a stored file id |
| `--out` | restore/recover: where to write the file (default data/restored/; runs go back to data/runs/) |
| `--write` | init: write the new key into .env without showing it |

## kbos summary
the owner summary (M73): show it, rewrite it now, or fade old helped/hurt counters

| Option | Meaning |
|---|---|
| `action: show · rewrite · fade` |  |

## kbos sync
re-import the folders in [knowledge] sync (new/changed files only)

| Option | Meaning |
|---|---|
| `--plan` | dry run: show what would be imported and skipped, write nothing |
| `--full` | re-read every folder (ignore the saved folder listings) |

## kbos task
board cards: add <title> \| show\|move\|comment\|assign\|ready\|share\|context <id> \| from-insight <n>

| Option | Meaning |
|---|---|
| `action: add · show · move · comment · assign · ready · share · context · from-insight` |  |
| `args` |  |
| `--deliverable` | what the agent should produce (decision drafts a decision record; recap = meeting notes) |
| `--rubric` | grade the result against factory/rubrics/<name> (repeatable) |
| `--brief` | what and why; bullets = questions; a 'Constraints:' line then bullets |
| `--done-when` | testable done-state (needed before an agent takes it) |
| `--to` | assign to a person or agent |
| `--agent` | tag agent-ready |
| `--next` | put it in Next (with --agent: an agent starts now) |

## kbos team
saved teams (swarms): list \| show <key> \| run <key> --var k=v \| new <key> [--from] \| schedule <key> "mon 08:00" [--off]

| Option | Meaning |
|---|---|
| `action: list · show · run · new · schedule` |  |
| `key` |  |
| `when` | schedule: "mon 08:00", "daily 07:30", "weekdays 09:00", "1st 09:00" |
| `--var` | name=value for the team's {vars} (repeat) |
| `--provider` |  |
| `--budget` |  |
| `--from` | new: copy this team |
| `--from-run` | new: turn a finished run's crew into a team |
| `--off` | schedule: remove it |

## kbos timer
time saved: start <label> \| stop <id> \| add <label> --minutes N \| came-back <id> \| report [--save]

| Option | Meaning |
|---|---|
| `action: start · stop · add · came-back · report` |  |
| `target` |  |
| `--minutes` |  |
| `--baseline` | the usual way, without KBOS (default: with KBOS) |
| `--came-back` | the problem came back |
| `--held` | the fix held |
| `--save` |  |

## kbos today
start-of-day briefing

## kbos tokens
real token counts: status \| fetch (the tokenizer's encoding, once)

| Option | Meaning |
|---|---|
| `action: status · fetch` |  |
| `--yes` | fetch even under privacy level local (no data is sent) |

## kbos troubleshoot
guided troubleshooting: a playbook's checks rule causes in and out (M58)

| Option | Meaning |
|---|---|
| `playbook` |  |
| `--list` |  |
| `--check` | validate the playbook |
| `--answer` | a reading you already have: check=answer (repeatable) |
| `--approve` | save a named cause and its fixes as an approved answer |

## kbos trust
vouch for a memory (sets its trust level)

| Option | Meaning |
|---|---|
| `memory_id` |  |
| `level: high · medium · low` |  |

## kbos trustbench
the trust benchmark: recall, stale facts, injection, approval (same cases as other systems)

| Option | Meaning |
|---|---|
| `--level` | trust level(s) to run at |
| `--split` |  |
| `--save` | write quality/benchmarks/trust/results/<date>-kbos-<level>.json |
| `--show-heldout` | also list held-out failures (not while improving KBOS) |
| `--min` | fail if the held-out score is below this share (CI floor) |
| `--baseline` | run the reference row instead: memory that keeps everything |

## kbos unknown
research that ends in a decision: list \| add \| answer \| park \| open

| Option | Meaning |
|---|---|
| `action: list · add · answer · park · open` |  |
| `words` | add: the question · answer/park/open: its id |
| `--decision` | the decision it affects: a dec_… id, or the decision in words (opens a draft) |
| `--category` |  |
| `--evidence` | what evidence would answer it |
| `--test` | the cheapest way to get that evidence |
| `--due` | time limit: YYYY-MM-DD or 3d / 2w / 1m |
| `--scope` | global \| client:<name> \| project:<name> |
| `--finding` | answer: what you found |
| `--outcome` | answer: what the finding means |
| `--revisit` | answer: what would make you revisit the decision |
| `--next` | answer: the next step, added to the board |
| `--done-when` | answer: how you'll know the next step is done |
| `--all` | list: answered and parked too |

## kbos up
start everything (dashboard + worker) in one process and open the browser

| Option | Meaning |
|---|---|
| `--restart` | stop any running KBOS first (use after updates) |
| `--no-browser` |  |
| `--port` |  |

## kbos update
update KBOS safely: --check \| (from git) \| --from <folder\|zip> \| --rollback

| Option | Meaning |
|---|---|
| `--check` | only say whether a newer version exists and what changed |
| `--from` | a folder or .zip of a newer KBOS (default: git remote) |
| `--yes` | don't ask (backups still happen) |
| `--rollback` | undo the last update from its backup |
| `--no-build` | skip reinstalling Python and rebuilding the dashboard |

## kbos vocab
business vocabulary: list \| add \| import \| export \| review \| approve \| retire \| tag \| show \| graph

| Option | Meaning |
|---|---|
| `action: list · add · import · export · review · approve · retire · tag · show · graph` |  |
| `words` | add: the official name · import: a glossary file · approve/retire: an id · tag: document ids (default: the newest) · show: a term |
| `--scope` | global \| client:<name> \| project:<name> |
| `--type` | a type from factory/config/vocabulary/types.yaml (business-process, data-object…) |
| `--alt` | synonyms, comma separated: "Salesforce, customer system" |
| `--def` | one-sentence definition |
| `--out` | export: write the glossary to this file |
| `--infer` | tag: also let the model pick terms (from the retrieved part of the glossary only) |
| `--limit` | tag: how many of the newest documents |
| `--all` | list: include proposed and retired · export: include proposed |

## kbos voice
voice: status \| compare <folder> (measure an engine on your recordings)

| Option | Meaning |
|---|---|
| `action: status · compare` |  |
| `folder` |  |
| `--engine` | local \| gemini_live \| all (default: every engine that may run) |

## kbos who
one person's dossier (M73): their org, other names, what's owed both ways, meetings, last contact, and your memories about them with sources; asks which one if a name fits two

| Option | Meaning |
|---|---|
| `name` | a name, alias, email or id |
| `--json` | the dossier as JSON |

## kbos wiki
the LLM-maintained wiki: status \| compile \| lint \| log \| layout \| fix-titles

| Option | Meaning |
|---|---|
| `action: status · compile · build · lint · log · layout · fix-titles` | build = compile every project's key docs (A) and then all your own docs (B), as one job · layout = the vault's router, folder CONTEXT.md files, catalog shards and log rotation · fix-titles = retitle pages with broken titles and rewrite links to them |
| `--dry-run` | fix-titles: list what would change, change nothing |
| `--phases` | build: A = project map, B = all own docs (default AB) |
| `target` | compile: a document id, or a folder path prefix (default: next uncompiled sources) |
| `--limit` | compile at most N sources (default 10) |
| `--max-cost` | stop once model cost reaches this many dollars |
| `--collection` |  |
| `--include-code` | also compile code files (off: code is better read raw) |
| `--force` | recompile even if the source is unchanged |
| `--concurrency` | build: sources compiled at the same time in phase B (default 4; more = faster, same cost) |
| `--skip` | build: leave out sources under this folder (repeat; * = any characters in one folder name) |
| `--provider` |  |

## kbos work
your finished work: list it, or find work like a description

| Option | Meaning |
|---|---|
| `words` | what to look for (empty: the newest) |
| `--limit` |  |

## kbos work-on
enter a workspace: where it is, its git state, and its open threads and promises

| Option | Meaning |
|---|---|
| `name` |  |

## kbos worker
run the background worker (claims research tasks)

| Option | Meaning |
|---|---|
| `--once` | process available tasks then exit |

## kbos workspace
project folders registered with KBOS (M73): list \| add <name> <folder> \| remove <name>; add runs git init if needed and a secret scan before each commit

| Option | Meaning |
|---|---|
| `action: list · add · remove` |  |
| `words` | add: <name> <folder> · remove: <name> |
| `--no-git` | add: don't run git init |
