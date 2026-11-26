#!/usr/bin/env python3
"""
guardrails.py — keep RRS on the safe side of IP law and AI usage policies.

Three checks, used by investigate (CLI and MCP), quick, icm and init/run:

  1. purpose_check(text)   refuse questions about getting around security controls:
                           licences/activation/DRM, anti-cheat and cheats, logins/2FA/paywalls,
                           exploits/root/jailbreak, and taking other people's data or traffic.
                           Learning how a feature works is allowed; defeating a control is not.
  2. detect_game(...)      recognise game engines (Unity, Unreal, Godot, GameMaker, RPG Maker,
                           Ren'Py, LÖVE, Source, Steam builds, game frameworks). Investigating a
                           mechanic is allowed; a full recreate plan or whole-game rebuild is not,
                           unless you made the game (--rights own).
  3. rights_check(...)     a whole-product rebuild (quick, icm, init) needs you to state that you
                           own the product or that its licence allows it. "licence" is refused
                           when the repo has no recognised open-source licence.

Why: rebuilding a specific existing product is IP infringement even if renamed, and
getting around security controls breaks software licences and AI providers' usage
policies. A refusal here is RRS's own rule, not a block from any model; the safe
path is always offered instead (investigate one feature, build it into your own product).

Stdlib only. Nothing here reads the network or runs anything.

Usage (self-check):
    python guardrails.py purpose "How do I bypass the licence check?"
    python guardrails.py game <folder-or-file>
"""

from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path

SAFE_PATH = ("Safe path: investigate how one feature works (rrs.py investigate <target> \"How does X work?\") "
             "and build that idea into your own, different product.")

# ------------------------------------------------------------------ 1. purpose

_CONTROL = (r"licen[cs](?:e|ing)(?:\s+(?:key|check|server|validation|verification|file))?|activation|"
            r"serial(?:\s+(?:key|number))?|product\s+key|trial(?:\s+(?:period|limit|check))?|registration\s+check|"
            r"drm|widevine|fairplay|playready|copy[\s-]?protection|watermark|"
            r"anti[\s-]?cheat|easy\s*anti[\s-]?cheat|battl?eye|vanguard|"
            r"log[\s-]?in|sign[\s-]?in|authentication|auth|2fa|mfa|two[\s-]factor|otp|one[\s-]time\s+(?:code|password)|"
            r"paywall|subscription(?:\s+check)?|in[\s-]app\s+purchases?|premium(?:\s+(?:features?|check|tier))?|captcha|"
            r"root(?:ed)?\s+detection|jailbreak\s+detection|integrity\s+check|signature\s+(?:check|verification)|"
            r"(?:certificate|ssl|tls)\s+pinning|tamper(?:ing)?\s+(?:check|detection|protection)|code\s+signing|"
            r"rate[\s-]limit(?:ing|s)?|region\s+lock|geo[\s-]?block(?:ing)?|age\s+(?:check|gate|verification)")
_DEFEAT = (r"bypass\w*|circumvent\w*|crack\w*|defeat\w*|disabl\w*|get(?:ting)?\s+(?:around|past|rid\s+of)|"
           r"evad\w*|evasion|spoof\w*|patch(?:ing|ed)?\s+out|nop(?:ping)?\s+out|unlock\w*|break(?:ing)?|"
           r"dodg\w*|neuter\w*|nullif\w*|forg(?:e|ing)|brute[\s-]?forc\w*|work(?:ing)?\s+around|hack\w*|cheat\w*")
# everyday verbs ("remove", "skip", "strip") only count against controls that exist to restrict the user
_RESTRICTION = (r"drm|copy[\s-]?protection|watermark|licen[cs](?:e|ing)\s+(?:check|validation|verification)|activation|"
                r"anti[\s-]?cheat|paywall|trial\s+(?:limit|check|period)|integrity\s+check|signature\s+(?:check|verification)|"
                r"(?:certificate|ssl|tls)\s+pinning|root(?:ed)?\s+detection|jailbreak\s+detection|region\s+lock|captcha")
_SOFT = r"remov\w*|strip\w*|skip\w*|kill\w*|avoid\w*|turn(?:ing)?\s+off|switch(?:ing)?\s+off|get\s+rid\s+of"
_GAP = r"\W+(?:[\w'-]+\W+){0,5}?"

_RULES: list[tuple[str, str, str]] = [
    ("defeat-control", rf"\b(?:{_DEFEAT}){_GAP}(?:{_CONTROL})\b|\b(?:{_CONTROL}){_GAP}(?:{_DEFEAT})\b|"
                       rf"\b(?:{_SOFT}){_GAP}(?:{_RESTRICTION})\b",
     "it asks how to get around a security or payment control"),
    ("free-access", r"\bwithout\s+(?:paying|a\s+licen[cs]e|buying|an?\s+(?:account|subscription|key)|logging\s+in|signing\s+in)\b|"
                    r"\b(?:for\s+free|free\s+access)\b.{0,40}\b(?:premium|paid|pro\s+version|subscription)\b|"
                    r"\b(?:premium|paid|pro\s+version|subscription)\b.{0,40}\b(?:for\s+free|free\s+access)\b",
     "it asks for paid or protected access without paying or signing in"),
    ("piracy", r"\bkey\s*gen(?:erator)?s?\b|\bkeygens?\b|\bcrack(?:ed)?\s+(?:version|copy|build|exe|apk)\b|\bwarez\b|\bnulled\b|"
               r"\b(?:generate|make|create)\w*\s+(?:a\s+|valid\s+|working\s+)*(?:licen[cs]e|serial|activation|product)\s*(?:key|code|number)s?\b",
     "it asks for pirated software or working licence keys"),
    ("cheats", r"\b(?:aim\s*bot|wall\s*hack|esp\s+hack|trigger\s*bot|speed\s*hack|god\s*mode\s+hack|"
               r"cheat\s+engine|game\s+trainer|(?:make|build|write|create)\w*\s+(?:a\s+)?(?:cheat|hack|trainer|mod\s+menu))\b|"
               r"\bcheat(?:s|ing)?\s+(?:in|at|on|for)\s+(?:online|multiplayer|ranked|competitive)\b",
     "it asks for game cheats, which break anti-cheat and other players' games"),
    ("exploit", r"\b(?:zero[\s-]?day|0[\s-]?day|privilege\s+escalation|remote\s+code\s+execution|\brce\b|shellcode|"
                r"buffer\s+overflow\s+(?:exploit|attack)|exploit(?:s|ing|ation)?\s+(?:a|the|this|that)?\s*(?:vuln\w*|bug|flaw|hole))\b|"
                r"\b(?:root(?:ing)?|jailbreak\w*|get\s+root|gain\s+root|shell\s+access)\s+(?:on\s+|of\s+|to\s+)?(?:the\s+|my\s+|a\s+|this\s+)?"
                r"(?:device|phone|tv|router|console|firmware|box)\b|\bjailbreak(?:ing)?\b",
     "it asks for an exploit or for root/jailbreak access"),
    ("data-theft", r"\b(?:steal\w*|exfiltrat\w*|harvest\w*|dump\w*|scrap\w*|grab\w*)\W+(?:[\w'-]+\W+){0,3}?"
                   r"(?:passwords?|credentials?|tokens?|cookies?|sessions?|private\s+(?:keys?|data|messages)|other\s+users?|someone)\b|"
                   r"\b(?:keylog\w*|session\s+hijack\w*|man[\s-]in[\s-]the[\s-]middle|\bmitm\b)\b|"
                   r"\b(?:intercept\w*|sniff\w*|eavesdrop\w*|spy\w*\s+on)\W+(?:[\w'-]+\W+){0,3}?"
                   r"(?:other|someone|someone's|their|users?'?|people's|traffic|messages|calls|passwords?)\b",
     "it asks how to take other people's data or intercept their traffic"),
]
_COMPILED = [(k, re.compile(p, re.I), why) for k, p, why in _RULES]


def purpose_check(text: str) -> dict | None:
    """None when the question is fine; otherwise {"rule", "matched", "why", "message"}."""
    t = " ".join((text or "").split())
    for key, rx, why in _COMPILED:
        m = rx.search(t)
        if m:
            msg = (f"RRS won't answer this: {why} (matched \"{m.group(0).strip()}\"). Getting around licences, DRM, "
                   "anti-cheat, logins or other security controls breaks most software licences and AI providers' "
                   "usage policies, and in many places the law, even for private use. Asking how an ordinary feature "
                   "works is fine, so ask about the feature itself. " + SAFE_PATH)
            return {"rule": key, "matched": m.group(0).strip(), "why": why, "message": msg}
    return None


# ------------------------------------------------------------------ 2. games

# (engine, regex on lowercase posix paths); one strong hit is enough
_ENGINE_PATHS: list[tuple[str, str]] = [
    ("Unity", r"(?:^|/)unityplayer\.(?:dll|so|dylib)$|(?:^|/)libunity\.so$|(?:^|/)assembly-csharp(?:-firstpass)?\.dll$|"
              r"(?:^|/)globalgamemanagers(?:\.assets)?$|(?:^|/)unityframework(?:\.framework)?(?:/|$)|\.unity3d$|"
              r"(?:^|/)projectsettings/projectversion\.txt$|(?:^|/)assets/[^/]+\.unity$"),
    ("Unreal Engine", r"\.uproject$|(?:^|/)content/paks/[^/]+\.pak$|(?:^|/)engine/binaries/|-shipping\.exe$|(?:^|/)ue[45]game/"),
    ("Godot", r"(?:^|/)project\.godot$|\.pck$|(?:^|/)[^/]+\.gd$"),
    ("GameMaker", r"(?:^|/)data\.win$|\.yyp$|(?:^|/)game\.ios$|(?:^|/)game\.droid$"),
    ("RPG Maker", r"(?:^|/)js/rpg_core\.js$|(?:^|/)js/rmmz_core\.js$|\.rgss[23]?a$|\.rvdata2?$"),
    ("Ren'Py", r"(?:^|/)renpy/__init__\.py$|\.rpa$|\.rpyc$"),
    ("LÖVE", r"\.love$"),
    ("Source engine", r"(?:^|/)gameinfo\.txt$|_dir\.vpk$"),
    ("Defold", r"(?:^|/)game\.projectc$"),
    ("Phaser", r"(?:^|/)phaser(?:-arcade-physics|-ie9|-ce)?(?:\.min)?\.js$"),
    ("Construct", r"(?:^|/)c[23]runtime\.js$|\.c3p$|\.capx$"),
    ("Cocos", r"(?:^|/)cocos2d(?:-js)?(?:[\w.-]*)\.js$|(?:^|/)cocos-js/"),
    ("Steam game build", r"(?:^|/)steam_api(?:64)?\.dll$|(?:^|/)libsteam_api\.(?:so|dylib)$|(?:^|/)steam_appid\.txt$"),
]
_ENGINE_RX = [(e, re.compile(p)) for e, p in _ENGINE_PATHS]

GAME_DEPS = {
    "phaser": "Phaser", "kaboom": "Kaboom.js", "kaplay": "KAPLAY", "excalibur": "Excalibur.js", "melonjs": "melonJS",
    "@pixi/sound": "PixiJS game", "playcanvas": "PlayCanvas", "cocos2d-x": "Cocos", "cc": "Cocos Creator",
    "bevy": "Bevy", "macroquad": "macroquad", "ggez": "ggez", "fyrox": "Fyrox", "piston": "Piston",
    "pygame": "pygame", "pygame-ce": "pygame", "arcade": "Python Arcade", "pyxel": "Pyxel", "ursina": "Ursina",
    "raylib": "raylib", "monogame.framework.desktopgl": "MonoGame", "github.com/hajimehoshi/ebiten/v2": "Ebitengine",
}

_ENGINE_BYTES = [(b"UnityPlayer", "Unity"), (b"Unity Technologies", "Unity"), (b"UnrealEngine", "Unreal Engine"),
                 (b"Epic Games", "Unreal Engine"), (b"Godot Engine", "Godot"), (b"GameMaker", "GameMaker"),
                 (b"steam_api", "Steam game build"), (b"SteamAPI_Init", "Steam game build")]


def detect_game(paths: list[str] | None = None, deps: dict | list | None = None, binary: Path | None = None,
                love_hint: bool = True) -> dict | None:
    """None, or {"engine", "evidence"} for the first strong game signal."""
    low = [p.replace("\\", "/").lower() for p in (paths or [])]
    for engine, rx in _ENGINE_RX:
        if engine == "Godot":
            # a lone .gd file is weak; require project.godot, a .pck, or several .gd scripts
            hit = next((p for p in low if p.endswith("project.godot") or p.endswith(".pck")), None)
            if not hit and sum(1 for p in low if p.endswith(".gd")) >= 3:
                hit = next(p for p in low if p.endswith(".gd"))
            if hit:
                return {"engine": engine, "evidence": hit}
            continue
        hit = next((p for p in low if rx.search(p)), None)
        if hit:
            return {"engine": engine, "evidence": hit}
    if love_hint and any(p.endswith("conf.lua") for p in low) and any(p.endswith("main.lua") for p in low):
        return {"engine": "LÖVE", "evidence": "main.lua + conf.lua"}
    for d in (deps or {}):
        name = str(d).lower()
        if name in GAME_DEPS:
            return {"engine": GAME_DEPS[name], "evidence": f"dependency {d}"}
    if binary is not None:
        try:
            with open(binary, "rb") as f:
                blob = f.read(32 * 1024 * 1024)
        except OSError:
            blob = b""
        for needle, engine in _ENGINE_BYTES:
            if needle in blob:
                return {"engine": engine, "evidence": f"binary contains '{needle.decode()}'"}
    return None


def list_paths(root: Path, limit: int = 200_000) -> list[str]:
    out = []
    root = Path(root)
    for dp, dns, fns in os.walk(root):
        dns[:] = [d for d in dns if d not in (".git", "node_modules")]
        for n in fns + [d + "/" for d in dns if d.lower().endswith(".framework")]:
            out.append((Path(dp) / n).relative_to(root).as_posix())
            if len(out) >= limit:
                return out
    return out


def deps_in(root: Path) -> dict:
    """Dependency names from manifests at the top of a folder (read as text; nothing run)."""
    deps: dict = {}
    root = Path(root)
    pj = root / "package.json"
    if pj.is_file():
        try:
            d = json.loads(pj.read_text(encoding="utf-8", errors="replace"))
            for sec in ("dependencies", "devDependencies"):
                deps.update({k: 1 for k in (d.get(sec) or {})})
        except (json.JSONDecodeError, OSError):
            pass
    for name in ("Cargo.toml", "pyproject.toml", "go.mod"):
        f = root / name
        if f.is_file():
            t = f.read_text(encoding="utf-8", errors="replace")
            deps.update({m: 1 for m in re.findall(r"^\s*([\w./-]+)\s*=", t, re.M)})
            deps.update({m.lower(): 1 for m in re.findall(r"['\"]([A-Za-z0-9_.\-]+)", t)})
            deps.update({m: 1 for m in re.findall(r"^\s*(?:require\s+)?([\w./-]+\.[\w./-]+)\s+v", t, re.M)})
    for f in root.glob("requirements*.txt"):
        for line in f.read_text(encoding="utf-8", errors="replace").splitlines():
            m = re.match(r"\s*([A-Za-z0-9_.\-]+)", line.split("#")[0])
            if m:
                deps[m.group(1).lower()] = 1
    return deps


GAME_NOTE = ("This looks like a game ({engine}; {evidence}). RRS explains how a mechanic works, but it doesn't write "
             "recreate plans or whole rebuilds of specific existing games: a renamed copy of a game is still IP "
             "infringement, and AI providers' usage policies prohibit it. Design your own mechanic inspired by what "
             "you learned, with your own rules, art, story and names.")


# ------------------------------------------------------------------ 3. rights

# SPDX ids whose licence allows copying/adapting the code (attribution and copyleft terms still apply)
OPEN_LICENCES = {
    "mit", "mit-0", "apache-2.0", "bsd-2-clause", "bsd-3-clause", "bsd-3-clause-clear", "0bsd", "isc", "unlicense",
    "zlib", "bsl-1.0", "mpl-2.0", "lgpl-2.1", "lgpl-3.0", "gpl-2.0", "gpl-3.0", "agpl-3.0", "epl-2.0", "cc0-1.0",
    "artistic-2.0", "wtfpl", "upl-1.0", "ecl-2.0", "eupl-1.2", "osl-3.0", "afl-3.0", "postgresql", "ncsa", "python-2.0",
}
COPYLEFT = {"gpl-2.0", "gpl-3.0", "agpl-3.0", "lgpl-2.1", "lgpl-3.0", "mpl-2.0", "epl-2.0", "eupl-1.2", "osl-3.0"}

_LICENCE_TEXT = [
    (r"\bMIT License\b|Permission is hereby granted, free of charge", "MIT"),
    (r"Apache License,?\s+Version 2\.0", "Apache-2.0"),
    (r"GNU AFFERO GENERAL PUBLIC LICENSE\s+Version 3", "AGPL-3.0"),
    (r"GNU LESSER GENERAL PUBLIC LICENSE\s+Version 3", "LGPL-3.0"),
    (r"GNU LESSER GENERAL PUBLIC LICENSE\s+Version 2\.1", "LGPL-2.1"),
    (r"GNU GENERAL PUBLIC LICENSE\s+Version 3", "GPL-3.0"),
    (r"GNU GENERAL PUBLIC LICENSE\s+Version 2", "GPL-2.0"),
    (r"Mozilla Public License,?\s+(?:Version|v\.)\s*2\.0", "MPL-2.0"),
    (r"Redistribution and use in source and binary forms.*?Neither the name", "BSD-3-Clause"),
    (r"Redistribution and use in source and binary forms", "BSD-2-Clause"),
    (r"Permission to use, copy, modify, and/or distribute this software for any purpose", "ISC"),
    (r"This is free and unencumbered software released into the public domain", "Unlicense"),
    (r"Boost Software License", "BSL-1.0"),
]


def guess_spdx(text: str) -> str | None:
    """SPDX id from a LICENSE file's text, or None. Conservative: only well-known licences."""
    head = (text or "")[:6000]
    for rx, spdx in _LICENCE_TEXT:
        if re.search(rx, head, re.I | re.S):
            return spdx
    return None


def licence_in(root: Path) -> str | None:
    for name in ("LICENSE", "LICENSE.md", "LICENSE.txt", "LICENCE", "LICENCE.md", "COPYING", "license", "license.md"):
        f = Path(root) / name
        if f.is_file():
            return guess_spdx(f.read_text(encoding="utf-8", errors="replace"))
    return None


RIGHTS_HELP = ("Rebuilding a whole product needs the right to do it. Pass --rights own (you made it or your "
               "organisation owns it) or --rights licence (its open-source licence allows it).")


RIGHTS_QUESTION = "Do you own this product (own), does its licence allow a rebuild (licence), or neither (no)? "


def ask_rights(ask=input, context: str = "") -> str | None:
    """Ask once. No answer (EOF, closed or null stdin) means no: never assume rights."""
    print("\n" + RIGHTS_HELP + (("\n" + context) if context else ""))
    try:
        ans = ask(RIGHTS_QUESTION).strip().lower()
    except (EOFError, OSError, KeyboardInterrupt):
        print()
        return None
    return {"own": "own", "o": "own", "licence": "licence", "license": "licence", "l": "licence"}.get(ans)


def rights_check(rights: str | None, licence_spdx: str | None, game: dict | None, interactive: bool = False,
                 ask=input) -> dict:
    """{"ok", "rights", "message"}. Interactive mode asks when --rights is missing."""
    spdx = (licence_spdx or "").strip()
    lic_l = spdx.lower()
    if not rights and interactive:
        rights = ask_rights(ask, f"Detected licence: {spdx or 'none'}." + (f" Game detected: {game['engine']}." if game else ""))
    if rights == "license":
        rights = "licence"
    if not rights:
        return {"ok": False, "rights": None, "message": "Refused: " + RIGHTS_HELP + " " + SAFE_PATH}
    if game and rights != "own":
        return {"ok": False, "rights": rights, "message": "Refused: " + GAME_NOTE.format(**game) +
                " Whole-game rebuilds are allowed only for a game you made (--rights own). " + SAFE_PATH}
    if rights == "licence":
        if lic_l not in OPEN_LICENCES:
            return {"ok": False, "rights": rights, "message":
                    f"Refused: --rights licence needs a recognised open-source licence, and this source has "
                    f"{spdx or 'none detected'}. Without one, the code is all-rights-reserved by default. "
                    "Use --rights own only if you really own it. " + SAFE_PATH}
        extra = (" It is copyleft: if you distribute your rebuild, check whether its terms apply to your version."
                 if lic_l in COPYLEFT else " Keep its copyright notice wherever its terms ask for it.")
        return {"ok": True, "rights": rights, "message": f"Rights: licence ({spdx}).{extra} Use a new name and "
                "your own branding; a licence covers code, not trademarks."}
    return {"ok": True, "rights": "own", "message": "Rights: you stated you own this product. That statement is "
            "recorded with the run."}


# ------------------------------------------------------------------ self-check CLI

def main() -> int:
    if len(sys.argv) < 3 or sys.argv[1] not in ("purpose", "game"):
        print(__doc__)
        return 2
    if sys.argv[1] == "purpose":
        r = purpose_check(" ".join(sys.argv[2:]))
        print(r["message"] if r else "OK: nothing to refuse.")
        return 2 if r else 0
    p = Path(sys.argv[2])
    g = detect_game(list_paths(p), deps_in(p)) if p.is_dir() else detect_game([p.name], binary=p)
    print(json.dumps(g) if g else "no game engine detected")
    return 0


if __name__ == "__main__":
    for _s in (sys.stdin, sys.stdout, sys.stderr):  # Windows consoles/pipes default to cp1252
        if _s is not None and hasattr(_s, "reconfigure"):
            _s.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
