"""The vault's ICM layer: what lets a person or an agent find their way through thousands of wiki pages cheaply.

KBOS writes it around the pages, never by moving them:
- `AGENTS.md` (the router) + `CLAUDE.md` (a one-line pointer to it);
- one `CONTEXT.md` per type folder: its job, who writes it, how to find a page, its most-linked pages;
- `index.md` as a short hub, with the catalog split into `<folder>/_index/<letter>.md` shards;
- `log.md` trimmed to the latest entries, the full history in `log/YYYY-MM.md` (Wiki.log writes both).

Everything here is generated (`kbos wiki layout`, and on every index rebuild): edit `factory/templates/vault/`.
"""

from __future__ import annotations

import re
from collections import Counter, defaultdict
from pathlib import Path

from ..paths import VAULT_TEMPLATES

SYSTEM_FILES = {"AGENTS.md", "CLAUDE.md", "CONTEXT.md", "SCHEMA.md", "index.md", "log.md"}
SHARD_MAX = 300              # entries per shard before a letter splits into two-letter shards
SUMMARY_CHARS = 120
LOG_KEEP = 40                # entries kept in log.md (≈ "what changed lately"); the rest live in log/YYYY-MM.md
TITLE_MAX = 120

# type -> (label, one job, written by, when to look here, human check)
TYPE_INFO = {
    "source": ("Sources", "one page per imported document: what it is, its key takeaways, what it changes.",
               "the wiki compiler (`kbos wiki compile`, app/src/kbos/wiki/compile.py) from each document",
               "you need what one note, PDF or chat said, or where a claim came from.",
               "The summary matches the original document (`sources:` holds its id); nothing is invented."),
    "project": ("Projects", "one page per project or client: goals, stack, status, decisions, open questions, people.",
                "the wiki compiler, updated as new sources mention the project",
                "you're working on a project and need its current state and decisions.",
                "Status and decisions are current; each claim cites a source."),
    "entity": ("Entities", "one page per person, company, product, tool or place.",
               "the wiki compiler", "you need what you know about a named person, company or tool.",
               "Facts about people are right and sourced; private details belong in your notes, not here."),
    "concept": ("Concepts", "one page per idea, method, technique or recurring topic.",
                "the wiki compiler", "you need how an idea or method works, or where it shows up across your notes.",
                "One page per idea: near-duplicates get merged (`kbos wiki lint`)."),
    "answer": ("Answers", "one page per good answer you chose to keep.",
               "you, from Ask (\"Save to wiki\")", "a question was answered well before.",
               "The answer still holds; its citations still exist."),
    "overview": ("Overviews", "one page per synthesis across many pages.", "the wiki compiler",
                 "you need the big picture of a theme before reading its pages.",
                 "It reflects the pages it links; contradictions are listed, not hidden."),
    "loop": ("Loops", "one page per KBOS Loop: the task, the bar, every round's score and the final draft.",
             "the KBOS Loop (app/src/kbos/runtime/loop.py)", "you want a past loop's result or how its score moved.",
             "The final draft meets the bar you set."),
    "daily": ("Daily log", "one page per day: what agents finished, files, what waits on you, spend.",
              "the Agent Daily Log (app/src/kbos/memory/daily_log.py), no model call",
              "you want what happened on a given day.", "Nothing here is invented: it is built from the activity log."),
    "notebooklm": ("NotebookLM", "one page per NotebookLM Studio item (report, quiz, flashcards, mind map, table).",
                   "`kbos notebook studio` (app/src/kbos/connectors/notebooklm.py)",
                   "you want something NotebookLM made from a notebook.", "It matches what NotebookLM produced."),
}


def _clean_once(title: str) -> str:
    lines = [ln.strip() for ln in str(title or "").replace("\r", "").split("\n") if ln.strip()]
    t = re.sub(r"^#+\s*", "", lines[0] if lines else "")
    t = re.sub(r"\\([\\`*_{}\[\]()#+\-.!|>])", r"\1", t)
    t = re.sub(r"\s+", " ", t.replace("[[", "").replace("]]", "").replace("|", "-")).strip()
    if len(t) > TITLE_MAX:
        cut = t[:TITLE_MAX - 1]
        t = (cut.rsplit(" ", 1)[0] if " " in cut[60:] else cut).rstrip(" ,;:-") + "…"
    return t or "Untitled"


def clean_title(title: str) -> str:
    """One readable line: first non-empty line, no leading #, markdown escapes undone, at most 120 characters.
    Applied until nothing changes, so a cleaned title is never 'dirty' again (\\\\> → \\> → >)."""
    t = _clean_once(title)
    for _ in range(5):
        nxt = _clean_once(t)
        if nxt == t:
            break
        t = nxt
    return t


RESERVED = {n.lower() for n in SYSTEM_FILES}


def is_page_file(f: Path) -> bool:
    """Windows and macOS ignore case: a page named context.md IS the folder's CONTEXT.md, so compare lowercased."""
    return f.suffix == ".md" and f.name.lower() not in RESERVED and not f.name.startswith("_")


def safe_slug(slug: str) -> str:
    """A page file name that can never collide with a system file (context.md, index.md, log.md…)."""
    return f"{slug}-page" if f"{slug}.md".lower() in RESERVED else slug


def move_reserved_pages(root: Path, types: dict[str, str]) -> list[tuple[str, str]]:
    """A page already named like a system file (sources/context.md) would be overwritten by the folder contract:
    rename it first. Links go by title, so nothing breaks. Returns [(old path, new path)]."""
    moved = []
    for folder in types.values():
        d = root / folder
        if not d.is_dir():
            continue
        for f in d.iterdir():
            if f.is_file() and f.name.lower() in RESERVED and f.name != "CONTEXT.md" and f.suffix.lower() == ".md":
                text = f.read_text(encoding="utf-8", errors="replace")
                if "kbos: system" in text[:40]:
                    continue
                dest, n = d / f"{f.stem.lower()}-page.md", 2
                while dest.exists():
                    dest, n = d / f"{f.stem.lower()}-page-{n}.md", n + 1
                f.rename(dest)
                moved.append((str(f), str(dest)))
    return moved


def _template(name: str) -> str:
    return (VAULT_TEMPLATES / name).read_text(encoding="utf-8")


def _link(title: str) -> str:
    """A [[link]] to a page by its real title (on one line), so it resolves even before fix-titles has run."""
    return f"[[{' '.join(str(title).split())}]]"


def _write(f: Path, text: str) -> bool:
    """Write only when the content changed (so a layout run twice touches nothing the second time)."""
    if f.exists() and f.read_text(encoding="utf-8") == text:
        return False
    f.parent.mkdir(parents=True, exist_ok=True)
    tmp = f.with_name(f.name + ".tmp")
    tmp.write_text(text, encoding="utf-8")
    tmp.replace(f)
    return True


def _shard_key(title: str, width: int) -> str:
    s = re.sub(r"[^a-z0-9]", "", title.lower())
    if not s:
        return "other"
    if s[0].isdigit():
        return "0-9"
    return s[:width].ljust(width, "_") if width > 1 else s[0]


def shards(pages: list[dict]) -> dict[str, list[dict]]:
    """Pages → {shard key: pages}: one letter each, split into two-letter shards when a letter holds > SHARD_MAX."""
    by1: dict[str, list[dict]] = defaultdict(list)
    for p in pages:
        by1[_shard_key(p["title"], 1)].append(p)
    out: dict[str, list[dict]] = {}
    for k, group in by1.items():
        if len(group) <= SHARD_MAX or k in ("0-9", "other"):
            out[k] = group
            continue
        for p in group:
            out.setdefault(_shard_key(p["title"], 2), []).append(p)
    return {k: sorted(v, key=lambda p: p["title"].lower()) for k, v in sorted(out.items())}


def _line(p: dict) -> str:
    s = re.sub(r"\s+", " ", p.get("summary") or "").strip()
    s = s[:SUMMARY_CHARS - 1].rstrip() + "…" if len(s) > SUMMARY_CHARS else s
    return f"- {_link(p['title'])}" + (f" — {s}" if s else "")


def write_index(root: Path, pages: list[dict], types: dict[str, str]) -> dict:
    """index.md = a short hub; the catalog itself = per-folder letter shards. Stale shards are removed."""
    by_type: dict[str, list[dict]] = defaultdict(list)
    for p in pages:
        by_type[p["type"] if p["type"] in types else "concept"].append(p)
    rows, biggest = [], 0
    for type, folder in types.items():
        group = by_type.get(type, [])
        d = root / folder / "_index"
        if not group:
            if d.is_dir():
                for old in d.glob("*.md"):
                    old.unlink()
            continue
        parts = shards(group)
        for key, items in parts.items():
            text = (f"---\nkbos: system\n---\n# {folder} · {key.upper()}\n\n{len(items)} pages · generated by "
                    f"`kbos wiki layout`. Agents: search instead of reading this.\n\n" + "\n".join(_line(p) for p in items) + "\n")
            _write(d / f"{key}.md", text)
            biggest = max(biggest, len(text.encode("utf-8")))
        for old in d.glob("*.md"):
            if old.stem not in parts:
                old.unlink()
        links = " · ".join(f"[{k.upper()}]({folder}/_index/{k}.md)" for k in parts)
        rows.append(f"| [{TYPE_INFO.get(type, (folder.capitalize(),))[0]}]({folder}/CONTEXT.md) | {len(group)} | {links} |")
    hub = ("---\nkbos: system\n---\n# Wiki index\n\n"
           f"{len(pages)} pages · generated by `kbos wiki layout`, don't edit by hand.\n\n"
           "**Agents: don't read the catalog to find something.** Search (`kbos ask`, MCP `search_knowledge` / "
           "`wiki_page`) and read [AGENTS.md](AGENTS.md). The catalog is for people browsing.\n\n"
           "| Folder | Pages | By letter |\n|---|---|---|\n" + "\n".join(rows) + "\n")
    _write(root / "index.md", hub)
    return {"pages": len(pages), "hub_bytes": len(hub.encode("utf-8")), "largest_shard_bytes": biggest}


def _inbound(pages: list[dict]) -> Counter:
    by = {p["title"].lower(): p["title"] for p in pages}
    c: Counter = Counter()
    for p in pages:
        for link in p.get("links") or []:
            t = by.get(link.lower())
            if t and t != p["title"]:
                c[t] += 1
    return c


def write_contracts(root: Path, pages: list[dict], types: dict[str, str]) -> int:
    """The router (AGENTS.md + CLAUDE.md pointer) and one CONTEXT.md per type folder that has pages."""
    counts = Counter(p["type"] for p in pages)
    inbound = _inbound(pages)
    folder_tpl = _template("folder-CONTEXT.md")
    rows, written = [], 0
    for type, folder in types.items():
        if not counts.get(type) and not (root / folder).is_dir():
            continue
        label, job, writer, when, check = TYPE_INFO.get(type, (folder.capitalize(), f"one page per {type}.", "KBOS",
                                                              f"you need a {type} page.", "Pages are sourced."))
        rows.append(f"| [`{folder}/`]({folder}/CONTEXT.md) | {job.split(':')[0].removeprefix('one page per ').rstrip('.')}"
                    f" | {counts.get(type, 0)} |")
        top = sorted((p for p in pages if p["type"] == type), key=lambda p: (-inbound[p["title"]], p["title"].lower()))[:5]
        entry = "\n".join(f"- {_link(p['title'])} ({inbound[p['title']]} links)" for p in top) or "- (no pages yet)"
        text = folder_tpl.format(folder=folder, label=label, job=job[0].upper() + job[1:], count=counts.get(type, 0),
                                 writer=writer, type=type, when=when[0].upper() + when[1:], entry_points=entry, check=check)
        written += _write(root / folder / "CONTEXT.md", text)
    router = _template("AGENTS.md").format(total=len(pages), rows="\n".join(rows))
    written += _write(root / "AGENTS.md", router)
    written += _write(root / "CLAUDE.md", "@AGENTS.md\n")
    return written


ENTRY = re.compile(r"^## \[(\d{4}-\d{2})-\d{2}\]", re.M)


def month_header(month: str) -> str:
    return f"---\nkbos: system\n---\n# Wiki log · {month}\n\n"


def split_log(text: str) -> tuple[str, list[str]]:
    """log text → (its header, entries each starting with '## [YYYY-MM-DD]')."""
    starts = [m.start() for m in ENTRY.finditer(text)]
    if not starts:
        return text, []
    return text[:starts[0]], [text[a:b].rstrip("\n") + "\n" for a, b in zip(starts, [*starts[1:], len(text)], strict=True)]


def rotate_log(root: Path) -> dict:
    """log.md → the latest LOG_KEEP entries + a pointer; older entries are guaranteed to be in log/YYYY-MM.md.
    Entries already in a month file aren't added twice (Wiki.log writes both files as it goes)."""
    f = root / "log.md"
    if not f.exists():
        return {"entries": 0, "months": 0}
    _, entries = split_log(f.read_text(encoding="utf-8"))
    by_month: dict[str, list[str]] = defaultdict(list)
    for e in entries:
        by_month[ENTRY.match(e).group(1)].append(e)
    for month, items in by_month.items():
        mf = root / "log" / f"{month}.md"
        have = mf.read_text(encoding="utf-8") if mf.exists() else month_header(month)
        seen = Counter(split_log(have)[1])
        new = []
        for e in items:                       # the same entry can legitimately repeat: count, don't just test
            if seen[e]:
                seen[e] -= 1
            else:
                new.append(e)
        if new:
            _write(mf, have.rstrip("\n") + "\n\n" + "\n".join(new))
    months = sorted(p.stem for p in (root / "log").glob("*.md")) if (root / "log").is_dir() else []
    head = ("# Wiki log\n\nThe latest entries (ingests, answers filed, lint passes). Older ones, by month: "
            + " · ".join(f"[{m}](log/{m}.md)" for m in months[-12:]) + ("" if months else "none yet") + "\n\n")
    _write(f, head + "\n".join(entries[-LOG_KEEP:]))
    return {"entries": len(entries), "months": len(months)}


def bad_titles(pages: list[dict]) -> list[dict]:
    return [p for p in pages if clean_title(p["title"]) != p["title"]]
