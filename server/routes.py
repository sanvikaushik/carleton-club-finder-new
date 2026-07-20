"""Compatibility shim. Prefer server.blueprints domain modules for new routes."""
from __future__ import annotations

try:
    from .blueprints import ALL_BLUEPRINTS
except ImportError:
    from blueprints import ALL_BLUEPRINTS

# Historical single-blueprint name used by docs/scripts; not registered by create_app.
api_bp = ALL_BLUEPRINTS[0]
