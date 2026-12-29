"""Flask application factory and core extension wiring."""

from __future__ import annotations

from pathlib import Path

from flask import Flask, g, render_template, request, session

from backend.database.db import close_db, init_db
from backend.models.user import get_user_by_id
from backend.routes import register_blueprints
from backend.utils.constants import APP_METADATA, PHASE_ROADMAP
from backend.utils.responses import api_error
from backend.utils.security import enforce_csrf, generate_csrf_token
from config import get_config

PROJECT_ROOT = Path(__file__).resolve().parent.parent


def create_app(config_name: str | None = None, config_overrides: dict | None = None) -> Flask:
    """Create, configure, and initialize the SignalIQ Flask application."""
    app = Flask(
        __name__,
        template_folder=str(PROJECT_ROOT / "frontend" / "templates"),
        static_folder=str(PROJECT_ROOT / "frontend" / "static"),
        static_url_path="/static",
    )

    config_cls = get_config(config_name)
    app.config.from_object(config_cls)
    if config_overrides:
        app.config.update(config_overrides)

    # Ensure database connection teardown on every request context exit
    app.teardown_appcontext(close_db)

    # Initialize SQLite schema & idempotent baseline reference records
    with app.app_context():
        init_db(app)

    # Request lifecycle: load authenticated user & enforce CSRF on state changes
    @app.before_request
    def _before_request():
        user_id = session.get("user_id")
        if user_id is not None:
            user = get_user_by_id(int(user_id))
            if user is None:
                session.clear()
            g.current_user = user
        else:
            g.current_user = None
        enforce_csrf()

    # Inject shared template metadata, authenticated user, and CSRF helper
    @app.context_processor
    def inject_globals():
        return {
            "app_meta": APP_METADATA,
            "nav_phases": PHASE_ROADMAP,
            "current_user": g.get("current_user"),
            "csrf_token": generate_csrf_token,
        }

    # Register web, auth & REST API blueprints
    register_blueprints(app)

    # Error handlers (JSON for /api/*, themed HTML pages for browser routes)
    @app.errorhandler(403)
    def handle_forbidden(error):
        msg = getattr(error, "description", "Access forbidden.")
        if request.path.startswith("/api/"):
            return api_error(msg, status_code=403)
        return render_template("errors/403.html", active_page="", message=msg), 403

    @app.errorhandler(404)
    def handle_not_found(error):  # noqa: ARG001
        if request.path.startswith("/api/"):
            return api_error("Requested API endpoint was not found.", status_code=404)
        return render_template("errors/404.html", active_page=""), 404

    @app.errorhandler(500)
    def handle_server_error(error):  # noqa: ARG001
        if request.path.startswith("/api/"):
            return api_error("An internal server error occurred.", status_code=500)
        return render_template("errors/500.html", active_page=""), 500

    return app
