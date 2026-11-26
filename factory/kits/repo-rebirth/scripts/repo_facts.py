#!/usr/bin/env python3
"""
repo_facts.py — extract verifiable facts about a codebase WITHOUT running it.

Feeds the quick-reverse prompt (quick_prompt.py) and its scorer
(prompt_score.py). Where a README-only approach guesses at what a project
does, this reads the code's own declarations:

  stack        languages by file count, frameworks/libraries from manifests
  entrypoints  package.json main/bin/scripts, pyproject scripts, __main__, main.go,
               Cargo bins, Dockerfile CMD
  routes       Next.js app/ + pages/ (from paths), API route methods, Express,
               Fastify, Flask, FastAPI, Django, Rails, Go net/http, Hono
  cli          argparse sub-commands/flags, click/typer commands, commander, cobra
  models       Prisma models + fields, SQL CREATE TABLE, Drizzle tables,
               SQLAlchemy/Django/SQLModel/Pydantic classes, Zod objects, TS types in schema files
  env          .env.example keys + env reads in code
  integrations third-party services inferred from deps and env names
  behaviours   test names (describe/it/test/def test_*) — what the authors verify
  structure    top-level folders with file counts
  safety       a "lite" scan of every file read (full scan is stage 02)

Sources (nothing is extracted to disk, nothing is executed):
  - a local directory
  - a .tar.gz archive, read in memory
  - GitHub: metadata + full recursive tree (1 call) + up to --max-files key
    files via the API (gh CLI fallback). Supports .../tree/<ref>/<subdir> URLs.

Usage:
    python repo_facts.py <dir | archive.tar.gz | github-url | owner/repo> --out facts.json
        [--subdir path] [--ref HEAD] [--max-files 80]
"""

from __future__ import annotations

import argparse
import fnmatch
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tarfile
import urllib.error
import urllib.parse
import urllib.request
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath

sys.path.insert(0, str(Path(__file__).resolve().parent))
import scan_repo  # noqa: E402  (lite safety scan reuses its rules)
import guardrails  # noqa: E402  (game detection, licence detection)

VERSION = "1.0.0"
API = "https://api.github.com"
SKIP_DIRS = {".git", "node_modules", "dist", "build", "target", "__pycache__", ".next", ".venv",
             "venv", "vendor", "coverage", ".turbo", ".cache", "out"}
MAX_FILE_BYTES = 300_000
MAX_TOTAL_BYTES = 6_000_000

LANG_EXT = {".py": "Python", ".ts": "TypeScript", ".tsx": "TypeScript", ".js": "JavaScript", ".jsx": "JavaScript",
            ".mjs": "JavaScript", ".cjs": "JavaScript", ".go": "Go", ".rs": "Rust", ".rb": "Ruby", ".php": "PHP",
            ".java": "Java", ".kt": "Kotlin", ".swift": "Swift", ".cs": "C#", ".cpp": "C++", ".cc": "C++",
            ".c": "C", ".h": "C", ".dart": "Dart", ".vue": "Vue", ".svelte": "Svelte", ".ex": "Elixir",
            ".scala": "Scala", ".lua": "Lua", ".sql": "SQL", ".css": "CSS", ".scss": "CSS", ".html": "HTML"}

# dependency name -> (label, category)
KNOWN = {
    "next": ("Next.js", "framework"), "react": ("React", "ui"), "vue": ("Vue", "ui"), "nuxt": ("Nuxt", "framework"),
    "svelte": ("Svelte", "ui"), "@sveltejs/kit": ("SvelteKit", "framework"), "astro": ("Astro", "framework"),
    "solid-js": ("Solid", "ui"), "@angular/core": ("Angular", "framework"), "remix": ("Remix", "framework"),
    "@remix-run/node": ("Remix", "framework"), "express": ("Express", "server"), "fastify": ("Fastify", "server"),
    "hono": ("Hono", "server"), "@nestjs/core": ("NestJS", "server"), "koa": ("Koa", "server"),
    "electron": ("Electron", "desktop"), "@tauri-apps/api": ("Tauri", "desktop"), "react-native": ("React Native", "mobile"),
    "expo": ("Expo", "mobile"), "tailwindcss": ("Tailwind CSS", "styling"), "@shadcn/ui": ("shadcn/ui", "styling"),
    "prisma": ("Prisma", "orm"), "@prisma/client": ("Prisma", "orm"), "drizzle-orm": ("Drizzle", "orm"),
    "mongoose": ("Mongoose/MongoDB", "orm"), "typeorm": ("TypeORM", "orm"), "sequelize": ("Sequelize", "orm"),
    "@supabase/supabase-js": ("Supabase", "backend-service"), "firebase": ("Firebase", "backend-service"),
    "stripe": ("Stripe", "payments"), "@stripe/stripe-js": ("Stripe", "payments"),
    "openai": ("OpenAI API", "ai"), "@anthropic-ai/sdk": ("Anthropic API", "ai"), "ai": ("Vercel AI SDK", "ai"),
    "langchain": ("LangChain", "ai"), "@langchain/core": ("LangChain", "ai"),
    "next-auth": ("NextAuth/Auth.js", "auth"), "@auth/core": ("Auth.js", "auth"), "@clerk/nextjs": ("Clerk", "auth"),
    "zod": ("Zod", "validation"), "trpc": ("tRPC", "api"), "@trpc/server": ("tRPC", "api"), "graphql": ("GraphQL", "api"),
    "socket.io": ("Socket.IO", "realtime"), "ws": ("WebSockets", "realtime"), "redis": ("Redis", "data"),
    "ioredis": ("Redis", "data"), "pg": ("PostgreSQL", "data"), "mysql2": ("MySQL", "data"),
    "better-sqlite3": ("SQLite", "data"), "commander": ("Commander CLI", "cli"), "yargs": ("yargs CLI", "cli"),
    "vite": ("Vite", "build"), "vitest": ("Vitest", "test"), "jest": ("Jest", "test"), "playwright": ("Playwright", "test"),
    "@playwright/test": ("Playwright", "test"), "puppeteer": ("Puppeteer", "automation"),
    "resend": ("Resend email", "email"), "nodemailer": ("Nodemailer email", "email"),
    "zustand": ("Zustand", "state"), "@tanstack/react-query": ("TanStack Query", "state"), "redux": ("Redux", "state"),
    # python
    "django": ("Django", "framework"), "flask": ("Flask", "server"), "fastapi": ("FastAPI", "server"),
    "starlette": ("Starlette", "server"), "streamlit": ("Streamlit", "ui"), "gradio": ("Gradio", "ui"),
    "sqlalchemy": ("SQLAlchemy", "orm"), "sqlmodel": ("SQLModel", "orm"), "pydantic": ("Pydantic", "validation"),
    "celery": ("Celery", "jobs"), "click": ("Click CLI", "cli"), "typer": ("Typer CLI", "cli"), "rich": ("Rich", "cli"),
    "requests": ("requests", "http"), "httpx": ("httpx", "http"), "pandas": ("pandas", "data"), "numpy": ("NumPy", "data"),
    "torch": ("PyTorch", "ml"), "tensorflow": ("TensorFlow", "ml"), "transformers": ("Hugging Face Transformers", "ml"),
    "scikit-learn": ("scikit-learn", "ml"), "ultralytics": ("Ultralytics YOLO", "ml"), "opencv-python": ("OpenCV", "ml"),
    "pytest": ("pytest", "test"), "playwright-python": ("Playwright", "test"), "beautifulsoup4": ("BeautifulSoup", "scraping"),
    "selenium": ("Selenium", "automation"), "discord.py": ("discord.py", "bot"), "python-telegram-bot": ("Telegram bot", "bot"),
    # rust / go
    "tokio": ("Tokio", "runtime"), "axum": ("Axum", "server"), "actix-web": ("Actix Web", "server"), "clap": ("clap CLI", "cli"),
    "serde": ("Serde", "serialization"), "sqlx": ("SQLx", "orm"), "github.com/gin-gonic/gin": ("Gin", "server"),
    "github.com/spf13/cobra": ("Cobra CLI", "cli"), "github.com/labstack/echo/v4": ("Echo", "server"),
}
ENV_SERVICES = [("STRIPE", "Stripe"), ("OPENAI", "OpenAI API"), ("ANTHROPIC", "Anthropic API"), ("SUPABASE", "Supabase"),
                ("DATABASE_URL", "SQL database"), ("REDIS", "Redis"), ("GITHUB", "GitHub API"), ("GOOGLE", "Google APIs"),
                ("AWS", "AWS"), ("S3", "S3 storage"), ("RESEND", "Resend email"), ("SENDGRID", "SendGrid"),
                ("TWILIO", "Twilio"), ("CLERK", "Clerk"), ("FIREBASE", "Firebase"), ("OPENROUTER", "OpenRouter"),
                ("XAI", "xAI"), ("GROQ", "Groq"), ("POSTHOG", "PostHog"), ("SENTRY", "Sentry"), ("MONGO", "MongoDB"),
                ("UPSTASH", "Upstash"), ("PINECONE", "Pinecone"), ("DISCORD", "Discord"), ("SLACK", "Slack")]

TEST_PATH = r"(?:\.test\.|\.spec\.|(?:^|/)test_|_test\.|(?:^|/)tests?/|(?:^|/)tests?\.(?:js|mjs|cjs|ts|py)$)"

KEY_FILE_PATTERNS = [
    "README*", "readme*", "package.json", "pyproject.toml", "requirements*.txt", "setup.cfg", "Cargo.toml", "go.mod",
    "Gemfile", "composer.json", ".env.example", ".env.sample", ".env.template", "env.example", "docker-compose*.yml",
    "docker-compose*.yaml", "compose.yaml", "Dockerfile", "next.config.*", "vite.config.*", "schema.prisma",
    "*.sql", "models.py", "schemas.py", "schema.py", "urls.py", "routes.py", "views.py", "main.py", "app.py",
    "cli.py", "__main__.py", "server.py", "api.py", "manage.py", "main.go", "main.rs", "lib.rs",
    "route.ts", "route.js", "server.ts", "server.js", "index.ts", "index.js", "app.ts", "app.js", "cli.ts", "cli.js",
    "schema.ts", "schema.js", "types.ts", "models.ts", "db.ts", "*.test.*", "*.spec.*", "test.js", "test.ts", "test.mjs", "tests.py", "test_*.py", "*_test.py", "*_test.go",
    "config/routes.rb", "*.controller.ts", "*.module.ts", "manifest.json", "wrangler.toml", "vercel.json",
]


# ---------------------------------------------------------------- sources

class Source:
    label: str
    meta: dict
    def paths(self) -> list[str]: ...
    def read(self, path: str) -> str | None: ...


def _within(path: str, subdir: str | None) -> bool:
    return not subdir or path == subdir or path.startswith(subdir.rstrip("/") + "/")


class LocalSource(Source):
    def __init__(self, root: Path, subdir: str | None):
        self.root, self.subdir = root, subdir
        self.label, self.meta = str(root), {"kind": "local"}

    def paths(self):
        out = []
        for dp, dns, fns in os.walk(self.root, followlinks=False):
            dns[:] = [d for d in dns if d not in SKIP_DIRS]
            for f in fns:
                p = Path(dp) / f
                if p.is_symlink():
                    continue
                rel = p.relative_to(self.root).as_posix()
                if _within(rel, self.subdir):
                    out.append(rel)
        return sorted(out)

    def read(self, path):
        p = self.root / path
        try:
            if p.stat().st_size > MAX_FILE_BYTES:
                return None
            return p.read_bytes().decode("utf-8", errors="replace")
        except OSError:
            return None


class TarSource(Source):
    """Reads members straight from the archive in memory — nothing is written to disk."""
    def __init__(self, arc: Path, subdir: str | None):
        self.tar = tarfile.open(arc, "r:gz")
        self.members = {}
        for m in self.tar.getmembers():
            if not m.isfile():
                continue
            parts = PurePosixPath(m.name).parts[1:]
            if not parts or ".." in parts or any(p in SKIP_DIRS for p in parts):
                continue
            rel = "/".join(parts)
            if _within(rel, subdir):
                self.members[rel] = m
        self.label, self.meta = str(arc), {"kind": "archive"}

    def paths(self):
        return sorted(self.members)

    def read(self, path):
        m = self.members.get(path)
        if not m or m.size > MAX_FILE_BYTES:
            return None
        f = self.tar.extractfile(m)
        return f.read().decode("utf-8", errors="replace") if f else None


class GitHubSource(Source):
    def __init__(self, owner: str, repo: str, ref: str, subdir: str | None):
        self.owner, self.repo, self.subdir = owner, repo, subdir
        self.label = f"{owner}/{repo}" + (f"/{subdir}" if subdir else "")
        r = json.loads(self._get(f"repos/{owner}/{repo}"))
        self.meta = {"kind": "github", "full_name": r.get("full_name"), "description": r.get("description"),
                     "homepage": r.get("homepage"), "topics": r.get("topics", []), "stars": r.get("stargazers_count"),
                     "forks": r.get("forks_count"), "license": (r.get("license") or {}).get("spdx_id"),
                     "default_branch": r.get("default_branch"), "pushed_at": r.get("pushed_at"),
                     "created_at": r.get("created_at"), "language": r.get("language")}
        ref = r.get("default_branch") if ref in (None, "", "HEAD") else ref
        self.sha = json.loads(self._get(f"repos/{owner}/{repo}/commits/{urllib.parse.quote(ref, safe='')}"))["sha"]
        self.meta["commit"] = self.sha
        tree = json.loads(self._get(f"repos/{owner}/{repo}/git/trees/{self.sha}?recursive=1"))
        self.meta["tree_truncated"] = bool(tree.get("truncated"))
        # every file name, unfiltered: game engines often sit in build/ or ship as large bundles
        self.all_paths = [t["path"] for t in tree.get("tree", []) if t.get("type") == "blob" and _within(t["path"], subdir)]
        self._paths = sorted(t["path"] for t in tree.get("tree", []) if t.get("type") == "blob"
                             and t.get("size", 0) <= MAX_FILE_BYTES * 10
                             and not any(p in SKIP_DIRS for p in t["path"].split("/"))
                             and _within(t["path"], subdir))
        self._sizes = {t["path"]: t.get("size", 0) for t in tree.get("tree", []) if t.get("type") == "blob"}

    def _get(self, path: str, raw: bool = False) -> bytes:
        url = f"{API}/{path}"
        hdr = {"User-Agent": f"repo-rebirth-facts/{VERSION}",
               "Accept": "application/vnd.github.raw" if raw else "application/vnd.github+json"}
        if os.environ.get("GITHUB_TOKEN"):
            hdr["Authorization"] = f"Bearer {os.environ['GITHUB_TOKEN']}"
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=hdr), timeout=60) as r:
                # file bodies are capped; API JSON (the recursive tree of a big repo) must not be cut mid-string
                return r.read(MAX_FILE_BYTES * 20 if raw else 64 * 1024 * 1024)
        except urllib.error.HTTPError as e:
            if e.code in (401, 403, 404, 429) and shutil.which("gh"):
                cmd = ["gh", "api", path] + (["-H", "Accept: application/vnd.github.raw"] if raw else [])
                r = subprocess.run(cmd, capture_output=True, timeout=120)
                if r.returncode == 0:
                    return r.stdout
            raise

    def paths(self):
        return self._paths

    def read(self, path):
        if self._sizes.get(path, 0) > MAX_FILE_BYTES:
            return None
        try:
            enc = urllib.parse.quote(path)
            return self._get(f"repos/{self.owner}/{self.repo}/contents/{enc}?ref={self.sha}", raw=True).decode("utf-8", errors="replace")
        except Exception:
            return None


def open_source(target: str, subdir: str | None, ref: str) -> Source:
    p = Path(target).expanduser()
    if p.is_dir():
        return LocalSource(p, subdir)
    if p.is_file() and re.search(r"\.(tar\.gz|tgz)$", p.name):
        return TarSource(p, subdir)
    owner, repo, ref2, sub2 = parse_github(target)
    return GitHubSource(owner, repo, ref2 or ref, subdir or sub2)


def parse_github(target: str) -> tuple[str, str, str | None, str | None]:
    """owner/repo, https://github.com/o/r(.git), .../tree/<ref>/<subdir>, .../blob/<ref>/<file>"""
    t = re.sub(r"^https?://(www\.)?github\.com/", "", target.strip().rstrip("/")).removesuffix(".git")
    parts = [p for p in t.split("/") if p]
    if len(parts) < 2:
        raise SystemExit(f"Can't interpret target: {target}")
    ref = sub = None
    if len(parts) >= 4 and parts[2] in ("tree", "blob"):
        ref = parts[3]
        if len(parts) > 4:
            sub = "/".join(parts[4:])
            if parts[2] == "blob":
                sub = "/".join(parts[4:-1]) or None
    return parts[0], parts[1], ref, sub


# ---------------------------------------------------------------- selection

def pick_files(paths: list[str], max_files: int) -> list[str]:
    def score(p: str) -> int:
        name = p.rsplit("/", 1)[-1]
        depth = p.count("/")
        s = 0
        for i, pat in enumerate(KEY_FILE_PATTERNS):
            if fnmatch.fnmatch(name, pat) or fnmatch.fnmatch(p, pat):
                s = 1000 - i * 5
                break
        if not s:
            if re.search(r"(?:^|/)(?:routes?|api|controllers?|handlers?|commands?|cmd|models?|schemas?)/", p) and \
               Path(name).suffix in LANG_EXT:
                s = 400
            else:
                return -1
        if name.lower().startswith("readme") and depth == 0:
            s += 5000
        if name in ("package.json", "pyproject.toml", "Cargo.toml", "go.mod") and depth == 0:
            s += 4000
        return s - depth * 20
    ranked = sorted((p for p in paths if score(p) > 0), key=lambda p: (-score(p), p))
    # keep diversity: at most 25 test files
    out, tests = [], 0
    for p in ranked:
        if re.search(TEST_PATH, p):
            if tests >= 25:
                continue
            tests += 1
        out.append(p)
        if len(out) >= max_files:
            break
    return out


# ---------------------------------------------------------------- extractors

def next_routes(paths: list[str]) -> list[dict]:
    routes = []
    for p in paths:
        m = re.match(r"^(?:src/)?app/(.*?)(?:/)?(page|route)\.(?:tsx|ts|jsx|js|mdx)$", p)
        if m:
            segs = [s for s in m.group(1).split("/") if s and not (s.startswith("(") and s.endswith(")")) and not s.startswith("@")]
            url = "/" + "/".join(re.sub(r"^\[\[?\.\.\.(\w+)\]\]?$", r"*\1", re.sub(r"^\[(\w+)\]$", r":\1", s)) for s in segs)
            routes.append({"path": url or "/", "kind": "page" if m.group(2) == "page" else "api", "file": p})
            continue
        m = re.match(r"^(?:src/)?pages/(.*)\.(?:tsx|ts|jsx|js)$", p)
        if m and not re.search(r"(?:^|/)_(?:app|document|error)$", m.group(1)):
            url = "/" + re.sub(r"(?:^|/)index$", "", m.group(1))
            url = re.sub(r"\[(\w+)\]", r":\1", url)
            routes.append({"path": url.rstrip("/") or "/", "kind": "api" if m.group(1).startswith("api/") else "page", "file": p})
    return routes


ROUTE_RX = [
    ("express", re.compile(r"\b(?:app|router|server|api|r)\.(get|post|put|patch|delete|all)\(\s*['\"`](/[^'\"`]*)['\"`]")),
    ("fastapi/flask", re.compile(r"@(?:app|router|api|bp|blueprint)\.(get|post|put|patch|delete|route)\(\s*['\"](/[^'\"]*)['\"]")),
    ("django", re.compile(r"\b(?:re_)?path\(\s*r?['\"]\^?([^'\"]*)['\"]")),
    ("hono/elysia", re.compile(r"\b(?:app|api)\.(get|post|put|patch|delete)\(\s*['\"](/[^'\"]*)['\"]")),
    ("go", re.compile(r"\b(?:HandleFunc|Handle|GET|POST|PUT|DELETE|PATCH)\(\s*\"(/[^\"]*)\"")),
    ("rails", re.compile(r"^\s*(get|post|put|patch|delete|resources?)\s+['\":]([\w/:]+)", re.M)),
]


def code_routes(files: dict[str, str]) -> list[dict]:
    out = []
    for path, text in files.items():
        if path.endswith(("route.ts", "route.js")):
            for m in re.finditer(r"export\s+(?:async\s+)?(?:function|const)\s+(GET|POST|PUT|PATCH|DELETE)\b", text):
                out.append({"method": m.group(1), "file": path, "path": None, "framework": "next-api"})
        for fw, rx in ROUTE_RX:
            if fw == "django" and not path.endswith("urls.py"):
                continue
            if fw == "rails" and not path.endswith("routes.rb"):
                continue
            for m in rx.finditer(text):
                g = m.groups()
                if fw in ("django",):
                    out.append({"method": "ANY", "path": "/" + g[0].lstrip("^/").rstrip("$"), "file": path, "framework": fw})
                elif fw == "go":
                    out.append({"method": "ANY", "path": g[0], "file": path, "framework": fw})
                else:
                    out.append({"method": g[0].upper(), "path": g[1], "file": path, "framework": fw})
    return out


def merge_routes(fs_routes: list[dict], code: list[dict]) -> list[dict]:
    """One entry per (path); Next.js route.ts methods attach to their file's URL; duplicates collapse."""
    by_file = {r["file"]: r for r in fs_routes}
    out: dict[str, dict] = {}
    for r in fs_routes:
        out[r["path"]] = {"path": r["path"], "kind": r["kind"], "methods": [], "file": r["file"]}
    for c in code:
        if c["framework"] == "next-api":
            fr = by_file.get(c["file"])
            if fr:
                m = out[fr["path"]]["methods"]
                if c["method"] not in m:
                    m.append(c["method"])
            continue
        key = c["path"]
        e = out.setdefault(key, {"path": key, "kind": "api", "methods": [], "file": c["file"]})
        if c["method"] not in e["methods"]:
            e["methods"].append(c["method"])
    return sorted(out.values(), key=lambda r: (r["kind"] != "page", r["path"]))


def cli_commands(files: dict[str, str], pkg: dict, pyproject: str) -> list[dict]:
    cmds = []
    for b in (pkg.get("bin") or {}) if isinstance(pkg.get("bin"), dict) else ([pkg["name"]] if pkg.get("bin") and pkg.get("name") else []):
        cmds.append({"name": b, "kind": "binary"})
    for m in re.finditer(r"^\[project\.scripts\](.*?)(?=^\[|\Z)", pyproject, re.S | re.M):
        for s in re.finditer(r"^([\w.-]+)\s*=", m.group(1), re.M):
            cmds.append({"name": s.group(1), "kind": "binary"})
    for path, t in files.items():
        for m in re.finditer(r"add_parser\(\s*['\"]([\w-]+)['\"]", t):
            cmds.append({"name": m.group(1), "kind": "subcommand", "file": path})
        for m in re.finditer(r"@(?:\w+\.)?command\((?:\s*['\"]([\w-]+)['\"])?[^)]*\)\s*\n\s*(?:async\s+)?def\s+(\w+)", t):
            cmds.append({"name": (m.group(1) or m.group(2)).replace("_", "-"), "kind": "subcommand", "file": path})
        for m in re.finditer(r"\.command\(\s*['\"]([\w-]+)", t):
            cmds.append({"name": m.group(1), "kind": "subcommand", "file": path})
        for m in re.finditer(r"Use:\s*\"([\w-]+)", t):
            cmds.append({"name": m.group(1), "kind": "subcommand", "file": path})
        for m in re.finditer(r"add_argument\(\s*['\"](--[\w-]+)['\"]", t):
            cmds.append({"name": m.group(1), "kind": "flag", "file": path})
        for m in re.finditer(r"\.option\(\s*['\"](?:-\w,\s*)?(--[\w-]+)", t):
            cmds.append({"name": m.group(1), "kind": "flag", "file": path})
    seen, out = set(), []
    for c in cmds:
        k = (c["name"], c["kind"])
        if k not in seen:
            seen.add(k)
            out.append(c)
    return out[:80]


def _top_level_split(s: str) -> list[str]:
    """Split a column list on commas that are not inside parentheses."""
    out, depth, cur = [], 0, []
    for ch in s:
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
        if ch == "," and depth == 0:
            out.append("".join(cur))
            cur = []
        else:
            cur.append(ch)
    out.append("".join(cur))
    return out


LIB_ENTRY_NAMES = ("index.js", "index.ts", "index.mjs", "index.cjs", "__init__.py", "lib.rs")


def library_api(files: dict[str, str], readme_text: str, pkg: dict) -> list[dict]:
    """Public functions of a library: signatures from README API headings, plus exported functions."""
    api: list[dict] = []
    seen: set[str] = set()

    def add(name: str, sig: str, source: str) -> None:
        if name.lower() not in seen and len(api) < 40:
            seen.add(name.lower())
            api.append({"name": name, "signature": sig, "source": source})

    for h in re.findall(r"^#{2,4}\s+(.+)$", readme_text or "", re.M):
        h = h.strip().strip("`").strip()
        m = re.fullmatch(r"(?:new\s+)?([A-Za-z_$][\w$]*(?:\.[A-Za-z_$][\w$]*)*)\s*\(([^()]{0,80})\)(?:\s*[:=-].*)?", h)
        if m:
            add(m.group(1), f"{m.group(1)}({m.group(2).strip()})", "readme")
    entries = {str(pkg.get(k)).lstrip("./") for k in ("main", "module") if isinstance(pkg.get(k), str)}
    for path, t in files.items():
        if path not in entries and path.rsplit("/", 1)[-1] not in LIB_ENTRY_NAMES:
            continue
        for m in re.finditer(r"export\s+(?:default\s+)?(?:async\s+)?function\s*\*?\s*([A-Za-z_$][\w$]*)\s*\(([^)]{0,80})\)", t):
            add(m.group(1), f"{m.group(1)}({' '.join(m.group(2).split())})", "code")
        for m in re.finditer(r"^pub\s+fn\s+(\w+)\s*(?:<[^>]*>)?\(([^)]{0,80})\)", t, re.M):
            add(m.group(1), f"{m.group(1)}({' '.join(m.group(2).split())})", "code")
        if path.endswith("__init__.py"):
            allm = re.search(r"__all__\s*=\s*[\[(](.*?)[\])]", t, re.S)
            for name in re.findall(r"['\"](\w+)['\"]", allm.group(1) if allm else ""):
                add(name, f"{name}(...)", "code")
    return api


def data_models(files: dict[str, str]) -> list[dict]:
    models = []
    for path, t in files.items():
        for m in re.finditer(r"^model\s+(\w+)\s*\{(.*?)^\}", t, re.M | re.S):
            fields = [f.split()[0] for f in m.group(2).strip().splitlines() if f.strip() and not f.strip().startswith(("@@", "//"))]
            models.append({"name": m.group(1), "fields": fields[:20], "source": "prisma", "file": path})
        for m in re.finditer(r"CREATE TABLE(?: IF NOT EXISTS)?\s+[`\"']?(?:\w+\.)?(\w+)[`\"']?\s*\((.*?)\);", t, re.I | re.S):
            if m.group(1).startswith("_"):      # Prisma implicit join tables, _prisma_migrations
                continue
            cols = []
            for c in _top_level_split(m.group(2)):   # commas inside PRIMARY KEY (a, b) are not columns
                c = c.strip()
                if not c or re.match(r"(?:PRIMARY|FOREIGN|UNIQUE|CONSTRAINT|CHECK|INDEX|KEY)\b", c, re.I):
                    continue
                col = c.split()[0].strip('`"[]')
                if re.fullmatch(r"\w+", col):
                    cols.append(col)
            models.append({"name": m.group(1), "fields": cols[:20], "source": "sql", "file": path})
        for m in re.finditer(r"(?:export\s+const\s+)(\w+)\s*=\s*(?:pgTable|sqliteTable|mysqlTable)\(\s*['\"](\w+)['\"]", t):
            models.append({"name": m.group(2), "fields": [], "source": "drizzle", "file": path})
        for m in re.finditer(r"^class\s+(\w+)\(([^)]*(?:Base|models\.Model|SQLModel|BaseModel|Document|db\.Model)[^)]*)\):\s*\n((?:\s{4}.*\n?){1,40})", t, re.M):
            fields = re.findall(r"^\s{4}(\w+)\s*[:=]", m.group(3), re.M)
            fields = [f for f in fields if not f.startswith("_") and f not in ("class", "Meta", "model_config")]
            models.append({"name": m.group(1), "fields": fields[:20], "source": m.group(2).split(".")[-1].strip(), "file": path})
        for m in re.finditer(r"(?:export\s+)?const\s+(\w+?)(?:Schema)?\s*=\s*z\.object\(\s*\{(.*?)\}\s*\)", t, re.S):
            fields = re.findall(r"^\s*(\w+)\s*:", m.group(2), re.M)
            models.append({"name": m.group(1), "fields": fields[:20], "source": "zod", "file": path})
        if re.search(r"(?:types|schema|models?)\.(?:ts|d\.ts)$", path):
            for m in re.finditer(r"export\s+(?:interface|type)\s+(\w+)\s*(?:=\s*)?\{(.*?)\n\}", t, re.S):
                fields = re.findall(r"^\s*(\w+)\??\s*:", m.group(2), re.M)
                models.append({"name": m.group(1), "fields": fields[:20], "source": "typescript", "file": path})
    seen, out = set(), []
    for m in models:
        if m["name"].lower() not in seen:
            seen.add(m["name"].lower())
            out.append(m)
    return out[:60]


def env_vars(files: dict[str, str]) -> dict[str, list[str]]:
    declared, used = set(), set()
    for path, t in files.items():
        name = path.rsplit("/", 1)[-1]
        if name.startswith((".env", "env.")):
            declared |= set(re.findall(r"^\s*(?:export\s+)?([A-Z][A-Z0-9_]{2,})\s*=", t, re.M))
        used |= set(re.findall(r"(?:process\.env\.|import\.meta\.env\.|os\.environ(?:\.get)?\(?\[?['\"]|getenv\(['\"]|env::var\(\"|os\.Getenv\(\")([A-Z][A-Z0-9_]{2,})", t))
        if name.startswith("docker-compose") or name == "compose.yaml":
            used |= set(re.findall(r"^\s*-?\s*([A-Z][A-Z0-9_]{2,})\s*[:=]", t, re.M))
    return {"declared": sorted(declared), "used_in_code": sorted(used - declared)}


def test_behaviours(files: dict[str, str]) -> list[str]:
    out = []
    for path, t in files.items():
        if not re.search(TEST_PATH, path):
            continue
        for m in re.finditer(r"\b(?:it|test)\(\s*['\"`]([^'\"`]{6,100})['\"`]", t):
            out.append(m.group(1).strip())
        for m in re.finditer(r"def\s+test_(\w{4,80})", t):
            out.append(m.group(1).replace("_", " "))
        for m in re.finditer(r"func\s+Test(\w{3,60})\(", t):
            out.append(re.sub(r"(?<!^)(?=[A-Z])", " ", m.group(1)).lower())
    seen, uniq = set(), []
    for b in out:
        k = b.lower()
        if k not in seen:
            seen.add(k)
            uniq.append(b)
    return uniq[:60]


def readme_digest(text: str) -> dict:
    headings = [h.strip("# ").strip() for h in re.findall(r"^#{1,3}\s+.+$", text, re.M)][:30]
    body = re.sub(r"```.*?```", " ", text, flags=re.S)
    body = re.sub(r"<[^>]+>|!\[[^\]]*\]\([^)]*\)|\[([^\]]*)\]\([^)]*\)", r"\1", body)
    paras = [p.strip() for p in re.split(r"\n\s*\n", body) if len(p.strip()) > 60 and not p.strip().startswith(("#", "|", "-", "*", ">"))]
    bullets = [b.strip() for b in re.findall(r"^\s*[-*]\s+(.{8,140})$", body, re.M)][:25]
    words = re.findall(r"[a-z0-9']+", body.lower())
    shingles = {hashlib.sha1(" ".join(words[i:i + 8]).encode()).hexdigest()[:12] for i in range(max(0, len(words) - 7))}
    return {"headings": headings, "lead": paras[0][:400] if paras else "", "bullets": bullets,
            "shingle_hashes": sorted(shingles)[:4000], "word_count": len(words)}


def lite_safety(files: dict[str, str]) -> dict:
    findings: list = []
    for path, text in files.items():
        ext = Path(path).suffix.lower()
        scan_repo.apply_content_rules(path, ext, text, 1, findings)
        name = path.rsplit("/", 1)[-1]
        if name == "package.json":
            scan_repo.l2_package_json(path, text, Path("/nonexistent"), findings)
        if name == "setup.py":
            scan_repo.l2_python_setup(path, text, findings)
        scan_repo.l2_misc(path, name, text, findings)
        scan_repo.l6_unicode(path, ext, text, findings)
    sev = Counter(f.severity for f in findings)
    verdict = "RED" if sev["RED"] else "YELLOW" if sev["YELLOW"] else "CLEAR"
    return {"verdict": verdict, "coverage": f"lite — {len(files)} key files only; run stage 02 for a full scan",
            "findings": [{"severity": f.severity, "rule": f.rule, "path": f.path, "line": f.line, "why": f.why}
                         for f in findings if f.severity != "INFO"][:40]}


# ---------------------------------------------------------------- main

def extract(src: Source, max_files: int) -> dict:
    paths = src.paths()
    chosen = pick_files(paths, max_files)
    files: dict[str, str] = {}
    budget = MAX_TOTAL_BYTES
    for p in chosen:
        t = src.read(p)
        if t is None:
            continue
        budget -= len(t)
        if budget < 0:
            break
        files[p] = t

    langs = Counter(LANG_EXT[Path(p).suffix.lower()] for p in paths if Path(p).suffix.lower() in LANG_EXT)
    top = Counter(p.split("/")[0] if "/" in p else "(root)" for p in paths)

    pkg, deps = {}, {}
    pj = next((p for p in files if p.endswith("package.json") and p.count("/") == min((q.count("/") for q in files if q.endswith("package.json")), default=0)), None)
    if pj:
        try:
            pkg = json.loads(files[pj])
        except json.JSONDecodeError:
            pkg = {}
        for sec in ("dependencies", "devDependencies"):
            for k, v in (pkg.get(sec) or {}).items():
                deps[k] = {"version": str(v), "eco": "npm", "dev": sec == "devDependencies"}
    pyproject = files.get("pyproject.toml", "")
    for path, t in files.items():
        name = path.rsplit("/", 1)[-1]
        if re.match(r"requirements.*\.txt$", name):
            for line in t.splitlines():
                m = re.match(r"\s*([A-Za-z0-9_.\-]+)", line.split("#")[0])
                if m:
                    deps.setdefault(m.group(1).lower(), {"version": "", "eco": "pypi", "dev": "dev" in name})
        elif name == "pyproject.toml":
            for blk in re.findall(r"dependencies\s*=\s*\[(.*?)\]", t, re.S):
                for m in re.finditer(r"['\"]([A-Za-z0-9_.\-]+)", blk):
                    deps.setdefault(m.group(1).lower(), {"version": "", "eco": "pypi", "dev": False})
        elif name == "Cargo.toml":
            for sec in re.finditer(r"^\[(?:dev-)?dependencies\]\s*\n(.*?)(?=^\[|\Z)", t, re.S | re.M):
                for m in re.finditer(r"^([\w-]+)\s*=", sec.group(1), re.M):
                    deps.setdefault(m.group(1), {"version": "", "eco": "cargo", "dev": False})
        elif name == "go.mod":
            for m in re.finditer(r"^\s*(?:require\s+)?([\w./-]+\.[\w./-]+)\s+v[\d.]+", t, re.M):
                deps.setdefault(m.group(1), {"version": "", "eco": "go", "dev": False})

    stack = defaultdict(list)
    for d in deps:
        if d in KNOWN:
            label, cat = KNOWN[d]
            if label not in stack[cat]:
                stack[cat].append(label)

    env = env_vars(files)
    integ = []
    for key, label in ENV_SERVICES:
        if any(key in v for v in env["declared"] + env["used_in_code"]) and label not in integ:
            integ.append(label)
    for cat in ("payments", "ai", "auth", "backend-service", "email"):
        for label in stack.get(cat, []):
            if label not in integ:
                integ.append(label)

    entry = []
    if pkg:
        for k in ("main", "module"):
            if pkg.get(k):
                entry.append(f"package.json {k}: {pkg[k]}")
        for k in ("dev", "start", "build", "test"):
            if (pkg.get("scripts") or {}).get(k):
                entry.append(f"npm run {k}: {pkg['scripts'][k][:80]}")
    for p in paths:
        if re.search(r"(?:^|/)(?:__main__\.py|manage\.py|main\.go|src/main\.rs|cmd/[\w-]+/main\.go)$", p):
            entry.append(p)
    for p, t in files.items():
        if p.endswith("Dockerfile"):
            for m in re.finditer(r"^(?:CMD|ENTRYPOINT)\s+(.+)$", t, re.M):
                entry.append(f"Dockerfile: {m.group(1)[:80]}")

    readme_path = next((p for p in files if re.match(r"(?i)readme", p.rsplit('/', 1)[-1]) and p.count("/") == min(q.count('/') for q in files if re.match(r'(?i)readme', q.rsplit('/', 1)[-1]))), None)
    routes = merge_routes(next_routes(paths), code_routes(files))
    tests = [p for p in paths if re.search(TEST_PATH, p)]

    return {
        "facts_version": VERSION,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "source": {"label": src.label, **src.meta},
        "name": (src.meta.get("full_name") or pkg.get("name") or Path(src.label.rstrip("/")).name).split("/")[-1],
        "description": src.meta.get("description") or pkg.get("description") or
                       (re.search(r'^description\s*=\s*"([^"]+)"', pyproject, re.M) or [None, ""])[1],
        "counts": {"files": len(paths), "files_read": len(files), "test_files": len(tests)},
        "languages": dict(langs.most_common(8)),
        "stack": dict(stack),
        "dependencies": {k: v for k, v in list(deps.items())[:150]},
        "entrypoints": entry[:20],
        "scripts": dict(list((pkg.get("scripts") or {}).items())[:20]),
        "routes": routes[:120],
        "cli": cli_commands(files, pkg, pyproject),
        "models": data_models(files),
        "env": env,
        "integrations": integ,
        "behaviours": test_behaviours(files),
        "api": library_api(files, files.get(readme_path, "") if readme_path else "", pkg),
        "structure": dict(top.most_common(15)),
        "readme": readme_digest(files[readme_path]) if readme_path else {},
        "safety": lite_safety(files),
        "game": guardrails.detect_game(getattr(src, "all_paths", None) or paths, deps),
        "licence": src.meta.get("license") or next((guardrails.guess_spdx(src.read(p) or "") for p in paths
                                                    if re.fullmatch(r"(?i)(?:licen[cs]e|copying)(?:\.md|\.txt)?", p)), None),
        "files_read": sorted(files),
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("target")
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--subdir")
    ap.add_argument("--ref", default="HEAD")
    ap.add_argument("--max-files", type=int, default=80)
    a = ap.parse_args()
    src = open_source(a.target, a.subdir, a.ref)
    facts = extract(src, a.max_files)
    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.write_text(json.dumps(facts, indent=2), encoding="utf-8")
    print(f"Facts: {facts['counts']['files']} files, {len(facts['routes'])} routes, {len(facts['cli'])} cli, "
          f"{len(facts['models'])} models, {len(facts['behaviours'])} behaviours, safety {facts['safety']['verdict']}",
          file=sys.stderr)
    return 0


if __name__ == "__main__":
    for _s in (sys.stdin, sys.stdout, sys.stderr):  # Windows consoles/pipes default to cp1252
        if _s is not None and hasattr(_s, "reconfigure"):
            _s.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
