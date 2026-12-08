#!/usr/bin/env python3
"""
Robot Volcans (08/12/2026, demande de Pablo « trouve toutes les sources gratuites et inclus-les »).

Source : Wikidata (CC0, sans clé) : tous les volcans qui portent un identifiant du Global Volcanism Program du
Smithsonian (propriété P1886, c'est-à-dire les volcans actifs depuis 12 000 ans environ), avec leurs coordonnées,
leur altitude (P2044) et leur type. Les données du Smithsonian elles-mêmes ne sont pas reprises (conditions
d'utilisation non libres) : le site donne seulement un lien vers la page du volcan sur volcano.si.edu.

Historique gardé : volcans/volcans.json.gz sur la branche « archives » ; un volcan n'en est jamais retiré, la date à
laquelle le robot l'a vu pour la première fois est notée. volcans/compte.json = nombre de volcans.
Lecture sur le site : build.py (volcans_proches) → section « Séismes et volcans » de chaque fiche, et
« volcans près de X » dans la boîte à questions.

  python3 robots/robot_volcans.py --dossier <archives>
  python3 robots/robot_volcans.py --dossier <archives> --demo
"""
import argparse, gzip, json, os, random, urllib.parse
import commun as c

SPARQL = "https://query.wikidata.org/sparql"
REQUETE = """SELECT ?v ?vLabel ?gvp ?c ?alt ?typeLabel WHERE {
  ?v wdt:P1886 ?gvp ; wdt:P625 ?c .
  OPTIONAL { ?v wdt:P2044 ?alt }
  OPTIONAL { ?v wdt:P31 ?type }
  SERVICE wikibase:label { bd:serviceParam wikibase:language "fr,en". }
}"""


def interroger():
    brut = c.http(SPARQL + "?" + urllib.parse.urlencode({"query": REQUETE, "format": "json"}), delai=30, timeout=300)
    if not brut:
        return None
    res = {}
    for b in json.loads(brut)["results"]["bindings"]:
        q = b["v"]["value"].rsplit("/", 1)[-1]
        pt = b["c"]["value"]  # « Point(lon lat) »
        try:
            lon, lat = (float(x) for x in pt[pt.index("(") + 1:pt.index(")")].split())
        except ValueError:
            continue
        nom = b.get("vLabel", {}).get("value", "")
        if not nom or nom == q:
            continue
        e = res.setdefault(q, {"nom": nom, "lat": round(lat, 4), "lon": round(lon, 4), "gvp": b["gvp"]["value"], "types": []})
        if b.get("alt") and "alt" not in e:
            try:
                e["alt"] = round(float(b["alt"]["value"]))
            except ValueError:
                pass
        t = b.get("typeLabel", {}).get("value", "")
        if t and not t.startswith("Q") and t not in e["types"]:
            e["types"].append(t)
    return res


def demo():
    res = {}
    for k, v in enumerate([v for v in c.villes() if v["niveau"] == "phare"][:20]):
        res[f"Qdemo{k}"] = {"nom": f"Volcan de démonstration {k}", "lat": round(v["lat"] + random.uniform(-0.6, 0.6), 4),
                            "lon": round(v["lon"] + random.uniform(-0.6, 0.6), 4), "gvp": str(210000 + k),
                            "alt": random.randint(300, 4500), "types": [random.choice(["stratovolcan", "volcan bouclier", "caldeira"])]}
    return res


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--dossier", required=True)
    p.add_argument("--demo", action="store_true")
    a = p.parse_args()
    base = os.path.join(a.dossier, "volcans")
    os.makedirs(base, exist_ok=True)
    chemin = os.path.join(base, "volcans.json.gz")
    doc = {"source": "Wikidata (CC0), volcans portant un identifiant du Global Volcanism Program (Smithsonian)", "volcans": {}}
    if os.path.exists(chemin):
        with gzip.open(chemin, "rt", encoding="utf-8") as f:
            doc = json.load(f)
    vol = doc.setdefault("volcans", {})
    avant = len(vol)
    neuf = demo() if a.demo else interroger()
    if not neuf:
        c.journal("volcans", "echec", raison="Wikidata injoignable ou réponse vide", volcans=avant)
        raise SystemExit("Volcans : aucune donnée, fichier conservé.")
    jour = c.horodatage()[:10]
    for q, e in neuf.items():
        e["vu_le"] = (vol.get(q) or {}).get("vu_le") or jour
        vol[q] = e  # mis à jour, jamais retiré
    doc["maj"] = c.horodatage()
    with open(chemin + ".tmp", "wb") as f:
        f.write(gzip.compress(json.dumps(doc, ensure_ascii=False, separators=(",", ":")).encode(), 9, mtime=0))
    os.replace(chemin + ".tmp", chemin)
    with open(os.path.join(base, "compte.json"), "w", encoding="utf-8") as f:
        json.dump({"volcans": len(vol), "maj": doc["maj"]}, f)
    c.journal("volcans", "ok", volcans=len(vol), ajoutes=len(vol) - avant, informations=len(vol) * 4, mode="démo" if a.demo else "réel")
    print(f"Volcans : {len(vol)} gardés (+{len(vol) - avant}).")


if __name__ == "__main__":
    main()
