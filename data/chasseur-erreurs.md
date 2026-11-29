# Journal du chasseur d'erreurs

Tâche quotidienne : trouver les erreurs du site et les corriger à leur source. Ce journal sert à faire tourner les
vérifications d'un jour à l'autre (pays, types d'information) sans refaire les mêmes.

Outils :
- `robots/robot_controle.py` (workflow `.github/workflows/controle.yml`, chaque jour à 6 h 20 UTC) : contrôles sans IA,
  rapport dans `journal/controle.json` (branche `donnees-controle`). `--demo` vérifie que chaque contrôle trouve son erreur.
- `data/corrections.json` : corrections locales vérifiées à la main quand Wikidata/Wikipédia se trompe (appliquées par build.py).

## Rotation prévue

| Jour | Fiches de villes (≈ 20) | Lieux célèbres (≈ 15) | Questions (≈ 15) |
|---|---|---|---|
| 28/11/2026 | Afrique + Amérique du Sud | monuments très connus (monde) | types variés (visa, heure, climat, prix, langue, hauteur) |
| 29/11/2026 | Asie (fait) | sites antiques + Asie (fait) | jours fériés, change, sécurité, prises (fait) |
| prochain | Europe (hors France) | gares, aéroports, stades (fréquentation, capacité) | comparaisons de villes, alentours |
| ensuite | France et outre-mer | musées, cathédrales (France) | questions de lecteurs (reponses.json) |
| ensuite | Amérique du Nord, Océanie | ponts, tours, gratte-ciel | lieux ambigus, homonymes |

## 2026-11-28 (premier passage)

Vérifié : 20 fiches (Dakar, Abidjan, Nairobi, Addis-Abeba, Casablanca, Tunis, Accra, Lagos, Kinshasa, Johannesbourg, Lima,
Bogota, Quito, Buenos Aires, Montevideo, La Paz, Asunción, Caracas, Antananarivo + Phoenix/Denver), 17 lieux célèbres
(Grande Muraille, Sainte-Sophie, Central Park, Big Ben, porte de Brandebourg, Tower Bridge, Times Square, Chichén Itzá,
Acropole, Notre-Dame de Paris, Opéra de Sydney, Saint-Basile, Taj Mahal, Angkor Vat, Sagrada Família, tours Petronas,
Colisée, statue de la Liberté, pyramide de Khéops), 41 questions sur une copie locale du site (Playwright), l'issue
« Robot testeur » n° 13 (4 réponses à revoir), et toutes les données avec le nouveau robot de contrôle.
Signalements des visiteurs : aucun en attente.

Erreurs trouvées et corrigées :
1. **Climat de 60 210 villes faux** (NASA POWER) : T2M_MAX/T2M_MIN sont les extrêmes du mois, pas les moyennes
   (Calcutta 3 °C la nuit en janvier, Jeddah 48 °C en juillet). Vérifié par une requête de diagnostic depuis GitHub
   (T2M_MAX_AVG est aussi un extrême). robot_climat calcule maintenant moyenne ± écart jour/nuit / 2 (T2M, T2M_RANGE),
   période 2001-2025 ; les anciennes normales sont masquées par build.py et recalculées en priorité (≈ 4 jours).
2. **Page d'accueil : boîte à questions cassée** depuis le déménagement des données vers le deuxième espace
   (« Impossible de charger la fiche ») : templates/accueil.html n'avait pas le relais ESPACE2_JS. Ajouté par build.py.
3. **Altitudes en pieds affichées en mètres** (Phoenix « 1 086 m » au lieu de 331 m ; Highlands Ranch 5 920 m) et
   superficies en miles carrés, nulles ou négatives : robot_encyclopedie convertit les unités Wikidata ; les anciennes
   valeurs des pays concernés sont masquées et relues en priorité ; build.py écarte altitudes > 5 100 m et superficies ≤ 0.
4. **Boîte à questions, lieux célèbres** : « Monument de la Paix à Washington » répondait le Washington Monument
   (mots dans le désordre), « Saut de la Cuve à Épinal » le Saut des Cuves de Gérardmer, « Sa Perda Pinta » introuvable
   (premier mot de 2 lettres), et « hauteur de X à Nuoro » répondait l'altitude de Nuoro. Corrigé dans questions.js.
5. **204 biographies de personnes** affichées comme histoire d'un lieu (statue étiquetée avec le Wikidata de la
   personne : « Gandhi, hauteur 1,64 m ») : écartées par build.py (est_biographie).
6. **Dates avant J.-C. sans signe moins** (Erebouni « 782 », Skara Brae « 3180 »…) : 46 remises au bon signe par build.py.
7. **Dates au siècle près lues comme une année** (Angkor Vat « 1200 » pour XIIᵉ siècle) : robot_histoires ignore
   désormais les dates de précision siècle/millénaire.
8. **Langues des pays** : GeoNames donnait les langues parlées même minoritaires (Qatar « arabe, espagnol »,
   Argentine « anglais, italien ») et l'Afrique du Sud perdait l'anglais : langues officielles du CLDR (robot_villes,
   data/pays.json mis à jour).
9. **22 000 sites web de lieux** non affichés car écrits sans « https:// » : complétés par build.py.
10. **« null »** dans la colonne « Jours de pluie » des fiches construites par fiche.js.
11. Corrections locales (data/corrections.json) : Colisée (construction 70, inauguration 80), statue de la Liberté
    (Bartholdi et Eiffel, pas Viollet-le-Duc), pyramide de Khéops (2560 av. J.-C.), Angkor Vat (1113).
12. Dates « construction · ouverture » affichées séparément (tour Eiffel 1887 · 1889) au lieu d'une « date » ambiguë.

Reste à faire (prochains passages) :
- Vérifier le premier rapport du robot de contrôle (journal/controle.json, branche donnees-controle) et ses fausses alertes.
- Suivre le recalcul du climat NASA (alerte « climat_a_recalculer ») et la relecture des altitudes des États-Unis.
- 16 doublons de villes GeoNames (Kāshān, Texarkana, Benito Juárez…) : choisir quelle fiche garder.
- Dhekelia rattachée au Royaume-Uni (base souveraine à Chypre : c'est juste, alerte à exclure du contrôle).
- ≈ 970 résumés Wikipédia qui finissent sans point (coupés ?) : voir comment robot_encyclopedie les découpe.
- Dates de précision siècle déjà enregistrées (avant la correction du robot) : repérer les années rondes suspectes.
- Formalités : « eta » pour la Côte d'Ivoire (passeport français) à vérifier sur France Diplomatie.
- Prix estimés (café « ≈ 2 € » à Lisbonne) : méthode d'estimation à revoir.

## 2026-11-29

Vérifié : 26 fiches d’Asie (Tokyo, Kyoto, Osaka, Pékin, Xi'an, Shanghai, Hong Kong, Séoul, Taipei, Bangkok, Chiang Mai,
Hanoï, Hô Chi Minh-Ville, Phnom Penh, Siem Reap, Vientiane, Kuala Lumpur, Singapour, Jakarta, Manille, New Delhi, Agra,
Bombay, Katmandou, Colombo, Oulan-Bator : formalités, climat, fondation, langues, monnaie, sécurité, budget), 35 lieux
célèbres (21 sites antiques + 14 monuments d’Asie), 30 questions sur une copie locale du site (Playwright),
static/reponses.json (1 réponse, juste), le rapport du robot de contrôle (3 662 alertes) et toutes les données
avec le robot de contrôle amélioré. Signalements des visiteurs : aucun. Pas de nouvelle issue « Robot testeur ».

Erreurs trouvées et corrigées :
1. **Prises électriques** : Wikidata ne nomme « type X » que quelques prises ; 209 pays restaient sans type et la boîte
   à questions répondait « Vos prises françaises conviennent » pour le Japon, les États-Unis, le Royaume-Uni…
   robot_pratique complète avec la table IEC (version 2, relancé la nuit prochaine) ; questions.js ne conclut plus
   rien quand la liste est vide.
2. **Thaïlande : exemption de visa passée de 60 à 30 jours le 15/09/2026** (Passport Index Data encore à 60) ;
   Sri Lanka : ETA à demander avant le départ (et non visa à l'arrivée). Corrections dans robot_formalites.
3. **« Fondation » des villes = date de la municipalité moderne** (1 164 villes japonaises « fondées » en 1889 ou après
   une fusion ; Kyoto 1889, Taipei 1967, Hong Kong 1997) : libellé « Statut actuel depuis » pour JP, KR, CN, TW, HK, MO,
   VN, TH, PH, ID, IN quand la date est au jour près et ≥ 1850 ; Kyoto 794 et Hô Chi Minh-Ville 1698 en correction locale
   (nouvelle rubrique « villes » de data/corrections.json, clé GeoNames).
4. **Résumés Wikipédia terminés par « Portail des Philippines »**, un titre de section seul (« Histoire ») ou une adresse
   d'image : nettoyés par build.py et robot_encyclopedie (≈ 300 résumés, 54 sections).
5. **Jours fériés en écriture coréenne, chinoise…** (« 크리스마스 ») dans la boîte à questions et les fiches légères :
   nom français (Noël, Nouvel An lunaire…) ou nom anglais suivi du nom local.
6. **Liens « Site » cassés sur les pages des grandes villes** : courriels, téléphones ou noms pris pour une adresse web
   (« alem-tejo@sapo.pt ») ; « https://www. instagram.com » réparé. build.py les retire.
7. **Dates de lieux célèbres au siècle près enregistrées avant le 28/11** (Pétra « 800 », Parthénon « 500 av. J.-C. »,
   théâtre d'Orange « 100 av. J.-C. · ouverture 50 ») : corriger_dates.py version 2 relit la précision dans Wikidata et
   retire ou remplace ces dates (relance automatique, 40 min par nuit).
8. Corrections locales (data/corrections.json) : armée de terre cuite (210 av. J.-C., pas « 248 »), Teotihuacan
   (100 av. J.-C.), Pétra (date retirée), Parthénon (447-438 av. J.-C.), théâtre d'Orange (dates retirées),
   Göbekli Tepe (9300 av. J.-C., pas « 9999 »), Panthéon de Rome (« 30 millions de visiteurs » retiré), Taipei 101
   (1999 · 2004), Tokyo Skytree (2008 · 2012), Cité interdite (1406 · musée 1925), Fort Rouge (1639 · 1648),
   mont Fuji (3 776 m). build.py accepte « null » pour retirer une valeur fausse.
9. Outre-mer pour le passeport français (Guyane, Saint-Barthélemy… absents de la source) : « Territoire français ».

Robot de contrôle amélioré : seuil du climat porté à 49,5 °C (18 fausses alertes Ahvaz/Bassora, valeurs réelles),
2 janvier chômé reporté au lundi (Albanie : fausse alerte), Dhekelia/Akrotiri exclus, résumés comptés après nettoyage,
nouveau contrôle « pratique » (prises, tension) et « formalites » (valeurs inconnues, pays sans formalité) ;
5 questions types ajoutées (tests/questions.json : prises Osaka, jours fériés Séoul, visa Bangkok, armée de terre cuite,
Taipei 101).

Reste à faire (prochains passages) :
- Pluies du climat ERA5 surestimées en montagne et en Europe (Katmandou 2 700 mm/an au lieu de ≈ 1 500, Paris 870 au
  lieu de 640, Lima 49 au lieu de 16) : chercher une source de normales de stations (ou une correction) ; à expliquer
  sur la page du climat en attendant.
- Prix estimés (café ≈ 1,9 € à Séoul, ≈ 2 € à Lisbonne) : méthode d'estimation à revoir (déjà noté le 28/11).
- 23 territoires sans formalité pour le passeport français (Porto Rico, Gibraltar, Curaçao, îles Vierges…).
- Vérifier demain que robot_pratique (v2) a rempli les prises et que corriger_dates (v2) a tourné sans erreur SPARQL.
- Toujours en attente : 16 doublons de villes GeoNames, ≈ 730 résumés sans point final (souvent justes), lieux
  linéaires trop loin (Grande Muraille rattachée à Pékin à 877 km : point central du tracé).
- Cité interdite : 15 millions de visiteurs (chiffre 2019 ?) à revoir ; Lotte World Tower 555,7 m (554,5 m officiels ?).
