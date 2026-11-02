"""Counterfactual memories (M67): every council option that lost becomes a labelled note, so the roads not taken can
still teach. Written from the council's own record, with no model call and nothing built.

A counterfactual is never a fact about you or your work: line one says so, recall labels it `[note, COUNTERFACTUAL]`,
it never replaces or disputes a memory, never feeds claims, and stays out of the session brief and nudges. Its source is
the council artifact, at low trust."""

from __future__ import annotations

SUBJECT = "counterfactual"
BANNER = "SYNTHETIC COUNTERFACTUAL // this option was never shipped"
DONT = "don't"


def _scores(cards: dict[str, dict], option: str) -> list[tuple[str, float]]:
    out = []
    for seat, card in cards.items():
        try:
            out.append((seat, float((card.get("option_scores") or {}).get(option, 0))))
        except (TypeError, ValueError):
            continue
    return sorted(out, key=lambda x: -x[1])


def _why(card: dict) -> str:
    """A seat's reasons: `why` is a list of strings or {text, quote} items (council cards), or plain text."""
    why = card.get("why")
    parts = why if isinstance(why, list) else [why] if why else []
    text = "; ".join(str(p.get("text") or p.get("point") or "") if isinstance(p, dict) else str(p) for p in parts).strip("; ")
    return (text or str(card.get("call") or ""))[:400]


def note(question: str, option: str, verdict: dict, cards: dict[str, dict]) -> str:
    """The six sections for one losing option, from what the seats actually wrote."""
    scores = _scores(cards, option)
    fans = [(s, v) for s, v in scores if v >= 6]
    top = cards.get(fans[0][0], {}) if fans else {}
    cruxes = [c.get("crux", "") for c in verdict.get("cruxes") or [] if option.lower()[:40] in str(c.get("crux", "")).lower()]
    flips = [c["change_mind"] for c in cards.values() if c.get("change_mind")][:3]
    won = verdict.get("recommended", "")
    lines = [
        BANNER,
        f"Option: {option}",
        f"Decision: {question[:200]}",
        "## What surprised",
        "; ".join(cruxes) or (f"{len(fans)} seat(s) still rated it 6+: " + ", ".join(f"{s} {v:g}" for s, v in fans[:3])
                              if fans else "No seat rated it 6 or more."),
        "## Technique emerged",
        _why(top) or "(no seat argued for it in detail)",
        "## Transfers to",
        f"Decisions like: {question[:160]}",
        "## Kill verdict",
        f"Lost to \"{won}\": {verdict.get('option_scores', {}).get(option, '?')} vs {verdict.get('score', '?')}/10. "
        f"Math: {str((verdict.get('math') or {}).get(option, ''))[:200]}",
        "## Build shape",
        "Never built: council only.",
        "## Open questions",
        "; ".join(flips) or "(none recorded)",
    ]
    return "\n".join(lines)


def distil(svc, question: str, verdict: dict, cards: dict[str, dict], art_id: str, scope: str = "global") -> list[str]:
    """One note per losing option (not the winner, not "Don't do it"). Returns the memory ids written."""
    won = verdict.get("recommended", "")
    ids = []
    for option in verdict.get("options") or []:
        if option == won or option.lower().startswith(DONT):
            continue
        d = svc.memory.add_counterfactual(note(question, option, verdict, cards), source_id=art_id, scope=scope)
        if d:
            ids.append(d)
    return ids
