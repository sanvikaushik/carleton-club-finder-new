from __future__ import annotations

from datetime import datetime, timezone
from uuid import uuid4

try:
    from ..db import get_collection
except ImportError:
    from db import get_collection


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _attendee_ids_for(event_ids: list[str]) -> dict[str, list[str]]:
    if not event_ids:
        return {}
    attendees = get_collection("event_attendees").find({"eventId": {"$in": event_ids}})
    by_event: dict[str, list[str]] = {eid: [] for eid in event_ids}
    for row in attendees:
        by_event.setdefault(row["eventId"], []).append(row["userId"])
    for eid in by_event:
        by_event[eid].sort()
    return by_event


def _serialize_event_doc(doc: dict, attendee_ids: list[str] | None = None) -> dict:
    return {
        "id": doc["id"],
        "title": doc["title"],
        "clubId": doc["clubId"],
        "createdByUserId": doc.get("createdByUserId"),
        "building": doc["building"],
        "floor": doc["floor"],
        "room": doc["room"],
        "startTime": doc["startTime"],
        "endTime": doc["endTime"],
        "attendanceCount": int(doc.get("attendanceCount") or 0),
        "capacity": doc["capacity"],
        "foodAvailable": bool(doc.get("foodAvailable")),
        "foodType": doc.get("foodType") or "",
        "description": doc["description"],
        "imageUrl": doc.get("imageUrl") or "",
        "status": doc.get("status") or "active",
        "tags": list(doc.get("tags") or []),
        "attendeeIds": attendee_ids if attendee_ids is not None else [],
    }


def get_all_events(*, include_cancelled: bool = False) -> list[dict]:
    query: dict = {}
    if not include_cancelled:
        query = {"$or": [{"status": "active"}, {"status": {"$exists": False}}, {"status": None}]}
    docs = list(get_collection("events").find(query).sort("startTime", 1))
    attendees = _attendee_ids_for([doc["id"] for doc in docs])
    return [_serialize_event_doc(doc, attendees.get(doc["id"], [])) for doc in docs]


def get_event_by_id(event_id: str, *, include_cancelled: bool = True) -> dict | None:
    doc = get_collection("events").find_one({"id": event_id})
    if doc is None:
        return None
    status = doc.get("status") or "active"
    if not include_cancelled and status != "active":
        return None
    attendees = _attendee_ids_for([event_id])
    return _serialize_event_doc(doc, attendees.get(event_id, []))


def get_attending_event_ids(user_id: str) -> list[str]:
    rows = list(get_collection("event_attendees").find({"userId": user_id}))
    event_ids = [row["eventId"] for row in rows]
    if not event_ids:
        return []
    active = {
        doc["id"]
        for doc in get_collection("events").find(
            {"id": {"$in": event_ids}, "$or": [{"status": "active"}, {"status": {"$exists": False}}, {"status": None}]}
        )
    }
    return sorted(eid for eid in event_ids if eid in active)


def get_event_attendee_user_ids(event_id: str) -> list[str]:
    rows = list(
        get_collection("event_attendees").find({"eventId": event_id}).sort([("createdAt", 1), ("userId", 1)])
    )
    return [row["userId"] for row in rows]


def create_event(
    *,
    title: str,
    club_id: str,
    created_by_user_id: str | None,
    building_id: str,
    floor: int,
    room: str,
    start_time: str,
    end_time: str,
    capacity: int,
    food_available: bool,
    food_type: str | None,
    description: str,
    image_url: str | None,
    tags: list[str],
) -> dict:
    event_id = f"event-{uuid4().hex[:12]}"
    get_collection("events").insert_one(
        {
            "id": event_id,
            "title": title,
            "clubId": club_id,
            "createdByUserId": created_by_user_id,
            "building": building_id,
            "floor": floor,
            "room": room,
            "startTime": start_time,
            "endTime": end_time,
            "attendanceCount": 0,
            "capacity": capacity,
            "foodAvailable": bool(food_available),
            "foodType": food_type or "",
            "description": description,
            "imageUrl": image_url or "",
            "status": "active",
            "tags": list(tags),
            "created_at": _now(),
        }
    )
    return get_event_by_id(event_id) or {}


def update_event(
    event_id: str,
    *,
    title: str,
    building_id: str,
    floor: int,
    room: str,
    start_time: str,
    end_time: str,
    capacity: int,
    food_available: bool,
    food_type: str | None,
    description: str,
    image_url: str | None,
    tags: list[str],
) -> dict | None:
    result = get_collection("events").update_one(
        {"id": event_id},
        {
            "$set": {
                "title": title,
                "building": building_id,
                "floor": floor,
                "room": room,
                "startTime": start_time,
                "endTime": end_time,
                "capacity": capacity,
                "foodAvailable": bool(food_available),
                "foodType": food_type or "",
                "description": description,
                "imageUrl": image_url or "",
                "tags": list(tags),
            }
        },
    )
    if result.matched_count == 0:
        return None
    return get_event_by_id(event_id)


def update_event_image(event_id: str, image_url: str | None) -> dict | None:
    result = get_collection("events").update_one({"id": event_id}, {"$set": {"imageUrl": image_url or ""}})
    if result.matched_count == 0:
        return None
    return get_event_by_id(event_id)


def cancel_event(event_id: str) -> dict | None:
    result = get_collection("events").update_one({"id": event_id}, {"$set": {"status": "cancelled"}})
    if result.matched_count == 0:
        return None
    return get_event_by_id(event_id)


def set_event_attendance(user_id: str, event_id: str, attending: bool) -> tuple[int | None, list[str]]:
    events = get_collection("events")
    attendees = get_collection("event_attendees")
    event = events.find_one({"id": event_id})
    if event is None:
        return None, []
    if (event.get("status") or "active") != "active":
        return None, get_attending_event_ids(user_id)

    existing = attendees.find_one({"userId": user_id, "eventId": event_id})
    attendance_count = int(event.get("attendanceCount") or 0)
    if attending and existing is None:
        attendees.insert_one({"userId": user_id, "eventId": event_id, "createdAt": _now()})
        attendance_count += 1
    elif not attending and existing is not None:
        attendees.delete_one({"userId": user_id, "eventId": event_id})
        attendance_count = max(0, attendance_count - 1)

    events.update_one({"id": event_id}, {"$set": {"attendanceCount": attendance_count}})
    return attendance_count, get_attending_event_ids(user_id)
