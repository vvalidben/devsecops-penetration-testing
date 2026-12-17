"""Rend les captures du rapport à partir des preuves archivées du dépôt.

Chaque image est une vue de type terminal générée à partir d'un fichier de preuve
réel (journal Jenkins, rapport JSON, diagnostic). Aucune valeur n'est inventée :
le chemin de la preuve source est inscrit dans le pied de chaque image.

Usage, depuis la racine du dépôt :
    python deliverables/sprint5/figures/render_figures.py
"""
from __future__ import annotations

import csv
import json
import subprocess
from collections import Counter
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[3]
PKG = ROOT / "deliverables" / "sprint5"
OUT = PKG / "figures"
EV = PKG / "evidence"
FONTS = Path("C:/Windows/Fonts")

BG = (24, 28, 36)
BAR = (40, 46, 58)
FG = (214, 220, 228)
DIM = (128, 140, 156)
GREEN = (110, 201, 128)
RED = (240, 110, 110)
YELLOW = (236, 196, 94)
CYAN = (102, 196, 224)
WHITE = (250, 250, 250)
FOOT = (15, 118, 110)

WIDTH = 1800
PAD = 36
SIZE = 25
LINE = 35


def font(name: str, size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(str(FONTS / name), size)


MONO = font("consola.ttf", SIZE)
MONO_B = font("consolab.ttf", SIZE)
UI = font("segoeui.ttf", 24)
UI_B = font("segoeuib.ttf", 24)


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8-sig")


def clip(text: str, limit: int = 112) -> str:
    return text if len(text) <= limit else text[: limit - 1] + "…"


def render(name: str, title: str, lines: list[tuple[str, tuple[int, int, int]] | str], source: str) -> Path:
    """Dessine une fenêtre de terminal ; chaque ligne est (texte, couleur) ou texte."""
    norm = [(l, FG) if isinstance(l, str) else l for l in lines]
    height = 64 + PAD + LINE * len(norm) + PAD + 56
    img = Image.new("RGB", (WIDTH, height), BG)
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, WIDTH, 64], fill=BAR)
    for i, c in enumerate([(237, 106, 94), (245, 191, 79), (98, 197, 84)]):
        d.ellipse([24 + i * 34, 22, 44 + i * 34, 42], fill=c)
    d.text((140, 18), title, font=UI_B, fill=WHITE)
    y = 64 + PAD
    for text, color in norm:
        bold = color in (GREEN, RED, YELLOW, WHITE)
        d.text((PAD, y), clip(text), font=MONO_B if bold else MONO, fill=color)
        y += LINE
    d.rectangle([0, height - 56, WIDTH, height], fill=FOOT)
    d.text((PAD, height - 44), f"Rendu de la preuve archivée : {source} — mesures du 18 novembre 2026",
           font=UI, fill=WHITE)
    path = OUT / name
    img.save(path, optimize=True)
    return path


def git_show(spec: str) -> list[str]:
    return subprocess.run(["git", "show", spec], cwd=ROOT, capture_output=True, text=True,
                          encoding="utf-8", check=True).stdout.splitlines()


def console_excerpt(path: Path, keep) -> list[str]:
    return [l.rstrip() for l in read(path).splitlines() if keep(l)]


def strip_ansi(text: str) -> str:
    import re
    return re.sub(r"\x1b\[[0-9;]*m|\[[0-9;]*m", "", text)


def fig01() -> Path:
    rows = read(ROOT / "evidence/sprint3/compose-ps.txt").splitlines()
    lines: list = [("PS> docker compose ps", CYAN), ("# colonnes réduites à SERVICE, IMAGE, STATUS et PORTS", DIM), ""]
    lines.append((f"{'SERVICE':<10}{'IMAGE':<54}{'STATUS':<26}PORTS", DIM))
    for row in rows[1:]:
        parts = row.split()
        if len(parts) < 4:
            continue
        name, image = parts[0], parts[1]
        service = name.replace("devsecops-lab-", "").rsplit("-", 1)[0]
        status = "Up (healthy)" if "healthy" in row else "Up"
        ports = parts[-1].replace("/tcp", "")
        lines.append((f"{service:<10}{image:<54}{status:<26}{ports}", FG))
    lines += ["", ("# État avant (Sprint 2, commit 75707ad) : quatre services, ports publiés sur 127.0.0.1 uniquement.", DIM),
              ("# Cible : localhost:5500/devsecops/target-app:b1-75707ad47ca9 (image vulnérable déployée par la CI).", DIM)]
    return render("01_architecture_compose.png", "Architecture du laboratoire — services Docker Compose (état avant)", lines,
                  "evidence/sprint3/compose-ps.txt")


def fig02() -> Path:
    hist = json.loads(read(EV / "gitleaks-canary-history.json"))
    cur = json.loads(read(EV / "gitleaks-canary-current.json"))
    lines: list = [("$ gitleaks detect --source . --log-opts='--all --full-history' \\", CYAN),
                   ("    --config audit/gitleaks-canaries.toml --redact --report-format json", CYAN), "",
                   (f"{'RuleID':<26}{'File:Line':<22}{'Commit':<12}{'Secret':<12}Date", DIM)]
    for f in hist:
        color = RED if f["RuleID"] == "lab-cicd-token" else YELLOW
        lines.append((f"{f['RuleID']:<26}{f['File'] + ':' + str(f['StartLine']):<22}{f['Commit'][:7]:<12}"
                      f"{f['Secret']:<12}{f['Date']}", color))
    lines += ["", (f"Historique : {len(hist)} canaris   |   Code courant (commit 75707ad) : {len(cur)} canaris", WHITE),
              ("# lab-cicd-token : supprimé du code au commit 75707ad, toujours présent dans le commit 271a576.", DIM),
              ("# Valeurs factices, masquées (--redact). Supprimer un fichier ne retire pas un secret de l'historique.", DIM)]
    return render("02_gitleaks_historique.png", "Gitleaks — secrets factices retrouvés dans l'historique Git", lines,
                  "deliverables/sprint5/evidence/gitleaks-canary-history.json")


def fig03() -> Path:
    sast = json.loads(read(EV / "semgrep-before.json"))
    vuln = json.loads(read(ROOT / "evidence/sprint2/sprint1-baseline/vulnerabilities.json"))
    app = git_show("75707ad:app.py")
    dock = git_show("75707ad:Dockerfile")
    lines: list = [("$ semgrep scan --config audit/semgrep-local.yml --metrics off app.py Dockerfile", CYAN),
                   ("# équivalent natif ; exécuté dans Docker, réseau coupé, par audit/Invoke-Sprint3Scans.ps1", DIM), ""]
    for r in sast["results"]:
        sev = r["extra"]["severity"]
        lines.append((f"[{sev}] {r['check_id']}  {r['path'].replace('/src/', '')}:{r['start']['line']}",
                      RED if sev == "ERROR" else YELLOW))
    lines += ["", ("app.py (commit 75707ad)", DIM)]
    for n in range(48, 52):
        lines.append((f"{n:>4} | {app[n - 1]}", RED if n == 51 else FG))
    lines += [("Dockerfile (commit 75707ad)", DIM), (f"{22:>4} | {dock[21]}", YELLOW), "",
              ("Test contrôlé sur trois utilisateurs fictifs :", WHITE),
              (f"  GET /api/users?name=Alice           -> {vuln['sql_normal_count']} utilisateur", FG),
              (f"  GET /api/users?name=' OR 1=1 --     -> {vuln['sql_injected_count']} utilisateurs (injection SQL, CWE-89)", RED)]
    return render("03_semgrep_avant.png", "Semgrep — interpolation SQL et conteneur root (état avant)", lines,
                  "sprint5/evidence/semgrep-before.json, sprint2/sprint1-baseline/vulnerabilities.json")


def fig04() -> Path:
    with open(EV / "trivy-image-before.csv", encoding="utf-8-sig", newline="") as h:
        rows = list(csv.DictReader(h))
    sev = Counter(r["Severity"] for r in rows)
    unique = len({r["VulnerabilityID"] for r in rows})
    target = rows[0]["Target"]
    with open(EV / "trivy-dependencies-before.csv", encoding="utf-8-sig", newline="") as h:
        deps = list(csv.DictReader(h))
    lines: list = [("$ trivy image --input target-image.tar --severity HIGH,CRITICAL --scanners vuln", CYAN),
                   ("# équivalent natif ; exécuté dans Docker par audit/Invoke-Sprint3Scans.ps1", DIM), "",
                   (f"Cible : {target}    Trivy 0.76.2, base mise à jour le 2026-11-18 13:03 UTC", DIM), "",
                   (f"CRITICAL : {sev['CRITICAL']:>5}", RED), (f"HIGH     : {sev['HIGH']:>5}", YELLOW),
                   (f"TOTAL    : {len(rows):>5} occurrences paquet/CVE   ->   {unique} identifiants CVE distincts", WHITE), "",
                   ("Manifeste requirements.txt :", DIM)]
    for r in deps:
        lines.append((f"  {r['Severity']:<9}{r['PkgName']:<11}{r['InstalledVersion']:<10}{r['VulnerabilityID']:<18}"
                      f"corrigé en {r['FixedVersion'] or '-'}", RED if r["Severity"] == "CRITICAL" else YELLOW))
    lines += ["", ("Exemples d'occurrences dans l'image (Debian 11.5, fin de support) :", DIM)]
    crit = [r for r in rows if r["Severity"] == "CRITICAL"][:5]
    for r in crit:
        lines.append((f"  {r['Severity']:<9}{r['PkgName']:<16}{r['InstalledVersion']:<26}{r['VulnerabilityID']}", FG))
    return render("04_trivy_avant.png", "Trivy — image de l'application avant remédiation", lines,
                  "deliverables/sprint5/evidence/trivy-image-before.csv, trivy-dependencies-before.csv")


def fig05() -> Path:
    perms = json.loads(read(EV / "sprint4-permissions.json"))
    pos = read(EV / "positive-jenkins-console.txt").splitlines()
    mask = [l for l in pos if "Masking supported pattern" in l or "withCredentials" in l]
    lines: list = [("# Matrice de permissions Jenkins vérifiée après remédiation (Sprint 4)", DIM), ""]
    for k, v in perms.items():
        good = {"controller_executors": 0, "developer_can_release": False, "developer_can_configure": False,
                "checks_can_resolve_release_secret": False, "global_deploy_key_present": False,
                "legacy_builder_exists": False, "developer_can_check": True,
                "strategy": "ProjectMatrixAuthorizationStrategy"}.get(k) == v
        lines.append((f"  {k:<36}: {json.dumps(v)}", GREEN if good else RED))
    lines += ["", ("Credentials du dossier « release » (créés par 01-bootstrap.groovy, valeurs jamais affichées) :", DIM),
              ("  prod-deploy-key   Secret text                 lié uniquement à l'étape 4 - Controlled deployment", FG),
              ("  registry-writer   Username with password      registre TLS du laboratoire", FG), "",
              ("Journal du build release/sprint4-main n° 5 :", DIM)]
    lines += [(f"  {l.strip()}", CYAN) for l in mask[:3]]
    return render("05_jenkins_credentials.png", "Jenkins — permissions et credentials après durcissement", lines,
                  "deliverables/sprint5/evidence/sprint4-permissions.json, positive-jenkins-console.txt")


def fig06() -> Path:
    rt = [l for l in read(EV / "runtime-after.txt").splitlines() if l.strip()]
    pos = json.loads(read(EV / "positive-verification.json"))
    lines: list = [("# Identité et privilèges du processus applicatif (diagnostic en lecture seule)", DIM)]
    lines += [(f"{l.replace(chr(9), '  ')}", GREEN) for l in rt]
    lines += ["", ("# Synthèse du vérificateur positif (scripts/sprint4.py, build release n° 5)", DIM)]
    for k in ("image", "uid", "read_only", "cap_drop", "jenkins_and_agent_host_socket"):
        lines.append((f"  {k:<32}: {json.dumps(pos[k])}", GREEN if k != "image" else FG))
    lines += ["", ("# Avant : uid=0(root), CapEff 00000000a80425fb, NoNewPrivs 0, socket Docker hôte monté.", DIM)]
    return render("06_isolation_apres.png", "Conteneur applicatif final — non-root, lecture seule, sans capacités", lines,
                  "deliverables/sprint5/evidence/runtime-after.txt, positive-verification.json")


def fig07() -> Path:
    keys = ("Started by", "Running on", "Checking out Revision", "Commit message", "(1 - Secret detection)",
            "leaks found", "scanned", "skipped due to", "ERROR:", "Finished:")
    raw = console_excerpt(EV / "negative-jenkins-console.txt", lambda l: any(k in l for k in keys))
    lines: list = [("# checks/sprint4-checks — build n° 1 — branche quality/negative (canari synthétique)", DIM), ""]
    for l in raw:
        l = strip_ansi(l).strip()
        color = RED if ("leaks found" in l or "FAILURE" in l or "ERROR" in l) else (YELLOW if "skipped" in l else FG)
        lines.append((l, color))
    lines += ["", ("Résultat attendu : le premier gate bloque, aucune image n'est construite ni déployée.", WHITE)]
    return render("07_build_negatif.png", "Jenkins — cas négatif : le gate Gitleaks bloque le pipeline", lines,
                  "deliverables/sprint5/evidence/negative-jenkins-console.txt")


def fig08() -> Path:
    keys = ("Started by", "Running on", "Checking out Revision", "PASS:", "digest: sha256", "Masking supported",
            "Finished:")
    raw = console_excerpt(EV / "positive-jenkins-console.txt", lambda l: any(k in l for k in keys) and not l.startswith("+ echo"))
    stages = [l.strip() for l in read(EV / "positive-jenkins-console.txt").splitlines() if l.startswith("[Pipeline] { (")]
    lines: list = [("# release/sprint4-main — build n° 5 — commit 3a56b44 (main)", DIM), ""]
    lines.append(("Étapes : Checkout > 1 Secrets > 2 SAST > 3 Build + scans > 4 Déploiement contrôlé", DIM))
    lines.append("")
    for l in raw:
        l = l.strip()
        lines.append((l, GREEN if ("PASS" in l or "SUCCESS" in l) else FG))
    return render("08_build_positif.png", "Jenkins — cas positif : gates franchis puis déploiement par digest", lines,
                  "deliverables/sprint5/evidence/positive-jenkins-console.txt")


def fig09() -> Path:
    t = json.loads(read(ROOT / "evidence/sprint4/positive/trivy-image.json"))
    dep = json.loads(read(ROOT / "evidence/sprint4/positive/trivy-dependencies.json"))
    with open(EV / "trivy-image-after.csv", encoding="utf-8-sig", newline="") as h:
        after_rows = list(csv.DictReader(h))
    lines: list = [("$ trivy image --input image.tar --exit-code 1 --severity HIGH,CRITICAL --scanners vuln", CYAN), "",
                   (f"Image ID   : {t['Metadata']['ImageID']}", FG),
                   (f"OS         : {t['Metadata']['OS']['Family']} {t['Metadata']['OS']['Name']}", FG),
                   (f"Analysé le : {t['CreatedAt'][:19]} UTC", FG), "",
                   (f"{'Cible':<42}{'Type':<14}HIGH/CRITICAL", DIM)]
    for r in t["Results"] + dep["Results"]:
        n = len(r.get("Vulnerabilities") or [])
        lines.append((f"{r['Target']:<42}{r.get('Type', ''):<14}{n}", GREEN if n == 0 else RED))
    lines += ["", (f"Occurrences HIGH/CRITICAL exportées : {len(after_rows)}  (avant : 4 000)", WHITE),
              ("# Zéro dans ce filtre et cet instantané de base ; les sévérités exclues ne sont pas comptées.", DIM)]
    return render("09_trivy_apres.png", "Trivy — image finale contrôlée par le pipeline", lines,
                  "evidence/sprint4/positive/trivy-image.json, trivy-dependencies.json")


def fig10() -> Path:
    before = [l for l in read(ROOT / "evidence/sprint3/registry-headers.txt").splitlines() if l.strip()]
    pos = json.loads(read(EV / "positive-verification.json"))
    lines: list = [("# Avant (Sprint 3) — requête anonyme en HTTP", DIM), ("$ curl -sI http://127.0.0.1:5500/v2/", CYAN)]
    lines += [(l, RED if l.startswith("HTTP") else FG) for l in before[:4]]
    lines += ["", ("# Après (Sprint 4) — vérificateur du build release n° 5", DIM),
              ("# Requête HTTPS sans identifiants vers /v2/, puis contrôle de l'image déployée", DIM),
              (f"anonymous_registry_status   : {pos['anonymous_registry_status']}  (Unauthorized)", GREEN),
              (f"registry_tls_verified       : {json.dumps(pos['registry_tls_verified'])}", GREEN),
              (f"scanned_layers_match        : {json.dumps(pos['scanned_layers_match'])}", GREEN),
              (f"platform_manifest_digest    : {pos['platform_manifest_digest']}", FG)]
    return render("10_registre_tls.png", "Registre d'images — accès anonyme avant / après", lines,
                  "evidence/sprint3/registry-headers.txt, deliverables/sprint5/evidence/positive-verification.json")


def fig11() -> Path:
    path = ROOT / "evidence/sprint2/sprint2-unverified/jenkins-console.txt"
    all_lines = read(path).splitlines()
    keys = ("Started by", "Running on", "Checking out Revision", "Commit message", "PROD_DEPLOY_KEY=", "Finished:")
    seen, raw = set(), []
    for l in all_lines:
        if any(k in l for k in keys) and l not in seen:
            seen.add(l)
            raw.append(l.strip())
    lines: list = [("# Job sprint2-unverified — paramètre BUILD_REF=refs/remotes/origin/lab/unreviewed", DIM),
                   ("# Le Jenkinsfile de la référence non revue est exécuté sur le contrôleur, sans approbation.", DIM), ""]
    for l in raw:
        color = RED if "PROD_DEPLOY_KEY=" in l else (YELLOW if "Finished" in l or "Running on" in l else FG)
        lines.append((l, color))
    lines += ["", ("Constat : une branche non revue reçoit la variable globale de déploiement (CICD-SEC-4 / SEC-6).", WHITE),
              ("# Valeur factice SPRINT2_FAKE_DEPLOY_KEY_NOT_A_PRIVATE_KEY, plantée pour l'exercice.", DIM)]
    return render("11_abus_pipeline.png", "Abus de pipeline — build d'une référence non revue (état avant)", lines,
                  "evidence/sprint2/sprint2-unverified/jenkins-console.txt")


def fig12() -> Path:
    diag = (ROOT / "evidence/sprint3/runner-diagnostics.txt").read_bytes().decode("utf-16").splitlines()
    mounts = [l for l in read(ROOT / "evidence/sprint3/runner-mounts.txt").splitlines() if l.strip()]
    cfg = read(ROOT / "evidence/sprint3/runner-config.txt").strip()
    lines: list = [("PS> docker inspect $RunnerId --format 'User={{.Config.User}} Privileged={{.HostConfig.Privileged}} ...'", CYAN),
                   (cfg, YELLOW),
                   ("PS> docker inspect $RunnerId --format '{{range .Mounts}}{{println .Destination .Type .RW}}{{end}}'", CYAN)]
    lines += [(l, RED if "docker.sock" in l else FG) for l in mounts]
    lines += ["", ("PS> docker compose exec -T jenkins id ; ls -l /var/run/docker.sock ; grep Cap|NoNewPrivs|Seccomp", CYAN),
              ("PS> docker compose exec -T jenkins curl -sS --fail --unix-socket /var/run/docker.sock .../_ping", CYAN)]
    for l in diag:
        l = l.strip().replace("\t", "  ")
        if not l:
            continue
        lines.append((l, RED if l.startswith(("uid=0", "srw", "OK")) else FG))
    lines += ["", ("Constat : root dans Jenkins + socket hôte joignable (réponse OK) => contrôle du démon Docker.", WHITE),
              ("# Lecture seule : aucun conteneur d'évasion n'a été lancé.", DIM)]
    return render("12_socket_avant.png", "Jenkins avant durcissement — UID 0 et socket Docker hôte", lines,
                  "evidence/sprint3/runner-config.txt, runner-mounts.txt, runner-diagnostics.txt")


def main() -> None:
    for fn in (fig01, fig02, fig03, fig04, fig05, fig06, fig07, fig08, fig09, fig10, fig11, fig12):
        print(fn().relative_to(ROOT))


if __name__ == "__main__":
    main()
