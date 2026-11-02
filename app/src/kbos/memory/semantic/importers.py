"""Import what other assistants already know about you: a Claude memory export and a Perplexity data export. And your
own KBOS export (`kbos memory export`, M60), which comes back exactly as it was: same ids, statuses and history.

  Claude memory export (folder of markdown: preferences.md, profile.md, areas/, people/, projects/, topics/)
      every bullet → one memory; preferences.md → preference, the rest → fact; the file (e.g. areas/codsee.md) becomes
      the memory's project label. Source `claude` (trust medium: Claude wrote it, you didn't).
  Perplexity data export (user-data-*.xlsx + conversations-*.json)
      "Memory" sheet → one memory per row; the full profile (bio, occupation, company, location incl. coordinates, date
      of birth, gender, name, email, username, subscription/payment tier, answer style) → facts/preferences — the owner
      chose to keep it all in their private KBOS. Only internal account ids are left out.
      Conversations → one searchable knowledge document per thread (project "Perplexity history"), and YOUR questions
      run through the normal admission policy (deterministic, no judge calls) for decisions/preferences you stated.

Everything goes through the one write gate (`Memory.remember` / `observe`): duplicates add a source instead of a copy,
secrets are refused, contradictions are kept as conflicts. Re-running is safe.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

FRONT = re.compile(r"\A---\s*\n(.*?)\n---\s*\n?", re.S)
LINK = re.compile(r"\[\[([^\]|]+)(?:\|([^\]]+))?\]\]")
BULLET = re.compile(r"^\s*[-*]\s+(.+?)\s*$")
# assistants write about you in the third person: "Prefers…", "Likes…", "Wants answers…". "Wants to build X" is a goal,
# not a preference (a note), so it doesn't ride along with every answer.
# a capitalised single word before the verb is the owner's first name ("Sam prefers…"), so no name lives in the code
THIRD_PERSON_PREF = re.compile(r"^(?:(?i:the user |user |he |she |they )|[A-Z][a-z]+ )?(?i:prefers|likes|loves|wants(?! to\b)|dislikes|hates|"
                               r"enjoys|would rather|favou?rs)\b")
# The owner chose to keep their full profile in their private KBOS (2026-10-25): every personal field is imported;
# only internal account ids (meaningless outside Perplexity) are left out.
PROFILE_FIELDS = {"BIO": ("fact", "About me: {}"), "OCCUPATION": ("fact", "My occupation: {}"), "COMPANY_NAME": ("fact", "I work at {}"),
                  "LOCATION_CITY": ("fact", "I live in {}"), "ANSWER_STYLING_PREFERENCES": ("preference", "Answer style I prefer: {}"),
                  "DATE_OF_BIRTH": ("fact", "My date of birth is {}"), "GENDER": ("fact", "My gender: {}"),
                  "QUESTIONS_ANSWERS": ("fact", "About me (Q&A): {}")}
ACCOUNT_FIELDS = {"NAME": "My name is {}", "EMAIL": "My email is {}", "USER_EMAIL": "My email is {}", "USERNAME": "My Perplexity username is {}",
                  "SUBSCRIPTION_TIER": "My Perplexity subscription tier: {}", "PAYMENT_TIER": "My Perplexity payment tier: {}",
                  "SUBSCRIPTION_STATUS": "My Perplexity subscription status: {}", "DEFAULT_MODEL": "My default Perplexity model: {}"}
SKIP_PROFILE = {"USER_ID", "ID"}


def detect(path: Path) -> str | None:
    p = Path(path)
    from ..export import FORMAT, MARKER
    if p.is_file() and p.suffix == ".json":                  # a KBOS memory export (M60): restored exactly as it was
        try:
            return "kbos" if json.loads(p.read_text(encoding="utf-8")).get("format") == FORMAT else None
        except (ValueError, AttributeError):
            return None
    if p.is_dir() and (p / MARKER).is_file():
        return "kbos-md"
    if p.is_dir() and (any(p.rglob("preferences.md")) or any(p.rglob("profile.md"))):
        return "claude"
    if p.is_dir() and (any(p.glob("user-data-*.xlsx")) or any(p.glob("conversations-*.json"))):
        return "perplexity"
    return None


def _clean(text: str) -> str:
    text = LINK.sub(lambda m: m.group(2) or m.group(1).replace("-", " "), text)
    return re.sub(r"\s+", " ", text).strip()


def claude_items(folder: Path) -> list[dict]:
    items = []
    for f in sorted(Path(folder).rglob("*.md")):
        raw = f.read_text(encoding="utf-8", errors="replace")
        body = FRONT.sub("", raw, count=1)
        name = f.stem if f.stem not in ("index", "overview") else f.parent.name
        kind = "preference" if f.stem == "preferences" else "fact"
        project = "" if f.parent.name.startswith("claude-memory") else name
        for line in body.splitlines():
            m = BULLET.match(line)
            if m and len(m.group(1)) > 3:
                items.append({"text": _clean(m.group(1)), "kind": kind, "project": project, "ref": str(f.relative_to(folder))})
    return items


def perplexity_items(folder: Path) -> tuple[list[dict], list[dict]]:
    """(memories, threads). Sensitive account fields are never read into memory."""
    from openpyxl import load_workbook
    folder = Path(folder)
    mems: list[dict] = []
    for x in sorted(folder.glob("user-data-*.xlsx")):
        wb = load_workbook(x, read_only=True, data_only=True)
        sheets = {ws.title.lower(): ws for ws in wb.worksheets}
        if "memory" in sheets:
            rows = list(sheets["memory"].iter_rows(values_only=True))
            head = [str(h or "").upper() for h in rows[0]] if rows else []
            vi, ki = head.index("MEMORY_VALUE") if "MEMORY_VALUE" in head else 2, head.index("MEMORY_KEY") if "MEMORY_KEY" in head else 1
            for r in rows[1:]:
                if r and r[vi]:
                    text = _clean(str(r[vi]))
                    mems.append({"text": text, "kind": "preference" if THIRD_PERSON_PREF.match(text) else "note", "project": "",
                                 "ref": f"memory/{r[ki]}"})
        if "ai assistant settings" in sheets:
            rows = list(sheets["ai assistant settings"].iter_rows(values_only=True))
            if len(rows) > 1:
                prof = dict(zip([str(h or "").upper() for h in rows[0]], rows[1], strict=False))
                for field, (kind, fmt) in PROFILE_FIELDS.items():
                    v = prof.get(field)
                    if v and str(v).strip() and field not in SKIP_PROFILE:
                        mems.append({"text": fmt.format(_clean(str(v))[:600]), "kind": kind, "project": "", "ref": f"profile/{field.lower()}"})
                region = ", ".join(str(prof[k]) for k in ("LOCATION_REGION", "LOCATION_COUNTRY") if prof.get(k))
                if region:
                    mems.append({"text": f"My region: {region}", "kind": "fact", "project": "", "ref": "profile/region"})
                coords = ", ".join(f"{k.split('_')[1].lower()} {prof[k]}" for k in ("LOCATION_LAT", "LOCATION_LNG") if prof.get(k))
                if coords:
                    mems.append({"text": f"My location coordinates: {coords}", "kind": "fact", "project": "", "ref": "profile/coordinates"})
        seen: set[str] = set()
        for name in ("account information", "user profile", "subscription details", "user preferences"):
            if name not in sheets:
                continue
            rows = list(sheets[name].iter_rows(values_only=True))
            if len(rows) < 2:
                continue
            rec = dict(zip([str(h or "").upper() for h in rows[0]], rows[1], strict=False))
            for field, fmt in ACCOUNT_FIELDS.items():
                v = rec.get(field)
                if v and str(v).strip() and field not in SKIP_PROFILE and fmt.format(v) not in seen:
                    seen.add(fmt.format(v))
                    mems.append({"text": fmt.format(_clean(str(v))), "kind": "fact", "project": "", "ref": f"account/{field.lower()}"})
    threads: list[dict] = []
    for j in sorted(folder.glob("conversations-*.json")):
        data = json.loads(j.read_text(encoding="utf-8"))
        for t in data.get("conversations", data if isinstance(data, list) else []):
            entries = [e for e in t.get("entries", []) if e.get("query")]
            if entries:
                threads.append({"id": t.get("context_uuid") or t.get("context_title"), "title": t.get("context_title") or entries[0]["query"][:80],
                                "date": (t.get("updated_at") or t.get("created_at") or "")[:19], "entries": entries})
    return mems, threads


def run_import(svc, path: Path, dry_run: bool = False, progress=None) -> dict:
    from .store import Memory
    path = Path(path)
    fmt = detect(path)
    if fmt is None:
        raise ValueError(f"{path}: not a KBOS, Claude or Perplexity memory export")
    if fmt in ("kbos", "kbos-md"):                           # your own KBOS export: back exactly as it was (M60)
        from .. import export
        data = json.loads(path.read_text(encoding="utf-8")) if fmt == "kbos" else export.read_md(path)
        out = {"format": fmt, "memories_found": len(data["memories"]), "threads_found": 0, "questions": 0,
               "sources_found": len(data.get("sources") or []), "history_found": len(data.get("history") or [])}
        if not dry_run:
            out["restored"] = export.restore(svc.db.conn, data)
            out["memories"] = {"restored": out["restored"]["memories"]}
        return out
    gate_only = Memory(svc.db, svc.settings, judge=None)     # bulk import: deterministic policy, no judge calls
    if fmt == "claude":
        mems, threads, source = claude_items(path), [], "claude"
    else:
        (mems, threads), source = perplexity_items(path), "perplexity"
    out = {"format": fmt, "memories_found": len(mems), "threads_found": len(threads), "questions": sum(len(t["entries"]) for t in threads)}
    if dry_run:
        out["by_kind"] = {k: sum(1 for m in mems if m["kind"] == k) for k in {m["kind"] for m in mems}}
        out["projects"] = sorted({m["project"] for m in mems if m["project"]})
        return out
    actions: dict[str, int] = {}
    conn = svc.db.conn
    conn.execute("BEGIN")                                    # batched: commit every 100 items (writes nest as savepoints)

    def tick(n: int) -> None:
        if n and n % 100 == 0:
            conn.execute("COMMIT")
            conn.execute("BEGIN")
    try:
        _write(gate_only, conn, svc, mems, threads, source, actions, progress, tick, out)
    finally:
        if conn.in_transaction:
            conn.execute("COMMIT")
    return out


def _write(gate_only, conn, svc, mems, threads, source, actions, progress, tick, out) -> None:
    for i, m in enumerate(mems):
        tick(i)
        if progress:
            progress(i, len(mems) + len(threads), m["ref"])
        d = gate_only.remember(m["text"], kind=m["kind"], source=(source, m["ref"]))
        actions[d.action] = actions.get(d.action, 0) + 1
        if d.memory_id and m["project"]:
            conn.execute("UPDATE memories SET project=? WHERE id=? AND project=''", (m["project"], d.memory_id))
    learned = 0
    for i, t in enumerate(threads):
        tick(len(mems) + i)
        if progress:
            progress(len(mems) + i, len(mems) + len(threads), t["title"][:80])
        body = "\n\n".join(f"## {e['query'].strip()[:300]}\n\n{(e.get('answer') or '').strip()}" for e in t["entries"])
        svc.knowledge.ingest_text(t["title"][:200], f"# {t['title'][:200]}\n\n{body}", source="perplexity", source_id=str(t["id"]),
                                  location=f"perplexity://thread/{t['id']}", ts=t["date"] or None, project="Perplexity history")
        for e in t["entries"]:                               # only YOUR words, through the normal admission policy
            for d in gate_only.observe(e["query"], source=("message", f"perplexity:{t['id']}")):
                if d.action in ("accept", "propose", "conflict"):
                    learned += 1
    out["memories"] = actions
    out["learned_from_questions"] = learned
