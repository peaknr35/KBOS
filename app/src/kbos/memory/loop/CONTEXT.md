# memory/loop/ — the background stages as code

One job: work done while you're idle. `consolidate.py` (sleep, a `Job`): auto-tags, synapses over the newest + some
older memories, decay (unused 30 days → −10%/day, < 0.05 pruned), near-duplicate / link / theme / stale insights,
board review cards, optional cheap-model synthesis, then claims + a release. `sleep_loop` runs it when idle.
Every stage of the loop and the function behind it: `factory/workflows/memory-loop/`.

- **Invariants:** never edits or deletes a memory's content; never runs while another job is busy.
- **Load / Skip:** load when changing consolidation; skip `semantic/store.py` internals.
