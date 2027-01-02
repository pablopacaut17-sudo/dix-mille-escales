# Inventaire des archives de Dix Mille Escales

Demande de Pablo (05/12/2026, répétée le 15/12/2026) : « Je veux des archives sur absolument tout pour les deux sites. »
Inventaire fait le 16/12/2026 (tâche « Archives de tout ») : chaque robot, chaque donnée qu'il écrit, et où elle est gardée.

Rappel : les branches `donnees-*` sont **sans historique** (robots/sauver.py pousse en force la dernière version) : tout ce qui
n'est pas archivé ailleurs y est **écrasé** à chaque passage. Le dépôt principal (`main`, data/) garde, lui, son historique git.

Légende : **Avant** = état avant le 16/12/2026 ; **Maintenant** = après la mise en route du robot Archiveur
(robots/robot_archiveur.py, .github/workflows/archiveur.yml, 11 h 41 et 23 h 41 UTC). Tailles = fichiers compressés (gzip)
mesurées le 16/12/2026 sur les vraies branches (« base » = premier jour, état complet) ; « par jour » = estimation des
différences quotidiennes (à confirmer par le journal journal/archiveur.json, branche donnees-archiveur).

## Données déjà archivées avant le 16/12/2026 (branche `archives`, ou journal propre)

| Robot | Donnée | Fréquence | Archivé | Où | Depuis | Par jour (est.) |
|---|---|---|---|---|---|---|
| robot_archives_meteo + robot_archives_noaa | Temps observé de chaque ville (min, max, pluie, vent, soleil) + stations NOAA + rattrapage du passé | chaque jour | oui | archives : meteo/AAAA/AAAA-MM-JJ.json.gz | 25/11/2026 (rattrapage vers 2025) | ≈ 400 Ko |
| robot_archives_change | Taux de change BCE par devise | jours ouvrés | oui | archives : change/<DEVISE>.json.gz | 04/01/1999 | < 5 Ko |
| robot_archives_conseils | Niveaux de sécurité États-Unis et Canada (chaque changement) | 4 fois par jour | oui | archives : conseils/historique.json | 05/12/2026 | < 1 Ko |
| robot_archives_air | Qualité de l'air (villes phares, chaque relevé) | 4 fois par jour | oui | archives : air/AAAA-MM.json.gz | 07/12/2026 | ≈ 20 Ko |
| robot_archives_feries | Jours fériés par pays et par année | chaque jour | oui | archives : feries/<CC>.json | 2000 → | < 5 Ko |
| robot_archives_population | Population datée (Wikidata) | chaque jour (25 000 villes) | oui | archives : population/<CC>.json.gz | recensements | < 10 Ko |
| robot_archives_fetes | Festivals vus + éditions passées | chaque jour | oui | archives : fetes/vus.json, editions.json.gz | 08/12/2026 | < 20 Ko |
| robot_archives_formalites | Visas / durées de séjour, coût de la vie (Banque mondiale) | chaque jour | oui | archives : formalites/, cout/ | 08/12/2026 (séries depuis 1990) | < 5 Ko |
| robot_seismes, robot_volcans, robot_parcs, robot_gdacs, robot_eruptions, robot_seismes_meurtriers, robot_tsunamis, robot_cyclones | Catalogues d'événements (jamais retirés) | chaque jour / semaine | oui | archives : seismes/, volcans/, parcs/, gdacs/, eruptions/, seismes_ncei/, tsunamis/, cyclones/ | 1900 → | < 50 Ko |
| robot_carburants | Prix des carburants (France), un point par jour | chaque jour | oui | archives : carburants/ | 12/2026 | ≈ 30 Ko |
| robot_mer | Température de la mer (villes côtières) | chaque jour | oui | archives : mer/ | 12/2026 | ≈ 30 Ko |
| robot_popularite | Lectures Wikipédia mois par mois | chaque mois | oui | archives : popularite/vues.json.gz | 07/2015 | — |
| robot_osm (lieux) | Lieux, horaires, noms, adresses, fermetures | 4 fois par jour | oui (journal des changements) | donnees-lieux-N : lieux/journal-N/AAAA-MM.json.gz | 07/12/2026 | ≈ 100 Ko |
| robot_villes, sauver --principal | Liste des villes, pays (data/villes.json, data/pays.json) | chaque jour | oui (historique git de main) | main | 11/2026 | — |
| Questions, réponses vérifiées, corrections (data/ia-a-verifier.json, corrections.json, cotes-et-routes/qr-*.json) | chaque jour | oui (historique git de main ; un fichier par jour pour C&R) | main | 11/2026 | — |

## Données ÉCRASÉES jusqu'au 16/12/2026 → maintenant archivées par le robot Archiveur (29 thèmes)

| Robot | Donnée (thème de l'archiveur) | Fréquence | Avant | Maintenant (branche archives) | Base | Par jour (est.) |
|---|---|---|---|---|---|---|
| robot_securite | Niveaux de sécurité États-Unis, texte complet (securite) | 4/jour | niveau seul | securite/ | 4 Ko | < 1 Ko |
| robot_conseils | Conseils aux voyageurs du Canada, texte, zones, nouveautés (conseils_canada) | 4/jour | niveau seul | conseils_canada/ | 3,2 Mo | ≈ 50 Ko |
| robot_change | Taux du jour (change_jour) | 4/jour | série BCE | change_jour/ | 0,5 Ko | < 1 Ko |
| robot_meteo | Prévisions à 7 jours (3 109 villes) (previsions) | 4/jour | écrasé | previsions/ | 166 Ko | ≈ 170 Ko |
| robot_urgences | Numéros d'urgence (urgences) | chaque jour | écrasé | urgences/ | 3 Ko | < 1 Ko |
| robot_pratique | Infos pratiques par pays (pratique) | chaque jour | écrasé | pratique/ | 2 Ko | < 1 Ko |
| robot_formalites | Formalités, relevé complet (formalites_jour) | chaque jour | changements seuls | formalites_jour/ | 1 Ko | < 1 Ko |
| robot_cout | Coût de la vie, relevé complet (cout_jour) | chaque jour | séries | cout_jour/ | 24 Ko | < 5 Ko |
| robot_feries | Jours fériés relevés (feries_releves) | chaque jour | années | feries_releves/ | 43 Ko | < 5 Ko |
| robot_visiteurs | D'où viennent les visiteurs (visiteurs) | chaque jour | écrasé | visiteurs/ | 158 Ko | < 20 Ko |
| robot_langues | Langues (langues) | chaque jour | écrasé | langues/ | 21 Ko | < 1 Ko |
| robot_langues_regions (créé le 31/12/2026) | Langue officielle de la ville ou de sa région (langues_regions) | 4/jour (lots), relu tous les 90 jours | archivé dès sa création | langues_regions/ (une clé par ville) | ≈ 0,5 Mo | < 5 Ko |
| robot_langue_signes (créé le 31/12/2026, 2e séance) | Langues des signes de chaque pays (langue_signes) | chaque semaine | archivé dès sa création | langue_signes/ (clé « pays/XX ») | < 20 Ko | < 1 Ko |
| robot_paiements (créé le 01/01/2027, séance de 23 h 15) | Espèces ou carte : paiements numériques, cartes, comptes (Global Findex) et distributeurs (FMI) par pays (paiements) | tous les 30 jours | archivé dès sa création | paiements/ (clé « pays/XX ») | < 50 Ko | < 1 Ko (lisible : fiche « Voir à une date passée », boîte « faut-il des espèces à Tokyo ? ») |
| robot_sepultures (créé le 02/01/2027, séance de 3 h 15) | Cimetières célèbres et personnalités inhumées près de chaque ville (sepultures) | chaque semaine | archivé dès sa création | sepultures/ (clé « villes/<id> ») | ≈ 1 Mo | < 10 Ko (lisible : fiche « Voir à une date passée ») |
| robot_tournages (créé le 02/01/2027, séance de 5 h 15) | Lieux de tournage de films et séries près de chaque ville (tournages) | chaque semaine | archivé dès sa création | tournages/ (clé « villes/<id> ») | ≈ 0,5 Mo | < 10 Ko (lisible : fiche « Voir à une date passée ») |
| robot_avis | Avis (avis) | chaque jour | écrasé | avis/ | < 1 Ko | < 1 Ko |
| robot_agglomerations | Agglomérations (agglomerations) | chaque jour | écrasé | agglomerations/ | 29 Ko | < 1 Ko |
| robot_specialites | Plats et boissons (specialites) | chaque semaine | écrasé | specialites/ | 32 Ko | < 5 Ko |
| robot_notoriete | Notoriété des lieux (notoriete) | chaque jour | écrasé | notoriete/ | 67 Ko | ≈ 10 Ko |
| robot_aeroports | Aéroports proches (aeroports) | chaque jour | écrasé | aeroports/ (gardé le dimanche) | 3,6 Mo | ≈ 15 Ko |
| robot_fetes | Fêtes et festivals par ville (fetes_releves) | 4/jour | festivals vus | fetes_releves/ | 0,7 Mo | ≈ 50 Ko |
| robot_reseaux | Réseaux de transport (reseaux) | 4/jour | écrasé | reseaux/ | 0,2 Mo | ≈ 10 Ko |
| robot_datatourisme | Lieux et événements DATAtourisme (datatourisme) | 4/jour | écrasé | datatourisme/ | 3,0 Mo | ≈ 200 Ko |
| robot_chiffres | Chiffres clés (chiffres) | chaque semaine | écrasé | chiffres/ | 0,7 Mo | ≈ 100 Ko |
| robot_noms | Noms des villes (noms) | 4/jour | écrasé | noms/ | 1,2 Mo | ≈ 20 Ko |
| robot_liens | Vérification des liens (liens) | 4/jour | écrasé | liens/ (gardé le dimanche) | 19 Mo | ≈ 0,5 Mo |
| robot_photos | Photos, crédits, licences (photos) | 4/jour | écrasé | photos/ (gardé le dimanche) | 21 Mo | ≈ 0,3 Mo |
| robot_encyclopedie | Textes Wikipédia (encyclopedie) | 4/jour | écrasé | encyclopedie/ | 34 Mo | ≈ 0,5 Mo |
| robot_guides | Textes Wikivoyage (guides) | 4/jour | écrasé | guides/ | 16 Mo | ≈ 0,3 Mo |
| robot_histoires | Histoires et anecdotes (histoires) | 4/jour | écrasé | histoires/ | 29 Mo | ≈ 0,3 Mo |
| robot_redaction | Textes rédigés (redaction) | chaque nuit | écrasé | redaction/ | 35 Mo | ≈ 0,5 Mo |
| robot_climat | Climat moyen (climat) | 4/jour | écrasé | climat/ | 5,7 Mo | ≈ 20 Ko |
| tous | Journaux des robots (journaux) | chaque passage | écrasé | journaux/ | 19 Ko | ≈ 20 Ko |
| robot_incontournables (créé le 15/12) | Incontournables de chaque ville (incontournables) | 4/jour (1 500 villes) | écrasé jusqu'au 21/12 | incontournables/ (depuis le 21/12/2026) | ≈ 2,5 Mo | ≈ 0,3 Mo |

| robot_osm (créé avant le 16/12, oublié de l'inventaire) | Ambassades et consulats (diplomatie/osm-N.json des branches donnees-lieux-0…3) (diplomatie) | 4/jour | écrasé jusqu'au 29/12 | diplomatie/ (depuis le 29/12/2026), une clé « pays d'accueil/pays représenté » | ≈ 55 Ko | < 1 Ko |
| robot_osm | Lignes et réseaux de transport en commun par ville (transports/osm-N.json, donnees-lieux-0…3) (transports_villes) | 4/jour | écrasé jusqu'au 29/12 | transports_villes/ (depuis le 29/12/2026), une clé par ville | ≈ 0,4 Mo | ≈ 5 Ko |

**Bilan** : 29 données étaient écrasées (dont 9 n'avaient qu'une partie archivée) ; toutes sont archivées depuis le
16/12/2026. 21/12/2026 : le robot Incontournables (créé le 15/12) était encore écrasé → 30e thème. Total des données
suivies : 30 thèmes de l'archiveur + 17 archives thématiques plus anciennes = 47.

## Tailles réelles (mesurées le 21/12/2026 sur les index de la branche archives, 5 premiers jours après la base)

| Thème | Par jour (réel) | Remarque |
|---|---|---|
| datatourisme | ≈ 2,4 Mo | ≈ 1 600 villes changées chaque jour : les événements de l'agenda changent vraiment (90 % des cas) ; 10 % = même liste dans un autre ordre |
| notoriete | ≈ 0,45 Mo | 120 000 lieux relus par jour, nombre de Wikipédia qui bouge |
| previsions | ≈ 0,16 Mo | conforme à l'estimation |
| conseils_canada | ≈ 0,3 à 0,5 Mo les jours de mise à jour | |
| histoires, chiffres | ≈ 2 Mo / 0,65 Mo certains jours | relectures par lots |
| redaction | 14 Mo le 20/12 | **incident** : 12 184 textes réécrits après une copie ratée (voir data/ameliorations.md, 21/12) ; 16 695 textes rétablis le 21/12 |
| autres (25 thèmes) | < 0,05 Mo | souvent « rien de changé » |

Total réel ≈ 3,4 Mo par jour hors incident (≈ 1,2 Go par an, l'estimation haute) : le seuil de 3,3 Go du dépôt
(2,67 Go le 21/12) serait atteint vers **juin 2027**, plus tôt que prévu. **À mettre dans les dépôts de réserve
dix-mille-escales-donnees-3 à -6 (installation depuis la conversation avec Pablo)** : datatourisme (≈ 0,9 Go par an à lui
seul), puis notoriete (≈ 0,16 Go par an) et les bases des textes (encyclopedie, histoires, redaction, guides, photos, liens ≈ 155 Mo).

**29/12/2026 (journée « Dix Mille Escales », séance 2, inventaire repris branche par branche)** : toutes les branches
donnees-* relues fichier par fichier : seules les ambassades et les lignes de transport de robot_osm (branches
donnees-lieux-0…3) étaient encore écrasées → 31e et 32e thèmes de l'archiveur (34 thèmes au catalogue). Les rapports des
robots de contrôle (branche « controles ») gardent leur historique git ; les journaux sont archivés (thème journaux).
Lisibles à une date passée depuis le 29/12/2026 (fiche → « Voir à une date passée » et « Évolution », et boîte à questions
« aéroports près de Lyon le 20 décembre », « évolution des lignes de bus à Lyon ») : aéroports, lignes de transport, réseaux
et vélos, fêtes relevées, photos (crédits), nom français, plats du pays, pourboire et eau, coût de la vie, jours fériés,
entrée avec un passeport français, ambassade et consulats de France, en plus des 11 données déjà lisibles. Restent
lisibles seulement par la page Archives (clé par lieu ou par région, pas par ville) : notoriété, chiffres des lieux,
histoires, DATAtourisme, baignade, liens, langues, visiteurs (régions NUTS), agglomérations, avis.
31/12/2026 : mots utiles (langues) et visiteurs du pays désormais lisibles aussi sur la fiche (« Voir à une date passée »), ainsi que
la nouvelle donnée langues_regions ; restent par la page Archives seulement : notoriété, chiffres des lieux, histoires, DATAtourisme,
baignade, liens, agglomérations, avis, visiteurs par région NUTS.
31/12/2026 (2e séance) : agglomérations (clé par ville) lisibles sur la fiche et par la boîte (« population de l'agglomération de Lyon
le 20 décembre »), ainsi que langue_signes ; restent par la page Archives seulement : notoriété, chiffres des lieux, histoires,
DATAtourisme, baignade, liens, avis (une seule clé « villes »), visiteurs par région NUTS.
31/12/2026 (3e séance) : chiffres des lieux (clé « lieux », filtrée sur la ville) lisibles sur la fiche et par la boîte ; histoire
(h<NN>/<Qid>) et notoriété (lieux/<Qid>) d'un lieu nommé lisibles par la boîte ; restent par la page Archives seulement : DATAtourisme,
baignade, liens, avis (une seule clé « villes »), visiteurs par région NUTS.
31/12/2026 (4e séance) : eaux de baignade (clé « sites », filtrée à 10 km de la ville) et DATAtourisme (clé « villes/<id> » : sites et
agenda des offices de tourisme) lisibles sur la fiche des villes françaises et par la boîte (« agenda de Blaye le 28 décembre ») ;
visiteurs par région NUTS 2 (clé « regions/<code> ») lisibles aussi sur la fiche et par la boîte (« touristes étrangers dans la région de Lyon le
28 décembre ») ; restent par la page Archives seulement : liens (1 million de clés, par adresse web), avis (une seule clé « villes », vide).

01/01/2027 : état des liens (clé par adresse web) lisible par la boîte pour un lieu nommé (« le site du Louvre marchait-il le 30 décembre ? ») ;
plus aucune donnée lisible seulement par la page Archives (avis : clé « villes » toujours vide). Nouvelle donnée : trains de nuit
(robot_osm, clés « nuit:<relation> » de transports/osm-N.json) archivés par le thème transports_villes ; lecture à une date passée
faite le 01/01/2027 (2e séance) : fiche (« Voir à une date passée », un choix par ligne) et boîte (« trains de nuit au départ de Vienne le 30 décembre ? »).

01/01/2027 (4e séance) : journal des lieux (nouveaux lieux, horaires, fermetures) lisible aussi par la boîte (« qu'est-ce qui a changé à Lyon ? », « les horaires du musée X ont-ils changé ? »), 30 changements par ville dans les données.

02/01/2027 (séance de 3 h 15) : nouvelle donnée « sépultures » (robot_sepultures.py, sepultures.json de donnees-base) archivée dès son premier passage (thème « sepultures », clé « villes/<id> »), lisible à une date passée sur la fiche.

02/01/2027 (séance de 7 h 15) : **dépôts de réserve, 1re nuit manquée** : la recopie de 4 h 23 UTC du 02/01 n'a rien écrit dans les 4 dépôts (dernier commit de leur branche archives : 01/01 à 13 h 15 UTC) ; vérification de 6 h 16 UTC : 4 thèmes identiques sur 9 (datatourisme, notoriete, incontournables, encyclopedie, histoires ont de nouveaux fichiers du 01-02/01 pas encore copiés) → compteur de nuits identiques à 0. Aucun retrait tant que deux nuits de suite ne sont pas identiques.

02/01/2027 (séance de 9 h 15) : dépôts de réserve revérifiés à 8 h 20 UTC (git ls-remote, clone sans fichiers) : branches archives de -3 à -6 toujours au 01/01 à 13 h 15 UTC, aucune recopie planifiée n'a tourné ; aucun thème retiré d'ici ; « Pâques » et « Carnavals » : réponses calculées (0 donnée nouvelle, rien à archiver).

02/01/2027 (séance de 10 h 35) : Pablo a ajouté aux 4 dépôts de réserve des recopies de secours toutes les 6 h et relancé la copie (9 h 29 UTC) ; vérification de 9 h 43 UTC : 9 thèmes sur 9 identiques, 1er jour compté ; aucun thème retiré d'ici avant le 2e jour identique. Pèlerinages : réponses calculées, rien à archiver.

02/01/2027 (séance de 12 h 15) : dépôts de réserve relus (git ls-remote) : -6 n'a plus de commit depuis le 01/01 à 13 h 15 UTC parce que ses 3 thèmes (redaction, photos, liens) n'ont pas changé ; le rapport du matin ne le prend plus pour une recopie manquée. Magasins le dimanche et musées gratuits : réponses calculées sur les lieux déjà archivés (0 donnée nouvelle).

## Place

- **01/01/2027 (séance du soir) : dépôts de réserve installés** (14 h 15, conversation avec Pablo) : dix-mille-escales-donnees-3 (datatourisme), -4 (notoriete, incontournables), -5 (encyclopedie, histoires, guides), -6 (redaction, photos, liens), branche « archives » de chacun, recopie chaque nuit à 4 h 23 UTC (.github/workflows/recopier-archives.yml de chacun, sans jeton). 1er passage identique (273, 12, 85, 21, 38, 18, 56, 17, 19 fichiers ; ≈ 256 Mo). Vérification chaque matin : robots/robot_reserve.py (verifier-reserve.yml → journal/reserve.json, branche donnees-reserve). Retrait : robots/robot_retrait_reserve.py (retrait-reserve.yml, verrouillé par data/reserve-retrait.json) garde index.json et 14 jours ici (la réserve vient les chercher) et republie la branche archives en un commit, seule façon de libérer la place. Le site lit ces thèmes dans la réserve d'abord (static/archives.js, RESERVE) ; l'archiveur y relit ses empreintes si son cache est perdu. Ces thèmes font ≈ 90 % des archives du jour (01/01 : incontournables 2,9 Mo et datatourisme 2,7 Mo sur 6,0 Mo) ; plafond de 3,3 Go repoussé vers le 15/02/2027, puis vers mi-mars une fois les anciennes versions effacées par GitHub.
- **01/01/2027 : estimation corrigée.** Le dépôt entier (taille GitHub) est passé de 2 671 Mo (21/12) à 2 882 Mo (01/01) : **≈ 15 Mo par jour** sur 14 jours (régression linéaire), dont ≈ 6 Mo seulement pour la branche archives ; le reste vient des branches de données et des espaces 2 et 3 remplacés à chaque passage (leurs anciennes versions restent comptées). Au plafond de l'archiveur (3,3 Go), atteint **vers le 29/01/2027**, il ne garderait plus que la liste des données changées. Le rapport du matin calcule désormais cette date lui-même (robot_surveillance.py prevision_plafond) et la signale à moins de 45 jours. Contenu atteignable mesuré (taille brute des fichiers, dédoublonnée) : ≈ 3,1 Go, dont espace2 et espace3 ≈ 740 Mo et 9 branches de diagnostic périmées (diag-*, amelioration-diag, chasseur-diag, verif-climat) ≈ 135 Mo.
- 29/12/2026 : dépôt 2,83 Go, branche archives 609 Mo (journal de l'archiveur) ; à ≈ 3,4 Mo par jour, le seuil de 3,3 Go
  serait atteint vers **mi-mai 2027**.
- Dépôt mesuré le 16/12/2026 : 2,51 Go (API GitHub), dont branche archives ≈ 343 Mo (météo 322 Mo).
- Premier passage de l'archiveur (états complets) : ≈ 174 Mo → ≈ 2,7 Go.
- Croissance estimée : archiveur ≈ 3 à 4 Mo par jour (≈ 1,2 Go par an au pire, ≈ 0,5 Go si les textes changent peu) ;
  archives thématiques ≈ 0,6 Mo par jour (≈ 220 Mo par an, dont météo ≈ 150 Mo) + rattrapage NOAA ≈ 120 Mo par année rattrapée.
- **Garde-fous** (robot_archiveur.py) : un thème qui dépasse 3 Mo un jour ne garde que la liste des clés changées (« résumé »)
  et ses valeurs complètes le dimanche ; 8 Mo maximum par passage ; au-delà de 3,3 Go pour le dépôt, tout passe en résumé
  et le journal le signale (rapport du matin) → les thèmes lourds (textes, photos, liens) iront dans les dépôts de réserve
  `dix-mille-escales-donnees-3` à `-6` (installation depuis la conversation avec Pablo).
- À ce rythme, le seuil de 3,3 Go serait atteint vers l'automne 2027 au pire : à surveiller au point mensuel sur la place.

## Ce qui reste (hors de portée de cette tâche)

- Eaux de baignade : France collectée et archivée depuis le 21/12/2026 (robot_baignade.py, thème « baignade ») ; reste de l'Europe : sources de l'EEA inaccessibles depuis GitHub.
- Pourboire et eau du robinet par pays : archivés depuis le 21/12/2026 (thème « pourboire_eau »).
- Dépôts de réserve : robot prêt à installer (outils/reserve/recopier-archives.yml) et lecture déjà branchée sur le site.
- Lieux OpenStreetMap complets (≈ 800 Mo, 4 branches) : seul le journal des changements est gardé ; un instantané mensuel
  complet devra aller dans un dépôt de réserve.
- Cotes & Routes : fait dans son dépôt (archiveur.yml, branche « archives », 3 075 données suivies le 21/12/2026).
- Déplacement des archives vers les dépôts de réserve (chantier « Débordement ») : datatourisme d'abord (voir « Tailles réelles »).
- Lisible à une date passée depuis le 21/12/2026 : textes rédigés, fiche encyclopédique, guide Wikivoyage et incontournables
  (fiche → Formalités et sécurité → « Voir à une date passée »), en plus des 7 données du 16/12.
