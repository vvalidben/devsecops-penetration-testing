"""DevFlow: a persistent, local-only project workspace."""

import csv
from datetime import date, datetime, timedelta, timezone
import io
import os
from pathlib import Path
import re
import secrets
import sqlite3
import unicodedata

from flask import Flask, Response, g, jsonify, render_template, request, session
from werkzeug.exceptions import HTTPException

COLORS = ("violet", "blue", "teal", "amber", "rose")
STATUSES = ("todo", "in_progress", "review", "done")
PRIORITIES = ("low", "medium", "high")
ROLES = ("developer", "reviewer", "operator", "designer", "manager")


def now():
    return datetime.now(timezone.utc).isoformat(timespec="microseconds")


def connect(path):
    connection = sqlite3.connect(path, timeout=20)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys=ON")
    connection.execute("PRAGMA busy_timeout=20000")
    return connection


def initialize(path):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    database = connect(path)
    try:
        database.execute("PRAGMA journal_mode=WAL")
        database.executescript("""
            CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY, name TEXT NOT NULL, email TEXT NOT NULL COLLATE NOCASE UNIQUE,
                role TEXT NOT NULL, color TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS projects (
                id INTEGER PRIMARY KEY, name TEXT NOT NULL, description TEXT NOT NULL DEFAULT '',
                color TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'active', due_date TEXT,
                created_at TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS tasks (
                id INTEGER PRIMARY KEY, title TEXT NOT NULL, description TEXT NOT NULL DEFAULT '',
                project_id INTEGER NOT NULL REFERENCES projects(id),
                assignee_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
                status TEXT NOT NULL DEFAULT 'todo', priority TEXT NOT NULL DEFAULT 'medium',
                due_date TEXT, created_at TEXT NOT NULL, updated_at TEXT NOT NULL, completed_at TEXT);
            CREATE TABLE IF NOT EXISTS activity (
                id INTEGER PRIMARY KEY, entity TEXT NOT NULL, entity_id INTEGER,
                message TEXT NOT NULL, created_at TEXT NOT NULL);
            CREATE INDEX IF NOT EXISTS tasks_project ON tasks(project_id);
            CREATE INDEX IF NOT EXISTS tasks_assignee ON tasks(assignee_id);
            CREATE INDEX IF NOT EXISTS tasks_status ON tasks(status);
        """)
        database.execute("BEGIN IMMEDIATE")
        if not database.execute("SELECT 1 FROM settings WHERE key='workspace_name'").fetchone():
            database.executemany("INSERT INTO settings(key,value) VALUES (?,?)", [
                ("workspace_name", "EMSI Studio"), ("session_key", secrets.token_hex(32)),
            ])
            database.executemany("INSERT INTO users(id,name,email,role,color) VALUES (?,?,?,?,?)", [
                (1, "Alice", "alice@example.test", "developer", "violet"),
                (2, "Bob", "bob@example.test", "reviewer", "blue"),
                (3, "Charlie", "charlie@example.test", "operator", "teal"),
            ])
            today = date.today()
            stamp = now()
            database.executemany("INSERT INTO projects(id,name,description,color,due_date,created_at) VALUES (?,?,?,?,?,?)", [
                (1, "Website redesign", "A clearer, more accessible home for our engineering community.", "violet", str(today + timedelta(days=14)), stamp),
                (2, "DevSecOps pipeline", "Reliable releases with automated quality checks at every step.", "blue", str(today + timedelta(days=9)), stamp),
                (3, "Student companion", "A simple way to keep campus resources and daily tasks together.", "teal", str(today + timedelta(days=21)), stamp),
            ])
            samples = [
                ("Map the main user journeys", "Document the paths from landing page to project discovery.", 1, 1, "done", "high", -3),
                ("Build the component library", "Create reusable buttons, cards and form controls with accessible states.", 1, 1, "in_progress", "high", 2),
                ("Review the mobile navigation", "Check keyboard access, tap targets and narrow screen layouts.", 1, 2, "review", "medium", 3),
                ("Write the homepage copy", "Keep the language clear and useful for prospective students.", 1, None, "todo", "low", 6),
                ("Configure the secret detection gate", "Ensure a synthetic canary blocks a release.", 2, 3, "done", "high", -2),
                ("Add static analysis rules", "Run Semgrep before packaging the application.", 2, 1, "done", "high", -1),
                ("Document the release workflow", "Explain the approved path from commit to a healthy deployment.", 2, 2, "in_progress", "medium", 1),
                ("Review container scan reports", "Inspect high and critical findings before release.", 2, 3, "review", "high", 0),
                ("Design the resource directory", "Sketch a searchable list of campus services.", 3, 1, "in_progress", "medium", 4),
                ("Collect accessibility feedback", "Summarize the feedback and turn it into actionable tasks.", 3, 2, "todo", "medium", -1),
                ("Prepare the demo walkthrough", "Create a short walkthrough of the main workflows.", 3, 3, "todo", "low", 8),
                ("Set up the project workspace", "Agree on a structure and working conventions.", 3, 3, "done", "low", -4),
            ]
            for title, description, project, assignee, status, priority, delta in samples:
                completed = str(today + timedelta(days=delta)) + "T10:00:00+00:00" if status == "done" else None
                database.execute("""INSERT INTO tasks(title,description,project_id,assignee_id,status,priority,
                    due_date,created_at,updated_at,completed_at) VALUES (?,?,?,?,?,?,?,?,?,?)""",
                    (title, description, project, assignee, status, priority,
                     str(today + timedelta(days=delta)), stamp, stamp, completed))
            database.execute("INSERT INTO activity(entity,message,created_at) VALUES (?,?,?)",
                             ("workspace", "Workspace created with sample projects. Make it your own.", stamp))
        secret = database.execute("SELECT value FROM settings WHERE key='session_key'").fetchone()[0]
        database.commit()
        return secret
    finally:
        database.close()


def create_app(config=None):
    app = Flask(__name__)
    data_dir = Path(os.getenv("DEVFLOW_DATA_DIR", str(Path(app.instance_path))))
    app.config.update(DATABASE=str(data_dir / "devflow.sqlite3"), MAX_CONTENT_LENGTH=32768,
                      SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE="Strict")
    if config:
        app.config.update(config)
    app.secret_key = initialize(app.config["DATABASE"])
    app.json.sort_keys = False

    def db():
        if "database" not in g:
            g.database = connect(app.config["DATABASE"])
        return g.database

    @app.teardown_appcontext
    def close_database(_error):
        database = g.pop("database", None)
        if database is not None:
            database.close()

    def fail(message, code=400):
        from werkzeug.exceptions import BadRequest, Conflict, NotFound
        errors = {400: BadRequest, 404: NotFound, 409: Conflict}
        raise errors[code](message)

    def text(value, label, maximum, required=True, multiline=False):
        if not isinstance(value, str):
            fail(f"{label} must be text.")
        value = unicodedata.normalize("NFC", value).strip()
        if (required and not value) or len(value) > maximum:
            fail(f"{label} must contain {'1' if required else '0'}–{maximum} characters.")
        if any(unicodedata.category(c).startswith("C") and not (multiline and c == "\n") for c in value):
            fail(f"{label} contains unsupported characters.")
        return value

    def choice(value, options, label):
        if value not in options:
            fail(f"Invalid {label}.")
        return value

    def date_value(value):
        if value in (None, ""):
            return None
        if not isinstance(value, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
            fail("Use a date in YYYY-MM-DD format.")
        try:
            return date.fromisoformat(value).isoformat()
        except ValueError:
            fail("This date does not exist.")

    def body(allowed):
        data = request.get_json()
        if not isinstance(data, dict) or set(data) - set(allowed):
            fail("Supply a JSON object with supported fields only.")
        return data

    def project(identifier):
        row = db().execute("SELECT * FROM projects WHERE id=?", (identifier,)).fetchone()
        if row is None:
            fail("Project not found.", 404)
        return dict(row)

    def member(identifier):
        row = db().execute("SELECT * FROM users WHERE id=?", (identifier,)).fetchone()
        if row is None:
            fail("Team member not found.", 404)
        return dict(row)

    def task(identifier):
        row = db().execute("SELECT * FROM tasks WHERE id=?", (identifier,)).fetchone()
        if row is None:
            fail("Task not found.", 404)
        return dict(row)

    def record(entity, identifier, message):
        db().execute("INSERT INTO activity(entity,entity_id,message,created_at) VALUES (?,?,?,?)",
                     (entity, identifier, message, now()))

    @app.before_request
    def protect_mutations():
        if request.method in ("POST", "PUT", "PATCH", "DELETE"):
            expected = session.get("csrf_token")
            supplied = request.headers.get("X-CSRF-Token", "")
            if not expected or not secrets.compare_digest(expected, supplied):
                return jsonify(error="Forbidden", message="Refresh the page and try again."), 403

    @app.get("/")
    def index():
        if "csrf_token" not in session:
            session["csrf_token"] = secrets.token_hex(32)
        return render_template("index.html", csrf_token=session["csrf_token"])

    @app.get("/api")
    def api_index():
        return jsonify(service="devsecops-target", product="DevFlow", endpoints=["/", "/api/status", "/api/users", "/api/projects", "/api/tasks", "/api/bootstrap"])

    @app.get("/api/status")
    def status():
        db().execute("SELECT 1").fetchone()
        return jsonify(status="ok", service="devsecops-target", product="DevFlow",
                       version=os.getenv("APP_VERSION", "development"), commit=os.getenv("APP_COMMIT", "unknown"))

    def list_users():
        return [dict(row) for row in db().execute("""SELECT u.*, COUNT(t.id) AS task_count FROM users u
            LEFT JOIN tasks t ON t.assignee_id=u.id AND t.status!='done' GROUP BY u.id ORDER BY u.id""")]

    def list_projects():
        return [dict(row) for row in db().execute("""SELECT p.*, COUNT(t.id) AS task_count,
            COALESCE(SUM(t.status='done'),0) AS completed_count FROM projects p
            LEFT JOIN tasks t ON p.id=t.project_id GROUP BY p.id ORDER BY p.id""")]

    def list_tasks():
        return [dict(row) for row in db().execute("""SELECT t.*, p.name AS project_name, p.color AS project_color,
            p.status AS project_status, u.name AS assignee_name, u.color AS assignee_color
            FROM tasks t JOIN projects p ON p.id=t.project_id
            LEFT JOIN users u ON u.id=t.assignee_id ORDER BY t.id DESC""")]

    @app.get("/api/bootstrap")
    def bootstrap():
        workspace = db().execute("SELECT value FROM settings WHERE key='workspace_name'").fetchone()[0]
        activity = [dict(row) for row in db().execute("SELECT * FROM activity ORDER BY id DESC LIMIT 100")]
        return jsonify(workspace_name=workspace, users=list_users(), projects=list_projects(),
                       tasks=list_tasks(), activity=activity, today=date.today().isoformat())

    @app.get("/api/users")
    def users():
        rows = list_users()
        if len(request.args.getlist("name")) > 1:
            fail("Supply name only once.")
        if "name" in request.args:
            name = text(request.args["name"], "name", 100)
            matching = {row[0] for row in db().execute("SELECT id FROM users WHERE name=?", (name,))}
            rows = [row for row in rows if row["id"] in matching]
        return jsonify(users=rows, count=len(rows))

    @app.route("/api/users", methods=["POST"])
    @app.route("/api/users/<int:identifier>", methods=["PATCH", "DELETE"])
    def write_user(identifier=None):
        old = member(identifier) if identifier is not None else None
        if request.method == "DELETE":
            if db().execute("SELECT 1 FROM tasks WHERE assignee_id=? LIMIT 1", (identifier,)).fetchone():
                fail("Reassign this member's tasks before removing them.", 409)
            db().execute("DELETE FROM users WHERE id=?", (identifier,))
            record("member", identifier, f"Removed {old['name']} from the team.")
            db().commit()
            return "", 204
        data = {**(old or {}), **body(("name", "email", "role", "color"))}
        name = text(data.get("name"), "Name", 100)
        email = text(data.get("email"), "Email", 254).lower()
        if not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", email):
            fail("Enter a valid email address.")
        role = choice(data.get("role", "developer"), ROLES, "role")
        color = choice(data.get("color", "violet"), COLORS, "color")
        try:
            if old:
                db().execute("UPDATE users SET name=?,email=?,role=?,color=? WHERE id=?", (name, email, role, color, identifier))
            else:
                identifier = db().execute("INSERT INTO users(name,email,role,color) VALUES (?,?,?,?)", (name, email, role, color)).lastrowid
            record("member", identifier, f"{'Updated' if old else 'Added'} team member {name}.")
            db().commit()
        except sqlite3.IntegrityError:
            db().rollback()
            fail("A member with this email already exists.", 409)
        return jsonify(user=member(identifier)), 200 if old else 201

    @app.get("/api/projects")
    def projects():
        rows = list_projects()
        return jsonify(projects=rows, count=len(rows))

    @app.route("/api/projects", methods=["POST"])
    @app.route("/api/projects/<int:identifier>", methods=["PATCH"])
    def write_project(identifier=None):
        old = project(identifier) if identifier is not None else None
        data = {**(old or {}), **body(("name", "description", "color", "status", "due_date"))}
        name = text(data.get("name"), "Project name", 100)
        description = text(data.get("description", ""), "Description", 2000, False, True)
        color = choice(data.get("color", "violet"), COLORS, "color")
        state = choice(data.get("status", "active"), ("active", "archived"), "project status")
        due = date_value(data.get("due_date"))
        if old:
            db().execute("UPDATE projects SET name=?,description=?,color=?,status=?,due_date=? WHERE id=?", (name, description, color, state, due, identifier))
        else:
            identifier = db().execute("INSERT INTO projects(name,description,color,status,due_date,created_at) VALUES (?,?,?,?,?,?)", (name, description, color, state, due, now())).lastrowid
        action = "Archived" if old and old["status"] != state and state == "archived" else "Updated" if old else "Created"
        record("project", identifier, f"{action} project {name}.")
        db().commit()
        return jsonify(project=project(identifier)), 200 if old else 201

    @app.get("/api/tasks")
    def tasks():
        rows = list_tasks()
        for key in ("project_id", "assignee_id", "status", "priority"):
            if key in request.args:
                rows = [row for row in rows if str(row[key]) == request.args[key]]
        if "q" in request.args:
            query = text(request.args["q"], "Search", 200, False).casefold()
            rows = [row for row in rows if query in (row["title"] + " " + row["description"]).casefold()]
        return jsonify(tasks=rows, count=len(rows))

    @app.route("/api/tasks", methods=["POST"])
    @app.route("/api/tasks/<int:identifier>", methods=["PATCH", "DELETE"])
    def write_task(identifier=None):
        old = task(identifier) if identifier is not None else None
        if request.method == "DELETE":
            db().execute("DELETE FROM tasks WHERE id=?", (identifier,))
            record("task", identifier, f"Deleted task {old['title']}.")
            db().commit()
            return "", 204
        data = {**(old or {}), **body(("title", "description", "project_id", "assignee_id", "status", "priority", "due_date"))}
        title = text(data.get("title"), "Task title", 160)
        description = text(data.get("description", ""), "Description", 4000, False, True)
        project_id = data.get("project_id")
        if type(project_id) is not int:
            fail("Choose a project.")
        selected_project = project(project_id)
        if selected_project["status"] == "archived":
            fail("Restore the archived project before editing its tasks.", 409)
        assignee = data.get("assignee_id")
        if assignee is not None:
            if type(assignee) is not int:
                fail("Choose a valid team member.")
            member(assignee)
        state = choice(data.get("status", "todo"), STATUSES, "task status")
        priority = choice(data.get("priority", "medium"), PRIORITIES, "priority")
        due = date_value(data.get("due_date"))
        stamp = now()
        completed = ((old.get("completed_at") if old else None) or stamp) if state == "done" else None
        if old:
            db().execute("""UPDATE tasks SET title=?,description=?,project_id=?,assignee_id=?,status=?,priority=?,
                due_date=?,updated_at=?,completed_at=? WHERE id=?""", (title, description, project_id, assignee, state, priority, due, stamp, completed, identifier))
        else:
            identifier = db().execute("""INSERT INTO tasks(title,description,project_id,assignee_id,status,priority,
                due_date,created_at,updated_at,completed_at) VALUES (?,?,?,?,?,?,?,?,?,?)""", (title, description, project_id, assignee, state, priority, due, stamp, stamp, completed)).lastrowid
        action = "Completed" if state == "done" and (not old or old["status"] != "done") else "Updated" if old else "Created"
        record("task", identifier, f"{action} task {title}.")
        db().commit()
        return jsonify(task=task(identifier)), 200 if old else 201

    @app.patch("/api/settings")
    def settings():
        data = body(("workspace_name",))
        name = text(data.get("workspace_name"), "Workspace name", 60)
        db().execute("UPDATE settings SET value=? WHERE key='workspace_name'", (name,))
        record("workspace", None, f"Renamed workspace to {name}.")
        db().commit()
        return jsonify(workspace_name=name)

    @app.get("/api/export/tasks.csv")
    def export_tasks():
        stream = io.StringIO(newline="")
        writer = csv.writer(stream)
        writer.writerow(["ID", "Task", "Project", "Status", "Priority", "Assignee", "Due date"])
        for item in list_tasks():
            values = [item["id"], item["title"], item["project_name"], item["status"], item["priority"], item["assignee_name"] or "Unassigned", item["due_date"] or ""]
            # Prevent spreadsheet formula execution when opening exported user content.
            writer.writerow(["'" + value if isinstance(value, str) and value.lstrip().startswith(("=", "+", "-", "@")) else value for value in values])
        return Response("\ufeff" + stream.getvalue(), mimetype="text/csv", headers={"Content-Disposition": 'attachment; filename="devflow-tasks.csv"'})

    @app.after_request
    def security_headers(response):
        response.headers.update({
            "X-Content-Type-Options": "nosniff", "Cache-Control": "no-store",
            "X-Frame-Options": "DENY", "Referrer-Policy": "same-origin",
            "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
            "Content-Security-Policy": "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; font-src 'self'; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'",
        })
        return response

    @app.errorhandler(HTTPException)
    def http_error(error):
        response = error.get_response()
        response.data = app.json.dumps({"error": error.name, "message": error.description})
        response.content_type = "application/json"
        return response

    return app


app = create_app()
