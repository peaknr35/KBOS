#!/usr/bin/env python3
"""rev_report.py — write report.md and a self-contained report.html for an investigation."""

from __future__ import annotations

import base64
import html
import json
import re
from pathlib import Path

TYPE_LABEL = {"observed": "Observed", "inferred": "Inferred", "unknown": "Unknown"}


def esc(s) -> str:
    return html.escape(str(s if s is not None else ""), quote=True)


def md_text(s: str) -> str:
    return s


def where(e: dict) -> str:
    if e.get("file") and e.get("line_start"):
        span = f"{e['line_start']}" + (f"–{e['line_end']}" if e.get("line_end") and e["line_end"] != e["line_start"] else "")
        return f"{e['file']}:{span}"
    if e.get("offset") is not None:
        return f"{Path(e['file']).name} @ 0x{e['offset']:x}" + (f" (vaddr 0x{e['vaddr']:x})" if e.get("vaddr") else "")
    if e.get("url"):
        return e["url"]
    if e.get("path"):
        return Path(e["path"]).name
    return e.get("file") or ""


def write(rec: dict, d: Path) -> None:
    (d / "report.md").write_text(to_md(rec), encoding="utf-8")
    (d / "report.html").write_text(to_html(rec, d), encoding="utf-8")


# ------------------------------------------------------------------ markdown

def to_md(rec: dict) -> str:
    ex = rec["explanation"]
    L = [f"# {rec['label']}: {rec['question']}", "",
         f"Target: {rec['target']['kind']} `{rec['target']['target']}` · digest `{rec['target']['digest'][:16]}` · "
         f"safety scan **{rec['safety'].get('verdict')}** · {'runtime + static' if rec['mode']['runtime'] else 'static only'} · "
         f"citations {'verified' if rec['verification']['ok'] else 'NOT verified'} ({rec['verification']['checked']} checks)", "",
         "## Answer", "", ex["summary"], ""]
    for para in ex["paragraphs"]:
        L.append(" ".join(f"{p['text']} [{', '.join(p['cites'])}]" for p in para))
        L.append("")
    if rec["chain"]:
        L += ["## Trace", ""]
        for i, s in enumerate(rec["chain"], 1):
            L.append(f"{i}. **{s['label']}** ({s['kind']}, `{s['where']}`) [{', '.join(s['evidence'])}]")
        L.append("")
    if rec.get("shots"):
        L += ["## Screenshots", ""] + [f"- {s['what']}: `{s['path']}` [{s.get('evidence', '')}]" for s in rec["shots"]] + [""]
    L += ["## Checklist", "", "| Question | Status | Evidence |", "|---|---|---|"]
    L += [f"| {c['question']} | {c['status']}{' (' + c['note'] + ')' if c.get('note') else ''} | {', '.join(c['evidence'])} |" for c in rec["checklist"]]
    L += ["", "## Claims", "", "| ID | Type | Claim | Evidence |", "|---|---|---|---|"]
    L += [f"| {c['id']} | {c['type']} | {c['text'].replace('|', '/')} | {', '.join(c['evidence'])} |" for c in rec["claims"]]
    L += ["", "## Evidence", ""]
    for e in rec["evidence"]:
        L.append(f"### {e['id']} · {e['kind']} · {e['title']}")
        L.append(f"`{where(e)}` · method {e.get('method')} · tool {e.get('tool', '')}" +
                 (f" · file sha256 `{e['file_sha256'][:16]}`" if e.get("file_sha256") else "") +
                 (" · recovered from a source map" if e.get("virtual") else ""))
        if e.get("value"):
            L.append(f"\n> {e['value'][:300]}")
        if e.get("excerpt"):
            L.append("\n```")
            for x in e["excerpt"]:
                n = f"{x['n']:x}" if e["kind"] == "disasm" else str(x["n"])
                L.append(f"{n:>6}{':' + str(x['col']) if 'col' in x else ''}  {x['t']}")
            L.append("```")
        if e.get("json_shape") is not None:
            L.append(f"\nResponse shape: `{json.dumps(e['json_shape'])[:300]}`")
        L.append("")
    if rec["unknowns"]:
        L += ["## Unknowns", ""] + [f"- {u['text']} → *{u['next']}*" for u in rec["unknowns"]] + [""]
    L += ["## Coverage and limitations", ""]
    inv = rec["inventory"]
    if "files" in inv:
        cov = inv["files"]
        L.append(f"- {cov.get('files_read')} files read, {cov.get('functions')} functions, {cov.get('ipc_channels')} IPC channels, "
                 f"{cov.get('recovered_from_source_maps', 0)} files recovered from source maps")
    L += [f"- {x}" for x in rec["limitations"]] + [f"- {x}" for x in rec["target"].get("notes", [])]
    if rec["safety"].get("scanned"):
        L.append(f"- Safety scan {rec['safety']['verdict']}: {rec['safety'].get('note', '')}")
    if rec["explanation"].get("glossary"):
        L += ["", "## Words used here", ""] + [f"- **{g['term']}**: {g['meaning']}" for g in rec["explanation"]["glossary"]]
    L += ["", (f"Recreate plan withheld: {rec['recreate']['withheld']}" if rec["recreate"].get("withheld") else
               f"Recreate plan: `recreate.md` (clean-room check {'PASS' if rec['recreate']['clean_room']['pass'] else 'FAIL'})."),
          f"Investigation `{rec['id']}` · RRS {rec['version']} · {rec['created']}", ""]
    return "\n".join(L)


# ------------------------------------------------------------------ html

CSS = """
:root{--bg:#f7f6f2;--card:#ffffff;--ink:#1d1d1b;--muted:#68675f;--line:#e4e2da;--accent:#b4232c;--obs:#1f6f43;--inf:#8a5a00;--unk:#5b5b8a;
--code:#f2f1ec;--chip:#efe9e1;--ok:#1f6f43;--warn:#9a4d00;--bad:#b4232c}
@media (prefers-color-scheme:dark){:root:not([data-theme=light]){--bg:#141413;--card:#1d1d1b;--ink:#efeee9;--muted:#a3a198;--line:#33322e;
--accent:#ff6b6b;--obs:#5fcf8f;--inf:#e0b44a;--unk:#a7a7e8;--code:#232320;--chip:#2b2a26;--ok:#5fcf8f;--warn:#f0a050;--bad:#ff6b6b}}
:root[data-theme=dark]{--bg:#141413;--card:#1d1d1b;--ink:#efeee9;--muted:#a3a198;--line:#33322e;--accent:#ff6b6b;--obs:#5fcf8f;--inf:#e0b44a;
--unk:#a7a7e8;--code:#232320;--chip:#2b2a26;--ok:#5fcf8f;--warn:#f0a050;--bad:#ff6b6b}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:15px/1.6 ui-sans-serif,system-ui,-apple-system,"Segoe UI",sans-serif}
.wrap{max-width:1040px;margin:0 auto;padding:28px 16px 80px}
header .k{color:var(--muted);font-size:13px;letter-spacing:.04em;text-transform:uppercase}
h1{font-size:28px;line-height:1.25;margin:6px 0 10px;font-weight:650}h2{font-size:19px;margin:34px 0 12px}
.meta{display:flex;flex-wrap:wrap;gap:8px;margin:10px 0 4px}
.pill{font-size:12.5px;padding:3px 10px;border-radius:999px;background:var(--chip);color:var(--ink);border:1px solid var(--line)}
.pill.ok{color:var(--ok)}.pill.warn{color:var(--warn)}.pill.bad{color:var(--bad)}
.answer{background:var(--card);border:1px solid var(--line);border-left:4px solid var(--accent);border-radius:12px;padding:18px 20px;font-size:17px}
.para{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:14px 18px;margin:10px 0}
.para p{margin:6px 0}.t{font-size:11px;font-weight:700;letter-spacing:.05em;text-transform:uppercase;margin-right:6px}
.t.observed{color:var(--obs)}.t.inferred{color:var(--inf)}.t.unknown{color:var(--unk)}
a.cite{display:inline-block;font:600 11.5px ui-monospace,SFMono-Regular,Menlo,monospace;padding:0 6px;margin:0 2px;border-radius:6px;
background:var(--chip);color:var(--accent);text-decoration:none;border:1px solid var(--line)}a.cite:hover{border-color:var(--accent)}
code{font:13px ui-monospace,SFMono-Regular,Menlo,monospace;background:var(--code);padding:1px 5px;border-radius:5px}
.trace{list-style:none;padding:0;margin:0;counter-reset:s}.trace li{position:relative;padding:10px 14px 10px 46px;background:var(--card);
border:1px solid var(--line);border-radius:10px;margin:0 0 18px}.trace li:before{counter-increment:s;content:counter(s);position:absolute;left:12px;top:10px;
width:24px;height:24px;border-radius:50%;background:var(--accent);color:#fff;font-size:12px;display:grid;place-items:center;font-weight:700}
.trace li:not(:last-child):after{content:"↓";position:absolute;left:19px;bottom:-19px;color:var(--muted)}
.trace .w{color:var(--muted);font-size:12.5px}
.shots{display:grid;grid-template-columns:repeat(auto-fit,minmax(300px,1fr));gap:14px}
figure{margin:0;background:var(--card);border:1px solid var(--line);border-radius:12px;overflow:hidden}figure img{display:block;width:100%;height:auto}
figcaption{padding:8px 12px;font-size:13px;color:var(--muted)}
table{width:100%;border-collapse:collapse;background:var(--card);border:1px solid var(--line);border-radius:12px;overflow:hidden;font-size:14px}
th,td{text-align:left;padding:8px 12px;border-bottom:1px solid var(--line);vertical-align:top}th{font-size:12px;color:var(--muted);text-transform:uppercase;letter-spacing:.04em}
.st{font-weight:650}.st.answered{color:var(--ok)}.st.partial{color:var(--warn)}.st.unresolved{color:var(--bad)}
.ev{background:var(--card);border:1px solid var(--line);border-radius:12px;margin:12px 0;overflow:hidden;scroll-margin-top:16px}
.ev:target{outline:2px solid var(--accent)}.ev .h{display:flex;gap:10px;align-items:baseline;padding:10px 14px;border-bottom:1px solid var(--line);flex-wrap:wrap}
.ev .id{font:700 13px ui-monospace,monospace;color:var(--accent)}.ev .h .w{color:var(--muted);font-size:12.5px;word-break:break-all}
pre{margin:0;padding:10px 0;background:var(--code);overflow:auto;font:12.5px/1.55 ui-monospace,SFMono-Regular,Menlo,monospace}
pre span.n{display:inline-block;min-width:4.5em;padding-right:12px;text-align:right;color:var(--muted);user-select:none}
pre div{padding:0 14px 0 0;white-space:pre}
.small{font-size:13px;color:var(--muted)}ul.u li{margin:4px 0}
.cols{display:grid;grid-template-columns:1fr 1fr;gap:14px}@media (max-width:760px){.cols{grid-template-columns:1fr}h1{font-size:23px}}
.box{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:14px 18px}
nav.toc{display:flex;flex-wrap:wrap;gap:6px;margin:14px 0}nav.toc a{font-size:13px;color:var(--ink);text-decoration:none;padding:3px 10px;
border:1px solid var(--line);border-radius:999px;background:var(--card)}
"""


def cite_html(ids: list[str]) -> str:
    return "".join(f'<a class="cite" href="#{esc(i)}">{esc(i)}</a>' for i in ids)


def inline_code(s: str) -> str:
    out = esc(s)
    return re.sub(r"`([^`]+)`", r"<code>\1</code>", out)


def img_data(p: str) -> str:
    try:
        return "data:image/png;base64," + base64.b64encode(Path(p).read_bytes()).decode()
    except OSError:
        return ""


def to_html(rec: dict, d: Path) -> str:
    ex = rec["explanation"]
    v = rec["verification"]
    sv = rec["safety"].get("verdict")
    cr = rec["recreate"]["clean_room"]
    pills = [f'<span class="pill">{esc(rec["target"]["kind"])}</span>',
             (f'<span class="pill warn" title="{esc(rec["safety"].get("note", ""))}">safety scan: RED — compiled add-ons only, nothing run</span>'
              if sv == "RED" and rec["safety"].get("note", "").startswith("RED only because") else
              f'<span class="pill {"ok" if sv == "CLEAR" else ("bad" if sv == "RED" else ("warn" if sv == "YELLOW" else ""))}">safety scan: {esc(sv)}</span>'),
             f'<span class="pill">{"runtime + static" if rec["mode"]["runtime"] else "static only — nothing was run"}</span>',
             f'<span class="pill {"ok" if v["ok"] else "bad"}">citations {"verified" if v["ok"] else "need attention"} ({v["checked"]} checks)</span>',
             f'<span class="pill">{len(rec["evidence"])} evidence · {len(rec["claims"])} claims</span>']
    H = [f"<!doctype html><html lang='en'><head><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'>"
         f"<title>{esc(rec['label'])} investigation</title><style>{CSS}</style></head><body><div class='wrap'>",
         f"<header><div class='k'>Investigation · {esc(rec['created'][:16].replace('T', ' '))}</div><h1>{esc(rec['question'])}</h1>"
         f"<div class='small'>{esc(rec['label'])} · <code>{esc(rec['target']['target'])}</code></div><div class='meta'>{''.join(pills)}</div></header>",
         "<nav class='toc'><a href='#answer'>Answer</a><a href='#trace'>Trace</a>" + ("<a href='#shots'>Screenshots</a>" if rec.get("shots") else "") +
         "<a href='#check'>Checklist</a><a href='#unknowns'>Unknowns</a><a href='#recreate'>Recreate</a><a href='#evidence'>Evidence</a><a href='#coverage'>Coverage</a></nav>",
         f"<h2 id='answer'>Answer</h2><div class='answer'>{inline_code(ex['summary'])}</div>"]
    for para in ex["paragraphs"]:
        H.append("<div class='para'>" + "".join(
            f"<p><span class='t {esc(p.get('type', 'observed'))}'>{esc(TYPE_LABEL.get(p.get('type', 'observed'), ''))}</span>{inline_code(p['text'])} {cite_html(p['cites'])}</p>"
            for p in para) + "</div>")
    if ex.get("engine", "").startswith("llm"):
        H.append(f"<p class='small'>Wording by {esc(ex['engine'][4:])}; every sentence kept cites evidence ({ex.get('llm_dropped_sentences', 0)} uncited sentence(s) dropped).</p>")
    if rec["chain"]:
        H.append("<h2 id='trace'>Trace</h2><ol class='trace'>")
        for s in rec["chain"]:
            H.append(f"<li><strong>{inline_code(s['label'])}</strong> <span class='w'>{esc(s['kind'])} · {esc(s['where'])}</span> {cite_html(s['evidence'])}</li>")
        H.append("</ol>")
    if rec.get("shots"):
        H.append("<h2 id='shots'>Screenshots</h2><div class='shots'>")
        for s in rec["shots"]:
            src = img_data(s["path"])
            if src:
                H.append(f"<figure><img src='{src}' alt='{esc(s['what'])}'><figcaption>{esc(s['what'])} {cite_html([s['evidence']]) if s.get('evidence') else ''}</figcaption></figure>")
        H.append("</div>")
    H.append("<h2 id='check'>Checklist</h2><table><tr><th>Question</th><th>Status</th><th>Evidence</th></tr>")
    for c in rec["checklist"]:
        H.append(f"<tr><td>{esc(c['question'])}{'<div class=small>' + esc(c['note']) + '</div>' if c.get('note') else ''}</td>"
                 f"<td class='st {esc(c['status'])}'>{esc(c['status'])}</td><td>{cite_html(c['evidence'])}</td></tr>")
    H.append("</table>")
    H.append("<h2 id='unknowns'>Unknowns</h2><div class='box'><ul class='u'>" +
             "".join(f"<li>{inline_code(u['text'])}<div class='small'>Next: {inline_code(u['next'])}</div></li>" for u in rec["unknowns"]) + "</ul></div>")
    rp = rec["recreate"]
    if rp.get("withheld"):
        H.append(f"<h2 id='recreate'>Recreate plan withheld</h2><div class='box'><p>{esc(rp['withheld'])}</p></div>")
    else:
      H.append(f"<h2 id='recreate'>Recreate it in {esc(rp['stack'])}</h2><div class='box'><p class='small'>Clean-room plan: behaviour only, "
             f"no code from the target. Check: <strong>{'PASS' if cr['pass'] else 'FAIL'}</strong> ({cr['shared_fingerprints']} shared code fingerprints). "
             f"Full plan in <code>recreate.md</code>.</p><table><tr><th>Part</th><th>Original</th><th>You build</th></tr>" +
             "".join(f"<tr><td>{esc(a)}</td><td>{inline_code(b)}</td><td>{inline_code(c)}</td></tr>" for a, b, c in rp["components"]) +
             "</table><p><strong>Acceptance tests</strong></p><ul class='u'>" + "".join(f"<li>{esc(t)}</li>" for t in rp["tests"]) + "</ul></div>")
    H.append("<h2 id='evidence'>Evidence</h2>")
    for e in rec["evidence"]:
        meta = [esc(e["kind"]), esc(e.get("method", "")), esc(e.get("tool", ""))]
        if e.get("file_sha256"):
            meta.append("sha256 " + esc(e["file_sha256"][:12]))
        if e.get("virtual"):
            meta.append("recovered from a source map")
        body = ""
        if e.get("excerpt"):
            rows = []
            for x in e["excerpt"]:
                n = f"{x['n']:x}" if e["kind"] == "disasm" else f"{x['n']}{':' + str(x['col']) if 'col' in x else ''}"
                rows.append(f"<div><span class='n'>{esc(n)}</span>{esc(x['t'])}</div>")
            body = "<pre>" + "".join(rows) + "</pre>"
        elif e.get("value"):
            body = f"<pre><div><span class='n'>text</span>{esc(e['value'][:400])}</div></pre>"
        elif e.get("kind") == "screenshot" and e.get("path"):
            src = img_data(e["path"])
            body = f"<img src='{src}' alt='' style='width:100%;display:block'>" if src else ""
        if e.get("json_shape") is not None:
            body += f"<pre><div><span class='n'>shape</span>{esc(json.dumps(e['json_shape'])[:600])}</div></pre>"
        H.append(f"<div class='ev' id='{esc(e['id'])}'><div class='h'><span class='id'>{esc(e['id'])}</span><strong>{esc(e['title'])}</strong>"
                 f"<span class='w'>{esc(where(e))} · {' · '.join(m for m in meta if m)}</span></div>{body}</div>")
    inv = rec["inventory"]
    cov_lines = []
    if "files" in inv:
        c = inv["files"]
        cov_lines.append(f"{c.get('files_read')} files read · {c.get('functions')} functions · {c.get('ipc_channels')} IPC channels · "
                         f"{c.get('recovered_from_source_maps', 0)} recovered from source maps · {len(c.get('minified', []))} minified")
        if inv.get("electron", {}).get("security_notes"):
            cov_lines += [f"Security: {x}" for x in inv["electron"]["security_notes"]]
    elif inv.get("binary"):
        b = inv["binary"]
        cov_lines.append(f"{b['format']} {b['arch']} · {b['symbols']} symbols · {len(b['imports'])} imports · hardening {json.dumps(b['hardening'])}")
    if rec["safety"].get("scanned"):
        cov_lines.append(f"Safety scan {rec['safety']['verdict']}: {rec['safety'].get('note', '')}")
        for f in rec["safety"].get("top", [])[:5]:
            cov_lines.append(f"· {f.get('severity')} {f.get('rule')} {f.get('file')}:{f.get('line')} {f.get('message')}")
    H.append("<h2 id='coverage'>Coverage and limitations</h2><div class='box'><ul class='u'>" +
             "".join(f"<li>{inline_code(x)}</li>" for x in cov_lines + rec["limitations"] + rec["target"].get("notes", [])) + "</ul></div>")
    if ex.get("glossary"):
        H.append("<h2>Words used here</h2><div class='box'><ul class='u'>" +
                 "".join(f"<li><strong>{esc(g['term'])}</strong>: {esc(g['meaning'])}</li>" for g in ex["glossary"]) + "</ul></div>")
    if not v["ok"]:
        H.append("<h2>Citation problems</h2><div class='box'><ul class='u'>" + "".join(f"<li>{esc(p)}</li>" for p in v["problems"]) + "</ul></div>")
    H.append(f"<p class='small' style='margin-top:30px'>Investigation <code>{esc(rec['id'])}</code> · RRS {esc(rec['version'])} · "
             f"{rec['timing']['seconds']} s · ledger in <code>ledger.jsonl</code></p></div></body></html>")
    return "".join(H)
