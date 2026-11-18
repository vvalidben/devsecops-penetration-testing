# Sprint 3 — defensive audit and configuration validation

Target: the isolated Gitea/Jenkins lab at `127.0.0.1`, Sprint 2 commit
`75707ad47ca9c0b1387a1dc485ed0a632c297817`. The commands below use PowerShell.
They audit source/history, inspect the existing runtime, and record dummy-variable
visibility. Scanner images and public vulnerability databases need a download;
the source, dummy values and reports stay local. No listener or external webhook
is involved.

Recorded on November 18, 2026: the fixture scan found 4 historical / 3 current
canaries; Semgrep found 2 issues; Trivy found the 3 expected manifest CVEs and
reported **270 CRITICAL and 3,730 HIGH package/CVE entries** in the deployed image
(2,131 unique vulnerability IDs). These totals describe this database snapshot,
not independently verified exploitability. Trivy marks Debian 11.5 as end of
support and warns that detection coverage can be incomplete. See
`evidence/sprint3/audit-summary.json` and the original JSON reports.

## Prepare and run the scans

```powershell
Set-Location 'C:\ethical hacking project'
$env:Path = "$env:LOCALAPPDATA\Programs\DockerDesktop\resources\bin;$env:Path"
New-Item -ItemType Directory -Force evidence/sprint3 | Out-Null
Start-Transcript -Path evidence/sprint3/audit-terminal.txt
Get-Date -Format o
git rev-parse HEAD
git log -3 --oneline
docker compose ps
powershell.exe -NoProfile -ExecutionPolicy Bypass -File audit/Invoke-Sprint3Scans.ps1
Stop-Transcript
```

`-ExecutionPolicy Bypass` applies to this one child process; it does not change
the machine's policy. The script resolves scanner tags to immutable image
digests, saves tool versions, exports the committed source without `.env` or
`.venv`, then runs the commands below. The root repository mount is read-only;
Gitleaks history mode reads Git patches. Semgrep uses local rules, metrics off,
and a container with networking disabled. Trivy reads a local image archive
instead of receiving the Docker socket.
For the image phase, it streams the tar into a temporary scanner container and
scans that local copy with networking disabled, then removes the scanner
container. This avoids slow large-file reads through a Windows bind mount.

## 1. Secrets hygiene — Gitleaks

These are native CLI equivalents, if `gitleaks` is installed. The script uses
the same flags inside Docker with the paths translated to container paths.

```powershell
# Standard rules: all reachable local Git history, including the deleted token.
gitleaks detect --source . --log-opts='--all --full-history' --redact --report-format json --report-path evidence/sprint3/gitleaks-default-history.json

# Deterministic fixture-only audit, separately from the standard scan.
gitleaks detect --source . --log-opts='--all --full-history' --config audit/gitleaks-canaries.toml --redact --report-format json --report-path evidence/sprint3/gitleaks-canary-history.json

# Current committed snapshot: prepared by the scan script, contains no .env.
gitleaks detect --no-git --source evidence/sprint3/source --config audit/gitleaks-canaries.toml --redact --report-format json --report-path evidence/sprint3/gitleaks-canary-current.json
```

`detect` is a deprecated but supported alias in the tool version documented by
[Gitleaks](https://github.com/gitleaks/gitleaks). Modern equivalents are
`gitleaks git` for history and `gitleaks dir` for files. If a future version
removes the alias, replace `detect --source .` with `git .`, or
`detect --no-git --source PATH` with `dir PATH`.

The public AWS example pair and low-entropy dummy strings may be suppressed by
stock rules. A zero-result standard scan does not prove these fixtures are absent.
The separate `gitleaks-canaries.toml` has four explicit fixture rules restricted
to `lab_secrets.py`; it is a canary test, not a replacement for general detection.

In the recorded run, Gitleaks 8.30.1 reported **4** history canaries and **3**
current-source canaries. The standard rules reported one generic-key match in
`tests/test_lab.py`, a dummy test fixture rather than one of the planted canaries.

Expected fixture results:

| Scope | Required result |
|---|---|
| Current source | AWS access key, AWS secret key, database password: 3 findings |
| History | The same three and the removed CI token: at least 4 findings |
| Deleted token | `lab-cicd-token`, file `lab_secrets.py`, introducing commit `271a576d7e878aa3177de8f41fef72df7cfcb0a9` |

Illustrative JSON excerpt; preserve the generated report as the actual evidence:

```json
[
  {
    "RuleID": "lab-cicd-token",
    "Description": "Dummy CI token removed from current source but retained in history",
    "StartLine": 7,
    "EndLine": 7,
    "File": "lab_secrets.py",
    "Secret": "REDACTED",
    "Commit": "271a576d7e878aa3177de8f41fef72df7cfcb0a9"
  }
]
```

Terminal wording and duplicate counts can vary; expect a warning reporting leaks
and process exit **1** when findings exist. Exit **0** means no findings; other
nonzero outcomes require checking the error message. Compare the two reports:

```powershell
Get-Content evidence/sprint3/gitleaks-canary-current.json -Raw | ConvertFrom-Json | Select-Object RuleID,File,StartLine,Commit
Get-Content evidence/sprint3/gitleaks-canary-history.json -Raw | ConvertFrom-Json | Select-Object RuleID,File,StartLine,Commit
git show 271a576:lab_secrets.py
git show 75707ad:lab_secrets.py
git log -p -S CICD_API_TOKEN -- lab_secrets.py
```

## 2. SAST, dependencies and image — Semgrep and Trivy

Native CLI equivalents:

```powershell
semgrep scan --config audit/semgrep-local.yml --metrics off --disable-version-check --error --json --output evidence/sprint3/semgrep.json app.py Dockerfile

trivy fs --scanners vuln --severity 'HIGH,CRITICAL' --format json --output evidence/sprint3/trivy-dependencies.json requirements.txt
trivy config --format json --output evidence/sprint3/trivy-config.json evidence/sprint3/source

$TargetId = docker compose ps -q target
$TargetImage = docker inspect $TargetId --format '{{.Config.Image}}'
docker image save --output evidence/sprint3/target-image.tar $TargetImage
trivy image --input evidence/sprint3/target-image.tar --scanners vuln --severity 'HIGH,CRITICAL' --format json --output evidence/sprint3/trivy-image.json
```

The local Semgrep rules match the intentionally interpolated SQL query and
`USER root`. They are narrowly targeted review rules; manually confirm the
request parameter flows to `database.execute(query)`. For a broader optional
review with a downloaded public ruleset:

```powershell
semgrep scan --config p/python --metrics off --disable-version-check --json --output evidence/sprint3/semgrep-python.json app.py
```

Expected findings and interpretation:

| Finding | Evidence | Remediation |
|---|---|---|
| SQL injection / CWE-89 | `app.py`: request `name` is interpolated into the SELECT query | Use `WHERE name = ?` and pass `(name,)` separately |
| Root runtime | Dockerfile `USER root`; runtime UID 0 | Restore a dedicated non-root user |
| PyYAML 5.3.1 | CVE-2020-14343; critical assessment, CVSS 9.8 in the cited vendor advisory | Upgrade to a currently maintained release; use safe parsing for untrusted YAML |
| Gunicorn 20.1.0 | CVE-2024-1135, affected before 22.0.0 | Upgrade to a currently maintained Gunicorn version |
| Gunicorn 20.1.0, additional finding | CVE-2024-6827, HIGH in this run | Review the current advisory and upgrade |
| Old full base image | `python:3.11.0-bullseye`; image report contains installed OS/library findings | Rebuild on a maintained, patched base and review the full inventory |

The app has no YAML input endpoint, so PyYAML is an installed-component finding,
not a demonstrated reachable YAML exploit. CVE severity, counts, additional CVEs
and fixed versions vary with the downloaded vulnerability DB. Keep HIGH as well
as CRITICAL; the scanner's current severity can differ from a vendor's score.
Do not invent critical OS findings if the report does not show them. These
commands do not use `--ignore-unfixed`.

Summarize the actual JSON reports:

```powershell
$Sast = Get-Content evidence/sprint3/semgrep.json -Raw | ConvertFrom-Json
$Sast.results | Select-Object check_id,path,@{n='Line';e={$_.start.line}},@{n='Message';e={$_.extra.message}}
$Deps = Get-Content evidence/sprint3/trivy-dependencies.json -Raw | ConvertFrom-Json
$Deps.Results.Vulnerabilities | Where-Object { $_ } | Select-Object VulnerabilityID,PkgName,InstalledVersion,FixedVersion,Severity
$Container = Get-Content evidence/sprint3/trivy-image.json -Raw | ConvertFrom-Json
$Container.Results.Vulnerabilities | Where-Object { $_.PkgName -match 'yaml|gunicorn' } | Select-Object VulnerabilityID,PkgName,InstalledVersion,FixedVersion,Severity
```

Semgrep `--error` exits 1 on findings. Trivy defaults to exit 0 even when findings
exist; inspect the JSON. To use an explicit finding exit status, add
`--exit-code 1`. A successful scanner process is not a clean security result.

## 3. CI/CD variable scope — local visibility only

Existing before-state evidence already shows the dummy key exposed by the
unreviewed-branch pipeline:

```powershell
Select-String -Path evidence/sprint2/sprint2-unverified/jenkins-console.txt -SimpleMatch 'PROD_DEPLOY_KEY=SPRINT2_FAKE_DEPLOY_KEY_NOT_A_PRIVATE_KEY'
Get-Content evidence/sprint2/sprint2-unverified/vulnerabilities.json
```

For a new validation without displaying any variable value, the complete
`audit/Jenkinsfile.visibility` checks only `present` and `matches_dummy`, records
the checked-out commit and UID, and archives `audit-visibility.txt` in Jenkins.
It makes no external request and performs no image build or deployment.

Run it from a dedicated audit branch:

```powershell
git switch -c audit/sprint3-visibility 75707ad
Copy-Item -LiteralPath audit/Jenkinsfile.visibility -Destination Jenkinsfile
git add Jenkinsfile
git commit -m 'Audit: record dummy-variable visibility without printing its value'
git push origin HEAD:refs/heads/audit/sprint3-visibility
python scripts/lab.py build --job sprint2-unverified --ref refs/remotes/origin/audit/sprint3-visibility --timeout 180
git switch main
```

The push prompts for local Gitea credentials. Use the existing
`sprint2-unverified` job; its parameter selects the Jenkinsfile from the audit
branch. In Jenkins, record **Build with Parameters → BUILD_REF**, the **Console
Output**, and the archived artifact. Expected output before remediation:

```text
commit=<the audit-branch commit>
PROD_DEPLOY_KEY_present=true
PROD_DEPLOY_KEY_matches_dummy=true
uid=0
```

An unreviewed ref seeing the global dummy variable proves missing branch scope.
After remediation, that untrusted-ref check should report `present=false` (or be
prevented from running in the privileged context). Do not use `env`, `printenv`,
or `set` to dump all variables: the controller also holds real lab authentication.
Global node properties are injected into builds; they are not necessarily in
the environment of an unrelated `docker exec` process.

This visibility-only build does not archive the deploy artifacts expected by
`scripts/sprint2.py verify`; use its own `audit-visibility.txt` artifact instead.
The current Sprint 2 target image can be audited independently.

## 4. Read-only runner and container-boundary diagnostics

Jenkins is the executor in this lightweight lab. Inspect only its selected
configuration fields, without dumping its credential-bearing environment:

```powershell
$RunnerId = docker compose ps -q jenkins
docker inspect $RunnerId --format 'User={{.Config.User}} Privileged={{.HostConfig.Privileged}} SecurityOpt={{json .HostConfig.SecurityOpt}} CapAdd={{json .HostConfig.CapAdd}}'
docker inspect $RunnerId --format '{{range .Mounts}}{{println .Destination .Type .RW}}{{end}}'
docker compose exec -T jenkins id
docker compose exec -T jenkins ls -l /var/run/docker.sock
docker compose exec -T jenkins grep Cap /proc/self/status
docker compose exec -T jenkins grep NoNewPrivs /proc/self/status
docker compose exec -T jenkins grep Seccomp /proc/self/status
docker compose exec -T jenkins sh -c 'command -v capsh || true'
# Run only if capsh exists; this lab currently has no capsh binary.
docker compose exec -T jenkins capsh --print
# Read-only request: confirms the mounted socket reaches the Docker API.
docker compose exec -T jenkins curl --silent --show-error --fail --unix-socket /var/run/docker.sock http://localhost/_ping
```

Observed on this lab:

```text
User=0:0 Privileged=false SecurityOpt=null CapAdd=null
/var/jenkins_home volume true
/var/run/docker.sock bind true
uid=0(root) gid=0(root) groups=0(root)
CapEff: 00000000a80425fb
NoNewPrivs: 0
Seccomp: 2
OK
```

Capability bitmasks and socket timestamps can differ. `capsh` being absent is
not a security finding; `/proc/self/status` is the no-install fallback.

`Privileged=false` is the actual finding here; do not report privileged mode
as enabled. Socket access lets build code issue daemon operations outside its
own container namespace, so it must be treated as control of that daemon's
host. On Docker Desktop, that is the Linux Docker engine/VM; this is not proof
of arbitrary access to the Windows host. Root inside a container alone also
does not prove escape. The read-only API ping proves API reachability, not an
exploited escape. No host mounts, new containers or daemon mutations are needed
for this configuration review.

Also document the loopback registry's unauthenticated metadata response:

```powershell
curl.exe --fail -i http://127.0.0.1:5500/v2/
curl.exe --fail http://127.0.0.1:5500/v2/devsecops/target-app/tags/list
```

Expected: HTTP 200 and `{}`, followed by the target repository's tag list.
This demonstrates anonymous registry reads; it does not by itself prove writes.

## 5. Before Remediation evidence checklist

Archive these files under `evidence/sprint3/`:

- `audit-terminal.txt`: time, command lines, tool output and exit status context.
- For the recorded run, `scans-terminal.txt` includes the first interrupted
  bind-mounted archive attempt; the successful retry is in
  `trivy-image-terminal.txt` and `trivy-image.json`. `audit-summary.json` records
  validated completion. The visibility Jenkinsfile was syntax-validated; a new
  visibility-branch build has not been executed.
- `baseline-commit.txt`, `scanner-images.txt`, the three scanner version files,
  plus Trivy DB metadata/version output: reproducibility and scan date.
- Both Gitleaks history reports and the canary-current report. Include the
  removed-token rule and introducing commit, with values redacted.
- Copies of the exact scanner rules and visibility Jenkinsfile in `audit-rules/`.
- `semgrep.json`: SQL interpolation and root-user findings. Keep errors/skipped
  file information as well as findings.
- `trivy-dependencies.json`, `trivy-config.json`, `trivy-image.json`,
  `target-image.txt` and `target-digests.json`. Preserve the CVE fields and DB
  timestamp rather than reporting a stale expected count.
- `compose-ps.txt`, `runner-config.txt`, `runner-mounts.txt`,
  `runner-diagnostics.txt`: loopback bindings, identity, socket and capabilities.
- `audit-visibility.txt`, selected Jenkins build URL/number, `BUILD_REF`, Git
  commit and console output. State whether this is newly run or saved Sprint 2
  evidence.
- Original successful Sprint 2 build/deployment evidence and, if included in
  the report, the SQL-filter test showing normal count 1 and injected count 3.

Capture these exact screenshots manually:

1. Gitleaks history summary plus the redacted deleted-token JSON entry/commit.
2. Semgrep SQL finding beside the interpolated query in `app.py`.
3. Trivy rows for PyYAML and Gunicorn, showing installed/fixed versions,
   severity and CVE IDs; image identifier and scan date visible.
4. Jenkins **Manage Jenkins → System → Global properties** showing the dummy
   variable's global scope. Keep real credentials out of the frame.
5. `sprint2-unverified` job **Configure** showing `${BUILD_REF}`, its unrestricted
   refspec and SCM Jenkinsfile path; the audit build parameters and boolean
   visibility output/artifact.
6. Jenkins **Manage Jenkins → Security**, the overly broad logged-in-user
   strategy, and **Nodes → Built-In Node** with its executor and `docker` label.
7. Terminal showing UID 0, `Privileged=false`, socket mount, capability output
   and the read-only Docker API `OK` result.
8. Successful before-state pipeline alongside the recorded findings. Caption:
   "Build success did not enforce security checks."

Finish by hashing the evidence files (exclude the manifest itself):

```powershell
Get-ChildItem evidence/sprint3 -File -Recurse | Where-Object { $_.Name -ne 'SHA256SUMS.csv' } | Get-FileHash -Algorithm SHA256 | Export-Csv -NoTypeInformation evidence/sprint3/SHA256SUMS.csv
```

The local image tar is large and optional for the written report; keep its
digest and JSON scan results even if the tar is archived separately. Screenshots
complement machine-readable evidence and do not replace it.

References:
[Gitleaks commands](https://github.com/gitleaks/gitleaks),
[Semgrep CLI](https://semgrep.dev/docs/cli-reference),
[Trivy image scanning](https://trivy.dev/docs/latest/target/container_image/),
[Jenkins controller isolation](https://www.jenkins.io/doc/book/security/controller-isolation/),
[Docker daemon security](https://docs.docker.com/engine/security/),
[PyYAML CVE-2020-14343](https://ubuntu.com/security/CVE-2020-14343),
[Gunicorn CVE-2024-1135](https://github.com/advisories/GHSA-w3h3-4rj7-4ph4).
