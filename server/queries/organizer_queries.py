from __future__ import annotations

from datetime import datetime, timezone
from uuid import uuid4

try:
    from ..db import get_collection
except ImportError:
    from db import get_collection


ROLE_PRIORITY = {"member": 0, "admin": 1, "owner": 2}
EVENT_MANAGER_ROLES = {"owner", "admin"}


def _now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def upsert_club_membership(user_id: str, club_id: str, role: str) -> dict:
    normalized_role = role if role in ROLE_PRIORITY else "member"
    memberships = get_collection("club_memberships")
    existing = memberships.find_one({"userId": user_id, "clubId": club_id})

    if existing is None:
        membership_id = f"cm_{uuid4().hex[:12]}"
        memberships.insert_one(
            {
                "id": membership_id,
                "userId": user_id,
                "clubId": club_id,
                "role": normalized_role,
                "createdAt": _now_iso(),
            }
        )
    else:
        membership_id = existing["id"]
        upgraded_role = normalized_role
        if ROLE_PRIORITY.get(existing.get("role"), 0) > ROLE_PRIORITY.get(normalized_role, 0):
            upgraded_role = existing["role"]
        memberships.update_one({"id": membership_id}, {"$set": {"role": upgraded_role}})

    row = memberships.find_one({"userId": user_id, "clubId": club_id})
    if not row:
        return {}
    return {
        "id": row["id"],
        "user_id": row.get("userId") or row.get("user_id"),
        "club_id": row.get("clubId") or row.get("club_id"),
        "role": row["role"],
        "created_at": row.get("createdAt") or row.get("created_at"),
    }


def get_membership_role(user_id: str | None, club_id: str) -> str | None:
    if not user_id:
        return None

    row = get_collection("club_memberships").find_one({"userId": user_id, "clubId": club_id})
    return row["role"] if row else None


def can_manage_club_events(user_id: str | None, club_id: str) -> bool:
    role = get_membership_role(user_id, club_id)
    return role in EVENT_MANAGER_ROLES


def can_edit_club(user_id: str | None, club_id: str) -> bool:
    role = get_membership_role(user_id, club_id)
    return role == "owner"


def list_club_memberships(club_id: str) -> list[dict]:
    memberships = list(get_collection("club_memberships").find({"clubId": club_id}))
    user_ids = [m.get("userId") or m.get("user_id") for m in memberships]
    users_by_id = {
        u["id"]: u
        for u in get_collection("users").find({"id": {"$in": [uid for uid in user_ids if uid]}})
    }

    role_rank = {"owner": 0, "admin": 1}

    def sort_key(membership: dict) -> tuple:
        user = users_by_id.get(membership.get("userId") or membership.get("user_id"), {})
        name = membership.get("name") or user.get("name") or ""
        return (role_rank.get(membership.get("role"), 2), name.lower())

    results = []
    for membership in sorted(memberships, key=sort_key):
        user_id = membership.get("userId") or membership.get("user_id")
        user = users_by_id.get(user_id, {})
        results.append(
            {
                "id": membership["id"],
                "user_id": user_id,
                "club_id": membership.get("clubId") or membership.get("club_id"),
                "role": membership["role"],
                "created_at": membership.get("createdAt") or membership.get("created_at"),
                "name": membership.get("name") or user.get("name"),
                "email": membership.get("email") or user.get("email"),
                "program": membership.get("program") or user.get("program"),
                "year": membership.get("year") or user.get("year"),
            }
        )
    return results


def get_managed_clubs_for_user(user_id: str) -> list[dict]:
    memberships = list(
        get_collection("club_memberships").find(
            {"userId": user_id, "role": {"$in": ["owner", "admin"]}}
        )
    )
    if not memberships:
        return []

    club_ids = [m["clubId"] for m in memberships if m.get("clubId")]
    role_by_club = {m["clubId"]: m["role"] for m in memberships if m.get("clubId")}
    clubs = list(get_collection("clubs").find({"id": {"$in": club_ids}}))

    results = []
    for club in clubs:
        club_id = club["id"]
        follower_count = get_collection("favorites").count_documents({"clubId": club_id})
        active_event_count = get_collection("events").count_documents(
            {
                "clubId": club_id,
                "$or": [{"status": "active"}, {"status": None}, {"status": {"$exists": False}}],
            }
        )
        results.append(
            {
                "id": club_id,
                "name": club.get("name"),
                "category": club.get("category"),
                "description": club.get("description"),
                "meeting_location": club.get("meetingLocation") or club.get("meeting_location"),
                "contact_email": club.get("contactEmail") or club.get("contact_email"),
                "social_link": club.get("socialLink") or club.get("social_link"),
                "image_url": club.get("imageUrl") or club.get("image_url"),
                "created_at": club.get("createdAt") or club.get("created_at"),
                "role": role_by_club.get(club_id),
                "follower_count": follower_count,
                "active_event_count": active_event_count,
            }
        )

    results.sort(key=lambda item: (item.get("name") or "").lower())
    return results
