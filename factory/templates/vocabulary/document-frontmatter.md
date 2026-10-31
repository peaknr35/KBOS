# Document frontmatter: the tags every uploaded document gets

Plain YAML at the top of each markdown note (Obsidian reads it). The document fields are Dublin Core; the term and
relationship fields come from the glossary and `relations.yaml`.

```yaml
---
title: Order fulfilment SOP          # Dublin Core: title
creator: Operations team             # who wrote it
date: 2026-10-29                     # when
type: business-process               # the type of the main term it describes (types.yaml)
source: SOP-014.pdf                  # the original file
subject: [Order Fulfilment, CRM]     # every glossary term it mentions, by official name
term: Order Fulfilment               # the term this document is about (its subject), if any
aliases: [order processing]          # the term's synonyms, so Obsidian links them too
# named relationships (relations.yaml), from `term` to other terms:
realizes: "[[Customer Delivery]]"
accesses: "[[Order Record]]"
---
```

Rules:
- `subject`, `term` and every link target use **official names only**. A name that isn't in the glossary goes to the
  glossary's Proposed table instead.
- One relation key per relationship type; several targets are a list: `accesses: ["[[Order Record]]", "[[Invoice]]"]`.
- Obsidian's graph view then shows the relationships; any tool that reads YAML can query them.
