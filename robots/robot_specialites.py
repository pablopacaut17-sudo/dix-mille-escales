#!/usr/bin/env python3
"""
Robot Spécialités (15/12/2026, demande de Pablo du 14/12 : « on ne sait pas quoi manger, on pose la question, on sait »).

Source : Wikidata (CC0, sans clé), service SPARQL public : les plats (classe « plat », Q746549, et ses sous-classes) et
les boissons (Q40050) dont le pays d'origine (P495) est connu, avec leur nom et leur description en français, rangés par
notoriété (nombre de Wikipédia qui leur consacrent un article). Deux requêtes par passage, une fois par semaine au plus :
aucune surcharge du service (règles d'usage de query.wikidata.org : User-Agent identifié, requêtes espacées).

Historique gardé : specialites.json (branche donnees-base) ; un plat n'en est jamais retiré, la date à laquelle le robot
l'a vu pour la première fois est notée (« vu_le »).
Lecture sur le site : build.py copie les 12 plats et 6 boissons les plus connus de chaque pays dans specialites.json.gz,
chargé à la demande par static/visite.js (« spécialités à goûter à X », « que manger à X », onglet Manger).

  python3 robots/robot_specialites.py            # passage normal (ne fait rien si le dernier a moins de 7 jours)
  python3 robots/robot_specialites.py --forcer
  python3 robots/robot_specialites.py --demo     # données factices, sans réseau
"""
import argparse, json, time, urllib.parse
from datetime import datetime, timedelta, timezone
import commun as c

SPARQL = "https://query.wikidata.org/sparql"
REQUETE = """SELECT ?p ?cc ?pLabel ?desc ?sl WHERE {
  ?p wdt:P31/wdt:P279* wd:%s ; wdt:P495 ?pays ; wikibase:sitelinks ?sl .
  ?pays wdt:P297 ?cc .
  FILTER(?sl >= %d)
  OPTIONAL { ?p schema:description ?desc FILTER(LANG(?desc) = "fr") }
  SERVICE wikibase:label { bd:serviceParam wikibase:language "fr,en". }
}"""
GENRES = {"plats": ("Q746549", 4), "boissons": ("Q40050", 4)}
FREQUENCE_JOURS = 7


CLASSES = "SELECT DISTINCT ?t WHERE { ?t wdt:P279* wd:%s }"
PAR_LOT = """SELECT ?p ?cc ?pLabel ?desc ?sl WHERE {
  VALUES ?t { %s }
  ?p wdt:P31 ?t ; wikibase:sitelinks ?sl .
  FILTER(?sl >= %d)
  ?p wdt:P495 ?pays . ?pays wdt:P297 ?cc .
  OPTIONAL { ?p schema:description ?desc FILTER(LANG(?desc) = "fr") }
  SERVICE wikibase:label { bd:serviceParam wikibase:language "fr,en". }
}"""


def _sparql(q, timeout=300):
    brut = c.http(SPARQL + "?" + urllib.parse.urlencode({"query": q, "format": "json"}), delai=60, timeout=timeout)
    try:
        return json.loads(brut)["results"]["bindings"] if brut else None
    except (ValueError, KeyError):
        return None


def _lire(bindings, res):
    for b in bindings:
        q = b["p"]["value"].rsplit("/", 1)[-1]
        nom = b.get("pLabel", {}).get("value", "")
        if not nom or nom == q:
            continue
        cc = b["cc"]["value"].upper()
        e = res.setdefault(cc, {}).setdefault(q, {"nom": nom, "n": int(float(b["sl"]["value"]))})
        if b.get("desc"):
            e["desc"] = b["desc"]["value"][:140]


def interroger(classe, seuil):
    """15/12/2026 : la requête d'un seul bloc (P31/P279*) dépassait le temps de Wikidata (erreur 500, trouvé par le robot
    Explorateur : specialites.json.gz introuvable). On lit d'abord les sous-classes, puis les plats par lots de 250 classes."""
    b = _sparql(REQUETE % (classe, seuil), timeout=120)
    if b:
        res = {}
        _lire(b, res)
        return res
    cl = _sparql(CLASSES % classe)
    if not cl:
        return None
    classes = sorted({x["t"]["value"].rsplit("/", 1)[-1] for x in cl})
    print(f"  {len(classes)} sous-classes de {classe}, lecture par lots")
    res, ok = {}, 0
    for i in range(0, len(classes), 250):
        lot = _sparql(PAR_LOT % (" ".join("wd:" + q for q in classes[i:i + 250]), seuil))
        if lot is not None:
            ok += 1
            _lire(lot, res)
        time.sleep(3)
    return res if ok else None


# Spécialités régionales ou de la ville (15/12/2026 au soir) : plats et boissons dont Wikidata connaît le lieu d'origine
# (P1071 « lieu de création », P2341 « originaire de ») ou, à défaut, la division administrative (P131), avec ses coordonnées
# et sa superficie : build.py les rattache aux villes proches (30 km pour une ville, 150 km pour une région).
LOCALES = """SELECT ?p ?pLabel ?desc ?sl ?o ?oLabel ?c ?aire WHERE {
  VALUES ?t { %s }
  ?p wdt:P31 ?t ; wikibase:sitelinks ?sl .
  FILTER(?sl >= 2)
  ?p (wdt:P1071|wdt:P2341|wdt:P131) ?o . ?o wdt:P625 ?c .
  OPTIONAL { ?o wdt:P2046 ?aire . }
  OPTIONAL { ?p schema:description ?desc FILTER(LANG(?desc) = "fr") }
  SERVICE wikibase:label { bd:serviceParam wikibase:language "fr,en". }
}"""


def locales(classe):
    cl = _sparql(CLASSES % classe)
    if not cl:
        return None
    classes = sorted({x["t"]["value"].rsplit("/", 1)[-1] for x in cl})
    res, ok = {}, 0
    for i in range(0, len(classes), 250):
        lot = _sparql(LOCALES % " ".join("wd:" + q for q in classes[i:i + 250]))
        if lot is None:
            continue
        ok += 1
        for b in lot:
            q = b["p"]["value"].rsplit("/", 1)[-1]
            nom, lieu = b.get("pLabel", {}).get("value", ""), b.get("oLabel", {}).get("value", "")
            import re as _re
            m = _re.match(r"Point\(([-\d.]+) ([-\d.]+)\)", b["c"]["value"])
            if not m or not nom or _re.match(r"^Q\d+$", nom) or not lieu or _re.match(r"^Q\d+$", lieu):
                continue
            try:
                aire = float(b.get("aire", {}).get("value") or 0)
            except ValueError:
                aire = 0
            e = res.setdefault(q, {"nom": nom, "n": int(float(b["sl"]["value"])), "origines": []})
            if b.get("desc"):
                e["desc"] = b["desc"]["value"][:140]
            o = [lieu, round(float(m.group(2)), 4), round(float(m.group(1)), 4), round(aire)]
            if o not in e["origines"] and len(e["origines"]) < 4:
                e["origines"].append(o)
        time.sleep(3)
    return res if ok else None


def demo():
    return {"plats": {"CZ": {"Qd1": {"nom": "Svíčková", "desc": "plat tchèque de bœuf à la sauce crémeuse", "n": 20},
                             "Qd2": {"nom": "Knedlík", "desc": "boulette de pâte ou de pain", "n": 30}},
                      "FR": {"Qd3": {"nom": "Cassoulet", "desc": "plat du Languedoc", "n": 40}}},
            "boissons": {"CZ": {"Qd4": {"nom": "Becherovka", "n": 25}}}}


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--forcer", action="store_true")
    p.add_argument("--demo", action="store_true")
    a = p.parse_args()
    doc = c.lire("specialites.json", {}) or {}
    if not a.forcer and not a.demo and doc.get("maj") and doc.get("locales"):  # 15/12 : passage forcé tant que les spécialités régionales manquent
        try:
            if datetime.now(timezone.utc) - datetime.fromisoformat(doc["maj"].replace("Z", "+00:00")) < timedelta(days=FREQUENCE_JOURS):
                print("Spécialités : dernier passage récent, rien à faire.")
                return
        except ValueError:
            pass
    neuf = demo() if a.demo else {}
    if not a.demo:
        for genre, (classe, seuil) in GENRES.items():
            r = interroger(classe, seuil)
            if r is None:
                print(f"Spécialités : requête « {genre} » sans réponse.")
                continue
            neuf[genre] = r
            time.sleep(20)
    if not neuf:
        c.journal("specialites", "echec", raison="Wikidata injoignable ou réponse vide", pays=len(doc.get("pays", {})))
        raise SystemExit("Spécialités : aucune donnée, fichier conservé.")
    jour = c.horodatage()[:10]
    pays = doc.setdefault("pays", {})
    for genre, par_pays in neuf.items():
        for cc, items in par_pays.items():
            g = pays.setdefault(cc, {}).setdefault(genre, {})
            for q, e in items.items():
                e["vu_le"] = (g.get(q) or {}).get("vu_le") or jour
                g[q] = e  # mis à jour, jamais retiré
    loc = None
    if a.demo:
        loc = {"Qd5": {"nom": "Yatsuhashi", "desc": "confiserie de Kyoto", "n": 12, "origines": [["Kyoto", 35.0117, 135.7683, 827]]},
               "Qd6": {"nom": "Pivo de Plzeň", "n": 8, "origines": [["Plzeň", 49.7475, 13.3776, 137]]}}
    else:
        for classe in ("Q746549", "Q40050"):
            r = locales(classe)
            if r is not None:
                loc = dict(loc or {}, **r)
            time.sleep(10)
    if loc:
        anc = doc.setdefault("locales", {})
        for q, e in loc.items():
            e["vu_le"] = (anc.get(q) or {}).get("vu_le") or jour
            anc[q] = e  # mis à jour, jamais retiré
    print(f"Spécialités régionales ou de la ville : {len(doc.get('locales') or {})} plats et boissons avec un lieu d'origine.")
    doc["source"] = "Wikidata (CC0) : plats et boissons par pays d'origine (P495) et lieu d'origine (P1071, P2341, P131), rangés par nombre de Wikipédia"
    doc["maj"] = c.horodatage()
    c.ecrire("specialites.json", doc, compact=True)
    n = sum(len(x) for v in pays.values() for x in v.values())
    c.journal("specialites", "ok", pays=len(pays), specialites=n, locales=len(doc.get("locales") or {}), informations=n * 3, mode="démo" if a.demo else "réel")
    print(f"Spécialités : {n} plats et boissons pour {len(pays)} pays.")


if __name__ == "__main__":
    main()
