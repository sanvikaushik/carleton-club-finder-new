from __future__ import annotations

from datetime import datetime, timezone

try:
    from .db import drop_all_collections, ensure_indexes, get_collection
    from .temp_data import get_temp_seed_data
except ImportError:
    from db import drop_all_collections, ensure_indexes, get_collection
    from temp_data import get_temp_seed_data


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def seed_database(*, reset: bool = True) -> None:
    if reset:
        drop_all_collections()
    ensure_indexes()

    data = get_temp_seed_data()
    primary_user = data["user"]
    friend_items = data["friends"]
    now = _now()

    users = get_collection("users")
    for user in [primary_user, *friend_items]:
        users.insert_one(
            {
                "id": user["id"],
                "name": user["name"],
                "program": user.get("program"),
                "year": user.get("year"),
                "email": user.get("email"),
                "password_hash": user.get("password_hash"),
                "onboarding_completed": 1,
                "profile_image_url": user.get("profileImageUrl"),
                "avatar_color": user.get("avatarColor"),
                "is_friend_profile": 0 if user["id"] == primary_user["id"] else 1,
                "created_at": now,
            }
        )

    buildings = get_collection("buildings")
    for building in data["buildings"]:
        buildings.insert_one(
            {
                "id": building["id"],
                "name": building["name"],
                "floors": list(building.get("floors") or []),
            }
        )

    clubs = get_collection("clubs")
    for club in data["clubs"]:
        clubs.insert_one(
            {
                "id": club["id"],
                "name": club["name"],
                "category": club["category"],
                "description": club["description"],
                "meeting_location": club.get("meetingLocation") or "",
                "contact_email": club.get("contactEmail") or "",
                "social_link": club.get("socialLink") or "",
                "image_url": club.get("imageUrl") or "",
                "created_at": now,
            }
        )

    events = get_collection("events")
    for event in data["events"]:
        events.insert_one(
            {
                "id": event["id"],
                "title": event["title"],
                "clubId": event["clubId"],
                "createdByUserId": event.get("createdByUserId"),
                "building": event["building"],
                "floor": event["floor"],
                "room": event["room"],
                "startTime": event["startTime"],
                "endTime": event["endTime"],
                "attendanceCount": int(event.get("attendanceCount") or 0),
                "capacity": event["capacity"],
                "foodAvailable": bool(event.get("foodAvailable")),
                "foodType": event.get("foodType") or "",
                "description": event["description"],
                "imageUrl": event.get("imageUrl") or "",
                "status": event.get("status") or "active",
                "tags": list(event.get("tags") or []),
                "created_at": now,
            }
        )

    favorites = get_collection("favorites")
    for club_id in primary_user.get("favoriteClubIds", []):
        favorites.insert_one({"userId": primary_user["id"], "clubId": club_id, "followedAt": now})

    friends = get_collection("friends")
    for friend in friend_items:
        friends.insert_one({"userId": primary_user["id"], "friendId": friend["id"], "createdAt": now})
        friends.insert_one({"userId": friend["id"], "friendId": primary_user["id"], "createdAt": now})

    attendees = get_collection("event_attendees")
    for event_id in primary_user.get("attendingEventIds", []):
        attendees.insert_one({"userId": primary_user["id"], "eventId": event_id, "createdAt": now})
    for friend in friend_items:
        for event_id in friend.get("attendingEventIds", []):
            attendees.insert_one({"userId": friend["id"], "eventId": event_id, "createdAt": now})

    schedule = get_collection("schedule_classes")
    for item in data["schedule"]["classes"]:
        schedule.insert_one(
            {
                "id": item["id"],
                "userId": primary_user["id"],
                "title": item["title"],
                "dayOfWeek": item["dayOfWeek"],
                "startTime": item["startTime"],
                "endTime": item["endTime"],
                "startDateTime": item["startDateTime"],
                "endDateTime": item["endDateTime"],
                "location": item["location"],
            }
        )

    try:
        from .privacy_queries import ensure_user_privacy_settings
    except ImportError:
        from queries.privacy_queries import ensure_user_privacy_settings

    for user in [primary_user, *friend_items]:
        ensure_user_privacy_settings(None, user["id"])


if __name__ == "__main__":
    seed_database()
    print("Seeded MongoDB database with sample campus club data.")
