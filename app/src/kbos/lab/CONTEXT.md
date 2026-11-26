# lab/ — the adapter lab: the learning ladder's last rung (M30)

One job: train a small adapter for a local model, **only** when memory and lessons have provably not fixed a
behaviour (citing, abstaining, a format), and ship it only if it beats the base model with no regression.
Why and when: `docs/concepts/learning.md`. Nothing here runs on its own.

| File | Owns |
|---|---|
| `__init__.py` | `status()`: six eligibility checks (behaviour failures, lessons tried, labelled episodes, held-out split, local model, your approval of this dataset); `approve()` |
| `dataset.py` | 👍 answer episodes → (question + cited passages) → answer; 👍 abstentions teach abstaining; 👎 never a target; secrets/emails/phones masked; dedupe; deterministic train / val / held-out split; `data/lab/datasets/<hash>/` |
| `judgments.py` | the decision log (M52): chat intent and memory-gate decisions (masked, no secrets) with outcomes from what you did (Search my notes, 👍, approve/forget a proposed memory) |
| `small.py` | small models for narrow jobs (M52): `evaluate` rules vs a few-shot local model on held-out labels, `classify_intent` once promoted; `kbos lab tasks|promote|demote` |
| `train.py` | QLoRA config sized for 6 GB + a training script for your own env (`[lab] train_python`, Unsloth); `run` refuses unless eligible, with a time limit |
| `release.py` | `compare` (beats the base on held-out AND no drop in abstain / citation / injection / memory evals), `release` (Ollama Modelfile `ADAPTER`, `kbos-tuned:vN`, manifest), `rollback` |

## Rules
- Facts are never trained (they live in memory, where you can see and delete them); the evidence is in every prompt.
- KBOS never installs CUDA or training packages; you install the training environment.
- Using the adapter is your setting (`[models] default = "ollama/kbos-tuned:vN"`), never automatic. Rollback restores the previous release.
- Outputs only under `data/lab/` (private).

## Work here (the contract)
- **Load:** this file, then only the file(s) the change needs (the table above says which).
- **Skip:** `../api/`, `../board/`, `../brains/`, `../capsules/` and the other sibling folders; anything this guide doesn't name.
- **Process:**
    1. Reproduce the behaviour in a test first, and see it fail.
    2. Change the one file; keep this folder's rules (above) true.
    3. Run Verify; update this guide if a file's job changed.
- **Outputs:** the changed code plus its test.
- **Human check:** The owner runs the verify command and tries the one behaviour that changed; it must do what the change said, and nothing else may differ.

## Verify
`.venv/Scripts/python -m pytest -q quality/tests/unit/runtime/test_lab.py`
