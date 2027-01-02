#!/usr/bin/env python3
"""
Robot Tournages (02/01/2027, « Regard du voyageur » : lieux de tournage de films et séries) : pour chaque ville, les films
et séries connus tournés dans la ville elle-même ou dans un lieu précis tout près (rue, pont, château, café…), lus dans
Wikidata (CC0) : propriété « lieu de tournage » (P915) des œuvres présentes dans au moins SEUIL Wikipédia, lieu avec
coordonnées (P625), rattaché à la ville la plus proche à moins de RAYON_KM (rayon de la ville pour une grande ville).
Un lieu très étendu (pays, région : superficie > MAX_KM2) n'est gardé que s'il porte le nom de la ville.

Sortie : tournages.json (branche donnees-base) {"villes": {"<id>": [{"q", "nom", "lat", "lon", "ville": true|absent, "nb",
"oeuvres": [{"q", "nom", "desc", "a"}]}]}, "source", "licence", "maj"} ;
affiché sur la fiche (« Lieux de tournage », onglet À faire), dans la boîte à questions (« films tournés à Dubrovnik »,
« où a été tourné Amélie Poulain ? »), recherche universelle (« tournage Paris »), archivé par robot_archiveur.py
(thème « tournages », clé « villes/<id> », lisible à une date passée sur la fiche).
Relu une fois par semaine (change peu).

  python3 robots/robot_tournages.py            # passage normal
  python3 robots/robot_tournages.py --demo
"""
import argparse, json, math, re, time, urllib.parse
import commun as c

SPARQL = "https://query.wikidata.org/sparql"
RELECTURE_JOURS = 7
SEUIL = 15          # nombre minimal de Wikipédia de l'œuvre (films et séries connus seulement)
RAYON_KM = 8
MAX_KM2 = 300       # au-delà (pays, région, parc), le lieu n'est gardé que s'il porte le nom de la ville
MAX_LIEUX = 8       # par ville (la ville elle-même comprise)
MAX_OEUVRES = 15    # par lieu (les plus connues)
# tranches de notoriété : une requête par tranche, pour rester sous la limite de 60 s du service (leçon du robot Sépultures)
TRANCHES = [(15, 20), (20, 26), (26, 34), (34, 45), (45, 60), (60, 100000)]
REQUETE = """SELECT ?f ?lieu ?coord ?sl ?ffr ?fen ?fdesc ?lfr ?len ?km2 WHERE {
  ?f wdt:P915 ?lieu ; wikibase:sitelinks ?sl .
  FILTER(?sl >= %d && ?sl < %d)
  ?lieu wdt:P625 ?coord .
  OPTIONAL { ?f rdfs:label ?ffr . FILTER(LANG(?ffr) = "fr") }
  OPTIONAL { ?f rdfs:label ?fen . FILTER(LANG(?fen) = "en") }
  OPTIONAL { ?f schema:description ?fdesc . FILTER(LANG(?fdesc) = "fr") }
  OPTIONAL { ?lieu rdfs:label ?lfr . FILTER(LANG(?lfr) = "fr") }
  OPTIONAL { ?lieu rdfs:label ?len . FILTER(LANG(?len) = "en") }
  OPTIONAL { ?lieu wdt:P2046 ?km2 }
}"""


def point(v):
    m = re.match(r"Point\(([-\d.eE]+) ([-\d.eE]+)\)", v or "")
    return (float(m.group(2)), float(m.group(1))) if m else None


def annee_desc(t):
    """« film de Jean-Pierre Jeunet sorti en 2001 » → 2001 (première année plausible de la description)."""
    m = re.search(r"\b(18[89]\d|19\d\d|20\d\d)\b", t or "")
    return int(m.group(1)) if m else None


def interroger(duree_max=25):
    lieux, oeuvres, echecs = {}, {}, 0
    fin = time.time() + duree_max * 60  # 02/01/2027 : le groupe base restait > 2 h dans son étape longue ; durée bornée
    for bas, haut in TRANCHES:
        if time.time() > fin:
            echecs += 1
            print(f"  tranche {bas}-{haut} : durée maximale atteinte, remise au passage suivant", flush=True)
            continue
        brut = c.http(SPARQL + "?" + urllib.parse.urlencode({"query": REQUETE % (bas, haut), "format": "json"}), delai=30, timeout=120)
        try:
            lignes = json.loads(brut)["results"]["bindings"] if brut else None
        except (ValueError, KeyError):
            lignes = None
        if lignes is None:
            echecs += 1
            print(f"  tranche {bas}-{haut} : pas de réponse", flush=True)
            continue
        print(f"  tranche {bas}-{haut} : {len(lignes)} lignes", flush=True)
        for b in lignes:
            ql = b["lieu"]["value"].rsplit("/", 1)[-1]
            qf = b["f"]["value"].rsplit("/", 1)[-1]
            pt = point(b.get("coord", {}).get("value"))
            nom_l = (b.get("lfr") or b.get("len") or {}).get("value", "")
            nom_f = (b.get("ffr") or b.get("fen") or {}).get("value", "")
            if not pt or not nom_l or not nom_f or re.match(r"^Q\d+$", nom_l) or re.match(r"^Q\d+$", nom_f):
                continue
            l = lieux.setdefault(ql, {"q": ql, "nom": nom_l, "lat": round(pt[0], 5), "lon": round(pt[1], 5), "f": set()})
            l["f"].add(qf)
            try:
                if b.get("km2"):
                    l["km2"] = max(l.get("km2", 0), float(b["km2"]["value"]))
            except ValueError:
                pass
            o = oeuvres.setdefault(qf, {"q": qf, "nom": nom_f, "sl": int(float(b["sl"]["value"]))})
            if b.get("fdesc") and "desc" not in o:
                o["desc"] = b["fdesc"]["value"][:90]
                a = annee_desc(o["desc"])
                if a:
                    o["a"] = a
        time.sleep(5)
    if echecs == len(TRANCHES):
        return None, echecs
    return (lieux, oeuvres), echecs


def _norm(t):
    import unicodedata
    t = unicodedata.normalize("NFD", (t or "").lower())
    return re.sub(r"[^a-z0-9]+", " ", "".join(ch for ch in t if unicodedata.category(ch) != "Mn")).strip()


def rattacher(lieux, oeuvres, villes):
    """Chaque lieu va à la ville la plus proche à moins de RAYON_KM (grille de 0,1°) ; « la ville elle-même » si même nom."""
    grille = {}
    for v in villes:
        if v.get("lat") is None:
            continue
        grille.setdefault((int(math.floor(v["lat"] * 10)), int(math.floor(v["lon"] * 10))), []).append(v)
    res = {}
    for l in lieux.values():
        gi, gj = int(math.floor(l["lat"] * 10)), int(math.floor(l["lon"] * 10))
        nl = _norm(l["nom"])
        mieux, dmin, meme_nom, grandes = None, float("inf"), None, []
        for di in (-2, -1, 0, 1, 2):
            for dj in (-2, -1, 0, 1, 2):
                for v in grille.get((gi + di, gj + dj), []):
                    r = math.pi / 180
                    a = math.sin((v["lat"] - l["lat"]) * r / 2) ** 2 + math.cos(l["lat"] * r) * math.cos(v["lat"] * r) * math.sin((v["lon"] - l["lon"]) * r / 2) ** 2
                    dk = 12742 * math.asin(math.sqrt(min(1, a)))
                    rv = max(1.0, math.sqrt((v.get("population") or 0) / (math.pi * 5000)))  # même règle que robot_sepultures.py
                    if nl and nl in (_norm(v["nom"]), _norm(v.get("nom_local"))) and dk <= max(15, 2 * rv):
                        if not meme_nom or (v.get("population") or 0) > (meme_nom.get("population") or 0):
                            meme_nom = v
                    if dk <= max(RAYON_KM, rv) and dk / rv < dmin:
                        mieux, dmin = v, dk / rv
                    if (v.get("population") or 0) >= 500000 and dk <= rv:
                        grandes.append(v)
        os_ = sorted((oeuvres[q] for q in l["f"] if q in oeuvres), key=lambda x: (-x["sl"], x["nom"]))
        if not os_:
            continue
        fiche = {"q": l["q"], "nom": l["nom"], "lat": l["lat"], "lon": l["lon"], "nb": len(os_),
                 "_score": sum(x["sl"] for x in os_[:5]) + 3 * min(len(os_), 200),
                 "oeuvres": [{k: x[k] for k in ("q", "nom", "desc", "a") if k in x} for x in os_[:MAX_OEUVRES]]}
        if meme_nom:
            fiche["ville"] = True  # « lieu de tournage : Paris » : films tournés dans la ville, sans lieu précis
            fiche["_score"] += 100000
            res.setdefault(str(meme_nom["id"]), []).append(fiche)
            continue
        if not mieux or l.get("km2", 0) > MAX_KM2:
            continue  # pays, région, grand parc : pas un lieu de la ville
        for v in [mieux] + [g for g in grandes if g["id"] != mieux["id"]][:1]:
            res.setdefault(str(v["id"]), []).append(dict(fiche))
    for k, l in res.items():
        l.sort(key=lambda x: (-x["_score"], x["nom"]))
        vu, garde, ville = set(), [], None
        for x in l:
            x.pop("_score", None)
            if x["q"] in vu:
                continue
            vu.add(x["q"])
            if x.get("ville") and ville:
                # 02/01/2027 (diagnostic) : Tokyo a deux objets Wikidata (métropole et 23 arrondissements) : une seule entrée « dans la ville »
                deja = {o["q"] for o in ville["oeuvres"]}
                plus = [o for o in x["oeuvres"] if o["q"] not in deja]
                ville["oeuvres"] = (ville["oeuvres"] + plus)[:MAX_OEUVRES]
                ville["nb"] += x["nb"] - (len(x["oeuvres"]) - len(plus))
                continue
            if x.get("ville"):
                ville = x
            garde.append(x)
        res[k] = garde[:MAX_LIEUX]
    return res


def demo():
    lieux = {"Q90": {"q": "Q90", "nom": "Paris", "lat": 48.8567, "lon": 2.3508, "km2": 105.4, "f": {"Q484048", "Q208108"}},
             "Q1045876": {"q": "Q1045876", "nom": "Café des Deux Moulins", "lat": 48.8848, "lon": 2.3336, "f": {"Q484048"}},
             "Q142": {"q": "Q142", "nom": "France", "lat": 46.8, "lon": 2.4, "km2": 643801, "f": {"Q484048"}},
             "Q1722": {"q": "Q1722", "nom": "Dubrovnik", "lat": 42.6407, "lon": 18.1077, "f": {"Q23572"}}}
    oeuvres = {"Q484048": {"q": "Q484048", "nom": "Le Fabuleux Destin d'Amélie Poulain", "desc": "film de Jean-Pierre Jeunet sorti en 2001", "a": 2001, "sl": 70},
               "Q208108": {"q": "Q208108", "nom": "Ratatouille", "desc": "film d'animation de Pixar sorti en 2007", "a": 2007, "sl": 90},
               "Q23572": {"q": "Q23572", "nom": "Game of Thrones", "desc": "série télévisée américaine", "sl": 110}}
    return lieux, oeuvres


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--demo", action="store_true")
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--duree-max", type=float, default=25, help="minutes au plus pour interroger Wikidata")
    a = ap.parse_args()
    doc = c.lire("tournages.json", {}) or {}
    limite = time.strftime("%Y-%m-%dT", time.gmtime(time.time() - RELECTURE_JOURS * 86400))
    if not a.demo and not a.force and doc.get("villes") and doc.get("maj", "") > limite and not doc.get("tranches_en_echec"):
        # 02/01/2027 : un relevé partiel (tranches Wikidata en échec) est repris au passage suivant du groupe base, pas une semaine plus tard
        print("Tournages : relus cette semaine, rien à faire.")
        return
    echecs = 0
    if a.demo:
        lo = demo()
    else:
        lo, echecs = interroger(a.duree_max)
    if not lo:
        c.journal("tournages", "echec", villes=len(doc.get("villes", {})), informations=0, mode="réel")
        print("Tournages : Wikidata n'a pas répondu, données précédentes gardées.")
        return
    villes = c.villes() or ([{"id": 2988507, "nom": "Paris", "lat": 48.8534, "lon": 2.3488, "population": 2138551},
                             {"id": 3201047, "nom": "Dubrovnik", "lat": 42.6481, "lon": 18.0922, "population": 42615},
                             {"id": 3017382, "nom": "Bourges", "lat": 47.0810, "lon": 2.3988, "population": 66602}] if a.demo else [])
    res = rattacher(lo[0], lo[1], villes)
    if not a.demo and echecs and doc.get("villes"):
        for k, v in doc["villes"].items():  # tranche manquante : on garde l'ancien relevé de ces villes
            res.setdefault(k, v)
    doc = {"villes": res, "source": "Wikidata (CC0) : lieu de tournage (P915) des films et séries présents dans au moins %d Wikipédia" % SEUIL,
           "licence": "CC0", "maj": c.horodatage(), "tranches_en_echec": echecs}
    c.ecrire("tournages.json", doc, compact=True)
    nl = sum(len(x) for x in res.values())
    no = sum(len(l["oeuvres"]) for x in res.values() for l in x)
    c.journal("tournages", "partiel" if echecs else "ok", villes=len(res), lieux=nl, oeuvres=no, tranches_en_echec=echecs,
              informations=no, mode="démo" if a.demo else "réel")
    print(f"Tournages : {len(res)} villes, {nl} lieux de tournage, {no} œuvres (tranches en échec : {echecs}).")


if __name__ == "__main__":
    main()
