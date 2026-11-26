"""Run the M68 portability test on a local model through Ollama ($0).

    .venv/Scripts/python ops/benchmarks/run_portability.py [--model qwen2.5:7b-instruct] [--answers] [--save]

--answers also has the next model answer each case's follow-up (slower), so broken constraints and re-asked questions
are graded too. --save writes quality/benchmarks/portability/results/<date>-<model>.json.
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "app" / "src"))
from kbos.evals import portability as P  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default="qwen2.5:7b-instruct")
    ap.add_argument("--answers", action="store_true")
    ap.add_argument("--save", action="store_true")
    a = ap.parse_args()
    res = P.run(P.ollama(a.model), a.model, answers=a.answers)
    for arm, s in res["summary"].items():
        print(f"{arm:9} {s}")
    if a.save:
        out = ROOT / "quality" / "benchmarks" / "portability" / "results" / f"{date.today()}-{a.model.replace(':', '-').replace('/', '-')}.json"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(res, indent=1, ensure_ascii=False), encoding="utf-8")
        print(f"saved {out.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
