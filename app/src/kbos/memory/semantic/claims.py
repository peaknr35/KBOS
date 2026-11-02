"""Claims, contradictions and versioned releases: the semantic layer built ON TOP of raw memories (never edits them).

  claim          one statement that >= 2 *independent* memories agree on, citing them. Near-duplicates count once and a
                 low-trust writer (one AI worker run, one document) can't vouch for itself. An unchanged cluster is
                 skipped; a grown cluster becomes a new revision that supersedes the old claim.
  contradiction  two memories in a cluster that point opposite ways: BOTH are kept, the conflict becomes an insight
                 and the claim is marked `contradicted`. Nothing is overwritten.
  approval gate  `approved` only if not contradicted, every source still exists unchanged (snapshot hash), and no
                 source is low-trust. Otherwise `needs_review` until you approve it.
  releases       immutable, versioned snapshots of the approved claims; exactly one is active and recall/answers use
                 it. Publishing an unchanged set is a no-op; rollback re-points to the previous version.

`forget_memory` is the deletion cascade used by `Memory.forget(purge=True)`.
"""

from __future__ import annotations

import hashlib
import json
import sqlite3
from itertools import combinations

from ...knowledge.search import key_terms
from ...storage import activity, new_id, now, rows
from ..metamemory import admission as policy

CLAIM_KINDS = ("fact", "decision", "preference", "note", "lesson")
EXCEPTION_LINK = 0.25   # an exception is only attached beside a claim (never merged or counted), so a looser bar than _links
LINK_MIN = 0.3          # synapse weight (neuro/) or shared-terms overlap that puts two memories in one cluster
MAX_CLUSTER = 8
KEEP_RELEASES = 50


# --------------------------------------------------------------------------- helpers
def _snapshot(conn: sqlite3.Connection, ids: list[str]) -> str | None:
    found = conn.execute(f"SELECT id, content FROM memories WHERE status='active' AND id IN ({','.join('?' * len(ids))})", ids).fetchall()
    if len(found) != len(set(ids)):
        return None
    return hashlib.sha1("\n".join(f"{i}:{c}" for i, c in sorted((r[0], r[1]) for r in found)).encode()).hexdigest()


def _min_trust(mems: list[dict]) -> str:
    return min((m.get("trust") or "high" for m in mems), key=lambda t: policy.TRUST_RANK.get(t, 2))


def _author(conn: sqlite3.Connection, m: dict) -> str:
    """Who vouches for a memory. You (high trust) vouch separately each time you say something; a low/medium-trust
    writer counts once per source (one worker run can't agree with itself)."""
    if (m.get("trust") or "high") == "high":
        return m["id"]
    src = conn.execute("SELECT source_type, source_id FROM memory_sources WHERE memory_id=? ORDER BY created_at LIMIT 1",
                       (m["id"],)).fetchone()
    return f"{src[0]}:{src[1]}" if src else m["id"]


def independent(conn: sqlite3.Connection, group: list[dict]) -> list[dict]:
    """Drop near-duplicates (count once) and repeat votes from the same low-trust writer."""
    kept: list[dict] = []
    authors: set[str] = set()
    for m in sorted(group, key=lambda x: (-policy.TRUST_RANK.get(x.get("trust") or "high", 2), x["created_at"])):
        if any(policy.similar(m["content"], k["content"]) >= 0.8 for k in kept):
            continue
        a = _author(conn, m)
        if a in authors:
            continue
        authors.add(a)
        kept.append(m)
    return kept


def _links(conn: sqlite3.Connection, mems: list[dict]) -> dict[tuple[str, str], float]:
    """Pairs that belong together: synapses when sleep has built them, otherwise shared key terms."""
    ids = {m["id"] for m in mems}
    out: dict[tuple[str, str], float] = {}
    for a, b, w in conn.execute("SELECT a, b, weight FROM associations WHERE weight >= ?", (LINK_MIN,)):
        if a in ids and b in ids:
            out[(a, b)] = w
    if not out:
        for x, y in combinations(mems, 2):
            sim = policy.similar(x["content"], y["content"])
            if sim >= LINK_MIN:
                out[tuple(sorted((x["id"], y["id"])))] = sim
    return out


def clusters(conn: sqlite3.Connection, limit: int = 1000) -> list[list[dict]]:
    mems = rows(conn.execute(
        f"SELECT * FROM memories WHERE status='active' AND scope='global' AND COALESCE(subject,'') != 'counterfactual' "
        f"AND kind IN ({','.join('?' * len(CLAIM_KINDS))}) "
        "ORDER BY updated_at DESC LIMIT ?", (*CLAIM_KINDS, limit)).fetchall())   # claims are global: a scoped memory stays raw
    parent = {m["id"]: m["id"] for m in mems}

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x
    for (a, b), _ in sorted(_links(conn, mems).items(), key=lambda kv: -kv[1]):
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[rb] = ra
    groups: dict[str, list[dict]] = {}
    for m in mems:
        groups.setdefault(find(m["id"]), []).append(m)
    return [g[:MAX_CLUSTER] for g in groups.values() if len(g) >= 2]


def is_exception(m: dict) -> bool:
    """A one-off exception note (M66) or a memory scoped to one project or client: it qualifies a claim, never breaks it."""
    return m.get("subject") == "exception" or (m.get("scope") or "global") != "global"


def _exceptions(conn: sqlite3.Connection, core: list[dict], inside: list[dict]) -> list[dict]:
    """The exceptions that belong with a claim: exception notes in its cluster, plus scoped memories about the same thing."""
    out = [{"text": m["content"], "scope": m.get("scope") or "global", "source_id": m["id"]} for m in inside]
    seen = {e["source_id"] for e in out}
    scoped = rows(conn.execute(
        f"SELECT id, content, scope FROM memories WHERE status='active' AND (scope != 'global' OR subject='exception') "
        f"AND COALESCE(subject,'') != 'counterfactual' "
        f"AND kind IN ({','.join('?' * len(CLAIM_KINDS))}) LIMIT 2000", CLAIM_KINDS).fetchall())
    for m in scoped:
        if m["id"] not in seen and any(policy.similar(m["content"], c["content"]) >= EXCEPTION_LINK for c in core):
            out.append({"text": m["content"], "scope": m["scope"], "source_id": m["id"]})
            seen.add(m["id"])
    return out


def lexical_conflicts(group: list[dict]) -> list[tuple[dict, dict]]:
    """Two memories about the same thing that point opposite ways ("use X" vs "don't use X")."""
    out = []
    for x, y in combinations(group, 2):
        if policy.polarity(x["content"]) != policy.polarity(y["content"]) and policy.similar(x["content"], y["content"]) >= 0.3:
            out.append((x, y))
    return out


def _statement(group: list[dict]) -> str:
    """The claim text: the source that best represents the cluster (most overlap with the others)."""
    best = max(group, key=lambda m: (sum(policy.similar(m["content"], o["content"]) for o in group if o is not m),
                                     policy.TRUST_RANK.get(m.get("trust") or "high", 2)))
    return best["content"]


def _insight(conn: sqlite3.Connection, kind: str, title: str, body: str, memory_ids: list[str], key: str) -> bool:
    fp = hashlib.sha1(f"{kind}|{key}".encode()).hexdigest()
    if conn.execute("SELECT 1 FROM insights WHERE fingerprint=?", (fp,)).fetchone():
        return False
    conn.execute("INSERT INTO insights (kind, title, body, memory_ids, fingerprint, status, created_at, updated_at) VALUES (?,?,?,?,?,?,?,?)",
                 (kind, title, body, json.dumps(memory_ids), fp, "new", now(), now()))
    activity(conn, "insight", f"insight · {title}", {"kind": kind, "memory_ids": memory_ids})
    return True


# --------------------------------------------------------------------------- build
def consolidate(conn: sqlite3.Connection, contradicts=None) -> dict:
    """Turn clusters of agreeing memories into claims (idempotent). `contradicts(a, b) -> bool | None` may be a calibrated
    judge (Jev); None falls back to the lexical check."""
    stats = {"clusters": 0, "claims_created": 0, "claims_revised": 0, "unchanged": 0, "contradictions": 0, "too_few_sources": 0}
    existing = rows(conn.execute("SELECT * FROM claims WHERE status != 'superseded'").fetchall())
    by_sources = {frozenset(json.loads(c["source_ids"])): c for c in existing}
    for whole in clusters(conn):
        stats["clusters"] += 1
        group = [m for m in whole if not is_exception(m)]           # M66: exceptions qualify the claim, never break it
        if len(group) < 2:
            continue
        excs = _exceptions(conn, group, [m for m in whole if is_exception(m)])
        conflicts = []
        for x, y in combinations(group, 2):
            if not lexical_conflicts([x, y]):          # cheap filter first: only possible conflicts go further
                continue
            verdict = contradicts(x["content"], y["content"]) if contradicts else None
            if verdict is None or verdict:            # the judge confirms (or isn't available → trust the filter)
                conflicts.append((x, y))
        for x, y in conflicts:
            if _insight(conn, "conflict", "Conflict: two memories disagree",
                        f"“{x['content'][:140]}” vs “{y['content'][:140]}”. Both are kept — resolve it in Memory.",
                        [x["id"], y["id"]], "|".join(sorted((x["id"], y["id"])))):
                stats["contradictions"] += 1
        agreeing = independent(conn, [m for m in group if not any(m in pair for pair in conflicts)])
        if len(agreeing) < 2:
            stats["too_few_sources"] += 1
            if not conflicts:
                continue
        sources = frozenset(m["id"] for m in (agreeing if len(agreeing) >= 2 else group))
        if sources in by_sources:
            stats["unchanged"] += 1
            if "id" in by_sources[sources]:
                conn.execute("UPDATE claims SET exceptions=? WHERE id=?", (json.dumps(excs), by_sources[sources]["id"]))
            continue
        older = next((c for s, c in by_sources.items() if s < sources), None)   # grown cluster → new revision
        ids = sorted(sources)
        status, reason = _gate(conn, agreeing, ids, bool(conflicts))
        cid = new_id("clm")
        conn.execute("""INSERT INTO claims (id, statement, status, source_ids, snapshot, min_trust, revision, supersedes, reason,
                        created_at, updated_at, exceptions) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)""",
                     (cid, _statement(agreeing or group), status, json.dumps(ids), _snapshot(conn, ids) or "",
                      _min_trust(agreeing or group), (older["revision"] + 1) if older else 1, older["id"] if older else None,
                      reason, now(), now(), json.dumps(excs)))
        if older:
            conn.execute("UPDATE claims SET status='superseded', updated_at=? WHERE id=?", (now(), older["id"]))
            stats["claims_revised"] += 1
        else:
            stats["claims_created"] += 1
        by_sources[sources] = {"id": cid, "revision": (older["revision"] + 1) if older else 1}
    stats.update(approve_pass(conn))
    activity(conn, "claims", f"claims: +{stats['claims_created']} new, {stats['claims_revised']} revised, "
                             f"{stats['contradictions']} conflict(s)", stats)
    return stats


def recheck(conn: sqlite3.Connection, contradicts) -> dict:
    """Ask the judge about every contradicted claim's flagged pairs; drop the false alarms (claim + conflict insight)
    so the next build makes a normal claim from those memories. Memories themselves are never touched."""
    cleared = kept = 0
    for c in rows(conn.execute("SELECT * FROM claims WHERE status='contradicted'").fetchall()):
        ids = json.loads(c["source_ids"])
        mems = rows(conn.execute(f"SELECT * FROM memories WHERE id IN ({','.join('?' * len(ids))})", ids).fetchall())
        pairs = [(x, y) for x, y in combinations(mems, 2) if lexical_conflicts([x, y])]
        verdicts = [contradicts(x["content"], y["content"]) for x, y in pairs]
        if pairs and all(v is False for v in verdicts):
            conn.execute("DELETE FROM claims WHERE id=?", (c["id"],))
            for x, y in pairs:
                fp = hashlib.sha1(f"conflict|{'|'.join(sorted((x['id'], y['id'])))}".encode()).hexdigest()
                conn.execute("DELETE FROM insights WHERE fingerprint=?", (fp,))
            cleared += 1
        else:
            kept += 1
    return {"cleared": cleared, "still_contradicted": kept}


def _gate(conn, agreeing: list[dict], ids: list[str], contradicted: bool) -> tuple[str, str]:
    if contradicted:
        return "contradicted", "its sources disagree — resolve the conflict first"
    if len(agreeing) < 2:
        return "needs_review", "fewer than 2 independent sources"
    if _snapshot(conn, ids) is None:
        return "needs_review", "a source no longer exists"
    if _min_trust(agreeing) == "low":
        return "needs_review", "built on a low-trust source (an AI worker or document) — approve it if it's right"
    if not _has_your_voice(agreeing):
        return "needs_review", NO_VOICE
    return "approved", f"{len(agreeing)} independent sources agree"


NO_VOICE = "only AI-written sources (imports, Claude, lessons): say it yourself, `kbos trust` one, or approve it"


def _has_your_voice(mems: list[dict]) -> bool:
    """At least one source is you (high trust: your words, or one you vouched for). What other assistants inferred about
    you supports a claim but never approves it alone."""
    return any((m.get("trust") or "high") == "high" for m in mems)


def approve_pass(conn: sqlite3.Connection) -> dict:
    """Re-check approved claims: a changed or deleted source sends a claim back to review."""
    demoted = 0
    for c in rows(conn.execute("SELECT * FROM claims WHERE status='approved'").fetchall()):
        ids = json.loads(c["source_ids"])
        if _snapshot(conn, ids) != c["snapshot"]:
            conn.execute("UPDATE claims SET status='needs_review', reason='a source changed or was removed', updated_at=? WHERE id=?",
                         (now(), c["id"]))
            demoted += 1
            continue
        if (c["reason"] or "") == "approved by you":     # your own approval stands
            continue
        mems = rows(conn.execute(f"SELECT trust FROM memories WHERE id IN ({','.join('?' * len(ids))})", ids).fetchall()) if ids else []
        if not _has_your_voice(mems):                     # approved before this rule: back to you, nothing deleted
            conn.execute("UPDATE claims SET status='needs_review', reason=?, updated_at=? WHERE id=?", (NO_VOICE, now(), c["id"]))
            demoted += 1
    promoted = 0                                          # waiting only for your voice, and you vouched for a source since
    for c in rows(conn.execute("SELECT * FROM claims WHERE status='needs_review' AND reason=?", (NO_VOICE,)).fetchall()):
        ids = json.loads(c["source_ids"])
        mems = rows(conn.execute(f"SELECT trust FROM memories WHERE id IN ({','.join('?' * len(ids))})", ids).fetchall()) if ids else []
        if _has_your_voice(mems) and _snapshot(conn, ids) is not None:
            conn.execute("UPDATE claims SET status='approved', snapshot=?, reason='you vouched for a source', updated_at=? WHERE id=?",
                         (_snapshot(conn, ids), now(), c["id"]))
            promoted += 1
    return {"demoted": demoted, "promoted": promoted}


def set_status(conn: sqlite3.Connection, claim_id: str, status: str) -> dict | None:
    """You approve or reject a claim. Approving re-snapshots its sources (so later edits send it back to review)."""
    if status not in ("approved", "rejected", "needs_review"):
        raise ValueError(status)
    c = conn.execute("SELECT * FROM claims WHERE id=?", (claim_id,)).fetchone()
    if not c:
        return None
    snap = _snapshot(conn, json.loads(c["source_ids"])) or c["snapshot"]
    conn.execute("UPDATE claims SET status=?, snapshot=?, reason=?, updated_at=? WHERE id=?",
                 (status, snap, f"{status} by you", now(), claim_id))
    if status == "rejected" and c["status"] != "rejected":     # M54: a claim KBOS drew that you turned down
        from ..procedural import failures
        failures.safe_record(conn, "build claims from your memories", c["statement"], "", agent="all", category="wrong-fact",
                             severity=2, ref=f"claim:{claim_id}")
    return list_claims(conn, claim_id=claim_id)[0]


def list_claims(conn: sqlite3.Connection, status: str | None = None, claim_id: str | None = None, limit: int = 200) -> list[dict]:
    q, p = "SELECT * FROM claims WHERE 1=1", []
    if status:
        q, p = q + " AND status=?", p + [status]
    if claim_id:
        q, p = q + " AND id=?", p + [claim_id]
    out = []
    for c in rows(conn.execute(q + " ORDER BY updated_at DESC LIMIT ?", p + [limit]).fetchall()):
        ids = json.loads(c["source_ids"])
        c["sources"] = rows(conn.execute(f"SELECT id, kind, content, trust FROM memories WHERE id IN ({','.join('?' * len(ids))})",
                                         ids).fetchall()) if ids else []
        c["exceptions"] = json.loads(c.get("exceptions") or "[]")
        out.append(c)
    return out


# --------------------------------------------------------------------------- releases
def _manifest(conn: sqlite3.Connection) -> tuple[list[dict], str]:
    items = [{"id": c["id"], "statement": c["statement"], "sources": json.loads(c["source_ids"]),
              "exceptions": json.loads(c.get("exceptions") or "[]")}
             for c in rows(conn.execute("SELECT * FROM claims WHERE status='approved' ORDER BY id").fetchall())]
    return items, hashlib.sha1(json.dumps(items, sort_keys=True).encode()).hexdigest()


def active_release(conn: sqlite3.Connection) -> dict | None:
    r = conn.execute("SELECT * FROM releases WHERE active=1 ORDER BY version DESC LIMIT 1").fetchone()
    return {**dict(r), "manifest": json.loads(r["manifest"])} if r else None


def publish(conn: sqlite3.Connection, note: str = "") -> dict:
    """Snapshot the approved claims as a new immutable version (no-op when nothing changed)."""
    items, h = _manifest(conn)
    cur = active_release(conn)
    if cur and cur["hash"] == h:
        return {**cur, "unchanged": True}
    version = (conn.execute("SELECT MAX(version) FROM releases").fetchone()[0] or 0) + 1
    conn.execute("UPDATE releases SET active=0")
    conn.execute("INSERT INTO releases (version, manifest, hash, note, active, created_at) VALUES (?,?,?,?,1,?)",
                 (version, json.dumps(items), h, note, now()))
    conn.execute("DELETE FROM releases WHERE version <= ?", (version - KEEP_RELEASES,))
    activity(conn, "claims", f"release v{version} published ({len(items)} approved claims)", {"version": version})
    return active_release(conn) | {"unchanged": False}


def activate(conn: sqlite3.Connection, version: int) -> dict:
    if not conn.execute("SELECT 1 FROM releases WHERE version=?", (version,)).fetchone():
        raise KeyError(version)
    conn.execute("UPDATE releases SET active = (version = ?)", (version,))
    activity(conn, "claims", f"release v{version} activated", {"version": version})
    return active_release(conn)


def rollback(conn: sqlite3.Connection) -> dict:
    cur = active_release(conn)
    if not cur:
        raise KeyError("no release yet")
    prev = conn.execute("SELECT MAX(version) FROM releases WHERE version < ?", (cur["version"],)).fetchone()[0]
    if prev is None:
        raise KeyError("no earlier release")
    return activate(conn, prev)


def list_releases(conn: sqlite3.Connection) -> list[dict]:
    return [{"version": r[0], "claims": len(json.loads(r[1])), "note": r[2], "active": bool(r[3]), "created_at": r[4]}
            for r in conn.execute("SELECT version, manifest, note, active, created_at FROM releases ORDER BY version DESC")]


def relevant_claims(conn: sqlite3.Connection, query: str, limit: int = 4) -> list[dict]:
    """Approved claims from the ACTIVE release that share key terms with the query."""
    rel = active_release(conn)
    terms = set(key_terms(query))
    if not rel or not terms:
        return []
    scored = [(len(terms & set(key_terms(c["statement"]))), c) for c in rel["manifest"]]
    return [c for s, c in sorted(scored, key=lambda x: -x[0]) if s][:limit]


# --------------------------------------------------------------------------- deletion
def forget_memory(conn: sqlite3.Connection, memory_id: str) -> dict:
    """Really delete everything derived from a memory: synapses, insights citing it, claims built on it, and its trace
    in every release (the one exception to "releases are immutable")."""
    out = {"synapses": conn.execute("DELETE FROM associations WHERE a=? OR b=?", (memory_id, memory_id)).rowcount}
    ins = [r[0] for r in conn.execute("SELECT id, memory_ids FROM insights").fetchall() if memory_id in json.loads(r[1] or "[]")]
    conn.executemany("DELETE FROM insights WHERE id=?", [(i,) for i in ins])
    out["insights"] = len(ins)
    for cid, excs in conn.execute("SELECT id, exceptions FROM claims").fetchall():      # M66: an exception it was
        kept = [e for e in json.loads(excs or "[]") if e.get("source_id") != memory_id]
        if len(kept) != len(json.loads(excs or "[]")):
            conn.execute("UPDATE claims SET exceptions=? WHERE id=?", (json.dumps(kept), cid))
    from .standing import forget_memory as _standing_forget
    out["standing"] = _standing_forget(conn, memory_id)                            # …and any standing answer it backed
    cl = [r[0] for r in conn.execute("SELECT id, source_ids FROM claims").fetchall() if memory_id in json.loads(r[1])]
    conn.execute(f"UPDATE claims SET supersedes=NULL WHERE supersedes IN ({','.join('?' * len(cl))})", cl) if cl else None
    conn.executemany("DELETE FROM claims WHERE id=?", [(c,) for c in cl])
    out["claims"] = len(cl)
    redacted = 0
    for version, manifest in conn.execute("SELECT version, manifest FROM releases").fetchall():
        items = json.loads(manifest)
        kept = [{**i, "exceptions": [e for e in i.get("exceptions", []) if e.get("source_id") != memory_id]}
                if "exceptions" in i else i for i in items if memory_id not in i["sources"]]
        if kept != items:
            conn.execute("UPDATE releases SET manifest=?, hash=? WHERE version=?",
                         (json.dumps(kept), hashlib.sha1(json.dumps(kept, sort_keys=True).encode()).hexdigest(), version))
            redacted += 1
    out["releases_redacted"] = redacted
    return out
