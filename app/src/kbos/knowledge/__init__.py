"""Knowledge base: import documents, keep them searchable, build evidence packets. See knowledge/CONTEXT.md."""

from __future__ import annotations

import hashlib
import json
from functools import lru_cache
import os
import time
import re
from datetime import datetime, timezone
from pathlib import Path

from ..config import Settings
from ..logging_setup import redact
from ..storage import Database, activity, new_id, now, rows, tx
from .chunking import Piece, read_docx, read_markdown, read_pdf, split_markdown, clean_markdown
from .evidence import EvidenceItem, EvidencePacket, build_packet
from .search import Hit, key_terms, search
from ..folder_project import CONTAINER_NAMES, HOME_CONTAINERS, project_for  # noqa: F401  (re-exported)

MD_EXT = {".md", ".markdown", ".txt", ".rst"}
# Code & config are indexed too, so you can ask about your own projects ("how does X work in KBOS?").
CODE_EXT = {".py", ".ts", ".tsx", ".js", ".jsx", ".css", ".html", ".sql", ".yaml", ".yml", ".toml", ".ps1", ".sh",
            ".bat", ".go", ".rs", ".java", ".cs", ".rb", ".php", ".ipynb"}
# Never indexed: version control, dependencies, build output, caches, KBOS's own private data folder.
SKIP_DIRS = {".obsidian", ".git", ".history", ".trash", "node_modules", ".venv", "venv", "__pycache__", ".pytest_cache", "dist", "build",
             ".next", ".cache", ".idea", ".vscode", "site-packages", "bower_components", ".tox", ".gradle", ".terraform",
             "$recycle.bin", "appdata", "system volume information",
             # app data that lives in Documents but is not your work
             "sharex", "my games", "zoom", "windowspowershell", "powershell", "custom office templates", "my music", "my videos"}
# Never indexed: secrets and huge machine-generated files.
SKIP_FILES = {".env", "package-lock.json", "yarn.lock", "pnpm-lock.yaml", "poetry.lock", "uv.lock", "settings.local.json"}
# Never indexed: files whose NAME says they hold credentials (redaction inside text is the second line of defence).
SECRET_NAME = re.compile(r"(secret|credential|passw(or)?d|(auth|access|api|bearer|refresh|github|gh|hf|openai|slack|discord)[-_ ]?token|api[-_ ]?keys?|private[-_ ]?key|id_rsa|id_ed25519|"
                         r"\.pem$|\.key$|\.p12$|\.pfx$|\.npmrc$|\.pypirc$|\.netrc$|\.git-credentials$|wallet|seed[-_ ]?phrase)", re.I)
MAX_TEXT_BYTES = 400_000
MAX_BINARY_BYTES = 150_000_000   # PDFs / Word files larger than this are skipped (scans of whole archives, disk images)
PARSE_SECONDS = 300              # one file that takes longer to read is set aside, not waited on forever
QUARANTINE_NAME = "ingest-quarantine.json"   # in data/: files that hung or crashed the reader, by path and modified time


def parse_file(path: str, size: int, source: str | None = None) -> tuple[str, str, list[Piece], dict]:
    """Read one file into passages: (source kind, title, pieces, metadata). No database, no settings, so big imports
    can run it in worker processes (`Knowledge._ingest_parallel`)."""
    f = Path(path)
    suffix = f.suffix.lower()
    if suffix == ".pdf":
        title, pieces = read_pdf(f, size)
        return "pdf", title, pieces, {}
    if suffix == ".docx":
        title, pieces = read_docx(f, size)
        return "docx", title, pieces, {}
    if suffix in CODE_EXT:
        text = f.read_text(encoding="utf-8", errors="replace")
        pieces = [Piece(f"{f.name} · part {i + 1}", p.text) for i, p in enumerate(split_markdown(text, size))]
        return "code", f.name, pieces, {"language": suffix.lstrip(".")}
    title, pieces, meta = read_markdown(f, size)
    return source or "markdown", title, pieces, meta


QUESTION_WORDS = {"what", "who", "when", "where", "why", "how", "which", "does", "did", "do", "is", "are", "can", "should",
                  "tell", "show", "give", "find", "list", "summarize", "summarise", "explain", "the", "my", "i"}


def names_in(query: str) -> set[str]:
    """Capitalised words inside a sentence (not its first word): names the question asks about, lowercased."""
    out: set[str] = set()
    for sentence in re.split(r"[.!?]\s+", query):
        words = re.findall(r"[A-Za-z][\w-]*", sentence)
        out |= {w.lower() for w in words[1:] if w[0].isupper() and len(w) > 2 and w.lower() not in QUESTION_WORDS}
    return out


def _best_per_document(conn, ranked: list[tuple], k: int) -> list[tuple]:
    """Keep each document's closest passage before taking the top k, so one long PDF can't fill the semantic list
    (the 2-per-document cap in the packet only trims it afterwards, leaving fewer documents to choose from)."""
    if not ranked:
        return []
    ids = [cid for cid, _ in ranked]
    doc = dict(conn.execute(f"SELECT id, document_id FROM chunks WHERE id IN ({','.join('?' * len(ids))})", ids).fetchall())
    seen, out = set(), []
    for cid, sim in ranked:
        d = doc.get(cid, cid)
        if d in seen:
            continue
        seen.add(d)
        out.append((cid, sim))
        if len(out) >= k:
            break
    return out


class _Stuck(Exception):
    """No parse worker finished within PARSE_SECONDS."""


def _stop(pool) -> None:
    """Shut a parse pool down without waiting, killing workers that are still reading (a hung PDF never returns)."""
    procs = list((getattr(pool, "_processes", None) or {}).values())
    pool.shutdown(wait=False, cancel_futures=True)
    for proc in procs:
        try:
            if proc.is_alive():
                proc.kill()
        except Exception:  # noqa: BLE001 - already gone
            pass


def _quiet_worker() -> None:
    """Parse workers: pypdf's font warnings would flood the sync log."""
    import logging
    logging.getLogger("pypdf").setLevel(logging.ERROR)
# Folders that hold material you keep for ideas and upgrades rather than your own work → "reference" collection.
REFERENCE_DIRS = {"_archive", "archive", "references", "references-private", "reference", "refernces only", "references only", "examples-external"}
# Questions that ask for ideas/upgrades pull reference material in alongside your own files.
REFERENCE_INTENT = re.compile(r"\b(upgrade|improve|feature|idea|inspir|example|reference|how (do|did|would) (others|other)|"
                              r"best practice|alternative|compare|what could|add .* like|similar)", re.I)


# Questions about what you've been doing lately get the project catalog (ranked by last change) as evidence.
ACTIVITY_INTENT = re.compile(r"\b(latest|newest|most recent|recent(ly)?|current(ly)?|lately|last (week|month|few)|"
                             r"work(ing|ed)? on|been (doing|building|working)|my projects|which projects?|"
                             r"(list|all) (of )?my (projects|work)|what am i)\b", re.I)


def _same_meta(stored: str | None, meta: dict) -> bool:
    """The stored metadata (JSON) says the same as this import's."""
    try:
        return json.loads(stored or "{}") == json.loads(json.dumps(meta))
    except (TypeError, ValueError):
        return False


SURROGATE = re.compile("[\ud800-\udfff]")


def fix_surrogates(text: str) -> str:
    """Text that can be stored (M74): a lone UTF-16 surrogate (a cut emoji, a bad decode) becomes U+FFFD instead of
    crashing the write; a split pair is joined back into its character."""
    if not isinstance(text, str) or not SURROGATE.search(text):
        return text
    return text.encode("utf-16", "surrogatepass").decode("utf-16", "replace")


def fts_title(title: str, project: str) -> str:
    """The searchable title carries the project label, so "my Harbor notes" finds files by their folder."""
    return f"{title} · {project}" if project else title


def collection_for(path: Path, root: Path | None = None) -> str:
    rel = path.relative_to(root) if root else path
    parts = [x.lower() for x in (root.parts if root else ()) + rel.parts[:-1]]
    return "reference" if any(x in REFERENCE_DIRS for x in parts) else "main"


def indexable(f: Path, root: Path | None = None) -> bool:
    """f: the file; root: the folder being imported (skip rules apply to the path below it)."""
    rel = f.relative_to(root) if root else f
    name, ext = f.name.lower(), f.suffix.lower()
    if name in SKIP_FILES or name.startswith(".env") or SECRET_NAME.search(name) or ext not in MD_EXT | CODE_EXT | {".pdf", ".docx"}:
        return False
    if any(part in SKIP_DIRS or part.endswith(".egg-info") for part in rel.parts[:-1]):
        return False
    try:
        return f.stat().st_size <= (MAX_BINARY_BYTES if ext in (".pdf", ".docx") else MAX_TEXT_BYTES)
    except OSError:
        return False


class Knowledge:
    def __init__(self, db: Database, settings: Settings):
        self.db, self.settings = db, settings

    # ---------- ingest ----------
    def _walk(self, p: Path, exclude: set[str]) -> list[Path]:
        """Files under p worth indexing. Skipped folders are pruned, never entered (a drive root stays fast)."""
        # KBOS's own DB/uploads and its wiki (indexed separately as collection "wiki"): never re-index them as notes
        private = {str(self.settings.data_dir.resolve()).lower(), str(self.settings.wiki_dir.resolve()).lower()}
        out: list[Path] = []
        for dirpath, dirs, names in os.walk(p, onerror=lambda e: None):
            dirs[:] = [d for d in dirs if d.lower() not in SKIP_DIRS and d.lower() not in exclude and not d.endswith(".egg-info")
                       and str(Path(dirpath, d).resolve()).lower() not in private]
            out += [f for f in (Path(dirpath, n) for n in names) if indexable(f, p)]
        return out

    def ingest_path(self, target: str | Path, collection: str | None = None, exclude: list[str] | None = None,
                    progress=None, full: bool = False) -> dict:
        """collection=None: auto (files under _archive/ or references/ folders → "reference", the rest → "main").
        exclude: folder names to skip anywhere below target (e.g. "SteamLibrary"). Files whose modified time hasn't
        changed since the last import are skipped without being opened."""
        p = Path(target).expanduser()
        if not p.exists():
            raise FileNotFoundError(p)
        plan = None
        if p.is_file():
            planned: list[tuple[Path, str | None]] = [(p, None)]
        else:
            plan = self.plan(p, exclude, full=full, progress=(lambda d, n: progress(0, 0, f"planning: {d:,} folders, {n:,} files scanned"))
                             if progress else None)          # what is worth importing (planner.py): docs, budgeted code, no junk
            planned = plan.files
        self.last_plan = plan                                # prune() uses it: files the plan no longer includes go
        stats = {"files": 0, "added": 0, "updated": 0, "unchanged": 0, "chunks": 0, "errors": [],
                 "plan": plan.summary() if plan else {"import": 1}}
        source = "obsidian" if (p / ".obsidian").exists() or str(p) == self.settings.knowledge.obsidian_vault else None
        conn = self.db.conn
        batch = {"started": time.time(), "n": 0}

        def tick() -> None:                                  # batched: one commit per ~200 files instead of per file
            if batch["n"] >= 200 or time.time() - batch["started"] > 3:
                conn.execute("COMMIT")
                conn.execute("BEGIN")
                batch.update(started=time.time(), n=0)
            batch["n"] += 1

        workers = self.import_workers(len(planned))
        conn.execute("BEGIN")
        try:
            if workers > 1:
                self._ingest_parallel(planned, collection, source, stats, progress, tick, workers)
            else:
                for i, (f, forced) in enumerate(planned):
                    if progress:
                        progress(i, len(planned), str(f))
                    tick()
                    self._ingest_one(f, collection or forced, source, stats)
        finally:
            if conn.in_transaction:
                conn.execute("COMMIT")
        if plan is not None:
            stats["icm"] = self.map_icm(p, plan)
        return stats

    def map_icm(self, root: Path, plan) -> dict:
        """M75: the ICM map of this folder (roles, router, folder guides) and each document's role. Never fails the
        import: a problem is reported in the result instead."""
        from . import icm
        try:
            m = icm.build(root, plan, root.resolve().name)   # the map is named after the folder you ingested
            out = icm.save(m, self.settings.icm_dir)
            from ..storage import tx
            with tx(self.db.conn):
                labelled = icm.annotate(self.db.conn, m)
            return {"map": str(out), "roles": m["roles"], "labelled": labelled, "moves": len(icm.plan_moves(m))}
        except Exception as exc:  # noqa: BLE001 - the map is extra; the import already succeeded
            return {"error": f"{type(exc).__name__}: {exc}"[:200]}

    def import_workers(self, n_files: int) -> int:
        """Parse workers for an import: [knowledge] import_workers (0 = auto, up to 4); small imports stay in-process."""
        if n_files < 50:
            return 1
        want = self.settings.knowledge.import_workers
        return max(1, want if want > 0 else min(4, (os.cpu_count() or 2) - 1))

    def _ingest_parallel(self, planned, collection, source, stats, progress, tick, workers: int) -> None:
        """Worker processes read and chunk files (PDF parsing is the slow part); this process does every database write,
        in the same way and with the same results as the serial loop. A crashed worker pool falls back to serial."""
        from concurrent.futures import FIRST_COMPLETED, ProcessPoolExecutor, wait
        from concurrent.futures.process import BrokenProcessPool
        size = self.settings.knowledge.chunk_chars
        pending: dict = {}                                    # future → (file, collection)
        held = self.quarantined()

        def store(fut) -> None:
            f, coll = pending.pop(fut)
            try:
                parsed = fut.result()
            except BrokenProcessPool:
                raise
            except Exception as exc:  # noqa: BLE001 - one bad file must not stop the batch
                stats["errors"].append(f"{f.name}: {exc}")
                return
            tick()
            try:
                res = self._upsert_parsed(f, coll, parsed)
                stats[res["result"]] = stats.get(res["result"], 0) + 1
                stats["chunks"] += res["chunks"]
            except Exception as exc:  # noqa: BLE001
                stats["errors"].append(f"{f.name}: {exc}")

        def drain(pool) -> None:
            done = wait(pending, timeout=PARSE_SECONDS, return_when=FIRST_COMPLETED)[0]
            if not done:                                      # nothing finished in PARSE_SECONDS: a reader hung
                raise _Stuck
            for fut in done:
                store(fut)

        pool = ProcessPoolExecutor(max_workers=workers, initializer=_quiet_worker)
        rest = iter(enumerate(planned))
        try:
            for i, (f, forced) in rest:
                if progress:
                    progress(i, len(planned), str(f))
                coll = self._needs_import(f, collection or forced, stats, held)
                if coll is None:
                    continue
                pending[pool.submit(parse_file, str(f), size, source)] = (f, coll)
                while len(pending) >= workers * 3:            # bounded: never more than a few parsed files in memory
                    drain(pool)
            while pending:
                drain(pool)
        except (BrokenProcessPool, _Stuck):
            leftovers = list(pending.values())
            pending.clear()
            _stop(pool)
            for f, coll in leftovers:                         # what was in flight: each read alone, so the bad one is named
                tick()
                self._parse_isolated(f, coll, source, stats)
            for i, (f, forced) in rest:                       # the rest in-process, as before
                if progress:
                    progress(i, len(planned), str(f))
                tick()
                self._ingest_one(f, collection or forced, source, stats)
        finally:
            _stop(pool)

    def _parse_isolated(self, f: Path, coll: str, source: str | None, stats: dict) -> None:
        """Read one file in a process of its own with a time limit. A crash or a hang sets the file aside instead of
        taking this process down with it (the old fallback re-read it here, in the importing process)."""
        from concurrent.futures import ProcessPoolExecutor
        from concurrent.futures import TimeoutError as FutureTimeout
        from concurrent.futures.process import BrokenProcessPool
        pool = ProcessPoolExecutor(max_workers=1, initializer=_quiet_worker)
        try:
            parsed = pool.submit(parse_file, str(f), self.settings.knowledge.chunk_chars, source).result(timeout=PARSE_SECONDS)
        except FutureTimeout:
            return self._quarantine(f, f"reading it took over {PARSE_SECONDS} s", stats)
        except BrokenProcessPool:
            return self._quarantine(f, "reading it crashed the reader (corrupt or too large to unpack)", stats)
        except Exception as exc:  # noqa: BLE001 - an ordinary parse error: reported, retried next time as before
            stats["errors"].append(f"{f.name}: {exc}")
            return None
        finally:
            _stop(pool)
        try:
            res = self._upsert_parsed(f, coll, parsed)
            stats[res["result"]] = stats.get(res["result"], 0) + 1
            stats["chunks"] += res["chunks"]
        except Exception as exc:  # noqa: BLE001
            stats["errors"].append(f"{f.name}: {exc}")
        return None

    def plan(self, root: Path, exclude: list[str] | None = None, progress=None, full: bool = False):
        """full=True ignores the saved folder listings (data/plan-cache/) and lists every folder again."""
        from .planner import plan
        extra = tuple(self.settings.knowledge.project_containers)
        key = hashlib.sha1(f"{os.path.normcase(os.path.abspath(root))}|{sorted(exclude or [])}".encode()).hexdigest()[:16]
        path = self.settings.plan_cache_dir / f"{key}.json"
        cache: dict = {}
        if not full and path.exists():
            try:
                cache = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                cache = {}
        out = plan(Path(root), self.settings, set(exclude or []), project_for=lambda f: project_for(f, extra),
                   progress=progress, cache=cache)
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            tmp = path.with_suffix(".tmp")
            tmp.write_text(json.dumps(cache, separators=(",", ":")), encoding="utf-8")
            os.replace(tmp, path)
        except OSError:
            pass                                             # no cache only makes the next plan slower
        return out

    def _quarantine_path(self) -> Path:
        return Path(self.settings.data_dir) / QUARANTINE_NAME

    def quarantined(self) -> dict:
        """Files set aside because reading them hung or crashed: {path: {mtime, reason, at}}."""
        try:
            return json.loads(self._quarantine_path().read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}

    def _quarantine(self, f: Path, reason: str, stats: dict) -> None:
        """Set one file aside until it changes: the nightly sync stops retrying it, `kbos doctor` lists it."""
        q = self.quarantined()
        try:
            mtime = datetime.fromtimestamp(f.stat().st_mtime, timezone.utc).isoformat(timespec="seconds")
        except OSError:
            mtime = ""
        q[str(f.resolve())] = {"mtime": mtime, "reason": reason[:300], "at": now()}
        path = self._quarantine_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(q, indent=1), encoding="utf-8")
        os.replace(tmp, path)
        stats["errors"].append(f"{f.name}: set aside ({reason[:120]}); it is retried once the file changes")

    def _needs_import(self, f: Path, collection: str | None, stats: dict, q: dict | None = None) -> str | None:
        """The collection to import a planned file into, or None when its modified time (and collection) are unchanged,
        or it was set aside (quarantined) and hasn't changed since."""
        try:
            coll = collection or collection_for(f.resolve(), None)
            mtime = datetime.fromtimestamp(f.stat().st_mtime, timezone.utc).isoformat(timespec="seconds")
            held = (q if q is not None else self.quarantined()).get(str(f.resolve()))
            if held and held.get("mtime") == mtime:
                stats["files"] += 1
                stats["quarantined"] = stats.get("quarantined", 0) + 1
                return None
            known = self.db.conn.execute("SELECT ts, collection FROM documents WHERE source_id=? LIMIT 1",
                                         (str(f.resolve()),)).fetchone()
        except Exception as exc:  # noqa: BLE001 - one bad file must not stop the batch
            stats["files"] += 1
            stats["errors"].append(f"{f.name}: {exc}")
            return None
        stats["files"] += 1
        if known and known["ts"] == mtime and known["collection"] == coll:
            stats["unchanged"] += 1
            return None
        return coll

    def _ingest_one(self, f: Path, collection: str | None, source: str | None, stats: dict, counted: bool = False) -> None:
        """Import one planned file. An unchanged modified time (and collection) skips it without opening it."""
        try:
            coll = collection if counted else self._needs_import(f, collection, stats)
            if coll is None:
                return
            res = self.ingest_file(f, source=source, collection=coll)
            stats[res["result"]] = stats.get(res["result"], 0) + 1
            stats["chunks"] += res["chunks"]
        except Exception as exc:  # noqa: BLE001 - one bad file must not stop the batch
            stats["errors"].append(f"{f.name}: {exc}")

    def ingest_file(self, f: Path, source: str | None = None, collection: str = "main") -> dict:
        return self._upsert_parsed(f, collection, parse_file(str(f), self.settings.knowledge.chunk_chars, source))

    def _upsert_parsed(self, f: Path, collection: str, parsed: tuple) -> dict:
        src, title, pieces, meta = parsed
        ts = datetime.fromtimestamp(f.stat().st_mtime, timezone.utc).isoformat(timespec="seconds")
        return self._upsert(src, str(f.resolve()), title, str(f.resolve()), ts, pieces, meta, collection,
                            project_for(f.resolve(), tuple(self.settings.knowledge.project_containers)))

    def ingest_text(self, title: str, text: str, source: str = "note", source_id: str | None = None,
                    location: str = "", ts: str | None = None, metadata: dict | None = None, collection: str = "main",
                    project: str = "") -> dict:
        body, meta = clean_markdown(text)
        pieces = split_markdown(body, self.settings.knowledge.chunk_chars)
        return self._upsert(source, source_id or title, title, location, ts or now(), pieces, {**meta, **(metadata or {})}, collection,
                            project)

    def _upsert(self, source: str, source_id: str, title: str, location: str, ts: str,
                pieces: list[Piece], meta: dict, collection: str = "main", project: str = "") -> dict:
        from ..privacy import is_login_mail, looks_like_mail
        if looks_like_mail(source, meta) and is_login_mail(title, "\n".join(p.text for p in pieces)):
            return {"result": "skipped_sensitive", "chunks": 0, "document_id": None}   # login codes are never stored
        title = redact(fix_surrogates(title))
        source_id, location = fix_surrogates(source_id), fix_surrogates(location)
        pieces = [Piece(fix_surrogates(p.heading), redact(fix_surrogates(p.text))) for p in pieces if p.text.strip()]  # mask secrets
        digest = hashlib.sha256("\n".join(p.text for p in pieces).encode()).hexdigest()
        conn = self.db.conn
        existing = conn.execute("SELECT id, content_hash, collection, project, title, metadata FROM documents "
                                "WHERE source=? AND source_id=?", (source, source_id)).fetchone()
        # Unchanged = same text, same title, same front matter (M74): a renamed note or edited metadata is re-indexed.
        if existing and existing["content_hash"] == digest and existing["title"] == title \
                and _same_meta(existing["metadata"], meta):
            if existing["collection"] != collection:  # re-import may move a file between main and reference
                conn.execute("UPDATE documents SET collection=? WHERE id=?", (collection, existing["id"]))
            if project and existing["project"] != project:
                self._set_project(existing["id"], title, project)
            return {"result": "unchanged", "chunks": 0, "document_id": existing["id"]}
        with tx(conn):
            if existing:
                doc_id = existing["id"]
                old = [r[0] for r in conn.execute("SELECT id FROM chunks WHERE document_id=?", (doc_id,))]
                conn.executemany("DELETE FROM chunks_fts WHERE rowid=?", [(i,) for i in old])
                conn.execute("DELETE FROM chunks WHERE document_id=?", (doc_id,))
                _drop_dates(conn, doc_id)
                conn.execute("UPDATE documents SET title=?, location=?, content_hash=?, ts=?, metadata=?, ingested_at=?, collection=?, project=? "
                             "WHERE id=?", (title, location, digest, ts, json.dumps(meta), now(), collection, project, doc_id))
            else:
                doc_id = new_id("doc")
                conn.execute("""INSERT INTO documents (id, source, source_id, title, location, content_hash, ts, metadata, ingested_at,
                                collection, project) VALUES (?,?,?,?,?,?,?,?,?,?,?)""",
                             (doc_id, source, source_id, title, location, digest, ts, json.dumps(meta), now(), collection, project))
            for i, p in enumerate(pieces):
                cur = conn.execute("INSERT INTO chunks (document_id, ord, heading, text) VALUES (?,?,?,?)", (doc_id, i, p.heading, p.text))
                conn.execute("INSERT INTO chunks_fts (rowid, title, heading, text) VALUES (?,?,?,?)",
                             (cur.lastrowid, fts_title(title, project), p.heading, p.text))
                _index_dates(conn, cur.lastrowid, doc_id, (p.heading or "") + " " + p.text)   # a heading often holds the date
        activity(conn, "ingest", f"{'Updated' if existing else 'Learned'} {title[:100]} ({len(pieces)} passages)",
                 {"source": source, "document_id": doc_id, "chunks": len(pieces)})
        tags = self._tag(doc_id)
        return {"result": "updated" if existing else "added", "chunks": len(pieces), "document_id": doc_id,
                **({"vocabulary": tags} if tags else {})}

    def _tag(self, doc_id: str) -> dict | None:
        """Tag the document with your vocabulary (vocab/, code only). Never fails an import."""
        v = self.settings.vocabulary
        if not (v.enabled and v.tag_on_import):
            return None
        from ..vocab import tagger
        try:
            if not tagger.has_terms(self.db.conn):
                return None
            return tagger.tag_document(self.db.conn, self.settings, doc_id)
        except Exception:  # noqa: BLE001 - tagging is extra; the document is already stored
            return None

    def _set_project(self, doc_id: str, title: str, project: str) -> None:
        conn = self.db.conn
        with tx(conn):
            conn.execute("UPDATE documents SET project=? WHERE id=?", (project, doc_id))
            # by rowid one at a time: an FTS5 "rowid IN (subquery)" update scans the whole index
            ids = [r[0] for r in conn.execute("SELECT id FROM chunks WHERE document_id=?", (doc_id,))]
            conn.executemany("UPDATE chunks_fts SET title=? WHERE rowid=?", [(fts_title(title, project), i) for i in ids])

    def prune(self, root: str | Path, exclude: list[str] | None = None, keep: set[str] | None = None) -> int:
        """Forget imported files under root that were deleted, sit in a skipped/excluded folder, or (with `keep`, the
        resolved lowercase paths of an import plan) that the plan no longer includes — e.g. code over budget, junk,
        duplicates, or code inside someone else's repo."""
        base = Path(root).resolve()
        r = str(base).lower()
        skip = SKIP_DIRS | {e.lower() for e in exclude or []}
        gone = []
        for d in self.db.conn.execute("SELECT id, location FROM documents WHERE source NOT IN ('wiki','note','notion','web','whatsapp')"):
            loc = d["location"] or ""
            if not loc.lower().startswith(r) or "://" in loc:
                continue
            parts = {x.lower() for x in Path(loc).parts[len(base.parts):-1]}   # only folders below the synced root
            if parts & skip or (keep is not None and os.path.normcase(os.path.abspath(loc)) not in keep) or not os.path.exists(loc):
                gone.append(d["id"])
        self.db.conn.execute("BEGIN")
        try:
            for doc_id in gone:
                self.delete_document(doc_id)
        finally:
            self.db.conn.execute("COMMIT")
        return len(gone)

    def relabel(self, only_missing: bool = False, progress=None) -> dict:
        """(Re)compute the project label of every imported file (e.g. after adding a container in settings)."""
        extra = tuple(self.settings.knowledge.project_containers)
        q = "SELECT id, title, location, project FROM documents WHERE source NOT IN ('wiki','note','notion','web','whatsapp')"
        changed = total = 0
        docs = self.db.conn.execute(q + (" AND project = ''" if only_missing else "")).fetchall()
        for n, d in enumerate(docs):
            if progress:
                progress(n, len(docs), d["title"])
            loc = d["location"]
            if not loc or "://" in loc:
                continue
            total += 1
            project = project_for(Path(loc), extra)
            if project != d["project"]:
                self._set_project(d["id"], d["title"], project)
                changed += 1
        return {"documents": total, "relabelled": changed}

    def projects(self, limit: int = 100, collection: str | None = "main") -> list[dict]:
        """Projects ranked by their most recently modified file: the "what have I been working on" catalog."""
        where, params = "project != '' AND source != 'wiki'", []
        if collection:
            where += " AND collection = ?"
            params.append(collection)
        out = []
        for r in self.db.conn.execute(
                f"""SELECT project, COUNT(*) AS files, MAX(ts) AS last_change, MIN(ts) AS first_seen, MAX(ingested_at) AS last_import,
                           SUM(source='code') AS code_files, GROUP_CONCAT(DISTINCT collection) AS collections
                    FROM documents WHERE {where} GROUP BY project ORDER BY last_change DESC LIMIT ?""", (*params, limit)):
            recent = self.db.conn.execute(
                f"SELECT id, title, location, ts FROM documents WHERE {where} AND project = ? ORDER BY ts DESC LIMIT 3",
                (*params, r["project"])).fetchall()
            out.append({**dict(r), "recent": [dict(x) for x in recent]})
        return out

    def activity_item(self, limit: int = 15) -> EvidenceItem | None:
        """A labelled evidence passage listing your projects by last change, for "latest / working on" questions."""
        projects = self.projects(limit)
        if not projects:
            return None
        today = datetime.now().date().isoformat()
        lines = [f"Today is {today}. Your projects (own work, reference material excluded), most recently changed first."
                 " Dates are each project's newest file modification time:"]
        for i, p in enumerate(projects, 1):
            newest = p["recent"][0] if p["recent"] else None
            lines.append(f"{i}. {p['project']} — last change {p['last_change'][:10]}"
                         + (f" ({newest['title']})" if newest else "") + f"; {p['files']} files")
            for x in p["recent"][1:3]:
                lines.append(f"   also changed {x['ts'][:10]}: {x['title']}")
        return EvidenceItem(id="S0", kind="catalog", title="Your projects by recent activity (KBOS project catalog)",
                            location="kbos://projects", date=today, passage="\n".join(lines), pinned=True, project="")

    # ---------- read ----------
    embedder = None   # set by Services when [models] embedding is configured (semantic search, M11)

    def search(self, query: str, limit: int = 8, source: str | None = None, collection: str | None = None,
               vector=None) -> list[Hit]:
        """vector: a providers.embeddings.QueryVector for this query, when the caller runs several searches for it."""
        semantic = None
        if self.embedder is not None and self.embedder.available:
            from ..providers.embeddings import nearest
            semantic = _best_per_document(self.db.conn, nearest(self.db.conn, self.embedder, query, k=limit * 12,
                                                                vector=vector), limit * 4) or None
        floor = self.settings.knowledge.semantic_strong
        hits = _by_date(self.db.conn, query, search(self.db.conn, query, limit, source, collection, semantic=semantic,
                                                    semantic_strong=floor))
        if not self.settings.vocabulary.search_synonyms:
            return hits
        from ..vocab import query_variants
        variants = query_variants(self.db.conn, query)
        if not variants:
            return hits
        best = {h.chunk_id: h for h in hits}      # the same question in the vocabulary's other names: the best of each
        for v in variants:
            for h in search(self.db.conn, v, limit, source, collection, semantic_strong=floor):
                if h.chunk_id not in best or h.score > best[h.chunk_id].score:
                    best[h.chunk_id] = h
        return sorted(best.values(), key=lambda h: h.score, reverse=True)[:limit]

    def index_dates(self, batch: int = 5000, progress=None) -> int:
        """Dates for passages imported before M56 (new and changed documents get theirs at import). Resumable: only
        documents with no dates yet are read. Returns how many passages it read."""
        conn, done = self.db.conn, 0
        while True:
            todo = conn.execute("""SELECT c.id, c.document_id, COALESCE(c.heading, '') || char(10) || c.text FROM chunks c WHERE c.document_id NOT IN
                                   (SELECT DISTINCT document_id FROM chunk_dates) AND c.id > ? ORDER BY c.id LIMIT ?""",
                                (getattr(self, "_dates_cursor", 0), batch)).fetchall()
            if not todo:
                return done
            with tx(conn):
                for cid, doc, text in todo:
                    _index_dates(conn, cid, doc, text or "")
            self._dates_cursor, done = todo[-1][0], done + len(todo)
            if progress:
                progress(done)

    def named_documents(self, query: str, limit: int = 2) -> list[dict]:
        """Documents the question names by title ("what is <title> about?"). Matched on key words, so punctuation,
        case and small typos in the rest of the question don't matter. Best match first."""
        q = set(key_terms(query))
        if len(q) < 2:
            return []
        found, seen_content = [], set()
        for d in self.db.conn.execute("SELECT id, title, content_hash FROM documents ORDER BY ingested_at"):
            if d["content_hash"] in seen_content:   # identical copy of a file already considered (e.g. a duplicate PDF)
                continue
            seen_content.add(d["content_hash"])
            t = set(key_terms(d["title"]))
            if len(t) < 2:                      # one-word titles ("README", "app.py") are too generic to detect
                continue
            overlap = len(t & q)
            if overlap >= min(3, len(t)) and overlap / len(t) >= 0.7:
                found.append((overlap / len(t), overlap, d["id"], d["title"]))
        found.sort(reverse=True)
        return [{"id": i, "title": title, "match": round(share, 2)} for share, _, i, title in found[:limit]]

    def opening_hits(self, doc_id: str, n: int = 3) -> list[Hit]:
        """A document's first passages (title page, abstract, introduction)."""
        rs = self.db.conn.execute(
            """SELECT c.id, c.document_id, c.heading, c.text, d.title, d.location, d.source, d.ts, d.collection
               FROM chunks c JOIN documents d ON d.id = c.document_id WHERE c.document_id=? ORDER BY c.ord LIMIT ?""",
            (doc_id, n)).fetchall()
        return [Hit(r[0], r[1], r[4], r[2], r[3], r[5], r[6], r[7], score=1.0, coverage=1.0, collection=r[8]) for r in rs]

    def evidence(self, query: str, budget_tokens: int | None = None) -> EvidencePacket:
        k = self.settings.knowledge
        named = self.named_documents(query)
        pinned: list[Hit] = []
        for d in named:
            pinned += self.opening_hits(d["id"])
        seen = {h.chunk_id for h in pinned}
        limit = max(k.top_k * 2, 8)
        qv = None                                # the question is embedded once for all the collections below
        if self.embedder is not None and self.embedder.available:
            from ..providers.embeddings import QueryVector
            qv = QueryVector(self.embedder, query)
        # Your own projects/notes first. Reference material (kept for ideas/upgrades) joins only when you ask for
        # upgrades/ideas, or when your own files don't cover the question — and is labelled as reference.
        main = [h for h in self.search(query, limit=limit, collection="main", vector=qv) if h.chunk_id not in seen]
        wants_reference = bool(REFERENCE_INTENT.search(query))
        main_covers = bool(main) and main[0].coverage >= k.min_coverage
        ref: list[Hit] = []
        if wants_reference or not main_covers:
            ref = [h for h in self.search(query, limit=limit, collection="reference", vector=qv) if h.chunk_id not in seen]
        # Compiled wiki pages (synthesis across sources) lead when they cover the question; raw passages back them up.
        wiki = [h for h in self.search(query, limit=4, collection="wiki", vector=qv) if h.coverage >= k.min_coverage][:2]
        # Your finished work (M37: a run's deliverable, how it was judged) joins when it covers the question.
        work = [h for h in self.search(query, limit=4, collection="work", vector=qv) if h.coverage >= k.min_coverage][:2]
        if wants_reference and ref:
            # reserve room: your best passages first, then up to 3 reference passages, then the rest
            keep = max(2, k.top_k - 3 - len(wiki) - len(work))
            ordered = pinned + wiki + main[:keep] + work + ref[:3] + main[keep:] + ref[3:]
        else:
            # a wiki page is a summary of sources: when your own passages already cover the question, the best of
            # them goes first and the page backs it up, instead of the summary leading the evidence
            lead = main[:1] if main_covers and wiki else []
            body = main[len(lead):]
            room = max(1, k.top_k - len(wiki) - len(work) - len(lead))
            ordered = pinned + lead + wiki + body[:room] + work + body[room:] + ref
        slots = k.top_k + len(pinned)
        packet = build_packet(ordered, budget_tokens or k.evidence_budget_tokens, slots, k.min_coverage,
                              pinned_docs={d["id"] for d in named}, pinned_chunks=seen, terms=key_terms(query))
        self._drop_echoes(packet, key_terms(query))
        if not packet.strong and ref and ref[0].coverage >= k.min_coverage:
            packet.strong = True  # reference material answers it (still labelled as reference)
        if ACTIVITY_INTENT.search(query) and (cat := self.activity_item()):
            packet.items = [cat] + packet.items[: max(0, slots - 1)]
            for i, it in enumerate(packet.items, 1):
                it.id = f"S{i}"
            packet.strong = True
        absent = sorted(names_in(query) & set(packet.missing))
        if absent:                               # the question is about someone/something your notes never mention
            packet.strong = False
            packet.weak_reason = "name not found: " + ", ".join(absent)
        packet.named = [d["title"] for d in named]
        packet.used_reference = any(i.collection == "reference" for i in packet.items)
        packet.empty_library = not packet.items and self.db.conn.execute(
            "SELECT 1 FROM documents WHERE collection='main' LIMIT 1").fetchone() is None
        if not packet.strong and wiki and not packet.weak_reason:
            packet.strong = True  # a wiki page covers it
        return packet

    def _drop_echoes(self, packet: EvidencePacket, terms: list[str]) -> None:
        """A wiki page and the source it was compiled from are one piece of evidence, not two (Memory Echo). When the
        source's passages already cover everything the page covers for this question, the page only repeats them: drop
        it. When the page adds something, keep it, labelled with the passages it was compiled from."""
        from .evidence import _covers
        by_doc: dict[str, list] = {}
        for i in packet.items:
            if i.collection != "wiki":
                by_doc.setdefault(i.document_id, []).append(i)
        keep = []
        for it in packet.items:
            if it.collection == "wiki":
                own = [s for d in self._derived_from(it) for s in by_doc.get(d, [])]
                if own:
                    page = _covers(terms, f"{it.title} {it.heading} {it.passage}")
                    src = set().union(*(_covers(terms, f"{s.title} {s.heading} {s.passage}") for s in own))
                    if page <= src:
                        packet.dropped_echoes += 1
                        continue
                    it.echo_of = [s.id for s in own]
            keep.append(it)
        if packet.dropped_echoes:
            ids = {}
            for n, it in enumerate(keep, 1):
                ids[it.id], it.id = f"S{n}", f"S{n}"
            for it in keep:
                it.echo_of = [ids[x] for x in it.echo_of if x in ids]
            packet.items = keep

    def _derived_from(self, item: EvidenceItem) -> list[str]:
        """The documents a wiki page was compiled from: stored at indexing (M32), else its frontmatter `sources`."""
        r = self.db.conn.execute("SELECT metadata FROM documents WHERE id=?", (item.document_id,)).fetchone()
        meta = json.loads(r[0] or "{}") if r else {}
        if meta.get("derived_from") is not None:
            return list(meta["derived_from"])
        try:
            from ..wiki import load_front
            text = Path(item.location).read_text(encoding="utf-8")
            if text.startswith("---"):
                return list((load_front(text.split("---", 2)[1]) or {}).get("sources") or [])
        except Exception:  # noqa: BLE001 - an unreadable page keeps its place
            pass
        return []

    def documents(self, limit: int = 200) -> list[dict]:
        # Newest first, then count passages for just those rows. Joining every document's chunks before the LIMIT
        # took over 10 minutes on 266k documents / 6.5M passages; this reads the ingested_at index (migration 0011).
        return rows(self.db.conn.execute(
            """SELECT d.id, d.source, d.title, d.location, d.ts, d.ingested_at, d.collection, d.project,
                      (SELECT COUNT(*) FROM chunks c WHERE c.document_id = d.id) AS chunks
               FROM documents d ORDER BY d.ingested_at DESC LIMIT ?""", (limit,)).fetchall())

    def delete_document(self, doc_id: str) -> None:
        conn = self.db.conn
        with tx(conn):
            ids = [r[0] for r in conn.execute("SELECT id FROM chunks WHERE document_id=?", (doc_id,))]
            conn.executemany("DELETE FROM chunks_fts WHERE rowid=?", [(i,) for i in ids])
            conn.execute("DELETE FROM documents WHERE id=?", (doc_id,))
            _drop_dates(conn, doc_id)

    def stats(self) -> dict:
        c = self.db.conn
        by_source = {r[0]: r[1] for r in c.execute("SELECT source, COUNT(*) FROM documents GROUP BY source")}
        by_collection = {r[0]: r[1] for r in c.execute("SELECT collection, COUNT(*) FROM documents GROUP BY collection")}
        return {
            "documents": sum(by_source.values()),
            "chunks": c.execute("SELECT COUNT(*) FROM chunks").fetchone()[0],
            "by_source": by_source,
            "by_collection": by_collection,
            "last_ingest": c.execute("SELECT MAX(ingested_at) FROM documents").fetchone()[0],
        }


__all__ = ["Knowledge", "EvidencePacket", "Hit"]


DATE_BOOST = 1.6   # a passage dated in the span the question asks about ranks this much higher (M56)


def _index_dates(conn, chunk_id: int, doc_id: str, text: str) -> None:
    from .dates import dates_in
    spans = dates_in(text)
    if spans:
        try:
            conn.executemany("INSERT INTO chunk_dates (chunk_id, document_id, day_from, day_to) VALUES (?,?,?,?)",
                             [(chunk_id, doc_id, a, b) for a, b in spans])
        except Exception:  # noqa: BLE001 - a database from before migration 0034
            pass


def _drop_dates(conn, doc_id: str) -> None:
    try:
        conn.execute("DELETE FROM chunk_dates WHERE document_id=?", (doc_id,))
    except Exception:  # noqa: BLE001 - before migration 0034
        pass


def _by_date(conn, query: str, hits: list[Hit]) -> list[Hit]:
    """A question about a time ("in March", "last year", "Q3 2025"): passages that mention a date in that span rank
    higher and carry the matching date (`Hit.dated`), which the evidence shows. No time in the question: unchanged."""
    from .dates import overlaps, time_span
    span = time_span(query)
    if not span or not hits:
        return hits
    ids = [h.chunk_id for h in hits]
    try:
        rows_ = conn.execute(f"SELECT chunk_id, day_from, day_to FROM chunk_dates WHERE chunk_id IN ({','.join('?' * len(ids))})",
                             ids).fetchall()
    except Exception:  # noqa: BLE001 - before migration 0034
        return hits
    dated: dict[int, str] = {}
    for cid, a, b in rows_:
        if overlaps(span, a, b) and cid not in dated:
            dated[cid] = a if a == b else f"{a} to {b}"
    for h in hits:
        if h.chunk_id in dated:
            h.score *= DATE_BOOST
            h.dated = dated[h.chunk_id]
    return sorted(hits, key=lambda h: h.score, reverse=True)
