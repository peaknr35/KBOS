"""Terms, their labels and their links (migration 0020). One official name per term (pref_label), any number of
synonyms (alt_labels), a type, a scope. Scopes work like memories: a lookup sees `global` plus the one scope asked for,
so one client's glossary never reaches another's. Code only; no model call here."""

from __future__ import annotations

import json
import re

from ..storage import new_id, now, row, rows, tx
from .validate import VocabError, norm_relation, norm_type, relation_problem, version

STATUSES = ("active", "proposed", "retired")
MAX_EXAMPLES = 5


def norm(label: str) -> str:
    """Case, spacing and hyphens don't change a label: "Order-Processing" = "order processing"."""
    s = re.sub(r"[\-_/]+", " ", str(label or "").lower())
    return " ".join(re.findall(r"[\w&+.#']+", s)).strip(".'")


def norm_scope(scope: str | None) -> str:
    from ..memory.metamemory.admission import SCOPE
    s = (scope or "global").strip()
    if not SCOPE.fullmatch(s):
        raise VocabError("scope is global, client:<name> or project:<name>")
    return s


def scopes_for(scope: str | None) -> tuple[str, ...]:
    return tuple(dict.fromkeys(("global", norm_scope(scope))))


def _decode(d: dict | None) -> dict | None:
    if d:
        for k in ("alt_labels", "broader", "related", "examples"):
            d[k] = json.loads(d.get(k) or "[]")
    return d


def get(conn, term_id: str) -> dict | None:
    return _decode(row(conn.execute("SELECT * FROM terms WHERE id=?", (term_id,)).fetchone()))


def _owner(conn, label: str, scopes: tuple[str, ...], statuses=("active", "proposed")) -> dict | None:
    """The term a label belongs to within these scopes; the narrower scope wins over global."""
    marks = ",".join("?" * len(scopes))
    found = rows(conn.execute(
        f"SELECT t.* FROM term_labels l JOIN terms t ON t.id=l.term_id WHERE l.label=? AND l.scope IN ({marks}) "
        f"AND t.status IN ({','.join('?' * len(statuses))})", (norm(label), *scopes, *statuses)).fetchall())
    if not found:
        return None
    found.sort(key=lambda t: (t["scope"] == "global", t["status"] != "active"))
    return _decode(found[0])


def resolve(conn, text: str, scope: str | None = "global") -> dict | None:
    """The active term this label (official name or synonym) means here, or None."""
    return _owner(conn, text, scopes_for(scope), ("active",))


def _labels(conn, term: dict) -> None:
    conn.execute("DELETE FROM term_labels WHERE term_id=?", (term["id"],))
    for lab in dict.fromkeys([norm(term["pref_label"]), *(norm(a) for a in term["alt_labels"])]):
        if lab:
            conn.execute("INSERT OR IGNORE INTO term_labels (label, term_id, scope) VALUES (?,?,?)", (lab, term["id"], term["scope"]))


def add(conn, pref_label: str, type: str = "concept", scope: str = "global", *, alt_labels: list[str] | None = None,
        definition: str | None = None, broader: list[str] | None = None, related: list[str] | None = None,
        status: str = "active", source: str = "you", examples: list[dict] | None = None) -> dict:
    """Add a term, or merge into the one with this name in this scope. A synonym that already names a different term
    in the same scope is refused: one label, one meaning, or the vocabulary stops being consistent."""
    pref = " ".join(str(pref_label or "").split())[:120]
    if len(norm(pref)) < 2:
        raise VocabError("give the term an official name")
    scope, type = norm_scope(scope), norm_type(type)
    if status not in STATUSES:
        raise VocabError("status is active, proposed or retired")
    alts = [a for a in dict.fromkeys(" ".join(str(a).split())[:120] for a in (alt_labels or [])) if norm(a) and norm(a) != norm(pref)]
    for lab in [pref, *alts]:
        other = conn.execute("SELECT t.id, t.pref_label FROM term_labels l JOIN terms t ON t.id=l.term_id "
                             "WHERE l.label=? AND l.scope=? AND t.norm != ? AND t.status != 'retired'",
                             (norm(lab), scope, norm(pref))).fetchone()
        if other:
            raise VocabError(f'"{lab}" already means "{other["pref_label"]}" in {scope}')
    ids = lambda labels: [t["id"] for t in (_owner(conn, x, scopes_for(scope)) for x in labels or []) if t]  # noqa: E731
    with tx(conn):
        old = _decode(row(conn.execute("SELECT * FROM terms WHERE scope=? AND norm=?", (scope, norm(pref))).fetchone()))
        if old:
            merged = list(dict.fromkeys([*old["alt_labels"], *alts]))
            new_status = status if (old["status"] == "proposed" and source == "you") else old["status"]
            conn.execute("UPDATE terms SET alt_labels=?, type=?, definition=COALESCE(?, definition), broader=?, related=?, "
                         "status=? WHERE id=?",
                         (json.dumps(merged), type if source == "you" else old["type"], definition,
                          json.dumps(list(dict.fromkeys([*old["broader"], *ids(broader)]))),
                          json.dumps(list(dict.fromkeys([*old["related"], *ids(related)]))), new_status, old["id"]))
            tid = old["id"]
        else:
            tid = new_id("term")
            conn.execute("INSERT INTO terms (id, scope, pref_label, norm, alt_labels, type, definition, broader, related, status, "
                         "source, schema_version, examples, created_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                         (tid, scope, pref, norm(pref), json.dumps(alts), type, definition, json.dumps(ids(broader)),
                          json.dumps(ids(related)), status, source, version(), json.dumps((examples or [])[:MAX_EXAMPLES]), now()))
        _labels(conn, get(conn, tid))
    return get(conn, tid)


def propose(conn, label: str, scope: str, type_guess: str, example: dict) -> dict | None:
    """A name KBOS met but can't place. It waits in the review queue with why it was proposed (the document, the
    sentence, why that type); it is never used to tag anything until you approve it. A name already known is left alone."""
    scope = norm_scope(scope)
    known = _owner(conn, label, scopes_for(scope), ("active", "proposed", "retired"))
    if known and known["status"] != "proposed":
        return None
    if known:
        if example.get("document_id") in {e.get("document_id") for e in known["examples"]}:
            return known
        conn.execute("UPDATE terms SET seen=seen+1, examples=? WHERE id=?",
                     (json.dumps([*known["examples"], example][-MAX_EXAMPLES:]), known["id"]))
        return get(conn, known["id"])
    t = add(conn, label, type_guess, scope, status="proposed", source="tagger", examples=[example])
    conn.execute("UPDATE terms SET seen=1 WHERE id=?", (t["id"],))
    return get(conn, t["id"])


def set_status(conn, term_id: str, status: str, *, type: str | None = None, pref_label: str | None = None) -> dict:
    if status not in STATUSES:
        raise VocabError("status is active, proposed or retired")
    t = get(conn, term_id)
    if not t:
        raise VocabError(f"no term {term_id}")
    with tx(conn):
        if type:
            conn.execute("UPDATE terms SET type=? WHERE id=?", (norm_type(type), term_id))
        if pref_label and norm(pref_label) != t["norm"]:
            conn.execute("UPDATE terms SET pref_label=?, norm=?, alt_labels=? WHERE id=?",
                         (pref_label.strip(), norm(pref_label), json.dumps(list(dict.fromkeys([*t["alt_labels"], t["pref_label"]]))), term_id))
        conn.execute("UPDATE terms SET status=?, reviewed_at=? WHERE id=?", (status, now(), term_id))
        _labels(conn, get(conn, term_id))
    return get(conn, term_id)


def listing(conn, scope: str | None = None, status: str | None = None, limit: int = 500) -> list[dict]:
    q, p = "SELECT * FROM terms WHERE 1=1", []
    if scope:
        q, p = q + " AND scope=?", p + [norm_scope(scope)]
    if status:
        q, p = q + " AND status=?", p + [status]
    out = [_decode(d) for d in rows(conn.execute(q + " ORDER BY status='proposed' DESC, seen DESC, pref_label LIMIT ?",
                                                (*p, limit)).fetchall())]
    return out


def to_review(conn, limit: int = 50) -> list[dict]:
    """Proposed terms, most often seen first, with where and why they were proposed."""
    return listing(conn, status="proposed", limit=limit)


def link(conn, term_id: str, relation: str, target_id: str = "", *, document_id: str = "", provenance: str = "EXTRACTED",
         confidence: float = 1.0, passage: str = "") -> dict:
    """Tag a document with a term (relation "mentions"), or record a named relationship between two terms. A named
    relationship must be in relations.yaml and fit both terms' types, or it's refused with the reason."""
    relation = norm_relation(relation) or "mentions"
    src = get(conn, term_id)
    if not src:
        raise VocabError(f"no term {term_id}")
    if relation != "mentions":
        dst = get(conn, target_id)
        if not dst:
            raise VocabError(f"no term {target_id}")
        if dst["scope"] not in scopes_for(src["scope"]):
            raise VocabError(f'"{dst["pref_label"]}" belongs to {dst["scope"]}, not {src["scope"]}')
        problem = relation_problem(relation, src["type"], dst["type"])
        if problem:
            raise VocabError(problem)
    conn.execute("INSERT INTO term_links (document_id, term_id, relation, target_id, provenance, confidence, passage, created_at) "
                 "VALUES (?,?,?,?,?,?,?,?) ON CONFLICT (document_id, term_id, relation, target_id) DO UPDATE SET "
                 "provenance=CASE WHEN excluded.provenance='EXTRACTED' THEN 'EXTRACTED' ELSE term_links.provenance END, "
                 "confidence=MAX(excluded.confidence, term_links.confidence)",
                 (document_id or "", term_id, relation, target_id or "", provenance, round(float(confidence), 3), passage[:300], now()))
    return {"term": src["pref_label"], "relation": relation, "target": target_id, "document_id": document_id}


def links_for(conn, *, document_id: str | None = None, term_id: str | None = None) -> list[dict]:
    q, p = ("SELECT l.*, t.pref_label AS term, t.type AS term_type, d.pref_label AS target FROM term_links l "
            "JOIN terms t ON t.id=l.term_id LEFT JOIN terms d ON d.id=l.target_id WHERE 1=1"), []
    if document_id is not None:
        q, p = q + " AND l.document_id=?", p + [document_id]
    if term_id:
        q, p = q + " AND (l.term_id=? OR l.target_id=?)", p + [term_id, term_id]
    return rows(conn.execute(q + " ORDER BY l.relation, t.pref_label", p).fetchall())


# ---------------------------------------------------------------- glossary files (the edit surface)

def import_glossary(conn, data: dict, scope: str | None = None) -> dict:
    """A glossary in the glossary.example.yaml shape: terms first, then their named links (by pref_label)."""
    scope = norm_scope(scope or data.get("scope") or "global")
    added, refused = [], []
    for t in data.get("terms") or []:
        try:
            added.append(add(conn, t.get("pref_label", ""), t.get("type"), scope, alt_labels=t.get("alt_labels"),
                             definition=t.get("definition"), source="import"))
        except VocabError as e:
            refused.append({"term": t.get("pref_label"), "why": str(e)})
    for t in data.get("terms") or []:                       # broader/related/links once every term exists
        src = resolve(conn, t.get("pref_label", ""), scope)
        if not src:
            continue
        try:
            add(conn, src["pref_label"], src["type"], src["scope"], broader=t.get("broader"), related=t.get("related"), source="import")
        except VocabError as e:
            refused.append({"term": src["pref_label"], "why": str(e)})
        for rel, targets in (t.get("links") or {}).items():
            for name in targets if isinstance(targets, list) else [targets]:
                dst = resolve(conn, str(name).strip("[] "), scope)
                if not dst:
                    refused.append({"term": src["pref_label"], "why": f'{rel} → "{name}": no such term'})
                    continue
                try:
                    link(conn, src["id"], rel, dst["id"])
                except VocabError as e:
                    refused.append({"term": src["pref_label"], "why": f"{rel} → {dst['pref_label']}: {e}"})
    return {"scope": scope, "terms": len(added), "refused": refused}


def export_glossary(conn, scope: str = "global", include_proposed: bool = False) -> dict:
    scope = norm_scope(scope)
    names = {t["id"]: t["pref_label"] for t in listing(conn)}
    out = []
    for t in listing(conn, scope=scope):
        if t["status"] == "retired" or (t["status"] == "proposed" and not include_proposed):
            continue
        links: dict[str, list[str]] = {}
        for lk in links_for(conn, document_id="", term_id=t["id"]):
            if lk["term_id"] == t["id"] and lk["relation"] != "mentions":
                links.setdefault(lk["relation"], []).append(lk["target"])
        entry = {"pref_label": t["pref_label"], "alt_labels": t["alt_labels"], "type": t["type"],
                 "definition": t["definition"], "broader": [names[i] for i in t["broader"] if i in names],
                 "related": [names[i] for i in t["related"] if i in names], "links": links}
        if t["status"] == "proposed":
            entry["status"] = "proposed"
        out.append({k: v for k, v in entry.items() if v})
    return {"scope": scope, "schema_version": version(), "terms": out}
