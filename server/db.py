from __future__ import annotations

from typing import Any

from pymongo import ASCENDING, MongoClient
from pymongo.database import Database

try:
    from .config import get_mongodb_db_name, get_mongodb_uri, use_mongodb_mock
except ImportError:
    from config import get_mongodb_db_name, get_mongodb_uri, use_mongodb_mock


_client: MongoClient | None = None
_indexes_ready = False


def reset_db_client() -> None:
    """Clear cached client (tests reload between cases)."""
    global _client, _indexes_ready
    if _client is not None:
        try:
            _client.close()
        except Exception:
            pass
    _client = None
    _indexes_ready = False


def get_client() -> MongoClient:
    global _client
    if _client is not None:
        return _client

    if use_mongodb_mock():
        import mongomock

        _client = mongomock.MongoClient()
        return _client

    uri = get_mongodb_uri()
    if not uri:
        raise RuntimeError(
            "MONGODB_URI is not set. Add your MongoDB Atlas connection string "
            "(mongodb+srv://...), or set MONGODB_USE_MOCK=1 for in-memory storage."
        )
    _client = MongoClient(uri, serverSelectionTimeoutMS=8000)
    return _client


def get_db() -> Database:
    return get_client()[get_mongodb_db_name()]


def get_collection(name: str):
    return get_db()[name]


def ensure_indexes() -> None:
    global _indexes_ready
    if _indexes_ready:
        return

    db = get_db()
    db.users.create_index([("id", ASCENDING)], unique=True)
    db.users.create_index([("email", ASCENDING)], unique=True, sparse=True)
    db.buildings.create_index([("id", ASCENDING)], unique=True)
    db.clubs.create_index([("id", ASCENDING)], unique=True)
    db.clubs.create_index([("name", ASCENDING)])
    db.events.create_index([("id", ASCENDING)], unique=True)
    db.events.create_index([("clubId", ASCENDING)])
    db.events.create_index([("building", ASCENDING)])
    db.events.create_index([("startTime", ASCENDING)])
    db.event_attendees.create_index([("userId", ASCENDING), ("eventId", ASCENDING)], unique=True)
    db.favorites.create_index([("userId", ASCENDING), ("clubId", ASCENDING)], unique=True)
    db.friends.create_index([("userId", ASCENDING), ("friendId", ASCENDING)], unique=True)
    db.friend_requests.create_index([("id", ASCENDING)], unique=True)
    db.notifications.create_index([("id", ASCENDING)], unique=True)
    db.notifications.create_index([("userId", ASCENDING), ("createdAt", ASCENDING)])
    db.conversations.create_index([("id", ASCENDING)], unique=True)
    db.messages.create_index([("conversationId", ASCENDING), ("createdAt", ASCENDING)])
    db.event_invites.create_index([("id", ASCENDING)], unique=True)
    db.club_memberships.create_index([("userId", ASCENDING), ("clubId", ASCENDING)], unique=True)
    db.schedule_classes.create_index([("userId", ASCENDING), ("startDateTime", ASCENDING)])
    db.user_privacy_settings.create_index([("userId", ASCENDING)], unique=True)

    _indexes_ready = True


def drop_all_collections() -> None:
    """Wipe current database collections (seed / tests)."""
    db = get_db()
    for name in db.list_collection_names():
        db.drop_collection(name)
    global _indexes_ready
    _indexes_ready = False


def ping() -> dict[str, Any]:
    return get_client().admin.command("ping")
