from __future__ import annotations

try:
    from ..queries.friend_queries import (
        create_friend_request,
        get_friend_events_feed,
        get_friends_for_user,
        get_friends_going_to_event,
        get_pending_friend_requests,
        remove_friend,
        respond_to_friend_request,
        search_users_for_friendship,
    )
    from ..queries.notification_queries import create_notification
    from ..queries.user_queries import get_user_by_id
    from ._helpers import _get_authenticated_user, _get_primary_user, _serialize_friend_summary
except ImportError:
    from queries.friend_queries import (
        create_friend_request,
        get_friend_events_feed,
        get_friends_for_user,
        get_friends_going_to_event,
        get_pending_friend_requests,
        remove_friend,
        respond_to_friend_request,
        search_users_for_friendship,
    )
    from queries.notification_queries import create_notification
    from queries.user_queries import get_user_by_id
    from blueprints._helpers import _get_authenticated_user, _get_primary_user, _serialize_friend_summary
from flask import Blueprint, jsonify, request

friends_bp = Blueprint("api_friends", __name__, url_prefix="/api")

@friends_bp.route("/friends", methods=["GET"])
def api_friends():
    user = _get_primary_user()
    return jsonify([_serialize_friend_summary(friend) for friend in get_friends_for_user(user["id"])])

@friends_bp.route("/users/search", methods=["GET"])
def api_search_users():
    user = _get_authenticated_user()
    if user is None:
        return jsonify({"error": "Authentication required"}), 401

    query = request.args.get("q", "")
    results = search_users_for_friendship(user["id"], query)
    return jsonify([
        {
            **_serialize_friend_summary(result),
            "status": result.get("status", "none"),
            "requestId": result.get("requestId"),
        }
        for result in results
    ])

@friends_bp.route("/friends/requests", methods=["GET"])
def api_friend_requests():
    user = _get_authenticated_user()
    if user is None:
        return jsonify({"error": "Authentication required"}), 401

    requests_payload = get_pending_friend_requests(user["id"])
    return jsonify(
        {
            "incoming": [
                {
                    "id": item["id"],
                    "senderUserId": item["senderUserId"],
                    "receiverUserId": item["receiverUserId"],
                    "status": item["status"],
                    "createdAt": item["createdAt"],
                    "direction": item["direction"],
                    "user": _serialize_friend_summary(item["user"]) if item.get("user") else None,
                }
                for item in requests_payload["incoming"]
            ],
            "outgoing": [
                {
                    "id": item["id"],
                    "senderUserId": item["senderUserId"],
                    "receiverUserId": item["receiverUserId"],
                    "status": item["status"],
                    "createdAt": item["createdAt"],
                    "direction": item["direction"],
                    "user": _serialize_friend_summary(item["user"]) if item.get("user") else None,
                }
                for item in requests_payload["outgoing"]
            ],
        }
    )

@friends_bp.route("/friends/request", methods=["POST"])
def api_send_friend_request():
    user = _get_authenticated_user()
    if user is None:
        return jsonify({"error": "Authentication required"}), 401

    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify({"error": "Invalid request body", "details": "Expected a JSON object."}), 400

    receiver_user_id = str(payload.get("receiverUserId", "")).strip()
    if not receiver_user_id:
        return jsonify({"error": "receiverUserId is required"}), 400

    try:
        created_request = create_friend_request(user["id"], receiver_user_id)
    except LookupError:
        return jsonify({"error": "Student not found"}), 404
    except PermissionError as exc:
        return jsonify({"error": str(exc)}), 403
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 409

    receiver_user = get_user_by_id(receiver_user_id)
    if receiver_user is not None:
        create_notification(
            user_id=receiver_user_id,
            notification_type="friend_request",
            title=f"{user['name']} sent you a friend request",
            message=f"Open Friends to accept or decline {user['name']}'s request.",
            actor_user_id=user["id"],
            link="/friends",
            dedupe_existing=True,
        )

    return jsonify(
        {
            "id": created_request["id"],
            "status": created_request["status"],
            "receiverUserId": created_request["receiverUserId"],
            "user": _serialize_friend_summary(created_request["user"]) if created_request.get("user") else None,
        }
    ), 201

@friends_bp.route("/friends/request/<request_id>/accept", methods=["POST"])
def api_accept_friend_request(request_id: str):
    user = _get_authenticated_user()
    if user is None:
        return jsonify({"error": "Authentication required"}), 401

    try:
        result = respond_to_friend_request(user["id"], request_id, accept=True)
    except PermissionError as exc:
        return jsonify({"error": str(exc)}), 403
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 409

    if result is None:
        return jsonify({"error": "Friend request not found"}), 404

    if result.get("user"):
        create_notification(
            user_id=result["user"]["id"],
            notification_type="friend_accept",
            title=f"{user['name']} accepted your friend request",
            message=f"You are now friends with {user['name']}.",
            actor_user_id=user["id"],
            link="/friends",
            dedupe_existing=True,
        )

    return jsonify(
        {
            "id": result["id"],
            "status": result["status"],
            "user": _serialize_friend_summary(result["user"]) if result.get("user") else None,
        }
    )

@friends_bp.route("/friends/request/<request_id>/decline", methods=["POST"])
def api_decline_friend_request(request_id: str):
    user = _get_authenticated_user()
    if user is None:
        return jsonify({"error": "Authentication required"}), 401

    try:
        result = respond_to_friend_request(user["id"], request_id, accept=False)
    except PermissionError as exc:
        return jsonify({"error": str(exc)}), 403
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 409

    if result is None:
        return jsonify({"error": "Friend request not found"}), 404

    return jsonify({"id": result["id"], "status": result["status"]})

@friends_bp.route("/friends/<friend_id>", methods=["DELETE"])
def api_remove_friend(friend_id: str):
    user = _get_authenticated_user()
    if user is None:
        return jsonify({"error": "Authentication required"}), 401

    removed = remove_friend(user["id"], friend_id)
    if not removed:
        return jsonify({"error": "Friend not found"}), 404

    return jsonify({"friendId": friend_id, "removed": True})

@friends_bp.route("/events/<event_id>/friends-going", methods=["GET"])
def api_event_friends_going(event_id: str):
    user = _get_authenticated_user()
    if user is None:
        return jsonify({"error": "Authentication required"}), 401

    friends = get_friends_going_to_event(user["id"], event_id)
    if friends is None:
        return jsonify({"error": "Event not found"}), 404

    return jsonify(
        {
            "eventId": event_id,
            "count": len(friends),
            "currentUserGoing": event_id in set(user.get("attendingEventIds", [])),
            "friends": [_serialize_friend_summary(friend) for friend in friends],
        }
    )

@friends_bp.route("/users/me/friends-events", methods=["GET"])
def api_friends_events():
    user = _get_authenticated_user()
    if user is None:
        return jsonify({"error": "Authentication required"}), 401

    events = get_friend_events_feed(user["id"])
    return jsonify(
        [
            {
                **event,
                "friends": [_serialize_friend_summary(friend) for friend in event["friends"]],
            }
            for event in events
        ]
    )

