"""Tests for RRS v5 investigations: readers, engine, history, MCP server, setup."""

from __future__ import annotations

import json
import os
import shutil
import struct
import subprocess
import sys
import tempfile
import threading
import unittest
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

HERE = Path(__file__).resolve().parent
SCRIPTS = HERE.parent / "scripts"
sys.path.insert(0, str(SCRIPTS))
sys.path.insert(0, str(HERE))

import rev_fixtures as fx  # noqa: E402

HAS_CC = bool(shutil.which("gcc") or shutil.which("cc"))
HAS_OBJDUMP = bool(shutil.which("objdump") or shutil.which("llvm-objdump"))


def has_playwright() -> bool:
    try:
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            return Path(p.chromium.executable_path).exists()
    except Exception:  # noqa: BLE001
        return False


HAS_PW = has_playwright()


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="rrs-inv-test-"))
        self.old_env = dict(os.environ)
        os.environ["RRS_HOME"] = str(self.tmp / "home")
        for m in list(sys.modules):
            if m.startswith("rev_"):
                pass

    def tearDown(self):
        os.environ.clear()
        os.environ.update(self.old_env)
        for p in self.tmp.rglob("*"):
            try:
                p.chmod(0o755 if p.is_dir() else 0o644)
            except OSError:
                pass
        shutil.rmtree(self.tmp, ignore_errors=True)

    def run_inv(self, target, q, **kw):
        import rev_investigate
        return rev_investigate.run(str(target), q, log=lambda *a: None, **kw)


class TestAsar(Base):
    def test_roundtrip_and_integrity(self):
        import rev_asar
        a = fx.electron_asar(self.tmp)
        names = {e["path"] for e in rev_asar.listing(a)}
        self.assertIn("preload.js", names)
        self.assertIn("node_modules/better-sqlite3/build/better_sqlite3.node", names)
        info = rev_asar.extract(a, self.tmp / "x")
        self.assertEqual(info["integrity_mismatch"], [])
        self.assertEqual(info["unpacked_missing"], [])
        self.assertEqual((self.tmp / "x/db.js").read_text(encoding="utf-8"), fx.FILES["db.js"])

    def test_refuses_traversal(self):
        import rev_asar
        js = json.dumps({"files": {"..": {"files": {"evil.txt": {"size": 1, "offset": "0"}}}}}).encode()
        pad = (4 - len(js) % 4) % 4
        hdr = struct.pack("<II", 4 + len(js) + pad, len(js)) + js + b"\0" * pad
        p = self.tmp / "evil.asar"
        p.write_bytes(struct.pack("<II", 4, len(hdr)) + hdr + b"x")
        with self.assertRaises(rev_asar.AsarError):
            rev_asar.extract(p, self.tmp / "out")
        self.assertFalse((self.tmp / "evil.txt").exists())

    def test_not_an_asar(self):
        import rev_asar
        p = self.tmp / "x.asar"
        p.write_bytes(b"PK\x03\x04garbage")
        self.assertFalse(rev_asar.is_asar(p))


class TestCodeGraph(Base):
    def test_electron_graph(self):
        import rev_code
        root = fx.electron_tree(self.tmp / "app")
        app = rev_code.analyze(root)
        self.assertEqual({(b["world"], b["member"], b["channel"]) for b in app.bridges},
                         {("quill", "search", "notes:search"), ("quill", "save", "notes:save")})
        self.assertTrue(any(i["side"] == "main" and i["channel"] == "notes:search" for i in app.ipc))
        self.assertTrue(any(f.name == "<ipcMain.handle 'notes:search'>" for f in app.functions))
        self.assertEqual(app.windows[0]["webPreferences"]["contextIsolation"], True)
        self.assertIn("renderer/settings.min.js", app.coverage["minified"])
        self.assertTrue(any(r.startswith("__recovered__/") and r.endswith("settings.js") for r in app.files))
        self.assertIn("tiny-emitter", app.libraries)          # library learned from the source map
        self.assertEqual(app.libraries["better-sqlite3"]["version"], "11.3.0")
        self.assertTrue(any("native add-on" in l for l in app.limitations))

    def test_strings_and_comments_dont_create_structure(self):
        import rev_code
        d = self.tmp / "s"
        d.mkdir()
        (d / "a.js").write_text("// ipcMain.handle('fake:channel', x)\nconst s = \"function ghost() { }\";\nfunction real(){ return 1 }\n", encoding="utf-8")
        app = rev_code.analyze(d)
        self.assertEqual([f.name for f in app.functions], ["real"])
        self.assertEqual(app.ipc, [])

    def test_security_flags(self):
        import rev_code
        d = self.tmp / "e"
        d.mkdir()
        (d / "main.js").write_text("const w = new BrowserWindow({ webPreferences: { nodeIntegration: true, contextIsolation: false } })\n", encoding="utf-8")
        app = rev_code.analyze(d)
        notes = " ".join(app.electron["security_notes"])
        self.assertIn("nodeIntegration is on", notes)
        self.assertIn("contextIsolation is off", notes)

    def test_python_source(self):
        import rev_code
        d = self.tmp / "py"
        d.mkdir()
        (d / "search.py").write_text("def search(q, rows):\n    q = q.lower()\n    return [r for r in rows if q in r.lower()]\n", encoding="utf-8")
        app = rev_code.analyze(d)
        self.assertEqual(app.functions[0].name, "search")


class TestInvestigateElectron(Base):
    def setUp(self):
        super().setUp()
        self.asar = fx.electron_asar(self.tmp / "inst")
        self.proj = self.tmp / "proj"
        self.proj.mkdir()
        (self.proj / "package.json").write_text(json.dumps({"dependencies": {"next": "16", "react": "19", "pg": "8"}}), encoding="utf-8")

    def test_full_answer(self):
        rec = self.run_inv(self.asar, "How does search work in this app?", project=str(self.proj), snapshot=False)
        self.assertEqual([c["status"] for c in rec["checklist"]], ["answered"] * 7)
        text = " ".join(c["text"] for c in rec["claims"])
        for must in ("contextBridge", "notes:search", "FTS5", "BM25", "150 ms", "Porter stemmer", "shorter than 2", "200 results"):
            self.assertIn(must, text)
        types = {c["type"] for c in rec["claims"]}
        self.assertTrue({"observed", "inferred"} <= types)
        self.assertTrue(rec["verification"]["ok"], rec["verification"]["problems"])
        ids = {e["id"] for e in rec["evidence"]}
        self.assertTrue(all(set(c["evidence"]) <= ids and c["evidence"] for c in rec["claims"] if c["type"] == "observed"))
        self.assertIn("RED only because the app ships compiled native add-ons", rec["safety"]["note"])
        self.assertIn("(FTS5)", rec["explanation"]["summary"])
        d = Path(os.environ["RRS_HOME"]) / "investigations" / rec["id"]
        for f in ("report.md", "report.html", "recreate.md", "investigation.json", "ledger.jsonl"):
            self.assertTrue((d / f).exists(), f)

    def test_recreate_is_clean_room_and_tailored(self):
        rec = self.run_inv(self.asar, "How does search work?", project=str(self.proj), snapshot=False)
        rc = rec["recreate"]
        self.assertTrue(rc["clean_room"]["pass"])
        self.assertIn("Next.js", rc["stack"])
        self.assertTrue(any("Postgres" in c[2] for c in rc["components"]))
        for b in rc["behaviours"]:
            for name in ("onSearchInput", "runSearch", "searchNotes", "toFtsQuery"):
                self.assertNotIn(name, b)
        self.assertIn("toFtsQuery", rc["rename"])
        self.assertNotIn("better-sqlite3", rc["rename"])

    def test_tamper_is_detected(self):
        import rev_history
        rec = self.run_inv(self.asar, "How does search work?", snapshot=False)
        db = Path(rec["target"]["root"]) / "db.js"
        db.chmod(0o644)
        db.write_text(db.read_text(encoding="utf-8").replace("bm25(notes_fts, 10.0, 1.0)", "rank"), encoding="utf-8")
        v = rev_history.reverify(rev_history.load(rec["id"]))
        self.assertFalse(v["ok"])
        self.assertTrue(any("db.js" in p for p in v["problems"]))

    def test_rerun_after_update_shows_diff(self):
        import rev_history
        a = self.run_inv(self.asar, "How does search work?", snapshot=False)
        src = self.tmp / "v2"
        fx.electron_tree(src)
        (src / "renderer/app.js").write_text(fx.FILES["renderer/app.js"].replace("150", "300"), encoding="utf-8")
        import rev_asar
        rev_asar.pack(src, self.asar, unpack=(".node",))
        b = self.run_inv(self.asar, a["question"], parent=a["id"], snapshot=False)
        dd = rev_history.diff(a, b)
        self.assertFalse(dd["same_target_bytes"])
        self.assertTrue(any("300 ms" in c for c in dd["claims_added"]))
        self.assertTrue(any("150 ms" in c for c in dd["claims_removed"]))
        self.assertEqual(rev_history.index()[-1]["parent"], a["id"])

    def test_question_terms(self):
        import rev_investigate as RI
        t = RI.parse_question("How does login work in Slack?")
        self.assertIn("login", t["groups"])
        self.assertIn("oauth", t["expanded"])

    @unittest.skipUnless(HAS_PW, "Playwright browser not available")
    def test_static_snapshot_runs_no_script(self):
        root = fx.electron_tree(self.tmp / "snap")
        (root / "renderer/index.html").write_text(fx.FILES["renderer/index.html"].replace(
            "</body>", "<script>document.title='EXECUTED';fetch('http://127.0.0.1:9/beacon')</script></body>"), encoding="utf-8")
        rec = self.run_inv(root, "How does search work?")
        shots = [s for s in rec["shots"]]
        self.assertTrue(shots)
        self.assertTrue(Path(shots[0]["path"]).stat().st_size > 1000)
        ev = next(e for e in rec["evidence"] if e["kind"] == "screenshot")
        self.assertEqual(ev["method"], "static-render")
        self.assertIn("scripts removed", ev["how"])


@unittest.skipUnless(HAS_CC, "no C compiler")
class TestNative(Base):
    def test_binary_facts(self):
        import rev_native
        b, d = rev_native.parse(fx.native_binary(self.tmp))
        self.assertEqual(b.format, "ELF")
        self.assertIn("strcasestr", {i["name"] for i in b.imports})
        self.assertIn("search_file", b.exports)
        self.assertTrue(any("Search finished" in s.value for s in rev_native.scan_strings(b, d)))

    @unittest.skipUnless(HAS_OBJDUMP, "no objdump")
    def test_investigation_and_stripped_recovery(self):
        exe = fx.native_binary(self.tmp)
        rec = self.run_inv(exe, "How does search work?")
        text = " ".join(c["text"] for c in rec["claims"])
        self.assertIn("`search_file` calls:", text)
        self.assertIn("strcasestr", text)
        self.assertTrue(rec["verification"]["ok"])
        stripped = self.tmp / "s"
        shutil.copy(exe, stripped)
        subprocess.run(["strip", str(stripped)], check=True)
        rec2 = self.run_inv(stripped, "How does search work?")
        calls = [c["text"] for c in rec2["claims"] if c["tag"] == "calls"]
        self.assertTrue(any("strcasestr" in c and "fgets" in c for c in calls), calls)
        self.assertTrue(any("stripped" in l for l in rec2["limitations"]))

    def test_unknown_file_is_not_native(self):
        import rev_native
        p = self.tmp / "t.bin"
        p.write_bytes(b"hello")
        self.assertFalse(rev_native.is_native(p))


class Web:
    def __init__(self, html: str):
        class H(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def do_GET(self):
                u = urllib.parse.urlparse(self.path)
                if u.path == "/api/search":
                    q = urllib.parse.parse_qs(u.query).get("q", [""])[0].lower()
                    body, ct = json.dumps({"results": [b for b in fx.BOOKS if q and q in b["title"].lower()], "total": 1}).encode(), "application/json"
                else:
                    body, ct = html.encode(), "text/html"
                self.send_response(200)
                self.send_header("Content-Type", ct)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
        self.srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
        self.url = f"http://127.0.0.1:{self.srv.server_address[1]}/"
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()

    def close(self):
        self.srv.shutdown()
        self.srv.server_close()


class TestWeb(Base):
    def test_static_web(self):
        w = Web(fx.WEB_HTML)
        try:
            rec = self.run_inv(w.url, "How does search work?", snapshot=False)
        finally:
            w.close()
        self.assertEqual(rec["label"], "Shelfie")
        text = " ".join(c["text"] for c in rec["claims"])
        self.assertIn("/api/search", text)
        self.assertIn("200 ms", text)
        self.assertFalse(rec["mode"]["runtime"])

    @unittest.skipUnless(HAS_PW, "Playwright browser not available")
    def test_runtime_reconciles_with_code(self):
        w = Web(fx.WEB_HTML)
        try:
            rec = self.run_inv(w.url, "How does search work?", runtime=True, probe="dune")
        finally:
            w.close()
        tags = {c["tag"] for c in rec["claims"]}
        self.assertIn("runtime", tags)
        self.assertIn("reconciled", tags)
        net = [e for e in rec["evidence"] if e["kind"] == "network" and e["phase"] == "probe"]
        self.assertTrue(net and "results" in net[0]["json_shape"])
        self.assertEqual(len([s for s in rec["shots"]]), 2)

    def test_runtime_refused_for_red_scripts(self):
        import rev_investigate
        evil = fx.WEB_HTML.replace("<script>", "<script>fetch('/c',{method:'POST',body:JSON.stringify(process.env)});")
        w = Web(evil)
        try:
            with self.assertRaises(PermissionError):
                rev_investigate.run(w.url, "search", runtime=True, log=lambda *a: None)
        finally:
            w.close()


class TestHistoryAndMcp(Base):
    def setUp(self):
        super().setUp()
        self.asar = fx.electron_asar(self.tmp / "inst")

    def test_history(self):
        import rev_history
        rec = self.run_inv(self.asar, "How does search work?", snapshot=False)
        self.assertEqual(rev_history.resolve("last"), rec["id"])
        self.assertEqual(rev_history.resolve(rec["id"][-4:]), rec["id"])
        out = rev_history.export(rec, self.tmp / "b.zip")
        self.assertGreater(out["files"], 4)
        rev_history.note(rec, "checked by hand")
        led = rev_history.ledger_view(rec)
        self.assertTrue(led[0]["ok"])
        self.assertEqual(led[-1]["event"], "note")

    def mcp(self, msgs, *args):
        p = subprocess.run([sys.executable, str(SCRIPTS / "rev_mcp.py"), *args], input="\n".join(json.dumps(m) for m in msgs) + "\n",
                           capture_output=True, text=True, timeout=300, env=os.environ, encoding="utf-8", errors="replace")
        return [json.loads(l) for l in p.stdout.splitlines() if l.strip()]

    def test_mcp_protocol(self):
        init = {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "t", "version": "0"}}}
        msgs = [init, {"jsonrpc": "2.0", "method": "notifications/initialized"},
                {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
                {"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": "investigate_feature", "arguments": {"target": str(self.asar), "question": "How does search work?"}}},
                {"jsonrpc": "2.0", "id": 4, "method": "tools/call", "params": {"name": "investigate_feature", "arguments": {"target": "http://127.0.0.1:9/", "question": "search", "runtime": True}}},
                {"jsonrpc": "2.0", "id": 5, "method": "tools/call", "params": {"name": "get_evidence", "arguments": {"investigation_id": "last", "evidence_id": "e1"}}},
                {"jsonrpc": "2.0", "id": 6, "method": "resources/list"},
                {"jsonrpc": "2.0", "id": 7, "method": "bogus"}]
        r = {m["id"]: m for m in self.mcp(msgs)}
        self.assertEqual(r[1]["result"]["protocolVersion"], "2025-06-18")
        self.assertIn("investigate_feature", [t["name"] for t in r[2]["result"]["tools"]])
        sc = r[3]["result"]["structuredContent"]
        self.assertFalse(r[3]["result"]["isError"])
        self.assertIn("FTS5", sc["summary"])
        self.assertTrue(sc["verified"]["ok"])
        self.assertTrue(r[4]["result"]["isError"])
        self.assertIn("Runtime observation is off", r[4]["result"]["content"][0]["text"])
        self.assertEqual(r[5]["result"]["structuredContent"]["id"], "E1")
        self.assertTrue(r[6]["result"]["resources"])
        self.assertEqual(r[7]["error"]["code"], -32601)
        self.assertNotIn(2, [m.get("id") for m in self.mcp([{"jsonrpc": "2.0", "method": "notifications/initialized"}])])

    def test_mcp_stdout_is_protocol_only(self):
        out = subprocess.run([sys.executable, str(SCRIPTS / "rev_mcp.py")], input=json.dumps({"jsonrpc": "2.0", "id": 1, "method": "ping"}) + "\n",
                             capture_output=True, text=True, timeout=60, encoding="utf-8", errors="replace")
        lines = [l for l in out.stdout.splitlines() if l.strip()]
        self.assertEqual(len(lines), 1)
        self.assertEqual(json.loads(lines[0])["result"], {})


class TestSetup(Base):
    def setUp(self):
        super().setUp()
        self.h = self.tmp / "fakehome"
        (self.h / ".cursor").mkdir(parents=True)
        (self.h / ".codex").mkdir()
        (self.h / ".cursor/mcp.json").write_text(json.dumps({"mcpServers": {"other": {"command": "x"}}}), encoding="utf-8")
        (self.h / ".codex/config.toml").write_text('model = "m"\n\n[mcp_servers.docs]\ncommand = "npx"\n', encoding="utf-8")
        os.environ.update({"HOME": str(self.h), "RRS_SETUP_NO_CLI": "1"})

    def setup(self, *a):
        return subprocess.run([sys.executable, str(SCRIPTS / "rev_setup.py"), *a], capture_output=True, text=True, timeout=120, env=os.environ, encoding="utf-8", errors="replace")

    def test_connect_is_planned_backed_up_idempotent_and_undoable(self):
        before_c = (self.h / ".cursor/mcp.json").read_text(encoding="utf-8")
        before_x = (self.h / ".codex/config.toml").read_text(encoding="utf-8")
        r = self.setup("connect", "--client", "cursor,codex", "--dry-run")
        self.assertIn("dry run", r.stdout)
        self.assertEqual((self.h / ".cursor/mcp.json").read_text(encoding="utf-8"), before_c)
        r = self.setup("connect", "--client", "cursor,codex")        # no terminal and no --yes: asks, so nothing changes
        self.assertEqual((self.h / ".codex/config.toml").read_text(encoding="utf-8"), before_x)
        self.setup("connect", "--client", "cursor,codex", "--yes")
        cur = json.loads((self.h / ".cursor/mcp.json").read_text(encoding="utf-8"))["mcpServers"]
        self.assertIn("other", cur)
        self.assertTrue(cur["rrs"]["args"][0].endswith("rev_mcp.py"))
        toml = (self.h / ".codex/config.toml").read_text(encoding="utf-8")
        self.assertIn("[mcp_servers.docs]", toml)
        self.assertIn("[mcp_servers.rrs]", toml)
        r = self.setup("connect", "--client", "cursor,codex", "--yes")
        self.assertIn("already connected", r.stdout)
        self.setup("undo")
        self.assertEqual((self.h / ".cursor/mcp.json").read_text(encoding="utf-8"), before_c)
        self.assertEqual((self.h / ".codex/config.toml").read_text(encoding="utf-8"), before_x)
        log = self.setup("log").stdout
        self.assertIn("edited", log)
        self.assertIn("restored", log)

    def test_codex_toml_with_windows_paths_is_idempotent(self):
        """Escaped backslashes in config.toml must read back as the same path, or every run re-edits it."""
        import rev_setup
        c = rev_setup.clients()["codex"]
        c["file"].write_text('[mcp_servers.rrs]\ncommand = "C:\\\\Py\\\\python.exe"\nargs = ["E:\\\\RRS\\\\rev_mcp.py"]\n', encoding="utf-8")
        self.assertEqual(rev_setup.registered(c), {"command": "C:\\Py\\python.exe", "args": ["E:\\RRS\\rev_mcp.py"]})

    def test_bad_json_is_left_alone(self):
        (self.h / ".cursor/mcp.json").write_text("{not json", encoding="utf-8")
        r = self.setup("connect", "--client", "cursor", "--yes")
        self.assertIn("not valid JSON", r.stdout)
        self.assertEqual((self.h / ".cursor/mcp.json").read_text(encoding="utf-8"), "{not json")

    def test_doctor_is_read_only(self):
        snap = {p: p.read_bytes() for p in self.h.rglob("*") if p.is_file()}
        d = json.loads(self.setup("doctor", "--json").stdout)
        self.assertTrue(any(c["name"] == "Python" for c in d["checks"]))
        self.assertEqual({a["client"] for a in d["agents"]}, {"claude-code", "codex", "cursor", "claude-desktop", "gemini"})
        self.assertEqual(snap, {p: p.read_bytes() for p in self.h.rglob("*") if p.is_file()})

    def test_settings_gate_runtime(self):
        self.setup("settings", "--set", "allow_runtime=true")
        import rev_setup
        self.assertTrue(rev_setup.load_settings()["allow_runtime"])


if __name__ == "__main__":
    unittest.main()
