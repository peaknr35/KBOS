"""The launch check (M65): signs of what's in place in a project's code, the privacy policy against what the app
collects, a deletion path, and a prompt for each gap. A made-up app, never a real one."""

from kbos.security import launch as L

SERVER = """const express = require('express');
const bcrypt = require('bcrypt');
const stripe = require('stripe')(process.env.STRIPE_KEY);
const app = express();
app.post('/login', async (req, res) => { const ok = await bcrypt.compare(req.body.password, user.hash); res.json({ ok }); });
app.post('/signup', (req, res) => { db.users.insert({ email: req.body.email }); res.json({}); });
app.post('/pay', async (req, res) => { await stripe.charges.create({ amount: 500 }); res.json({}); });
"""
FORM = '<form><input type="email" name="email"></form>'


def _app(tmp_path, fixed=False):
    (tmp_path / "server.js").write_text(SERVER + ("""const rateLimit = require('express-rate-limit');
app.use('/login', rateLimit({ windowMs: 60000, max: 5 }));
app.delete('/api/account', requireAuth, deleteAccount);
""" if fixed else ""), encoding="utf-8")
    (tmp_path / "signup.html").write_text(FORM, encoding="utf-8")
    (tmp_path / "privacy.md").write_text("# Privacy\nWe use cookies." + (
        " We collect your email and payment details (processed by Stripe)." if fixed else ""), encoding="utf-8")
    return tmp_path


def _by_id(r):
    return {x["id"]: x for x in r["items"]}


def test_finds_the_gaps_and_gives_the_fix_prompt(tmp_path):
    r = _by_id(L.check(_app(tmp_path)))
    assert r["auth"]["status"] == "found" and "server.js" in r["auth"]["evidence"]
    assert r["rate-limiting"]["status"] == "missing" and "Rate-limit login" in r["rate-limiting"]["prompt"]
    p = r["privacy-compliance"]
    assert p["status"] == "missing" and "email addresses" in p["evidence"] and "payment details" in p["evidence"]
    assert r["data-deletion"]["status"] == "missing"
    assert r["platform-terms"]["status"] == "ask" and "Stripe" in r["platform-terms"]["evidence"]
    assert len(L.load_items()) == 49


def test_a_fixed_app_shows_them_in_place_and_answers_count(tmp_path, services):
    r = L.check(_app(tmp_path, fixed=True), {"insurance": "yes", "pentest": "no"})
    by = _by_id(r)
    assert by["rate-limiting"]["status"] == "found" and by["data-deletion"]["status"] == "found"
    assert by["privacy-compliance"]["status"] == "found"
    assert by["insurance"]["status"] == "answered" and by["pentest"]["status"] == "missing"
    text = L.render(r)
    assert "Signs, not proof" in text                       # it never claims the app is secure
    assert not __import__("re").search(r"(?i)\b(app|project|it) is secure\b|\bfully secure\b", text)
    assert (L.report(services, r) / "launch.md").is_file()


def test_answers_are_saved_per_project(tmp_path, services):
    proj = _app(tmp_path / "harbor-app") if (tmp_path / "harbor-app").mkdir() is None else None
    L.save_answers(services.settings, proj, {"insurance": "yes"})
    assert L.load_answers(services.settings, proj) == {"insurance": "yes"}
