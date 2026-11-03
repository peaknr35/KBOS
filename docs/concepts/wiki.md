# The LLM wiki

> **Add-on, off by default, frozen until 2027-01-30** (KBOS Slim Core, M68). Turn it on with `[features] addons = ["wiki"]`: [add-ons.md](add-ons.md).

An idea from Andrej Karpathy: instead of re-reading raw files for every question, let a model **compile** your
sources into a small wiki of linked Markdown pages (one per project, topic or person), keep an index and a log,
and lint it for broken links and contradictions. Answers then start from the compiled page and use raw passages as
backup.

| Command | Does |
|---|---|
| `kbos wiki status` | pages, sources not yet compiled, estimated cost |
| `kbos wiki compile <source>` | compile one source into the wiki |
| `kbos wiki build` | phase A: a page per project from its key docs; phase B: all your own docs (`--max-cost` caps spend, `--concurrency N` compiles N at once, default 4; `--skip FOLDER` leaves a folder out, repeatable, `*` within one folder name; stopping and re-running resumes) |
| `kbos wiki lint` | find broken links, orphans, contradictions |
| `kbos wiki log` | what changed and why |

The pages are plain Markdown in your wiki folder (`[wiki] dir`, default `KB OS/` inside the KBOS folder; open it in Obsidian if you like), written to
the style in `factory/config/wiki/SCHEMA.md`. They're your product: KBOS never publishes them. Use a cheap model for
compiling (`[wiki] model`).

Code: `app/src/kbos/wiki/` · dashboard: Wiki screen.
