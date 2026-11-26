---
client: {name}
business_type: {restaurant | retail | medical | church | professional | home-services | fitness | real-estate | school | saas | …}
form: {Page Library | Feature Umbrella | Page Library + Record library | …}
confidence: {high | medium | low}
---

# Extraction — the full picture

Fuses two inputs: `transcript.md` (what the client *says* they want) + `research.md` (what's *true* about them online). Quote sources (`"…"`). This becomes `00_brief/brief.md`; `transcript.md` and `research.md` stay as the audit trail.

## From research (online presence) — see research.md
- **AMPLIFY** (real strengths to feature): {from research findings}
- **FIX** (real weaknesses to solve): {from research findings}
- **CARRY** (facts to preserve — verify with client): {hours/address/phone/est. year}
- **DIFFERENTIATE** (match/beat competitors): {from research findings}
- **Reputation in customers' words** (reuse in copy): "{praise quote}"

## Business & visitor
- **What they do:** {one line}
- **Business type:** {archetype from references/business-types.md}
- **Primary visitor + top jobs:** {who + 1–3 jobs}
- **The one thing the site must do well:** {the north star}

## Pages / features named or implied
- {page/feature} — {why / client quote}
- …

## Brand (→ `_design-system/`)
- **Name / tagline:** {…}
- **Colors:** {hex if given, else "asked as a gap"}
- **Fonts:** {…}  · **Logo:** {have it? / need it}
- **Vibe / adjectives / "make it feel like…":** {client's words}

## Content / data (→ content collection or `_data-model/`)
- {menu / services / products / providers / events / listings / staff} — {shape, source of truth}

## Must-haves & integrations
- {online ordering, booking, donations, forms, maps, socials, chat} — {provider if named}

## Constraints & compliance
- {accessibility/ADA, privacy/HIPAA scope, hours, locations, languages, deadlines, budget}

## Facts to carry over exactly
- {hours, address, phone, existing URLs, promos} — {verbatim}

## GAPS → questions to ask (only what blocks building)
1. {question} — {why it's needed}
2. {…}

## Proposed structure (smallest good)
{form} · pages/features: {list} · factory: {design-system + content model} · out of scope: {list}
