# Journal des améliorations de Dix Mille Escales

Une entrée par jour (tâche « Amélioration » du matin). Le plus récent en haut.

## 29 novembre 2026
- Compteur : 151 755 144 informations au dernier relevé (rapport du matin du 28/11 ; celui du 29/11 n'était pas encore passé à 7 h 20 UTC). Taille du site : 741 Mo sur 1 024 Mo (publication de 00 h 20 UTC ; les fichiers des villes restent sur le site principal depuis l'urgence du 28/11).
- Questions de lecteurs : aucune issue « Question » ouverte. Réponses de l'IA : 0 à vérifier, 0 question sans réponse (data/ia-a-verifier.json du 28/11 ; le robot du 29/11 n'était pas encore passé).
- Réparation 1 (grosse) : les catégories ajoutées le 28/11 (sport, quartiers, location de vélos) n'étaient que dans robot_lieux.py, or la nuit c'est robot_osm.py (fichiers Geofabrik) qui collecte : elles n'auraient jamais été collectées. Ajoutées aux filtres osmium de robot_osm.py, VERSION_FILTRES 3 → 4 : toutes les régions seront retraitées (au fil des nuits, 300 min par robot). Les 4 robots Lieux étaient à « 0 région à traiter » (toutes faites les 23-24/11, retraitement hebdomadaire) et le nombre de lieux stagnait à 16 330 377 depuis le 26/11.
- Réparation 2 : lieux (3) en échec le 28/11 à 18 h 38 : les données étaient bien enregistrées mais le nettoyage du dossier temporaire de sauver.py plantait (« Directory not empty: .git »). TemporaryDirectory(ignore_cleanup_errors=True).
- Rédaction : journal toujours à 80 échecs (clé refusée le 28/11) ; le passage de 18 h ne rédige pas (normal) ; celui de la nuit du 29/11 était encore en cours à l'heure de la tâche. À vérifier demain.
- Chantiers du jour (feuille de route, « Regard du voyageur ») : « lieux accessibles en fauteuil à X » et « que faire avec des enfants à X » (static/questions.js, fonction thematique) ; accès en fauteuil affiché pour un lieu nommé ; aires de jeux nommées collectées (quota 10 par ville) ; 2 exemples sur l'accueil ; 2 questions fixes pour le testeur. Tests : robot_lieux --demo, build --limite 50, réponses vérifiées sur les lieux de démo.

## 28 novembre 2026
- Compteur : 151 755 144 informations (+400 453 en 24 h, rapport du matin n° 12). Taille du site : 729 Mo sur 1 024 Mo.
- Questions de lecteurs : aucune issue « Question » ouverte.
- Réponses de l'IA : 1 traitée (« Fréquentation gare de Lyon ») → ajoutée à static/reponses.json, resserrée sur le seul chiffre vérifié (≈ 102 millions de voyageurs en 2022, données SNCF « Fréquentation en gares », ODbL) ; les chiffres 2023-2025 de l'IA n'ont pas pu être vérifiés et ont été retirés. Questions sans réponse : 0.
- Robot testeur (issue 13) : « hauteur du Monument de la Paix à Washington » donnait le Washington Monument (169 m). Cause : chercherCelebre() préférait le nom le plus long, et « Washington » comptait alors qu'il ne fait que répéter la ville citée. Correction : les mots du nom égaux au nom de la ville comptent pour rien. Question fixe ajoutée.
- Rapport du matin (issue 12) : robot Chiffres sans journal (réponse Wikidata coupée → JSONDecodeError → plantage). Corrigé en parallèle par la session de Pablo (commit be8b537) ; ma correction a été abandonnée au profit de la sienne lors du rebase.
- Chantier du jour : « Que faire en 2 jours à X » (programme jour par jour calculé dans le navigateur, sans stockage). Ajouté aux exemples de la boîte et aux questions fixes du testeur.
- Deuxième espace : étape 2 (bascule) poussée ce matin par la session de Pablo ; taille à confirmer après la prochaine publication (github.io inaccessible depuis cette tâche).
