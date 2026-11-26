"""Fixtures for the investigation tests: an Electron notes app, a native binary, a web app.
Everything is generated; nothing here is third-party code."""

from __future__ import annotations

import base64
import json
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import rev_asar  # noqa: E402

FILES = {
    "package.json": json.dumps({"name": "quillnote", "productName": "QuillNote", "version": "2.3.1", "main": "main.js",
                                "dependencies": {"better-sqlite3": "^11.0.0", "lodash.debounce": "^4.0.8"},
                                "devDependencies": {"electron": "^33.0.0"}}, indent=2),
    "main.js": """const { app, BrowserWindow, ipcMain } = require('electron');
const path = require('path');
const { searchNotes, saveNote } = require('./db');

function createWindow() {
  const win = new BrowserWindow({
    width: 1100,
    height: 760,
    webPreferences: {
      preload: path.join(__dirname, 'preload.js'),
      contextIsolation: true,
      nodeIntegration: false,
      sandbox: true
    }
  });
  win.loadFile('renderer/index.html');
}

ipcMain.handle('notes:search', async (event, query, opts) => {
  const limit = Math.min((opts && opts.limit) || 50, 200);
  return searchNotes(query, limit);
});

ipcMain.handle('notes:save', (event, note) => saveNote(note));

app.whenReady().then(createWindow);
""",
    "db.js": """const Database = require('better-sqlite3');
const db = new Database('notes.db');

db.exec(`CREATE VIRTUAL TABLE IF NOT EXISTS notes_fts USING fts5(title, body, tokenize = 'porter unicode61')`);

function toFtsQuery(raw) {
  // every word must match; the last word may be a prefix ("sea" finds "search")
  const words = raw.trim().split(/\\s+/).filter(Boolean).map(w => w.replace(/["*]/g, ''));
  if (words.length === 0) return null;
  return words.map((w, i) => i === words.length - 1 ? `"${w}"*` : `"${w}"`).join(' AND ');
}

function searchNotes(query, limit) {
  const q = toFtsQuery(query);
  if (!q) return [];
  const stmt = db.prepare(`SELECT rowid AS id, title, snippet(notes_fts, 1, '<mark>', '</mark>', '…', 12) AS excerpt
                           FROM notes_fts WHERE notes_fts MATCH ? ORDER BY bm25(notes_fts, 10.0, 1.0) LIMIT ?`);
  return stmt.all(q, limit);
}

function saveNote(note) {
  db.prepare('INSERT INTO notes_fts(rowid, title, body) VALUES (?, ?, ?)').run(note.id, note.title, note.body);
  return true;
}

module.exports = { searchNotes, saveNote, toFtsQuery };
""",
    "preload.js": """const { contextBridge, ipcRenderer } = require('electron');

contextBridge.exposeInMainWorld('quill', {
  search: (query, opts) => ipcRenderer.invoke('notes:search', query, opts),
  save: (note) => ipcRenderer.invoke('notes:save', note)
});
""",
    "renderer/index.html": """<!doctype html>
<html>
<head><meta charset="utf-8"><title>QuillNote</title><link rel="stylesheet" href="style.css"></head>
<body>
  <header class="top">
    <input id="search" type="search" placeholder="Search notes…" aria-label="Search notes" autocomplete="off">
    <kbd>Ctrl+K</kbd>
  </header>
  <ul id="results" class="results"></ul>
  <main id="editor"><h1>Welcome to QuillNote</h1><p>Your notes, instantly searchable.</p></main>
  <script src="app.js"></script>
</body>
</html>
""",
    "renderer/style.css": "body{font-family:system-ui;margin:0;background:#fafaf7}.top{display:flex;gap:8px;padding:12px;border-bottom:1px solid #ddd}"
                          "#search{flex:1;font-size:16px;padding:8px 12px;border:1px solid #bbb;border-radius:8px}"
                          ".results{list-style:none;margin:0;padding:0 12px}main{padding:24px}kbd{padding:6px;border:1px solid #ccc;border-radius:4px}",
    "renderer/app.js": """const input = document.getElementById('search');
const list = document.getElementById('results');
let timer = null;

function renderResults(rows) {
  list.innerHTML = '';
  for (const row of rows) {
    const li = document.createElement('li');
    li.innerHTML = `<strong>${row.title}</strong> <span>${row.excerpt}</span>`;
    list.appendChild(li);
  }
}

async function runSearch(text) {
  if (text.trim().length < 2) { renderResults([]); return; }
  const rows = await window.quill.search(text, { limit: 50 });
  renderResults(rows);
}

function onSearchInput(e) {
  clearTimeout(timer);
  timer = setTimeout(() => runSearch(e.target.value), 150);
}

input.addEventListener('input', onSearchInput);
document.addEventListener('keydown', (e) => {
  if ((e.ctrlKey || e.metaKey) && e.key === 'k') { e.preventDefault(); input.focus(); }
});
""",
}

SETTINGS_SRC = """export function applyTheme(theme) {
  document.documentElement.dataset.theme = theme === 'dark' ? 'dark' : 'light';
  localStorage.setItem('quill.theme', theme);
}
export function loadTheme() { return localStorage.getItem('quill.theme') || 'light'; }
"""


def electron_tree(dst: Path) -> Path:
    for rel, body in FILES.items():
        p = dst / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(body, encoding="utf-8")
    # a minified bundle with an inline source map whose sourcesContent holds the readable original
    minified = 'export function applyTheme(t){document.documentElement.dataset.theme=t==="dark"?"dark":"light";' \
               'localStorage.setItem("quill.theme",t)}export function loadTheme(){return localStorage.getItem("quill.theme")||"light"}' + ";" * 2200
    sm = {"version": 3, "file": "settings.min.js", "sources": ["webpack://quillnote/./src/settings.js",
                                                                "webpack://quillnote/./node_modules/tiny-emitter/index.js"],
          "sourcesContent": [SETTINGS_SRC, "module.exports=function(){}"], "mappings": ""}
    inline = base64.b64encode(json.dumps(sm).encode()).decode()
    (dst / "renderer" / "settings.min.js").write_text(minified + "\n//# sourceMappingURL=data:application/json;base64," + inline, encoding="utf-8")
    nm = dst / "node_modules" / "better-sqlite3"
    nm.mkdir(parents=True, exist_ok=True)
    (nm / "package.json").write_text(json.dumps({"name": "better-sqlite3", "version": "11.3.0", "license": "MIT"}), encoding="utf-8")
    (nm / "build").mkdir(exist_ok=True)
    (nm / "build" / "better_sqlite3.node").write_bytes(b"\x7fELF" + b"\0" * 60)
    return dst


def electron_asar(dst_dir: Path) -> Path:
    tree = electron_tree(dst_dir / "app-src")
    out = dst_dir / "resources" / "app.asar"
    out.parent.mkdir(parents=True, exist_ok=True)
    rev_asar.pack(tree, out, unpack=(".node",))
    shutil.rmtree(tree)
    return out


C_SRC = r"""
#include <stdio.h>
#include <string.h>
static int ci_contains(const char *hay, const char *needle){ return strcasestr(hay, needle) != NULL; }
int search_file(const char *path, const char *query, int ignore_case){
  FILE *f = fopen(path, "r"); if(!f){ fprintf(stderr, "cannot open %s\n", path); return -1; }
  char line[4096]; int n = 0, hits = 0;
  while (fgets(line, sizeof line, f)) { n++;
    if (ignore_case ? ci_contains(line, query) : strstr(line, query) != NULL) { printf("Match on line %d: %s", n, line); hits++; } }
  fclose(f); printf("Search finished: %d matches\n", hits); return hits; }
int main(int argc, char **argv){ if(argc<3){ puts("usage: grepx [-i] QUERY FILE"); return 2; }
  int ic = strcmp(argv[1], "-i")==0; return search_file(argv[argc-1], argv[argc-2], ic) < 0; }
"""


def native_binary(dst_dir: Path) -> Path | None:
    cc = shutil.which("gcc") or shutil.which("cc")
    if not cc:
        return None
    src = dst_dir / "grepx.c"
    src.write_text(C_SRC, encoding="utf-8")
    out = dst_dir / "grepx"
    subprocess.run([cc, "-O1", "-D_GNU_SOURCE", "-o", str(out), str(src)], check=True, capture_output=True)
    return out


WEB_HTML = """<!doctype html><html><head><meta charset="utf-8"><title>Shelfie</title>
<style>body{font-family:system-ui;margin:40px}input{font-size:18px;padding:10px;width:420px}li{margin:6px 0}</style></head>
<body><h1>Shelfie</h1><input id="q" type="search" placeholder="Search books" aria-label="Search books"><ul id="out"></ul>
<script>
const q=document.getElementById('q'),out=document.getElementById('out');let t;
q.addEventListener('input',()=>{clearTimeout(t);t=setTimeout(async()=>{
 const r=await fetch('/api/search?q='+encodeURIComponent(q.value)+'&limit=10');const d=await r.json();
 out.innerHTML=d.results.map(b=>'<li>'+b.title+' — '+b.author+'</li>').join('');},200);});
</script></body></html>"""
BOOKS = [{"title": "Dune", "author": "Frank Herbert"}, {"title": "Dune Messiah", "author": "Frank Herbert"},
         {"title": "Emma", "author": "Jane Austen"}]
