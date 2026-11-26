"""The people in your work (M73 part 2): people, organisations, meetings and what's owed, both ways.

`vocab` is the one dictionary of allowed values; `store.World` is the one gate every write goes through (the owner's
word applies, everything else is a proposal); `rollup` is the owner-only view across company workspaces.
"""

from .store import Ambiguous, NotFound, World, Written

__all__ = ["Ambiguous", "NotFound", "World", "Written"]
