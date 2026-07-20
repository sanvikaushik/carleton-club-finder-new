from __future__ import annotations

from datetime import datetime, timezone
from uuid import uuid4

try:
    from ..db import get_collection
except ImportError:
    from db import get_collection


INTEREST_OPTIONS = [
    "Tech",
    "Entrepreneurship",
    "Cultural",
    "Gaming",
    "Sports",
    "Academic",
    "Arts",
    "Volunteering",
    "Debate",
    "Music",
]

INTEREST_KEYWORDS = {
    "Tech": {"tech", "ai", "coding", "computer", "engineering", "robotics", "data"},
    "Entrepreneurship": {"startup", "entrepreneurship", "business", "innovation", "career"},
    "Cultural": {"culture", "cultural", "community", "language", "global"},
    "Gaming": {"gaming", "game", "esports", "board", "tabletop"},
    "Sports": {"sports", "fitness", "soccer", "basketball", "hockey", "wellness"},
    "Academic": {"academic", "research", "study", "learning", "science", "math"},
    "Arts": {"art", "arts", "design", "creative", "writing", "theatre", "film"},
    "Volunteering": {"volunteer", "service", "charity", "outreach", "community"},
    "Debate": {"debate", "policy", "speaking", "politics", "model", "argument"},
    "Music": {"music", "band", "choir", "concert", "song", "instrument"},
}


def get_interest_options() -> list[str]:
    return INTEREST_OPTIONS[:]


def get_interest_keywords() -> dict[str, set[str]]:
    return {name: set(values) for name, values in INTEREST_KEYWORDS.items()}


def get_user_interest_names(user_id: str) -> list[str]:
    rows = list(
        get_collection("user_interests").find({"userId": user_id}).sort([("createdAt", 1), ("interestName", 1)])
    )
    return [row["interestName"] for row in rows]


def replace_user_interests(user_id: str, interest_names: list[str]) -> list[str]:
    normalized = []
    seen = set()
    valid = set(INTEREST_OPTIONS)
    for interest_name in interest_names:
        if interest_name not in valid or interest_name in seen:
            continue
        seen.add(interest_name)
        normalized.append(interest_name)

    interests = get_collection("user_interests")
    interests.delete_many({"userId": user_id})
    now = datetime.now(timezone.utc).isoformat()
    if normalized:
        interests.insert_many(
            [
                {
                    "id": f"ui_{uuid4().hex[:12]}",
                    "userId": user_id,
                    "interestName": name,
                    "createdAt": now,
                }
                for name in normalized
            ]
        )
    return normalized


def set_onboarding_completed(user_id: str, completed: bool) -> None:
    get_collection("users").update_one(
        {"id": user_id},
        {"$set": {"onboarding_completed": 1 if completed else 0}},
    )
