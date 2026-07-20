from __future__ import annotations

try:
    from ..queries.discovery_queries import get_discovery_bundle
    from ..queries.search_queries import search_everything
    from ._helpers import (
        _get_authenticated_user,
        _get_primary_user,
        _serialize_building_search_result,
        _serialize_club,
        _serialize_event,
        _serialize_friend_summary,
        _serialize_social_user,
    )
except ImportError:
    from queries.discovery_queries import get_discovery_bundle
    from queries.search_queries import search_everything
    from blueprints._helpers import (
        _get_authenticated_user,
        _get_primary_user,
        _serialize_building_search_result,
        _serialize_club,
        _serialize_event,
        _serialize_friend_summary,
        _serialize_social_user,
    )
from flask import Blueprint, jsonify, request

discovery_bp = Blueprint("api_discovery", __name__, url_prefix="/api")

@discovery_bp.route("/discover", methods=["GET"])
def api_discover():
    user = _get_authenticated_user() or _get_primary_user()
    payload = get_discovery_bundle(user["id"])
    return jsonify(
        {
            "forYouEvents": [_serialize_event(event, user) for event in payload["forYouEvents"]],
            "trendingEvents": [_serialize_event(event, user) for event in payload["trendingEvents"]],
            "recommendedClubs": [_serialize_club(club, user) for club in payload["recommendedClubs"]],
            "suggestedFriends": [
                {
                    **_serialize_friend_summary(friend),
                    "status": friend.get("status"),
                    "requestId": friend.get("requestId"),
                }
                for friend in payload["suggestedFriends"]
            ],
            "activityFeed": payload["activityFeed"],
            "notifications": payload["notifications"],
            "interests": payload["interests"],
            "selectedInterests": payload.get("selectedInterests", []),
        }
    )

@discovery_bp.route("/search", methods=["GET"])
def api_search():
    query = str(request.args.get("q", "")).strip()
    auth_user = _get_authenticated_user()
    primary_user = auth_user or _get_primary_user()
    payload = search_everything(query, viewer_id=auth_user["id"] if auth_user else None)

    return jsonify(
        {
            "clubs": [_serialize_club(club, primary_user) for club in payload["clubs"]],
            "events": [
                {
                    **_serialize_event(event, primary_user),
                    "clubName": event.get("clubName") or "",
                    "buildingName": event.get("buildingName") or event.get("building"),
                }
                for event in payload["events"]
            ],
            "users": [
                {
                    **_serialize_friend_summary(user),
                    "status": user.get("status", "none"),
                    "requestId": user.get("requestId"),
                }
                for user in payload["users"]
            ],
            "buildings": [_serialize_building_search_result(building) for building in payload["buildings"]],
        }
    )

