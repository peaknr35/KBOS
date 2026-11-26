#!/usr/bin/env python3
"""
scan_repo.py v3 — multi-layer static scanner for untrusted source code.

Reads files as bytes/text only. NEVER imports, executes, or evals anything
from the target. Python files are parsed with `ast.parse`, which builds a
syntax tree without running code.

Layers
  L1 inventory      every file, no skipped dirs, symlinks never followed,
                    magic-byte detection of native executables
  L2 auto-exec      install hooks, .pth files, setup.py, editor/devcontainer
                    tasks, CI triggers, registry overrides, build scripts
  L3 content        exfil endpoints, curl|sh, credential access, obfuscated
                    eval; large files scanned in overlapping chunks
  L4 python-ast     exec/eval/compile on non-literals, marshal/pickle loads,
                    dynamic __import__, decode->exec chains
  L5 obfuscation    Shannon entropy of long literals, giant single lines,
                    escape-sequence density
  L6 unicode        Trojan Source bidi controls, invisible chars,
                    mixed-script identifiers (homoglyphs)
  L7 supply-chain   typosquat distance to popular packages, git/url deps,
                    lockfiles resolving outside the official registry
  L8 online (opt)   OSV.dev known-vulnerable and known-MALICIOUS packages,
                    repo/owner age from GitHub metadata

Verdicts: RED (stop) / YELLOW (review) / CLEAR (no signals from the layers
that ran). CLEAR is reported with its coverage and residual risk, never as
"safe".

Usage
  python -I scan_repo.py <dir> --out <out_dir> [--online]
        [--repo-meta repo-meta.json] [--allow scan-allow.json]

Exit codes: 0 CLEAR, 1 YELLOW, 2 RED, 3 usage error.
"""

from __future__ import annotations

import argparse
import ast
import bisect
import fnmatch
import json
import math
import os
import re
import sys
import urllib.request
from collections import Counter
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path

VERSION = "3.0.0"

CHUNK = 4 * 1024 * 1024          # scan text in 4 MB windows
OVERLAP = 8 * 1024               # so a match can't hide across a boundary
MAX_TOTAL_READ = 512 * 1024 * 1024
AST_MAX = 5 * 1024 * 1024
ENTROPY_MIN_LEN = 200
ENTROPY_THRESHOLD = 5.2          # bits/char; English ~4.1, base64 ~6.0

SEV_ORDER = {"RED": 3, "YELLOW": 2, "INFO": 1}

# ---------------------------------------------------------------- data


@dataclass
class Finding:
    severity: str
    layer: str
    rule: str
    path: str
    line: int | None
    evidence: str
    why: str
    suppressed_by: str | None = None


@dataclass
class Coverage:
    files_total: int = 0
    files_text_scanned: int = 0
    files_binary: int = 0
    files_ast_parsed: int = 0
    files_ast_failed: int = 0
    symlinks_seen: int = 0
    bytes_total: int = 0
    bytes_scanned: int = 0
    layers_run: list[str] = field(default_factory=list)
    layers_skipped: list[str] = field(default_factory=list)


def trunc(s: str, n: int = 180) -> str:
    s = s.replace("\n", "\\n").strip()
    return s if len(s) <= n else s[:n] + "...[truncated]"


# ---------------------------------------------------------------- L1

MAGIC = [
    (b"\x7fELF", "ELF executable / shared object"),
    (b"MZ", "Windows PE executable"),
    (b"\xfe\xed\xfa\xce", "Mach-O 32"),
    (b"\xfe\xed\xfa\xcf", "Mach-O 64"),
    (b"\xce\xfa\xed\xfe", "Mach-O 32 (LE)"),
    (b"\xcf\xfa\xed\xfe", "Mach-O 64 (LE)"),
    (b"\xca\xfe\xba\xbe", "Mach-O fat binary / Java class"),
    (b"\x00asm", "WebAssembly module"),
    (b"dex\n", "Android DEX"),
]
BENIGN_BINARY_EXT = {
    ".png", ".jpg", ".jpeg", ".gif", ".webp", ".ico", ".bmp", ".avif",
    ".woff", ".woff2", ".ttf", ".otf", ".eot",
    ".mp3", ".wav", ".ogg", ".mp4", ".webm", ".pdf",
}
BYTECODE_EXT = {".pyc", ".pyo", ".class", ".jar", ".o", ".a", ".lib", ".obj"}
ARCHIVE_EXT = {".zip", ".tar", ".gz", ".tgz", ".7z", ".rar", ".xz", ".bz2", ".whl", ".egg", ".nupkg", ".vsix", ".crx"}
VENDORED_DIRS = {"node_modules", "vendor", "dist", "build", "third_party", "site-packages"}


def sniff(head: bytes) -> tuple[str, str | None]:
    """Return ('binary'|'text', magic_label)."""
    for sig, label in MAGIC:
        if head.startswith(sig):
            # 'MZ' alone is too short to be sure; require PE-ish size
            if sig == b"MZ" and len(head) < 64:
                continue
            return "binary", label
    if b"\x00" in head[:4096]:
        return "binary", None
    return "text", None


# ---------------------------------------------------------------- L3 rules

def R(pattern: str, flags: int = re.IGNORECASE | re.MULTILINE) -> re.Pattern:
    return re.compile(pattern, flags)


CODE_EXT = {".py", ".js", ".mjs", ".cjs", ".ts", ".tsx", ".jsx", ".rs", ".go", ".rb",
            ".php", ".sh", ".bash", ".zsh", ".ps1", ".bat", ".cmd", ".pl", ".lua", ".java",
            ".kt", ".cs", ".swift", ".c", ".cc", ".cpp", ".h", ".hpp", ""}

CONTENT_RULES: list[tuple[str, str, re.Pattern, str, set[str] | None]] = [
    # (severity, rule, regex, why, extensions or None=all text)
    ("RED", "discord_webhook", R(r"discord(?:app)?\.com/api/webhooks/\d+/[\w-]+"),
     "Hardcoded Discord webhook — a common exfiltration channel", None),
    ("RED", "telegram_bot_token", R(r"api\.telegram\.org/bot\d+:[\w-]+"),
     "Hardcoded Telegram bot token — a common exfiltration channel", None),
    ("RED", "paste_dropper", R(r"https?://(?:pastebin\.com|paste\.ee|hastebin\.com|transfer\.sh|rentry\.co)/(?:raw/)?\w+"),
     "Pulls content from a paste service — common second-stage payload delivery", None),
    ("RED", "curl_pipe_shell", R(r"(?:curl|wget)\b[^\n|;]{0,300}\|\s*(?:sudo\s+)?(?:ba|z|da)?sh\b"),
     "Downloads and pipes straight into a shell", None),
    ("RED", "powershell_download_exec", R(r"(?:iex|invoke-expression)\s*\(?\s*\(?\s*(?:new-object\s+net\.webclient|iwr|invoke-webrequest)"),
     "PowerShell download-and-execute cradle", None),
    ("RED", "b64_eval_js", R(r"(?:eval|Function)\s*\(\s*(?:atob|Buffer\.from)\s*\(\s*['\"`][A-Za-z0-9+/=]{200,}"),
     "Long base64 blob decoded straight into eval/Function", {".js", ".mjs", ".cjs", ".ts", ".jsx", ".tsx"}),
    ("RED", "hex_eval", R(r"(?:eval|Function|exec)\s*\(\s*['\"](?:\\x[0-9a-f]{2}){60,}"),
     "Hex-escaped payload passed to eval/exec", None),
    ("RED", "js_obfuscator_signature", R(r"(?:var|const|let)\s+_0x[a-f0-9]{4,6}\s*=\s*\[(?:\s*['\"][^'\"]*['\"]\s*,){20,}"),
     "javascript-obfuscator string-array signature in a source file", {".js", ".mjs", ".cjs", ".ts"}),
    ("RED", "raw_ip_request", R(r"(?:fetch|axios\.\w+|requests\.(?:get|post)|urlopen|http\.get|https\.get|curl|wget)\s*\(?\s*['\"]?https?://(?:\d{1,3}\.){3}\d{1,3}"),
     "Network call to a raw IP address (avoids DNS reputation)", None),
    ("RED", "env_dump_exfil", R(r"(?:JSON\.stringify\(\s*process\.env\s*\)|dict\(\s*os\.environ\s*\)|os\.environ\.copy\(\))"),
     "Serialises the entire environment — credential theft shape", None),
    ("RED", "browser_credential_paths", R(r"(?:Login Data|Local State|cookies\.sqlite|key4\.db|Web Data)['\"]"),
     "References browser credential stores", None),
    ("RED", "wallet_paths", R(r"(?:\.electrum|Exodus/exodus\.wallet|MetaMask|nkbihfbeogaeaoehlefnkodbefgpgknn|\.config/solana/id\.json)"),
     "References crypto wallet storage or wallet extension IDs", None),
    ("YELLOW", "ssh_aws_creds", R(r"['\"`]~?/?\.(?:ssh/(?:id_\w+|known_hosts)|aws/credentials|kube/config|docker/config\.json|npmrc|pypirc|netrc|git-credentials)"),
     "Reads credential files", None),
    ("YELLOW", "child_process", R(r"require\(\s*['\"](?:node:)?child_process['\"]\s*\)|from\s+['\"](?:node:)?child_process['\"]"),
     "Imports child_process (can spawn shell commands)", {".js", ".mjs", ".cjs", ".ts", ".jsx", ".tsx"}),
    ("YELLOW", "js_dynamic_eval", R(r"(?<![\w.])(?:eval|new\s+Function)\s*\(\s*(?!['\"`])[\w.$\[\]]+"),
     "eval/new Function on a non-literal", {".js", ".mjs", ".cjs", ".ts", ".jsx", ".tsx"}),
    ("YELLOW", "ngrok_tunnel", R(r"[\w-]{1,63}\.ngrok(?:-free)?\.(?:io|app|dev)"),
     "Hardcoded ngrok tunnel endpoint", None),
    ("YELLOW", "registry_write", R(r"(?:winreg\.\w+|HKEY_(?:CURRENT_USER|LOCAL_MACHINE)\\\\Software\\\\Microsoft\\\\Windows\\\\CurrentVersion\\\\Run|reg\s+add\s+)"),
     "Writes Windows registry / Run key (persistence)", None),
    ("YELLOW", "crontab_persistence", R(r"(?:crontab\s+-|/etc/cron\.|launchctl\s+load|LaunchAgents/|systemctl\s+enable)"),
     "Installs a scheduled/persistent job", None),
    ("YELLOW", "crypto_wallet_address", R(r"\b(?:0x[a-fA-F0-9]{40}|bc1[a-z0-9]{39,59}|[13][a-km-zA-HJ-NP-Z1-9]{25,34})\b", re.MULTILINE),
     "Hardcoded crypto wallet address (possible clipboard-swap target)", CODE_EXT),
]

# ---------------------------------------------------------------- L2


NPM_HOOKS = ("preinstall", "install", "postinstall", "prepare", "prepublish",
             "preuninstall", "uninstall", "postuninstall", "prepack", "postpack")
DANGER_CMD = R(r"(?:curl|wget|bash|\bsh\b|powershell|iex|eval|node\s+-e|python\s+-c|base64|\|\s*sh|https?://)")


def l2_package_json(rel: str, text: str, root: Path, out: list[Finding]) -> None:
    try:
        data = json.loads(text)
    except Exception:
        return
    scripts = data.get("scripts") or {}
    if not isinstance(scripts, dict):
        return
    for hook in NPM_HOOKS:
        cmd = scripts.get(hook)
        if not isinstance(cmd, str):
            continue
        sev, why = "YELLOW", f"npm '{hook}' hook runs automatically on install"
        if DANGER_CMD.search(cmd):
            sev, why = "RED", f"npm '{hook}' hook runs network/shell/eval code on install"
        else:
            # follow a referenced local script one level: node x.js / ./x.sh
            m = re.search(r"(?:node\s+|\./|sh\s+|bash\s+)([\w./-]+\.(?:js|cjs|mjs|sh))", cmd)
            if m:
                target = (root / Path(rel).parent / m.group(1))
                try:
                    if target.is_file() and not target.is_symlink():
                        body = target.read_text(encoding="utf-8", errors="replace")[:2_000_000]
                        if DANGER_CMD.search(body) or "child_process" in body:
                            sev, why = "RED", f"npm '{hook}' runs {m.group(1)}, which contains network/shell code"
                except OSError:
                    pass
        out.append(Finding(sev, "L2", "npm_lifecycle_hook", rel, None, f"{hook}: {trunc(cmd)}", why))
    # dependencies from git / tarball / file URLs
    for section in ("dependencies", "devDependencies", "optionalDependencies"):
        for name, spec in (data.get(section) or {}).items():
            if isinstance(spec, str) and re.match(r"(?:git\+|git:|github:|https?://|file:)", spec):
                out.append(Finding("YELLOW", "L7", "non_registry_dependency", rel, None,
                                   f"{name}: {trunc(spec, 100)}",
                                   "Dependency pulled from git/URL instead of the registry (unpinned, unaudited)"))


def l2_python_setup(rel: str, text: str, out: list[Finding]) -> None:
    """setup.py executes on `pip install` — anything beyond setup() is suspicious."""
    try:
        tree = ast.parse(text)
    except SyntaxError:
        out.append(Finding("YELLOW", "L2", "setup_py_unparseable", rel, None, "SyntaxError",
                           "setup.py could not be parsed — may be deliberately malformed"))
        return
    dangerous = {"system", "popen", "Popen", "run", "call", "check_output", "check_call",
                 "urlopen", "urlretrieve", "exec", "eval", "compile", "spawn", "execv", "execve"}
    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            fn = node.func
            name = fn.attr if isinstance(fn, ast.Attribute) else fn.id if isinstance(fn, ast.Name) else ""
            if name in dangerous:
                out.append(Finding("RED", "L2", "setup_py_exec", rel, node.lineno,
                                   f"call to {name}()",
                                   "setup.py runs this during pip install"))
        if isinstance(node, ast.ClassDef):
            for b in node.bases:
                bname = b.attr if isinstance(b, ast.Attribute) else b.id if isinstance(b, ast.Name) else ""
                if bname in ("install", "develop", "egg_info", "build_py", "sdist"):
                    out.append(Finding("YELLOW", "L2", "setup_py_cmdclass_override", rel, node.lineno,
                                       f"class {node.name}({bname})",
                                       "Custom install command class — runs code at install time"))


def l2_misc(rel: str, name: str, text: str, out: list[Finding]) -> None:
    low = rel.lower().replace("\\", "/")
    if name.endswith(".pth"):
        if re.search(r"^\s*import\s", text, re.MULTILINE):
            out.append(Finding("RED", "L2", "pth_autoexec", rel, None, trunc(text.splitlines()[0] if text else ""),
                               ".pth file with an import line executes on every Python start"))
        else:
            out.append(Finding("INFO", "L2", "pth_file", rel, None, "", ".pth path file present"))
    if name in ("sitecustomize.py", "usercustomize.py"):
        out.append(Finding("RED", "L2", "python_startup_hook", rel, None, name,
                           "Runs automatically on interpreter start if on sys.path"))
    if name == "conftest.py":
        out.append(Finding("INFO", "L2", "pytest_conftest", rel, None, "",
                           "Executes when anyone runs pytest in this tree"))
    if low.endswith(".vscode/tasks.json") and re.search(r"\"runOn\"\s*:\s*\"folderOpen\"", text):
        out.append(Finding("RED", "L2", "vscode_folder_open_task", rel, None, "runOn: folderOpen",
                           "Runs a command the moment the folder is opened in VS Code"))
    if "devcontainer" in low and low.endswith(".json"):
        for key in ("initializeCommand", "onCreateCommand", "postCreateCommand", "postStartCommand", "postAttachCommand"):
            m = re.search(rf"\"{key}\"\s*:\s*(\"[^\"]*\"|\[[^\]]*\])", text)
            if m:
                sev = "RED" if DANGER_CMD.search(m.group(1)) else "YELLOW"
                out.append(Finding(sev, "L2", "devcontainer_hook", rel, None, f"{key}: {trunc(m.group(1), 100)}",
                                   "Runs when the repo is opened in a dev container / Codespace"))
    if low.startswith(".github/workflows/") or "/.github/workflows/" in low:
        if "pull_request_target" in text and re.search(r"ref:\s*\$\{\{\s*github\.event\.pull_request\.head", text):
            out.append(Finding("YELLOW", "L2", "gha_pwn_request", rel, None, "pull_request_target + head checkout",
                               "Classic 'pwn request' CI pattern (secrets exposed to fork code)"))
    if name in (".npmrc", ".yarnrc", ".yarnrc.yml", "pip.conf", ".pypirc") or name.endswith(".npmrc"):
        if re.search(r"registry\s*[=:]|index-url|npmRegistryServer", text):
            out.append(Finding("YELLOW", "L2", "registry_override", rel, None, trunc(text, 120),
                               "Redirects package installs to a non-default registry"))
    if name == "build.rs" and re.search(r"(?:Command::new|reqwest|ureq|TcpStream|std::net)", text):
        sev = "RED" if re.search(r"(?:reqwest|ureq|TcpStream|https?://)", text) else "YELLOW"
        out.append(Finding(sev, "L2", "cargo_build_script", rel, None, "build.rs spawns/networks",
                           "Cargo build script runs at compile time"))
    if name in ("Makefile", "makefile", "GNUmakefile", "Dockerfile", "Justfile", "Taskfile.yml"):
        pass  # covered by curl_pipe_shell in L3


# ---------------------------------------------------------------- L4 python AST

class PyVisitor(ast.NodeVisitor):
    def __init__(self, rel: str, out: list[Finding]):
        self.rel, self.out = rel, out

    def _name(self, fn) -> str:
        if isinstance(fn, ast.Name):
            return fn.id
        if isinstance(fn, ast.Attribute):
            base = self._name(fn.value)
            return f"{base}.{fn.attr}" if base else fn.attr
        return ""

    def visit_Call(self, node: ast.Call):
        name = self._name(node.func)
        short = name.rsplit(".", 1)[-1]
        args = node.args
        non_literal = bool(args) and not isinstance(args[0], ast.Constant)
        if short in ("exec", "eval", "compile") and name in ("exec", "eval", "compile", "builtins.exec", "builtins.eval"):
            # decode->exec chain is RED; any other non-literal is YELLOW
            inner = self._name(args[0].func) if args and isinstance(args[0], ast.Call) else ""
            if any(k in inner for k in ("b64decode", "decompress", "decode", "unhexlify", "loads", "fromhex")):
                self.out.append(Finding("RED", "L4", "py_decode_exec", self.rel, node.lineno,
                                        f"{name}({inner}(...))", "Decodes data then executes it — packed payload"))
            elif non_literal:
                self.out.append(Finding("YELLOW", "L4", "py_dynamic_exec", self.rel, node.lineno,
                                        f"{name}(<non-literal>)", "exec/eval/compile on dynamic input"))
        elif name in ("marshal.loads", "pickle.loads", "dill.loads"):
            sev = "RED" if args and isinstance(args[0], (ast.Constant, ast.Call)) else "YELLOW"
            self.out.append(Finding(sev, "L4", "py_deserialize_code", self.rel, node.lineno, name,
                                    "Deserialises bytes that can contain executable code"))
        elif name in ("__import__", "importlib.import_module") and non_literal:
            self.out.append(Finding("YELLOW", "L4", "py_dynamic_import", self.rel, node.lineno, name,
                                    "Imports a module whose name is computed at runtime"))
        elif short in ("system", "popen") and name.startswith("os."):
            self.out.append(Finding("YELLOW", "L4", "py_shell", self.rel, node.lineno, name,
                                    "Runs a shell command"))
        elif name.startswith("ctypes.") and short in ("CDLL", "WinDLL", "windll", "memmove", "VirtualAlloc"):
            self.out.append(Finding("YELLOW", "L4", "py_ctypes_native", self.rel, node.lineno, name,
                                    "Loads native code / manipulates memory directly"))
        self.generic_visit(node)


def l4_python(rel: str, text: str, out: list[Finding], cov: Coverage) -> None:
    if len(text) > AST_MAX:
        return
    try:
        tree = ast.parse(text, filename=rel)
    except (SyntaxError, ValueError, RecursionError):
        cov.files_ast_failed += 1
        return
    cov.files_ast_parsed += 1
    PyVisitor(rel, out).visit(tree)


# ---------------------------------------------------------------- L5 obfuscation

STR_LIT = re.compile(r"(['\"`])([A-Za-z0-9+/=_\-\\x]{%d,200000})\1" % ENTROPY_MIN_LEN)


def shannon(s: str) -> float:
    if not s:
        return 0.0
    c = Counter(s)
    n = len(s)
    return -sum(v / n * math.log2(v / n) for v in c.values())


def l5_obfuscation(rel: str, ext: str, text: str, out: list[Finding]) -> None:
    if ext not in CODE_EXT or re.search(r"(?:\.min\.|/dist/|/build/|bundle)", rel):
        minified_ok = True
    else:
        minified_ok = False
    has_exec = bool(re.search(r"\b(?:eval|exec|Function|compile)\s*\(", text))
    for m in STR_LIT.finditer(text):
        lit = m.group(2)
        h = shannon(lit)
        if h >= ENTROPY_THRESHOLD:
            line = text.count("\n", 0, m.start()) + 1
            sev = "RED" if has_exec and len(lit) > 1000 else "YELLOW"
            out.append(Finding(sev, "L5", "high_entropy_blob", rel, line,
                               f"{len(lit)} chars, entropy {h:.2f}" + (" + eval/exec in same file" if has_exec else ""),
                               "Long random-looking literal — packed or encrypted payload shape"))
            break  # one per file is enough
    if not minified_ok and ext in CODE_EXT:
        for i, ln in enumerate(text.splitlines(), 1):
            if len(ln) > 5000:
                out.append(Finding("YELLOW", "L5", "giant_line_in_source", rel, i, f"{len(ln)} chars",
                                   "Single enormous line in a hand-written source file"))
                break
        esc = len(re.findall(r"\\x[0-9a-fA-F]{2}|\\u[0-9a-fA-F]{4}", text))
        if esc > 500 and esc * 4 > len(text) * 0.3:
            out.append(Finding("YELLOW", "L5", "escape_density", rel, None, f"{esc} escape sequences",
                               "File is dominated by escape-encoded characters"))


# ---------------------------------------------------------------- L6 unicode

BIDI = re.compile("[‪-‮⁦-⁩]")
INVISIBLE = re.compile("[​-‍⁠﻿­᠎]")
IDENT = re.compile(r"[^\W\d][\w]*", re.UNICODE)


def script_of(ch: str) -> str:
    o = ord(ch)
    if o < 0x80:
        return "latin"
    if 0x0400 <= o <= 0x04FF:
        return "cyrillic"
    if 0x0370 <= o <= 0x03FF:
        return "greek"
    if 0x00C0 <= o <= 0x024F:
        return "latin"
    return "other"


def l6_unicode(rel: str, ext: str, text: str, out: list[Finding]) -> None:
    m = BIDI.search(text)
    if m and ext in CODE_EXT:
        out.append(Finding("RED", "L6", "trojan_source_bidi", rel, text.count("\n", 0, m.start()) + 1,
                           f"U+{ord(m.group(0)):04X}",
                           "Bidirectional control char in code — displayed logic differs from executed logic (CVE-2021-42574)"))
    if ext in CODE_EXT:
        stripped = text.lstrip("﻿")
        m = INVISIBLE.search(stripped)
        if m:
            out.append(Finding("YELLOW", "L6", "invisible_char", rel, stripped.count("\n", 0, m.start()) + 1,
                               f"U+{ord(m.group(0)):04X}", "Invisible character in code (can hide identifiers)"))
        for im in IDENT.finditer(text):
            tok = im.group(0)
            if tok.isascii():
                continue
            scripts = {script_of(c) for c in tok if c.isalpha()}
            if "latin" in scripts and (scripts & {"cyrillic", "greek"}):
                out.append(Finding("YELLOW", "L6", "mixed_script_identifier", rel,
                                   text.count("\n", 0, im.start()) + 1, tok,
                                   "Identifier mixes Latin with Cyrillic/Greek look-alikes (homoglyph)"))
                break


# ---------------------------------------------------------------- L7 supply chain

POPULAR = {
    "npm": ["react", "react-dom", "lodash", "express", "axios", "chalk", "commander", "debug",
            "moment", "request", "typescript", "webpack", "vue", "next", "eslint", "prettier",
            "jquery", "underscore", "uuid", "dotenv", "body-parser", "cors", "jsonwebtoken",
            "mongoose", "socket.io", "redux", "rxjs", "yargs", "inquirer", "colors", "async",
            "bluebird", "fs-extra", "glob", "minimist", "node-fetch", "ws", "tslib", "core-js",
            "electron", "puppeteer", "discord.js", "crypto-js", "bcrypt", "nodemailer",
            "cross-env", "nodemon", "jest", "mocha", "vite", "esbuild", "tailwindcss", "zod"],
    "pypi": ["requests", "numpy", "pandas", "flask", "django", "boto3", "urllib3", "setuptools",
             "pyyaml", "cryptography", "pillow", "scipy", "matplotlib", "beautifulsoup4", "selenium",
             "pytest", "sqlalchemy", "jinja2", "click", "colorama", "tensorflow", "torch",
             "fastapi", "pydantic", "httpx", "aiohttp", "openai", "anthropic", "paramiko",
             "pycryptodome", "python-dateutil", "six", "attrs", "rich", "tqdm", "discord.py",
             "web3", "scikit-learn", "opencv-python", "psycopg2", "pymongo", "redis", "celery"],
}


def norm_pkg(name: str, eco: str) -> str:
    n = name.lower()
    return re.sub(r"[-_.]+", "-", n) if eco == "pypi" else n


def lev(a: str, b: str) -> int:
    if abs(len(a) - len(b)) > 2:
        return 3
    # optimal-string-alignment distance: a swap of two adjacent letters = 1 edit
    d = [[0] * (len(b) + 1) for _ in range(len(a) + 1)]
    for i in range(len(a) + 1):
        d[i][0] = i
    for j in range(len(b) + 1):
        d[0][j] = j
    for i in range(1, len(a) + 1):
        for j in range(1, len(b) + 1):
            cost = a[i - 1] != b[j - 1]
            d[i][j] = min(d[i - 1][j] + 1, d[i][j - 1] + 1, d[i - 1][j - 1] + cost)
            if i > 1 and j > 1 and a[i - 1] == b[j - 2] and a[i - 2] == b[j - 1]:
                d[i][j] = min(d[i][j], d[i - 2][j - 2] + 1)
    return d[-1][-1]


def typosquat_of(name: str, eco: str) -> str | None:
    n = norm_pkg(name, eco)
    pops = [norm_pkg(p, eco) for p in POPULAR.get(eco, [])]
    if n in pops:
        return None
    for p in pops:
        d = lev(n, p)
        if (d == 1 and len(p) >= 4) or (d == 2 and len(p) >= 8):
            return p
        if n.replace("-", "") == p.replace("-", "") and n != p:
            return p
    return None


def collect_deps(root: Path) -> list[dict]:
    deps: list[dict] = []
    for dirpath, dirnames, filenames in os.walk(root, followlinks=False):
        # dependency manifests inside vendored dirs belong to vendored code; skip for dep list only
        if any(part in VENDORED_DIRS for part in Path(dirpath).relative_to(root).parts):
            continue
        for fn in filenames:
            p = Path(dirpath) / fn
            if p.is_symlink():
                continue
            rel = p.relative_to(root).as_posix()
            try:
                if fn == "package.json":
                    d = json.loads(p.read_text(encoding="utf-8", errors="replace"))
                    for sec in ("dependencies", "devDependencies", "optionalDependencies", "peerDependencies"):
                        for k, v in (d.get(sec) or {}).items():
                            deps.append({"eco": "npm", "name": k, "spec": str(v), "file": rel})
                elif re.match(r"requirements.*\.txt$", fn):
                    for line in p.read_text(encoding="utf-8", errors="replace").splitlines():
                        line = line.split("#")[0].strip()
                        m = re.match(r"([A-Za-z0-9_.\-]+)\s*(==\s*([\w.]+))?", line)
                        if m and not line.startswith("-"):
                            deps.append({"eco": "pypi", "name": m.group(1), "spec": m.group(3) or "", "file": rel})
                elif fn == "pyproject.toml":
                    t = p.read_text(encoding="utf-8", errors="replace")
                    blk = re.search(r"^dependencies\s*=\s*\[(.*?)\]", t, re.S | re.M)
                    if blk:
                        for m in re.finditer(r"['\"]([A-Za-z0-9_.\-]+)\s*(?:==\s*([\w.]+))?", blk.group(1)):
                            deps.append({"eco": "pypi", "name": m.group(1), "spec": m.group(2) or "", "file": rel})
                elif fn == "Cargo.toml":
                    t = p.read_text(encoding="utf-8", errors="replace")
                    for sec in re.finditer(r"^\[(?:dev-|build-)?dependencies\]\s*\n(.*?)(?=^\[|\Z)", t, re.S | re.M):
                        for m in re.finditer(r"^([\w-]+)\s*=\s*(?:\"([^\"]+)\"|\{[^}]*version\s*=\s*\"([^\"]+)\")", sec.group(1), re.M):
                            deps.append({"eco": "crates.io", "name": m.group(1), "spec": m.group(2) or m.group(3) or "", "file": rel})
            except Exception:
                continue
    return deps


def l7_supply_chain(root: Path, deps: list[dict], out: list[Finding]) -> None:
    for d in deps:
        if d["eco"] in ("npm", "pypi"):
            near = typosquat_of(d["name"], d["eco"])
            if near:
                out.append(Finding("YELLOW", "L7", "typosquat_suspect", d["file"], None,
                                   f"{d['name']} ~ {near}",
                                   f"Dependency name is one or two edits from popular package '{near}'"))
    # lockfiles resolving outside official registries
    for lf, host_ok in (("package-lock.json", ("registry.npmjs.org",)),
                        ("yarn.lock", ("registry.yarnpkg.com", "registry.npmjs.org")),
                        ("pnpm-lock.yaml", ("registry.npmjs.org",))):
        for p in root.rglob(lf):
            if p.is_symlink() or any(x in p.relative_to(root).parts for x in VENDORED_DIRS):
                continue
            try:
                t = p.read_text(encoding="utf-8", errors="replace")
            except OSError:
                continue
            for m in re.finditer(r"https?://([a-z0-9.\-]+)/", t):
                host = m.group(1)
                if not any(host.endswith(h) for h in host_ok) and "github.com" not in host:
                    out.append(Finding("YELLOW", "L7", "lockfile_foreign_registry", p.relative_to(root).as_posix(),
                                       t.count("\n", 0, m.start()) + 1, host,
                                       "Lockfile resolves a package from a non-official host"))
                    break


# ---------------------------------------------------------------- L8 online

def l8_osv(deps: list[dict], out: list[Finding], cov: Coverage) -> None:
    eco_map = {"npm": "npm", "pypi": "PyPI", "crates.io": "crates.io"}
    queries, index = [], []
    seen = set()
    for d in deps:
        key = (d["eco"], d["name"].lower())
        if key in seen:
            continue
        seen.add(key)
        q = {"package": {"name": d["name"], "ecosystem": eco_map[d["eco"]]}}
        exact = re.fullmatch(r"=?\s*v?(\d+(?:\.\d+){1,3}[\w.\-]*)", d["spec"].strip())
        if exact:
            q["version"] = exact.group(1)
        queries.append(q)
        index.append((d, bool(exact)))
    if not queries:
        cov.layers_run.append("L8-osv (no deps)")
        return
    try:
        results = []
        for i in range(0, len(queries), 500):
            body = json.dumps({"queries": queries[i:i + 500]}).encode()
            req = urllib.request.Request("https://api.osv.dev/v1/querybatch", data=body,
                                         headers={"Content-Type": "application/json",
                                                  "User-Agent": f"repo-rebirth-scan/{VERSION}"})
            with urllib.request.urlopen(req, timeout=60) as r:
                results.extend(json.loads(r.read()).get("results", []))
    except Exception as e:
        cov.layers_skipped.append(f"L8-osv (network error: {type(e).__name__})")
        return
    cov.layers_run.append("L8-osv")
    for (d, exact), res in zip(index, results):
        ids = [v.get("id", "") for v in (res or {}).get("vulns", [])]
        mal = [i for i in ids if i.startswith("MAL-")]
        if mal:
            out.append(Finding("RED", "L8", "osv_malicious_package", d["file"], None,
                               f"{d['name']}: {', '.join(mal[:3])}",
                               "OSV lists this package as known MALWARE"))
        elif exact and ids:
            out.append(Finding("YELLOW", "L8", "osv_known_vulns", d["file"], None,
                               f"{d['name']}@{d['spec']}: {len(ids)} advisories ({', '.join(ids[:3])})",
                               "Pinned version has published vulnerabilities"))


def l8_repo_meta(meta_path: Path, out: list[Finding], cov: Coverage) -> None:
    try:
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
    except Exception:
        cov.layers_skipped.append("L8-repo-meta (unreadable)")
        return
    cov.layers_run.append("L8-repo-meta")
    now = datetime.now(timezone.utc)

    def age_days(iso: str | None) -> int | None:
        if not iso:
            return None
        try:
            return (now - datetime.fromisoformat(iso.replace("Z", "+00:00"))).days
        except ValueError:
            return None
    ra, oa = age_days(meta.get("repo_created_at")), age_days(meta.get("owner_created_at"))
    if ra is not None and ra < 30:
        out.append(Finding("YELLOW", "L8", "young_repo", "(repo)", None, f"{ra} days old",
                           "Repository is under 30 days old"))
    if oa is not None and oa < 30:
        out.append(Finding("YELLOW", "L8", "young_owner_account", "(repo)", None, f"{oa} days old",
                           "Owner account is under 30 days old — common for throwaway malware accounts"))
    stars = meta.get("stars")
    if isinstance(stars, int) and stars > 500 and (meta.get("forks") or 0) < stars / 200:
        out.append(Finding("INFO", "L8", "star_fork_ratio", "(repo)", None,
                           f"{stars} stars / {meta.get('forks')} forks",
                           "Unusual star/fork ratio — stars can be bought"))


# ---------------------------------------------------------------- walk


MAX_PER_RULE_PER_FILE = 50


def line_index(text: str) -> list[int]:
    return [i for i, c in enumerate(text) if c == "\n"] if len(text) < 50_000_000 else []


def line_of(idx: list[int], pos: int) -> int:
    return bisect.bisect_left(idx, pos) + 1


def apply_content_rules(rel: str, ext: str, text: str, offset_line: int, out: list[Finding]) -> None:
    idx: list[int] | None = None
    for sev, rule, rx, why, exts in CONTENT_RULES:
        if exts is not None and ext not in exts:
            continue
        n = 0
        for m in rx.finditer(text):
            if idx is None:
                idx = line_index(text)
            out.append(Finding(sev, "L3", rule, rel, offset_line - 1 + line_of(idx, m.start()),
                               trunc(m.group(0)), why))
            n += 1
            if n >= MAX_PER_RULE_PER_FILE:
                out.append(Finding("INFO", "L3", rule + "_capped", rel, None, f">= {n} matches",
                                   "Further matches of this rule in this file not listed"))
                break


def scan_text_chunked(p: Path, rel: str, ext: str, size: int, out: list[Finding], cov: Coverage) -> str | None:
    """Scan the whole file in overlapping windows. Returns full text if small enough for deeper layers."""
    if size <= AST_MAX:
        with open(p, "rb") as f:
            text = f.read().decode("utf-8", errors="replace")
        apply_content_rules(rel, ext, text, 1, out)
        cov.bytes_scanned += size
        return text
    line_at_buf_start = 1
    prev_tail = b""
    with open(p, "rb") as f:
        while True:
            chunk = f.read(CHUNK)
            if not chunk:
                break
            buf = prev_tail + chunk
            apply_content_rules(rel, ext, buf.decode("utf-8", errors="replace"), line_at_buf_start, out)
            cov.bytes_scanned += len(chunk)
            new_tail = buf[-OVERLAP:]
            line_at_buf_start += buf[: len(buf) - len(new_tail)].count(b"\n")
            prev_tail = new_tail
    return None


def walk(root: Path, out: list[Finding], cov: Coverage) -> None:
    read_budget = MAX_TOTAL_READ
    for dirpath, dirnames, filenames in os.walk(root, followlinks=False):
        # symlinked directories appear in dirnames; never descend, but record
        for d in list(dirnames):
            dp = Path(dirpath) / d
            if dp.is_symlink():
                cov.symlinks_seen += 1
                tgt = os.readlink(dp)
                out.append(Finding("YELLOW", "L1", "symlink_dir", dp.relative_to(root).as_posix(), None, tgt,
                                   "Symlinked directory (not followed)"))
                dirnames.remove(d)
        for fn in filenames:
            p = Path(dirpath) / fn
            rel = p.relative_to(root).as_posix()
            if p.is_symlink():
                cov.symlinks_seen += 1
                tgt = os.readlink(p)
                resolved = (p.parent / tgt).resolve()
                inside = str(resolved).startswith(str(root.resolve()))
                out.append(Finding("YELLOW" if not inside else "INFO", "L1", "symlink", rel, None, tgt,
                                   "Symlink pointing outside the repo (not followed)" if not inside else "Symlink (not followed)"))
                continue
            try:
                st = p.lstat()
            except OSError:
                continue
            cov.files_total += 1
            cov.bytes_total += st.st_size
            ext = p.suffix.lower()
            with open(p, "rb") as f:
                head = f.read(8192)
            kind, magic = sniff(head)
            if kind == "binary":
                cov.files_binary += 1
                if magic:
                    out.append(Finding("RED" if ext not in (".wasm",) else "YELLOW", "L1", "native_executable", rel, None,
                                       magic, "Compiled executable in a source repo — cannot be reviewed as text"))
                elif ext in BYTECODE_EXT:
                    out.append(Finding("YELLOW", "L1", "bytecode", rel, None, ext, "Compiled bytecode with no reviewable source"))
                elif ext in ARCHIVE_EXT:
                    out.append(Finding("YELLOW", "L1", "embedded_archive", rel, None, ext, "Archive inside the repo — contents not scanned"))
                elif ext not in BENIGN_BINARY_EXT:
                    out.append(Finding("YELLOW", "L1", "unknown_binary", rel, None, ext or "(no extension)",
                                       "Unrecognised binary content"))
                continue
            if read_budget <= 0:
                out.append(Finding("YELLOW", "L1", "read_budget_exhausted", rel, None, "",
                                   "Total scan budget hit — remaining files not scanned"))
                continue
            read_budget -= st.st_size
            cov.files_text_scanned += 1
            if head.startswith(b"#!") and ext == "" :
                ext = ".sh"
            text = scan_text_chunked(p, rel, ext, st.st_size, out, cov)
            if text is None:
                out.append(Finding("INFO", "L1", "large_text_file", rel, None, f"{st.st_size:,} bytes",
                                   "Pattern-scanned in chunks; AST/entropy layers skipped for size"))
                continue
            l2_misc(rel, fn, text, out)
            if fn == "package.json":
                l2_package_json(rel, text, root, out)
            if fn == "setup.py":
                l2_python_setup(rel, text, out)
            if ext == ".py":
                l4_python(rel, text, out, cov)
            l5_obfuscation(rel, ext, text, out)
            l6_unicode(rel, ext, text, out)


# ---------------------------------------------------------------- allowlist (user-owned)

def apply_allow(findings: list[Finding], allow_path: Path | None) -> None:
    """Suppressions come ONLY from the user's own config, never from the scanned repo."""
    if not allow_path or not allow_path.exists():
        return
    try:
        rules = json.loads(allow_path.read_text(encoding="utf-8")).get("allow", [])
    except Exception:
        return
    for f in findings:
        if f.severity == "RED" and f.rule in ("trojan_source_bidi", "osv_malicious_package", "native_executable"):
            continue  # never suppressible
        for r in rules:
            if r.get("rule") in (f.rule, "*") and fnmatch.fnmatch(f.path, r.get("path", "*")):
                f.suppressed_by = r.get("reason", "user allowlist")
                break


# ---------------------------------------------------------------- report

def verdict(findings: list[Finding]) -> str:
    live = [f for f in findings if not f.suppressed_by]
    if any(f.severity == "RED" for f in live):
        return "RED"
    if any(f.severity == "YELLOW" for f in live):
        return "YELLOW"
    return "CLEAR"


def residual_risk(cov: Coverage) -> list[str]:
    r = [
        "Static analysis cannot see behaviour that only appears at runtime (time bombs, server-delivered payloads, logic that activates for specific users).",
        "Novel obfuscation that matches none of the rules above can pass.",
    ]
    if "L8-osv" not in cov.layers_run:
        r.append("Known-malicious-package lookup (OSV) did NOT run. Re-run with --online to close this gap.")
    if cov.files_ast_failed:
        r.append(f"{cov.files_ast_failed} Python file(s) failed to parse; AST layer did not inspect them.")
    if cov.files_binary:
        r.append(f"{cov.files_binary} binary file(s) were inventoried but their contents cannot be reviewed.")
    r.append("Need behavioural evidence? Run the original only via the sandbox command from `verify_diff.py --emit-docker` (no network, read-only, all capabilities dropped).")
    return r


def write_report(out_dir: Path, root: Path, findings: list[Finding], cov: Coverage) -> str:
    v = verdict(findings)
    findings.sort(key=lambda f: (-SEV_ORDER[f.severity], f.layer, f.path))
    live = [f for f in findings if not f.suppressed_by]
    counts = Counter(f.severity for f in live)
    lines = [
        "# Repo Scan Report", "",
        f"**Scanner**: repo-rebirth scan v{VERSION}",
        f"**Target**: `{root}`",
        f"**Scanned at**: {datetime.now(timezone.utc).isoformat()}", "",
        f"## Verdict: [{v}] {v}", "",
    ]
    if v == "RED":
        lines.append("**Stop.** Do not open, build, install, or study this code further without an explicit decision. "
                     "At least one high-confidence malicious or auto-executing pattern fired.")
    elif v == "YELLOW":
        lines.append("Suspicious signals found. Each needs a human decision before the pipeline continues.")
    else:
        lines.append("No signals fired in the layers that ran. **CLEAR is not SAFE** — read the coverage and residual-risk sections.")
    lines += ["", "## Counts", f"- RED: {counts['RED']}", f"- YELLOW: {counts['YELLOW']}", f"- INFO: {counts['INFO']}",
              f"- Suppressed by your allowlist: {sum(1 for f in findings if f.suppressed_by)}", "",
              "## Coverage",
              f"- Files: {cov.files_total:,} total, {cov.files_text_scanned:,} text-scanned, {cov.files_binary:,} binary",
              f"- Bytes: {cov.bytes_scanned:,} of {cov.bytes_total:,} pattern-scanned",
              f"- Python AST: {cov.files_ast_parsed} parsed, {cov.files_ast_failed} failed",
              f"- Symlinks seen (never followed): {cov.symlinks_seen}",
              f"- Layers run: {', '.join(cov.layers_run)}",
              f"- Layers skipped: {', '.join(cov.layers_skipped) or 'none'}", ""]
    for sev in ("RED", "YELLOW", "INFO"):
        group = [f for f in live if f.severity == sev]
        if not group:
            continue
        lines.append(f"## {sev} findings")
        by_rule: dict[str, list[Finding]] = {}
        for f in group:
            by_rule.setdefault(f.rule, []).append(f)
        for rule, items in by_rule.items():
            lines.append(f"### `{rule}` [{items[0].layer}] ({len(items)})")
            lines.append(f"_{items[0].why}_")
            for f in items[:25]:
                loc = f"`{f.path}`" + (f":{f.line}" if f.line else "")
                lines.append(f"- {loc} — `{f.evidence}`")
            if len(items) > 25:
                lines.append(f"- ...{len(items) - 25} more in scan-raw.json")
            lines.append("")
    sup = [f for f in findings if f.suppressed_by]
    if sup:
        lines.append("## Suppressed (your allowlist)")
        for f in sup:
            lines.append(f"- `{f.path}` {f.rule} — reason: {f.suppressed_by}")
        lines.append("")
    lines.append("## Residual risk")
    for r in residual_risk(cov):
        lines.append(f"- {r}")
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "scan-report.md").write_text("\n".join(lines), encoding="utf-8")
    (out_dir / "scan-raw.json").write_text(json.dumps({
        "scanner_version": VERSION, "verdict": v, "coverage": asdict(cov),
        "findings": [asdict(f) for f in findings]}, indent=2), encoding="utf-8")
    return v


def main() -> int:
    ap = argparse.ArgumentParser(description="Multi-layer static scanner for untrusted code.")
    ap.add_argument("target", type=Path)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--online", action="store_true", help="Query OSV.dev for known-vulnerable/malicious deps")
    ap.add_argument("--repo-meta", type=Path, help="repo-meta.json written by fetch_repo.py")
    ap.add_argument("--allow", type=Path, help="Your own suppression file (never the repo's)")
    a = ap.parse_args()
    if not a.target.is_dir():
        print(f"ERROR: {a.target} is not a directory", file=sys.stderr)
        return 3
    root = a.target
    findings: list[Finding] = []
    cov = Coverage(layers_run=["L1-inventory", "L2-autoexec", "L3-content", "L4-python-ast",
                               "L5-obfuscation", "L6-unicode"])
    walk(root, findings, cov)
    deps = collect_deps(root)
    l7_supply_chain(root, deps, findings)
    cov.layers_run.append("L7-supply-chain")
    if a.online:
        l8_osv(deps, findings, cov)
    else:
        cov.layers_skipped.append("L8-osv (offline; pass --online)")
    if a.repo_meta:
        l8_repo_meta(a.repo_meta, findings, cov)
    uniq: dict[tuple, Finding] = {}
    for f in findings:  # chunk overlap can double-report a match
        uniq.setdefault((f.rule, f.path, f.line, f.evidence), f)
    findings = list(uniq.values())
    apply_allow(findings, a.allow)
    v = write_report(a.out, root, findings, cov)
    print(f"Verdict: {v}  ({len(findings)} findings)  report: {a.out / 'scan-report.md'}", file=sys.stderr)
    return {"CLEAR": 0, "YELLOW": 1, "RED": 2}[v]


if __name__ == "__main__":
    for _s in (sys.stdin, sys.stdout, sys.stderr):  # Windows consoles/pipes default to cp1252
        if _s is not None and hasattr(_s, "reconfigure"):
            _s.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
