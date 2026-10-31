---
id: M31
title: A business vocabulary — official terms, synonyms, types and named relations, per scope
status: review
updated: 2026-10-29
---
# M31 — Business vocabulary

## Goal
A client asked for a knowledge graph that keeps every document tagged and cross-linked with the same terms. That
needs a controlled vocabulary (SKOS: one official name, its synonyms) and an ontology (ArchiMate's types and
relations).

The approach follows *Ontology-Guided, Deduplication-Aware Extraction* (arXiv 2607.28662):
- retrieve only the relevant part of the glossary for each document;
- normalise aliases;
- flag new names for review;
- label every tag EXTRACTED or INFERRED.

The Clief Notes Agent confirmed the split: the starter pack (types and relations, versioned) is factory reference,
and each client's glossary is product, one per scope.

## What changed
- **Starter pack:** `factory/config/vocabulary/`, with `types.yaml`, `relations.yaml` (both with a `version`) and
  `glossary.example.yaml`.
- **Portable copy:** `factory/templates/vocabulary/` holds the approach for workspaces without KBOS.
- **Storage:** migration 0020 adds `terms`, `term_labels` and `term_links`. Each term carries its scope, its status
  (active, proposed or retired), the schema version it was made under, and the examples behind a proposal.
- **Code, `app/src/kbos/vocab/`:**
  - `store`:
    - resolve: the narrower scope wins over global;
    - one label, one meaning per scope;
    - links are checked against `relations.yaml`;
    - glossary import and export.
  - `tagger`:
    - label matching by word n-grams, so a large glossary costs the same as a small one;
    - frontmatter links;
    - proposals with the document, the sentence and why that type was guessed. Only in scopes someone curates, and
      at most 300 waiting.
    - approval re-tags the documents a term was seen in;
    - an optional model pass over a retrieved subset of the glossary, which may pick only from that subset.
  - `graph`: terms and tagged documents in graphify format.
- **Hooks:**
  - **Import:** documents are tagged as they're imported, by code. Tagging never fails an import.
  - **Search:** questions are also searched with the term's other names.
  - **Wiki:** pages take the official name and get `aliases` and `term_type`; the compiler is shown the terms a
    source touches; the SCHEMA has a vocabulary section.
- **Surfaces:**
  - `kbos vocab list|add|import|export|review|approve|retire|tag [--infer]|show|graph`;
  - `/api/vocab/*`;
  - the MCP tool `vocabulary`;
  - Today → Your vocabulary (approve or retire, fixing the type).

## Done when
- [x] Synonyms resolve to the official term, and a label can't mean two terms in one scope.
- [x] One client's terms never resolve in another's scope, and links across two client scopes are refused.
- [x] Relations are checked against their types, and refusals say why.
- [x] Import tags documents; unknown names are proposed with why; approval re-tags.
- [x] The model pass sees only the retrieved glossary subset (a spy on the prompt).
- [x] Four evals: `vocab-synonym-normalized`, `vocab-no-cross-scope`, `vocab-unknown-term-proposed` and
  `vocab-bad-relation-refused`.
- [x] Live (2026-10-29): a client glossary imported on the real KBOS. A note saying "Salesforce" and "order
  processing" was tagged CRM and Order Fulfilment (EXTRACTED). "Returns Desk" was proposed with its sentence, and
  another client's scope didn't resolve the terms. The demo was then removed.

## Not done (on purpose)
- **Merging duplicate people and organisations** (the paper's entity resolution). Names here are curated terms, not
  extracted entities.
- **Migrating terms between schema versions.** The version is recorded; a migration tool comes when a version first
  changes.
