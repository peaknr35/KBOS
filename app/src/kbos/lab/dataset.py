"""Build the adapter dataset from episodes (M30). It teaches *behaviour*, not facts:

- a 👍 answer that cited its evidence → (question + the cited passages) → that answer: read the evidence, cite it;
- a 👍 answer with no citations (KBOS said it couldn't find it) → (question + no evidence) → that answer: abstain;
- 👎 answers are never targets. Your corrections are facts, so they go to memory, not into the model.

The evidence is always in the prompt, so the model learns to use what it's given rather than to memorise. Secrets and
personal details are masked, near-duplicate questions are dropped, and the split (train / validation / held-out) is
deterministic by question, so the held-out set never leaks into training."""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

from ..logging_setup import looks_secret
from . import lab_dir

SYSTEM = ("You answer from the evidence given. Cite passages as [S1], [S2]. If the evidence doesn't answer the "
          "question, say so plainly instead of guessing.")
EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+")
PHONE = re.compile(r"\+?\d[\d ().-]{7,}\d")


def mask(text: str) -> str:
    text = EMAIL.sub("[email]", text or "")
    text = PHONE.sub("[phone]", text)
    return " ".join("[secret]" if looks_secret(w) else w for w in text.split(" "))


def _bucket(question: str, s) -> str:
    h = int(hashlib.sha256(question.lower().encode()).hexdigest()[:8], 16) / 0xFFFFFFFF
    return "heldout" if h < s.lab.holdout_share else "val" if h < s.lab.holdout_share + s.lab.val_share else "train"


def examples(svc) -> list[dict]:
    """One example per 👍 answer episode, from the stored answer and the passages it cited."""
    conn = svc.db.conn
    out, seen = [], set()
    for ep in conn.execute("SELECT ref, task FROM episodes WHERE kind='answer' AND outcome='good' ORDER BY created_at").fetchall():
        msg = conn.execute("SELECT content, citations FROM messages WHERE id=?", (ep["ref"],)).fetchone()
        if not msg or not msg["content"]:
            continue
        question = mask(ep["task"])
        key = " ".join(sorted(set(re.findall(r"[a-z0-9]{3,}", question.lower()))))
        if key in seen:
            continue
        seen.add(key)
        cites = json.loads(msg["citations"] or "[]")
        evidence = "\n".join(f"[{c.get('id')}] {c.get('title', '')}: {mask(c.get('passage', ''))[:1200]}" for c in cites)
        out.append({"system": SYSTEM, "prompt": f"<evidence>\n{evidence or '(no evidence found)'}\n</evidence>\n\n{question}",
                    "answer": mask(msg["content"]), "behaviour": "cite" if cites else "abstain", "episode": ep["ref"]})
    return out


def build(svc) -> dict:
    """Write train / val / heldout JSONL under data/lab/datasets/<hash>/. Returns the manifest."""
    s = svc.settings
    items = examples(svc)
    parts: dict[str, list[dict]] = {"train": [], "val": [], "heldout": []}
    for it in items:
        parts[_bucket(it["prompt"].rsplit("\n\n", 1)[-1], s)].append(it)
    blob = json.dumps(parts, sort_keys=True).encode()
    digest = hashlib.sha256(blob).hexdigest()
    d = lab_dir(s) / "datasets" / digest[:16]
    d.mkdir(parents=True, exist_ok=True)
    for name, rows_ in parts.items():
        (d / f"{name}.jsonl").write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows_), encoding="utf-8")
    manifest = {"hash": digest, "path": str(d), "counts": {k: len(v) for k, v in parts.items()},
                "behaviours": {b: sum(1 for i in items if i["behaviour"] == b) for b in ("cite", "abstain")}}
    (d / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    (lab_dir(s) / "latest-dataset.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return manifest


def latest(settings) -> dict | None:
    f = Path(settings.data_dir) / "lab" / "latest-dataset.json"
    return json.loads(f.read_text(encoding="utf-8")) if f.exists() else None
