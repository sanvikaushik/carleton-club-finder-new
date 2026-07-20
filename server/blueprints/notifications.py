from __future__ import annotations

try:
    from ..queries.notification_queries import (
        dismiss_notification,
        get_unread_notification_count,
        list_notifications_for_user,
        mark_all_notifications_read,
        mark_notification_read,
    )
    from ._helpers import _get_authenticated_user, _serialize_notification, _truthy
except ImportError:
    from queries.notification_queries import (
        dismiss_notification,
        get_unread_notification_count,
        list_notifications_for_user,
        mark_all_notifications_read,
        mark_notification_read,
    )
    from blueprints._helpers import _get_authenticated_user, _serialize_notification, _truthy
from flask import Blueprint, jsonify, request

notifications_bp = Blueprint("api_notifications", __name__, url_prefix="/api")

@notifications_bp.route("/notifications", methods=["GET"])
def api_notifications():
    user = _get_authenticated_user()
    if user is None:
        return jsonify({"error": "Authentication required"}), 401

    include_dismissed = _truthy(request.args.get("include_dismissed"))
    notifications = list_notifications_for_user(user["id"], include_dismissed=include_dismissed)
    return jsonify([_serialize_notification(notification) for notification in notifications])

@notifications_bp.route("/notifications/unread-count", methods=["GET"])
def api_notifications_unread_count():
    user = _get_authenticated_user()
    if user is None:
        return jsonify({"error": "Authentication required"}), 401

    return jsonify({"count": get_unread_notification_count(user["id"])})

@notifications_bp.route("/notifications/<notification_id>/read", methods=["POST"])
def api_notification_mark_read(notification_id: str):
    user = _get_authenticated_user()
    if user is None:
        return jsonify({"error": "Authentication required"}), 401

    updated = mark_notification_read(user["id"], notification_id)
    if updated is None:
        return jsonify({"error": "Notification not found"}), 404

    return jsonify({"notification": _serialize_notification(updated), "unreadCount": get_unread_notification_count(user["id"])})

@notifications_bp.route("/notifications/read-all", methods=["POST"])
def api_notifications_mark_all_read():
    user = _get_authenticated_user()
    if user is None:
        return jsonify({"error": "Authentication required"}), 401

    updated_count = mark_all_notifications_read(user["id"])
    return jsonify({"updatedCount": updated_count, "unreadCount": get_unread_notification_count(user["id"])})

@notifications_bp.route("/notifications/<notification_id>/dismiss", methods=["POST"])
def api_notification_dismiss(notification_id: str):
    user = _get_authenticated_user()
    if user is None:
        return jsonify({"error": "Authentication required"}), 401

    updated = dismiss_notification(user["id"], notification_id)
    if updated is None:
        return jsonify({"error": "Notification not found"}), 404

    return jsonify({"notification": _serialize_notification(updated), "unreadCount": get_unread_notification_count(user["id"])})

