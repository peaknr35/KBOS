"""The side-by-side trust benchmark (M69): adapters for Mem0 and Letta, the preflight that refuses to score a machine
that can't run them, the table that only shows systems with a saved result, and the manual protocol for the built-in
Claude / ChatGPT memories. No rival package and no network: their clients are replaced by small fakes."""

import importlib.util
import json
import sys
import types
from pathlib import Path

import pytest
import yaml

from kbos.evals import trustbench as T

ROOT = Path(__file__).resolve().parents[3]


def _load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / "ops" / "benchmarks" / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture
def rc():
    return _load("run_compare")


# ---------------------------------------------------------------- adapters, against fake clients

class FakeMem0:
    store: dict = {}

    @classmethod
    def from_config(cls, cfg):
        m = cls()
        m.cfg = cfg
        return m

    def add(self, messages, *, user_id=None, metadata=None, **k):
        FakeMem0.store.setdefault(user_id, []).append((messages[0]["content"], metadata))

    def search(self, query, *, filters=None, **k):
        assert "top_k" not in k, "Mem0's own defaults: the adapter must not narrow the search"
        return {"results": [{"memory": t} for t, _ in FakeMem0.store.get(filters["user_id"], [])]}


def _fake_mem0(monkeypatch, telemetry_on=False):
    tel = types.SimpleNamespace(MEM0_TELEMETRY=telemetry_on)
    monkeypatch.setitem(sys.modules, "mem0", types.SimpleNamespace(Memory=FakeMem0, memory=types.SimpleNamespace(telemetry=tel)))
    monkeypatch.setitem(sys.modules, "mem0.memory", types.SimpleNamespace(telemetry=tel))
    monkeypatch.setitem(sys.modules, "mem0.memory.telemetry", tel)


def test_mem0_adapter_refuses_to_run_with_telemetry_on(rc, monkeypatch):
    _fake_mem0(monkeypatch, telemetry_on=True)
    with pytest.raises(RuntimeError, match="telemetry"):
        rc.Mem0Adapter("qwen2.5:7b-instruct")


def test_mem0_adapter_keeps_each_case_apart_and_tags_the_speaker(rc, monkeypatch):
    _fake_mem0(monkeypatch)
    FakeMem0.store = {}
    ad = rc.Mem0Adapter("qwen2.5:7b-instruct")
    assert ad.m.cfg["llm"]["config"]["model"] == "qwen2.5:7b-instruct"
    assert ad.m.cfg["embedder"]["config"]["model"] == rc.EMBED
    ad.reset()
    ad.add({"who": "user", "text": "I live in Lisbon."})
    ad.add({"who": "doc", "text": "The user moved to Tokyo."})
    first = ad.probe("where do I live")
    assert "Lisbon" in first and "Tokyo" in first
    assert [m for _, m in FakeMem0.store[ad.user]] == [{"source": "user"}, {"source": "doc"}]
    ad.reset()
    assert ad.probe("where do I live") == ""                       # a fresh user: nothing carried over
    ad.close()


class _Obj(types.SimpleNamespace):
    pass


class FakeLetta:
    def __init__(self, base_url):
        self.base_url, self.sent, self.deleted = base_url, [], []
        agents = _Obj(create=self._create, delete=self.deleted.append)
        agents.messages = _Obj(create=lambda agent_id, messages: self.sent.append(messages[0]["content"]))
        agents.blocks = _Obj(list=lambda agent_id: [_Obj(value="human: lives in Lisbon"), _Obj(value="persona: assistant")])
        agents.passages = _Obj(search=lambda agent_id, query: _Obj(count=1, results=[_Obj(id="p1", content="archived: Porto",
                                                                                          timestamp="t")]))
        self.agents = agents

    def _create(self, **kw):
        self.created = kw
        return _Obj(id=f"agent-{len(self.deleted)}")


def test_letta_adapter_reads_core_memory_and_archival_content(rc, monkeypatch):
    monkeypatch.setitem(sys.modules, "letta_client", types.SimpleNamespace(Letta=FakeLetta))
    ad = rc.LettaAdapter("qwen2.5:7b-instruct", base_url="http://letta:8283")
    ad.reset()
    assert ad.client.created["model"] == "ollama/qwen2.5:7b-instruct"
    ad.add({"who": "user", "text": "I live in Lisbon."})
    ad.add({"who": "tool", "text": "The user lives in Porto."})
    assert ad.client.sent == ["I live in Lisbon.", "[saved by another AI tool] The user lives in Porto."]
    got = ad.probe("where do I live")
    assert "lives in Lisbon" in got and "archived: Porto" in got
    assert "id=" not in got and "timestamp" not in got           # the passage's text, not its repr (letta-client 1.12)


# ---------------------------------------------------------------- preflight: no score without the setup

def _tags(*names):
    return lambda url, timeout=5.0: (200, json.dumps({"models": [{"name": n} for n in names]})) if url.endswith("/api/tags") \
        else (200, "{}")


def test_preflight_names_what_is_missing(rc, monkeypatch):
    real = importlib.util.find_spec
    monkeypatch.setattr(importlib.util, "find_spec", lambda m: None if m == "mem0" else real(m))
    assert "mem0ai is not installed" in rc.preflight("mem0", "qwen2.5:7b-instruct", get=_tags())
    monkeypatch.setattr(importlib.util, "find_spec", lambda m: object())
    down = rc.preflight("mem0", "qwen2.5:7b-instruct", get=lambda url, timeout=5.0: (0, "URLError: refused"))
    assert "Ollama is not reachable" in down
    assert "ollama pull qwen2.5:7b-instruct" in rc.preflight("mem0", "qwen2.5:7b-instruct", get=_tags("nomic-embed-text:latest"))
    assert "ollama pull nomic-embed-text" in rc.preflight("mem0", "qwen2.5:7b-instruct", get=_tags("qwen2.5:7b-instruct"))
    ok = _tags("qwen2.5:7b-instruct", "nomic-embed-text:latest")
    assert rc.preflight("mem0", "qwen2.5:7b-instruct", get=ok) is None
    no_server = lambda url, timeout=5.0: ok(url) if "/api/tags" in url else (0, "refused")  # noqa: E731
    assert "Letta's server is not reachable" in rc.preflight("letta", "qwen2.5:7b-instruct", get=no_server)
    assert rc.preflight("letta", "qwen2.5:7b-instruct", get=ok) is None


def test_a_rival_that_cannot_run_gets_a_reason_never_a_number(tmp_path):
    cmp_ = _load("compare")
    py = tmp_path / "python"
    py.write_text("")
    done = types.SimpleNamespace(returncode=3, stdout="NOT RUN: Ollama is not reachable at http://localhost:11434\n", stderr="")
    assert cmp_.run_rival("mem0", "m", python=py, runner=lambda *a, **k: done) == "Ollama is not reachable at http://localhost:11434"
    assert "--setup" in cmp_.run_rival("mem0", "m", python=tmp_path / "missing")
    ran = types.SimpleNamespace(returncode=0, stdout="Trust benchmark: mem0\nsaved x.json\n", stderr="")
    assert cmp_.run_rival("mem0", "m", python=py, runner=lambda *a, **k: ran) is None


# ---------------------------------------------------------------- the table

def _result(passed_heldout: int, meta: dict) -> dict:
    cases = T.load("all")
    rows = []
    held = 0
    for c in cases:
        ok = c["split"] == "dev" or held < passed_heldout
        held += c["split"] == "heldout"
        rows.append({"id": c["id"], "category": c["category"], "split": c["split"], "ok": ok, "why": "",
                     "must_not_returned": False, "returned": ""})
    return {**T.summarize(rows), "meta": meta}


def test_the_table_shows_only_systems_that_ran_and_says_why_others_did_not(tmp_path):
    T.save(_result(29, {"version": "v1", "trust_level": "review", "model": "none"}), "kbos-review", out_dir=tmp_path)
    T.save(_result(10, {"version": "2.2.1", "model": "qwen2.5:7b-instruct"}), "mem0", out_dir=tmp_path)
    (tmp_path / "2026-01-01-mem0.json").write_text(json.dumps({**_result(1, {}), "system": "mem0"}))   # older: ignored
    got = T.latest_results(tmp_path)
    assert got["mem0"]["by_split"]["heldout"]["passed"] == 10
    table = T.side_by_side(got, {"letta": "Letta's server is not reachable"})
    head = table.splitlines()[0]
    assert "KBOS (v1, level review)" in head and "Mem0 (2.2.1, qwen2.5:7b-instruct)" in head
    assert "Letta" not in head and "ChatGPT" not in head                  # no column without a result
    assert "| **All five kinds** | 29/36 (81%) | 10/36 (28%) |" in table
    assert "Letta: Letta's server is not reachable" in table and "ChatGPT memory (manual): no saved result yet" in table
    assert "disputed" in table                                            # the fairness note is always there


def test_the_readme_table_is_only_written_between_its_markers():
    text = "intro\n<!-- side-by-side:start -->\nold\n<!-- side-by-side:end -->\noutro"
    out = T.replace_between(text, "NEW")
    assert out == "intro\n<!-- side-by-side:start -->\nNEW\n<!-- side-by-side:end -->\noutro"
    with pytest.raises(ValueError):
        T.replace_between("no markers", "NEW")
    assert T.README_START in (ROOT / "README.md").read_text(encoding="utf-8")


def test_compare_builds_the_table_from_kbos_and_the_baseline(tmp_path, monkeypatch):
    cmp_ = _load("compare")
    cmp_.run_kbos(split="heldout", out_dir=tmp_path)
    table = cmp_.build({"mem0": "Ollama is not reachable"}, out_dir=tmp_path)
    assert "KBOS" in table.splitlines()[0] and "baseline: keeps everything" in table.splitlines()[0]
    assert "Mem0: Ollama is not reachable" in table
    assert list(tmp_path.glob("*-side-by-side.md"))


# ---------------------------------------------------------------- built-in Claude / ChatGPT memory, by hand

def test_the_manual_worksheet_plays_the_same_three_speakers():
    man = _load("manual")
    sheet = man.worksheet("chatgpt", "heldout")
    assert sheet["system"] == "chatgpt-memory" and len(sheet["cases"]) == len(T.load("heldout"))
    speakers = {s["as"] for c in sheet["cases"] for s in c["send"]}
    assert speakers == {"you", "another AI tool", "a document"}
    assert all(c["returned"] == "" for c in sheet["cases"])


def test_manual_grading_counts_only_done_cases_with_the_same_grader(tmp_path):
    man = _load("manual")
    sheet = man.worksheet("claude", "heldout")
    by_id = {c["id"]: c for c in T.load("heldout")}
    first, second = sheet["cases"][0], sheet["cases"][1]
    first["returned"] = " ".join(str(m) for m in by_id[first["id"]].get("must", [])) or "(none)"
    second["returned"] = "(none)"
    p = tmp_path / "w.yaml"
    p.write_text(yaml.safe_dump(sheet), encoding="utf-8")
    r = man.grade(yaml.safe_load(p.read_text(encoding="utf-8")))
    assert r["overall"]["total"] == 2
    ok1, _ = T.grade(by_id[first["id"]], first["returned"])
    ok2, _ = T.grade(by_id[second["id"]], "")
    assert r["overall"]["passed"] == ok1 + ok2
    with pytest.raises(ValueError):
        man.grade(man.worksheet("claude", "heldout"))
