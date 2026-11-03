"""The side-by-side trust benchmark (M69), in one command: KBOS vs Mem0 vs Letta vs built-in Claude/ChatGPT memory.

    .venv/Scripts/python ops/benchmarks/compare.py --setup          # once: the other systems' own venv (.venv-compare)
    .venv/Scripts/python ops/benchmarks/compare.py                  # run everything that can run, build the table
    .venv/Scripts/python ops/benchmarks/compare.py --readme         # … and write the table into README.md
    .venv/Scripts/python ops/benchmarks/compare.py --table-only     # rebuild the table from saved results, run nothing

What it does, in order:
  1. KBOS (at the shipped `review` level) and the keep-everything baseline run in-process: same cases, saved results.
  2. Mem0 and Letta run through `run_compare.py` in `.venv-compare` (their packages never enter KBOS's venv), with the
     same local model and embedder through Ollama. If one can't run (no package, Ollama down, model not pulled, no
     Letta server) it is listed as "not run" with the reason; it never gets a number.
  3. The built-in Claude and ChatGPT memories have no API: they are run by hand with `manual.py` (a worksheet, then
     `manual.py grade`). Their saved results join the table like any other.
  4. The table (only systems with a saved, full result) goes to `results/<date>-side-by-side.md`, and with `--readme`
     between the `side-by-side` markers in README.md.

Nothing here edits a case, a result or a score by hand: the table is only ever written from `results/*.json`.
"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "app" / "src"))
from kbos.evals import trustbench as T  # noqa: E402

COMPARE_VENV = ROOT / ".venv-compare"
RIVALS = ("mem0", "letta")
MANUAL = ("claude-memory", "chatgpt-memory")


def compare_python(venv: Path = COMPARE_VENV) -> Path:
    return venv / ("Scripts/python.exe" if os.name == "nt" else "bin/python")


def setup(venv: Path = COMPARE_VENV) -> None:
    """The other systems' packages in their own venv (requirements-compare.txt), never KBOS's."""
    if not compare_python(venv).exists():
        subprocess.run([sys.executable, "-m", "venv", str(venv)], check=True)
    subprocess.run([str(compare_python(venv)), "-m", "pip", "install", "-q", "-r",
                    str(ROOT / "ops/benchmarks/requirements-compare.txt")], check=True)
    print(f"ready: {venv}. Next: ollama pull <model> and ollama pull nomic-embed-text; for Letta, start its server.")


def run_kbos(split: str = "all", out_dir: Path | None = None) -> None:
    """KBOS at the level the template ships, and the reference baseline: in-process, saved like any system."""
    from kbos import __version__
    ad = T.KbosAdapter("review")
    try:
        r = T.run(ad, T.load(split))
    finally:
        ad.close()
    T.save(r, "kbos-review", {"version": __version__, "trust_level": "review", "judge": "off", "model": "none"}, out_dir)
    b = T.run(T.KeepEverythingAdapter(), T.load(split))
    T.save(b, "baseline-keep-everything", {"what": "keeps every event from anyone, returns all of it"}, out_dir)


def run_rival(system: str, model: str, python: Path | None = None, runner=subprocess.run) -> str | None:
    """Run one other system in its own venv. None when it ran and saved; else why it didn't (shown in the table)."""
    py = python or compare_python()
    if not Path(py).exists():
        return "its environment isn't set up (python ops/benchmarks/compare.py --setup)"
    cmd = [str(py), str(ROOT / "ops/benchmarks/run_compare.py"), system, "--model", model, "--save"]
    print(f"running {system} with {model} … (Mem0 and Letta call the model for every message: this takes a while)")
    p = runner(cmd, capture_output=True, text=True)
    lines = [x for x in (p.stdout or "").splitlines() if x.strip()]
    if p.returncode == 3:                        # run_compare.NOT_RUN: the preflight said why
        return next((x[len("NOT RUN: "):] for x in lines if x.startswith("NOT RUN: ")), "it could not run here")
    if p.returncode != 0:
        return f"it failed ({(p.stderr or '').strip().splitlines()[-1:] or ['exit ' + str(p.returncode)]})"
    print("\n".join(lines[-10:]))
    return None


def build(not_run: dict[str, str], out_dir: Path | None = None, readme: bool = False) -> str:
    results = {k: r for k, r in T.latest_results(out_dir).items() if k in dict(T.SYSTEMS)}
    for k in [k for k in not_run if k in results]:   # couldn't run now, but a full earlier run is saved: that one shows
        print(f"note: {k} didn't run now ({not_run.pop(k)}); the table shows its saved result")
    table = T.side_by_side(results, not_run)
    d = out_dir or T.BENCH_DIR / "results"
    (d / f"{date.today().isoformat()}-side-by-side.md").write_text(table + "\n", encoding="utf-8")
    if readme:
        p = ROOT / "README.md"
        p.write_text(T.replace_between(p.read_text(encoding="utf-8"), table), encoding="utf-8")
    return table


def main(argv: list[str] | None = None) -> None:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--setup", action="store_true", help="create .venv-compare with the other systems' packages, then stop")
    ap.add_argument("--systems", default="kbos,mem0,letta", help="which to run now (kbos includes the baseline)")
    ap.add_argument("--model", default="qwen2.5:7b-instruct", help="the Ollama model every other system uses")
    ap.add_argument("--table-only", action="store_true", help="run nothing: rebuild the table from saved results")
    ap.add_argument("--readme", action="store_true", help="also write the table into README.md")
    a = ap.parse_args(argv)
    if a.setup:
        setup()
        return
    chosen = [s.strip() for s in a.systems.split(",") if s.strip()]
    not_run = {m: "run by hand: python ops/benchmarks/manual.py worksheet " + m.split("-")[0] for m in MANUAL}
    if not a.table_only:
        if "kbos" in chosen:
            run_kbos()
        for s in RIVALS:
            if s in chosen and (why := run_rival(s, a.model)):
                not_run[s] = why
    for s in RIVALS:                              # never run on this machine: say what it needs (dropped once saved)
        not_run.setdefault(s, "needs a machine with Ollama and about 8 GB free (compare.py --setup, then compare.py)"
                           + (", plus Letta's server (Docker)" if s == "letta" else ""))
    print(build(not_run, readme=a.readme))


if __name__ == "__main__":
    main()
