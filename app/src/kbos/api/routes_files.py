"""Telegram storage (M15): list stored files, upload one, download one, back up the database now."""

from __future__ import annotations

import shutil
import tempfile
from pathlib import Path

from fastapi import APIRouter, BackgroundTasks, Depends, File, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse

from ..jobs import Job
from ..storage_remote import StorageDisabled, backup_db, store_for
from .auth import Caller, caller, personal_only

router = APIRouter(prefix="/api/files", dependencies=[Depends(personal_only)])


def _store(request: Request):
    return store_for(request.app.state.services)


@router.get("")
def list_files(request: Request, _: Caller = Depends(caller), kind: str | None = None, limit: int = 200):
    st = _store(request)
    return {"status": st.status(), "files": st.list(kind, min(limit, 1000))}


@router.post("")
def upload(request: Request, file: UploadFile = File(...), _: Caller = Depends(caller)):
    svc, st = request.app.state.services, _store(request)
    if not st.enabled:
        raise HTTPException(409, "Telegram storage is off — set " + ", ".join(st.status()["missing"]) + " in .env")
    name = Path(file.filename or "upload.bin").name
    with tempfile.TemporaryDirectory(dir=st._tmp_dir()) as d:
        tmp = Path(d) / name
        with tmp.open("wb") as w:
            shutil.copyfileobj(file.file, w)
        with Job(svc, f"Upload {name} to Telegram", total=1, unit="chunks", kind="storage") as job:
            try:
                rec = st.upload_file(tmp, name=name, on_chunk=lambda i, t: job.progress(i, total=t, force=True))
            except StorageDisabled as exc:
                raise HTTPException(409, str(exc)) from exc
    rec.pop("chunks", None)
    return rec


@router.get("/{file_id}")
def download(file_id: str, request: Request, background: BackgroundTasks, _: Caller = Depends(caller)):
    st = _store(request)
    f = st.get(file_id)
    if not f:
        raise HTTPException(404, "file not found")
    if not st.enabled:
        raise HTTPException(409, "Telegram storage is off — set " + ", ".join(st.status()["missing"]) + " in .env")
    d = Path(tempfile.mkdtemp(dir=st._tmp_dir()))
    background.add_task(shutil.rmtree, d, True)
    out = st.restore_to(file_id, d / Path(f["name"]).name)
    return FileResponse(out, filename=out.name, media_type="application/octet-stream")


@router.post("/backup")
def backup_now(request: Request, _: Caller = Depends(caller)):
    st = _store(request)
    if not st.enabled:
        raise HTTPException(409, "Telegram storage is off — set " + ", ".join(st.status()["missing"]) + " in .env")
    rec = backup_db(request.app.state.services)
    return {"id": rec and rec["id"], "name": rec and rec["name"], "size": rec and rec["size"]}
