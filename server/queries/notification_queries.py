from __future__ import annotations

from datetime import datetime, timezone
from typing import Any
from uuid import uuid4

try:
    from ..db import get_collection
except ImportError:
    from db import get_collection


def _now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def _serialize_notification_row(doc: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": doc["id"],
        "user_id": doc.get("userId") or doc.get("user_id"),
        "type": doc["type"],
        "title": doc["title"],
        "message": doc["message"],
        "is_read": bool(doc.get("isRead", doc.get("is_read", False))),
        "is_dismissed": bool(doc.get("isDismissed", doc.get("is_dismissed", False))),
        "created_at": doc.get("createdAt") or doc.get("created_at"),
        "actor_user_id": doc.get("actorUserId", doc.get("actor_user_id")),
        "event_id": doc.get("eventId", doc.get("event_id")),
        "club_id": doc.get("clubId", doc.get("club_id")),
        "link": doc.get("link"),
    }


def create_notification(
    *,
    user_id: str,
    notification_type: str,
    title: str,
    message: str,
    actor_user_id: str | None = None,
    event_id: str | None = None,
    club_id: str | None = None,
    link: str | None = None,
    dedupe_existing: bool = False,
) -> dict[str, Any]:
    notifications = get_collection("notifications")

    if dedupe_existing:
        # Match nullable foreign keys the way SQL COALESCE('', '') did
        candidates = list(
            notifications.find(
                {
                    "userId": user_id,
                    "type": notification_type,
                    "isDismissed": False,
                }
            ).sort([("createdAt", -1)])
        )
        for existing in candidates:
            existing_actor = existing.get("actorUserId") or existing.get("actor_user_id") or ""
            existing_event = existing.get("eventId") or existing.get("event_id") or ""
            existing_club = existing.get("clubId") or existing.get("club_id") or ""
            if (
                existing_actor == (actor_user_id or "")
                and existing_event == (event_id or "")
                and existing_club == (club_id or "")
            ):
                return _serialize_notification_row(existing)

    notification_id = f"notif_{uuid4().hex[:12]}"
    doc = {
        "id": notification_id,
        "userId": user_id,
        "type": notification_type,
        "title": title,
        "message": message,
        "isRead": False,
        "isDismissed": False,
        "createdAt": _now_iso(),
        "actorUserId": actor_user_id,
        "eventId": event_id,
        "clubId": club_id,
        "link": link,
    }
    notifications.insert_one(doc)
    row = notifications.find_one({"id": notification_id})
    return _serialize_notification_row(row) if row else {}


def list_notifications_for_user(user_id: str, *, include_dismissed: bool = False) -> list[dict[str, Any]]:
    query: dict[str, Any] = {"userId": user_id}
    if not include_dismissed:
        query["isDismissed"] = False

    rows = list(get_collection("notifications").find(query).sort([("createdAt", -1), ("id", -1)]))
    return [_serialize_notification_row(row) for row in rows]


def get_unread_notification_count(user_id: str) -> int:
    return int(
        get_collection("notifications").count_documents(
            {
                "userId": user_id,
                "isRead": False,
                "isDismissed": False,
            }
        )
    )


def mark_notification_read(user_id: str, notification_id: str) -> dict[str, Any] | None:
    notifications = get_collection("notifications")
    existing = notifications.find_one({"id": notification_id, "userId": user_id})
    if existing is None:
        return None

    notifications.update_one(
        {"id": notification_id, "userId": user_id},
        {"$set": {"isRead": True}},
    )
    row = notifications.find_one({"id": notification_id})
    return _serialize_notification_row(row) if row else None


def mark_all_notifications_read(user_id: str) -> int:
    result = get_collection("notifications").update_many(
        {
            "userId": user_id,
            "isRead": False,
            "isDismissed": False,
        },
        {"$set": {"isRead": True}},
    )
    return int(result.modified_count or 0)


def dismiss_notification(user_id: str, notification_id: str) -> dict[str, Any] | None:
    notifications = get_collection("notifications")
    existing = notifications.find_one({"id": notification_id, "userId": user_id})
    if existing is None:
        return None

    notifications.update_one(
        {"id": notification_id, "userId": user_id},
        {"$set": {"isDismissed": True}},
    )
    row = notifications.find_one({"id": notification_id})
    return _serialize_notification_row(row) if row else None
