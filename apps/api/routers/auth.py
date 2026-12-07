import json
import os
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, UploadFile

from agent.marketplace_port import MarketplaceUnavailable
from agent.mcp_client import ToolError, ToolGateway
from apps.api import db, service
from apps.api.auth import security
from apps.api.schemas.models import Credentials, Me, Register, Session, Settings, Status

router = APIRouter(prefix="/api", tags=["auth"])


async def me_view(user: dict) -> Me:
    connects = None
    try:
        connects = (await ToolGateway("api").call(
            "marketplace", "get_connects_balance",
            {"account_id": service.account(user)}))["connects"]
    except (MarketplaceUnavailable, ToolError):
        pass
    return Me(id=user["id"], email=user["email"], persona=user["persona"],
              settings=json.loads(user["settings"]), connects=connects)


@router.post("/auth/register", response_model=Session)
async def register(body: Register):
    user = security.create_user(body.email.lower(), body.password, body.persona)
    return Session(token=security.issue(user), user=await me_view(user))


@router.post("/auth/login", response_model=Session)
async def login(body: Credentials):
    user = db.one(db.users, email=body.email.lower())
    if not user or not security.check_password(body.password, user["password"]):
        raise HTTPException(401, "wrong email or password")
    return Session(token=security.issue(user), user=await me_view(user))


@router.get("/me", response_model=Me)
async def me(user=Depends(security.current_user)):
    return await me_view(user)


@router.put("/settings", response_model=Me)
async def settings(body: Settings, user=Depends(security.current_user)):
    db.put(db.users, {"id": user["id"]}, {"settings": body.model_dump_json()})
    return await me_view(db.one(db.users, id=user["id"]))


@router.post("/portfolio", response_model=Status)
async def upload(file: UploadFile, user=Depends(security.current_user)):
    """Store an upload; the Portfolio server indexes it incrementally on its next call.

    Uploads are shared by users of the same persona profile in this version.
    """
    name = Path(file.filename or "upload.md").name
    if Path(name).suffix.lower() not in (".md", ".pdf", ".py", ".ts", ".txt", ".sql"):
        raise HTTPException(415, "upload Markdown, PDF, text or code")
    data = await file.read()
    if len(data) > 2_000_000:
        raise HTTPException(413, "file is larger than 2 MB")
    folder = Path(os.getenv("UPLOAD_DIR", "logs/uploads")) / user["persona"]
    folder.mkdir(parents=True, exist_ok=True)
    (folder / name).write_bytes(data)
    return Status(status=f"indexed {name}")
