from __future__ import annotations

try:
    from ..db import get_collection
except ImportError:
    from db import get_collection

try:
    from .club_queries import get_favorite_club_ids
    from .event_queries import get_attending_event_ids
    from .interest_queries import get_user_interest_names
except ImportError:
    from queries.club_queries import get_favorite_club_ids
    from queries.event_queries import get_attending_event_ids
    from queries.interest_queries import get_user_interest_names


def get_user_by_id(user_id: str) -> dict | None:
    doc = get_collection("users").find_one({"id": user_id})
    if doc is None:
        return None

    return {
        "id": doc["id"],
        "name": doc["name"],
        "program": doc.get("program"),
        "email": doc.get("email"),
        "year": doc.get("year"),
        "profileImageUrl": doc.get("profile_image_url"),
        "onboardingCompleted": bool(doc.get("onboarding_completed", True)),
        "interests": get_user_interest_names(user_id),
        "favoriteClubIds": get_favorite_club_ids(user_id),
        "attendingEventIds": get_attending_event_ids(user_id),
    }


def get_all_users() -> list[dict]:
    docs = list(get_collection("users").find().sort("name", 1))
    return [
        {
            "id": doc["id"],
            "name": doc["name"],
            "program": doc.get("program"),
            "email": doc.get("email"),
            "year": doc.get("year"),
            "profileImageUrl": doc.get("profile_image_url"),
            "onboardingCompleted": bool(doc.get("onboarding_completed", True)),
        }
        for doc in docs
    ]


def update_user_profile_image(user_id: str, image_url: str | None) -> dict | None:
    result = get_collection("users").update_one({"id": user_id}, {"$set": {"profile_image_url": image_url}})
    if result.matched_count == 0:
        return None
    return get_user_by_id(user_id)
