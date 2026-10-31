"""Context Lab (M34): the same question under different context strategies, measured.

Not the adapter lab (lab/, M30, which trains local models). A suite is a folder: `documents/` (the corpus), optional
`contracts/` (an ICM folder's identity, rules and examples: the treatment in a with-vs-without test), optional
`distractors/` (archived policies, drafts, conflicts a perturbation can add) and `tasks.yaml` (questions, the
documents a person would select, and the answer key). The answer key never enters a request. Every run is saved
under data/runs/<ctx-id>/ and graded by code, never by a model.
"""

from __future__ import annotations


class LabError(ValueError):
    """A suite, a strategy or a run that can't be used as asked (the message says why)."""


ANSWER_MARK = "Respond with a LAB ANSWER JSON"    # the stub provider recognises Context Lab requests by this line
