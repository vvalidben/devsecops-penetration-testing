# DevSecOps lab — Sprint 4 quality gates

The current application and infrastructure are hardened for the local quality-gate
exercise. Follow [SPRINT4.md](SPRINT4.md) for migration, Jenkins credentials and
branch permissions, the isolated TLS Docker-in-Docker setup, and positive/negative
pipeline verification. [SPRINT3.md](SPRINT3.md) preserves the before-state audit.
The older setup below documents Sprint 1/2; its commands are historical and are
superseded by Sprint 4 for the current checkout.

The earlier Sprint 2 version contains intentional vulnerabilities.
See [SPRINT2.md](SPRINT2.md) for the two-commit secret-history exercise, Jenkins
misconfiguration steps, exact startup/push/build commands and verification.
Sprint 1 is preserved in commit `ae071ab`; its original evidence remains in
`evidence/`. Sprint 2 verification writes under `evidence/sprint2/`.
The instructions below document the original Sprint 1 setup; the current target
now contains SQL injection, old dependencies and a root-running image. The
optional Sprint 2 Jenkins configuration also enables unreviewed-ref builds and
exposes a fake global deployment key. No scanning gates have been added.

This repository implements the lightweight Gitea + Jenkins option for the 5CIR
project **DevSecOps Penetration Testing: Advanced Audit of a CI/CD Infrastructure**.
It includes the complete Flask source, container images, persistent lab services,
automated CI setup, deployment and evidence collection.

This is an intentionally unhardened **local audit baseline**, not an
internet-facing production deployment. Jenkins can control the host Docker daemon
through its mounted socket and runs builds on its controller. The registry uses
unauthenticated HTTP, and the local Gitea repository is public within the lab.
All published ports bind to IPv4 loopback. Use only trusted code in this lab.
There are no SAST, SCA, secret scanning, image scanning, signing or DAST gates yet.

## Architecture and resources

```text
Host browser / Git / Python administration script
  | :3300                | :8180                  | :8500
  v                      v                       v
Gitea + SQLite ------> Jenkins ----------------> Flask + Gunicorn
  persistent /data       one docker executor      target service
                         | host Docker socket
                         v
                   Docker build / push / pull / Compose deploy
                         |
                         v
                   Registry :5500
                   persistent image storage
```

| Service | Host URL | Container DNS | Persistence | Memory cap |
|---|---|---|---|---|
| Gitea | http://localhost:3300 | `gitea:3000` | `gitea_data` | 512 MiB |
| Jenkins | http://localhost:8180 | `jenkins:8080` | `jenkins_home` | 1792 MiB |
| Registry | http://localhost:5500/v2/ | `registry:5000` | `registry_data` | 256 MiB |
| Target | http://localhost:8500 | `target:8000` | Stateless | 256 MiB |

Runtime caps total approximately 2.75 GiB. Builds, Docker Engine, filesystem cache,
and Docker Desktop consume additional memory. On an 8 GiB laptop, start with
4 GiB assigned to Docker/WSL and close heavy applications. The first Jenkins
image build needs internet access and may take several minutes. This is a sizing
estimate, not a measured resource guarantee.

The host Docker daemon performs registry network operations. Therefore image
references use `localhost:5500`, even when the Docker CLI runs inside Jenkins.
Jenkins itself reaches Git at `http://gitea:3000`, not its own localhost. There is
no Docker-in-Docker daemon and no exposed Docker TCP port.

## Exact file paths

Paths are relative to `C:\ethical hacking project` on Windows, or your clone root
on Linux/macOS.

```text
docker-compose.yml                 Gitea, Jenkins, registry, initial target
app.py                             complete Flask application
requirements.txt                   pinned runtime packages
Dockerfile                         Flask image using Gunicorn
Jenkinsfile                        checkout -> build -> push -> deploy
deploy/compose.yml                 CI deployment definition
jenkins/Dockerfile                 Jenkins LTS plus Docker CLI/Compose
jenkins/plugins.txt                explicitly versioned direct plugins
jenkins/init.groovy.d/01-bootstrap.groovy
                                   local account, executor, SCM pipeline job
scripts/lab.py                     setup, Git push, trigger, verification
tests/test_app.py                   optional local application verification
tests/test_lab.py                   setup and evidence-verification checks
.env.example                       variable names; no usable credentials
.gitignore                         excludes secrets and generated artifacts
.dockerignore                      sends only application files to the build
.gitattributes                     LF line endings, including on Windows
```

`scripts/lab.py init` creates the ignored `.env` file with two different 192-bit
random passwords. It preserves them when rerun. The generated `.env` also sets
`GITEA_PORT=3300`, `JENKINS_PORT=8180`, `REGISTRY_PORT=5500` and `TARGET_PORT=8500`
to avoid common development-port collisions. Change these before first startup if
needed; container-internal ports stay unchanged. Python administration uses only
the standard library; installing Flask on the host is optional.

## 1. Prerequisites

Install Git, Python 3.10 or newer, and a current Docker Desktop using **Linux
containers** and the WSL2 backend on Windows. On Linux, use Docker Engine and the
Compose plugin. Use a local Docker context and a current Engine (29 or newer is
recommended for the bundled Docker CLI). Do not point this lab at a remote daemon.
The user running these commands must have permission to use Docker.

Open PowerShell in this directory and run each command in order. The same Docker,
Git and Python commands work in Bash after changing to the corresponding path.
Use `python3` if your Unix installation does not provide `python`.

```powershell
Set-Location 'C:\ethical hacking project'
docker version
docker compose version
docker context show
docker info --format '{{.OSType}}'
git --version
python --version
```

`docker version` must show both Client and Server; the OS must be `linux`.
Compose must support `up --wait --wait-timeout` (Compose 2.24+ is sufficient).
The configured host ports 3300, 5500, 8500 and 8180 must be free. If `localhost` resolves to IPv6 first
and your HTTP client does not fall back, use `127.0.0.1` in manual browser/curl
checks; the services intentionally publish IPv4 loopback only.

## 2. Initialize and start all four services

```powershell
python scripts/lab.py init
docker compose config --quiet
docker compose up -d --build --wait --wait-timeout 600
docker compose ps
python scripts/lab.py bootstrap
```

The first target image is built locally and tagged
`localhost:5500/devsecops/target-app:bootstrap`. It has not yet been pushed.
This solves the initial startup dependency before the first CI build exists.
The successful CI pipeline replaces that target with its versioned registry image.

`bootstrap` creates the Gitea administrator `devsecops` and the empty public repo
`devsecops/target-app`, then checks that Jenkins has loaded its pipeline job.
Repeated bootstrap calls preserve the existing repository. Jenkins creates the
`labadmin` account, disables anonymous access, enables CSRF protection, configures
one executor labelled `docker`, and creates `sprint1-baseline` from SCM. No setup
wizard, runner registration, Docker plugin, webhook or manual job creation is needed.
The built-in Jenkins node is the execution agent for this resource-limited sprint.

Retrieve credentials locally when you want to sign in (do not include this output
in reports or screenshots):

```powershell
python scripts/lab.py credentials
```

Verify tools and the executor environment:

```powershell
docker compose exec -T jenkins docker version
docker compose exec -T jenkins docker compose version
docker compose exec -T jenkins git ls-remote http://gitea:3000/devsecops/target-app.git
```

An empty `ls-remote` output is expected before the first push, with exit code zero.
In Jenkins, **Manage Jenkins > Nodes > Built-In Node** shows one executor and the
`docker` label. This baseline deliberately grants that node Docker host privileges.

## 3. Commit and push the baseline to Gitea

These Git initialization commands assume a fresh directory. If this is already a
Git repository, retain its history and commit the sprint files on `main` instead.
Set your actual Git author name/email if desired; these values apply only here.

```powershell
git init -b main
git config user.name "5CIR Student"
git config user.email "student@example.test"
git add .
git status --short
git commit -m "Sprint 1: local CI/CD audit baseline"
git remote add origin http://localhost:3300/devsecops/target-app.git
python scripts/lab.py push
```

Before committing, `git status` should not include `.env`, `.venv` or `evidence`.
The `push` helper authenticates with a process-scoped environment header.
It does not put passwords in Git URLs, shell commands, or persistent Git config.
It pushes the current committed `main` branch; it does not stage or commit files.
You can instead run `git push -u origin main` and enter the Gitea credentials when
prompted. If `origin` already exists, inspect `git remote -v` before changing it.

## 4. Run the first pipeline and require a green result

```powershell
python scripts/lab.py build --timeout 900
python scripts/lab.py verify
```

The build helper requests a session-bound Jenkins CSRF crumb, starts the job,
follows its queue item and waits for that specific build to finish. It exits
nonzero if the build fails or times out. A green result prints `Result: SUCCESS`.
The pipeline has exactly four stages:

1. **Checkout** retrieves `main` from Gitea.
2. **Build** creates `localhost:5500/devsecops/target-app:b<build>-<12-char-commit>`.
3. **Push** uploads the image to the local registry.
4. **Deploy** pulls it and replaces the Compose `target` service, waiting until its
   Docker health check passes. The deployment uses the same project and service
   identity as the initial target, so it does not compete for port 8500.

The Docker health check is an availability check, not a security test. A failed
deployment turns the build red; this baseline does not implement automatic rollback.

`verify` requires the **latest** build to be successful, checks the registry tag,
checks all three HTTP endpoints, compares the returned version/commit with the
build artifacts, and compares the running container's image identity and health.
It writes ignored `evidence/baseline.json`, `evidence/jenkins-console.txt` and
`evidence/jenkins-plugins.json` for your report. Save a Jenkins stage-view screenshot
if your report requires one.
Do not describe the lab as verified until these commands pass on your machine.

Manual endpoint and registry checks:

```powershell
curl.exe --fail http://localhost:8500/
curl.exe --fail http://localhost:8500/api/status
curl.exe --fail http://localhost:8500/api/users
curl.exe --fail http://localhost:5500/v2/
curl.exe --fail http://localhost:5500/v2/devsecops/target-app/tags/list
docker compose ps
docker compose logs --tail=50 target
```

Use `curl` instead of `curl.exe` on Linux/macOS. Expected status fields are
`"status":"ok"`, `"version":"b1-..."`, and the full Git commit. `/api/users`
returns three fictional user records and `"count":3`. Registry `/v2/` returns `{}`.
Build URLs are available under http://localhost:8180/job/sprint1-baseline/.

## 5. Subsequent changes and restarting the lab

```powershell
git add app.py
git commit -m "Update target application"
python scripts/lab.py push
```

After the first build, Jenkins polls SCM approximately every two minutes. It
rebuilds when `main` changes. To trigger immediately, use `python scripts/lab.py build`.
Once that build finishes, use `python scripts/lab.py verify` again. Avoid manually
queuing another build while checking evidence for an automatically triggered one.

Stop/start without reverting the target to its bootstrap tag:

```powershell
docker compose stop
docker compose start
```

After `docker compose down`, recreate infrastructure and redeploy through Jenkins:

```powershell
docker compose up -d --wait --wait-timeout 600 gitea registry jenkins
python scripts/lab.py build
python scripts/lab.py verify
```

After the first deployment, running the original unrestricted `docker compose up`
again selects the bootstrap image for `target`. Use the commands above to retain
the CI deployment. Do not run `--remove-orphans` with `deploy/compose.yml`, because
that file intentionally defines only the target, while the project also contains
Gitea, Jenkins and the registry.

## Optional host-side application checks

These are developer checks; they are intentionally absent from the Sprint 1 pipeline.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

On Linux/macOS use `.venv/bin/python` for the last two commands. The image runs
Gunicorn on Linux; Gunicorn is not a native Windows server. Flask's development
server is only needed for optional host debugging:

```powershell
.\.venv\Scripts\python.exe -m flask --app app run --port 8500
```

Stop the Docker target first if using the same host port for debugging.

## Troubleshooting and persistence

| Symptom | Check / action |
|---|---|
| Docker command missing | Install/start Docker Desktop, select Linux containers, reopen terminal. |
| Jenkins is unhealthy | `docker compose logs --tail=150 jenkins`; first boot installs/loads plugins and needs time. |
| `docker: permission denied` | Confirm Jenkins has `user: "0:0"` and the socket mount in this baseline. |
| Unsupported Docker API | Update Docker Desktop/Engine; the bundled CLI is 29.10.0. |
| Git checkout fails | Confirm the repo is public, `main` is pushed, and the SCM URL uses `gitea:3000`. |
| Build remains queued | Check built-in node label `docker`, executor count 1, and existing running builds. |
| Registry push fails | Confirm registry health and the local Docker context; image prefix must be `localhost:5500`. |
| Registry returns HTTPS error | For this lab only, merge `"insecure-registries": ["localhost:5500"]` into Docker Engine JSON settings and restart Docker. Do not overwrite other settings. |
| Target unhealthy / port busy | `docker compose logs --tail=100 target`; free host port 8500 and rebuild. |
| Gitea account already exists but bootstrap fails | Keep the original `.env`; editing it does not rotate the persisted Gitea password. |
| Groovy initialization error | Inspect Jenkins logs; rebuild the Jenkins image and recreate Jenkins after fixing its initialization file. |

Docker normally recognizes loopback registries as insecure without extra daemon
configuration. The fallback above is only for installations that reject HTTP.
No host `/etc/hosts` edits are necessary. Docker Desktop Enhanced Container
Isolation or rootless socket configurations may block socket access; this lab
assumes a standard local rootful Linux Docker engine.

Named volumes survive `docker compose down`. Rebuilding the Jenkins image alone
does not overwrite initialization scripts already copied into `jenkins_home`;
Jenkins copies reference files on first initialization. For future sprint changes,
update the persisted config intentionally or use a fresh lab volume after backup.

To remove containers and their network while keeping data:

```powershell
docker compose down
```

Only for an intentional full reset, `docker compose down --volumes` also deletes
Gitea repositories, Jenkins jobs/builds and registry contents for this project.
Keep `.env` if you want to reuse the generated credentials on the next bootstrap.
Images/build cache remain unless separately removed.

## Versioning and reproducibility

Service/base-image tags and application dependencies are versioned explicitly.
Direct Jenkins plugins are pinned; their transitive dependencies are resolved by
the plugin installer at image-build time with `--latest=true`. This avoids forcing
old minimum dependencies but means a later rebuild is **not byte-for-byte locked**.
Debian packages and image tags can also change upstream. Preserve the built Jenkins
image and record image digests/plugin versions when establishing your audit baseline:

```powershell
docker image inspect devsecops-lab/jenkins:sprint1
python scripts/lab.py verify
docker image save -o evidence/jenkins-sprint1.tar devsecops-lab/jenkins:sprint1
```

The `evidence` directory is created by the successful verifier; create it first if
exporting before that point. The saved Jenkins image contains plugins and tools;
Jenkins runtime data and credentials live separately in `jenkins_home`.
Freeze image digests and the full plugin closure before claiming immutable builds.

Primary documentation: [Gitea Docker installation](https://docs.gitea.com/installation/install-with-docker/),
[Gitea administration CLI](https://docs.gitea.com/administration/command-line/),
[Jenkins Docker installation](https://www.jenkins.io/doc/book/installing/docker/),
[Docker Compose services](https://docs.docker.com/reference/compose-file/services/),
[Docker registry handling](https://docs.docker.com/reference/cli/dockerd/).

## Verification and local environment

All 12 application and setup-helper unit checks passed on Python 3.14, and
`pip check` found no dependency conflicts. Both Compose files passed static
validation with a checksum-verified standalone Docker Compose 2.40.3 binary.
The resolved configurations were checked for matching deployment identity,
loopback port bindings and absence of target bind mounts.

Docker Desktop was subsequently located in the per-user installation at
`%LOCALAPPDATA%\Programs\DockerDesktop\resources\bin`. This host runs
Docker Desktop 4.86.0, Linux Engine 29.7.2, and host Compose 5.3.1. Both custom
images built successfully. The bundled Jenkins Docker CLI is 29.10.0 with
Compose 5.7.1.

Run `python scripts/lab.py verify` to determine the live pipeline and deployment
status. A passing run writes `evidence/baseline.json`, the Jenkins console output
and the installed plugin versions. These artifacts record the actual build,
commit and deployed image instead of assuming a build number in this guide.
