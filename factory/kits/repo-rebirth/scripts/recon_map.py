#!/usr/bin/env python3
"""
recon_map.py — Build a screen/flow/component map from a fetched webapp
quarantine OR a repo quarantine.

Stdlib only. No code execution. Reads HTML/CSS/source files as text.

Usage:
    python recon_map.py <quarantine> --out <output_dir>
"""

from __future__ import annotations

import argparse
import csv
import html.parser
import json
import re
import sys
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class Screen:
    path: str              # URL path or file path
    title: str
    purpose: str           # inferred from h1/title/filename
    inputs: list[str] = field(default_factory=list)   # form fields
    outputs: list[str] = field(default_factory=list)  # tables, cards, feeds
    links_to: list[str] = field(default_factory=list) # other screens


@dataclass
class ComponentHit:
    name: str          # inferred component name
    kind: str          # button, card, nav, form, table, modal
    occurrences: int


class ScreenParser(html.parser.HTMLParser):
    def __init__(self):
        super().__init__()
        self.title = ""
        self.h1 = ""
        self.inputs: list[str] = []
        self.links: list[str] = []
        self.component_tags: Counter = Counter()
        self.has_table = False
        self.has_form = False
        self.has_nav = False
        self.has_modal = False
        self._in_title = False
        self._in_h1 = False

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "title":
            self._in_title = True
        elif tag == "h1":
            self._in_h1 = True
        elif tag == "input":
            if a.get("name"):
                self.inputs.append(f"{a['name']}:{a.get('type','text')}")
        elif tag == "a" and a.get("href"):
            self.links.append(a["href"])
        elif tag == "table":
            self.has_table = True
        elif tag == "form":
            self.has_form = True
        elif tag == "nav":
            self.has_nav = True
        # heuristics: common class-based component hints
        cls = a.get("class", "")
        for name, kind in [
            ("btn", "button"), ("button", "button"),
            ("card", "card"), ("modal", "modal"), ("dialog", "modal"),
            ("nav", "nav"), ("sidebar", "nav"),
            ("tab", "tab"), ("toast", "notification"),
        ]:
            if name in cls.lower():
                self.component_tags[kind] += 1
                if kind == "modal":
                    self.has_modal = True

    def handle_endtag(self, tag):
        if tag == "title":
            self._in_title = False
        elif tag == "h1":
            self._in_h1 = False

    def handle_data(self, data):
        if self._in_title:
            self.title += data
        elif self._in_h1:
            self.h1 += data


def infer_purpose(path: str, title: str, h1: str) -> str:
    base = title.strip() or h1.strip()
    if not base:
        # infer from path
        p = path.rstrip("/").split("/")[-1] or "root"
        p = re.sub(r"[-_]", " ", p)
        base = p.title()
    return base[:120]


def scan_html_quarantine(root: Path) -> tuple[list[Screen], Counter]:
    screens: list[Screen] = []
    all_components: Counter = Counter()

    html_files = list(root.rglob("*.html")) + list(root.rglob("*.htm"))
    for hf in html_files:
        try:
            content = hf.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        parser = ScreenParser()
        try:
            parser.feed(content)
        except Exception:
            continue
        rel = hf.relative_to(root).as_posix()
        screen = Screen(
            path=rel,
            title=parser.title.strip()[:120],
            purpose=infer_purpose(rel, parser.title, parser.h1),
            inputs=parser.inputs,
            outputs=[],
            links_to=parser.links,
        )
        if parser.has_table:
            screen.outputs.append("table")
        if parser.has_form:
            screen.outputs.append("form")
        screens.append(screen)
        all_components.update(parser.component_tags)

    return screens, all_components


def scan_repo_quarantine(root: Path) -> list[dict]:
    """For a non-HTML repo: produce a module map instead of screens."""
    modules = []
    for p in root.rglob("*"):
        if not p.is_file():
            continue
        if any(skip in p.parts for skip in {".git", "node_modules", "__pycache__", "dist", "build", "target"}):
            continue
        rel = p.relative_to(root)
        parts = rel.parts
        if len(parts) >= 1:
            top = parts[0]
            modules.append({"top": top, "path": str(rel), "ext": p.suffix})
    # Group by top-level dir
    by_top: dict[str, list[dict]] = defaultdict(list)
    for m in modules:
        by_top[m["top"]].append(m)
    return [{"module": k, "file_count": len(v), "extensions": list(Counter(x["ext"] for x in v).most_common(3))} for k, v in sorted(by_top.items())]


def infer_flows(screens: list[Screen]) -> list[dict]:
    """Guess primary user flows from inputs/outputs and link structure."""
    flows = []
    # Auth flow
    auth_inputs = {"email", "password", "username", "login", "signin", "signup"}
    for s in screens:
        for i in s.inputs:
            name = i.split(":")[0].lower()
            if any(w in name for w in auth_inputs):
                flows.append({"name": "Auth", "screen": s.path, "evidence": f"input: {i}"})
                break
    # Checkout flow
    checkout_inputs = {"card", "cvv", "zip", "billing", "shipping"}
    for s in screens:
        for i in s.inputs:
            name = i.split(":")[0].lower()
            if any(w in name for w in checkout_inputs):
                flows.append({"name": "Checkout", "screen": s.path, "evidence": f"input: {i}"})
                break
    # Search flow
    for s in screens:
        for i in s.inputs:
            name = i.split(":")[0].lower()
            if "search" in name or "query" in name or "q" == name:
                flows.append({"name": "Search", "screen": s.path, "evidence": f"input: {i}"})
                break
    return flows


def write_outputs(out: Path, screens: list[Screen], components: Counter, flows: list[dict], modules: list[dict]) -> None:
    out.mkdir(parents=True, exist_ok=True)
    (out / "screens").mkdir(exist_ok=True)

    # Per-screen markdown
    for s in screens:
        safe = re.sub(r"[^a-zA-Z0-9]+", "_", s.path).strip("_")[:80] or "root"
        f = out / "screens" / f"{safe}.md"
        f.write_text(
            f"# {s.title or s.purpose}\n\n"
            f"- Path: `{s.path}`\n"
            f"- Purpose: {s.purpose}\n"
            f"- Inputs: {', '.join(s.inputs) if s.inputs else 'none'}\n"
            f"- Outputs: {', '.join(s.outputs) if s.outputs else 'none'}\n"
            f"- Links to: {len(s.links_to)} other paths\n",
            encoding="utf-8",
        )

    # recon-map.md
    lines = ["# Recon Map", "",
             f"**Screens**: {len(screens)}", f"**Components**: {len(components)}",
             f"**Flows inferred**: {len({f['name'] for f in flows})}", ""]
    if modules:
        lines.append("## Module map (repo mode)")
        for m in modules:
            lines.append(f"- `{m['module']}/` — {m['file_count']} files, exts: {m['extensions']}")
        lines.append("")
    if screens:
        lines.append("## Screens")
        for s in screens:
            lines.append(f"- `{s.path}` — {s.purpose}")
        lines.append("")
    if components:
        lines.append("## Components (by occurrence)")
        for name, n in components.most_common():
            lines.append(f"- {name}: {n}")
        lines.append("")
    (out / "recon-map.md").write_text("\n".join(lines), encoding="utf-8")

    # components.csv
    with (out / "components.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["component", "occurrences"])
        for name, n in components.most_common():
            w.writerow([name, n])

    # flows.md
    flow_lines = ["# Inferred User Flows", ""]
    by_name: dict[str, list[dict]] = defaultdict(list)
    for fl in flows:
        by_name[fl["name"]].append(fl)
    for name, group in by_name.items():
        flow_lines.append(f"## {name}")
        for g in group:
            flow_lines.append(f"- `{g['screen']}` — evidence: {g['evidence']}")
        flow_lines.append("")
    (out / "flows.md").write_text("\n".join(flow_lines) if flow_lines else "# No flows inferred\n", encoding="utf-8")

    # data-model.md
    entities: Counter = Counter()
    for s in screens:
        for i in s.inputs:
            name = i.split(":")[0]
            entities[name] += 1
    data_lines = ["# Inferred Data Model", "",
                  "Field names observed across forms (a weak but useful signal):", ""]
    for name, n in entities.most_common(30):
        data_lines.append(f"- `{name}` — appears in {n} inputs")
    (out / "data-model.md").write_text("\n".join(data_lines), encoding="utf-8")


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("quarantine", type=Path)
    p.add_argument("--out", type=Path, required=True)
    args = p.parse_args()

    if not args.quarantine.is_dir():
        print(f"ERROR: not a dir: {args.quarantine}", file=sys.stderr)
        return 2

    screens, components = scan_html_quarantine(args.quarantine)
    modules = scan_repo_quarantine(args.quarantine) if not screens else []
    flows = infer_flows(screens)
    write_outputs(args.out, screens, components, flows, modules)
    print(f"Recon: {len(screens)} screens, {len(components)} component kinds, {len(flows)} flow hits", file=sys.stderr)
    return 0


if __name__ == "__main__":
    for _s in (sys.stdin, sys.stdout, sys.stderr):  # Windows consoles/pipes default to cp1252
        if _s is not None and hasattr(_s, "reconfigure"):
            _s.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
