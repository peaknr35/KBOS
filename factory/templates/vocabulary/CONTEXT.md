# factory/templates/vocabulary/ — a business vocabulary to hand to anyone (with or without KBOS)

## Purpose
The portable version of KBOS's vocabulary approach: a glossary template, the document frontmatter convention and the
rules. Copied into another workspace; KBOS itself reads `factory/config/vocabulary/` and the database instead.

## Start here
- `README.md`: what to copy where (factory vs product) and the five rules

## File map
| File | Owns |
|---|---|
| `README.md` | the approach, what to copy, the rules |
| `glossary-template.md` | one client's glossary: approved terms, relationships, proposed terms with why |
| `document-frontmatter.md` | the tags every document gets (Dublin Core + term + named links) |

## Inputs → outputs
Nothing reads these at runtime. The types and relations they refer to are `factory/config/vocabulary/*.yaml` (one
home: copy those files, don't duplicate them here).

## Invariants
- No client data in the template.

## Verify
`python ops/scripts/check_icm.py`

## Read next only if needed
- `docs/concepts/vocabulary.md`
Skip: `app/`
