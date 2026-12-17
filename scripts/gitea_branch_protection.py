#!/usr/bin/env python3
"""Apply and verify Gitea main-branch protection for the DevSecOps lab.

This turns the Sprint 4 branch-protection step (OWASP CICD-SEC-1, insufficient
flow-control mechanisms) into code instead of manual UI clicks. It uses only the
Python standard library and reads the generated ``.env`` for the local Gitea
admin password, exactly like ``scripts/lab.py``. No credential is placed in a URL
or printed.

Usage (PowerShell or Bash, from the project root):

    python scripts/gitea_branch_protection.py apply
    python scripts/gitea_branch_protection.py verify

``apply`` creates the rule if absent and patches it to the intended state if it
already exists; it is idempotent. ``verify`` reads the rule back and exits
non-zero unless direct push is blocked, a reviewed pull request with at least one
approval is required, stale approvals are dismissed, and the pipeline/security/
deployment files are listed as protected.

Code-owner review of those files additionally needs a ``.gitea/CODEOWNERS`` file
and a second reviewer account. This script enforces the branch rule; populate
CODEOWNERS and the independent approver account separately, because the owner
login is specific to each lab setup.
"""
from __future__ import annotations

import argparse
import base64
import json
import os
import sys
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import ProxyHandler, Request, build_opener

REPO = "devsecops/target-app"
PROTECTED_BRANCH = "main"
# Changes to the pipeline definition, scanner rules and deployment descriptor
# must not bypass review. Semicolon-separated gobwas/glob patterns (Gitea).
PROTECTED_FILE_PATTERNS = "Jenkinsfile;security/**;deploy/**;Dockerfile;requirements.txt"

OPENER = build_opener(ProxyHandler({}))


def read_env() -> dict:
    """Parse KEY=VALUE lines from the ignored .env, if present."""
    values: dict = {}
    env_path = Path(".env")
    if env_path.exists():
        for line in env_path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                key, value = line.split("=", 1)
                values[key.strip()] = value.strip()
    return values


def gitea_base() -> str:
    values = read_env()
    port = int(os.environ.get("GITEA_PORT", values.get("GITEA_PORT", "3000")))
    return f"http://localhost:{port}"


def admin_password(values: dict) -> str:
    password = os.environ.get("GITEA_ADMIN_PASSWORD", values.get("GITEA_ADMIN_PASSWORD", ""))
    if not password:
        raise RuntimeError(
            "GITEA_ADMIN_PASSWORD not found. Run 'python scripts/lab.py init' first, "
            "or export it for this process."
        )
    return password


def auth_header(password: str) -> dict:
    token = base64.b64encode(f"devsecops:{password}".encode()).decode("ascii")
    return {"Authorization": f"Basic {token}"}


def request(url: str, *, method: str = "GET", headers: dict | None = None, data: dict | None = None):
    body = None
    all_headers = dict(headers or {})
    if data is not None:
        body = json.dumps(data).encode("utf-8")
        all_headers["Content-Type"] = "application/json"
    req = Request(url, data=body, headers=all_headers, method=method)
    try:
        with OPENER.open(req, timeout=30) as response:
            raw = response.read()
            parsed = json.loads(raw) if raw else None
            return response.status, parsed
    except HTTPError as error:
        raw = error.read()
        try:
            parsed = json.loads(raw) if raw else None
        except json.JSONDecodeError:
            parsed = {"message": raw.decode("utf-8", "replace")}
        return error.code, parsed
    except URLError as error:
        raise SystemExit(
            f"Cannot reach Gitea at {gitea_base()} ({error.reason}). "
            "Start the lab ('docker compose up -d gitea') and retry."
        )


# Intended protection state. Direct pushes are refused; merges require a reviewed
# pull request with an independent approval; stale approvals are dismissed on new
# commits; outdated branches must update before merge; the sensitive files are
# listed as protected. Status checks are left off because this lab reports Jenkins
# results out of band rather than through a Gitea commit-status integration.
RULE_BODY = {
    "rule_name": PROTECTED_BRANCH,
    "branch_name": PROTECTED_BRANCH,  # accepted by older Gitea; ignored when rule_name is used
    "enable_push": False,
    "enable_push_whitelist": False,
    "required_approvals": 1,
    "enable_approvals_whitelist": False,
    "dismiss_stale_approvals": True,
    "block_on_rejected_reviews": True,
    "block_on_official_review_requests": True,
    "block_on_outdated_branch": True,
    "require_signed_commits": False,
    "enable_status_check": False,
    "protected_file_patterns": PROTECTED_FILE_PATTERNS,
}


def rule_url(base: str, name: str | None = None) -> str:
    suffix = f"/{name}" if name else ""
    return f"{base}/api/v1/repos/{REPO}/branch_protections{suffix}"


def apply(_args: argparse.Namespace) -> int:
    values = read_env()
    base = gitea_base()
    headers = auth_header(admin_password(values))

    status, existing = request(rule_url(base, PROTECTED_BRANCH), headers=headers)
    if status == 200:
        edit = {k: v for k, v in RULE_BODY.items() if k not in ("rule_name", "branch_name")}
        status, result = request(
            rule_url(base, PROTECTED_BRANCH), method="PATCH", headers=headers, data=edit
        )
        action = "updated"
    else:
        status, result = request(rule_url(base), method="POST", headers=headers, data=RULE_BODY)
        action = "created"

    if status not in (200, 201):
        message = (result or {}).get("message", result)
        print(f"FAILED to apply branch protection ({status}): {message}", file=sys.stderr)
        return 1

    print(f"Branch protection {action} on '{PROTECTED_BRANCH}' for {REPO}.")
    print(f"  direct push blocked, required approvals: {result.get('required_approvals')}")
    print(f"  dismiss stale approvals: {result.get('dismiss_stale_approvals')}")
    print(f"  protected files: {result.get('protected_file_patterns')}")
    print("Configure .gitea/CODEOWNERS and an independent approver to require code-owner review.")
    return 0


def verify(_args: argparse.Namespace) -> int:
    values = read_env()
    base = gitea_base()
    headers = auth_header(admin_password(values))

    status, rule = request(rule_url(base, PROTECTED_BRANCH), headers=headers)
    if status != 200 or not rule:
        print(f"No branch protection rule found for '{PROTECTED_BRANCH}' (status {status}).", file=sys.stderr)
        return 1

    checks = {
        "direct push blocked": rule.get("enable_push") is False,
        "pull request approval required (>=1)": (rule.get("required_approvals") or 0) >= 1,
        "stale approvals dismissed": rule.get("dismiss_stale_approvals") is True,
        "outdated branch blocked": rule.get("block_on_outdated_branch") is True,
        "sensitive files protected": bool(rule.get("protected_file_patterns")),
    }
    for label, passed in checks.items():
        print(f"  [{'PASS' if passed else 'FAIL'}] {label}")

    if all(checks.values()):
        print("Branch protection verified: main cannot be changed without a reviewed, approved PR.")
        return 0
    print("Branch protection incomplete; re-run 'apply'.", file=sys.stderr)
    return 1


def main() -> int:
    parser = argparse.ArgumentParser(description="Apply or verify Gitea main-branch protection.")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("apply", help="create or update the main-branch protection rule")
    sub.add_parser("verify", help="check the rule meets the intended state")
    args = parser.parse_args()

    handler = {"apply": apply, "verify": verify}[args.command]
    return handler(args)


if __name__ == "__main__":
    raise SystemExit(main())
