"""Real token counts and the bench (M39): counts fall back to the estimate when the encoding isn't cached (and never
download by themselves), match tiktoken when it is, and `kbos bench` writes its numbers and honest verdicts."""

from __future__ import annotations

import json
import socket
from pathlib import Path

import pytest

from kbos import tokens
from kbos.cli import bench


def test_no_cached_encoding_means_the_estimate_and_no_download(tmp_path, monkeypatch):
    def no_network(*a, **k):
        raise AssertionError("count() must never reach the network")
    monkeypatch.setattr(socket, "create_connection", no_network)
    tokens.configure(tmp_path / "empty-cache")
    assert not tokens.exact()
    assert tokens.count("hello world, how are you") == tokens.estimate("hello world, how are you")
    assert tokens.count("") == 0


def test_a_cached_encoding_gives_exact_counts(tmp_path):
    if not tokens.available():
        pytest.skip("tiktoken isn't installed")
    import tiktoken
    tokens.configure(tmp_path / "cache")
    f = tokens.cache_file()
    shared = Path(__file__).parents[4] / "data" / "cache" / "tiktoken" / f.name   # one you fetched: never download in a test
    if not shared.is_file():
        pytest.skip("no cached o200k encoding on this machine (kbos tokens fetch)")
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_bytes(shared.read_bytes())
    tokens.configure(tmp_path / "cache-reload")
    tokens.configure(tmp_path / "cache")
    assert tokens.exact()
    enc = tiktoken.get_encoding("o200k_base")
    text = "Context Lab measures which context strategy actually works."
    assert tokens.count(text) == len(enc.encode(text))


def test_bench_writes_numbers_and_verdicts(services):
    services.knowledge.ingest_text("Project database", "# DB\n\nWe decided on SQLite for the project database.")
    r = bench.run_bench(services)
    assert r["python"]["clean_split_ms"] >= 0 and set(r["search"]) == set(bench.QUERIES)
    assert any("Python steps per request" in v for v in r["verdicts"])
    saved = list((Path(services.settings.data_dir) / "bench").glob("*.json"))
    assert saved and json.loads(saved[0].read_text(encoding="utf-8"))["verdicts"] == r["verdicts"]


def test_the_verdicts_name_the_real_bottleneck():
    r = {"python": {"clean_split_ms": 1.0, "key_terms_1000_ms": 5.0, "tokens_doc_ms": 0.1, "tokens_exact": True},
         "search": {"q": {"cold_ms": 28000.0, "warm_ms": 1.3}},
         "disk": {"random_read_avg_ms": 10.1, "drive": "USB Seagate Portable", "db_gb": 12.8}, "vector_ms": None}
    v = bench.verdicts(r)
    assert "not the bottleneck" in v[0] and any("Move data/ to an SSD" in x for x in v)
    r["python"]["clean_split_ms"], r["search"]["q"]["cold_ms"] = 900.0, 100.0
    r["disk"] = {"random_read_avg_ms": 0.1, "drive": "NVMe SSD", "db_gb": 1.0}
    assert "worth moving to compiled code" in bench.verdicts(r)[0]
