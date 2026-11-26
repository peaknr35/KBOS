"""M54 safety nets: the mistake log turns repeats into rules; the code review fails closed; client data only reaches a
local model; more keys are masked and login mail is never stored."""

from __future__ import annotations

import asyncio
import subprocess

import pytest
import yaml

from kbos.config import ProviderCfg
from kbos.logging_setup import looks_like_key, looks_secret, redact
from kbos.memory.procedural import failures as F
from kbos.memory.procedural import lessons as L
from kbos.review import core


# ---------------- borrowed safety rules ----------------

@pytest.mark.parametrize("secret", [
    "AKIAIOSFODNN7EXAMPLE",
    "ghp_" + "a" * 36,
    "github_pat_" + "A1b2" * 10,
    "xoxb-1234567890-abcdefghij",
    "ya29." + "a0" * 15,
    "hf_" + "Ab3" * 12,
    "eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiIxMjM0NTY3ODkwIn0.dozjgNryP4J3jVmNHl0w5N",
    "postgres://admin:hunter2pass@db.example.com/app",
    "my password is Tr0ub4dor99",
    "-----BEGIN RSA " + "PRIVATE KEY-----\nMIIEow\n-----END RSA " + "PRIVATE KEY-----",
])
def test_more_key_shapes_are_masked(secret):
    assert looks_secret(secret)
    out = redact(f"note: {secret} end")
    assert "[REDACTED]" in out and "end" in out


@pytest.mark.parametrize("plain", [
    "the token is expired", "budget_tokens = 300000", 'api_key_env = "ANTHROPIC_API_KEY"',
    "We picked Postgres for the ledger.", "token = secret(settings.server.api_token_env)",
])
def test_ordinary_text_and_code_are_not_keys(plain):
    assert not looks_like_key(plain)


def test_the_url_password_rule_keeps_the_user_and_host():
    assert redact("postgres://admin:hunter2pass@db.example.com/app") == "postgres://admin:[REDACTED]@db.example.com/app"


def test_login_mail_is_never_stored_and_titles_are_masked(services):
    k = services.knowledge
    r = k.ingest_text("Your verification code", "Your code is 482913. It expires in 10 minutes.", source="gmail")
    assert r["result"] == "skipped_sensitive" and r["document_id"] is None
    assert services.db.conn.execute("SELECT COUNT(*) FROM documents").fetchone()[0] == 0
    ok = k.ingest_text("Quote from Northwind", "Here is the revised quote.", source="gmail")
    assert ok["result"] == "added"                                             # ordinary mail is kept
    note = k.ingest_text("Your verification code", "A note about how codes work.", source="note")
    assert note["result"] == "added"                                           # only mail is filtered
    k.ingest_text("key ghp_" + "a" * 36, "body", source="note")
    titles = [t for (t,) in services.db.conn.execute("SELECT title FROM documents")]
    assert not any("ghp_" in t for t in titles)


# ---------------- the mistake log ----------------

def test_record_masks_and_a_repeat_is_counted(services):
    conn = services.db.conn
    a = F.record(conn, "Draft the Harbor invoice email", "Quoted net-30, mailed jane@harbor.example",
                 "Harbor terms are net-15", agent="role:writer", category="wrong-fact", fix="Read terms from the contract")
    assert a["seen"] == 1
    row = conn.execute("SELECT did FROM failures WHERE id=?", (a["id"],)).fetchone()[0]
    assert "jane@harbor.example" not in row
    b = F.record(conn, "Draft the Harbor reminder", "Said net-30 again", "Harbor terms are net-15",
                 agent="role:writer", category="wrong-fact")
    assert b["key"] == a["key"] and b["seen"] == 2
    with pytest.raises(F.FailureError):
        F.record(conn, "x", "y", "z", category="made-up")
    with pytest.raises(F.FailureError):
        F.record(conn, "x", "y", "z", severity=9)


def test_promote_turns_repeats_and_severe_one_offs_into_rules(services, tmp_path):
    conn = services.db.conn
    for task in ("Draft the Harbor invoice email", "Draft the Harbor reminder"):
        F.record(conn, task, "Quoted net-30", "Harbor terms are net-15", agent="role:writer", category="wrong-fact",
                 fix="Read payment terms from the contract, not memory")
    F.record(conn, "Clean up the shared drive", "Deleted the 2025 folder", "Never delete without asking", severity=4,
             category="unsafe-action", agent="role:coder")
    F.record(conn, "Summarize the call", "Missed one action item", "List every action item", severity=2, category="incomplete")
    F.record(conn, "speak up about a pattern", "a weak theme", "", severity=1, key="proactive|pattern")
    F.record(conn, "speak up about a pattern", "another weak theme", "", severity=1, key="proactive|pattern")
    made = F.promote(services, tmp_path / "rules")
    assert [m["rule_id"] for m in made] == ["R-001", "R-002"]                  # severe first; one-off sev 2 and cosmetic stay
    severe, repeat = made
    assert severe["severity"] == 4 and repeat["seen"] == 2
    lesson = L.get(conn, repeat["lesson_id"])
    assert lesson["status"] == "proposed" and lesson["source"] == "failures" and "contract" in lesson["text"]
    assert lesson["scope"] == "role:writer" and lesson["test"]
    case = yaml.safe_load((tmp_path / "rules" / "R-002.yaml").read_text(encoding="utf-8"))
    assert case["ready"] is False and case["input"]["message"].startswith("Draft the Harbor")
    assert F.promote(services, tmp_path / "rules") == []                       # never promoted twice
    assert {f["rule_id"] for f in F.listing(conn) if f["category"] == "wrong-fact"} == {"R-002"}


def test_a_ready_rule_case_joins_the_evals(tmp_path):
    from kbos.evals.runner import load_cases
    (tmp_path / "R-001.yaml").write_text(yaml.safe_dump({"id": "rule-r-001", "ready": False, "input": {}}), encoding="utf-8")
    (tmp_path / "R-002.yaml").write_text(yaml.safe_dump({"id": "rule-r-002", "ready": True, "input": {}}), encoding="utf-8")
    ids = [c["id"] for c in load_cases(rules_dir=tmp_path)]
    assert "rule-r-002" in ids and "rule-r-001" not in ids


async def _drained_run(tmp_path):
    from kbos.runtime import scheduler, teams
    from tests.unit.runtime.test_lessons import _drain
    from tests.unit.runtime.test_teams import TEAM, _svc
    svc = _svc(tmp_path, team=TEAM)
    run = teams.launch(svc, "mini", {"topic": "plumbers"})
    await _drain(svc, run["id"])
    assert scheduler.get_run(svc, run["id"])["status"] == "done"
    return svc, run


async def test_a_revise_is_logged_by_itself(tmp_path):
    from kbos.runtime import scheduler
    svc, run = await _drained_run(tmp_path)
    scheduler.revise_run(svc, run["id"], "Put the price in the first paragraph.")
    rows = F.listing(svc.db.conn)
    assert len(rows) == 1 and rows[0]["should"] == "Put the price in the first paragraph."
    assert rows[0]["ref"] == f"run:{run['id']}" and rows[0]["agent"] == "team:mini"


def test_a_corrected_answer_is_logged(services):
    from kbos.memory.episodic.feedback import give
    from tests.unit.memory.test_episodes import _answer
    give(services, _answer(services, "what do callouts cost?"), "bad", correction="Callouts cost 180 dollars")
    rows = F.listing(services.db.conn)
    assert len(rows) == 1 and rows[0]["should"] == "Callouts cost 180 dollars" and rows[0]["agent"] == "role:chat"


def test_a_rejected_claim_is_logged_once(services):
    from kbos.memory.semantic import claims
    m = services.memory
    m.remember("The ledger service stores invoices in Postgres", kind="fact")
    m.remember("Invoices for the ledger service live in Postgres tables", kind="fact", source=("run", "run_3"))
    m.build_claims()
    c = claims.list_claims(services.db.conn)[0]
    claims.set_status(services.db.conn, c["id"], "rejected")
    claims.set_status(services.db.conn, c["id"], "rejected")
    assert [f["ref"] for f in F.listing(services.db.conn)] == [f"claim:{c['id']}"]


# ---------------- code review ----------------

GOOD = '{"findings":[{"severity":"warning","category":"edge-case","file":"a.py","line":3,"title":"t","why_it_breaks":"w","fix":"f","confidence":"medium","touches_sensitive":false}],"reviewed_files":["a.py"],"not_reviewed":[]}'


def test_parse_is_strict():
    assert core.parse(GOOD)["findings"][0]["severity"] == "warning"
    assert core.parse("```json\n" + GOOD + "\n```")["findings"]
    for bad in ("looks fine to me!", '{"no": "findings"}', '{"findings":[{"severity":"meh"}]}', ""):
        with pytest.raises(core.ReviewBlocked):
            core.parse(bad)


def test_verdict_blocks_on_critical_unreviewed_and_secrets_never_on_warnings():
    ok = core.parse(GOOD)
    assert core.verdict(ok) == []
    crit = core.parse(GOOD.replace('"warning"', '"critical"'))
    assert "1 critical finding" in core.verdict(crit)[0]
    unread = core.parse(GOOD.replace('"not_reviewed":[]', '"not_reviewed":["big.py: too long"]'))
    assert "didn't read" in core.verdict(unread)[0]
    assert "key or password" in core.verdict(ok, ["config.py"])[0]


def test_secrets_in_added_lines_only():
    diff = ("+++ b/app/x.py\n+API = 'AKIAIOSFODNN7EXAMPLE'\n-old = 'AKIAIOSFODNN7EXAMPL2'\n"
            "+++ b/app/y.py\n+token = secret('X')\n+example = 'AKIAIOSFODNN7EXAMPL3'  # not-a-secret\n")
    assert core.secrets_added(diff) == ["app/x.py"]


def test_sensitive_paths_and_the_pr_checklist():
    hits = core.sensitive(["app/src/kbos/budget.py", "app/src/kbos/storage/migrations/0031_failures.sql",
                           "docs/concepts/voice.md", "app/web/src/screens/Board.tsx"])
    assert hits == ["app/src/kbos/budget.py", "app/src/kbos/storage/migrations/0031_failures.sql"]
    body = "\n".join(f"- [x] {c}" for c in core.CHECKLIST)
    assert core.signed(body) == [] and len(core.signed(body.replace("[x]", "[ ]", 1))) == 1


def _repo(tmp_path):
    def g(*a):
        subprocess.run(["git", "-c", "safe.directory=*", *a], cwd=tmp_path, check=True, capture_output=True)
    g("init", "-q")
    g("config", "user.email", "t@example.com")
    g("config", "user.name", "t")
    (tmp_path / "app.py").write_text("x = 1\n", encoding="utf-8")
    g("add", ".")
    g("commit", "-qm", "init")
    return g


def test_review_fails_closed_when_the_reviewer_cannot_run(services, tmp_path, monkeypatch):
    from kbos.review import run as R
    _repo(tmp_path)
    monkeypatch.chdir(tmp_path)
    (tmp_path / "app.py").write_text("x = 1\nq = f\"SELECT * FROM t WHERE id={uid}\"\n", encoding="utf-8")
    services.settings.review.provider = "ollama"                               # no Ollama in tests: unreachable
    r = R.review(services)
    assert r["files"] == ["app.py"] and r["blocks"] and "couldn't run" in r["blocks"][0]

    async def says(svc, diff, *_):
        return core.parse(GOOD.replace('"warning"', '"critical"'))
    monkeypatch.setattr(R, "ask", says)
    assert "critical" in R.review(services)["blocks"][0]

    async def fine(svc, diff, *_):
        return core.parse(GOOD)
    monkeypatch.setattr(R, "ask", fine)
    assert R.review(services)["blocks"] == []
    services.settings.review.max_diff_chars = 10
    assert "split it" in R.review(services)["blocks"][0]


def test_a_sensitive_push_needs_a_sign_off_for_that_commit(services, tmp_path, monkeypatch):
    from kbos.review import run as R
    g = _repo(tmp_path)
    monkeypatch.chdir(tmp_path)
    (tmp_path / "budget.py").write_text("CAP = 5\n", encoding="utf-8")
    g("add", ".")
    g("commit", "-qm", "cap")

    async def fine(svc, diff, *_):
        return core.parse(GOOD)
    monkeypatch.setattr(R, "ask", fine)
    r = R.review(services, push=True)
    assert r["sensitive"] == ["budget.py"] and any("sign-off" in b for b in r["blocks"])
    R.sign(R.head())
    assert R.review(services, push=True)["blocks"] == []
    hook = R.install_hook("kbos")
    assert "review --push" in hook.read_text(encoding="utf-8")


# ---------------- data classes and the hard cap ----------------

def _cloud_svc(tmp_path, **privacy):
    from kbos.services import Services
    from tests.conftest import make_settings
    s = make_settings(tmp_path, privacy={"level": "hybrid", **privacy})
    s.providers["cloudstub"] = ProviderCfg(kind="stub", model="stub-1", local=False)
    s.models.default = "cloudstub"
    s.providers.pop("ollama")                       # no real local model here: the local fallback is the stub
    return Services(s, db_path=tmp_path / "k.sqlite")


def _ask(svc, q):
    from kbos.knowledge.answer import answer_stream

    async def go():
        return [ev async for ev in answer_stream(svc, q)]
    return asyncio.run(go())


def test_provider_allowed_by_kind_of_data(settings):
    assert settings.provider_allowed("openai") and settings.provider_allowed("openai", "public")
    assert not settings.provider_allowed("openai", "client") and not settings.provider_allowed("openai", "restricted")
    assert settings.provider_allowed("ollama", "client") and settings.provider_allowed("stub", "restricted")


def test_client_data_is_answered_locally(tmp_path):
    svc = _cloud_svc(tmp_path, client_projects=["harbor"])
    svc.knowledge.ingest_text("Harbor pricing", "# Harbor pricing\n\nHarbor pays 120 dollars per hour.", project="harbor")
    events = _ask(svc, "What does Harbor pay per hour?")
    notes = [e["message"] for e in events if e["type"] == "status"]
    assert any("Answered locally with stub" in n and "client data" in n for n in notes)
    assert events[-1]["type"] == "done" and events[-1]["usage"]["provider"] == "stub"


def test_own_notes_still_go_to_the_cloud_model(tmp_path):
    svc = _cloud_svc(tmp_path, client_projects=["harbor"])
    svc.knowledge.ingest_text("Atlas", "# Atlas\n\nWe picked Postgres for the ledger.", project="atlas")
    done = _ask(svc, "What did we pick for the Atlas ledger?")[-1]
    assert done["usage"]["provider"] == "cloudstub"


def test_an_opted_in_client_may_use_the_cloud(tmp_path):
    svc = _cloud_svc(tmp_path, client_projects=["harbor"], cloud_ok_clients=["Harbor"])
    svc.knowledge.ingest_text("Harbor pricing", "# Harbor pricing\n\nHarbor pays 120 dollars per hour.", project="harbor")
    assert _ask(svc, "What does Harbor pay per hour?")[-1]["usage"]["provider"] == "cloudstub"


def test_client_data_with_no_local_model_is_refused(tmp_path):
    svc = _cloud_svc(tmp_path, client_projects=["harbor"])
    svc.settings.providers.pop("stub")
    svc.knowledge.ingest_text("Harbor pricing", "# Harbor pricing\n\nHarbor pays 120 dollars per hour.", project="harbor")
    events = _ask(svc, "What does Harbor pay per hour?")
    assert events[-1]["type"] == "error" and "Not sent" in events[-1]["message"]


def test_a_client_memory_counts_as_client_data(tmp_path):
    from kbos.privacy import data_class
    svc = _cloud_svc(tmp_path)
    mid = svc.memory.remember("Harbor wants weekly reports", kind="fact").memory_id
    svc.db.conn.execute("UPDATE memories SET scope='client:harbor' WHERE id=?", (mid,))
    assert data_class(svc, [], [mid]) == ("client", {"harbor"})
    assert data_class(svc, [], []) == ("internal", set())


def test_the_hard_cap_moves_chat_to_local(tmp_path, monkeypatch):
    from kbos import budget
    svc = _cloud_svc(tmp_path)
    svc.settings.budget.hard_daily_usd = 1.0
    monkeypatch.setattr(budget, "status", lambda s: {"cost_usd": 1.5, "tokens": 0, "over": None})
    svc.knowledge.ingest_text("Atlas", "# Atlas\n\nWe picked Postgres for the ledger.")
    events = _ask(svc, "What did we pick for the Atlas ledger?")
    assert any("hard daily cap" in e.get("message", "") for e in events if e["type"] == "status")
    assert events[-1]["usage"]["provider"] == "stub"
