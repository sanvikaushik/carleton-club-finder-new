from __future__ import annotations

from collections import defaultdict
from datetime import datetime, timezone
from uuid import uuid4
import re

try:
    from ..db import get_collection
    from .privacy_queries import (
        build_privacy_context,
        can_send_event_invite_context,
        can_send_friend_request_context,
        can_send_message_context,
        can_show_in_search_context,
        can_view_activity_context,
        can_view_attendance_context,
        can_view_clubs_context,
        can_view_profile_context,
        privacy_note_for_profile,
    )
except ImportError:
    from db import get_collection
    from queries.privacy_queries import (
        build_privacy_context,
        can_send_event_invite_context,
        can_send_friend_request_context,
        can_send_message_context,
        can_show_in_search_context,
        can_view_activity_context,
        can_view_attendance_context,
        can_view_clubs_context,
        can_view_profile_context,
        privacy_note_for_profile,
    )


def _now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def _friend_request_block_message(context: dict) -> str:
    allowed = context["settings"]["allowFriendRequestsFrom"]
    if allowed == "mutuals_only":
        return "This student only accepts friend requests from mutual friends."
    return "This student is not accepting friend requests."


def _get_favorite_sets(user_ids: list[str]) -> dict[str, set[str]]:
    if not user_ids:
        return {}

    rows = get_collection("favorites").find({"userId": {"$in": user_ids}})
    favorites_by_user: dict[str, set[str]] = defaultdict(set)
    for row in rows:
        favorites_by_user[row["userId"]].add(row["clubId"])
    return favorites_by_user


def _get_friend_sets(user_ids: list[str]) -> dict[str, set[str]]:
    if not user_ids:
        return {}

    rows = get_collection("friends").find({"userId": {"$in": user_ids}})
    friends_by_user: dict[str, set[str]] = defaultdict(set)
    for row in rows:
        friends_by_user[row["userId"]].add(row["friendId"])
    return friends_by_user


def _get_attending_event_ids(user_ids: list[str]) -> dict[str, list[str]]:
    if not user_ids:
        return {}

    rows = list(
        get_collection("event_attendees")
        .find({"userId": {"$in": user_ids}})
        .sort([("userId", 1), ("createdAt", 1), ("eventId", 1)])
    )

    events_by_user: dict[str, list[str]] = defaultdict(list)
    for row in rows:
        events_by_user[row["userId"]].append(row["eventId"])
    return events_by_user


def _get_user_profile_map(target_ids: list[str], viewer_id: str | None = None) -> dict[str, dict]:
    if not target_ids:
        return {}

    rows = list(
        get_collection("users").find(
            {"id": {"$in": target_ids}},
            {
                "id": 1,
                "name": 1,
                "email": 1,
                "program": 1,
                "year": 1,
                "avatar_color": 1,
                "avatarColor": 1,
                "profile_image_url": 1,
                "profileImageUrl": 1,
            },
        )
    )

    comparison_ids = list(dict.fromkeys(([viewer_id] if viewer_id else []) + target_ids))
    favorite_sets = _get_favorite_sets(comparison_ids)
    friend_sets = _get_friend_sets(comparison_ids)
    attending_sets = _get_attending_event_ids(target_ids)

    viewer_favorites = favorite_sets.get(viewer_id or "", set())
    viewer_friends = friend_sets.get(viewer_id or "", set())
    privacy_contexts = {target_id: build_privacy_context(None, viewer_id, target_id) for target_id in target_ids}

    profiles: dict[str, dict] = {}
    for row in rows:
        target_id = row["id"]
        context = privacy_contexts[target_id]
        visible_profile = can_view_profile_context(context)
        visible_clubs = can_view_clubs_context(context)
        visible_attendance = can_view_attendance_context(context)
        visible_activity = can_view_activity_context(context)
        target_favorites = favorite_sets.get(target_id, set())
        target_friends = friend_sets.get(target_id, set())
        profiles[target_id] = {
            "id": target_id,
            "name": row["name"],
            "email": row.get("email") if visible_profile else None,
            "program": row.get("program") if visible_profile else None,
            "year": row.get("year") if visible_profile else None,
            "avatarColor": row.get("avatarColor") or row.get("avatar_color"),
            "profileImageUrl": row.get("profileImageUrl") or row.get("profile_image_url"),
            "attendingEventIds": attending_sets.get(target_id, []) if visible_attendance else [],
            "sharedClubCount": len(viewer_favorites & target_favorites) if viewer_id and visible_clubs else 0,
            "mutualFriendsCount": len((viewer_friends & target_friends) - {viewer_id}) if viewer_id else 0,
            "canReceiveFriendRequests": can_send_friend_request_context(context),
            "canReceiveMessages": can_send_message_context(context),
            "canReceiveEventInvites": can_send_event_invite_context(context),
            "showInSearch": can_show_in_search_context(context),
            "isProfileRestricted": not visible_profile and not context["isSelf"],
            "privacyNote": privacy_note_for_profile(context),
            "_canViewAttendance": visible_attendance,
            "_canViewActivity": visible_activity,
        }

    return profiles


def _get_pending_request_maps(user_id: str, target_ids: list[str]) -> tuple[dict[str, str], dict[str, str]]:
    if not target_ids:
        return {}, {}

    rows = get_collection("friend_requests").find(
        {
            "status": "pending",
            "$or": [
                {"senderUserId": user_id, "receiverUserId": {"$in": target_ids}},
                {"receiverUserId": user_id, "senderUserId": {"$in": target_ids}},
            ],
        }
    )

    outgoing: dict[str, str] = {}
    incoming: dict[str, str] = {}
    for row in rows:
        sender = row.get("senderUserId") or row.get("sender_user_id")
        receiver = row.get("receiverUserId") or row.get("receiver_user_id")
        if sender == user_id:
            outgoing[receiver] = row["id"]
        else:
            incoming[sender] = row["id"]
    return outgoing, incoming


def get_friends_for_user(user_id: str) -> list[dict]:
    friend_links = list(get_collection("friends").find({"userId": user_id}))
    friend_ids = [link["friendId"] for link in friend_links if link.get("friendId")]
    users = {
        user["id"]: user
        for user in get_collection("users").find({"id": {"$in": friend_ids}}, {"id": 1, "name": 1})
    }
    target_ids = sorted(friend_ids, key=lambda fid: (users.get(fid, {}).get("name") or "").lower())
    profiles = _get_user_profile_map(target_ids, viewer_id=user_id)
    return [profiles[target_id] for target_id in target_ids if target_id in profiles]


def are_friends(user_id: str, other_user_id: str) -> bool:
    return (
        get_collection("friends").find_one({"userId": user_id, "friendId": other_user_id}) is not None
    )


def search_users_for_friendship(user_id: str, query: str, limit: int = 8) -> list[dict]:
    normalized_query = query.strip().lower()
    users = get_collection("users")

    if normalized_query:
        pattern = re.compile(re.escape(normalized_query), re.IGNORECASE)
        rows = list(
            users.find(
                {
                    "id": {"$ne": user_id},
                    "$or": [
                        {"name": {"$regex": pattern}},
                        {"email": {"$regex": pattern}},
                    ],
                }
            )
            .sort("name", 1)
            .limit(limit * 3)
        )
    else:
        rows = list(
            users.find({"id": {"$ne": user_id}})
            .sort([("is_friend_profile", 1), ("name", 1)])
            .limit(limit * 3)
        )

    target_ids = [row["id"] for row in rows]
    profiles = _get_user_profile_map(target_ids, viewer_id=user_id)
    friend_ids = _get_friend_sets([user_id]).get(user_id, set())
    outgoing_requests, incoming_requests = _get_pending_request_maps(user_id, target_ids)

    results: list[dict] = []
    for target_id in target_ids:
        profile = profiles.get(target_id)
        if profile is None or not profile.get("showInSearch", True):
            continue

        status = "none"
        request_id = None
        if target_id in friend_ids:
            status = "friends"
        elif target_id in outgoing_requests:
            status = "requested"
            request_id = outgoing_requests[target_id]
        elif target_id in incoming_requests:
            status = "incoming_request"
            request_id = incoming_requests[target_id]

        results.append(
            {
                **profile,
                "status": status,
                "requestId": request_id,
            }
        )
        if len(results) >= limit:
            break
    return results


def create_friend_request(sender_user_id: str, receiver_user_id: str) -> dict:
    if sender_user_id == receiver_user_id:
        raise ValueError("You cannot send a friend request to yourself.")

    if get_collection("users").find_one({"id": receiver_user_id}) is None:
        raise LookupError("User not found.")

    if get_collection("friends").find_one({"userId": sender_user_id, "friendId": receiver_user_id}) is not None:
        raise ValueError("You are already friends with this student.")

    privacy_context = build_privacy_context(None, sender_user_id, receiver_user_id)
    if not can_send_friend_request_context(privacy_context):
        raise PermissionError(_friend_request_block_message(privacy_context))

    existing_request = get_collection("friend_requests").find_one(
        {
            "status": "pending",
            "$or": [
                {"senderUserId": sender_user_id, "receiverUserId": receiver_user_id},
                {"senderUserId": receiver_user_id, "receiverUserId": sender_user_id},
            ],
        },
        sort=[("createdAt", -1)],
    )
    if existing_request is not None:
        sender = existing_request.get("senderUserId") or existing_request.get("sender_user_id")
        if sender == sender_user_id:
            raise ValueError("Friend request already sent.")
        raise ValueError("This student has already sent you a friend request.")

    request_id = f"fr_{uuid4().hex[:12]}"
    get_collection("friend_requests").insert_one(
        {
            "id": request_id,
            "senderUserId": sender_user_id,
            "receiverUserId": receiver_user_id,
            "status": "pending",
            "createdAt": _now_iso(),
        }
    )

    profile = _get_user_profile_map([receiver_user_id], viewer_id=sender_user_id).get(receiver_user_id)
    return {
        "id": request_id,
        "status": "pending",
        "receiverUserId": receiver_user_id,
        "user": profile,
    }


def get_pending_friend_requests(user_id: str) -> dict[str, list[dict]]:
    requests = get_collection("friend_requests")
    incoming_rows = list(
        requests.find({"receiverUserId": user_id, "status": "pending"}).sort([("createdAt", -1)])
    )
    outgoing_rows = list(
        requests.find({"senderUserId": user_id, "status": "pending"}).sort([("createdAt", -1)])
    )

    target_ids = [row.get("senderUserId") or row.get("sender_user_id") for row in incoming_rows]
    target_ids.extend(row.get("receiverUserId") or row.get("receiver_user_id") for row in outgoing_rows)
    profiles = _get_user_profile_map(list(dict.fromkeys(target_ids)), viewer_id=user_id)

    def _serialize(row, other_user_id: str, direction: str) -> dict:
        return {
            "id": row["id"],
            "senderUserId": row.get("senderUserId") or row.get("sender_user_id"),
            "receiverUserId": row.get("receiverUserId") or row.get("receiver_user_id"),
            "status": row["status"],
            "createdAt": row.get("createdAt") or row.get("created_at"),
            "direction": direction,
            "user": profiles.get(other_user_id),
        }

    return {
        "incoming": [
            _serialize(row, row.get("senderUserId") or row.get("sender_user_id"), "incoming")
            for row in incoming_rows
        ],
        "outgoing": [
            _serialize(row, row.get("receiverUserId") or row.get("receiver_user_id"), "outgoing")
            for row in outgoing_rows
        ],
    }


def respond_to_friend_request(user_id: str, request_id: str, *, accept: bool) -> dict | None:
    requests = get_collection("friend_requests")
    row = requests.find_one({"id": request_id})
    if row is None:
        return None

    receiver = row.get("receiverUserId") or row.get("receiver_user_id")
    sender = row.get("senderUserId") or row.get("sender_user_id")
    if receiver != user_id:
        raise PermissionError("You cannot respond to this friend request.")
    if row["status"] != "pending":
        raise ValueError("This friend request has already been handled.")

    new_status = "accepted" if accept else "declined"
    requests.update_one({"id": request_id}, {"$set": {"status": new_status}})

    if accept:
        friends = get_collection("friends")
        now = _now_iso()
        if friends.find_one({"userId": sender, "friendId": receiver}) is None:
            friends.insert_one({"userId": sender, "friendId": receiver, "createdAt": now})
        if friends.find_one({"userId": receiver, "friendId": sender}) is None:
            friends.insert_one({"userId": receiver, "friendId": sender, "createdAt": now})

    profile = _get_user_profile_map([sender], viewer_id=user_id).get(sender)
    return {
        "id": row["id"],
        "status": new_status,
        "user": profile,
    }


def remove_friend(user_id: str, friend_id: str) -> bool:
    friends = get_collection("friends")
    existing = friends.find_one({"userId": user_id, "friendId": friend_id})
    if existing is None:
        return False

    friends.delete_many(
        {
            "$or": [
                {"userId": user_id, "friendId": friend_id},
                {"userId": friend_id, "friendId": user_id},
            ]
        }
    )
    return True


def get_friends_going_to_event(user_id: str, event_id: str) -> list[dict] | None:
    event = get_collection("events").find_one({"id": event_id})
    if event is None:
        return None
    status = event.get("status") or "active"
    if status != "active":
        return None

    friend_ids = {
        link["friendId"]
        for link in get_collection("friends").find({"userId": user_id})
        if link.get("friendId")
    }
    attendee_ids = {
        row["userId"]
        for row in get_collection("event_attendees").find({"eventId": event_id})
        if row.get("userId") in friend_ids
    }
    users = {
        user["id"]: user
        for user in get_collection("users").find({"id": {"$in": list(attendee_ids)}}, {"id": 1, "name": 1})
    }
    target_ids = sorted(attendee_ids, key=lambda fid: (users.get(fid, {}).get("name") or "").lower())
    profiles = _get_user_profile_map(target_ids, viewer_id=user_id)

    return [
        profiles[target_id]
        for target_id in target_ids
        if target_id in profiles and profiles[target_id].get("_canViewAttendance", False)
    ]


def get_friend_events_feed(user_id: str) -> list[dict]:
    friend_ids = [
        link["friendId"]
        for link in get_collection("friends").find({"userId": user_id})
        if link.get("friendId")
    ]
    if not friend_ids:
        return []

    attendance_rows = list(
        get_collection("event_attendees").find({"userId": {"$in": friend_ids}})
    )
    event_ids = list({row["eventId"] for row in attendance_rows if row.get("eventId")})
    events = {
        event["id"]: event
        for event in get_collection("events").find({"id": {"$in": event_ids}})
        if (event.get("status") or "active") == "active"
    }
    club_ids = list({event.get("clubId") or event.get("club_id") for event in events.values() if event})
    clubs = {
        club["id"]: club
        for club in get_collection("clubs").find({"id": {"$in": [cid for cid in club_ids if cid]}})
    }
    users = {
        user["id"]: user
        for user in get_collection("users").find({"id": {"$in": friend_ids}}, {"id": 1, "name": 1})
    }

    rows = []
    for attendance in attendance_rows:
        event = events.get(attendance.get("eventId"))
        if event is None:
            continue
        friend_id = attendance["userId"]
        club_id = event.get("clubId") or event.get("club_id")
        club = clubs.get(club_id, {})
        rows.append(
            {
                "event_id": event["id"],
                "title": event.get("title"),
                "club_id": club_id,
                "club_name": club.get("name"),
                "building_id": event.get("building") or event.get("building_id"),
                "floor": event.get("floor"),
                "room": event.get("room"),
                "start_time": event.get("startTime") or event.get("start_time"),
                "end_time": event.get("endTime") or event.get("end_time"),
                "friend_id": friend_id,
                "friend_name": users.get(friend_id, {}).get("name") or "",
            }
        )

    rows.sort(key=lambda row: (row.get("start_time") or "", row.get("friend_name") or ""))
    unique_friend_ids = list(dict.fromkeys(row["friend_id"] for row in rows))
    profiles = _get_user_profile_map(unique_friend_ids, viewer_id=user_id)

    by_event: dict[str, dict] = {}
    for row in rows:
        profile = profiles.get(row["friend_id"])
        if profile is None or not profile.get("_canViewAttendance", False) or not profile.get("_canViewActivity", False):
            continue

        event_id = row["event_id"]
        if event_id not in by_event:
            by_event[event_id] = {
                "eventId": event_id,
                "title": row["title"],
                "clubId": row["club_id"],
                "clubName": row["club_name"],
                "building": row["building_id"],
                "floor": row["floor"],
                "room": row["room"],
                "startTime": row["start_time"],
                "endTime": row["end_time"],
                "friends": [],
            }
        by_event[event_id]["friends"].append(profile)

    return [
        {
            **event,
            "friendCount": len(event["friends"]),
        }
        for event in by_event.values()
    ]
