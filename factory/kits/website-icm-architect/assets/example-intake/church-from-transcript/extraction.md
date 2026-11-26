---
client: Grace Community Church
business_type: church
form: Page Library + events & sermons collections
confidence: high
---

# Extraction — what the client's input actually says

Ingested from `transcript.md`. Client quotes in `"…"`. This becomes `00_brief/brief.md`; the transcript stays as the audit trail.

## Business & visitor
- **What they do:** a ~30-year church in Wentzville, "modern-ish congregation but still reverent," lots of young families.
- **Business type:** church → see references/business-types.md.
- **Primary visitor + top jobs:** someone new in town who googled "church near me" — needs (1) **when + where service is, instantly**, (2) plan a visit (parking, childcare, what to expect), (3) give online, (4) catch up on sermons.
- **The one thing the site must do well:** `"people need to know when we meet and where"` — service times + location, mobile, above the fold, in two seconds.

## Pages / features named or implied
- Home — service times + where, front and center (`"if they can't figure out when service is in two seconds they're gone"`).
- Plan Your Visit / New Here — parking, childcare (`"yes there's childcare"`), what to expect.
- Service Times & Location — Sun 9 & 11, Wed youth night; 400 Meadow Lane.
- Give — online tithes & offerings (`"give online right from the site"`), via Tithe.ly.
- Sermons/Media — YouTube + podcast (`"catch up if they miss a week"`).
- Events/Calendar — fall festival, VBS, small-group signups (`"the calendar's a mess"`).
- About/Beliefs; Contact.

## Brand (→ `_design-system/`)
- **Name:** Grace Community Church · Wentzville.
- **Colors:** blue + gold/yellow (from logo) — `"colors we're flexible on"` → confirm exact hex from logo.
- **Fonts:** none specified → pick warm, readable defaults.
- **Logo:** exists (blue + gold), to be sent.
- **Vibe:** `"warm, welcoming, not stuffy"`, young families, modern but reverent.

## Content / data (→ collections)
- **Sermons:** title, speaker, date, YouTube link, podcast episode — a media collection (source: YouTube + podcast feed).
- **Events:** title, date, location, recurring? signup link — an events collection.
- **Service times / locations:** one home (Home, Visit, Contact, footer all read it).

## Must-haves & integrations
- **Online giving:** Tithe.ly (client already has an account) — embed/handoff, not custom payments.
- **Sermon media:** YouTube embed + podcast feed.
- **Events calendar** with signups.
- Mobile-first (their #1 complaint), accessibility, fast.

## Constraints & compliance
- **Deadline:** `"before the fall push … end of September."`
- **Budget:** `"not huge, we're a church."` → keep it a Page Library, lean on Tithe.ly/YouTube rather than custom builds.
- Accessibility (public-serving org).

## Facts to carry over exactly
- Services: **Sunday 9:00 & 11:00**, **Wednesday** youth night. Address: **400 Meadow Lane, Wentzville**. ~30 years. Childcare: yes.

## GAPS → questions to ask (only what blocks building)
1. **Exact service address + is 400 Meadow Lane the meeting location and the mailing address?** (need for maps + SEO)
2. **Confirm the Tithe.ly account** (or preferred giving provider) so Give links to the real place — admin has the login.
3. **Logo + exact blue/gold hex values** (or send the logo file so we pull them).
4. *(nice-to-have)* Wednesday youth time, and do small groups need signup forms on-site or just links out?

## Proposed structure (smallest good)
**Page Library + `_sermons/` + `_events/` collections.**
- Pages: `home · visit · service-times · about · sermons · events · give · contact`
- Factory: `_design-system/` (blue/gold, warm, mobile-first) + `_sermons/` + `_events/`
- Integrations: Tithe.ly (give), YouTube/podcast (sermons)
- Out of scope (later): member portal/login, custom giving checkout, livestream hosting.

> Ready to scaffold: this extraction → `00_brief/brief.md`, the collections → factory, the 8 pages → `pages/`. Only the 3 gap questions block a full build; everything else came straight from what Pastor Dave said — no middleman translation.
