---
id: M13
title: Every new feature usable in the KBOS UI
status: review
updated: 2026-10-25
---
# M13 — Every new feature usable in KBOS's own UI

## Goal
The owner asked NOT to copy the earlier prototype's UI: KBOS keeps its brain dashboard and design, and every M9–M12 feature is
usable from it.

## Deliverables
- Memory: trust badges + "Trust it", auto-tags, Claims (approve/reject, sources with trust), Releases (publish,
  activate, roll back), Insights (seen/dismiss), Sleep now, learned summary line (`screens/MemoryLayers.tsx`)
- Brain HUD: "Learned" row, NEUROMODULATORS meters (DA/ACh/NE/5HT with why tooltips); brain reacts to sleep /
  insight / claims events; maturity stage counts what was learned
- Today: handoff box + handoff in the focus, new insights, claims to review
- Workers: coder / analyst roles; Settings: research crew (per-role models, tools), semantic memory status, plugins
- Keyboard: `/` = ask from anywhere, `Esc` = close reader / screen

## Acceptance test
`cd web && npm run build`; demo walk-through: claims → approve → v2 → roll back → v1; HUD meters; Today handoff.
