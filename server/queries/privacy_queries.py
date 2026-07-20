from __future__ import annotations

from datetime import datetime, timezone
from typing import Any
from uuid import uuid4

try:
    from ..db import get_collection
except ImportError:
    from db import get_collection


DEFAULT_PRIVACY_SETTINGS: dict[str, Any] = {
    "profile_visibility": "public",
    "clubs_visibility": "public",
    "attendance_visibility": "public",
    "activity_visibility": "public",
    "allow_friend_requests_from": "everyone",
    "allow_messages_from": "friends",
    "allow_event_invites_from": "friends",
    "show_in_search": True,
}

VISIBILITY_OPTIONS = {"public", "friends", "private"}
FRIEND_REQUEST_OPTIONS = {"everyone", "mutuals_only", "nobody"}
MESSAGE_OPTIONS = {"friends", "nobody"}


def _now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def _serialize_privacy_row(doc: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": doc["id"],
        "userId": doc.get("userId") or doc.get("user_id"),
        "profileVisibility": doc.get("profileVisibility") or doc.get("profile_visibility"),
        "clubsVisibility": doc.get("clubsVisibility") or doc.get("clubs_visibility"),
        "attendanceVisibility": doc.get("attendanceVisibility") or doc.get("attendance_visibility"),
        "activityVisibility": doc.get("activityVisibility") or doc.get("activity_visibility"),
        "allowFriendRequestsFrom": doc.get("allowFriendRequestsFrom") or doc.get("allow_friend_requests_from"),
        "allowMessagesFrom": doc.get("allowMessagesFrom") or doc.get("allow_messages_from"),
        "allowEventInvitesFrom": doc.get("allowEventInvitesFrom") or doc.get("allow_event_invites_from"),
        "showInSearch": bool(doc.get("showInSearch", doc.get("show_in_search", True))),
        "createdAt": doc.get("createdAt") or doc.get("created_at"),
        "updatedAt": doc.get("updatedAt") or doc.get("updated_at"),
    }


def ensure_user_privacy_settings(_connection, user_id: str) -> None:
    privacy = get_collection("user_privacy_settings")
    if privacy.find_one({"userId": user_id}) is not None:
        return

    now = _now_iso()
    privacy.insert_one(
        {
            "id": f"privacy_{uuid4().hex[:12]}",
            "userId": user_id,
            "profileVisibility": DEFAULT_PRIVACY_SETTINGS["profile_visibility"],
            "clubsVisibility": DEFAULT_PRIVACY_SETTINGS["clubs_visibility"],
            "attendanceVisibility": DEFAULT_PRIVACY_SETTINGS["attendance_visibility"],
            "activityVisibility": DEFAULT_PRIVACY_SETTINGS["activity_visibility"],
            "allowFriendRequestsFrom": DEFAULT_PRIVACY_SETTINGS["allow_friend_requests_from"],
            "allowMessagesFrom": DEFAULT_PRIVACY_SETTINGS["allow_messages_from"],
            "allowEventInvitesFrom": DEFAULT_PRIVACY_SETTINGS["allow_event_invites_from"],
            "showInSearch": bool(DEFAULT_PRIVACY_SETTINGS["show_in_search"]),
            "createdAt": now,
            "updatedAt": now,
        }
    )


def get_user_privacy_settings(user_id: str) -> dict[str, Any]:
    ensure_user_privacy_settings(None, user_id)
    row = get_collection("user_privacy_settings").find_one({"userId": user_id})
    return _serialize_privacy_row(row)


def update_user_privacy_settings(user_id: str, updates: dict[str, Any]) -> dict[str, Any]:
    ensure_user_privacy_settings(None, user_id)
    get_collection("user_privacy_settings").update_one(
        {"userId": user_id},
        {
            "$set": {
                "profileVisibility": updates["profileVisibility"],
                "clubsVisibility": updates["clubsVisibility"],
                "attendanceVisibility": updates["attendanceVisibility"],
                "activityVisibility": updates["activityVisibility"],
                "allowFriendRequestsFrom": updates["allowFriendRequestsFrom"],
                "allowMessagesFrom": updates["allowMessagesFrom"],
                "allowEventInvitesFrom": updates["allowEventInvitesFrom"],
                "showInSearch": bool(updates["showInSearch"]),
                "updatedAt": _now_iso(),
            }
        },
    )
    row = get_collection("user_privacy_settings").find_one({"userId": user_id})
    return _serialize_privacy_row(row)


def _get_friend_ids(_connection, user_id: str | None) -> set[str]:
    if not user_id:
        return set()
    rows = get_collection("friends").find({"userId": user_id}, {"friendId": 1})
    return {row["friendId"] for row in rows if row.get("friendId")}


def _has_mutual_friend(_connection, user_id: str | None, target_user_id: str) -> bool:
    if not user_id or user_id == target_user_id:
        return False
    viewer_friends = _get_friend_ids(None, user_id)
    target_friends = _get_friend_ids(None, target_user_id)
    return len((viewer_friends & target_friends) - {user_id, target_user_id}) > 0


def build_privacy_context(_connection, viewer_user_id: str | None, target_user_id: str) -> dict[str, Any]:
    ensure_user_privacy_settings(None, target_user_id)
    settings_row = get_collection("user_privacy_settings").find_one({"userId": target_user_id})
    settings = _serialize_privacy_row(settings_row)
    is_self = viewer_user_id == target_user_id and viewer_user_id is not None
    is_friend = target_user_id in _get_friend_ids(None, viewer_user_id)
    has_mutual_friend = _has_mutual_friend(None, viewer_user_id, target_user_id)
    return {
        "viewerUserId": viewer_user_id,
        "targetUserId": target_user_id,
        "settings": settings,
        "isSelf": is_self,
        "isFriend": is_friend,
        "hasMutualFriend": has_mutual_friend,
    }


def _is_visible(scope: str, context: dict[str, Any]) -> bool:
    if context["isSelf"]:
        return True
    if scope == "public":
        return True
    if scope == "friends":
        return bool(context["isFriend"])
    return False


def can_view_profile_context(context: dict[str, Any]) -> bool:
    return _is_visible(context["settings"]["profileVisibility"], context)


def can_view_clubs_context(context: dict[str, Any]) -> bool:
    return _is_visible(context["settings"]["clubsVisibility"], context)


def can_view_attendance_context(context: dict[str, Any]) -> bool:
    return _is_visible(context["settings"]["attendanceVisibility"], context)


def can_view_activity_context(context: dict[str, Any]) -> bool:
    return _is_visible(context["settings"]["activityVisibility"], context)


def can_show_in_search_context(context: dict[str, Any]) -> bool:
    if context["isSelf"]:
        return True
    return bool(context["settings"]["showInSearch"])


def can_send_friend_request_context(context: dict[str, Any]) -> bool:
    if context["isSelf"] or context["isFriend"]:
        return False
    allowed = context["settings"]["allowFriendRequestsFrom"]
    if allowed == "everyone":
        return True
    if allowed == "mutuals_only":
        return bool(context["hasMutualFriend"])
    return False


def can_send_message_context(context: dict[str, Any]) -> bool:
    if context["isSelf"]:
        return True
    allowed = context["settings"]["allowMessagesFrom"]
    return allowed == "friends" and bool(context["isFriend"])


def can_send_event_invite_context(context: dict[str, Any]) -> bool:
    if context["isSelf"]:
        return False
    allowed = context["settings"]["allowEventInvitesFrom"]
    return allowed == "friends" and bool(context["isFriend"])


def privacy_note_for_profile(context: dict[str, Any]) -> str | None:
    if context["isSelf"] or can_view_profile_context(context):
        return None
    setting = context["settings"]["profileVisibility"]
    if setting == "friends":
        return "This profile is only visible to friends."
    return "This profile is private."


def get_privacy_context(viewer_user_id: str | None, target_user_id: str) -> dict[str, Any]:
    return build_privacy_context(None, viewer_user_id, target_user_id)
