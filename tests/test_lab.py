"""Checks for credential handling and specific-build verification."""

import argparse
import contextlib
import io
from pathlib import Path
import tempfile
import secrets
import unittest
from unittest.mock import patch

from scripts import lab


class LabTests(unittest.TestCase):
    def test_host_ports_are_loaded_from_local_configuration(self):
        with tempfile.TemporaryDirectory() as folder:
            (Path(folder) / ".env").write_text("TARGET_PORT=18500\n", encoding="utf-8")
            with patch.object(lab, "ROOT", Path(folder)), patch.dict(lab.os.environ, {}, clear=True):
                self.assertEqual(lab.local_url("TARGET_PORT", 8000), "http://localhost:18500")

    def test_invalid_port_is_rejected(self):
        with patch.dict(lab.os.environ, {"TARGET_PORT": "65536"}):
            with self.assertRaisesRegex(ValueError, "TARGET_PORT"):
                lab.local_url("TARGET_PORT", 8000)

    def test_initialization_does_not_rotate_existing_passwords(self):
        with tempfile.TemporaryDirectory() as folder:
            with patch.object(lab, "ROOT", Path(folder)), contextlib.redirect_stdout(io.StringIO()):
                lab.init_env(None)
                before = lab.config()
                lab.init_env(None)
                after = lab.config()
        self.assertEqual(before, after)
        self.assertNotEqual(before["GITEA_ADMIN_PASSWORD"], before["JENKINS_ADMIN_PASSWORD"])
        self.assertEqual(len(before["GITEA_ADMIN_PASSWORD"]), 48)

    def test_push_passes_credentials_only_through_process_environment(self):
        password = secrets.token_hex(24)
        with patch.object(lab, "config", return_value={"GITEA_ADMIN_PASSWORD": password}):
            with patch.object(lab, "run", side_effect=["main\n", None]) as run:
                with contextlib.redirect_stdout(io.StringIO()):
                    lab.push(None)
        call = run.call_args_list[1]
        self.assertEqual(call.args, ("git", "push", lab.REPO_URL, "main:main"))
        self.assertNotIn(password, str(call.args))
        self.assertEqual(call.kwargs["env"]["GIT_CONFIG_VALUE_0"],
                         "Authorization: " + lab.auth("devsecops", password)["Authorization"])
        self.assertEqual(call.kwargs["env"]["GIT_TERMINAL_PROMPT"], "0")

    def test_trigger_follows_queue_executable_and_supplies_crumb(self):
        password = "a" * 48
        replies = [
            (None, {"Location": lab.JENKINS + "/queue/item/9/"}),
            ({"executable": {"number": 42}}, {}),
            ({"building": False, "result": "SUCCESS"}, {}),
        ]
        with patch.object(lab, "config", return_value={"JENKINS_ADMIN_PASSWORD": password}):
            with patch.object(lab, "wait_for_json", return_value={
                "crumbRequestField": "Jenkins-Crumb", "crumb": "session-crumb"
            }):
                with patch.object(lab, "request", side_effect=replies) as request:
                    with contextlib.redirect_stdout(io.StringIO()) as output:
                        lab.build(argparse.Namespace(timeout=10))
        self.assertEqual(request.call_args_list[0].kwargs["headers"]["Jenkins-Crumb"], "session-crumb")
        self.assertEqual(request.call_args_list[2].args[0], lab.JOB + "/42/api/json")
        self.assertIn("Result: SUCCESS", output.getvalue())

    def test_push_can_publish_committed_head_to_lab_branch(self):
        with patch.object(lab, "config", return_value={"GITEA_ADMIN_PASSWORD": "a" * 48}):
            with patch.object(lab, "run", side_effect=["main\n", None, None]) as run:
                with contextlib.redirect_stdout(io.StringIO()):
                    lab.push(argparse.Namespace(target_ref="refs/heads/lab/unreviewed"))
        self.assertEqual(run.call_args.args,
                         ("git", "push", lab.REPO_URL, "HEAD:refs/heads/lab/unreviewed"))

    def test_parameterized_build_posts_selected_ref(self):
        replies = [(None, {"Location": lab.JENKINS + "/queue/item/10/"}),
                   ({"executable": {"number": 43}}, {}),
                   ({"building": False, "result": "SUCCESS"}, {})]
        with patch.object(lab, "config", return_value={"JENKINS_ADMIN_PASSWORD": "a" * 48}):
            with patch.object(lab, "wait_for_json", return_value={
                "crumbRequestField": "Jenkins-Crumb", "crumb": "session-crumb"
            }):
                with patch.object(lab, "request", side_effect=replies) as request:
                    with contextlib.redirect_stdout(io.StringIO()):
                        lab.build(argparse.Namespace(timeout=10, ref="refs/remotes/origin/lab/unreviewed"))
        call = request.call_args_list[0]
        self.assertEqual(call.args[0], lab.JOB + "/buildWithParameters")
        self.assertIn(b"BUILD_REF=refs%2Fremotes%2Forigin%2Flab%2Funreviewed", call.kwargs["data"])

    def test_verify_rejects_new_failed_build_instead_of_using_old_success(self):
        with patch.object(lab, "config", return_value={"JENKINS_ADMIN_PASSWORD": "a" * 48}):
            with patch.object(lab, "request", return_value=(
                {"building": False, "result": "FAILURE"}, {}
            )) as request:
                with self.assertRaisesRegex(RuntimeError, "Latest Jenkins build"):
                    lab.verify(None)
        self.assertEqual(request.call_args.args[0], lab.JOB + "/lastBuild/api/json")
        self.assertEqual(request.call_count, 1)

    def test_verify_rejects_stale_running_commit(self):
        replies = [
            ({"building": False, "result": "SUCCESS", "number": 5}, {}),
            ("localhost:5000/devsecops/target-app:b5-abc\n", {}),
            ("abc\n", {}),
            ({"tags": ["b5-abc"]}, {}),
            ({"service": "devsecops-target"}, {}),
            ({"status": "ok", "version": "b5-abc", "commit": "old-commit"}, {}),
            ({"count": 3, "users": []}, {}),
        ]
        with patch.object(lab, "config", return_value={"JENKINS_ADMIN_PASSWORD": "a" * 48}):
            with patch.object(lab, "request", side_effect=replies):
                with self.assertRaisesRegex(RuntimeError, "does not match"):
                    lab.verify(None)


if __name__ == "__main__":
    unittest.main()
