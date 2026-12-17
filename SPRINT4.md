# Sprint 4 — quality gates and container best practices

The application uses parameterized SQLite queries, bounded/normalized input,
current pinned runtime dependencies, and a multi-stage Alpine Python image.
The runtime is UID/GID 10001, with a read-only filesystem, all capabilities
dropped and a small temporary filesystem. Unused PyYAML and runtime package
installers have been removed. Dependencies were checked against PyPI on
November 18, 2026. The complete patched code is in `app.py`, `requirements.txt`
and `Dockerfile`.

## Architecture and trust boundaries

```text
Gitea -- read-only checkout --> non-root quality agent
                                  |
Jenkins controller (0 executors)   | TLS client certificate
  administrator-owned pipeline    v
                           rootless Docker-in-Docker
                             | scanner containers
                             | scanned image -> authenticated TLS registry
                             | protected-main deployment by image digest
                             v
                          target (UID 10001, read-only)
```

The registry CA is installed in the rootless daemon's own XDG certificate directory, so TLS validation remains enabled.

No host `/var/run/docker.sock` is mounted into any lab service. The controller
and agent both run as UID 1000. The agent's Docker CLI controls the separate
DinD daemon over TLS, not Docker Desktop's host daemon. Published application,
Jenkins, Gitea and registry ports bind to host `127.0.0.1`.

The official rootless-DinD image still requires `privileged: true` on its outer
container to disable seccomp/AppArmor/mount restrictions. This is a local-lab
tradeoff, not a claim of production-grade tenant isolation. A production rollout
should use dedicated disposable worker VMs or a properly isolated build service.
The `checks` job runs the administrator-owned pipeline; branch-provided
Jenkinsfiles are never executed. It has no release-folder credentials and its
deployment stage is disabled. Do not grant contributors Job/Configure or access
to arbitrary pipelines on the release agent.

## Migrate the existing Sprint 1/2 lab

Run each command in PowerShell from the project root. Do not run the old Sprint 1
bootstrap/build verifier after migrating; the target now runs inside DinD.

```powershell
Set-Location 'C:\ethical hacking project'
$env:Path = "$env:LOCALAPPDATA\Programs\DockerDesktop\resources\bin;$env:Path"
docker build -t devsecops-lab/jenkins:sprint4 ./jenkins
docker build -t devsecops-lab/agent:sprint4 -f jenkins/agent.Dockerfile .
python scripts/sprint4.py init
docker compose config --quiet
python scripts/sprint4.py migrate
docker compose up -d --wait --wait-timeout 300 gitea registry jenkins docker
python scripts/sprint4.py configure
docker compose exec -T agent docker version
```

`init` creates ignored `.secrets/` files and the registry certificate/htpasswd,
without printing their values. `migrate` backs up the old initialization hooks,
disables the old jobs, fixes ownership of the project's persisted data for the
non-root services, and stops/retains the old target container. It removes the
Sprint 2 boot hook so restarts cannot reintroduce the fake global secret.
`configure` sets permissions/credentials, validates the Jenkinsfile, rotates the
agent connection identity and connects the dedicated agent. It is idempotent.
The old target intentionally appears as a stopped Compose orphan; do not use
`--remove-orphans` if retaining it for the report.

When changing the administrator-owned pipeline later, review the local change,
rebuild the agent if its policy/deployment files changed, then rerun
`python scripts/sprint4.py configure`. Changing a Jenkinsfile in a remote feature
branch does not change the trusted job definition. The release job polls main
approximately every two minutes after its first checkout; the checks job is
triggered explicitly.

## Jenkins Secret Text and branch permissions

Sign in as `labadmin` at `http://localhost:8180`; the original local admin
password is preserved. The setup creates these folder-scoped credentials:

| Folder | ID | Kind | Purpose |
|---|---|---|---|
| release | `prod-deploy-key` | Secret text | Demonstrates a release-only masked binding |
| release | `registry-writer` | Username with password | Dedicated local application registry |

To create or replace the Secret Text manually:

1. Open **release → Credentials → Stores scoped to release → (global) → Add Credentials**.
2. Set **Kind: Secret text**, **Scope: Global**, **ID: prod-deploy-key**.
3. Enter the new value in **Secret** and save. Here “Global” means this folder
   and its descendants; do not put it in the controller's global credential store.
4. Bind it only in the release stage with `withCredentials([string(credentialsId:
   'prod-deploy-key', variable: 'PROD_DEPLOY_KEY')])`. Use single-quoted Groovy
   shell scripts and `set +x`; never interpolate the value in Groovy or print it.
5. Remove `PROD_DEPLOY_KEY` from **Manage Jenkins → System → Global properties →
   Environment variables**. The setup already removes it.

The boot hook creates missing credentials only; later rotations made in the
Jenkins UI persist across restarts and reconfiguration.

Jenkins masks credential bindings in console logs. It has no GitLab-style
“protected variable” checkbox: the folder/job permissions and trusted pipeline
definition enforce that protection. Masking cannot stop a malicious authorized
pipeline from reading a credential. In this lab, actual deployment uses DinD's
TLS client identity and the registry credential; `PROD_DEPLOY_KEY` demonstrates
scope/masking and is not sent to the application.

The old AWS/database/API canaries were never active credentials. Their current
source file is deleted and they remain solely as historical audit fixtures.
The globally exposed fake deployment value is replaced by a new random local
credential, and the overprivileged `labbuilder` account is deleted with its user
token records. If replacing these with real credentials, revoke the old values
at their issuer; deletion from Git is not revocation. Keep history reports as
before-state evidence and never introduce real credentials into Git.

Under **Manage Jenkins → Security**, use **Project-based Matrix Authorization**:

- `labadmin`: administrator.
- `labdeveloper`: Overall/Read, Job/Read and View/Read only globally.
- `checks/sprint4-checks`: additionally grant `labdeveloper` Job/Build and Job/Cancel.
- `release/sprint4-main`: no developer build/configure permission. The trusted
  pipeline rejects any `SOURCE_REF` except `main` and requires the release job
  identity before credentials/deployment are used.

The controller has **0 executors**. **Nodes → quality-agent-v4** has one executor,
label `quality` and exclusive mode. Production should also separate untrusted
build workers from release workers; do not expose this agent to arbitrary jobs.

For repository protection, open **Gitea → devsecops/target-app → Settings →
Branches → Add branch protection rule**, pattern `main`. Disable direct/force
pushes, require a reviewed pull request and at least one independent approval,
dismiss stale approvals, and protect changes to Jenkinsfile/security/deployment
files with code-owner review. Configure these after the initial migration push;
subsequent changes must use PRs. An independent reviewer account is needed to
approve another author's PR. Do not invent a “required status” context: enable
one only after configuring CI status reporting to Gitea. This lab currently uses
Jenkins job results and a protected release job, not a Gitea status integration.
These repository UI rules can also be applied through the Gitea API with the
helper script instead of the UI:

```powershell
python scripts/gitea_branch_protection.py apply
python scripts/gitea_branch_protection.py verify
```

`apply` creates or updates the `main` rule (block direct push, require one
approval, dismiss stale approvals, block outdated branches, mark
Jenkinsfile/security/deploy/Dockerfile/requirements.txt as protected) and is
idempotent; `verify` exits non-zero until that state holds. Code-owner review of
the protected files still needs a `.gitea/CODEOWNERS` file and an independent
approver account, which remain manual because the owner login is lab-specific.
The migration script itself does not alter Gitea branch protection settings.

Use separate service accounts/tokens with only the permissions needed by the
integration. CI checks clone this local public repository without an admin
token. The registry account controls only this dedicated lab registry; htpasswd
does not provide per-repository ACLs, so use a token-auth registry with repository
scopes before sharing the registry with unrelated applications.

## Blocking pipeline

The complete declarative `Jenkinsfile` is installed as the administrator-owned
definition for two jobs: `release/sprint4-main` and `checks/sprint4-checks`.
It checks out the selected branch but ignores that branch's Jenkinsfile.

1. **Secret detection:** Gitleaks `detect --no-git --redact --exit-code 1` scans
   a clean archive of tracked current source, including dotfiles. The stock
   rules are extended by a deterministic negative-test canary rule. Any finding
   blocks the pipeline. Historical scans remain the separate Sprint 3 audit;
   retired fixture history does not silently become a broad secret allowlist.
2. **SAST:** Semgrep `--config p/python --config /rules/semgrep.yml --error --strict
   --severity ERROR --metrics off`. Public Python rules plus local SQL-taint, unsafe-shell,
   eval/debug and root-user rules run on application/Dockerfile code. ERROR is
   Semgrep's high-severity level. Tool/configuration errors also fail the build.
   The public ruleset requires access to the Semgrep registry; code is analyzed locally. An explicit ruleset supports metrics being disabled, unlike auto.
3. **Build and vulnerability gates:** Trivy scans `requirements.txt`, the image
   is built, and Trivy scans its archive using `--exit-code 1 --severity
   HIGH,CRITICAL --scanners vuln`. No `--ignore-unfixed`, `|| true`, catchError or
   warning-only result is used. Runtime pip is removed because its bundled
   libraries otherwise introduce findings despite not being used by the app.
4. **Controlled deployment:** only the release/main job binds release
   credentials, authenticates to the TLS registry, pushes the image and deploys
   the scanned image by registry digest. It waits for the target health check.
   A failed earlier stage skips this stage automatically.

Scanner images are pinned to digests. JSON reports are archived even on failure
and Gitleaks values are redacted. Update tool pins/dependencies and rebuild when
the vulnerability database reports new issues; do not suppress the gate to get
a green build. Package pins and digests improve reproducibility, while Alpine
package upgrades and vulnerability DB updates intentionally track security fixes.

## Commit, push and verify a green release

These commands preserve the existing Sprint 1/2 history. Review the staged files
and confirm `.env`, `.secrets/` and `evidence/` are absent before committing.

```powershell
git status --short
git add app.py requirements.txt Dockerfile .dockerignore Jenkinsfile docker-compose.yml deploy jenkins security scripts/sprint4.py scripts/lab.py tests README.md SPRINT3.md SPRINT4.md audit
git add -u
git diff --cached --check
git diff --cached --stat
git commit -m "Sprint 4: harden application and enforce blocking quality gates"
python scripts/lab.py push
python scripts/sprint4.py build --timeout 1800
python scripts/sprint4.py verify
```

`python scripts/lab.py push` is the credential-safe local wrapper for
`git push origin main:main`. Alternatively, run `git push -u origin main` and
enter local Gitea credentials when prompted. After enabling main protection,
push a feature branch and merge an approved PR instead of directly pushing main.

Expected successful console markers:

```text
PASS: secret detection
PASS: SAST
PASS: dependency and image vulnerability gates
PASS: scanned digest deployed healthy
Finished: SUCCESS
```

The verifier checks all JSON reports for findings/errors, deployed commit/digest,
health, runtime UID 10001, read-only filesystem, dropped capabilities, the SQL
injection regression, authenticated TLS registry access and absence of host
sockets on Jenkins/agent. Reports are saved under `evidence/sprint4/positive/`.
Open `http://localhost:8180/job/release/job/sprint4-main/` for the build and
`http://localhost:8500/api/status` for the deployed version/commit.

## Negative gate test, without contaminating main

Use a separate worktree based on the clean main commit. Only the canary file is
committed. This is a synthetic scanner fixture and never an operational key.
The configured lab already contains `quality/negative`; to repeat that test,
run only the final two commands below. Use a new branch/worktree name when
creating another independent test fixture.

```powershell
git worktree add -b quality/negative .validation/s4-negative main
Push-Location .validation/s4-negative
python -c "from pathlib import Path; import secrets; Path('sprint4-negative.txt').write_text('lab_canary_' + secrets.token_hex(20))"
git add sprint4-negative.txt
git commit -m "Test: verify the secret gate blocks deployment"
git push origin HEAD:refs/heads/quality/negative
Pop-Location
python scripts/sprint4.py build --checks --ref quality/negative --timeout 600
python scripts/sprint4.py verify --checks --expect FAILURE
```

The Git push prompts for local Gitea credentials. The negative `build` command
must exit nonzero. The next command confirms that it failed specifically on the
canary rule, rather than a network or infrastructure error. Expected console:

```text
leaks found: 1
script returned exit code 1
Stage "2 - SAST" skipped due to earlier failure(s)
Stage "3 - Build and vulnerability gates" skipped due to earlier failure(s)
Stage "4 - Controlled deployment" skipped due to earlier failure(s)
Finished: FAILURE
```

The release deployment remains unchanged. Rerun the release build/verify commands
against clean main for the positive test. The canary exists only on its test
branch; no history rewriting, force push or secret-scanner bypass is needed.
Negative evidence is saved separately under `evidence/sprint4/negative/`.

## Routine operation and limits

Stop/start the outer services with `docker compose stop` / `docker compose start`.
The nested daemon's image/container data persist in `dind_data`. The old host
target remains stopped; starting it would compete with the DinD port mapping.
Never use `down --volumes` unless deliberately deleting the lab's persisted data.

Keep `.secrets/`, the Jenkins home volume, registry TLS private key and Docker
client certificates private. For production, replace the self-signed registry
certificate with managed PKI, add TLS to the Jenkins/Gitea frontends, configure
backups/credential rotation, require reviewed changes and CI commit statuses,
and use dedicated isolated workers. A green scan is a point-in-time quality
result, not a guarantee that the application or infrastructure is vulnerability-free.

Primary references:
[Jenkins credential binding](https://www.jenkins.io/doc/pipeline/steps/credentials-binding/),
[Jenkins controller isolation](https://www.jenkins.io/doc/book/security/controller-isolation/),
[rootless DinD requirements](https://docs.docker.com/engine/security/rootless/tips/),
[Semgrep CLI](https://semgrep.dev/docs/cli-reference),
[Trivy image scanning](https://trivy.dev/docs/latest/target/container_image/).
