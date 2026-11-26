---
kbos: system
---
# {folder}/ — {label}

One job: {job}

- **Pages:** {count}. **Written by:** {writer}.
- **Frontmatter:** `title`, `type: {type}`, `summary`, `sources` (document ids), `created`, `updated`.
- **When to look here:** {when}

## Find a page
Search, don't list: `kbos ask "…"`, MCP `search_knowledge` / `wiki_page "<title>"`, or Obsidian search. Listing this
folder or reading `_index/` loads thousands of entries. By letter, for people: `_index/` (start at `index.md`).

## Start with (most linked)
{entry_points}

## Human check
{check}

## Load / Skip
| Load | Skip |
|---|---|
| this file, the pages search returns | `_index/`, the whole folder, other folders |

## Work here (the contract)
- **Load:** this file, then the one template you will copy.
- **Skip:** `../blueprint/`, `../next-yes/`, `../spec/`, `../troubleshooting/` and the other sibling folders; anything this guide doesn't name.
- **Process:**
    1. Copy the template to where the new thing lives; never fill a template in place.
    2. Changing a template changes every future copy: check one existing copy still makes sense.
    3. Run `python ops/scripts/check_icm.py`.
- **Outputs:** a copy somewhere else (or one improved template).
- **Human check:** The owner opens one fresh copy: every placeholder is obvious, and nothing personal is in the template.
