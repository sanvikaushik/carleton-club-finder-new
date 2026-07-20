from __future__ import annotations

try:
    from ..queries.club_queries import create_club, get_all_clubs, get_club_by_id, set_club_favorite, update_club, update_club_image
    from ..queries.discovery_queries import get_club_detail_bundle
    from ..queries.organizer_queries import can_edit_club, can_manage_club_events, get_managed_clubs_for_user, list_club_memberships
    from ..uploads import UploadValidationError, save_image_upload
    from ._helpers import (
        _get_authenticated_user,
        _get_primary_user,
        _serialize_club,
        _serialize_event,
        _validate_create_club_payload,
    )
except ImportError:
    from queries.club_queries import create_club, get_all_clubs, get_club_by_id, set_club_favorite, update_club, update_club_image
    from queries.discovery_queries import get_club_detail_bundle
    from queries.organizer_queries import can_edit_club, can_manage_club_events, get_managed_clubs_for_user, list_club_memberships
    from uploads import UploadValidationError, save_image_upload
    from blueprints._helpers import (
        _get_authenticated_user,
        _get_primary_user,
        _serialize_club,
        _serialize_event,
        _validate_create_club_payload,
    )
from flask import Blueprint, jsonify, request

clubs_bp = Blueprint("api_clubs", __name__, url_prefix="/api")

@clubs_bp.route("/clubs", methods=["GET"])
def api_clubs():
    user = _get_authenticated_user() or _get_primary_user()
    return jsonify([_serialize_club(club, user) for club in get_all_clubs()])

@clubs_bp.route("/clubs/<club_id>/detail", methods=["GET"])
def api_club_detail(club_id: str):
    user = _get_authenticated_user() or _get_primary_user()
    payload = get_club_detail_bundle(club_id, user["id"] if user else None)
    if payload is None:
        return jsonify({"error": "Club not found"}), 404

    memberships = []
    if can_manage_club_events(user.get("id") if user else None, club_id) or can_edit_club(user.get("id") if user else None, club_id):
        memberships = [
            {
                "id": membership["id"],
                "userId": membership["user_id"],
                "clubId": membership["club_id"],
                "role": membership["role"],
                "createdAt": membership["created_at"],
                "name": membership["name"],
                "email": membership.get("email"),
                "program": membership.get("program"),
                "year": membership.get("year"),
            }
            for membership in list_club_memberships(club_id)
        ]

    return jsonify(
        {
            "club": _serialize_club(payload["club"], user),
            "upcomingEvents": [_serialize_event(event, user) for event in payload["upcomingEvents"]],
            "tags": payload["tags"],
            "relatedClubs": [_serialize_club(club, user) for club in payload["relatedClubs"]],
            "friendFollowerCount": payload["friendFollowerCount"],
            "memberships": memberships,
        }
    )

@clubs_bp.route("/clubs", methods=["POST"])
def api_create_club():
    authenticated_user = _get_authenticated_user()
    user = authenticated_user or _get_primary_user()
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify({"error": "Invalid request body", "details": "Expected a JSON object."}), 400

    normalized, field_errors = _validate_create_club_payload(payload)
    if field_errors:
        return jsonify({"error": "Invalid club data", "fieldErrors": field_errors}), 400

    existing_names = {club["name"].casefold() for club in get_all_clubs()}
    if normalized["name"].casefold() in existing_names:
        return jsonify({
            "error": "Invalid club data",
            "fieldErrors": {"name": "A club with this name already exists."},
        }), 409

    created = create_club(
        name=normalized["name"],
        category=normalized["category"],
        description=normalized["description"],
        meeting_location=normalized["meetingLocation"],
        contact_email=normalized["contactEmail"],
        social_link=normalized["socialLink"] or None,
        image_url=normalized["imageUrl"] or None,
        creator_user_id=authenticated_user["id"] if authenticated_user else None,
    )
    return jsonify(_serialize_club(created, user)), 201

@clubs_bp.route("/users/me/managed-clubs", methods=["GET"])
def api_managed_clubs():
    user = _get_authenticated_user()
    if user is None:
        return jsonify({"error": "Authentication required"}), 401

    managed_clubs = get_managed_clubs_for_user(user["id"])
    return jsonify([_serialize_club(club, user) for club in managed_clubs])

@clubs_bp.route("/clubs/<club_id>/memberships", methods=["GET"])
def api_club_memberships(club_id: str):
    user = _get_authenticated_user()
    if user is None:
        return jsonify({"error": "Authentication required"}), 401
    if get_club_by_id(club_id) is None:
        return jsonify({"error": "Club not found"}), 404
    if not (can_manage_club_events(user["id"], club_id) or can_edit_club(user["id"], club_id)):
        return jsonify({"error": "You do not have permission to view memberships for this club."}), 403

    memberships = list_club_memberships(club_id)
    return jsonify(
        [
            {
                "id": membership["id"],
                "userId": membership["user_id"],
                "clubId": membership["club_id"],
                "role": membership["role"],
                "createdAt": membership["created_at"],
                "name": membership["name"],
                "email": membership.get("email"),
                "program": membership.get("program"),
                "year": membership.get("year"),
            }
            for membership in memberships
        ]
    )

@clubs_bp.route("/clubs/<club_id>", methods=["PUT"])
def api_update_club(club_id: str):
    user = _get_authenticated_user()
    if user is None:
        return jsonify({"error": "Authentication required"}), 401
    current_club = get_club_by_id(club_id)
    if current_club is None:
        return jsonify({"error": "Club not found"}), 404
    if not can_edit_club(user["id"], club_id):
        return jsonify({"error": "You do not have permission to edit this club."}), 403

    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify({"error": "Invalid request body", "details": "Expected a JSON object."}), 400

    normalized, field_errors = _validate_create_club_payload(payload)
    if field_errors:
        return jsonify({"error": "Invalid club data", "fieldErrors": field_errors}), 400

    duplicate = next(
        (
            club
            for club in get_all_clubs()
            if club["id"] != club_id and club["name"].casefold() == normalized["name"].casefold()
        ),
        None,
    )
    if duplicate is not None:
        return jsonify({
            "error": "Invalid club data",
            "fieldErrors": {"name": "A club with this name already exists."},
        }), 409

    updated = update_club(
        club_id,
        name=normalized["name"],
        category=normalized["category"],
        description=normalized["description"],
        meeting_location=normalized["meetingLocation"],
        contact_email=normalized["contactEmail"],
        social_link=normalized["socialLink"] or None,
        image_url=normalized["imageUrl"] or None,
    )
    return jsonify(_serialize_club(updated, user))

@clubs_bp.route("/clubs/<club_id>/image", methods=["POST"])
def api_upload_club_image(club_id: str):
    user = _get_authenticated_user()
    if user is None:
        return jsonify({"error": "Authentication required"}), 401

    club = get_club_by_id(club_id)
    if club is None:
        return jsonify({"error": "Club not found"}), 404
    if not (can_manage_club_events(user["id"], club_id) or can_edit_club(user["id"], club_id)):
        return jsonify({"error": "You do not have permission to upload media for this club."}), 403

    image_file = request.files.get("image")
    if image_file is None:
        return jsonify({"error": "Image file is required."}), 400

    try:
        image_url = save_image_upload(
            image_file,
            folder="clubs",
            entity_id=club_id,
            existing_url=club.get("image_url"),
        )
    except UploadValidationError as exc:
        return jsonify({"error": str(exc)}), 400

    updated = update_club_image(club_id, image_url)
    return jsonify({"imageUrl": image_url, "club": _serialize_club(updated, user)})

@clubs_bp.route("/clubs/<club_id>/favorite", methods=["PUT"])
def api_update_club_favorite(club_id: str):
    user = _get_primary_user()
    payload = request.get_json(silent=True) or {}
    favorite = bool(payload.get("favorite"))

    club_ids = {club["id"] for club in get_all_clubs()}
    if club_id not in club_ids:
        return jsonify({"error": "Club not found"}), 404

    favorite_club_ids = set_club_favorite(user["id"], club_id, favorite)
    return jsonify(
        {
            "clubId": club_id,
            "favorite": club_id in favorite_club_ids,
            "favoriteClubIds": favorite_club_ids,
        }
    )

@clubs_bp.route("/clubs/<club_id>/follow", methods=["POST"])
def api_follow_club(club_id: str):
    user = _get_authenticated_user()
    if user is None:
        return jsonify({"error": "Authentication required"}), 401

    club_ids = {club["id"] for club in get_all_clubs()}
    if club_id not in club_ids:
        return jsonify({"error": "Club not found"}), 404

    favorite_club_ids = set_club_favorite(user["id"], club_id, True)
    return jsonify({"clubId": club_id, "following": True, "favoriteClubIds": favorite_club_ids})

@clubs_bp.route("/clubs/<club_id>/follow", methods=["DELETE"])
def api_unfollow_club(club_id: str):
    user = _get_authenticated_user()
    if user is None:
        return jsonify({"error": "Authentication required"}), 401

    club_ids = {club["id"] for club in get_all_clubs()}
    if club_id not in club_ids:
        return jsonify({"error": "Club not found"}), 404

    favorite_club_ids = set_club_favorite(user["id"], club_id, False)
    return jsonify({"clubId": club_id, "following": False, "favoriteClubIds": favorite_club_ids})

@clubs_bp.route("/users/me/followed-clubs", methods=["GET"])
def api_followed_clubs():
    user = _get_authenticated_user()
    if user is None:
        return jsonify({"error": "Authentication required"}), 401

    favorite_ids = set(user["favoriteClubIds"])
    clubs = [_serialize_club(club, user) for club in get_all_clubs() if club["id"] in favorite_ids]
    return jsonify(clubs)

