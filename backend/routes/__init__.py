"""Blueprint registration helper."""

from __future__ import annotations

from flask import Flask

from backend.routes.api import api_bp
from backend.routes.auth import auth_bp
from backend.routes.main import main_bp


def register_blueprints(app: Flask) -> None:
    """Attach all web, authentication, and REST API blueprints to Flask."""
    app.register_blueprint(auth_bp)
    app.register_blueprint(main_bp)
    app.register_blueprint(api_bp, url_prefix="/api")
