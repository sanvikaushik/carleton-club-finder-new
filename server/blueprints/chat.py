from __future__ import annotations

try:
    from ..queries.chat_queries import (
        create_or_get_direct_conversation,
        get_conversation_for_user,
        list_conversations_for_user,
        list_messages_for_conversation,
        mark_conversation_read,
        send_message,
    )
    from ..queries.notification_queries import create_notification
    from ._helpers import _get_authenticated_user, _serialize_conversation, _serialize_message
except ImportError:
    from queries.chat_queries import (
        create_or_get_direct_conversation,
        get_conversation_for_user,
        list_conversations_for_user,
        list_messages_for_conversation,
        mark_conversation_read,
        send_message,
    )
    from queries.notification_queries import create_notification
    from blueprints._helpers import _get_authenticated_user, _serialize_conversation, _serialize_message
from flask import Blueprint, jsonify, request

chat_bp = Blueprint("api_chat", __name__, url_prefix="/api")

@chat_bp.route("/conversations", methods=["GET"])
def api_conversations():
    user = _get_authenticated_user()
    if user is None:
        return jsonify({"error": "Authentication required"}), 401

    conversations = list_conversations_for_user(user["id"])
    return jsonify([_serialize_conversation(conversation) for conversation in conversations])

@chat_bp.route("/conversations", methods=["POST"])
def api_create_conversation():
    user = _get_authenticated_user()
    if user is None:
        return jsonify({"error": "Authentication required"}), 401

    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify({"error": "Invalid request body", "details": "Expected a JSON object."}), 400

    friend_user_id = str(payload.get("friendUserId", "")).strip()
    if not friend_user_id:
        return jsonify({"error": "friendUserId is required"}), 400

    try:
        conversation = create_or_get_direct_conversation(user["id"], friend_user_id)
    except LookupError as exc:
        return jsonify({"error": str(exc)}), 404
    except PermissionError as exc:
        return jsonify({"error": str(exc)}), 403
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 409

    return jsonify(_serialize_conversation(conversation)), 201

@chat_bp.route("/conversations/<conversation_id>", methods=["GET"])
def api_conversation_detail(conversation_id: str):
    user = _get_authenticated_user()
    if user is None:
        return jsonify({"error": "Authentication required"}), 401

    conversation = get_conversation_for_user(user["id"], conversation_id)
    if conversation is None:
        return jsonify({"error": "Conversation not found"}), 404

    return jsonify(_serialize_conversation(conversation))

@chat_bp.route("/conversations/<conversation_id>/messages", methods=["GET"])
def api_conversation_messages(conversation_id: str):
    user = _get_authenticated_user()
    if user is None:
        return jsonify({"error": "Authentication required"}), 401

    messages = list_messages_for_conversation(user["id"], conversation_id)
    if messages is None:
        return jsonify({"error": "Conversation not found"}), 404

    return jsonify([_serialize_message(message) for message in messages])

@chat_bp.route("/conversations/<conversation_id>/messages", methods=["POST"])
def api_conversation_send_message(conversation_id: str):
    user = _get_authenticated_user()
    if user is None:
        return jsonify({"error": "Authentication required"}), 401

    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify({"error": "Invalid request body", "details": "Expected a JSON object."}), 400

    body = str(payload.get("body", ""))
    try:
        message, recipient_user_id = send_message(user["id"], conversation_id, body)
    except PermissionError as exc:
        return jsonify({"error": str(exc)}), 403
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400

    create_notification(
        user_id=recipient_user_id,
        notification_type="direct_message",
        title=f"New message from {user['name']}",
        message=message["body"][:120],
        actor_user_id=user["id"],
        link=f"/messages/{conversation_id}",
    )

    return jsonify({"message": _serialize_message(message)}), 201

@chat_bp.route("/conversations/<conversation_id>/read", methods=["POST"])
def api_conversation_mark_read(conversation_id: str):
    user = _get_authenticated_user()
    if user is None:
        return jsonify({"error": "Authentication required"}), 401

    updated_count = mark_conversation_read(user["id"], conversation_id)
    if updated_count is None:
        return jsonify({"error": "Conversation not found"}), 404

    return jsonify({"updatedCount": updated_count})

