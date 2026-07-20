from __future__ import annotations

try:
    from ..db import get_collection
except ImportError:
    from db import get_collection


def get_all_buildings() -> list[dict]:
    docs = list(get_collection("buildings").find().sort("name", 1))
    return [
        {
            "id": doc["id"],
            "name": doc["name"],
            "floors": list(doc.get("floors") or []),
        }
        for doc in docs
    ]
