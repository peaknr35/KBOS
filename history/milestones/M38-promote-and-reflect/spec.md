---
id: M38
title: Promote and reflect — skills from repeated success, an owner model you approve, rubric health
status: review
updated: 2026-10-30
---
# M38 — Promote and reflect

## Goal
MegaMind's last two loop steps:
- a pattern done well three independent times becomes a skill;
- reflection keeps a picture of you, with an evidence-backed change log, and sharpens the evals.

KBOS learned only from failures (lessons). Its `skills` tables existed, but nothing wrote them.

## What changed
- **Migration 0024:**
  - `skill_promotions`: where a skill came from, its status and uses. The body stays in `skill_versions`.
  - `owner_model_changes`: append-only, with a trigger that refuses deletes.
- **`memory/procedural/skills.py`:**
  - Passed work records are grouped by shape: the same team, or goals that overlap.
  - Three independent passes (one per card, or one per day) → a proposed SOP filled by code from
    `factory/templates/sop.md`.
  - Approve, retire and edit (an edit waits again); `for_run()` hands approved skills to workers and counts each use.
  - `kbos skill propose --draft` lets a model write the steps (optional).
- **`memory/semantic/owner_model.py`:**
  - `reflect()` proposes lines with their evidence: preference memories, your `[assistant]` voice, decided
    decisions, rubrics you attach to 3 or more cards, and reports you rejected. It proposes taking a line back when
    its evidence is gone.
  - A proposal with no evidence is refused, and only approved lines form the model.
  - Approved preferences replace recall's "newest 3" floor; writers and verifiers see the model; it's exported to the
    vault as `owner-model.md`.
- **`kbos sleep`:** proposes skills (each one also lands as an insight) and reflects.
- **Surfaces:**
  - `kbos skill …`, `kbos reflect [approve|reject|show]` with rubric health;
  - MCP `owner_model`;
  - `/api/learning/*`;
  - Today → LearningReview.
- **Template:** `factory/templates/owner-model.md` is the same shape, for a workspace without KBOS.

## Done when
- [x] Three independent passes propose one skill, and two don't.
- [x] One card retried three times doesn't count, and accepted-with-issues work doesn't count as done well.
- [x] An unapproved or edited skill is never used, and an approved one reaches the next run, with its use counted.
- [x] An owner-model change with no evidence is refused.
- [x] Only approved lines form the model, and the log can't be deleted.
- [x] Approved preferences become recall's floor.
- [x] A line whose evidence is gone is proposed for removal.
- [x] Six evals (`learning-*` skill / owner model); 64 of 64 pass on the stub.
- [ ] Live: `kbos reflect` on your KBOS, and your review of its proposals.

## Not done (on purpose)
- **Editing rubrics automatically.** Rubric health only reports; the fix (a lesson, a better brief, a rubric edit)
  is yours.
- **Inferring voice from your edits.** Voice comes from what you set; guessing it from corrections would put words in
  your mouth.
