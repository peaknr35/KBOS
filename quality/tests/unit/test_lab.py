"""The adapter lab (M30): the last rung refuses until every check passes, the dataset teaches behaviour (never your
corrections as facts) and masks personal details, the held-out split never leaks, and a regressing adapter never ships."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from kbos import lab
from kbos.lab import dataset, release, train
from kbos.memory.episodic import episodes


def _good_answer(services, question: str, answer: str, cites: list[dict]) -> None:
    from kbos.knowledge.answer import _archive
    _, _, aid = _archive(services, None, question, answer, cites, {"provider": "stub", "model": "stub-1", "tokens_in": 1,
                                                                    "tokens_out": 1}, "web", {"question": question})
    episodes.record(services.db.conn, "answer", question, "good", ref=aid)


def test_status_refuses_until_every_check_passes(services):
    st = lab.status(services)
    assert not st["eligible"]
    names = {c["check"]: c for c in st["checks"]}
    assert set(names) == {"behaviour failures", "lessons tried first", "labelled episodes", "held-out split",
                          "local model", "your approval"}
    assert not names["your approval"]["ok"] and not names["labelled episodes"]["ok"]
    with pytest.raises(train.LabError, match="not eligible"):
        train.run(services)


def test_dataset_teaches_behaviour_masks_details_and_skips_bad_answers(services):
    _good_answer(services, "what does an emergency visit cost?", "It costs $180 flat [S1].",
                 [{"id": "S1", "title": "Pricing", "passage": "Emergency visits cost $180. Call pat@example.com or +1 555 123 4567."}])
    _good_answer(services, "what is the moon made of?", "Your notes don't cover this.", [])
    _good_answer(services, "What does an emergency visit cost", "dup", [])                      # near-duplicate: dropped
    episodes.record(services.db.conn, "answer", "who is our accountant?", "bad", feedback="Dana Whitfield")   # never a target
    items = dataset.examples(services)
    assert [i["behaviour"] for i in items] == ["cite", "abstain"]
    text = json.dumps(items)
    assert "pat@example.com" not in text and "555 123" not in text and "[email]" in text
    assert "Dana Whitfield" not in text                                                          # corrections are facts → memory
    assert "<evidence>" in items[0]["prompt"] and "[S1]" in items[0]["prompt"]


def test_split_is_deterministic_and_held_out_never_trains(services):
    for i in range(40):
        _good_answer(services, f"question {i:03d} about plumbing invoices", f"answer {i} [S1]",
                     [{"id": "S1", "title": "Doc", "passage": f"passage {i}"}])
    a, b = dataset.build(services), dataset.build(services)
    assert a["hash"] == b["hash"] and sum(a["counts"].values()) == 40
    d = Path(a["path"])
    train_q = {json.loads(x)["prompt"] for x in (d / "train.jsonl").read_text(encoding="utf-8").splitlines()}
    held_q = {json.loads(x)["prompt"] for x in (d / "heldout.jsonl").read_text(encoding="utf-8").splitlines()}
    assert not train_q & held_q
    p = train.prepare(services)
    cfg = json.loads((Path(p["dir"]) / "config.json").read_text(encoding="utf-8"))
    assert cfg["load_in_4bit"] and cfg["lora_r"] == 16 and cfg["dataset_hash"] == a["hash"] and "unsloth" in (Path(p["dir"]) / "train.py").read_text()


def test_behaviour_scoring():
    cite = {"behaviour": "cite", "prompt": "<evidence>\n[S1] a\n[S2] b\n</evidence>\n\nq"}
    assert release.behaves(cite, "It is X [S1].") and not release.behaves(cite, "It is X.") and not release.behaves(cite, "X [S9]")
    abst = {"behaviour": "abstain", "prompt": "<evidence>\n(no evidence found)\n</evidence>\n\nq"}
    assert release.behaves(abst, "Your notes don't cover this.") and not release.behaves(abst, "It is 42 [S1].")


def test_regressing_adapter_never_ships_and_rollback_works(services):
    rep = lambda rates: {"results": [{"area": a, "passed": p} for a, p in rates]}   # noqa: E731
    base = rep([("abstain", True), ("citation", True), ("memory", True)])
    worse = rep([("abstain", False), ("citation", True), ("memory", True)])
    c = release.compare(base, worse, 0.6, 0.8)
    assert not c["ships"] and "abstain" in c["why"]
    with pytest.raises(release.ReleaseError, match="not released"):
        release.release(services.settings, "x", "h", c)
    assert not release.compare(base, base, 0.6, 0.6)["ships"]                      # no held-out win: no ship
    good = release.compare(base, base, 0.6, 0.8)
    calls = []
    fake = lambda cmd, **k: (calls.append(cmd), type("R", (), {"returncode": 0, "stdout": "", "stderr": ""})())[1]   # noqa: E731
    m1 = release.release(services.settings, "adapter1", "h1", good, runner=fake)
    m2 = release.release(services.settings, "adapter2", "h2", good, runner=fake)
    assert calls[0][:2] == ["ollama", "create"] and m2["previous"] == 1 and release.current(services.settings)["version"] == 2
    assert "ADAPTER" in (Path(services.settings.data_dir) / "lab" / "releases" / "Modelfile.v2").read_text()
    assert release.rollback(services.settings)["version"] == 1 and release.current(services.settings)["version"] == m1["version"]
