"""Small, stateless audit target. All users are fictional fixtures."""

import os
import sqlite3
import unicodedata

from flask import Flask, jsonify, request
from werkzeug.exceptions import HTTPException


def create_app():
    app = Flask(__name__)
    app.config.update(JSON_SORT_KEYS=False)
    app.json.sort_keys = False

    @app.get("/")
    def index():
        return jsonify(
            service="devsecops-target",
            message="Hardened DevSecOps application",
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
        name = request.args.get("name")
        if len(request.args.getlist("name")) > 1:
            return jsonify(error="Supply name only once"), 400
        if name is not None:
            name = unicodedata.normalize("NFC", name).strip()
            if not name or len(name) > 100 or any(unicodedata.category(c).startswith("C") for c in name):
                return jsonify(error="name must contain 1–100 printable characters"), 400
        # Per-request fixture data keeps the example stateless and deterministic.
        database = sqlite3.connect(":memory:")
        database.row_factory = sqlite3.Row
        try:
            database.execute("CREATE TABLE users (id INTEGER, name TEXT, role TEXT)")
            database.executemany(
                "INSERT INTO users VALUES (:id, :name, :role)", fixtures
            )
            query = "SELECT id, name, role FROM users"
            if name is not None:
                cursor = database.execute(query + " WHERE name = ?", (name,))
            else:
                cursor = database.execute(query)
            rows = [dict(row) for row in cursor.fetchall()]
        finally:
            database.close()
        return jsonify(users=rows, count=len(rows))

    @app.after_request
    def security_headers(response):
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Cache-Control"] = "no-store"
        return response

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

