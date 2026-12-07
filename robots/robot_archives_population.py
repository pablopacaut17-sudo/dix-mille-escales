#!/usr/bin/env python3
"""
Robot Archives de la population (07/12/2026, PRIORITÉ N°1 de Pablo, point 6 : « séries historiques par ville »).
La fiche ne montre qu'un chiffre de population ; Wikidata garde souvent toute la série des recensements (propriété
P1082, datée par P585). Ce robot relève toute la série de chaque ville et la garde : une valeur déjà archivée n'est
jamais supprimée, les nouvelles s'ajoutent.

Source : Wikidata (CC0), requêtes SPARQL par paquets de 150 villes, ville retrouvée par son identifiant GeoNames
(propriété P1566), les plus peuplées d'abord ; reprend chaque passage là où le précédent s'est arrêté (etat.json),
puis recommence la liste (mise à jour des séries).
Rangement (branche « archives ») : population/<CC>.json.gz = {"villes": {id GeoNames: [[année, habitants], …]}} ;
population/compte.json. Lecture : « La population au fil du temps » sur les fiches (build.py, static/fiche.js) et
« population de Lyon en 1990 » dans la boîte à questions.

  python3 robots/robot_archives_population.py --dossier <archives> [--villes 15000]
  python3 robots/robot_archives_population.py --dossier <archives> --demo
"""
import argparse, glob, gzip, json, os, time, urllib.parse
import commun as c

SPARQL = "https://query.wikidata.org/sparql"
PAQUET = 150


def requete(ids):
    q = ("SELECT ?gn ?pop ?date WHERE { VALUES ?gn { %s } ?item wdt:P1566 ?gn ; p:P1082 ?st . ?st ps:P1082 ?pop ; "
         "pq:P585 ?date ; wikibase:rank ?rang . FILTER(?rang != wikibase:DeprecatedRank) }") % " ".join(f'"{i}"' for i in ids)
    brut = c.http(SPARQL, donnees=urllib.parse.urlencode({"query": q, "format": "json"}).encode(), essais=3, delai=20, timeout=90)
    try:
        return json.loads(brut)["results"]["bindings"] if brut else None
    except (ValueError, KeyError):
        return None


def lire_gz(chemin):
    try:
        with gzip.open(chemin, "rt", encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {"source": "Wikidata (CC0), propriété P1082 datée par P585", "villes": {}}


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--dossier", required=True)
    p.add_argument("--villes", type=int, default=15000, help="villes relues par passage")
    p.add_argument("--demo", action="store_true")
    a = p.parse_args()
    base = os.path.join(a.dossier, "population")
    os.makedirs(base, exist_ok=True)
    V = sorted(c.villes(), key=lambda v: -(v.get("population") or 0))
    if a.demo:
        V = V[:5]
    etat_ = os.path.join(base, "etat.json")
    try:
        etat = json.load(open(etat_, encoding="utf-8"))
    except (OSError, ValueError):
        etat = {}
    debut = int(etat.get("position") or 0) % max(1, len(V))
    lot = (V[debut:] + V[:debut])[:min(a.villes, len(V))]
    pays_de = {str(v["id"]): v["pays"] for v in V}
    nouvelles, lues, refus, ajouts = {}, 0, 0, 0
    for i in range(0, len(lot), PAQUET):
        ids = [str(v["id"]) for v in lot[i:i + PAQUET]]
        if a.demo:
            rep = [{"gn": {"value": g}, "pop": {"value": str(1000 * (k + 1) + an)}, "date": {"value": f"{1990 + 10 * an}-01-01T00:00:00Z"}}
                   for k, g in enumerate(ids) for an in range(3)]
        else:
            rep = requete(ids)
            if rep is None:
                refus += 1
                if refus >= 5:
                    print("Wikidata refuse 5 fois : arrêt propre, reprise au prochain passage."); break
                time.sleep(30); continue
            time.sleep(1)
        for r in rep:
            try:
                g, n, an = r["gn"]["value"], round(float(r["pop"]["value"])), int(r["date"]["value"][:4])
            except (KeyError, ValueError):
                continue
            if n > 0 and 1000 < an <= 2100 and g in pays_de:
                nouvelles.setdefault(g, set()).add((an, n))
        lues += len(ids)
    # Fusion par pays (une valeur archivée n'est jamais supprimée ; une seule valeur par année : la plus récente relue)
    par_pays = {}
    for g, s in nouvelles.items():
        par_pays.setdefault(pays_de[g], {})[g] = s
    for cc, vil in par_pays.items():
        chemin = os.path.join(base, cc + ".json.gz")
        doc = lire_gz(chemin)
        anc = doc.setdefault("villes", {})
        for g, s in vil.items():
            serie = {x[0]: x[1] for x in anc.get(g, [])}
            for an, n in sorted(s):
                if an not in serie:
                    serie[an] = n; ajouts += 1
            anc[g] = [[an, n] for an, n in sorted(serie.items())]
        with open(chemin + ".tmp", "wb") as f:
            f.write(gzip.compress(json.dumps(doc, separators=(",", ":")).encode(), 9, mtime=0))
        os.replace(chemin + ".tmp", chemin)
    etat.update({"position": (debut + lues) % max(1, len(V)), "maj": c.horodatage()})
    with open(etat_, "w", encoding="utf-8") as f:
        json.dump(etat, f)
    n_villes = n_val = 0
    for f in glob.glob(os.path.join(base, "*.json.gz")):
        vil = lire_gz(f).get("villes") or {}
        n_villes += len(vil); n_val += sum(len(x) for x in vil.values())
    with open(os.path.join(base, "compte.json"), "w", encoding="utf-8") as f:
        json.dump({"villes": n_villes, "valeurs": n_val}, f)
    c.journal("archives_population", "ok" if refus == 0 else "partiel", villes_lues=lues, villes_avec_serie=n_villes,
              valeurs=n_val, ajoutees=ajouts, informations=n_val * 2, mode="démo" if a.demo else "réel")
    print(f"Archives de la population : {lues} villes relues, {n_villes} villes avec une série, {n_val} valeurs (+{ajouts}).")


if __name__ == "__main__":
    main()
