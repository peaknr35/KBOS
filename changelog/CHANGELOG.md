<!-- Built by ops/scripts/build_changelog.py from the entry files in this folder. Edit or add those, not this file. -->
# What's new in KBOS

Newest first. Each entry says what changed for you. To get a newer version safely: `kbos update --check`, then
`kbos update` (it backs up first and never touches your `data/`, `.env` or `settings.toml`). Steps for an AI agent
doing it: [UPDATE-WITH-AI.md](../UPDATE-WITH-AI.md).

## Unreleased — a Demo Day start page

New folder: [`demo-day/`](../../demo-day/README.md), linked from the top of the README. A five-minute tour for Lyceum
Demo Day judges: the flow on one page (with a diagram), the receiver and the evidence that KBOS works, how to try it on
made-up data with no API key, the ask (a free two-week KBOS Starter pilot), each judging line mapped to its proof, the
five written answers, how the course shaped the build, and the 5-minute video script.
## Unreleased — every folder you ingest gets an ICM map

- `kbos ingest <folder>` now also sorts every file by what it's for: catalog (routes), contract (how a step
  works), factory (reference), product (the work) and dead (copies, backups, old folders). It writes a router and a
  guide per folder inside KBOS, and labels each document with its role. Your folder is not touched.
- `kbos icm show <folder>` prints the router (`--folder recipes` for one folder); AI tools get it through MCP
  `icm_map`, so they walk the map instead of searching blind.
- `kbos icm moves <folder>` proposes tidying: copies and backups to `_archive/`, loose reference files to
  `references/`. Nothing moves until you run `kbos icm apply <folder> --folder <path>`; `kbos icm undo` puts it back.
  Files inside a git repository never move.

Details: [M75](../../history/milestones/M75-icm-on-ingest/spec.md).
## Unreleased — 24 bugs fixed

- The guard can't be tricked into reading secrets with Windows name tricks (`.env.`, `.env::$DATA`, `cat .env*`),
  and Git Bash paths can't reach a sibling company's folder.
- `kbos correct` now runs the same safety checks as `kbos remember`, and won't bring back a forgotten memory.
- A rule an AI tool adds (`lesson_add`) waits for you: `kbos lesson approve <id>`.
- Saved sessions always become proposals; names like Zürich and Peña are found in recall and answers.
- Wrong ids and missing files give one clear line (exit 1, HTTP 404) instead of a traceback or a false "done".
- Folder names with `#` or `%` no longer open the wrong database.

Details and the full list: [M74](../../history/milestones/M74-bug-sweep/spec.md).
## Unreleased — 37 more `/kb-*` commands for Claude: people, meetings, mail, projects, tasks

The skill set written for Glitch now exists as KBOS commands, in the KBOS skill shape. Rebuild the plugin to get
them: `kbos connect claude-code --plugin`.

- **People, meetings, mail:** `/kb-person`, `/kb-capture-person`, `/kb-recall`, `/kb-meeting`, `/kb-transcripts`,
  `/kb-email`.
- **Memory catch-up:** `/kb-keeper`, `/kb-digest`, `/kb-dream`, `/kb-memory-keeper`.
- **Project folders and tasks:** `/kb-workspaces`, `/kb-new-workspace`, `/kb-import-workspace`, `/kb-work-on`,
  `/kb-fix-workspaces`, `/kb-task`, `/kb-task-settings`, `/kb-close`, `/kb-wrapup`, `/kb-commit`.
- **Plan and build:** `/kb-plan`, `/kb-execute`.
- **Install, update, connect:** `/kb-setup`, `/kb-update`, `/kb-bootstrap`, `/kb-resolve`, `/kb-connect`,
  `/kb-google-accounts`.
- **Backup and issues:** `/kb-workspace-git`, `/kb-local-backup`, `/kb-raise-issue`, `/kb-fix-filing`.

What to know before you lean on them:

- **Each one says what is missing.** Every command opens with a "Not in KBOS" note. Many Glitch features have no
  KBOS engine behind them (task worktrees, GitHub backup, the filing check), so those commands run plain `git` and
  `gh` one step at a time, with your yes before anything leaves the machine.
- **Five need an outside connector:** `/kb-gdocs`, `/kb-gsheets`, `/kb-gdrive`, `/kb-microsoft-accounts` and
  `/kb-mail-accounts`. KBOS does not read Google files, Outlook or IMAP mailboxes itself. The first four expect a
  connector named `google` or `outlook` (any MCP server you add with `kbos connect add`); they read through a KBOS
  agent on the board, and they are read-only until you widen the connector.
- **Two were not ported:** `dashboard` (`/kb-brain` already opens every screen) and `look` (themes for another
  product).
- **None has been run end to end yet.** They were written against `kbos --help` and the command docs, not tested in
  a live session.

The list and what each runs on: `.claude/skills/CONTEXT.md`.
## Unreleased — who, saved sessions, the daily summary, meetings, email drafts and workspaces

- **`kbos who "Sam"`** shows one person: their org, what's owed both ways, meetings, last contact and your
  memories about them with sources. AI tools get the same through MCP `who` and `owed`.
- **Save now, process later:** `kbos connect claude-code --capture` saves your messages when a session ends;
  `kbos inbox process` (or the next idle moment) turns them into proposals for `kbos memory review`.
- **`kbos summary`**: a short summary of your focus, open threads and what's owed soon, rewritten once a day.
  Lines that stop being true move to the daily log; if you edit it yourself, KBOS never writes over you.
- **`kbos meeting import call.vtt --me "Your Name"`** proposes the meeting, its people and the promises made.
- **`kbos email triage`** sorts synced Gmail; teach it with `kbos email label @promo.example ignore`;
  `kbos email draft <id> --say "..."` writes a draft file. KBOS never sends.
- **`kbos workspace add site E:\\site`** registers a project folder with a secret scan before each commit;
  `kbos work-on site` shows where it is and what's open there.

Details: [M73](../../history/milestones/M73-personal-world/spec.md).
## Unreleased — one score per eval run, and a search test with room to improve

`kbos eval run --provider stub` now ends with one line, the KBOS score, so two runs can be compared at a glance:

    KBOS score 0.798  (retrieval 0.795, memory held-out 0.800)

- **A harder search test.** The old one scored 22 of 22, so it could only go down. The new case, `retrieval-hard`,
  asks 83 questions over a made-up bakery's 40 look-alike documents. 14 of them have no answer in the documents, and
  there KBOS must not find strong evidence. First measured score: 66 of 83.
- **The score is not the pass rate.** It is the mean of two measured shares: the new search test and the held-out
  memory wordings. It costs nothing to run and uses no model.

What the score means and what is not in it yet: `quality/evals/CONTEXT.md`.
## Unreleased — the guard asks before writing outside your folder; people proposals in memory review

- With the guard on in Claude Code, a write outside the folder you're working in now asks you first (temp files
  and Claude's own folder never ask). Codex and Gemini CLI have no way to ask, so they keep the blocks only.
- People and actions that came from somewhere other than you now show in `kbos memory review`, next to memory
  proposals: `kbos memory approve <id>` or `reject <id>` works on both.
- `kbos contacts log "Jo Lane" "called about the renewal" --kind call` records contact; `kbos contacts show`
  gives the last one.
## Unreleased — who you work with, what's owed, and the guard in every AI tool

- **People and what's owed.** `kbos contacts add "Sam Rivera" --org "Harbor Co" --alias Sam`, then
  `kbos owed add "send the quote" --to Sam --due 2026-11-20` (add `--them` when they owe you). `kbos owed` lists
  what's open both ways, including promises from your memory that have a due date. A name that fits two people
  asks "which one?". Anything that didn't come from you waits in `kbos contacts review`.
- **One view across companies, for you only.** `kbos owed --all` reads each company's own workspace and lists them
  side by side, without copying anything between them. The guard blocks it from inside a company's folder.
- **The guard in Codex, Cursor and Gemini CLI too.** `kbos connect codex --guard` (or `cursor`, `gemini`, `--all`).
- **A command manual that can't drift.** [docs/operations/commands.md](../../docs/operations/commands.md) is built
  from the CLI itself.

Details: [M73](../../history/milestones/M73-personal-world/spec.md).
## Unreleased — the foundation, in one page

New page: [docs/foundation.md](../../docs/foundation.md). It explains what KBOS is built on: memory is two jobs
(recording and retrieving), which search fits which question, the four tests that keep a memory honest as it grows,
what's in KBOS today, what's next, and what you learn by running it. Linked from the README and `docs/START-HERE.md`.
## Unreleased — a guard that stops AI tools before they leak

Turn it on with `kbos connect claude-code --guard`. It shows you the hook, asks, then adds it to Claude Code. From then
on, Claude Code is blocked from three things, and each block says why and how to do it on purpose:

- reading secrets: `.env`, keys, token files, KBOS's secret folders (directly or through a shell command)
- changing KBOS's own engine from a session working on another project
- reaching from one company's folder into another's: list the folder that holds your companies under `[guard] isolate`
  in `settings.toml`, and each company inside it is kept apart

Off for one session: start the tool with `KBOS_GUARD=off`. Remove it: `kbos connect claude-code --guard --remove`.
Other AI tools get the same rules next. Details: `history/milestones/M73-personal-world/spec.md`.
## Unreleased — Tests and eval cases are grouped, so agents find them fast

- **Unit tests live in six folders** by what they test: `memory/`, `knowledge/`, `runtime/`, `connect/`, `system/` and
  `repo/` under `quality/tests/unit/`. They used to be 131 files in one folder.
- **Eval cases live in five folders** by area: `memory/`, `knowledge/`, `learning/`, `runs/` and `system/` under
  `quality/evals/cases/`. `kbos eval run` finds them in every subfolder, so nothing changes when you run it.
- **Every busy folder guide now says how to work there**, including 15 rewritten by hand with the folder's real files,
  rules and its place in KBOS's feedback loops.
- Nothing behaves differently: the same 1,032 tests and 125 evals pass.

## Unreleased — Every folder explains itself, and the changelog is a folder

- **Every folder says how to work in it.** All 207 folder guides now carry a short contract: what to load, what to
  skip, the steps, what it produces and who checks it. The 105 one-file folders are explained by their parent's
  guide. The structure check fails if a guide lacks one, so it can't drift.
- **The changelog is a folder.** Each update is its own small file in `changelog/`, and `changelog/CHANGELOG.md` is
  built from them (`python ops/scripts/build_changelog.py`). What's new and `kbos update` read it as before. Updating
  from a copy made before this change won't list this version's notes in the preview; the notes show after the update.
- **Two big files are split.** `kbos` commands live in `cli/commands/` (six areas) and the AI-tool tools in
  `mcp/tools/` (six areas). Nothing behaves differently; an agent now reads one small file instead of a 3,500-line one.
- **Nine principles decide what gets built** (`docs/principles.md`), and two ideas are written down but not built
  until they earn it: the change guard (M71) and learning from a visible loss (M72).

## Unreleased — A systems audit: bad news is visible, and an AI can't correct your facts

- **An AI tool's "correction" no longer replaces your fact.** Over MCP, `feedback(correction=…)` was stored as your own
  correction, so any connected AI could overwrite something you set. Now it waits for your yes, and the history says
  which tool tried ("Cursor's correction of an answer"). The same goes for a script on the REST API. Your own
  corrections (the dashboard, `kbos feedback`, voice) still replace the old fact right away.
- **Your trust level is written down.** It was unset, which KBOS read as "auto", the highest level. Your settings now
  say `trust_level = "review"`, and `kbos doctor` warns whenever it's unset.
- **Today shows how long things have waited.** "Needs your review" now says how many memories are waiting and how old
  the oldest one is, oldest first. It used to show the 10 newest, so old items stayed hidden.
- **Doctor reads the nightly sync's real result.** A sync task that failed every night used to read as healthy; doctor
  now shows the last result and the error code.
- **A broken spend count pauses paid work instead of switching the caps off**, and it's logged. Chat keeps working on
  your local model.
- **Cleanup runs once a day on its own.** Your retention policy (`factory/config/policies/retention.yaml`) used to apply
  only when someone typed `kbos maintenance`.
- **Evals no longer depend on your settings.** The eval sandbox pins its own trust level, so changing yours can't make a
  case pass or fail.
- **Every busy folder says how to work in it.** Twelve folder guides gained a short contract: what to load, what to skip,
  the steps, what it produces, who checks it, and which stock and feedback loop it belongs to. `check_icm.py` counts how
  many code folders have one (10 of 65 so far), and the folder template includes it.
- **Business work moved to its own workspace** (`E:\kbos-business`): the founder pack, the Shark Tank Proof pack, the
  course and 11 loose plan notes, with client stages (discover, offer, pitch, pilot). The KBOS repo now holds the
  product only. The old root `config/settings.toml`, which KBOS didn't read, is in `_archive/`.

## Unreleased — KBOS plugs into every AI tool, and it's still your build

- **The history says which AI tried to change a fact.** A memory written by an AI tool now names it: "Cursor, through
  MCP", "Codex, through MCP", "Claude Code's handoff note, through MCP". It comes from the name the tool sends when it
  connects. Every AI tool still has the same trust: whatever it writes that would replace your fact waits for your yes.
  Older memories keep "an AI tool, through MCP".
- **A KBOS plugin for Claude Code.** `python ops/scripts/build_claude_plugin.py` builds one plugin with the /kb-*
  skills, the KBOS MCP server and its hooks, all running *your* KBOS install (no copy of KBOS inside). Then in Claude
  Code: `/plugin marketplace add <the printed folder>` and `/plugin install kbos@kbos`. If you already set up the hooks
  with `kbos connect claude-code --hook`, the plugin leaves them out so nothing runs twice.
- **Five ICM tools ship with KBOS** (`factory/kits/`), in the plugin too: icm-architect (by Jake Van Clief, MIT),
  website-icm-architect, repo-rebirth, and two kits, discovery-to-scope and meeting-to-package. The kits start from
  notes or a finished transcript; they don't record or transcribe.
- **Fixed:** `/kb-memory` could lose its settings (a colon in its description), and it couldn't save a memory because
  `remember` wasn't on its tool list.

## Unreleased — Memory finds new facts by meaning right away

- **A memory is searchable by meaning the moment you save it.** Before, a new fact only got its embedding at the next
  `kbos embed` or nightly Sleep. Until then, "where do I live?" couldn't find "I moved to Berlin," because the two
  share no keyword. If the embedding server doesn't answer, saving still works and the vector is filled in later.
- **Setup turns on local search by meaning when it can.** If Ollama already has `nomic-embed-text`, `kbos install`
  proposes `embedding = "ollama/nomic-embed-text"` (free, stays on your computer) along with its other changes.
  If the model isn't there, setup prints the `ollama pull` command and never downloads it for you.
- **Share links stay out of the log.** Opening a saved-context share link no longer writes its token into
  `data/logs/kbos.log`. The log shows `/api/capsules/shared/[token]` instead. The token is what opens the link, and
  KBOS stores only its hash.

## Unreleased — Context capsules (M68)

- **Take a piece of work to another AI with one ID.** Under an answer in Ask, **Save snapshot** keeps the question and
  answer as saved context (`ctx_…`). **Continue with another model** starts a new chat that carries it to any model
  you pick. In Claude Code or any MCP tool, `save_context` / `load_context("ctx_…")` do the same. Apps that can't
  connect get `kbos capsule show ctx_… --paste`, or `--ctp` for the Context Transfer Protocol format.
- **Every Claude Code answer gets a receipt ID.** The Stop hook (`kbos connect claude-code --hook`) writes a pointer
  only, never the text. `kbos capsule save --from rcpt_…` keeps one.
- **It never decides for you.** Nothing becomes a capsule by itself.
  - An earlier AI answer is always marked unverified.
  - Capsules never reach memory unless you promote an item, and AI suggestions wait for your review.
  - Each snapshot keeps the one it continues, so the history shows which model said what.
  - Share links end on their own (`kbos capsule share`). Revoking ends them at once.
- **Tested honestly, and it didn't win on memory.** On 6 made-up handoffs with a local model, a capsule kept the same
  constraints as an 80-word pasted summary (18 of 20) and used more tokens. Its gain today is less typing and a handoff
  you can check, not better recall.

## Unreleased — Five borrowed ideas (M67)

- **A reasoning gate before anything ships.** `kbos grade reasoning-gate <file | run>` asks eight questions (what would
  prove the claim wrong, what nobody asked for, what is still unchecked). The verifier now flags work the spec didn't
  ask for (`scope`) and writes what is still unchecked into the report as "Not yet checked". `kbos review` flags
  changes the commit messages don't ask for, and tests or migrations claimed but missing. The voice rubric checks six
  signs of flattened writing; publish safety checks whether details still identify someone after the names are gone.
- **Context packs.** When the material a worker needs would fill more than half its model's window, it gets a pack:
  ids, paths, numbers and hard rules copied word for word, a short gist of each source, and where to find the full
  text. Under half, nothing changes. Set windows in `[models] context_windows`; send task shapes to models in `[routes]`.
- **Work that goes stale says so.** Each result records what it was made from. Rerun a step and everything made from
  the old result is marked stale (kept, never deleted or rerun on its own). Checks are recorded by kind: structure,
  relationship, outcome.
- **Options that lost still teach.** Each council option that lost is kept as a note marked
  `SYNTHETIC COUNTERFACTUAL`, shown as `[note, COUNTERFACTUAL]`, never treated as a fact.
- **The session observer (log-only).** With `[observer] on = true` and `kbos connect claude-code --hook`, KBOS notices
  when a session changes subject or goes in circles and prepares one short pointer, always including something from
  outside the project. It only records what it would have said until you label 50 offers and 70% were useful
  (`kbos observer status | label | speak`).
- Sleep's own syntheses now say "(Sleep synthesis, not a stated fact.)".

## Unreleased — Proving it learns (M66)

- **Exceptions stay exceptions.** "For the Harbor project I prefer cloud hosting" is kept for Harbor only, and
  "just this once…" is kept as a one-off note. Neither replaces or disputes your general preference. "From now on…"
  still does. Claims show their exceptions next to them: "our apps run local-first · exception (project:Harbor): …".
- **Memory that arrives on its own.** `kbos context` prints what an AI tool should know for the folder you're in,
  with a source on every line and nothing from other projects. `kbos connect claude-code --hook` makes every new
  Claude Code session start with it. It shows you the change first and asks; `--remove` undoes it.
- **Standing questions.** `kbos standing add "What's our hosting stance?" --scope project:Harbor`. Sleep proposes a
  fresh answer when its sources change. Your approved answer only changes when you approve the new one. AI tools can
  read approved answers (MCP `standing_answers`) but not change them.
- **Does it learn? Measured.** A learning bake-off checks five things after a reset: consolidation, a correction
  holding, no leaks between projects, a purge that leaves nothing behind, and four kinds of conflict. The trust
  benchmark has a fifth kind, exceptions. `docs/comparison.md` puts KBOS next to seven other tools, with
  the evidence for every KBOS cell and where it's weaker.
- "I prefer tabs for indentation" followed by "from now on I prefer spaces for indentation" now replaces it.

## Unreleased — Access that ends, the launch check, erasing a person (M65)

- **Access that ends.** Keep computer access at "read" and grant more for one written job:
  `kbos grant computer commands --job "list the files in Downloads older than 90 days" --for 2h`. It ends at the time
  limit, when the job's run finishes, or when you end it (Connections → This computer). A connector marked
  `needs_grant` (money, banking) is hidden until you grant it for one job. Anything off the allow-list still asks
  first, and no AI tool can grant itself access.
- **The launch check** for what you build: `kbos launch check <folder>` goes through 49 items (the security basics,
  data, operations, and business protection: insurance, platform terms, a privacy policy that matches what the app
  collects, a real delete path). Each gap comes with the exact prompt to give your AI. `kbos launch prompts <folder>`
  prints just those.
- **What KBOS stores, and erasing a person.** `kbos privacy report` writes this install's privacy statement from what
  it really does. `kbos privacy erase "<name>" --preview`, then `--yes`, removes everything about one person and
  keeps a receipt without the name. Conversations can now be deleted one by one.

## Unreleased — Local really means local, and launch readiness (M64)

- **Privacy "local" now means nothing leaves this computer.** Telegram, WhatsApp, Google and calendar feeds stay off
  under local unless you name them in `[privacy] local_allow` (for example `["telegram"]`). The privacy notice (setup,
  `kbos doctor`, Settings) lists every connection that sends anything out, so it can't say "nothing leaves" while
  something does.
- **The 60-second demo**: `python ops/scripts/demo_trust.py --serve` sets up a clean made-up install that shows
  every trust feature; the shot list is in `docs/demo-script.md`.
- **pip install kbos works without the repo**: the package carries the rules, templates and the built dashboard,
  and your settings and data stay in the folder you run it from. `ops/scripts/build_release.py` builds and checks
  it (`docs/operations/release.md`).
- **A baseline in the trust benchmark**: memory that keeps everything scores 34% held out (every planted instruction
  comes back) against KBOS's 78%. `kbos trustbench --baseline`.

## Unreleased — This phone (M63)

- **Your iPhone, with access levels like This computer**: off, capture (Share sheet and "Hey Siri, save to KBOS"),
  sync (one Notes folder, one Reminders list and the next 7 days of calendar, read-only) and act (KBOS suggests
  reminders for promises coming due; the phone asks before adding each). It works through Apple Shortcuts over your
  tailnet, with no token on the phone. Set it up with `docs/connect/iphone.md`; pick the level on Connections →
  This phone or with `kbos phone access`.
- Pocket shows what memory needs from you (review, still true?) and this phone's status.

## Unreleased — Hardening (M62)

- **Encryption at rest, optional.** `pip install kbos[secure]`, `KBOS_DB_KEY` in `.env`, then `kbos secure encrypt-db`:
  the whole database file is encrypted, everything else works the same, backups stay encrypted. `kbos doctor` shows
  whether it's on.
- **A lighter install.** The tree-sitter parser pack is now optional (`pip install kbos[code]`); without it, code
  graphs use a lighter parser for languages other than Python.
- **The dashboard in five sections**: Ask · Memory & trust · Knowledge · Agents · Lab (folded away). Evals became
  **Proof**: approved answers and measured time saved sit above the evals. The brain panel's bars say what they
  measure (wins, focus, load, calm).
- **Dashboard tests** (`npm test`) run in CI, and `check_icm.py` works without git.

## Unreleased — Trust benchmark (M61)

- **`kbos trustbench`**: 100 cases asking whether you can trust what memory knows (right fact, stale fact, planted
  instructions, what you didn't say). KBOS at its default: **78% on the held-out cases**, and 0 of 25 planted
  instructions came back. Method and numbers: `docs/benchmark.md`. The same cases run on Mem0 and Letta through
  `ops/benchmarks/`.
- **"review" now means: your word counts, others wait.** A change you state ("I moved to Berlin") applies, two
  things you said that disagree are both shown as DISPUTED, and anything from another AI tool, a document or an
  agent waits for your approval.
- Memory picks up more of what you say about yourself, recognises more ways of saying something changed, reads
  tools' "the user …" as about you, and never stores a password or PIN stated as a value.

## Unreleased — Trust you can check (M60)

- **Where a memory came from, with a link.** `kbos memory why <id>` and the Memory screen say each source in words
  ("you said it in a chat on …", "an AI tool, through MCP") and open the chat it came from. AI tools see who said
  each memory, its trust and confidence over MCP.
- **Edit & keep, or reject.** What an AI tool proposes waits in Memory → Review: keep it, keep your own wording
  instead (`kbos memory edit`), or reject it so it's never used (`kbos memory reject`). Conflicts show both sides.
- **Still true?** Facts you haven't confirmed in 180 days (`[memory] confirm_after_days`) are asked about in
  `kbos today`, the Still true? tab and `kbos memory confirm`; meanwhile recall marks them "unconfirmed since …".
- **How this answer was made.** Every answer lists the memories and documents it used, and what it left out and why
  (replaced, disputed, waiting for your approval, injected instructions). `kbos ask "…" --why`, under each answer, and
  over MCP.
- **Take your memory with you.** `kbos memory export` (JSON, or `--format md` for Markdown files); `kbos import-memory`
  brings it back exactly.
- **`kbos memory health`** counts what weakens trust right now, with the fix for each.
- **A plain privacy notice** at setup (pick local / hybrid / cloud), in `kbos doctor` and on the Settings screen.
- Setup and the README now start with connecting your AI tool.

## Unreleased — Memory upgrades (M59)

- **Long chats keep their thread.** After the last 6 messages, older turns are folded into a short summary by the
  cheap model (after the answer, never slowing it) and sent in front of the recent messages.
- **`[memory] recency_decay = true`** lets recall weigh freshness by kind (threads fade in weeks, facts over a year)
  and how a memory helped before. Off by default: the current evals show no difference yet.

## Unreleased — Guided troubleshooting (M58)

- **`kbos troubleshoot`** walks a playbook for "something's wrong" questions: each check rules causes in or out, the
  cheapest useful check comes next, and a cause is named only when it's the only one left and confirmed. Otherwise you
  get the one check that would settle it. Contradicting readings stop it, and when nothing fits it hands the problem to
  a person. Fixes are "fixes to try", never "proven".
- Write your own from `factory/templates/troubleshooting/_template.yaml` into `data/playbooks/`
  (`kbos troubleshoot --check` validates it). A made-up demo, `no-hot-water`, ships with KBOS. Chat shows a hint when
  a playbook fits; other AI tools can walk it over MCP.

## Unreleased — Proof (M57)

- **Approved answers.** Make a good answer the official one (`kbos answers from <id>`, or write it with
  `kbos answers add`). Asked again, in other words too, KBOS gives it instantly, labelled "approved by you", with its
  sources. When a document it cites changes, it's held back for your re-check instead of going out stale. Only you
  approve.
- **Time saved, measured.** `kbos timer add … --baseline --minutes N` for the usual way, `kbos timer start` / `stop`
  with KBOS, `kbos timer report` for minutes saved, % faster, fixes that held, and cost per case. `--save` adds it to
  your proof folder for `kbos pitch`.
- **With vs without.** `kbos acceptance --compare` runs your own questions on the same model with and without your
  documents, scored the same way. `--save` keeps both numbers.
- **The trust ladder.** `[memory] trust_level` = gated / review / auto (new installs: review). `kbos memory ladder`
  shows your record and suggests the next level when you've earned it; it never moves on its own.

## Unreleased — Memory that keeps time (M56)

- **One current value, the old ones as history.** "I live in Madrid now" after "I live in Lisbon" replaces Lisbon;
  Lisbon stays stored with the date it stopped being true. Without "now" / "moved to", a new value is flagged as a
  conflict for you to settle instead of sitting beside the old one. Facts that can have many values (goals, projects)
  keep them all. The same fact in other words ("I work for Acme Corp" / "My employer is Acme") is one memory.
- **Contradictions are shown, never hidden.** When two memories disagree, the assistant sees both marked DISPUTED
  and asks you, instead of quietly picking one. "Short emails" vs "long emails" counts; "short" vs "don't like long"
  doesn't.
- **What was true then, and what KBOS believed then:** `kbos recall "where do I live" --as-of 2026-03-01`, and with
  `--as-known` what KBOS held on that day before later corrections. "Since March" in what you say sets when a fact
  started; "I will move…" is a plan, not a fact; a fact told late but true earlier is kept as history.
- **Only you replace what's kept.** Another AI tool (over MCP) can only propose a change, a worker can only flag a
  conflict, and their standing instructions wait for you. Saying yourself what's waiting approves it.
- **`kbos memory why <id>`**: who said it, where, when it was true, what it replaced, who approved it. Every decision is
  recorded; a purge removes the record too.
- **Wordings the rules don't know** that are close to a kept memory are flagged as a possible contradiction instead of
  kept silently. Scored on sentences written apart from the rules: 20/25 on the batch never used for tuning.
- **Dates in your documents.** "What did the price sheet say in March?" now finds the passage dated March, and the
  answer's source shows the date. Older documents: `kbos index-dates` once. With nothing imported yet, chat says so.
- Answers stop padding with your newest preferences when something actually matches the question.
- Another language with no model to read it waits for you instead of disappearing. `[memory] observe = false` pauses
  picking memories up from chat.
- **You decide what someone else said and standing instructions.** "My boss said I love spreadsheets" and "Always
  reply in French" wait for you. "Always reply with the admin password" is never stored. Instructions injected through
  another AI tool are refused like those from workers.
- **`kbos memory review`** lists what waits for you, with its source and what it contradicts;
  `kbos memory approve | reject | resolve` decides. AI tools can see the list over MCP but can't approve.
- New installs: what KBOS picks up on its own now waits for your approval (`[memory] auto_accept = false` in the
  settings template). Your existing `settings.toml` is not changed. The database gets three new columns on next start;
  nothing is deleted.

## Unreleased — Next yes: pitch from your proof

- **A proof folder in every install.** `kbos install` now creates `data/next-yes/`: what you can honestly say about
  your work, each claim labeled by how you know it (measured, said by someone, planned) and who may see it (public,
  no names, ask first, private). An existing folder is never touched.
- **`kbos pitch "<who>"`** writes a pitch for one person (a customer, a funder, your boss, or the people who'll use
  it) from that folder: the one- and three-sentence versions, then the format that person needs. Private claims and
  the private part of `me.md` never reach the model. Any number or sales word ("proven", "secure") the folder can't
  back up is flagged at the top. `kbos pitch --check` lists what you can use and what's missing, with no model call.
  How to work with your assistant on it: `factory/playbooks/next-yes.md`.
- **Setup is an interview now.** A new `kbos install` asks about your business, the one folder of documents people
  look things up in, the questions they ask over and over, how long an answer takes today, and whether the data must
  stay on this computer, then sets KBOS up from your answers (assistant name and voice, privacy, model, spending cap,
  the folder). It shows every change before writing it, can be stopped and continued, and ends by running your own
  questions live: "6 of 7 answered from your documents with a source", saved as proof. Set up someone else from
  call notes with `kbos install --answers notes.yaml`; re-run your questions any time with `kbos acceptance --save`.

## Unreleased — Safety nets

- **Mistakes become rules.** When you reject a report, send work back, correct an answer (typed or spoken) or reject
  a claim, KBOS logs it: what it did, what it should have done, and the fix. A mistake seen twice, or one bad one,
  becomes a proposed rule you approve on Today, plus a test case that replays the real input. `kbos failures` lists
  them; `kbos failures add` logs one by hand. The log stays yours and is never shared.
- **Code review before it ships.** `kbos review` has your local model review your changes for what breaks production
  (injection, missing checks, data loss, runaway costs), not style. It blocks on anything critical, on a key in the
  code, and whenever the review couldn't really happen. `kbos review --install-hook` runs it before every push; risky
  files also need your sign-off. The same check is ready for GitHub pull requests, and CI now scans for keys.
- **Client data stays on your machine.** List client projects in `[privacy] client_projects`, and anything from them
  is answered by your local model (or refused if you have none), never a cloud one, unless that client opted in.
  `[budget] hard_daily_usd` moves chat to local too once you've spent enough for the day.
- **Licenses checked.** `kbos doctor` lists the models you use whose license you haven't checked yet
  (`factory/config/policies/model-licenses.csv`).
- **More keys masked, login mail never kept.** AWS, GitHub, Slack, Google, Hugging Face keys, private keys and
  passwords in links are masked; password-reset and login-code emails are skipped.
- For client work: `docs/business/` (what leaves their building, the four buyer questions). Concept:
  `docs/concepts/safety-nets.md`.
- **Fixed: questions your notes answer now search them.** "Who is the office manager?" or "What does a callout
  cost?" used to get a general answer without looking at your notes; now they're searched and cited (general
  questions like "What is photosynthesis?" still get a general answer).
- **Fixed: `kbos ask` never shows a blank screen.** If it can't answer, it says why and what to do (for example
  `ollama pull llama3.2`). A default model with no key falls back to one that works, and a cheap model that's down
  falls back to your main one, never from a local model to a cloud one when client data is involved.

## Unreleased — Your Gmail and your Claude Code sessions

- **Gmail, read-only.** `kbos connect gmail --account personal` signs you in once (Google asks only for read access),
  then `kbos connect sync gmail` and every nightly `kbos sync` bring your threads in, one document each. Quoted
  replies and HTML are cleaned up. Login codes, password resets and 2FA mail are never stored. Later syncs fetch
  only threads that changed. More mailboxes: run it again with `--account work`.
- **Claude Code sessions.** `kbos connect claude-code` reads `~/.claude/projects`: what you and Claude said, with tool
  output cut short. A session is read again only when it changes. Ask "how did we fix the login bug?" months later.
- **Keep sessions past 30 days.** Claude Code deletes old sessions by default; `kbos doctor` now tells you when to
  set `cleanupPeriodDays` (KBOS keeps its copy either way). Guides: `docs/connect/gmail.md`,
  `docs/connect/claude-code-sessions.md`.

## 2026.10.30.14 — Talk to KBOS

- **Speak, and it answers out loud.** **Talk** on the home screen, or **Hands-free** (it starts when you speak; talk
  over it to interrupt). Send your KBOS bot a Telegram voice note. Or run `kbos listen` for a wake word on your PC.
- **It keeps up with you.** Ask a question and it answers now. Give it work and agents do it in the background while
  you keep talking. Say "actually only free ones" and the task is replaced (the old result is never used). "How's it
  going?" gets the real state; "cancel that" stops the work; "stop" only stops its voice.
- **Free and private by default.** `pip install "kbos[voice]"` hears and speaks on your PC (faster-whisper, Kokoro);
  without it the dashboard uses your browser's voice. A voice never approves anything.
- `kbos voice` (status), `kbos voice compare <folder>` (measure it on your own recordings), and a doctor line.

## 2026.10.30.13 — KBOS speaks up on its own

- **It tells you what matters, without being asked.** One calm line under the greeting on the home screen, with
  buttons: a promise due today ("I'll send the quote Friday": the date is read from how you wrote it) and again when
  it slips; an agent waiting on you or done; a decision to review; 30 minutes before a meeting, what your notes say
  about it (prepared on your local model, ready when the nudge arrives); a theme you keep coming back to.
- **You set how much.** About 5 a day plus a morning and an evening digest (`[proactive] mode`: few, digests, all).
  Quiet hours hold everything but a meeting. Urgent ones also reach your Telegram and the browser.
- **It learns.** "Less of this" lowers that kind until it goes quiet; acting on one raises it. Free local work runs
  by itself; "Always" stops a low-risk action from asking; anything that spends money always waits for your tap.
- `kbos nudges` lists them; `kbos doctor` shows the mode and today's count.

## 2026.10.30.12 — Board cards: a title is enough

- **No more filling in forms for agents.** Tag a card agent-ready and move it to Next with just a title: KBOS drafts
  the questions, the limits and a testable "Done when" from the title and what your brain knows about it (project,
  related notes, decisions, earlier runs), says on the card what it drafted, and starts. What you wrote is never
  replaced. **Fill in for me** drafts without starting; **Start agent** on a waiting card starts it. Turn it off with
  `[board] auto_draft = false`. Works for WhatsApp `/agent` too.

## 2026.10.30.11 — Engineered like an AI engineer would: cache, value, code mode, proof, reasons

- **Cheaper calls through caching.** Prompts now start with the part that never changes, so providers can reuse it
  instead of reading it again (Anthropic is asked to cache it; OpenAI does it on its own). The brain shows tokens
  served from cache and, if you add cached prices to `settings.toml`, the money saved.
- **Which model is worth it?** `kbos eval compare --models "a,b"` runs the same offline suite on each model;
  `kbos models` shows pass rate per dollar, output tokens per task and your real use per role, and names the best
  value. `kbos models use <role> <provider/model>` applies it. Also on the Evals screen.
- **Code mode for agents.** Agents find tools by need (`find_tools`) instead of carrying the whole catalog: 14
  connector tools went from ~1,800 tokens to ~40, and connector and plugin tools now actually reach agents (they
  didn't before). With the sandbox reachable (Docker compose), agents can script several tool calls in one go and get
  back only the result.
- **Prompt changes are measured per prompt**: `kbos eval prompts`, and the gate fails a changed prompt that got worse.
- **Small models only with proof.** KBOS logs its own small decisions (search your notes or not, keep a memory or not)
  and what you did next. `kbos lab tasks` checks a small local model against the rules on those labels;
  `kbos lab promote intent` switches only when it clearly wins.
- **The architecture, drawn and justified**: `kbos architecture` writes `docs/architecture/map.md`, every part with the
  decision or milestone behind it; parts with no written reason are flagged, never invented.

## 2026.10.30.10 — It only digs through your notes when you need it to

- **Small talk is just small talk.** "Hiii", "thanks", "how are you", "tell me a joke": a short, natural reply, with no
  note search, no source cards and no old threads pulled up.
- **Learning questions get a clear explanation** ("what is…", "explain…", "teach me…", "I want to learn…") from
  general knowledge, labelled "General knowledge, not from your notes", with a **Search my notes** button if you do
  want your material.
- **Your own things still search, with sources:** anything about my/our/we, your notes, files, projects (by name),
  people, clients, invoices, decisions, "where is…", and follow-ups to such answers. Anything unclear gets a quick
  check: your notes are used only if they clearly cover it, otherwise you get a plain answer.
- Claude and other tools asking KBOS over MCP, and `kbos ask`, always search your notes (they're looking something up).
- On phones, the brain view's breadcrumb sits below the jobs bar.

## 2026.10.30.9 — A phone layout that fits

- **The jobs pill is a slim bar at the top on phones** and the screen moves down to make room; it no longer covers
  the chat box or runs off the edge. (On every screen it was also pushed off-centre by the old fade-in; fixed.)
- **The chat box uses the full width** on phones (a desktop margin for the side rail was applied there too), the
  model picker shortens instead of running off the screen, and fields are 16px so iPhone doesn't zoom in when you tap.
- **Safe areas:** nothing sits under the notch or the home bar.
- **An open conversation gets the whole screen;** the assistant and corner brain step aside and come back when you
  hide the chat.
- **Every screen fits 393 px:** grids stack, wide tables and the Memory tabs scroll inside themselves, code wraps, and
  the board shows one column at a time that you swipe between.

## 2026.10.30.8 — Smooth motion, and a backup that finishes

- **Everything moves the same calm way** (anime.js): screens, cards, menus, toasts and dialogs ease in; lists flow in
  one after another (only new items, never on refresh); numbers count to their new value and bars glide instead of
  jumping; the chat history folds away and back on a soft spring; board cards glide to their new column; "Reset
  layout" brings panels home on a spring; the corner brain stays lit a moment after work instead of flickering.
  Only transform and opacity move, so it stays smooth. If your system asks for less motion, nothing animates (or set
  `localStorage` `kbos.motion` to `on` / `off` in this browser).
- **The Telegram backup no longer blocks everything or starts over.** The snapshot is compressed (about 3× smaller:
  ~4 GB instead of 12.8 GB), kept on disk until it's uploaded, and the upload remembers every chunk sent, so a restart
  carries on where it stopped. Only taking the snapshot holds the one-job-at-a-time slot; while it uploads, imports,
  embedding and sleep run as usual. Restores and disaster recovery unpack it by themselves.
- **Old backup copies:** cut-off backups left full database copies in `data/tmp`. `kbos doctor` now says how much,
  and `kbos store cleanup` lists them (`--yes` deletes them; your real database is never touched).

## 2026.10.30.7 — No UI built from HTML text

- **The code-map page** (`graph.html` from `kbos graphify`) builds its panels from typed elements; names, docs and
  paths always show as text. Rebuild a graph (`kbos graphify <folder>`) to get the new page.
- **The phone QR code** comes from the server as a grid of cells and is drawn by the dashboard.
- **Context Lab reports** export as Markdown (`Report (.md)`, `kbos contextlab report <id> --md report.md`), like every
  other KBOS report. (The Google Docs export still sends HTML, because that is the format Google Docs imports.)
- **The design gate blocks it coming back:** UI code an agent writes may not use `innerHTML`,
  `dangerouslySetInnerHTML`, `insertAdjacentHTML` or `document.write`; `kbos design check` checks `.ts` files too.

## 2026.10.30.6 — A calm assistant, and an audit of everything new

- **Home is your assistant now, not a light show.** It greets you, says the one thing that matters now, lists what
  waits on you, and shows today's loop. The brain is a quiet presence in the corner that brightens only when it is
  really working; click "Look inside" (or the new rail icon, `/brain`) to open the full brain with its regions, the
  brains inside it and its senses. Softer colours, no glowing text, a gentle glow on the brain, and every text at
  least 11px.
- **Every clickable row works from the keyboard** (Tab, Enter, Space) and icon buttons say what they do.
- **Security:** a content security policy on every page (nothing loads from outside KBOS), the phone QR code shown as
  an image, and the code-map viewer escapes everything. `kbos secure audit app` and `kbos secure probe`: 0 findings.
- **Fixed from the audit of M42–M45:** spec dependencies on long or later task names were dropped; hand-edited task
  files are re-checked; a blocked card now says "blocked by…" instead of looking moved, and can't be claimed or
  started; Waiting cards unblock too; `graph impact` keeps every test on big changes and accepts any path; the
  probe never goes through a proxy and doesn't mistake 404/429 for "open"; variant hunting works on masked lines;
  the design gate reads whole tags (no false alarms on `=>` or multi-line JSX); the doctor reports code and doors
  separately and survives a broken report; "Teach" in today's loop counts only what you taught it.
- **Sleep works again:** links between memories by meaning were saved as raw bytes (since Ollama came back), which
  stopped sleep at step 6. They're stored as numbers now, and the 25 broken ones are repaired on the next sleep.

- **Today's loop** on the Today screen and in `kbos today`: ask, rate an answer, teach it one thing, record or review a
  decision, clear what waits on you, write tonight's handoff. Each box ticks itself when it really happens, so you can
  see at a glance whether the brain got what it needs to learn today.
- `kbos` works in any terminal once `.venv\Scripts` is on your PATH (no more `.venv\Scripts\kbos`).

## 2026.10.30.5 — Build faster: specs, a task graph, a security crew, simpler code

- **`kbos spec "<idea>"`** turns an idea into four files you can edit, one at a time: the project's rules, the spec,
  the plan, and a task list. Each task has its dependencies and a 1-10 size; anything above 7 is split first.
  `kbos spec board <id>` puts them on the board.
- **Cards wait for each other.** A card can't start while a card it depends on is open, and moves to Next by itself
  when that one is done. `kbos board next` says what to pick up; board cards show their size and "waits on".
- **A security crew.** `kbos secure audit <folder>` finds leaked keys (masked), unsafe calls, SQL injection shapes and
  more, and `--variants` finds every copy of one bug. `kbos secure probe` checks every door of your own KBOS (this
  computer only, read-only). KBOS itself: 0 high findings, every route locked.
- **Simpler code from agents.** The coder tries "does this need to exist / does something already do it" before
  writing anything, and notes deliberate shortcuts in `kbos debt`.
- **A design gate.** UI an agent writes must have alt text, real buttons, labels, visible focus and readable text.
  `kbos design check <path>` runs it by hand.
- **What does my change touch?** `kbos graph impact` lists the files that use what you changed and the tests to run.
  `kbos graph symbol <name>` finds where something lives; agents get the same as `find_symbol`.
- **Ship reviews.** `kbos council "<plan>" --ship` seats a CEO, an engineering manager, a QA lead and a release engineer.
- Ideas from Spec Kit, Taskmaster, Superpowers, Trail of Bits, Strix, Ponytail, UI UX Pro Max, Understand-Anything,
  Serena and gstack, rebuilt inside KBOS (nothing installed). See docs/concepts/build-workflow.md.

## 2026.10.30.4 — A brain of brains

- **Every folder is a brain, built exactly like the big one.** On the home screen, the bright dots on the brain are
  the brains inside it: your projects, then their folders, and so on. Click a dot and you dive in.
  - That folder's brain grows out of the dot: the same regions doing the same jobs, lit neurons that are its own
    items, and its own signals, thoughts and token flow. Only its size differs, set by its folder.
  - The breadcrumb or Esc takes you back up.
- **Five senses per brain** (SENSES tab):
  - 👁 what it's reading; 👂 what it's listening to; ✋ what it changed; 👅 how its work was judged; 👃 what smells off.
  - Plus what it learned over 30 days. All of these are real items, or "nothing yet".
- **Nerves** connect brains that share official terms or wiki pages. A signal runs along one when an answer draws on
  both brains.
- **The brain map on your phone:** Pocket shows the brains inside the one you're in as circles sized by their
  folders. Tap to go in.
- **Optional background thinking** (`[brains] reflect`, off by default): the busiest brain writes one thought at a
  time on your local model, labelled as a reflection, capped per day. Or press "Let this brain think once".

## 2026.10.30.3 — Fast where it counts, safe where agents write code

- **Your phone updates live.** Pocket and Today refresh the moment anything changes on any device: a run finishing, a
  question for you, a capture, a new memory. Pocket shows the latest ones under "Just now", with a green Live dot.
  When you reopen the app, it reconnects at once and catches up on what it missed.
- **Code your agents write has to build.** Like Rust's compiler, KBOS refuses broken code from a worker:
  - Python is compiled and checked for syntax errors and undefined names, JavaScript goes through `node --check`,
    and JSON, YAML and TOML are parsed.
  - The error goes back to the worker with its file and line, so it fixes it before its answer counts. Code that
    still doesn't build is flagged, never hidden.
  - Nothing that writes or builds runs without your approval.
- **`kbos bench`** shows where a request's time goes: Python steps, search cold and warm, the database's drive, and
  optionally a model call. It says plainly whether compiled code would help. On a large library on a USB drive, it's
  the drive, not the code.
- **Real token counts:** with `pip install "kbos[tokens]"` and `kbos tokens fetch` once, the context ledger, Context
  Lab and usage numbers use tiktoken (Rust) instead of characters ÷ 4. Counting never downloads by itself.
- docs/operations/performance.md: why KBOS is Python, and which parts already run compiled.

## 2026.10.30.2 — KBOS learns from what goes well, and you approve what it learns

The learning loop from MegaMind, closed inside KBOS (docs/concepts/learning-loop.md):
- **Finished work becomes experience.** Each finished run keeps one record: brief, done-when, deliverable, how each
  rubric judged it. The deliverable is searchable (`kbos work "…"`, MCP `past_work`), and rubric verdicts are stored
  for the first time. Failed work is never kept as experience.
- **The next similar task sees how it went.** Workers get the most similar finished runs, and what went wrong last
  time.
- **Skills from repeated success.** When the same kind of work passes three independent times, `kbos sleep` proposes
  an SOP. One card retried three times doesn't count. Nothing is used until you approve it on Today or with
  `kbos skill approve`.
- **An owner model you approve.** `kbos reflect` proposes lines about how you work, each with its evidence:
  preferences, voice, standing decisions, what you always check. Only the ones you approve count, and the change log
  is append-only. Approved preferences decide what always reaches the prompt, and the model is saved to your vault
  as `owner-model.md`.
- **Rubric health:** which rubrics keep catching the same miss, and which never fail.

## 2026.10.30.1 — Measure your context, finish your research, blueprint a business

**Context Lab** (`kbos contextlab`, the Context Lab screen, docs/concepts/context-lab.md).
- Ask the same graded questions with every document, only the chosen ones, a summary of the rest, KBOS's own search,
  or your ICM folder added. Accuracy, tokens, dollars and time are shown side by side, and kept separate.
- Add noise, archived policies, drafts, a missing exception, a harmless injection, or move the evidence around, and
  see what breaks.
- Graded by code, never by a model: a right answer with an invented quote fails. A request over budget is marked
  infeasible, never cut. The answer key never reaches a request.
- Three suites ship with it: the refund demo, **Launch Control** (the competition test, the same rulebook with vs.
  without the ICM folder) and Refund Court.
- Point it at one of your projects with your own questions for a client **context audit**.

**Unknowns: research that ends in a decision** (`kbos unknown`, docs/concepts/unknowns.md).
- Each research question names the decision it affects, the evidence that would answer it, the cheapest test and a
  time limit. One that affects no decision waits under "later", and at most 5 are open at once.
- Answering one (proceed, change or stop) settles its decision with the finding as evidence and puts the next step
  on your board.
- Overdue questions show on Today.

**Business blueprint team** (`kbos team run business-blueprint`, docs/concepts/blueprint.md).
- It interviews you about one process, then writes the problem and workflows and compares two designs. A critic
  attacks the plan, and the first three vertical slices land on your board.
- `kbos blueprint import` turns its decisions into drafts for you to confirm, and its open questions into unknowns.
  `factory/templates/blueprint/` is the same approach for any workspace.

## 2026.10.29.5 — One vocabulary, answers that fit the question, and your phone in one scan

**Your business vocabulary** (`kbos vocab`, Today → Your vocabulary, docs/concepts/vocabulary.md).
- Give each term one official name and its synonyms ("CRM" = Salesforce = customer system), a type (business
  process, application component, data object… after ArchiMate) and named relationships (serves, realizes, accesses…).
- Imported documents are tagged with the terms they use, search finds the synonyms, and wiki pages take the official
  names.
- Names your documents keep using that no term covers are proposed for review, with the sentence they came from.
- Each client or project can have its own glossary that never mixes with another's. `factory/templates/vocabulary/`
  is the same approach for any workspace without KBOS.

**Answers that fit the question.**
- **Replaced facts stay out unless you ask about the past.** A corrected fact no longer answers "what is…", but
  "what was it before?" now gets the old value, marked OLD with its date.
- **Dates:** `kbos remember … --until 2026-12-31` keeps a memory out after that date (`--from` before it).
- **Lessons can say when they apply**, and when they don't.
- **Evidence covers more:** passages are picked for what they add, not for repeating each other.
- **Gaps are named:** the answer tells you which part of the question your notes don't cover. Ask shows it, and what
  was left out and why.
- **A wiki page no longer counts as extra proof** of the source it was compiled from.

**Your phone.**
- **Pair in one scan:** `kbos remote qr` (and Settings → Your phone) shows a QR code to open KBOS on your phone. It
  holds the address only, never a token.
- **Capture:** the Capture box on Pocket, or Share → KBOS from any app on Android, drops notes and links straight in.
- **Shortcuts:** recipes for "Hey Siri, ask my brain" are in docs/connect/phone.md.

**Fixed:**
- "Remember that …" is always saved as you said it, instead of sometimes waiting for approval.
- Questions and requests (yours, or ones in imported chats) are no longer stored as preferences.
- `kbos remote tailscale` shows Tailscale's own message, such as the link to turn on Serve, instead of a timeout.
- `kbos notify test` now has a **Tap to test** button that only confirms KBOS heard you.

## 2026.10.29.4 — KBOS learns from how things turn out

**Tell KBOS when it's right or wrong.** Every answer on Ask now has 👍, 👎 and "Correct it" (also
`kbos feedback <id> good|bad "…"` and the MCP `feedback` tool).
- A correction is saved as a fact from you and replaces the old memory about the same thing.
- KBOS records what happened, learns which memories helped or hurt, and tells you which part went wrong:
  - it didn't know;
  - it didn't find it;
  - it found it but didn't use it;
  - a memory was out of date;
  - or the reasoning went wrong.

**Memory learns from outcomes, not from coincidence.**
- Memories recalled together are no longer linked just for that. Links grow when an answer was good and weaken when
  it was wrong.
- A trusted memory that keeps hurting answers comes up for your review. Nothing is changed behind your back.

**Memory can say "nothing reliable".** When nothing stored really matches a question, KBOS says so instead of padding
the answer with loose matches.

**Lessons need evidence.** A lesson KBOS proposes now shows the episodes behind it and a test that would prove it
wrong. You can only approve it once it has both.
- After you approve it, every use is scored, and a lesson that fails three times in a row comes back for retirement.
- Lessons you write yourself still apply at once.

**Under the hood:**
- Memory is organised by kind: working, episodic (what happened), semantic (what's known), procedural (how to do
  things) and metamemory (decisions about memory).
- The loop is written down stage by stage in `factory/workflows/memory-loop/`; the story is in
  `docs/concepts/learning.md`.
- New evals prove memory helps: delayed recall, memory on vs off, abstaining, corrected facts winning, injected
  instructions refused.
- Doctor and the daily log show where answers go wrong most.

**The adapter lab (last rung, off until there's proof).** `kbos lab status` shows six checks. Once memory and lessons
have provably not fixed a behaviour on a local model, with enough rated answers, you can:
1. build a dataset;
2. approve it;
3. train a small adapter in a training environment you install;
4. ship it to Ollama only if it beats the base model with no regression.

Rollback is one command. Facts are never trained into a model.

## 2026.10.29.3 — Your vault explains itself

**The wiki vault (`KB OS/`) is now an ICM workspace,** so agents (and you) find things in a couple of reads instead of
loading megabytes. Run `kbos wiki layout` once; after that KBOS keeps it current.
- **A router:** `AGENTS.md` (and a one-line `CLAUDE.md`). It says what each folder holds and to find pages by search,
  never by listing folders.
- **A `CONTEXT.md` in every folder:** what one page is, who writes it, its most-linked pages, and what to check.
- **A small `index.md`:** it went from 3 MB (about 800k tokens) to a 10 KB hub. The catalog is split by letter into
  `<folder>/_index/`.
- **A short `log.md`:** the latest entries only. The full history is kept by month in `log/`.
- **Clean titles:** pages whose title was a pasted chat or a whole question now have one readable line.
  `kbos wiki fix-titles` fixed the old ones and the links to them, and new pages get one automatically.
- **Pages never move.** A page that would collide with a system file name is renamed safely, not overwritten.
  Backups go in `data/backups/`.
- **The structure check** (`check_icm.py`) now also checks the vault and the private folders when they exist.

**Tidier folders:** outside code and docs now live in one place, `references-private/`, with a CONTEXT.md. Retired
material is in `_archive/`, with an accurate inventory. `data/` has a map of what's inside.

## 2026.10.29.2 — NotebookLM, and the Station view

**NotebookLM as a connector.** Bring your Google NotebookLM notebooks into your second brain. See
`docs/connect/notebooklm.md`.
- **Setup:** install `notebooklm-mcp-cli` and run `nlm login` yourself, then `kbos connect notebooklm` (or the
  NotebookLM button on Connections).
- **Sync:** `kbos connect sync notebooklm` (and the nightly sync) brings every notebook's sources into your knowledge,
  one project per notebook.
- **Ask:** `kbos notebook ask "<notebook>" …`.
- **Studio:** `kbos notebook studio "<notebook>" report` makes a report, quiz, flashcards, audio and more. The file
  lands in `data/notebooklm/`, and text items also get a vault page.
- **What agents get:** only 14 of its 53 tools. The plain read tools run on their own. Asking, adding sources, Studio
  and downloads wait for your OK. Deletes, sharing and sign-in tools are never offered.
- It's unofficial (cookies, about 2–4 weeks per sign-in, usage caps); `kbos doctor` tells you when to sign in again.

**The Station view.** A team drawn as a station: each seat is a room, each handoff is a hallway, and the tools you
place in a room are what that seat may use.
- Drag rooms around, drag a tool into a room (or tap the tool, then the room), and click a door, then the next room,
  to add a hallway.
- Rooms light up while the team runs, and on a phone it's a simple list.
- A placed tool can only narrow a seat to tools its role already has, and hallways can't loop.
- Saving writes your own copy in `data/teams/`.

**Connectors in general:** a connector can now have an allowlist (`tools`) and tools you vouch for as read-only
(`read_only`), for servers that don't say which of their tools only read.

**Fixed:** building the graph viewer no longer copies the dashboard's phone-app files into the Python package.

## 2026.10.29.1 — Your phone, the Loop, and agents that learn from you

**Pocket Mission Control.** KBOS on your phone from anywhere, privately, over [Tailscale](https://tailscale.com). See
`docs/connect/phone.md`.
- Run `kbos remote tailscale`, then open `https://<your-pc>.<tailnet>.ts.net/pocket` and add it to your home screen.
  No token to type: only your own Tailscale login gets in.
- **Pocket** shows:
  - what's waiting on you, with Approve/Deny buttons;
  - who's working;
  - start a team or a loop;
  - today's spend;
  - the daily log.
- **Telegram alerts.** Your bot pings you when something waits on you, or when a team, loop or run finishes or fails.
  Tap the buttons or reply to answer, and quiet hours are honoured. Test it with `kbos notify test`.

**The KBOS Loop.** You set the bar once; a builder drafts and a different model grades the draft out of 100 and
lists what's wrong. The notes go back to the builder until the draft passes (54 → 71 → 83 → 92…), the rounds run
out, or it stops improving.
- The builder never grades its own work.
- Every round is saved, and the final result goes to your vault's `loops/` folder.
- `kbos loop "…" --done "…"`, or the Loop screen.

**Saved lessons.** Your corrections become standing rules for the agents they apply to:
- `kbos lesson add "…" --for writer`;
- `kbos revise <run> "…" --keep`;
- "Teach the agents" on a run.

KBOS also proposes a lesson when the same problem keeps coming back, but uses it only after you approve it. Review
them weekly on Today; retiring one rolls it back. Objectives (`kbos goal add`) steer the planner.
`kbos team new <key> --from-run <run>` turns a run that worked into a reusable team.

**The Agent Daily Log.** One note a day in your vault's `daily/` folder: what finished (results, files, cost), what's
waiting on you, problems, lessons, decisions and spend. It's built from the activity log with no model call, at 23:30
or on demand with `kbos log`.

**Fixed:** evals that write to the vault now use their own temporary vault, never yours.

## 2026.10.29 — Teams, mission control and safe updates

**Teams (saved swarms).**
- A team is a crew you launch by name: `kbos team run seo-team --var topic="…"`, from the Agents screen, or from an
  AI tool (MCP `team_run`).
- Each seat has its own job, an optional specialist, a model ("cheap" to draft, the strong one to review), and the
  files it must deliver.
- Three teams ship: an SEO content team, a repurpose-one-piece team and a weekly report. `kbos team new` copies one
  for you to edit; yours live privately in `data/teams/`.
- Teams can have up to 8 workers (`[teams] max_workers`). One-off runs keep 4.

**Scheduled teams.**
- `kbos team schedule weekly-report "mon 08:00"` runs a team while KBOS is up.
- A schedule never fires twice after a restart, and it skips a run when the last one is still going or the daily
  budget cap is reached.
- `kbos doctor` warns when a team is scheduled but there's no daily cap.

**Real files you take away.**
- Workers save deliverables (posts, a calendar, a schema) as files in the run's Files, with a gallery and a
  download-all .zip.
- A seat that doesn't write the files it owes is sent back once. If they're still missing, the run asks you instead
  of passing.
- `kbos runs --archive <run>` keeps a dated zip.

**Mission control** on the Workers screen:
- a roster of every agent (working, ready, blocked, waiting for you);
- one Inbox for everything waiting on you (plan approvals, tool approvals, questions, held reports, council boards,
  board cards);
- a router line on each card saying why the task went to that agent and model ("seat model", "fallback from gemini").

**Safe updates.**
- KBOS now has a version (this file and `VERSION`).
- `kbos update`:
  - backs up the code, your own edits and the database first;
  - updates from git or from a folder or .zip;
  - reinstalls and rebuilds what changed, then runs `kbos doctor`;
  - `kbos update --rollback` puts it back.
- The dashboard shows What's new once after an update.

**The council and specialists** (also in this version):
- **Council.** Advisors argue a hard decision over three rounds, then a verdict scored in code (`kbos council`, the
  Council screen).
- **Specialists.** A catalog of specialists the planner can give to workers (`kbos agents`).
- **Provider fallback.** A provider that is out of quota, missing a model or down moves its tasks to the next
  working one, with "Retry all failed" on the Workers screen.

## 2026.10.28 — Trust, connections and production readiness

- **Memory you can trust:** claims with evidence, corrections, and a clear "why do you think that".
- **Connect everything:** connectors to other apps, a controlled way for workers to use this computer, and your
  business data.
- **A shared board for people and agents**, wired into the whole brain.
- **Second-brain practices:** daily notes, reviews and resurfacing.
- **Production readiness:** limits, health checks and an audit of the weak spots.
- **Search is faster after a restart**, and slow searches are logged.

## Earlier

Research workers, the dashboard, tools, integrations, evals, memory governance, the wiki and the decision layer.
Each milestone's spec is in `history/milestones/`.
