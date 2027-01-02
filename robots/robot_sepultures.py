#!/usr/bin/env python3
"""
Robot Sépultures (02/01/2027, « Regard du voyageur » : cimetières célèbres et lieux de mémoire) : pour chaque ville,
les lieux de sépulture connus (cimetières, églises, panthéons, mausolées) et les personnalités qui y reposent, lus dans
Wikidata (CC0) : propriété « lieu de sépulture » (P119) des personnes présentes dans au moins SEUIL Wikipédia, lieu
avec coordonnées (P625), rattaché à la ville la plus proche à moins de RAYON_KM.

Sortie : sepultures.json (branche donnees-base) {"villes": {"<id>": [{"q", "nom", "lat", "lon", "nb", "personnes":
[{"q", "nom", "desc", "n", "d"}]}]}, "source", "licence", "maj"} ;
affiché sur la fiche (« Cimetières et lieux de mémoire »), dans la boîte à questions (« qui est enterré au Père-Lachaise ? »,
« où est enterré Chopin ? », « cimetières célèbres à Vienne »), recherche universelle, archivé par robot_archiveur.py
(thème « sepultures », clé « villes/<id> », lisible à une date passée sur la fiche).
Relu une fois par semaine (change peu).

  python3 robots/robot_sepultures.py            # passage normal
  python3 robots/robot_sepultures.py --demo
"""
import argparse, json, math, re, time, urllib.parse
import commun as c

SPARQL = "https://query.wikidata.org/sparql"
RELECTURE_JOURS = 7
SEUIL = 15          # nombre minimal de Wikipédia de la personne (personnalités connues seulement)
RAYON_KM = 8
MAX_LIEUX = 6       # par ville
MAX_PERSONNES = 12  # par lieu (les plus connues)
# tranches de notoriété : une requête par tranche, pour rester sous la limite de 60 s du service
TRANCHES = [(15, 18), (18, 22), (22, 28), (28, 35), (35, 42), (42, 50), (50, 60), (60, 100000)]  # 02/01/2027 : 35-60 d'un bloc → erreurs 500 (diagnostic)
REQUETE = """SELECT ?p ?lieu ?coord ?sl ?pfr ?pen ?pdesc ?lfr ?len ?n ?d WHERE {
  ?p wdt:P119 ?lieu ; wikibase:sitelinks ?sl .
  FILTER(?sl >= %d && ?sl < %d)
  ?lieu wdt:P625 ?coord .
  OPTIONAL { ?p rdfs:label ?pfr . FILTER(LANG(?pfr) = "fr") }
  OPTIONAL { ?p rdfs:label ?pen . FILTER(LANG(?pen) = "en") }
  OPTIONAL { ?p schema:description ?pdesc . FILTER(LANG(?pdesc) = "fr") }
  OPTIONAL { ?lieu rdfs:label ?lfr . FILTER(LANG(?lfr) = "fr") }
  OPTIONAL { ?lieu rdfs:label ?len . FILTER(LANG(?len) = "en") }
  OPTIONAL { ?p wdt:P569 ?n }
  OPTIONAL { ?p wdt:P570 ?d }
}"""


def annee(v):
    m = re.match(r"^(-?)0*(\d{1,4})-", v or "")
    return int(m.group(1) + m.group(2)) if m else None


def point(v):
    m = re.match(r"Point\(([-\d.eE]+) ([-\d.eE]+)\)", v or "")
    return (float(m.group(2)), float(m.group(1))) if m else None


def interroger(duree_max=25):
    lieux, personnes, echecs = {}, {}, 0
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
            qp = b["p"]["value"].rsplit("/", 1)[-1]
            pt = point(b.get("coord", {}).get("value"))
            nom_l = (b.get("lfr") or b.get("len") or {}).get("value", "")
            nom_p = (b.get("pfr") or b.get("pen") or {}).get("value", "")
            if not pt or not nom_l or not nom_p or re.match(r"^Q\d+$", nom_l) or re.match(r"^Q\d+$", nom_p):
                continue
            lieux.setdefault(ql, {"q": ql, "nom": nom_l, "lat": round(pt[0], 5), "lon": round(pt[1], 5), "p": set()})["p"].add(qp)
            p = personnes.setdefault(qp, {"q": qp, "nom": nom_p, "sl": int(float(b["sl"]["value"]))})
            if b.get("pdesc") and "desc" not in p:
                p["desc"] = b["pdesc"]["value"][:90]
            for k in ("n", "d"):
                a = annee(b.get(k, {}).get("value"))
                if a is not None and k not in p:
                    p[k] = a
        time.sleep(5)
    if echecs == len(TRANCHES):
        return None, echecs
    return (lieux, personnes), echecs


def rattacher(lieux, personnes, villes):
    """Chaque lieu va à la ville la plus proche à moins de RAYON_KM (grille de 0,1°)."""
    grille = {}
    for v in villes:
        if v.get("lat") is None:
            continue
        grille.setdefault((int(math.floor(v["lat"] * 10)), int(math.floor(v["lon"] * 10))), []).append(v)
    res = {}
    for l in lieux.values():
        gi, gj = int(math.floor(l["lat"] * 10)), int(math.floor(l["lon"] * 10))
        mieux, dmin, grandes = None, float("inf"), []
        for di in (-1, 0, 1):
            for dj in (-1, 0, 1):
                for v in grille.get((gi + di, gj + dj), []):
                    r = math.pi / 180
                    a = math.sin((v["lat"] - l["lat"]) * r / 2) ** 2 + math.cos(l["lat"] * r) * math.cos(v["lat"] * r) * math.sin((v["lon"] - l["lon"]) * r / 2) ** 2
                    dk = 12742 * math.asin(math.sqrt(min(1, a)))
                    # 02/01/2027 : distance rapportée au rayon de la ville (densité ≈ 5 000 hab./km²) : le Père-Lachaise va à Paris
                    # (3,3 km du centre, rayon ≈ 11 km) et non à Bagnolet (plus près du lieu, mais rayon ≈ 1,5 km)
                    rv = max(1.0, math.sqrt((v.get("population") or 0) / (math.pi * 5000)))
                    if dk <= max(RAYON_KM, rv) and dk / rv < dmin:
                        mieux, dmin = v, dk / rv
                    if (v.get("population") or 0) >= 500000 and dk <= rv:
                        grandes.append(v)  # aussi sur la fiche de la grande ville (Père-Lachaise : « Paris 20 » et Paris)
        if not mieux:
            continue
        if l["nom"].strip().lower() in (mieux["nom"].lower(), (mieux.get("nom_local") or "").lower()):
            continue  # 02/01/2027 : « lieu de sépulture : Lisbonne » (la ville elle-même, sans tombe précise) n'est pas un lieu à visiter
        ps = sorted((personnes[q] for q in l["p"] if q in personnes), key=lambda x: (-x["sl"], x["nom"]))
        if not ps:
            continue
        fiche = {"q": l["q"], "nom": l["nom"], "lat": l["lat"], "lon": l["lon"], "nb": len(ps), "_score": sum(x["sl"] for x in ps[:5]) + 3 * min(len(ps), 200),  # le Père-Lachaise (521) avant le Panthéon (36)
                
                 "personnes": [{k: x[k] for k in ("q", "nom", "desc", "n", "d") if k in x} for x in ps[:MAX_PERSONNES]]}
        for v in [mieux] + [g for g in grandes if g["id"] != mieux["id"]][:1]:
            res.setdefault(str(v["id"]), []).append(dict(fiche))
    for k, l in res.items():
        l.sort(key=lambda x: (-x["_score"], x["nom"]))
        for x in l:
            x.pop("_score", None)
        res[k] = l[:MAX_LIEUX]
    return res


def demo():
    lieux = {"Q311": {"q": "Q311", "nom": "cimetière du Père-Lachaise", "lat": 48.8614, "lon": 2.3933, "p": {"Q1220", "Q1268", "Q44301"}},
             "Q188856": {"q": "Q188856", "nom": "Panthéon", "lat": 48.8462, "lon": 2.3464, "p": {"Q535", "Q9068"}},
             "Q1431": {"q": "Q1431", "nom": "cimetière des Prazeres", "lat": 38.7136, "lon": -9.1700, "p": {"Q1000"}}}
    personnes = {"Q1220": {"q": "Q1220", "nom": "Jim Morrison", "desc": "chanteur américain", "n": 1943, "d": 1971, "sl": 80},
                 "Q1268": {"q": "Q1268", "nom": "Frédéric Chopin", "desc": "compositeur et pianiste", "n": 1810, "d": 1849, "sl": 150},
                 "Q44301": {"q": "Q44301", "nom": "Édith Piaf", "desc": "chanteuse française", "n": 1915, "d": 1963, "sl": 90},
                 "Q535": {"q": "Q535", "nom": "Victor Hugo", "desc": "écrivain français", "n": 1802, "d": 1885, "sl": 180},
                 "Q9068": {"q": "Q9068", "nom": "Voltaire", "desc": "écrivain et philosophe français", "n": 1694, "d": 1778, "sl": 170},
                 "Q1000": {"q": "Q1000", "nom": "Personne de démonstration", "desc": "exemple", "n": 1900, "d": 1980, "sl": 20}}
    return lieux, personnes


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--demo", action="store_true")
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--duree-max", type=float, default=25, help="minutes au plus pour interroger Wikidata")
    a = ap.parse_args()
    doc = c.lire("sepultures.json", {}) or {}
    limite = time.strftime("%Y-%m-%dT", time.gmtime(time.time() - RELECTURE_JOURS * 86400))
    if not a.demo and not a.force and doc.get("villes") and doc.get("maj", "") > limite and not doc.get("tranches_en_echec"):
        # 02/01/2027 : un relevé partiel (tranches Wikidata en échec) est repris au passage suivant du groupe base, pas une semaine plus tard
        print("Sépultures : relues cette semaine, rien à faire.")
        return
    echecs = 0
    if a.demo:
        lp = demo()
    else:
        lp, echecs = interroger(a.duree_max)
    if not lp:
        c.journal("sepultures", "echec", villes=len(doc.get("villes", {})), informations=0, mode="réel")
        print("Sépultures : Wikidata n'a pas répondu, données précédentes gardées.")
        return
    villes = c.villes() or ([{"id": 2988507, "nom": "Paris", "lat": 48.8534, "lon": 2.3488, "population": 2138551},
                             {"id": 2267057, "nom": "Lisbonne", "lat": 38.7167, "lon": -9.1333, "population": 517802}] if a.demo else [])
    res = rattacher(lp[0], lp[1], villes)
    if not a.demo and echecs and doc.get("villes"):
        # tranche manquante : on complète avec les lieux de l'ancien relevé plutôt que de les perdre une semaine
        for k, v in doc["villes"].items():
            res.setdefault(k, v)
    doc = {"villes": res, "source": "Wikidata (CC0) : lieu de sépulture (P119) des personnalités présentes dans au moins %d Wikipédia" % SEUIL,
           "licence": "CC0", "maj": c.horodatage(), "tranches_en_echec": echecs}
    c.ecrire("sepultures.json", doc, compact=True)
    nl = sum(len(x) for x in res.values())
    np_ = sum(len(l["personnes"]) for x in res.values() for l in x)
    c.journal("sepultures", "partiel" if echecs else "ok", villes=len(res), lieux=nl, personnes=np_, tranches_en_echec=echecs,
              informations=np_, mode="démo" if a.demo else "réel")
    print(f"Sépultures : {len(res)} villes, {nl} lieux de sépulture, {np_} personnalités (tranches en échec : {echecs}).")


if __name__ == "__main__":
    main()
