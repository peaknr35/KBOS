"""The observer's background half (M67): `observer_loop` runs inside `kbos up` next to the proactive loop.

Each cycle, for every session the hook has seen recently: read the new turns (the transcript by offset, or the last
prompt the hook saw), embed the prompts with the local embedder, keep an exponentially weighted topic centroid, and
look for two triggers:
- drift: the new prompt is far from the session's topic (a new subject: worth a look elsewhere in your memory);
- stall: the last few prompts are nearly the same (going in circles), unless the prompt reads like a correction of the
  agent ("no, I meant…"): a person insisting on an unmet requirement is not stuck and must not be derailed.

On a trigger it gathers candidates from a read-only connection, insists on at least one from outside the session's
project (the useful outside structure), types each offer (Past fix, Analogous, Contradicts, Tangent) with a one-line
reason, and writes the offer file atomically. It never writes the knowledge store. Each cycle logs a liveness canary."""

from __future__ import annotations

import asyncio
import json
import logging
import re
import time
from pathlib import Path

import numpy as np

from . import KILL, log, read_json, safe_id, write_json

logger = logging.getLogger("kbos.observer")
CORRECTION = re.compile(r"\b(no,? i meant|that'?s not what i|i (already )?said|i asked (you )?to|still (not|doesn'?t|isn'?t)|"
                        r"you (didn'?t|did not|keep)|again:|once more|please just|do what i)\b", re.I)
ALPHA = 0.3                    # weight of the newest prompt in the topic centroid
SEEN_MAX = 30                  # offered ids kept per session so the same note isn't offered twice


def cos(a, b) -> float:
    na, nb = float(np.linalg.norm(a)), float(np.linalg.norm(b))
    return float(np.dot(a, b) / (na * nb)) if na and nb else 0.0


def triggers(state: dict, vec, prompt: str, cfg) -> tuple[str, str]:
    """Update the session state with one embedded prompt; return (trigger, why) or ("", reason it stayed quiet)."""
    vec = np.asarray(vec, dtype=np.float32)
    centroid = np.asarray(state["centroid"], dtype=np.float32) if state.get("centroid") else None
    recent = [np.asarray(v, dtype=np.float32) for v in state.get("recent", [])][-(cfg.stall_turns - 1):] + [vec]
    state["turns"] = int(state.get("turns", 0)) + 1
    trigger, why = "", ""
    if centroid is not None and state["turns"] > 2 and cos(vec, centroid) < cfg.drift:
        trigger, why = "drift", "new subtopic"
    elif len(recent) >= cfg.stall_turns and all(cos(a, b) >= cfg.stall for i, a in enumerate(recent) for b in recent[i + 1:]):
        if CORRECTION.search(prompt or ""):
            trigger, why = "", "guarded: a correction, not a stall"
        else:
            trigger, why = "stall", f"{cfg.stall_turns} near-identical prompts"
    state["centroid"] = (vec if centroid is None else (1 - ALPHA) * centroid + ALPHA * vec).tolist()
    state["recent"] = [v.tolist() for v in recent[-cfg.stall_turns:]]
    if trigger and state["turns"] - int(state.get("last_trigger", -999)) < cfg.cooldown_turns:
        return "", "cooldown"
    if trigger:
        state["last_trigger"] = state["turns"]
    return trigger, why


def candidates(ro, embedder, query: str, scope: str) -> list[dict]:
    """Memories near the prompt, best first, from a read-only connection: semantic when vectors exist, else words."""
    from ..providers.embeddings import nearest
    hits = nearest(ro, embedder, query, "memory_embeddings", "memory_id", k=40) if embedder else []
    sims = dict(hits)
    if not hits:                                    # keyword fallback (no embedder or no stored vectors)
        words = " OR ".join(w for w in re.findall(r"[A-Za-z]{4,}", query)[:8])
        if words:
            try:
                sims = {r[0]: 0.5 for r in ro.execute("SELECT id FROM memories_fts WHERE memories_fts MATCH ? LIMIT 40",
                                                      (words,))}
            except Exception:  # noqa: BLE001 - FTS syntax from odd input: nothing found
                sims = {}
    if not sims:
        return []
    ids = list(sims)
    rows = ro.execute(f"SELECT id, kind, content, scope, COALESCE(subject,'') FROM memories WHERE status='active' "
                      f"AND id IN ({','.join('?' * len(ids))})", ids).fetchall()
    out = [{"id": r[0], "kind": r[1], "content": r[2], "scope": r[3], "subject": r[4], "sim": sims[r[0]],
            "inside": r[3] == scope} for r in rows]
    return sorted(out, key=lambda c: -c["sim"])


def offers(cands: list[dict], trigger: str, prompt: str, seen: list[str], floor: float) -> list[dict]:
    """Up to four typed offers. Nothing unless at least one comes from outside the session's own scope."""
    from ..memory.metamemory.admission import polarity
    fresh = [c for c in cands if c["id"] not in seen and c["sim"] >= floor * 0.8]
    outside = [c for c in fresh if not c["inside"]]
    if not outside:
        return []
    out, used = [], set()

    def add(kind: str, c: dict, why: str) -> None:
        if c["id"] not in used and len(out) < 4:
            out.append({"type": kind, "id": c["id"], "reason": why[:90], "sim": round(c["sim"], 2)})
            used.add(c["id"])
    for c in fresh:
        if c["inside"] and c["kind"] == "decision" and polarity(c["content"]) != polarity(prompt):
            add("Contradicts", c, "an earlier decision says otherwise")
            break
    if trigger == "stall":
        for c in fresh:
            if c["inside"] and c["kind"] in ("note", "fact", "lesson") and c["subject"] != "counterfactual":
                add("Past fix", c, "something kept here matches what keeps coming back")
                break
    add("Analogous", outside[0], f"same shape, from {outside[0]['scope']}")
    if len(outside) > 1:
        add("Tangent", outside[-1], f"a looser link worth testing ({outside[-1]['scope']})")
    return out


def _new_prompts(active: dict, state: dict) -> list[str]:
    """User prompts since the last cycle: from the transcript by byte offset, else the hook's last prompt."""
    path = Path(active.get("transcript_path") or "")
    if path.is_file():
        out, offset = [], int(state.get("offset", 0))
        with path.open("rb") as f:
            f.seek(offset)
            for raw in f:
                if not raw.endswith(b"\n"):
                    break                           # a line still being written: read it next cycle
                offset += len(raw)
                try:
                    msg = (json.loads(raw) or {}).get("message") or {}
                except ValueError:
                    continue
                if msg.get("role") != "user":
                    continue
                content = msg.get("content")
                text = content if isinstance(content, str) else " ".join(
                    p.get("text", "") for p in content or [] if isinstance(p, dict) and p.get("type") == "text")
                if text.strip() and not text.lstrip().startswith("<"):    # skip harness blocks and tool results
                    out.append(text.strip()[:2000])
        state["offset"] = offset
        return out
    if int(active.get("turn", 0)) > int(state.get("hook_turn", 0)) and active.get("last_prompt"):
        state["hook_turn"] = int(active["turn"])
        return [active["last_prompt"]]
    return []


def cycle(svc, ro=None) -> dict:
    """One pass over the active sessions. Returns counts for the canary."""
    cfg, folder = svc.settings.observer, svc.settings.observer_dir
    if (folder / KILL).exists():
        return {"killed": True}
    sessions = prepared = 0
    cutoff = time.time() - cfg.idle_minutes * 60
    embedder = svc.embedder if getattr(svc.embedder, "available", False) else None
    for active_path in sorted((folder / "active").glob("*.json")) if (folder / "active").is_dir() else []:
        active = read_json(active_path)
        if float(active.get("updated", 0)) < cutoff:
            continue
        sessions += 1
        sid = safe_id(active.get("session_id") or active_path.stem)
        state_path = folder / "state" / f"{sid}.json"
        state = read_json(state_path)
        prompts = _new_prompts(active, state)
        if prompts and embedder:
            vecs = embedder.embed(prompts)
            for prompt, vec in zip(prompts, vecs, strict=False):
                trigger, why = triggers(state, vec, prompt, cfg)
                if why.startswith("guarded"):
                    log(folder, {"type": "guarded", "session": sid, "prompt": prompt[:200]})
                if not trigger:
                    continue
                from ..session_brief import project_scope
                conn = ro if ro is not None else svc.db.conn
                scope = project_scope(conn, Path(active.get("cwd") or "."))
                found = offers(candidates(conn, embedder, prompt, scope), trigger, prompt, state.get("seen", []), cfg.floor)
                if not found:
                    log(folder, {"type": "no_offer", "session": sid, "trigger": trigger, "why": "nothing from outside the scope"})
                    continue
                oid = f"{sid[:8]}-{int(time.time() * 1000)}"
                conf = round(sum(o["sim"] for o in found) / len(found), 2)
                write_json(folder / "offer_cache" / f"{sid}.json",
                           {"id": oid, "trigger": trigger, "why": why, "offers": found, "confidence": conf,
                            "made_turn": int(active.get("turn", 0)), "made_at": time.time()})
                state["seen"] = (state.get("seen", []) + [o["id"] for o in found])[-SEEN_MAX:]
                log(folder, {"type": "offer_ready", "id": oid, "session": sid, "trigger": trigger, "confidence": conf,
                             "offers": found})
                prepared += 1
        write_json(state_path, state)
    return {"sessions": sessions, "prepared": prepared, "embedder": bool(embedder)}


def _read_only(svc):
    """A separate read-only connection: the observer cannot write the knowledge store even by mistake."""
    import sqlite3
    db = svc.settings.db_path
    try:
        with open(db, "rb") as f:
            if f.read(16) != b"SQLite format 3\x00":
                return None                         # encrypted: fall back to the service connection, reads only
        return sqlite3.connect(f"file:{db.as_posix()}?mode=ro", uri=True, timeout=2, check_same_thread=False)
    except OSError:
        return None


async def observer_loop(svc) -> None:
    await asyncio.sleep(30)
    ro = None
    while True:
        try:
            cfg = svc.settings.observer
            if cfg.on and not (svc.settings.observer_dir / KILL).exists():
                ro = ro or _read_only(svc)
                counts = await asyncio.to_thread(cycle, svc, ro)
                log(svc.settings.observer_dir, {"type": "canary", **counts})
        except Exception:  # noqa: BLE001 - the observer must never take the server down
            logger.debug("observer cycle failed", exc_info=True)
        await asyncio.sleep(max(2, svc.settings.observer.interval_s))
