"""What a brain senses (M41): its latest real items per sense, and how much came in over the last hour.

Each sense names its source, like everything else in the brain view: if KBOS can't point at the item, it says
"nothing yet" instead of making one up.

    sight    what it is reading: documents imported into this folder, sources its researchers read
    hearing  what it listens to: watched folders and connectors that feed it, and what they brought in lately
    touch    what it changes: files written, tools used, cards moved, in its events
    taste    how its work was judged: rubric verdicts and 👍 / 👎 on its runs and answers
    smell    something's off: stale or contradicting memories, stuck cards, duplicates (its insights)
"""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

from .scope import Filter, norm_path

LATEST = 3
SMELLS = ("stale_memory", "contradiction", "duplicate", "stale", "conflict")


def _hour() -> str:
    return (datetime.now(timezone.utc) - timedelta(hours=1)).isoformat(timespec="seconds")


def _events(conn, f: Filter, types: tuple[str, ...], limit: int = LATEST) -> tuple[list[dict], int]:
    ew, ep = f.events()
    marks = ",".join("?" * len(types))
    rows = conn.execute(f"SELECT e.message, e.created_at, e.data FROM events e WHERE e.type IN ({marks}) AND {ew} "
                        "ORDER BY e.id DESC LIMIT ?", (*types, *ep, limit)).fetchall()
    n = conn.execute(f"SELECT COUNT(*) FROM events e WHERE e.type IN ({marks}) AND e.created_at >= ? AND {ew}",
                     (*types, _hour(), *ep)).fetchone()[0]
    return [{"text": r[0][:200], "at": r[1]} for r in rows if r[0]], n


def _sources(svc, f: Filter) -> list[str]:
    """Watched folders and connectors feeding this brain (or containing it)."""
    out = []
    if f.kind != "project":
        return out
    here = f"{f.root_path}/{f.sub}".rstrip("/") if f.sub else f.root_path
    for src in getattr(svc.settings.knowledge, "sync", []) or []:
        p = norm_path(str(getattr(src, "path", src) if not isinstance(src, dict) else src.get("path", ""))).rstrip("/")
        if p and here and (here.startswith(p) or p.startswith(here)):
            out.append(f"watched folder {Path(p).name or p}")
    try:
        for (src,) in svc.db.conn.execute("SELECT DISTINCT source FROM documents WHERE project=? AND source LIKE 'connector:%' LIMIT 5",
                                          (f.name,)):
            out.append(src.replace("connector:", "") + " connector")
    except Exception:  # noqa: BLE001
        pass
    return out


def senses(svc, brain_id: str) -> dict:
    conn = svc.db.conn
    f = Filter(conn, brain_id)
    sight, sight_n = _events(conn, f, ("ingest", "source"))
    touch, touch_n = _events(conn, f, ("tool",))
    hearing_src = _sources(svc, f)
    heard, heard_n = _events(conn, f, ("ingest",), 1)
    hearing = [{"text": f"Listening to {s}", "at": None} for s in hearing_src[:LATEST]] + \
              [{"text": f"Last heard: {h['text']}", "at": h["at"]} for h in heard]

    taste, taste_n = [], 0
    try:
        rw, rp = f.runs()
        for rub, ok, at in conn.execute(f"SELECT v.rubric, v.passed, v.created_at FROM rubric_verdicts v WHERE v.run_id IN "
                                        f"(SELECT r.id FROM runs r WHERE {rw}) ORDER BY v.id DESC LIMIT ?", (*rp, LATEST)):
            taste.append({"text": f"{rub} {'passed' if ok else 'failed'}", "at": at})
        taste_n = conn.execute(f"SELECT COUNT(*) FROM rubric_verdicts v WHERE v.created_at >= ? AND v.run_id IN "
                               f"(SELECT r.id FROM runs r WHERE {rw})", (_hour(), *rp)).fetchone()[0]
        if f.root:
            for o, task, at in conn.execute("SELECT outcome, task, created_at FROM episodes WHERE outcome IN ('good','bad') "
                                            "ORDER BY created_at DESC LIMIT 2"):
                taste.append({"text": f"{'👍' if o == 'good' else '👎'} {task[:120]}", "at": at})
    except Exception:  # noqa: BLE001 - before migrations 0018 / 0023
        pass

    smell, smell_n = [], 0
    try:
        q = "SELECT title, created_at FROM insights WHERE status != 'dismissed' AND kind IN ({}) {} ORDER BY id DESC LIMIT ?"
        marks = ",".join("?" * len(SMELLS))
        if f.root:
            rows = conn.execute(q.format(marks, ""), (*SMELLS, LATEST)).fetchall()
            smell_n = conn.execute(f"SELECT COUNT(*) FROM insights WHERE kind IN ({marks}) AND status='new'", SMELLS).fetchone()[0]
        else:
            rng = "AND (scope = ? OR (scope >= ? AND scope < ?))"
            rows = conn.execute(q.format(marks, rng), (*SMELLS, f.id, f.id + "/", f.id + "0", LATEST)).fetchall()
            smell_n = conn.execute(f"SELECT COUNT(*) FROM insights WHERE kind IN ({marks}) AND status='new' {rng}",
                                   (*SMELLS, f.id, f.id + "/", f.id + "0")).fetchone()[0]
        smell = [{"text": t[:200], "at": a} for t, a in rows]
    except Exception:  # noqa: BLE001
        pass

    def sense(items, n, source):
        return {"latest": items, "hour": n, "nothing": not items, "source": source}
    return {
        "brain": f.id,
        "sight": sense(sight, sight_n, "documents imported here and sources its researchers read"),
        "hearing": sense(hearing, heard_n, "watched folders and connectors feeding it"),
        "touch": sense(touch, touch_n, "tools used and files written in its work"),
        "taste": sense(taste, taste_n, "rubric verdicts on its runs" + (" and your 👍 / 👎" if f.root else "")),
        "smell": sense(smell, smell_n, "stale or contradicting memories, stuck cards, duplicates"),
    }


def learning(svc, brain_id: str, days: int = 30) -> dict:
    """What the brain learned per day: documents imported, memories saved, work finished (in its scope)."""
    conn = svc.db.conn
    f = Filter(conn, brain_id)
    since = (datetime.now(timezone.utc) - timedelta(days=days)).date().isoformat()
    dw, dp = f.docs()
    mw, mp = f.memories()
    series: dict[str, dict[str, int]] = {}

    def add(kind, sql, params):
        try:
            for day, n in conn.execute(sql, params):
                series.setdefault(day, {"documents": 0, "memories": 0, "work": 0})[kind] = n
        except Exception:  # noqa: BLE001
            pass
    add("documents", f"SELECT substr(d.ingested_at,1,10), COUNT(*) FROM documents d WHERE {dw} AND d.source != 'wiki' "
                     "AND d.ingested_at >= ? GROUP BY 1", (*dp, since))
    add("memories", f"SELECT substr(m.created_at,1,10), COUNT(*) FROM memories m WHERE {mw} AND m.created_at >= ? GROUP BY 1", (*mp, since))
    add("work", "SELECT substr(created_at,1,10), COUNT(*) FROM work_records WHERE created_at >= ? "
                + ("" if f.root else "AND (scope = ? OR (scope >= ? AND scope < ?)) ") + "GROUP BY 1",
        (since,) if f.root else (since, f.id, f.id + "/", f.id + "0"))
    recent = []
    try:
        recent = [{"text": r[0][:160], "at": r[1]} for r in conn.execute(
            f"SELECT m.content, m.created_at FROM memories m WHERE m.status='active' AND {mw} ORDER BY m.created_at DESC LIMIT 5", mp)]
    except Exception:  # noqa: BLE001
        pass
    return {"brain": f.id, "days": [{"day": d, **v} for d, v in sorted(series.items())], "recent": recent}


def data_json(x) -> dict:
    return json.loads(x) if isinstance(x, str) else (x or {})
