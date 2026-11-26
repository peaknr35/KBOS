#!/usr/bin/env python3
"""
reviews_mine.py — Multi-source review mining for stage 10.

Pulls user complaints and praise from:
  - GitHub issues (REST v3)
  - Hacker News (Algolia public API, no auth)
  - Reddit (JSON API with optional OAuth)
  - Product Hunt (GraphQL v2, requires token)
  - YouTube comments on review videos (Data API v3, requires key)

Every quote stores source URL, date, upvotes. No fabricated reviews.
Sources without credentials are skipped and noted in output.

Stdlib only.

Usage:
    python reviews_mine.py \
        --product-name "<name>" \
        [--github owner/repo] \
        [--hn-query "search"] \
        [--reddit-query "search"] \
        [--reddit-subs sub1,sub2] \
        [--producthunt <slug>] \
        [--youtube-query "search"] \
        --out <output_dir>
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import os
import re
import sys
import time
import urllib.parse
import urllib.request
from collections import Counter
from dataclasses import dataclass, field, asdict
from datetime import datetime, timezone, timedelta
from pathlib import Path


UA = "repo-rebirth-reviews-mine/1.0"
SEVERITY_WORDS = {"crash", "broken", "charged", "lost", "unusable", "scam",
                  "security", "breach", "bug", "data loss", "stolen",
                  "expensive", "overpriced", "slow"}

SOURCE_WEIGHTS = {
    "github": 1.0,
    "hackernews": 0.9,
    "reddit": 0.8,
    "producthunt": 0.6,
    "youtube": 0.3,
}


@dataclass
class Quote:
    source: str
    url: str
    text: str
    author: str
    date: str          # ISO 8601
    upvotes: int
    sentiment: str     # complaint | praise | neutral
    raw_score: float = 0.0
    severity_mult: float = 1.0
    cluster: str = ""


def http_json(url: str, headers: dict | None = None) -> dict | list:
    h = {"User-Agent": UA, "Accept": "application/json"}
    if headers:
        h.update(headers)
    req = urllib.request.Request(url, headers=h)
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.loads(resp.read().decode("utf-8", errors="replace"))


EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
PHONE_RE = re.compile(r"(?<!\d)(?:\+?\d{1,3}[\s.-]?)?\(?\d{3}\)?[\s.-]?\d{3}[\s.-]?\d{4}(?!\d)")


def scrub(text: str) -> str:
    """Remove contact details that occasionally leak into public posts."""
    return PHONE_RE.sub("[phone removed]", EMAIL_RE.sub("[email removed]", text))


def recency_factor(date_iso: str) -> float:
    try:
        d = datetime.fromisoformat(date_iso.replace("Z", "+00:00"))
    except Exception:
        return 0.5
    now = datetime.now(timezone.utc)
    days = (now - d).days
    if days < 30:
        return 1.0
    if days < 180:
        return 0.7
    if days < 365:
        return 0.4
    return 0.2


def severity(text: str) -> float:
    low = text.lower()
    return 1.5 if any(w in low for w in SEVERITY_WORDS) else 1.0


def classify(text: str) -> str:
    low = text.lower()
    pos = sum(1 for w in ("love", "great", "awesome", "amazing", "perfect",
                          "best", "fast", "clean", "simple") if w in low)
    neg = sum(1 for w in ("hate", "terrible", "broken", "bad", "slow",
                          "bug", "crash", "waste", "awful") if w in low)
    neg += sum(1 for w in SEVERITY_WORDS if w in low)
    if neg > pos:
        return "complaint"
    if pos > neg:
        return "praise"
    return "neutral"


# ---------- GitHub ----------

def mine_github(owner_repo: str, out: list[Quote]) -> None:
    token = os.environ.get("GITHUB_TOKEN")
    headers = {"Accept": "application/vnd.github+json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    # Pull open + closed issues, excluding PRs
    for state in ("open", "closed"):
        page = 1
        while page <= 5:  # cap at 5 pages (500 items) per state
            url = (f"https://api.github.com/repos/{owner_repo}/issues"
                   f"?state={state}&per_page=100&page={page}")
            try:
                data = http_json(url, headers=headers)
            except Exception as e:
                print(f"WARN: github page {page} {state}: {e}", file=sys.stderr)
                break
            if not isinstance(data, list) or not data:
                break
            for issue in data:
                if "pull_request" in issue:
                    continue
                text = (issue.get("title") or "") + "\n" + (issue.get("body") or "")[:2000]
                out.append(Quote(
                    source="github",
                    url=issue.get("html_url", ""),
                    text=text.strip(),
                    author=(issue.get("user") or {}).get("login", "[unknown]"),
                    date=issue.get("created_at", ""),
                    upvotes=issue.get("reactions", {}).get("+1", 0),
                    sentiment=classify(text),
                ))
            page += 1


# ---------- Hacker News ----------

def mine_hn(query: str, out: list[Quote]) -> None:
    for tag in ("story", "comment"):
        url = ("https://hn.algolia.com/api/v1/search?"
               f"query={urllib.parse.quote(query)}&tags={tag}&hitsPerPage=50")
        try:
            data = http_json(url)
        except Exception as e:
            print(f"WARN: HN {tag}: {e}", file=sys.stderr)
            continue
        for hit in data.get("hits", []):
            text = hit.get("title") or hit.get("story_title") or ""
            text += "\n" + (hit.get("comment_text") or hit.get("story_text") or "")[:1500]
            text = re.sub(r"<[^>]+>", "", text)  # strip HTML
            iso_date = hit.get("created_at") or ""
            out.append(Quote(
                source="hackernews",
                url=f"https://news.ycombinator.com/item?id={hit.get('objectID')}",
                text=text.strip(),
                author=hit.get("author") or "[unknown]",
                date=iso_date,
                upvotes=hit.get("points") or hit.get("num_comments") or 0,
                sentiment=classify(text),
            ))


# ---------- Reddit ----------

def mine_reddit(query: str, subs: list[str] | None, out: list[Quote]) -> None:
    client_id = os.environ.get("REDDIT_CLIENT_ID")
    client_secret = os.environ.get("REDDIT_CLIENT_SECRET")
    headers = {"User-Agent": UA}

    if client_id and client_secret:
        try:
            auth_req = urllib.request.Request(
                "https://www.reddit.com/api/v1/access_token",
                data=b"grant_type=client_credentials",
                headers={
                    "User-Agent": UA,
                    "Authorization": "Basic " + __import__("base64").b64encode(
                        f"{client_id}:{client_secret}".encode()).decode(),
                },
                method="POST",
            )
            with urllib.request.urlopen(auth_req, timeout=15) as r:
                token = json.loads(r.read().decode())["access_token"]
            headers["Authorization"] = f"Bearer {token}"
        except Exception as e:
            print(f"WARN: reddit auth: {e}", file=sys.stderr)

    # Search globally and per subreddit
    targets = [None] + (subs or [])
    for sub in targets:
        if sub:
            url = f"https://oauth.reddit.com/r/{sub}/search.json?q={urllib.parse.quote(query)}&restrict_sr=1&limit=50"
            if "Authorization" not in headers:
                url = f"https://www.reddit.com/r/{sub}/search.json?q={urllib.parse.quote(query)}&restrict_sr=1&limit=50"
        else:
            url = f"https://www.reddit.com/search.json?q={urllib.parse.quote(query)}&limit=50"
        try:
            data = http_json(url, headers=headers)
        except Exception as e:
            print(f"WARN: reddit {sub}: {e}", file=sys.stderr)
            continue
        for child in data.get("data", {}).get("children", []):
            d = child.get("data", {})
            text = (d.get("title") or "") + "\n" + (d.get("selftext") or "")[:1500]
            created = d.get("created_utc")
            iso_date = datetime.fromtimestamp(created, timezone.utc).isoformat() if created else ""
            out.append(Quote(
                source="reddit",
                url="https://reddit.com" + d.get("permalink", ""),
                text=text.strip(),
                author=d.get("author") or "[unknown]",
                date=iso_date,
                upvotes=int(d.get("score") or 0),
                sentiment=classify(text),
            ))


# ---------- Product Hunt ----------

def mine_producthunt(slug: str, out: list[Quote]) -> None:
    token = os.environ.get("PRODUCTHUNT_TOKEN")
    if not token:
        print("INFO: skipping Product Hunt (no PRODUCTHUNT_TOKEN)", file=sys.stderr)
        return
    query = """
    query($slug: String!) {
      post(slug: $slug) {
        comments(first: 100) {
          edges { node { body user { name } createdAt votesCount url } }
        }
      }
    }
    """
    req = urllib.request.Request(
        "https://api.producthunt.com/v2/api/graphql",
        data=json.dumps({"query": query, "variables": {"slug": slug}}).encode(),
        headers={
            "User-Agent": UA,
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "Accept": "application/json",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            data = json.loads(r.read().decode())
    except Exception as e:
        print(f"WARN: product hunt: {e}", file=sys.stderr)
        return
    for edge in data.get("data", {}).get("post", {}).get("comments", {}).get("edges", []):
        n = edge["node"]
        text = n.get("body") or ""
        out.append(Quote(
            source="producthunt",
            url=n.get("url", ""),
            text=text.strip(),
            author=(n.get("user") or {}).get("name") or "[unknown]",
            date=n.get("createdAt", ""),
            upvotes=int(n.get("votesCount") or 0),
            sentiment=classify(text),
        ))


# ---------- YouTube ----------

def mine_youtube(query: str, out: list[Quote]) -> None:
    api_key = os.environ.get("YOUTUBE_API_KEY")
    if not api_key:
        print("INFO: skipping YouTube (no YOUTUBE_API_KEY)", file=sys.stderr)
        return
    # 1) search for top review videos
    search_url = ("https://www.googleapis.com/youtube/v3/search?part=snippet"
                  f"&q={urllib.parse.quote(query + ' review')}"
                  f"&type=video&maxResults=10&key={api_key}")
    try:
        search = http_json(search_url)
    except Exception as e:
        print(f"WARN: youtube search: {e}", file=sys.stderr)
        return
    for item in search.get("items", []):
        video_id = item.get("id", {}).get("videoId")
        if not video_id:
            continue
        # 2) pull top comments
        comments_url = ("https://www.googleapis.com/youtube/v3/commentThreads"
                        f"?part=snippet&videoId={video_id}&maxResults=50&order=relevance"
                        f"&key={api_key}")
        try:
            comments = http_json(comments_url)
        except Exception:
            continue
        for c in comments.get("items", []):
            top = c.get("snippet", {}).get("topLevelComment", {}).get("snippet", {})
            text = top.get("textDisplay", "")
            text = re.sub(r"<[^>]+>", "", text)
            out.append(Quote(
                source="youtube",
                url=f"https://youtube.com/watch?v={video_id}",
                text=text.strip(),
                author=top.get("authorDisplayName") or "[unknown]",
                date=top.get("publishedAt", ""),
                upvotes=int(top.get("likeCount") or 0),
                sentiment=classify(text),
            ))


# ---------- Scoring + clustering ----------

STOP = set("the a an and or but if then of to in on at for with by from is are was were be been being this that these those it its as not no".split())


def tokens(text: str) -> list[str]:
    return [w for w in re.findall(r"[a-z]{3,}", text.lower()) if w not in STOP]


def score_and_rank(quotes: list[Quote]) -> None:
    for q in quotes:
        base = SOURCE_WEIGHTS.get(q.source, 0.5)
        upv = math.log2(1 + max(q.upvotes, 0))
        rec = recency_factor(q.date)
        sev = severity(q.text)
        q.severity_mult = sev
        q.raw_score = round(base * upv * rec * sev, 4)


def cluster_by_theme(quotes: list[Quote], top_k: int = 10) -> dict[str, list[Quote]]:
    """Cheap clustering: group by top co-occurring tokens."""
    # pick top tokens across complaints
    tok_counter: Counter = Counter()
    for q in quotes:
        if q.sentiment == "complaint":
            tok_counter.update(set(tokens(q.text)))
    top_tokens = [t for t, _ in tok_counter.most_common(top_k * 3)]

    clusters: dict[str, list[Quote]] = {}
    assigned: set[int] = set()
    for t in top_tokens:
        group = []
        for i, q in enumerate(quotes):
            if i in assigned:
                continue
            if t in tokens(q.text):
                group.append(q)
                q.cluster = t
                assigned.add(i)
        if len(group) >= 2:
            clusters[t] = group
        if len(clusters) >= top_k:
            break
    # Leftovers
    leftover = [q for i, q in enumerate(quotes) if i not in assigned]
    if leftover:
        clusters["other"] = leftover
        for q in leftover:
            q.cluster = "other"
    return clusters


def dedupe(quotes: list[Quote]) -> list[Quote]:
    seen: set[str] = set()
    out = []
    for q in quotes:
        key = hashlib.sha256(re.sub(r"\s+", " ", q.text[:200].lower()).encode()).hexdigest()
        if key in seen:
            continue
        seen.add(key)
        out.append(q)
    return out


# ---------- Output ----------

def write_outputs(out_dir: Path, quotes: list[Quote], clusters: dict[str, list[Quote]],
                  product_name: str) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)

    # reviews-raw.json
    (out_dir / "reviews-raw.json").write_text(
        json.dumps([asdict(q) for q in quotes], indent=2), encoding="utf-8")

    # complaints-ranked.csv
    complaints = [q for q in quotes if q.sentiment == "complaint"]
    complaints.sort(key=lambda q: q.raw_score, reverse=True)
    with (out_dir / "complaints-ranked.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["cluster", "source", "score", "upvotes", "date", "author", "text", "url"])
        for q in complaints:
            w.writerow([q.cluster, q.source, q.raw_score, q.upvotes, q.date,
                        q.author, q.text[:300].replace("\n", " "), q.url])

    # praise-ranked.csv
    praise = [q for q in quotes if q.sentiment == "praise"]
    praise.sort(key=lambda q: q.raw_score, reverse=True)
    with (out_dir / "praise-ranked.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["cluster", "source", "score", "upvotes", "date", "author", "text", "url"])
        for q in praise:
            w.writerow([q.cluster, q.source, q.raw_score, q.upvotes, q.date,
                        q.author, q.text[:300].replace("\n", " "), q.url])

    # positioning.md
    top_complaints = complaints[:10]
    top_praise = praise[:5]
    lines = [
        f"# Positioning Angle — alternative to {product_name}",
        "",
        "## What users love about the original (DO NOT break)",
    ]
    for q in top_praise:
        lines.append(f"- _{q.text[:180]}_ — [{q.source}]({q.url})")
    lines += ["", "## Top complaints (your wedge)"]
    for q in top_complaints:
        lines.append(f"- _{q.text[:180]}_ — [{q.source}]({q.url}) · score {q.raw_score}")
    lines += ["", "## Suggested positioning",
              f"- Keep: the strengths users consistently cite above",
              f"- Fix: the top 3 complaint clusters above",
              f"- Lead with: whichever cluster pairs the highest severity with the most recent date",
              f"- Avoid naming the competitor on the public landing page (legal risk)"]
    (out_dir / "positioning.md").write_text("\n".join(lines), encoding="utf-8")

    # fix-backlog.csv
    with (out_dir / "fix-backlog.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["theme", "complaint_count", "top_score", "suggested_fix", "effort"])
        for theme, group in clusters.items():
            comps = [g for g in group if g.sentiment == "complaint"]
            if not comps:
                continue
            w.writerow([theme, len(comps), round(max(c.raw_score for c in comps), 3),
                        f"Address pattern: '{theme}' (see complaints-ranked.csv)", "M"])


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--product-name", required=True)
    p.add_argument("--github", help="owner/repo")
    p.add_argument("--hn-query")
    p.add_argument("--reddit-query")
    p.add_argument("--reddit-subs", help="comma-separated")
    p.add_argument("--producthunt", help="slug")
    p.add_argument("--youtube-query")
    p.add_argument("--out", type=Path, required=True)
    args = p.parse_args()

    quotes: list[Quote] = []
    if args.github:
        print(f"Mining GitHub {args.github}...", file=sys.stderr)
        mine_github(args.github, quotes)
    if args.hn_query:
        print(f"Mining HN '{args.hn_query}'...", file=sys.stderr)
        mine_hn(args.hn_query, quotes)
    if args.reddit_query:
        print(f"Mining Reddit '{args.reddit_query}'...", file=sys.stderr)
        subs = args.reddit_subs.split(",") if args.reddit_subs else None
        mine_reddit(args.reddit_query, subs, quotes)
    if args.producthunt:
        print(f"Mining Product Hunt '{args.producthunt}'...", file=sys.stderr)
        mine_producthunt(args.producthunt, quotes)
    if args.youtube_query:
        print(f"Mining YouTube '{args.youtube_query}'...", file=sys.stderr)
        mine_youtube(args.youtube_query, quotes)

    for q in quotes:
        q.text = scrub(q.text)
    quotes = [q for q in quotes if q.url]  # no source URL, no quote
    quotes = dedupe(quotes)
    score_and_rank(quotes)
    clusters = cluster_by_theme(quotes)
    write_outputs(args.out, quotes, clusters, args.product_name)

    counts = Counter(q.source for q in quotes)
    print(f"Collected {len(quotes)} quotes: {dict(counts)}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    for _s in (sys.stdin, sys.stdout, sys.stderr):  # Windows consoles/pipes default to cp1252
        if _s is not None and hasattr(_s, "reconfigure"):
            _s.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
