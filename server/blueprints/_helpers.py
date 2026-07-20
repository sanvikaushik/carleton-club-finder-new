from __future__ import annotations

from datetime import datetime
import re
from typing import Any
from urllib.parse import urlparse

from flask import request, session

try:
    from ..queries.building_queries import get_all_buildings
    from ..queries.friend_queries import get_friends_for_user
    from ..queries.interest_queries import get_interest_options
    from ..queries.organizer_queries import get_membership_role
    from ..queries.privacy_queries import (
        FRIEND_REQUEST_OPTIONS,
        MESSAGE_OPTIONS,
        VISIBILITY_OPTIONS,
    )
    from ..queries.schedule_queries import get_schedule_for_user
    from ..queries.user_queries import get_user_by_id
except ImportError:
    from queries.building_queries import get_all_buildings
    from queries.friend_queries import get_friends_for_user
    from queries.interest_queries import get_interest_options
    from queries.organizer_queries import get_membership_role
    from queries.privacy_queries import (
        FRIEND_REQUEST_OPTIONS,
        MESSAGE_OPTIONS,
        VISIBILITY_OPTIONS,
    )
    from queries.schedule_queries import get_schedule_for_user
    from queries.user_queries import get_user_by_id

EMAIL_RE = re.compile(r"^[^\s@]+@[^\s@]+\.[^\s@]+$")

def _localize_datetime(value: datetime) -> datetime:
    if value.tzinfo is not None:
        return value
    return value.replace(tzinfo=datetime.now().astimezone().tzinfo)


def _parse_iso_datetime(value: str) -> datetime:
    normalized = value.replace("Z", "+00:00") if value.endswith("Z") else value
    return _localize_datetime(datetime.fromisoformat(normalized))


def _get_primary_user() -> dict[str, Any]:
    session_user_id = session.get("user_id")
    if session_user_id:
        user = get_user_by_id(session_user_id)
        if user is not None:
            return user

    user_id = request.args.get("user_id")
    if request.is_json:
        payload = request.get_json(silent=True) or {}
        user_id = payload.get("userId", user_id)
    user_id = user_id or "u1"
    user = get_user_by_id(user_id)
    if user is None:
        raise LookupError(f"User '{user_id}' not found")
    return user


def _truthy(value: str | None) -> bool:
    return value is not None and value.lower() in {"1", "true", "yes", "on"}


def _get_authenticated_user() -> dict[str, Any] | None:
    user_id = session.get("user_id")
    if not user_id:
        return None
    return get_user_by_id(user_id)


def _serialize_auth_user(user: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": user["id"],
        "name": user["name"],
        "email": user.get("email"),
        "program": user.get("program"),
        "year": user.get("year"),
        "profileImageUrl": user.get("profileImageUrl") or user.get("profile_image_url"),
        "onboardingCompleted": bool(user.get("onboarding_completed", user.get("onboardingCompleted", True))),
        "interests": user.get("interests", []),
        "favoriteClubIds": user.get("favoriteClubIds", []),
        "attendingEventIds": user.get("attendingEventIds", []),
    }


def _serialize_friend_summary(friend: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": friend["id"],
        "name": friend["name"],
        "email": friend.get("email"),
        "program": friend.get("program"),
        "year": friend.get("year"),
        "avatarColor": friend.get("avatarColor"),
        "profileImageUrl": friend.get("profileImageUrl"),
        "attendingEventIds": friend.get("attendingEventIds", []),
        "sharedClubCount": friend.get("sharedClubCount", 0),
        "mutualFriendsCount": friend.get("mutualFriendsCount", 0),
        "canReceiveFriendRequests": bool(friend.get("canReceiveFriendRequests", False)),
        "canReceiveMessages": bool(friend.get("canReceiveMessages", False)),
        "canReceiveEventInvites": bool(friend.get("canReceiveEventInvites", False)),
        "isProfileRestricted": bool(friend.get("isProfileRestricted", False)),
        "privacyNote": friend.get("privacyNote"),
    }


def _serialize_notification(notification: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": notification["id"],
        "type": notification["type"],
        "title": notification["title"],
        "message": notification["message"],
        "isRead": bool(notification["is_read"]),
        "isDismissed": bool(notification["is_dismissed"]),
        "createdAt": notification["created_at"],
        "actorUserId": notification.get("actor_user_id"),
        "eventId": notification.get("event_id"),
        "clubId": notification.get("club_id"),
        "link": notification.get("link"),
    }


def _serialize_social_user(user: dict[str, Any] | None) -> dict[str, Any] | None:
    if user is None:
        return None
    return {
        "id": user["id"],
        "name": user["name"],
        "email": user.get("email"),
        "program": user.get("program"),
        "year": user.get("year"),
        "avatarColor": user.get("avatarColor"),
        "profileImageUrl": user.get("profileImageUrl"),
    }


def _serialize_privacy_settings(settings: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": settings["id"],
        "userId": settings["userId"],
        "profileVisibility": settings["profileVisibility"],
        "clubsVisibility": settings["clubsVisibility"],
        "attendanceVisibility": settings["attendanceVisibility"],
        "activityVisibility": settings["activityVisibility"],
        "allowFriendRequestsFrom": settings["allowFriendRequestsFrom"],
        "allowMessagesFrom": settings["allowMessagesFrom"],
        "allowEventInvitesFrom": settings["allowEventInvitesFrom"],
        "showInSearch": bool(settings["showInSearch"]),
        "createdAt": settings["createdAt"],
        "updatedAt": settings["updatedAt"],
    }


def _serialize_event_invite(invite: dict[str, Any]) -> dict[str, Any]:
    event = invite.get("event") or {}
    return {
        "id": invite["id"],
        "eventId": invite["event_id"],
        "senderUserId": invite["sender_user_id"],
        "recipientUserId": invite["recipient_user_id"],
        "status": invite["status"],
        "message": invite.get("message") or "",
        "createdAt": invite["created_at"],
        "respondedAt": invite.get("responded_at"),
        "event": {
            "id": event.get("id"),
            "title": event.get("title"),
            "clubId": event.get("clubId"),
            "clubName": event.get("clubName"),
            "building": event.get("building"),
            "room": event.get("room"),
            "startTime": event.get("startTime"),
            "endTime": event.get("endTime"),
            "status": event.get("status"),
        },
        "sender": _serialize_social_user(invite.get("sender")),
        "recipient": _serialize_social_user(invite.get("recipient")),
    }


def _serialize_conversation(conversation: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": conversation["id"],
        "createdAt": conversation["created_at"],
        "updatedAt": conversation["updated_at"],
        "otherParticipant": _serialize_social_user(conversation.get("other_participant")),
        "lastMessagePreview": conversation.get("last_message_preview") or "",
        "lastMessageTime": conversation.get("last_message_time"),
        "unreadCount": int(conversation.get("unread_count") or 0),
        "canSendMessages": bool(conversation.get("can_send_messages", True)),
        "messageRestriction": conversation.get("message_restriction"),
    }


def _serialize_message(message: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": message["id"],
        "conversationId": message["conversation_id"],
        "senderUserId": message["sender_user_id"],
        "body": message["body"],
        "createdAt": message["created_at"],
        "isRead": bool(message["is_read"]),
        "sender": _serialize_social_user(message.get("sender")),
    }


def _serialize_building_search_result(building: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": building["id"],
        "name": building["name"],
        "floors": building.get("floors", []),
        "todayEventsCount": int(building.get("todayEventsCount") or 0),
    }


def _serialize_club(club: dict[str, Any], user: dict[str, Any] | None = None) -> dict[str, Any]:
    favorite_ids = set(user["favoriteClubIds"]) if user else set()
    membership_role = get_membership_role(user.get("id") if user else None, club["id"])
    return {
        "id": club["id"],
        "name": club["name"],
        "category": club["category"],
        "description": club["description"],
        "favorite": club["id"] in favorite_ids,
        "meetingLocation": club.get("meeting_location") or "",
        "contactEmail": club.get("contact_email") or "",
        "socialLink": club.get("social_link") or "",
        "imageUrl": club.get("image_url") or "",
        "followerCount": int(club.get("follower_count") or 0),
        "becauseYouLike": club.get("becauseYouLike"),
        "userRole": membership_role,
        "canManageEvents": membership_role in {"owner", "admin"},
        "canEditClub": membership_role == "owner",
        "activeEventCount": int(club.get("active_event_count") or 0),
    }


def _valid_url(value: str) -> bool:
    parsed = urlparse(value)
    return parsed.scheme in {"http", "https"} and bool(parsed.netloc)


def _validate_create_club_payload(payload: dict[str, Any]) -> tuple[dict[str, str], dict[str, str]]:
    normalized = {
        "name": str(payload.get("name", "")).strip(),
        "category": str(payload.get("category", "")).strip(),
        "description": str(payload.get("description", "")).strip(),
        "meetingLocation": str(payload.get("meetingLocation", "")).strip(),
        "contactEmail": str(payload.get("contactEmail", "")).strip(),
        "socialLink": str(payload.get("socialLink", "")).strip(),
        "imageUrl": str(payload.get("imageUrl", "")).strip(),
    }
    errors: dict[str, str] = {}

    if len(normalized["name"]) < 3:
        errors["name"] = "Club name must be at least 3 characters."
    elif len(normalized["name"]) > 100:
        errors["name"] = "Club name must be 100 characters or fewer."

    if len(normalized["category"]) < 2:
        errors["category"] = "Category must be at least 2 characters."
    elif len(normalized["category"]) > 60:
        errors["category"] = "Category must be 60 characters or fewer."

    if len(normalized["description"]) < 10:
        errors["description"] = "Description must be at least 10 characters."
    elif len(normalized["description"]) > 1200:
        errors["description"] = "Description must be 1200 characters or fewer."

    if len(normalized["meetingLocation"]) < 2:
        errors["meetingLocation"] = "Meeting location is required."

    if not normalized["contactEmail"]:
        errors["contactEmail"] = "Contact email is required."
    elif len(normalized["contactEmail"]) > 200 or not EMAIL_RE.match(normalized["contactEmail"]):
        errors["contactEmail"] = "Enter a valid contact email."

    if normalized["socialLink"] and not _valid_url(normalized["socialLink"]):
        errors["socialLink"] = "Social link must be a valid http or https URL."

    if normalized["imageUrl"] and not _valid_url(normalized["imageUrl"]):
        errors["imageUrl"] = "Image URL must be a valid http or https URL."

    return normalized, errors


def _validate_event_payload(payload: dict[str, Any]) -> tuple[dict[str, Any], dict[str, str]]:
    normalized = {
        "title": str(payload.get("title", "")).strip(),
        "description": str(payload.get("description", "")).strip(),
        "building": str(payload.get("building", "")).strip(),
        "room": str(payload.get("room", "")).strip(),
        "floor": payload.get("floor"),
        "startTime": str(payload.get("startTime", "")).strip(),
        "endTime": str(payload.get("endTime", "")).strip(),
        "capacity": payload.get("capacity"),
        "foodAvailable": bool(payload.get("foodAvailable")),
        "foodType": str(payload.get("foodType", "")).strip(),
        "tags": payload.get("tags", []),
        "imageUrl": str(payload.get("imageUrl", "")).strip(),
    }
    errors: dict[str, str] = {}

    if len(normalized["title"]) < 3:
        errors["title"] = "Event title must be at least 3 characters."
    elif len(normalized["title"]) > 120:
        errors["title"] = "Event title must be 120 characters or fewer."

    if len(normalized["description"]) < 10:
        errors["description"] = "Description must be at least 10 characters."
    elif len(normalized["description"]) > 2000:
        errors["description"] = "Description must be 2000 characters or fewer."

    buildings = {building["id"]: building for building in get_all_buildings()}
    building = buildings.get(normalized["building"])
    if building is None:
        errors["building"] = "Choose a valid campus building."

    if len(normalized["room"]) < 1:
        errors["room"] = "Room is required."
    elif len(normalized["room"]) > 40:
        errors["room"] = "Room must be 40 characters or fewer."

    floors = building.get("floors", []) if building else []
    floor_value = normalized["floor"]
    if floor_value in {None, ""}:
        normalized["floor"] = floors[0] if floors else 1
    else:
        try:
            normalized["floor"] = int(floor_value)
        except (TypeError, ValueError):
            errors["floor"] = "Floor must be a number."
        else:
            if floors and normalized["floor"] not in floors:
                errors["floor"] = "Choose a valid floor for this building."

    if not normalized["startTime"]:
        errors["startTime"] = "Start time is required."
    if not normalized["endTime"]:
        errors["endTime"] = "End time is required."
    if normalized["startTime"] and normalized["endTime"]:
        try:
            start_time = _parse_iso_datetime(normalized["startTime"])
            end_time = _parse_iso_datetime(normalized["endTime"])
        except ValueError:
            errors["startTime"] = "Enter valid start and end times."
        else:
            if start_time >= end_time:
                errors["endTime"] = "End time must be after start time."

    if normalized["capacity"] in {None, ""}:
        normalized["capacity"] = 100
    else:
        try:
            normalized["capacity"] = int(normalized["capacity"])
        except (TypeError, ValueError):
            errors["capacity"] = "Capacity must be a whole number."
        else:
            if normalized["capacity"] < 1 or normalized["capacity"] > 5000:
                errors["capacity"] = "Capacity must be between 1 and 5000."

    if not normalized["foodAvailable"]:
        normalized["foodType"] = ""
    elif len(normalized["foodType"]) > 80:
        errors["foodType"] = "Food type must be 80 characters or fewer."

    tags_value = normalized["tags"]
    if isinstance(tags_value, str):
        tag_candidates = [part.strip() for part in tags_value.split(",")]
    elif isinstance(tags_value, list):
        tag_candidates = [str(item).strip() for item in tags_value]
    else:
        tag_candidates = []
        errors["tags"] = "Tags must be a list or comma-separated string."

    normalized_tags = []
    seen_tags = set()
    for tag in tag_candidates:
        if not tag:
            continue
        lowered = tag.lower()
        if lowered in seen_tags:
            continue
        seen_tags.add(lowered)
        normalized_tags.append(tag[:24])
    normalized["tags"] = normalized_tags[:8]

    if normalized["imageUrl"] and not _valid_url(normalized["imageUrl"]):
        errors["imageUrl"] = "Image URL must be a valid http or https URL."

    return normalized, errors


def _validate_signup_payload(payload: dict[str, Any]) -> tuple[dict[str, str], dict[str, str]]:
    normalized = {
        "fullName": str(payload.get("fullName", "")).strip(),
        "email": str(payload.get("email", "")).strip().lower(),
        "password": str(payload.get("password", "")),
        "confirmPassword": str(payload.get("confirmPassword", "")),
        "program": str(payload.get("program", "")).strip(),
        "year": str(payload.get("year", "")).strip(),
    }
    errors: dict[str, str] = {}

    if len(normalized["fullName"]) < 2:
        errors["fullName"] = "Full name is required."

    if not normalized["email"]:
        errors["email"] = "Carleton email is required."
    elif not EMAIL_RE.match(normalized["email"]):
        errors["email"] = "Enter a valid email address."
    elif "@cmail.carleton.ca" not in normalized["email"] and "@carleton.ca" not in normalized["email"]:
        errors["email"] = "Use your Carleton email address."

    if len(normalized["password"]) < 8:
        errors["password"] = "Password must be at least 8 characters."
    elif normalized["password"] != normalized["confirmPassword"]:
        errors["confirmPassword"] = "Passwords do not match."

    return normalized, errors


def _validate_login_payload(payload: dict[str, Any]) -> tuple[dict[str, str], dict[str, str]]:
    normalized = {
        "email": str(payload.get("email", "")).strip().lower(),
        "password": str(payload.get("password", "")),
    }
    errors: dict[str, str] = {}

    if not normalized["email"]:
        errors["email"] = "Email is required."
    if not normalized["password"]:
        errors["password"] = "Password is required."

    return normalized, errors


def _serialize_event(event: dict[str, Any], user: dict[str, Any] | None = None) -> dict[str, Any]:
    friend_ids = {friend["id"] for friend in get_friends_for_user(user["id"])} if user else set()
    attendee_ids = event.get("attendeeIds", [])
    now = datetime.now().astimezone()
    start = _parse_iso_datetime(event["startTime"])
    end = _parse_iso_datetime(event["endTime"])
    membership_role = get_membership_role(user.get("id") if user else None, event["clubId"])
    status = event.get("status") or "active"
    return {
        "id": event["id"],
        "title": event["title"],
        "clubId": event["clubId"],
        "createdByUserId": event.get("createdByUserId"),
        "building": event["building"],
        "floor": event["floor"],
        "room": event["room"],
        "startTime": event["startTime"],
        "endTime": event["endTime"],
        "attendanceCount": event["attendanceCount"],
        "capacity": event["capacity"],
        "foodAvailable": event["foodAvailable"],
        "foodType": event["foodType"],
        "description": event["description"],
        "imageUrl": event.get("imageUrl") or "",
        "status": status,
        "isCancelled": status == "cancelled",
        "tags": event["tags"],
        "friendsGoing": [attendee_id for attendee_id in attendee_ids if attendee_id in friend_ids],
        "friendCount": len([attendee_id for attendee_id in attendee_ids if attendee_id in friend_ids]),
        "happeningNow": status == "active" and start <= now <= end,
        "becauseYouLike": event.get("becauseYouLike"),
        "canManage": membership_role in {"owner", "admin"},
    }


def _validate_interest_names(value: Any) -> tuple[list[str], dict[str, str]]:
    if not isinstance(value, list):
        return [], {"interests": "Interests must be provided as a list."}

    normalized = []
    seen = set()
    valid = set(get_interest_options())
    for item in value:
        name = str(item).strip()
        if not name or name in seen:
            continue
        seen.add(name)
        normalized.append(name)

    invalid = [name for name in normalized if name not in valid]
    if invalid:
        return normalized, {"interests": "One or more selected interests are invalid."}
    return normalized[:6], {}


def _validate_privacy_settings_payload(payload: dict[str, Any]) -> tuple[dict[str, Any], dict[str, str]]:
    normalized = {
        "profileVisibility": str(payload.get("profileVisibility", "")).strip(),
        "clubsVisibility": str(payload.get("clubsVisibility", "")).strip(),
        "attendanceVisibility": str(payload.get("attendanceVisibility", "")).strip(),
        "activityVisibility": str(payload.get("activityVisibility", "")).strip(),
        "allowFriendRequestsFrom": str(payload.get("allowFriendRequestsFrom", "")).strip(),
        "allowMessagesFrom": str(payload.get("allowMessagesFrom", "")).strip(),
        "allowEventInvitesFrom": str(payload.get("allowEventInvitesFrom", "")).strip(),
        "showInSearch": bool(payload.get("showInSearch")),
    }
    errors: dict[str, str] = {}

    for field in ("profileVisibility", "clubsVisibility", "attendanceVisibility", "activityVisibility"):
        if normalized[field] not in VISIBILITY_OPTIONS:
            errors[field] = "Choose public, friends, or private."

    if normalized["allowFriendRequestsFrom"] not in FRIEND_REQUEST_OPTIONS:
        errors["allowFriendRequestsFrom"] = "Choose everyone, mutuals_only, or nobody."

    if normalized["allowMessagesFrom"] not in MESSAGE_OPTIONS:
        errors["allowMessagesFrom"] = "Choose friends or nobody."

    if normalized["allowEventInvitesFrom"] not in MESSAGE_OPTIONS:
        errors["allowEventInvitesFrom"] = "Choose friends or nobody."

    return normalized, errors


def _event_overlaps_schedule(event: dict[str, Any], schedule_classes: list[dict[str, Any]]) -> bool:
    event_start = _parse_iso_datetime(event["startTime"])
    event_end = _parse_iso_datetime(event["endTime"])
    for schedule_class in schedule_classes:
        class_start = _parse_iso_datetime(schedule_class["startDateTime"])
        class_end = _parse_iso_datetime(schedule_class["endDateTime"])
        if event_start < class_end and event_end > class_start:
            return True
    return False


def _filter_events(
    events: list[dict[str, Any]],
    *,
    filter_key: str | None,
    user: dict[str, Any] | None,
    schedule_conflicts: bool,
) -> list[dict[str, Any]]:
    now = datetime.now().astimezone().replace(microsecond=0)
    today = now.date()

    filtered = events
    if filter_key == "now":
        filtered = [
            event
            for event in filtered
            if _parse_iso_datetime(event["startTime"]) <= now <= _parse_iso_datetime(event["endTime"])
        ]
    elif filter_key == "upcoming":
        filtered = [event for event in filtered if _parse_iso_datetime(event["startTime"]) > now]
    elif filter_key == "today":
        filtered = [event for event in filtered if _parse_iso_datetime(event["startTime"]).date() == today]
    elif filter_key == "myclubs" and user is not None:
        favorite_ids = set(user["favoriteClubIds"])
        filtered = [
            event
            for event in filtered
            if event["clubId"] in favorite_ids
            and (
                _parse_iso_datetime(event["startTime"]) <= now <= _parse_iso_datetime(event["endTime"])
                or _parse_iso_datetime(event["startTime"]) > now
            )
        ]

    if schedule_conflicts and user is not None:
        schedule = get_schedule_for_user(user["id"])
        filtered = [event for event in filtered if not _event_overlaps_schedule(event, schedule["classes"])]

    return sorted(filtered, key=lambda event: _parse_iso_datetime(event["startTime"]))


