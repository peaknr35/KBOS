---
client: Northwind Hardware
business_type: retail (hardware store)
form: Page Library + a light product/services catalog
confidence: high
---

# Extraction — Northwind Hardware (from research, no transcript)

Fuses `research.md` only (no client call yet). This becomes `00_brief/brief.md`; `research.md` stays as the audit trail. Everything here is from public sources — CARRY facts get confirmed with the client.

## From research (online presence) — see research.md
- **AMPLIFY:** since 1896, family-owned "Lakeside's Tried & True"; knowledgeable staff; Benjamin Moore paint expertise; custom sheet-metal fabrication; sister Hearth & Home store.
- **FIX:** weak mobile; dated look; dead-end catalog; Facebook-only.
- **CARRY (verify):** 100 Main St., Lakeside, MO 00000 · (555) 010-0199 · M–F 7:30–5:30, Sat 8–5, Sun closed · est. 1896.
- **DIFFERENTIATE vs big-box:** local expertise + heritage + specialty services (paint help, custom sheet metal).
- **Reputation in customers' words:** "very knowledgeable, courteous, and willing to help."

## Business & visitor
- **What they do:** Lakeside, MO's family-owned hardware store since 1896 — paint (Benjamin Moore dealer), plumbing, electrical, grilling, and custom sheet-metal fabrication.
- **Business type:** retail / hardware → references/business-types.md (Page Library; grows features only if real e-commerce is wanted).
- **Primary visitor + top jobs:** a local who needs a part/paint/advice today — (1) is it in stock / do they carry it, (2) get expert help, (3) hours + directions, (4) explore paint & services.
- **The one thing the site must do well:** convince a local to drive to Main St. instead of the big-box — lead with expertise, heritage, and specialty services.

## Pages named or implied (from the current site + findings)
- Home · Products/Departments · Paint (Benjamin Moore) · Services (custom sheet metal, key/propane if any) · Our History (1896 story) · Promotions · Locations & Hours · Contact.
- Optional: "Reserve for in-store pickup" on the shopping list; link to sister Hearth & Home store.

## Brand (→ `_design-system/`)
- **Name:** Northwind Hardware · "Lakeside's Tried & True Hardware Store since 1896."
- **Colors/fonts/logo:** confirm from client assets (current site + logo). Direction: classic, trustworthy, heritage — warm neutrals + a strong accent.
- **Vibe:** established, neighborly, expert. Heritage is the hero.

## Content / data
- Products/departments (paint, plumbing, electrical, grilling) + brands carried (Benjamin Moore, Purdy, Krylon, Igloo, Zurn); Services (custom sheet metal); Locations; Hours. Menu-of-services + light catalog — not full e-commerce unless requested.

## Must-haves & integrations
- Mobile-first, fast, local SEO ("hardware store Lakeside MO," "Benjamin Moore Lakeside"); shopping-list → in-store pickup; map/directions; add Instagram; Facebook link.

## Constraints & compliance
- Standard retail; accessibility + accurate NAP. Watch the "Heckler" name-variant in listings.

## GAPS → questions to ask the client
1. **Real online ordering?** Keep it a brochure + "reserve for pickup," or add true e-commerce checkout later? (decides Page Library vs. Feature Umbrella)
2. **Logo + exact brand colors**, and do we keep "Lakeside's Tried & True … since 1896" as the tagline?
3. **Confirm hours, address, phone, and the services list** (paint, sheet metal, + key cutting / propane / rentals / delivery?).
4. Should the site cross-promote **Northwind's Mainstreet Hearth & Home**, and is it one brand or two?

## Proposed structure (smallest good)
**Page Library + a light products/services catalog.**
- Pages: `home · products · paint · services · history · promotions · locations · contact`
- Factory: `_design-system/` (heritage look) + a `_catalog/` content collection (departments, brands, services)
- Out of scope (later, if client wants): e-commerce checkout, accounts, delivery/shipping.
