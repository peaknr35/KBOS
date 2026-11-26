"""Build the KBOS package for PyPI (M64), without uploading it.

    .venv/Scripts/python ops/scripts/build_release.py [--out dist-release]

A pip-installed KBOS has no repo around it, so the package carries what ships with KBOS in `kbos/_bundle/`: the
factory rules, plugins, eval cases, the trust benchmark cases, VERSION, CHANGELOG, .env.example (all from
`git ls-files`, so nothing private or untracked such as your settings.toml can get in), plus the built dashboard
(`app/web/dist`, built first if missing). It then runs `python -m build` and `twine check`, and removes the bundle.
Publishing (`twine upload`) is the owner's step.
"""

from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BUNDLE = ROOT / "app" / "src" / "kbos" / "_bundle"
SHIP = ["factory", "app/plugins", ".claude/skills", "quality/evals/cases", "quality/evals/contextlab", "quality/benchmarks/trust/cases.yaml",
        "VERSION", "changelog/CHANGELOG.md", ".env.example"]


def tracked(paths: list[str]) -> list[str]:
    out = subprocess.run(["git", "-c", "safe.directory=*", "ls-files", "--", *paths], cwd=ROOT, capture_output=True,
                         text=True, check=True).stdout
    return [f for f in out.splitlines() if f]


def stage() -> int:
    shutil.rmtree(BUNDLE, ignore_errors=True)
    files = tracked(SHIP)
    for f in files:
        dst = BUNDLE / f
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(ROOT / f, dst)
    dist = ROOT / "app" / "web" / "dist"
    if not (dist / "index.html").is_file():
        subprocess.run("npm run build", cwd=ROOT / "app" / "web", shell=True, check=True)
    shutil.copytree(dist, BUNDLE / "app" / "web" / "dist")
    return len(files)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(ROOT / "dist-release"))
    a = ap.parse_args()
    n = stage()
    print(f"bundled {n} shipped files + the built dashboard into kbos/_bundle")
    try:
        subprocess.run([sys.executable, "-m", "build", "--outdir", a.out], cwd=ROOT, check=True)
        subprocess.run([sys.executable, "-m", "twine", "check", f"{a.out}/*"], cwd=ROOT, check=True)   # twine expands the glob
    finally:
        shutil.rmtree(BUNDLE, ignore_errors=True)
        shutil.rmtree(ROOT / "build", ignore_errors=True)
    print(f"built into {a.out}. Check it: a fresh venv, pip install the .whl, kbos install, kbos doctor. Upload is your step.")


if __name__ == "__main__":
    main()
