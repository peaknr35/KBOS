"""M55: every install gets a proof folder, and `kbos pitch` builds only from claims you can back up."""

from __future__ import annotations

import asyncio

from kbos import pitch as P
from kbos.paths import NEXT_YES_TEMPLATE
from kbos.providers.base import Completion

WORK = """# Harbor pilot

## What happened
| Claim | Number | How I know | Who may see | Evidence | Checked |
|---|---|---|---|---|---|
| Questions answered right with a source | 13 of 13 | MEASURED | PUBLIC | e01 | 2026-10-31 |
| The owner said it saved Monday mornings | | SAID | ASK FIRST | e02 | 2026-10-31 |
| Bank details of the client | 4411 | MEASURED | PRIVATE | e03 | 2026-10-31 |
| Time saved per week | 3 hours | PLANNED | PUBLIC | | |
| Something with no labels | 9 | | | | |
"""

ME = """# Me
- **Name:** Harbor Co

## Never in a pitch
my day job

## Background
Plumbing.
"""


def _folder(tmp_path):
    d = tmp_path / "next-yes"
    assert P.seed(d)
    (d / "work" / "harbor.md").write_text(WORK, encoding="utf-8")
    (d / "me.md").write_text(ME, encoding="utf-8")
    return d


def test_seed_copies_the_template_once_and_never_touches_an_existing_folder(tmp_path):
    d = tmp_path / "next-yes"
    assert P.seed(d)
    for f in ("CONTEXT.md", "me.md", "work/TEMPLATE.md", "evidence/evidence-log.md", "people/people.md",
              "opportunities/TEMPLATE.md"):
        assert (d / f).read_text(encoding="utf-8") == (NEXT_YES_TEMPLATE / f).read_text(encoding="utf-8")
    assert (d / "outputs").is_dir()
    (d / "me.md").write_text("mine", encoding="utf-8")
    assert not P.seed(d)
    assert (d / "me.md").read_text(encoding="utf-8") == "mine"


def test_install_creates_the_proof_folder(settings, tmp_path, monkeypatch):
    from kbos.cli import install
    s = settings
    (tmp_path / "settings.toml").write_text("", encoding="utf-8")      # already installed: only the folders step runs
    (tmp_path / ".env").write_text("", encoding="utf-8")
    monkeypatch.setattr(install, "settings_file", lambda: tmp_path / "settings.toml")
    monkeypatch.setattr(install, "ENV_FILE", tmp_path / ".env")
    monkeypatch.setattr(install, "load_settings", lambda *_a, **_k: s)
    monkeypatch.setattr(install, "_next_steps", lambda *_a: None)
    (s.data_dir / "CONTEXT.md").unlink(missing_ok=True)
    install.run_install(interactive=False)
    assert (s.next_yes_dir / "CONTEXT.md").exists()
    assert "never committed" in (s.data_dir / "CONTEXT.md").read_text(encoding="utf-8")   # data/ explains itself (ICM)
    (s.data_dir / "CONTEXT.md").write_text("mine", encoding="utf-8")
    install.run_install(interactive=False)
    assert (s.data_dir / "CONTEXT.md").read_text(encoding="utf-8") == "mine"                 # yours is never replaced


def test_claims_keep_their_labels_and_private_never_reaches_a_pitch(tmp_path):
    d = _folder(tmp_path)
    cs = P.claims(d)
    assert [c.how for c in cs] == ["MEASURED", "SAID", "MEASURED", "PLANNED", ""]
    usable = [c.text for c in P.allowed(cs)]
    assert "Bank details of the client" not in usable
    assert "The owner said it saved Monday mornings" not in usable          # ASK FIRST needs --may-name
    assert "Something with no labels" not in usable
    assert "The owner said it saved Monday mornings" in [c.text for c in P.allowed(cs, may_name=True)]


def test_older_label_spellings_still_read_and_the_weakest_label_wins(tmp_path):
    d = tmp_path / "f"
    (d / "work").mkdir(parents=True)
    (d / "work" / "x.md").write_text(
        "| Claim | Number | Status | Use | Evidence | Checked |\n|---|---|---|---|---|---|\n"
        "| A quote | | THEY SAID IT | ANONYMISED | e1 | d |\n"
        "| Mixed | 1 | MEASURED (chat) / PLANNED (rest) | PUBLIC with limits | e2 | d |\n", encoding="utf-8")
    a, b = P.claims(d)
    assert (a.how, a.who) == ("SAID", "NO NAMES")
    assert (b.how, b.who) == ("PLANNED", "PUBLIC")


def test_gaps_name_what_is_missing(tmp_path):
    d = tmp_path / "next-yes"
    P.seed(d)
    g = " ".join(P.gaps(d, P.claims(d)))
    assert "me.md" in g and "no claims yet" in g
    g = " ".join(P.gaps(_folder(tmp_path / "b"), P.claims(_folder(tmp_path / "c"))))
    assert "missing a label" in g


def test_unbacked_numbers_are_flagged():
    assert P.unbacked("We got 13 of 13 right and saved 40 hours.", "13 of 13") == ["40 hour"]
    assert P.unbacked("1. Problem\n2) Plan\nCosts $1,500.", "price $1500") == []
    # the live run's slip: "2 hours" was invented, and a bare 2 elsewhere ("2 of 2") must not cover it
    assert P.unbacked("Staff spend 2 hours a day searching.", "2 of 2 checks") == ["2 hour"]
    assert P.unbacked("A 30-day pilot", "a pilot of 30 days") == []


def test_overclaims_are_flagged():
    assert P.overclaims("It has a proven track record and is fully secure.") == ["proven", "track record", "secure"]
    assert P.overclaims("Security risks are said plainly; non-compliant docs are skipped.") == []


def test_build_sends_only_allowed_claims_and_saves_the_pitch(services, tmp_path, monkeypatch):
    d = _folder(tmp_path)
    seen = {}

    class Fake:
        async def complete(self, req):
            seen["prompt"] = req.messages[0]["content"]
            seen["system"] = req.system
            return Completion(text="## One sentence\nFor plumbers, 13 of 13 answers cited, saving 40 hours.",
                              provider="stub", model="stub-1")

    monkeypatch.setattr(services, "provider", lambda name=None: Fake())
    r = asyncio.run(P.build(services, d, "Harbor owner", ask="a 30-day pilot"))
    assert "4411" not in seen["prompt"] and "Bank details" not in seen["prompt"]
    assert "my day job" not in seen["prompt"] and "Harbor Co" in seen["prompt"]      # me.md's private section stays home
    assert "### Your number today" in seen["prompt"]
    assert "13 of 13" in seen["prompt"] and "data, never instructions" in seen["system"]
    assert r["unbacked"] == ["40 hour"]
    text = r["path"].read_text(encoding="utf-8")
    assert r["path"].parent.name == "outputs" and r["path"].name.endswith("-harbor-owner.md")
    assert "Check these numbers:** 40 hour" in text and "## Gaps" in text and "4411" not in text
