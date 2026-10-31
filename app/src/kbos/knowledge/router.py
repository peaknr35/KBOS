"""Model router: easy questions go to a cheap model, everything else to the default (the big one).

"Easy" is decided in code, from facts KBOS already has: the evidence is strong (your notes clearly contain the answer),
it's a fresh question (no conversation to follow), it's short, and it doesn't ask for reasoning (why / compare / plan /
design / should …). Jev's intent, when it's on, can only make a question harder, never easier. An explicit provider or
model on the request always wins. Research runs never use the router (their roles pick their own models)."""

from __future__ import annotations

import re
from dataclasses import dataclass

REASONING = re.compile(r"\b(why|how come|compare|comparison|versus|vs\.?|plan|planning|design|should|analy[sz]e|analysis|evaluate|"
                       r"trade-?offs?|pros and cons|strategy|recommend|decide|explain how|step[- ]by[- ]step|summari[sz]e|"
                       r"write|draft|improve|review)\b", re.I)
MAX_EASY_CHARS = 200


@dataclass
class Route:
    provider: str | None          # None = the default provider
    model: str
    reason: str
    cheap: bool


def route(settings, question: str, *, evidence_strong: bool, has_history: bool, explicit: bool,
          intent: str | None = None) -> Route:
    cfg = settings.models
    default = Route(None, "", "default model", False)
    if cfg.router != "auto" or not cfg.cheap or "/" not in cfg.cheap:
        return default
    if explicit:
        return Route(None, "", "you picked the model", False)
    why = ("a follow-up in a conversation" if has_history else "your notes don't clearly answer it" if not evidence_strong
           else "a long question" if len(question) > MAX_EASY_CHARS else "it asks for reasoning" if REASONING.search(question)
           else f"the judge sees '{intent}'" if intent in ("deep_research", "web") else "")
    if why:
        return Route(None, "", f"big model: {why}", False)
    prov, _, model = cfg.cheap.partition("/")
    return Route(prov, model, "cheap model: a short factual question your notes answer", True)
