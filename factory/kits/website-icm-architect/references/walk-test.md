# The Walk Test — for website workspaces

The acceptance test for any website ICM, new or restructured. Walk it **cold**, as a fresh agent with no memory of building it, using only the files. If a fresh agent can orient, build the next thing, and report status from the files alone, the structure works. If it can't, the fix is to move or split files — never to add more prose.

Run it after building or restructuring. It is also the fastest way to review someone else's website workspace.

## How to run it

Pretend you just opened this folder and know nothing. Do these in order, reading only what each step allows.

### 1. Orient — "what is this, and where do I go?"
- Open `CLAUDE.md`. In one read, can you say **what the site is**, **who it's for**, and **where things live**?
- Now pick a task the user might ask ("build the login feature", "fix the dashboard", "add a pricing page"). Can you find the right folder in the routing table within `CLAUDE.md` + at most **two** more reads?

**Pass:** `CLAUDE.md` has an identity line + a "where things live" table + a "route by task" table, all under ~60 lines.
**Fail:** you have to open feature folders to figure out what the site is, or the entry file contains design tokens/code/schema. → Move payload out, leave pointers.

### 2. Read one contract — "what do I build here, from what?"
- Pick any feature slice (or stage). Open its `CONTEXT.md`.
- Does it name **exact input paths** — its own spec, the specific `_design-system/` files, and the *named entities* from `_data-model/` it touches (not "the schema")?
- Does it state the **job** in one line, a short numbered **process**, the **output location** (`product/…`), and exactly one **human check** phrased as something a person does in the running site?

**Pass:** you could build this feature from the contract + the files it names, without opening any other slice.
**Fail:** the contract says "use the design system" (which files?) or "review the result" (do what?). → Name exact paths; make the check a concrete action.

### 3. Report status — "what's built?"
- Without asking anyone, state which features are `planned`, `specced`, `built`, `verified`.
- Derive it purely by scanning `features/*/spec.md` frontmatter (`status:`) and what exists in `product/`. Confirm against a `CONTEXT.md` status rule or a generated tracker.

**Pass:** status is a scan. Every feature's state is visible in a frontmatter field or by presence of output.
**Fail:** you'd have to run the app or ask the owner to know what's done. → Add `status:` frontmatter; write the status rule into `CONTEXT.md`.

### 4. Build the next thing — "could a stranger continue?"
- Identify the next unbuilt feature from status. Could you build it correctly using **only** its contract + the factory files it names?
- Check the token budget: `CLAUDE.md` + that contract + its named factory inputs + its spec should land in **~2k–8k tokens**. If it needs the whole repo, the slice is under-specified or the factory isn't factored out.

**Pass:** a fresh agent picks up the next slice and builds it from its contract and the factory alone.
**Fail:** building it requires reading three other slices or re-deriving the schema. → Move shared facts into the factory; tighten the Inputs list.

### 5. No duplication, no payload in the catalog
- Is any fact — a color, a spacing value, an entity's shape, a role rule — defined in **two** places? Pick one home (a `tokens.md`, `entities.md`, `roles.md`); link from the other.
- Is any routing file (`CLAUDE.md`, `CONTEXT.md`) carrying design or code payload? Move it to the factory or the slice; leave a pointer.

**Pass:** one home per fact; catalogs route and hold nothing.
**Fail:** two slices each declare the primary color, or `CLAUDE.md` contains a component. → De-duplicate toward one home.

## The one-paragraph verdict

After the walk, write a short verdict in plain terms: *"A fresh agent opening this folder can (a) say what the site is in one read, (b) build the next unbuilt feature from its contract and the factory alone, and (c) report exactly what's built by scanning frontmatter."* If all three are true, it passes. If any is false, name the failing step and the exact file move that fixes it — then make the move and walk it again.

## Quick reference — pass conditions

| Step | Passes when |
|---|---|
| Orient | `CLAUDE.md` gives identity + where-things-live + route-by-task, ≤ ~60 lines, no payload |
| Contract | one slice names exact inputs (spec + specific factory files + named entities), one-line job, short process, one concrete human check |
| Status | build state is derivable by scanning frontmatter + `product/`, no asking |
| Continue | next feature is buildable from its contract + factory alone, ~2k–8k tokens |
| No duplication | one home per fact; catalogs carry no design/code payload |
