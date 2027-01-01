#!/usr/bin/env python3
"""
Robot Encyclopédie : l'histoire et l'identité de chaque ville.

Sources :
  - Wikidata (licence CC0) : date de fondation, anciens noms, surnoms, fondateur, événements datés,
    altitude, superficie, fleuve ou mer, maire actuel, villes jumelées, site officiel, photo,
    blason, drapeau, sites du patrimoine mondial de l'UNESCO, personnalités nées dans la ville ;
  - Wikipédia en français (licence CC BY-SA 4.0) : résumé et grandes sections de l'article
    (Histoire, Géographie, Patrimoine, Culture, Gastronomie, Économie, Sport, Transports) ;
  - Wikimedia Commons : auteur et licence de chaque photo, pour les créditer correctement.

Rythme : villes phares tous les 30 jours, intermédiaires tous les 90 jours, autres tous les 180 jours.
Les textes de Wikipédia sont affichés avec leur source et un lien, comme l'exige leur licence.

  python3 robots/robot_encyclopedie.py --max-villes 300
  python3 robots/robot_encyclopedie.py --ville lisbonne-pt
  python3 robots/robot_encyclopedie.py --demo
"""
import argparse, json, math, re, time, urllib.parse
from datetime import datetime
import commun as c

SPARQL = "https://query.wikidata.org/sparql"
WIKIDATA = "https://www.wikidata.org/w/api.php"
WIKIPEDIA = "https://fr.wikipedia.org/w/api.php"
COMMONS = "https://commons.wikimedia.org/w/api.php"
FREQUENCE = {"phare": 30, "intermediaire": 90, "autre": 240}
VERSION_UNITES = 2   # fiches refaites avec la conversion des unités (28/11/2026)
UNITES_LONGUEUR = {"Q11573": 1, "Q3710": 0.3048, "Q828224": 1000, "1": 1}          # mètre, pied, kilomètre
UNITES_SURFACE = {"Q712226": 1, "Q25343": 1e-6, "Q35852": 0.01, "Q232291": 2.589988, "Q81292": 0.00404686, "Q857027": 9.2903e-8}
PAYS_PIEDS = {"US", "PR", "GU", "VI", "AS", "MP", "UM", "LR", "MM", "GB", "CA", "BS", "BZ", "KY", "BM", "TC", "VG", "AG"}
MAX_RATTACHER = 600  # fiches sans article Wikipédia relues par nuit (voir meilleur_element)
LONGUEUR = {"phare": 14000, "intermediaire": 5000, "autre": 2000}  # caractères max par section
SECTIONS = {  # rubrique du guide -> mots qui peuvent ouvrir la section dans l'article Wikipédia
    "histoire": ("histoire", "historique"),
    "geographie": ("géographie", "situation", "climat", "site"),
    "patrimoine": ("patrimoine", "monuments", "lieux et monuments", "architecture", "urbanisme"),
    "culture": ("culture", "vie culturelle", "arts", "musique", "littérature", "cinéma", "religion"),
    "gastronomie": ("gastronomie", "cuisine", "spécialités culinaires"),
    "economie": ("économie", "activités économiques", "tourisme"),
    "sport": ("sport", "sports"),
    "transports": ("transports", "transport", "voies de communication"),
}


def sparql(requete):
    brut = c.http(SPARQL + "?" + urllib.parse.urlencode({"query": requete, "format": "json"}), delai=20)
    return json.loads(brut)["results"]["bindings"] if brut else None


def api(base, **params):
    params.update(format="json", formatversion=2)
    brut = c.http(base + "?" + urllib.parse.urlencode(params), delai=15)
    return json.loads(brut) if brut else None


def qid_de(uri):
    return uri.rsplit("/", 1)[-1]


# ---------- 1. Correspondance GeoNames -> Wikidata (une fois pour toutes) ----------
def par_nom(v):
    """Recherche l'élément Wikidata d'une ville par son nom, en vérifiant qu'il est à moins de 20 km de ses coordonnées."""
    rep = api(WIKIDATA, action="wbsearchentities", search=v.get("qid_recherche") or v["nom_local"], language="en", type="item", limit=7)
    ids = [x["id"] for x in (rep or {}).get("search", [])]
    if not ids:
        return ""
    rep = api(WIKIDATA, action="wbgetentities", ids="|".join(ids), props="claims")
    for q in ids:
        cl = (rep or {}).get("entities", {}).get(q, {}).get("claims", {})
        for val, _, _ in valeurs(cl, "P625"):
            if isinstance(val, dict) and "latitude" in val:
                t = 0.0174533
                dx = (val["longitude"] - v["lon"]) * 111.32 * abs(__import__("math").cos(v["lat"] * t))
                dy = (val["latitude"] - v["lat"]) * 110.57
                if (dx * dx + dy * dy) ** 0.5 < 20:
                    return q
    return ""


# Rattachement par le nom : en Espagne, en Chine, au Brésil… l'identifiant GeoNames d'une grande ville est souvent porté
# par un élément Wikidata secondaire, sans article Wikipédia (Madrid → « Ville de Madrid » Q116170766, Shenzhen,
# Singapour, Bamako, Belo Horizonte…), et l'élément principal n'a pas d'identifiant GeoNames : la fiche n'avait ni
# résumé, ni altitude, ni superficie (3 754 villes de plus de 50 000 habitants, chasseur d'erreurs, 30/11/2026).
# Quand la fiche sort sans article Wikipédia, le robot cherche l'élément qui porte le même nom, à moins de 20 km, avec
# un article en français, et garde celui qui a le plus d'articles. Le choix est noté dans encyclo/_qid_force.json
# (« » = cherché sans succès) pour que la correspondance du robot Noms ne le défasse pas.
def norm_nom(s):
    import unicodedata
    s = unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "", s)


def meilleur_element(v, actuel):
    noms = {norm_nom(x) for x in [v["nom"], v.get("nom_local"), *(v.get("alts") or [])[:40]] if x and norm_nom(x)}
    ids = []
    for nom in dict.fromkeys(x for x in (v["nom"], v.get("nom_local")) if x):
        for lang in ("fr", "en"):
            rep = api(WIKIDATA, action="wbsearchentities", search=nom, language=lang, type="item", limit=10)
            ids += [x["id"] for x in (rep or {}).get("search", []) if x["id"] not in ids and x["id"] != actuel]
    meilleur, n_max = "", 0
    for i in range(0, min(len(ids), 40), 20):
        rep = api(WIKIDATA, action="wbgetentities", ids="|".join(ids[i:i + 20]), props="claims|sitelinks")
        for q, e in ((rep or {}).get("entities") or {}).items():
            sl = e.get("sitelinks") or {}
            if not (sl.get("frwiki") or {}).get("title"):
                continue
            titres = {norm_nom(re.sub(r"\s*[(,].*$", "", sl[k]["title"])) for k in ("frwiki", "enwiki") if sl.get(k)}
            if not titres & noms:
                continue
            proche = False
            for val, _, _ in valeurs(e.get("claims") or {}, "P625"):
                if isinstance(val, dict) and "latitude" in val:
                    dx = (val["longitude"] - v["lon"]) * 111.32 * abs(math.cos(math.radians(v["lat"])))
                    dy = (val["latitude"] - v["lat"]) * 110.57
                    proche = proche or (dx * dx + dy * dy) ** 0.5 < 20
            if proche and len(sl) > n_max:
                meilleur, n_max = q, len(sl)
    return meilleur


# Élément qui n'est pas la ville mais une gare, une place, une avenue… portant le même identifiant GeoNames
# (Gallarate → « gare ferroviaire italienne », « Paris 09 Opéra » → place de l'Opéra) : à rattacher par le nom,
# comme une fiche sans article (chasseur d'erreurs, 01/12/2026).
SECONDAIRE = re.compile(r"^(gare|station|place|avenue|rue|boulevard|square|parc|jardin|pont|butte)\b", re.I)


def mal_rattachee(fiche):
    return not fiche.get("wikipedia") or bool(SECONDAIRE.match(fiche.get("description") or ""))


DEBUT = time.monotonic()  # le temps de travail compte dès le lancement (limite de 6 h des machines de GitHub)
LIMITE_S = [300 * 60]


def temps_ecoule():
    return time.monotonic() - DEBUT > LIMITE_S[0]


def correspondances(villes):
    table = c.lire("encyclo/_qid.json", {})
    manquants = [str(v["id"]) for v in villes if str(v["id"]) not in table]
    par_id = {str(x["id"]): x for x in villes}
    for i in range(0, len(manquants), 200):
        lot = manquants[i:i + 200]
        rep = sparql("SELECT ?gn ?item WHERE { VALUES ?gn { %s } ?item wdt:P1566 ?gn . }" % " ".join(f'"{g}"' for g in lot))
        if rep is None:
            break
        for r in rep:
            table.setdefault(r["gn"]["value"], qid_de(r["item"]["value"]))
        for g in lot:
            if g not in table:  # pas d'identifiant GeoNames dans Wikidata : recherche par nom
                v = par_id.get(g)
                if temps_ecoule():
                    break  # la suite de la recherche se fera la nuit prochaine
                table[g] = par_nom(v) if v else ""
        c.ecrire("encyclo/_qid.json", table, compact=True)
        time.sleep(1)
    return table


# ---------- 2. Lecture des fiches Wikidata ----------
def valeurs(claims, prop):
    out = []
    for s in claims.get(prop, []):
        if s.get("rank") == "deprecated":
            continue
        dv = s.get("mainsnak", {}).get("datavalue", {})
        out.append((dv.get("value"), s.get("qualifiers", {}), s.get("rank")))
    return out


def date_wd(v):
    """'+1147-10-25T00:00:00Z', précision -> texte lisible."""
    if not isinstance(v, dict) or "time" not in v:
        return "", None
    t, p = v["time"], v.get("precision", 9)
    m = re.match(r"([+-])(\d+)-(\d\d)-(\d\d)", t)
    if not m:
        return "", None
    an = int(m.group(2)) * (-1 if m.group(1) == "-" else 1)
    mois = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre", "novembre", "décembre"]
    if p <= 7:
        siecle = (abs(an) - 1) // 100 + 1
        texte = f"{siecle}ᵉ siècle" + (" av. J.-C." if an < 0 else "")
    elif p == 8:
        texte = f"années {abs(an) // 10 * 10}" + (" av. J.-C." if an < 0 else "")
    elif p == 9 or m.group(3) == "00":
        texte = f"{abs(an)}" + (" av. J.-C." if an < 0 else "")
    elif p == 10 or m.group(4) == "00":
        texte = f"{mois[int(m.group(3)) - 1]} {abs(an)}"
    else:
        texte = f"{int(m.group(4))} {mois[int(m.group(3)) - 1]} {abs(an)}"
    return texte, an


def libelles(qids):
    noms = {}
    qids = [q for q in dict.fromkeys(qids) if q]
    for i in range(0, len(qids), 50):
        rep = api(WIKIDATA, action="wbgetentities", ids="|".join(qids[i:i + 50]), props="labels", languages="fr|en")
        for q, e in (rep or {}).get("entities", {}).items():
            l = e.get("labels", {})
            noms[q] = (l.get("fr") or l.get("en") or {}).get("value", "")
    return noms


def credit_images(fichiers):
    """Auteur et licence des images Commons."""
    infos = {}
    fichiers = [f for f in dict.fromkeys(fichiers) if f]
    for i in range(0, len(fichiers), 40):
        rep = api(COMMONS, action="query", titles="|".join("File:" + f for f in fichiers[i:i + 40]),
                  prop="imageinfo", iiprop="extmetadata", iiextmetadatafilter="Artist|LicenseShortName")
        for p in (rep or {}).get("query", {}).get("pages", []):
            meta = (p.get("imageinfo") or [{}])[0].get("extmetadata", {})
            auteur = re.sub(r"<[^>]+>", "", meta.get("Artist", {}).get("value", "")).strip()
            infos[p["title"][5:]] = {"auteur": auteur[:120], "licence": meta.get("LicenseShortName", {}).get("value", "")}
    return infos


def image(nom, largeur=1600):
    n = nom.replace(" ", "_")
    return {"fichier": nom, "url": f"https://commons.wikimedia.org/wiki/Special:FilePath/{urllib.parse.quote(n)}?width={largeur}",
            "page": f"https://commons.wikimedia.org/wiki/File:{urllib.parse.quote(n)}"}


# ---------- 3. Wikipédia ----------
def sections_wikipedia(titre, maxi):
    rep = api(WIKIPEDIA, action="query", prop="extracts|revisions", explaintext=1, rvprop="timestamp", titles=titre, redirects=1)
    pages = (rep or {}).get("query", {}).get("pages", [])
    if not pages or "extract" not in pages[0]:
        return None
    texte = pages[0]["extract"]
    blocs = re.split(r"\n(==+)\s*(.*?)\s*==+\n", "\n" + texte)
    intro = nettoyer_wp(blocs[0].strip())
    out = {"resume": couper(intro, 1600), "sections": {}}
    i = 1
    while i < len(blocs) - 2:
        niveau, titre_s, corps = len(blocs[i]), blocs[i + 1], blocs[i + 2]
        if niveau == 2:
            # rassembler les sous-sections qui suivent
            j = i + 3
            while j < len(blocs) - 2 and len(blocs[j]) > 2:
                corps += "\n\n" + blocs[j + 1] + "\n" + blocs[j + 2]
                j += 3
            t = titre_s.lower()
            for rub, mots in SECTIONS.items():
                if rub not in out["sections"] and any(t.startswith(m) for m in mots):
                    propre = couper(nettoyer_wp(corps.strip(), queue=False), maxi)
                    if len(propre) > 120:
                        out["sections"][rub] = {"titre": titre_s, "texte": propre}
            i = j
        else:
            i += 3
    return out


# Restes de la mise en page Wikipédia dans les extraits (chasseur d'erreurs, 29/11/2026) : « Portail des Philippines »,
# titre de section seul en dernière ligne (« Histoire »), lien d'image collé à la fin (« https://postimg.cc/… »).
WP_PORTAIL = re.compile(r"(?:\s*\n\s*|\s{2,}|(?<=[.!?])\s+)Portail (?:de la |de l[’']|des |du |de |d[’'])[^\n.]{1,60}\s*$")
WP_QUEUE = re.compile(r"(?<=[.!?»)])[ \t]*\n\s*(?:[A-ZÉÈÀÂÎÔ][\w’'-]*(?: [\w’'-]+){0,2}|https?://\S+)\s*$")


def nettoyer_wp(t, queue=True):
    """Retire de la fin d'un extrait Wikipédia les portails, un titre de section orphelin ou une adresse web seule
    (queue=False pour les sections, dont la dernière ligne peut être un élément de liste)."""
    if not isinstance(t, str):
        return t
    t0 = None
    while t0 != t:
        t0 = t
        t = WP_PORTAIL.sub("", t).rstrip()
        t = WP_QUEUE.sub("", t).rstrip() if queue else t
        t = re.sub(r"\s+https?://\S+$", "", t).rstrip() if re.search(r"[.!?»]\s+https?://\S+$", t) else t
    return t


def couper(texte, maxi):
    texte = re.sub(r"\n{3,}", "\n\n", texte).strip()
    if len(texte) <= maxi:
        return texte
    coupe = texte[:maxi]
    fin = max(coupe.rfind(". "), coupe.rfind(".\n"))
    return (coupe[:fin + 1] if fin > maxi * 0.6 else coupe) + " […]"


# ---------- 4. Une ville ----------
def traiter(v, qid):
    rep = api(WIKIDATA, action="wbgetentities", ids=qid, props="claims|sitelinks|labels|aliases|descriptions", languages="fr")
    e = (rep or {}).get("entities", {}).get(qid)
    if not e:
        return None
    cl = e.get("claims", {})
    def premier(prop):
        l = valeurs(cl, prop)
        pref = [x for x in l if x[2] == "preferred"]
        return (pref or l or [(None, {}, None)])[0][0]

    fiche = {"qid": qid, "date": c.horodatage(), "description": e.get("descriptions", {}).get("fr", {}).get("value", "")}
    a_nommer = []
    fondation = premier("P571")
    if fondation:
        fiche["fondation"] = date_wd(fondation)[0]
    # Unités de Wikidata : beaucoup de villes des États-Unis ont leur altitude en pieds et leur superficie en miles carrés
    # (Phoenix « 1 086 m » au lieu de 331 m). Unité inconnue → valeur ignorée plutôt qu'affichée fausse.
    alt = premier("P2044")
    if isinstance(alt, dict):
        k = UNITES_LONGUEUR.get(alt.get("unit", "").rsplit("/", 1)[-1])
        if k:
            fiche["altitude_m"] = round(float(alt["amount"]) * k)
    # Population de la ville elle-même (commune), datée : GeoNames donne souvent celle de l'agglomération (Oslo
    # 1 082 575 au lieu de ≈ 720 000). Valeur « préférée » de Wikidata, sinon la plus récente (Pablo veut les deux :
    # ville et agglomération, 30/11/2026).
    pops = []
    for val, qual, rang in valeurs(cl, "P1082"):
        try:
            n = round(float(val["amount"]))
        except (TypeError, KeyError, ValueError):
            continue
        an = None
        for qv in qual.get("P585", []):
            m = re.match(r"[+](\d{4})", (qv.get("datavalue", {}).get("value") or {}).get("time", ""))
            an = int(m.group(1)) if m else an
        pops.append((rang == "preferred", an or 0, n))
    if pops:
        _, an, n = max(pops)
        if n > 0:
            fiche["population_ville"] = {"n": n, "an": an or None}
    sup = premier("P2046")
    if isinstance(sup, dict):
        k = UNITES_SURFACE.get(sup.get("unit", "").rsplit("/", 1)[-1])
        if k and float(sup["amount"]) > 0:
            fiche["superficie_km2"] = round(float(sup["amount"]) * k, 1)
    fiche["unites"] = VERSION_UNITES
    site = premier("P856")
    if isinstance(site, str):
        fiche["site_officiel"] = site
    fiche["surnoms"] = [x[0]["text"] for x in valeurs(cl, "P1449") if isinstance(x[0], dict) and x[0].get("language") == "fr"][:5]
    fiche["anciens_noms"] = list(dict.fromkeys(
        x[0]["text"] for x in valeurs(cl, "P1448") + valeurs(cl, "P1449")
        if isinstance(x[0], dict) and x[1].get("P582")))[:6]
    refs = {}
    for cle, prop, n in (("fondateurs", "P112", 4), ("nommee_d_apres", "P138", 3), ("eaux", "P206", 4), ("jumelages", "P190", 40)):
        ids = [x[0]["id"] for x in valeurs(cl, prop) if isinstance(x[0], dict) and "id" in x[0]][:n]
        refs[cle] = ids
        a_nommer += ids
    maires = [x for x in valeurs(cl, "P6") if isinstance(x[0], dict) and not x[1].get("P582")]
    if maires:
        refs["maire"] = [maires[-1][0]["id"]]
        a_nommer += refs["maire"]
    evenements = []
    for val, qual, _ in valeurs(cl, "P793"):
        if isinstance(val, dict) and "id" in val:
            q = (qual.get("P585") or qual.get("P580") or [{}])[0].get("datavalue", {}).get("value")
            texte, an = date_wd(q) if q else ("", None)
            evenements.append({"qid": val["id"], "date": texte, "an": an})
            a_nommer.append(val["id"])
    for cle in ("P18", "P94", "P41"):
        f = premier(cle)
        if isinstance(f, str):
            fiche[{"P18": "photo", "P94": "blason", "P41": "drapeau"}[cle]] = image(f, 1600 if cle == "P18" else 240)

    noms = libelles(a_nommer)
    for cle, ids in refs.items():
        fiche[cle] = [noms.get(q, "") for q in ids if noms.get(q)]
    if "maire" in fiche:
        fiche["maire"] = fiche["maire"][0] if fiche["maire"] else ""
    fiche["evenements"] = sorted([dict(x, nom=noms.get(x["qid"], "")) for x in evenements if noms.get(x["qid"])],
                                 key=lambda x: (x["an"] is None, x["an"] or 0))[:40]

    # Patrimoine mondial et personnalités (requêtes SPARQL légères, limitées)
    # Détail : année d'inscription (qualificatif P580), critères (P2614), identifiant UNESCO (P757 -> whc.unesco.org)
    r = sparql('SELECT ?s ?sLabel (SAMPLE(?d) AS ?debut) (SAMPLE(?w) AS ?whc) (GROUP_CONCAT(DISTINCT ?cl; separator="|") AS ?crit) '
               'WHERE { ?s p:P1435 ?st . ?st ps:P1435 wd:Q9259 . ?s wdt:P131 wd:%s . OPTIONAL { ?st pq:P580 ?d } '
               'OPTIONAL { ?s wdt:P757 ?w } OPTIONAL { ?s wdt:P2614 ?c . ?c rdfs:label ?cl FILTER(LANG(?cl) = "en") } '
               'SERVICE wikibase:label { bd:serviceParam wikibase:language "fr,en". ?s rdfs:label ?sLabel } } '
               'GROUP BY ?s ?sLabel LIMIT 20' % qid)
    details = []
    for x in (r or []):
        nom = x.get("sLabel", {}).get("value", "")
        if not nom or re.match(r"Q\d+$", nom):
            continue
        an = x.get("debut", {}).get("value", "")[:5].lstrip("+")[:4]
        whc = re.sub(r"[^0-9]", "", x.get("whc", {}).get("value", "").split("-")[0])
        crit = sorted({m.lower() for c in x.get("crit", {}).get("value", "").split("|")
                       for m in re.findall(r"\(([ivx]+)\)", c, re.I)},
                      key=lambda m: ["i", "ii", "iii", "iv", "v", "vi", "vii", "viii", "ix", "x"].index(m)
                      if m in ["i", "ii", "iii", "iv", "v", "vi", "vii", "viii", "ix", "x"] else 99)
        details.append({"nom": nom, "annee": an if an.isdigit() else "", "criteres": crit,
                        "lien": f"https://whc.unesco.org/fr/list/{whc}" if whc else ""})
    if r is None:  # requête détaillée refusée ou trop lente : version simple, comme avant
        r = sparql('SELECT DISTINCT ?s ?sLabel WHERE { ?s wdt:P1435 wd:Q9259 ; wdt:P131 wd:%s . '
                   'SERVICE wikibase:label { bd:serviceParam wikibase:language "fr,en". } } LIMIT 20' % qid)
        details = [{"nom": x["sLabel"]["value"], "annee": "", "criteres": [], "lien": ""}
                   for x in (r or []) if not re.match(r"Q\d+$", x["sLabel"]["value"])]
    vus = {}
    for d_ in details:
        vus.setdefault(d_["nom"], d_)
    fiche["unesco"] = sorted(vus)
    if any(d_["annee"] or d_["lien"] for d_ in vus.values()):
        fiche["unesco_details"] = [vus[n] for n in sorted(vus)]
    if v["niveau"] in ("phare", "intermediaire"):
        r = sparql('SELECT ?p ?pLabel ?d ?naissance ?liens WHERE { ?p wdt:P19 wd:%s ; wikibase:sitelinks ?liens . '
                   'OPTIONAL { ?p wdt:P569 ?naissance } OPTIONAL { ?p schema:description ?d FILTER(LANG(?d) = "fr") } '
                   'SERVICE wikibase:label { bd:serviceParam wikibase:language "fr,en". } } ORDER BY DESC(?liens) LIMIT 12' % qid)
        fiche["personnalites"] = [{"nom": x["pLabel"]["value"], "description": x.get("d", {}).get("value", ""),
                                   "naissance": x.get("naissance", {}).get("value", "")[:4].lstrip("+")}
                                  for x in (r or []) if not re.match(r"Q\d+$", x["pLabel"]["value"])][:12]

    # Crédits des images
    fichiers = [fiche[k]["fichier"] for k in ("photo", "blason", "drapeau") if k in fiche]
    credits = credit_images(fichiers)
    for k in ("photo", "blason", "drapeau"):
        if k in fiche:
            fiche[k].update(credits.get(fiche[k]["fichier"].replace("_", " "), credits.get(fiche[k]["fichier"], {})))

    # Wikipédia
    titre = e.get("sitelinks", {}).get("frwiki", {}).get("title")
    if titre:
        wp = sections_wikipedia(titre, LONGUEUR[v["niveau"]])
        if wp:
            fiche["wikipedia"] = dict(wp, titre=titre, url="https://fr.wikipedia.org/wiki/" + urllib.parse.quote(titre.replace(" ", "_")))
    else:
        try:
            wa = wikipedia_autre(e.get("sitelinks") or {})
        except Exception as ex:  # jamais bloquant
            print(f"    Wikipédia d'une autre langue : {ex}"); wa = None
        if wa:
            fiche["wikipedia_autre"] = wa
    return fiche


LANGUES_AUTRES = ("en", "es", "de", "it", "pt", "nl")  # langues lisibles par la plupart des lecteurs, dans cet ordre


def wikipedia_autre(sitelinks):
    """Petites villes (08/12/2026, chantier de Pablo) : pas d'article en français → début de l'article d'une autre
    langue (anglais d'abord), présenté comme tel sur la fiche, avec sa source et sa licence (CC BY-SA 4.0)."""
    for lg in LANGUES_AUTRES:
        titre = (sitelinks.get(lg + "wiki") or {}).get("title")
        if not titre:
            continue
        rep = api(f"https://{lg}.wikipedia.org/w/api.php", action="query", prop="extracts", exintro=1, explaintext=1,
                  titles=titre, redirects=1)
        pages = (rep or {}).get("query", {}).get("pages", [])
        intro = nettoyer_wp((pages[0].get("extract") or "").strip()) if pages else ""
        if intro and len(intro) >= 80:
            return {"langue": lg, "titre": titre, "resume": couper(intro, 900),
                    "url": f"https://{lg}.wikipedia.org/wiki/" + urllib.parse.quote(titre.replace(" ", "_"))}
    return None


def demo(v):
    t = "Texte d’exemple produit en mode démo. Sur le vrai site, cette section reprend l’article Wikipédia de la ville. "
    return {"qid": "Q0", "date": c.horodatage(), "description": "ville d’exemple (mode démo)", "fondation": "VIIIᵉ siècle av. J.-C.",
            "altitude_m": 45, "superficie_km2": 100.1, "population_ville": {"n": 545000, "an": 2021}, "surnoms": ["La ville aux exemples"], "anciens_noms": ["Exemplum"],
            "fondateurs": [], "eaux": ["Fleuve d’exemple"], "jumelages": ["Ville jumelle A", "Ville jumelle B", "Ville jumelle C"],
            "maire": "Maire d’exemple", "site_officiel": "https://exemple.org",
            "evenements": [{"nom": "Fondation d’exemple", "date": "1147", "an": 1147}, {"nom": "Grand événement d’exemple", "date": "1 novembre 1755", "an": 1755},
                           {"nom": "Exposition d’exemple", "date": "1998", "an": 1998}],
            "unesco": ["Site du patrimoine d’exemple"],
            "personnalites": [{"nom": "Personnalité d’exemple", "description": "écrivain d’exemple", "naissance": "1888"}],
            "wikipedia": {"titre": v["nom"], "url": "https://fr.wikipedia.org/wiki/" + v["nom_local"], "resume": t * 2,
                          "sections": {"histoire": {"titre": "Histoire", "texte": (t * 4 + "\n\n") * 3},
                                       "culture": {"titre": "Culture", "texte": t * 3},
                                       "gastronomie": {"titre": "Gastronomie", "texte": t * 2}}}}


def completer_populations(V, duree_s):
    """Ajoute la population de la ville (Wikidata P1082, datée) aux fiches déjà faites qui ne l'ont pas encore, par
    paquets de 200 villes (SPARQL), les plus peuplées d'abord ; les fiches refaites la reçoivent de toute façon."""
    t0, faites = time.monotonic(), 0
    a_faire = []
    for v in sorted(V, key=lambda v: -v["population"]):
        f = c.lire(f"encyclo/{v['id']}.json")
        if f and f.get("qid", "Q0") != "Q0" and "population_ville" not in f and "population_lue" not in f:
            a_faire.append((v, f))
    for i in range(0, len(a_faire), 200):
        if time.monotonic() - t0 > duree_s:
            break
        lot = a_faire[i:i + 200]
        rep = sparql("SELECT ?item ?pop ?date ?rang WHERE { VALUES ?item { %s } ?item p:P1082 ?st . ?st ps:P1082 ?pop ; "
                     "wikibase:rank ?rang . FILTER(?rang != wikibase:DeprecatedRank) OPTIONAL { ?st pq:P585 ?date } }"
                     % " ".join("wd:" + f["qid"] for _, f in lot))
        if rep is None:
            break
        meilleur = {}
        for r in rep:
            q = qid_de(r["item"]["value"])
            try:
                n = round(float(r["pop"]["value"]))
            except ValueError:
                continue
            an = int(r["date"]["value"][:4]) if r.get("date", {}).get("value", "")[:4].isdigit() else 0
            cle = (r["rang"]["value"].endswith("PreferredRank"), an, n)
            if n > 0 and cle > meilleur.get(q, (False, -1, 0)):
                meilleur[q] = cle
        for v, f in lot:
            x = meilleur.get(f["qid"])
            if x:
                f["population_ville"] = {"n": x[2], "an": x[1] or None}
            else:
                f["population_lue"] = True
            c.ecrire(f"encyclo/{v['id']}.json", f, compact=True)
            faites += 1
        time.sleep(1)
    print(f"Population des villes (Wikidata) : {faites} fiches complétées, {max(0, len(a_faire) - faites)} restantes.")
    return faites


def completer_wikipedia_autre(V, duree_s):
    """01/01/2027 : le début de l'article d'une autre langue (wikipedia_autre, 08/12/2026) n'était ajouté qu'aux fiches
    refaites ; or les petites villes ne sont refaites que tous les 240 jours : 0 ville en bénéficiait (rapport du matin).
    Rattrapage : fiches sans article en français ni « autre_vu », les plus peuplées d'abord, liens des éléments lus par
    paquets de 50 (wbgetentities, sitelinks), puis début de l'article anglais, espagnol… ; « autre_vu » évite de relire."""
    t0, vues, ajoutes = time.monotonic(), 0, 0
    a_faire = []
    for v in sorted(V, key=lambda v: -v["population"]):
        f = c.lire(f"encyclo/{v['id']}.json")
        if f and f.get("qid", "Q0") != "Q0" and not f.get("wikipedia") and not f.get("wikipedia_autre") and not f.get("autre_vu"):
            a_faire.append((v, f))
    for i in range(0, len(a_faire), 50):
        if time.monotonic() - t0 > duree_s:
            break
        lot = a_faire[i:i + 50]
        rep = api(WIKIDATA, action="wbgetentities", ids="|".join(f["qid"] for _, f in lot), props="sitelinks")
        if rep is None:
            break
        ents = rep.get("entities") or {}
        for v, f in lot:
            if time.monotonic() - t0 > duree_s:
                break
            sl = (ents.get(f["qid"]) or {}).get("sitelinks") or {}
            try:
                wa = wikipedia_autre(sl) if any(lg + "wiki" in sl for lg in LANGUES_AUTRES) else None
            except Exception as ex:  # jamais bloquant
                print(f"    {v['nom']} : {ex}"); continue
            if wa:
                f["wikipedia_autre"] = wa
                ajoutes += 1
            f["autre_vu"] = 1
            c.ecrire(f"encyclo/{v['id']}.json", f, compact=True)
            vues += 1
    print(f"Wikipédia d'une autre langue (rattrapage) : {vues} fiches relues, {ajoutes} débuts d'article ajoutés, "
          f"{max(0, len(a_faire) - vues)} restantes.")
    return ajoutes, max(0, len(a_faire) - vues)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--max-villes", type=int, default=8000)
    p.add_argument("--duree-max", type=float, default=290, help="minutes depuis le lancement : au-delà, arrêt propre")
    p.add_argument("--ville")
    p.add_argument("--demo", action="store_true")
    a = p.parse_args()
    V = c.villes()
    suivi = c.lire("encyclo/_suivi.json", {})
    t = c.maintenant()
    if not a.demo:  # correspondances corrigées par le robot Noms (élément Wikidata qui a le plus d'articles) : fiche à refaire
        noms = (c.lire_gz_brut("noms.json.gz") or {}).get("villes", {})
        table = c.lire("encyclo/_qid.json", {}) or {}
        force = c.lire("encyclo/_qid_force.json", {}) or {}
        corrigees = 0
        for g, x in noms.items():
            if force.get(g):  # élément choisi par le nom (voir meilleur_element) : ne pas le défaire
                continue
            if x and x[0] and table.get(g) and table[g] != x[0]:
                table[g] = x[0]
                suivi.pop(g, None)
                corrigees += 1
        if corrigees:
            c.ecrire("encyclo/_qid.json", table, compact=True)
            c.ecrire("encyclo/_suivi.json", suivi, compact=True)
            print(f"{corrigees} villes rattachées à un meilleur élément Wikidata : leur fiche sera refaite.")
    if a.ville:
        lot = [v for v in V if v["slug"] == a.ville]
    elif a.demo:
        lot = [v for v in V if v["slug"] in ("lisbonne-pt", "porto-pt", "tokyo-jp")]
    else:
        dues = []
        for v in V:
            d = suivi.get(str(v["id"]))
            retard = (t - datetime.fromisoformat(d)).days - FREQUENCE[v["niveau"]] if d else 10**6
            if d and retard < 0 and v["pays"] in PAYS_PIEDS:  # fiche faite avant la conversion des unités : à refaire en priorité
                ancienne = c.lire(f"encyclo/{v['id']}.json") or {}
                if ancienne.get("unites") != VERSION_UNITES and ("altitude_m" in ancienne or "superficie_km2" in ancienne):
                    retard = 10**5
            if retard >= 0:
                dues.append(({"phare": 0, "intermediaire": 1, "autre": 2}[v["niveau"]], -retard, -v["population"], v))
        dues.sort(key=lambda x: x[:3])
        lot = [x[3] for x in dues[:a.max_villes]]
        # Fiches déjà faites sans article Wikipédia (élément secondaire, voir meilleur_element) : refaites en priorité,
        # les plus peuplées d'abord, quelques centaines par nuit.
        force = c.lire("encyclo/_qid_force.json", {}) or {}
        deja = {v["id"] for v in lot}
        a_rattacher = []
        for v in sorted(V, key=lambda v: -v["population"]):
            if len(a_rattacher) >= MAX_RATTACHER or v["population"] < 15000:
                break
            g = str(v["id"])
            if g in force or v["id"] in deja or g not in suivi:
                continue
            ancienne = c.lire(f"encyclo/{g}.json") or {}
            if ancienne and mal_rattachee(ancienne):
                a_rattacher.append(v)
        if a_rattacher:
            print(f"{len(a_rattacher)} fiches sans article Wikipédia à rattacher à un meilleur élément.")
        lot = a_rattacher + lot[:max(0, a.max_villes - len(a_rattacher))]
    populations = 0 if (a.demo or a.ville) else completer_populations(V, 20 * 60)
    autres, autres_restantes = (0, 0) if (a.demo or a.ville) else completer_wikipedia_autre(V, 15 * 60)
    print(f"{len(lot)} ville(s) à traiter.")
    LIMITE_S[0] = a.duree_max * 60
    table = {} if a.demo else correspondances(lot)
    force = {} if a.demo else (c.lire("encyclo/_qid_force.json", {}) or {})
    for g, q in force.items():
        if q:
            table[g] = q
    ok = sans = ech = rattachees = 0
    for n, v in enumerate(lot, 1):
        if temps_ecoule():
            print("Durée maximale atteinte : la suite passera la nuit prochaine.")
            break
        qid = table.get(str(v["id"]))
        if not a.demo and not qid:
            sans += 1
            suivi[str(v["id"])] = t.isoformat()
            continue
        try:
            fiche = demo(v) if a.demo else traiter(v, qid)
        except Exception as err:  # une fiche Wikidata atypique ne doit pas arrêter le robot
            print(f"    {v['nom']} : {err}")
            fiche = None
        if fiche is None:
            ech += 1
            continue
        g = str(v["id"])
        if not a.demo and mal_rattachee(fiche) and v["population"] >= 15000 and g not in force:
            try:
                q2 = meilleur_element(v, qid)
                fiche2 = traiter(v, q2) if q2 else None
            except Exception as err:
                print(f"    {v['nom']} (rattachement) : {err}")
                q2, fiche2 = "", None
            if fiche2 and not mal_rattachee(fiche2):
                print(f"    {v['nom']} : rattachée à {q2} (au lieu de {qid}, sans article)")
                fiche, table[g], force[g] = fiche2, q2, q2
                rattachees += 1
                c.ecrire("encyclo/_qid.json", table, compact=True)
            else:
                force[g] = ""
            c.ecrire("encyclo/_qid_force.json", force, compact=True)
        c.ecrire(f"encyclo/{v['id']}.json", fiche, compact=True)
        suivi[str(v["id"])] = t.isoformat()
        c.ecrire("encyclo/_suivi.json", suivi, compact=True)
        ok += 1
        print(f"[{n}/{len(lot)}] {v['nom']} : {len(fiche.get('evenements', []))} événements, "
              f"{len(fiche.get('wikipedia', {}).get('sections', {}))} sections Wikipédia")
        if not a.demo:
            time.sleep(0.3)
    c.journal("encyclopedie", "ok" if ech == 0 else "partiel", villes_a_jour=ok, sans_wikidata=sans, echecs=ech,
              villes_couvertes=len(suivi), rattachees_par_le_nom=rattachees, populations_ajoutees=populations,
              wikipedia_autre_ajoutes=autres, wikipedia_autre_restantes=autres_restantes, mode="démo" if a.demo else "réel")
    print(f"Encyclopédie : {ok} villes à jour, {sans} sans fiche Wikidata, {ech} échecs.")


if __name__ == "__main__":
    main()
