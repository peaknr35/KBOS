"""The LLM Wiki: interlinked markdown pages that KBOS writes and keeps current on top of your raw sources
(Karpathy's "LLM Wiki" pattern). Sources are compiled once into the wiki instead of being re-derived on every question.

Files live in `settings.wiki_dir` (default `KB OS/`): `<type folder>/<slug>.md` + `index.md` (catalog) + `log.md`
(append-only timeline) + `SCHEMA.md` (the rules the compiler follows; yours to edit). Every page is also indexed into
knowledge as collection "wiki", so answers can use the compiled synthesis first. Compiling lives in `compile.py`.
"""

from __future__ import annotations

import json
import os
import re
import threading
import time
from datetime import date, datetime, timezone
from pathlib import Path

import yaml

from ..paths import WIKI_SCHEMA
from ..storage.db import DBOperationalError

TYPES = {"source": "sources", "project": "projects", "entity": "entities", "concept": "concepts",
         "answer": "answers", "overview": "overviews",
         "loop": "loops", "daily": "daily",        # M27: KBOS Loop results, the Agent Daily Log
         "notebooklm": "notebooklm"}               # M28: NotebookLM Studio outputs
LINK = re.compile(r"\[\[([^\]|#]+)(?:#[^\]|]*)?(?:\|[^\]]*)?\]\]")
FRONT = re.compile(r"\A---\s*\n(.*?)\n---\s*\n?", re.S)


def slugify(title: str) -> str:
    import unicodedata                                   # 𝐀𝐈 → ai: styled letters made 4-byte, unopenable file names
    s = re.sub(r"[^\w\s-]", "", unicodedata.normalize("NFKC", title).lower()).strip()
    return re.sub(r"[\s_-]+", "-", s)[:80] or "untitled"


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class _NoAliasLoader(yaml.SafeLoader):
    """Front matter never needs YAML aliases, and a few aliased lines can expand into gigabytes (an "alias bomb")."""

    def compose_node(self, parent, index):
        if self.check_event(yaml.AliasEvent):
            raise yaml.YAMLError("YAML aliases aren't allowed in page front matter")
        return super().compose_node(parent, index)


def load_front(text: str):
    """Parse front-matter YAML safely: SafeLoader without aliases."""
    return yaml.load(text, Loader=_NoAliasLoader)  # noqa: S506 - a SafeLoader subclass


def parse_page(text: str) -> tuple[dict, str]:
    m = FRONT.match(text)
    if not m:
        return {}, text
    try:
        meta = load_front(m.group(1)) or {}
    except yaml.YAMLError:
        meta = {}
    return (meta if isinstance(meta, dict) else {}), text[m.end():]


class Wiki:
    def __init__(self, root: Path, knowledge, cache_file: Path | None = None):
        self.root, self.knowledge = Path(root), knowledge
        self._cache: dict[str, tuple[int, dict]] = {}
        # Page details without bodies, by path, checked against each file's modified time and size. Kept on disk
        # (cache_file) so a fresh process doesn't parse thousands of pages again (103 s on a slow disk).
        self._cache_file = Path(cache_file) if cache_file else None
        self._meta: dict[str, tuple[int, int, dict]] | None = None
        self._meta_dirty, self._meta_saved = 0, 0.0
        # title / slug -> path, from the last full listing; this process's own writes keep it current (see find)
        self._names: dict[str, str] = {}
        self._names_at = 0.0
        # document id -> the source page compiled from it (see for_document). Thousands of page files on a slow disk
        # made every lookup re-read them all; this keeps one map, refreshed in the background.
        self._by_doc: dict[str, dict] | None = None
        self._by_doc_at = 0.0
        self._by_doc_lock = threading.Lock()

    # ---------------------------------------------------------------- files
    def ensure(self) -> None:
        self.root.mkdir(parents=True, exist_ok=True)
        schema = self.root / "SCHEMA.md"
        if not schema.exists():
            schema.write_text(WIKI_SCHEMA.read_text(encoding="utf-8"), encoding="utf-8")
        if not (self.root / "log.md").exists():
            (self.root / "log.md").write_text("# Wiki log\n\nAppend-only: ingests, answers filed, lint passes.\n", encoding="utf-8")
        if not (self.root / "index.md").exists():
            self.rebuild_index()

    def schema(self) -> str:
        self.ensure()
        return (self.root / "SCHEMA.md").read_text(encoding="utf-8")

    def _files(self) -> list[Path]:
        from .layout import is_page_file          # a folder's CONTEXT.md and its _index/ shards are not pages
        return [f for folder in TYPES.values() for f in sorted((self.root / folder).glob("*.md")) if is_page_file(f)]

    def _load(self, f: Path) -> dict:
        """Parse one page; cached by modified time so thousands of pages don't get re-read on every lookup."""
        key, mtime = str(f), f.stat().st_mtime_ns
        hit = self._cache.get(key)
        if hit and hit[0] == mtime:
            return dict(hit[1])
        page = self._parse(f)
        self._cache[key] = (mtime, page)
        return dict(page)

    def _parse(self, f: Path) -> dict:
        meta, body = parse_page(f.read_text(encoding="utf-8"))
        title = str(meta.get("title") or f.stem)
        return {"slug": f.stem, "title": title, "type": meta.get("type") or "concept", "summary": str(meta.get("summary") or ""),
                "sources": list(meta.get("sources") or []), "source_hash": meta.get("source_hash") or "",
                "updated": str(meta.get("updated") or ""), "created": str(meta.get("created") or ""),
                "path": str(f), "links": sorted({l.strip() for l in LINK.findall(body)}), "body": body}

    def pages(self, with_body: bool = False) -> list[dict]:
        if with_body:
            return [self._load(f) for f in self._files()]
        self._load_meta_cache()
        out, seen = [], set()
        for f in self._files():
            key = str(f)
            seen.add(key)
            try:
                st = f.stat()
            except OSError:
                continue
            hit = self._meta.get(key)
            if hit and hit[0] == st.st_mtime_ns and hit[1] == st.st_size:
                out.append(dict(hit[2]))
                continue
            p = self._load(f)
            p.pop("body")
            self._meta[key] = (st.st_mtime_ns, st.st_size, p)
            self._meta_dirty += 1
            out.append(dict(p))
        for gone in [k for k in self._meta if k not in seen]:
            del self._meta[gone]
            self._meta_dirty += 1
        self._names = {}
        for p in out:                                     # first in page order wins, as a scan would find it
            self._names.setdefault("t:" + p["title"].lower(), p["path"])
            self._names.setdefault("s:" + p["slug"], p["path"])
        self._names_at = time.time()
        self._save_meta_cache()
        return out

    def _load_meta_cache(self) -> None:
        if self._meta is not None:
            return
        self._meta = {}
        if self._cache_file and self._cache_file.exists():
            try:
                raw = json.loads(self._cache_file.read_text(encoding="utf-8"))
                if raw.get("root") == str(self.root):
                    self._meta = {k: (v[0], v[1], v[2]) for k, v in raw.get("pages", {}).items()}
            except (OSError, ValueError, KeyError, IndexError, TypeError):
                self._meta = {}

    def _save_meta_cache(self, force: bool = False) -> None:
        if not self._cache_file or not self._meta_dirty:
            return
        if not force and self._meta_dirty < 200 and time.time() - self._meta_saved < 30:
            return
        try:
            self._cache_file.parent.mkdir(parents=True, exist_ok=True)
            tmp = self._cache_file.with_suffix(f".{os.getpid()}.tmp")
            tmp.write_text(json.dumps({"root": str(self.root), "pages": {k: list(v) for k, v in self._meta.items()}}), encoding="utf-8")
            tmp.replace(self._cache_file)
            self._meta_dirty, self._meta_saved = 0, time.time()
        except OSError:
            pass                                          # a cache that can't be saved just means a slower next start

    NAMES_TTL = 30.0   # seconds a title/slug listing is reused before re-listing (this process's writes update it)

    def find(self, ref: str) -> Path | None:
        """A page by slug or title (case-insensitive) — how [[links]] resolve."""
        from .layout import safe_slug
        key = slugify(ref)
        keys = {key, safe_slug(key)}                      # a page named "Context" lives in context-page.md
        for f in self._files():                           # by slug: a directory listing, cheap and always current
            if f.stem in keys:
                return f
        low = ref.strip().lower()
        if time.time() - self._names_at > self.NAMES_TTL:
            self.pages()                                  # refreshes the title listing
        path = self._names.get("t:" + low)
        if path and Path(path).exists():
            return Path(path)
        return None

    def read(self, ref: str) -> dict | None:
        """One page with its body, without the backlinks page() works out (those need every page)."""
        f = self.find(ref)
        return self._load(f) if f else None

    def page(self, ref: str) -> dict | None:
        f = self.find(ref)
        if not f:
            return None
        p = self._load(f)
        everything = self.pages(with_body=False)
        titles = {x["title"].lower(): x["slug"] for x in everything} | {x["slug"]: x["slug"] for x in everything}
        p["backlinks"] = [{"slug": x["slug"], "title": x["title"], "type": x["type"]} for x in everything
                          if x["slug"] != p["slug"] and any(titles.get(l.lower()) == p["slug"] or slugify(l) == p["slug"] for l in x["links"])]
        p["resolved_links"] = {l: (titles.get(l.lower()) or (slugify(l) if slugify(l) in titles else None)) for l in p["links"]}
        return p

    DOC_INDEX_TTL = 120.0   # seconds before the map is refreshed (in the background) to see other processes' writes

    def for_document(self, doc_id: str, wait: bool = True) -> dict | None:
        """The source page compiled from this document, if any (the first in page order, as a full scan finds it).
        wait=False never blocks on the first build of the map: it returns None until the map is ready."""
        if self._by_doc is None and wait:
            with self._by_doc_lock:
                if self._by_doc is None:
                    self._build_doc_index()
        elif self._by_doc is None or time.time() - self._by_doc_at > self.DOC_INDEX_TTL:
            if self._by_doc_lock.acquire(blocking=False):
                def refresh():
                    try:
                        self._build_doc_index()
                    finally:
                        self._by_doc_lock.release()
                threading.Thread(target=refresh, daemon=True, name="wiki-doc-index").start()
        index = self._by_doc
        return dict(index[doc_id]) if index and doc_id in index else None

    def _build_doc_index(self) -> None:
        index: dict[str, dict] = {}
        for p in self.pages():
            if p["type"] == "source":
                for d in p["sources"]:
                    index.setdefault(d, p)
        self._by_doc, self._by_doc_at = index, time.time()

    def _order(self, path: str) -> tuple[int, str]:
        """A page's place in _files() order: type folder first, then path."""
        folders = list(TYPES.values())
        f = Path(path)
        return (folders.index(f.parent.name) if f.parent.name in folders else len(folders), str(f))

    def _index_page(self, p: dict) -> None:
        """Keep this process's map exact after a write: the page wins a document only if it comes first in page order."""
        if self._by_doc is None or p["type"] != "source":
            return
        for d in p["sources"]:
            cur = self._by_doc.get(d)
            if cur is None or cur["slug"] == p["slug"] or self._order(p["path"]) < self._order(cur["path"]):
                self._by_doc[d] = {k: v for k, v in p.items() if k not in ("body", "created_now")}

    def _term(self, title: str) -> dict | None:
        try:
            from ..vocab import store
            return store.resolve(self.knowledge.db.conn, title)
        except Exception:  # noqa: BLE001 - before migration 0020, or no vocabulary
            return None

    def write_page(self, title: str, type: str, summary: str, body: str, sources: list[str] | None = None,
                   source_hash: str = "", collection: str = "wiki", unverified: list[str] | None = None) -> dict:
        """Create or replace a page (merging its source list), then re-index it for search. A source page compiled from
        reference material is indexed as collection "reference" so it keeps that label in answers."""
        from .layout import clean_title
        given, title = title, clean_title(title)         # one readable line: never a pasted transcript as a title
        self.ensure()
        type = type if type in TYPES else "concept"
        term = self._term(title)                         # your vocabulary's official name wins over the model's wording
        if term and term["pref_label"] != title:
            given, title = title, term["pref_label"]
        existing = self.find(title) or (self.find(given) if given != title else None)   # a page not yet fixed
        old = self._load(existing) if existing else None
        from .layout import safe_slug
        f = existing or (self.root / TYPES[type] / f"{safe_slug(slugify(title))}.md")
        f.parent.mkdir(parents=True, exist_ok=True)
        meta = {"title": old["title"] if old else title.strip(), "type": old["type"] if old else type,
                "summary": summary.strip()[:300] or (old or {}).get("summary", ""),
                "sources": list(dict.fromkeys([*(old["sources"] if old else []), *(sources or [])])),
                "created": (old or {}).get("created") or _now(), "updated": _now()}
        if source_hash:
            meta["source_hash"] = source_hash
        if unverified:                                   # lines the compile check couldn't trace to a source: kept
            meta["unverified_claims"] = unverified[:20]  # out of the searchable body, listed here for you to check
        if term:                                         # Obsidian links the synonyms; the type is the vocabulary's
            meta["aliases"] = term["alt_labels"]
            meta["term_type"] = term["type"]
        body = body.strip()
        if not body.startswith("# "):
            body = f"# {meta['title']}\n\n{body}"
        tmp = f.with_suffix(".tmp")
        tmp.write_text("---\n" + yaml.safe_dump(meta, sort_keys=False, allow_unicode=True) + "---\n\n" + body + "\n", encoding="utf-8")
        tmp.replace(f)
        self.knowledge.ingest_text(meta["title"], body, source="wiki", source_id=f.stem, location=str(f),
                                   metadata={"wiki_type": meta["type"], "derived_from": meta["sources"]}, collection=collection)
        page = {**self._load(f), "created_now": old is None}
        self._index_page(page)
        self._names.setdefault("t:" + page["title"].lower(), page["path"])
        self._names.setdefault("s:" + page["slug"], page["path"])
        return page

    def delete_page(self, ref: str) -> bool:
        f = self.find(ref)
        if not f:
            return False
        row = self.knowledge.db.conn.execute("SELECT id FROM documents WHERE source='wiki' AND source_id=?", (f.stem,)).fetchone()
        if row:
            self.knowledge.delete_document(row[0])
        f.unlink()
        self.rebuild_index()
        return True

    # ---------------------------------------------------------------- index + log
    def rebuild_index(self) -> dict:
        """The vault's ICM layer, from page frontmatter (no model call): index.md as a short hub plus per-folder letter
        shards, the AGENTS.md router and each folder's CONTEXT.md, and log.md trimmed to the latest entries."""
        from . import layout
        self.root.mkdir(parents=True, exist_ok=True)
        moved = layout.move_reserved_pages(self.root, TYPES)   # before a CONTEXT.md could overwrite a page named context.md
        if moved:
            self._cache, self._names = {}, {}
        pages = self.pages()
        stats = layout.write_index(self.root, pages, TYPES)
        stats["moved"] = moved
        layout.write_contracts(self.root, pages, TYPES)
        stats["log"] = layout.rotate_log(self.root)
        return stats

    def layout(self) -> dict:
        """`kbos wiki layout`: (re)write the router, folder contracts, catalog shards and log rotation."""
        from .layout import bad_titles
        self.ensure()
        stats = self.rebuild_index()
        stats["bad_titles"] = len(bad_titles(self.pages()))
        return stats

    def fix_titles(self, dry_run: bool = False) -> list[dict]:
        """Retitle pages whose title is several lines, starts with '#', carries markdown escapes or runs past 120
        characters, and rewrite [[links]] to them across the vault. Returns [{old, new, path}]."""
        from .layout import bad_titles, clean_title
        pages = self.pages()
        taken = {p["title"].lower() for p in pages}
        changes = []
        for p in bad_titles(pages):
            new, n = clean_title(p["title"]), 2
            while new.lower() in taken:
                new, n = f"{clean_title(p['title'])} ({n})", n + 1
            taken.add(new.lower())
            changes.append({"old": p["title"], "new": new, "path": p["path"]})
        if dry_run or not changes:
            return changes
        old_to_new = {c["old"]: c["new"] for c in changes}
        for c in changes:                                 # the page's own frontmatter title
            f = Path(c["path"])
            meta, body = parse_page(f.read_text(encoding="utf-8"))
            meta["title"] = c["new"]
            body = re.sub(r"\A#\s.*?(?=\n\n|\Z)", lambda _m, t=c["new"]: f"# {t}", body.lstrip("\n"), count=1, flags=re.S)
            f.write_text("---\n" + yaml.safe_dump(meta, sort_keys=False, allow_unicode=True) + "---\n\n" + body,
                         encoding="utf-8")
        pattern = re.compile(r"\[\[(" + "|".join(re.escape(o) for o in sorted(old_to_new, key=len, reverse=True))
                             + r")((?:[#|][^\]]*)?)\]\]")
        for f in self._files():                           # links to them, anywhere in the vault
            text = f.read_text(encoding="utf-8")
            new_text = pattern.sub(lambda m: f"[[{old_to_new[m.group(1)]}{m.group(2)}]]", text)
            if new_text != text:
                f.write_text(new_text, encoding="utf-8")
        self._names, self._cache = {}, {}
        self.log("fix-titles", f"{len(changes)} page(s) retitled",
                 "\n".join(f"- {' '.join(c['old'].split())[:80]} → [[{c['new']}]]" for c in changes[:30])
                 + (f"\n- …and {len(changes) - 30} more (the originals are in the backup)" if len(changes) > 30 else ""))
        self.rebuild_index()
        self.reindex([c["path"] for c in changes])        # search sees the new titles too (files are already done)
        return changes

    def reindex(self, paths: list[str], tries: int = 6) -> int:
        """Re-index pages into knowledge (collection "wiki"). A busy database (a running sync) is waited out."""
        import sqlite3
        done = 0
        for path in paths:
            f = Path(path)
            if not f.exists():
                continue
            p = self._parse(f)
            for attempt in range(tries):
                try:
                    self.knowledge.ingest_text(p["title"], p["body"], source="wiki", source_id=f.stem, location=str(f),
                                               metadata={"wiki_type": p["type"], "derived_from": p["sources"]}, collection="wiki")
                    done += 1
                    break
                except DBOperationalError as exc:
                    if "locked" not in str(exc) or attempt == tries - 1:
                        raise
                    time.sleep(2 * (attempt + 1))
        return done

    def index_text(self, limit_chars: int = 6000) -> str:
        """A compact catalog for prompts: type · title — summary."""
        out = [f"{p['type']} · {p['title']} — {p['summary'][:140]}" for p in self.pages()]
        text = "\n".join(out)
        return text[:limit_chars] + ("\n…" if len(text) > limit_chars else "")

    def log(self, op: str, title: str, detail: str = "") -> None:
        self.ensure()
        from .layout import month_header
        today = date.today().isoformat()
        entry = f"\n## [{today}] {op} | {' '.join(str(title).split())}\n" + (detail.strip() + "\n" if detail.strip() else "")
        with open(self.root / "log.md", "a", encoding="utf-8") as fh:
            fh.write(entry)
        month = self.root / "log" / f"{today[:7]}.md"      # the full history, by month (log.md is trimmed on rebuild)
        month.parent.mkdir(exist_ok=True)
        if not month.exists():
            month.write_text(month_header(today[:7]), encoding="utf-8")
        with open(month, "a", encoding="utf-8") as fh:
            fh.write(entry)

    def log_entries(self, n: int = 30) -> list[dict]:
        f = self.root / "log.md"
        if not f.exists():
            return []
        parts = re.split(r"^## \[", f.read_text(encoding="utf-8"), flags=re.M)[1:]
        out = []
        for part in parts[-n:]:
            head, _, rest = part.partition("\n")
            m = re.match(r"(\d{4}-\d{2}-\d{2})\] (\w[\w-]*) \| (.*)", head)
            if m:
                out.append({"date": m.group(1), "op": m.group(2), "title": m.group(3).strip(), "detail": rest.strip()})
        return out[::-1]

    # ---------------------------------------------------------------- graph + lint
    def graph(self) -> dict:
        pages = self.pages()
        by = {p["title"].lower(): p["slug"] for p in pages} | {p["slug"]: p["slug"] for p in pages}
        edges = []
        for p in pages:
            for l in p["links"]:
                t = by.get(l.lower()) or by.get(slugify(l))
                if t and t != p["slug"]:
                    edges.append([p["slug"], t])
        return {"nodes": [{k: p[k] for k in ("slug", "title", "type", "summary")} for p in pages],
                "edges": [list(e) for e in dict.fromkeys(tuple(e) for e in edges)]}

    def lint(self) -> dict:
        """Health check without a model call: broken links (= missing pages), orphans, unsourced pages, stale pages."""
        pages = self.pages()
        g = self.graph()
        by = {p["title"].lower(): p["slug"] for p in pages} | {p["slug"]: p["slug"] for p in pages}
        inbound = {p["slug"]: 0 for p in pages}
        for _, t in g["edges"]:
            inbound[t] += 1
        missing: dict[str, list[str]] = {}
        for p in pages:
            for l in p["links"]:
                if not (by.get(l.lower()) or by.get(slugify(l))):
                    missing.setdefault(l, []).append(p["title"])
        conn = self.knowledge.db.conn
        docs = {r[0]: (r[1], r[2]) for r in conn.execute("SELECT id, content_hash, title FROM documents WHERE source != 'wiki'")}
        stale, gone = [], []
        for p in pages:
            if p["type"] != "source":
                continue
            for d in p["sources"]:
                if d not in docs:
                    gone.append(p["title"])
                elif p["source_hash"] and docs[d][0] != p["source_hash"]:
                    stale.append(p["title"])
        issues = {
            "missing_pages": sorted(({"title": k, "mentioned_by": v} for k, v in missing.items()), key=lambda x: -len(x["mentioned_by"])),
            "orphans": [p["title"] for p in pages if inbound[p["slug"]] == 0 and p["type"] not in ("source", "answer")],
            "unsourced": [p["title"] for p in pages if not p["sources"] and p["type"] not in ("answer", "overview")],
            "stale": stale,           # the source changed since it was compiled → recompile
            "source_removed": gone,   # the source document is no longer imported
        }
        issues["total"] = sum(len(v) for v in issues.values())
        return issues

    # ---------------------------------------------------------------- answers
    def file_answer(self, question: str, answer: str, citations: list[dict] | None = None) -> dict:
        """Keep a good answer as a page so explorations compound (no model call)."""
        cites = citations or []
        doc_ids = [c["document_id"] for c in cites if c.get("document_id") and c.get("collection") != "wiki"]
        links = list(dict.fromkeys(c["title"] for c in cites if c.get("collection") == "wiki" and c.get("title")))
        body = f"**Question:** {question.strip()}\n\n{answer.strip()}"
        if cites:
            body += "\n\n## Sources\n" + "\n".join(f"- [{c.get('id', '')}] {c.get('title', '')}" + (f" — {c['location']}" if c.get("location") else "")
                                                   for c in cites)
        if links:
            body += "\n\n## Related\n" + "\n".join(f"- [[{t}]]" for t in links)
        title = question.strip().rstrip("?")[:90] or "Answer"
        page = self.write_page(title, "answer", answer.strip().split("\n")[0][:200], body, doc_ids)
        self.rebuild_index()
        self.log("answer", page["title"], f"Filed from chat ({len(cites)} sources).")
        return page
