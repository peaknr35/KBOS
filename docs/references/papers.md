# Paper index

One line each: what it is → what it changed in KBOS. The PDFs are not shipped (copyright); search the title
on arXiv or Google Scholar. Read a paper only if you are changing the part it informs.

| Paper (file) | Informs |
|---|---|
| Interpretable Context Methodology — Folder Structure as Agentic Architecture | Whole repo layout: CONTEXT.md contracts, staged loading, edit surfaces (`docs/decisions/0001`) |
| cormacksigir09-rrf (Reciprocal Rank Fusion, Cormack et al. 2009) | `knowledge/search.py` fusion, k=60 |
| Rethinking Memory in LLM-based Agents | Memory operations vocabulary: consolidate, index, update, forget, retrieve (`memory/`) |
| From Human Memory to AI Memory — survey | Memory categories: episodic (conversations/runs) vs semantic (memories) vs procedural (skills) |
| AI Meets Brain — memory systems | Same split; supports keeping working context out of long-term store |
| The AI Hippocampus | Consolidation as an offline step, not a per-turn write |
| From RAG to Memory — non-parametric continual learning | "Learning" = better stored memory, not weight updates |
| Latent learning — episodic memory complements parametric | Keep raw episodes (runs/messages) so later recall can reuse them |
| Retrieval-Driven Memory Reconsolidation | Corrections create new versions linked to old (`supersedes`), never silent edits |
| AutoMem — memory as a cognitive skill | Admission decision as an explicit policy step (`memory/metamemory/admission.py`) |
| Memory-Augmented Transformers review | Background only; no architecture change |

Papers cited in `icm-agent-design-transcript.md`, not stored anywhere (read online):
- **Harness the Memory** — https://www.alphaxiv.org/abs/2608.15008 → per-role `retrieval_profile` (answer vs act).
- **MemCompile** — https://www.alphaxiv.org/abs/2610.23313 → `knowledge/evidence.py` bounded evidence packets.
- **Memory Echo** — https://www.alphaxiv.org/abs/2610.17763 → provenance on every memory; repetition never raises confidence.
