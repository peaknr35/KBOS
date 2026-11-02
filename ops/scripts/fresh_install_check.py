"""Fresh-install first answer (M68 pre-sale gate 2): a brand-new install answers question #1 completely, with a source.

    .venv/Scripts/python ops/scripts/fresh_install_check.py                  # stub model: checks the plumbing (CI)
    .venv/Scripts/python ops/scripts/fresh_install_check.py --provider ollama   # your real local model
    .venv/Scripts/python ops/scripts/fresh_install_check.py --provider default  # the shipped template, unchanged

It builds a new install in a temp folder (never your data) from factory/config/settings.example.toml, imports the
made-up Harbor documents (quality/evals/fixtures/harbor.yaml), and asks the first Harbor question the way the dashboard
does (notes="auto"). Passes when the reply is not blank, cites a document, and did not abstain. Exit 1 otherwise.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FIXTURE = ROOT / "quality" / "evals" / "fixtures" / "harbor.yaml"


def run(out: Path, provider: str = "stub") -> dict:
    env = {"KBOS_NO_DOTENV": "1", "KBOS_SETTINGS": str(ROOT / "factory/config/settings.example.toml"),
           "KBOS_PATHS__DATA_DIR": str(out / "data"), "KBOS_WIKI__DIR": str(out / "wiki"),
           "KBOS_WEB_SEARCH__BACKEND": "none", "KBOS_API_TOKEN": ""}
    if provider != "default":
        env["KBOS_MODELS__DEFAULT"] = provider
    os.environ.update(env)
    sys.path.insert(0, str(ROOT / "app" / "src"))
    import yaml

    from kbos.config import load_settings
    from kbos.knowledge.answer import answer_stream
    from kbos.services import Services

    fixture = yaml.safe_load(FIXTURE.read_text(encoding="utf-8"))
    svc = Services(load_settings())
    for d in fixture["documents"]:
        svc.knowledge.ingest_text(d["title"], d["text"])
    first = fixture["answerable"][0]

    async def ask():
        return [e async for e in answer_stream(svc, first["q"], use_web=False, persist=True, notes="auto")]
    evs = asyncio.run(ask())
    last = evs[-1] if evs else {}
    answer = (last.get("answer") or "").strip()
    problems = []
    if last.get("type") != "done":
        problems.append(f"no answer: {last.get('message', 'the stream ended silently')}")
    else:
        if not answer:
            problems.append("blank answer")
        if not last.get("citations"):
            problems.append("no citation")
        if last.get("abstained"):
            problems.append("abstained")
        if first["expect"].lower() not in answer.lower():
            problems.append(f"expected {first['expect']!r} in the answer")
    return {"question": first["q"], "answer": answer, "citations": len(last.get("citations") or []),
            "mode": last.get("mode"), "provider": (last.get("usage") or {}).get("provider"), "ok": not problems,
            "problems": problems}


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser()
    ap.add_argument("--provider", default="stub", help='a provider name from settings, or "default" for the template as shipped')
    ap.add_argument("--out", help="where to build the install (default: a new temp folder)")
    a = ap.parse_args()
    out = Path(a.out) if a.out else Path(tempfile.mkdtemp(prefix="kbos-fresh-"))
    r = run(out, a.provider)
    print(json.dumps(r, indent=2))
    print("PASS: question #1 answered with a source" if r["ok"] else "FAIL: " + "; ".join(r["problems"]))
    sys.exit(0 if r["ok"] else 1)


if __name__ == "__main__":
    main()
