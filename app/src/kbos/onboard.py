"""The setup interview (M55): KBOS configures itself from the owner's answers, not from random defaults.

Data, not a script (idea from hermes-agent's onboarding): `STEPS` lists each question, what it fills and when it
applies; `facts()` reads what the machine can tell so it is never asked; answers live in data/setup/answers.yaml
(resumable, editable, the same format an installer fills from call notes); `plan_changes()` turns answers into
settings changes shown before anything is written; `apply()` edits settings.toml keeping every comment;
`seed_proof()` starts the proof folder (data/next-yes/) with the baseline and the owner's own acceptance questions;
`acceptance()` runs those questions live and `save_acceptance()` records the score as a measured claim.
No input() or print() here: cli/install.py asks, this decides.
"""

from __future__ import annotations

import json
import os
import platform
import re
import shutil
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import date, datetime
from pathlib import Path
from typing import Any

import yaml

from .pitch import seed

CLOUD = ("anthropic", "openai", "gemini", "kimi", "grok")
YES = ("y", "yes", "true", "1", "ja", "si", "oui")


def _yes(v: Any) -> bool:
    return str(v).strip().lower() in YES


def _list(v: Any) -> list[str]:
    if isinstance(v, list):
        return [str(x).strip() for x in v if str(x).strip()]
    return [x.strip() for x in re.split(r"[,;\n]", str(v or "")) if x.strip()]


# ---------------- what the machine can tell (never asked) ----------------

def suggest_model(ram_gb: float, pulled: list[str]) -> str:
    """A local model this machine can run: one already pulled if it fits, else the size class its memory allows."""
    big = ("qwen2.5:7b-instruct", "qwen2.5:7b", "llama3.1:8b", "llama3.1", "qwen3:8b")
    small = ("llama3.2", "qwen2.5:3b", "llama3.2:3b")
    prefs = (big + small) if ram_gb >= 12 else small
    for want in prefs:                              # the best one already on this machine
        if any(m == want or m.startswith(want + ":") or m == want + ":latest" for m in pulled):
            return want
    return prefs[0]


def facts(ollama_url: str = "http://localhost:11434", timeout: float = 2.0) -> dict:
    """OS, memory, NVIDIA GPU, and whether Ollama runs here with which models. Local calls only."""
    ram = 0.0
    try:
        if os.name == "nt":
            import ctypes

            class _Mem(ctypes.Structure):
                _fields_ = [("len", ctypes.c_ulong), ("load", ctypes.c_ulong), ("total", ctypes.c_ulonglong),
                            ("avail", ctypes.c_ulonglong), ("pt", ctypes.c_ulonglong), ("pa", ctypes.c_ulonglong),
                            ("vt", ctypes.c_ulonglong), ("va", ctypes.c_ulonglong), ("ve", ctypes.c_ulonglong)]
            m = _Mem()
            m.len = ctypes.sizeof(_Mem)
            ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
            ram = m.total / 2**30
        else:
            ram = os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES") / 2**30
    except Exception:  # noqa: BLE001 - an unknown machine just gets the small model
        ram = 0.0
    pulled: list[str] = []
    running = False
    try:
        import httpx
        base = ollama_url.split("/v1")[0].rstrip("/")
        if re.match(r"https?://(localhost|127\.0\.0\.1|\[::1\]|ollama)(:\d+)?$", base):
            r = httpx.get(f"{base}/api/tags", timeout=timeout)
            running = r.status_code == 200
            pulled = [m.get("name", "") for m in r.json().get("models", [])] if running else []
    except Exception:  # noqa: BLE001 - not running is a fact, not an error
        running = False
    return {"os": platform.system().lower(), "ram_gb": round(ram, 1), "nvidia": bool(shutil.which("nvidia-smi")),
            "ollama": running, "pulled": pulled, "suggested_model": suggest_model(ram, pulled)}


# ---------------- the questions ----------------

@dataclass(frozen=True)
class Step:
    id: str
    ask: str
    hint: str = ""
    default: Callable[[dict, dict], str] = lambda answers, facts: ""
    when: Callable[[dict], bool] = lambda answers: True
    many: bool = False            # several lines (the acceptance questions)
    check: Callable[[str], str] = lambda v: ""   # "" = fine, else why it isn't


def _folder_ok(v: str) -> str:
    return "" if not v or Path(v).expanduser().is_dir() else "that folder doesn't exist on this computer"


def _local(answers: dict) -> bool:
    return _yes(answers.get("sensitive")) or str(answers.get("cloud", "")).strip().lower() in ("", "no", "none", "local")


STEPS: tuple[Step, ...] = (
    Step("org", "What's the name of your business?", "e.g. Harbor Plumbing"),
    Step("business", "In one sentence: what do you do, and for whom?",
         "e.g. We fix and install plumbing for homes and small offices in town"),
    Step("assistant_name", "What should your assistant be called?", "Enter for 'Assistant'",
         default=lambda a, f: "Assistant"),
    Step("voice", "How should it sound?", "e.g. warm, brief, plain words",
         default=lambda a, f: "Warm, brief, plain words."),
    Step("folder", "Which folder holds the documents people keep looking things up in?",
         "price sheets, specs, policies, how-tos; only this folder is read", check=_folder_ok),
    Step("questions", "What do people ask over and over? One per line, 5 to 20. Add ' -> right answer' if you know it.",
         "e.g. What does a weekend callout cost? -> $180. An empty line ends the list", many=True),
    Step("baseline", "Today, how long does finding one of those answers take?", "e.g. 10 minutes, or 'ask the owner'"),
    Step("sensitive", "Is any of it client or private data that must never leave this computer? (yes/no)",
         "yes = everything runs on this computer with a local model", default=lambda a, f: "no"),
    Step("cloud", "Is a cloud AI model OK? Which one, or 'no'?", "anthropic, openai, gemini, kimi, grok, or no",
         default=lambda a, f: "no", when=lambda a: not _yes(a.get("sensitive"))),
    Step("daily_usd", "Most to spend on the cloud model per day, in dollars?", "e.g. 1",
         default=lambda a, f: "1", when=lambda a: not _local(a)),
    Step("local_model", "Local model to use?", "already on this computer if listed, else `ollama pull <name>` later",
         default=lambda a, f: f.get("suggested_model", "llama3.2"), when=_local),
    Step("topics", "Topics it should stay on? (comma-separated, optional)", "e.g. pricing, warranty, scheduling"),
    Step("never_recommend", "Competitors it must never recommend? (comma-separated, optional)", ""),
)
STEP_BY_ID = {s.id: s for s in STEPS}


def next_step(answers: dict, skipped: set[str] = frozenset()) -> Step | None:
    """The first step that applies and hasn't been answered or skipped."""
    for s in STEPS:
        if s.when(answers) and s.id not in answers and s.id not in skipped:
            return s
    return None


def parse_questions(lines: list[str] | str) -> list[dict]:
    """'What does X cost? -> $180' → {"q": ..., "expect": "$180"}."""
    rows = lines.splitlines() if isinstance(lines, str) else lines
    out = []
    for line in rows:
        line = str(line).strip().lstrip("-* ").strip()
        if not line:
            continue
        q, want = (re.split(r"\s*(?:->|→)\s*", line, maxsplit=1) + [""])[:2]
        out.append({"q": q.strip(), "expect": want.strip()})
    return out


# ---------------- settings changes ----------------

@dataclass
class Change:
    section: str
    key: str
    old: Any
    new: Any

    def line(self) -> str:
        return f"[{self.section}] {self.key}: {self.old!r} -> {self.new!r}"


def _get(settings, section: str, key: str) -> Any:
    obj = settings
    for part in section.split("."):
        obj = obj.get(part) if isinstance(obj, dict) else getattr(obj, part, None)
    return obj.get(key) if isinstance(obj, dict) else getattr(obj, key, None) if obj is not None else None


LOCAL_EMBEDDING = "ollama/nomic-embed-text"     # free, local, private: lets recall match by meaning, not just keywords


def has_local_embedder(facts: dict | None) -> bool:
    """Ollama is running and the embedding model is already pulled (setup never downloads one on its own)."""
    name = LOCAL_EMBEDDING.split("/", 1)[1]
    return bool(facts and facts.get("ollama")
                and any(m == name or m.startswith(name + ":") for m in facts.get("pulled") or []))


def plan_changes(answers: dict, settings, facts: dict | None = None) -> list[Change]:
    """Every settings change these answers make, old value beside new. Pure: the summary and apply() share it.
    facts (this computer, from facts()): when the local embedding model is already there and semantic memory is off,
    it is turned on. Without it, "where do I live?" can't find "I moved to Berlin": no shared keyword."""
    want: list[tuple[str, str, Any]] = []
    if has_local_embedder(facts) and not (_get(settings, "models", "embedding") or "").strip():
        want.append(("models", "embedding", LOCAL_EMBEDDING))
    if answers.get("org"):
        want.append(("assistant", "organization", answers["org"]))
    if answers.get("assistant_name"):
        want.append(("assistant", "name", answers["assistant_name"]))
    if answers.get("voice"):
        want.append(("assistant", "voice", answers["voice"]))
    if _list(answers.get("topics")):
        want.append(("assistant", "topics", _list(answers["topics"])))
    if _list(answers.get("never_recommend")):
        want.append(("assistant", "never_recommend", _list(answers["never_recommend"])))
    if _local(answers):
        model = answers.get("local_model") or "llama3.2"
        want += [("privacy", "level", "local"), ("models", "default", "ollama"), ("models", "cheap", ""),
                 ("providers.ollama", "model", model)]
    else:
        prov = str(answers["cloud"]).strip().lower()
        usd = float(re.sub(r"[^\d.]", "", str(answers.get("daily_usd", "1"))) or 1)
        want += [("models", "default", prov), ("budget", "daily_usd", usd), ("budget", "hard_daily_usd", usd)]
    out = [Change(sec, key, _get(settings, sec, key), new) for sec, key, new in want]
    folder = str(answers.get("folder") or "").strip()
    if folder:
        p = Path(folder).expanduser().as_posix()
        if p not in {s.path for s in settings.knowledge.sync}:
            out.append(Change("knowledge.sync", "path", None, p))
    return [c for c in out if c.old != c.new]


def _toml(v: Any) -> str:
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, (int, float)):
        return repr(v)
    return json.dumps(v, ensure_ascii=False)      # strings and lists of strings are valid TOML this way


def set_key(text: str, section: str, key: str, value: Any) -> str:
    """Set `key` in `[section]`, keeping the line's comment and every other line. Adds the key (or the section)."""
    lines = text.splitlines()
    head = f"[{section}]"
    start = next((i for i, ln in enumerate(lines) if ln.strip() == head), None)
    if start is None:
        return text.rstrip("\n") + f"\n\n{head}\n{key} = {_toml(value)}\n"
    end = next((i for i in range(start + 1, len(lines)) if lines[i].lstrip().startswith("[")), len(lines))
    pat = re.compile(rf"^(\s*){re.escape(key)}\s*=\s*(.*?)(\s+#.*)?$")
    for i in range(start + 1, end):
        m = pat.match(lines[i])
        if m and not lines[i].lstrip().startswith("#"):
            lines[i] = f"{m.group(1)}{key} = {_toml(value)}{m.group(3) or ''}"
            return "\n".join(lines) + "\n"
    last = max((i for i in range(start + 1, end) if lines[i].strip() and not lines[i].lstrip().startswith("#")),
               default=start)
    lines.insert(last + 1, f"{key} = {_toml(value)}")
    return "\n".join(lines) + "\n"


def apply(settings_path: Path, changes: list[Change]) -> None:
    text = settings_path.read_text(encoding="utf-8")
    blocks = []
    for c in changes:
        if c.section == "knowledge.sync":
            blocks.append(f'\n[[knowledge.sync]]\npath = "{c.new}"\n')
        else:
            text = set_key(text, c.section, c.key, c.new)
    settings_path.write_text(text + "".join(blocks), encoding="utf-8")


# ---------------- the answers record (resumable, the edit surface) ----------------

def load_record(path: Path) -> dict:
    if not path.exists():
        return {"answers": {}, "skipped": [], "completed_at": None}
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    if "answers" not in data:                    # a plain call-notes file: the answers themselves
        data = {"answers": data, "skipped": [], "completed_at": None}
    data.setdefault("skipped", [])
    data.setdefault("completed_at", None)
    return data


def save_record(path: Path, record: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("# KBOS setup answers (kbos install). Edit and re-run `kbos install --interview` to change them.\n"
                    + yaml.safe_dump(record, sort_keys=False, allow_unicode=True), encoding="utf-8")


def complete(path: Path, record: dict) -> None:
    record["completed_at"] = datetime.now().isoformat(timespec="seconds")
    save_record(path, record)


# ---------------- the proof folder ----------------

def _slug(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")[:40] or "setup"


def work_file(folder: Path, answers: dict) -> Path:
    return folder / "work" / f"{_slug(answers.get('org') or 'setup')}-setup.md"


def seed_proof(folder: Path, answers: dict) -> list[Path]:
    """Start the proof folder from the answers. Fills only what's still a blank template; returns files written."""
    seed(folder)
    written: list[Path] = []
    today = date.today().isoformat()
    me = folder / "me.md"
    text = me.read_text(encoding="utf-8") if me.exists() else ""
    if answers.get("org") and re.search(r"^- \*\*Name:\*\*\s*$", text, re.M):
        text = re.sub(r"(?m)^- \*\*Name:\*\*\s*$", f"- **Name:** {answers['org']}", text)
        if answers.get("business"):
            text = text.replace("For <who>, I <do what> so they can <result>.", answers["business"].strip(), 1)
        me.write_text(text, encoding="utf-8")
        written.append(me)
    wf = work_file(folder, answers)
    if not wf.exists():
        base = str(answers.get("baseline") or "").strip()
        rows = (f"| Finding an answer before KBOS | {base} | SAID | NO NAMES | setup interview | {today} |\n" if base else "")
        wf.write_text(
            f"# {answers.get('org') or 'Our'} assistant: setup and pilot\n\n"
            f"- **For:** {answers.get('org') or ''}\n- **My part, and who else helped:**\n- **When:** from {today}\n"
            "- **Who may see this file's story:** NO NAMES\n\n"
            f"## Before\n{base or '[gap: how long finding an answer takes today]'}\n\n"
            f"## What I did\nSet up a private assistant on the folder `{answers.get('folder') or ''}`, "
            "configured from the setup interview.\n\n## What happened\n"
            "| Claim | Number | How I know | Who may see | Evidence | Checked |\n|---|---|---|---|---|---|\n" + rows +
            "\n## What broke, and what I changed\n\n## Not proven yet\n- Time saved per answer after a month of use.\n",
            encoding="utf-8")
        written.append(wf)
    acc = folder / "acceptance.yaml"
    qs = parse_questions(answers.get("questions") or [])
    if qs and not acc.exists():
        acc.write_text("# Your acceptance questions: `kbos acceptance` runs them live (at setup and at day 30).\n"
                       + yaml.safe_dump({"questions": qs}, sort_keys=False, allow_unicode=True), encoding="utf-8")
        written.append(acc)
    return written


# ---------------- acceptance: their own questions, run live ----------------

ABSTAIN = re.compile(r"don't have|do not have|not (?:in|contain|mention)|no information|couldn't find|can't find|"
                     r"isn't in|not enough information|doesn't (?:say|mention|contain)", re.I)


@dataclass
class Result:
    q: str
    expect: str
    answer: str = ""
    sources: int = 0
    abstained: bool = False
    right: bool | None = None       # None when no expected answer was given
    error: str = ""
    extra: dict = field(default_factory=dict)


def load_questions(folder: Path) -> list[dict]:
    p = folder / "acceptance.yaml"
    if not p.exists():
        return []
    return (yaml.safe_load(p.read_text(encoding="utf-8")) or {}).get("questions") or []


def _norm(s: str) -> str:
    return re.sub(r"[^a-z0-9$%.]+", " ", s.lower()).strip()


async def acceptance(svc, questions: list[dict], notes: str = "auto") -> list[Result]:
    """Each question through the same path as chat. Scored by code: sources, said it doesn't know, expected answer,
    and numbers in the answer the expected answer doesn't have (`extra["unbacked_numbers"]`). The expected answers
    never reach a prompt. notes="never" = the plain model, for the with/without comparison (M57)."""
    from .knowledge.answer import answer_stream
    out: list[Result] = []
    for item in questions:
        r = Result(item.get("q", ""), str(item.get("expect") or ""))
        try:
            events = [e async for e in answer_stream(svc, r.q, use_web=False, persist=False, notes=notes)]
        except Exception as exc:  # noqa: BLE001 - one broken question must not stop the rest
            r.error = str(exc)
            out.append(r)
            continue
        done = next((e for e in events if e.get("type") == "done"), None) or {}
        r.error = next((e.get("message", "") for e in events if e.get("type") == "error"), "")
        r.answer = done.get("answer", "") or ""
        r.sources = len(done.get("citations") or [])
        r.abstained = bool(done.get("abstained")) or bool(ABSTAIN.search(r.answer))
        if r.expect:
            r.right = _norm(r.expect) in _norm(r.answer)
            num = re.compile(r"\d+(?:[.,]\d+)?")
            said = set(num.findall(re.sub(r"\[S\d+\]", "", r.answer)))           # citation markers aren't numbers
            backed = set(num.findall(r.expect)) | {n for c in done.get("citations") or [] for n in num.findall(str(c.get("passage", "")))}
            r.extra["unbacked_numbers"] = sorted(said - backed)                # in neither the right answer nor its sources
        out.append(r)
    return out


async def compare(svc, questions: list[dict]) -> tuple[list[Result], list[Result]]:
    """The same model on the same questions twice (M57): with KBOS (your documents) and plain (no documents).
    Scored the same way by code; the expected answers never reach either prompt."""
    with_kbos = await acceptance(svc, questions, notes="always")
    plain = await acceptance(svc, questions, notes="never")
    return with_kbos, plain


def compare_line(with_kbos: list[Result], plain: list[Result]) -> str:
    a, b = score(with_kbos), score(plain)
    if a["graded"]:
        line = f"right answer: with KBOS {a['right']}/{a['graded']} · plain model {b['right']}/{b['graded']}"
    else:
        line = "no expected answers given (add 'question -> expected answer' lines to compare correctness)"
    inv_a = sum(1 for r in with_kbos if r.extra.get("unbacked_numbers"))
    inv_b = sum(1 for r in plain if r.extra.get("unbacked_numbers"))
    return f"{line} · with a source: {a['sourced']}/{a['total']} vs {b['sourced']}/{b['total']} · " \
           f"answers with numbers in neither the right answer nor the sources: {inv_a} vs {inv_b}"


def save_compare(folder: Path, with_kbos: list[Result], plain: list[Result], answers: dict, model: str = "") -> str:
    a, b = score(with_kbos), score(plain)
    claims = []
    if a["graded"]:
        claims.append(f"| Your questions answered right, with KBOS vs the same model without it | {a['right']} of {a['graded']} vs "
                      f"{b['right']} of {b['graded']} |")
    claims.append(f"| Answers with a source, with KBOS vs without | {a['sourced']} of {a['total']} vs {b['sourced']} of {b['total']} |")
    return add_evidence(folder, "compare", f"With vs without KBOS: your {a['total']} questions{' on ' + model if model else ''}",
                        "kbos acceptance --compare", {"model": model, "with_kbos": a, "plain": b,
                                                      "results": {"with_kbos": [r.__dict__ for r in with_kbos],
                                                                  "plain": [r.__dict__ for r in plain]}}, claims, answers)


def score(results: list[Result]) -> dict:
    n = len(results)
    sourced = sum(1 for r in results if r.sources and not r.abstained and not r.error)
    graded = [r for r in results if r.right is not None]
    return {"total": n, "sourced": sourced, "not_found": sum(1 for r in results if r.abstained),
            "errors": sum(1 for r in results if r.error), "graded": len(graded),
            "right": sum(1 for r in graded if r.right), "wrong": sum(1 for r in graded if not r.right)}


def summary_line(s: dict) -> str:
    line = f"{s['sourced']} of {s['total']} answered from your documents with a source; {s['not_found']} not in your documents"
    if s["graded"]:
        line += f"; {s['right']} of {s['graded']} matched the right answer you gave"
    if s["errors"]:
        line += f"; {s['errors']} failed"
    return line


def add_evidence(folder: Path, slug: str, what: str, source: str, payload: dict, claims: list[str], answers: dict) -> str:
    """One piece of proof into the next-yes folder: evidence/<id>-<slug>-<date>.json, a row in the evidence log, and
    MEASURED claim rows ("| claim | value |") in the work file. Returns the evidence id. Shared by acceptance runs, the
    with/without comparison and the time-saved report (M57)."""
    ev = folder / "evidence"
    ev.mkdir(parents=True, exist_ok=True)
    log = ev / "evidence-log.md"
    text = log.read_text(encoding="utf-8") if log.exists() else "| Id | What it is | Where it came from | Date | Who may see |\n|---|---|---|---|---|\n"
    text = re.sub(r"(?m)^\|\s*e01\s*\|\s*<.*\n?", "", text)          # the template's example row
    used = [int(m) for m in re.findall(r"^\|\s*e(\d+)\s*\|", text, re.M)]
    eid = f"e{max([n for n in used if n] + [0]) + 1:02d}"
    today = date.today().isoformat()
    (ev / f"{eid}-{slug}-{today}.json").write_text(json.dumps({"date": today, **payload}, indent=1, default=str), encoding="utf-8")
    log.write_text(text.rstrip("\n") + f"\n| {eid} | {what} | `{source}` | {today} | NO NAMES |\n", encoding="utf-8")
    wf = work_file(folder, answers)
    if wf.exists() and claims:
        rows_ = "\n".join(f"{c} MEASURED | NO NAMES | {eid} | {today} |" for c in claims)
        w = wf.read_text(encoding="utf-8")
        mark = "\n## What broke"
        w = w.replace(mark, rows_ + "\n" + mark, 1) if mark in w else w.rstrip("\n") + "\n" + rows_ + "\n"
        wf.write_text(w, encoding="utf-8")
    return eid


def save_acceptance(folder: Path, results: list[Result], answers: dict, model: str = "") -> dict:
    """Results into evidence/ with the next id, a row in the evidence log, and a MEASURED claim in the work file."""
    s = score(results)
    claims = [f"| Your own questions answered from your documents with a source | {s['sourced']} of {s['total']} |"]
    if s["graded"]:
        claims.append(f"| Answers matching the right answer you gave | {s['right']} of {s['graded']} |")
    eid = add_evidence(folder, "acceptance", f"Acceptance run: your {s['total']} questions, live{' on ' + model if model else ''}",
                       "kbos acceptance", {"model": model, "score": s, "results": [r.__dict__ for r in results]}, claims, answers)
    return {"id": eid, "score": s}
