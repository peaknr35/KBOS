"""The one dictionary (M73 part 2): every allowed value for the people, organisations, meetings and actions tables.

The SQL `CHECK`s in the world migrations are written from these tuples, and
`quality/tests/unit/memory/test_world.py` fails when a migration's list and this file disagree, or when code in
`world/` types one of these values by hand instead of importing it. Add a value here, then a migration.
"""

from __future__ import annotations

# who an action is owed by: "me" = the owner owes it, "them" = the counterparty owes the owner
ACTION_DIRECTIONS = ("me", "them")
ACTION_STATUSES = ("open", "done", "dropped")
# how a person can be recognised besides their name
IDENTIFIER_KINDS = ("email", "phone", "handle")
MEETING_KINDS = ("call", "meeting", "message", "other")
ORG_RELATIONS = ("client", "supplier", "partner", "employer", "other")
INTERACTION_KINDS = ("met", "call", "email", "message", "note")
# where a write came from. Only "owner" writes directly; everything else becomes a proposal (P1, P7)
SOURCES = ("owner", "email", "calendar", "transcript", "ai", "import", "memory")
PROPOSAL_KINDS = ("new_person", "change_person", "same_person", "new_action", "new_meeting")
PROPOSAL_STATUSES = ("pending", "accepted", "rejected")

OPEN, DONE, DROPPED = ACTION_STATUSES
PENDING, ACCEPTED, REJECTED = PROPOSAL_STATUSES
OWNER = SOURCES[0]
MEMORY = SOURCES[-1]

# table.column → its allowed values (the drift test reads this)
CHECKS = {
    "world_identifiers.kind": IDENTIFIER_KINDS,
    "world_orgs.relation": ORG_RELATIONS,
    "world_meetings.kind": MEETING_KINDS,
    "world_actions.direction": ACTION_DIRECTIONS,
    "world_actions.status": ACTION_STATUSES,
    "world_actions.source": SOURCES,
    "world_interactions.kind": INTERACTION_KINDS,
    "world_proposals.kind": PROPOSAL_KINDS,
    "world_proposals.status": PROPOSAL_STATUSES,
    "world_proposals.source": SOURCES,
}


def check(column: str) -> str:
    """The SQL CHECK clause for one column, e.g. `CHECK (status IN ('open','done','dropped'))`."""
    col = column.split(".", 1)[1]
    return f"CHECK ({col} IN ({','.join(repr(v) for v in CHECKS[column])}))"

EMAIL_SRC, TRANSCRIPT_SRC = SOURCES[1], SOURCES[3]
# how the owner sorts mail (M73 part 6); learned from their corrections, kept in a rules file, not the database
EMAIL_LABELS = ("important", "later", "ignore")
NEW_SENDER = "new"
