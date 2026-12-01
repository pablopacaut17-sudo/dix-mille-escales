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
| 30/11/2026 | Europe (hors France) (fait) | stades, gares, ponts d'Europe (fait) | comparaisons de villes, alentours, rayon (fait) |
| chaque jour | populations (rapport « populations ») | | « combien d’habitants à … » (1 ou 2) |
| 01/12/2026 | France et outre-mer (fait) | musées, cathédrales, monuments de France (fait) | France, outre-mer, homonymes (fait) |
| ensuite | Amérique du Nord, Océanie | ponts, tours, gratte-ciel | questions de lecteurs (reponses.json) |
| ensuite | Moyen-Orient, Asie centrale, Caraïbes | parcs nationaux, sites naturels | lieux ambigus, prix, budget |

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

## 2026-11-30

Vérifié : 22 fiches d’Europe (Berlin, Madrid, Rome, Budapest, Stockholm, Prague, Oslo, Dublin, Amsterdam, Zagreb, Helsinki,
Tallinn, Ljubljana, Dubrovnik, Lisbonne, Paris, Lyon, Marseille, Valette, Sofia, Belgrade, Bruxelles : identité, fondation,
climat, ensoleillement) + formalités et alertes de sécurité de 23 pays d’Europe, 34 lieux célèbres (stades, gares, ponts :
Anfield, Old Trafford, Wembley, Vélodrome, Stade de France, Camp Nou, San Siro, stades olympiques de Montréal, Athènes,
Munich, Helsinki, Amsterdam, Stockholm, Kiev ; gares de Berlin, Atocha, Helsinki ; Tower Bridge, pont Charles, Rialto,
Atomium, Manneken-Pis, Pont du Gard…), 50 questions sur une copie locale complète du site (Playwright), static/reponses.json
(1 réponse), l’issue « Robot testeur » n° 15 et son commentaire (5 alertes), le rapport du robot de contrôle (3 673 alertes).
Signalements des visiteurs : aucun.

Erreurs trouvées et corrigées :
1. **Heures de soleil fausses sur tout le site** : « sunshine_duration » de l’archive ERA5 (Open-Meteo) 30 à 90 % trop
   élevé (Paris ≈ 2 880 h/an au lieu de ≈ 1 660 ; Dublin 10,2 h par jour en juillet au lieu de 5 à 6 ; Helsinki 14 h).
   build.py masque ces heures (colonne retirée du tableau, boîte à questions muette sur le soleil) ; la page de Lisbonne,
   rédigée à la main, garde ses vraies valeurs. Page d’accueil : « heures de soleil » remplacé.
2. **Grandes villes rattachées à un élément Wikidata secondaire, sans article Wikipédia** : 3 754 villes de plus de
   50 000 habitants sans résumé, altitude ni superficie (Madrid → « Ville de Madrid » Q116170766, Shenzhen, Singapour,
   Bamako, Belo Horizonte, Nuremberg, Málaga, Bakou…). robot_encyclopedie cherche l’élément de même nom à moins de 20 km
   avec un article en français (le plus d’articles l’emporte), 600 fiches par nuit, choix gardé dans
   encyclo/_qid_force.json. Testé depuis GitHub Actions sur 12 villes : Madrid → Q2807, Shenzhen → Q15174, Singapour → Q334,
   Bamako → Q3703, Salvador → Q36947, Nuremberg → Q2090… tous justes.
3. **Prises électriques** : 60 pays encore sans type après la v2 (Afghanistan, Moldavie, Yémen, Guyana, Samoa, Macao…) :
   table IEC complétée (robot_pratique v3). La boîte à questions répondait « types non renseignés » pour Chisinau.
4. **Boîte à questions** : « Fréquentation de la gare du Nord » recevait la réponse rédigée sur la gare de Lyon (2 mots
   sur 3 en commun) ; « Que faire autour de Barcelone ? » (exemple de la page d’accueil !) donnait un rayon de 1 km autour
   du centre au lieu des alentours ; « autour de mon hôtel » prenait un établissement appelé « Hotel Hotel » ; Paris-Sydney
   « vol direct 21 h 10 » (aucun vol sans escale). Corrigé dans questions.js.
5. **Géorgie** : séjour sans visa d’un an (365 jours), pas « 360 » (robot_formalites).
6. Corrections locales (data/corrections.json) : Anfield ouvert en 1884 (pas 1885), stade Vélodrome (Henri Ploquin ;
   Buffi = rénovation 1998), stade olympique de Montréal (1973 · 1976, pas « 1987 », date de la tour), stade olympique
   d’Athènes (Calatrava = toit de 2004), Stockholm (vers 1250, première mention 1252 ; pas « 1187 »), Budapest
   (« Réunion de Buda, Pest et Óbuda » le 17/11/1873, pas une fondation).
7. Robot testeur : fausses alertes d’arrondi (SuperSplash 24,05 m, Mil Mi-8 5,65 m, menhir 3,85 m : Python arrondit au
   pair, le site au-dessus) ; tests/testeur.py accepte les deux arrondis.

Robot de contrôle amélioré : nouveau contrôle « encyclopedie_sans_article » (villes de plus de 100 000 habitants dont la
fiche n’a pas d’article Wikipédia, les plus peuplées d’abord) pour suivre le rattachement ; démo complétée (Madrid).

Reste à faire (prochains passages) :
- Ensoleillement : trouver une source fiable (normales de stations, ou correction calibrée) pour le réafficher.
- Populations : Pablo veut **la ville et l’agglomération** (30/11). Fait le soir même : population de la ville tirée de
  Wikidata (P1082, datée ; robot_encyclopedie, ≈ 20 min par nuit pour les fiches déjà faites), chiffre GeoNames présenté
  comme agglomération quand il dépasse la ville de plus de 20 % (Oslo 711 300 en 2023, ≈ 1 083 000 avec l’agglomération).
  Agglomérations (accord de Pablo, 30/11 au soir) : robots/robot_agglomerations.py, ONU World Urbanization Prospects
  2018 (1 860 agglomérations de plus de 300 000 habitants, projection de l’année, copie Zenodo 10475196, CC BY 3.0 IGO),
  lancé avec les robots « base » (tous les 90 jours). Testé depuis GitHub : 1 799 rattachées (Paris ≈ 11,4 M, Lyon 1,8 M,
  Tokyo 37 M, Osaka « Kinki » 18,9 M) ; 52 sans ville du guide (petites villes chinoises). En Chine, GeoNames donne la
  préfecture (Chongqing 22 M > agglomération 18,5 M) : l’agglomération n’est alors pas affichée.
  Contrôle quotidien : robot_controle « populations » (population Wikidata écartée ou datée d’avant 2000) ; à relire
  chaque jour avec le rapport.
- Alentours des grandes villes trop proches et peu parlants (Munich : « Museum Peter Gehring » à 7,5 km ; Barcelone :
  sentiers à 7,8 km) au lieu des vraies excursions (Neuschwanstein, Montserrat…) : revoir la sélection des alentours.
- Grands chiffres des lieux (robot_chiffres) : aucun passage enregistré → pas de capacité des stades ni de fréquentation
  des gares (« capacité du Stade de France » : le site le dit honnêtement).
- Vérifier demain : prises (v3) remplies, Géorgie 365 jours, premières villes rattachées par le nom (journal
  encyclopedie : « rattachees_par_le_nom ») et baisse de l’alerte « encyclopedie_sans_article ».
- Branche « chasseur-diag » (diagnostic du 30/11) à supprimer : la suppression n’est pas permise depuis cette session.
- Toujours en attente : 16 doublons GeoNames, 23 territoires sans formalité, pluies ERA5 surestimées, prix estimés.

## 2026-12-01

Vérifié : 31 fiches de France et d’outre-mer (Toulouse, Nice, Nantes, Strasbourg, Bordeaux, Montpellier, Lille, Rennes,
Reims, Angers, Dijon, Grenoble, Nîmes, Clermont-Ferrand, Avignon, Colmar, Annecy, Ajaccio, Bastia, Biarritz, Carcassonne,
Chamonix, Saint-Denis de La Réunion, Saint-Pierre, Nouméa, Fort-de-France, Cayenne, Mamoudzou, Papeete, Pointe-à-Pitre,
Saint-Pierre-et-Miquelon : population, fondation, altitude, superficie, jours fériés, formalités), les 49 arrondissements
de Paris, Lyon et Marseille, 27 lieux célèbres de France (avec la tour Eiffel) (Louvre, Orsay, Orangerie, Rodin, cathédrales de Chartres, Reims,
Amiens, Strasbourg, Rouen, Bourges, Beauvais, Albi, Sacré-Cœur, Sainte-Chapelle, basilique Saint-Denis, Arc de triomphe,
Panthéon, Invalides, Versailles, Chambord, Cité de Carcassonne…), 50 questions sur une copie locale complète du site
(Playwright, 69 441 pages, 824 Mo), static/reponses.json (2 réponses), le rapport du robot de contrôle du 30/11 (3 673 alertes),
les « à vérifier » d’hier (prises v3 : il ne reste que 15 codes sans pays réel ; Géorgie 365 jours ; 355 villes rattachées
par le nom cette nuit). Signalements des visiteurs : aucun. Pas de nouvelle issue « Robot testeur » (le contrôle et le
testeur de ce matin n’avaient pas encore tourné).

Erreurs trouvées et corrigées :
1. **Arrondissements de Paris rattachés à une place ou un quartier** : « Paris 09 Opéra » affiché « place de l’Opéra »
   (57 000 habitants, résumé d’une place), « Paris 04 » = place de l’Hôtel-de-Ville, Paris 18 = Montmartre, Paris 20 =
   Ménilmontant, Paris 17 = Batignolles : ces éléments Wikidata portent le même identifiant GeoNames et ont plus d’articles.
   robot_noms version 2 lit la description et fait passer places, buttes, gares… après, les arrondissements et communes
   devant (toutes les villes relues une fois, ≈ 2 nuits) ; build.py refuse un nom français qui commence par « place »,
   « rue », « gare »… Même défaut pour ≈ 250 villes rattachées à une **gare** (Gallarate « gare ferroviaire italienne »,
   Guaianases, Airoli, Highland…) : robot_encyclopedie les rattache par le nom, comme les fiches sans article.
2. **« Fondation » = date de création ou de fusion de la commune** en France et en Europe (Dunkerque « 9 décembre 2010 »,
   Mamoudzou et toutes les communes de Mayotte « 31 mars 2011 » = départementalisation, Cherbourg 2000, Marseille 1er
   « 1946 ») : libellé « Statut actuel depuis » étendu à la France, l’outre-mer et 18 pays d’Europe.
3. **Boîte à questions** : « Quelle monnaie à Papeete ? » répondait le théâtre de « La Monnaie » à Bruxelles ;
   « Combien coûte un café à Bordeaux ? » répondait l’adresse du bar « DS Café » ; « hauteur de la cathédrale de Chartres »
   introuvable (titre « Notre-Dame de Chartres ») ; « Quand a été construit l’Arc de triomphe ? » répondait la ville
   d’**Ete (Nigeria)** (« a été ») ; « Quel temps en été à Rome ? » donnait les prévisions de la semaine. Corrigé dans
   questions.js (franc CFP, budget, 113 m, 1806 · 1836, climat de juin à août ; hémisphère sud inversé).
4. **Cathédrale d’Amiens donnée à Albert** (à 28 km), King’s College Chapel à Saint Neots, citadelle d’Amiens à Albert… :
   un lieu célèbre trouvé seulement « aux alentours » d’une ville à plus de 15 km est rattaché à la ville du guide la plus
   proche (build.py, rattacher_celebres_proches : 7 456 lieux sur 60 859 changent de ville, vérifiés par échantillon).
5. **Jours fériés** : La Réunion (20 décembre), Mayotte (27 avril), Saint-Barthélemy, Saint-Martin et Saint-Pierre-et-Miquelon
   n’avaient aucun jour férié (absents de Nager.Date) : calculés par robot_feries ; Alsace-Moselle (Strasbourg, Metz, Colmar,
   Mulhouse…) : Vendredi saint et 26 décembre ajoutés par build.py (département lu dans la description Wikidata).
6. **Côte d’Ivoire** : visa obligatoire à demander en ligne (e-visa, remis à l’arrivée), pas une « autorisation électronique
   type ESTA » (robot_formalites).
7. Corrections locales (data/corrections.json) : Louvre ≈ 9 millions de visiteurs en 2025 (pas 5,16 millions), Arc de
   triomphe 1806 · 1836 (pas « construction 1836 »), Panthéon 1758 · 1790, Invalides 1671 · 1674, musée Rodin ouvert en 1919
   (pas 2018), cathédrale de Reims commencée en 1211, cathédrale de Rouen (« ouverture 1876 » = flèche, retiré), cathédrale
   d’Amiens 7 700 m² (pas 15 400), tour Eiffel 330 m depuis 2022 (pas 324), Cayenne (altitude 143 m = point culminant, retirée).

Robot de contrôle amélioré : arrondissements en double sous deux noms (« Paris 13 Gobelins » / « Paris 13e Arrondissement »,
4 paires à Paris) et villes rattachées à une place, une gare, une avenue… (« encyclopedie_mauvais_element », 255 alertes) ;
démo complétée.

Reste à faire (prochains passages) :
- 4 arrondissements de Paris en double (10e à 13e, fiches GeoNames 128086xx) : décider lesquelles garder (aucun mécanisme
  pour retirer une ville sans casser ses adresses).
- Vérifier demain : robot_noms v2 (journal noms : « changements »), arrondissements de Paris renommés, baisse de
  « encyclopedie_mauvais_element », Côte d’Ivoire « e-visa », jours fériés de La Réunion et Mayotte.
- « Que voir à Lyon ? » commence par une boutique de souvenirs (ordre alphabétique) : mettre les lieux célèbres d’abord.
- Notre-Dame de Paris « 13,6 millions de visiteurs » (avant l’incendie ?) ; basilique Saint-Denis « architecte : Suger »
  (abbé commanditaire) ; Sacré-Cœur introuvable sans « basilique » ni « Montmartre » dans la question.
- Formalités des DOM pour les passeports belge, suisse et canadien : « Information non disponible ».
- Toujours en attente : 16 doublons GeoNames, 23 territoires sans formalité, pluies ERA5 surestimées, ensoleillement,
  prix estimés, alentours des grandes villes, branche « chasseur-diag » à supprimer.
