"""Developer verification only; Sprint 1 Jenkins deliberately runs no test stages."""

import os
import unittest
from unittest.mock import patch

from app import create_app


class AppTests(unittest.TestCase):
    def setUp(self):
        self.client = create_app().test_client()

    def test_index_advertises_all_endpoints(self):
        response = self.client.get("/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json["endpoints"], ["/", "/api/status", "/api/users"])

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
        self.assertTrue(all(set(user) == {"id", "name", "role"} for user in response.json["users"]))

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

    def test_mutation_is_rejected_and_preserves_allow_header(self):
        response = self.client.post("/api/users", json={"name": "Mallory"})
        self.assertEqual(response.status_code, 405)
        self.assertIn("GET", response.headers["Allow"])


if __name__ == "__main__":
    unittest.main()
