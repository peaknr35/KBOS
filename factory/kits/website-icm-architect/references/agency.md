# Agency umbrella — many clients, one private root, zero cross-leak

For running websites for many clients (an agency, a freelancer, an internal web team). The requirement: **you see every client; no client sees another.** ICM's Umbrella form plus its composition rule delivers exactly that — the privacy is structural, not a setting you can forget to toggle.

## The shape

```
agency/                              PRIVATE — your control room, never handed out
├─ CLAUDE.md                         the only roster of all clients (routes to each)
├─ CONTEXT.md                        how it works + the isolation rule
├─ _index/clients.md                 the private roster: one line per client + status
├─ _templates/client-workspace/      the stamp — a new client is a copy of this
└─ clients/
   ├─ <client-a>/                    a full, self-contained website ICM (any form)
   └─ <client-b>/                    another — knows nothing about client-a
```

Each `clients/<slug>/` is a complete website workspace (Page Library, Feature Umbrella, whatever fits that client) built by Intake/Build mode. It has its own `CLAUDE.md`, brief, factory, and pages/features.

## The isolation rule (the whole point)

1. **The roster lives only at the agency root.** `CLAUDE.md` and `_index/clients.md` are the sole places every client is listed. This root stays on your machine and is never copied into a client folder or handed to anyone.
2. **Each client workspace names only itself.** Nothing inside `clients/<x>/` may mention, link to, or hint at another client — no sibling paths, no shared file that lives inside one client but is used by another.
3. **Truly shared assets are copied, not cross-linked.** Your agency's own boilerplate (a base design system, the page stamp) lives in `_templates/` at the root and is **copied** into a new client — never linked across clients. A copy keeps clients independent; a shared link would tie them together.
4. **Handoff = zip one folder.** To give a client (or a contractor) access, you send `clients/<their-slug>/` alone. They receive a complete, working workspace that reveals nothing about anyone else.

## Onboarding a client
1. Copy `_templates/client-workspace/` → `clients/<new-slug>/`.
2. Run **Intake mode** inside it (paste their transcript/notes) → Build.
3. Add one line to `_index/clients.md`.
4. Never write the new client's name into any other client's folder.

## Audit the isolation (scriptable)
The property is checkable, so check it:
- No file under `clients/<A>/` contains the slug or name of `clients/<B>/`.
- No file under any `clients/<x>/` references `_index/clients.md` or the agency roster.
- The handoff set for a client = exactly the files under its own folder.

A one-liner per client: grep the client folder for every *other* client slug — it must return nothing. Run it before any handoff.

## Status across the portfolio
Your private view scans `_index/clients.md` for lifecycle (`lead → briefed → building → review → shipped`). Each client's own build status lives inside its workspace (`pages/*` or `features/*` frontmatter) — the root never duplicates it, it links down and stops.
