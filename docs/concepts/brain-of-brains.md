# A brain of brains

> **Add-on, off by default, frozen until 2027-01-30** (KBOS Slim Core, M68). Turn it on with `[features] addons = ["brain"]`: [add-ons.md](add-ons.md).

KBOS is one big brain made of many brains. Every folder you've imported is a brain, built exactly like the big one:
the same twelve regions doing the same jobs, lit neurons that are its real items, activity from its own events. Only
its size differs, set by how much its folder holds.

## Going inside

- On the home screen, the **bright dots** on the brain are the brains inside it: your projects at the top level, then
  each project's folders, and so on. A dot's size is its folder's size. It pulses only when that brain does something.
- **Click a dot** and you dive into it. That folder's brain grows out of the dot, at its own size, with its own dots.
- The **breadcrumb** at the top ("All brains › KBOS › app › web") takes you back up. So does **Esc**.
- Everything on screen follows the brain you're in:
  - the region counts;
  - the lit neurons (click one to read that item);
  - signals and token flow;
  - the thought stream and the context ledger.
- **On a phone:** Pocket shows the **brain map**, the brains inside the one you're in as circles sized by their
  folders. Tap one to go in. `/brainmap` is the same map, full size.

## What every brain has

| Part | Means | Comes from |
|---|---|---|
| Regions | the same twelve subsystems (Knowledge, Memory, Director, Writer…) | the same tables, limited to the brain |
| Lit neurons | its real items | its documents, memories, runs, answers, tool calls… |
| Dots | the brains inside it | its subfolders |
| Thoughts | its live event stream and insights | events and insights with its scope |
| 👁 Sees | what it is reading | documents imported into it, sources its researchers read |
| 👂 Hears | what it listens to | watched folders and connectors feeding it |
| ✋ Touches | what it changes | tools used and files written in its work |
| 👅 Tastes | how its work was judged | rubric verdicts on its runs (and your 👍 / 👎, at the top) |
| 👃 Smells | that something's off | stale or contradicting memories, stuck cards, duplicates |
| 🌱 Learned | growth over 30 days | documents, memories and finished work per day |
| Nerves | connections between brains | the same official term in both, a wiki page compiled from both. A signal runs along one when an answer draws on both |

When nothing happens, nothing moves. A brain that's quiet says so ("nothing yet") instead of pretending.

## Always on, honestly

Brains are always **listening**: watched folders, Telegram, captures and your questions all light up the brain they
touch. Each night's sleep consolidates memories and writes insights into the brain they're about.

**Background thinking** is optional. With `[brains] reflect = true`, each interval the busiest brain makes one call
to your **local** model over its newest material and writes one "thought", labelled as a model's reflection. It's off
by default, never uses a cloud model, and stops at `daily_cap`. You can also let one brain think once: open the
SENSES tab inside it and press **Let this brain think once**.

## Learn more

- **The idea:**
  - Jeff Hawkins, *A Thousand Brains*: many cortical columns, each a whole model of the world, vote into one
    perception. Many small brains making one mind is this design.
  - Marvin Minsky, *The Society of Mind*: a mind made of many simple agents.
  - Bernard Baars' Global Workspace Theory: specialists working in parallel, one shared stage.
  - Blackboard architectures in AI: many knowledge sources, one shared board.
- **Building something like it:**
  - Mike Bostock's *zoomable circle packing* on Observable (the brain map's layout comes from `d3-hierarchy`).
  - three.js `Points` and `InstancedMesh`, with level of detail (how the 3D brain draws thousands of neurons).
  - react-three-fiber and drei (three.js in React).
  - `3d-force-graph` by Vasco Asturiano (graphs of connected things in 3D).
