---
id: M40
title: A brain of brains — every folder a brain built exactly like the big one, with dots that dive into it
status: review
updated: 2026-10-30
---
# M40 — A brain of brains

## Goal
You asked for many brains working as one big brain: every folder a brain, built exactly like the big one ("down to a
T"), only smaller for a smaller folder, with dots that expand into the brain inside and so on down. KBOS already had
the living 3D brain (regions = subsystems, lit neurons = real items, nothing decorative). What was missing was which
brain an event belongs to.

## What changed
- **Migration 0025:** `events.scope` (with an index for a brain's range) and `insights.scope`.
  - `runtime/events.py` and `storage.activity` set the scope from an explicit scope, the document an event is about,
    or its run's `**Scope:**`.
  - Chat answers get the deepest folder shared by their cited documents.
- **`app/src/kbos/brains/`:**
  - `scope.py`: ids, scopes and `Filter`.
  - `tree.py`: child brains from the folders, lazily, with sizes and "active now".
  - `stats.py`: every `/api/brain` field limited to one brain. The root is unchanged.
- **API:** `/api/brain?brain=`, `/api/brains`, `/api/brain/item?brain=` (scoped `REGION_ITEMS`), and
  `/api/activity?brain=`, where a parent hears its children.
- **Web:**
  - The same `BrainScene` at every level.
  - Child brains are dots on the cortex, sized by their folders and pulsing on their own events.
  - Click a dot to dive in; the new brain grows out of it at its folder's size (camera distance, so picking stays
    exact).
  - Breadcrumb and Esc go back up, and the HUD, thoughts and ledger follow the brain you're in.
  - The brain map (`d3-hierarchy` circle packing) on Pocket and at `/brainmap`.

## Done when
- [x] Events know their brain, and a parent hears its child while a sibling doesn't.
- [x] The tree follows the folders.
- [x] A folder's brain has the same numbers limited to its own, the root is unchanged, and scoped neuron items open
  the folder's own items.
- [x] Three evals (`brains-*`); 70 of 70 pass on the stub. The web build passes.
- [ ] Live, your eyes: dive into a project and a folder on the 3D brain, and the brain map on your phone.

## Not done (on purpose)
- **Back-filling old events' scopes.** Old events stay whole-brain only, rather than guessing where they belonged.
- **Memories in folder brains:** only memories saved with that folder's scope; memory sources don't point at
  documents yet.
