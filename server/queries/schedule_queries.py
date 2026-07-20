from __future__ import annotations

try:
    from ..db import get_collection
except ImportError:
    from db import get_collection


def get_schedule_for_user(user_id: str) -> dict:
    rows = list(get_collection("schedule_classes").find({"userId": user_id}).sort("startDateTime", 1))
    week_start = (rows[0].get("startDateTime") or "")[:10] if rows else ""
    return {
        "weekStart": week_start,
        "classes": [
            {
                "id": row["id"],
                "title": row["title"],
                "dayOfWeek": row.get("dayOfWeek") or row.get("day_of_week"),
                "startTime": row.get("startTime") or row.get("start_time"),
                "endTime": row.get("endTime") or row.get("end_time"),
                "startDateTime": row.get("startDateTime") or row.get("start_datetime"),
                "endDateTime": row.get("endDateTime") or row.get("end_datetime"),
                "location": row.get("location"),
            }
            for row in rows
        ],
    }
