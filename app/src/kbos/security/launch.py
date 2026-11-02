"""The launch check (M65): before you launch something you built, what's in place and what isn't.

    check(folder, answers)    every item in factory/config/security/launch-checklist.yaml: signs found in the code
                              (auto), your answer (ask), or a dedicated check (special): the privacy policy against
                              what the app collects, a data-deletion path, the platforms you depend on, secrets and
                              unsafe code (the static audit), the incident and security contacts, lockfiles, config
    report(svc, folder, r)    data/runs/<id>/launch.md: a score per group, then each missing item with the exact
                              prompt to give your AI to fix it

What it finds are signs, not proof: "rate limiting: signs found in server.js:12" means a rate-limit library is used
there, not that every route is covered. It never says "secure".
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import yaml

from ..paths import CONFIG_DIR
from .audit import _files, scan

CHECKLIST = CONFIG_DIR / "security" / "launch-checklist.yaml"
TEXT_EXT = {"js", "jsx", "ts", "tsx", "mjs", "cjs", "py", "rb", "go", "php", "java", "kt", "cs", "rs", "vue", "svelte",
            "html", "md", "mdx", "json", "yaml", "yml", "toml", "env", "txt", "sql", "sh", "cfg", "ini"}
MAX_BYTES = 400_000
# what an app collects, how to spot it in code, and the words a privacy policy uses for it
COLLECTS = {"email addresses": (r"type=[\"']email|\bemail\s*[:=]|\.email\b|EmailField|email_address", r"e-?mail"),
            "payment details": (r"stripe|paypal|lemonsqueezy|paddle|braintree", r"payment|stripe|billing|card"),
            "usage analytics": (r"gtag\(|google-analytics|googletagmanager|posthog|mixpanel|plausible|segment\.|amplitude",
                                r"analytic|usage data|tracking"),
            "phone numbers": (r"type=[\"']tel|\bphone(_number)?\s*[:=]", r"phone"),
            "location": (r"geolocation|navigator\.geolocation|latitude", r"location")}
POLICY_FILE = re.compile(r"privacy", re.I)
DELETE_ROUTE = re.compile(r"(delete|destroy|remove)[_\- ]?(account|user|me|profile|my[_\- ]?data)|"
                          r"\.delete\(\s*['\"]/(api/)?(account|users?|me|profile)|DELETE\s+/(api/)?(account|users?|me)", re.I)
PLATFORMS = {"Supabase": r"supabase", "Stripe": r"stripe", "Vercel": r"vercel", "Cloudflare": r"cloudflare|wrangler",
             "Firebase": r"firebase", "Netlify": r"netlify", "AWS": r"aws-sdk|boto3|@aws-sdk", "Render": r"render\.yaml",
             "Railway": r"railway", "OpenAI": r"openai", "Anthropic": r"anthropic"}
LOCKFILES = ("package-lock.json", "pnpm-lock.yaml", "yarn.lock", "poetry.lock", "uv.lock", "Pipfile.lock", "Cargo.lock", "go.sum")


def load_items(path: Path = CHECKLIST) -> list[dict]:
    return yaml.safe_load(path.read_text(encoding="utf-8"))["items"]


def _read_all(folder: Path) -> list[tuple[str, str]]:
    out = []
    for p, ext in _files(folder):
        if ext not in TEXT_EXT and p.name not in ("Dockerfile",):
            continue
        try:
            if p.stat().st_size > MAX_BYTES:
                continue
            out.append((p.relative_to(folder).as_posix() if folder.is_dir() else p.name, p.read_text(encoding="utf-8", errors="ignore")))
        except OSError:
            continue
    return out


def _first(files: list[tuple[str, str]], pattern: str, skip_docs: bool = True) -> str | None:
    rx = re.compile(pattern, re.I)
    for rel, text in files:
        if skip_docs and rel.lower().endswith((".md", ".mdx", ".txt")):
            continue                                    # a README mentioning "helmet" is not the code using it
        m = rx.search(text)
        if m:
            return f"{rel}:{text.count(chr(10), 0, m.start()) + 1}"
    return None


def _special(item: dict, folder: Path, files: list[tuple[str, str]], names: set[str]) -> tuple[str, str]:
    i = item["id"]
    if i == "secure-coding":
        high = [f for f in scan(folder) if f.severity == "high"]
        return ("missing", f"{len(high)} high finding(s), e.g. {high[0].rule} at {high[0].path}:{high[0].line}") if high \
            else ("found", "no high findings from the static audit")
    if i == "privacy-compliance":
        policy = [(r, t) for r, t in files if POLICY_FILE.search(Path(r).name)]
        collected = [k for k, (code, _w) in COLLECTS.items() if _first(files, code)]
        if not policy:
            return "missing", ("no privacy policy file found" + (f"; the app collects {', '.join(collected)}" if collected else ""))
        text = " ".join(t for _r, t in policy).lower()
        unnamed = [k for k in collected if not re.search(COLLECTS[k][1], text)]
        return (("missing", f"{policy[0][0]} doesn't mention: {', '.join(unnamed)} (the code collects them)") if unnamed
                else ("found", f"{policy[0][0]} names everything the code collects ({', '.join(collected) or 'nothing found'})"))
    if i == "data-deletion":
        where = _first(files, DELETE_ROUTE.pattern)
        return ("found", f"a delete route: {where}") if where else ("missing", "no account or data delete route found")
    if i == "platform-terms":
        used = [n for n, rx in PLATFORMS.items() if _first(files, rx)]
        return "ask", ("you build on: " + ", ".join(used) + " (each one's liability is usually capped at a month's fees)"
                       if used else "no platforms recognised")
    if i == "incident-plan":
        hit = next((n for n in names if re.search(r"incident|runbook", n, re.I)), None)
        return ("found", hit) if hit else ("ask", "no incident plan file found")
    if i == "incident-reporting":
        hit = next((n for n in names if n.lower() in ("security.md", ".well-known/security.txt") or n.lower().endswith("/security.md")), None)
        return ("found", hit) if hit else ("missing", "no SECURITY.md or security.txt")
    if i == "third-party":
        hit = next((n for n in names if n.rsplit("/", 1)[-1] in LOCKFILES), None)
        return ("found", hit) if hit else ("missing", "no lockfile")
    if i == "config-management":
        env_committed = [n for n in names if n.rsplit("/", 1)[-1] == ".env"]
        ignore = (folder / ".gitignore").read_text(encoding="utf-8", errors="ignore") if (folder / ".gitignore").is_file() else ""
        if env_committed and ".env" not in ignore:
            return "missing", f"{env_committed[0]} is not in .gitignore"
        return ("found", ".env ignored" + (", .env.example present" if any(n.endswith(".env.example") for n in names) else "")) \
            if ".env" in ignore or not env_committed else ("missing", "check .env handling")
    if i == "network-controls":
        cf = _first(files, PLATFORMS["Cloudflare"])
        return "ask", (f"Cloudflare found ({cf}): are rate-limit, bot and WAF rules set at the edge?" if cf
                       else "no edge firewall found: is the app behind one?")
    return "ask", ""


def check(folder: str | Path, answers: dict[str, str] | None = None) -> dict:
    folder = Path(folder).resolve()
    if not folder.exists():
        raise FileNotFoundError(f"{folder}: no such folder")
    answers = answers or {}
    files = _read_all(folder)
    names = {r for r, _t in files} | {p.relative_to(folder).as_posix() for p, _e in _files(folder)} if folder.is_dir() else set()
    out = []
    for it in load_items():
        status, evidence = "ask", ""
        if it["how"] == "auto":
            where = next((w for w in (_first(files, p) for p in it.get("find", [])) if w), None)
            status, evidence = ("found", f"signs in {where}") if where else ("missing", "no signs found in the code")
        elif it["how"] == "special":
            status, evidence = _special(it, folder, files, names)
        ans = (answers.get(it["id"]) or "").lower()
        if status == "ask" and ans in ("yes", "y", "done", "true"):
            status = "answered"
        elif status == "ask" and ans in ("no", "n", "false"):
            status = "missing"
        out.append({**{k: it[k] for k in ("id", "group", "title", "how", "prompt")}, "status": status, "evidence": evidence})
    groups: dict[str, dict] = {}
    for x in out:
        g = groups.setdefault(x["group"], {"found": 0, "missing": 0, "ask": 0, "total": 0})
        g["total"] += 1
        g["found" if x["status"] in ("found", "answered") else x["status"]] += 1
    return {"folder": str(folder), "items": out, "groups": groups,
            "found": sum(x["status"] in ("found", "answered") for x in out), "total": len(out)}


def answers_path(settings, folder: str | Path) -> Path:
    slug = re.sub(r"[^a-z0-9]+", "-", Path(folder).resolve().name.lower()).strip("-") or "project"
    return Path(settings.data_dir) / "launch" / f"{slug}.yaml"


def load_answers(settings, folder) -> dict:
    p = answers_path(settings, folder)
    return (yaml.safe_load(p.read_text(encoding="utf-8")) or {}) if p.is_file() else {}


def save_answers(settings, folder, new: dict[str, str]) -> dict:
    p = answers_path(settings, folder)
    merged = {**load_answers(settings, folder), **new}
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(yaml.safe_dump(merged, sort_keys=True), encoding="utf-8")
    return merged


def render(r: dict, prompts_only: bool = False) -> str:
    lines = [] if prompts_only else [f"Launch check: {r['folder']}",
                                     f"  {r['found']} of {r['total']} in place (signs found or answered yes)"]
    if not prompts_only:
        for g, s in r["groups"].items():
            lines.append(f"  {g:<11} {s['found']}/{s['total']} in place · {s['missing']} missing · {s['ask']} to answer")
    for x in r["items"]:
        if x["status"] == "missing":
            lines.append(f"\n[{x['group']}] {x['title']}: {x['evidence']}\n  Tell your AI: {x['prompt']}")
    if not prompts_only:
        ask = [x for x in r["items"] if x["status"] == "ask"]
        if ask:
            lines.append("\nOnly you can answer (kbos launch check <folder> --answer <id>=yes|no):")
            lines += [f"  {x['id']}: {x['title']}" + (f" ({x['evidence']})" if x["evidence"] else "") for x in ask]
        lines.append("\nSigns, not proof: a found item means the code uses something for it, not that every route is covered.")
    return "\n".join(lines)


def report(svc, r: dict) -> Path:
    from ..storage import new_id
    d = Path(svc.settings.data_dir) / "runs" / new_id("launch")
    d.mkdir(parents=True, exist_ok=True)
    (d / "launch.json").write_text(json.dumps(r, indent=1), encoding="utf-8")
    (d / "launch.md").write_text("# " + render(r).replace("\n[", "\n## ["), encoding="utf-8")
    return d
