"""M68: every Claude Code answer gets a receipt ID; nothing is saved until "save this context"."""

from __future__ import annotations

import io
import json
import subprocess
import sys
import time

from kbos.capsules import receipt as R


def _line(**d):
    return json.dumps(d) + "\n"


def _session(path, answer="Use SQLite: it runs offline.", prompt="Which database for the Harbor app?"):
    path.write_text(
        _line(type="user", message={"role": "user", "content": "<system-reminder>harness</system-reminder>" + prompt}, sessionId="s1")
        + _line(type="assistant", message={"role": "assistant", "model": "claude-x", "content": [
            {"type": "thinking", "thinking": "secret reasoning"},
            {"type": "tool_use", "name": "Read", "input": {"file_path": "a.md"}}]})
        + _line(type="user", message={"role": "user", "content": [{"type": "tool_result", "content": "file text"}]})
        + _line(type="assistant", message={"role": "assistant", "model": "claude-x", "content": [{"type": "text", "text": answer + "\n\n"}]}),
        encoding="utf-8")
    return path


def test_turns_keep_visible_text_only(tmp_path):
    t = R.turns(_session(tmp_path / "s.jsonl").read_text(encoding="utf-8").splitlines())
    assert len(t) == 1 and t[0]["prompt"] == "Which database for the Harbor app?"
    assert t[0]["answer"].strip() == "Use SQLite: it runs offline." and t[0]["model"] == "claude-x"
    assert "secret reasoning" not in json.dumps(t) and "file text" not in json.dumps(t)


def test_record_writes_a_pointer_not_the_answer(tmp_path):
    s = _session(tmp_path / "s.jsonl")
    r = R.record({"transcript_path": str(s), "session_id": "s1", "cwd": str(tmp_path)}, tmp_path / "receipts")
    assert r["id"].startswith("rcpt_") and r["model"] == "claude-x"
    raw = (tmp_path / "receipts" / R.FILE).read_text(encoding="utf-8")
    assert "SQLite" not in raw and "Harbor" not in raw                       # digests only, never the text
    assert R.find(r["id"], tmp_path / "receipts")["answer_sha1"] == R.digest("Use SQLite: it runs offline.")
    assert R.last(1, tmp_path / "receipts")[0]["id"] == r["id"]


def test_digest_ignores_line_endings_and_trailing_space():
    assert R.digest("a  \r\nb\n\n") == R.digest("a\nb")


def test_read_turn_matches_answer_then_question(tmp_path):
    s = _session(tmp_path / "s.jsonl")
    r = R.record({"transcript_path": str(s)}, tmp_path / "receipts")
    got = R.read_turn(r)
    assert got["matched"] == "answer" and got["prompt"] == "Which database for the Harbor app?"
    with s.open("a", encoding="utf-8") as fh:                             # more turns after the receipt
        fh.write(_line(type="user", message={"content": "next question"}))
        fh.write(_line(type="assistant", message={"content": [{"type": "text", "text": "next answer"}]}))
    assert R.read_turn(r)["answer"].strip() == "Use SQLite: it runs offline."
    flushing = {**r, "answer_sha1": R.digest("Use SQLite")}                # the answer was still being written at Stop
    assert R.read_turn(flushing)["matched"] == "prompt"
    assert "error" in R.read_turn({**r, "answer_sha1": "x", "prompt_sha1": "y"})


def test_partial_last_line_is_skipped(tmp_path):
    s = _session(tmp_path / "s.jsonl")
    with s.open("a", encoding="utf-8") as fh:
        fh.write('{"type": "assistant", "message": {"content": [{"type": "text", "text": "half wri')
    assert R.record({"transcript_path": str(s)}, tmp_path / "receipts")["answer_sha1"] == R.digest("Use SQLite: it runs offline.")


def test_prune_and_forget(tmp_path):
    out = tmp_path / "receipts"
    out.mkdir()
    (out / R.FILE).write_text(_line(id="rcpt_OLDOLD", at="2020-01-01T00:00:00+00:00") + _line(id="rcpt_NEWNEW", at="2999-01-01T00:00:00+00:00"))
    assert R.prune(out=out) == 1 and [r["id"] for r in R.all_receipts(out)] == ["rcpt_NEWNEW"]
    assert R.forget("rcpt_NEWNEW", out) and R.all_receipts(out) == []


def test_hook_prints_the_id_and_touches_no_database(tmp_path, monkeypatch):
    data = tmp_path / "data"
    data.mkdir()
    monkeypatch.setenv("KBOS_PATHS__DATA_DIR", str(data))
    monkeypatch.setenv("KBOS_NO_DOTENV", "1")
    s = _session(tmp_path / "s.jsonl")
    monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps({"transcript_path": str(s), "session_id": "s1"})))
    out = io.StringIO()
    monkeypatch.setattr(sys, "stdout", out)
    assert R.main(["--for-hook"]) == 0
    msg = json.loads(out.getvalue())["systemMessage"]
    assert "rcpt_" in msg and "save this context" in msg
    assert sorted(p.name for p in data.iterdir()) == ["receipts"]          # no kbos.sqlite was created or opened


def test_hook_is_silent_without_kbos_or_in_a_worker(tmp_path, monkeypatch):
    monkeypatch.setenv("KBOS_PATHS__DATA_DIR", str(tmp_path / "missing"))
    monkeypatch.setenv("KBOS_NO_DOTENV", "1")
    out = io.StringIO()
    monkeypatch.setattr(sys, "stdout", out)
    monkeypatch.setattr(sys, "stdin", io.StringIO("{}"))
    assert R.main(["--for-hook"]) == 0 and out.getvalue() == ""
    monkeypatch.setenv("KBOS_WORKER", "1")
    monkeypatch.setattr(sys, "stdin", io.StringIO("not json"))
    assert R.main(["--for-hook"]) == 0 and out.getvalue() == ""


def test_hook_is_fast(tmp_path):
    data = tmp_path / "data"
    data.mkdir()
    s = _session(tmp_path / "s.jsonl")
    env = {**__import__("os").environ, "KBOS_PATHS__DATA_DIR": str(data), "KBOS_NO_DOTENV": "1"}
    best = 9e9
    for _ in range(3):
        t0 = time.perf_counter()
        p = subprocess.run([sys.executable, "-m", "kbos", "receipt", "--for-hook"], input=json.dumps({"transcript_path": str(s)}),
                           capture_output=True, text=True, env=env, timeout=30)
        best = min(best, time.perf_counter() - t0)
    assert "rcpt_" in p.stdout
    assert best < 0.4, f"{best:.2f}s"            # ~0.1 s of it is Python starting; the plan's 200 ms is checked by hand


def test_installer_adds_and_removes_the_stop_hook(tmp_path):
    from kbos.connectors import claude_code as cc
    path = tmp_path / "settings.json"
    path.write_text(json.dumps({"model": "x", "hooks": {"Stop": [{"hooks": [{"type": "command", "command": "other"}]}]}}))
    cc.install_hook(path)
    cc.install_hook(path)
    stop = json.loads(path.read_text())["hooks"]["Stop"]
    assert sum(cc.RECEIPT_MARK in json.dumps(g) for g in stop) == 1 and "other" in json.dumps(stop)
    assert cc.remove_hook(path)
    data = json.loads(path.read_text())
    assert data["model"] == "x" and "other" in json.dumps(data) and cc.RECEIPT_MARK not in json.dumps(data)


def test_kbos_up_adds_new_hooks_only_for_people_who_opted_in(tmp_path):
    from kbos.connectors import claude_code as cc
    path = tmp_path / "settings.json"
    path.write_text(json.dumps({"model": "x"}))
    assert cc.refresh_hooks(path) == [] and cc.RECEIPT_MARK not in path.read_text()   # never opted in: untouched
    old = '"C:/old/python.exe" -m ' + cc.HOOK_MARK                                       # an older install, old Python
    path.write_text(json.dumps({"hooks": {"SessionStart": [{"hooks": [{"type": "command", "command": old}]}],
                                          "Stop": [{"hooks": [{"type": "command", "command": "other"}]}]}}))
    assert set(cc.refresh_hooks(path)) == {"SessionStart", "UserPromptSubmit", "Stop"}
    text = path.read_text()
    assert cc.RECEIPT_MARK in text and "C:/old" not in text and "other" in text
    assert cc.refresh_hooks(path) == []                                                   # current: nothing to do
