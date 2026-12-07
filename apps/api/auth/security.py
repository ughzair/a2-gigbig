"""Users, password hashing and signed session tokens."""
from __future__ import annotations

import hashlib
import hmac
import json
import os
import secrets
import time
import uuid

import jwt
from fastapi import Header, HTTPException, Query

from apps.api import db
from gigsim.taxonomy import PERSONAS
from mcp_servers.common import secret


def hash_password(password: str, salt: str | None = None) -> str:
    salt = salt or secrets.token_hex(8)
    digest = hashlib.scrypt(password.encode(), salt=salt.encode(), n=2**14, r=8, p=1).hex()
    return f"{salt}${digest}"


def check_password(password: str, stored: str) -> bool:
    return hmac.compare_digest(hash_password(password, stored.split("$")[0]), stored)


def default_settings(persona: str) -> dict:
    p = PERSONAS[persona]
    return {"profile": {"hourly_rate": p["hourly_rate"], "min_budget": p["min_budget"],
                        "weekly_connects": p["weekly_connects"], "name": p["name"]},
            "autonomy": "ask", "searches": [""], "marketplace": "gigsim", "onboarded": False}


def create_user(email: str, password: str, persona: str) -> dict:
    if db.one(db.users, email=email):
        raise HTTPException(409, "email already registered")
    uid = uuid.uuid4().hex[:12]
    db.put(db.users, {"id": uid}, {"email": email, "password": hash_password(password),
                                   "persona": persona,
                                   "settings": json.dumps(default_settings(persona))})
    return db.one(db.users, id=uid)


def issue(user: dict) -> str:
    return jwt.encode({"sub": user["id"], "exp": time.time() + 7 * 86400},
                      secret().ljust(32, b"."), algorithm="HS256")


def current_user(authorization: str = Header(default=""),
                 token: str = Query(default="")) -> dict:
    raw = token or authorization.removeprefix("Bearer ")
    try:
        uid = jwt.decode(raw, secret().ljust(32, b"."), algorithms=["HS256"])["sub"]
    except jwt.PyJWTError:
        raise HTTPException(401, "please sign in") from None
    user = db.one(db.users, id=uid)
    if not user:
        raise HTTPException(401, "please sign in")
    return user


def seed_reviewer() -> None:
    email = os.getenv("REVIEWER_EMAIL")
    password = os.getenv("REVIEWER_PASSWORD")
    if email and password and not db.one(db.users, email=email):
        user = create_user(email, password, os.getenv("REVIEWER_PERSONA", "ai_engineer"))
        settings = json.loads(user["settings"]) | {"onboarded": True}
        db.put(db.users, {"id": user["id"]}, {"settings": json.dumps(settings)})
