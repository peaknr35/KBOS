"""Memory: admission policy, provenance, Memory Echo, corrections, recall profiles, briefing."""


def test_explicit_remember_is_accepted(services):
    d = services.memory.remember("Prefer concise reports with primary sources", kind="preference")
    assert d.action == "accept"
    assert services.memory.get(d.memory_id)["sources"][0]["source_type"] == "user"


def test_secrets_are_never_stored(services):
    d = services.memory.remember("my api key is sk-ant-api03-abcdefghijklmnopqrstuvwxyz")
    assert d.action == "reject"
    assert services.memory.list(status=None) == []


def test_observe_keeps_durable_things_and_skips_chatter(services):
    ds = services.memory.observe("Hi there! What's the weather like? I really prefer bullet points over long paragraphs.")
    actions = [(d.action, d.kind) for d in ds]
    assert actions == [("accept", "preference")]


def test_repetition_never_raises_confidence(services):
    """Memory Echo: a repeated claim adds a source, not confidence."""
    first = services.memory.observe("I live in Lisbon with my family.")[0]
    conf = services.memory.get(first.memory_id)["confidence"]
    again = services.memory.observe("I live in Lisbon with my family!", source=("message", "msg_2"))[0]
    assert again.action == "duplicate" and again.memory_id == first.memory_id
    m = services.memory.get(first.memory_id)
    assert m["confidence"] == conf and len(m["sources"]) == 2


def test_implicit_contradiction_is_a_conflict_not_an_overwrite(services):
    a = services.memory.observe("My timezone is Europe/Lisbon.")[0]
    b = services.memory.observe("My timezone is America/New_York now.")[0]
    assert b.action == "conflict"
    assert services.memory.get(a.memory_id)["status"] == "active"  # newest does not automatically win


def test_correction_supersedes_with_lineage_and_wins_recall(services):
    old = services.memory.remember("I prefer long detailed reports", kind="preference")
    new = services.memory.correct(old.memory_id, "I prefer short bullet-point reports")
    assert services.memory.get(old.memory_id)["status"] == "superseded"
    assert [m["id"] for m in services.memory.lineage(new.memory_id)] == [new.memory_id, old.memory_id]
    packet = services.memory.recall("how should I format the report")
    assert "short bullet-point" in packet.text and "long detailed" not in packet.text


def test_forget_removes_from_recall(services):
    d = services.memory.remember("The garage code is pineapple", kind="fact")
    services.memory.forget(d.memory_id)
    assert "pineapple" not in services.memory.recall("garage code").text


def test_act_profile_is_narrow(services):
    services.memory.remember("Always write in British English", kind="preference")
    services.memory.remember("My sister is called Ana", kind="fact")
    services.memory.save_skill("weekly-report", "1. pull metrics 2. write summary", approved=True)
    act = services.memory.recall("write the weekly report", profile="act")
    assert "British English" in act.text and "Ana" not in act.text and "weekly-report" in act.text


def test_recall_respects_budget(services):
    for i in range(30):
        services.memory.remember(f"I prefer option number {i} for project zeta settings", kind="preference")
    p = services.memory.recall("project zeta", budget_tokens=60)
    assert len(p.text) <= 60 * 4


def test_today_briefing_has_threads_and_focus(services):
    services.memory.observe("I need to send the investor update by Friday.")
    b = services.memory.today()
    assert b["open_threads"] and "investor update" in b["suggested_focus"]
