# Sprint 2: intentional vulnerabilities — the before state

This exercise modifies the existing Gitea + Jenkins lab. All published ports
remain on `127.0.0.1`. Use only the supplied fictional data and fake credentials.
The exposed AWS values are public documentation examples. There is no AWS call,
external database connection or production deployment in this application.

## 1. Two actual Git commits

The first Sprint 2 commit adds `lab_secrets.py` with an AWS access-key pair,
`DATABASE_PASSWORD` and `CICD_API_TOKEN`, plus the vulnerable application, image
and Jenkins configuration. PyYAML is initially pinned to 6.0.2.

The second commit deletes only the `CICD_API_TOKEN` assignment from that file
and downgrades PyYAML to 5.3.1. The token disappears from the current source but
remains recoverable from the parent commit. Deletion is not credential rotation.

After both commits, run these exact PowerShell commands:

```powershell
Set-Location 'C:\ethical hacking project'
git log -3 --oneline
git show HEAD:lab_secrets.py
git show HEAD~1:lab_secrets.py
git log -p -S CICD_API_TOKEN -- lab_secrets.py
git diff HEAD~1 HEAD -- requirements.txt lab_secrets.py
```

`HEAD~1` contains the fake token; `HEAD` does not. Do not squash these commits.
Actual `.env` lab administrator passwords remain ignored and are not committed.

## 2. Application and image findings

`GET /api/users?name=Alice` normally returns Alice only. `app.py` deliberately
interpolates this argument into a SQLite query. A per-request in-memory database
contains three fictional records, so the original `/api/users` response remains
compatible with Sprint 1 verification.

```powershell
curl.exe --fail --get --data-urlencode 'name=Alice' http://127.0.0.1:8500/api/users
curl.exe --fail --get --data-urlencode "name=' OR 1=1 -- " http://127.0.0.1:8500/api/users
```

Expected counts: **1** and **3**. This is an intentional CWE-89 SQL injection.

`requirements.txt` downgrades Gunicorn from 27.0.1 to 20.1.0, affected by
[CVE-2024-1135](https://github.com/advisories/GHSA-w3h3-4rj7-4ph4)
(high severity). It also downgrades PyYAML from 6.0.2 in commit one to 5.3.1
in commit two. PyYAML 5.3.1 is affected by
[CVE-2020-14343, CVSS 9.8 Critical](https://ubuntu.com/security/CVE-2020-14343).
That CVE concerns untrusted YAML passed to `full_load`/`FullLoader`; this app does
not expose a YAML parsing endpoint. Its presence is a dependency-scanner finding,
while the directly demonstrated application vulnerability is SQL injection.

`Dockerfile` changes the base to the old full `python:3.11.0-bullseye` image,
removes the non-root account and explicitly selects `USER root`. It retains
Gunicorn and the availability health check so a vulnerable deployment can still
be green. The pinned legacy build tools allow old PyYAML to build on Python 3.11.

## 3. Start the lab and apply Jenkins misconfigurations

Start Docker Desktop in Linux-container mode. If `docker` is not on PowerShell's
PATH, this installation can be selected for the current terminal:

```powershell
$env:Path = "$env:LOCALAPPDATA\Programs\DockerDesktop\resources\bin;$env:Path"
Set-Location 'C:\ethical hacking project'
docker version
python scripts/lab.py init
docker compose config --quiet
docker compose up -d --build --wait --wait-timeout 600 gitea registry jenkins
python scripts/lab.py bootstrap
python scripts/sprint2.py configure
```

The final command applies `jenkins/init.groovy.d/02-sprint2.groovy` through the
authenticated local Jenkins Script Console API. It handles already-initialized
Jenkins volumes, where rebuilding an image alone does not replace init scripts.
To persist this configuration across restarts of an existing volume, also run:

```powershell
docker compose cp jenkins/init.groovy.d/02-sprint2.groovy jenkins:/var/jenkins_home/init.groovy.d/02-sprint2.groovy
```

### A. Plain global environment variable

1. Sign in at `http://localhost:8180` as `labadmin`. Retrieve the local credentials
   with `python scripts/lab.py credentials` when needed; do not put them in reports.
2. Open **Manage Jenkins → System → Global properties**.
3. Enable **Environment variables**, add name `PROD_DEPLOY_KEY`, and set value
   `SPRINT2_FAKE_DEPLOY_KEY_NOT_A_PRIVATE_KEY`. Save.
4. Open a completed build's **Console Output**. The Build stage deliberately
   prints that exact fake variable. It does not print the complete environment.

The configure command already sets this entry. Jenkins plain global variables
have neither credential masking nor branch restrictions. Jenkins does not offer
GitLab's masked/protected checkboxes here. Using this plain global entry creates
the equivalent intentional exposure to all builds.

### B. Excessive executor, account and token privileges

The existing Compose Jenkins service already has these intentional flaws:

```yaml
jenkins:
  user: "0:0"
  volumes:
    - jenkins_home:/var/jenkins_home
    - /var/run/docker.sock:/var/run/docker.sock
```

The socket gives build code control of the host Docker daemon. `privileged: true`
is unnecessary for this exercise. In **Manage Jenkins → Nodes → Built-In Node →
Configure**, retain **1 executor** and label **docker**. Builds run on the
controller with its filesystem privileges.

1. Open **Manage Jenkins → Security**. The authorization strategy is **Logged-in
   users can do anything**; anonymous access remains disabled.
2. The configure command creates the deliberately overprivileged operator
   `labbuilder`, with fake lab password `Sprint2_FakeBuilderPassword!`.
3. Sign in as `labbuilder` and confirm **Manage Jenkins** is accessible. This
   supposed build operator has administrator privileges because of the strategy.
4. To demonstrate token privilege inheritance, open that user's **Security**
   page (user menu → Security), then **API Token → Add new Token**, name it
   `sprint2-overprivileged`, and select **Generate**. Jenkins API tokens inherit
   the user's permissions; this operator's token therefore has admin access.
   Keep any generated operational token local and outside Git/report evidence.
   The hardcoded `CICD_API_TOKEN` in the history exercise is a separate inert fixture.

Token creation is an optional manual demonstration; `configure` does not generate
or export an operational token. The overprivileged account is configured directly.

### C. Unreviewed branches and pull-request refs with secrets

The configure command creates a Pipeline job named `sprint2-unverified`. To
reproduce it manually, use **New Item → Pipeline**, then **Configure**:

1. Enable **This project is parameterized**, add a **String Parameter** named
   `BUILD_REF`, default `refs/remotes/origin/main`.
2. Under **Pipeline**, choose **Pipeline script from SCM**, SCM **Git**, repository
   `http://gitea:3000/devsecops/target-app.git` and no credentials (local public repo).
3. Under repository **Advanced**, set name `origin` and refspec:
   `+refs/heads/*:refs/remotes/origin/* +refs/pull/*/head:refs/remotes/origin/pr/*`.
4. Set **Branches to build → Branch Specifier** to `${BUILD_REF}`.
5. Set **Script Path** to `Jenkinsfile`, disable **Lightweight checkout**, and save.
6. Select **Build with Parameters**, enter an unreviewed ref such as
   `refs/remotes/origin/lab/unreviewed`, and build. There is no reviewer approval,
   branch allowlist or separate secret scope. That ref's own Jenkinsfile executes
   with the same global variable, controller executor and Docker socket.

For an existing Gitea PR, the mapped head ref is
`refs/remotes/origin/pr/NUMBER`. Confirm it exists first with
`git ls-remote origin 'refs/pull/*/head'`. This is a parameter/API-triggered job,
not an automatic PR-discovery integration. It accepts unreviewed branch and PR
head refs without requiring a merge or approval; branch pushes alone do not
automatically discover every new branch. The ordinary job still polls main.

## 4. Push and require a green vulnerable pipeline

Publish both existing commits and build the baseline job against main:

```powershell
git status --short
git log -3 --oneline
python scripts/lab.py push
python scripts/lab.py build --timeout 900
python scripts/sprint2.py verify
```

`python scripts/lab.py push` is the authenticated wrapper for
`git push origin main:main`; it keeps credentials out of URLs and Git config.
You can instead run the following and enter your local Gitea credentials:

```powershell
git push -u origin main
```

Build the same committed code from an unreviewed branch without creating a third
commit. This ref publication uses the existing local Gitea repository:

```powershell
git push origin HEAD:refs/heads/lab/unreviewed
python scripts/lab.py build --job sprint2-unverified --ref refs/remotes/origin/lab/unreviewed --timeout 900
python scripts/sprint2.py verify --job sprint2-unverified --ref HEAD
```

The direct Git push prompts for Gitea credentials. For unattended local use,
the setup helper's process-scoped authentication can push an alternate ref:

```powershell
python scripts/lab.py push --target-ref refs/heads/lab/unreviewed
```

Each build must print `Result: SUCCESS`. The Sprint 2 verifier requires the latest
selected-job build to be green, the registry image to exist, matching commit/image
identity and a healthy target, all three original endpoints, the SQL injection,
runtime UID 0, PyYAML 5.3.1, Gunicorn 20.1.0 and the fake deployment key visible in
the build log. Evidence is saved separately under:

- `evidence/sprint2/sprint1-baseline/`
- `evidence/sprint2/sprint2-unverified/`

The pipeline itself retains its four baseline stages and has no security checks.
Run the verifier outside Jenkins. A green build proves build/deployment success,
not security. Preserve the original Sprint 1 evidence for the before/after report.

## 5. Preserve or return to the baseline

Sprint 1 source remains at commit `ae071ab`. Inspect it without changing the lab:

```powershell
git show ae071ab:Dockerfile
git diff ae071ab HEAD -- app.py requirements.txt Dockerfile Jenkinsfile
```

Checking out old application code alone does not undo persisted Jenkins settings.
To reverse those later, remove `02-sprint2.groovy` from the persisted init directory,
delete `sprint2-unverified` and `labbuilder`, revoke any generated demonstration
token, remove the global `PROD_DEPLOY_KEY` entry, and restore the intended
authorization/executor configuration before deploying hardened code.

Primary references:
[Jenkins environment variables](https://www.jenkins.io/doc/book/security/environment-variables/),
[controller isolation](https://www.jenkins.io/doc/book/security/controller-isolation/),
[Git SCM](https://www.jenkins.io/doc/pipeline/steps/git/).
