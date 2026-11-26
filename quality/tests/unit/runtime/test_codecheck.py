"""The compiler gate (M39): broken code a worker wrote goes back to it with the file and line, it fixes it, and only
then does its answer count; clean code passes in one round; tools that aren't installed are skipped."""

from __future__ import annotations

import asyncio
import json

from kbos.runtime import codecheck
from kbos.runtime.ctx import TaskCtx
from kbos.runtime.turn_loop import run_turn_loop


def test_check_finds_the_file_and_line(tmp_path):
    (tmp_path / "bad.py").write_text("def f(:\n    return 1\n", encoding="utf-8")
    (tmp_path / "undefined.py").write_text("def f():\n    return missing_name + 1\n", encoding="utf-8")
    (tmp_path / "ok.py").write_text("def f():\n    return 1\n", encoding="utf-8")
    (tmp_path / "bad.json").write_text('{"a": 1,}', encoding="utf-8")
    (tmp_path / "bad.yaml").write_text("a: [1, 2\n", encoding="utf-8")
    (tmp_path / "notes.md").write_text("# not code", encoding="utf-8")
    assert codecheck.check_file(tmp_path / "bad.py")[0].startswith("bad.py:1:")
    assert any("missing_name" in p for p in codecheck.check_file(tmp_path / "undefined.py"))      # ruff F821
    assert codecheck.check_file(tmp_path / "ok.py") == []
    assert codecheck.check_file(tmp_path / "bad.json")[0].startswith("bad.json:1:")
    assert codecheck.check_file(tmp_path / "bad.yaml")[0].startswith("bad.yaml:")
    assert codecheck.check_file(tmp_path / "notes.md") == []


def test_a_missing_tool_is_skipped(tmp_path, monkeypatch):
    monkeypatch.setattr(codecheck.shutil, "which", lambda name: None)
    (tmp_path / "x.js").write_text("function (", encoding="utf-8")
    assert codecheck.check_file(tmp_path / "x.js") == []


class Scripted:
    """A worker that writes broken code, then fixes it once it's told, then answers."""

    def __init__(self, first: str, fixed: str | None):
        self.name, self.cfg, self.calls, self.first, self.fixed = "fake", type("C", (), {"model": "m"})(), [], first, fixed
        self.wrote_fix = False

    async def complete(self, req):
        from kbos.providers.base import Completion
        prompt = req.messages[-1]["content"]
        self.calls.append(prompt)
        if len(self.calls) == 1:
            text = json.dumps({"tool": "write_output", "args": {"path": "tool.py", "content": self.first}})
        elif "doesn't build" in prompt and self.fixed and not self.wrote_fix:
            self.wrote_fix = True
            text = json.dumps({"tool": "write_output", "args": {"path": "tool.py", "content": self.fixed}})
        else:
            text = json.dumps({"final": {"summary": "done", "markdown": "done"}})
        return Completion(text, "fake", "m", 10, 10)


def _run(services, llm):
    from dataclasses import replace

    from kbos.runtime.personas import load_personas
    services.provider = lambda *a, **k: llm
    run = {"id": "run_gate", "goal": "write a tool", "budget_tokens": 100000, "spec": ""}
    task = {"id": "task_gate", "title": "code", "role": "coder", "input": {}}
    events = []
    coder = load_personas()["coder"]                     # a seat that owes files gets write_output (scheduler.py)
    persona = replace(coder, allowed_tools=[*coder.allowed_tools, "write_output"])
    ctx = TaskCtx(svc=services, run=run, task=task, persona=persona, ephemeral=True, on_event=events.append)
    out, _ = asyncio.run(run_turn_loop(ctx, "write tool.py", "a summary"))
    return out, events


def test_broken_code_goes_back_and_gets_fixed(services):
    llm = Scripted("def f(:\n    return 1\n", "def f():\n    return 1\n")
    out, _ = _run(services, llm)
    assert any("doesn't build" in c and "tool.py:1:" in c for c in llm.calls)            # the error, with its line
    assert llm.wrote_fix and "code_check" not in out


def test_clean_code_passes_in_one_round(services):
    llm = Scripted("def f():\n    return 1\n", None)
    out, _ = _run(services, llm)
    assert len(llm.calls) == 2 and not any("doesn't build" in c for c in llm.calls)


def test_code_that_stays_broken_is_flagged_not_hidden(services):
    llm = Scripted("def f(:\n", None)                                                     # never fixes it
    out, events = _run(services, llm)
    assert sum("doesn't build" in c for c in llm.calls) == codecheck.GATE_ROUNDS
    assert any(e.get("type") == "error" and "doesn't build" in e.get("message", "") for e in events)
