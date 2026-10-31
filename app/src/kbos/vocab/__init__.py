"""The business vocabulary (M31): one official name per term, with synonyms, a type and named relationships, per scope.

The starter pack (term types after ArchiMate and schema.org, named relations) is factory reference in
`factory/config/vocabulary/`; each glossary is product, in the database, one per scope (global, client:, project:).
`store` holds terms and links, `tagger` tags documents with them, `validate` checks types and relations.
"""

from __future__ import annotations

import re

from . import store
from .validate import VocabError

__all__ = ["VocabError", "query_variants", "store"]


def query_variants(conn, query: str, scope: str = "global", limit: int = 3) -> list[str]:
    """The question rewritten with the other names of each term it uses ("salesforce pipeline" → "CRM pipeline"),
    so search finds documents that use the official name or another synonym. Empty when it names no term."""
    from .tagger import find_terms
    try:
        found = find_terms(conn, query, store.scopes_for(scope))
    except Exception:  # noqa: BLE001 - before migration 0020, or no vocabulary: search as written
        return []
    out: list[str] = []
    for tid in found:
        t = store.get(conn, tid)
        labels = [t["pref_label"], *t["alt_labels"]]
        used = next((lab for lab in labels if re.search(rf"(?i)\b{re.escape(lab)}\b", query)), None)
        if not used:
            continue
        for other in labels:
            if other.lower() != used.lower():
                v = re.sub(rf"(?i)\b{re.escape(used)}\b", other, query)
                if v not in out:
                    out.append(v)
            if len(out) >= limit:
                return out
    return out
