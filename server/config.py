from __future__ import annotations

import os
from pathlib import Path


BASE_DIR = Path(__file__).resolve().parent


def _env_bool(name: str, default: bool) -> bool:
    raw = os.getenv(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


def _env_csv(name: str, default: list[str]) -> list[str]:
    raw = os.getenv(name)
    if raw is None or not raw.strip():
        return list(default)
    return [part.strip() for part in raw.split(",") if part.strip()]


def get_secret_key() -> str:
    return os.getenv("FLASK_SECRET_KEY", "dev-secret-change-me")


def get_host() -> str:
    return os.getenv("HOST", "0.0.0.0")


def get_port() -> int:
    return int(os.getenv("PORT", "5000"))


def get_debug() -> bool:
    return _env_bool("FLASK_DEBUG", True)


def get_cors_origins() -> list[str]:
    return _env_csv(
        "CORS_ORIGINS",
        ["http://localhost:5173", "http://127.0.0.1:5173"],
    )


def get_mongodb_uri() -> str:
    """Atlas connection string, e.g. mongodb+srv://user:pass@cluster.mongodb.net/?retryWrites=true&w=majority"""
    return (os.getenv("MONGODB_URI") or "").strip()


def get_mongodb_db_name() -> str:
    return os.getenv("MONGODB_DB_NAME", "clubfinder").strip() or "clubfinder"


def use_mongodb_mock() -> bool:
    """Tests / local without Atlas: in-memory mongomock."""
    if _env_bool("MONGODB_USE_MOCK", False):
        return True
    return not get_mongodb_uri()


def get_upload_folder() -> Path:
    override = os.getenv("UPLOAD_FOLDER")
    if override:
        return Path(override)
    return BASE_DIR / "uploads"


def get_max_image_bytes() -> int:
    return int(os.getenv("MAX_IMAGE_BYTES", str(5 * 1024 * 1024)))


# Backwards-compatible aliases
SECRET_KEY = get_secret_key()
HOST = get_host()
PORT = get_port()
DEBUG = get_debug()
CORS_ORIGINS = get_cors_origins()
UPLOAD_FOLDER = get_upload_folder()
MAX_IMAGE_BYTES = get_max_image_bytes()
