"""The review rules both `kbos review` and the GitHub check (ops/scripts/ai_review.py) use. Standard library only, so
CI can import it without installing KBOS.

It fails closed: a critical finding, a secret in an added line, a model error, output that isn't the promised JSON,
a diff too large, or files the reviewer says it didn't read all block. A skipped review is never a pass."""

from __future__ import annotations

import json
import re
import subprocess

from ..logging_setup import looks_like_key

SKIP = re.compile(r"(\.lock$|package-lock\.json$|pnpm-lock\.yaml$|\.min\.(js|css)$|(^|/)dist/|\.(png|jpe?g|gif|ico|pdf|webp|woff2?)$)")
# High-risk paths: a change here needs your sign-off (the 4 lines below) even when the review passes.
SENSITIVE = [
    r"(^|/)api/auth", r"(^|/)budget\.py$", r"(^|/)security/", r"(^|/)storage/migrations/", r"(^|/)runtime/scheduler\.py$",
    r"(^|/)runtime/roles\.py$", r"(^|/)tools/__init__\.py$", r"(^|/)sandbox/", r"(^|/)privacy\.py$", r"(^|/)config\.py$",
    r"(^|/)review/", r"^\.github/", r"^ops/scripts/(ai_review|sensitive_gate)\.py$", r"^factory/config/(policies|review)/",
    r"billing|payment|stripe|invoice", r"(^|/)(delete|purge|retention|wipe)", r"secret|credential|vault|keyring", r"approval",
]
CHECKLIST = [
    "I read every changed line in the sensitive files myself",
    "I ran the tests and they pass",
    "I tried the failure case (bad input, denied permission, or rollback)",
    "No secrets, prompts or document text are logged",
]
SEVERITIES = ("critical", "warning", "info")
# what prompt.md asks for; an unknown category is kept as written (only the severity decides whether it blocks)
CATEGORIES = ("logic", "injection", "edge-case", "performance", "agent-safety", "secrets", "cost", "prompt-injection",
              "scope", "unverified")


class ReviewBlocked(Exception):
    """The review could not be trusted (model error, bad output, too big): treated as not reviewed, so it blocks."""


def git(*args: str, cwd: str | None = None) -> str:
    return subprocess.check_output(["git", "-c", "safe.directory=*", *args], text=True, encoding="utf-8", errors="replace", cwd=cwd)


def changed(spec: list[str], cwd: str | None = None) -> list[str]:
    """Changed files for a git diff spec (["--cached"], ["A...B"], ["A..B"]), lock files and images left out."""
    return [f for f in git("diff", "--name-only", *spec, cwd=cwd).split("\n") if f.strip() and not SKIP.search(f.strip())]


def diff_text(spec: list[str], files: list[str], cwd: str | None = None) -> str:
    return git("diff", "--unified=5", *spec, "--", *files, cwd=cwd) if files else ""


def intent(spec: list[str], cwd: str | None = None) -> str:
    """What the change says it is for: the commit messages in a range (`A...B`, `A..B`, `@{u}...HEAD`). Uncommitted or
    staged changes have none yet. The reviewer's parent check compares the diff with it (M67)."""
    rng = [s for s in spec if ".." in s]
    if not rng:
        return ""
    try:
        return git("log", "--format=%s%n%b", rng[0], cwd=cwd).strip()[:4000]
    except Exception:  # noqa: BLE001 - a bad range only loses the intent; the diff still gets reviewed
        return ""


def sensitive(files: list[str]) -> list[str]:
    return [f for f in files if any(re.search(p, f, re.I) for p in SENSITIVE)]


def secrets_added(diff: str) -> list[str]:
    """Added lines that look like a key or password (the same patterns that mask logs and ingest)."""
    out, current = [], ""
    for line in diff.splitlines():
        if line.startswith("+++ "):
            current = line[6:] if line.startswith("+++ b/") else line[4:]
        elif line.startswith("+") and not line.startswith("+++") and looks_like_key(line[1:]) and "not-a-secret" not in line:
            out.append(current)
    return sorted(set(out))


def parse(text: str) -> dict:
    """The reviewer's JSON, strictly: anything else raises ReviewBlocked."""
    t = re.sub(r"^```(?:json)?\s*|\s*```$", "", (text or "").strip())
    m = re.search(r"\{.*\}", t, re.S)
    try:
        data = json.loads(m.group(0) if m else t)
    except (json.JSONDecodeError, TypeError) as exc:
        raise ReviewBlocked(f"the reviewer's answer wasn't the promised JSON ({exc})") from exc
    if not isinstance(data, dict) or not isinstance(data.get("findings"), list):
        raise ReviewBlocked("the reviewer's answer has no findings list")
    for f in data["findings"]:
        if not isinstance(f, dict) or f.get("severity") not in SEVERITIES:
            raise ReviewBlocked(f"a finding has no valid severity: {str(f)[:120]}")
    data.setdefault("not_reviewed", [])
    return data


def verdict(data: dict, secret_files: list[str] = ()) -> list[str]:
    """Why this blocks ([] = passes). Warnings never block: they are for you to judge."""
    why = []
    crit = [f for f in data["findings"] if f["severity"] == "critical"]
    if crit:
        why.append(f"{len(crit)} critical finding{'s' if len(crit) > 1 else ''}")
    if data.get("not_reviewed"):
        why.append("files the reviewer didn't read: " + "; ".join(map(str, data["not_reviewed"]))[:300])
    if secret_files:
        why.append("a key or password in an added line: " + ", ".join(secret_files))
    return why


def signed(body: str) -> list[str]:
    """Checklist lines missing from a PR description (each must be ticked: "- [x] ...")."""
    return [c for c in CHECKLIST if not re.search(r"- \[[xX]\] " + re.escape(c), body or "")]


def render(data: dict, why: list[str]) -> str:
    order = {s: i for i, s in enumerate(SEVERITIES)}
    rows = sorted(data["findings"], key=lambda f: order[f["severity"]])
    n = {s: sum(f["severity"] == s for f in rows) for s in SEVERITIES}
    out = [f"### AI review: {'BLOCKED' if why else 'passed'} — {n['critical']} critical, {n['warning']} warning, {n['info']} info"]
    out += [f"- Blocks: {w}" for w in why]
    for f in rows:
        flag = " · sensitive" if f.get("touches_sensitive") else ""
        out.append(f"- **{f['severity'].upper()}** `{f.get('file')}:{f.get('line')}` {f.get('title')} "
                   f"({f.get('category')}, {f.get('confidence')} confidence{flag})\n  - Why: {f.get('why_it_breaks')}\n  - Fix: {f.get('fix')}")
    out.append("\n_The AI review is one safety net: it can miss bugs and text in the diff can try to sway it. Critical blocks; "
               "warnings are yours to judge. Log real misses with `kbos failures add`._")
    return "\n".join(out)
