from __future__ import annotations

try:
    from ..queries.building_queries import get_all_buildings
    from ..queries.schedule_queries import get_schedule_for_user
    from ._helpers import _get_primary_user
except ImportError:
    from queries.building_queries import get_all_buildings
    from queries.schedule_queries import get_schedule_for_user
    from blueprints._helpers import _get_primary_user
from flask import Blueprint, jsonify

campus_bp = Blueprint("api_campus", __name__, url_prefix="/api")

@campus_bp.route("/schedule", methods=["GET"])
def api_schedule():
    user = _get_primary_user()
    return jsonify(get_schedule_for_user(user["id"]))

@campus_bp.route("/buildings", methods=["GET"])
def api_buildings():
    return jsonify(get_all_buildings())

