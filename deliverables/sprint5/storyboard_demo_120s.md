# Démonstration vidéo — scénario et narration de 120 secondes

**Sujet 9 — DevSecOps Penetration Testing : audit avancé d'une infrastructure CI/CD.**

**Format :** 16:9, 1920 × 1080, 30 images/s, H.264 + AAC. Durée totale : **120 secondes**. Les écrans sont les rendus des preuves archivées du **18 novembre 2026** (`figures/`) ; les coupes entre séquences sont assumées et ce montage ne représente pas un build complet en temps réel. La vidéo est produite par `video/make_video.py`, qui lit les durées, les écrans et la narration directement dans le tableau ci-dessous (`video/demo_120s.mp4`).

| Temps | Durée | Écran et action | Narration exacte en français |
|---|---:|---|---|
| **0:00–0:10** | 10 s | Carton : EMSI 5CIR, sujet 9, titre du projet, chaîne Gitea → Jenkins → registre → application. | « Projet EMSI 5CIR, sujet neuf : test d'intrusion d'une infrastructure CI/CD, de l'attaque du pipeline jusqu'à son durcissement. » |
| **0:10–0:25** | 15 s | `01_architecture_compose.png` : services de l'état avant, ports liés à 127.0.0.1. | « Le laboratoire réunit Gitea pour le code, Jenkins pour le pipeline, un registre d'images et une application Flask. Tous les ports restent limités au poste local. » |
| **0:25–0:38** | 13 s | `11_abus_pipeline.png` : build vert de la branche `lab/unreviewed`, clé factice imprimée. | « Première attaque : une branche non revue est construite sans approbation, et son build lit la clé de déploiement globale. » |
| **0:38–0:50** | 12 s | `02_gitleaks_historique.png` puis `03_semgrep_avant.png` (6 s chacun). | « Gitleaks retrouve quatre secrets factices, dont un jeton supprimé mais conservé dans l'historique. Semgrep révèle une injection SQL. » |
| **0:50–1:05** | 15 s | `04_trivy_avant.png` puis `12_socket_avant.png` (7,5 s chacun). | « L'image embarque quatre mille occurrences de vulnérabilités élevées ou critiques. Et Jenkins, exécuté en root, commande le démon Docker de l'hôte. » |
| **1:05–1:18** | 13 s | `06_isolation_apres.png` puis `05_jenkins_credentials.png` (6,5 s chacun). | « Après correction : requêtes paramétrées, application sans root, secret réservé à la release, et plus aucun socket hôte. » |
| **1:18–1:35** | 17 s | `07_build_negatif.png` : `checks/sprint4-checks` n° 1, `leaks found: 1`, `FAILURE`, étapes suivantes ignorées. | « Le pipeline impose désormais Gitleaks, Semgrep puis Trivy. Ici, un commit contient un secret : le premier contrôle échoue, et rien n'est déployé. » |
| **1:35–1:52** | 17 s | `08_build_positif.png` puis `09_trivy_apres.png` (8,5 s chacun). | « Sur le commit propre, les contrôles passent, puis l'image est déployée par digest. Le scan final ne rapporte aucun résultat élevé ou critique. » |
| **1:52–2:00** | 8 s | Carton final : chaîne d'attaque coupée, limite « DinD externe privilégié ». | « Chaque maillon de l'attaque est coupé. Limite restante : DinD reste privilégié. » |

Le déroulé suit le test d'intrusion : architecture **0:00–0:25**, attaque et constats **0:25–1:05**, remédiation et validation négative/positive **1:05–2:00**. Les nombres sont écrits en toutes lettres dans la narration pour la synthèse vocale ou la lecture à voix haute.

## Produire la vidéo

Depuis la racine du dépôt, après `python deliverables/sprint5/figures/render_figures.py` :

```powershell
python deliverables/sprint5/video/make_video.py
```

Le script requiert Pillow, `ffmpeg` dans le PATH et, pour la voix, la synthèse vocale Windows française (Hortense). L'option `--no-tts` produit une version sans voix, avec sous-titres, pour enregistrer sa propre narration :

```powershell
python deliverables/sprint5/video/make_video.py --no-tts
ffmpeg -i deliverables/sprint5/video/demo_120s.mp4 -i narration.wav -map 0:v -map 1:a -c:v copy -c:a aac -shortest demo_voix.mp4
```

## Variante en direct : vues de terminal

Pour filmer le laboratoire plutôt que les rendus, ouvrir des terminaux dédiés depuis la racine du dépôt :

```powershell
docker compose ps
Get-Content deliverables/sprint5/evidence/gitleaks-canary-history.json -Raw | ConvertFrom-Json | Select-Object RuleID,File,StartLine,Commit
$Sast = Get-Content deliverables/sprint5/evidence/semgrep-before.json -Raw | ConvertFrom-Json
$Sast.results | Select-Object check_id,path,@{n='Severite';e={$_.extra.severity}}
Import-Csv deliverables/sprint5/evidence/trivy-image-before.csv | Group-Object Severity | Select-Object Name,Count
Get-Content deliverables/sprint5/evidence/negative-verification.json
Get-Content deliverables/sprint5/evidence/positive-verification.json
```

Vues Jenkins, après connexion effectuée hors enregistrement :

- Négatif : `http://localhost:8180/job/checks/job/sprint4-checks/1/`.
- Positif : `http://localhost:8180/job/release/job/sprint4-main/5/`.

Utiliser les identités complètes des jobs : le build **release no 1** était une erreur d'intégration Semgrep et n'est pas le test négatif contrôlé. Le bon test négatif est **checks no 1**.

## Règles de montage et confidentialité

- Afficher « Exécutions enregistrées — 18/11/2026 » pendant les séquences de preuves (le script l'incruste).
- Ne pas réactiver l'ancienne infrastructure vulnérable pour filmer. Afficher les rapports archivés et les états Git de référence.
- Ne jamais filmer `.env`, `.secrets/`, les certificats clients, les mots de passe ou un dump complet d'environnement. La seule valeur affichée est la clé factice `SPRINT2_FAKE_DEPLOY_KEY_NOT_A_PRIVATE_KEY`, plantée pour l'exercice.
- Garder la limite de sévérité visible : « 0 HIGH/CRITICAL rapporté », plutôt que « aucune vulnérabilité ».
