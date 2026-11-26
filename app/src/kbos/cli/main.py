"""`kbos` command line. Each subcommand is a thin call into the same services the API uses.

Main commands: install · doctor · ingest · ask · wiki · graphify · graph · brainstorm · dispatch · monitor · remember · recall · today · eval
Plumbing:      up (start everything) · serve · worker · forget · correct · runs · answer · cancel · retry · mcp
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import sys

from ..logging_setup import setup_logging


def _svc():
    from ..services import Services
    return Services()


# ---------------- commands ----------------
# ---------------- commands (one module per area in cli/commands/) ----------------
from .commands.setup import (  # noqa: F401
    cmd_acceptance, cmd_bench, cmd_doctor, cmd_ingest, cmd_install, cmd_serve, cmd_sync, cmd_tokens, cmd_trustbench, cmd_up, cmd_worker,
)
from .commands.knowledge import (  # noqa: F401
    _backup_vault, _changed_files, _lab_small, cmd_ask, cmd_icm, cmd_claims, cmd_episodes, cmd_feedback, cmd_graph, cmd_graphify, cmd_lab, cmd_projects, cmd_wiki, lab_errors,
)
from .commands.memory import (  # noqa: F401
    cmd_answers, cmd_capsule, cmd_context, cmd_correct, cmd_decide, cmd_embed, cmd_forget, cmd_handoff, cmd_import_memory, cmd_index_dates, cmd_memory, cmd_observer, cmd_plugins, cmd_recall, cmd_receipts, cmd_release, cmd_remember, cmd_sleep, cmd_standing, cmd_timer, cmd_today, cmd_troubleshoot, cmd_trust,
)
from .commands.work import (  # noqa: F401
    _archive_run, _print_lab, _vars, cmd_agents, cmd_answer, cmd_blueprint, cmd_brainstorm, cmd_contextlab, cmd_council, cmd_debt, cmd_design, cmd_dispatch, cmd_goal, cmd_lesson, cmd_loop, cmd_monitor, cmd_reflect, cmd_revise, cmd_runs, cmd_secure, cmd_skill, cmd_spec, cmd_team, cmd_unknown, cmd_update, cmd_vocab, cmd_work,
)
from .commands.connect import (  # noqa: F401
    _connect_harness, _minutes, _set_setting, cmd_computer, cmd_connect, cmd_failures, cmd_listen, cmd_log, cmd_notebook, cmd_notify, cmd_nudges, cmd_pitch, cmd_remote, cmd_review, cmd_voice, harness_names,
)
from .commands.world import (  # noqa: F401
    cmd_contacts, cmd_email, cmd_inbox, cmd_meeting, cmd_owed, cmd_summary, cmd_who, cmd_work_on, cmd_workspace,
)
from .commands.admin import (  # noqa: F401
    _card_line, _eval_compare, _eval_prompts, _golden, _score_text, cmd_architecture, cmd_backup, cmd_board, cmd_cache, cmd_cancel, cmd_eval, cmd_google_auth, cmd_grade, cmd_grant, cmd_launch, cmd_maintenance, cmd_mcp, cmd_models, cmd_people, cmd_phone, cmd_privacy, cmd_retry, cmd_store, cmd_task,
)


# ---------------- parser ----------------

def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="kbos", description="Knowledgebase Operation System")
    sub = p.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("install", help="first-run setup: settings, .env, database")
    s.add_argument("-y", "--yes", action="store_true", help="non-interactive")
    s.add_argument("--answers", default="", help="set up from an answers file (e.g. your call notes) instead of asking")
    s.add_argument("--interview", action="store_true", help="run the setup interview again (your answers as defaults)")
    s.add_argument("--step", default="", help="ask one interview question again, e.g. --step questions")
    s.set_defaults(fn=cmd_install)

    s = sub.add_parser("acceptance", help="run your own questions from setup live and score them (--save keeps it as proof)")
    s.add_argument("--save", action="store_true", help="record the score in your proof folder (data/next-yes/)")
    s.add_argument("--compare", action="store_true", help="also run the same model without KBOS and compare (M57)")
    s.set_defaults(fn=cmd_acceptance)

    s = sub.add_parser("doctor", help="check setup, keys (names only), database, server, MCP, embeddings, nightly sync")
    s.add_argument("--quick", action="store_true", help="skip the MCP start-up test")
    s.add_argument("--json", action="store_true", help="one JSON document: every check, its level and its fix (for agents)")
    s.add_argument("--only", default="", help="run only the checks whose name contains this (e.g. schema)")
    s.set_defaults(fn=cmd_doctor)

    s = sub.add_parser("serve", help="run the API + dashboard")
    s.add_argument("--host"); s.add_argument("--port", type=int); s.add_argument("--reload", action="store_true")
    s.set_defaults(fn=cmd_serve)

    s = sub.add_parser("up", help="start everything (dashboard + worker) in one process and open the browser")
    s.add_argument("--restart", action="store_true", help="stop any running KBOS first (use after updates)")
    s.add_argument("--no-browser", action="store_true"); s.add_argument("--port", type=int)
    s.set_defaults(fn=cmd_up)

    s = sub.add_parser("worker", help="run the background worker (claims research tasks)")
    s.add_argument("--once", action="store_true", help="process available tasks then exit")
    s.set_defaults(fn=cmd_worker)

    s = sub.add_parser("ingest", help="import a folder/file (notes, pdf, code), 'obsidian', or 'notion'")
    s.add_argument("path")
    s.add_argument("--collection", choices=["main", "reference"],
                   help="default: auto (_archive/ and references/ folders → reference, everything else → main)")
    s.set_defaults(fn=cmd_ingest)

    s = sub.add_parser("icm", help="the ICM map of each ingested folder (M75): list | show <project> [--folder F] | moves <project> | "
                                   "apply <project> --folder F | --all | undo <project> | rebuild <folder>; files move only on your word")
    s.add_argument("action", choices=["list", "show", "moves", "apply", "undo", "rebuild"], nargs="?", default="list")
    s.add_argument("target", nargs="?", help="a project name (or, for rebuild, a folder)")
    s.add_argument("--folder", help="show: one folder's guide · apply: the folder group to move ('.' = the top)")
    s.add_argument("--all", action="store_true", help="apply: every proposed move")
    s.set_defaults(fn=cmd_icm)

    s = sub.add_parser("ask", help="ask a grounded question")
    s.add_argument("question"); s.add_argument("--provider"); s.add_argument("--no-web", action="store_true")
    s.add_argument("--why", action="store_true", help="also show how the answer was made: what it used and what it left out")
    s.set_defaults(fn=cmd_ask)

    s = sub.add_parser("feedback", help="was an answer right? kbos feedback <answer id> good | bad \"what's actually true\"")
    s.add_argument("answer_id"); s.add_argument("verdict", choices=["good", "bad"])
    s.add_argument("correction", nargs="*", help="bad: what the right answer is (saved as your words)")
    s.set_defaults(fn=cmd_feedback)

    s = sub.add_parser("episodes", help="what happened: answers, runs, loops and revises with their outcomes")
    s.add_argument("--kind", choices=["answer", "run", "loop", "council", "revise"])
    s.add_argument("--outcome", choices=["good", "bad", "passed", "failed", "partial", "unknown"])
    s.add_argument("--limit", type=int, default=20); s.add_argument("--stats", action="store_true")
    s.set_defaults(fn=cmd_episodes)

    s = sub.add_parser("lab", help="the adapter lab (last rung, only with proof): status | dataset | approve | prepare | "
                                   "train | compare | release | rollback")
    s.add_argument("action", choices=["status", "dataset", "approve", "prepare", "train", "compare", "release", "rollback",
                                      "tasks", "promote", "demote"], nargs="?", default="status")
    s.add_argument("task", nargs="?", help="promote: the narrow job to move to a small model (intent)")
    s.add_argument("--model", help="tasks/promote: the small model, provider/model (default: [models] cheap)")
    s.add_argument("--candidate", help="compare: the Ollama model made from the adapter, e.g. ollama/kbos-candidate")
    s.add_argument("--adapter", help="release: the adapter-gguf folder from training")
    s.set_defaults(fn=cmd_lab)

    s = sub.add_parser("remember", help="save a memory")
    s.add_argument("text"); s.add_argument("--kind", default="note",
                                          choices=["preference", "fact", "commitment", "decision", "note", "thread"])
    s.add_argument("--pin", action="store_true")
    s.add_argument("--scope", default="global", help='global, or "project:<name>" / "client:<name>": only recalled there')
    s.add_argument("--from", dest="valid_from", help="applies from this date (2026-12-01); not recalled before it")
    s.add_argument("--until", help="applies until this date; after it, recalled only for questions about the past")
    s.set_defaults(fn=cmd_remember)

    s = sub.add_parser("recall", help="search or list recent memories")
    s.add_argument("query", nargs="*"); s.add_argument("--recent", action="store_true")
    s.add_argument("--days", type=int, default=7); s.add_argument("--limit", type=int, default=10)
    s.add_argument("--scope", default="global", help="also this project's/client's memories (global ones always come)")
    s.add_argument("--as-of", dest="as_of", help="what was true on this date (2026-03-01) instead of now")
    s.add_argument("--as-known", dest="as_known", action="store_true",
                   help="with --as-of: what KBOS believed on that date (before later corrections), not what was true")
    s.set_defaults(fn=cmd_recall)

    s = sub.add_parser("troubleshoot", help="guided troubleshooting: a playbook's checks rule causes in and out (M58)")
    s.add_argument("playbook", nargs="?"); s.add_argument("--list", action="store_true")
    s.add_argument("--check", action="store_true", help="validate the playbook")
    s.add_argument("--answer", action="append", help="a reading you already have: check=answer (repeatable)")
    s.add_argument("--approve", action="store_true", help="save a named cause and its fixes as an approved answer")
    s.set_defaults(fn=cmd_troubleshoot)

    s = sub.add_parser("timer", help="time saved: start <label> | stop <id> | add <label> --minutes N | came-back <id> | report [--save]")
    s.add_argument("action", nargs="?", default="report", choices=["start", "stop", "add", "came-back", "report"])
    s.add_argument("target", nargs="?"); s.add_argument("--minutes", type=float)
    s.add_argument("--baseline", action="store_true", help="the usual way, without KBOS (default: with KBOS)")
    s.add_argument("--came-back", dest="came_back", action="store_true", help="the problem came back")
    s.add_argument("--held", action="store_true", help="the fix held"); s.add_argument("--save", action="store_true")
    s.set_defaults(fn=cmd_timer)

    s = sub.add_parser("answers", help="approved answers: list | add <question> <answer> | from <answer-id> | approve <id> | retire <id>")
    s.add_argument("action", nargs="?", default="list", choices=["list", "add", "from", "approve", "retire"])
    s.add_argument("a", nargs="?"); s.add_argument("b", nargs="?"); s.add_argument("--status")
    s.set_defaults(fn=cmd_answers)

    s = sub.add_parser("memory", help="memory you can check: review | approve <id> | edit <id> <text> | reject <id> | "
                                      "resolve <keep> <drop> | why <id> | confirm [id] | health | export | ladder")
    s.add_argument("action", nargs="?", default="review",
                   choices=["review", "approve", "edit", "reject", "resolve", "why", "confirm", "health", "export", "ladder"])
    s.add_argument("id", nargs="?"); s.add_argument("other", nargs="?")
    s.add_argument("--format", choices=["json", "md"], default="json", help="export: one JSON file, or a Markdown folder")
    s.add_argument("--out", help="export: where to write it")
    s.set_defaults(fn=cmd_memory)

    s = sub.add_parser("claims", help="claims: statements >= 2 independent memories agree on (list | build | approve | reject)")
    s.add_argument("action", nargs="?", default="list", choices=["list", "build", "recheck", "approve", "reject"])
    s.add_argument("id", nargs="?"); s.add_argument("--status"); s.set_defaults(fn=cmd_claims)

    s = sub.add_parser("standing", help="standing questions per project, refreshed by sleep, approved by you "
                                        "(list | add | show | refresh | approve)")
    s.add_argument("action", nargs="?", default="list", choices=["list", "add", "show", "refresh", "approve"])
    s.add_argument("args", nargs="*", help="add: the question · show/refresh/approve: id")
    s.add_argument("--scope", help="global, project:<name> or client:<name>"); s.set_defaults(fn=cmd_standing)

    s = sub.add_parser("receipts", help="receipt IDs of recent Claude Code answers (pointers; nothing saved)")
    s.add_argument("--last", action="store_true", help="only the newest one")
    s.add_argument("--limit", type=int, default=10); s.set_defaults(fn=cmd_receipts)

    s = sub.add_parser("capsule", help="saved context with an ID any AI can load "
                                       "(save | show | history | list | revoke | share | promote)")
    s.add_argument("action", nargs="?", default="list", choices=["save", "show", "history", "list", "revoke", "share", "promote"])
    s.add_argument("args", nargs="*", help="the ctx_ id (promote: id and item number)")
    s.add_argument("--from", dest="from_receipt", help="save: the rcpt_ id of the answer to keep")
    s.add_argument("--title")
    s.add_argument("--item", nargs=2, action="append", metavar=("LABEL", "TEXT"),
                   help="you_said | decision | constraint | open_question | ai_suggested, then the text (repeatable)")
    s.add_argument("--scope", help="global, project:<name> or client:<name>")
    s.add_argument("--parent", help="save: the ctx_ id this continues")
    s.add_argument("--paste", action="store_true", help="show: Markdown to paste into an app that can't connect")
    s.add_argument("--ctp", action="store_true", help="show: Context Transfer Protocol 0.1 JSON")
    s.add_argument("--purge", action="store_true", help="revoke: delete it (and its receipt line) instead of keeping it revoked")
    s.add_argument("--days", type=int, default=7, help="share: how long the link stays open (1-7)")
    s.add_argument("--all", action="store_true", help="list: include revoked ones"); s.set_defaults(fn=cmd_capsule)

    s = sub.add_parser("decide", help="decision records: what you decided, assuming what, what would change it, how it went "
                                      "(list | add | show | confirm | outcome)")
    s.add_argument("action", nargs="?", default="list", choices=["list", "add", "show", "confirm", "outcome"])
    s.add_argument("args", nargs="*", help="add: title · show/confirm: id · outcome: id + what happened")
    s.add_argument("--conclusion"); s.add_argument("--question")
    s.add_argument("--option", action="append"); s.add_argument("--assume", action="append", help="a premise it rests on (repeat)")
    s.add_argument("--flips-if", action="append", help="what would change the decision (repeat)")
    s.add_argument("--review", help="when to revisit: 30d, 2w, 3m or YYYY-MM-DD")
    s.add_argument("--due", action="store_true", help="list: only decisions due for review")
    s.add_argument("--status", choices=["open", "decided", "reviewed"]); s.set_defaults(fn=cmd_decide)

    s = sub.add_parser("release", help="versioned releases of approved claims (list | publish | activate V | rollback)")
    s.add_argument("action", nargs="?", default="list", choices=["list", "publish", "activate", "rollback"])
    s.add_argument("version", nargs="?"); s.set_defaults(fn=cmd_release)

    s = sub.add_parser("import-memory", help="seed memory from a Claude memory export folder or a Perplexity data export folder")
    s.add_argument("path"); s.add_argument("--dry-run", action="store_true", help="only count what would be imported")
    s.set_defaults(fn=cmd_import_memory)

    s = sub.add_parser("handoff", help="end-of-day note: tomorrow's `kbos today` starts with it")
    s.add_argument("note"); s.set_defaults(fn=cmd_handoff)

    s = sub.add_parser("plugins", help="list app/plugins/ — which are on, which .env keys are missing")
    s.set_defaults(fn=cmd_plugins)

    s = sub.add_parser("embed", help="semantic memory: embed passages + memories that have no vector yet (shows cost first)")
    s.add_argument("--dry-run", action="store_true", help="only show how much there is and the estimated cost")
    s.add_argument("--include-code", action="store_true"); s.add_argument("--limit", type=int)
    s.set_defaults(fn=cmd_embed)

    s = sub.add_parser("sleep", help="consolidate now: synapses, auto-tags, insights, claims (never edits memories)")
    s.add_argument("--no-llm", action="store_true", help="skip the cheap-model synthesis step"); s.set_defaults(fn=cmd_sleep)

    s = sub.add_parser("trust", help="vouch for a memory (sets its trust level)")
    s.add_argument("memory_id"); s.add_argument("level", nargs="?", default="high", choices=["high", "medium", "low"])
    s.set_defaults(fn=cmd_trust)

    s = sub.add_parser("forget", help="forget a memory"); s.add_argument("memory_id")
    s.add_argument("--purge", action="store_true", help="hard delete instead of hide"); s.set_defaults(fn=cmd_forget)

    s = sub.add_parser("correct", help="correct a memory (keeps lineage)")
    s.add_argument("memory_id"); s.add_argument("text"); s.set_defaults(fn=cmd_correct)

    s = sub.add_parser("today", help="start-of-day briefing"); s.set_defaults(fn=cmd_today)
    s = sub.add_parser("index-dates", help="read the dates in documents imported before M56 (resumable)")
    s.set_defaults(fn=cmd_index_dates)

    s = sub.add_parser("brainstorm", help="turn a rough idea into a short spec")
    s.add_argument("idea"); s.add_argument("--out"); s.add_argument("--provider"); s.set_defaults(fn=cmd_brainstorm)

    s = sub.add_parser("dispatch", help="send a spec to background workers")
    s.add_argument("spec"); s.add_argument("--goal"); s.add_argument("--persona", default="researcher")
    s.add_argument("--provider"); s.add_argument("--budget", type=int, help="token budget for the run (default [runtime] default_budget_tokens)")
    s.add_argument("--model", help="model id for this run (default: the provider's model)")
    s.add_argument("--force", action="store_true", help="send it even if the spec misses a done-state, constraints or questions")
    s.add_argument("--specialist", help="give every worker this specialist's lens (kbos agents list)")
    s.set_defaults(fn=cmd_dispatch)

    s = sub.add_parser("council", help="advisors argue a decision over 3 rounds, then a scored verdict: "
                       '"<decision>" | ask <seat> <q> | board | lens add|list|remove')
    s.add_argument("words", nargs="*", help="the decision, or: ask <seat> <question> · board · lens add <name> · lens list")
    s.add_argument("--quick", action="store_true", help="4 seats, 2 rounds (reversible, smaller calls)")
    s.add_argument("--seats", help="exactly these seats, e.g. offer,money,people")
    s.add_argument("--all", action="store_true", help="every seat (up to 9)")
    s.add_argument("--ship", action="store_true", help="review a build plan: CEO, engineering manager, QA lead, release engineer")
    s.add_argument("--provider")
    s.add_argument("--mode", choices=["ask", "auto", "default"], help="board: how the board is picked")
    s.add_argument("--default", help="board: your default board, e.g. strategy,offer,money")
    s.add_argument("--pillar"); s.add_argument("--question"); s.add_argument("--collection"); s.add_argument("--voice")
    s.set_defaults(fn=cmd_council)

    s = sub.add_parser("agents", help="specialist catalog: list | import <folder> | star | unstar | set <slug> --role")
    s.add_argument("action", choices=["list", "import", "star", "unstar", "set"], nargs="?", default="list")
    s.add_argument("target", nargs="?", help="import: a folder of specialist .md files · star/unstar/set: a slug")
    s.add_argument("--role", help="set: researcher | coder | analyst | writer | verifier")
    s.add_argument("--all", action="store_true", help="list: every specialist, not only the starred ones")
    s.add_argument("--search", help="list: only names/descriptions containing this")
    s.set_defaults(fn=cmd_agents)

    s = sub.add_parser("revise", help="rewrite a finished run's report with your feedback (re-verified; the old version stays)")
    s.add_argument("run_id"); s.add_argument("feedback")
    s.add_argument("--keep", action="store_true", help="also keep the feedback as a lesson for the next runs")
    s.set_defaults(fn=cmd_revise)

    s = sub.add_parser("loop", help='builder drafts, a different model judges /100, repeat until it passes: '
                       'kbos loop "<task>" --done "<the bar>"')
    s.add_argument("task", nargs="*", help="what to make (empty: list recent loops)")
    s.add_argument("--done", help='what "done" means: the bar the judge grades against')
    s.add_argument("--builder", help="cheap | default | provider/model (default [loop] builder)")
    s.add_argument("--judge", help="a different model from the builder (default [loop] judge)")
    s.add_argument("--pass", dest="pass_score", type=int, help="pass score out of 100 (default 85)")
    s.add_argument("--rounds", type=int, help="most rounds before it stops (default 4)")
    s.add_argument("--budget", type=int)
    s.set_defaults(fn=cmd_loop)

    s = sub.add_parser("lesson", help="standing rules your agents learn from you: list | add | review | approve | retire | edit")
    s.add_argument("action", choices=["list", "add", "review", "approve", "retire", "edit"], nargs="?", default="list")
    s.add_argument("words", nargs="*", help='add: the lesson · approve/retire/edit: its id (edit: then the new text)')
    s.add_argument("--for", dest="scope", default="all", help="all | a role (writer) | team:<key> | specialist:<slug>")
    s.add_argument("--all", action="store_true", help="list: include proposed and retired")
    s.set_defaults(fn=cmd_lesson)

    s = sub.add_parser("vocab", help="business vocabulary: list | add | import | export | review | approve | retire | tag | show | graph")
    s.add_argument("action", choices=["list", "add", "import", "export", "review", "approve", "retire", "tag", "show", "graph"],
                   nargs="?", default="list")
    s.add_argument("words", nargs="*", help="add: the official name · import: a glossary file · approve/retire: an id · "
                                            "tag: document ids (default: the newest) · show: a term")
    s.add_argument("--scope", default="global", help="global | client:<name> | project:<name>")
    s.add_argument("--type", help="a type from factory/config/vocabulary/types.yaml (business-process, data-object…)")
    s.add_argument("--alt", help='synonyms, comma separated: "Salesforce, customer system"')
    s.add_argument("--def", dest="definition", help="one-sentence definition")
    s.add_argument("--out", help="export: write the glossary to this file")
    s.add_argument("--infer", action="store_true", help="tag: also let the model pick terms (from the retrieved part of the glossary only)")
    s.add_argument("--limit", type=int, default=200, help="tag: how many of the newest documents")
    s.add_argument("--all", action="store_true", help="list: include proposed and retired · export: include proposed")
    s.set_defaults(fn=cmd_vocab)

    s = sub.add_parser("contextlab", help="Context Lab: which context works, measured: suites | preview | run | list | report")
    s.add_argument("action", choices=["suites", "preview", "run", "list", "report"], nargs="?", default="suites")
    s.add_argument("target", nargs="?", help="a suite name or folder, project:<name> (a client audit), or a lab id (report)")
    s.add_argument("--strategies", help="comma separated: all, selected, selected_summary, summary_only, packet (+contracts)")
    s.add_argument("--perturbations", help='comma separated: none, noise:8, add:<file>, drop:<doc>, injection, position:middle')
    s.add_argument("--task", help="only these task ids (comma separated); preview: the task to show")
    s.add_argument("--tasks", help="project audit: the tasks file (questions + answer key)")
    s.add_argument("--repeats", type=int, default=1)
    s.add_argument("--provider"); s.add_argument("--model")
    s.add_argument("--budget", type=int, default=24000, help="estimated tokens per request; over it = infeasible, never cut")
    s.add_argument("--fresh-summary", action="store_true", help="write the summary again for every repeat (end to end)")
    s.add_argument("--seed", type=int, default=0)
    s.add_argument("--full", action="store_true", help="preview: print the whole submitted system and user text")
    s.add_argument("--csv"); s.add_argument("--md", help="write the report as Markdown to this file")
    s.set_defaults(fn=cmd_contextlab)

    s = sub.add_parser("bench", help="where a request's time goes: Python steps, search, disk, model (saved in data/bench/)")
    s.add_argument("--model", action="store_true", help="also time one cheap model call (costs a call)")
    s.add_argument("--provider")
    s.add_argument("--compare", action="store_true", help="compare with the previous bench")
    s.set_defaults(fn=cmd_bench)

    s = sub.add_parser("trustbench", help="the trust benchmark: recall, stale facts, injection, approval (same cases as other systems)")
    s.add_argument("--level", nargs="*", default=["review"], choices=["gated", "review", "auto"], help="trust level(s) to run at")
    s.add_argument("--split", default="all", choices=["all", "dev", "heldout"])
    s.add_argument("--save", action="store_true", help="write quality/benchmarks/trust/results/<date>-kbos-<level>.json")
    s.add_argument("--show-heldout", action="store_true", help="also list held-out failures (not while improving KBOS)")
    s.add_argument("--min", type=float, help="fail if the held-out score is below this share (CI floor)")
    s.add_argument("--baseline", action="store_true", help="run the reference row instead: memory that keeps everything")
    s.set_defaults(fn=cmd_trustbench)

    s = sub.add_parser("tokens", help="real token counts: status | fetch (the tokenizer's encoding, once)")
    s.add_argument("action", choices=["status", "fetch"], nargs="?", default="status")
    s.add_argument("--yes", action="store_true", help="fetch even under privacy level local (no data is sent)")
    s.set_defaults(fn=cmd_tokens)

    s = sub.add_parser("work", help="your finished work: list it, or find work like a description")
    s.add_argument("words", nargs="*", help="what to look for (empty: the newest)")
    s.add_argument("--limit", type=int, default=20)
    s.set_defaults(fn=cmd_work)

    s = sub.add_parser("skill", help="skills learned from repeated success: list | review | propose | show | approve | retire | edit")
    s.add_argument("action", choices=["list", "review", "propose", "show", "approve", "retire", "edit"], nargs="?", default="list")
    s.add_argument("words", nargs="*", help="the skill id")
    s.add_argument("--file", help="edit: the SOP markdown to save as the new version")
    s.add_argument("--draft", action="store_true", help="propose: let a model write the steps (costs a model call)")
    s.add_argument("--provider")
    s.set_defaults(fn=cmd_skill)

    s = sub.add_parser("reflect", help="propose owner-model changes with evidence; approve | reject | show; rubric health")
    s.add_argument("action", choices=["run", "approve", "reject", "show"], nargs="?", default="run")
    s.add_argument("words", nargs="*", help="approve/reject: change ids")
    s.set_defaults(fn=cmd_reflect)

    s = sub.add_parser("blueprint", help="import a business-blueprint run: draft decisions + open questions as unknowns")
    s.add_argument("action", choices=["import"])
    s.add_argument("run_id")
    s.set_defaults(fn=cmd_blueprint)

    s = sub.add_parser("unknown", help="research that ends in a decision: list | add | answer | park | open")
    s.add_argument("action", choices=["list", "add", "answer", "park", "open"], nargs="?", default="list")
    s.add_argument("words", nargs="*", help="add: the question · answer/park/open: its id")
    s.add_argument("--decision", help="the decision it affects: a dec_… id, or the decision in words (opens a draft)")
    s.add_argument("--category", default="technical", choices=["product", "technical", "design"])
    s.add_argument("--evidence", help="what evidence would answer it")
    s.add_argument("--test", help="the cheapest way to get that evidence")
    s.add_argument("--due", help="time limit: YYYY-MM-DD or 3d / 2w / 1m")
    s.add_argument("--scope", default="global", help="global | client:<name> | project:<name>")
    s.add_argument("--finding", help="answer: what you found")
    s.add_argument("--outcome", choices=["proceed", "change", "stop"], help="answer: what the finding means")
    s.add_argument("--revisit", help="answer: what would make you revisit the decision")
    s.add_argument("--next", help="answer: the next step, added to the board")
    s.add_argument("--done-when", dest="done_when", help="answer: how you'll know the next step is done")
    s.add_argument("--all", action="store_true", help="list: answered and parked too")
    s.set_defaults(fn=cmd_unknown)

    s = sub.add_parser("goal", help="standing objectives the director plans with: list | add | done | drop")
    s.add_argument("action", choices=["list", "add", "done", "drop"], nargs="?", default="list")
    s.add_argument("words", nargs="*"); s.add_argument("--all", action="store_true")
    s.set_defaults(fn=cmd_goal)

    s = sub.add_parser("remote", help="your phone over Tailscale: tailscale | status | qr | off")
    s.add_argument("action", choices=["tailscale", "status", "qr", "off"], nargs="?", default="status")
    s.set_defaults(fn=cmd_remote)

    s = sub.add_parser("notify", help="phone alerts through your Telegram bot: test | now")
    s.add_argument("action", choices=["test", "now"], nargs="?", default="test")
    s.set_defaults(fn=cmd_notify)

    s = sub.add_parser("nudges", help="what KBOS said on its own: list | run | do|done|later|less|always <id>")
    s.add_argument("action", nargs="?", default="list", choices=["list", "run", "do", "done", "later", "less", "always"])
    s.add_argument("id", nargs="?")
    s.add_argument("--index", type=int, default=0, help="which action, for do / always")
    s.add_argument("--all", action="store_true", help="also the ones held for the next digest")
    s.set_defaults(fn=cmd_nudges)

    s = sub.add_parser("listen", help="a wake word on this PC: say it, then talk (needs kbos[wake])")
    s.add_argument("--phrase", default="", help="openWakeWord model name or .onnx path (default [voice] wake_phrase)")
    s.add_argument("--threshold", type=float, default=0.5)
    s.add_argument("--url", default="", help="KBOS address (default this PC)")
    s.set_defaults(fn=cmd_listen)

    s = sub.add_parser("voice", help="voice: status | compare <folder> (measure an engine on your recordings)")
    s.add_argument("action", nargs="?", default="status", choices=["status", "compare"])
    s.add_argument("folder", nargs="?")
    s.add_argument("--engine", default="all", help="local | gemini_live | all (default: every engine that may run)")
    s.set_defaults(fn=cmd_voice)

    s = sub.add_parser("failures", help="the mistake log: list | add | weekly (repeats → proposed rules) | resolve")
    s.add_argument("action", nargs="?", default="list", choices=["list", "add", "weekly", "resolve"])
    s.add_argument("--open", action="store_true", help="list: only the ones that aren't a rule yet")
    s.add_argument("--task", default=""); s.add_argument("--did", default=""); s.add_argument("--should", default="")
    s.add_argument("--fix", default=""); s.add_argument("--agent", default=""); s.add_argument("--client", default="internal")
    s.add_argument("--category", default="other", help="wrong-fact | hallucinated-source | ignored-instruction | wrong-tool | "
                   "unsafe-action | prompt-injection-followed | leaked-data | cost-overrun | incomplete | bad-format | other")
    s.add_argument("--severity", type=int, default=2, choices=range(1, 6), help="1 cosmetic … 4 money/data/trust damaged, 5 irreversible")
    s.add_argument("--caught-by", default="you"); s.add_argument("--key", default=""); s.add_argument("--rule", default="")
    s.set_defaults(fn=cmd_failures)

    s = sub.add_parser("review", help="an AI review of your diff that fails closed (local model by default)")
    s.add_argument("--staged", action="store_true", help="review what's staged (default: uncommitted changes)")
    s.add_argument("--range", default="", help="a git range, e.g. main...HEAD")
    s.add_argument("--push", action="store_true", help="what a push would send (the pre-push hook uses this)")
    s.add_argument("--sign-off", action="store_true", help="confirm the 4-line checklist for a sensitive change")
    s.add_argument("--install-hook", action="store_true", help="review every git push first")
    s.set_defaults(fn=cmd_review)

    s = sub.add_parser("pitch", help="a pitch for one person from your proof folder (data/next-yes/): only claims you can back up")
    s.add_argument("who", nargs="?", default="", help='who it is for, e.g. "Harbor Plumbing owner"')
    s.add_argument("--kind", choices=["customer", "funder", "boss", "users"], default="customer")
    s.add_argument("--ask", default="", help='the yes you want, e.g. "a paid 30-day pilot"')
    s.add_argument("--opportunity", default="", help="a file in next-yes/opportunities/ (or a path) to answer")
    s.add_argument("--may-name", action="store_true", help="also use ASK FIRST claims (you have their permission)")
    s.add_argument("--provider", default=None, help="model provider (default: your default)")
    s.add_argument("--check", action="store_true", help="list usable claims and gaps; no model call")
    s.set_defaults(fn=cmd_pitch)

    s = sub.add_parser("log", help="write the Agent Daily Log to your vault now: kbos log [today|YYYY-MM-DD]")
    s.add_argument("day", nargs="?", default="today")
    s.set_defaults(fn=cmd_log)

    s = sub.add_parser("board", help="the shared board: Inbox → Next → Doing → Waiting → Done, for people and agents")
    s.add_argument("action", nargs="?", choices=["list", "next"], default="list", help="next: the first card nothing blocks")
    s.add_argument("--status", choices=["inbox", "next", "doing", "waiting", "done"]); s.add_argument("--mine", action="store_true")
    s.set_defaults(fn=cmd_board)

    s = sub.add_parser("secure", help="security crew: audit <folder> (static rules, --variants <id>, --triage) | probe (your own KBOS on 127.0.0.1, GET only) | encrypt-db | decrypt-db")
    s.add_argument("action", choices=["audit", "probe", "encrypt-db", "decrypt-db"])
    s.add_argument("target", nargs="?", help="audit: the folder (default .) · probe: base URL (default this KBOS)")
    s.add_argument("--rule", help="only this rule id"); s.add_argument("--variants", metavar="FINDING_ID")
    s.add_argument("--triage", action="store_true", help="ask the local model whether each finding is real (capped at 20)")
    s.add_argument("--limit", type=int, default=60)
    s.set_defaults(fn=cmd_secure)

    s = sub.add_parser("debt", help="shortcuts agents took on purpose: list [--all] | resolve <id> | add <note> [--path]")
    s.add_argument("action", nargs="?", choices=["list", "resolve", "add"], default="list")
    s.add_argument("id", nargs="?", help="resolve: the debt id · add: the note")
    s.add_argument("--path"); s.add_argument("--all", action="store_true", help="include paid-back ones")
    s.set_defaults(fn=cmd_debt)

    s = sub.add_parser("design", help="the design gate by hand: design check <file or folder> [--advice]")
    s.add_argument("action", choices=["check"]); s.add_argument("path")
    s.add_argument("--advice", action="store_true", help="also list raw colours that should be tokens")
    s.add_argument("--limit", type=int, default=80)
    s.set_defaults(fn=cmd_design)

    s = sub.add_parser("spec", help='idea → constitution → spec → plan → tasks, one editable file each: kbos spec "<idea>" | '
                                    "list | show|next|board <id> | split <id> <task>")
    s.add_argument("words", nargs="*")
    s.add_argument("--project", default=""); s.add_argument("--provider")
    s.add_argument("--all", action="store_true", help="run every remaining stage without stopping")
    s.add_argument("--agent", help="board: assign every card to this agent and mark it agent-ready")
    s.set_defaults(fn=cmd_spec)

    s = sub.add_parser("task", help="board cards: add <title> | show|move|comment|assign|ready|share|context <id> | from-insight <n>")
    s.add_argument("action", choices=["add", "show", "move", "comment", "assign", "ready", "share", "context", "from-insight"])
    s.add_argument("args", nargs="+")
    s.add_argument("--deliverable", default="report", choices=["report", "brief", "table", "presentation", "decision", "recap"],
                   help="what the agent should produce (decision drafts a decision record; recap = meeting notes)")
    s.add_argument("--rubric", action="append", help="grade the result against factory/rubrics/<name> (repeatable)")
    s.add_argument("--brief", help="what and why; bullets = questions; a 'Constraints:' line then bullets")
    s.add_argument("--done-when", help="testable done-state (needed before an agent takes it)")
    s.add_argument("--to", help="assign to a person or agent"); s.add_argument("--agent", action="store_true", help="tag agent-ready")
    s.add_argument("--next", action="store_true", help="put it in Next (with --agent: an agent starts now)")
    s.set_defaults(fn=cmd_task)

    s = sub.add_parser("people", help="who is on the board: list | add <name> | token <name> | revoke <name>")
    s.add_argument("action", choices=["list", "add", "token", "revoke"], nargs="?", default="list"); s.add_argument("name", nargs="?")
    s.add_argument("--agent", metavar="PERSONA", help="add an agent that runs as this KBOS persona ('' = external AI)")
    s.add_argument("--contact", help="email or phone for share links (stays local)")
    s.add_argument("--role", default="member", choices=["member", "viewer"]); s.set_defaults(fn=cmd_people)

    s = sub.add_parser("contacts", help="the people in your work (M73): list | add <name> | show <name> | log | alias | merge | "
                                        "review | accept <id> | reject <id>")
    s.add_argument("action", choices=["list", "add", "show", "log", "alias", "merge", "review", "accept", "reject"],
                   nargs="?", default="list")
    s.add_argument("words", nargs="*", help="add/show/alias: a name · log: <name> <what happened> · merge: <keep> <merge> · "
                                            "accept/reject: a proposal id")
    s.add_argument("--kind", help="log: call | met | email | message | note (default note)")
    s.add_argument("--on", help="log: when it happened, YYYY-MM-DD (default now)")
    s.add_argument("--org", help="add: their organisation")
    s.add_argument("--role", help="add: their role")
    s.add_argument("--alias", action="append", help="add/alias: another name you use for them (repeat for more)")
    s.add_argument("--email", action="append", help="add: an email that identifies them (stays local)")
    s.set_defaults(fn=cmd_contacts)

    s = sub.add_parser("workspace", help="project folders registered with KBOS (M73): list | add <name> <folder> | remove <name>; "
                                         "add runs git init if needed and a secret scan before each commit")
    s.add_argument("action", choices=["list", "add", "remove"], nargs="?", default="list")
    s.add_argument("words", nargs="*", help="add: <name> <folder> · remove: <name>")
    s.add_argument("--no-git", action="store_true", help="add: don't run git init")
    s.set_defaults(fn=cmd_workspace)

    s = sub.add_parser("work-on", help="enter a workspace: where it is, its git state, and its open threads and promises")
    s.add_argument("name")
    s.set_defaults(fn=cmd_work_on)

    s = sub.add_parser("meeting", help="a call or meeting transcript (M73): import <file> proposes the meeting, its people "
                                       "and the actions said in it, for your review")
    s.add_argument("action", choices=["import"])
    s.add_argument("file")
    s.add_argument("--title", help="the meeting's name (default: the file name)")
    s.add_argument("--on", help="when it happened, YYYY-MM-DD (default today)")
    s.add_argument("--me", default="", help="your name as it appears in the transcript (your lines become what you owe)")
    s.set_defaults(fn=cmd_meeting)

    s = sub.add_parser("email", help="email triage and drafts (M73), never sends: triage | label <sender|@domain> <label> | "
                                     "draft <email-id> --say \"...\"")
    s.add_argument("action", choices=["triage", "label", "draft"], nargs="?", default="triage")
    s.add_argument("words", nargs="*", help="label: <sender or @domain> important|later|ignore · draft: <email id>")
    s.add_argument("--days", type=int, default=7, help="triage: how far back")
    s.add_argument("--propose", action="store_true", help="triage: propose important senders who aren't contacts yet")
    s.add_argument("--say", default="", help="draft: what you want to say (KBOS adds To, Subject, greeting)")
    s.set_defaults(fn=cmd_email)

    s = sub.add_parser("summary", help="the owner summary (M73): show it, rewrite it now, or fade old helped/hurt counters")
    s.add_argument("action", choices=["show", "rewrite", "fade"], nargs="?", default="show")
    s.set_defaults(fn=cmd_summary)

    s = sub.add_parser("inbox", help="saved sessions (M73): list what's waiting, or process it now into memory proposals")
    s.add_argument("action", choices=["list", "process"], nargs="?", default="list")
    s.set_defaults(fn=cmd_inbox)

    s = sub.add_parser("who", help="one person's dossier (M73): their org, other names, what's owed both ways, meetings, "
                                   "last contact, and your memories about them with sources; asks which one if a name fits two")
    s.add_argument("name", nargs="+", help="a name, alias, email or id")
    s.add_argument("--json", action="store_true", help="the dossier as JSON")
    s.set_defaults(fn=cmd_who)

    s = sub.add_parser("owed", help="what you owe and what you're owed (M73): list | add <what> --to NAME | done <id> | "
                                    "drop <id>; --all: the owner's view across company workspaces")
    s.add_argument("action", choices=["list", "add", "done", "drop"], nargs="?", default="list")
    s.add_argument("words", nargs="*", help="add: what is owed · done/drop: an action id")
    s.add_argument("--to", help="the person (a name, alias or id)")
    s.add_argument("--them", action="store_true", help="they owe you (default: you owe them)")
    s.add_argument("--due", help="add: due date, YYYY-MM-DD")
    s.add_argument("--all", action="store_true", help="every company workspace side by side, read-only (owner only)")
    s.set_defaults(fn=cmd_owed)

    s = sub.add_parser("connect", help="connectors: any MCP server as KBOS tools + knowledge "
                                       "(list|add|remove|on|off|test|tools|sync|import|notebooklm|gmail|claude-code), "
                                       "or plug KBOS into an AI tool: cursor|codex|windsurf|claude-desktop|gemini|vscode|--all")
    s.add_argument("action", choices=["list", "add", "remove", "on", "off", "test", "tools", "sync", "import", "notebooklm",
                                      "gmail", "claude-code", "cursor", "codex", "windsurf", "claude-desktop", "gemini", "vscode"],
                   nargs="?", default="list")
    s.add_argument("name", nargs="?")
    s.add_argument("--url", help="HTTP (streamable) MCP server URL"); s.add_argument("--command", help="local (stdio) server command")
    s.add_argument("--arg", action="append", help="argument for --command (repeatable)")
    s.add_argument("--env", action="append", help=".env variable name to pass to a local server (repeatable)")
    s.add_argument("--header", action="append", help='HTTP header, e.g. "Authorization=Bearer ${MY_TOKEN}" (value from .env)')
    s.add_argument("--ask-always", action="store_true", help="every call waits for your approval (default: read-only tools run)")
    s.add_argument("--desktop", action="store_true", help="it controls mouse/keyboard/apps (needs computer access full)")
    s.add_argument("--local", action="store_true", help="an HTTP server on this machine (allowed at privacy level local)")
    s.add_argument("--sync-resources", action="store_true", help="read its resources into your knowledge on every sync")
    s.add_argument("--yes", action="store_true", help="import: actually add them (default: preview only); --hook and the AI "
                                                   "tools: write without asking")
    s.add_argument("--move-secrets", action="store_true", help="import: write secrets found in Claude's config into .env")
    s.add_argument("--account", help="gmail: a label for the mailbox you sign in to (default personal; repeat for more)")
    s.add_argument("--hook", action="store_true", help="claude-code, cursor, codex, gemini: start every session with your KBOS "
                                                       "brief; windsurf, vscode: a short 'recall from kbos' rules block (shows the change, asks first)")
    s.add_argument("--remove", action="store_true", help="claude-code: remove the hooks; other tools: remove what KBOS wrote "
                                                         "(with --hook: only the hooks/rules)")
    s.add_argument("--all", action="store_true", help="connect every AI tool whose config folder exists (with --hook, --remove)")
    s.add_argument("--capture", action="store_true", help="claude-code: save your messages when a session ends, to become "
                                                          "memory proposals later (M73); with --remove: turn it off")
    s.add_argument("--guard", action="store_true", help="claude-code, codex, cursor, gemini (or --all): turn on the KBOS guard (blocks secret reads, engine edits "
                   "from other projects, and one company reaching into another's folder); with --remove: turn it off")
    s.add_argument("--plugin", action="store_true", help="claude-code: build the KBOS Claude Code plugin (kb-* skills, ICM tools, "
                                                         "MCP, hooks) for this install and print the /plugin lines to run")
    s.add_argument("--hooks", choices=["auto", "yes", "no"], default="auto",
                   help="--plugin: include the hooks (auto: only if ~/.claude/settings.json doesn't already run them)")
    s.set_defaults(fn=cmd_connect)

    s = sub.add_parser("context", help="the brief an AI tool gets at session start for this folder: project memory, standing "
                                       "answers, preferences, promises due (SQLite only, fast)")
    s.add_argument("--for-hook", action="store_true", help="wrapped as evidence for a Claude Code SessionStart hook; silent on any error")
    s.add_argument("--cwd", help="the folder (default: the current one)")
    s.add_argument("--max-tokens", type=int, default=600); s.set_defaults(fn=cmd_context)

    s = sub.add_parser("observer", help="the session observer (M67): status | label [<id> yes|no] | speak | quiet; "
                                        "log-only until 50 labelled offers are 70%% useful")
    s.add_argument("action", choices=["status", "label", "speak", "quiet"], nargs="?", default="status")
    s.add_argument("words", nargs="*", help="label: the offer id, then yes or no")
    s.set_defaults(fn=cmd_observer)

    s = sub.add_parser("notebook", help="NotebookLM (after `kbos connect notebooklm`): list | ask <notebook> <question> | "
                                        "studio <notebook> <report|quiz|flashcards|mind_map|data_table|audio|video|slide_deck|infographic>")
    s.add_argument("action", choices=["list", "ask", "studio"], nargs="?", default="list")
    s.add_argument("words", nargs="*", help="ask: notebook (title or id) then the question · studio: notebook then the type")
    s.add_argument("--prompt", default="", help="studio: what to focus on")
    s.set_defaults(fn=cmd_notebook)

    s = sub.add_parser("computer", help="this computer: show | scan | suggest | access read|commands|full")
    s.add_argument("action", choices=["show", "scan", "suggest", "access"], nargs="?", default="show"); s.add_argument("level", nargs="?")
    s.set_defaults(fn=cmd_computer)

    s = sub.add_parser("privacy", help="what KBOS stores and where it goes: report [--out] | erase \"<name>\" --preview / --yes --token")
    s.add_argument("action", choices=["report", "erase"]); s.add_argument("name", nargs="?")
    s.add_argument("--out"); s.add_argument("--yes", action="store_true"); s.add_argument("--token")
    s.add_argument("--documents", help="erase: all, or comma-separated document ids to delete too")
    s.set_defaults(fn=cmd_privacy)

    s = sub.add_parser("launch", help="before you launch something you built: check <folder> | prompts <folder> (security + business protection)")
    s.add_argument("action", choices=["check", "prompts"]); s.add_argument("folder")
    s.add_argument("--answer", action="append", help="id=yes|no for what only you can say (saved for next time)")
    s.set_defaults(fn=cmd_launch)

    s = sub.add_parser("grant", help="access that ends: kbos grant computer commands|full --job \"…\" --for 2h | connector:<name> --job | list | end <id>")
    s.add_argument("scope", nargs="?", help="computer | connector:<name> | list | end")
    s.add_argument("level", nargs="?", help="computer: commands | full · end: the grant id")
    s.add_argument("--job", help="the one written job this access is for")
    s.add_argument("--for", dest="time", default="60m", help="time limit: 30m, 2h, 1d (default 60m)")
    s.add_argument("--run", help="only this run gets it, and it ends when the run finishes")
    s.add_argument("--all", action="store_true", help="list: include ended grants")
    s.set_defaults(fn=cmd_grant)

    s = sub.add_parser("phone", help="this phone (iPhone via Shortcuts): show | access off|capture|sync|act")
    s.add_argument("action", choices=["show", "access"], nargs="?", default="show"); s.add_argument("level", nargs="?")
    s.set_defaults(fn=cmd_phone)

    s = sub.add_parser("grade", help="grade a file or a run's report against a rubric in factory/rubrics/ (`kbos grade list`)")
    s.add_argument("rubric"); s.add_argument("target", nargs="?"); s.add_argument("--provider"); s.set_defaults(fn=cmd_grade)

    s = sub.add_parser("monitor", help="watch a run live"); s.add_argument("run_id")
    s.add_argument("--no-follow", action="store_true"); s.set_defaults(fn=cmd_monitor)

    s = sub.add_parser("runs", help="list recent runs (--archive <run> zips a run's delivered files)")
    s.add_argument("--limit", type=int, default=15); s.add_argument("--archive", metavar="RUN_ID")
    s.set_defaults(fn=cmd_runs)

    s = sub.add_parser("team", help="saved teams (swarms): list | show <key> | run <key> --var k=v | new <key> [--from] "
                       '| schedule <key> "mon 08:00" [--off]')
    s.add_argument("action", choices=["list", "show", "run", "new", "schedule"], nargs="?", default="list")
    s.add_argument("key", nargs="?", default="")
    s.add_argument("when", nargs="?", help='schedule: "mon 08:00", "daily 07:30", "weekdays 09:00", "1st 09:00"')
    s.add_argument("--var", action="append", help="name=value for the team's {vars} (repeat)")
    s.add_argument("--provider"); s.add_argument("--budget", type=int)
    s.add_argument("--from", dest="base", help="new: copy this team")
    s.add_argument("--from-run", dest="from_run", help="new: turn a finished run's crew into a team")
    s.add_argument("--off", action="store_true", help="schedule: remove it")
    s.set_defaults(fn=cmd_team)

    s = sub.add_parser("update", help="update KBOS safely: --check | (from git) | --from <folder|zip> | --rollback")
    s.add_argument("--check", action="store_true", help="only say whether a newer version exists and what changed")
    s.add_argument("--from", dest="source", default="", help="a folder or .zip of a newer KBOS (default: git remote)")
    s.add_argument("--yes", action="store_true", help="don't ask (backups still happen)")
    s.add_argument("--rollback", action="store_true", help="undo the last update from its backup")
    s.add_argument("--no-build", action="store_true", help="skip reinstalling Python and rebuilding the dashboard")
    s.set_defaults(fn=cmd_update)

    s = sub.add_parser("answer", help="answer a worker's question / approve a spec")
    s.add_argument("run_id"); s.add_argument("answer"); s.add_argument("--task"); s.set_defaults(fn=cmd_answer)

    s = sub.add_parser("cancel", help="cancel a run"); s.add_argument("run_id"); s.set_defaults(fn=cmd_cancel)
    s = sub.add_parser("retry", help="requeue a failed task"); s.add_argument("task_id"); s.set_defaults(fn=cmd_retry)

    s = sub.add_parser("eval", help="run evals (synthetic cases, or --golden: real questions on your own library)")
    s.add_argument("action", choices=["run", "golden", "gate", "compare", "prompts"]); s.add_argument("sub", nargs="?", choices=["list", "add", "draft"], default="list")
    s.add_argument("--models", help='compare: "provider/model,provider/model" on the same offline suite')
    s.add_argument("--label", default=""); s.add_argument("--provider"); s.add_argument("--only")
    s.add_argument("--golden", action="store_true", help="run: your golden set (data/evals/golden.yaml) against your real library")
    s.add_argument("--strict", action="store_true", help="run: exit 2 if any case fails (CI)")
    s.add_argument("--question"); s.add_argument("--doc", action="append", help="golden add: the answer must cite this document (title part)")
    s.add_argument("--fact", action="append", help="golden add: the answer must contain this"); s.add_argument("--abstain", action="store_true")
    s.add_argument("--n", type=int, default=25); s.add_argument("--yes", action="store_true")
    s.set_defaults(fn=cmd_eval)

    s = sub.add_parser("architecture", help="draw KBOS (docs/architecture/map.md) with why each part exists; --check lists parts with no recorded reason")
    s.add_argument("--check", action="store_true"); s.add_argument("--strict", action="store_true", help="check: exit 1 if any part lacks a reason")
    s.set_defaults(fn=cmd_architecture)

    s = sub.add_parser("models", help="model value scoreboard: score (pass rate per $, output tokens per task, real use) | use <role> <provider/model>")
    s.add_argument("action", nargs="?", choices=["score", "use"], default="score")
    s.add_argument("role", nargs="?"); s.add_argument("ref", nargs="?")
    s.set_defaults(fn=cmd_models)

    s = sub.add_parser("sync", help="re-import the folders in [knowledge] sync (new/changed files only)")
    s.add_argument("--plan", action="store_true", help="dry run: show what would be imported and skipped, write nothing")
    s.add_argument("--full", action="store_true", help="re-read every folder (ignore the saved folder listings)")
    s.set_defaults(fn=cmd_sync)

    s = sub.add_parser("projects", help="your projects, most recently changed first (labels from folders)")
    s.add_argument("--limit", type=int, default=40)
    s.add_argument("--relabel", action="store_true", help="recompute every file's project label first")
    s.set_defaults(fn=cmd_projects)

    s = sub.add_parser("wiki", help="the LLM-maintained wiki: status | compile | lint | log | layout | fix-titles")
    s.add_argument("action", choices=["status", "compile", "build", "lint", "log", "layout", "fix-titles"],
                   help="build = compile every project's key docs (A) and then all your own docs (B), as one job · "
                        "layout = the vault's router, folder CONTEXT.md files, catalog shards and log rotation · "
                        "fix-titles = retitle pages with broken titles and rewrite links to them")
    s.add_argument("--dry-run", action="store_true", help="fix-titles: list what would change, change nothing")
    s.add_argument("--phases", default="AB", help="build: A = project map, B = all own docs (default AB)")
    s.add_argument("target", nargs="?", help="compile: a document id, or a folder path prefix (default: next uncompiled sources)")
    s.add_argument("--limit", type=int, default=10, help="compile at most N sources (default 10)")
    s.add_argument("--max-cost", type=float, default=0.0, help="stop once model cost reaches this many dollars")
    s.add_argument("--collection", choices=["main", "reference"], default="main")
    s.add_argument("--include-code", action="store_true", help="also compile code files (off: code is better read raw)")
    s.add_argument("--force", action="store_true", help="recompile even if the source is unchanged")
    s.add_argument("--concurrency", type=int, default=4,
                   help="build: sources compiled at the same time in phase B (default 4; more = faster, same cost)")
    s.add_argument("--skip", action="append", metavar="FOLDER",
                   help="build: leave out sources under this folder (repeat; * = any characters in one folder name)")
    s.add_argument("--provider"); s.set_defaults(fn=cmd_wiki)

    s = sub.add_parser("graphify", help="map a project folder into a queryable knowledge graph (graph.json, GRAPH_REPORT.md, graph.html)")
    s.add_argument("folder", nargs="?", default=".")
    s.add_argument("--name", help="graph name (default: the folder's name)")
    s.add_argument("--exclude", action="append", metavar="FOLDER", help="also skip folders with this name (repeat)")
    s.add_argument("--no-project-copy", action="store_true", help="don't write <folder>/graphify-out/ (data/graphs/ only)")
    s.add_argument("--infer", action="store_true", help="add a model layer: concepts and links between files, labelled INFERRED")
    s.add_argument("--max-cost", type=float, default=1.0, help="--infer: stop at this many dollars (default 1.00)")
    s.add_argument("--quiet", action="store_true", help="don't print the report")
    s.set_defaults(fn=cmd_graphify)

    s = sub.add_parser("graph", help="query a project graph: explain <name> | path <a> <b> | ask <question> | "
                                     "impact [files] (what your change touches) | symbol <name> | list")
    s.add_argument("action", choices=["explain", "path", "ask", "impact", "symbol", "list"])
    s.add_argument("--depth", type=int, default=2, help="impact: how many hops out from the changed files")
    s.add_argument("terms", nargs="*")
    s.add_argument("--graph", help="graph name, folder, or graph.json (default: the folder you're in, else the last built)")
    s.add_argument("--max-nodes", type=int, default=40, help="ask: size of the returned subgraph")
    s.add_argument("--json", action="store_true")
    s.set_defaults(fn=cmd_graph)

    s = sub.add_parser("maintenance", help="apply retention policy (factory/config/policies/retention.yaml)")
    s.set_defaults(fn=cmd_maintenance)

    s = sub.add_parser("cache", help="answer cache: stats | clear (repeated questions answered instantly, $0)")
    s.add_argument("action", choices=["stats", "clear"], nargs="?", default="stats")
    s.add_argument("--hours", type=int, default=24)
    s.set_defaults(fn=cmd_cache)

    s = sub.add_parser("mcp", help="serve KBOS tools to Claude Code / Claude Desktop over MCP (stdio)")
    s.set_defaults(fn=cmd_mcp)

    s = sub.add_parser("store", help="Telegram storage: init | status | upload <path> | restore <id> | backup | sync | recover | cleanup")
    s.add_argument("action", choices=["init", "status", "upload", "restore", "backup", "sync", "recover", "cleanup"])
    s.add_argument("--yes", action="store_true", help="cleanup: really delete the leftover copies it lists")
    s.add_argument("target", nargs="?", help="upload: a file path · restore: a stored file id")
    s.add_argument("--out", help="restore/recover: where to write the file (default data/restored/; runs go back to data/runs/)")
    s.add_argument("--write", action="store_true", help="init: write the new key into .env without showing it")
    s.set_defaults(fn=cmd_store)

    s = sub.add_parser("backup", help="restore-test: prove a database copy opens and checks clean, and time it")
    s.add_argument("action", choices=["restore-test"])
    s.add_argument("--keep", action="store_true", help="keep the tested copy in data/backups/ (default: delete it)")
    s.set_defaults(fn=cmd_backup)

    s = sub.add_parser("google-auth", help="authorize Google Calendar/Docs (one time)")
    s.set_defaults(fn=cmd_google_auth)
    return p


def main(argv: list[str] | None = None) -> None:
    for stream_ in (sys.stdout, sys.stderr):  # Windows consoles default to cp1252
        if hasattr(stream_, "reconfigure"):
            stream_.reconfigure(encoding="utf-8", errors="replace")
    setup_logging("WARNING")
    args = build_parser().parse_args(argv)
    from ..storage.db import MigrationFailed
    try:
        args.fn(args)
    except MigrationFailed as exc:          # rolled back and recorded: say what to do instead of a traceback
        sys.exit(str(exc))
    except (LookupError, FileNotFoundError, ValueError) as exc:     # a missing id or file, a bad value (M74)
        if os.environ.get("KBOS_DEBUG"):    # KBOS_DEBUG=1 shows the traceback, to tell a real bug from bad input
            raise
        sys.exit(f"kbos: {_reason(exc)}")


def _reason(exc: BaseException) -> str:
    """One line for a CLI user. KeyError('x') prints as "'x'", so say what wasn't found."""
    msg = str(exc.args[0]) if isinstance(exc, KeyError) and exc.args else str(exc)
    if isinstance(exc, KeyError) and " " not in msg:
        msg = f"not found: {msg}"
    if isinstance(exc, FileNotFoundError) and (exc.filename or " " not in msg or "/" in msg or "\\" in msg):
        msg = f"no such file or folder: {exc.filename or msg}"     # FileNotFoundError(path) carries only the path
    return " ".join(msg.split()) or type(exc).__name__


if __name__ == "__main__":
    main()
