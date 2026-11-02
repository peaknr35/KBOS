"""Team templates (M26): a saved swarm you launch by name, by hand or on a schedule.

A team is a YAML file: a mission with {vars}, and seats. Each seat is one worker with a role, an optional specialist
lens (@slug), an optional model ("cheap", "default" or "provider/model") and the files it must deliver. Launching renders
the mission into an approved spec whose crew is the seats, so the run skips the director and goes straight to work.

Shipped teams: factory/config/teams/*.yaml. Yours: data/teams/*.yaml (same key = yours wins). Schedules are yours only,
in data/teams/schedules.json; a shipped team never fires on its own.
"""

from __future__ import annotations

import asyncio
import json
import logging
import re
from datetime import datetime, timedelta
from pathlib import Path

import yaml

from ..paths import TEAMS_DIR
from .schemas import WORKER_ROLES, render_spec

log = logging.getLogger("kbos.teams")
DAYS = {"mon": 0, "tue": 1, "wed": 2, "thu": 3, "fri": 4, "sat": 5, "sun": 6}
WHEN = re.compile(r"^(?P<day>daily|weekdays|mon|tue|wed|thu|fri|sat|sun|\d{1,2}(?:st|nd|rd|th)?)\s+(?P<h>\d{1,2}):(?P<m>\d{2})$")
TERMINAL = ("done", "failed", "canceled")
TEAM_MARK = "**Team:**"


class TeamError(ValueError):
    pass


# ---------------- templates ----------------

def _dirs(settings) -> list[Path]:
    return [TEAMS_DIR, settings.teams_dir]


def load(settings) -> dict[str, dict]:
    """Every team by key (yours override shipped ones with the same key)."""
    out: dict[str, dict] = {}
    for d in _dirs(settings):
        if not d.is_dir():
            continue
        for f in sorted(d.glob("*.yaml")):
            try:
                t = yaml.safe_load(f.read_text(encoding="utf-8")) or {}
            except yaml.YAMLError as exc:
                log.warning("team %s unreadable: %s", f.name, exc)
                continue
            t.setdefault("key", f.stem)
            t["source"] = "yours" if d == settings.teams_dir else "kbos"
            t["path"] = str(f)
            out[t["key"]] = t
    return out


def get(settings, key: str) -> dict:
    t = load(settings).get(key)
    if t is None:
        raise TeamError(f"no team '{key}' (kbos team list)")
    return t


def var_specs(team: dict) -> dict[str, dict]:
    """{name: {help, required}} from `vars:` (short form `name: help`; a help starting "optional" isn't required)."""
    out = {}
    for name, v in (team.get("vars") or {}).items():
        help_ = v.get("help", "") if isinstance(v, dict) else str(v or "")
        req = v.get("required", True) if isinstance(v, dict) else not help_.lower().startswith("optional")
        out[str(name)] = {"help": help_, "required": bool(req)}
    return out


class _Vars(dict):
    def __missing__(self, key):            # an optional var left out reads as nothing
        return ""


def _fill(text: str, vars_: dict) -> str:
    try:
        return str(text or "").format_map(_Vars(vars_))
    except (ValueError, IndexError):          # a stray brace in a brief: leave the text as written
        return str(text or "")


def _model(settings, value: str) -> str:
    """Seat model: "cheap" = [models] cheap (when set), "" / "default" = the run's own model, else "provider/model"."""
    v = str(value or "").strip()
    if v in ("", "default"):
        return ""
    if v == "cheap":
        return settings.models.cheap or ""
    return v if "/" in v else ""


def grant_ok(settings, allowed: list[str], name: str) -> bool:
    """May a seat be given tool `name` when its role allows `allowed`? Only within the role: the exact name, a family
    the role already has (`x_*`, "connectors", "plugins"), or one tool / one connector's `<name>_*` out of those."""
    if name in allowed:
        return True
    if name.endswith("*"):
        prefix = name[:-1]
        return (any(a.endswith("*") and prefix.startswith(a[:-1]) for a in allowed)
                or ("connectors" in allowed and _connector_prefix(settings, prefix)))
    if any(a.endswith("*") and name.startswith(a[:-1]) for a in allowed):
        return True
    if "connectors" in allowed and _connector_prefix(settings, name):
        return True
    if "plugins" in allowed:
        from ..tools.plugins import plugin_tools
        return name in {t.name for t in plugin_tools()}
    return False


def _connector_prefix(settings, name: str) -> bool:
    from ..connectors import all_connectors, tool_name
    return any(name.startswith(tool_name(c.name, "")) for c in all_connectors(settings))


def render(settings, team: dict, vars_: dict) -> tuple[dict, dict]:
    """Team + vars → (spec dict, crew_meta {label: {model, outputs}, "_review": {...}}). Raises on a missing var."""
    specs = var_specs(team)
    missing = [k for k, s in specs.items() if s["required"] and not str(vars_.get(k, "")).strip()]
    if missing:
        raise TeamError(f"team '{team['key']}' needs: {', '.join(missing)} (--var {missing[0]}=…)")
    seats = team.get("seats") or []
    if not seats:
        raise TeamError(f"team '{team['key']}' has no seats")
    cap = min(int(team.get("max_workers") or settings.teams.max_workers), settings.teams.max_workers)
    if len(seats) > cap:
        raise TeamError(f"team '{team['key']}' has {len(seats)} seats; the cap is {cap} ([teams] max_workers)")
    crew, meta, labels = [], {}, set()
    for i, s in enumerate(seats):
        label = re.sub(r"[^a-z0-9\-]+", "-", str(s.get("label") or f"seat-{i + 1}").lower()).strip("-") or f"seat-{i + 1}"
        role = str(s.get("role", "researcher")).lower()
        if role not in WORKER_ROLES:
            raise TeamError(f"seat '{label}': role is one of {', '.join(WORKER_ROLES)}")
        after = [a for a in (s.get("after") or []) if a in labels]
        crew.append({"label": label, "role": role, "brief": " ".join(_fill(s.get("brief", ""), vars_).split()),
                     "after": after, "specialist": str(s.get("specialist") or "").lstrip("@")})
        grants = [str(t) for t in (s.get("tools") or [])]
        if grants:
            from .personas import get_persona
            allowed = get_persona(None, role).allowed_tools
            bad = [t for t in grants if not grant_ok(settings, allowed, t)]
            if bad:
                raise TeamError(f"seat '{label}': a {role} can't use {', '.join(bad)} (a seat's tools only narrow what "
                                f"its role may use: {', '.join(allowed)})")
        shape = re.sub(r"[^a-z0-9\-]", "", str(s.get("shape") or "").lower())   # a task shape [routes] may own (M67)
        meta[label] = {"model": _model(settings, s.get("model", "")),
                       "outputs": [_fill(o, vars_) for o in (s.get("outputs") or [])], **({"tools": grants} if grants else {}),
                       **({"shape": shape} if shape else {})}
        labels.add(label)
    review = team.get("review") or {}
    meta["_review"] = {"model": _model(settings, review.get("model", "")),
                       "writer_model": _model(settings, review.get("writer_model", ""))}
    mission = " ".join(_fill(team.get("mission", team.get("name", "")), vars_).split())
    spec = {"title": f"{team.get('name', team['key'])}: {mission}"[:160], "objective": mission,
            "deliverable": team.get("deliverable", "report"), "done_when": _fill(team.get("done_when", ""), vars_),
            "questions": [w["brief"][:300] for w in crew][:4], "crew": crew,
            "constraints": [_fill(c, vars_) for c in (team.get("constraints") or [])],
            "rubrics": team.get("rubrics") or []}
    return spec, meta


def launch(svc, key: str, vars_: dict | None = None, *, provider: str | None = None, budget: int | None = None,
           origin: str = "you") -> dict:
    """Start a team run now. Returns the run."""
    from .scheduler import create_run
    team = get(svc.settings, key)
    vars_ = {k: str(v) for k, v in (vars_ or {}).items()}
    spec, meta = render(svc.settings, team, vars_)
    files = [o for label, m in meta.items() if label != "_review" for o in m["outputs"]]
    spec_md = render_spec(spec).rstrip() + f"\n\n{TEAM_MARK} {team['key']}\n"
    if files:
        spec_md += "\n## Deliverables\n" + "\n".join(f"- {f}" for f in files) + "\n"
    run = create_run(svc, goal=spec["title"], spec=spec_md, provider=provider, approved=True, kind="team",
                     budget_tokens=budget or team.get("budget_tokens"), crew_meta=meta,
                     max_workers=min(int(team.get("max_workers") or svc.settings.teams.max_workers),
                                     svc.settings.teams.max_workers))
    svc.events.emit(run["id"], "status", f"Team {team.get('name', key)} launched by {origin}: {len(spec['crew'])} seat(s)",
                    data={"team": key, "vars": vars_, "origin": origin})
    return run


def team_of(run: dict) -> str:
    m = re.search(rf"^{re.escape(TEAM_MARK)}\s*(\S+)", run.get("spec") or "", re.M)
    return m.group(1) if m else ""


def active_run(svc, key: str) -> dict | None:
    from ..storage import row
    return row(svc.db.conn.execute(
        f"SELECT * FROM runs WHERE kind='team' AND spec LIKE ? AND status NOT IN ({','.join('?' * len(TERMINAL))}) "
        "ORDER BY created_at DESC LIMIT 1", (f"%{TEAM_MARK} {key}\n%", *TERMINAL)).fetchone())


def new_team(settings, key: str, base: str | None = None) -> Path:
    """Copy a team (or a blank one) into data/teams/<key>.yaml for you to edit."""
    key = re.sub(r"[^a-z0-9\-]+", "-", key.lower()).strip("-")
    if not key:
        raise TeamError("give the team a key, e.g. my-seo-team")
    dest = settings.teams_dir / f"{key}.yaml"
    if dest.exists():
        raise TeamError(f"{dest} already exists")
    dest.parent.mkdir(parents=True, exist_ok=True)
    if base:
        src = Path(get(settings, base)["path"]).read_text(encoding="utf-8")
        src = re.sub(r"^key:.*$", f"key: {key}", src, count=1, flags=re.M)
    else:
        src = (f"key: {key}\nname: {key.replace('-', ' ').title()}\nmission: \"{{topic}}\"\nvars:\n  topic: what this run is about\n"
               "done_when: every seat's files are written and the report sums them up\nconstraints:\n  - Cite your sources.\n"
               "seats:\n  - label: research\n    role: researcher\n    model: cheap\n    brief: Find what matters about {topic}.\n"
               "    outputs: [research.md]\n")
    dest.write_text(src, encoding="utf-8")
    return dest


def team_from_run(svc, key: str, run_id: str) -> Path:
    """Turn a finished run's crew into a team you can run again (the "skill creator"): its roles, specialists, briefs,
    models and files become seats; the run's goal becomes the mission. Saved to data/teams/<key>.yaml for you to edit."""
    from ..storage import rows
    from .scheduler import get_run
    from .schemas import parse_spec
    run = get_run(svc, run_id)
    if not run:
        raise TeamError(f"no run {run_id}")
    tasks = rows(svc.db.conn.execute("SELECT role, input, depends_on, id FROM tasks WHERE run_id=? AND role IN "
                                     "('researcher','coder','analyst') ORDER BY created_at", (run_id,)).fetchall())
    if not tasks:
        raise TeamError(f"{run_id} has no worker crew to copy (councils and loops aren't teams)")
    labels, seats = {}, []
    for i, t in enumerate(tasks):
        inp = json.loads(t["input"] or "{}")
        if str(inp.get("question", "")).startswith("Repair research"):
            continue
        label = re.sub(r"[^a-z0-9\-]+", "-", str(inp.get("label") or f"seat-{i + 1}").lower()).strip("-")
        labels[t["id"]] = label
        seat = {"label": label, "role": t["role"], "brief": str(inp.get("question", ""))[:600]}
        for k in ("specialist", "model", "shape"):
            if inp.get(k):
                seat[k] = inp[k]
        if inp.get("outputs"):
            seat["outputs"] = inp["outputs"]
        after = [labels[d] for d in json.loads(t["depends_on"] or "[]") if d in labels]
        if after:
            seat["after"] = after
        seats.append(seat)
    spec = parse_spec(run.get("spec") or "")
    team = {"key": key, "name": key.replace("-", " ").title(), "description": f"Made from run {run_id}: {run['goal'][:120]}",
            "mission": (spec.get("objective") or run["goal"]).splitlines()[0][:300],
            "done_when": spec.get("done_when") or "every seat's files are written and the report sums them up",
            "constraints": spec.get("constraints") or [], "budget_tokens": run.get("budget_tokens") or 150000,
            "seats": seats}
    key = re.sub(r"[^a-z0-9\-]+", "-", key.lower()).strip("-")
    dest = svc.settings.teams_dir / f"{key}.yaml"
    if dest.exists():
        raise TeamError(f"{dest} already exists")
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(f"# Made from run {run_id}. The mission has no {{vars}} yet: put {{topic}} where it should change.\n"
                    + yaml.safe_dump(team, sort_keys=False, allow_unicode=True), encoding="utf-8")
    return dest


# ---------------- schedules ----------------

def _sched_path(settings) -> Path:
    return settings.teams_dir / "schedules.json"


def schedules(settings) -> dict[str, dict]:
    p = _sched_path(settings)
    try:
        return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}
    except ValueError:
        return {}


def _save(settings, data: dict) -> None:
    p = _sched_path(settings)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=2), encoding="utf-8")
    tmp.replace(p)


def parse_when(when: str) -> tuple[str, int, int]:
    m = WHEN.match(str(when or "").strip().lower())
    if not m or int(m["h"]) > 23 or int(m["m"]) > 59:
        raise TeamError('a schedule looks like "mon 08:00", "daily 07:30", "weekdays 09:00" or "1st 09:00"')
    day = m["day"]
    if day[0].isdigit() and not 1 <= int(re.sub(r"\D", "", day)) <= 28:
        raise TeamError("a day of the month is 1-28 (so it happens every month)")
    return day, int(m["h"]), int(m["m"])


def last_slot(when: str, at: datetime) -> datetime:
    """The most recent time at or before `at` that this schedule names (local time)."""
    day, h, m = parse_when(when)
    t = at.replace(hour=h, minute=m, second=0, microsecond=0)
    for back in range(0, 62):
        c = t - timedelta(days=back)
        if c > at:
            continue
        if (day == "daily" or (day == "weekdays" and c.weekday() < 5) or (day in DAYS and c.weekday() == DAYS[day])
                or (day[0].isdigit() and c.day == int(re.sub(r"\D", "", day)))):
            return c
    return t - timedelta(days=62)


def set_schedule(settings, key: str, when: str | None, vars_: dict | None = None, *, at: datetime | None = None) -> dict:
    """Schedule a team (when=None removes it). A new schedule starts counting from now, so it never fires at once."""
    get(settings, key)
    data = schedules(settings)
    if when is None:
        data.pop(key, None)
        _save(settings, data)
        return {}
    parse_when(when)
    team = get(settings, key)
    render(settings, team, {k: str(v) for k, v in (vars_ or {}).items()})   # missing vars fail now, not at 08:00 Monday
    data[key] = {"when": when.strip().lower(), "vars": vars_ or {}, "enabled": True,
                 "last_run": (at or datetime.now()).isoformat(timespec="seconds"), "last_run_id": ""}
    _save(settings, data)
    return data[key]


def tick(svc, at: datetime | None = None) -> list[dict]:
    """Launch every team whose scheduled time has come since its last run. Returns what happened, one item per team."""
    at = at or datetime.now()
    if not svc.settings.teams.schedules:
        return []
    data, out = schedules(svc.settings), []
    for key, s in data.items():
        if not s.get("enabled", True):
            continue
        try:
            slot = last_slot(s["when"], at)
        except TeamError:
            continue
        if datetime.fromisoformat(s.get("last_run") or "1970-01-01T00:00:00") >= slot:
            continue
        s["last_run"] = at.isoformat(timespec="seconds")          # recorded first: a crash never fires it twice
        from ..budget import over
        from ..storage import activity
        if why := over(svc):
            activity(svc.db.conn, "status", f"Scheduled team {key} skipped: {why}", {"team": key})
            out.append({"team": key, "skipped": why})
        elif (busy := active_run(svc, key)) is not None:
            activity(svc.db.conn, "status", f"Scheduled team {key} skipped: its last run {busy['id']} is still going",
                     {"team": key})
            out.append({"team": key, "skipped": f"still running {busy['id']}"})
        else:
            try:
                run = launch(svc, key, s.get("vars") or {}, origin=f"schedule ({s['when']})")
                s["last_run_id"] = run["id"]
                out.append({"team": key, "run_id": run["id"]})
            except TeamError as exc:
                activity(svc.db.conn, "status", f"Scheduled team {key} couldn't start: {exc}", {"team": key})
                out.append({"team": key, "skipped": str(exc)})
        _save(svc.settings, data)
    return out


async def team_loop(svc, interval: float = 60) -> None:
    """Started by `kbos up` (embedded mode): once a minute, the team schedules and the Agent Daily Log's clock."""
    from ..memory.reports import daily_log
    await asyncio.sleep(30)
    while True:
        if schedules(svc.settings):
            try:
                await asyncio.to_thread(tick, svc)
            except Exception as exc:  # noqa: BLE001 - one bad pass must not stop the loop
                log.warning("team schedule pass failed: %s", exc)
        try:
            await asyncio.to_thread(daily_log.tick, svc)
        except Exception as exc:  # noqa: BLE001
            log.warning("daily log failed: %s", exc)
        await asyncio.sleep(interval)


def summary(settings, team: dict) -> dict:
    """What the dashboard and `kbos team list` show."""
    sched = schedules(settings).get(team["key"])
    return {"key": team["key"], "name": team.get("name", team["key"]), "description": team.get("description", ""),
            "source": team["source"], "vars": var_specs(team), "budget_tokens": team.get("budget_tokens"),
            "seats": [{"label": s.get("label"), "role": s.get("role", "researcher"), "specialist": s.get("specialist", ""),
                       "model": s.get("model", ""), "outputs": s.get("outputs") or []} for s in team.get("seats") or []],
            "review": team.get("review") or {}, "schedule": sched}


# ---------------- the Station view (M28) ----------------
# StarNet's idea in KBOS terms: each seat is a room, each `after` is a hallway (a handoff), and the tools placed in a
# room are that seat's grants. Editing the picture edits the team; it's saved as YOUR copy in data/teams/.

def _label(s: dict, i: int) -> str:
    return re.sub(r"[^a-z0-9\-]+", "-", str(s.get("label") or f"seat-{i + 1}").lower()).strip("-") or f"seat-{i + 1}"


def shelf(svc) -> dict[str, list[str]]:
    """What each worker role may use: its own tools by name, plus one `<connector>_*` family per usable connector."""
    from ..connectors import all_connectors, blocked, tool_name
    from .personas import get_persona
    reg = svc.tools
    reg.refresh_connectors()
    families = [tool_name(c.name, "") + "*" for c in all_connectors(svc.settings) if not blocked(svc.settings, c)]
    out = {}
    for role in WORKER_ROLES:
        allowed = get_persona(None, role).allowed_tools
        names = [n for n in reg.tools if reg._allows(n, allowed) and not getattr(reg.tools[n], "connector", None)]
        out[role] = sorted(dict.fromkeys([*names, *[f for f in families if grant_ok(svc.settings, allowed, f)]]))
    return out


def station(svc, key: str) -> dict:
    team = get(svc.settings, key)
    pos = (team.get("station") or {}).get("rooms") or {}
    rooms = []
    for i, s in enumerate(team.get("seats") or []):
        label = _label(s, i)
        rooms.append({"label": label, "role": str(s.get("role", "researcher")).lower(),
                      "specialist": str(s.get("specialist") or ""), "model": str(s.get("model") or ""),
                      "brief": " ".join(str(s.get("brief") or "").split())[:240], "outputs": s.get("outputs") or [],
                      "after": [str(a) for a in s.get("after") or []], "tools": [str(t) for t in s.get("tools") or []],
                      "x": (pos.get(label) or {}).get("x"), "y": (pos.get(label) or {}).get("y")})
    run = active_run(svc, key)
    if run:                                          # live: each room lights up with its seat's task status
        live = {}
        for t in svc.db.conn.execute("SELECT status, input FROM tasks WHERE run_id=? ORDER BY created_at", (run["id"],)):
            lbl = json.loads(t["input"] or "{}").get("label")
            if lbl:
                live[lbl] = t["status"]
        for r in rooms:
            r["status"] = live.get(r["label"], "")
    return {"key": key, "name": team.get("name", key), "source": team["source"], "rooms": rooms,
            "shelf": shelf(svc), "run": {"id": run["id"], "status": run["status"]} if run else None}


def _order(rooms: dict[str, dict]) -> list[str]:
    """Labels in hallway order (every room after the ones it waits for); a loop of hallways is refused."""
    done: list[str] = []
    state: dict[str, int] = {}

    def visit(label: str, path: list[str]) -> None:
        if state.get(label) == 2:
            return
        if state.get(label) == 1:
            raise TeamError("hallways can't go in a circle: " + " → ".join([*path[path.index(label):], label]))
        state[label] = 1
        for a in rooms[label]["after"]:
            visit(a, [*path, label])
        state[label] = 2
        done.append(label)

    for label in rooms:
        visit(label, [])
    return done


def save_station(svc, key: str, rooms: list[dict]) -> dict:
    """Save hallways, tool grants and room positions. Rooms are the team's existing seats (no adding or removing here).
    A shipped team is copied to data/teams/<key>.yaml first; factory/ is never written."""
    settings = svc.settings
    team = get(settings, key)
    seats = {_label(s, i): dict(s) for i, s in enumerate(team.get("seats") or [])}
    edits = {str(r.get("label")): r for r in rooms}
    unknown = [lbl for lbl in edits if lbl not in seats]
    if unknown:
        raise TeamError(f"no seat {', '.join(unknown)} in {key} (the Station edits existing seats)")
    pos, state = {}, {}
    for label, seat in seats.items():
        e = edits.get(label, {})
        after = [str(a) for a in (e.get("after", seat.get("after")) or [])]
        bad = [a for a in after if a not in seats or a == label]
        if bad:
            raise TeamError(f"room '{label}': a hallway must lead from another room ({', '.join(bad)} isn't one)")
        tools = [str(t) for t in (e.get("tools", seat.get("tools")) or [])]
        seat["label"] = label
        seat.pop("after", None)
        seat.pop("tools", None)
        if after:
            seat["after"] = list(dict.fromkeys(after))
        if tools:
            seat["tools"] = list(dict.fromkeys(tools))
        state[label] = {"after": seat.get("after", [])}
        if isinstance(e.get("x"), (int, float)) and isinstance(e.get("y"), (int, float)):
            pos[label] = {"x": round(float(e["x"])), "y": round(float(e["y"]))}
        elif label in ((team.get("station") or {}).get("rooms") or {}):
            pos[label] = team["station"]["rooms"][label]
    order = _order(state)
    data = {k: v for k, v in team.items() if k not in ("source", "path", "seats", "station")}
    data["seats"] = [seats[lbl] for lbl in order]
    if pos:
        data["station"] = {"rooms": pos}
    render(settings, data, {k: "x" for k in var_specs(data)})        # same rules as a launch: roles, cap, tool grants
    dest = settings.teams_dir / f"{key}.yaml"
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(".tmp")
    tmp.write_text(f"# Edited in the Station view. Shipped copy: {'factory/config/teams/' + key + '.yaml' if team['source'] == 'kbos' else 'none'}\n"
                   + yaml.safe_dump(data, sort_keys=False, allow_unicode=True), encoding="utf-8")
    tmp.replace(dest)
    return station(svc, key)
