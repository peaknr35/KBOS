"""The solo stand-in for a second reviewer on high-risk paths (GitHub check `sensitive-gate`).

GitHub won't let you approve your own pull request, so CODEOWNERS alone can't gate a one-person repo. When a pull
request touches a sensitive path (kbos.review.core.SENSITIVE), its description must contain every checklist line,
ticked: "- [x] I read every changed line in the sensitive files myself", and the other three in core.CHECKLIST."""

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "app" / "src"))
from kbos.review import core  # noqa: E402

files = core.changed([f"{os.environ['BASE_SHA']}...{os.environ['HEAD_SHA']}"])
hits = core.sensitive(files)
if not hits:
    print("No sensitive paths touched.")
    sys.exit(0)
print("Sensitive files:\n  " + "\n  ".join(hits))
missing = core.signed(os.getenv("PR_BODY") or "")
if missing:
    print("::error::A sensitive change needs this checklist, ticked, in the pull request description:")
    for c in missing:
        print(f"- [ ] {c}")
    sys.exit(1)
print("Sensitive checklist complete.")
