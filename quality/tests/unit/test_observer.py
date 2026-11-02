"""M67 session observer: the per-prompt hook only reads a small file and is silent in log mode, for KBOS workers, with
KILL or a stale offer; the background half notices drift and stalls (not corrections), always brings one item from
outside the session's project, and `speak` refuses until the soak earned it. Both hooks install and remove cleanly."""

from __future__ import annotations

import json
import subprocess
import sys
import time
from types import SimpleNamespace

import numpy as np

from kbos import observer as O
from kbos.connectors import claude_code as cc
from kbos.observer import daemon, hook

CFG = {**hook.DEFAULTS, "on": True}
OFFER = {"id": "s1-1", "trigger": "drift", "why": "new subtopic", "confidence": 0.8, "made_turn": 1,
         "offers": [{"type": "Analogous", "id": "mem_9910", "reason": "same shape, from project:Harbor"}]}


def _prime(folder, offer=None, turn=0, **active):
    O.write_json(folder / "active" / "s1.json", {"session_id": "s1", "turn": turn, **active})
    if offer is not None:
        O.write_json(folder / "offer_cache" / "s1.json", {**offer, "made_at": time.time()})


def test_log_mode_records_would_fire_and_prints_nothing(tmp_path):
    _prime(tmp_path, OFFER)
    assert hook.decide(tmp_path, CFG, {"session_id": "s1", "prompt": "how do I deploy?"}, env={}) == ""
    soak = O.entries(tmp_path)
    assert soak[-1]["type"] == "would_fire" and soak[-1]["id"] == "s1-1"
    assert not (tmp_path / "offer_cache" / "s1.json").exists()          # one decision per offer


def test_speaking_prints_one_short_block(tmp_path):
    (tmp_path / O.SPEAK).write_text("x")
    _prime(tmp_path, OFFER)
    out = hook.decide(tmp_path, CFG, {"session_id": "s1", "prompt": "p"}, env={})
    assert out.startswith("[BRAIN - drift: new subtopic]") and "id:mem_9910" in out and len(out.splitlines()) <= 5
    assert len(out) <= CFG["max_tokens"] * 4


def test_silent_for_workers_kill_off_and_stale_offers(tmp_path):
    _prime(tmp_path, OFFER)
    (tmp_path / O.SPEAK).write_text("x")
    assert hook.decide(tmp_path, CFG, {"session_id": "s1"}, env={"KBOS_WORKER": "1"}) == ""
    assert hook.decide(tmp_path, {**CFG, "on": False}, {"session_id": "s1"}, env={}) == ""
    (tmp_path / O.KILL).write_text("x")
    assert hook.decide(tmp_path, CFG, {"session_id": "s1"}, env={}) == ""
    (tmp_path / O.KILL).unlink()
    _prime(tmp_path, OFFER, turn=5)                                       # made on turn 1, now turn 6: too old
    assert hook.decide(tmp_path, CFG, {"session_id": "s1"}, env={}) == ""
    _prime(tmp_path, {**OFFER, "confidence": 0.1})                        # under the floor
    assert hook.decide(tmp_path, CFG, {"session_id": "s1"}, env={}) == ""
    _prime(tmp_path, OFFER, shown=5)                                      # the per-session cap
    assert hook.decide(tmp_path, CFG, {"session_id": "s1"}, env={}) == ""


def test_the_hook_never_loads_embeddings_models_or_the_network():
    code = ("import sys, kbos.observer.hook; bad = [m for m in sys.modules if m.startswith(('numpy', 'httpx', "
            "'kbos.providers', 'kbos.memory', 'kbos.cli', 'fastapi'))]; print(bad)")
    out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, timeout=60).stdout.strip()
    assert out == "[]"


def _cfg(**k):
    return SimpleNamespace(**{"drift": 0.55, "stall": 0.9, "stall_turns": 3, "cooldown_turns": 3, **k})


def test_drift_fires_on_a_new_topic():
    st = {}
    for _ in range(3):
        assert daemon.triggers(st, [1, 0, 0], "fix the importer", _cfg())[0] in ("", "stall")
    st = {}
    c = _cfg(cooldown_turns=0)
    daemon.triggers(st, [1, 0.1, 0], "a", c); daemon.triggers(st, [1, 0, 0.1], "b", c)
    daemon.triggers(st, [0.9, 0.1, 0], "c", c)
    assert daemon.triggers(st, [0, 0, 1], "now about invoices", c)[0] == "drift"


def test_stall_fires_on_repeats_but_a_correction_is_guarded():
    st = {}
    out = [daemon.triggers(st, [1, 0.01 * i, 0], "the build still fails with E42", _cfg(cooldown_turns=0))[0] for i in range(3)]
    assert out[-1] == "stall"
    st = {}
    out = [daemon.triggers(st, [1, 0.01 * i, 0], "no, I meant the other file", _cfg(cooldown_turns=0)) for i in range(3)]
    assert out[-1][0] == "" and out[-1][1].startswith("guarded")


def test_an_offer_always_brings_one_item_from_outside_the_scope():
    inside = [{"id": f"m{i}", "kind": "note", "content": "x", "scope": "project:Harbor", "subject": "", "sim": 0.9, "inside": True}
              for i in range(3)]
    assert daemon.offers(inside, "drift", "p", [], 0.45) == []           # nothing from elsewhere: no offer at all
    outside = {"id": "o1", "kind": "fact", "content": "y", "scope": "global", "subject": "", "sim": 0.7, "inside": False}
    got = daemon.offers(inside + [outside], "stall", "p", [], 0.45)
    assert any(o["id"] == "o1" and o["type"] == "Analogous" for o in got) and got[0]["type"] == "Past fix"
    assert daemon.offers(inside + [outside], "drift", "p", ["o1"], 0.45) == []     # already offered this session


def test_a_cycle_reads_the_hook_prompts_and_prepares_an_offer(tmp_path, services):
    services.memory.remember("Invoices reconcile through the ledger every Friday", kind="fact")
    services.settings.paths.data_dir = str(tmp_path)
    services.settings.observer.on = True
    services.settings.observer.cooldown_turns = 0
    folder = services.settings.observer_dir

    class Emb:
        available, key = True, "fake"

        def embed(self, texts):
            return np.array([[1.0, 0, 0] if "deploy" in t else [0, 0, 1.0] for t in texts], dtype=np.float32)
    services.__dict__["embedder"] = Emb()
    prompts = ["deploy the site", "deploy it again", "deploy the preview", "how do invoices reconcile in the ledger"]
    for p in prompts:
        hook.decide(folder, CFG, {"session_id": "s1", "prompt": p, "cwd": str(tmp_path)}, env={})
        daemon.cycle(services)
    soak = O.entries(folder)
    ready = [e for e in soak if e["type"] in ("offer_ready", "no_offer")]
    assert [e["trigger"] for e in ready] == ["stall", "drift"]           # three repeats, then a new subject
    assert ready[0]["type"] == "no_offer"                                  # nothing outside the project matched "deploy"
    assert ready[1]["type"] == "offer_ready" and ready[1]["offers"][0]["type"] == "Analogous"
    cache = O.read_json(folder / "offer_cache" / "s1.json")
    assert cache["trigger"] == "drift" and cache["offers"]


def test_speak_refuses_until_fifty_labels_at_seventy_percent(tmp_path):
    assert not O.speak(tmp_path)[0]
    for i in range(50):
        O.label(tmp_path, f"o{i}", i < 30)                                 # 60% useful
    ok, why = O.speak(tmp_path)
    assert not ok and "70%" in why and not (tmp_path / O.SPEAK).exists()
    for i in range(50, 70):
        O.label(tmp_path, f"o{i}", True)                                  # 50 of 70 = 71%
    assert O.speak(tmp_path)[0] and (tmp_path / O.SPEAK).exists()


def test_both_hooks_install_once_and_remove_cleanly(tmp_path):
    path = tmp_path / "settings.json"
    mine = {"hooks": {"UserPromptSubmit": [{"hooks": [{"type": "command", "command": "echo mine"}]}]}}
    path.write_text(json.dumps(mine), encoding="utf-8")
    cc.install_hook(path)
    cc.install_hook(path)
    got = json.loads(path.read_text(encoding="utf-8"))["hooks"]
    ups = [h["command"] for g in got["UserPromptSubmit"] for h in g["hooks"]]
    assert sum(cc.OBSERVE_MARK in c for c in ups) == 1 and "echo mine" in ups
    assert sum(cc.HOOK_MARK in h["command"] for g in got["SessionStart"] for h in g["hooks"]) == 1
    assert cc.remove_hook(path) and json.loads(path.read_text(encoding="utf-8")) == mine
