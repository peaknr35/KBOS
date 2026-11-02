"""`kbos review`: the diff, the reviewer (your [review] provider, local by default), the verdict, your sign-off.

A sign-off is the solo stand-in for a second reviewer: GitHub won't let you approve your own pull request, so a change
to a sensitive path needs you to confirm the 4 checklist lines for that exact commit (kept in .git/kbos-signoff,
never committed). The pre-push hook (`kbos review --install-hook`) runs this and refuses the push when it blocks."""

from __future__ import annotations

import asyncio
from pathlib import Path

from . import core

HOOK = """#!/bin/sh
# KBOS review gate (kbos review --install-hook): an AI review that fails closed, before anything leaves this PC.
# Skip once with: git push --no-verify   (it is logged nowhere: use it rarely)
exec "{exe}" review --push
"""


async def ask(svc, diff: str, intent: str = "") -> dict:
    """One model call; any failure is ReviewBlocked (a review that didn't happen is not a pass)."""
    from ..paths import CONFIG_DIR
    from ..providers.base import ChatRequest, ProviderError
    cfg = svc.settings.review
    prompt = (CONFIG_DIR / "review" / "prompt.md").read_text(encoding="utf-8")
    try:
        llm = svc.provider(cfg.provider or None)
        comp = await asyncio.wait_for(llm.complete(ChatRequest(
            messages=[{"role": "user", "content": (f"<intent>\n{intent}\n</intent>\n" if intent else "")
                       + "<diff>\n" + diff + "\n</diff>"}], system=prompt, model=cfg.model,
            max_tokens=2500, temperature=0, json_mode=True)), timeout=cfg.timeout_s)
    except (ProviderError, asyncio.TimeoutError, OSError) as exc:
        raise core.ReviewBlocked(f"the reviewer couldn't run ({exc or 'timed out'})") from exc
    return core.parse(comp.text)


def spec_for(staged: bool = False, rng: str = "", push: bool = False) -> list[str]:
    if rng:
        return [rng]
    if staged:
        return ["--cached"]
    if push:                                 # what this push sends: commits not on the upstream yet
        try:
            core.git("rev-parse", "--verify", "@{u}")
            return ["@{u}...HEAD"]
        except Exception:  # noqa: BLE001 - no upstream: everything since the first commit on this branch's base
            return ["HEAD~1...HEAD"]
    return ["HEAD"]                          # default: your uncommitted changes against the last commit


def _signoff_file() -> Path:
    return Path(core.git("rev-parse", "--git-dir").strip()) / "kbos-signoff"


def head() -> str:
    return core.git("rev-parse", "HEAD").strip()


def is_signed(sha: str) -> bool:
    f = _signoff_file()
    return f.is_file() and sha in f.read_text(encoding="utf-8").split()


def sign(sha: str) -> None:
    f = _signoff_file()
    with f.open("a", encoding="utf-8") as out:
        out.write(sha + "\n")


def review(svc, staged: bool = False, rng: str = "", push: bool = False) -> dict:
    """{files, sensitive, signed, findings..., blocks: [why], report}. Never raises for a model problem: it blocks."""
    spec = spec_for(staged, rng, push)
    files = core.changed(spec)
    out = {"spec": spec, "files": files, "sensitive": core.sensitive(files), "blocks": [], "data": None}
    if not files:
        out["report"] = "### AI review: passed — no reviewable files changed."
        return out
    diff = core.diff_text(spec, files)
    secret_files = core.secrets_added(diff)
    if len(diff) > svc.settings.review.max_diff_chars:
        out["blocks"] = [f"the diff is {len(diff):,} characters (limit {svc.settings.review.max_diff_chars:,}): split it"]
    else:
        try:
            data = asyncio.run(ask(svc, diff, core.intent(spec)))
            out["data"] = data
            out["blocks"] = core.verdict(data, secret_files)
        except core.ReviewBlocked as exc:
            out["blocks"] = [str(exc)]
    if secret_files and not any("key or password" in b for b in out["blocks"]):
        out["blocks"].append("a key or password in an added line: " + ", ".join(secret_files))
    if out["sensitive"] and push:
        out["signed"] = is_signed(head())
        if not out["signed"]:
            out["blocks"].append("sensitive files changed without your sign-off: run `kbos review --sign-off`")
    out["report"] = core.render(out["data"] or {"findings": []}, out["blocks"])
    return out


def install_hook(exe: str) -> Path:
    hooks = Path(core.git("rev-parse", "--git-path", "hooks").strip())
    hooks.mkdir(parents=True, exist_ok=True)
    f = hooks / "pre-push"
    f.write_text(HOOK.format(exe=exe.replace("\\", "/")), encoding="utf-8", newline="\n")
    try:
        f.chmod(0o755)
    except OSError:
        pass
    return f
