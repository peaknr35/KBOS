"""Time saved, measured (M57): the same kind of question or case, done the usual way and with KBOS.

- baseline: a person times it the way it's done today (`add --minutes`, or start/stop);
- assisted: `start` when the question comes in, `stop` when a person agrees the answer is right;
- recurred: whether the problem came back (a fix that doesn't hold isn't time saved);
- cost: what the assisted answers in that window cost (the `usage` activity events), so "minutes saved" sits next to
  "dollars spent".

Nothing here estimates: every number is entered or triggered by a person. `report()` gives medians, minutes saved,
percent faster and recurrence; `save()` records it as MEASURED proof in the next-yes folder (`onboard.add_evidence`).
"""

from __future__ import annotations

import json
import statistics
from datetime import datetime

from ..storage import new_id, now, row, rows

MODES = ("baseline", "assisted")


def start(conn, label: str, mode: str = "assisted", note: str = "") -> dict:
    if mode not in MODES:
        raise ValueError(f"mode is {' or '.join(MODES)}")
    tid = new_id("tim")
    conn.execute("INSERT INTO timings (id, label, mode, started_at, note) VALUES (?,?,?,?,?)", (tid, label.strip(), mode, now(), note))
    return get(conn, tid)


def stop(conn, tid: str, recurred: bool | None = None) -> dict:
    t = get(conn, tid)
    if t is None:
        raise KeyError(tid)
    if t["ended_at"]:
        raise ValueError(f"{tid} already stopped")
    end = now()
    minutes = round((_dt(end) - _dt(t["started_at"])).total_seconds() / 60, 2)
    cost = _cost(conn, t["started_at"], end) if t["mode"] == "assisted" else None
    conn.execute("UPDATE timings SET ended_at=?, minutes=?, recurred=?, cost_usd=? WHERE id=?",
                 (end, minutes, None if recurred is None else int(recurred), cost, tid))
    return get(conn, tid)


def add(conn, label: str, minutes: float, mode: str = "baseline", recurred: bool | None = None, note: str = "") -> dict:
    """A time you measured yourself (a stopwatch, the ticket system)."""
    if mode not in MODES:
        raise ValueError(f"mode is {' or '.join(MODES)}")
    if minutes <= 0:
        raise ValueError("minutes must be more than 0")
    tid, ts = new_id("tim"), now()
    conn.execute("INSERT INTO timings (id, label, mode, started_at, ended_at, minutes, recurred, note) VALUES (?,?,?,?,?,?,?,?)",
                 (tid, label.strip(), mode, ts, ts, float(minutes), None if recurred is None else int(recurred), note))
    return get(conn, tid)


def mark_recurred(conn, tid: str, recurred: bool) -> dict:
    conn.execute("UPDATE timings SET recurred=? WHERE id=?", (int(recurred), tid))
    return get(conn, tid)


def get(conn, tid: str) -> dict | None:
    return row(conn.execute("SELECT * FROM timings WHERE id=?", (tid,)).fetchone())


def listing(conn, limit: int = 100) -> list[dict]:
    return rows(conn.execute("SELECT * FROM timings ORDER BY started_at DESC LIMIT ?", (limit,)).fetchall())


def report(conn) -> dict:
    """Medians per mode (finished timings only), minutes saved per case, percent faster, recurrence, cost."""
    done = rows(conn.execute("SELECT * FROM timings WHERE minutes IS NOT NULL").fetchall())
    out: dict = {}
    for mode in MODES:
        ts = [t for t in done if t["mode"] == mode]
        known = [t for t in ts if t["recurred"] is not None]
        out[mode] = {"n": len(ts), "median_minutes": round(statistics.median([t["minutes"] for t in ts]), 1) if ts else None,
                     "came_back": sum(1 for t in known if t["recurred"]), "held": sum(1 for t in known if not t["recurred"])}
    b, a = out["baseline"]["median_minutes"], out["assisted"]["median_minutes"]
    out["minutes_saved_per_case"] = round(b - a, 1) if b is not None and a is not None else None
    out["percent_faster"] = round(100 * (b - a) / b) if b and a is not None else None
    costs = [t["cost_usd"] for t in done if t["mode"] == "assisted" and t["cost_usd"] is not None]
    out["cost_per_assisted_case_usd"] = round(sum(costs) / len(costs), 4) if costs else None
    return out


def summary_line(r: dict) -> str:
    b, a = r["baseline"], r["assisted"]
    if not b["n"] or not a["n"]:
        return (f"{b['n']} timed the usual way, {a['n']} with KBOS: time at least one of each to compare "
                "(kbos timer add \"<question>\" --baseline --minutes N, then kbos timer start/stop)")
    line = (f"usual way: median {b['median_minutes']} min ({b['n']} cases) · with KBOS: median {a['median_minutes']} min "
            f"({a['n']} cases) · {r['minutes_saved_per_case']} min saved per case ({r['percent_faster']}% faster)")
    if a["held"] or a["came_back"]:
        line += f" · held {a['held']}, came back {a['came_back']}"
    if r["cost_per_assisted_case_usd"] is not None:
        line += f" · ${r['cost_per_assisted_case_usd']} per case"
    return line


def save(conn, folder, answers: dict) -> str:
    """The report as MEASURED proof (evidence file + log row + claims) in the next-yes folder."""
    from ..onboard import add_evidence
    r = report(conn)
    if not r["baseline"]["n"] or not r["assisted"]["n"]:
        raise ValueError("time at least one case the usual way and one with KBOS first")
    claims = [f"| Median minutes per case, usual way vs with KBOS | {r['baseline']['median_minutes']} vs "
              f"{r['assisted']['median_minutes']} ({r['baseline']['n']} and {r['assisted']['n']} cases) |",
              f"| Minutes saved per case | {r['minutes_saved_per_case']} ({r['percent_faster']}% faster) |"]
    return add_evidence(folder, "time-saved", f"Time saved: {r['baseline']['n']} cases timed the usual way, {r['assisted']['n']} with KBOS",
                        "kbos timer report --save", {"report": r, "timings": listing(conn, 1000)}, claims, answers)


def _dt(ts: str) -> datetime:
    return datetime.fromisoformat(ts)


def _cost(conn, start_ts: str, end_ts: str) -> float:
    """What the answers in this window cost (usage activity events carry cost_usd)."""
    total = 0.0
    for (data,) in conn.execute("SELECT data FROM events WHERE type='usage' AND created_at>=? AND created_at<=?", (start_ts, end_ts)):
        try:
            total += float(json.loads(data).get("cost_usd") or 0)
        except (ValueError, TypeError):
            continue
    return round(total, 6)
