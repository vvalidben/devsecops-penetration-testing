# Livrables académiques EMSI 5CIR — sujet 9

**DevSecOps Penetration Testing — Audit avancé d'une infrastructure CI/CD** (module Ethical Hacking & Pentesting).

Ce dossier contient les cinq livrables du sujet et leurs preuves de mesure. Les textes sont en français. Les chiffres proviennent des scans et builds enregistrés du **18 novembre 2026** et des commits `75707ad` (avant) / `3a56b44` (après). Les secrets manipulés sont des canaris factices.

| Livrable du sujet | Fichier(s) |
|---|---|
| 1. Rapport écrit en LaTeX (PDF) | `main.tex`, `main.pdf` (33 pages : six chapitres, trois annexes, douze captures) |
| 2. Documentation technique : architecture, captures, traces et preuves | `figures/` (12 captures), `evidence/`, `comparaison_avant_apres.md`, `explication_projet_complet.pdf` ; à la racine du dépôt : `README.md`, `SPRINT2.md` à `SPRINT4.md`, `evidence/sprint2` à `sprint4` |
| 3. Code source, scripts et configurations du laboratoire | Racine du dépôt (`docker-compose.yml`, `Jenkinsfile`, `jenkins/`, `scripts/`, `audit/`, `security/`) ; copies finales dans `annexes/` |
| 4. Présentation PowerPoint | `soutenance_12_diapos.pptx` (12 diapositives, captures intégrées) et son plan `soutenance_12_diapos.md` |
| 5. Démonstration vidéo de 2 minutes | `video/demo_120s.mp4` (120 s, 1080p, narration française) et son scénario `storyboard_demo_120s.md` |

Correspondance avec la méthodologie du sujet : déploiement Jenkins + Gitea dans Docker (chapitre 2) ; faiblesses volontaires : secrets factices, permissions excessives, dépendances vulnérables (Sprint 2) ; Gitleaks, Semgrep, Trivy et revue des comptes/jetons (chapitre 3) ; abus de pipeline contrôlé (chapitre 4) ; contrôles intégrés au pipeline (chapitre 5) ; comparaison avant/après (chapitre 6).

## Avant le dépôt

1. Compléter `\Membres` (trois membres au maximum), `\Encadrant`, `\Campus` et `\Annee` au début de `main.tex`, puis recompiler.
2. Ajouter les noms des membres sur la diapositive 1 du diaporama.
3. Relire le PDF et visionner la vidéo.

## Figures

Les captures de `figures/` sont des rendus de type terminal générés à partir des fichiers de preuve archivés, par `figures/render_figures.py`. Le chemin de la preuve source est inscrit au pied de chaque image et les légendes du rapport l'indiquent. Ces images ne sont pas des captures d'écran de l'interface Jenkins. Pour les remplacer par des captures réelles, conserver les mêmes noms de fichiers (voir `figures/README.md`).

```powershell
python deliverables/sprint5/figures/render_figures.py   # depuis la racine du dépôt
```

## Compiler le rapport

Depuis ce dossier, `build.ps1` choisit Tectonic, puis latexmk, puis pdflatex. Avec Tectonic 0.17.0, utilisé pour la validation locale :

```powershell
tectonic main.tex
```

Les bibliographies sont intégrées au fichier : ni BibTeX ni Biber ne sont nécessaires. Le dossier peut aussi être envoyé dans Overleaf avec `main.tex` comme document principal ; XeLaTeX est recommandé.

## Diaporama et vidéo

- `update_slides.py` applique le titre du sujet 9, les pieds de page et les captures au diaporama. Il corrige aussi trois connecteurs de hauteur négative qui empêchaient PowerPoint d'ouvrir le fichier. Il peut être relancé sans effet de bord.
- `video/make_video.py` reconstruit `video/demo_120s.mp4` à partir du storyboard et des figures (Pillow, ffmpeg et la voix Windows fr-FR). L'option `--no-tts` produit une version sous-titrée sans voix, pour enregistrer sa propre narration.

## Reproduire les métriques

Dans le dépôt d'origine :

```powershell
python deliverables/sprint5/generate_metrics.py
```

Cette régénération requiert les rapports originaux `evidence/sprint3/` et `evidence/sprint4/`. Le profil commun Semgrep compte deux alertes avant (une ERROR et une WARNING) puis zéro après. Les bases Trivy ont la même date de mise à jour et le même SHA-256. Les **4 000 occurrences paquet/CVE** avant correspondent à **2 131 CVE distinctes**. Le zéro après concerne le filtre HIGH/CRITICAL.

`SHA256SUMS.csv` fournit les empreintes des fichiers livrés, à l'exception de sa propre empreinte.

## Ce que le dossier ne prétend pas démontrer

- Aucune clé AWS réelle ni compte cloud compromis.
- Aucune sortie de conteneur exécutée vers le poste Windows : la joignabilité du socket est prouvée en lecture seule.
- Aucune image piégée poussée au registre : la lecture anonyme est prouvée.
- Aucun effacement des canaris factices de l'historique Git.
- Aucun zéro universel de vulnérabilité, ni validation exhaustive de tous les cas négatifs des scanners.
- Aucune activation automatique des protections PR/statuts Gitea : `scripts/gitea_branch_protection.py` est fourni mais doit être exécuté.

Le conteneur externe DinD reste privilégié. Les contrôleurs et agents ne montent plus le socket Docker hôte, mais une production doit prévoir des travailleurs isolés et une gestion de PKI adaptée.
