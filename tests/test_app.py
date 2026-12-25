"""DevFlow persistence, workflow and security regression tests."""

import os
from pathlib import Path
import re
import tempfile
import unittest
from unittest.mock import patch

from app import create_app


class AppTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.database = str(Path(self.directory.name) / "workspace.db")
        self.app = create_app({"TESTING": True, "DATABASE": self.database})
        self.client = self.app.test_client()
        page = self.client.get("/")
        self.token = re.search(r'name="csrf-token" content="([a-f0-9]+)"', page.text)[1]

    def write(self, url, data=None, method="POST"):
        return self.client.open(url, method=method, json=data, headers={"X-CSRF-Token": self.token})

    def test_index_serves_the_complete_workspace(self):
        response = self.client.get("/")
        self.assertEqual(response.status_code, 200)
        self.assertIn("<title>DevSecOps Penetration Testing</title>", response.text)
        self.assertIn("/static/app.js", response.text)
        self.assertIn("csrf-token", response.text)
        self.assertIn("/api/users", self.client.get("/api").json["endpoints"])

    def test_status_reports_deployed_version_and_commit(self):
        with patch.dict(os.environ, {"APP_VERSION": "b4-abc123", "APP_COMMIT": "abc123"}):
            response = self.client.get("/api/status")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json["status"], "ok")
        self.assertEqual(response.json["version"], "b4-abc123")
        self.assertEqual(response.json["commit"], "abc123")

    def test_users_are_consistent_and_fictional(self):
        response = self.client.get("/api/users")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json["count"], len(response.json["users"]))
        self.assertEqual([user["id"] for user in response.json["users"]], [1, 2, 3])
        self.assertTrue(all({"id", "name", "role", "email", "color", "task_count"} == set(user) for user in response.json["users"]))

    def test_unknown_endpoint_returns_json_404(self):
        response = self.client.get("/missing")
        self.assertEqual(response.status_code, 404)
        self.assertEqual(response.json["error"], "Not Found")

    def test_sql_injection_is_treated_as_a_literal_name(self):
        normal = self.client.get("/api/users", query_string={"name": "Alice"})
        injected = self.client.get("/api/users", query_string={"name": "' OR 1=1 -- "})
        self.assertEqual(normal.json["count"], 1)
        self.assertEqual(injected.status_code, 200)
        self.assertEqual(injected.json["count"], 0)

    def test_quote_in_name_is_safe(self):
        self.assertEqual(self.client.get("/api/users", query_string={"name": "'"}).json["count"], 0)
        self.assertEqual(self.client.get("/api/users").json["count"], 3)

    def test_invalid_name_inputs_are_rejected(self):
        for name in ("", "  ", "x" * 101, "a\x00b", "a\nb"):
            with self.subTest(name=name):
                self.assertEqual(self.client.get("/api/users", query_string={"name": name}).status_code, 400)
        self.assertEqual(self.client.get("/api/users?name=Alice&name=Bob").status_code, 400)

    def test_unsupported_method_preserves_allow_header(self):
        response = self.write("/api/users", method="PUT")
        self.assertEqual(response.status_code, 405)
        self.assertIn("GET", response.headers["Allow"])

    def test_mutations_require_a_session_bound_csrf_token(self):
        self.assertEqual(self.client.post("/api/projects", json={"name": "Bad"}).status_code, 403)
        other = self.app.test_client()
        self.assertEqual(other.post("/api/projects", json={"name": "Bad"}, headers={"X-CSRF-Token": self.token}).status_code, 403)

    def test_bootstrap_contains_real_records_but_no_private_key(self):
        data = self.client.get("/api/bootstrap").json
        self.assertEqual(len(data["projects"]), 3)
        self.assertEqual(len(data["tasks"]), 12)
        self.assertNotIn("session_key", str(data))

    def test_projects_and_activity_persist_between_app_instances(self):
        created = self.write("/api/projects", {"name": "Persistent project", "color": "teal"})
        self.assertEqual(created.status_code, 201)
        second = create_app({"TESTING": True, "DATABASE": self.database}).test_client()
        data = second.get("/api/bootstrap").json
        self.assertEqual(len(data["projects"]), 4)
        self.assertEqual(data["projects"][-1]["name"], "Persistent project")
        self.assertIn("Persistent project", data["activity"][0]["message"])
        self.assertEqual(second.get("/api/users").json["count"], 3)

    def test_task_complete_reopen_and_delete_workflow(self):
        response = self.write("/api/tasks", {"title": "Finish review", "project_id": 1, "assignee_id": 2, "priority": "high"})
        self.assertEqual(response.status_code, 201)
        identifier = response.json["task"]["id"]
        url = f"/api/tasks/{identifier}"
        done = self.write(url, {"status": "done"}, "PATCH")
        self.assertIsNotNone(done.json["task"]["completed_at"])
        reopened = self.write(url, {"status": "review"}, "PATCH")
        self.assertIsNone(reopened.json["task"]["completed_at"])
        self.assertEqual(self.write(url, method="DELETE").status_code, 204)
        self.assertEqual(self.write(url, {"status": "done"}, "PATCH").status_code, 404)

    def test_archived_project_retains_tasks_and_can_be_restored(self):
        before = self.client.get("/api/tasks?project_id=1").json["count"]
        self.assertEqual(self.write("/api/projects/1", {"status": "archived"}, "PATCH").status_code, 200)
        self.assertEqual(self.client.get("/api/tasks?project_id=1").json["count"], before)
        self.assertEqual(self.write("/api/tasks", {"title": "Blocked", "project_id": 1}).status_code, 409)
        self.assertEqual(self.write("/api/projects/1", {"status": "active"}, "PATCH").status_code, 200)
        self.assertEqual(self.write("/api/tasks", {"title": "Allowed", "project_id": 1}).status_code, 201)

    def test_member_create_duplicate_edit_and_delete(self):
        new = self.write("/api/users", {"name": "Samira", "email": "samira@example.test", "role": "designer"})
        self.assertEqual(new.status_code, 201)
        identifier = new.json["user"]["id"]
        self.assertEqual(self.write("/api/users", {"name": "Other", "email": "SAMIRA@example.test"}).status_code, 409)
        self.assertEqual(self.write(f"/api/users/{identifier}", {"name": "Samira I."}, "PATCH").json["user"]["name"], "Samira I.")
        self.assertEqual(self.write(f"/api/users/{identifier}", method="DELETE").status_code, 204)
        self.assertEqual(self.write("/api/users/1", method="DELETE").status_code, 409)

    def test_filters_and_search_use_actual_task_data(self):
        done = self.client.get("/api/tasks?status=done").json
        self.assertEqual(done["count"], 4)
        self.assertTrue(all(t["status"] == "done" for t in done["tasks"]))
        self.assertEqual(self.client.get("/api/tasks?q=component").json["count"], 1)
        self.assertEqual(self.client.get("/api/tasks?project_id=2&priority=high").json["count"], 3)

    def test_invalid_task_payloads_are_rejected(self):
        for payload in ({"title": "", "project_id": 1}, {"title": "A", "project_id": True}, {"title": "A", "project_id": 1, "status": "invalid"}, {"title": "A", "project_id": 1, "due_date": "2026-02-30"}, {"title": "A", "project_id": 1, "assignee_id": "1"}, {"title": "A", "project_id": 1, "unexpected": "x"}):
            with self.subTest(payload=payload):
                self.assertEqual(self.write("/api/tasks", payload).status_code, 400)
        self.assertEqual(self.write("/api/tasks", {"title": "A", "project_id": 999}).status_code, 404)
        self.assertEqual(self.write("/api/tasks", []).status_code, 400)

    def test_stored_quotes_and_markup_remain_data(self):
        title = "<img src=x onerror=alert(1)> ' OR 1=1 --"
        response = self.write("/api/tasks", {"title": title, "project_id": 1})
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json["task"]["title"], title)
        self.assertEqual(self.client.get("/api/users").json["count"], 3)

    def test_csv_escapes_spreadsheet_formulas(self):
        self.write("/api/tasks", {"title": '=HYPERLINK("https://example.test")', "project_id": 1})
        response = self.client.get("/api/export/tasks.csv")
        self.assertEqual(response.status_code, 200)
        self.assertIn("attachment", response.headers["Content-Disposition"])
        self.assertIn("'=HYPERLINK", response.text)

    def test_workspace_settings_are_persisted(self):
        self.assertEqual(self.write("/api/settings", {"workspace_name": "EMSI Team"}, "PATCH").status_code, 200)
        self.assertEqual(self.client.get("/api/bootstrap").json["workspace_name"], "EMSI Team")

    def test_security_headers_and_cookie_flags(self):
        page = self.client.get("/")
        self.assertEqual(page.headers["X-Frame-Options"], "DENY")
        self.assertIn("script-src 'self'", page.headers["Content-Security-Policy"])
        fresh = self.app.test_client().get("/")
        self.assertIn("HttpOnly", fresh.headers["Set-Cookie"])
        self.assertIn("SameSite=Strict", fresh.headers["Set-Cookie"])

    def test_static_assets_are_served(self):
        for path in ("/static/app.js", "/static/app.css", "/static/favicon.svg", "/static/fonts/barlow-400.woff2"):
            with self.client.get(path) as response:
                self.assertEqual(response.status_code, 200)


if __name__ == "__main__":
    unittest.main()
