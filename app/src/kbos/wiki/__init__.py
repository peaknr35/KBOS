"""The LLM Wiki: interlinked markdown pages that KBOS writes and keeps current on top of your raw sources
(Karpathy's "LLM Wiki" pattern). Sources are compiled once into the wiki instead of being re-derived on every question.

Files live in `settings.wiki_dir` (default `KB OS/`): `<type folder>/<slug>.md` + `index.md` (catalog) + `log.md`
(append-only timeline) + `SCHEMA.md` (the rules the compiler follows; yours to edit). Every page is also indexed into
knowledge as collection "wiki", so answers can use the compiled synthesis first. Compiling lives in `compile.py`.
"""

from __future__ import annotations

import re
from datetime import date, datetime, timezone
from pathlib import Path

import yaml

from ..paths import WIKI_SCHEMA

TYPES = {"source": "sources", "project": "projects", "entity": "entities", "concept": "concepts",
         "answer": "answers", "overview": "overviews"}
LINK = re.compile(r"\[\[([^\]|#]+)(?:#[^\]|]*)?(?:\|[^\]]*)?\]\]")
FRONT = re.compile(r"\A---\s*\n(.*?)\n---\s*\n?", re.S)


def slugify(title: str) -> str:
    s = re.sub(r"[^\w\s-]", "", title.lower()).strip()
    return re.sub(r"[\s_-]+", "-", s)[:80] or "untitled"


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def parse_page(text: str) -> tuple[dict, str]:
    m = FRONT.match(text)
    if not m:
        return {}, text
    try:
        meta = yaml.safe_load(m.group(1)) or {}
    except yaml.YAMLError:
        meta = {}
    return (meta if isinstance(meta, dict) else {}), text[m.end():]


class Wiki:
    def __init__(self, root: Path, knowledge):
        self.root, self.knowledge = Path(root), knowledge
        self._cache: dict[str, tuple[int, dict]] = {}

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
        return [f for folder in TYPES.values() for f in sorted((self.root / folder).glob("*.md"))]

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
        out = []
        for f in self._files():
            p = self._load(f)
            if not with_body:
                p.pop("body")
            out.append(p)
        return out

    def find(self, ref: str) -> Path | None:
        """A page by slug or title (case-insensitive) — how [[links]] resolve."""
        key = slugify(ref)
        for f in self._files():
            if f.stem == key:
                return f
        low = ref.strip().lower()
        for f in self._files():
            if self._load(f)["title"].lower() == low:
                return f
        return None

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

    def for_document(self, doc_id: str) -> dict | None:
        """The source page compiled from this document, if any."""
        for p in self.pages():
            if p["type"] == "source" and doc_id in p["sources"]:
                return p
        return None

    def write_page(self, title: str, type: str, summary: str, body: str, sources: list[str] | None = None,
                   source_hash: str = "", collection: str = "wiki") -> dict:
        """Create or replace a page (merging its source list), then re-index it for search. A source page compiled from
        reference material is indexed as collection "reference" so it keeps that label in answers."""
        self.ensure()
        type = type if type in TYPES else "concept"
        existing = self.find(title)
        old = self._load(existing) if existing else None
        f = existing or (self.root / TYPES[type] / f"{slugify(title)}.md")
        f.parent.mkdir(parents=True, exist_ok=True)
        meta = {"title": old["title"] if old else title.strip(), "type": old["type"] if old else type,
                "summary": summary.strip()[:300] or (old or {}).get("summary", ""),
                "sources": list(dict.fromkeys([*(old["sources"] if old else []), *(sources or [])])),
                "created": (old or {}).get("created") or _now(), "updated": _now()}
        if source_hash:
            meta["source_hash"] = source_hash
        body = body.strip()
        if not body.startswith("# "):
            body = f"# {meta['title']}\n\n{body}"
        tmp = f.with_suffix(".tmp")
        tmp.write_text("---\n" + yaml.safe_dump(meta, sort_keys=False, allow_unicode=True) + "---\n\n" + body + "\n", encoding="utf-8")
        tmp.replace(f)
        self.knowledge.ingest_text(meta["title"], body, source="wiki", source_id=f.stem, location=str(f),
                                   metadata={"wiki_type": meta["type"]}, collection=collection)
        return {**self._load(f), "created_now": old is None}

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
    def rebuild_index(self) -> None:
        """index.md is a catalog generated from page frontmatter (no model call): one line per page, grouped by type."""
        self.root.mkdir(parents=True, exist_ok=True)
        pages = self.pages()
        lines = ["# Wiki index", "", f"{len(pages)} pages · generated by KBOS from page frontmatter — don't edit by hand.", ""]
        for type, folder in TYPES.items():
            group = sorted((p for p in pages if p["type"] == type), key=lambda p: p["title"].lower())
            if group:
                lines += [f"## {folder.capitalize()} ({len(group)})", ""]
                lines += [f"- [[{p['title']}]] — {p['summary']}" + (f" · {len(p['sources'])} sources" if len(p["sources"]) > 1 else "")
                          for p in group]
                lines.append("")
        (self.root / "index.md").write_text("\n".join(lines), encoding="utf-8")

    def index_text(self, limit_chars: int = 6000) -> str:
        """A compact catalog for prompts: type · title — summary."""
        out = [f"{p['type']} · {p['title']} — {p['summary'][:140]}" for p in self.pages()]
        text = "\n".join(out)
        return text[:limit_chars] + ("\n…" if len(text) > limit_chars else "")

    def log(self, op: str, title: str, detail: str = "") -> None:
        self.ensure()
        entry = f"\n## [{date.today().isoformat()}] {op} | {title}\n" + (detail.strip() + "\n" if detail.strip() else "")
        with open(self.root / "log.md", "a", encoding="utf-8") as fh:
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
