# Your business vocabulary: the same words for the same things, everywhere

When different documents call one thing "Salesforce", "the CRM" and "the customer system", search misses half of
them, the wiki makes three pages, and an AI writing for you mixes the names. A **vocabulary** fixes that:

- one **official name** per term, with its **synonyms**;
- a **type** for each term;
- **named relationships** between terms.

KBOS then tags every document with it, and the wiki, search and your agents use the official names.

## The pieces
| | What | Where |
|---|---|---|
| **Types** | the kinds of things a term can be. The core is ArchiMate's business, application and technology layers (business process, application component, data object…), plus person, organization, place, product and concept | `factory/config/vocabulary/types.yaml` |
| **Relations** | the named relationships (serves, realizes, accesses, triggers, flows-to, assigned-to, composed-of…) and which types each may join | `factory/config/vocabulary/relations.yaml` |
| **A glossary** | the terms themselves, in SKOS fields: official name (`pref_label`), synonyms (`alt_labels`), definition, broader, related | in KBOS's database, one per scope |

The types and relations are the stable rules every glossary follows (factory). They carry a `version`, and each term
records the version it was made under. Each glossary is product. The **global** glossary is yours. A
**`client:<name>`** or **`project:<name>`** glossary is used only for that client's or project's documents and never
leaks into another's: the same name can mean different things to two clients.

## Start
```
kbos vocab import factory/config/vocabulary/glossary.example.yaml --scope client:acme   # or your own file
kbos vocab add "Order Fulfilment" --type business-process --alt "order processing, fulfillment" --scope client:acme
kbos vocab list --scope client:acme
kbos vocab show salesforce
```
Each import or add re-tags the documents that already use the term.

## What happens on import
A document's scope comes from its project label (the folder it was imported from). It sees the global glossary plus
the `project:` / `client:` glossary of that name. Then, by code alone (no model, no cost):
1. **Tagged with every term it names,** by official name or synonym, case and hyphens aside. These tags are
   `EXTRACTED`, because the word is in the text.
2. **Typed links in its frontmatter are checked.** For example `term: Order Fulfilment` with
   `accesses: "[[Order Record]]"`. A link that isn't a named relation, or doesn't fit the two types (a data object
   can't "serve"), is refused, and the refusal says why.
3. **Names nothing covers become proposed terms.** This only applies to names the document uses at least twice, and
   only in a scope that has a glossary. Each one waits in **Today → Your vocabulary** with the document, the sentence,
   and why KBOS guessed that type ("ends in *Process*"). It tags nothing until you approve it. Approving re-tags the
   documents it was seen in, so tagging never waits on you. A scope stops collecting proposals at 300 waiting.

Optional, with a model: `kbos vocab tag --infer` lets the model add `INFERRED` tags (with a confidence) for documents
that are about a term without using its words. It sees only the part of the glossary retrieved for that document,
never all of it, and may pick only from that part.

## Where the vocabulary shows up
- **Search:** a question that uses a synonym also searches with the official name and the other synonyms.
- **The wiki:**
  - pages are titled by the official name and get `aliases:` and `term_type:` in their frontmatter, so Obsidian
    links the synonyms too;
  - the compiler is shown the terms the source touches.
- **Agents:** the MCP tool `vocabulary` gives any connected AI the official name, type, definition, synonyms and
  relationships. When a term isn't in the vocabulary, it says so instead of guessing.
- **The graph:** `kbos vocab graph` turns terms, tagged documents and named relationships into a graph. Every edge
  is marked `EXTRACTED` or `INFERRED`, and the graph tools explore it (`kbos graph ask --graph vocab-global "…"`).

## Without KBOS
`factory/templates/vocabulary/` is the same approach as plain files for any workspace: a glossary template, the
document frontmatter convention and the rules.

## Why it's built this way
- **Retrieve only the relevant part of the glossary,** never the whole thing. In *Ontology-Guided,
  Deduplication-Aware Extraction* (arXiv 2607.28662) this cut prompt size by 94%.
- **Normalise aliases.** In the same paper, search recall rose from 70% to 95%.
- **Flag new types for review** instead of letting each run invent labels.
- **Record how each tag was made** (extracted vs inferred), as graphify already does.
