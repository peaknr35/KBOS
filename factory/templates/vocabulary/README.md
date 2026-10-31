# A business vocabulary for any ICM workspace (with or without KBOS)

Hand this folder to anyone who wants every document tagged and cross-linked with the same terms. It's a controlled
vocabulary (one official name per term, plus its synonyms: the SKOS fields) and an ontology (the kinds of things and
the relationships allowed between them: ArchiMate's types and relations, simplified).

## What to copy
| File | Where it goes in their workspace | Role |
|---|---|---|
| `factory/config/vocabulary/types.yaml` (KBOS) | their factory / `_system/` folder | the kinds of terms. Stable: every client reads it |
| `factory/config/vocabulary/relations.yaml` (KBOS) | next to it | the named relationships and the types each may join |
| `glossary-template.md` (here) | their product folder, one per client | the client's terms. Grows with approval |
| `document-frontmatter.md` (here) | their factory folder | the tags every uploaded document gets |

Factory vs product: the types and relations are the same for everyone (version them: `version:` at the top); each
client's glossary is their own and never mixes with another's.

## The rules that keep it consistent
1. **Tag only with glossary terms.** The AI writes the official name (`pref_label`), whatever word the document used.
2. **New terms are proposed, not used.** Anything not in the glossary goes into the "Proposed" table with the document,
   the sentence and why its type was guessed. A person approves it, and only then does it tag anything.
3. **One label, one meaning.** A synonym may belong to one term only, per client.
4. **Relationships use the named verbs** from `relations.yaml` and must fit their types (a data object doesn't "serve").
5. **Mark how a tag was made:** `EXTRACTED` (the word is in the text) or `INFERRED` (the AI's judgement, with a
   confidence). Check the inferred ones first.

## In KBOS
`kbos vocab import glossary.yaml --scope client:<name>` loads a glossary; imports into that client's project are
tagged automatically, and proposed terms wait in Today's review. See `docs/concepts/vocabulary.md`.
