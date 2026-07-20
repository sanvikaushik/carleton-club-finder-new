from __future__ import annotations

from flask import Flask

try:
    from .auth import auth_bp
    from .campus import campus_bp
    from .chat import chat_bp
    from .clubs import clubs_bp
    from .discovery import discovery_bp
    from .events import events_bp
    from .friends import friends_bp
    from .invites import invites_bp
    from .notifications import notifications_bp
    from .users import users_bp
except ImportError:
    from blueprints.auth import auth_bp
    from blueprints.campus import campus_bp
    from blueprints.chat import chat_bp
    from blueprints.clubs import clubs_bp
    from blueprints.discovery import discovery_bp
    from blueprints.events import events_bp
    from blueprints.friends import friends_bp
    from blueprints.invites import invites_bp
    from blueprints.notifications import notifications_bp
    from blueprints.users import users_bp

ALL_BLUEPRINTS = (
    auth_bp,
    events_bp,
    clubs_bp,
    discovery_bp,
    users_bp,
    notifications_bp,
    friends_bp,
    invites_bp,
    chat_bp,
    campus_bp,
)


def register_blueprints(app: Flask) -> None:
    for blueprint in ALL_BLUEPRINTS:
        app.register_blueprint(blueprint)
