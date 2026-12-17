# Comparaison — état initial et état final après intégration des contrôles automatisés

**EMSI, 5CIR — mesures du 18 novembre 2026.** L'état « avant » est le Sprint 2 audité au Sprint 3 (`75707ad`). L'état « après » est le Sprint 4 validé par le build de release no 5 (`3a56b44`).

| Axe / indicateur | État initial : Sprint 2 | État final : Sprint 4 | Preuve / interprétation |
|---|---|---|---|
| Secrets dans le code courant, profil canari commun | **3 valeurs factices** : paire AWS et mot de passe de base | **0** | Même configuration Gitleaks dédiée aux canaris. La valeur du jeton CI avait déjà été supprimée au second commit. |
| Secrets dans l'historique | **4 canaris**, dont le jeton supprimé | Historique **conservé** | Les anciennes valeurs factices demeurent dans Git. Le zéro du pipeline concerne le code courant, pas tout l'historique. |
| Profil Gitleaks standard | 1 correspondance dans une fixture de test, **faux positif** | 0 dans le gate du code courant | Le profil standard ne détectait pas les exemples AWS publics. Ne pas présenter ce faux positif comme un vrai compte compromis. |
| `PROD_DEPLOY_KEY` | Variable globale en clair, visible dans les journaux d'une branche non revue | Secret Text dans le dossier Jenkins `release`, liaison `withCredentials` limitée au déploiement | Variable globale supprimée. Les journaux masquent les valeurs liées aux Credentials. |
| Comptes et autorisations | `labbuilder` bénéficie de la stratégie « utilisateurs connectés tout-puissants » | Compte historique supprimé, matrice de permissions | Le développeur peut lancer `checks`, mais ni lancer la release, ni configurer le job, ni résoudre le secret de release. |
| Semgrep, **profil commun de deux règles** | **2 alertes : 1 ERROR** (interpolation SQL), **1 WARNING** (`USER root`) | **0 alerte** | Même version 1.185.0, mêmes règles, mêmes fichiers `app.py` et `Dockerfile`. |
| Semgrep dans le pipeline | Aucun contrôle SAST bloquant | 0 alerte ERROR, 0 erreur d'analyse | Profil Python public et règles locales, `--error --strict --severity ERROR`. Ce profil est plus large que le profil comparatif. |
| Trivy, manifeste des dépendances | **1 CRITICAL + 2 HIGH = 3 occurrences** | **0 CRITICAL / 0 HIGH** | PyYAML 5.3.1 : CVE-2020-14343. Gunicorn 20.1.0 : CVE-2024-1135 et CVE-2024-6827. |
| Trivy, image construite | **270 CRITICAL + 3 730 HIGH = 4 000 occurrences paquet/CVE** | **0 CRITICAL / 0 HIGH** | Même outil 0.76.2 et même base de vulnérabilités. Les niveaux exclus du filtre ne sont pas comptés. |
| CVE distinctes dans l'image, filtre HIGH/CRITICAL | **2 131 identifiants CVE distincts** | **0** dans le filtre | Une même CVE peut être comptée dans plusieurs paquets ou versions. 4 000 occurrences ne signifient pas 4 000 CVE uniques. |
| Base de l'image | Python 3.11.0, Debian 11.5 signalée en fin de support, image complète | Python 3.14.7, Alpine 3.24, construction multi-stage, paquets mis à jour | Réduction de l'inventaire, retrait de PyYAML et des installateurs inutilisés à l'exécution. |
| Injection SQL contrôlée | Le filtre renvoie **3 utilisateurs** avec la charge de test, contre 1 pour Alice | La même chaîne est traitée comme une valeur et renvoie **0 utilisateur** | Requête paramétrée avec `?`, normalisation et validation des entrées. |
| Conteneur applicatif | UID 0, système de fichiers inscriptible | **UID 10001**, racine en lecture seule, capacités supprimées, `NoNewPrivs=1` | Métadonnées Docker et diagnostic en lecture seule du processus applicatif. |
| Contrôleur / agent Jenkins | Builds sur le contrôleur root et montage du socket Docker hôte | Contrôleur et agent UID 1000, **0 exécuteur sur le contrôleur**, aucun socket hôte monté | Un agent dédié contacte le démon DinD par TLS. |
| Mode privilégié : nuance essentielle | `Privileged=false` sur Jenkins, **mais accès au socket hôte** | Jenkins/agent non privilégiés ; **conteneur externe DinD privilégié**, démon rootless | Le risque initial venait du socket. Le risque d'isolation final est réduit et déplacé, pas supprimé intégralement. |
| Registre d'images | HTTP, accès anonyme : réponse 200 | HTTPS avec certificat validé, authentification ; accès anonyme : **401** | Registre dédié au laboratoire. Le mécanisme htpasswd ne fournit pas d'ACL par dépôt. |
| Politique de pipeline | Construction, push et déploiement sans gate de sécurité | Gitleaks, Semgrep, Trivy dépendances et image **bloquants**, puis déploiement | Toute erreur arrête le flot. L'image scannée est déployée par digest et sa santé est vérifiée. |
| Provenance du pipeline | Jenkinsfile d'une référence non revue exécutable avec le secret global | Définition de pipeline détenue par l'administrateur | Le Jenkinsfile d'une branche de test est ignoré. Le job de release n'accepte que `main`. |
| Validation négative | Déploiement vulnérable réussi sans contrôle de sécurité | `checks/sprint4-checks` **no 1 : FAILURE attendu**, un canari détecté | SAST, construction/scan et déploiement ignorés à cause de l'échec du premier gate. |
| Validation positive | Un build vert ne prouvait que la construction et la disponibilité | `release/sprint4-main` **no 5 : SUCCESS**, quatre étapes validées | Digest de registre, manifeste de plateforme, config scannée et couches du conteneur concordants. |
| Tests unitaires | Contrôles initiaux de fonctionnement | **17 tests locaux réussis** | Ils complètent les gates ; ils ne constituent pas une étape unitaire dédiée dans le Jenkinsfile actuel. |
| Protection PR / statuts Gitea | Aucun filtrage de confiance dans le job non revu | Release restreinte côté Jenkins ; règles PR et statuts Gitea **encore manuels** | Configuration recommandée dans `SPRINT4.md`, non appliquée automatiquement par le script. |

## Correspondance avec l'OWASP Top 10 CI/CD Security Risks

Chaque faiblesse plantée est rattachée à un risque du *Top 10 CI/CD Security Risks* de l'OWASP (CICD-SEC-1 à 10). Cette grille relie l'audit défensif et la lecture « test d'intrusion » : les chaînes d'attaque correspondantes (PPE, sortie de conteneur, empoisonnement d'artefact) sont documentées en annexe du rapport (`main.tex`, chapitre « Chaînes d'attaque et correspondance défensive »).

| Réf. OWASP | Risque | Faiblesse (avant) | État après |
|---|---|---|---|
| CICD-SEC-1 | Contrôle de flux insuffisant | Push direct sur `main`, job sur référence non revue | Pipeline administré, release limitée à `main`, protection de branche scriptée (`scripts/gitea_branch_protection.py`) |
| CICD-SEC-2 | Gestion des identités et des accès | `labbuilder` administrateur de fait | Matrice de permissions, compte supprimé |
| CICD-SEC-3 | Abus de la chaîne de dépendances | PyYAML 5.3.1, Gunicorn 20.1.0 | Dépendances actualisées, gate Trivy manifeste |
| CICD-SEC-4 | Exécution de pipeline empoisonnée (PPE) | Jenkinsfile d'une référence non revue exécuté avec les secrets globaux | Jenkinsfile de branche ignoré, définition détenue par l'administrateur |
| CICD-SEC-5 | Contrôles d'accès du pipeline insuffisants | Builds sur le contrôleur avec ses privilèges et secrets | 0 exécuteur contrôleur, agent dédié, credentials liés à la seule release |
| CICD-SEC-6 | Hygiène des secrets insuffisante | Secrets en dur, variable globale `PROD_DEPLOY_KEY` en clair | Retirés du code, Secret Text masqué limité à release, historique conservé comme preuve |
| CICD-SEC-7 | Configuration système non sécurisée | Socket Docker hôte, conteneur root, registre HTTP, image ancienne | Aucun socket hôte, DinD rootless TLS, UID 10001 lecture seule, image Alpine multi-stage |
| CICD-SEC-8 | Usage non gouverné de services tiers | Images d'outils tirées sans ancrage | Images de scanners épinglées par digest |
| CICD-SEC-9 | Validation d'intégrité des artefacts insuffisante | Registre anonyme, déploiement d'un tag non signé | Registre TLS authentifié, déploiement par digest ; signature/attestation à ajouter |
| CICD-SEC-10 | Journalisation et visibilité insuffisantes | Secret imprimé dans la console | Valeurs masquées, rapports JSON archivés et expurgés |

Deux nuances restent explicites : pour CICD-SEC-9, le digest garantit l'identité de l'image mais pas sa signature ; pour CICD-SEC-1, la restriction côté Jenkins est appliquée et vérifiée, la protection de branche Gitea est désormais fournie comme script à exécuter contre le dépôt du laboratoire.

## Portée et validité des chiffres

- Gitleaks 8.30.1, Semgrep 1.185.0 et Trivy 0.76.2 ont été utilisés. La comparaison Semgrep commune a été rejouée sur le commit durci avec les deux règles originales : 0 résultat et 0 erreur.
- Les deux scans Trivy utilisent le schéma de base 2, mis à jour le **18 novembre 2026 à 13:03:23 UTC**. Les dates de téléchargement diffèrent, pas l'instantané de mise à jour. Le SHA-256 des fichiers `trivy.db` est identique ; la preuve est dans `evidence/trivy-database-hashes.txt`.
- Les **4 000 occurrences** correspondent toutes ici à des identifiants CVE, dont **2 131 distincts**. Les occurrences par paquet restent l'unité du comptage de sévérité.
- Le changement Debian vers Alpine et le retrait d'outils modifient l'inventaire analysé. La différence de compte n'isole donc pas l'effet d'un correctif unique.
- Le zéro après signifie « aucun résultat HIGH/CRITICAL rapporté dans ce périmètre et cet instantané ». Il ne couvre ni les sévérités exclues, ni les vulnérabilités inconnues, ni toutes les configurations de l'infrastructure.
- Une dépendance PyYAML vulnérable était installée avant, mais aucune route de parsing YAML non fiable n'a été démontrée. L'injection SQL et l'accès à l'API Docker ont été validés localement. Aucun accès arbitraire au poste Windows n'a été démontré.
- Les canaris étaient factices. Aucune révocation de clé AWS réelle ni compromission de compte cloud n'est revendiquée.

Les données structurées sont dans [metrics.json](evidence/metrics.json). Les lignes Trivy exportées dans `evidence/trivy-*-before.csv` permettent de recompter les résultats. [source-hashes.csv](evidence/source-hashes.csv) lie les agrégats aux rapports originaux du dépôt.
