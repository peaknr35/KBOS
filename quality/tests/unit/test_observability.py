"""M23: request ids (a trace), the JSON log file, /metrics, opt-in prompt capture, rate limits and the eval gate."""

from __future__ import annotations

import json
import logging

from fastapi.testclient import TestClient

from kbos.api.app import create_app
from kbos.api.ratelimit import Limiter
from kbos.evals.runner import gate
from kbos.observability import capture_prompt, prune_prompts
from kbos.services import Services
from tests.conftest import make_settings


def _client(tmp_path, monkeypatch, token="owner-token-123456", **ov):
    if token:
        monkeypatch.setenv("KBOS_API_TOKEN", token)
    svc = Services(make_settings(tmp_path, **ov), db_path=tmp_path / "k.sqlite")
    return TestClient(create_app(svc)), svc


def test_request_id_on_response_and_in_usage_event_and_log(tmp_path, monkeypatch):
    c, svc = _client(tmp_path, monkeypatch, token=None)
    svc.knowledge.ingest_text("Atlas", "# Atlas\n\nWe chose Postgres 16 for the Atlas ledger.")
    r = c.post("/api/chat", json={"message": "Which database for the Atlas ledger?"}, headers={"X-Request-ID": "trace-abc"})
    assert r.status_code == 200 and r.headers["X-Request-ID"] == "trace-abc"
    data = [json.loads(d) for (d,) in svc.db.conn.execute("SELECT data FROM events WHERE type='usage'")]
    assert any(d.get("request_id") == "trace-abc" for d in data)
    assert c.get("/healthz").headers["X-Request-ID"]      # generated when the caller sent none
    logging.getLogger("kbos.test").warning("traced line")
    for h in logging.getLogger().handlers:
        h.flush()
    log = svc.settings.data_dir / "logs" / "kbos.log"
    text = log.read_text(encoding="utf-8")
    assert '"level": "WARNING"' in text and '"request_id": "trace-abc"' in text and "POST /api/chat 200" in text


def test_metrics_owner_only(tmp_path, monkeypatch):
    c, _ = _client(tmp_path, monkeypatch)
    assert c.get("/metrics").status_code == 401
    assert c.get("/metrics", headers={"Authorization": "Bearer some-board-token"}).status_code == 401
    r = c.get("/metrics", headers={"Authorization": "Bearer owner-token-123456"})
    assert r.status_code == 200
    for name in ("kbos_requests", "kbos_request_latency_p95_ms", "kbos_tasks", "kbos_answer_cache_hit_rate", "kbos_router_cheap_share"):
        assert name in r.text


def test_rate_limit_429_with_retry_after_and_health_exempt(tmp_path, monkeypatch):
    c, _ = _client(tmp_path, monkeypatch, token=None, server={"rate_per_min": 3})
    codes = [c.get("/api/config").status_code for _ in range(5)]
    assert codes[:3] == [200, 200, 200] and codes[-1] == 429
    r = c.get("/api/config")
    assert r.status_code == 429 and int(r.headers["Retry-After"]) >= 1
    assert all(c.get("/healthz").status_code == 200 for _ in range(5))


def test_limiter_heavy_bucket():
    lim = Limiter(per_min=100, heavy_per_min=2)
    waits = [lim.check("t:x", "/api/chat", "POST") for _ in range(3)]
    assert waits[:2] == [0.0, 0.0] and waits[2] > 0
    assert lim.check("t:x", "/api/config", "GET") == 0.0  # light routes keep working
    assert lim.check("t:y", "/api/chat", "POST") == 0.0   # per caller


def test_prompt_capture_opt_in_and_pruned(tmp_path):
    s = make_settings(tmp_path)
    assert capture_prompt(s, "chat", "c1", "sys", [{"role": "user", "content": "hi"}]) is None   # off by default
    s.observability.keep_prompts_days = 7
    name = capture_prompt(s, "chat", "c1", "key sk-ant-api03-AAAAAAAAAAAAAAAA", [{"role": "user", "content": "hi"}])
    saved = json.loads((s.data_dir / "prompts" / name).read_text(encoding="utf-8"))
    assert "AAAAAAAA" not in saved["system"] and saved["messages"][0]["content"] == "hi"
    s.observability.keep_prompts_days = 0
    assert prune_prompts(s) == 1


def test_gate_fails_on_failure_and_regression():
    rep = {"results": [{"case_id": "a", "passed": True}, {"case_id": "b", "passed": False}]}
    base = {"id": "eval_1", "results": [{"case_id": "a", "passed": True}, {"case_id": "b", "passed": True}]}
    problems = gate(rep, base)
    assert "b fails" in problems and any("b regressed" in p for p in problems)
    assert gate({"results": [{"case_id": "a", "passed": True}]}, base) == []
