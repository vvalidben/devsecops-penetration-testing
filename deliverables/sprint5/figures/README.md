# Captures du rapport

Les images ci-dessous sont des rendus de type terminal générés par `render_figures.py` à partir des fichiers de preuve archivés du 18 novembre 2026. Le chemin de la preuve source est inscrit au pied de chaque image. Aucune valeur n'est saisie à la main : relancer le script régénère les images depuis les preuves.

```powershell
python deliverables/sprint5/figures/render_figures.py   # depuis la racine du dépôt
```

| Fichier | Contenu | Preuve source |
|---|---|---|
| `01_architecture_compose.png` | Services, images et ports de l'état avant | `evidence/sprint3/compose-ps.txt` |
| `02_gitleaks_historique.png` | Quatre canaris dans l'historique, jeton supprimé, valeurs masquées | `evidence/gitleaks-canary-history.json` |
| `03_semgrep_avant.png` | Alertes ERROR/WARNING, ligne SQL vulnérable, test 1 → 3 utilisateurs | `evidence/semgrep-before.json`, `evidence/sprint2/sprint1-baseline/vulnerabilities.json`, `git show 75707ad` |
| `04_trivy_avant.png` | 270 CRITICAL / 3 730 HIGH, 2 131 CVE distinctes, manifeste | `evidence/trivy-image-before.csv`, `trivy-dependencies-before.csv` |
| `05_jenkins_credentials.png` | Matrice de permissions, credentials du dossier release, masquage | `evidence/sprint4-permissions.json`, `positive-jenkins-console.txt` |
| `06_isolation_apres.png` | UID 10001, CapEff nul, NoNewPrivs=1, lecture seule | `evidence/runtime-after.txt`, `positive-verification.json` |
| `07_build_negatif.png` | checks/sprint4-checks n° 1 : canari détecté, étapes ignorées, FAILURE | `evidence/negative-jenkins-console.txt` |
| `08_build_positif.png` | release/sprint4-main n° 5 : gates PASS, digest, SUCCESS | `evidence/positive-jenkins-console.txt` |
| `09_trivy_apres.png` | Image finale : 0 HIGH/CRITICAL | `evidence/sprint4/positive/trivy-image.json` |
| `10_registre_tls.png` | Registre : 200 anonyme avant, 401 et TLS vérifié après | `evidence/sprint3/registry-headers.txt`, `positive-verification.json` |
| `11_abus_pipeline.png` | Branche non revue construite, clé de déploiement factice imprimée | `evidence/sprint2/sprint2-unverified/jenkins-console.txt` |
| `12_socket_avant.png` | Jenkins en UID 0, socket Docker hôte monté et joignable | `evidence/sprint3/runner-*.txt` |

Les chemins `evidence/...` sans préfixe désignent `deliverables/sprint5/evidence/` ; ceux qui commencent par `evidence/sprint` sont à la racine du dépôt.

Pour remplacer un rendu par une capture d'écran réelle, conserver le même nom de fichier et recompiler `main.tex`. Ne pas afficher `.env`, `.secrets/`, des clés privées, les fichiers d'authentification Docker, un dump d'environnement ou un secret réel. Ne pas réactiver une configuration vulnérable uniquement pour obtenir une capture : utiliser les preuves archivées et mentionner leur date.
