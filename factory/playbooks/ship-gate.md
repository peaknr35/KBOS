# Playbook — the ship gate (seven habits, one gate)

Habits that run **while** the work happens, then one gate **before** anything ships. Pasting these into a model does
not make it careful on its own; they only help when the checks are actually done.

## While working

1. **Pixel quarantine.** Form no factual belief from an image until a script has turned the relevant pixels into
   numbers; keep only the claims those values support. A reading inherited from someone's eyeball is a claim to check.
   Taste and live art direction are exempt.
2. **Parent check.** Name one thing the written ask didn't require. Delete it or justify it against a written
   requirement or the failure it addresses. "While we're here" is an automatic hit.
3. **Anchor before fan-out.** Before parallel work, one lead freezes the ask, requirement ids, seams or evidence table
   and gives every worker the same anchor word for word. The lead alone owns the order and the merge.
4. **Flattening detector.** For writing, run the six tells in `factory/rubrics/voice.md`. Two or more: rewrite the
   whole thing in one shot, at most two retries. Never draft sections apart and merge them.
5. **Leak scrub.** Before anything public, run `factory/rubrics/publish-safety.md` (including the silhouette gate) and
   the publish script's block list. Don't keep a second list here.
6. **Prior inversion.** A familiar gotcha must predict the failure in the same direction the evidence shows. If it
   doesn't, check two ordinary code paths before blaming exotic platform behaviour.
7. **Honest close.** Separate observed from inferred and name the residuals. Only a number, a matrix or a named
   observation closes.

## Before shipping

Run `kbos grade reasoning-gate <file | run_id>` (`factory/rubrics/reasoning-gate.md`), or answer its eight questions
by hand. Then `publish-safety` if it leaves the building. Report residuals as `verification` (a check exists but
wasn't run) or `irreducible` (a capability is missing); both mean "not yet checked".
