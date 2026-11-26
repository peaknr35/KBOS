# Scanner Layers (v3)

Reference for stage 02. Rules live in `scripts/scan_repo.py`; this file explains them.

| Layer | What it catches | Typical severity |
|---|---|---|
| L1 inventory | native executables by magic bytes (ELF/PE/Mach-O/wasm/dex) even without an extension; bytecode; embedded archives; symlinks (never followed) | RED / YELLOW |
| L2 auto-exec | every npm lifecycle hook (follows `node x.js` one level); setup.py calls via AST; cmdclass overrides; `.pth` import lines; sitecustomize; VS Code `folderOpen` tasks; devcontainer hooks; GitHub `pull_request_target` + head checkout; registry overrides; Cargo `build.rs` | RED / YELLOW |
| L3 content | Discord/Telegram exfil, paste-site droppers, curl/wget piped to a shell, PowerShell cradles, base64/hex → eval, obfuscator signatures, raw-IP requests, full-env dumps, browser credential/wallet paths, credential files, persistence | RED / YELLOW |
| L4 Python AST | decode→exec chains, dynamic exec/eval/compile, marshal/pickle loads, dynamic imports, ctypes native loads | RED / YELLOW |
| L5 obfuscation | long high-entropy literals (worse next to eval), giant lines in hand-written source, escape-sequence density | RED / YELLOW |
| L6 unicode | bidi controls (Trojan Source, CVE-2021-42574), invisible characters, mixed-script identifiers | RED / YELLOW |
| L7 supply chain | typosquats (≤2 edits incl. transpositions vs popular packages), git/URL deps, lockfiles resolving off-registry | YELLOW |
| L8 online (`--online`) | OSV.dev `MAL-` advisories (known malware), vulnerable pinned versions, repo/owner < 30 days old | RED / YELLOW |

## Guarantees about the scanner itself
- Never imports or executes target code (`ast.parse` builds a tree without running it). Run it with `python -I`.
- No directory is skipped. Attackers hide payloads in `dist/` and `node_modules/`.
- Every regex is bounded. A 4 MB single-line file scans in about 2 s, so a scan can't be dodged by timing out.
- Max 50 reports per rule per file. Duplicates from chunk overlaps are removed.
- Suppressions come only from the user's `_config/scan-allow.json`. Bidi, OSV-malware and native-executable findings can never be suppressed.

## Reporting rules for the agent
Lead with the verdict. For RED, give the exact file, line and rule. For YELLOW, group by rule. For CLEAR, list the coverage and the residual-risk section. Never say "safe".
