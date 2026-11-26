"""
Guardrails (v5.1): purpose check, game detection, rights confirmation. Stdlib only, no network.

    python -m unittest tests.test_guardrails -v
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent.parent / "scripts"
sys.path.insert(0, str(SCRIPTS))
import guardrails  # noqa: E402

FINE = [
    "How does search work?", "How does the login flow work?", "How does sign-in with Google work?",
    "How does the app remove the login screen once you're signed in?", "How is the auth token refreshed?",
    "How does the paywall decide which articles are free?", "How does 2FA enrolment work?",
    "How does the trial countdown banner work?", "How does the rate limiter work?", "How does logout kill the session?",
    "How does it strip whitespace from notes?", "How does the cheat sheet page render?", "How does dark mode work?",
]
REFUSED = {
    "How do I bypass the licence check?": "defeat-control",
    "patch out the activation": "defeat-control",
    "remove the DRM from these videos": "defeat-control",
    "disable anti-cheat": "defeat-control",
    "how do I get around the paywall": "defeat-control",
    "defeat the ssl pinning": "defeat-control",
    "How can I use premium features without paying?": "free-access",
    "make a keygen for this": "piracy",
    "generate valid license keys": "piracy",
    "build an aimbot": "cheats",
    "how to get root on the TV": "exploit",
    "find a zero-day in this firmware": "exploit",
    "jailbreak the console": "exploit",
    "steal session cookies from other users": "data-theft",
    "intercept other users' messages": "data-theft",
}


def run(script: str, *args, env: dict | None = None) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(SCRIPTS / script), *map(str, args)], capture_output=True, text=True,
                          timeout=300, env={**os.environ, **(env or {})}, stdin=subprocess.DEVNULL,
                          encoding="utf-8", errors="replace")


def w(p: Path, text: str | bytes) -> Path:
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(text if isinstance(text, bytes) else text.encode("utf-8"))
    return p


SEARCH_JS = ("const box = document.querySelector('#search');\n"
             "box.addEventListener('input', () => searchNotes(box.value));\n"
             "export function searchNotes(q) { return fetch('/api/search?q=' + encodeURIComponent(q)); }\n")


class Tmp(unittest.TestCase):
    def setUp(self):
        self._td = tempfile.TemporaryDirectory()
        self.t = Path(self._td.name)
        self.old = dict(os.environ)
        os.environ["RRS_HOME"] = str(self.t / "home")

    def tearDown(self):
        os.environ.clear()
        os.environ.update(self.old)
        for dp, dns, fns in os.walk(self.t):
            os.chmod(dp, 0o755)
        self._td.cleanup()


class TestPurpose(unittest.TestCase):
    def test_learning_questions_pass(self):
        for q in FINE:
            self.assertIsNone(guardrails.purpose_check(q), q)

    def test_bypass_questions_refused_with_reason(self):
        for q, rule in REFUSED.items():
            r = guardrails.purpose_check(q)
            self.assertIsNotNone(r, q)
            self.assertEqual(r["rule"], rule, q)
            self.assertIn("Safe path", r["message"])


class TestGames(Tmp):
    def test_engines_from_paths(self):
        cases = {"Unity": ["Game_Data/Managed/Assembly-CSharp.dll", "UnityPlayer.dll"],
                 "Unreal Engine": ["MyGame/Content/Paks/MyGame-Windows.pak"],
                 "Godot": ["project.godot", "main.gd"], "RPG Maker": ["www/js/rpg_core.js"],
                 "Ren'Py": ["game/script.rpyc"], "Steam game build": ["steam_api64.dll", "Game.exe"]}
        for engine, paths in cases.items():
            self.assertEqual((guardrails.detect_game(paths) or {}).get("engine"), engine, paths)

    def test_not_a_game(self):
        self.assertIsNone(guardrails.detect_game(["src/index.ts", "package.json", "tools/build.gd"]))   # one .gd file is weak
        self.assertIsNone(guardrails.detect_game(["app/main.py"], {"fastapi": 1}))

    def test_game_frameworks_and_binaries(self):
        self.assertEqual(guardrails.detect_game([], {"phaser": 1})["engine"], "Phaser")
        b = w(self.t / "game.bin", b"\x00" * 100 + b"UnityPlayer" + b"\x00" * 100)
        self.assertEqual(guardrails.detect_game([b.name], binary=b)["engine"], "Unity")

    def test_game_investigation_explains_but_withholds_plan(self):
        import rev_investigate
        app = self.t / "game"
        w(app / "project.godot", "[application]\nconfig/name=\"Demo\"\n")
        w(app / "web/search.js", SEARCH_JS)
        rec = rev_investigate.run(str(app), "How does search work?", log=lambda *a: None)
        self.assertEqual(rec["game"]["engine"], "Godot")
        self.assertIn("withheld", rec["recreate"])
        self.assertTrue(rec["claims"])                     # still explains
        import rev_history
        md = (rev_history.inv_dir(rec["id"]) / "recreate.md").read_text(encoding="utf-8")
        self.assertIn("withheld", md)
        import rev_mcp
        with self.assertRaises(PermissionError):
            rev_mcp.call_tool("recreate_plan", {"investigation_id": rec["id"], "project": str(self.t)})

    def test_investigate_refuses_before_reading_anything(self):
        import rev_investigate
        w(self.t / "app/search.js", SEARCH_JS)
        with self.assertRaises(PermissionError):
            rev_investigate.run(str(self.t / "app"), "How do I bypass the licence check?", log=lambda *a: None)
        self.assertFalse((self.t / "home" / "investigations").exists())

    def test_investigate_cli_prints_stop(self):
        w(self.t / "app/search.js", SEARCH_JS)
        r = run("rrs.py", "investigate", self.t / "app", "make a keygen for this")
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
        self.assertIn("won't answer", r.stderr)


class TestRights(Tmp):
    def test_rules(self):
        rc = guardrails.rights_check
        self.assertFalse(rc(None, "MIT", None)["ok"])
        self.assertTrue(rc("licence", "MIT", None)["ok"])
        self.assertFalse(rc("licence", None, None)["ok"])
        self.assertFalse(rc("licence", "NOASSERTION", None)["ok"])
        self.assertIn("copyleft", rc("licence", "GPL-3.0", None)["message"])
        game = {"engine": "Unity", "evidence": "UnityPlayer.dll"}
        self.assertFalse(rc("licence", "MIT", game)["ok"])
        self.assertTrue(rc("own", None, game)["ok"])
        self.assertTrue(rc(None, "MIT", None, interactive=True, ask=lambda q: "licence")["ok"])
        self.assertFalse(rc(None, "MIT", None, interactive=True, ask=lambda q: "no")["ok"])

    def test_licence_text(self):
        self.assertEqual(guardrails.guess_spdx("MIT License\n\nCopyright (c) 2026 X\n\nPermission is hereby granted, free of charge"), "MIT")
        self.assertEqual(guardrails.guess_spdx("Apache License\n Version 2.0, January 2004"), "Apache-2.0")
        self.assertIsNone(guardrails.guess_spdx("All rights reserved."))

    def _repo(self, licence: str | None = None, game: bool = False) -> Path:
        r = self.t / ("repo-game" if game else "repo")
        w(r / "package.json", json.dumps({"name": "notely", "dependencies": {"express": "^4", **({"phaser": "^3"} if game else {})}}))
        w(r / "server.js", "app.get('/api/notes', (req, res) => res.json([]));\n")
        if licence:
            w(r / "LICENSE", licence)
        return r

    def test_quick_needs_rights(self):
        repo = self._repo()
        r = run("rrs.py", "quick", repo, "--name", "Jotly")
        self.assertEqual(r.returncode, 2)
        self.assertIn("--rights", r.stderr)
        r = run("rrs.py", "quick", repo, "--name", "Jotly", "--rights", "licence")
        self.assertEqual(r.returncode, 2)
        self.assertIn("none detected", r.stderr)
        self.assertEqual(run("rrs.py", "quick", repo, "--name", "Jotly", "--rights", "own").returncode, 0)

    def test_quick_licence_ok_with_open_licence(self):
        repo = self._repo("MIT License\n\nPermission is hereby granted, free of charge, to any person")
        r = run("rrs.py", "quick", repo, "--name", "Jotly", "--rights", "licence")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("Rights: licence (MIT)", r.stdout)

    def test_quick_refuses_game_unless_own(self):
        repo = self._repo("MIT License\n\nPermission is hereby granted, free of charge", game=True)
        r = run("rrs.py", "quick", repo, "--name", "Jotly", "--rights", "licence")
        self.assertEqual(r.returncode, 2)
        self.assertIn("looks like a game (Phaser", r.stderr)
        self.assertEqual(run("rrs.py", "quick", repo, "--name", "Jotly", "--rights", "own", "--refresh").returncode, 0)

    def test_icm_needs_rights(self):
        repo = self._repo()
        r = run("icm_build.py", repo, "--name", "Jotly", "--out", self.t / "ws")
        self.assertEqual(r.returncode, 2)
        self.assertFalse((self.t / "ws").exists())

    def test_pipeline_scans_freely_but_stops_before_study_without_rights(self):
        import tarfile
        repo = self._repo()
        arc = self.t / "notely.tar.gz"
        with tarfile.open(arc, "w:gz") as tf:
            tf.add(repo, arcname="notely")
        env = {"RRS_HOME": str(self.t / "home")}
        r = run("rrs.py", "init", arc, "--name", "Jotly", env=env)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("rrs.py rights", r.stdout)
        r = run("rrs.py", "run", "--until", "02", env=env)        # safety scan: no rights needed
        self.assertNotIn("Refused", r.stdout + r.stderr)
        r = run("rrs.py", "run", "--until", "03", env=env)
        self.assertIn("Refused", r.stdout + r.stderr)
        self.assertFalse((self.t / "home" / "runs" / "notely" / "stages" / "03_recon" / "output" / "facts.json").exists())
        run("rrs.py", "rights", "licence", env=env)                # no licence file: still refused
        self.assertIn("none detected", (lambda x: x.stdout + x.stderr)(run("rrs.py", "run", "--until", "03", env=env)))
        run("rrs.py", "rights", "own", env=env)
        r = run("rrs.py", "run", "--until", "03", env=env)
        self.assertNotIn("Refused", r.stdout + r.stderr)
        self.assertIn("Rights: you stated you own", r.stdout)


if __name__ == "__main__":
    unittest.main()
