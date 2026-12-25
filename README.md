# DevSecOps Penetration Testing

**Advanced audit of a CI/CD infrastructure**

This self-hosted lab builds a working Jenkins, Gitea and Docker delivery pipeline,
plants realistic weaknesses in it, audits them, then fixes them and checks that the
fixes hold.

**The main finding:** Jenkins would build any Git branch without review and hand it
the production deploy key. In the hardened version, a branch can no longer choose
its own pipeline or reach that key, and a commit containing a secret is blocked
before anything is built.

**Stack:** Jenkins · Gitea · Docker / rootless Docker-in-Docker · Python (Flask) ·
Gitleaks · Semgrep · Trivy

![Pipeline security page: before hardening, an unreviewed branch is deployed unchecked and the deploy key is printed in the log; after hardening, a commit with a fake secret is blocked and a clean commit passes every check](docs/screenshots/pipeline-security.png)

*The lab's own web app, showing the pipeline runs recorded on 18 November 2026.*

[2-minute demo video (French narration)](deliverables/sprint5/video/demo_120s.mp4) ·
[Full report (PDF, French)](deliverables/sprint5/main.pdf)

> Everything runs on localhost. The weaknesses were planted on purpose and every
> leaked "secret" is a fake value created for the exercise.

## Results

| | Before | After |
|---|---|---|
| Deploy key | Plain global variable, printed in a build log | Masked credential, available only to the release job |
| Pipeline definition | Taken from whichever branch is built | Owned by the administrator; the branch's copy is ignored |
| Jenkins | Runs as root with the host's Docker socket | Non-root, no host socket, builds on a separate agent |
| Image registry | HTTP, anonymous access | HTTPS, login required (anonymous request returns 401) |
| SQL injection test | Returns all 3 users instead of 1 | Returns 0 users |
| Planted secrets in current code | 3 | 0 |
| HIGH/CRITICAL image findings (Trivy) | 4,000 | 0 |
| Application container | Root, writable filesystem | UID 10001, read-only, all capabilities dropped |

Measured on 18 November 2026 at commits `75707ad` (before) and `3a56b44` (after).

**About the 4,000:** Trivy counts each package/CVE pair, so this is 2,131 distinct
CVEs. The fix also moved the image from an end-of-support Debian base to a minimal
Alpine one, which removed many packages altogether. Zero means no known HIGH or
CRITICAL finding on that date, not that the image has no vulnerabilities.

## The attack path

```mermaid
flowchart LR
    B["Unreviewed branch"] --> J["Jenkins controller<br/>runs as root"]
    K["Deploy key<br/>global variable"] --> J
    J --> L["Key printed<br/>in build log"]
    J --> S["Host Docker socket"]
    S --> H["Control of the<br/>host's Docker"]
```

1. **Any branch could be built.** The job accepted any Git reference and ran the
   `Jenkinsfile` found there, with no approval step.
2. **Every build received the deploy key.** It was a global variable, so the build of
   an unreviewed branch printed it in clear text.
3. **Builds could reach the host's Docker.** They ran as root on the Jenkins
   controller, with the host's Docker socket mounted.

**What was actually tested.** The branch in step 2 pointed to the same commit as
`main`, whose `Jenkinsfile` prints the fake key on purpose. The test therefore proves
that an unreviewed branch receives the key, but it did not use a separately written
malicious pipeline. For step 3, access to the Docker API was confirmed, and no
container escape was attempted.

## The hardened pipeline

```mermaid
flowchart LR
    C["Commit"] --> G["Gitleaks<br/>secrets"]
    G --> S["Semgrep<br/>code"]
    S --> D["Trivy<br/>dependencies"]
    D --> B["Build<br/>and test"]
    B --> T["Trivy<br/>image"]
    T --> R["Deploy by digest<br/>main only"]
```

Any failed step stops the pipeline. Two runs check this:

- **Commit containing a fake secret:** Gitleaks found it, and the scan, build and
  deployment stages were all skipped.
- **Clean code on `main`:** every check passed, and the deployed image was confirmed
  to be the one that was scanned.

![Jenkins output: Gitleaks finds one leak, later stages are skipped and the build fails](deliverables/sprint5/figures/07_build_negatif.png)

*Rendered from the archived Jenkins log, with French captions.*

### Main design decisions

| Decision | Reason |
|---|---|
| The administrator owns the pipeline definition | If a branch can edit its own pipeline, it can remove the checks or read the secrets. |
| Separate `checks` and `release` jobs | Untrusted branches can be tested by a job that has no release credentials. |
| No host Docker socket | Access to that socket is effectively root access to the host. |
| Deploy by digest instead of tag | A tag can be moved to another image after scanning; a digest cannot. |
| Scanner images pinned by digest | The security tools are part of the supply chain too. |

The weaknesses are mapped to the OWASP Top 10 CI/CD Security Risks in the
[before/after comparison](deliverables/sprint5/comparaison_avant_apres.md) (French).

## Known limitations

- The Docker-in-Docker container still runs in privileged mode. That is acceptable in
  a local lab; production should use dedicated, disposable build machines.
- Images are not signed, and no SBOM is generated.
- The planted secrets remain in Git history as audit evidence. Real secrets would have
  to be revoked, because deleting them from the code is not enough.
- Requiring pull request reviews in Gitea is scripted in
  [`gitea_branch_protection.py`](scripts/gitea_branch_protection.py), but is not part
  of the results above.
- The weaknesses were known in advance, so this shows how they are exploited, detected
  and fixed. It is not a blind penetration test.

## Try it

**Application and tests only** (Python 3.10+, no Docker):

```bash
git clone https://github.com/vvalidben/devsecops-penetration-testing.git
cd devsecops-penetration-testing
python -m venv .venv
source .venv/bin/activate      # Windows PowerShell: .\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m unittest discover -s tests
python -m flask --app app run --port 8500
```

Then open <http://localhost:8500>.

**Full lab** (Docker with Linux containers): there is no one-command install. The
hardened lab was built by migrating the vulnerable one, so the guides below follow
that order. Read the guides and audit scripts on `main`, and check out the commit listed
for each stage in a second working copy to get the matching lab code.

## Repository guide

| Stage | Guide | Lab code at this stage |
|---|---|---|
| 1. Build the CI/CD lab | [SPRINT1.md](SPRINT1.md) | `ae071ab` |
| 2. Plant the weaknesses | [SPRINT2.md](SPRINT2.md) | `75707ad` |
| 3. Audit them | [SPRINT3.md](SPRINT3.md) | `75707ad` |
| 4. Harden and verify | [SPRINT4.md](SPRINT4.md) | `main` |

| Path | Contents |
|---|---|
| [`Jenkinsfile`](Jenkinsfile) | The hardened pipeline |
| [`docker-compose.yml`](docker-compose.yml) | Gitea, Jenkins, registry, isolated Docker and build agent |
| [`jenkins/`](jenkins) | Controller and agent images, permissions and jobs |
| [`security/`](security) | Gitleaks and Semgrep rules used by the pipeline |
| [`audit/`](audit) | Scripts and rules used for the audit |
| [`scripts/`](scripts) | Lab setup, builds and verification |
| [`app.py`](app.py), [`tests/`](tests) | Target application and its tests |
| [`deliverables/sprint5/`](deliverables/sprint5) | Report, slides, video and figures (French) |

Raw scan reports are kept out of Git; the figures and report are generated from them.

## Context

Academic project for the Ethical Hacking & Pentesting module, EMSI (5CIR), 2026.
Only run the vulnerable version on an isolated machine you control.
