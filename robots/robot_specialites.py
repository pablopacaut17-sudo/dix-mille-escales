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


def interroger(classe, seuil):
    brut = c.http(SPARQL + "?" + urllib.parse.urlencode({"query": REQUETE % (classe, seuil), "format": "json"}), delai=60, timeout=300)
    if not brut:
        return None
    res = {}
    for b in json.loads(brut)["results"]["bindings"]:
        q = b["p"]["value"].rsplit("/", 1)[-1]
        nom = b.get("pLabel", {}).get("value", "")
        if not nom or nom == q:
            continue
        cc = b["cc"]["value"].upper()
        e = res.setdefault(cc, {}).setdefault(q, {"nom": nom, "n": int(float(b["sl"]["value"]))})
        if b.get("desc"):
            e["desc"] = b["desc"]["value"][:140]
    return res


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
    if not a.forcer and not a.demo and doc.get("maj"):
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
    doc["source"] = "Wikidata (CC0) : plats et boissons par pays d'origine (P495), rangés par nombre de Wikipédia"
    doc["maj"] = c.horodatage()
    c.ecrire("specialites.json", doc, compact=True)
    n = sum(len(x) for v in pays.values() for x in v.values())
    c.journal("specialites", "ok", pays=len(pays), specialites=n, informations=n * 3, mode="démo" if a.demo else "réel")
    print(f"Spécialités : {n} plats et boissons pour {len(pays)} pays.")


if __name__ == "__main__":
    main()
