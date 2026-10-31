"""Fail when a tracked file holds something that looks like a key or password (CI step "Secret scan", M54).

Uses the same patterns that mask logs and ingest (kbos.logging_setup.SECRET_PATTERNS). Tests may hold fake keys on
purpose: they are skipped, as are lock files, images and any line marked `not-a-secret`. Prints file:line only, never the value."""

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "app" / "src"))
from kbos.logging_setup import looks_like_key  # noqa: E402

SKIP = ("quality/tests/", "quality/evals/", "app/web/package-lock.json", ".png", ".jpg", ".ico", ".pdf", ".woff", ".woff2", ".svg")


def main() -> int:
    files = subprocess.check_output(["git", "-c", "safe.directory=*", "ls-files"], text=True, cwd=ROOT).splitlines()
    hits = []
    for f in files:
        if f.startswith(SKIP[:2]) or f.endswith(SKIP[2:]) or f in SKIP:
            continue
        try:
            text = (ROOT / f).read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue
        hits += [f"{f}:{n}" for n, line in enumerate(text.splitlines(), 1) if looks_like_key(line) and "not-a-secret" not in line]
    for h in hits:
        print(f"::error::looks like a key or password: {h}")
    print(f"secret scan: {len(files)} files, {len(hits)} hit(s)")
    return 1 if hits else 0


if __name__ == "__main__":
    sys.exit(main())
