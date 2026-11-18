param([string]$BaselineCommit = '75707ad47ca9c0b1387a1dc485ed0a632c297817')
$ErrorActionPreference = 'Stop'
$RepoRoot = Split-Path -Parent $PSScriptRoot
$ReportRoot = Join-Path $RepoRoot 'evidence\sprint3'
$Snapshot = Join-Path $ReportRoot 'source'
New-Item -ItemType Directory -Force -Path $ReportRoot,$Snapshot | Out-Null
$RuleEvidence = Join-Path $ReportRoot 'audit-rules'
New-Item -ItemType Directory -Force -Path $RuleEvidence | Out-Null
Copy-Item -LiteralPath (Join-Path $PSScriptRoot 'gitleaks-canaries.toml'),(Join-Path $PSScriptRoot 'semgrep-local.yml'),(Join-Path $PSScriptRoot 'Jenkinsfile.visibility') -Destination $RuleEvidence -Force
Set-Location -LiteralPath $RepoRoot

function Assert-Exit([int[]]$Allowed = @(0)) {
    if ($LASTEXITCODE -notin $Allowed) { throw "Command failed with exit code $LASTEXITCODE" }
}

# Download tool images, then record immutable references for this audit run.
$ToolTags = @('ghcr.io/gitleaks/gitleaks:latest','semgrep/semgrep:latest','aquasec/trivy:latest')
$ToolRefs = @()
foreach ($ToolTag in $ToolTags) {
    docker pull $ToolTag
    Assert-Exit
    $ToolRefs += (docker image inspect $ToolTag --format '{{index .RepoDigests 0}}')
    Assert-Exit
}
$GitleaksImage,$SemgrepImage,$TrivyImage = $ToolRefs
$ToolRefs | Set-Content -Encoding utf8 (Join-Path $ReportRoot 'scanner-images.txt')

git archive --format zip --output (Join-Path $ReportRoot 'source.zip') $BaselineCommit
Assert-Exit
Expand-Archive -LiteralPath (Join-Path $ReportRoot 'source.zip') -DestinationPath $Snapshot -Force
git rev-parse $BaselineCommit | Set-Content -Encoding utf8 (Join-Path $ReportRoot 'baseline-commit.txt')

function gitleaks {
    docker run --rm --network none --mount "type=bind,source=$RepoRoot,target=/repo,readonly" --mount "type=bind,source=$ReportRoot,target=/out" --mount "type=bind,source=$PSScriptRoot,target=/audit,readonly" $GitleaksImage @args
}
function semgrep {
    docker run --rm --network none --env SEMGREP_SEND_METRICS=off --env SEMGREP_ENABLE_VERSION_CHECK=0 --mount "type=bind,source=$Snapshot,target=/src,readonly" --mount "type=bind,source=$ReportRoot,target=/out" --mount "type=bind,source=$PSScriptRoot,target=/audit,readonly" --workdir /src $SemgrepImage semgrep @args
}
function trivy {
    docker run --rm --mount type=volume,source=devsecops-sprint3-trivy-cache,target=/cache --mount "type=bind,source=$ReportRoot,target=/out" --mount "type=bind,source=$Snapshot,target=/src,readonly" $TrivyImage @args
}

gitleaks version | Set-Content -Encoding utf8 (Join-Path $ReportRoot 'gitleaks-version.txt')
Assert-Exit
semgrep --version | Set-Content -Encoding utf8 (Join-Path $ReportRoot 'semgrep-version.txt')
Assert-Exit
trivy --version | Set-Content -Encoding utf8 (Join-Path $ReportRoot 'trivy-version.txt')
Assert-Exit

# Native CLI equivalents are the exact arguments below; paths are container paths.
# Exit 1 is the expected findings signal for Gitleaks/Semgrep, not a tool failure.
gitleaks detect --source /repo --log-opts='--all --full-history' --redact --report-format json --report-path /out/gitleaks-default-history.json
Assert-Exit @(0,1)
gitleaks detect --source /repo --log-opts='--all --full-history' --config /audit/gitleaks-canaries.toml --redact --report-format json --report-path /out/gitleaks-canary-history.json
Assert-Exit @(0,1)
gitleaks detect --no-git --source /out/source --config /audit/gitleaks-canaries.toml --redact --report-format json --report-path /out/gitleaks-canary-current.json
Assert-Exit @(0,1)
semgrep scan --config /audit/semgrep-local.yml --metrics off --disable-version-check --error --json --output /out/semgrep.json /src/app.py /src/Dockerfile
Assert-Exit @(0,1)

# Fetch the vulnerability DB. These requests download public scanner data only.
trivy image --cache-dir /cache --download-db-only
Assert-Exit
trivy --cache-dir /cache --version | Set-Content -Encoding utf8 (Join-Path $ReportRoot 'trivy-db-metadata.txt')
Assert-Exit
trivy fs --cache-dir /cache --skip-db-update --scanners vuln --severity 'HIGH,CRITICAL' --format json --output /out/trivy-dependencies.json /src/requirements.txt
Assert-Exit
trivy config --cache-dir /cache --format json --output /out/trivy-config.json /src
Assert-Exit

$TargetId = docker compose ps -q target
Assert-Exit
if (-not $TargetId) { throw 'The local lab target is not running.' }
$TargetImage = docker inspect $TargetId --format '{{.Config.Image}}'
Assert-Exit
$TargetImage | Set-Content -Encoding utf8 (Join-Path $ReportRoot 'target-image.txt')
docker image inspect $TargetImage --format '{{json .RepoDigests}}' | Set-Content -Encoding utf8 (Join-Path $ReportRoot 'target-digests.json')
Assert-Exit
docker image save --output (Join-Path $ReportRoot 'target-image.tar') $TargetImage
Assert-Exit
# Copy the archive through Docker's streaming API. Reading a large tar through
# a Windows bind mount is much slower than scanning the container-local copy.
$ImageScanner = docker create --network none --mount type=volume,source=devsecops-sprint3-trivy-cache,target=/cache --mount "type=bind,source=$ReportRoot,target=/out" $TrivyImage image --cache-dir /cache --skip-db-update --offline-scan --scanners vuln --severity 'HIGH,CRITICAL' --format json --output /out/trivy-image.json --input /tmp/target-image.tar
Assert-Exit
try {
    docker cp (Join-Path $ReportRoot 'target-image.tar') "${ImageScanner}:/tmp/target-image.tar"
    Assert-Exit
    docker start --attach $ImageScanner
    Assert-Exit
} finally {
    docker rm $ImageScanner | Out-Null
}
Write-Output "Reports saved in $ReportRoot. Findings are intentionally expected; inspect JSON for errors too."
