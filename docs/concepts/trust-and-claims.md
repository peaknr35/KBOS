# Trust, claims and releases

Memory you can rely on needs to know *who said it* and *what independent sources agree on*.

## Trust levels
Every memory has a trust level that says **who wrote it**: **high** (you), **medium** (KBOS itself, Claude, lessons
from finished runs, imported exports), **low** (research workers, text found in documents). A repeat by a
higher-trust author raises trust; repetition never raises confidence. Recall prefers higher trust. Change one with
`kbos trust <memory-id> high` or the Memory screen's *Trust it*. Low-trust writes that look like injected
instructions are refused.

## Claims
A claim is a statement that **several independent memories agree on**. `kbos claims build` (also run by sleep)
proposes claims; you approve or reject them (`kbos claims approve|reject <id>`, or the Memory Layers screen).
Repetition from one source never counts as agreement. `kbos claims recheck` looks for approved claims that newer
memories contradict; the Jev judge only reviews the pairs a cheap word-level check flags.

## Releases
Claims are approved only when nothing contradicts them, their sources are unchanged, none is low trust, **and at
least one source is you** (your own words, or a memory you vouched for with `kbos trust`). Two other assistants
agreeing about you, say Perplexity's and Claude's memory exports, is support, not proof: such a claim waits for your
review, and vouching for one of its sources approves it. A finished board card's result is low trust (an agent wrote
it from evidence), so it never vouches. Otherwise claims wait for your review.

Memories can also be **scoped**: `global` (default), `project:<name>` or `client:<name>` (`kbos remember --scope …`,
MCP `remember(scope=…)`). A scoped memory is recalled only within its scope; claims are built from global memories. Approved claims are published as numbered **releases** (`kbos release publish`). Answers use the active release.
If a release turns out wrong, `kbos release rollback` returns to the previous one; nothing is lost.

## Forgetting
`kbos forget <id>` hides a memory. `kbos forget <id> --purge` really deletes it, along with its synapses, the
insights and claims built on it, and its trace in past releases.

Code: `app/src/kbos/memory/semantic/claims.py` · details: `app/src/kbos/memory/CONTEXT.md`.
