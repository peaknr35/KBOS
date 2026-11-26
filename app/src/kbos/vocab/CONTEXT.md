# app/src/kbos/vocab/ — the business vocabulary: official terms, synonyms, named relations, per scope

## Purpose
Keeps terms consistent across every document and answer (M31): one official name per term (pref_label) with its
synonyms, a type and named relationships, in a scope (global, client:<name>, project:<name>) that never leaks.

## Start here
- `store.py`: terms, labels and links; `resolve(label, scope)` is the lookup everything else uses

## File map
| File | Owns |
|---|---|
| `store.py` | add / propose / approve / retire terms, resolve a label, links, glossary import and export |
| `tagger.py` | tag a document (code: label matches + frontmatter links), propose unknown names with why, re-tag after approval, the optional model pass over a retrieved glossary subset |
| `validate.py` | the schema from `factory/config/vocabulary/` (types, relations, version) and the relation check |
| `graph.py` | `kbos vocab graph`: terms + tagged documents as a graphify graph |
| `__init__.py` | `query_variants`: a question in the vocabulary's other names, for search |

## Inputs → outputs
Reads `factory/config/vocabulary/*.yaml`, documents and chunks. Writes tables `terms`, `term_labels`, `term_links`
(migration 0020) and, for `graph`, `data/graphs/vocab-<scope>/`.
Called by: `knowledge/` (tag on import, synonym search), `wiki/` (official titles, aliases, the compile glossary),
`cli/main.py` (`kbos vocab`), `api/routes_vocab.py`, MCP `vocabulary`.

## May depend on / must not
- May use: `storage`, `paths`, `knowledge.search.key_terms`, `memory.metamemory.admission.SCOPE`, `graphify` (graph.py only)
- Must not import: `api`, `runtime`, `wiki` (the wiki calls in, never the reverse)

## Invariants
- A lookup sees `global` plus one scope; a link between terms of two different non-global scopes is refused.
- One label, one meaning per scope: a synonym that names another term is refused.
- Proposed terms tag nothing. Approving one re-tags the documents it was seen in (`retag_term`).
- The model pass sees only `glossary_subset` (a bounded budget) and may only pick from it; its tags are INFERRED.
- Ingest never fails because of tagging.

## Work here (the contract)
- **Load:** this file, then `store.py` (`resolve(label, scope)` is the lookup everything uses).
- **Skip:** `graph.py` unless drawing the vocabulary; `wiki/` (it calls in, never the reverse).
- **Process:**
    1. Reproduce in the vocab tests with two scopes.
    2. A lookup sees `global` plus one scope; a link between two non-global scopes is refused.
    3. One label, one meaning per scope. Run Verify.
- **Outputs:** code plus a test.
- **Human check:** The owner looks up one of their terms in two client scopes: each client sees only its own meaning.
- **System role:** Holds the owner's dictionary (principle P6: their words stay constant across models). Proposed terms queue for the owner, capped at 300 open per scope: one of the few queues with a cap.

## Verify
`.venv/Scripts/python -m pytest -q quality/tests/unit/knowledge/test_vocab.py`

## Read next only if needed
- `docs/concepts/vocabulary.md`: the user-facing explanation
Skip: `graphify/` internals, `wiki/layout.py`
