"""Small, stateless audit target. All users are fictional fixtures."""

import os
import sqlite3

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
            message="Sprint 2 intentionally vulnerable audit target",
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
        # INTENTIONAL CWE-89: interpolate untrusted input instead of binding it.
        # A per-request, in-memory database keeps the exercise on fictional data.
        database = sqlite3.connect(":memory:")
        database.row_factory = sqlite3.Row
        try:
            database.execute("CREATE TABLE users (id INTEGER, name TEXT, role TEXT)")
            database.executemany(
                "INSERT INTO users VALUES (:id, :name, :role)", fixtures
            )
            name = request.args.get("name")
            query = "SELECT id, name, role FROM users"
            if name is not None:
                query += f" WHERE name = '{name}'"  # Deliberately vulnerable.
            rows = [dict(row) for row in database.execute(query).fetchall()]
        except sqlite3.Error:
            return jsonify(error="Invalid SQL query"), 400
        finally:
            database.close()
        return jsonify(users=rows, count=len(rows))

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

