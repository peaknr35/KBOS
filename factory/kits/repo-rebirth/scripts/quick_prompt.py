#!/usr/bin/env python3
"""
quick_prompt.py — "quick reverse": facts.json → paste-ready rebuild prompts.

Three tiers, one run:
  prompt.short.md   ~200 words, conversational. Paste into any AI coding tool.
  prompt.full.md    build brief: surface, data model, integrations, acceptance
                    checklist, ordered milestones, clean-room constraints.
  agent files       CLAUDE.md (Claude Code), AGENTS.md (Codex and others),
                    .cursor/rules/rebuild.mdc (Cursor) — same brief, tool-native.
  card.html         a self-contained page to share: prompts with copy buttons,
                    coverage, safety verdict, facts.

Every prompt is scored by prompt_score.py. The template rendering is
deterministic and always available. --llm optionally asks a model to
polish the short prompt; the polished version is kept ONLY if it passes the
clean-room lint and loses no coverage. A model's output is checked, not trusted.

Providers for --llm (first key found wins with `auto`):
  anthropic (ANTHROPIC_API_KEY) · openai (OPENAI_API_KEY) · openrouter (OPENROUTER_API_KEY)
  google (GEMINI_API_KEY or GOOGLE_API_KEY) · xai (XAI_API_KEY) · ollama (local, no key)
  Model per provider: RRS_LLM_MODEL overrides the default.

Usage:
    python quick_prompt.py --facts facts.json --out <dir> [--name NewName]
        [--llm none|auto|anthropic|openai|openrouter|google|xai|ollama] [--keep-name]
Exit: 0 if the short prompt passes lint, 1 if not, 2 if the source is RED.
"""

from __future__ import annotations

import argparse
import html
import json
import os
import re
import sys
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import prompt_score  # noqa: E402

DEFAULT_MODELS = {"anthropic": "claude-sonnet-5-5", "openai": "gpt-5", "openrouter": "openrouter/auto",
                  "google": "gemini-2.5-pro", "xai": "grok-3", "ollama": "llama3.1"}
KEY_ENV = {"anthropic": ["ANTHROPIC_API_KEY"], "openai": ["OPENAI_API_KEY"], "openrouter": ["OPENROUTER_API_KEY"],
           "google": ["GEMINI_API_KEY", "GOOGLE_API_KEY"], "xai": ["XAI_API_KEY"], "ollama": []}


# ---------------------------------------------------------------- helpers

def kind_of(f: dict) -> str:
    st = f.get("stack", {})
    pages = [r for r in f.get("routes", []) if r["kind"] == "page"]
    apis = [r for r in f.get("routes", []) if r["kind"] == "api"]
    if st.get("desktop"):
        return "desktop app"
    if st.get("mobile"):
        return "mobile app"
    if pages or st.get("framework") or (st.get("ui") and not st.get("cli")):
        return "web app"
    if apis and f.get("cli"):
        return "API service with a command-line client"
    if apis or st.get("server"):
        return "API service"
    if f.get("cli") or st.get("cli"):
        return "command-line tool"
    if f.get("api"):
        return "library"
    if st.get("bot"):
        return "bot"
    if st.get("ml"):
        return "machine-learning project"
    return "software project"


def rename(s: str, orig: str, new: str) -> str:
    return re.sub(rf"\b{re.escape(orig)}\b", new, s, flags=re.I) if orig and len(orig) >= 3 else s


def ident(name: str) -> str:
    """Product name -> lowerCamel identifier (Slug Maker -> slugMaker)."""
    parts = re.findall(r"[A-Za-z0-9]+", name) or ["app"]
    return parts[0].lower() + "".join(p[:1].upper() + p[1:].lower() for p in parts[1:])


def rename_ident(sig: str, orig: str, new: str) -> str:
    """Rename identifiers that start with the original name: slugifyWithCounter -> sluggerWithCounter."""
    if not orig or len(orig) < 3:
        return sig
    return re.sub(rf"(?i)(?<![\w$]){re.escape(orig)}(?=[A-Z_.(]|\b)", ident(new), sig)


def name_is_verb(desc: str, orig: str) -> bool:
    """'Slugify a string': the product name is used as the verb, so renaming it would read as nonsense."""
    w = desc.split()
    return len(w) >= 2 and w[0].lower().strip(",.:;") == orig.lower() and w[1][:1].islower()


GENERIC_TOPICS = {"nodejs", "npm-package", "browser", "javascript", "typescript", "python", "library", "deno", "bun",
                  "hacktoberfest", "npm", "node", "module", "package", "golang", "rust", "crate"}


def topic_words(f: dict, orig: str) -> list[str]:
    return [t.replace("-", " ") for t in (f.get("source", {}).get("topics") or [])
            if t.lower() not in GENERIC_TOPICS and t.lower() != orig.lower()][:6]


def humanize_route(r: dict) -> str:
    m = ",".join(r.get("methods") or [])
    return f"{m + ' ' if m else ''}{r['path']}"


def stack_line(f: dict) -> str:
    st = f.get("stack", {})
    order = ["framework", "ui", "server", "desktop", "mobile", "styling", "orm", "data", "api", "auth",
             "validation", "state", "jobs", "realtime", "cli", "ml", "test"]
    order += [c for c in st if c not in order and c not in ("payments", "email", "backend-service")]  # those go under Integrations
    parts = [x for c in order for x in st.get(c, [])]
    if not parts:
        parts = list(f.get("languages", {}))[:2]
    return ", ".join(dict.fromkeys(parts))


def model_line(m: dict) -> str:
    fields = [x for x in m.get("fields", []) if x.lower() != "id"]
    return f"{m['name']} ({', '.join(fields[:10])})" if fields else m["name"]


def short_bullets(f: dict, orig: str, name: str) -> list[str]:
    out = []
    for b in f.get("readme", {}).get("bullets", []):
        b = re.sub(r"[`*_]", "", b).strip().rstrip(".")
        if 2 <= len(b.split()) <= 7:       # long README sentences are paraphrased by the agent, never pasted
            out.append(rename(b, orig, name))
    return out[:10]


# ---------------------------------------------------------------- render

def render(f: dict, name: str, keep_name: bool) -> dict[str, str]:
    orig = f.get("name", "")
    nm = orig if keep_name else name
    kind = kind_of(f)
    raw_desc = (f.get("description") or "").strip().rstrip(".")
    topics = topic_words(f, orig)
    if not keep_name and name_is_verb(raw_desc, orig):
        # Don't turn "Slugify a string" into "Slugger a string": describe the purpose by topic instead.
        desc = ("used for " + (", ".join(topics[:-1]) + " and " + topics[-1] if len(topics) > 1 else topics[0])) if topics else ""
    else:
        desc = rename(raw_desc, orig, nm)
    lib_api = [dict(a, signature=a["signature"] if keep_name else rename_ident(a["signature"], orig, nm))
               for a in f.get("api", [])]
    stack = stack_line(f)
    pages = [r for r in f.get("routes", []) if r["kind"] == "page"]
    apis = [r for r in f.get("routes", []) if r["kind"] == "api"]
    new_slug = re.sub(r"[^a-z0-9]+", "-", nm.lower()).strip("-") or "app"
    cmds = [dict(c, name=new_slug) if c["kind"] == "binary" and orig and c["name"].lower() == orig.lower() and not keep_name else c
            for c in f.get("cli", []) if c["kind"] != "flag"]
    flags = [c["name"] for c in f.get("cli", []) if c["kind"] == "flag"]
    models = f.get("models", [])
    integ = f.get("integrations", [])
    env = f.get("env", {})
    envs = env.get("declared", []) + env.get("used_in_code", [])
    behav = [rename(b, orig, nm) for b in f.get("behaviours", []) if len(b.split()) >= 2]
    feats: list[str] = []   # README bullets are source text: the agent/LLM paraphrases them; the template never pastes them
    flagged = [x for x in f.get("safety", {}).get("findings", []) if x["severity"] in ("RED", "YELLOW")]

    # ---- short (conversational)
    art = "an" if kind[0].lower() in "aeiou" else "a"
    s = [f"Build {nm}, {art} {kind}" + (f" that lets people {desc[0].lower() + desc[1:]}" if desc and re.match(r"^[A-Z][a-z]+\b", desc) and desc.split()[0].lower().strip(",.;:") in
         ("save", "track", "manage", "build", "create", "share", "find", "send", "turn", "run", "search", "organize", "organise", "convert", "chat", "book", "monitor", "generate", "automate", "plan", "write", "edit", "collect", "sync")
         else (f": {desc}" if desc else "")) + "."]
    if stack:
        s.append(f"Use {stack}.")
    if pages:
        s.append("Screens: " + ", ".join(r["path"] for r in pages[:12]) + ".")
    if apis:
        s.append("API: " + "; ".join(humanize_route(r) for r in apis[:14]) + ".")
    if cmds:
        s.append("Commands: " + ", ".join(c["name"] for c in cmds[:12]) + (f" (flags: {', '.join(flags[:8])})" if flags else "") + ".")
    if lib_api:
        s.append("Public API: " + "; ".join(a["signature"] for a in lib_api[:14]) + ". Document each function's options and return value in the README.")
    if models:
        s.append("Data model: " + "; ".join(model_line(m) for m in models[:8]) + ".")
    if integ:
        s.append("Integrations: " + ", ".join(integ) + (f", configured through environment variables {', '.join(envs[:10])}" if envs else "") + ".")
    elif envs:
        s.append(f"Configuration comes from environment variables {', '.join(envs[:10])}.")
    if behav:
        s.append("It must behave like this, with a test for each: " + "; ".join(behav[:12]) + ".")
    s.append("Write the code from scratch in your own structure, use a new name and visual identity, and include a README explaining how to run it and its tests.")
    short = "\n\n".join(" ".join(s[i:i + 2]) for i in range(0, len(s), 2))

    # ---- full brief
    F = [f"# Build brief: {nm}", "",
         "## Goal",
         f"Build **{nm}**, {'an' if kind[0].lower() in 'aeiou' else 'a'} {kind}." + (f" Purpose: {desc}." if desc else ""), ""]
    if feats:
        F += ["Headline features:", *[f"- {x}" for x in feats], ""]
    F += ["## Stack", f"Recommended: {stack or 'your choice'}. An equivalent stack is fine if it keeps every behaviour below.", ""]
    if lib_api:
        F += ["## Public API", *[f"- `{a['signature']}`" for a in lib_api[:40]],
              "- Keep the API small and documented; each function gets examples and edge-case tests.", ""]
    if pages or apis or cmds:
        F.append("## Product surface")
        if pages:
            F += ["### Screens", *[f"- `{r['path']}`" for r in pages[:30]], ""]
        if apis:
            F += ["### API", *[f"- `{humanize_route(r)}`" for r in apis[:40]], ""]
        if cmds:
            F += ["### Commands", *[f"- `{c['name']}`" for c in cmds[:30]]]
            if flags:
                F.append(f"- flags: {', '.join(f'`{x}`' for x in flags[:20])}")
            F.append("")
    if models:
        F += ["## Data model", *[f"- **{m['name']}**: {', '.join(m['fields'][:15]) or 'fields to design'}" for m in models[:20]], ""]
    if integ or envs:
        F += ["## Integrations and configuration"]
        F += [f"- {i}" for i in integ]
        if envs:
            F += [f"- Environment variables: {', '.join(f'`{e}`' for e in envs[:25])} (document each in the README; ship a `.env.example`)"]
        F.append("")
    F += ["## Acceptance criteria"]
    ac = [f"- [ ] {b}" for b in behav[:30]]
    ac += [f"- [ ] `{humanize_route(r)}` works and is covered by a test" for r in apis[:15]]
    ac += [f"- [ ] `{c['name']}` command works and is covered by a test" for c in cmds[:10]]
    ac += [f"- [ ] `{a['signature']}` works as documented and is covered by tests, including edge cases" for a in lib_api[:15]]
    ac += [f"- [ ] {m['name']} records can be created, read, updated and deleted where the product needs it" for m in models[:6]]
    F += ac or ["- [ ] core flows work end to end and are tested"]
    F += ["", "## Milestones"]
    ms = ["Scaffold the project, tooling, test runner, and `.env.example`."]
    if models:
        ms.append(f"Data layer: {', '.join(m['name'] for m in models[:8])} with migrations or schema.")
    if lib_api:
        ms.append("Public API: " + ", ".join(a["name"] if keep_name else rename_ident(a["name"], orig, nm) for a in lib_api[:8]) + ", each with tests.")
    if apis or cmds:
        ms.append("Core logic: " + ("the API endpoints" if apis else "") + (" and " if apis and cmds else "") + ("the commands" if cmds else "") + ", each with tests.")
    if pages:
        ms.append(f"Screens: {', '.join(r['path'] for r in pages[:8])}.")
    if integ:
        ms.append(f"Integrations: {', '.join(integ)} — behind interfaces so tests can stub them.")
    ms.append("Pass every acceptance criterion; write the README.")
    F += [f"{i}. {m}" for i, m in enumerate(ms, 1)]
    F += ["", "## Constraints",
          "- Write all code from scratch; do not copy code, comments, or text from any existing implementation.",
          f"- Use the name {nm} and an original visual identity: own logo, colours, and copy.",
          "- No telemetry or network calls beyond the integrations listed above."]
    if flagged:
        F.append("- The reference implementation had code flagged by a safety scan "
                 f"({', '.join(sorted({x['rule'] for x in flagged}))}). Do not reproduce that behaviour.")
    F += ["", "## Definition of done",
          "All acceptance criteria are checked, tests pass with one command, and a new developer can run the project from the README alone."]
    full = "\n".join(F)

    rules = ("\n\n## Working rules\n- Work milestone by milestone; run the tests after each.\n"
             "- Keep the acceptance criteria list updated as you complete items.\n"
             "- Ask before adding a dependency that is not in the Stack section.\n")
    return {
        "prompt.short.md": short + "\n",
        "prompt.full.md": full + "\n",
        "CLAUDE.md": full + rules,
        "AGENTS.md": full + rules,
        ".cursor/rules/rebuild.mdc": f"---\ndescription: Build brief for {nm}\nalwaysApply: true\n---\n\n" + full + rules,
    }


# ---------------------------------------------------------------- LLM polish (optional)

def _post(url: str, body: dict, headers: dict, timeout: int = 120) -> dict:
    req = urllib.request.Request(url, data=json.dumps(body).encode(), method="POST",
                                 headers={"Content-Type": "application/json", "User-Agent": "repo-rebirth/3", **headers})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read())


def call_llm(provider: str, system: str, user: str) -> str:
    if os.environ.get("RRS_LLM_MOCK_FILE"):           # tests
        return Path(os.environ["RRS_LLM_MOCK_FILE"]).read_text(encoding="utf-8")
    model = os.environ.get("RRS_LLM_MODEL", DEFAULT_MODELS[provider])
    key = next((os.environ[k] for k in KEY_ENV[provider] if os.environ.get(k)), "")
    if provider == "anthropic":
        d = _post("https://api.anthropic.com/v1/messages",
                  {"model": model, "max_tokens": 1500, "system": system, "messages": [{"role": "user", "content": user}]},
                  {"x-api-key": key, "anthropic-version": "2023-06-01"})
        return "".join(b.get("text", "") for b in d.get("content", []))
    if provider == "google":
        d = _post(f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={key}",
                  {"systemInstruction": {"parts": [{"text": system}]}, "contents": [{"role": "user", "parts": [{"text": user}]}]}, {})
        return "".join(p.get("text", "") for p in d["candidates"][0]["content"]["parts"])
    base = {"openai": "https://api.openai.com/v1", "openrouter": "https://openrouter.ai/api/v1",
            "xai": "https://api.x.ai/v1", "ollama": os.environ.get("OLLAMA_URL", "http://localhost:11434") + "/v1"}[provider]
    d = _post(f"{base}/chat/completions", {"model": model, "messages": [{"role": "system", "content": system},
                                                                       {"role": "user", "content": user}]},
              {"Authorization": f"Bearer {key}"} if key else {})
    return d["choices"][0]["message"]["content"]


def pick_provider(choice: str) -> str | None:
    if choice == "none":
        return None
    if choice != "auto":
        return choice
    if os.environ.get("RRS_LLM_MOCK_FILE"):
        return "anthropic"
    for p in ("anthropic", "openai", "openrouter", "google", "xai"):
        if any(os.environ.get(k) for k in KEY_ENV[p]):
            return p
    try:
        urllib.request.urlopen(os.environ.get("OLLAMA_URL", "http://localhost:11434") + "/api/tags", timeout=2)
        return "ollama"
    except Exception:
        return None


SYSTEM = """You write a single rebuild prompt that someone pastes into an AI coding tool to rebuild a software product from scratch.
Rules: use ONLY the facts given; mention every screen, endpoint, command, data model, integration and behaviour listed; restate advertised features in your own words;
no code, no code blocks; do not copy sentences from any README; never use the original product name, use the new name given;
conversational, 180-320 words, plain text paragraphs."""


def polish(provider: str, facts: dict, template: str, name: str) -> str:
    slim = {k: facts.get(k) for k in ("description", "stack", "routes", "cli", "models", "integrations", "env", "behaviours")}
    slim["routes"] = [{"path": r["path"], "kind": r["kind"], "methods": r.get("methods")} for r in facts.get("routes", [])[:40]]
    slim["advertised_features_paraphrase_only"] = facts.get("readme", {}).get("bullets", [])[:15]
    user = (f"New product name: {name}\nOriginal name (never use it): {facts.get('name')}\n\nFacts:\n{json.dumps(slim)[:12000]}\n\n"
            f"Baseline prompt to improve (keep all its coverage):\n{template}")
    return call_llm(provider, SYSTEM, user).strip()


# ---------------------------------------------------------------- card

def _cov(s: dict) -> str:
    return "n/a" if s["coverage"] is None else f"{s['coverage']}/100"


def _cls(s: dict) -> str:
    return "ok" if s["coverage"] is None or s["coverage"] >= 70 else "warn"


def card_html(f: dict, name: str, prompts: dict[str, str], scores: dict[str, dict]) -> str:
    e = html.escape
    sv = f.get("safety", {}).get("verdict", "?")
    rows = "".join(f"<tr><td>{e(c)}</td><td>{v['covered']}/{v['total']}</td><td><div class='bar'><span style='width:{v['pct']}%'></span></div></td></tr>"
                   for c, v in scores["prompt.short.md"]["categories"].items())
    tabs = "".join(f"<button class='tab' data-k='{i}'>{e(k)}</button>" for i, k in enumerate(prompts))
    panes = "".join(f"<pre class='pane' data-k='{i}'>{e(v)}</pre>" for i, v in enumerate(prompts.values()))
    stack = e(stack_line(f) or "—")
    src = f.get("source", {})
    shown = src.get("full_name") or Path(str(src.get("label", "")).rstrip("/")).name   # never leak local paths on a shareable card
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{e(name)} rebuild prompt</title><style>
:root{{--bg:#fafaf9;--fg:#1c1917;--muted:#57534e;--card:#fff;--line:#e7e5e4;--accent:#0f766e;--warn:#b45309;--bad:#b91c1c}}
@media (prefers-color-scheme:dark){{:root{{--bg:#0c0a09;--fg:#f5f5f4;--muted:#a8a29e;--card:#1c1917;--line:#292524;--accent:#2dd4bf;--warn:#fbbf24;--bad:#f87171}}}}
*{{box-sizing:border-box}}body{{margin:0;background:var(--bg);color:var(--fg);font:15px/1.55 ui-sans-serif,system-ui,sans-serif}}
main{{max-width:880px;margin:0 auto;padding:32px 16px}}h1{{font-size:26px;margin:0 0 4px}}.sub{{color:var(--muted);margin:0 0 24px}}
.grid{{display:grid;grid-template-columns:repeat(auto-fit,minmax(160px,1fr));gap:12px;margin-bottom:20px}}
.stat{{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:14px}}.stat b{{display:block;font-size:22px}}
.stat span{{color:var(--muted);font-size:13px}}.ok{{color:var(--accent)}}.warn{{color:var(--warn)}}.bad{{color:var(--bad)}}
.box{{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:16px;margin-bottom:20px}}
.tabs{{display:flex;gap:6px;flex-wrap:wrap;margin-bottom:10px}}.tab{{border:1px solid var(--line);background:transparent;color:var(--fg);border-radius:999px;padding:6px 12px;cursor:pointer;font:inherit;font-size:13px}}
.tab.on{{background:var(--accent);color:var(--bg);border-color:var(--accent)}}pre{{white-space:pre-wrap;word-break:break-word;margin:0;font:13px/1.6 ui-monospace,monospace;max-height:520px;overflow:auto}}
.pane{{display:none}}.pane.on{{display:block}}.copy{{float:right;border:0;background:var(--accent);color:var(--bg);border-radius:8px;padding:6px 12px;cursor:pointer;font:inherit;font-size:13px}}
table{{width:100%;border-collapse:collapse}}td{{padding:6px 4px;border-top:1px solid var(--line);font-size:14px}}td:last-child{{width:45%}}.bar{{height:8px;background:var(--line);border-radius:4px;overflow:hidden}}
.bar span{{display:block;height:100%;background:var(--accent)}}footer{{color:var(--muted);font-size:12px}}
</style></head><body><main>
<h1>{e(name)}</h1><p class="sub">Rebuild prompt generated from code-level facts · {e(shown)}</p>
<div class="grid">
<div class="stat"><b class="{_cls(scores['prompt.short.md'])}">{_cov(scores['prompt.short.md'])}</b><span>coverage (short prompt)</span></div>
<div class="stat"><b class="{_cls(scores['prompt.full.md'])}">{_cov(scores['prompt.full.md'])}</b><span>coverage (full brief)</span></div>
<div class="stat"><b class="{'ok' if sv == 'CLEAR' else 'warn' if sv == 'YELLOW' else 'bad'}">{e(sv)}</b><span>lite safety scan</span></div>
<div class="stat"><b>{len(f.get('routes', []))} · {len(f.get('models', []))}</b><span>routes · data models</span></div>
</div>
<div class="box"><button class="copy" id="copy">Copy</button><div class="tabs">{tabs}</div>{panes}</div>
<div class="box"><b>Stack</b><p>{stack}</p><table>{rows}</table></div>
<footer>Generated {datetime.now(timezone.utc).strftime('%Y-%m-%d')} by repo-rebirth quick reverse. Coverage = share of the repo's detected routes, models, behaviours, commands, integrations and stack named in the prompt.</footer>
</main><script>
const tabs=[...document.querySelectorAll('.tab')],panes=[...document.querySelectorAll('.pane')];
function show(k){{tabs.forEach(t=>t.classList.toggle('on',t.dataset.k==k));panes.forEach(p=>p.classList.toggle('on',p.dataset.k==k));}}
tabs.forEach(t=>t.onclick=()=>show(t.dataset.k));show('0');
document.getElementById('copy').onclick=async e=>{{const p=document.querySelector('.pane.on');try{{await navigator.clipboard.writeText(p.textContent);e.target.textContent='Copied';}}catch(_){{e.target.textContent='Select + copy';}}setTimeout(()=>e.target.textContent='Copy',1500);}};
</script></body></html>"""


# ---------------------------------------------------------------- main

def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--facts", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--name", default="the new product")
    ap.add_argument("--keep-name", action="store_true", help="use the original product name (trademark risk)")
    ap.add_argument("--llm", default="none", choices=["none", "auto", *DEFAULT_MODELS])
    a = ap.parse_args()
    f = json.loads(a.facts.read_text(encoding="utf-8"))
    a.out.mkdir(parents=True, exist_ok=True)

    if f.get("safety", {}).get("verdict") == "RED":
        (a.out / "REFUSED.md").write_text("# No prompt generated\n\nThe lite safety scan found RED findings:\n\n" +
                                          "\n".join(f"- {x['rule']} in `{x['path']}` — {x['why']}" for x in f["safety"]["findings"] if x["severity"] == "RED") +
                                          "\n\nA rebuild prompt would ask an agent to reproduce this code's behaviour. Run the full pipeline (stage 02) to review.\n", encoding="utf-8")
        print("RED source — refused to generate a rebuild prompt. See REFUSED.md", file=sys.stderr)
        return 2

    files = render(f, a.name, a.keep_name)
    scores = {k: prompt_score.score(f, files[k]) for k in ("prompt.short.md", "prompt.full.md")}
    polish_note = "template only"
    prov = pick_provider(a.llm)
    if prov:
        try:
            cand = polish(prov, f, files["prompt.short.md"], a.name)
            cs = prompt_score.score(f, cand)
            base = scores["prompt.short.md"]
            if not cs["lint_errors"] and (base["coverage"] is None or (cs["coverage"] or 0) >= base["coverage"] - 2):
                files["prompt.short.md"], scores["prompt.short.md"] = cand + "\n", cs
                polish_note = f"polished by {prov} (coverage {base['coverage']} → {cs['coverage']}, lint PASS)"
            else:
                polish_note = (f"{prov} output REJECTED (coverage {cs['coverage']} vs template {base['coverage']}; "
                               f"lint: {'; '.join(cs['lint_errors']) or 'pass'}) — kept the template")
        except Exception as ex:
            polish_note = f"{prov} unavailable ({type(ex).__name__}) — kept the template"

    for k, v in files.items():
        p = a.out / k
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(v, encoding="utf-8")
    for k, s in scores.items():
        (a.out / k.replace(".md", ".score.md")).write_text(prompt_score.to_md(s, f"Score — {k}"), encoding="utf-8")
    name = f.get("name") if a.keep_name else a.name
    (a.out / "card.html").write_text(card_html(f, name, {"Short prompt": files["prompt.short.md"],
                                                        "Full brief": files["prompt.full.md"]}, scores), encoding="utf-8")
    summary = {"name": name, "source": f.get("source", {}), "polish": polish_note,
               "coverage": {k: v["coverage"] for k, v in scores.items()},
               "lint": {k: (v["lint_errors"] or "PASS") for k, v in scores.items()},
               "safety": f.get("safety", {}).get("verdict"), "generated_at": datetime.now(timezone.utc).isoformat()}
    (a.out / "quick.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(f"Quick reverse: short {_cov(scores['prompt.short.md'])}, full {_cov(scores['prompt.full.md'])} — {polish_note}", file=sys.stderr)
    return 0 if not scores["prompt.short.md"]["lint_errors"] else 1


if __name__ == "__main__":
    for _s in (sys.stdin, sys.stdout, sys.stderr):  # Windows consoles/pipes default to cp1252
        if _s is not None and hasattr(_s, "reconfigure"):
            _s.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
