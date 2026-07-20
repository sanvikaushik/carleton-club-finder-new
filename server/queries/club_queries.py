from __future__ import annotations

import re
from datetime import datetime, timezone
from uuid import uuid4

try:
    from ..db import get_collection
except ImportError:
    from db import get_collection


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _serialize_club(doc: dict, follower_count: int | None = None) -> dict:
    if follower_count is None:
        follower_count = get_collection("favorites").count_documents({"clubId": doc["id"]})
    return {
        "id": doc["id"],
        "name": doc["name"],
        "category": doc["category"],
        "description": doc["description"],
        "meeting_location": doc.get("meeting_location") or doc.get("meetingLocation") or "",
        "contact_email": doc.get("contact_email") or doc.get("contactEmail") or "",
        "social_link": doc.get("social_link") or doc.get("socialLink") or "",
        "image_url": doc.get("image_url") or doc.get("imageUrl") or "",
        "created_at": doc.get("created_at") or doc.get("createdAt") or "",
        "follower_count": int(follower_count),
    }


def get_all_clubs() -> list[dict]:
    clubs = list(get_collection("clubs").find().sort("name", 1))
    fav_counts: dict[str, int] = {}
    for row in get_collection("favorites").find():
        fav_counts[row["clubId"]] = fav_counts.get(row["clubId"], 0) + 1
    return [_serialize_club(club, fav_counts.get(club["id"], 0)) for club in clubs]


def get_club_by_id(club_id: str) -> dict | None:
    doc = get_collection("clubs").find_one({"id": club_id})
    if doc is None:
        return None
    return _serialize_club(doc)


def get_club_tags(club_id: str, limit: int = 5) -> list[str]:
    counts: dict[str, int] = {}
    for event in get_collection("events").find(
        {"clubId": club_id, "$or": [{"status": "active"}, {"status": {"$exists": False}}, {"status": None}]}
    ):
        for tag in event.get("tags") or []:
            counts[tag] = counts.get(tag, 0) + 1
    ordered = sorted(counts.items(), key=lambda item: (-item[1], item[0]))
    return [name for name, _ in ordered[:limit]]


def _slugify(value: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")
    return slug or "new-club"


def _generate_unique_club_id(club_name: str) -> str:
    base_id = f"club-{_slugify(club_name)}"
    candidate_id = base_id
    suffix = 2
    clubs = get_collection("clubs")
    while clubs.find_one({"id": candidate_id}) is not None:
        candidate_id = f"{base_id}-{suffix}"
        suffix += 1
    return candidate_id


def create_club(
    *,
    name: str,
    category: str,
    description: str,
    meeting_location: str,
    contact_email: str,
    social_link: str | None,
    image_url: str | None,
    creator_user_id: str | None = None,
) -> dict:
    club_id = _generate_unique_club_id(name)
    get_collection("clubs").insert_one(
        {
            "id": club_id,
            "name": name,
            "category": category,
            "description": description,
            "meeting_location": meeting_location,
            "contact_email": contact_email,
            "social_link": social_link or "",
            "image_url": image_url or "",
            "created_at": _now(),
        }
    )

    if creator_user_id:
        try:
            from .organizer_queries import upsert_club_membership
        except ImportError:
            from queries.organizer_queries import upsert_club_membership

        upsert_club_membership(creator_user_id, club_id, "owner")

    return get_club_by_id(club_id) or {}


def update_club(
    club_id: str,
    *,
    name: str,
    category: str,
    description: str,
    meeting_location: str,
    contact_email: str,
    social_link: str | None,
    image_url: str | None,
) -> dict | None:
    result = get_collection("clubs").update_one(
        {"id": club_id},
        {
            "$set": {
                "name": name,
                "category": category,
                "description": description,
                "meeting_location": meeting_location,
                "contact_email": contact_email,
                "social_link": social_link or "",
                "image_url": image_url or "",
            }
        },
    )
    if result.matched_count == 0:
        return None
    return get_club_by_id(club_id)


def update_club_image(club_id: str, image_url: str | None) -> dict | None:
    result = get_collection("clubs").update_one({"id": club_id}, {"$set": {"image_url": image_url or ""}})
    if result.matched_count == 0:
        return None
    return get_club_by_id(club_id)


def get_favorite_club_ids(user_id: str) -> list[str]:
    rows = list(get_collection("favorites").find({"userId": user_id}).sort("clubId", 1))
    return [row["clubId"] for row in rows]


def get_club_follower_user_ids(club_id: str) -> list[str]:
    rows = list(get_collection("favorites").find({"clubId": club_id}).sort([("followedAt", 1), ("userId", 1)]))
    return [row["userId"] for row in rows]


def set_club_favorite(user_id: str, club_id: str, favorite: bool) -> list[str]:
    favorites = get_collection("favorites")
    if favorite:
        if favorites.find_one({"userId": user_id, "clubId": club_id}) is None:
            favorites.insert_one({"userId": user_id, "clubId": club_id, "followedAt": _now()})
    else:
        favorites.delete_one({"userId": user_id, "clubId": club_id})
    return get_favorite_club_ids(user_id)
