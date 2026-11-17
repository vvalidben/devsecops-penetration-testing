"""Small, stateless audit target. All users are fictional fixtures."""

import os

from flask import Flask, jsonify
from werkzeug.exceptions import HTTPException


def create_app():
    app = Flask(__name__)
    app.config.update(JSON_SORT_KEYS=False)
    app.json.sort_keys = False

    @app.get("/")
    def index():
        return jsonify(
            service="devsecops-target",
            message="Sprint 1 baseline is running",
            endpoints=["/", "/api/status", "/api/users"],
        )

    @app.get("/api/status")
    def status():
        return jsonify(
            status="ok",
            service="devsecops-target",
            version=os.getenv("APP_VERSION", "development"),
            commit=os.getenv("APP_COMMIT", "unknown"),
        )

    @app.get("/api/users")
    def users():
        fixtures = [
            {"id": 1, "name": "Alice", "role": "developer"},
            {"id": 2, "name": "Bob", "role": "reviewer"},
            {"id": 3, "name": "Charlie", "role": "operator"},
        ]
        return jsonify(users=fixtures, count=len(fixtures))

    @app.errorhandler(HTTPException)
    def http_error(error):
        response = error.get_response()
        response.data = app.json.dumps(
            {"error": error.name, "message": error.description}
        )
        response.content_type = "application/json"
        return response

    return app


app = create_app()

