"""The shared board API: cards, moves, comments, people. Works with the owner token or a person's board-only token
(auth.board_person); a board token opens nothing else in KBOS."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel

from ..board import STATUSES, BoardError, Forbidden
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


class EditIn(BaseModel):
    title: str | None = None
    brief: str | None = None
    done_when: str | None = None
    project: str | None = None
    due_on: str | None = None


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


def _owner(me: dict) -> None:
    if me["role"] != "owner":
        raise HTTPException(403, "only the owner manages people")


@router.get("/me")
def me(person: dict = Depends(board_person)):
    return {k: person[k] for k in ("id", "name", "kind", "role")}


@router.get("")
def board(request: Request, status: str | None = None, mine: bool = False, person: dict = Depends(board_person)):
    b = _board(request)
    cards = b.list(status=status, person=person["name"] if mine else None)
    return {"statuses": list(STATUSES), "cards": cards, "people": [{k: p[k] for k in ("id", "name", "kind", "role", "persona")}
                                                                   for p in b.people()],
            "waiting_on_you": len(b.waiting_on_owner()) if person["role"] == "owner" else 0}


@router.post("/cards")
def add(body: CardIn, request: Request, person: dict = Depends(board_person)):
    return _do(_board(request).add, body.title, brief=body.brief, done_when=body.done_when, assignee=body.assignee,
               by=person["id"], labels=body.labels, status=body.status, project=body.project, due_on=body.due_on)


@router.get("/cards/{card_id}")
def get(card_id: str, request: Request, _: dict = Depends(board_person)):
    c = _board(request).get(card_id)
    if not c:
        raise HTTPException(404, "no such card")
    return c


@router.patch("/cards/{card_id}")
def edit(card_id: str, body: EditIn, request: Request, person: dict = Depends(board_person)):
    return _do(_board(request).edit, card_id, by=person["id"], **body.model_dump())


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
def share(card_id: str, request: Request, _: dict = Depends(board_person)):
    """The message to send a person yourself (copy, email or WhatsApp link). KBOS sends nothing."""
    b = _board(request)
    c = _do(b._need_card, card_id)
    who = b.person(c["assignee_id"]) if c["assignee_id"] else None
    return {"text": b.share_text(card_id), "to": who["name"] if who else None, "contact": who["contact"] if who else ""}


@router.get("/people")
def people(request: Request, _: dict = Depends(board_person)):
    return _board(request).people()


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
