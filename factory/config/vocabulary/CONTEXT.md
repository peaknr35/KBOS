# factory/config/vocabulary/ — the starter business vocabulary (types, relations, glossary shape)

## Purpose
The stable half of the business vocabulary (M31): which kinds of things may be named and which named relationships
may join them. The glossaries themselves (the terms) are product: they live in the database, one per scope.

## Start here
- `types.yaml`: the kinds of terms (ArchiMate business/application/technology, schema.org entities, concept)

## File map
| File | Owns |
|---|---|
| `types.yaml` | term types (a term's `type` must be one of these keys) |
| `relations.yaml` | named relationships and the types each may connect |
| `glossary.example.yaml` | the import/export shape of a glossary (SKOS fields), with five sample terms |

## Inputs → outputs
Read by `app/src/kbos/vocab/` (`kbos vocab`, tagging at import, the wiki compiler, search). Nothing here is written by code.

## Invariants
- Keys are kebab-case. Renaming a type or relation key orphans terms that use it: add the new key, move the terms
  (`kbos vocab import`), then remove the old one.
- No client names or terms here: a client's glossary goes into its own scope (`--scope client:<name>`).

## Verify
`.venv/Scripts/python -m pytest -q quality/tests/unit/test_vocab.py`

## Read next only if needed
- `docs/concepts/vocabulary.md`: how tagging, review and scopes work
Skip: `app/src/kbos/` internals unless you are changing the code
