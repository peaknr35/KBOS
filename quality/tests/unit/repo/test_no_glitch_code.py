"""KBOS learned from Glitch (`E:\\glitch`, read-only, 2026-11-11), but Glitch has no licence: its code, hooks, prompts and
wording may not ship or run in KBOS (history/milestones/M73-personal-world/spec.md, "Out"). On 2026-11-12 a copy of
Glitch's `.claude/` and tool configs was found in this repo and moved to `_archive/` (private, never imported).

This fails if Glitch's name shows up again where KBOS ships or runs code: the skills, the agents, the app, the
factory and the tool config folders. History and the archive may name it; they record where ideas came from."""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
SHIPPED = (".claude", "app/src", "app/plugins", "factory", ".codex", ".cursor", ".gemini", ".githooks")
SKIP_PARTS = {"__pycache__", "node_modules", "worktrees", "data"}
TEXT = {".md", ".py", ".json", ".toml", ".yaml", ".yml", ".txt", ".sh", ".js", ".ts"}


def test_no_glitch_code_or_wording_where_kbos_ships():
    hits = []
    for top in SHIPPED:
        base = ROOT / top
        if not base.exists():
            continue
        for f in base.rglob("*"):
            if not f.is_file() or SKIP_PARTS & set(f.relative_to(ROOT).parts):
                continue
            rel = f.relative_to(ROOT).as_posix()
            if "glitch" in rel.lower():
                hits.append(rel)
            elif f.suffix in TEXT and "glitch" in f.read_text(encoding="utf-8", errors="ignore").lower():
                hits.append(rel)
    assert not hits, "Glitch has no licence: keep its code and wording out of KBOS (move to _archive/): " + ", ".join(hits[:20])
