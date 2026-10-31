---
id: M46
title: A calm assistant — Home speaks first, the brain is a quiet presence you can look inside
status: review
updated: 2026-10-30
---
# M46 — A calm assistant

## Goal
The owner wants a personal assistant that thinks and grows (think JARVIS), not a sci-fi light show: calm, readable,
one clear focus, with the brain there to look inside when you want to "pick its brain". First of four steps; the
next are a proactive attention loop (M47), voice (M48) and "what I learned about you" (M49), each planned first.

## What changed
- **Home (`components/Assistant.tsx`):** greeting, the briefing's one focus, what waits on you, today's loop.
- **The brain (`brain/BrainCanvas.tsx` `mode`):** a small breathing brain in the corner on Home that brightens only
  when regions really fire; `/brain` (rail icon, "Look inside") is the full brain with panels, crumbs and senses.
- **Calm tokens:** soft blue accent, no text glow, bloom 0.35 (0.15 with reduced motion), sentence-case panel titles,
  every text ≥ 11px, first-person wording ("Ask me anything").
- **Access:** `pressable()` rows, labelled icon buttons, a visible focus ring; `kbos design check app/web/src` → 0.
- **Security:** a CSP on every response (routes with their own keep it); ContextLab report gets its own.

## Done when
- [x] Design gate 0, audit 0, probe 0 on KBOS itself; the dashboard loads with no CSP errors.
- [x] Home, `/brain` and phone width checked in the built-in browser (without a token: layout only).
