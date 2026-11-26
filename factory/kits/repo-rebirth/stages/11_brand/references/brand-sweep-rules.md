# Brand Sweep Rules (Stage 11)

What counts as a leftover reference to the original.

## Must catch

### Exact matches (case-insensitive)
Original product name, as written in listing/README.

### Fuzzy matches
Edit distance ≤ 2 after normalization (lowercase, strip punctuation, strip
whitespace). Catches: "Repli-Co" when source was "Repli Co". Requires
human confirmation — never auto-apply.

### URL and domain leftovers
Any URL whose host contains the original product name or one of its
aliases. Also catches shortlinks that resolve to the original domain
(the sweep script optionally resolves known shortener domains without
executing anything).

### Package identity
- `package.json` `"name"`, `"author"`, `"repository"`, `"homepage"`, `"bugs"`
- `pyproject.toml` `[project]` name, authors, urls
- `Cargo.toml` `[package]` name, authors, repository
- `composer.json`, `gemspec`, `*.cabal` equivalents

### Asset filenames
- `favicon.*`, `apple-touch-icon.*`, `logo*`, `brand-*`
- Open Graph image references in HTML
- Social card paths

### Comments
- `TODO` / `FIXME` / `NOTE` lines referencing the original
- Docstrings mentioning the original by name
- CHANGELOG.md historical mentions (keep provenance in CLEAN_ROOM_CERT,
  strip from CHANGELOG)

### Commit history (if git exists in rebuild)
- Commit messages referencing the original
- Author lines pointing to the original's maintainers

### Trade dress edge cases
- Color values matching the original's signature palette exactly (if
  stage 05 reconciled tokens, this should be a no-op; sweep flags any
  that slipped through)
- Font declarations identical to the original's custom font

## Must NOT catch

- Generic category terms ("note", "dashboard", "cli" — these are not names)
- Standard licenses, dep names, standard HTTP paths
- The user's own name or the rebuild's new name
- Historical mention inside `CLEAN_ROOM_CERT.md` (where provenance belongs)

## Replacement strategy

- Exact match → replace with new name (safe, auto-apply)
- Fuzzy match → surface to user, never auto-apply
- URL → replace host with new domain, preserve path structure
- Package identity → replace, update version to `0.1.0`
- Asset filename → rename and update references
- Comments → delete the reference, keep the surrounding comment if it has
  non-identifying content

## Sweep exit criteria
`sweep-findings.csv` empty AND the clean-room cert is signed. Only then can
stage 13 proceed.
