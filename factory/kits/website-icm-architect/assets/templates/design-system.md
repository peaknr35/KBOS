# Design system — the look, written once

Factory. Every feature builds from this; no feature invents its own colors or components. Change something here and every feature inherits it. This folder usually splits into `brand.md`, `tokens.md`, `components.md`, `voice.md` — inline below for a small site, split for a real one.

## Brand
- **Name:** {site name}
- **Positioning:** {one line — what it is and why it's different}
- **Personality:** {3–5 adjectives}
- **Imagery / logo direction:** {notes}

## Tokens — the single home for every color and size

**Color** (with roles, and dark-mode values if any):
| Role | Light | Dark |
|---|---|---|
| bg | `#…` | `#…` |
| surface | `#…` | `#…` |
| text | `#…` | `#…` |
| text-muted | `#…` | `#…` |
| primary | `#…` | `#…` |
| primary-fg | `#…` | `#…` |
| success / warning / danger | `#…` | `#…` |
| border | `#…` | `#…` |

**Type:** font family {…}; scale {xs .75 / sm .875 / base 1 / lg 1.125 / xl 1.25 / 2xl 1.5 / …} rem; weights {…}.
**Spacing:** {4-based scale — 1=.25rem, 2=.5rem, …}.
**Radii:** {sm / md / lg / full}. **Shadows:** {sm / md / lg}. **Breakpoints:** {sm 640 / md 768 / lg 1024 / xl 1280}.

> These map straight to the Tailwind config / CSS variables. Keep them in lockstep with the code.

## Components — the inventory features pick from

| Component | Variants | States |
|---|---|---|
| Button | primary / secondary / ghost / danger | default / hover / disabled / loading |
| Input | text / select / textarea / checkbox | default / focus / error / disabled |
| Card | plain / interactive | — |
| Table | plain / sortable | loading / empty |
| Modal / Dialog | — | open / closing |
| Nav / Sidebar | top / side | active item |
| Toast | info / success / error | — |
| {add as needed — add here first, then use} | | |

## Voice
- **Tone:** {friendly / precise / playful — pick and hold}.
- **Microcopy rules:** {button labels are verbs; errors say what to do next; empty states invite an action}.
- **Do / Don't:** {one example each}.
