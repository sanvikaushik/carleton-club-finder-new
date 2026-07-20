from __future__ import annotations

try:
    from ..queries.event_invite_queries import (
        create_event_invite,
        get_event_invite_summary_for_user,
        list_event_invites_for_user,
        respond_to_event_invite,
    )
    from ..queries.event_queries import set_event_attendance
    from ..queries.notification_queries import create_notification
    from ._helpers import _get_authenticated_user, _serialize_event_invite, _serialize_social_user
except ImportError:
    from queries.event_invite_queries import (
        create_event_invite,
        get_event_invite_summary_for_user,
        list_event_invites_for_user,
        respond_to_event_invite,
    )
    from queries.event_queries import set_event_attendance
    from queries.notification_queries import create_notification
    from blueprints._helpers import _get_authenticated_user, _serialize_event_invite, _serialize_social_user
from flask import Blueprint, jsonify, request

invites_bp = Blueprint("api_invites", __name__, url_prefix="/api")

@invites_bp.route("/events/<event_id>/invites", methods=["GET"])
def api_event_invites_for_event(event_id: str):
    user = _get_authenticated_user()
    if user is None:
        return jsonify({"error": "Authentication required"}), 401

    payload = get_event_invite_summary_for_user(user["id"], event_id)
    if payload is None:
        return jsonify({"error": "Event not found"}), 404

    return jsonify(
        {
            "eventId": payload["eventId"],
            "incoming": [_serialize_event_invite(invite) for invite in payload["incoming"]],
            "outgoing": [_serialize_event_invite(invite) for invite in payload["outgoing"]],
            "accepted": [_serialize_event_invite(invite) for invite in payload["accepted"]],
            "invitableFriends": [_serialize_social_user(friend) for friend in payload["invitableFriends"]],
        }
    )

@invites_bp.route("/events/<event_id>/invites", methods=["POST"])
def api_create_event_invite(event_id: str):
    user = _get_authenticated_user()
    if user is None:
        return jsonify({"error": "Authentication required"}), 401

    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify({"error": "Invalid request body", "details": "Expected a JSON object."}), 400

    recipient_user_id = str(payload.get("recipientUserId", "")).strip()
    if not recipient_user_id:
        return jsonify({"error": "recipientUserId is required"}), 400

    message = str(payload.get("message", "")).strip()
    try:
        invite = create_event_invite(user["id"], event_id, recipient_user_id, message)
    except LookupError as exc:
        return jsonify({"error": str(exc)}), 404
    except PermissionError as exc:
        return jsonify({"error": str(exc)}), 403
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 409

    create_notification(
        user_id=recipient_user_id,
        notification_type="event_invite",
        title=f"{user['name']} invited you to {invite['event']['title']}",
        message=message or f"Open the event to accept or decline the invite.",
        actor_user_id=user["id"],
        event_id=event_id,
        club_id=invite["event"]["clubId"],
        link="/friends",
    )

    return jsonify({"invite": _serialize_event_invite(invite)}), 201

@invites_bp.route("/users/me/event-invites", methods=["GET"])
def api_my_event_invites():
    user = _get_authenticated_user()
    if user is None:
        return jsonify({"error": "Authentication required"}), 401

    payload = list_event_invites_for_user(user["id"])
    return jsonify(
        {
            "incoming": [_serialize_event_invite(invite) for invite in payload["incoming"]],
            "outgoing": [_serialize_event_invite(invite) for invite in payload["outgoing"]],
            "history": [_serialize_event_invite(invite) for invite in payload["history"]],
        }
    )

@invites_bp.route("/event-invites/<invite_id>/accept", methods=["POST"])
def api_accept_event_invite(invite_id: str):
    user = _get_authenticated_user()
    if user is None:
        return jsonify({"error": "Authentication required"}), 401

    try:
        invite = respond_to_event_invite(user["id"], invite_id, accept=True)
    except PermissionError as exc:
        return jsonify({"error": str(exc)}), 403
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 409

    if invite is None:
        return jsonify({"error": "Invite not found"}), 404

    attendance_count, attending_event_ids = set_event_attendance(user["id"], invite["event_id"], True)
    if attendance_count is None:
        return jsonify({"error": "This event is no longer available."}), 409

    create_notification(
        user_id=invite["sender_user_id"],
        notification_type="invite_accepted",
        title=f"{user['name']} accepted your invite",
        message=f"{user['name']} is now going to {invite['event']['title']}.",
        actor_user_id=user["id"],
        event_id=invite["event_id"],
        club_id=invite["event"]["clubId"],
        link=f"/event/{invite['event_id']}",
    )

    return jsonify(
        {
            "invite": _serialize_event_invite(invite),
            "attendanceCount": attendance_count,
            "attendingEventIds": attending_event_ids,
        }
    )

@invites_bp.route("/event-invites/<invite_id>/decline", methods=["POST"])
def api_decline_event_invite(invite_id: str):
    user = _get_authenticated_user()
    if user is None:
        return jsonify({"error": "Authentication required"}), 401

    try:
        invite = respond_to_event_invite(user["id"], invite_id, accept=False)
    except PermissionError as exc:
        return jsonify({"error": str(exc)}), 403
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 409

    if invite is None:
        return jsonify({"error": "Invite not found"}), 404

    return jsonify({"invite": _serialize_event_invite(invite)})

