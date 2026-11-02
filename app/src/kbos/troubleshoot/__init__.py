"""Guided troubleshooting (M58): a playbook rules causes in and out from checks, and names a cause only when the
evidence leaves exactly one.

A playbook is data (YAML): checks to make, each answer of which supports or rules out causes, with a cost (how much
effort the check takes); and the possible causes, each with the check that confirms it and the fixes to try. The model
never picks the cause: the playbook plus the readings do.

    assess()      each cause: confirmed / ruled out (with the reading that ruled it out) / unchecked
    next_check()  the cheapest unanswered check that still separates the causes left
    verdict()     "cause" only when exactly one cause is left and its confirming check holds; otherwise the one check
                  that would settle it ("need_check"), "contradiction" when readings disagree (stop and look again),
                  or "no_cause" when every known cause is ruled out (a person takes it from there)

A fix is never called proven: it's a fix to try, with the check that shows it worked. A person can save a confirmed
outcome as an approved answer (knowledge/approved.py). Playbooks live in data/playbooks/ (yours) and
factory/templates/troubleshooting/ (the template and a made-up demo).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import yaml

from ..knowledge.search import key_terms


class PlaybookError(ValueError):
    pass


@dataclass
class Playbook:
    id: str
    title: str
    aliases: list[str]
    questions: dict[str, dict]          # id -> {text, cost, answers: {key: {label, supports[], rules_out[]}}}
    causes: dict[str, dict]             # id -> {label, confirm: {question, answer}, fixes: [{kind, action, check}]}
    path: str = ""
    problems: list[str] = field(default_factory=list)


def load(path: str | Path) -> Playbook:
    p = Path(path)
    try:
        d = yaml.safe_load(p.read_text(encoding="utf-8")) or {}
    except yaml.YAMLError as exc:
        raise PlaybookError(f"{p.name}: not valid YAML ({exc})") from exc
    for q in d.get("checks") or []:            # YAML reads yes / no / on / off as true / false: keep the words
        if isinstance(q, dict) and isinstance(q.get("answers"), dict):
            q["answers"] = {_word(k): v for k, v in q["answers"].items()}
    for c in d.get("causes") or []:
        if isinstance(c, dict) and isinstance(c.get("confirm"), dict) and "answer" in c["confirm"]:
            c["confirm"]["answer"] = _word(c["confirm"]["answer"])
    pb = Playbook(id=str(d.get("id") or p.stem), title=str(d.get("title") or p.stem), aliases=[str(a) for a in d.get("aliases") or []],
                  questions={str(q["id"]): q for q in d.get("checks") or [] if isinstance(q, dict) and q.get("id")},
                  causes={str(c["id"]): c for c in d.get("causes") or [] if isinstance(c, dict) and c.get("id")}, path=str(p))
    pb.problems = validate(pb)
    return pb


def _word(v) -> str:
    return "yes" if v is True else "no" if v is False else str(v)


def validate(pb: Playbook) -> list[str]:
    """Every reference resolves, every cause can be confirmed, and every cause can be told apart from the others."""
    out = []
    if not pb.questions:
        out.append("no checks")
    if not pb.causes:
        out.append("no causes")
    reached: set[str] = set()
    for qid, q in pb.questions.items():
        if not q.get("text"):
            out.append(f"check {qid}: no text")
        if not isinstance(q.get("cost", 1), (int, float)):
            out.append(f"check {qid}: cost is not a number")
        answers = q.get("answers") or {}
        if len(answers) < 2:
            out.append(f"check {qid}: needs at least two answers")
        for key, a in answers.items():
            for stray in set(a or {}) - {"label", "supports", "rules_out"}:
                out.append(f"check {qid} answer {key}: unexpected field '{stray}' (a comma in an unquoted text? put it in quotes)")
            for ref in (a or {}).get("supports", []) + (a or {}).get("rules_out", []):
                if ref not in pb.causes:
                    out.append(f"check {qid} answer {key}: unknown cause '{ref}'")
                reached.add(ref)
    for cid, c in pb.causes.items():
        conf = c.get("confirm") or {}
        q = pb.questions.get(conf.get("question", ""))
        if q is None:
            out.append(f"cause {cid}: its confirming check '{conf.get('question')}' doesn't exist")
        elif conf.get("answer") not in (q.get("answers") or {}):
            out.append(f"cause {cid}: '{conf.get('answer')}' isn't an answer of check {conf.get('question')}")
        else:
            reached.add(cid)
        if not c.get("fixes"):
            out.append(f"cause {cid}: no fixes")
        for f in c.get("fixes") or []:
            for stray in set(f or {}) - {"kind", "action", "check"}:
                out.append(f"cause {cid}: a fix has an unexpected field '{stray}' (a comma in an unquoted text? put it in quotes)")
    for cid in pb.causes:
        if cid not in reached:
            out.append(f"cause {cid}: no check mentions it")
    return out


def _answer(pb: Playbook, qid: str, key: str) -> dict:
    return ((pb.questions.get(qid) or {}).get("answers") or {}).get(key) or {}


def assess(pb: Playbook, readings: dict[str, str]) -> dict[str, dict]:
    """Each cause: state confirmed / ruled_out / unchecked, with the readings that decided it."""
    state = {cid: {"state": "unchecked", "for": [], "against": []} for cid in pb.causes}
    for qid, key in readings.items():
        a = _answer(pb, qid, key)
        label = f"{(pb.questions.get(qid) or {}).get('text', qid)} → {a.get('label', key)}"
        for cid in a.get("supports", []):
            if cid in state:
                state[cid]["for"].append(label)
        for cid in a.get("rules_out", []):
            if cid in state:
                state[cid]["against"].append(label)
    for cid, c in pb.causes.items():
        conf = c.get("confirm") or {}
        got = readings.get(conf.get("question", ""))
        if got is not None and got != conf.get("answer"):
            label = f"{pb.questions[conf['question']].get('text')} → {_answer(pb, conf['question'], got).get('label', got)}"
            if label not in state[cid]["against"]:
                state[cid]["against"].append(label)
        confirmed = got is not None and got == conf.get("answer")
        if state[cid]["against"] and confirmed:
            state[cid]["state"] = "contradiction"
        elif state[cid]["against"]:
            state[cid]["state"] = "ruled_out"
        elif confirmed:
            state[cid]["state"] = "confirmed"
    return state


def next_check(pb: Playbook, readings: dict[str, str], state: dict[str, dict] | None = None) -> str | None:
    """The cheapest unanswered check that can still change something: rule out or confirm a cause still in play.
    Ties: the one that touches more of the causes left."""
    state = state or assess(pb, readings)
    left = {cid for cid, s in state.items() if s["state"] in ("unchecked", "confirmed")}
    best = None
    for qid, q in pb.questions.items():
        if qid in readings:
            continue
        touched = set()
        for a in (q.get("answers") or {}).values():
            touched |= (set((a or {}).get("rules_out", [])) | set((a or {}).get("supports", []))) & left
        touched |= {cid for cid in left if (pb.causes[cid].get("confirm") or {}).get("question") == qid}
        if not touched:
            continue
        rank = (float(q.get("cost", 1)), -len(touched), qid)
        if best is None or rank < best[0]:
            best = (rank, qid)
    return best[1] if best else None


def verdict(pb: Playbook, readings: dict[str, str]) -> dict:
    state = assess(pb, readings)
    clash = [cid for cid, s in state.items() if s["state"] == "contradiction"]
    confirmed = [cid for cid, s in state.items() if s["state"] == "confirmed"]
    left = [cid for cid, s in state.items() if s["state"] in ("unchecked", "confirmed")]
    ruled_out = {cid: s["against"] for cid, s in state.items() if s["state"] == "ruled_out"}
    out = {"playbook": pb.id, "state": state, "ruled_out": ruled_out, "left": left, "cause": None, "fixes": [], "next": None}
    if clash:
        return {**out, "status": "contradiction", "why": f"readings disagree about: {', '.join(pb.causes[c]['label'] for c in clash)}. "
                                                        "Check them again before going further."}
    if len(confirmed) > 1:
        q = next_check(pb, readings, state)
        return {**out, "status": "need_check", "next": q,
                "why": f"more than one cause is confirmed ({', '.join(pb.causes[c]['label'] for c in confirmed)}): no single cause named yet"}
    if not left:
        return {**out, "status": "no_cause", "why": "every cause in this playbook is ruled out: a person should take it from here"}
    if len(left) == 1 and confirmed == left:
        c = pb.causes[left[0]]
        return {**out, "status": "cause", "cause": left[0], "fixes": c.get("fixes") or [],
                "why": f"the only cause left, and its confirming check holds: {c['label']}"}
    if len(left) == 1:
        conf = pb.causes[left[0]].get("confirm") or {}
        return {**out, "status": "need_check", "next": conf.get("question"),
                "why": f"only {pb.causes[left[0]]['label']} is left; this check confirms it"}
    return {**out, "status": "need_check", "next": next_check(pb, readings, state),
            "why": f"{len(left)} causes are still possible"}


def render(pb: Playbook, v: dict) -> str:
    """The verdict in plain words: what's ruled out and why, then the cause and fixes to try, or the next check."""
    lines = [f"{pb.title}"]
    for cid, why in v["ruled_out"].items():
        lines.append(f"  ruled out: {pb.causes[cid]['label']} ({why[0]})")
    if v["status"] == "cause":
        lines.append(f"  cause: {pb.causes[v['cause']]['label']} ({v['why']})")
        for f in v["fixes"]:
            lines.append(f"  fix to try ({f.get('kind', 'now')}): {f.get('action', '')}" + (f" — check: {f['check']}" if f.get("check") else ""))
        lines.append("  Not proven until the check shows it worked.")
    elif v["status"] == "need_check" and v["next"]:
        q = pb.questions[v["next"]]
        opts = " / ".join(f"{k} = {a.get('label', k)}" for k, a in (q.get("answers") or {}).items())
        lines.append(f"  next check: {q['text']} ({opts})")
        lines.append(f"  why: {v['why']}")
    else:
        lines.append(f"  {v['why']}")
    return "\n".join(lines)


def folders(settings) -> list[Path]:
    from ..paths import TROUBLESHOOT_TEMPLATES
    return [settings.playbooks_dir, TROUBLESHOOT_TEMPLATES]


def available(settings) -> dict[str, Playbook]:
    """Your playbooks (data/playbooks/) and the shipped demo; yours win on the same id. The template is skipped."""
    out: dict[str, Playbook] = {}
    for folder in reversed(folders(settings)):
        if not folder.is_dir():
            continue
        for f in sorted(folder.glob("*.yaml")):
            if f.stem.startswith("_"):
                continue
            try:
                pb = load(f)
            except PlaybookError:
                continue
            out[pb.id] = pb
    return out


def find(settings, name: str) -> Playbook:
    pbs = available(settings)
    if name in pbs:
        return pbs[name]
    p = Path(name)
    if p.is_file():
        return load(p)
    raise PlaybookError(f"no playbook '{name}' (kbos troubleshoot --list)")


def match(settings, question: str) -> Playbook | None:
    """A playbook whose title or aliases share most key terms with the question (for a hint in chat)."""
    q = set(key_terms(question))
    if not q:
        return None
    best = (0.0, None)
    for pb in available(settings).values():
        for phrase in [pb.title, *pb.aliases]:
            t = set(key_terms(phrase))
            if t and len(q & t) / len(t) >= 0.75 and len(q & t) / len(t) > best[0]:
                best = (len(q & t) / len(t), pb)
    return best[1]
