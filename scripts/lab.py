#!/usr/bin/env python3
"""Cross-platform Sprint 1 administration; Python 3.10+, standard library only."""

import argparse
import base64
import http.cookiejar
import json
import os
from pathlib import Path
import secrets
import subprocess
import sys
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urlparse
from urllib.request import HTTPCookieProcessor, ProxyHandler, Request, build_opener

ROOT = Path(__file__).resolve().parents[1]


def read_env():
    path = ROOT / ".env"
    values = {}
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            if line.strip() and not line.lstrip().startswith("#"):
                key, value = line.split("=", 1)
                values[key.strip()] = value.strip()
    return values


def local_url(key, default):
    port = int(os.environ.get(key, read_env().get(key, str(default))))
    if not 1024 <= port <= 65535:
        raise ValueError(f"{key} must be a port from 1024 through 65535")
    return f"http://localhost:{port}"


GITEA = local_url("GITEA_PORT", 3000)
JENKINS = local_url("JENKINS_PORT", 8080)
REGISTRY = local_url("REGISTRY_PORT", 5000)
TARGET = local_url("TARGET_PORT", 8000)
JOB = f"{JENKINS}/job/sprint1-baseline"
REPO = "devsecops/target-app"
REPO_URL = f"{GITEA}/{REPO}.git"
OPENER = build_opener(ProxyHandler({}), HTTPCookieProcessor(http.cookiejar.CookieJar()))


def run(*args, capture=False, env=None):
    return subprocess.run(
        args, cwd=ROOT, env=env, check=True, text=True,
        stdout=subprocess.PIPE if capture else None,
    ).stdout


def config():
    path = ROOT / ".env"
    if not path.exists():
        raise RuntimeError("Run: python scripts/lab.py init")
    values = read_env()
    for key in ("GITEA_ADMIN_PASSWORD", "JENKINS_ADMIN_PASSWORD"):
        if len(values.get(key, "")) < 20 or values[key].startswith("GENERATE_"):
            raise RuntimeError(f"{key} must contain a generated password in .env")
    return values


def auth(user, password):
    token = base64.b64encode(f"{user}:{password}".encode()).decode("ascii")
    return {"Authorization": f"Basic {token}"}


def request(url, *, method="GET", headers=None, data=None, raw=False):
    headers = dict(headers or {})
    if data is not None and not isinstance(data, bytes):
        data = json.dumps(data).encode()
        headers["Content-Type"] = "application/json"
    req = Request(url, data=data, headers=headers, method=method)
    with OPENER.open(req, timeout=15) as response:
        payload = response.read()
        body = payload.decode() if raw else (json.loads(payload) if payload else None)
        return body, response.headers


def wait_for_json(url, headers=None, timeout=300):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            return request(url, headers=headers)[0]
        except (HTTPError, URLError, TimeoutError, ConnectionError, json.JSONDecodeError):
            time.sleep(2)
    raise RuntimeError(f"Timed out waiting for {url}; inspect docker compose logs")


def init_env(_args):
    path = ROOT / ".env"
    try:
        # Exclusive creation prevents accidental password rotation on repeated setup.
        with path.open("x", encoding="utf-8", newline="\n") as stream:
            stream.write("# Local lab secrets. Never commit this file.\n")
            for key in ("GITEA_ADMIN_PASSWORD", "JENKINS_ADMIN_PASSWORD"):
                stream.write(f"{key}={secrets.token_hex(24)}\n")
            for key, value in (("GITEA_PORT", 3300), ("JENKINS_PORT", 8180),
                               ("REGISTRY_PORT", 5500), ("TARGET_PORT", 8500)):
                stream.write(f"{key}={value}\n")
        if os.name != "nt":
            path.chmod(0o600)
        print("Created .env with two independent random passwords.")
    except FileExistsError:
        config()
        print("Kept existing .env passwords.")


def bootstrap(_args):
    values = config()
    wait_for_json(f"{GITEA}/api/v1/version")
    headers = auth("devsecops", values["GITEA_ADMIN_PASSWORD"])
    try:
        request(f"{GITEA}/api/v1/user", headers=headers)
    except HTTPError as error:
        if error.code != 401:
            raise
        # Forward the password by environment, never embed it in shell source.
        environment = os.environ.copy()
        environment["LAB_BOOTSTRAP_PASSWORD"] = values["GITEA_ADMIN_PASSWORD"]
        run(
            "docker", "compose", "exec", "-T", "--user", "git",
            "-e", "LAB_BOOTSTRAP_PASSWORD", "gitea", "sh", "-ec",
            'exec gitea --config /data/gitea/conf/app.ini admin user create '
            '--username devsecops --email devsecops@example.test --admin '
            '--must-change-password=false --password "$LAB_BOOTSTRAP_PASSWORD"',
            env=environment,
        )
    try:
        repo, _ = request(f"{GITEA}/api/v1/repos/{REPO}", headers=headers)
    except HTTPError as error:
        if error.code != 404:
            raise
        repo, _ = request(
            f"{GITEA}/api/v1/user/repos", method="POST", headers=headers,
            data={"name": "target-app", "private": False, "auto_init": False,
                  "default_branch": "main", "description": "Sprint 1 audit target"},
        )
    if repo["private"]:
        raise RuntimeError("The baseline job requires this local lab repo to be public.")
    jenkins_headers = auth("labadmin", values["JENKINS_ADMIN_PASSWORD"])
    wait_for_json(f"{JOB}/api/json", jenkins_headers)
    print(f"Repository ready: {GITEA}/{REPO}")
    print(f"Job ready: {JOB}/")
    print("Executor: Jenkins built-in node, label docker, one executor.")


def push(_args):
    values = config()
    branch = run("git", "branch", "--show-current", capture=True).strip()
    if branch != "main":
        raise RuntimeError("Switch to main before publishing this baseline.")
    # Supply HTTP auth only to this subprocess; no credentials in .git/config or URLs.
    environment = os.environ.copy()
    environment.update({
        "GIT_CONFIG_COUNT": "2",
        "GIT_CONFIG_KEY_0": f"http.{GITEA}/.extraHeader",
        "GIT_CONFIG_VALUE_0": auth("devsecops", values["GITEA_ADMIN_PASSWORD"])["Authorization"],
        "GIT_CONFIG_KEY_1": "credential.helper",
        "GIT_CONFIG_VALUE_1": "",
        "GIT_TERMINAL_PROMPT": "0",
    })
    # extraHeader expects the field name as well as the field value.
    environment["GIT_CONFIG_VALUE_0"] = "Authorization: " + environment["GIT_CONFIG_VALUE_0"]
    target_ref = getattr(_args, "target_ref", None)
    refspec = "main:main"
    if target_ref:
        if not target_ref.startswith("refs/heads/"):
            raise RuntimeError("--target-ref must be a full refs/heads/ branch reference")
        run("git", "check-ref-format", target_ref)
        refspec = f"HEAD:{target_ref}"
    run("git", "push", REPO_URL, refspec, env=environment)
    print(f"Pushed {refspec} to {REPO_URL}")


def build(args):
    values = config()
    headers = auth("labadmin", values["JENKINS_ADMIN_PASSWORD"])
    crumb = wait_for_json(f"{JENKINS}/crumbIssuer/api/json", headers)
    post_headers = {**headers, crumb["crumbRequestField"]: crumb["crumb"]}
    ref = getattr(args, "ref", None)
    action, payload = "build", b""
    if ref:
        action = "buildWithParameters"
        payload = urlencode({getattr(args, "ref_parameter", "BUILD_REF"): ref}).encode()
        post_headers["Content-Type"] = "application/x-www-form-urlencoded"
    _, response_headers = request(
        f"{JOB}/{action}", method="POST", headers=post_headers, data=payload, raw=True
    )
    queue_url = response_headers.get("Location")
    if not queue_url or urlparse(queue_url).netloc != urlparse(JENKINS).netloc:
        raise RuntimeError("Unexpected Jenkins queue URL; check Jenkins Location configuration.")
    deadline = time.monotonic() + args.timeout
    build_url = None
    print(f"Queued: {queue_url}", flush=True)
    while time.monotonic() < deadline:
        queued, _ = request(queue_url.rstrip("/") + "/api/json", headers=headers)
        if queued.get("cancelled"):
            raise RuntimeError("Jenkins queue item was cancelled")
        if "executable" in queued:
            build_url = f"{JOB}/{queued['executable']['number']}/"
            break
        time.sleep(2)
    if not build_url:
        raise RuntimeError("Build did not leave the queue before the timeout")
    print(f"Running: {build_url}", flush=True)
    while time.monotonic() < deadline:
        result, _ = request(build_url + "api/json", headers=headers)
        if not result["building"] and result.get("result"):
            print(f"Result: {result['result']}")
            if result["result"] != "SUCCESS":
                console, _ = request(build_url + "consoleText", headers=headers, raw=True)
                print(console[-16000:])
                raise RuntimeError(f"Build failed; see {build_url}console")
            return
        time.sleep(3)
    raise RuntimeError(f"Timed out waiting; build may still run at {build_url}")


def verify(_args):
    values = config()
    headers = auth("labadmin", values["JENKINS_ADMIN_PASSWORD"])
    # Check the latest build, not an older successful build hiding a newer failure.
    result, _ = request(f"{JOB}/lastBuild/api/json", headers=headers)
    if result.get("building") or result.get("result") != "SUCCESS":
        raise RuntimeError("Latest Jenkins build is not finished with SUCCESS")
    build_url = f"{JOB}/{result['number']}/"
    image, _ = request(build_url + "artifact/deployed-image.txt", headers=headers, raw=True)
    commit, _ = request(build_url + "artifact/deployed-commit.txt", headers=headers, raw=True)
    image, commit = image.strip(), commit.strip()
    tag = image.rsplit(":", 1)[1]
    tags, _ = request(f"{REGISTRY}/v2/devsecops/target-app/tags/list")
    if tag not in (tags.get("tags") or []):
        raise RuntimeError("Successful build image tag is missing from registry")
    responses = {}
    for path in ("/", "/api/status", "/api/users"):
        responses[path], _ = request(TARGET + path)
    status = responses["/api/status"]
    if (status.get("status"), status.get("version"), status.get("commit")) != ("ok", tag, commit):
        raise RuntimeError("The running target does not match the successful build")
    if responses["/api/users"].get("count") != 3:
        raise RuntimeError("Unexpected user fixture count")
    container_id = run("docker", "compose", "ps", "-q", "target", capture=True).strip()
    if not container_id:
        raise RuntimeError("Target container is missing")
    details = json.loads(run("docker", "inspect", container_id, capture=True))[0]
    expected_id = run("docker", "image", "inspect", image, "--format", "{{.Id}}", capture=True).strip()
    if details["Config"]["Image"] != image or details["Image"] != expected_id:
        raise RuntimeError("Running container image identity does not match build")
    if details["State"].get("Health", {}).get("Status") != "healthy":
        raise RuntimeError("Target container is not healthy")
    report = {
        "build": result["number"], "result": result["result"],
        "image": image, "image_id": expected_id, "commit": commit,
        "container_id": container_id, "endpoints": responses,
    }
    evidence = ROOT / getattr(_args, "evidence_dir", "evidence")
    evidence.mkdir(parents=True, exist_ok=True)
    (evidence / "baseline.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    console, _ = request(build_url + "consoleText", headers=headers, raw=True)
    (evidence / "jenkins-console.txt").write_text(console, encoding="utf-8")
    plugins, _ = request(
        f"{JENKINS}/pluginManager/api/json?depth=1", headers=headers
    )
    plugin_versions = sorted(
        ({"id": item["shortName"], "version": item["version"]}
         for item in plugins["plugins"]), key=lambda item: item["id"]
    )
    (evidence / "jenkins-plugins.json").write_text(
        json.dumps(plugin_versions, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(report, indent=2))
    print("PASS: latest build green, image in registry, matching healthy deployment, three endpoints.")
    print(f"Saved baseline.json, jenkins-console.txt and jenkins-plugins.json in {evidence}")


def credentials(_args):
    values = config()
    print(f"Gitea:   {GITEA}  user=devsecops  password={values['GITEA_ADMIN_PASSWORD']}")
    print(f"Jenkins: {JENKINS}  user=labadmin   password={values['JENKINS_ADMIN_PASSWORD']}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for name, function in (("init", init_env), ("bootstrap", bootstrap),
                           ("verify", verify), ("credentials", credentials)):
        commands.add_parser(name).set_defaults(function=function)
    push_parser = commands.add_parser("push")
    push_parser.add_argument("--target-ref", help="Publish HEAD to a full refs/heads/ reference")
    push_parser.set_defaults(function=push)
    build_parser = commands.add_parser("build")
    build_parser.add_argument("--timeout", type=int, default=900)
    build_parser.add_argument("--job", choices=["sprint1-baseline", "sprint2-unverified"], default="sprint1-baseline")
    build_parser.add_argument("--ref", help="BUILD_REF for the Sprint 2 unverified-ref job")
    build_parser.set_defaults(function=build)
    args = parser.parse_args()
    global JOB
    if args.command == "build":
        JOB = f"{JENKINS}/job/{args.job}"
        if args.ref and args.job != "sprint2-unverified":
            parser.error("--ref requires --job sprint2-unverified")
    try:
        args.function(args)
    except (RuntimeError, OSError, ValueError, subprocess.CalledProcessError) as error:
        # Commands never contain generated passwords; authentication is in env/headers.
        print(f"ERROR: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())

