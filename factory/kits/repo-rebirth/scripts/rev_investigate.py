#!/usr/bin/env python3
"""
rev_investigate.py — answer "how does <feature> work in <app>?" with evidence.

    python rev_investigate.py <target> "How does search work?" [--project ~/my-app]
        [--runtime] [--probe "dune"] [--llm none|auto|anthropic|...] [--no-snapshot] [--json]

Pipeline (each step is recorded in the investigation's ledger):
  1 identify   what the target is (folder, ASAR, app install, binary, archive, repo, URL)
  2 safety     malware-scan the extracted code before reading it (scan_repo.py)
  3 inventory  build the static graph (rev_code.py) or binary facts (rev_native.py)
  4 locate     turn the question into terms and rank where the feature lives
  5 trace      follow it from what the user touches to where the data lives
  6 corroborate optional runtime: browser screenshots, the network calls typing makes
  7 explain    claims typed observed / inferred / unknown, each citing evidence IDs
  8 recreate   a clean-room plan for your own project (no copied code, lint-checked)
  9 verify     every citation is re-read from the bytes it came from
The target's code is never executed. Runtime mode runs it only in a browser
sandbox, only with --runtime, and never for a target the scan marked RED.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import rev_code  # noqa: E402
import rev_native  # noqa: E402
import rev_targets  # noqa: E402

VERSION = "5.0.0"

STOP = set("""a an the and or of to in on at for with by from how does do did is are was were be it its this that these those
what when where why which who work works working app application apps program feature features me my i you your
can could would should please explain show tell understand implemented implement inside use uses used using
like about into via get gets make makes happen happens then there their they them so if not""".split())

FEATURES = {
    "search": ["search", "find", "query", "filter", "match", "lookup", "fts", "fuzzy", "autocomplete", "suggest",
               "typeahead", "grep", "results", "index", "bm25", "rank"],
    "login": ["login", "signin", "auth", "authenticate", "session", "token", "oauth", "password", "jwt", "credential", "logout"],
    "sync": ["sync", "synchron", "replicat", "pull", "push", "conflict", "merge", "offline", "queue", "crdt"],
    "save": ["save", "persist", "store", "write", "autosave", "draft"],
    "export": ["export", "download", "pdf", "csv", "print", "share"],
    "import": ["import", "upload", "parse", "drop", "drag"],
    "clipboard": ["clipboard", "copy", "paste", "cut"],
    "notification": ["notification", "notify", "toast", "badge"],
    "theme": ["theme", "dark", "light", "appearance", "color"],
    "shortcut": ["shortcut", "hotkey", "keybinding", "accelerator", "keydown"],
    "update": ["update", "updater", "autoupdate", "release"],
    "payment": ["payment", "checkout", "billing", "subscription", "stripe", "invoice"],
    "encryption": ["encrypt", "decrypt", "cipher", "crypto", "keychain", "hash"],
    "undo": ["undo", "redo", "history"],
}

GLOSSARY = {
    "IPC": "inter-process communication: how two separate programs (here, the window and the background process) send each other messages",
    "preload": "a small script Electron runs before the page loads; it decides exactly which powers the page gets",
    "contextBridge": "Electron's safe doorway that lets the preload script hand the page a few named functions and nothing else",
    "main process": "the background part of an Electron app with full access to files, databases and the OS",
    "renderer": "the window you see; in Electron it is a web page",
    "FTS5": "SQLite's built-in full-text search engine; it keeps an index of words so lookups stay fast",
    "BM25": "a standard relevance score: rare words that appear often in a document count most",
    "debounce": "waiting until the user pauses typing before doing the work, so you don't search on every keystroke",
    "stemming": "reducing words to a root so 'running' and 'run' match",
    "import": "a function a binary borrows from a system library instead of containing itself",
    "string cross-reference": "a place in the machine code that points at a piece of text, which shows which function uses that text",
    "source map": "a file shipped next to minified code that maps it back to the original readable source",
    "IndexedDB": "a database built into the browser",
    "PLT": "a table of jumps a Linux program uses to call library functions",
}

LIB_GROUP_HINTS = {"search": {"flexsearch", "lunr", "elasticlunr", "fuse.js", "minisearch", "match-sorter", "algoliasearch",
                              "meilisearch", "@elastic/elasticsearch", "typesense", "@codemirror/search", "@vscode/ripgrep", "ripgrep"}}
NATIVE_GROUP_APIS = {
    "search": {"strstr", "strcasestr", "memmem", "regcomp", "regexec", "pcre2_compile_8", "pcre2_match_8", "fnmatch", "glob",
               "sqlite3_prepare_v2", "bsearch", "StrStrIW", "CFStringFind", "FindFirstFileW", "CompareStringW"},
    "login": {"SSL_connect", "curl_easy_perform", "SecItemCopyMatching", "CryptProtectData", "WinHttpSendRequest"},
    "clipboard": {"OpenClipboard", "GetClipboardData", "SetClipboardData"},
    "encryption": {"EVP_EncryptInit_ex", "EVP_DigestInit_ex", "CryptProtectData"},
}


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def sha(s: str | bytes) -> str:
    return hashlib.sha256(s.encode() if isinstance(s, str) else s).hexdigest()


def split_ident(name: str) -> list[str]:
    s = re.sub(r"([a-z0-9])([A-Z])", r"\1 \2", name)
    return [w.lower() for w in re.split(r"[^A-Za-z0-9]+", s) if w]


# ------------------------------------------------------------------ question → terms

def parse_question(q: str) -> dict:
    quoted = [m.group(1).lower() for m in re.finditer(r"[\"“']([^\"”']{2,60})[\"”']", q)]
    words = [w for w in re.findall(r"[a-zA-Z][a-zA-Z0-9_+.-]*", q.lower()) if w not in STOP and len(w) > 1]
    groups, expanded = [], []
    for w in words:
        for g, lst in FEATURES.items():
            if w == g or any(w.startswith(x) or x.startswith(w) and len(w) >= 4 for x in lst):
                if g not in groups:
                    groups.append(g)
    for g in groups:
        expanded += [x for x in FEATURES[g] if x not in words]
    primary = list(dict.fromkeys(quoted + words))
    feature = groups[0] if groups else (primary[0] if primary else "feature")
    return {"question": q, "primary": primary, "expanded": expanded, "groups": groups, "feature": feature}


def term_score(text: str, terms: dict) -> tuple[int, list[str]]:
    t = text.lower()
    hits, score = [], 0
    for w in terms["primary"]:
        if w in t:
            score += 3
            hits.append(w)
    for w in terms["expanded"]:
        if len(w) >= 4 and w in t or re.search(rf"\b{re.escape(w)}\b", t):
            score += 1
            hits.append(w)
    return score, hits


def name_score(name: str, terms: dict) -> int:
    parts = split_ident(name)
    s = 0
    for p in parts:
        if any(p == w or (len(w) >= 4 and p.startswith(w)) or (len(p) >= 4 and w.startswith(p)) for w in terms["primary"]):
            s += 5
        elif any(p == w or (len(w) >= 4 and p.startswith(w)) for w in terms["expanded"]):
            s += 2
    return s


# ------------------------------------------------------------------ evidence

class Evidence:
    def __init__(self):
        self.items: list[dict] = []
        self._key: dict = {}

    def add(self, kind: str, title: str, **kw) -> str:
        key = (kind, kw.get("file"), kw.get("line_start"), kw.get("line_end"), kw.get("offset"), kw.get("url"),
               title if kind in ("screenshot", "network", "disasm", "import", "library", "binary") else None)
        if key in self._key:
            return self._key[key]
        eid = f"E{len(self.items) + 1}"
        rec = {"id": eid, "kind": kind, "title": title, "method": kw.pop("method", "static"), **kw}
        if "excerpt" in rec:
            rec["excerpt_sha256"] = sha(json.dumps(rec["excerpt"], ensure_ascii=False))
        self.items.append(rec)
        self._key[key] = eid
        return eid


def code_excerpt(sf: rev_code.SrcFile, a: int, b: int, focus: list[int] | None = None, max_lines: int = 16) -> list[dict]:
    """Lines a..b; long spans keep the header plus the focus lines."""
    lines = sf.text.splitlines()
    if sf.minified:
        return []
    if b - a + 1 <= max_lines:
        rng = list(range(a, b + 1))
    else:
        keep = set(range(a, a + 3)) | {b}
        for f in focus or []:
            keep |= {f - 1, f, f + 1}
        rng = sorted(x for x in keep if a <= x <= b)[:max_lines + 6]
    return [{"n": n, "t": lines[n - 1][:220]} for n in rng if 0 < n <= len(lines)]


def minified_excerpt(sf: rev_code.SrcFile, pos: int, width: int = 160) -> list[dict]:
    a = max(0, pos - width // 3)
    line = sf.line_of(pos)
    return [{"n": line, "col": sf.col_of(a), "t": sf.text[a:a + width].replace("\n", " ")}]


def ev_code(E: Evidence, sf: rev_code.SrcFile, kind: str, title: str, a_line: int, b_line: int, pos: int | None = None,
            focus: list[int] | None = None) -> str:
    exc = minified_excerpt(sf, pos or 0) if sf.minified else code_excerpt(sf, a_line, b_line, focus)
    return E.add(kind, title, file=sf.rel, line_start=a_line, line_end=b_line, file_sha256=sf.sha256, excerpt=exc,
                 virtual=sf.virtual, provenance=sf.provenance, minified=sf.minified, tool="rev_code")


# ------------------------------------------------------------------ JS / source investigation

BUILTIN_ROOTS = {"console", "Math", "JSON", "Object", "Array", "Promise", "document", "window", "localStorage", "String",
                 "Number", "Date", "path", "fs", "process", "require", "setTimeout", "clearTimeout", "setInterval"}


def file_aliases(app: rev_code.App) -> dict:
    """Per file: variable name → library or element id."""
    out = {}
    for rel, sf in app.files.items():
        if sf.lang not in ("js", "ts"):
            continue
        al = {}
        for m in re.finditer(r"""(?:const|let|var)\s+(\{[^}]*\}|[\w$]+)\s*=\s*require\(\s*['"]([^'"]+)['"]\s*\)""", sf.text):
            for n in re.findall(r"[\w$]+", m.group(1).split(":")[-1] if ":" in m.group(1) else m.group(1)):
                al[n] = ("lib", m.group(2))
        for m in re.finditer(r"""import\s+([\w$]+|\{[^}]*\}|\*\s+as\s+[\w$]+)\s+from\s+['"]([^'"]+)['"]""", sf.text):
            for n in re.findall(r"[\w$]+", m.group(1).replace("* as", "")):
                if n != "as":
                    al[n] = ("lib", m.group(2))
        for m in re.finditer(r"""(?:const|let|var)\s+([\w$]+)\s*=\s*new\s+([\w$]+)\s*\(""", sf.text):
            if m.group(2) in al:
                al[m.group(1)] = al[m.group(2)]
        for m in re.finditer(r"""(?:const|let|var)\s+([\w$]+)\s*=\s*document\s*\.\s*(?:getElementById\(\s*['"]([^'"]+)|querySelector\(\s*['"]#?([^'"]+))""", sf.text):
            al[m.group(1)] = ("el", m.group(2) or m.group(3))
        out[rel] = al
    return out


def disp(name: str) -> str:
    m = re.match(r"<ipc(?:Main|Renderer)\.\w+ '([^']+)'>", name)
    if m:
        return f"the `{m.group(1)}` handler"
    m = re.match(r"<on (\w+)(?: (\w+))?>", name)
    if m:
        return f"the {m.group(1)} listener" + (f" on `{m.group(2)}`" if m.group(2) else "")
    if name.startswith("<"):
        return "an inline callback"
    return f"`{name}`"


def cap1(s: str) -> str:
    return s[:1].upper() + s[1:]


def describe_ui(u: dict) -> str:
    a = u["attrs"]
    what = {"input": "box", "textarea": "text area", "button": "button", "select": "menu", "form": "form"}.get(u["tag"], u["tag"])
    if a.get("type") == "search":
        what = "search box"
    label = a.get("placeholder") or a.get("aria-label") or u.get("text") or a.get("title") or (f"#{a['id']}" if a.get("id") else "")
    return f"“{label}” {what}" if label else what


def sql_facts(sqltext: str) -> list[str]:
    t = sqltext
    out = []
    m = re.search(r"CREATE\s+VIRTUAL\s+TABLE\s+(?:IF\s+NOT\s+EXISTS\s+)?(\w+)\s+USING\s+fts([345])\s*\(([^)]*)", t, re.I)
    if m:
        cols = [c.strip() for c in m.group(3).split(",") if "=" not in c and c.strip()]
        out.append(f"`{m.group(1)}` is an SQLite FTS{m.group(2)} full-text index over {', '.join(cols) or 'its columns'}")
        tk = re.search(r"tokenize\s*=\s*['\"]?([\w\s]+)", t, re.I)
        if tk and "porter" in tk.group(1):
            out.append("it uses the Porter stemmer, so different endings of an English word match (searching “run” also finds “running”)")
        if tk and "unicode61" in tk.group(1):
            out.append("its unicode61 tokenizer folds case and strips accents by default")
        if tk and "trigram" in tk.group(1):
            out.append("its trigram tokenizer allows substring matches anywhere in a word")
    if re.search(r"\bMATCH\b", t, re.I):
        out.append("the query uses full-text MATCH, so it looks words up in the index instead of scanning every row")
    m = re.search(r"bm25\s*\(\s*\w+\s*((?:,\s*[\d.]+\s*)+)\)", t, re.I)
    if m:
        w = [x.strip() for x in m.group(1).split(",") if x.strip()]
        out.append(f"results are ranked by BM25 relevance with column weights {', '.join(w)} (higher weight counts more)")
    elif re.search(r"ORDER\s+BY\s+rank", t, re.I):
        out.append("results are ranked by FTS relevance (BM25 by default)")
    if re.search(r"snippet\s*\(", t, re.I):
        mk = re.search(r"snippet\s*\([^)]*?'([^']*)'\s*,\s*'([^']*)'", t)
        out.append("each result carries a short highlighted excerpt around the match" + (f" (wrapped in {mk.group(1)}…{mk.group(2)})" if mk else ""))
    if re.search(r"highlight\s*\(", t, re.I):
        out.append("matches are highlighted in the returned text")
    if re.search(r"LIKE\s+['\"]?%|LIKE\s+\?", t, re.I):
        out.append("it uses LIKE pattern matching, which scans rows rather than using a word index")
    m = re.search(r"LIMIT\s+(\d+|\?)", t, re.I)
    if m:
        out.append("the number of results is capped" + (f" at {m.group(1)}" if m.group(1) != "?" else " by a parameter"))
    return out


def timeout_ms(body: str) -> re.Match | None:
    """Delay of the first setTimeout(..., N) even when its callback spans many lines."""
    m = re.search(r"setTimeout\s*\(", body)
    if not m:
        return None
    masked = rev_code.mask_js(body)
    depth, i = 0, m.end() - 1
    for i in range(m.end() - 1, min(len(masked), m.end() + 6000)):
        if masked[i] == "(":
            depth += 1
        elif masked[i] == ")":
            depth -= 1
            if depth == 0:
                break
    return re.search(r",\s*(\d{2,5})\s*\)$", body[m.start():i + 1])


class _At:
    def __init__(self, m, base):
        self._m, self._b = m, base

    def start(self):
        return self._b + self._m.start()

    def groups(self):
        return self._m.groups()


class TimeoutRx:
    def search(self, body):
        m = re.search(r"setTimeout\s*\(", body)
        t = timeout_ms(body)
        return _At(t, m.start()) if t and m else None


IDIOMS = [
    ("debounce", TimeoutRx(), "waits {0} ms after the last keystroke before acting (a debounce)"),
    ("url_limit", re.compile(r"[?&]limit=(\d+)"), "asks the server for at most {0} results"),
    ("min_length", re.compile(r"\.length\s*<\s*(\d+)"), "ignores input shorter than {0} characters"),
    ("cap", re.compile(r"Math\.min\s*\([^,]+,\s*(\d+)\s*\)"), "never returns more than {0} results"),
    ("default", re.compile(r"limit\)?\s*\|\|\s*(\d+)|\{\s*limit\s*:\s*(\d+)"), "asks for {0} results by default"),
    ("lower", re.compile(r"\.toLower(?:Locale)?Case\s*\(\)"), "compares text in lower case, so matching ignores capitals"),
    ("contains", re.compile(r"\.(?:includes|indexOf)\s*\("), "checks whether the text contains the query"),
    ("prefix", re.compile(r"\.startsWith\s*\("), "matches from the start of the text (prefix match)"),
    ("words", re.compile(r"\.split\s*\(\s*/\\s\+/"), "splits the query into separate words"),
    ("fts_prefix", re.compile(r"\"\*|'\*'|`\*|\"\$\{\w+\}\"\*"), "treats the last word as a prefix, so partial words match while you type"),
    ("all_words", re.compile(r"join\s*\(\s*['\"` ]+AND\s*['\"` ]+\)"), "requires every word to match (joined with AND)"),
    ("accents", re.compile(r"normalize\s*\(\s*['\"]NF[KD]"), "removes accents so “café” matches “cafe”"),
    ("sort", re.compile(r"\.sort\s*\("), "sorts the results"),
    ("render", re.compile(r"\.innerHTML\s*=|appendChild\s*\(|\.textContent\s*=|createElement\s*\("), "builds the result list in the page"),
    ("strip", re.compile(r"replace\s*\(\s*/\[[^\]]*\]/g\s*,\s*''\s*\)"), "strips special characters from the query before using it"),
    ("hotkey", re.compile(r"key\s*===?\s*['\"](\w)['\"]"), "a keyboard shortcut (Ctrl/Cmd + {0}) jumps to it"),
]


def investigate_code(app: rev_code.App, ident: dict, terms: dict, E: Evidence, log) -> dict:
    files = app.files
    aliases = file_aliases(app)
    by_name: dict[str, list] = {}
    for f in app.functions:
        if not f.name.startswith("<"):
            by_name.setdefault(f.name.split(".")[-1], []).append(f)
    imports_of: dict[str, set] = {}
    for i in app.imports:
        if i.get("resolved"):
            imports_of.setdefault(i["file"], set()).add(i["resolved"])
    prefer_virtual = {Path(f.rel.replace("__recovered__/", "")).name for f in files.values() if f.virtual}

    # ---- score
    scores: dict[str, dict] = {}
    for f in app.functions:
        sf = files[f.file]
        if sf.minified and Path(f.file).name.replace(".min", "") in prefer_virtual:
            continue
        body = sf.text[f.start:f.end]
        s, hits = term_score(body[:6000], terms)
        ns = name_score(f.name, terms)
        sc = ns + min(s, 12)
        for c in f.calls:
            if c.get("arg"):
                sc += term_score(c["arg"], terms)[0]
        if sc > 0:
            scores[f.id] = {"score": sc, "why": sorted(set(hits))[:6] + (["name"] if ns else [])}
    ui_hits = []
    for idx, u in enumerate(app.ui):
        text = " ".join([u.get("text", "")] + [str(v) for v in u["attrs"].values()])
        s, hits = term_score(text, terms)
        if u["tag"] != "string" and s:
            ui_hits.append((s + (3 if u["attrs"].get("type") == "search" else 0), idx, hits))
    ui_hits.sort(reverse=True)
    chan_hits = sorted({i["channel"] for i in app.ipc if term_score(i["channel"], terms)[0] or name_score(i["channel"], terms)})

    # ---- graph
    fn_by_id = {f.id: f for f in app.functions}

    def resolve_call(f: rev_code.Fn, c: dict) -> rev_code.Fn | None:
        root = c["callee"].split(".")[0]
        if root in BUILTIN_ROOTS and "." in c["callee"] and not c["callee"].startswith("window."):
            return None
        cands = by_name.get(c["name"], [])
        if not cands:
            return None
        if "." in c["callee"] and root not in ("this",):
            al = aliases.get(f.file, {}).get(root)
            if al and al[0] == "lib":
                return None
            same = [x for x in cands if x.file == f.file and "." not in x.name]
            if not same:
                return None
        for pool in ([x for x in cands if x.file == f.file],
                     [x for x in cands if x.file in imports_of.get(f.file, set())], cands):
            pool = [x for x in pool if x.id != f.id]
            if pool:
                return sorted(pool, key=lambda x: (files[x.file].minified, x.end - x.start))[0]
        return None

    def bridge_for(c: dict):
        parts = c["callee"].split(".")
        if parts[0] == "window":
            parts = parts[1:]
        if len(parts) >= 2:
            for b in app.bridges:
                if b["world"] == parts[-2] and b["member"] == parts[-1]:
                    return b
        return None

    def handler_for(channel: str) -> tuple[dict, rev_code.Fn | None] | None:
        for i in app.ipc:
            if i["channel"] == channel and i["side"] == "main" and i["op"] in ("handle", "handleOnce", "on", "once"):
                fn = None
                if i.get("handler"):
                    fn = next((x for x in by_name.get(i["handler"], []) if x.file == i["file"]), None) or (by_name.get(i["handler"]) or [None])[0]
                if fn is None:
                    fn = next((x for x in app.functions if x.file == i["file"] and x.kind == "handler" and f"'{channel}'" in x.name), None)
                return i, fn
        return None

    def inside(fn: rev_code.Fn, items: list[dict]) -> list[dict]:
        return [x for x in items if x["file"] == fn.file and fn.start <= x.get("pos", -1) < fn.end]

    # ---- choose the entry
    chain: list[dict] = []
    claims: list[dict] = []
    visited: set[str] = set()
    facets: dict = {"entry": None, "boundary": [], "core": [], "store": [], "render": False, "libs": [], "idioms": {}}

    def fn_ev(fn: rev_code.Fn, focus: list[int] | None = None) -> str:
        sf = files[fn.file]
        return ev_code(E, sf, "code", f"{fn.name} ({fn.file}:{fn.line})", fn.line, fn.end_line, fn.start, focus)

    def line_ev(sf: rev_code.SrcFile, pos: int, title: str, kind: str = "code-line") -> str:
        ln = sf.line_of(pos)
        return ev_code(E, sf, kind, title, ln, ln, pos)

    def claim(text: str, typ: str, evs: list[str], conf: str = "high", step: int | None = None, tag: str = "") -> None:
        if any(c["text"] == text for c in claims):
            return
        claims.append({"id": f"C{len(claims) + 1}", "text": text, "type": typ, "evidence": [e for e in evs if e], "confidence": conf,
                       "step": step if step is not None else len(chain), "tag": tag})

    entry_fns: list[rev_code.Fn] = []
    for s, idx, hits in ui_hits[:3]:
        u = app.ui[idx]
        uid = u["attrs"].get("id")
        binds = []
        for b in app.bindings:
            tgt = b["target"]
            al = aliases.get(b["file"], {})
            el = al.get(tgt.split("(")[0].strip(), (None, None))
            bid = re.search(r"['\"`]#?([\w-]+)['\"`]", tgt)
            if uid and ((el[0] == "el" and el[1] == uid) or (bid and bid.group(1) == uid)):
                binds.append(b)
        if not binds:
            continue
        sfu = files[u["file"]]
        e_ui = line_ev(sfu, u["pos"], f"{describe_ui(u)} ({u['file']}:{u['line']})", "ui")
        facets["entry"] = describe_ui(u)
        chain.append({"kind": "ui", "label": describe_ui(u), "evidence": [e_ui], "where": f"{u['file']}:{u['line']}"})
        for b in binds:
            sfb = files[b["file"]]
            e_b = line_ev(sfb, b["pos"], f"{b['event']} listener ({b['file']}:{b['line']})", "binding")
            fn = None
            if b.get("handler"):
                fn = next((x for x in by_name.get(b["handler"].split(".")[-1], []) if x.file == b["file"]), None)
            if fn is None:
                fn = next((x for x in app.functions if x.file == b["file"] and x.kind == "handler" and 0 <= x.start - b["pos"] < 200), None)
            if fn:
                claim(f"The {describe_ui(u)} runs {disp(fn.name)} on every `{b['event']}` event.", "observed", [e_ui, e_b], step=0, tag="entry")
                entry_fns.append(fn)
        for f in app.functions:
            if f.kind == "handler" and "keydown" in f.name:
                body = files[f.file].text[f.start:f.end]
                hk = re.search(r"key\s*===?\s*['\"](\w)['\"]", body)
                al = aliases.get(f.file, {})
                if hk and any(al.get(v, (None, None)) == ("el", uid) and f"{v}.focus" in body for v in al):
                    e = line_ev(files[f.file], f.start + hk.start(), f"keyboard shortcut ({f.file}:{files[f.file].line_of(f.start + hk.start())})")
                    claim(f"Pressing Ctrl/Cmd + {hk.group(1).upper()} puts the cursor in the {describe_ui(u)}.", "observed", [e, e_ui], step=0, tag="entry")
        break
    if not entry_fns:
        ranked = sorted(scores.items(), key=lambda kv: -kv[1]["score"])
        tops = [fn_by_id[k] for k, _ in ranked[:3]]
        callers = {}
        for f in app.functions:
            for c in f.calls:
                r = resolve_call(f, c)
                if r:
                    callers.setdefault(r.id, []).append(f)
        for t in tops[:1]:
            cur, seen_up = t, {t.id}
            for _ in range(4):
                ups = [x for x in callers.get(cur.id, []) if x.id not in seen_up]
                if not ups:
                    break
                cur = sorted(ups, key=lambda x: -scores.get(x.id, {"score": 0})["score"])[0]
                seen_up.add(cur.id)
            entry_fns.append(cur)
        for ch in chan_hits:
            h = handler_for(ch)
            if h and h[1] and h[1] not in entry_fns:
                entry_fns.append(h[1])

    # ---- forward trace
    queue: list[tuple[rev_code.Fn, int, str]] = [(f, 1, "entry") for f in entry_fns]
    max_steps = 26
    while queue and len(chain) < max_steps:
        fn, depth, via = queue.pop(0)
        if fn.id in visited or depth > 9:
            continue
        visited.add(fn.id)
        sf = files[fn.file]
        focus = []
        nxt: list[tuple[rev_code.Fn, str]] = []
        notes = []
        for c in fn.calls:
            br = bridge_for(c)
            if br:
                focus.append(c["line"])
                e_call = line_ev(sf, c["pos"], f"call to {c['callee']} ({fn.file}:{c['line']})", "code-line")
                sfb = files[br["file"]]
                e_br = line_ev(sfb, br["pos"], f"contextBridge exposes {br['world']}.{br['member']} ({br['file']}:{br['line']})", "bridge")
                claim(f"{cap1(disp(fn.name))} calls `window.{br['world']}.{br['member']}`, a function the preload script hands to the page "
                      f"through Electron's contextBridge; the page itself has no direct access to files or the database.",
                      "observed", [e_call, e_br], step=len(chain) + 1, tag="bridge")
                facets["boundary"].append("bridge")
                if br.get("channel"):
                    claim(f"The preload script forwards `{br['member']}` to the main process over the IPC channel "
                          f"`{br['channel']}` (`ipcRenderer.{br['op']}`, which waits for a reply).", "observed", [e_br],
                          step=len(chain) + 1, tag="ipc")
                    facets["boundary"].append(f"ipc:{br['channel']}")
                    h = handler_for(br["channel"])
                    if h:
                        ipc, hf = h
                        e_ipc = line_ev(files[ipc["file"]], ipc["pos"], f"ipcMain.{ipc['op']}('{ipc['channel']}') ({ipc['file']}:{ipc['line']})", "ipc")
                        if hf:
                            claim(f"In the main process, `ipcMain.{ipc['op']}('{ipc['channel']}')` receives the request ({ipc['file']}) and runs it in the background, where files and the database are reachable.",
                                  "observed", [e_ipc], step=len(chain) + 2, tag="ipc")
                            nxt.append((hf, "ipc"))
                    else:
                        claim(f"No main-process handler for `{br['channel']}` was found in the analysed files.", "unknown", [e_br],
                              "medium", tag="gap")
                continue
            if c["callee"].startswith("ipcRenderer.") and c.get("arg"):
                h = handler_for(c["arg"])
                if h and h[1]:
                    nxt.append((h[1], "ipc"))
                continue
            r = resolve_call(fn, c)
            if r and r.id not in visited:
                focus.append(c["line"])
                nxt.append((r, "call"))
        # libraries used by this function
        al = aliases.get(fn.file, {})
        libs_here = []
        for c in fn.calls:
            root = c["callee"].split(".")[0]
            if al.get(root, (None,))[0] == "lib" and not al[root][1].startswith("."):
                libs_here.append((al[root][1], c))
        sqls = inside(fn, app.storage)
        nets = inside(fn, app.network)
        e_fn = fn_ev(fn, focus + [c["line"] for _, c in libs_here] + [files[fn.file].line_of(s["pos"]) for s in sqls + nets])
        chain.append({"kind": "function", "label": disp(fn.name).replace("`", ""), "fn": fn.id, "evidence": [e_fn], "where": f"{fn.file}:{fn.line}", "via": via})
        step = len(chain)
        for x, how in nxt:
            if x.id not in visited and how == "call":
                claim(f"{cap1(disp(fn.name))} passes the work to {disp(x.name)}.", "observed", [e_fn], step=step, tag="flow")
        # idioms
        body = files[fn.file].text[fn.start:fn.end]
        for key, rx, tmpl in IDIOMS:
            m = rx.search(body)
            if not m:
                continue
            if key == "hotkey":
                continue
            if key == "render" and not (facets["render"] is False):
                continue
            val = next((g for g in m.groups() if g), "") if m.groups() else ""
            e_line = line_ev(files[fn.file], fn.start + m.start(), f"{fn.name}: {key.replace('_', ' ')} ({fn.file}:{files[fn.file].line_of(fn.start + m.start())})")
            claim(f"{cap1(disp(fn.name))} {tmpl.format(val)}.", "observed", [e_line], step=step, tag=f"idiom:{key}")
            facets["idioms"][key] = val or True
            if key == "render":
                facets["render"] = True
        for s in sqls:
            sft = files[s["file"]]
            e_sql = line_ev(sft, s["pos"], f"SQL in {fn.name} ({s['file']}:{s['line']})", "storage")
            short = s["text"][:140] + ("…" if len(s["text"]) > 140 else "")
            claim(f"{cap1(disp(fn.name))} runs an SQL statement: `{short}`", "observed", [e_sql], step=step, tag="sql")
            facets["store"].append("sql")
            for fact in sql_facts(s["text"]):
                claim(fact[0].upper() + fact[1:] + ".", "inferred", [e_sql], "high", step=step, tag="sql-meaning")
                if "FTS" in fact:
                    facets["core"].append("fts")
                if "BM25" in fact:
                    facets["core"].append("bm25")
        for n in nets:
            e_net = line_ev(files[n["file"]], n["pos"], f"network call in {fn.name} ({n['file']}:{n['line']})", "network-code")
            claim(f"{cap1(disp(fn.name))} sends {'a ' + n['method'] + ' ' if n['method'] else 'a '}request to `{n['url']}` ({n['how']}).", "observed",
                  [e_net], step=step, tag="network")
            facets["boundary"].append(f"net:{n['url']}")
        for lib, c in libs_here:
            meaning = rev_code.LIB_MEANING.get(lib)
            e_c = line_ev(files[fn.file], c["pos"], f"{fn.name} uses {lib} ({fn.file}:{c['line']})")
            claim(f"{cap1(disp(fn.name))} uses the `{lib}` library (`{c['callee']}`).", "observed", [e_c], step=step, tag="library")
            if meaning:
                claim(f"`{lib}` is {meaning}.", "inferred", [e_c], "medium", step=step, tag="library-meaning")
            facets["libs"].append(lib)
        for x, how in nxt:
            queue.append((x, depth + 1, how))
    # ---- data definitions the traced SQL depends on (e.g. CREATE VIRTUAL TABLE)
    used_tables = set()
    for c in claims:
        if c["tag"] == "sql":
            used_tables |= set(re.findall(r"\b(?:FROM|INTO|UPDATE)\s+(\w+)", c["text"], re.I))
    for s in app.storage:
        if s["kind"] != "sql" or not re.match(r"CREATE", s["text"], re.I):
            continue
        tm = re.search(r"TABLE\s+(?:IF\s+NOT\s+EXISTS\s+)?(\w+)", s["text"], re.I)
        if tm and tm.group(1) in used_tables:
            e_def = line_ev(files[s["file"]], s["pos"], f"definition of {tm.group(1)} ({s['file']}:{s['line']})", "storage")
            chain.append({"kind": "data", "label": f"table {tm.group(1)}", "evidence": [e_def], "where": f"{s['file']}:{s['line']}"})
            for fact in sql_facts(s["text"]):
                claim(fact[0].upper() + fact[1:] + ".", "inferred" if "FTS" not in fact else "observed", [e_def], "high", step=len(chain), tag="sql-meaning")
                if "FTS" in fact:
                    facets["core"].append("fts")
                if "stem" in fact:
                    facets["core"].append("stemming")
    # ---- libraries relevant to the feature even if not on the traced path
    for g in terms["groups"]:
        for lib in LIB_GROUP_HINTS.get(g, set()):
            if lib in app.libraries and lib not in facets["libs"]:
                info = app.libraries[lib]
                e = E.add("library", f"{lib} {info.get('version') or info.get('declared') or ''}".strip(), file=info.get("where") or "package.json",
                          note="declared or installed dependency")
                claim(f"The app ships `{lib}` ({rev_code.LIB_MEANING.get(lib, 'a related library')}), but the traced path doesn't call it; "
                      "it may serve another part of the feature.", "inferred", [e], "low", tag="library-offpath")
    # ---- Electron security context for the traced windows
    for w in app.windows:
        p = w["webPreferences"]
        if chain and any(x.get("kind") == "function" and files.get(x["where"].split(":")[0]) for x in chain) and ("bridge" in facets["boundary"]):
            e_w = line_ev(files[w["file"]], w["pos"], f"BrowserWindow settings ({w['file']}:{w['line']})", "config")
            iso = p.get("contextIsolation")
            ni = p.get("nodeIntegration")
            if iso is not False and ni is not True:
                claim("The window is locked down (" + ", ".join(f"{k}: {str(v).lower()}" for k, v in p.items()) +
                      "), which is why the page must go through the preload bridge.", "observed", [e_w], step=1, tag="security")
            else:
                claim("The window gives page scripts extra power (" + ", ".join(f"{k}: {str(v).lower()}" for k, v in p.items()) +
                      "); copying this setup would be unsafe.", "observed", [e_w], step=1, tag="security")
            break
    return {"chain": chain, "claims": claims, "facets": facets, "scores": scores, "ui_hits": ui_hits, "chan_hits": chan_hits,
            "seeds": [{"id": k, "name": fn_by_id[k].name, "where": f"{fn_by_id[k].file}:{fn_by_id[k].line}", **v}
                      for k, v in sorted(scores.items(), key=lambda kv: -kv[1]["score"])[:8]]}


# ------------------------------------------------------------------ native investigation

def investigate_native(path: Path, terms: dict, E: Evidence, log) -> dict:
    b, data = rev_native.parse(path)
    strings = rev_native.scan_strings(b, data)
    claims, chain = [], []
    facets = {"entry": None, "boundary": [], "core": [], "store": [], "render": False, "libs": [], "idioms": {}, "native": True}

    def claim(text, typ, evs, conf="high", tag=""):
        if not any(c["text"] == text for c in claims):
            claims.append({"id": f"C{len(claims) + 1}", "text": text, "type": typ, "evidence": evs, "confidence": conf,
                           "step": len(chain), "tag": tag})

    e_id = E.add("binary", f"{b.format} {b.arch} {b.kind}", file=str(path), file_sha256=b.sha256, tool="rev_native",
                 note=f"{len(b.symbols)} symbols, {len(b.imports)} imports, libraries: {', '.join(b.libraries[:8]) or 'none'}")
    claim(f"The target is a {b.bits}-bit {b.arch} {b.format} {b.kind}" + (f" linked against {', '.join(b.libraries[:5])}" if b.libraries else "") + ".",
          "observed", [e_id], tag="identity")
    for h in b.hints:
        claim(f"It looks like a {h['what']} ({h['evidence']}).", "inferred", [e_id], "medium", tag="hint")
    hits = []
    for s in strings:
        sc, hw = term_score(s.value, terms)
        if sc and len(s.value) < 300 and s.section not in (".strtab", ".dynstr", ".symtab", "__LINKEDIT"):
            hits.append((sc, s))
    hits.sort(key=lambda x: -x[0])
    hits = [s for _, s in hits[:12]]
    sym_hits = sorted([s for s in b.symbols if s.kind == "func" and s.bind != "undefined" and name_score(s.name, terms)],
                      key=lambda s: -name_score(s.name, terms))[:8]
    api_set = set().union(*[NATIVE_GROUP_APIS.get(g, set()) for g in terms["groups"]]) if terms["groups"] else set()
    imp_hits = [i for i in b.imports if i["name"] in api_set or name_score(i["name"], terms)]
    ds = rev_native.disassemble(path, b)
    E_str = {}
    for s in hits:
        E_str[s.offset] = E.add("binary-string", f"text “{s.value[:60]}” at 0x{s.offset:x}", file=str(path), file_sha256=b.sha256,
                                offset=s.offset, vaddr=s.addr, section=s.section, value=s.value, encoding=s.encoding, tool="rev_native")
    if hits:
        claim("The binary contains feature-related text: " + "; ".join(f"“{s.value[:50]}”" for s in hits[:4]) + ".", "observed",
              [E_str[s.offset] for s in hits[:4]], tag="strings")
    fn_set: list[str] = []
    for s in hits:
        if s.addr is None:
            continue
        users = ds.xrefs.get(s.addr, [])
        for u in users:
            fn = ds.functions.get(u, {})
            lines = fn.get("lines", [])
            idx = next((i for i, (a, ins) in enumerate(lines) if f"{s.addr:x}" in ins), None)
            win = lines[max(0, (idx or 0) - 6):(idx or 0) + 7]
            e = E.add("disasm", f"{u} references “{s.value[:40]}”", file=str(path), file_sha256=b.sha256, tool=ds.tool,
                      function=u, excerpt=[{"n": a, "t": ins} for a, ins in win], method="static")
            claim(f"Function `{u}` uses the text “{s.value[:50]}” (a string cross-reference), so it is part of this feature.",
                  "observed", [E_str[s.offset], e], tag="xref")
            if u not in fn_set:
                fn_set.append(u)
    for sym in sym_hits:
        nm = sym.name
        if nm not in fn_set and nm in ds.functions or not ds.functions and nm not in fn_set:
            fn_set.append(nm)
    for nm in fn_set[:6]:
        sym = next((s for s in b.symbols if s.name == nm), None)
        callees = ds.calls.get(nm, [])
        fn = ds.functions.get(nm, {})
        call_lines = [(a, ins) for a, ins in fn.get("lines", []) if rev_native.CALL_RX.search(ins) or any(f"{x.addr:x}" in ins for x in hits if x.addr)][:24]
        e_fn = E.add("disasm", f"calls made by {nm}", file=str(path), file_sha256=b.sha256, tool=ds.tool or "symbol table",
                     function=nm, excerpt=[{"n": a, "t": ins} for a, ins in call_lines] or
                     ([{"n": sym.addr, "t": f"symbol {nm} size {sym.size}"}] if sym else []))
        chain.append({"kind": "function", "label": nm, "evidence": [e_fn], "where": f"0x{(fn.get('addr') or (sym.addr if sym else 0)):x}"})
        if callees:
            claim(f"`{nm}` calls: {', '.join(f'`{c}`' for c in callees[:14])}.", "observed", [e_fn], tag="calls")
            meant = [(c, rev_native.API_MEANING[c.lstrip('_').replace('__', '').replace('_chk', '')]) for c in callees
                     if c.lstrip('_').replace('_chk', '') in rev_native.API_MEANING]
            for c, m in meant[:10]:
                claim(f"`{c}` {m}.", "inferred", [e_fn], "high", tag="api-meaning")
                if c in api_set or c.lstrip("_").replace("_chk", "") in api_set:
                    facets["core"].append(c)
                if c in ("fopen", "fgets", "getline", "read", "open", "mmap", "CreateFileW", "ReadFile"):
                    facets["store"].append("file")
                if "printf" in c or c in ("puts", "fprintf", "write"):
                    facets["render"] = True
                if c in ("connect", "curl_easy_perform", "WinHttpSendRequest", "SSL_connect", "getaddrinfo"):
                    facets["boundary"].append("network")
                if c.startswith("sqlite3_"):
                    facets["store"].append("sqlite")
        callers = [f for f, cs in ds.calls.items() if nm in cs and f not in fn_set]
        if callers:
            claim(f"`{nm}` is called from {', '.join(f'`{c}`' for c in callers[:5])}.", "observed", [e_fn], tag="callers")
            if "main" in callers:
                facets["entry"] = "the program's command line"
    for i in imp_hits[:10]:
        e = E.add("import", f"imports {i['name']}", file=str(path), file_sha256=b.sha256, tool="rev_native", value=i["name"],
                  library=i.get("library", ""))
        if i["name"] in rev_native.API_MEANING and not any(i["name"] in c["text"] for c in claims):
            claim(f"The program imports `{i['name']}`, which {rev_native.API_MEANING[i['name']]}.", "inferred", [e], "medium", tag="import")
    usage = next((s for s in strings if re.match(r"(?i)usage:", s.value)), None)
    if usage:
        e = E.add("binary-string", f"usage text at 0x{usage.offset:x}", file=str(path), file_sha256=b.sha256, offset=usage.offset,
                  vaddr=usage.addr, section=usage.section, value=usage.value, tool="rev_native")
        claim(f"It is started from the command line: “{usage.value[:80]}”.", "observed", [e], tag="entry")
        facets["entry"] = facets["entry"] or "the command line"
    lim = b.limitations + ds.limitations
    if not any(s.kind == "func" for s in b.symbols):
        lim.append("the binary is stripped: function names were not available; evidence uses addresses")
    lim.append("machine-code evidence shows which functions and library calls are involved, not the full control flow; "
               "a decompiler provider (Ghidra) would add readable pseudocode")
    return {"chain": chain, "claims": claims, "facets": facets, "binary": rev_native.summary(b), "limitations": lim,
            "seeds": [{"name": n, "where": "native"} for n in fn_set[:8]]}


# ------------------------------------------------------------------ web (static fetch, optional runtime)

def fetch_web_static(url: str, dest: Path, log) -> list[str]:
    dest.mkdir(parents=True, exist_ok=True)
    notes = []
    req = urllib.request.Request(url, headers={"User-Agent": "rrs-investigate/5 (static fetch; no scripts run)"})
    with urllib.request.urlopen(req, timeout=20) as r:
        html = r.read(5 * 2**20).decode("utf-8", "replace")
    (dest / "index.html").write_text(html, encoding="utf-8")
    origin = "{0.scheme}://{0.netloc}".format(urllib.parse.urlparse(url))
    n = 0
    for m in re.finditer(r"<script\b[^>]*\bsrc=['\"]([^'\"]+)['\"]", html, re.I):
        src = urllib.parse.urljoin(url, m.group(1))
        if not src.startswith(origin) or n >= 30:
            continue
        try:
            with urllib.request.urlopen(urllib.request.Request(src, headers={"User-Agent": "rrs-investigate/5"}), timeout=20) as r:
                body = r.read(5 * 2**20)
            rel = re.sub(r"[^\w./-]", "_", urllib.parse.urlparse(src).path.lstrip("/")) or f"script{n}.js"
            p = dest / "scripts" / rel
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(body)
            n += 1
        except Exception as e:  # noqa: BLE001
            notes.append(f"could not fetch {src}: {e}")
    inline = re.findall(r"<script\b(?![^>]*\bsrc=)[^>]*>([\s\S]*?)</script>", html, re.I)
    for i, body in enumerate(inline):
        if body.strip():
            (dest / f"inline-{i + 1}.js").write_text(body, encoding="utf-8")
    notes.append(f"fetched the page and {n} same-origin script(s) as text; {len([b for b in inline if b.strip()])} inline script(s) saved; nothing was run")
    return notes


def playwright_ok() -> bool:
    try:
        import playwright.sync_api  # noqa: F401
        return True
    except Exception:  # noqa: BLE001
        return False


def snapshot_html(html_file: Path, highlights: list[str], out_png: Path) -> dict | None:
    """Render a local HTML file with every <script> removed and the network blocked,
    outlining the elements the investigation found. No page code runs."""
    if not playwright_ok():
        return None
    from playwright.sync_api import sync_playwright
    import tempfile
    tmp = Path(tempfile.mkdtemp(prefix="rrs-snap-"))
    try:
        src_dir = html_file.parent
        total = 0
        for p in src_dir.rglob("*"):
            if p.is_file() and p.suffix.lower() in (".css", ".png", ".svg", ".jpg", ".jpeg", ".gif", ".webp", ".woff", ".woff2", ".ttf", ".ico"):
                total += p.stat().st_size
                if total > 50 * 2**20:
                    break
                d = tmp / p.relative_to(src_dir)
                d.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(p, d)
        html = html_file.read_text("utf-8", "replace")
        html = re.sub(r"<script\b[\s\S]*?</script\s*>", "", html, flags=re.I)
        html = re.sub(r"\son\w+\s*=\s*(\"[^\"]*\"|'[^']*')", "", html)
        css = ",".join(highlights) or "#__none__"
        style = (f"<style>{css}{{outline:3px solid #e11d48 !important;outline-offset:3px !important;"
                 "box-shadow:0 0 0 8px rgba(225,29,72,.18) !important}</style>")
        html = re.sub(r"</head>", style + "</head>", html, count=1, flags=re.I) if re.search(r"</head>", html, re.I) else style + html
        (tmp / html_file.name).write_text(html, encoding="utf-8")
        root_url = (tmp / html_file.name).as_uri()
        with sync_playwright() as pw:
            br = pw.chromium.launch()
            ctx = br.new_context(java_script_enabled=False, viewport={"width": 1200, "height": 800}, device_scale_factor=2)
            page = ctx.new_page()
            page.route("**/*", lambda r: r.continue_() if r.request.url.startswith(tmp.as_uri()) else r.abort())
            page.goto(root_url)
            page.screenshot(path=str(out_png), full_page=False)
            br.close()
        return {"path": str(out_png), "sha256": rev_targets.sha256_file(out_png), "highlighted": highlights,
                "how": "scripts removed, network blocked, JavaScript disabled"}
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def runtime_web(url: str, terms: dict, probe: str | None, shots: Path, save_scripts: Path, log) -> dict:
    """Consent-gated: loads the site in a fresh Chromium profile, finds the feature's control,
    optionally types a probe, and records what the page requests. Bodies of JSON responses are
    reduced to their field names."""
    from playwright.sync_api import sync_playwright
    shots.mkdir(parents=True, exist_ok=True)
    save_scripts.mkdir(parents=True, exist_ok=True)
    reqs, console = [], []
    out = {"requests": [], "console": [], "shots": [], "control": None, "probe": probe}
    with sync_playwright() as pw:
        br = pw.chromium.launch()
        ctx = br.new_context(viewport={"width": 1280, "height": 820}, device_scale_factor=2, accept_downloads=False,
                             permissions=[], service_workers="block")
        page = ctx.new_page()
        phase = {"v": "load"}

        def on_resp(r):
            try:
                rq = r.request
                rec = {"phase": phase["v"], "method": rq.method, "url": rq.url, "status": r.status,
                       "type": rq.resource_type, "content_type": (r.headers.get("content-type") or "")[:80]}
                if rq.resource_type in ("fetch", "xhr") and "json" in rec["content_type"]:
                    try:
                        d = r.json()
                        rec["json_shape"] = shape(d)
                    except Exception:  # noqa: BLE001
                        pass
                if rq.resource_type == "script" and r.status == 200:
                    body = r.body()
                    name = re.sub(r"[^\w.-]", "_", urllib.parse.urlparse(rq.url).path.strip("/"))[-80:] or "script.js"
                    (save_scripts / name).write_bytes(body[:5 * 2**20])
                reqs.append(rec)
            except Exception:  # noqa: BLE001
                pass
        page.on("response", on_resp)
        page.on("console", lambda m: console.append({"type": m.type, "text": m.text[:200]}))
        page.goto(url, wait_until="networkidle", timeout=30000)
        html = page.content()
        (save_scripts / "index.html").write_text(html, encoding="utf-8")
        for i, s in enumerate(re.findall(r"<script\b(?![^>]*\bsrc=)[^>]*>([\s\S]*?)</script>", html, re.I)):
            if s.strip():
                (save_scripts / f"inline-{i + 1}.js").write_text(s, encoding="utf-8")
        sel = None
        words = terms["primary"] + terms["expanded"][:4]
        cands = ["input[type=search]"] + [f"input[placeholder*='{w}' i]" for w in words] + \
                [f"[aria-label*='{w}' i]" for w in words] + [f"input[name*='{w}' i]" for w in words] + [f"#{w}" for w in words if w.isalnum()]
        for c in cands:
            try:
                if page.locator(c).first.is_visible(timeout=300):
                    sel = c
                    break
            except Exception:  # noqa: BLE001
                continue
        p0 = shots / "page.png"
        if sel:
            page.locator(sel).first.evaluate("e=>{e.style.outline='3px solid #e11d48';e.style.outlineOffset='3px'}")
            out["control"] = {"selector": sel, "placeholder": page.locator(sel).first.get_attribute("placeholder")}
        page.screenshot(path=str(p0))
        out["shots"].append({"path": str(p0), "sha256": rev_targets.sha256_file(p0), "what": "the page as loaded, feature control outlined"})
        if sel and probe:
            phase["v"] = "probe"
            page.locator(sel).first.fill(probe)
            page.wait_for_timeout(1800)
            p1 = shots / "after-probe.png"
            page.screenshot(path=str(p1))
            out["shots"].append({"path": str(p1), "sha256": rev_targets.sha256_file(p1), "what": f"after typing “{probe}”"})
        br.close()
    out["requests"] = reqs[:400]
    out["console"] = console[:100]
    return out


def shape(d, depth=0):
    if depth > 3:
        return "…"
    if isinstance(d, dict):
        return {k: shape(v, depth + 1) for k, v in list(d.items())[:20]}
    if isinstance(d, list):
        return [shape(d[0], depth + 1)] if d else []
    return type(d).__name__


# ------------------------------------------------------------------ explanation

def compose_summary(label: str, feature: str, facets: dict, claims: list[dict]) -> str:
    parts = []
    if facets.get("native"):
        core = [c for c in facets["core"]]
        how = []
        if "file" in facets["store"]:
            how.append("reads the input one piece at a time")
        if core:
            how.append("tests each piece with " + " / ".join(f"`{c}`" for c in dict.fromkeys(core)))
        if facets["render"]:
            how.append("prints what matched")
        if not how:
            return f"In short: {label}'s {feature} lives in the functions listed below; see the evidence for what each one calls."
        return f"In short: {label}'s {feature} " + ", ".join(how) + "."
    if facets.get("entry"):
        parts.append(f"when you type in the {facets['entry']}")
    idi = facets.get("idioms", {})
    lead = []
    if "debounce" in idi:
        lead.append(f"waits {idi['debounce']} ms for you to pause")
    b = facets.get("boundary", [])
    if "bridge" in b:
        lead.append("hands the text to a preload bridge")
    ipc = [x.split(":", 1)[1] for x in b if x.startswith("ipc:")]
    if ipc:
        lead.append(f"which sends it to the background (main) process over IPC (`{ipc[0]}`)")
    nets = [x.split(":", 1)[1] for x in b if x.startswith("net:")]
    if nets:
        lead.append(f"sends a request to `{nets[0]}`")
    core = facets.get("core", [])
    if "fts" in core:
        lead.append("runs an SQLite full-text (FTS5) query" + (" ranked by BM25 relevance" if "bm25" in core else ""))
    elif "sql" in facets.get("store", []):
        lead.append("queries an SQL database")
    for lib in facets.get("libs", []):
        if lib in rev_code.LIB_MEANING and lib not in ("better-sqlite3", "sqlite3"):
            lead.append(f"uses {lib}")
    if facets.get("render"):
        lead.append("and shows the results as a list")
    if not lead:
        return f"In short: the {feature} code is in the functions below; the trace didn't reach a data source, see Unknowns."
    s = ", ".join(lead)
    return f"In short: {parts[0] + ', ' if parts else ''}{label} {s}."


def explain(label: str, terms: dict, inv: dict, E: Evidence) -> dict:
    claims = inv["claims"]
    order = sorted([c for c in claims if c["type"] != "unknown"], key=lambda c: (c["step"], int(c["id"][1:])))
    paras, cur, last_step = [], [], None
    for c in order:
        if last_step is not None and c["step"] != last_step and len(cur) >= 2:
            paras.append(cur)
            cur = []
        cur.append({"text": c["text"], "cites": c["evidence"], "claim": c["id"], "type": c["type"]})
        last_step = c["step"]
    if cur:
        paras.append(cur)
    text_all = " ".join(c["text"] for c in claims)
    gl = [{"term": k, "meaning": v} for k, v in GLOSSARY.items()
          if re.search(rf"\b{re.escape(k)}\b", text_all, re.I) or (k == "main process" and "main process" in text_all)
          or (k == "string cross-reference" and "cross-reference" in text_all) or (k == "debounce" and "debounce" in text_all)
          or (k == "stemming" and "stemm" in text_all)]
    return {"summary": compose_summary(label, terms["feature"], inv["facets"], claims), "paragraphs": paras,
            "glossary": gl, "engine": "deterministic"}


def llm_rewrite(provider: str, expl: dict, claims: list[dict], label: str) -> dict | None:
    import quick_prompt
    sysmsg = ("You explain how a software feature works to a beginner programmer. Use ONLY the numbered claims given. "
              "Every sentence must end with one or more citations like [E3] copied from the claim it restates. "
              "Do not add facts, guesses or code. 120-260 words, plain paragraphs.")
    user = f"App: {label}\nClaims:\n" + "\n".join(f"- ({c['type']}) {c['text']} [{', '.join(c['evidence'])}]" for c in claims if c["type"] != "unknown")
    try:
        out = quick_prompt.call_llm(provider, sysmsg, user)
    except Exception:  # noqa: BLE001
        return None
    valid = {e for c in claims for e in c["evidence"]}
    kept, dropped = [], 0
    for s in re.split(r"(?<=[.!?\]])\s+(?=[A-Z])", out.strip()):
        cites = re.findall(r"\[(E\d+)(?:,\s*(E\d+))*\]", s)
        ids = set(re.findall(r"E\d+", " ".join(re.findall(r"\[[^\]]*\]", s))))
        if ids and ids <= valid:
            kept.append({"text": re.sub(r"\s*\[[^\]]*\]", "", s).strip(), "cites": sorted(ids, key=lambda x: int(x[1:]))})
        else:
            dropped += 1
    cited = {e for k in kept for e in k["cites"]}
    if not kept or len(cited) < 0.5 * len({c["evidence"][0] for c in claims if c["evidence"] and c["type"] != "unknown"}):
        return None
    return {**expl, "paragraphs": [kept], "engine": f"llm:{provider}", "llm_dropped_sentences": dropped}


# ------------------------------------------------------------------ checklist and unknowns

def checklist(inv: dict, native: bool) -> list[dict]:
    claims = inv["claims"]
    f = inv["facets"]
    tags = {c["tag"].split(":")[0] for c in claims}

    def ev(tag_pred):
        return sorted({e for c in claims if tag_pred(c["tag"]) for e in c["evidence"]}, key=lambda x: int(x[1:]))[:6]
    items = [
        ("Where does it start (what you touch)?", bool(f.get("entry")) or "entry" in tags, lambda t: t == "entry" or t == "xref"),
        ("What code handles the input?", any(x["kind"] == "function" for x in inv["chain"]), lambda t: t in ("flow", "calls", "xref", "entry", "network", "bridge")),
        ("Does it cross a process or network boundary?", bool(f.get("boundary")) or None, lambda t: t in ("bridge", "ipc", "network")),
        ("Where does the data come from or live?", bool(f.get("store")) or bool(f.get("boundary")), lambda t: t.startswith("sql") or t in ("network",) or t == "api-meaning"),
        ("What is the core matching/processing logic?", bool(f.get("core")) or any(t in tags for t in ("idiom", "library", "sql-meaning", "api-meaning")),
         lambda t: t.startswith("idiom") or t.startswith("sql-meaning") or t.startswith("library") or t == "api-meaning"),
        ("How are results shown to the user?", bool(f.get("render")), lambda t: t == "idiom:render" or t == "api-meaning"),
        ("What limits or settings shape it?", any(k in f.get("idioms", {}) for k in ("debounce", "min_length", "cap", "default", "url_limit")) or
         any("capped" in c["text"] for c in claims), lambda t: t in ("idiom:debounce", "idiom:min_length", "idiom:cap", "idiom:default", "idiom:url_limit", "sql-meaning")),
    ]
    out = []
    for q, ok, pred in items:
        evs = ev(pred)
        status = "answered" if ok and evs else ("partial" if ok or evs else "unresolved")
        if q.startswith("Does it cross") and ok is None:
            status = "answered" if inv["chain"] else "unresolved"
            note = "no IPC, bridge or network call was found on the traced path (bounded to the files analysed)"
        else:
            note = ""
        out.append({"question": q, "status": status, "evidence": evs, "note": note})
    return out


def unknowns(inv: dict, check: list[dict], runtime: bool, native: bool) -> list[dict]:
    u = [{"text": c["text"], "next": "check the files listed under Coverage, or rerun with --include-deps"} for c in inv["claims"] if c["type"] == "unknown"]
    for c in check:
        if c["status"] != "answered":
            nxt = {"Where does it start (what you touch)?": "name the screen or button in the question, or rerun with --runtime on the live app",
                   "Where does the data come from or live?": "rerun with --runtime --probe <text> to see the requests it makes",
                   "How are results shown to the user?": "rerun with --runtime to capture screenshots of the result state",
                   "What limits or settings shape it?": "search the settings screens, or observe it with --runtime"}.get(c["question"], "widen the search: add words to the question")
            u.append({"text": f"{c['question']} — {c['status']}", "next": nxt})
    if not runtime:
        u.append({"text": "Timing and real data were not observed (static analysis only).",
                  "next": "for a website, rerun with --runtime --probe <text>"})
    if native:
        u.append({"text": "Exact control flow inside the functions (branches, loop conditions) isn't reconstructed.",
                  "next": "install Ghidra and rerun; RRS will add decompiled pseudocode as evidence"})
    return u


# ------------------------------------------------------------------ recreate plan

STACKS = {
    "electron": "Electron", "next": "Next.js", "react": "React", "vue": "Vue", "svelte": "Svelte", "@sveltejs/kit": "SvelteKit",
    "express": "Express (Node)", "fastify": "Fastify (Node)", "@tauri-apps/api": "Tauri", "react-native": "React Native",
    "fastapi": "FastAPI (Python)", "django": "Django (Python)", "flask": "Flask (Python)",
}


def detect_stack(project: Path | None) -> dict:
    if not project or not project.exists():
        return {"name": "your stack", "langs": [], "has": set()}
    has = set()
    if (project / "package.json").exists():
        try:
            pj = json.loads((project / "package.json").read_text("utf-8", "replace"))
            deps = {**pj.get("dependencies", {}), **pj.get("devDependencies", {})}
            has |= {k for k in deps}
        except Exception:  # noqa: BLE001
            pass
    for f in ("requirements.txt", "pyproject.toml"):
        if (project / f).exists():
            txt = (project / f).read_text("utf-8", "replace").lower()
            has |= {k for k in ("fastapi", "django", "flask", "sqlalchemy", "psycopg") if k in txt}
            has.add("python")
    if (project / "go.mod").exists():
        has.add("go")
    names = [v for k, v in STACKS.items() if k in has]
    if "python" in has and not names:
        names = ["Python"]
    return {"name": " + ".join(dict.fromkeys(names)) or "your stack", "has": has}


def behaviour_of(c: dict) -> str | None:
    """Restate a claim as a requirement, without the original's names."""
    t, tag = c["text"], c["tag"]
    if tag.startswith("idiom"):
        if tag == "idiom:render":
            return "Show the results as a list."
        rest = re.sub(r"^(?:The |the )?[^`]*`[^`]+`[^ ]* (?:handler |listener )?", "", t)
        rest = re.sub(r"^(?:on `\w+` )", "", rest)
        return cap1(rest)
    if tag == "entry" and "Ctrl/Cmd" in t:
        return re.sub(r"the “[^”]+” [\w ]+box", "the input", t)
    if tag == "entry" and "runs" in t:
        return "Start from an input the user types into; react as they type."
    if tag == "sql-meaning":
        out = re.sub(r"^`[^`]+` is (an?) ", lambda m: m.group(1).capitalize() + " ", t)
        return re.sub(r"`[^`]+`", "the index", out)
    if tag == "runtime":
        return "When the user types, send the query to the backend and render what comes back."
    return None


def recreate_plan(label: str, terms: dict, inv: dict, stack: dict) -> dict:
    f = inv["facets"]
    has = stack["has"]
    feature = terms["feature"]
    browser_only = not ({"electron", "express", "fastify", "next", "fastapi", "django", "flask", "python", "go"} & has) and bool(has)
    comps = []
    if f.get("entry") or f.get("native") is None:
        ui = "a search input" if feature == "search" else f"the control that starts {feature}"
        comps.append(("Input", f"the {f.get('entry') or 'UI control'}", f"{ui} with its own wording and look"
                      + (f"; wait ~{f['idioms']['debounce']} ms after typing stops" if "debounce" in f.get("idioms", {}) else "")))
    if "bridge" in f.get("boundary", []):
        comps.append(("Boundary", "preload bridge + IPC request/reply",
                      "Electron: expose one typed function via contextBridge and handle it with ipcMain.handle (keep contextIsolation on)"
                      if "electron" in has else "a single API function (HTTP endpoint or server action) between UI and data"))
    elif any(x.startswith("net:") for x in f.get("boundary", [])):
        comps.append(("Boundary", "an HTTP request to the backend", "one endpoint that takes the query and returns JSON results"))
    if "fts" in f.get("core", []):
        if browser_only:
            choice = "an in-browser index (MiniSearch or FlexSearch); move to SQLite FTS5 or Postgres when data outgrows memory"
        elif {"psycopg", "pg", "postgres", "@supabase/supabase-js", "prisma"} & has:
            choice = "Postgres full-text search: a tsvector column with a GIN index, ranked with ts_rank"
        else:
            choice = "SQLite FTS5 (better-sqlite3 in Node, the built-in sqlite3 module in Python)"
        comps.append(("Index", "SQLite FTS5 full-text index", choice))
        rank = ("rank with ts_rank_cd; weight titles above bodies with setweight('A'/'B'); cap the result count" if "Postgres" in choice else
                "relevance ranking with a higher weight on titles than bodies; cap the result count")
        comps.append(("Ranking", "BM25 relevance" if "bm25" in f.get("core", []) else "FTS rank", rank))
    elif f.get("native") and f.get("core"):
        comps.append(("Matching", ", ".join(dict.fromkeys(f["core"])), "a substring or regex matcher in your language's standard library; add a case-insensitive option"))
    if f.get("render"):
        comps.append(("Results", "a list built in the page" if not f.get("native") else "printed lines", "a result list with a highlighted excerpt; escape any text you insert as HTML"))
    behaviours = []
    for c in inv["claims"]:
        b = behaviour_of(c)
        if b and b not in behaviours:
            behaviours.append(b)
    tests = []
    idi = f.get("idioms", {})
    if "min_length" in idi:
        tests.append(f"Given fewer than {idi['min_length']} characters, when the user types, then no query runs and the list is empty")
    if "debounce" in idi:
        tests.append(f"Given fast typing, when keys arrive less than {idi['debounce']} ms apart, then only one query runs after the pause")
    if "fts_prefix" in idi:
        tests.append("Given a note titled 'Searching', when the user types 'sear', then that note is in the results")
    if "all_words" in idi:
        tests.append("Given two words, when only one appears in a note, then that note is not returned")
    if "stemming" in f.get("core", []):
        tests.append("Given a note containing 'running', when the user searches 'run', then the note is returned")
    if "cap" in idi or any("capped" in c["text"] for c in inv["claims"]):
        tests.append("Given more matches than the cap, then exactly the capped number of results is returned, best first")
    if not tests:
        tests.append(f"Given sample data, when the {feature} runs, then the output matches each behaviour listed above")
    avoid = set()
    for c in inv["claims"]:
        avoid |= set(re.findall(r"`([^`]{3,40})`", c["text"]))
    generic = {"input", "search", "keydown", "click", "change", "submit"} | set(inv.get("libraries", [])) | set(rev_code.LIB_MEANING)
    avoid = sorted(a for a in avoid if not re.search(r"\s", a) and a.lower() not in generic and not re.match(r"^(ipcMain|ipcRenderer)\.\w+$", a)
                   and a.split("(")[0] not in rev_native.API_MEANING and not a.startswith("db.") and len(a) > 3)[:20]
    return {"stack": stack["name"], "components": comps, "behaviours": behaviours, "tests": tests, "rename": avoid}


def recreate_md(label: str, terms: dict, plan: dict) -> str:
    L = [f"# Recreate: {terms['feature']} like {label}, in {plan['stack']}", "",
         "A clean-room plan: what to build and how to prove it works. It describes behaviour only. "
         "Write your own code from it; don't paste code from the target.", "",
         "## What it must do"]
    L += [f"- {b.replace('`', '')}" for b in plan["behaviours"]] or ["- (see the investigation report)"]
    L += ["", "## Build it", "", "| Part | How the original does it | What you build |", "|---|---|---|"]
    L += [f"| {a} | {b} | {c} |" for a, b, c in plan["components"]]
    L += ["", "## Steps"]
    steps = ["Write the tests below first; they define done."]
    for a, _b, c in plan["components"]:
        steps.append(f"{a}: {c}.")
    steps.append("Load realistic sample data and check the result order by hand once.")
    L += [f"{i}. {s}" for i, s in enumerate(steps, 1)]
    L += ["", "## Acceptance tests"] + [f"- {t}" for t in plan["tests"]]
    L += ["", "## Don't carry over", "Use your own names for everything the original names. In particular, don't reuse: "
          + (", ".join(f"`{x}`" for x in plan["rename"]) or "(nothing specific found)") + ".",
          "Its UI text, icons and layout belong to the original as well.", ""]
    return "\n".join(L)


def clean_room_check(md: str, evidence: list[dict]) -> dict:
    import copy_detect
    plan_fp = set(copy_detect.winnow(copy_detect.tokens(md, "literal")))
    src = "\n".join(x["t"] for e in evidence for x in e.get("excerpt", []) if isinstance(x.get("t"), str))
    src_fp = set(copy_detect.winnow(copy_detect.tokens(src, "literal")))
    shared = len(plan_fp & src_fp)
    src_lines = {x["t"].strip() for e in evidence for x in e.get("excerpt", []) if isinstance(x.get("t"), str) and len(x["t"].strip()) >= 30}
    copied = [l for l in md.splitlines() if l.strip() in src_lines]
    ratio = shared / max(1, len(plan_fp))
    return {"shared_fingerprints": shared, "ratio": round(ratio, 3), "copied_lines": copied[:5],
            "pass": ratio < 0.08 and not copied}


# ------------------------------------------------------------------ verification

def verify(record: dict, app_files: dict | None = None) -> dict:
    problems, checked = [], 0
    ids = {e["id"] for e in record["evidence"]}
    for c in record["claims"]:
        for e in c["evidence"]:
            if e not in ids:
                problems.append(f"{c['id']} cites missing evidence {e}")
        if c["type"] == "observed" and not c["evidence"]:
            problems.append(f"{c['id']} is marked observed but cites nothing")
    root = record.get("_root")
    cache_sha = {}
    for e in record["evidence"]:
        if e.get("method") == "runtime":
            if e.get("path") and Path(e["path"]).exists() and e.get("sha256"):
                checked += 1
                if rev_targets.sha256_file(Path(e["path"])) != e["sha256"]:
                    problems.append(f"{e['id']} screenshot changed since it was taken")
            continue
        exc = e.get("excerpt") or []
        if e["kind"] in ("binary-string",) and e.get("file") and Path(e["file"]).exists():
            with open(e["file"], "rb") as fh:
                fh.seek(e["offset"])
                raw = fh.read(len(e["value"].encode("utf-16-le" if e.get("encoding") == "utf-16le" else "ascii")))
            got = raw.decode("utf-16-le" if e.get("encoding") == "utf-16le" else "ascii", "replace")
            checked += 1
            if got != e["value"]:
                problems.append(f"{e['id']} text at 0x{e['offset']:x} no longer matches")
            continue
        if not exc or not e.get("file") or e["kind"] == "disasm":
            if e.get("file_sha256") and e.get("file") and Path(e["file"]).is_file():
                cache_sha.setdefault(e["file"], rev_targets.sha256_file(Path(e["file"])))
                checked += 1
                if cache_sha[e["file"]] != e["file_sha256"]:
                    problems.append(f"{e['id']}: {e['file']} changed since the investigation")
            continue
        text = None
        if e.get("virtual") and app_files and e["file"] in app_files:
            text = app_files[e["file"]].text
        elif root and (Path(root) / e["file"]).is_file():
            text = (Path(root) / e["file"]).read_text("utf-8", "replace")
        elif app_files and e["file"] in app_files:
            text = app_files[e["file"]].text
        if text is None:
            problems.append(f"{e['id']}: {e['file']} is no longer available to re-check")
            continue
        lines = text.splitlines()
        for x in exc:
            checked += 1
            if "col" in x:
                ln = lines[x["n"] - 1] if 0 < x["n"] <= len(lines) else ""
                if x["t"] not in ln.replace("\n", " ") and x["t"] not in text.replace("\n", " "):
                    problems.append(f"{e['id']} {e['file']}:{x['n']}:{x['col']} no longer matches")
            elif not (0 < x["n"] <= len(lines)) or lines[x["n"] - 1][:220] != x["t"]:
                problems.append(f"{e['id']} {e['file']}:{x['n']} no longer matches")
    return {"ok": not problems, "checked": checked, "problems": problems[:50], "at": now()}


# ------------------------------------------------------------------ orchestration

def safety_scan(root: Path, out: Path) -> dict:
    out.mkdir(parents=True, exist_ok=True)
    try:
        r = subprocess.run([sys.executable, "-I", str(HERE / "scan_repo.py"), str(root), "--out", str(out)],
                           capture_output=True, text=True, timeout=900, encoding="utf-8", errors="replace")
    except subprocess.TimeoutExpired:
        return {"verdict": "UNKNOWN", "scanned": False, "note": "the malware scan timed out"}
    v = {0: "CLEAR", 1: "YELLOW", 2: "RED"}.get(r.returncode, "UNKNOWN")
    top = []
    fj = out / "scan-raw.json"
    if fj.exists():
        try:
            data = json.loads(fj.read_text(encoding="utf-8"))
            items = data.get("findings", []) if isinstance(data, dict) else data
            sev = {"red": 0, "yellow": 1, "info": 2}
            items = [f for f in items if not f.get("suppressed_by")]
            items = sorted(items, key=lambda f: sev.get(str(f.get("severity", "info")).lower(), 3))
            top = [{"severity": f.get("severity"), "rule": f.get("rule"), "file": f.get("path"), "line": f.get("line"),
                    "message": (f.get("why") or "")[:160], "evidence": str(f.get("evidence") or "")[:120]} for f in items[:8]]
        except Exception:  # noqa: BLE001
            pass
    note = "CLEAR means no known-bad patterns were found, not that the code is safe"
    if v == "RED" and top and all(str(f.get("rule")) == "native_executable" and str(f.get("file", "")).endswith(".node")
                                  for f in top if str(f.get("severity")).upper() == "RED"):
        note = ("RED only because the app ships compiled native add-ons (.node), which text scanning can't review. "
                "That is normal for Electron apps (e.g. SQLite drivers). Nothing was executed; analyse an add-on as a binary to look inside.")
    elif v == "RED":
        note = "High-confidence malicious or auto-executing patterns were found. Static reading is still safe; never run this code."
    return {"verdict": v, "scanned": True, "report": str(out / "scan-report.md"), "top": top, "note": note}


def new_id(label: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", label.lower()).strip("-")[:28] or "target"
    return f"{datetime.now().strftime('%Y%m%d-%H%M%S')}-{slug}-{os.urandom(2).hex()}"


def run(target: str, question: str, project: str | None = None, runtime: bool = False, probe: str | None = None,
        llm: str = "none", snapshot: bool = True, include_deps: bool = False, parent: str | None = None,
        allow_runtime_on_yellow: bool = False, log=lambda *a: print(*a, file=sys.stderr)) -> dict:
    import guardrails
    import rev_history
    import rev_report
    t0 = time.time()
    for text in (question, probe or ""):
        refused = guardrails.purpose_check(text)
        if refused:
            raise PermissionError(refused["message"])
    terms = parse_question(question)
    ident = rev_targets.identify(target)
    if ident["kind"] == "missing":
        raise FileNotFoundError(f"target not found: {target}")
    name_words = set(split_ident(ident.get("label", ""))) | {ident.get("label", "").lower()}
    if len(terms["primary"]) > 1 or terms["groups"]:
        terms["primary"] = [w for w in terms["primary"] if w not in name_words] or terms["primary"]
    inv_id = new_id(ident.get("label", "target"))
    d = rev_history.inv_dir(inv_id)
    d.mkdir(parents=True)
    ledger = d / "ledger.jsonl"
    import ledger as L
    L.append(ledger, "investigation-start", {"id": inv_id, "question": question, "target": target, "parent": parent})
    log(f"[1/9] identify: {ident['kind']} — {ident.get('label')}")
    E = Evidence()
    limitations: list[str] = []
    mat = rev_targets.materialize(ident, log)
    L.append(ledger, "identified", {"kind": ident["kind"], "digest": mat["digest"]})
    safety = {"verdict": "n/a", "scanned": False}
    runtime_data = None
    shots: list[dict] = []
    root = mat.get("root")
    web_dir = None
    if ident["kind"] == "web":
        stamp = datetime.now().strftime('%Y%m%d%H%M%S')
        web_dir = rev_targets.cache_root() / f"web-{sha(ident['target'] + stamp)[:16]}"
        limitations += fetch_web_static(ident["target"], web_dir / "static", log)
        if runtime:
            # Safety first: refuse a malicious page even when no browser is installed.
            log("[2/9] safety: scanning the page's scripts as text before letting a browser run them")
            pre = safety_scan(web_dir / "static", d / "safety-prerun")
            log(f"       verdict: {pre['verdict']}")
            L.append(ledger, "safety-scan-before-runtime", {"verdict": pre["verdict"]})
            if pre["verdict"] == "RED" or (pre["verdict"] == "YELLOW" and not allow_runtime_on_yellow):
                raise PermissionError(f"the page's scripts scanned {pre['verdict']}; runtime observation is refused "
                                      "(static analysis still works without --runtime)")
            if not playwright_ok():
                raise RuntimeError("runtime mode needs Playwright for Python (see rrs.py doctor)")
            log("[6/9] runtime: loading the site in a fresh, isolated browser profile (you allowed --runtime)")
            runtime_data = runtime_web(ident["target"], terms, probe, d / "shots", web_dir / "runtime", log)
            root = web_dir / "runtime"
        else:
            root = web_dir / "static"
    native = ident["kind"] == "native"
    app = None
    if root is not None:
        game = guardrails.detect_game(guardrails.list_paths(Path(root)), guardrails.deps_in(Path(root)))
    elif native and mat.get("file"):
        game = guardrails.detect_game([Path(mat["file"]).name], binary=Path(mat["file"]))
    else:
        game = None
    if game:
        log(f"       game detected: {game['engine']} ({game['evidence']}); explaining only, no recreate plan")
        L.append(ledger, "game-detected", game)
    if root is not None:
        log("[2/9] safety: malware-scanning the code before reading it")
        safety = safety_scan(root, d / "safety")
        L.append(ledger, "safety-scan", {"verdict": safety["verdict"]})
        log(f"       verdict: {safety['verdict']}")
        log("[3/9] inventory: building the static application graph")
        app = rev_code.analyze(root, include_deps=include_deps)
        if mat.get("only"):
            app.limitations.append(f"only {mat['only'][0]} and its folder were analysed")
        limitations += app.limitations
        log(f"       {app.coverage['files_read']} files, {app.coverage['functions']} functions, "
            f"{app.coverage['ipc_channels']} IPC channels, {app.coverage.get('recovered_from_source_maps', 0)} recovered from source maps")
        log("[4/9] locate + [5/9] trace")
        inv = investigate_code(app, ident, terms, E, log)
    elif native:
        log("[3/9] inventory: reading the binary (headers, symbols, imports, strings)")
        inv = investigate_native(Path(mat["file"]), terms, E, log)
        limitations += inv.pop("limitations", [])
    else:
        raise ValueError(f"nothing to analyse for {ident['kind']}")
    if runtime and ident["kind"] != "web":
        limitations.append("--runtime applies to websites; desktop apps and binaries were analysed statically and never launched")
    if runtime_data:
        for s in runtime_data["shots"]:
            eid = E.add("screenshot", s["what"], path=s["path"], sha256=s["sha256"], method="runtime", tool="playwright")
            shots.append({**s, "evidence": eid})
        feat_reqs = [r for r in runtime_data["requests"] if r["type"] in ("fetch", "xhr", "websocket", "eventsource")]
        probe_reqs = [r for r in feat_reqs if r["phase"] == "probe"]
        for r in (probe_reqs or feat_reqs)[:6]:
            eid = E.add("network", f"{r['method']} {r['url'][:120]}", url=r["url"], status=r["status"], content_type=r["content_type"],
                        json_shape=r.get("json_shape"), phase=r["phase"], method="runtime", tool="playwright")
            if r["phase"] == "probe":
                path = urllib.parse.urlparse(r["url"]).path
                code_hits = [c for c in inv["claims"] if c["tag"] == "network" and path and path in c["text"]]
                if code_hits:
                    inv["claims"].append({"id": f"C{len(inv['claims']) + 2}", "type": "observed", "confidence": "high", "step": 2, "tag": "reconciled",
                                          "evidence": code_hits[0]["evidence"] + [eid],
                                          "text": f"The request seen while typing matches the `fetch` in the code: static and runtime evidence agree on `{path}`."})
                fields = list(r["json_shape"].keys()) if isinstance(r.get("json_shape"), dict) else []
                inv["claims"].append({"id": f"C{len(inv['claims']) + 1}", "type": "observed", "confidence": "high", "step": 2, "tag": "runtime",
                                      "evidence": [eid] + ([shots[-1]["evidence"]] if shots else []),
                                      "text": f"Typing “{probe}” made the page send `{r['method']} {urllib.parse.urlparse(r['url']).path}` "
                                              f"(status {r['status']}{', JSON with fields ' + ', '.join(fields) if fields else ''})."})
                inv["facets"]["boundary"].append(f"net:{urllib.parse.urlparse(r['url']).path}")
        for i, c in enumerate(inv["claims"]):
            c["id"] = f"C{i + 1}"
        if runtime_data.get("control"):
            inv["facets"]["entry"] = inv["facets"].get("entry") or f"“{runtime_data['control'].get('placeholder') or runtime_data['control']['selector']}” box"
        L.append(ledger, "runtime", {"requests": len(runtime_data["requests"]), "shots": len(shots)})
    # static snapshot of the UI with the feature outlined (no scripts run)
    if snapshot and app is not None and not runtime_data:
        html_entries = []
        for ld in app.electron.get("loads", []):
            m = re.search(r"['\"`]([^'\"`]+\.html?)['\"`]", ld["what"])
            if m:
                cand = [r for r in app.files if r.endswith(m.group(1).lstrip("./"))]
                html_entries += cand
        if not html_entries:
            html_entries = [r for r in app.files if r.endswith(("index.html", ".html"))][:1]
        sel = []
        for _s, idx, _h in inv.get("ui_hits", [])[:3]:
            u = app.ui[idx]
            if u["attrs"].get("id"):
                sel.append(f"#{u['attrs']['id']}")
            elif u["attrs"].get("placeholder"):
                sel.append(f"[placeholder=\"{u['attrs']['placeholder']}\"]")
        for i, rel in enumerate(dict.fromkeys(html_entries)):
            if i >= 2 or not root:
                break
            (d / "shots").mkdir(parents=True, exist_ok=True)
            shot = snapshot_html(Path(root) / rel, sel, d / "shots" / f"ui-{i + 1}.png")
            if shot:
                eid = E.add("screenshot", f"{rel} rendered with scripts removed; matches outlined", path=shot["path"], sha256=shot["sha256"],
                            method="static-render", tool="playwright", how=shot["how"], highlighted=sel, file=rel)
                shots.append({"path": shot["path"], "what": f"{rel}, feature outlined", "evidence": eid})
                if sel:
                    inv["claims"].append({"id": f"C{len(inv['claims']) + 1}", "type": "observed", "confidence": "high", "step": 0, "tag": "entry",
                                          "evidence": [eid], "text": f"The screenshot outlines where the feature lives in the window ({', '.join(sel)})."})
        if not playwright_ok():
            limitations.append("no screenshots: Playwright for Python isn't installed (rrs.py doctor shows how)")
    log("[7/9] explain")
    label = (app.package.get("productName") if app and app.package else None) or ident.get("label", "the app")
    if ident["kind"] == "web" and app:
        t = next((re.search(r"<title>([^<]{1,80})</title>", f.text, re.I) for r, f in app.files.items() if r.endswith("index.html")), None)
        if t:
            label = t.group(1).strip()
    check = checklist(inv, native)
    unk = unknowns(inv, check, bool(runtime_data), native)
    record = {
        "id": inv_id, "version": VERSION, "created": now(), "question": question, "terms": terms, "parent": parent,
        "target": {**ident, "digest": mat["digest"], "notes": mat["notes"], "root": str(root) if root else None},
        "_root": str(root) if root else None,
        "safety": safety, "mode": {"static": True, "runtime": bool(runtime_data), "snapshot": bool(shots) and not runtime_data},
        "inventory": ({"files": app.coverage, "package": app.package, "libraries": app.libraries,
                       "electron": {k: v for k, v in app.electron.items() if k != "loads"}, "ipc_channels": sorted({i['channel'] for i in app.ipc})}
                      if app else {"binary": inv.get("binary")}),
        "seeds": inv.get("seeds", []), "chain": inv["chain"], "evidence": E.items, "claims": inv["claims"],
        "checklist": check, "unknowns": unk, "limitations": limitations, "shots": shots,
        "runtime": ({k: v for k, v in runtime_data.items() if k != "shots"} if runtime_data else None),
    }
    record["explanation"] = explain(label, terms, {"claims": inv["claims"], "facets": inv["facets"]}, E)
    if llm != "none":
        import quick_prompt
        prov = quick_prompt.pick_provider(llm)
        if prov:
            better = llm_rewrite(prov, record["explanation"], inv["claims"], label)
            if better:
                record["explanation"] = better
            else:
                limitations.append(f"the {prov} rewrite didn't cite its claims well enough and was discarded")
    log("[8/9] recreate")
    if game:
        note = guardrails.GAME_NOTE.format(**game)
        md = f"# Recreate plan withheld\n\n{note}\n\n{guardrails.SAFE_PATH}\n"
        record["game"] = game
        record["recreate"] = {"stack": "none (game)", "components": [], "tests": [], "behaviours": [], "rename": [],
                              "withheld": note, "clean_room": clean_room_check(md, E.items), "project": project}
        limitations.append("recreate plan withheld: the target is a game")
    else:
        stack = detect_stack(Path(project).expanduser() if project else None)
        plan = recreate_plan(label, terms, {"claims": inv["claims"], "facets": inv["facets"],
                                            "libraries": list(app.libraries) if app else []}, stack)
        md = recreate_md(label, terms, plan)
        record["recreate"] = {**plan, "clean_room": clean_room_check(md, E.items), "project": project}
    (d / "recreate.md").write_text(md, encoding="utf-8")
    log("[9/9] verify citations")
    record["verification"] = verify(record, app.files if app else None)
    record["facets"] = {k: (list(v) if isinstance(v, set) else v) for k, v in inv["facets"].items()}
    record["timing"] = {"seconds": round(time.time() - t0, 2)}
    record["label"] = label
    rev_history.save(record)
    rev_report.write(record, d)
    L.append(ledger, "investigation-complete", {"claims": len(record["claims"]), "evidence": len(record["evidence"]),
                                                "verified": record["verification"]["ok"],
                                                "report_sha256": rev_targets.sha256_file(d / "report.md")})
    return record


def main() -> int:
    ap = argparse.ArgumentParser(description="Investigate how a feature works, with evidence.")
    ap.add_argument("target")
    ap.add_argument("question")
    ap.add_argument("--project", help="your project folder, to tailor the recreate plan")
    ap.add_argument("--runtime", action="store_true", help="websites: load in a sandboxed browser and record what the feature does")
    ap.add_argument("--probe", help="with --runtime: text to type into the feature's input")
    ap.add_argument("--llm", default="none", help="none (default), auto, or a provider: rewrite the explanation; uncited sentences are dropped")
    ap.add_argument("--no-snapshot", action="store_true", help="skip the scripts-removed UI screenshot")
    ap.add_argument("--include-deps", action="store_true", help="also analyse node_modules")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    try:
        rec = run(a.target, a.question, a.project, a.runtime, a.probe, a.llm, not a.no_snapshot, a.include_deps)
    except (FileNotFoundError, PermissionError, ValueError, RuntimeError) as e:
        print(f"STOP: {e}", file=sys.stderr)
        return 2
    import rev_history
    if a.json:
        print(json.dumps(rev_history.public(rec), indent=2))
    else:
        print(rev_history.brief(rec))
    return 0


if __name__ == "__main__":
    for _s in (sys.stdin, sys.stdout, sys.stderr):  # Windows consoles/pipes default to cp1252
        if _s is not None and hasattr(_s, "reconfigure"):
            _s.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
