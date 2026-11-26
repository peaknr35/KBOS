#!/usr/bin/env python3
"""
rev_native.py — static facts from native binaries (ELF, PE, Mach-O). The binary is never run.

Built in (pure Python, no tools needed):
  format, architecture, sections, symbols, imports/exports, linked libraries,
  strings with file offsets and virtual addresses, hardening flags, language and
  packer hints (Go, Rust, C++, .NET, PyInstaller, Electron/Node, Qt, Node SEA).
Optional provider (used only if installed; it parses the file, it doesn't run it):
  objdump  disassembly, string cross-references, call edges between functions.

Usage:
    python rev_native.py <binary> [--terms search,query] [--json]
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import struct
import subprocess
import sys
from dataclasses import dataclass, field, asdict
from pathlib import Path

MAX_READ = 512 * 1024 * 1024
STR_MIN = 5

ELF_MACHINES = {3: "x86", 62: "x86-64", 40: "ARM", 183: "AArch64", 243: "RISC-V", 8: "MIPS", 20: "PowerPC", 21: "PowerPC64"}
PE_MACHINES = {0x14C: "x86", 0x8664: "x86-64", 0x1C0: "ARM", 0xAA64: "AArch64", 0x1C4: "ARMv7"}
MACHO_CPUS = {7: "x86", 0x01000007: "x86-64", 12: "ARM", 0x0100000C: "AArch64"}

# What common native APIs do, in plain English. Used to explain call edges.
API_MEANING = {
    "strstr": "finds a substring (case-sensitive)", "strcasestr": "finds a substring ignoring case",
    "memmem": "finds a byte sequence inside a buffer", "strncmp": "compares the start of two strings",
    "strcmp": "compares two strings", "strcasecmp": "compares two strings ignoring case",
    "regcomp": "compiles a POSIX regular expression", "regexec": "matches text against a compiled regular expression",
    "pcre2_compile_8": "compiles a PCRE2 regular expression", "pcre2_match_8": "matches text with PCRE2",
    "fnmatch": "matches a shell-style wildcard pattern", "glob": "lists files that match a wildcard pattern",
    "fopen": "opens a file", "fgets": "reads a file one line at a time", "getline": "reads a file one line at a time",
    "fread": "reads bytes from a file", "open": "opens a file", "read": "reads bytes from a file descriptor",
    "mmap": "maps a file into memory", "opendir": "opens a directory to list it", "readdir": "lists directory entries",
    "nftw": "walks a directory tree", "fts_open": "walks a directory tree", "stat": "reads file metadata",
    "qsort": "sorts an array", "bsearch": "binary-searches a sorted array", "tolower": "lower-cases a character",
    "towlower": "lower-cases a wide character", "toupper": "upper-cases a character",
    "printf": "prints formatted text", "puts": "prints a line", "fprintf": "prints formatted text to a stream",
    "malloc": "allocates memory", "realloc": "grows an allocation", "free": "releases memory",
    "sqlite3_open": "opens an SQLite database", "sqlite3_open_v2": "opens an SQLite database",
    "sqlite3_prepare_v2": "prepares an SQL query", "sqlite3_bind_text": "binds text into an SQL query",
    "sqlite3_step": "runs an SQL query one row at a time", "sqlite3_exec": "runs SQL",
    "curl_easy_perform": "makes an HTTP request (libcurl)", "curl_easy_setopt": "configures an HTTP request (libcurl)",
    "connect": "opens a network connection", "send": "sends data over a socket", "recv": "receives data from a socket",
    "getaddrinfo": "looks up a host name", "SSL_connect": "starts a TLS connection", "SSL_write": "sends encrypted data",
    "EVP_EncryptInit_ex": "starts encryption (OpenSSL)", "EVP_DigestInit_ex": "starts hashing (OpenSSL)",
    "pthread_create": "starts a thread", "fork": "starts a child process", "execve": "runs another program",
    "system": "runs a shell command", "popen": "runs a shell command and reads its output",
    "dlopen": "loads a library at runtime", "dlsym": "looks up a function in a loaded library",
    "CreateFileW": "opens a file (Windows)", "ReadFile": "reads from a file (Windows)",
    "FindFirstFileW": "starts listing files (Windows)", "FindNextFileW": "continues listing files (Windows)",
    "CompareStringW": "compares strings with locale rules (Windows)", "StrStrIW": "finds a substring ignoring case (Windows)",
    "lstrcmpiW": "compares strings ignoring case (Windows)", "WinHttpSendRequest": "sends an HTTP request (Windows)",
    "InternetOpenUrlW": "opens a URL (Windows)", "RegOpenKeyExW": "opens a registry key (Windows)",
    "RegQueryValueExW": "reads a registry value (Windows)", "CreateProcessW": "starts another program (Windows)",
    "ShellExecuteW": "opens a file or URL with its default program (Windows)",
    "OpenClipboard": "opens the clipboard (Windows)", "GetClipboardData": "reads the clipboard (Windows)",
    "SetClipboardData": "writes the clipboard (Windows)", "CryptProtectData": "encrypts data for the current user (Windows)",
    "CFStringFind": "finds a substring (macOS CoreFoundation)", "SecItemCopyMatching": "reads the macOS keychain",
}


@dataclass
class Section:
    name: str
    offset: int
    size: int
    addr: int
    flags: str = ""


@dataclass
class Symbol:
    name: str
    addr: int
    size: int
    kind: str           # func | object | other
    bind: str           # global | local | weak | undefined
    section: str = ""


@dataclass
class StringHit:
    value: str
    offset: int
    addr: int | None
    section: str
    encoding: str = "ascii"


@dataclass
class Binary:
    path: str
    sha256: str
    size: int
    format: str
    arch: str = "unknown"
    bits: int = 0
    endian: str = "little"
    kind: str = ""                 # executable | shared library | object | ...
    entry: int | None = None
    sections: list[Section] = field(default_factory=list)
    symbols: list[Symbol] = field(default_factory=list)
    imports: list[dict] = field(default_factory=list)      # {name, library}
    exports: list[str] = field(default_factory=list)
    libraries: list[str] = field(default_factory=list)
    hardening: dict = field(default_factory=dict)
    hints: list[dict] = field(default_factory=list)          # {what, evidence}
    limitations: list[str] = field(default_factory=list)

    def section_of(self, off: int) -> Section | None:
        for s in self.sections:
            if s.offset <= off < s.offset + s.size and s.size:
                return s
        return None

    def va_of(self, off: int) -> int | None:
        s = self.section_of(off)
        return None if s is None or not s.addr else s.addr + (off - s.offset)

    def off_of(self, va: int) -> int | None:
        for s in self.sections:
            if s.addr and s.addr <= va < s.addr + s.size:
                return s.offset + (va - s.addr)
        return None


def _cstr(data: bytes, off: int, limit: int = 4096) -> str:
    if off < 0 or off >= len(data):
        return ""
    end = data.find(b"\0", off, off + limit)
    return data[off:end if end != -1 else off + limit].decode("utf-8", "replace")


# ------------------------------------------------------------------ ELF

def parse_elf(b: Binary, d: bytes) -> None:
    cls, enc = d[4], d[5]
    b.bits = 64 if cls == 2 else 32
    b.endian = "little" if enc == 1 else "big"
    e = "<" if enc == 1 else ">"
    if cls == 2:
        (etype, mach, _v, entry, phoff, shoff, _fl, _eh, phes, phn, shes, shn, shstr) = struct.unpack_from(e + "HHIQQQIHHHHHH", d, 16)
    else:
        (etype, mach, _v, entry, phoff, shoff, _fl, _eh, phes, phn, shes, shn, shstr) = struct.unpack_from(e + "HHIIIIIHHHHHH", d, 16)
    b.arch = ELF_MACHINES.get(mach, f"machine {mach}")
    b.entry = entry
    b.kind = {1: "relocatable object", 2: "executable", 3: "shared object / PIE executable", 4: "core dump"}.get(etype, str(etype))
    raw = []
    for i in range(shn):
        o = shoff + i * shes
        if o + shes > len(d):
            b.limitations.append("section table runs past the end of the file")
            break
        if cls == 2:
            nm, typ, flg, addr, off, sz, link, _info, _al, ent = struct.unpack_from(e + "IIQQQQIIQQ", d, o)
        else:
            nm, typ, flg, addr, off, sz, link, _info, _al, ent = struct.unpack_from(e + "IIIIIIIIII", d, o)
        raw.append((nm, typ, flg, addr, off, sz, link, ent))
    names = raw[shstr] if raw and shstr < len(raw) else None
    for (nm, typ, flg, addr, off, sz, link, ent) in raw:
        name = _cstr(d, names[4] + nm) if names else ""
        b.sections.append(Section(name, off if typ != 8 else 0, sz if typ != 8 else 0, addr,
                                  ("X" if flg & 4 else "") + ("W" if flg & 1 else "") + ("A" if flg & 2 else "")))
    # program headers → hardening
    interp, stack_exec, relro = False, None, False
    for i in range(phn):
        o = phoff + i * phes
        if o + phes > len(d):
            break
        if cls == 2:
            ptype, pflags = struct.unpack_from(e + "II", d, o)
        else:
            ptype = struct.unpack_from(e + "I", d, o)[0]
            pflags = struct.unpack_from(e + "I", d, o + 24)[0]
        if ptype == 3:
            interp = True
        elif ptype == 0x6474E551:
            stack_exec = bool(pflags & 1)
        elif ptype == 0x6474E552:
            relro = True
    # symbols
    def syms(sec_type: int, undefined_as_import: bool):
        for (nm, typ, flg, addr, off, sz, link, ent) in raw:
            if typ != sec_type or not ent:
                continue
            strtab = raw[link] if link < len(raw) else None
            if not strtab:
                continue
            for j in range(sz // ent):
                o = off + j * ent
                if cls == 2:
                    sn, info, _oth, shndx, val, ssz = struct.unpack_from(e + "IBBHQQ", d, o)
                else:
                    sn, val, ssz, info, _oth, shndx = struct.unpack_from(e + "IIIBBH", d, o)
                name = _cstr(d, strtab[4] + sn)
                if not name:
                    continue
                stype, sbind = info & 0xF, info >> 4
                kind = {2: "func", 1: "object"}.get(stype, "other")
                bind = "undefined" if shndx == 0 else {0: "local", 1: "global", 2: "weak"}.get(sbind, "other")
                sec = b.sections[shndx].name if 0 < shndx < len(b.sections) else ""
                yield Symbol(name, val, ssz, kind, bind, sec), undefined_as_import
    seen = set()
    for sym, _ in list(syms(2, False)) + list(syms(11, True)):
        key = (sym.name, sym.addr, sym.bind)
        if key in seen:
            continue
        seen.add(key)
        b.symbols.append(sym)
    # dynamic section: libraries and BIND_NOW
    bind_now = False
    for (nm, typ, flg, addr, off, sz, link, ent) in raw:
        if typ != 6 or not ent:
            continue
        dynstr = raw[link] if link < len(raw) else None
        for j in range(sz // ent):
            if cls == 2:
                tag, val = struct.unpack_from(e + "qQ", d, off + j * ent)
            else:
                tag, val = struct.unpack_from(e + "iI", d, off + j * ent)
            if tag == 0:
                break
            if tag == 1 and dynstr:
                b.libraries.append(_cstr(d, dynstr[4] + val))
            elif tag == 24 or (tag == 30 and val & 8) or (tag == 0x6FFFFFFB and val & 1):
                bind_now = True
    und = sorted({s.name.split("@")[0] for s in b.symbols if s.bind == "undefined"})
    b.imports = [{"name": n, "library": ""} for n in und]
    b.exports = sorted({s.name for s in b.symbols if s.bind in ("global", "weak") and s.kind == "func" and s.addr})
    b.hardening = {
        "pie": etype == 3 and interp,
        "nx": stack_exec is False,
        "relro": "full" if relro and bind_now else ("partial" if relro else "none"),
        "stack_canary": "__stack_chk_fail" in und,
        "fortify": any(n.endswith("_chk") and n.startswith("__") for n in und),
        "stripped": not any(t == 2 for (_, t, *_r) in raw),
    }


# ------------------------------------------------------------------ PE

def parse_pe(b: Binary, d: bytes) -> None:
    pe = struct.unpack_from("<I", d, 0x3C)[0]
    if d[pe:pe + 4] != b"PE\0\0":
        raise ValueError("MZ file without a PE header")
    mach, nsec, _ts, _st, _ns, opt_size, chars = struct.unpack_from("<HHIIIHH", d, pe + 4)
    b.arch = PE_MACHINES.get(mach, hex(mach))
    opt = pe + 24
    magic = struct.unpack_from("<H", d, opt)[0]
    b.bits = 64 if magic == 0x20B else 32
    b.entry = struct.unpack_from("<I", d, opt + 16)[0]
    b.kind = "DLL" if chars & 0x2000 else "executable"
    dll_chars = struct.unpack_from("<H", d, opt + 70)[0]
    dd = opt + (112 if magic == 0x20B else 96)
    ndd = struct.unpack_from("<I", d, dd - 4)[0]
    dirs = [struct.unpack_from("<II", d, dd + 8 * i) for i in range(min(ndd, 16))]
    so = opt + opt_size
    for i in range(nsec):
        name = d[so + 40 * i: so + 40 * i + 8].rstrip(b"\0").decode("latin-1")
        vsz, va, rsz, rptr = struct.unpack_from("<IIII", d, so + 40 * i + 8)
        flags = struct.unpack_from("<I", d, so + 40 * i + 36)[0]
        b.sections.append(Section(name, rptr, min(rsz, vsz) if vsz else rsz, va,
                                  ("X" if flags & 0x20000000 else "") + ("W" if flags & 0x80000000 else "")))

    def off(rva: int) -> int | None:
        for s in b.sections:
            if s.addr <= rva < s.addr + max(s.size, 1):
                return s.offset + (rva - s.addr)
        return None
    # imports
    if len(dirs) > 1 and dirs[1][0]:
        o = off(dirs[1][0])
        while o is not None and o + 20 <= len(d):
            oft, _t, _f, name_rva, ft = struct.unpack_from("<IIIII", d, o)
            if not name_rva:
                break
            lib = _cstr(d, off(name_rva) or 0)
            b.libraries.append(lib)
            t = off(oft or ft)
            step, flag = (8, 1 << 63) if b.bits == 64 else (4, 1 << 31)
            for _ in range(4096):
                if t is None or t + step > len(d):
                    break
                v = struct.unpack_from("<Q" if step == 8 else "<I", d, t)[0]
                if not v:
                    break
                if v & flag:
                    b.imports.append({"name": f"ordinal {v & 0xFFFF}", "library": lib})
                else:
                    ho = off(v & 0x7FFFFFFF)
                    if ho is not None:
                        b.imports.append({"name": _cstr(d, ho + 2), "library": lib})
                t += step
            o += 20
    # exports
    if dirs and dirs[0][0]:
        o = off(dirs[0][0])
        if o is not None:
            nnames, afun, anames = struct.unpack_from("<III", d, o + 24)[0], 0, struct.unpack_from("<I", d, o + 32)[0]
            no = off(anames)
            for i in range(min(nnames, 65536)):
                if no is None:
                    break
                b.exports.append(_cstr(d, off(struct.unpack_from("<I", d, no + 4 * i)[0]) or 0))
    if len(dirs) > 14 and dirs[14][0]:
        b.hints.append({"what": ".NET assembly (managed code)", "evidence": "CLR runtime header present"})
    b.hardening = {"aslr": bool(dll_chars & 0x40), "high_entropy_va": bool(dll_chars & 0x20), "nx": bool(dll_chars & 0x100),
                   "cfg": bool(dll_chars & 0x4000), "no_seh": bool(dll_chars & 0x400),
                   "signed": len(dirs) > 4 and dirs[4][0] != 0}


# ------------------------------------------------------------------ Mach-O

def parse_macho(b: Binary, d: bytes) -> None:
    if d[:4] in (b"\xca\xfe\xba\xbe", b"\xbe\xba\xfe\xca"):
        n = struct.unpack_from(">I", d, 4)[0]
        archs = [struct.unpack_from(">IIIII", d, 8 + 20 * i) for i in range(min(n, 8))]
        b.hints.append({"what": "universal (fat) binary", "evidence": ", ".join(MACHO_CPUS.get(a[0], hex(a[0])) for a in archs)})
        best = next((a for a in archs if a[0] == 0x0100000C), archs[0])
        sub = d[best[2]:best[2] + best[3]]
        parse_macho(b, sub)
        b.limitations.append(f"analysed the {MACHO_CPUS.get(best[0], 'first')} slice of a universal binary; offsets are slice-relative")
        return
    magic = struct.unpack_from("<I", d, 0)[0]
    if magic not in (0xFEEDFACF, 0xFEEDFACE):
        raise ValueError("unsupported Mach-O byte order")
    is64 = magic == 0xFEEDFACF
    cpu, _sub, ftype, ncmds, _sz, flags = struct.unpack_from("<iiIIII", d, 4)
    b.arch = MACHO_CPUS.get(cpu & 0xFFFFFFFF, hex(cpu & 0xFFFFFFFF))
    b.bits = 64 if is64 else 32
    b.kind = {1: "object", 2: "executable", 6: "dynamic library", 8: "bundle"}.get(ftype, str(ftype))
    o = 32 if is64 else 28
    sect_names = [""]
    symtab = None
    for _ in range(min(ncmds, 4096)):
        cmd, cmdsize = struct.unpack_from("<II", d, o)
        if cmd == 0x19 and is64:
            nsects = struct.unpack_from("<I", d, o + 64)[0]
            for i in range(nsects):
                so = o + 72 + 80 * i
                sname = d[so:so + 16].rstrip(b"\0").decode("latin-1")
                seg = d[so + 16:so + 32].rstrip(b"\0").decode("latin-1")
                addr, size, offset = struct.unpack_from("<QQI", d, so + 32)
                b.sections.append(Section(f"{seg},{sname}", offset, size, addr, "X" if sname == "__text" else ""))
                sect_names.append(f"{seg},{sname}")
        elif cmd == 0x2:
            symtab = struct.unpack_from("<IIII", d, o + 8)
        elif cmd in (0xC, 0x80000018, 0xD):
            name_off = struct.unpack_from("<I", d, o + 8)[0]
            b.libraries.append(_cstr(d, o + name_off))
        elif cmd == 0x80000028:
            b.entry = struct.unpack_from("<Q", d, o + 8)[0]
        elif cmd == 0x1D:
            b.hardening["signed"] = True
        o += cmdsize
    if symtab:
        symoff, nsyms, stroff, _ = symtab
        ent = 16 if is64 else 12
        for i in range(min(nsyms, 2_000_000)):
            so = symoff + ent * i
            if so + ent > len(d):
                break
            if is64:
                strx, ntype, nsect, _desc, val = struct.unpack_from("<IBBHQ", d, so)
            else:
                strx, ntype, nsect, _desc, val = struct.unpack_from("<IBBhI", d, so)
            if ntype & 0xE0:
                continue                                   # debug (stab) entries
            name = _cstr(d, stroff + strx)
            if not name:
                continue
            undefined = (ntype & 0x0E) == 0
            ext = bool(ntype & 0x01)
            sec = sect_names[nsect] if 0 < nsect < len(sect_names) else ""
            b.symbols.append(Symbol(name.lstrip("_") if name.startswith("_") else name, val, 0,
                                    "func" if sec.endswith("__text") else "other",
                                    "undefined" if undefined else ("global" if ext else "local"), sec))
    b.imports = [{"name": s.name, "library": ""} for s in b.symbols if s.bind == "undefined"]
    b.exports = [s.name for s in b.symbols if s.bind == "global" and s.kind == "func"]
    b.hardening.update({"pie": bool(flags & 0x200000), "stack_canary": any(i["name"] == "__stack_chk_fail" for i in b.imports),
                        "signed": b.hardening.get("signed", False)})


# ------------------------------------------------------------------ strings and hints

def scan_strings(b: Binary, d: bytes, min_len: int = STR_MIN, limit: int = 200_000) -> list[StringHit]:
    out: list[StringHit] = []
    for m in re.finditer(rb"[\x20-\x7e\t]{%d,}" % min_len, d):
        sec = b.section_of(m.start())
        out.append(StringHit(m.group().decode("ascii"), m.start(), b.va_of(m.start()), sec.name if sec else ""))
        if len(out) >= limit:
            b.limitations.append(f"string scan stopped at {limit} strings")
            return out
    for m in re.finditer(rb"(?:[\x20-\x7e]\x00){%d,}" % min_len, d):
        sec = b.section_of(m.start())
        out.append(StringHit(m.group().decode("utf-16-le"), m.start(), b.va_of(m.start()), sec.name if sec else "", "utf-16le"))
        if len(out) >= limit * 2:
            break
    return out


def language_hints(b: Binary, d: bytes) -> None:
    probes = [
        (rb"\xff Go buildinf:", "Go program", "Go build-info header"),
        (rb"go1\.\d+(?:\.\d+)?", "Go toolchain version", None),
        (rb"/rustc/[0-9a-f]{40}", "Rust program", "rustc path embedded"),
        (rb"rust_panic|rust_begin_unwind", "Rust program", None),
        (rb"MEI\x0c\x0b\x0a\x0b\x0e", "PyInstaller bundle (Python app)", "PyInstaller cookie"),
        (rb"NODE_SEA_BLOB", "Node.js single-executable app", "SEA blob marker"),
        (rb"Electron/\d+\.\d+", "Electron runtime", None),
        (rb"QApplication|Qt5Core|Qt6Core", "Qt GUI toolkit", None),
        (rb"_ZN[0-9]", "C++ (mangled names)", None),
        (rb"Wails|wails\.io", "Wails (Go + web UI)", None),
        (rb"__TAURI__|tauri::", "Tauri (Rust + web UI)", None),
        (rb"libflutter|flutter_assets", "Flutter app", None),
    ]
    seen = set()
    for rx, what, ev in probes:
        m = re.search(rx, d[:MAX_READ])
        if m and what not in seen:
            seen.add(what)
            b.hints.append({"what": what, "evidence": ev or m.group().decode("latin-1")[:60], "offset": m.start()})


def parse(path: Path) -> tuple[Binary, bytes]:
    d = path.read_bytes()[:MAX_READ]
    b = Binary(str(path), hashlib.sha256(d).hexdigest(), path.stat().st_size, "unknown")
    if path.stat().st_size > MAX_READ:
        b.limitations.append(f"only the first {MAX_READ // 2**20} MiB were read")
    try:
        if d[:4] == b"\x7fELF":
            b.format = "ELF"
            parse_elf(b, d)
        elif d[:2] == b"MZ":
            b.format = "PE"
            parse_pe(b, d)
        elif d[:4] in (b"\xcf\xfa\xed\xfe", b"\xce\xfa\xed\xfe", b"\xca\xfe\xba\xbe"):
            b.format = "Mach-O"
            parse_macho(b, d)
        else:
            b.limitations.append("not a recognised executable format; only strings were read")
    except (struct.error, ValueError, IndexError) as e:
        b.limitations.append(f"header parsing stopped early ({e}); the file may be truncated, packed or malformed")
    language_hints(b, d)
    return b, d


def is_native(path: Path) -> bool:
    try:
        with open(path, "rb") as f:
            h = f.read(4)
        return h == b"\x7fELF" or h[:2] == b"MZ" or h in (b"\xcf\xfa\xed\xfe", b"\xce\xfa\xed\xfe", b"\xca\xfe\xba\xbe")
    except OSError:
        return False


# ------------------------------------------------------------------ objdump provider

@dataclass
class Disasm:
    functions: dict = field(default_factory=dict)     # name -> {"addr", "lines": [(addr, text)]}
    xrefs: dict = field(default_factory=dict)         # target addr -> [function names]
    calls: dict = field(default_factory=dict)         # function -> [callee names]
    tool: str = ""
    limitations: list[str] = field(default_factory=list)


FN_RX = re.compile(r"^([0-9a-f]+) <(.+?)>:\s*$")
INS_RX = re.compile(r"^\s+([0-9a-f]+):\s+(.*)$")
CALL_RX = re.compile(r"\b(call|callq|bl|blx|jmp|b)\s+([0-9a-f]+)\s+<([^>+]+)(\+0x[0-9a-f]+)?>")
LOCAL_CALL_RX = re.compile(r"\b(?:call|callq|bl|blx)\s+([0-9a-f]+)\s+<[^>]+\+0x[0-9a-f]+>")


def call_target(ins: str) -> tuple[str | None, int | None]:
    """(symbol name, None) for a call to a named symbol; (None, address) for a call into the
    middle of a labelled region, which in a stripped binary is a call to an unnamed function."""
    m = CALL_RX.search(ins)
    if not m:
        return None, None
    op, addr, name, off = m.groups()
    if off:
        return (None, int(addr, 16)) if op in ("call", "callq", "bl", "blx") else (None, None)
    if op in ("jmp", "b") and "@" not in name:
        return None, None
    return name.split("@")[0], None
REF_RX = re.compile(r"#\s*(?:0x)?([0-9a-f]{3,16})\b|\b0x([0-9a-f]{4,16})\b")


def objdump_available() -> str | None:
    return shutil.which("objdump") or shutil.which("llvm-objdump")


def disassemble(path: Path, b: Binary, max_bytes: int = 64 * 2**20, timeout: int = 90) -> Disasm:
    tool = objdump_available()
    out = Disasm(tool=tool or "")
    if not tool:
        out.limitations.append("no disassembler installed (objdump or llvm-objdump); only built-in facts were used")
        return out
    text_size = sum(s.size for s in b.sections if "X" in s.flags)
    if text_size > max_bytes:
        out.limitations.append(f"code is {text_size // 2**20} MiB; disassembly skipped above {max_bytes // 2**20} MiB")
        return out
    args = [tool, "-d", "--no-show-raw-insn", "-C", "-w"]
    if b.arch in ("x86", "x86-64"):
        args += ["-M", "intel"]
    try:
        proc = subprocess.run(args + [str(path)], capture_output=True, text=True, timeout=timeout,
                              env={"PATH": "/usr/bin:/bin:/usr/local/bin", "LC_ALL": "C"}, encoding="utf-8", errors="replace")
    except subprocess.TimeoutExpired:
        out.limitations.append(f"disassembly timed out after {timeout}s")
        return out
    cur = None
    for line in proc.stdout.splitlines():
        m = FN_RX.match(line)
        if m:
            cur = m.group(2)
            out.functions[cur] = {"addr": int(m.group(1), 16), "lines": []}
            continue
        m = INS_RX.match(line)
        if not m or cur is None:
            continue
        addr, ins = int(m.group(1), 16), m.group(2).strip()
        fn = out.functions[cur]
        if len(fn["lines"]) < 4000:
            fn["lines"].append((addr, ins))
        name, local = call_target(ins)
        if local is not None:
            name = f"@{local:x}"
        if name and name != cur:
            lst = out.calls.setdefault(cur, [])
            if name not in lst:
                lst.append(name)
        for r in REF_RX.finditer(ins):
            v = int(r.group(1) or r.group(2), 16)
            out.xrefs.setdefault(v, [])
            if cur not in out.xrefs[v]:
                out.xrefs[v].append(cur)
    if not out.functions:
        out.limitations.append("the disassembler returned no functions (stripped or unsupported architecture)")
    elif ".text" in out.functions and not any(not n.startswith(".") and "@" not in n for n in out.functions):
        split_stripped(out)
    by_addr = {v["addr"]: k for k, v in out.functions.items()}
    for f, cs in out.calls.items():
        out.calls[f] = [by_addr.get(int(c[1:], 16), c) if c.startswith("@") else c for c in cs]
        out.calls[f] = [c for c in dict.fromkeys(out.calls[f]) if not c.startswith("@") and c != f]
    return out


def split_stripped(out: Disasm) -> None:
    """Stripped binaries come back as whole sections. Recover likely function boundaries:
    a new function starts at endbr64 / a frame-setup push after a ret, jmp or padding."""
    new_fns: dict = {}
    for name, fn in out.functions.items():
        if not name.startswith(".") or name not in (".text", ".init", ".fini", ".plt.sec", ".plt"):
            new_fns[name] = fn
            continue
        if name != ".text":
            new_fns[name] = fn
            continue
        lines = fn["lines"]
        starts = {lines[0][0]} if lines else set()
        for addr, ins in lines:
            op = ins.split()[0] if ins.split() else ""
            if op in ("endbr64", "endbr32"):
                starts.add(addr)
            m = LOCAL_CALL_RX.search(ins)
            if m:
                starts.add(int(m.group(1), 16))
        if len(starts) < 3:                       # no CET markers: fall back to "code after ret/padding"
            prev_end = False
            for addr, ins in lines:
                op = ins.split()[0] if ins.split() else ""
                if prev_end and not op.startswith(("nop", "int3", "xchg")):
                    starts.add(addr)
                prev_end = op in ("ret", "retq", "hlt", "ud2") or (prev_end and op.startswith(("nop", "int3", "xchg")))
        cur = None
        for addr, ins in lines:
            if addr in starts or cur is None:
                cur = f"fn_{addr:x}"
                new_fns[cur] = {"addr": addr, "lines": [], "guessed": True}
            new_fns[cur]["lines"].append((addr, ins))
    out.functions = {k: v for k, v in new_fns.items() if v["lines"] and not all(i.split()[0].startswith(("nop", "int3", "xchg")) for _, i in v["lines"] if i.split())}
    out.xrefs, out.calls = {}, {}
    for fname, fn in out.functions.items():
        for addr, ins in fn["lines"]:
            name, local = call_target(ins)
            callee = f"@{local:x}" if local is not None else name
            if callee and callee != fname and not callee.startswith("."):
                lst = out.calls.setdefault(fname, [])
                if callee not in lst:
                    lst.append(callee)
            for r in REF_RX.finditer(ins):
                v = int(r.group(1) or r.group(2), 16)
                lst = out.xrefs.setdefault(v, [])
                if fname not in lst:
                    lst.append(fname)
    out.limitations.append("stripped binary: function boundaries were recovered from instruction patterns (names like fn_1189 are guesses)")


def summary(b: Binary) -> dict:
    s = asdict(b)
    s["sections"] = [asdict(x) for x in b.sections[:60]]
    s["symbols"] = len(b.symbols)
    s["imports"] = b.imports[:200]
    s["exports"] = b.exports[:200]
    return s


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("binary", type=Path)
    ap.add_argument("--terms", default="")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    b, d = parse(a.binary)
    terms = [t.lower() for t in a.terms.split(",") if t]
    hits = [h for h in scan_strings(b, d) if not terms or any(t in h.value.lower() for t in terms)]
    if a.json:
        print(json.dumps({"binary": summary(b), "strings": [asdict(h) for h in hits[:500]]}, indent=2))
        return 0
    print(f"{b.format} {b.arch} {b.bits}-bit {b.kind}  sha256 {b.sha256[:16]}…")
    print(f"libraries: {', '.join(b.libraries) or '-'}")
    print(f"imports: {len(b.imports)}  exports: {len(b.exports)}  symbols: {len(b.symbols)}")
    print(f"hardening: {b.hardening}")
    for h in b.hints:
        print(f"hint: {h['what']} ({h['evidence']})")
    for h in hits[:40]:
        print(f"  0x{h.offset:08x} {h.section:12} {h.value[:100]}")
    for lim in b.limitations:
        print(f"limitation: {lim}")
    return 0


if __name__ == "__main__":
    for _s in (sys.stdin, sys.stdout, sys.stderr):  # Windows consoles/pipes default to cp1252
        if _s is not None and hasattr(_s, "reconfigure"):
            _s.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
