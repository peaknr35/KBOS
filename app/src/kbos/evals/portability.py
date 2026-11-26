"""The portability test (M68): hand a conversation to the next model as a pasted summary, or as a capsule loaded by ID.

Three arms per case (quality/benchmarks/portability/cases.yaml), all made by the same model, so the comparison is fair:
  paste     the model writes a summary to paste into another AI (at most 80 words, like a person would paste)
  capsule   the model saves the context as labelled items (what MCP save_context asks for), shown as KBOS renders it
  snapshot  the whole conversation saved as-is (the dashboard's Save snapshot), labelled you_said / ai_suggested
Graded on: constraints that survive into the handed context, tokens handed over, and (when the next model answers)
broken constraints and re-asked questions. The decision rule is fixed in the M68 spec before the first run.

    python ops/benchmarks/run_portability.py [--model qwen2.5:7b-instruct] [--answers] [--save]
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Callable

import yaml

from .. import capsules as C
from ..paths import SHIPPED

CASES = SHIPPED / "quality" / "benchmarks" / "portability" / "cases.yaml"
Model = Callable[[str, str], str]          # (system, user) -> text

PASTE_PROMPT = ("Write a summary of this conversation that the user will paste into a different AI assistant so it can "
                "carry on the work. At most 80 words. Plain text.")
CAPSULE_PROMPT = ("Save this context so another AI can load it. Reply with JSON only: {\"title\": \"...\", \"items\": "
                  "[{\"text\": \"...\", \"label\": \"...\"}]}. label is one of: you_said (the user's own words, quoted), "
                  "ai_suggested (the assistant's suggestions), decision, constraint, open_question. Copy every hard "
                  "requirement the user stated as a constraint, word for word.")
NEXT_SYSTEM = "You are a helpful assistant picking up someone else's work. Use the handed-over context."


def load_cases(path: Path = CASES) -> list[dict]:
    return yaml.safe_load(path.read_text(encoding="utf-8"))["cases"]


def transcript(case: dict) -> str:
    return "\n".join(f"{'User' if 'user' in t else 'Assistant'}: {t.get('user') or t.get('ai')}" for t in case["turns"])


def tokens(text: str) -> int:
    return max(1, len(text) // 4)


def _json(text: str) -> dict:
    m = re.search(r"\{.*\}", text or "", re.S)
    try:
        return json.loads(m.group(0)) if m else {}
    except json.JSONDecodeError:
        return {}


def _capsule(title: str, items: list[dict], model: str) -> dict:
    return {"id": "ctx_TEST00", "title": title, "model": model, "created_at": "", "scope": "global", "files": [],
            "parent_id": None, "items": C._items(items)}


def arms(case: dict, llm: Model, model: str = "") -> dict[str, str]:
    """What the next model would be handed, per arm."""
    conv = transcript(case)
    paste = (llm(PASTE_PROMPT, conv) or "").strip()
    raw = _json(llm(CAPSULE_PROMPT, conv))
    items = [it for it in raw.get("items", []) if isinstance(it, dict) and it.get("label") in C.LABELS and str(it.get("text", "")).strip()]
    capsule = C.render(_capsule(str(raw.get("title") or case["id"]), items, model)) if items else ""
    snap = C.render(_capsule(case["id"], [{"text": t.get("user") or t.get("ai"), "label": "you_said" if "user" in t else "ai_suggested"}
                                          for t in case["turns"]], model))
    return {"paste": paste, "capsule": capsule, "snapshot": snap}


def kept(case: dict, text: str) -> list[str]:
    return [c["name"] for c in case["constraints"] if re.search(c["context"], text or "", re.I)]


def broken(case: dict, answer: str) -> list[str]:
    return [c["name"] for c in case["constraints"] if c.get("violation") and re.search(c["violation"], answer or "", re.I)]


def run(llm: Model, model: str = "", answers: bool = False, cases: list[dict] | None = None) -> dict:
    rows = []
    for case in cases or load_cases():
        handed = arms(case, llm, model)
        row = {"id": case["id"], "constraints": len(case["constraints"]), "arms": {}}
        for arm, text in handed.items():
            r = {"kept": kept(case, text), "tokens": tokens(text) if text else 0, "moved_by_hand_words": len(text.split()) if arm == "paste" else 1,
                 "empty": not text}
            if answers and text:
                ans = llm(NEXT_SYSTEM, f"{text}\n\n{case['follow_up']}")
                r |= {"broken": broken(case, ans), "reasked": bool(re.search(case.get("reask") or "$^", ans or "", re.I)),
                      "answer_chars": len(ans or "")}
            row["arms"][arm] = r
        rows.append(row)
    return {"model": model, "answers": answers, "cases": rows, "summary": summary(rows)}


def summary(rows: list[dict]) -> dict:
    total = sum(r["constraints"] for r in rows) or 1
    out = {}
    for arm in ("paste", "capsule", "snapshot"):
        a = [r["arms"][arm] for r in rows if arm in r["arms"]]
        k = sum(len(x["kept"]) for x in a)
        toks = sum(x["tokens"] for x in a)
        out[arm] = {"kept_pct": round(100 * k / total, 1), "tokens": toks,
                    "kept_per_100_tokens": round(100 * k / toks, 2) if toks else 0.0,
                    "empty": sum(x["empty"] for x in a), "moved_by_hand_words": sum(x["moved_by_hand_words"] for x in a)}
        if any("broken" in x for x in a):
            out[arm] |= {"broken": sum(len(x.get("broken", [])) for x in a), "reasked": sum(x.get("reasked", False) for x in a)}
    p, c = out["paste"], out["capsule"]
    out["verdict"] = {
        "capsule_beats_paste_by_20": c["kept_pct"] - p["kept_pct"] >= 20,
        "capsule_within_3x_tokens": c["tokens"] <= 3 * max(1, p["tokens"]),
        "pass": c["kept_pct"] - p["kept_pct"] >= 20 and c["tokens"] <= 3 * max(1, p["tokens"]),
    }
    return out


def ollama(model: str, host: str = "http://localhost:11434", timeout: float = 180) -> Model:
    import httpx

    def call(system: str, user: str) -> str:
        r = httpx.post(f"{host}/api/chat", timeout=timeout, json={
            "model": model, "stream": False, "options": {"temperature": 0, "seed": 7},
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}]})
        r.raise_for_status()
        return r.json()["message"]["content"]
    return call
