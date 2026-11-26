#!/usr/bin/env python3
"""
rev_code.py — static application graph for JavaScript/TypeScript/Electron apps
(and Python plus a generic fallback for other languages). Nothing is executed.

What it extracts, each item with file, line and byte offset:
  functions (named, methods, arrows, anonymous handlers) with their spans
  calls inside each function, imports/requires and where they resolve
  Electron: ipcMain/ipcRenderer channels, contextBridge exposures, BrowserWindow
            webPreferences (security flags), preload scripts, webContents.send
  UI: HTML inputs/buttons/labels (placeholder, aria-label, id), event bindings
  data: SQL (tables, FTS virtual tables, queries), IndexedDB, localStorage keys,
        fetch/XHR/WebSocket endpoints, libraries from package.json/node_modules
  source maps: sourcesContent is recovered into virtual files with provenance
Minified files are detected and reported; evidence there is given as line:column.
"""

from __future__ import annotations

import ast
import base64
import hashlib
import json
import re
from dataclasses import dataclass, field
from pathlib import Path

CODE_EXT = {".js", ".mjs", ".cjs", ".jsx", ".ts", ".tsx", ".vue", ".svelte"}
MARKUP_EXT = {".html", ".htm"}
OTHER_EXT = {".py", ".go", ".rs", ".java", ".kt", ".swift", ".rb", ".php", ".cs", ".c", ".cc", ".cpp", ".h", ".hpp", ".m", ".dart"}
DATA_EXT = {".json", ".sql"}
SKIP_DIRS = {".git", "__pycache__", ".next", ".nuxt", "coverage", ".cache", ".turbo"}
MAX_FILE = 4 * 1024 * 1024
MAX_FILES = 20_000
KEYWORDS = {"if", "for", "while", "switch", "catch", "return", "function", "typeof", "new", "await", "yield", "delete",
            "void", "in", "of", "do", "else", "try", "finally", "throw", "case", "super", "import", "export", "class",
            "constructor", "async", "static", "get", "set", "with", "elif", "def", "lambda", "print", "not", "and", "or"}

# What well-known libraries do, in plain English (used in explanations and recreate plans).
LIB_MEANING = {
    "flexsearch": "an in-memory full-text search index (very fast, supports fuzzy/prefix matching)",
    "lunr": "an in-memory full-text search index with stemming and scoring",
    "elasticlunr": "a lighter lunr-style full-text index",
    "fuse.js": "fuzzy search over a list (scores near-matches, typo tolerant)",
    "minisearch": "a small in-memory full-text search engine with prefix and fuzzy search",
    "match-sorter": "sorts a list by how well each item matches a query",
    "better-sqlite3": "SQLite database access (synchronous)", "sqlite3": "SQLite database access",
    "sql.js": "SQLite compiled to WebAssembly", "@electric-sql/pglite": "Postgres in WebAssembly",
    "dexie": "a wrapper around the browser's IndexedDB database", "idb": "a small IndexedDB wrapper",
    "localforage": "key-value storage over IndexedDB/localStorage", "electron-store": "settings saved to a JSON file",
    "algoliasearch": "Algolia hosted search (queries go to Algolia's servers)",
    "meilisearch": "Meilisearch search server client", "@elastic/elasticsearch": "Elasticsearch client",
    "typesense": "Typesense search server client", "axios": "HTTP requests", "ky": "HTTP requests",
    "socket.io-client": "real-time messages over WebSocket", "ws": "WebSocket connections",
    "lodash.debounce": "waits until typing pauses before acting", "lodash": "utility functions (often debounce/throttle)",
    "react": "UI components", "vue": "UI components", "svelte": "UI components", "preact": "UI components",
    "codemirror": "a code/text editor component", "@codemirror/search": "find-and-replace inside the editor",
    "prosemirror-view": "a rich-text editor", "@tiptap/core": "a rich-text editor", "quill": "a rich-text editor",
    "marked": "Markdown to HTML", "markdown-it": "Markdown to HTML", "dompurify": "cleans HTML to prevent script injection",
    "electron-updater": "automatic app updates", "keytar": "stores secrets in the OS keychain",
    "chokidar": "watches files for changes", "fast-glob": "finds files by pattern", "ripgrep": "fast text search over files",
    "@vscode/ripgrep": "fast text search over files (bundled ripgrep)", "pdfjs-dist": "renders/reads PDF files",
    "tesseract.js": "reads text from images (OCR)", "yjs": "real-time collaborative editing (CRDT)",
    "automerge": "real-time collaborative data (CRDT)", "zod": "validates data shapes", "stripe": "payments (Stripe)",
    "firebase": "Google Firebase backend", "@supabase/supabase-js": "Supabase backend (Postgres + auth)",
    "openai": "calls OpenAI models", "@anthropic-ai/sdk": "calls Anthropic models",
}

SQL_RX = re.compile(r"\b(SELECT\b[\s\S]{0,400}?\bFROM\b[\s\S]{0,300}?|INSERT\s+INTO\b[\s\S]{0,200}?|UPDATE\s+\w+\s+SET\b[\s\S]{0,200}?|"
                    r"DELETE\s+FROM\b[\s\S]{0,200}?|CREATE\s+(?:VIRTUAL\s+)?TABLE\b[\s\S]{0,600}?\)(?=\s*[`;\"]|\s*$)|CREATE\s+(?:VIRTUAL\s+)?TABLE\b[\s\S]{0,400}?)(?=[`'\";]|$)", re.I)


@dataclass
class SrcFile:
    rel: str
    text: str
    sha256: str
    size: int
    lang: str
    minified: bool = False
    virtual: bool = False              # recovered from a source map
    provenance: dict | None = None
    _lines: list[int] | None = None

    def line_of(self, pos: int) -> int:
        if self._lines is None:
            self._lines = [0] + [m.end() for m in re.finditer(r"\n", self.text)]
        lo, hi = 0, len(self._lines) - 1
        while lo < hi:
            mid = (lo + hi + 1) // 2
            if self._lines[mid] <= pos:
                lo = mid
            else:
                hi = mid - 1
        return lo + 1

    def col_of(self, pos: int) -> int:
        return pos - self.text.rfind("\n", 0, pos)

    def lines(self, a: int, b: int) -> str:
        ls = self.text.splitlines()
        return "\n".join(ls[max(0, a - 1):b])


@dataclass
class Fn:
    id: str
    file: str
    name: str
    start: int            # byte offsets into the file text
    end: int
    line: int
    end_line: int
    kind: str             # function | method | arrow | handler | python | generic
    context: str = ""     # for anonymous handlers: what they are passed to
    calls: list[dict] = field(default_factory=list)


@dataclass
class App:
    root: str
    files: dict = field(default_factory=dict)          # rel -> SrcFile
    functions: list[Fn] = field(default_factory=list)
    imports: list[dict] = field(default_factory=list)
    ipc: list[dict] = field(default_factory=list)
    bridges: list[dict] = field(default_factory=list)
    windows: list[dict] = field(default_factory=list)
    ui: list[dict] = field(default_factory=list)
    bindings: list[dict] = field(default_factory=list)
    storage: list[dict] = field(default_factory=list)
    network: list[dict] = field(default_factory=list)
    libraries: dict = field(default_factory=dict)       # name -> {version, where}
    package: dict = field(default_factory=dict)
    electron: dict = field(default_factory=dict)
    coverage: dict = field(default_factory=dict)
    limitations: list[str] = field(default_factory=list)

    def fn_at(self, rel: str, pos: int) -> Fn | None:
        best = None
        for f in self._by_file.get(rel, []):
            if f.start <= pos < f.end and (best is None or f.end - f.start < best.end - best.start):
                best = f
        return best

    _by_file: dict = field(default_factory=dict)


# ------------------------------------------------------------------ masking

def mask_js(text: str) -> str:
    """Blank out comments and string contents (keeping quotes, length and newlines) so
    structure regexes and brace matching can't be fooled by text inside strings."""
    out = list(text)
    i, n = 0, len(text)
    prev_sig = ""
    while i < n:
        c = text[i]
        nx = text[i + 1] if i + 1 < n else ""
        if c == "/" and nx == "/":
            j = text.find("\n", i)
            j = n if j == -1 else j
            for k in range(i, j):
                out[k] = " "
            i = j
            continue
        if c == "/" and nx == "*":
            j = text.find("*/", i + 2)
            j = n if j == -1 else j + 2
            for k in range(i, j):
                if out[k] != "\n":
                    out[k] = " "
            i = j
            continue
        if c in "'\"`":
            q, j = c, i + 1
            while j < n and text[j] != q:
                if text[j] == "\\":
                    j += 1
                elif q != "`" and text[j] == "\n":
                    break
                j += 1
            for k in range(i + 1, min(j, n)):
                if out[k] != "\n":
                    out[k] = " "
            i = j + 1
            prev_sig = "s"
            continue
        if c == "/" and (prev_sig in ("", "(", ",", "=", ":", "[", "!", "&", "|", "?", "{", "}", ";", "+", "-", "*", "%", "<", ">", "~", "^")):
            j = i + 1
            in_cls = False
            while j < n and text[j] != "\n":
                if text[j] == "\\":
                    j += 2
                    continue
                if text[j] == "[":
                    in_cls = True
                elif text[j] == "]":
                    in_cls = False
                elif text[j] == "/" and not in_cls:
                    break
                j += 1
            if j < n and text[j] == "/":
                for k in range(i + 1, j):
                    out[k] = " "
                i = j + 1
                prev_sig = "r"
                continue
        if not c.isspace():
            prev_sig = c if not (c.isalnum() or c in "_$") else "a"
        i += 1
    return "".join(out)


def match_brace(m: str, open_pos: int) -> int:
    depth = 0
    for i in range(open_pos, len(m)):
        ch = m[i]
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                return i + 1
    return len(m)


def expr_end(m: str, pos: int) -> int:
    """End of an arrow function's expression body: the first , ; ) or } at depth 0."""
    depth = 0
    for i in range(pos, min(len(m), pos + 4000)):
        ch = m[i]
        if ch in "([{":
            depth += 1
        elif ch in ")]}":
            if depth == 0:
                return i
            depth -= 1
        elif ch in ",;\n" and depth == 0:
            return i
    return min(len(m), pos + 4000)


ID = r"[A-Za-z_$][\w$]*"
TYPE_ANN = r"(?:\s*:\s*[^=;{}()]{1,80}?)?"
FN_PATTERNS = [
    ("function", re.compile(rf"(?:export\s+(?:default\s+)?)?(?:async\s+)?function\s*\*?\s*({ID})\s*(?:<[^>]*>)?\s*\(")),
    ("arrow", re.compile(rf"(?:export\s+)?(?:const|let|var)\s+({ID}){TYPE_ANN}\s*=\s*(?:async\s+)?(?:function\b\s*\*?\s*{ID}?\s*\(|\((?:[^()]|\([^()]*\))*\){TYPE_ANN}\s*=>|{ID}\s*=>)")),
    ("method", re.compile(rf"(?m)^[ \t]*(?:(?:public|private|protected|static|async|override|readonly)\s+)*\*?({ID})\s*(?:<[^>]*>)?\s*\([^()]*\){TYPE_ANN}\s*\{{")),
    ("property", re.compile(rf"(?<![\w$.])({ID})\s*:\s*(?:async\s+)?(?:function\b\s*{ID}?\s*\(|\((?:[^()]|\([^()]*\))*\){TYPE_ANN}\s*=>|{ID}\s*=>)")),
    ("assign", re.compile(rf"(?<![\w$])((?:{ID}\.)+{ID})\s*=\s*(?:async\s+)?(?:function\b\s*{ID}?\s*\(|\((?:[^()]|\([^()]*\))*\)\s*=>|{ID}\s*=>)")),
]
ANON_RX = re.compile(rf"(?:async\s+)?(?:function\s*\(|\((?:[^()]|\([^()]*\))*\)\s*=>|(?<![\w$.]){ID}\s*=>)")
CALL_RX = re.compile(rf"((?:{ID}\s*\??\.\s*)*{ID})\s*\(")


def body_span(m: str, header_end: int) -> tuple[int, int]:
    """Find the body after a function header: a { block, or an arrow's expression."""
    if m[max(0, header_end - 2):header_end] == "=>":
        k = header_end
        while k < len(m) and m[k].isspace():
            k += 1
        if k < len(m) and m[k] == "{":
            return k, match_brace(m, k)
        return k, expr_end(m, k)
    j = header_end
    # skip the parameter list if we are right after '('
    depth = 1 if j > 0 and m[j - 1] == "(" else 0
    while depth and j < len(m):
        if m[j] == "(":
            depth += 1
        elif m[j] == ")":
            depth -= 1
        j += 1
    k = j
    while k < len(m) and k < j + 200 and m[k] not in "{;":
        if m[k:k + 2] == "=>":
            k += 2
            while k < len(m) and m[k].isspace():
                k += 1
            if k < len(m) and m[k] == "{":
                return k, match_brace(m, k)
            return k, expr_end(m, k)
        k += 1
    if k < len(m) and m[k] == "{":
        return k, match_brace(m, k)
    return header_end, header_end


def js_functions(sf: SrcFile, masked: str) -> list[Fn]:
    fns: list[Fn] = []
    taken: set[int] = set()
    for kind, rx in FN_PATTERNS:
        for mt in rx.finditer(masked):
            name = mt.group(1)
            if name.split(".")[-1] in KEYWORDS:
                continue
            start = mt.start(1)
            if start in taken:
                continue
            if kind == "method":
                b0, b1 = mt.end() - 1, match_brace(masked, mt.end() - 1)
            else:
                b0, b1 = body_span(masked, mt.end())
            if b1 <= b0:
                continue
            taken.add(start)
            fns.append(Fn("", sf.rel, name, mt.start(), b1, sf.line_of(mt.start()), sf.line_of(b1), kind))
    covered = [(f.start, f.end) for f in fns]
    for mt in ANON_RX.finditer(masked):
        s = mt.start()
        if any(a <= s < a + 120 and abs(a - s) < 120 for a, _ in covered if a <= s <= a + 120):
            continue
        b0, b1 = body_span(masked, mt.end()) if masked[mt.end() - 1] == "(" else body_span(masked, mt.end() - 2)
        if b1 <= b0:
            continue
        ctx_raw = sf.text[max(0, s - 120):s]
        ctx = re.sub(r"\s+", " ", ctx_raw)[-90:].strip()
        label = anon_label(ctx)
        fns.append(Fn("", sf.rel, label, s, b1, sf.line_of(s), sf.line_of(b1), "handler", ctx))
    return fns


def anon_label(ctx: str) -> str:
    m = re.search(r"(ipc(?:Main|Renderer)\.(?:handle|on|once|invoke))\(\s*['\"`]([^'\"`]+)['\"`]\s*,\s*$", ctx)
    if m:
        return f"<{m.group(1)} '{m.group(2)}'>"
    m = re.search(r"addEventListener\(\s*['\"`](\w+)['\"`]\s*,\s*$", ctx)
    if m:
        tgt = re.search(r"(\w[\w$]*)\s*\.\s*addEventListener\(\s*['\"`]\w+['\"`]\s*,\s*$", ctx)
        return f"<on {m.group(1)}{' ' + tgt.group(1) if tgt else ''}>"
    m = re.search(rf"\.\s*({ID})\(\s*(?:['\"`][^'\"`]*['\"`]\s*,\s*)?$", ctx)
    if m:
        return f"<callback to {m.group(1)}>"
    m = re.search(rf"({ID})\s*[:=]\s*$", ctx)
    if m:
        return m.group(1)
    return "<anonymous>"


def js_calls(sf: SrcFile, masked: str, fn: Fn) -> list[dict]:
    out, seen = [], set()
    body = masked[fn.start:fn.end]
    for mt in CALL_RX.finditer(body):
        full = re.sub(r"\s+", "", mt.group(1)).replace("?.", ".")
        last = full.split(".")[-1]
        if last in KEYWORDS or full == fn.name:
            continue
        pos = fn.start + mt.start()
        arg = re.match(r"\s*(['\"`])([^'\"`\n]{1,120})\1", sf.text[fn.start + mt.end():fn.start + mt.end() + 130])
        key = (full, arg.group(2) if arg else None)
        if key in seen:
            continue
        seen.add(key)
        out.append({"callee": full, "name": last, "line": sf.line_of(pos), "pos": pos, "arg": arg.group(2) if arg else None})
        if len(out) >= 300:
            break
    return out


# ------------------------------------------------------------------ other languages

def py_functions(sf: SrcFile) -> list[Fn]:
    try:
        tree = ast.parse(sf.text)
    except SyntaxError:
        return generic_functions(sf)
    lines = [0] + [m.end() for m in re.finditer(r"\n", sf.text)]
    fns = []
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            a = lines[node.lineno - 1] + node.col_offset
            end_line = getattr(node, "end_lineno", node.lineno)
            b = lines[end_line] if end_line < len(lines) else len(sf.text)
            f = Fn("", sf.rel, node.name, a, b, node.lineno, end_line, "python")
            for c in ast.walk(node):
                if isinstance(c, ast.Call):
                    nm = ast.unparse(c.func) if hasattr(ast, "unparse") else ""
                    arg = c.args[0].value if c.args and isinstance(c.args[0], ast.Constant) and isinstance(c.args[0].value, str) else None
                    f.calls.append({"callee": nm, "name": nm.split(".")[-1], "line": c.lineno,
                                    "pos": lines[c.lineno - 1] + c.col_offset, "arg": arg})
            fns.append(f)
    return fns


GENERIC_FN = re.compile(r"(?m)^[ \t]*(?:pub(?:\(crate\))?\s+|export\s+|static\s+|public\s+|private\s+|protected\s+|internal\s+|override\s+|suspend\s+|async\s+)*"
                        r"(?:func|fn|fun|def|function|sub)\s+(?:\([^)]*\)\s*)?([A-Za-z_]\w*)\s*[(<]")
CLIKE_FN = re.compile(r"(?m)^[ \t]*(?:[\w:<>,\*&\s]+?)\s+\**([A-Za-z_]\w*)\s*\([^;{}()]*\)\s*(?:const\s*)?\{")


def generic_functions(sf: SrcFile) -> list[Fn]:
    masked = mask_js(sf.text)
    fns = []
    for rx in (GENERIC_FN, CLIKE_FN):
        for mt in rx.finditer(masked):
            name = mt.group(1)
            if name in KEYWORDS or any(f.start == mt.start() for f in fns):
                continue
            k = masked.find("{", mt.end())
            if k == -1 or k - mt.end() > 300:
                continue
            e = match_brace(masked, k)
            fns.append(Fn("", sf.rel, name, mt.start(), e, sf.line_of(mt.start()), sf.line_of(e), "generic"))
    for f in fns:
        f.calls = js_calls(sf, masked, f)
    return fns


# ------------------------------------------------------------------ extractors

IMPORT_RX = [
    re.compile(r"""\bimport\s+(?:type\s+)?(?:([\w$*{}\s,]+?)\s+from\s+)?['"]([^'"]+)['"]"""),
    re.compile(r"""\b(?:const|let|var)\s+([\w${}\s,:]+?)\s*=\s*require\(\s*['"]([^'"]+)['"]\s*\)"""),
    re.compile(r"""\brequire\(\s*['"]([^'"]+)['"]\s*\)"""),
    re.compile(r"""\bimport\(\s*['"]([^'"]+)['"]\s*\)"""),
]
IPC_RX = re.compile(r"""\b(ipcMain|ipcRenderer|webContents|\w+\.webContents|mainWindow\.webContents|win\.webContents)\s*\.\s*(handle|handleOnce|on|once|invoke|send|sendSync|postMessage)\s*\(\s*(['"`])([^'"`]{1,120})\3""")
BRIDGE_RX = re.compile(r"""contextBridge\s*\.\s*exposeInMainWorld\s*\(\s*(['"`])([\w$]+)\1\s*,""")
WINDOW_RX = re.compile(r"""new\s+BrowserWindow\s*\(""")
BINDING_RX = re.compile(r"""((?:document\s*\.\s*(?:getElementById|querySelector)\s*\(\s*['"`]([^'"`]+)['"`]\s*\))|[\w$]+)\s*\.\s*addEventListener\s*\(\s*['"`](\w+)['"`]\s*,\s*([\w$.]+)?""")
JSX_EVENT_RX = re.compile(r"""\bon(Change|Input|KeyUp|KeyDown|Submit|Click)\s*=\s*\{\s*([\w$.]+)""")
FETCH_RX = re.compile(r"""\b(fetch|axios(?:\.(?:get|post|put|delete|patch))?|\$\.(?:get|post|ajax)|new\s+WebSocket|new\s+EventSource|\.open)\s*\(\s*(?:['"`]([A-Z]+)['"`]\s*,\s*)?(['"`])([^'"`]{1,300})\3""")
STORE_RX = [
    ("indexeddb", re.compile(r"""indexedDB\s*\.\s*open\s*\(\s*['"`]([^'"`]+)""")),
    ("localStorage", re.compile(r"""(?:local|session)Storage\s*\.\s*(?:getItem|setItem)\s*\(\s*['"`]([^'"`]+)""")),
    ("electron-store", re.compile(r"""\bstore\s*\.\s*(?:get|set)\s*\(\s*['"`]([^'"`]+)""")),
]
HTML_EL_RX = re.compile(r"<(input|textarea|button|select|form|label|a|h[1-6]|nav|section|div|span|li|kbd)\b([^>]*)>([^<]{0,120})", re.I)
ATTR_RX = re.compile(r"""([\w:-]+)\s*=\s*(?:"([^"]*)"|'([^']*)')""")


def lang_of(p: Path) -> str:
    e = p.suffix.lower()
    if e in CODE_EXT:
        return "ts" if e in (".ts", ".tsx") else "js"
    if e in MARKUP_EXT:
        return "html"
    if e == ".py":
        return "python"
    if e in OTHER_EXT:
        return e[1:]
    if e in DATA_EXT:
        return e[1:]
    return ""


def is_minified(text: str) -> bool:
    if len(text) < 2000:
        return False
    lines = text.count("\n") + 1
    return len(text) / lines > 250 or max((len(x) for x in text.split("\n", 50)[:50]), default=0) > 5000


def recover_sourcemap(sf: SrcFile, root: Path, app: App) -> None:
    m = re.search(r"//[#@]\s*sourceMappingURL=(\S+)\s*$", sf.text[-3000:])
    if not m:
        return
    url = m.group(1)
    try:
        if url.startswith("data:"):
            raw = base64.b64decode(url.split(",", 1)[1]).decode("utf-8", "replace")
            where = f"{sf.rel} (inline map)"
        else:
            mp = (root / Path(sf.rel).parent / url).resolve()
            if not str(mp).startswith(str(root.resolve())) or not mp.is_file():
                return
            raw = mp.read_text("utf-8", "replace")
            where = str(mp.relative_to(root.resolve()))
        sm = json.loads(raw)
    except Exception:  # noqa: BLE001
        app.limitations.append(f"source map for {sf.rel} could not be read")
        return
    contents = sm.get("sourcesContent") or []
    n = 0
    for i, src in enumerate(sm.get("sources", [])):
        body = contents[i] if i < len(contents) else None
        clean = re.sub(r"^[a-z]+://+", "", src).lstrip("./")
        clean = re.sub(r"(\.\./)+", "", clean).replace("/./", "/")
        if "node_modules/" in clean:
            lib = clean.split("node_modules/")[-1].split("/")
            name = "/".join(lib[:2]) if lib[0].startswith("@") else lib[0]
            app.libraries.setdefault(name, {"version": "", "where": f"source map of {sf.rel}"})
            continue
        if not body:
            continue
        rel = f"__recovered__/{clean}"
        if rel in app.files:
            continue
        app.files[rel] = SrcFile(rel, body, hashlib.sha256(body.encode()).hexdigest(), len(body), lang_of(Path(clean)) or "js",
                                 virtual=True, provenance={"source_map": where, "index": i, "bundle": sf.rel})
        n += 1
    if n:
        app.coverage["recovered_from_source_maps"] = app.coverage.get("recovered_from_source_maps", 0) + n


def load_tree(root: Path, include_deps: bool, app: App) -> None:
    root = root.resolve()
    skipped = {"too_large": 0, "binary_or_other": 0, "dependencies": 0, "native_addons": []}
    count = 0
    for p in sorted(root.rglob("*")):
        if not p.is_file() or p.is_symlink():
            continue
        relp = p.relative_to(root)
        parts = relp.parts
        if any(x in SKIP_DIRS for x in parts):
            continue
        rel = str(relp).replace("\\", "/")
        if p.suffix == ".node":
            skipped["native_addons"].append(rel)
            continue
        if "node_modules" in parts:
            if p.name == "package.json" and parts.count("node_modules") == 1:
                try:
                    pj = json.loads(p.read_text("utf-8", "replace"))
                    i = parts.index("node_modules")
                    nm = "/".join(parts[i + 1:i + 3]) if parts[i + 1].startswith("@") else parts[i + 1]
                    if pj.get("name") == nm:
                        app.libraries.setdefault(nm, {})
                        app.libraries[nm].update({"version": pj.get("version", ""), "where": rel,
                                                  "license": pj.get("license") if isinstance(pj.get("license"), str) else ""})
                except Exception:  # noqa: BLE001
                    pass
            if not include_deps:
                skipped["dependencies"] += 1
                continue
        lang = lang_of(p)
        if not lang:
            skipped["binary_or_other"] += 1
            continue
        size = p.stat().st_size
        if size > MAX_FILE:
            skipped["too_large"] += 1
            app.limitations.append(f"{rel} skipped: {size // 1024} KiB is over the {MAX_FILE // 2**20} MiB per-file limit")
            continue
        count += 1
        if count > MAX_FILES:
            app.limitations.append(f"stopped reading after {MAX_FILES} files")
            break
        raw = p.read_bytes()
        text = raw.decode("utf-8", "replace")
        sf = SrcFile(rel, text, hashlib.sha256(raw).hexdigest(), size, lang)
        sf.minified = lang in ("js", "ts") and is_minified(text)
        app.files[rel] = sf
    for sf in list(app.files.values()):
        if sf.lang in ("js", "ts"):
            recover_sourcemap(sf, root, app)
    app.coverage.update({"files_read": len(app.files), "skipped": skipped,
                         "minified": [r for r, f in app.files.items() if f.minified]})
    if skipped["native_addons"]:
        app.limitations.append(f"{len(skipped['native_addons'])} native add-on(s) (.node) are compiled code; "
                               "analyse them as native binaries: " + ", ".join(skipped["native_addons"][:5]))


def resolve_import(app: App, from_rel: str, spec: str) -> str | None:
    if not spec.startswith("."):
        return None
    base = (Path(from_rel).parent / spec)
    cands = [base] + [base.with_name(base.name + e) for e in (".js", ".ts", ".tsx", ".jsx", ".mjs", ".cjs")] + \
            [base / f"index{e}" for e in (".js", ".ts", ".tsx", ".jsx")]
    for c in cands:
        r = re.sub(r"(^|/)\./", r"\1", str(Path(*[x for x in c.parts])).replace("\\", "/"))
        parts = []
        for x in r.split("/"):
            if x == "..":
                if parts:
                    parts.pop()
            elif x and x != ".":
                parts.append(x)
        r = "/".join(parts)
        if r in app.files:
            return r
    return None


def object_keys_after(text: str, masked: str, pos: int) -> list[tuple[str, int, int]]:
    """Keys of the object literal starting at the first { after pos: (key, start, end of value)."""
    k = masked.find("{", pos)
    if k == -1 or k - pos > 80:
        return []
    end = match_brace(masked, k)
    out, depth, i, start = [], 0, k + 1, k + 1
    seg_start = k + 1
    while i < end - 1:
        ch = masked[i]
        if ch in "([{":
            depth += 1
        elif ch in ")]}":
            depth -= 1
        elif ch == "," and depth == 0:
            out.append((seg_start, i))
            seg_start = i + 1
        i += 1
    out.append((seg_start, end - 1))
    keys = []
    for a, b in out:
        seg = masked[a:b]
        m = re.match(rf"\s*(?:async\s+)?({ID})\s*[:(,]|\s*({ID})\s*$", seg)
        if m:
            keys.append((m.group(1) or m.group(2), a, b))
    return keys


def analyze_file(app: App, sf: SrcFile) -> None:
    text = sf.text
    if sf.lang == "html":
        for m in HTML_EL_RX.finditer(text):
            attrs = {a.group(1).lower(): (a.group(2) if a.group(2) is not None else a.group(3)) for a in ATTR_RX.finditer(m.group(2))}
            label = m.group(3).strip()
            keep = {k: v for k, v in attrs.items() if k in ("id", "class", "placeholder", "aria-label", "title", "type", "name", "role", "href", "data-testid")}
            if m.group(1).lower() in ("div", "span", "section", "li", "nav", "a", "h1", "h2", "h3", "h4", "h5", "h6") and not (keep.get("id") or keep.get("aria-label") or label):
                continue
            if not keep and not label:
                continue
            app.ui.append({"file": sf.rel, "line": sf.line_of(m.start()), "pos": m.start(), "tag": m.group(1).lower(),
                           "attrs": keep, "text": label[:80]})
        for sm in re.finditer(r"<script\b[^>]*\bsrc=['\"]([^'\"]+)['\"]", text, re.I):
            app.imports.append({"file": sf.rel, "line": sf.line_of(sm.start()), "spec": sm.group(1),
                                "resolved": resolve_import(app, sf.rel, "./" + sm.group(1).lstrip("./")), "kind": "script-tag"})
        return
    if sf.lang == "python":
        fns = py_functions(sf)
        masked = text
    elif sf.lang in ("js", "ts"):
        masked = mask_js(text)
        fns = js_functions(sf, masked)
        for f in fns:
            f.calls = js_calls(sf, masked, f)
    elif sf.lang in ("json", "sql"):
        fns, masked = [], text
    else:
        fns = generic_functions(sf)
        masked = mask_js(text)
    app.functions.extend(fns)
    if sf.lang in ("json",):
        if sf.rel.endswith("package.json") and "/" not in sf.rel.replace("__recovered__/", ""):
            try:
                pj = json.loads(text)
                app.package = {k: pj.get(k) for k in ("name", "productName", "version", "main", "description", "license") if pj.get(k)}
                for sec in ("dependencies", "devDependencies", "optionalDependencies"):
                    for k, v in (pj.get(sec) or {}).items():
                        app.libraries.setdefault(k, {}).update({"declared": v, "section": sec})
            except Exception:  # noqa: BLE001
                app.limitations.append(f"{sf.rel} is not valid JSON")
        return
    if sf.lang == "sql":
        for m in SQL_RX.finditer(text):
            app.storage.append({"kind": "sql", "file": sf.rel, "line": sf.line_of(m.start()), "pos": m.start(),
                                "text": re.sub(r"\s+", " ", m.group(1))[:300]})
        return
    seen_imp = set()
    for rx in IMPORT_RX:
        for m in rx.finditer(masked):
            spec_raw = text[m.start(m.lastindex):m.end(m.lastindex)] if m.lastindex else ""
            spec = spec_raw.strip("'\"")
            if not spec:
                continue
            names = m.group(1) if rx.groups == 2 else ""
            if (sf.line_of(m.start()), spec) in seen_imp or any(m.start() <= x <= m.end() for x in []):
                continue
            seen_imp.add((sf.line_of(m.start()), spec))
            app.imports.append({"file": sf.rel, "line": sf.line_of(m.start()), "spec": spec,
                                "names": re.sub(r"\s+", " ", names or "").strip(),
                                "resolved": resolve_import(app, sf.rel, spec)})
    for m in IPC_RX.finditer(text):
        if masked[m.start()] == " ":
            continue
        obj, op, ch = m.group(1), m.group(2), m.group(4)
        side = "main" if obj == "ipcMain" or "webContents" in obj else "renderer"
        handler = None
        after = text[m.end():m.end() + 160]
        hm = re.match(rf"\s*,\s*({ID})\s*[),]", after)
        if hm and op in ("handle", "handleOnce", "on", "once"):
            handler = hm.group(1)
        enc = app_fn_at(app, fns, sf.rel, m.start())
        app.ipc.append({"file": sf.rel, "line": sf.line_of(m.start()), "pos": m.start(), "object": obj, "op": op, "channel": ch,
                        "side": side, "handler": handler, "in_function": enc.name if enc else None})
    for m in BRIDGE_RX.finditer(text):
        world = m.group(2)
        for key, a, b in object_keys_after(text, masked, m.end()):
            val = text[a:b]
            ch = re.search(r"ipcRenderer\s*\.\s*(invoke|send|sendSync|on)\s*\(\s*['\"`]([^'\"`]+)", val)
            app.bridges.append({"file": sf.rel, "line": sf.line_of(a), "pos": a, "world": world, "member": key,
                                "op": ch.group(1) if ch else None, "channel": ch.group(2) if ch else None,
                                "source": re.sub(r"\s+", " ", val.strip())[:200]})
    for m in WINDOW_RX.finditer(masked):
        k = masked.find("{", m.end())
        seg = text[m.start(): match_brace(masked, k) if k != -1 and k - m.end() < 40 else m.end() + 400]
        prefs = {}
        for flag in ("nodeIntegration", "contextIsolation", "sandbox", "webSecurity", "allowRunningInsecureContent",
                     "enableRemoteModule", "nodeIntegrationInWorker", "webviewTag"):
            fm = re.search(rf"\b{flag}\s*:\s*(true|false)", seg)
            if fm:
                prefs[flag] = fm.group(1) == "true"
        pre = re.search(r"preload\s*:\s*([^,\n}]+)", seg)
        app.windows.append({"file": sf.rel, "line": sf.line_of(m.start()), "pos": m.start(), "webPreferences": prefs,
                            "preload": pre.group(1).strip() if pre else None})
    for m in re.finditer(r"\.(loadFile|loadURL)\s*\(\s*([^)]{1,200})\)", text):
        app.electron.setdefault("loads", []).append({"file": sf.rel, "line": sf.line_of(m.start()), "how": m.group(1),
                                                     "what": m.group(2).strip()[:160]})
    for m in BINDING_RX.finditer(text):
        if masked[m.start()] == " ":
            continue
        app.bindings.append({"file": sf.rel, "line": sf.line_of(m.start()), "pos": m.start(), "target": m.group(2) or m.group(1),
                             "event": m.group(3), "handler": m.group(4)})
    for m in JSX_EVENT_RX.finditer(text):
        app.bindings.append({"file": sf.rel, "line": sf.line_of(m.start()), "pos": m.start(), "target": "(component)",
                             "event": m.group(1).lower(), "handler": m.group(2)})
    for m in FETCH_RX.finditer(text):
        app.network.append({"file": sf.rel, "line": sf.line_of(m.start()), "pos": m.start(), "how": m.group(1),
                            "method": m.group(2) or ("GET" if m.group(1) == "fetch" else ""), "url": m.group(4)})
    for kind, rx in STORE_RX:
        for m in rx.finditer(text):
            app.storage.append({"kind": kind, "file": sf.rel, "line": sf.line_of(m.start()), "pos": m.start(), "text": m.group(1)})
    for m in SQL_RX.finditer(text):
        app.storage.append({"kind": "sql", "file": sf.rel, "line": sf.line_of(m.start()), "pos": m.start(),
                            "text": re.sub(r"\s+", " ", m.group(1))[:300]})
    if sf.lang in ("js", "ts"):
        for m in re.finditer(r"(['\"`])([^'\"`\n]{3,80})\1", text):
            s = m.group(2)
            if re.search(r"[A-Za-z]{3,}\s+[a-z]", s) and not re.search(r"[{}();=<>]|^\w+://", s):
                app.ui.append({"file": sf.rel, "line": sf.line_of(m.start()), "pos": m.start(), "tag": "string", "attrs": {}, "text": s})


def app_fn_at(app: App, fns: list[Fn], rel: str, pos: int) -> Fn | None:
    best = None
    for f in fns:
        if f.file == rel and f.start <= pos < f.end and (best is None or f.end - f.start < best.end - best.start):
            best = f
    return best


def analyze(root: Path, include_deps: bool = False) -> App:
    app = App(str(root.resolve()))
    load_tree(root, include_deps, app)
    for sf in list(app.files.values()):
        analyze_file(app, sf)
    for i, f in enumerate(app.functions):
        f.id = f"F{i + 1}"
        app._by_file.setdefault(f.file, []).append(f)
    if app.windows or app.ipc or "electron" in app.libraries:
        app.electron["is_electron"] = True
        risky = []
        for w in app.windows:
            p = w["webPreferences"]
            if p.get("nodeIntegration"):
                risky.append(f"nodeIntegration is on ({w['file']}:{w['line']}): page scripts can use Node.js directly")
            if p.get("contextIsolation") is False:
                risky.append(f"contextIsolation is off ({w['file']}:{w['line']}): the page and preload share one JavaScript world")
            if p.get("webSecurity") is False:
                risky.append(f"webSecurity is off ({w['file']}:{w['line']})")
        app.electron["security_notes"] = risky
    app.coverage.update({"functions": len(app.functions), "ipc_channels": len({i["channel"] for i in app.ipc}),
                         "bridges": len(app.bridges), "ui_elements": len(app.ui), "sql_statements": sum(1 for s in app.storage if s["kind"] == "sql")})
    if app.coverage.get("minified"):
        app.limitations.append(f"{len(app.coverage['minified'])} minified file(s); names there may be shortened and evidence is "
                               "given as line:column. Source maps were used where present.")
    return app
