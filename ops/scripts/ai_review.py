"""The GitHub check behind .github/workflows/ai-review.yml: the same review as `kbos review`, run on a pull request.

It fails closed (exit 1): a critical finding, a key in an added line, a model or API error, a rate limit, output that
isn't the promised JSON, missing settings, a diff too large, or files the reviewer didn't read. Hosted reviewers often
report a skipped or rate-limited review as passing; here a review that didn't happen never counts as one.
Any OpenAI-compatible /v1 endpoint works: repo variables REVIEW_BASE_URL and REVIEW_MODEL, secret REVIEW_API_KEY."""

import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "app" / "src"))
from kbos.review import core  # noqa: E402  (standard library only: no install needed)

MAX = int(os.getenv("REVIEW_MAX_DIFF_CHARS", "120000"))


def comment(body: str) -> None:
    tok, repo, pr = os.getenv("GITHUB_TOKEN"), os.getenv("REPO"), os.getenv("PR_NUMBER")
    if not (tok and repo and pr):
        print(body)
        return
    req = urllib.request.Request(f"https://api.github.com/repos/{repo}/issues/{pr}/comments", method="POST",
                                 data=json.dumps({"body": body[:65000]}).encode(),
                                 headers={"Authorization": f"Bearer {tok}", "Accept": "application/vnd.github+json"})
    try:
        urllib.request.urlopen(req, timeout=30).close()
    except (urllib.error.URLError, OSError) as exc:
        print(f"::warning::could not post the review comment: {exc}")


def block(why: str) -> None:
    print(f"::error::{why}")
    comment(f"### AI review: BLOCKED\n{why}\n\nFix the cause and push again. A skipped review is not a pass.")
    sys.exit(1)


def ask(diff: str, intent: str = "") -> str:
    url, model, key = os.getenv("REVIEW_BASE_URL", "").rstrip("/"), os.getenv("REVIEW_MODEL"), os.getenv("REVIEW_API_KEY")
    if not (url and model and key):
        block("Review not configured: set REVIEW_BASE_URL and REVIEW_MODEL (repo variables) and REVIEW_API_KEY (secret).")
    prompt = (ROOT / "factory" / "config" / "review" / "prompt.md").read_text(encoding="utf-8")
    body = {"model": model, "temperature": 0, "messages": [{"role": "system", "content": prompt},
                                                            {"role": "user", "content": (f"<intent>\n{intent}\n</intent>\n" if intent else "")
                                                             + "<diff>\n" + diff + "\n</diff>"}]}
    req = urllib.request.Request(f"{url}/chat/completions", data=json.dumps(body).encode(), method="POST",
                                 headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=600) as r:
            return json.load(r)["choices"][0]["message"]["content"]
    except urllib.error.HTTPError as exc:
        block(f"Model call failed (HTTP {exc.code}). Rate limits and outages block on purpose.")
    except (urllib.error.URLError, OSError, KeyError, ValueError) as exc:
        block(f"Model call failed ({type(exc).__name__}). Treated as not reviewed.")
    return ""


def main() -> None:
    spec = [f"{os.environ['BASE_SHA']}...{os.environ['HEAD_SHA']}"]
    files = core.changed(spec)
    if not files:
        comment("### AI review: passed — no reviewable files changed.")
        return
    diff = core.diff_text(spec, files)
    if len(diff) > MAX:
        block(f"The diff is {len(diff):,} characters (limit {MAX:,}). Split it: big AI-written changes are where debt hides.")
    try:
        data = core.parse(ask(diff, core.intent(spec)))
    except core.ReviewBlocked as exc:
        block(f"{exc}. Treated as not reviewed.")
    why = core.verdict(data, core.secrets_added(diff))
    comment(core.render(data, why))
    if why:
        print("::error::" + " · ".join(why))
        sys.exit(1)


if __name__ == "__main__":
    main()
