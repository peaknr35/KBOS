"""Context packs (M67): when upstream material would fill more than half a model's window, hand the worker a pack instead
of the whole pile. Five sections in a fixed order:

    Decode header · Task · Needles (verbatim) · Gist (head and tail of each source) · File index (where the full text is)

Half the window is a ceiling, not a target: under it, nothing changes and the worker sees everything as before."""

from __future__ import annotations

from ..tokens import count
from .needles import extract

DEFAULT_WINDOW = 32_000           # tokens, when neither the provider nor [models] context_windows says
SHARE = 0.5                       # the most of a window the pasted material may take


def window_for(settings, provider: str | None, model: str = "") -> int:
    """`[models] context_windows` ("provider/model" or "provider"), then `[providers.x] context_window`, then 32k."""
    provider = provider or settings.models.default
    table = settings.models.context_windows or {}
    for key in (f"{provider}/{model}" if model else "", provider):
        if key and table.get(key):
            return int(table[key])
    cfg = settings.providers.get(provider)
    return int(cfg.context_window) if cfg and cfg.context_window else DEFAULT_WINDOW


def needs_pack(settings, provider: str | None, model: str, text: str) -> bool:
    return count(text) > window_for(settings, provider, model) * SHARE


def _gist(body: str, chars: int) -> str:
    body = " ".join((body or "").split())
    if len(body) <= chars:
        return body
    half = max(chars // 2 - 3, 20)
    return body[:half] + " … " + body[-half:]


def build(task: str, sources: list[dict], budget_tokens: int) -> str:
    """`sources`: [{id, title, location, body}]. Needles come from every body before anything is cut; the gist shrinks
    until the pack fits `budget_tokens` (needles and the index never shrink)."""
    needles = []
    for s in sources:
        needles += [f"[{s['id']}] {n}" for n in extract(s.get("body") or "", cap=8)]
    index = [f"- [{s['id']}] {s.get('title') or ''} — {s.get('location') or '(no location)'}" for s in sources]
    header = ("## Decode header\nThis is a context pack, not the full material: the upstream sources were longer than this "
              "step's share of the model's window. Needles are copied word for word; the gist is cut from each source's "
              f"start and end. Cite sources by their [id]. {len(sources)} source(s), full text at the File index locations.")
    chars = 1200
    while True:
        gist = [f"[{s['id']}] {s.get('title') or ''}: {_gist(s.get('body') or '', chars)}" for s in sources]
        text = "\n\n".join([header, "## Task\n" + task.strip(),
                            "## Needles (verbatim)\n" + ("\n".join(needles) or "(none found)"),
                            "## Gist\n" + "\n".join(gist), "## File index\n" + "\n".join(index)])
        if count(text) <= budget_tokens or chars <= 120:
            return text
        chars = int(chars * 0.6)


def from_evidence(items: list[dict]) -> list[dict]:
    """Evidence items (`[S#] title (date) location` + passage) as pack sources."""
    return [{"id": i["id"], "title": i.get("title", ""), "location": i.get("location", ""), "body": i.get("passage", "")}
            for i in items]


def fit(ctx, task: str, items: list[dict], render) -> tuple[str, bool]:
    """The evidence block for a prompt: `render(items)` when it fits in half the window, otherwise a pack. Marks the
    context so the manifest records `pack_applied`."""
    full = render(items)
    settings = ctx.svc.settings
    provider, model = getattr(ctx, "provider_name", None), getattr(ctx, "model", "")
    if not items or not needs_pack(settings, provider, model, task + full):
        return full, False
    budget = int(window_for(settings, provider, model) * SHARE) - count(task)
    ctx.pack_applied = True
    return build("(see the task above)", from_evidence(items), max(budget, 500)), True
