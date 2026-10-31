# The build workflow: ten good ideas, built into KBOS

Ten popular open-source tools for building with AI each do one thing well. KBOS has its own version of each idea,
running on its own crews and your own model, with nothing extra to install. This page says what each piece is for
and how to use it.

No tool makes everything "10x faster". The speed comes from fewer wrong turns: work split into small, ordered tasks;
less code written; problems caught before you see them; agents that jump to the right code instead of reading files.

| Idea | From | In KBOS |
|---|---|---|
| Write the spec before the code, a human check between stages | [github/spec-kit](https://github.com/github/spec-kit) | `kbos spec` |
| Tasks with dependencies, complexity 1-10, "what's next", split big tasks | [claude-task-master](https://github.com/eyaltoledano/claude-task-master) | `kbos spec board`, `kbos board next` |
| Brainstorm → plan → small tasks; review against the spec, then quality | [obra/superpowers](https://github.com/obra/superpowers) | spec stages; cards carry the spec's done-state |
| Static audit, then hunt every variant of a bug | [trailofbits/skills](https://github.com/trailofbits/skills) | `kbos secure audit` |
| Attack the running app and prove each finding | [usestrix/strix](https://github.com/usestrix/strix) | `kbos secure probe` (your own KBOS only) |
| Climb a "simplest thing first" ladder; write shortcuts down | [ponytail](https://github.com/DietrichGebert/ponytail) | the coder's ladder, `kbos debt` |
| Design rules every UI is checked against | [ui-ux-pro-max-skill](https://github.com/nextlevelbuilder/ui-ux-pro-max-skill) | the design gate, `kbos design check` |
| What does my change touch? | [Understand-Anything](https://github.com/Lum1104/Understand-Anything) | `kbos graph impact` |
| Agents find code by symbol, not grep | [oraios/serena](https://github.com/oraios/serena) | `find_symbol`, `kbos graph symbol` |
| CEO, engineering manager, QA and release reviews | [garrytan/gstack](https://github.com/garrytan/gstack) | `kbos council "<plan>" --ship` |

## From idea to done
1. `kbos spec "Export the jobs list as CSV" --project Harbor` writes the **constitution** (your project's rules) into
   `data/specs/<id>/`. Read it; edit it if this project is different.
2. `kbos spec next <id>` writes the **spec** (what and why, done-when, open questions). Answer the questions in the
   file. Then `next` again for the **plan**, and again for the **task list**. `--all` runs every stage without stopping.
3. Any task scored above 7 out of 10: `kbos spec split <id> <key>`.
4. `kbos council "<the plan>" --ship` if it's big: four reviewers argue it before you build.
5. `kbos spec board <id> --agent coder` puts the tasks on the board. Cards with nothing to wait for go to Next and start;
   the rest wait and move on their own when their dependencies are Done. `kbos board next` says what to pick up.
6. While agents build: the coder climbs the simplicity ladder, the compiler and design gates check what it writes,
   and shortcuts land in `kbos debt`.
7. Before you ship: `kbos graph impact` (what this change touches, and which tests to run), `kbos secure audit .`, and
   `kbos secure probe` for KBOS itself.

## The security crew's limits
- The audit is pattern-based: it finds the shapes of common bugs, not every bug. Read each finding; `--triage` asks your
  local model for a second opinion, and `kbos: allow <rule>` on a line marks it reviewed.
- The probe only ever talks to this computer and only sends GET requests. It's a smoke test of KBOS's own doors, not a
  penetration test of anything else. Never point security tools at systems you don't own.

## The design gate's limits
It checks what a pattern can see (alt text, clickable divs, labels, focus, tiny text). Contrast, hierarchy and how a
screen feels need eyes: crews use the `design-reviewer` specialist for that, and you have the final say.
