"""The shared board API: cards, moves, comments, people. Works with the owner token or a person's board-only token
(auth.board_person); a board token opens nothing else in KBOS."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel

from ..board import DELIVERABLES, STATUSES, BoardError, Forbidden
from .auth import board_person

router = APIRouter(prefix="/api/board")


class CardIn(BaseModel):
    title: str
    brief: str = ""
    done_when: str = ""
    assignee: str | None = None
    labels: list[str] = []
    status: str = "inbox"
    project: str = ""
    due_on: str | None = None
    deliverable: str = "report"
    rubrics: list[str] = []


class EditIn(BaseModel):
    title: str | None = None
    brief: str | None = None
    done_when: str | None = None
    project: str | None = None
    due_on: str | None = None
    deliverable: str | None = None
    rubrics: list[str] | None = None


class MoveIn(BaseModel):
    status: str


class CommentIn(BaseModel):
    body: str


class LabelIn(BaseModel):
    add: list[str] = []
    remove: list[str] = []


class AssignIn(BaseModel):
    assignee: str | None = None


class PersonIn(BaseModel):
    name: str
    kind: str = "human"
    persona: str = ""
    contact: str = ""
    role: str = "member"


def _board(request: Request):
    return request.app.state.services.board


def _do(fn, *a, **k):
    try:
        out = fn(*a, **k)
    except Forbidden as exc:
        raise HTTPException(403, str(exc))
    except BoardError as exc:
        raise HTTPException(404 if str(exc).startswith("no card") else 400, str(exc))
    return out


def _visible(b, me: dict, card_id: str) -> dict:
    """A teammate sees only their own cards: agent results quote the owner's notes."""
    c = b.get(card_id)
    if not c:
        raise HTTPException(404, "no such card")
    if me["role"] != "owner" and not b.visible_to(me, c):
        raise HTTPException(404, "no such card")
    return c


def _owner(me: dict) -> None:
    if me["role"] != "owner":
        raise HTTPException(403, "only the owner manages people")


@router.get("/me")
def me(person: dict = Depends(board_person)):
    return {k: person[k] for k in ("id", "name", "kind", "role")}


@router.get("")
def board(request: Request, status: str | None = None, mine: bool = False, person: dict = Depends(board_person)):
    b = _board(request)
    cards = b.list(status=status, person=person["name"] if mine or person["role"] != "owner" else None)
    from ..runtime.rubrics import list_rubrics
    return {"statuses": list(STATUSES), "deliverables": list(DELIVERABLES), "rubrics": list_rubrics(), "cards": cards, "people": [{k: p[k] for k in ("id", "name", "kind", "role", "persona")}
                                                                   for p in b.people()],
            "waiting_on_you": len(b.waiting_on_owner()) if person["role"] == "owner" else 0}


@router.post("/cards")
def add(body: CardIn, request: Request, person: dict = Depends(board_person)):
    return _do(_board(request).add, body.title, brief=body.brief, done_when=body.done_when, assignee=body.assignee,
               by=person["id"], labels=body.labels, status=body.status, project=body.project, due_on=body.due_on,
               deliverable=body.deliverable, rubrics=body.rubrics)


@router.get("/cards/{card_id}")
def get(card_id: str, request: Request, person: dict = Depends(board_person)):
    return _visible(_board(request), person, card_id)


@router.get("/cards/{card_id}/context")
def context(card_id: str, request: Request, person: dict = Depends(board_person)):
    """What the rest of KBOS knows about this card: notes, memories, wiki, decisions, related cards, past runs.
    Your second brain, so the owner only: a teammate's board token sees the card, not your notes."""
    if person["role"] != "owner":
        raise HTTPException(403, "context comes from the owner's notes and memory")
    return _do(_board(request).context, card_id)


@router.post("/from-insight/{insight_id}")
def from_insight(insight_id: int, request: Request, person: dict = Depends(board_person)):
    """Turn a sleep insight (theme, stale thread, due decision) into an Inbox card, once."""
    if person["role"] != "owner":
        raise HTTPException(403, "only the owner turns insights into cards")
    return _do(_board(request).from_insight, insight_id, by=person["id"])


@router.patch("/cards/{card_id}")
def edit(card_id: str, body: EditIn, request: Request, person: dict = Depends(board_person)):
    return _do(_board(request).edit, card_id, by=person["id"], **body.model_dump())


@router.post("/cards/{card_id}/draft")
def draft(card_id: str, request: Request, person: dict = Depends(board_person)):
    """Fill in the card's missing questions, constraints and Done when (from your notes, so the owner only)."""
    if person["role"] != "owner":
        raise HTTPException(403, "drafting reads the owner's notes and memory")
    return _do(_board(request).draft, card_id, by=person["id"])


@router.post("/cards/{card_id}/move")
def move(card_id: str, body: MoveIn, request: Request, person: dict = Depends(board_person)):
    return _do(_board(request).move, card_id, body.status, by=person["id"])


@router.post("/cards/{card_id}/comments")
def comment(card_id: str, body: CommentIn, request: Request, person: dict = Depends(board_person)):
    return _do(_board(request).comment, card_id, body.body, by=person["id"])


@router.post("/cards/{card_id}/labels")
def labels(card_id: str, body: LabelIn, request: Request, person: dict = Depends(board_person)):
    return _do(_board(request).label, card_id, add=body.add, remove=body.remove, by=person["id"])


@router.post("/cards/{card_id}/assign")
def assign(card_id: str, body: AssignIn, request: Request, person: dict = Depends(board_person)):
    return _do(_board(request).assign, card_id, body.assignee, by=person["id"])


@router.get("/cards/{card_id}/share")
def share(card_id: str, request: Request, person: dict = Depends(board_person)):
    """The message to send a person yourself (copy, email or WhatsApp link). KBOS sends nothing."""
    b = _board(request)
    c = _visible(b, person, card_id)
    who = b.person(c["assignee_id"]) if c["assignee_id"] else None
    return {"text": b.share_text(card_id), "to": who["name"] if who else None, "contact": who["contact"] if who else ""}


@router.get("/people")
def people(request: Request, person: dict = Depends(board_person)):
    out = _board(request).people()
    return out if person["role"] == "owner" else [{k: p[k] for k in ("id", "name", "kind", "role")} for p in out]   # no contacts


@router.post("/people")
def add_person(body: PersonIn, request: Request, me: dict = Depends(board_person)):
    _owner(me)
    return _do(_board(request).add_person, body.name, kind=body.kind, persona=body.persona, contact=body.contact, role=body.role)


@router.post("/people/{name}/token")
def token(name: str, request: Request, me: dict = Depends(board_person)):
    """A board-only token for a teammate. Shown once; KBOS keeps only its hash."""
    _owner(me)
    return {"name": name, "token": _do(_board(request).issue_token, name)}


@router.delete("/people/{name}/token")
def revoke(name: str, request: Request, me: dict = Depends(board_person)):
    _owner(me)
    _do(_board(request).revoke, name)
    return {"name": name, "revoked": True}
