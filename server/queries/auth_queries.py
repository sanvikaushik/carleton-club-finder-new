from __future__ import annotations

from datetime import datetime, timezone
from uuid import uuid4

try:
    from ..db import get_collection
except ImportError:
    from db import get_collection


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def get_auth_user_by_email(email: str) -> dict | None:
    import re

    doc = get_collection("users").find_one({"email": email.lower()})
    if doc is None:
        doc = get_collection("users").find_one({"email": {"$regex": f"^{re.escape(email)}$", "$options": "i"}})
    return _auth_doc(doc) if doc else None


def get_auth_user_by_id(user_id: str) -> dict | None:
    doc = get_collection("users").find_one({"id": user_id})
    return _auth_doc(doc) if doc else None


def _auth_doc(doc: dict) -> dict:
    return {
        "id": doc["id"],
        "name": doc["name"],
        "email": doc.get("email"),
        "password_hash": doc.get("password_hash"),
        "program": doc.get("program"),
        "year": doc.get("year"),
        "onboarding_completed": int(bool(doc.get("onboarding_completed", True))),
        "profile_image_url": doc.get("profile_image_url"),
        "created_at": doc.get("created_at") or "",
    }


def create_auth_user(*, full_name: str, email: str, password_hash: str, program: str | None, year: str | None) -> dict:
    user_id = f"user-{uuid4().hex[:12]}"
    created_at = _now()
    get_collection("users").insert_one(
        {
            "id": user_id,
            "name": full_name,
            "email": email.lower(),
            "password_hash": password_hash,
            "program": program,
            "year": year,
            "onboarding_completed": 0,
            "profile_image_url": None,
            "avatar_color": None,
            "is_friend_profile": 0,
            "created_at": created_at,
        }
    )
    try:
        from .privacy_queries import ensure_user_privacy_settings
    except ImportError:
        from queries.privacy_queries import ensure_user_privacy_settings

    ensure_user_privacy_settings(None, user_id)

    return {
        "id": user_id,
        "name": full_name,
        "email": email.lower(),
        "program": program,
        "year": year,
        "onboarding_completed": 0,
        "profile_image_url": None,
        "created_at": created_at,
    }
