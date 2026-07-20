from __future__ import annotations

import importlib
import sys
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

import pytest
from werkzeug.security import generate_password_hash

REPO_ROOT = Path(__file__).resolve().parents[2]
SERVER_DIR = Path(__file__).resolve().parents[1]
# Prefer package imports via repo root so everyone shares `server.db`
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))
# Remove bare server dir to avoid dual `db` / `server.db` modules
sys.path = [p for p in sys.path if Path(p).resolve() != SERVER_DIR.resolve()]


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


class DBFactory:
    """Test helpers that write into the active MongoDB (mongomock) database."""

    def create_user(
        self,
        *,
        user_id: str | None = None,
        name: str = "Test User",
        email: str | None = None,
        password: str = "CampusPass123",
        program: str = "Computer Science",
        year: str = "2nd Year",
        onboarding_completed: int = 1,
        is_friend_profile: int = 0,
        avatar_color: str | None = None,
    ) -> dict:
        from server.db import get_collection
        from server.queries.privacy_queries import ensure_user_privacy_settings

        user_id = user_id or f"user-{uuid4().hex[:8]}"
        email = email or f"{user_id}@cmail.carleton.ca"
        doc = {
            "id": user_id,
            "name": name,
            "program": program,
            "year": year,
            "email": email.lower(),
            "password_hash": generate_password_hash(password),
            "onboarding_completed": onboarding_completed,
            "avatar_color": avatar_color,
            "is_friend_profile": is_friend_profile,
            "profile_image_url": None,
            "created_at": _now(),
        }
        get_collection("users").insert_one(doc)
        ensure_user_privacy_settings(None, user_id)
        return dict(doc)

    def create_building(self, *, building_id: str, name: str, floors: list[int]) -> dict:
        from server.db import get_collection

        get_collection("buildings").insert_one({"id": building_id, "name": name, "floors": floors})
        return {"id": building_id, "name": name, "floors": floors}

    def create_club(
        self,
        *,
        club_id: str | None = None,
        name: str = "Test Club",
        category: str = "Technology",
        description: str = "A club used for tests.",
        meeting_location: str = "Nicol 4020",
        contact_email: str = "club@cmail.carleton.ca",
        social_link: str | None = None,
        image_url: str | None = None,
        owner_user_id: str | None = None,
    ) -> dict:
        from server.db import get_collection

        club_id = club_id or f"club-{uuid4().hex[:8]}"
        get_collection("clubs").insert_one(
            {
                "id": club_id,
                "name": name,
                "category": category,
                "description": description,
                "meeting_location": meeting_location,
                "contact_email": contact_email,
                "social_link": social_link or "",
                "image_url": image_url or "",
                "created_at": _now(),
            }
        )
        if owner_user_id:
            self.create_membership(user_id=owner_user_id, club_id=club_id, role="owner")
        return {"id": club_id, "name": name, "category": category, "description": description}

    def create_membership(self, *, user_id: str, club_id: str, role: str) -> None:
        from server.db import get_collection

        get_collection("club_memberships").insert_one(
            {
                "id": f"cm-{uuid4().hex[:8]}",
                "userId": user_id,
                "clubId": club_id,
                "role": role,
                "createdAt": _now(),
            }
        )

    def create_event(
        self,
        *,
        event_id: str | None = None,
        title: str = "Test Event",
        club_id: str,
        created_by_user_id: str | None = None,
        building_id: str = "nicol",
        floor: int = 4,
        room: str = "4020",
        start_time: str = "2026-04-10T18:00:00-04:00",
        end_time: str = "2026-04-10T20:00:00-04:00",
        capacity: int = 80,
        food_available: bool = False,
        food_type: str | None = None,
        description: str = "A test event.",
        image_url: str | None = None,
        status: str = "active",
        tags: list[str] | None = None,
    ) -> dict:
        from server.db import get_collection

        event_id = event_id or f"event-{uuid4().hex[:8]}"
        tags = tags or ["Tech"]
        get_collection("events").insert_one(
            {
                "id": event_id,
                "title": title,
                "clubId": club_id,
                "createdByUserId": created_by_user_id,
                "building": building_id,
                "floor": floor,
                "room": room,
                "startTime": start_time,
                "endTime": end_time,
                "attendanceCount": 0,
                "capacity": capacity,
                "foodAvailable": bool(food_available),
                "foodType": food_type or "",
                "description": description,
                "imageUrl": image_url or "",
                "status": status,
                "tags": tags,
                "created_at": _now(),
            }
        )
        return {"id": event_id, "club_id": club_id, "title": title}

    def add_attendance(self, *, user_id: str, event_id: str) -> None:
        from server.db import get_collection

        attendees = get_collection("event_attendees")
        if attendees.find_one({"userId": user_id, "eventId": event_id}) is None:
            attendees.insert_one({"userId": user_id, "eventId": event_id, "createdAt": _now()})
        count = attendees.count_documents({"eventId": event_id})
        get_collection("events").update_one({"id": event_id}, {"$set": {"attendanceCount": count}})

    def follow_club(self, *, user_id: str, club_id: str) -> None:
        from server.db import get_collection

        favorites = get_collection("favorites")
        if favorites.find_one({"userId": user_id, "clubId": club_id}) is None:
            favorites.insert_one({"userId": user_id, "clubId": club_id, "followedAt": _now()})

    def add_friendship(self, *, user_id: str, friend_id: str) -> None:
        from server.db import get_collection

        friends = get_collection("friends")
        if friends.find_one({"userId": user_id, "friendId": friend_id}) is None:
            friends.insert_one({"userId": user_id, "friendId": friend_id, "createdAt": _now()})
        if friends.find_one({"userId": friend_id, "friendId": user_id}) is None:
            friends.insert_one({"userId": friend_id, "friendId": user_id, "createdAt": _now()})

    def create_notification(
        self,
        *,
        user_id: str,
        notification_type: str = "friend_request",
        title: str = "Notice",
        message: str = "Test notification",
        actor_user_id: str | None = None,
        event_id: str | None = None,
        club_id: str | None = None,
    ) -> dict:
        from server.db import get_collection

        notification_id = f"notif-{uuid4().hex[:8]}"
        doc = {
            "id": notification_id,
            "userId": user_id,
            "type": notification_type,
            "title": title,
            "message": message,
            "actorUserId": actor_user_id,
            "eventId": event_id,
            "clubId": club_id,
            "isRead": False,
            "isDismissed": False,
            "createdAt": _now(),
            "link": None,
        }
        get_collection("notifications").insert_one(doc)
        return dict(doc)


@pytest.fixture
def app(monkeypatch):
    monkeypatch.setenv("MONGODB_USE_MOCK", "1")
    monkeypatch.delenv("MONGODB_URI", raising=False)
    monkeypatch.setenv("MONGODB_DB_NAME", f"clubfinder_test_{uuid4().hex[:8]}")

    from server import db as db_module

    db_module.reset_db_client()

    # Import/reload app after env is set so indexes attach to the mock client
    if "server.app" in sys.modules:
        app_module = importlib.reload(sys.modules["server.app"])
    else:
        app_module = importlib.import_module("server.app")

    flask_app = app_module.create_app()
    flask_app.config.update(TESTING=True)

    factory = DBFactory()
    factory.create_building(building_id="nicol", name="Nicol Building", floors=[1, 2, 3, 4])
    factory.create_building(building_id="uc", name="University Centre", floors=[1, 2])
    factory.create_user(
        user_id="u1",
        name="Demo User",
        email="demo@cmail.carleton.ca",
        password="CampusPass123",
        onboarding_completed=1,
    )

    flask_app.db_factory = factory
    yield flask_app
    db_module.drop_all_collections()
    db_module.reset_db_client()


@pytest.fixture
def client(app):
    return app.test_client()


@pytest.fixture
def db(app) -> DBFactory:
    return app.db_factory


@pytest.fixture
def login():
    def _login(client, email: str, password: str = "CampusPass123"):
        return client.post("/api/auth/login", json={"email": email, "password": password})

    return _login
