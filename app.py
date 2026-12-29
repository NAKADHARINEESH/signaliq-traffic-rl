"""Entry point for starting the SignalIQ Flask application."""

from __future__ import annotations

import os

from backend import create_app

app = create_app()


if __name__ == "__main__":
    host = os.environ.get("FLASK_HOST", "127.0.0.1")
    port = int(os.environ.get("FLASK_PORT", "5000"))
    debug = os.environ.get("FLASK_DEBUG", "1") == "1"

    print(f"Starting SignalIQ ({app.config.get('APP_VERSION', '6.0.0-final')}) at http://{host}:{port}")
    app.run(host=host, port=port, debug=debug)
