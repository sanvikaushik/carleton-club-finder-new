from __future__ import annotations

try:
    from ..queries.auth_queries import create_auth_user, get_auth_user_by_email, get_auth_user_by_id
    from ..queries.user_queries import get_user_by_id, update_user_profile_image
    from ..uploads import UploadValidationError, save_image_upload
    from ._helpers import (
        _get_authenticated_user,
        _serialize_auth_user,
        _validate_login_payload,
        _validate_signup_payload,
    )
except ImportError:
    from queries.auth_queries import create_auth_user, get_auth_user_by_email, get_auth_user_by_id
    from queries.user_queries import get_user_by_id, update_user_profile_image
    from uploads import UploadValidationError, save_image_upload
    from blueprints._helpers import (
        _get_authenticated_user,
        _serialize_auth_user,
        _validate_login_payload,
        _validate_signup_payload,
    )
from flask import Blueprint, jsonify, request, session
from werkzeug.security import check_password_hash, generate_password_hash

auth_bp = Blueprint("api_auth", __name__, url_prefix="/api")

@auth_bp.route("/auth/signup", methods=["POST"])
def api_auth_signup():
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify({"error": "Invalid request body", "details": "Expected a JSON object."}), 400

    normalized, field_errors = _validate_signup_payload(payload)
    if field_errors:
        return jsonify({"error": "Invalid sign up data", "fieldErrors": field_errors}), 400

    existing_user = get_auth_user_by_email(normalized["email"])
    if existing_user is not None:
        return jsonify({
            "error": "Account already exists",
            "fieldErrors": {"email": "An account with this email already exists."},
        }), 409

    created_user = create_auth_user(
        full_name=normalized["fullName"],
        email=normalized["email"],
        password_hash=generate_password_hash(normalized["password"]),
        program=normalized["program"] or None,
        year=normalized["year"] or None,
    )
    session["user_id"] = created_user["id"]
    user = get_user_by_id(created_user["id"])
    return jsonify(_serialize_auth_user(user)), 201

@auth_bp.route("/auth/login", methods=["POST"])
def api_auth_login():
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify({"error": "Invalid request body", "details": "Expected a JSON object."}), 400

    normalized, field_errors = _validate_login_payload(payload)
    if field_errors:
        return jsonify({"error": "Invalid login data", "fieldErrors": field_errors}), 400

    existing_user = get_auth_user_by_email(normalized["email"])
    if existing_user is None or not existing_user.get("password_hash") or not check_password_hash(
        existing_user["password_hash"], normalized["password"]
    ):
        return jsonify({"error": "Invalid email or password"}), 401

    session["user_id"] = existing_user["id"]
    user = get_user_by_id(existing_user["id"])
    return jsonify(_serialize_auth_user(user))

@auth_bp.route("/auth/logout", methods=["POST"])
def api_auth_logout():
    session.pop("user_id", None)
    return jsonify({"ok": True})

@auth_bp.route("/auth/me", methods=["GET"])
def api_auth_me():
    user = _get_authenticated_user()
    if user is None:
        return jsonify({"user": None})
    return jsonify({"user": _serialize_auth_user(user)})

@auth_bp.route("/users/me/profile-image", methods=["POST"])
def api_upload_profile_image():
    user = _get_authenticated_user()
    if user is None:
        return jsonify({"error": "Authentication required"}), 401

    image_file = request.files.get("image")
    if image_file is None:
        return jsonify({"error": "Image file is required."}), 400

    try:
        image_url = save_image_upload(
            image_file,
            folder="profiles",
            entity_id=user["id"],
            existing_url=user.get("profileImageUrl"),
        )
    except UploadValidationError as exc:
        return jsonify({"error": str(exc)}), 400

    updated = update_user_profile_image(user["id"], image_url)
    return jsonify({"imageUrl": image_url, "user": _serialize_auth_user(updated)})

