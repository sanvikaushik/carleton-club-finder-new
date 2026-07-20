from __future__ import annotations

try:
    from ..queries.club_queries import get_club_by_id, get_club_follower_user_ids
    from ..queries.event_queries import (
        cancel_event,
        create_event,
        get_all_events,
        get_event_attendee_user_ids,
        get_event_by_id,
        set_event_attendance,
        update_event,
        update_event_image,
    )
    from ..queries.friend_queries import get_friends_for_user
    from ..queries.notification_queries import create_notification
    from ..queries.organizer_queries import can_manage_club_events
    from ..uploads import UploadValidationError, save_image_upload
    from ._helpers import (
        _filter_events,
        _get_authenticated_user,
        _get_primary_user,
        _serialize_event,
        _truthy,
        _validate_event_payload,
    )
except ImportError:
    from queries.club_queries import get_club_by_id, get_club_follower_user_ids
    from queries.event_queries import (
        cancel_event,
        create_event,
        get_all_events,
        get_event_attendee_user_ids,
        get_event_by_id,
        set_event_attendance,
        update_event,
        update_event_image,
    )
    from queries.friend_queries import get_friends_for_user
    from queries.notification_queries import create_notification
    from queries.organizer_queries import can_manage_club_events
    from uploads import UploadValidationError, save_image_upload
    from blueprints._helpers import (
        _filter_events,
        _get_authenticated_user,
        _get_primary_user,
        _serialize_event,
        _truthy,
        _validate_event_payload,
    )
from flask import Blueprint, jsonify, request

events_bp = Blueprint("api_events", __name__, url_prefix="/api")

@events_bp.route("/events", methods=["GET"])
def api_events():
    user = _get_primary_user()
    filter_key = request.args.get("filter")
    schedule_conflicts = _truthy(request.args.get("schedule_conflicts"))
    club_id = request.args.get("club_id")
    building_id = request.args.get("building_id")

    events = get_all_events()
    if club_id:
        events = [event for event in events if event["clubId"] == club_id]
    if building_id:
        events = [event for event in events if event["building"] == building_id]

    filtered = _filter_events(events, filter_key=filter_key, user=user, schedule_conflicts=schedule_conflicts)
    return jsonify([_serialize_event(event, user) for event in filtered])

@events_bp.route("/events/<event_id>", methods=["GET"])
def api_event_by_id(event_id: str):
    user = _get_authenticated_user() or _get_primary_user()
    event = get_event_by_id(event_id)
    if event is None:
        return jsonify({"error": "Event not found"}), 404
    return jsonify(_serialize_event(event, user))

@events_bp.route("/events/<event_id>/attendance", methods=["PUT"])
def api_update_event_attendance(event_id: str):
    user = _get_primary_user()
    payload = request.get_json(silent=True) or {}
    attending = bool(payload.get("attending"))
    was_attending = event_id in set(user.get("attendingEventIds", []))
    existing_event = get_event_by_id(event_id)

    if existing_event is None:
        return jsonify({"error": "Event not found"}), 404
    if (existing_event.get("status") or "active") != "active":
        return jsonify({"error": "This event has been cancelled."}), 409

    attendance_count, attending_event_ids = set_event_attendance(user["id"], event_id, attending)
    if attendance_count is None:
        return jsonify({"error": "Event not found"}), 404

    authenticated_user = _get_authenticated_user()
    if authenticated_user is not None and authenticated_user["id"] == user["id"] and attending and not was_attending:
        event = get_event_by_id(event_id)
        if event is not None:
            for friend in get_friends_for_user(user["id"]):
                create_notification(
                    user_id=friend["id"],
                    notification_type="friend_activity",
                    title=f"{user['name']} is going to {event['title']}",
                    message=f"{user['name']} just joined {event['title']}.",
                    actor_user_id=user["id"],
                    event_id=event_id,
                    club_id=event["clubId"],
                    link=f"/event/{event_id}",
                    dedupe_existing=True,
                )

    return jsonify(
        {
            "eventId": event_id,
            "attending": event_id in attending_event_ids,
            "attendanceCount": attendance_count,
            "attendingEventIds": attending_event_ids,
        }
    )

@events_bp.route("/clubs/<club_id>/events", methods=["POST"])
def api_create_event(club_id: str):
    user = _get_authenticated_user()
    if user is None:
        return jsonify({"error": "Authentication required"}), 401
    club = get_club_by_id(club_id)
    if club is None:
        return jsonify({"error": "Club not found"}), 404
    if not can_manage_club_events(user["id"], club_id):
        return jsonify({"error": "You do not have permission to create events for this club."}), 403

    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify({"error": "Invalid request body", "details": "Expected a JSON object."}), 400

    normalized, field_errors = _validate_event_payload(payload)
    if field_errors:
        return jsonify({"error": "Invalid event data", "fieldErrors": field_errors}), 400

    created = create_event(
        title=normalized["title"],
        club_id=club_id,
        created_by_user_id=user["id"],
        building_id=normalized["building"],
        floor=normalized["floor"],
        room=normalized["room"],
        start_time=normalized["startTime"],
        end_time=normalized["endTime"],
        capacity=normalized["capacity"],
        food_available=normalized["foodAvailable"],
        food_type=normalized["foodType"] or None,
        description=normalized["description"],
        image_url=normalized["imageUrl"] or None,
        tags=normalized["tags"],
    )

    for follower_user_id in get_club_follower_user_ids(club_id):
        if follower_user_id == user["id"]:
            continue
        create_notification(
            user_id=follower_user_id,
            notification_type="club_event",
            title=f"{club['name']} posted {created['title']}",
            message=f"A new event from {club['name']} is now live.",
            actor_user_id=user["id"],
            event_id=created["id"],
            club_id=club_id,
            link=f"/event/{created['id']}",
        )

    return jsonify(_serialize_event(created, user)), 201

@events_bp.route("/events/<event_id>", methods=["PUT"])
def api_update_managed_event(event_id: str):
    user = _get_authenticated_user()
    if user is None:
        return jsonify({"error": "Authentication required"}), 401

    existing_event = get_event_by_id(event_id)
    if existing_event is None:
        return jsonify({"error": "Event not found"}), 404
    if not can_manage_club_events(user["id"], existing_event["clubId"]):
        return jsonify({"error": "You do not have permission to edit this event."}), 403

    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify({"error": "Invalid request body", "details": "Expected a JSON object."}), 400

    normalized, field_errors = _validate_event_payload(payload)
    if field_errors:
        return jsonify({"error": "Invalid event data", "fieldErrors": field_errors}), 400

    updated = update_event(
        event_id,
        title=normalized["title"],
        building_id=normalized["building"],
        floor=normalized["floor"],
        room=normalized["room"],
        start_time=normalized["startTime"],
        end_time=normalized["endTime"],
        capacity=normalized["capacity"],
        food_available=normalized["foodAvailable"],
        food_type=normalized["foodType"] or None,
        description=normalized["description"],
        image_url=normalized["imageUrl"] or None,
        tags=normalized["tags"],
    )
    if updated is None:
        return jsonify({"error": "Event not found"}), 404

    club = get_club_by_id(updated["clubId"])
    for attendee_user_id in get_event_attendee_user_ids(event_id):
        if attendee_user_id == user["id"]:
            continue
        create_notification(
            user_id=attendee_user_id,
            notification_type="event_update",
            title=f"{updated['title']} was updated",
            message=f"{club['name'] if club else 'This club'} updated an event you are attending.",
            actor_user_id=user["id"],
            event_id=event_id,
            club_id=updated["clubId"],
            link=f"/event/{event_id}",
        )

    return jsonify(_serialize_event(updated, user))

@events_bp.route("/events/<event_id>/image", methods=["POST"])
def api_upload_event_image(event_id: str):
    user = _get_authenticated_user()
    if user is None:
        return jsonify({"error": "Authentication required"}), 401

    event = get_event_by_id(event_id)
    if event is None:
        return jsonify({"error": "Event not found"}), 404
    if not can_manage_club_events(user["id"], event["clubId"]):
        return jsonify({"error": "You do not have permission to upload media for this event."}), 403

    image_file = request.files.get("image")
    if image_file is None:
        return jsonify({"error": "Image file is required."}), 400

    try:
        image_url = save_image_upload(
            image_file,
            folder="events",
            entity_id=event_id,
            existing_url=event.get("imageUrl"),
        )
    except UploadValidationError as exc:
        return jsonify({"error": str(exc)}), 400

    updated = update_event_image(event_id, image_url)
    return jsonify({"imageUrl": image_url, "event": _serialize_event(updated, user)})

@events_bp.route("/events/<event_id>", methods=["DELETE"])
def api_cancel_managed_event(event_id: str):
    user = _get_authenticated_user()
    if user is None:
        return jsonify({"error": "Authentication required"}), 401

    existing_event = get_event_by_id(event_id)
    if existing_event is None:
        return jsonify({"error": "Event not found"}), 404
    if not can_manage_club_events(user["id"], existing_event["clubId"]):
        return jsonify({"error": "You do not have permission to cancel this event."}), 403

    cancelled = cancel_event(event_id)
    if cancelled is None:
        return jsonify({"error": "Event not found"}), 404

    club = get_club_by_id(cancelled["clubId"])
    for attendee_user_id in get_event_attendee_user_ids(event_id):
        if attendee_user_id == user["id"]:
            continue
        create_notification(
            user_id=attendee_user_id,
            notification_type="event_cancelled",
            title=f"{cancelled['title']} was cancelled",
            message=f"{club['name'] if club else 'A club'} cancelled an event you planned to attend.",
            actor_user_id=user["id"],
            event_id=event_id,
            club_id=cancelled["clubId"],
            link=f"/event/{event_id}",
        )

    return jsonify(_serialize_event(cancelled, user))

