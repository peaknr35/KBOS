# judge/ — the Jev subagent (fast, calibrated decisions)

## Purpose
LLM agents (director, researcher, writer, verifier) think slowly in text. The **Judge** asks Jev (TypeSafe's decision
model) narrow typed questions and gets calibrated probabilities back; **code** decides what to do with them.
It replaces KBOS's fragile regexes and thresholds wherever it's available. Brain region: basal ganglia (go / no-go).

## File map
| File | Owns |
|---|---|
| `questions.py` | **Every question and threshold.** The only file to edit when tuning behavior. |
| `__init__.py` | `Judge` client (async + sync), availability rules, usage logging (`usage` events, role `judge`) |
| `decisions.py` | `memory_gate`, `contradicts`, `filter_passages`, `citation_issues`, `route_intent`, `wants_presentation` |

## Where it decides
| Decision | Caller | Fallback when off/failed |
|---|---|---|
| Worth remembering? as what? (remember / review / skip) | `memory.Memory._classify` | `memory/metamemory/admission.py` regexes |
| Does a new memory contradict an old one? | `memory.Memory._find_rival` | same-subject + polarity |
| Keep / drop each retrieved passage (relevance, evidence, injection) | `knowledge/answer.py::_judge_filter` | keyword coverage + regex flags |
| Needs the web? A full research run? | `knowledge/answer.py` (route) | coverage → web fallback |
| Does each cited passage support its claim? | `runtime/roles.py::run_verifier` | "citation id exists" check only |
| Is the deliverable a presentation? | `runtime/roles.py::run_writer` | regex |

## Invariants
- Active only if `TYPESAFE_API_KEY` is set, `[judge] enabled`, privacy ≠ `local`, mode = personal.
- A failed call is an error, never a "no" → `JudgeUnavailable` → heuristic. Secrets are never sent.
- Constructing the Judge never touches the database (public mode must store nothing).
- Every call is accounted for: tokens in (billable) and cost appear in the brain's context ledger.

## Work here (the contract)
- **Load:** this file, then `questions.py` (every question and threshold: the only file to edit when tuning), or `decisions.py` for a new decision.
- **Skip:** `__init__.py` (the client) unless availability rules change; the callers in `memory/` and `knowledge/`.
- **Process:**
    1. Add the question and its thresholds in `questions.py`; add the decision in `decisions.py` with a heuristic fallback.
    2. A failed call is `JudgeUnavailable`, never a "no": the caller falls back to rules.
    3. Mock Jev in `test_judge.py`. Run Verify.
- **Outputs:** one question plus thresholds, a decision function with its fallback, and a mocked test.
- **Human check:** The owner checks that turning the judge off (`[judge] enabled = false`) still gives a sensible answer from the rules.
- **System role:** A go / no-go gate in several loops (what to remember, which passages to keep, whether a citation holds). Its thresholds (0.70, 0.30, 0.45…) are hand-set constants: logged decisions go to `lab/` but never tune them back. An open loop, named in M72.

## Verify
`pytest quality/tests/unit/runtime/test_judge.py` (Jev mocked). Claude Code helper: the `jev` subagent in `.claude/agents/jev.md`.
