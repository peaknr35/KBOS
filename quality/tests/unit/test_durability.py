"""Durability (after Validryn): atomic rewrites survive a crash, a shell timeout stops the whole process tree, and the
API token never travels in a URL (signed links: one path, once, until they expire)."""

from __future__ import annotations

import sys
import time

import pytest
from fastapi.testclient import TestClient

from kbos.api import auth
from kbos.api.app import create_app
from kbos.computer.actions import run_tree
from kbos.services import Services
from kbos.storage.atomic import atomic_write_text
from tests.conftest import make_settings


def test_atomic_write_keeps_the_old_file_on_a_crash(tmp_path, monkeypatch):
    f = tmp_path / "settings.toml"
    atomic_write_text(f, "a = 1\n")
    import os

    def boom(*a, **k):
        raise OSError("disk full")
    monkeypatch.setattr(os, "replace", boom)
    with pytest.raises(OSError):
        atomic_write_text(f, "a = 2\n" * 1000)
    assert f.read_text() == "a = 1\n"                                   # never half a file
    assert [p.name for p in tmp_path.iterdir()] == ["settings.toml"]    # and no temp file left behind


def test_a_timeout_stops_the_child_processes_too(tmp_path):
    marker = tmp_path / "grandchild-ran"
    child = (f"import subprocess, sys; subprocess.Popen([sys.executable, '-c', "
             f"\"import time; time.sleep(4); open('{marker.as_posix()}', 'w').write('x')\"]); time.sleep(30)")
    start = time.time()
    code, out, err, timed_out = run_tree([sys.executable, "-c", f"import time\n{child}"], tmp_path, timeout=1.5, cap=1000)
    assert timed_out and time.time() - start < 20
    time.sleep(5)                                                       # the grandchild would have written by now
    assert not marker.exists()


def test_output_is_capped(tmp_path):
    code, out, err, timed_out = run_tree([sys.executable, "-c", "print('x' * 100000)"], tmp_path, timeout=20, cap=500)
    assert code == 0 and not timed_out and len(out) == 500


def test_the_token_never_works_in_a_url_but_a_signed_link_does_once(tmp_path, monkeypatch):
    monkeypatch.setenv("KBOS_API_TOKEN", "owner-secret")
    svc = Services(make_settings(tmp_path), db_path=tmp_path / "k.sqlite")
    c = TestClient(create_app(svc))
    owner = {"Authorization": "Bearer owner-secret"}
    assert c.get("/api/config?token=owner-secret").status_code == 401
    link = c.post("/api/link", json={"path": "/api/config"}, headers=owner).json()["url"]
    assert "owner-secret" not in link and "sig=" in link
    assert c.get(link).status_code == 200
    assert c.get(link).status_code == 401                               # once
    other = link.replace("/api/config", "/api/runs")
    assert c.get(other).status_code == 401                              # its own path only
    expired = auth.sign_link("owner-secret", "/api/config", ttl=-1)
    assert c.get(expired).status_code == 401
    assert c.post("/api/link", json={"path": "/etc/passwd"}, headers=owner).status_code == 400
    assert c.post("/api/link", json={"path": "/api/config"}).status_code == 401   # signing needs the token itself
