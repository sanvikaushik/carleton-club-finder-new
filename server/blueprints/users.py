from __future__ import annotations

try:
    from ..queries.club_queries import get_all_clubs, set_club_favorite
    from ..queries.friend_queries import create_friend_request
    from ..queries.interest_queries import (
        get_interest_options,
        get_user_interest_names,
        replace_user_interests,
        set_onboarding_completed,
    )
    from ..queries.notification_queries import create_notification
    from ..queries.privacy_queries import get_user_privacy_settings, update_user_privacy_settings
    from ..queries.user_queries import get_user_by_id
    from ._helpers import (
        _get_authenticated_user,
        _get_primary_user,
        _serialize_auth_user,
        _serialize_privacy_settings,
        _validate_interest_names,
        _validate_privacy_settings_payload,
    )
except ImportError:
    from queries.club_queries import get_all_clubs, set_club_favorite
    from queries.friend_queries import create_friend_request
    from queries.interest_queries import (
        get_interest_options,
        get_user_interest_names,
        replace_user_interests,
        set_onboarding_completed,
    )
    from queries.notification_queries import create_notification
    from queries.privacy_queries import get_user_privacy_settings, update_user_privacy_settings
    from queries.user_queries import get_user_by_id
    from blueprints._helpers import (
        _get_authenticated_user,
        _get_primary_user,
        _serialize_auth_user,
        _serialize_privacy_settings,
        _validate_interest_names,
        _validate_privacy_settings_payload,
    )
from flask import Blueprint, jsonify, request

users_bp = Blueprint("api_users", __name__, url_prefix="/api")

@users_bp.route("/interests", methods=["GET"])
def api_interests():
    return jsonify({"interests": get_interest_options()})

@users_bp.route("/users/me/interests", methods=["GET"])
def api_my_interests():
    user = _get_authenticated_user()
    if user is None:
        return jsonify({"error": "Authentication required"}), 401

    return jsonify({"interests": get_user_interest_names(user["id"])})

@users_bp.route("/users/me/interests", methods=["POST"])
def api_save_my_interests():
    user = _get_authenticated_user()
    if user is None:
        return jsonify({"error": "Authentication required"}), 401

    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify({"error": "Invalid request body", "details": "Expected a JSON object."}), 400

    normalized, field_errors = _validate_interest_names(payload.get("interests", []))
    if field_errors:
        return jsonify({"error": "Invalid interests", "fieldErrors": field_errors}), 400

    saved = replace_user_interests(user["id"], normalized)
    updated_user = get_user_by_id(user["id"])
    return jsonify({"interests": saved, "user": _serialize_auth_user(updated_user)})

@users_bp.route("/users/me/privacy-settings", methods=["GET"])
def api_my_privacy_settings():
    user = _get_authenticated_user()
    if user is None:
        return jsonify({"error": "Authentication required"}), 401

    settings = get_user_privacy_settings(user["id"])
    return jsonify({"settings": _serialize_privacy_settings(settings)})

@users_bp.route("/users/me/privacy-settings", methods=["PUT"])
def api_update_my_privacy_settings():
    user = _get_authenticated_user()
    if user is None:
        return jsonify({"error": "Authentication required"}), 401

    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify({"error": "Invalid request body", "details": "Expected a JSON object."}), 400

    normalized, field_errors = _validate_privacy_settings_payload(payload)
    if field_errors:
        return jsonify({"error": "Invalid privacy settings", "fieldErrors": field_errors}), 400

    updated = update_user_privacy_settings(user["id"], normalized)
    return jsonify({"settings": _serialize_privacy_settings(updated)})

@users_bp.route("/users/me/onboarding", methods=["POST"])
def api_complete_onboarding():
    user = _get_authenticated_user()
    if user is None:
        return jsonify({"error": "Authentication required"}), 401

    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify({"error": "Invalid request body", "details": "Expected a JSON object."}), 400

    interest_names, field_errors = _validate_interest_names(payload.get("interests", []))
    if field_errors:
        return jsonify({"error": "Invalid onboarding data", "fieldErrors": field_errors}), 400

    starter_club_ids = payload.get("starterClubIds", [])
    if not isinstance(starter_club_ids, list):
        return jsonify({"error": "Invalid onboarding data", "fieldErrors": {"starterClubIds": "Starter clubs must be a list."}}), 400

    starter_friend_ids = payload.get("starterFriendIds", [])
    if not isinstance(starter_friend_ids, list):
        return jsonify({"error": "Invalid onboarding data", "fieldErrors": {"starterFriendIds": "Starter friends must be a list."}}), 400

    valid_club_ids = {club["id"] for club in get_all_clubs()}
    normalized_club_ids = []
    for club_id in starter_club_ids[:6]:
        club_id_str = str(club_id).strip()
        if club_id_str in valid_club_ids and club_id_str not in normalized_club_ids:
            normalized_club_ids.append(club_id_str)

    replace_user_interests(user["id"], interest_names)
    for club_id in normalized_club_ids:
        set_club_favorite(user["id"], club_id, True)

    sent_friend_requests = []
    for friend_id in starter_friend_ids[:4]:
        friend_id_str = str(friend_id).strip()
        if not friend_id_str or friend_id_str == user["id"]:
            continue
        try:
            created_request = create_friend_request(user["id"], friend_id_str)
        except (LookupError, PermissionError, ValueError):
            continue

        receiver_user = get_user_by_id(friend_id_str)
        if receiver_user is not None:
            create_notification(
                user_id=friend_id_str,
                notification_type="friend_request",
                title=f"{user['name']} sent you a friend request",
                message=f"Open Friends to accept or decline {user['name']}'s request.",
                actor_user_id=user["id"],
                link="/friends",
                dedupe_existing=True,
            )
        sent_friend_requests.append(created_request["receiverUserId"])

    set_onboarding_completed(user["id"], True)
    updated_user = get_user_by_id(user["id"])
    return jsonify(
        {
            "ok": True,
            "interests": interest_names,
            "starterClubIds": normalized_club_ids,
            "starterFriendIds": sent_friend_requests,
            "user": _serialize_auth_user(updated_user),
        }
    )

@users_bp.route("/profile", methods=["GET"])
@users_bp.route("/user", methods=["GET"])
def api_profile():
    user = _get_primary_user()
    return jsonify(user)

