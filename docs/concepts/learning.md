# How KBOS learns (and when it doesn't)

KBOS improves without changing any model: it learns by recording what happened, adjusting which memories it trusts,
and proposing standing rules (lessons) that only take effect once you approve them. Training a model is the very last
step, used only when the evidence shows nothing else fixes the problem.

## The ladder: use the lowest rung that works
1. **The prompt and the rules.** Personas, stage contracts, KBOS's evidence rules (`factory/`).
2. **Retrieval.** Better imports, better search, the recall floor (`[memory] recall_min_coverage`).
3. **Memory and lessons.** Facts from your corrections; lessons from repeated problems, approved by you.
4. **A trained adapter** (the adapter lab, M30): only for a *behaviour* (citing, abstaining, a format) that keeps
   failing after 1–3, on a local model, with enough labelled episodes, and only if it beats the base model on held-out
   tests with no regression. Facts are never trained: they stay in memory, where you can see, correct and delete them.

## What happens when an answer is wrong
You mark it 👎 or correct it (Ask screen, `kbos feedback <id> bad "…"`, MCP `feedback`). KBOS then, by code alone:
1. **Records an episode:** the question, what it used, what it said, and your words exactly as you wrote them.
2. **Learns from the outcome:** the memories it relied on lose link strength and count as having hurt.
3. **Works out which layer failed** (`memory/metamemory/attribution.py`):

| Layer | Means | The fix |
|---|---|---|
| `not_known` | nothing in your notes or memory has it | import it, or tell KBOS |
| `not_retrieved` | it exists, but the answer never saw it | retrieval tuning (shown in the weekly review) |
| `retrieved_not_used` | the answer saw it and didn't use it | a lesson about using evidence (after repeats) |
| `stale` | a memory it relied on is out of date | review that memory |
| `reasoning` | the evidence was right and the answer still went wrong | a lesson (after repeats); the case for the last rung |

4. **Saves your correction** as a fact from you, replacing the old memory about the same thing.

The attribution is a guess, recorded so patterns show; you confirm or overrule it when you review lessons.

## Lessons: rules your agents follow, only with evidence
- **Yours** (`kbos lesson add`, `revise --keep`, "Teach the agents") are trusted at once: you are the authority.
- **Where they apply:** a scope picks who follows a lesson: `all`, `chat` (the Ask screen), a role (`writer`, `researcher`…),
  a team or a specialist. They go before KBOS's own rules, which still win.
- **KBOS's** are proposed when the same problem shows up `[lessons] propose_after` times. A proposal can be approved
  only when it has **supporting episodes**, a **test** (what would show it's wrong), and **no open counterevidence**.
- **After approval** every use is scored: a good outcome adds support, a bad one counts against it, and three bad in a
  row put it up for retirement in your review. Retiring is the rollback.

## How you can tell it's working
- **The evals** (`kbos eval run`): delayed recall, memory on vs off (memory gain), abstaining when nothing fits, a
  corrected fact winning, injected instructions refused, lessons needing evidence.
- **The daily log and doctor:** outcomes, success rate, where answers go wrong most, and how much you had to correct.

The loop, stage by stage, with the exact functions: `factory/workflows/memory-loop/`.
