"""The tool gateway for code mode (M51): scripts running in the sandbox call KBOS tools here.

Not behind the API token: each call carries a one-time token made for one running script (tools/codemode.py), which
only allows the tools that agent may use, never one that needs approval, at most 20 calls in 30 seconds."""

from __future__ import annotations

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

router = APIRouter()


class CallIn(BaseModel):
    token: str = Field(min_length=16, max_length=200)
    tool: str = Field(min_length=1, max_length=120)
    args: dict = Field(default_factory=dict)


@router.post("/api/tool-gateway/call")
async def call(body: CallIn, request: Request):
    from ..tools.codemode import GatewayError, gateway_call
    try:
        return await gateway_call(request.app.state.services, body.token, body.tool, body.args)
    except GatewayError as exc:
        return JSONResponse({"error": str(exc)}, status_code=exc.status)
    except Exception as exc:  # noqa: BLE001 - a failing tool becomes the script's error, never a server crash
        return JSONResponse({"error": f"{body.tool} failed: {str(exc)[:300]}"}, status_code=500)
