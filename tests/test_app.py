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

    def test_sprint2_sql_injection_bypasses_name_filter(self):
        # Confirms the intentional before-state weakness, not a security gate.
        normal = self.client.get("/api/users", query_string={"name": "Alice"})
        injected = self.client.get("/api/users", query_string={"name": "' OR 1=1 -- "})
        self.assertEqual(normal.json["count"], 1)
        self.assertEqual(injected.json["count"], 3)

    def test_invalid_sql_returns_400_and_next_request_still_works(self):
        self.assertEqual(self.client.get("/api/users", query_string={"name": "'"}).status_code, 400)
        self.assertEqual(self.client.get("/api/users").json["count"], 3)

    def test_mutation_is_rejected_and_preserves_allow_header(self):
        response = self.client.post("/api/users", json={"name": "Mallory"})
        self.assertEqual(response.status_code, 405)
        self.assertIn("GET", response.headers["Allow"])


if __name__ == "__main__":
    unittest.main()
