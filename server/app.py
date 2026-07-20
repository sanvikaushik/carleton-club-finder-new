from __future__ import annotations

from flask import Flask, jsonify, send_from_directory
from flask_cors import CORS
from werkzeug.exceptions import RequestEntityTooLarge

try:
    from . import config
    from .blueprints import register_blueprints
    from .db import ensure_indexes
    from .uploads import ensure_upload_directories, get_upload_root
except ImportError:
    import config
    from blueprints import register_blueprints
    from db import ensure_indexes
    from uploads import ensure_upload_directories, get_upload_root


def create_app() -> Flask:
    ensure_indexes()
    ensure_upload_directories()

    app = Flask(__name__)
    app.config.update(
        JSON_SORT_KEYS=False,
        SECRET_KEY=config.get_secret_key(),
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        MAX_CONTENT_LENGTH=config.get_max_image_bytes(),
        UPLOAD_FOLDER=str(get_upload_root()),
    )

    CORS(
        app,
        resources={r"/api/*": {"origins": config.get_cors_origins()}},
    )

    register_blueprints(app)

    @app.errorhandler(RequestEntityTooLarge)
    def handle_large_upload(_error):
        return jsonify({"error": "Image too large", "details": "Images must be 5 MB or smaller."}), 413

    @app.route("/uploads/<path:filename>", methods=["GET"])
    def serve_upload(filename: str):
        return send_from_directory(app.config["UPLOAD_FOLDER"], filename)

    @app.route("/health", methods=["GET"])
    def health() -> tuple[str, int]:
        return "ok", 200

    return app


app = create_app()


if __name__ == "__main__":
    app.run(host=config.get_host(), port=config.get_port(), debug=config.get_debug())
