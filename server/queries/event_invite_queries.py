from __future__ import annotations

from datetime import datetime, timezone
from uuid import uuid4

try:
    from ..db import get_collection
    from .friend_queries import are_friends
    from .privacy_queries import build_privacy_context, can_send_event_invite_context
except ImportError:
    from db import get_collection
    from queries.friend_queries import are_friends
    from queries.privacy_queries import build_privacy_context, can_send_event_invite_context


def _now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def _invite_block_message(context: dict) -> str:
    if context["settings"]["allowEventInvitesFrom"] == "nobody":
        return "This user is not accepting event invites."
    return "You can only invite friends to events."


def _serialize_user_doc(user: dict | None) -> dict[str, str | None]:
    if user is None:
        return {
            "id": None,
            "name": None,
            "email": None,
            "program": None,
            "year": None,
            "avatarColor": None,
            "profileImageUrl": None,
        }
    return {
        "id": user.get("id"),
        "name": user.get("name"),
        "email": user.get("email"),
        "program": user.get("program"),
        "year": user.get("year"),
        "avatarColor": user.get("avatarColor") or user.get("avatar_color"),
        "profileImageUrl": user.get("profileImageUrl") or user.get("profile_image_url"),
    }


def _serialize_invite(invite: dict, event: dict, club: dict, sender: dict | None, recipient: dict | None) -> dict:
    event_id = invite.get("eventId") or invite.get("event_id")
    return {
        "id": invite["id"],
        "event_id": event_id,
        "sender_user_id": invite.get("senderUserId") or invite.get("sender_user_id"),
        "recipient_user_id": invite.get("recipientUserId") or invite.get("recipient_user_id"),
        "status": invite["status"],
        "message": invite.get("message"),
        "created_at": invite.get("createdAt") or invite.get("created_at"),
        "responded_at": invite.get("respondedAt") or invite.get("responded_at"),
        "event": {
            "id": event_id,
            "title": event.get("title"),
            "clubId": event.get("clubId") or event.get("club_id"),
            "clubName": club.get("name"),
            "building": event.get("building") or event.get("building_id"),
            "room": event.get("room"),
            "startTime": event.get("startTime") or event.get("start_time"),
            "endTime": event.get("endTime") or event.get("end_time"),
            "status": (event.get("status") or "active"),
        },
        "sender": _serialize_user_doc(sender),
        "recipient": _serialize_user_doc(recipient),
    }


def _hydrate_invites(invites: list[dict]) -> list[dict]:
    if not invites:
        return []

    event_ids = list({inv.get("eventId") or inv.get("event_id") for inv in invites})
    sender_ids = [inv.get("senderUserId") or inv.get("sender_user_id") for inv in invites]
    recipient_ids = [inv.get("recipientUserId") or inv.get("recipient_user_id") for inv in invites]
    user_ids = list({uid for uid in [*sender_ids, *recipient_ids] if uid})

    events = {
        event["id"]: event
        for event in get_collection("events").find({"id": {"$in": [eid for eid in event_ids if eid]}})
    }
    club_ids = list(
        {
            (events[eid].get("clubId") or events[eid].get("club_id"))
            for eid in events
            if events[eid].get("clubId") or events[eid].get("club_id")
        }
    )
    clubs = {
        club["id"]: club for club in get_collection("clubs").find({"id": {"$in": club_ids}})
    }
    users = {
        user["id"]: user for user in get_collection("users").find({"id": {"$in": user_ids}})
    }

    hydrated = []
    for invite in invites:
        event_id = invite.get("eventId") or invite.get("event_id")
        event = events.get(event_id)
        if event is None:
            continue
        club_id = event.get("clubId") or event.get("club_id")
        sender_id = invite.get("senderUserId") or invite.get("sender_user_id")
        recipient_id = invite.get("recipientUserId") or invite.get("recipient_user_id")
        hydrated.append(
            _serialize_invite(
                invite,
                event,
                clubs.get(club_id, {}),
                users.get(sender_id),
                users.get(recipient_id),
            )
        )

    hydrated.sort(key=lambda item: (item.get("created_at") or "", item.get("id") or ""), reverse=True)
    return hydrated


def create_event_invite(sender_user_id: str, event_id: str, recipient_user_id: str, message: str | None = None) -> dict:
    if sender_user_id == recipient_user_id:
        raise ValueError("You cannot invite yourself.")
    if not are_friends(sender_user_id, recipient_user_id):
        raise PermissionError("You can only invite friends to events.")

    cleaned_message = (message or "").strip()
    if len(cleaned_message) > 240:
        raise ValueError("Invite message must be 240 characters or fewer.")

    event_row = get_collection("events").find_one({"id": event_id})
    if event_row is None:
        raise LookupError("Event not found.")
    if (event_row.get("status") or "active") != "active":
        raise ValueError("This event is not accepting invites.")

    if get_collection("users").find_one({"id": recipient_user_id}) is None:
        raise LookupError("Student not found.")

    privacy_context = build_privacy_context(None, sender_user_id, recipient_user_id)
    if not can_send_event_invite_context(privacy_context):
        raise PermissionError(_invite_block_message(privacy_context))

    existing = get_collection("event_invites").find_one(
        {
            "eventId": event_id,
            "senderUserId": sender_user_id,
            "recipientUserId": recipient_user_id,
            "status": "pending",
        }
    )
    if existing is not None:
        raise ValueError("An invite is already pending for this friend.")

    invite_id = f"invite_{uuid4().hex[:12]}"
    get_collection("event_invites").insert_one(
        {
            "id": invite_id,
            "eventId": event_id,
            "senderUserId": sender_user_id,
            "recipientUserId": recipient_user_id,
            "status": "pending",
            "message": cleaned_message or None,
            "createdAt": _now_iso(),
            "respondedAt": None,
        }
    )

    rows = _hydrate_invites(list(get_collection("event_invites").find({"id": invite_id})))
    return rows[0] if rows else {}


def get_event_invite_summary_for_user(user_id: str, event_id: str) -> dict | None:
    if get_collection("events").find_one({"id": event_id}) is None:
        return None

    friend_links = list(get_collection("friends").find({"userId": user_id}))
    friend_ids = [link["friendId"] for link in friend_links if link.get("friendId")]
    friend_users = list(get_collection("users").find({"id": {"$in": friend_ids}}))
    friend_users.sort(key=lambda user: (user.get("name") or "").lower())

    invites = get_collection("event_invites")
    blocked_ids: set[str] = set()
    for invite in invites.find(
        {
            "eventId": event_id,
            "status": {"$in": ["pending", "accepted"]},
            "$or": [
                {"senderUserId": user_id},
                {"recipientUserId": user_id},
            ],
        }
    ):
        if (invite.get("senderUserId") or invite.get("sender_user_id")) == user_id:
            blocked_ids.add(invite.get("recipientUserId") or invite.get("recipient_user_id"))
        else:
            blocked_ids.add(invite.get("senderUserId") or invite.get("sender_user_id"))

    invitable_friends = []
    for row in friend_users:
        if row["id"] in blocked_ids:
            continue
        privacy_context = build_privacy_context(None, user_id, row["id"])
        if not can_send_event_invite_context(privacy_context):
            continue
        invitable_friends.append(
            {
                "id": row["id"],
                "name": row.get("name"),
                "email": row.get("email"),
                "program": row.get("program"),
                "year": row.get("year"),
                "avatarColor": row.get("avatarColor") or row.get("avatar_color"),
                "profileImageUrl": row.get("profileImageUrl") or row.get("profile_image_url"),
            }
        )

    incoming = _hydrate_invites(
        list(invites.find({"eventId": event_id, "recipientUserId": user_id, "status": "pending"}))
    )
    outgoing = _hydrate_invites(
        list(invites.find({"eventId": event_id, "senderUserId": user_id, "status": "pending"}))
    )
    accepted = _hydrate_invites(
        list(
            invites.find(
                {
                    "eventId": event_id,
                    "status": "accepted",
                    "$or": [
                        {"senderUserId": user_id},
                        {"recipientUserId": user_id},
                    ],
                }
            )
        )
    )

    return {
        "eventId": event_id,
        "incoming": incoming,
        "outgoing": outgoing,
        "accepted": accepted,
        "invitableFriends": invitable_friends,
    }


def list_event_invites_for_user(user_id: str) -> dict[str, list[dict]]:
    invites = get_collection("event_invites")
    incoming = _hydrate_invites(list(invites.find({"recipientUserId": user_id, "status": "pending"})))
    outgoing = _hydrate_invites(list(invites.find({"senderUserId": user_id, "status": "pending"})))
    history = _hydrate_invites(
        list(
            invites.find(
                {
                    "$or": [
                        {"senderUserId": user_id},
                        {"recipientUserId": user_id},
                    ],
                    "status": {"$ne": "pending"},
                }
            )
        )
    )

    return {
        "incoming": incoming,
        "outgoing": outgoing,
        "history": history,
    }


def respond_to_event_invite(user_id: str, invite_id: str, *, accept: bool) -> dict | None:
    invites = get_collection("event_invites")
    invite_row = invites.find_one({"id": invite_id})
    if invite_row is None:
        return None

    recipient = invite_row.get("recipientUserId") or invite_row.get("recipient_user_id")
    if recipient != user_id:
        raise PermissionError("You cannot respond to this invite.")
    if invite_row["status"] != "pending":
        raise ValueError("This invite has already been handled.")

    event_id = invite_row.get("eventId") or invite_row.get("event_id")
    event_row = get_collection("events").find_one({"id": event_id})
    if event_row is None:
        return None
    if accept and (event_row.get("status") or "active") != "active":
        raise ValueError("This event is no longer accepting invites.")

    new_status = "accepted" if accept else "declined"
    invites.update_one(
        {"id": invite_id},
        {"$set": {"status": new_status, "respondedAt": _now_iso()}},
    )

    rows = _hydrate_invites(list(invites.find({"id": invite_id})))
    return rows[0] if rows else None
