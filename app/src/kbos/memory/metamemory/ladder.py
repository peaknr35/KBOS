"""The trust ladder (M57): how much memory may decide on its own, earned from your own reviews.

    gated   everything memory picks up from chat waits for you
    review  new things that contradict nothing are kept; anything that would replace or contradict waits
    auto    everything is kept or flagged on its own; only your explicit word replaces what you wrote or approved

KBOS only *suggests* moving up, from your record of reviewing what it proposed (the memory-gate decisions in
lab/judgments: approved = right, thrown away = wrong): 20 reviews at 90 % or more, or 50 at 95 %. Only you change the
level (`[memory] trust_level` in settings.toml). `auto_accept` from older settings still reads as auto / gated.
"""

from __future__ import annotations

LEVELS = ("gated", "review", "auto")
STEPS = ((20, 0.90), (50, 0.95))        # (reviews, approval rate) that earn a suggestion to move one level up


def level(memory_cfg) -> str:
    lv = (getattr(memory_cfg, "trust_level", "") or "").strip().lower()
    if lv in LEVELS:
        return lv
    return "auto" if getattr(memory_cfg, "auto_accept", True) else "gated"


def record(conn) -> dict:
    """Your review record of what the memory gate proposed or kept: right / wrong counts and the rate."""
    try:
        right, wrong = conn.execute(
            "SELECT SUM(outcome='right'), SUM(outcome='wrong') FROM judgments WHERE task='memory_gate' AND outcome IS NOT NULL").fetchone()
    except Exception:  # noqa: BLE001 - before migration 0027
        right = wrong = 0
    right, wrong = int(right or 0), int(wrong or 0)
    n = right + wrong
    return {"reviewed": n, "approved": right, "rejected": wrong, "rate": round(right / n, 3) if n else None}


def suggestion(current: str, rec: dict) -> str:
    """One line: where you are, and whether your record earns a step up. Never changes anything."""
    if current == "auto":
        return f"level: auto. {rec['approved']} of {rec['reviewed']} reviewed were right."
    nxt = LEVELS[LEVELS.index(current) + 1]
    for need, rate in STEPS:
        if rec["reviewed"] >= need and (rec["rate"] or 0) >= rate:
            return (f"level: {current}. You approved {rec['approved']} of {rec['reviewed']} ({rec['rate']:.0%}): you could move "
                    f"to '{nxt}' ([memory] trust_level = \"{nxt}\" in settings.toml). Your call.")
    need, rate = STEPS[0]
    return (f"level: {current}. {rec['reviewed']} reviewed so far"
            + (f", {rec['rate']:.0%} approved" if rec["rate"] is not None else "")
            + f"; '{nxt}' is suggested after {need} reviews at {rate:.0%} or more.")
