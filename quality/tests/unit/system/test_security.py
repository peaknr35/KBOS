"""M43: the security crew. Static rules on fixture files, variant hunting, masking, and a probe that stays local."""

import pytest

from kbos.security import audit as A
from kbos.security import probe as P

BAD_PY = '''import subprocess, yaml, pickle
KEY = "FAKEKEY"
def run(cmd):
    subprocess.run(cmd, shell=True)
def load(p):
    return yaml.load(open(p))
def ok(p):
    return yaml.safe_load(open(p))
def find(conn, name):
    return conn.execute(f"SELECT * FROM users WHERE name = '{name}'")
def fine(conn, ids):
    return conn.execute(f"SELECT * FROM users WHERE id IN ({','.join('?' * len(ids))})", ids)
def again(cmd):
    subprocess.run(cmd, shell=True)
def reviewed(cmd):
    subprocess.run(cmd, shell=True)  # kbos: allow shell-true
'''
FAKE_KEY = "sk-" + "ant-api03-" + "abcdefghijklmnopqrstuvwxyz0123456789"     # built at run time: no key-shaped text in the repo


@pytest.fixture
def project(tmp_path):
    (tmp_path / "app.py").write_text(BAD_PY.replace("FAKEKEY", FAKE_KEY), encoding="utf-8")
    (tmp_path / "node_modules").mkdir()
    (tmp_path / "node_modules" / "x.py").write_text("eval(data)\n", encoding="utf-8")
    return tmp_path


def test_rules_find_the_real_problems_and_skip_the_safe_ones(project):
    found = A.scan(project)
    rules = sorted({f.rule for f in found})
    assert rules == ["secret-in-code", "shell-true", "sql-from-fstring", "yaml-unsafe-load"]
    assert [f.line for f in found if f.rule == "shell-true"] == [4, 14]          # the reviewed line 16 is skipped
    assert [f.line for f in found if f.rule == "sql-from-fstring"] == [10]        # IN (?, ?, …) placeholders are fine
    assert not any("node_modules" in f.path for f in found)


def test_secrets_are_masked_everywhere(project, services):
    found = A.scan(project)
    secret = next(f for f in found if f.rule == "secret-in-code")
    assert "abcdefghijklmnop" not in secret.snippet
    d = A.report(services, project, found)
    for name in ("security.md", "security.json"):
        assert "abcdefghijklmnop" not in (d / name).read_text(encoding="utf-8")
    assert A.last_report(services.settings.data_dir)["counts"]["high"] >= 3


def test_variants_find_every_copy_of_a_bug(project):
    seed = next(f for f in A.scan(project) if f.rule == "shell-true" and f.line == 4)
    lines = sorted(v.line for v in A.variants(project, seed))
    assert lines == [14, 16]                    # variant hunting shows reviewed copies too, so you can re-check them


def test_probe_refuses_any_host_but_this_computer():
    for url in ("http://example.com", "http://10.0.0.5:8787", "https://my.tailnet.ts.net"):
        with pytest.raises(P.ProbeError):
            P.local_only(url)
    for url in ("http://127.0.0.1:8787", "http://localhost:8787", "http://[::1]:8787"):
        assert P.local_only(url)


def test_every_kbos_route_requires_a_login_except_the_public_list():
    routes = P.api_routes()
    assert len(routes) > 50
    assert P.static_findings(routes) == []
    open_ = {r["path"] for r in routes if not r["auth"]}
    assert open_ <= P.PUBLIC


def test_a_route_without_auth_is_flagged():
    found = P.static_findings([{"path": "/api/oops", "methods": ["GET"], "module": "routes_x", "auth": False}])
    assert found and found[0].rule == "route-without-auth" and found[0].severity == "high"


def test_variants_use_the_real_line_not_the_masked_one(tmp_path):
    (tmp_path / "a.tsx").write_text("<div dangerouslySetInnerHTML={{ __html: x }} />\n<p dangerouslySetInnerHTML={{ __html: y }} />\n",
                                    encoding="utf-8")
    seed = A.scan(tmp_path)[0]
    assert "dangerouslySetInnerHTML" not in seed.snippet                 # masked in the report …
    assert [v.line for v in A.variants(tmp_path, seed)] == [2]          # … but variants still match on the real shape


def test_short_passwords_are_masked_on_secret_lines():
    assert "S3cr3t!" not in A.mask('auth=("admin", "S3cr3t!")')


def test_env_file_and_single_file_targets(tmp_path):
    f = tmp_path / ".env"
    f.write_text("OPENAI_API_KEY=" + "sk-" + "proj-" + "a" * 40 + "\n", encoding="utf-8")
    assert [x.rule for x in A.scan(f)] == ["secret-in-code"]


def test_probe_never_uses_a_proxy_and_reads_status_codes_carefully(monkeypatch):
    import httpx
    seen = {}

    def handler(request):
        return httpx.Response({"/api/a": 200, "/api/b": 404, "/api/c": 401}.get(request.url.path, 200))
    real = httpx.Client

    def client(*a, **k):
        seen["trust_env"] = k.get("trust_env")
        return real(*a, transport=httpx.MockTransport(handler), **{x: y for x, y in k.items() if x != "transport"})
    monkeypatch.setattr(P.httpx, "Client", client)
    routes = [{"path": p, "methods": ["GET"], "module": "m", "auth": True} for p in ("/api/a", "/api/b", "/api/c")]
    found, _ = P.live_findings("http://127.0.0.1:8787", routes, "tok")
    rules = {f.rule: f for f in found}
    assert seen["trust_env"] is False
    assert rules["open-without-token"].path == "GET /api/a"              # 200 without a token: really open
    assert "/api/b" in rules["inconclusive"].snippet and rules["inconclusive"].severity == "low"


def test_private_folders_are_refused_for_the_mcp_audit():
    from kbos.paths import ROOT
    assert A.private_target(ROOT / "data") and A.private_target(ROOT / "references-private" / "x")
    assert not A.private_target(ROOT / "app")
