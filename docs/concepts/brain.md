# The brain that learns

> **The living-brain dashboard, gauges and background reflection are an add-on, off by default and frozen until
> 2027-01-30** (KBOS Slim Core, M68): `[features] addons = ["brain"]`, see [add-ons.md](add-ons.md). Sleep (synapses,
> insights, claims) is core memory and always runs.

## Sleep
While you're idle (or when you run `kbos sleep` / click *Sleep now*), KBOS replays recent memories and builds
structure around them, without ever editing what a memory says:
- **tags** on memories;
- **synapses**: links between memories that share concepts. Memories recalled together strengthen their link, and
  strongly linked memories come along when one of them is recalled;
- **insights**: possible duplicates, links you might have missed, recurring themes, threads that went quiet;
- optionally a cheap model writes short syntheses (with the memory ids it used). `kbos sleep --no-llm` skips that.
- then claims are rebuilt ([trust-and-claims.md](trust-and-claims.md)).

Sleep waits for any running import, so it never competes with other jobs.

## Neuromodulators
Four gauges on the dashboard, each computed from real numbers and with a one-line *why*:
**DA** (recent wins vs setbacks), **ACh** (focus on one run), **NE** (load: running work, waiting questions,
errors), **5HT** (calm). They move only when the underlying numbers move.

## The living-brain dashboard
The home screen is a 3D brain whose regions are your real data: knowledge, memory, runs, wiki, jobs. Each dot
is clickable and opens the item it stands for. Nothing in it is decoration.

Code: `app/src/kbos/neuro/` (sleep, modulators) and `app/web/src/brain/` (the visual).
