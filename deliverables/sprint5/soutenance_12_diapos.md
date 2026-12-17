# Soutenance EMSI 5CIR — sujet 9, DevSecOps Penetration Testing — plan de 12 diapositives

**Durée prévue : 15 minutes, hors questions.** Chaque diapositive porte un message et trois points courts. Le rapport fournit les détails techniques et les références. Les deux minutes de la diapositive 11 accueillent soit le commentaire des preuves, soit la vidéo complète : ne pas cumuler les deux.

| No | Créneau | Durée | Titre |
|---|---|---|---|
| 1 | 0:00–0:30 | 30 s | DevSecOps Penetration Testing — audit avancé d'une infrastructure CI/CD |
| 2 | 0:30–1:45 | 75 s | Un pipeline vert peut livrer un secret à un attaquant |
| 3 | 1:45–2:45 | 60 s | Cinq sprints, deux états de référence |
| 4 | 2:45–4:15 | 90 s | Avant : Jenkins commande le démon Docker hôte |
| 5 | 4:15–5:30 | 75 s | Croiser les outils et les preuves |
| 6 | 5:30–6:45 | 75 s | Secrets et code : quatre canaris et deux alertes |
| 7 | 6:45–8:00 | 75 s | Image initiale : 4 000 occurrences paquet/CVE |
| 8 | 8:00–9:15 | 75 s | Corriger et réduire la surface livrée |
| 9 | 9:15–10:30 | 75 s | Après : séparer les responsabilités |
| 10 | 10:30–12:00 | 90 s | Bloquer avant de déployer |
| 11 | 12:00–14:00 | 120 s | Deux tests établissent la décision de livraison |
| 12 | 14:00–15:00 | 60 s | Résultats mesurés, limites identifiées |

## 1. DevSecOps Penetration Testing — audit avancé d'une infrastructure CI/CD

- EMSI, 5CIR, module Ethical Hacking & Pentesting, sujet 9 ; trois membres au maximum et encadrant à compléter.
- Problématique : identifier et exploiter les vulnérabilités d'une infrastructure DevOps pour évaluer les risques du pipeline, des secrets et de la chaîne d'approvisionnement.
- Laboratoire local : attaque contrôlée, mesures comparables, puis contrôles bloquants.

**Visuel :** titre sobre et chaîne à quatre composants : dépôt, CI, registre, application. Aucun logo institutionnel inventé.

**À dire :** annoncer la question étudiée et le périmètre local autorisé. Les canaris et les données sont fictifs.

## 2. Un pipeline vert peut livrer un secret à un attaquant

- Une branche non revue est construite sans approbation.
- Son build lit la variable globale de déploiement.
- Objectif : identifier, exploiter puis bloquer ces abus.

**Visuel :** `figures/11_abus_pipeline.png` — build vert de `lab/unreviewed`, clé factice imprimée dans la console.

**À dire :** c'est l'exécution de pipeline empoisonnée (CICD-SEC-4) : tout contributeur capable de pousser une référence obtient le secret et l'exécution de code dans le pipeline. La valeur est un canari factice. Un résultat vert prouve la construction, pas la sécurité du pipeline.

## 3. Cinq sprints, deux états de référence

- Sprints 1–2 : construire puis créer un état vulnérable maîtrisé.
- Sprint 3 : test d'intrusion — scans, revue des droits, abus de pipeline et preuves.
- Sprints 4–5 : remédier, vérifier et documenter.

**Visuel :** frise en cinq étapes ; repères `75707ad` avant et `3a56b44` après.

**À dire :** la comparaison porte sur l'état du Sprint 2 audité au Sprint 3 et l'état final validé au Sprint 4.

## 4. Avant : Jenkins commande le démon Docker hôte

- Builds sur le contrôleur Jenkins avec UID 0.
- Socket Docker hôte monté dans Jenkins.
- Registre HTTP anonyme et application root.

**Visuel :** schéma d'architecture avant, avec le chemin du socket mis en évidence.

```mermaid
flowchart LR
    G[Gitea local] --> J[Jenkins UID 0]
    J -->|Socket Docker hôte| D[Démon Docker Linux / VM]
    D --> R[Registre HTTP anonyme]
    D --> A[Flask UID 0]
```

**À dire :** Jenkins avait `Privileged=false`. C'est l'accès au socket qui ouvrait le contrôle du démon. Ne pas présenter une compromission du poste Windows comme démontrée.

## 5. Croiser les outils et les preuves

- Gitleaks : code courant et historique.
- Semgrep : analyse du code ; Trivy : dépendances et image.
- Revue des droits, diagnostics en lecture seule et rapports horodatés.

**Visuel :** matrice « surface / outil / preuve » avec trois lignes, puis une ligne configurations.

**À dire :** citer les versions, le filtre HIGH/CRITICAL et l'instantané commun de la base Trivy. Les alertes doivent être interprétées dans leur contexte.

## 6. Secrets et code : quatre canaris et deux alertes

- Quatre canaris dans l'historique ; trois dans le code courant avant.
- Deux alertes Semgrep : une ERROR SQL et une WARNING root.
- La validation SQL contrôlée contourne le filtre sur trois données fictives.

**Visuel :** chiffres clés à gauche, `figures/02_gitleaks_historique.png` à droite.

**À dire :** le jeton supprimé reste dans Git. Les exemples AWS publics nécessitent des règles canaris dédiées. Le profil standard avait un faux positif de fixture, pas un vrai compte compromis.

## 7. Image initiale : 4 000 occurrences paquet/CVE

- 270 CRITICAL et 3 730 HIGH dans l'image.
- 2 131 CVE distinctes dans ce filtre.
- Manifeste : une critique PyYAML et deux élevées Gunicorn.

**Visuel :** deux barres de sévérité ou deux compteurs, avec la mention visible « occurrences paquet/CVE ». Sous-titre : « 2 131 CVE distinctes ».

**À dire :** plusieurs paquets peuvent être concernés par une même CVE. PyYAML était installé, mais aucune route YAML vulnérable n'a été démontrée. La base signale Debian 11.5 en fin de support.

## 8. Corriger et réduire la surface livrée

- Requêtes paramétrées et validation des noms.
- Dépendances actualisées, retrait de PyYAML inutile.
- Image multi-stage ; UID 10001, lecture seule, capacités supprimées.

**Visuel :** extrait de la requête paramétrée et résumé du Dockerfile final. Limiter le code à huit lignes lisibles.

**À dire :** le retrait des installateurs inutilisés supprime aussi leurs bibliothèques embarquées du runtime. Les 17 tests unitaires sont locaux, pas une étape unitaire du pipeline actuel.

## 9. Après : séparer les responsabilités

- Contrôleur sans exécuteur et agent dédié UID 1000.
- Démon DinD rootless contacté par TLS, aucun socket hôte monté.
- Credentials limités au dossier release et permissions vérifiées.

**Visuel :** schéma cible. Le bloc DinD doit porter une étiquette orange « conteneur externe privilégié ».

```mermaid
flowchart LR
    G[Gitea] -->|checkout| A[Agent UID 1000]
    J[Jenkins : 0 exécuteur] -->|orchestration| A
    A -->|API TLS| D[DinD rootless : extérieur privilégié]
    D --> S[Scanners]
    D --> T[Application UID 10001]
    D -->|Push TLS| R[Registre authentifié]
    C[Credentials du dossier release] -. étape de release .-> A
```

**À dire :** cette séparation retire le socket du démon hôte aux builds. Elle conserve une limite d'isolation liée au DinD externe et ne constitue pas une architecture multi-tenant de production.

## 10. Bloquer avant de déployer

- Gitleaks refuse un secret ; Semgrep refuse les erreurs et résultats ERROR.
- Trivy bloque HIGH/CRITICAL dans le manifeste et l'image.
- Seul le job release sur main peut déployer le digest contrôlé.

**Visuel :** trois gates successifs ; une branche rouge « échec, arrêt » et une branche de release autorisée.

```mermaid
flowchart LR
    C[Checkout] --> G{Gitleaks}
    G -->|succès| S{Semgrep}
    S -->|succès| T{Trivy dépendances et image}
    T -->|succès| M{Job release et main ?}
    M -->|oui| D[Push puis déploiement par digest]
    M -->|non| V[Vérification seule]
    G -->|échec| X[Arrêt sans déploiement]
    S -->|échec| X
    T -->|échec| X
```

**À dire :** la définition du pipeline est administrée. Un contributeur ne peut pas contourner les gates en modifiant le Jenkinsfile d'une branche de vérification.

## 11. Deux tests établissent la décision de livraison

- Négatif : `checks/sprint4-checks` no 1, canari détecté, étapes suivantes ignorées.
- Positif : `release/sprint4-main` no 5, contrôles réussis et cible saine.
- Zéro résultat HIGH/CRITICAL dans les deux rapports finaux Trivy.

**Visuel :** `figures/07_build_negatif.png` et `figures/08_build_positif.png` côte à côte ; identités de job et numéros visibles.

**À dire :** le FAILURE du cas négatif est le comportement attendu. Les couches et la configuration scannées sont reliées au manifeste déployé. Les tests enregistrés n'établissent pas une couverture exhaustive de tous les cas négatifs Semgrep et Trivy.

**Option vidéo :** remplacer ce commentaire par `video/demo_120s.mp4` (120 secondes). Ne pas prétendre montrer une exécution intégrale en temps réel.

## 12. Résultats mesurés, limites identifiées

- Profil Semgrep commun : 2 alertes avant, 0 après ; image : 4 000 occurrences HIGH/CRITICAL avant, 0 après.
- La décision de déploiement devient contrôlée et traçable.
- Suite : travailleurs isolés, protections PR/statuts Gitea, PKI et tests unitaires en CI.

**Visuel :** tableau avant/après de cinq lignes, avec un encadré « instantané, filtre HIGH/CRITICAL, périmètre local ».

**À dire :** zéro résultat ne signifie pas zéro vulnérabilité possible. L'amélioration est mesurée dans le laboratoire ; les limites résiduelles sont des travaux identifiés.

## Questions à préparer

1. **Pourquoi 4 000 occurrences mais 2 131 CVE ?** Une CVE peut affecter plusieurs paquets ou versions. Les deux unités sont explicitement séparées.
2. **Les secrets ont-ils disparu de Git ?** Le code courant est nettoyé ; les canaris factices restent dans l'historique conservé. Une vraie fuite impose une révocation auprès de l'émetteur.
3. **Pourquoi le DinD reste-t-il privilégié ?** L'image rootless officielle le requiert pour certaines restrictions du conteneur externe. Une production demande une isolation plus forte.
4. **Les règles de protection PR Gitea sont-elles actives ?** Les étapes sont documentées, mais elles restent manuelles. La restriction de release côté Jenkins est appliquée et vérifiée.
5. **Le zéro final couvre-t-il tous les risques ?** Non. Il concerne les rapports et filtres retenus. Les distributions et inventaires diffèrent, et les outils n'ont pas une couverture exhaustive.
6. **Un seul test négatif suffit-il ?** Il valide ici le chemin de refus d'un canari. Des cas négatifs spécifiques SAST/SCA et d'autres tests applicatifs constituent la suite du travail.
