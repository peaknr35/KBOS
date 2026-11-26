# docs/concepts/ — how each part of KBOS works

Plain-language explanations for people; each links to the code folder whose `CONTEXT.md` holds the exact rules.

| Page | Explains | Code |
|---|---|---|
| [how-kbos-learns.md](how-kbos-learns.md) | KBOS's learning loop held against micrograd's (loss, gradient, zero_grad, learning rate): what's missing, and principle P9 | `app/src/kbos/memory/loop/reconsolidate.py`, `memory/retrieval/recall.py` |
| [computer.md](computer.md) | what KBOS learns about this computer and the three access levels (read, commands, full) with their hard limits | `app/src/kbos/computer/` |
| [board.md](board.md) | the shared board: people and agents on one list, agent-ready + Next, comments revise, capture, board tokens | `app/src/kbos/board/` |
| [proactive.md](proactive.md) | KBOS speaks up on its own: what it says, how much and where, what it does by itself, how it learns | `app/src/kbos/proactive/` |
| [safety-nets.md](safety-nets.md) | the mistake log and rules from repeats, `kbos review` that fails closed, client data stays local, model licenses | `app/src/kbos/memory/procedural/failures.py`, `review/`, `privacy.py` |
| [voice.md](voice.md) | talk to KBOS: three ways in, what you can say, how the task ledger decides, setup | `app/src/kbos/voice/` |
| [brain-inspired-voice-review.md](brain-inspired-voice-review.md) | research note: which brain-computing claims hold up, what a voice partner needs (versions, playback, receipts), and how to test it commercially | `app/src/kbos/voice/` |
| [second-brain.md](second-brain.md) | context layer vs graveyard, start from pain, the layer ladder, scope and verify (dispatch gate, rubrics, revise) | `factory/rubrics/`, `app/src/kbos/runtime/` |
| [knowledge.md](knowledge.md) | importing files, smart import, projects, collections, cited answers | `app/src/kbos/knowledge/` |
| [memory.md](memory.md) | the five kinds of memory, the loop, admission, provenance, recall (and abstaining), learning from outcomes | `app/src/kbos/memory/` |
| [agent-access.md](agent-access.md) | access that ends: one written job, approval before acting, access that switches itself off (M65) | `runtime/grants.py` |
| [trust-you-can-check.md](trust-you-can-check.md) | where a memory came from, the review inbox (keep / edit & keep / reject), "Still true?", how an answer was made, export, trust health (M60) | `memory/semantic/origins.py`, `memory/metamemory/{confirm,health}.py`, `knowledge/provenance.py`, `memory/export.py` |
| [troubleshooting.md](troubleshooting.md) | guided troubleshooting playbooks: checks, causes, the next check, when a cause is named (M58) | `app/src/kbos/troubleshoot/` |
| [proof.md](proof.md) | approved answers, time saved (timed), with vs without KBOS, the memory trust ladder (M57) | `app/src/kbos/proof/`, `knowledge/approved.py`, `onboard.py` |
| [learning.md](learning.md) | how KBOS learns: the ladder, what happens when an answer is wrong, lessons with evidence, when training is allowed | `app/src/kbos/memory/episodic/`, `app/src/kbos/memory/metamemory/` |
| [trust-and-claims.md](trust-and-claims.md) | trust levels, claims, releases and rollback, true delete | `app/src/kbos/memory/semantic/claims.py` |
| [decisions.md](decisions.md) | decision records, the verifier's reasoning check, premise-flip evals | `app/src/kbos/memory/semantic/decisions.py`, `app/src/kbos/runtime/roles.py` |
| [brain.md](brain.md) | sleep, synapses, insights, neuromodulators, the living-brain dashboard | `app/src/kbos/memory/loop/`, `app/src/kbos/neuro/`, `app/web/src/brain/` |
| [vocabulary.md](vocabulary.md) | your business vocabulary: official terms with synonyms, types and named relations per scope, tagging on import, the review queue | `app/src/kbos/vocab/`, `factory/config/vocabulary/` |
| [context-lab.md](context-lab.md) | Context Lab: which context strategy actually works on your questions, measured; perturbations; the competition with/without-folder test; the client context audit | `app/src/kbos/contextlab/`, `quality/evals/contextlab/` |
| [unknowns.md](unknowns.md) | research that ends in a decision: each question names its decision, evidence, cheapest test and time limit, and ends in proceed / change / stop | `app/src/kbos/memory/semantic/unknowns.py` |
| [blueprint.md](blueprint.md) | the business-blueprint team: interview → two designs → critic → decisions + vertical slices; `kbos blueprint import` | `factory/config/teams/business-blueprint.yaml`, `app/src/kbos/runtime/blueprint.py` |
| [learning-loop.md](learning-loop.md) | the closed learning loop: finished work captured, recalled by the next task, skills from 3 independent successes, an owner model you approve, rubric health | `memory/episodic/work.py`, `memory/procedural/skills.py`, `memory/semantic/owner_model.py` |
| [brain-of-brains.md](brain-of-brains.md) | every folder a brain built like the big one: drill-down, the five senses, nerves, optional background thinking, and where to learn more | `app/src/kbos/brains/`, `app/web/src/brain/` |
| [ai-engineering.md](ai-engineering.md) | caching and context engineering, the model value scoreboard, code mode, prompt evals and small models, the architecture map | `app/src/kbos/providers/`, `app/src/kbos/evals/scoreboard.py`, `app/src/kbos/tools/codemode.py`, `app/src/kbos/lab/small.py` |
| [build-workflow.md](build-workflow.md) | ten open-source building ideas in KBOS: `kbos spec`, the task graph, the security crew, the simplicity ladder and debt, the design gate, diff impact, symbols, `--ship` reviews; credits | `app/src/kbos/runtime/spec.py`, `app/src/kbos/security/`, `app/src/kbos/graphify/query.py` |
| [wiki.md](wiki.md) | the LLM-maintained wiki of your projects | `app/src/kbos/wiki/` |
| [graph.md](graph.md) | project graphs: map a folder, explain / path / ask, EXTRACTED vs INFERRED | `app/src/kbos/graphify/` |
| [observer.md](observer.md) | the session observer (drift, stalls, one outside offer, log-only until it earns speaking) and counterfactual notes from council options that lost (M67) | `app/src/kbos/observer/`, `memory/semantic/counterfactual.py` |
| [context-capsules.md](context-capsules.md) | receipts and capsules: one ID any AI can load, labels for who said what, versions, shares, paste and CTP export, the portability test (M68) | `app/src/kbos/capsules/` |
| [research.md](research.md) | director + crew research runs, approvals, tools and plugins | `app/src/kbos/runtime/`, `app/src/kbos/tools/` |

Read one page for the idea, then the code folder's `CONTEXT.md` if you are changing it.

## Work here (the contract)
- **Load:** this file, then the one page the task names.
- **Skip:** `../architecture/`, `../assets/`, `../business/`, `../connect/` and the other sibling folders; anything this guide doesn't name.
- **Process:**
    1. Write for the user: what changes for them, in plain words, with the exact command.
    2. One home per fact: link to the page that owns it, don't copy it.
    3. Run `.venv/Scripts/python -m pytest -q quality/tests/unit/repo/test_docs_commands.py` (every `kbos` command named must exist) and `python ops/scripts/check_icm.py` (links resolve).
- **Outputs:** one page, and its row in this guide.
- **Human check:** The owner follows the page once, as written, and gets the result it promises.
