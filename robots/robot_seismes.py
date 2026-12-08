#!/usr/bin/env python3
"""
Robot Séismes (08/12/2026, demande de Pablo « trouve toutes les sources gratuites et inclus-les »).

Source : catalogue des séismes de l'Institut d'études géologiques des États-Unis (USGS, ComCat, service FDSN
earthquake.usgs.gov/fdsnws/event/1/query), données du gouvernement fédéral américain : domaine public, sans clé ni
inscription. Crédit affiché : « USGS Earthquake Catalog (domaine public) ».

- Premier passage (ou --complet) : tous les séismes de magnitude 6 ou plus depuis 1900, période par période
  (moins de 20 000 événements par requête, limite du service).
- Passages suivants : les séismes de magnitude 4,5 ou plus des 45 derniers jours (les forts séismes récents
  arrivent aussi par là, et les magnitudes révisées remplacent les anciennes).

Historique gardé : catalogue unique seismes/catalogue.json.gz sur la branche « archives », un séisme n'en est jamais
retiré (clé = identifiant USGS). seismes/compte.json = nombre de séismes gardés.
Lecture sur le site : build.py (seismes_proches) → section « Séismes et volcans » de chaque fiche, et
« séismes à X » dans la boîte à questions.

  python3 robots/robot_seismes.py --dossier <archives>          (passage normal)
  python3 robots/robot_seismes.py --dossier <archives> --demo   (sans réseau, séismes factices)
"""
import argparse, csv, gzip, io, json, os, random, urllib.parse
from datetime import datetime, timedelta, timezone
import commun as c

URL = "https://earthquake.usgs.gov/fdsnws/event/1/query"
CHAMPS = ["date UTC", "latitude", "longitude", "magnitude", "profondeur (km)", "lieu (anglais, USGS)"]
PERIODES = [("1900-01-01", "1950-01-01"), ("1950-01-01", "1980-01-01"), ("1980-01-01", "2000-01-01"),
            ("2000-01-01", "2012-01-01"), ("2012-01-01", None)]


def telecharger(debut, fin, mag):
    p = {"format": "csv", "eventtype": "earthquake", "orderby": "time-asc", "minmagnitude": mag, "starttime": debut, "limit": 20000}
    if fin:
        p["endtime"] = fin
    brut = c.http(URL + "?" + urllib.parse.urlencode(p), delai=30, timeout=300)
    if brut is None:
        return None
    res = {}
    for r in csv.DictReader(io.StringIO(brut.decode("utf-8", "replace"))):
        try:
            res[r["id"]] = [r["time"][:16].replace("T", " "), round(float(r["latitude"]), 3), round(float(r["longitude"]), 3),
                            round(float(r["mag"]), 1), round(float(r["depth"] or 0)), (r.get("place") or "")[:80]]
        except (KeyError, ValueError, TypeError):
            continue
    return res


def demo():
    res = {}
    for k, v in enumerate([v for v in c.villes() if v["niveau"] == "phare"][:30]):
        for j in range(3):
            an = random.randint(1900, 2026)
            res[f"demo{k}_{j}"] = [f"{an}-0{random.randint(1, 9)}-1{j} 0{j}:00", round(v["lat"] + random.uniform(-1.5, 1.5), 3),
                                    round(v["lon"] + random.uniform(-1.5, 1.5), 3), round(random.uniform(4.5, 8.2), 1),
                                    random.randint(5, 60), f"{random.randint(5, 90)} km de {v['nom']}"]
    return res


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--dossier", required=True)
    p.add_argument("--demo", action="store_true")
    p.add_argument("--complet", action="store_true", help="retélécharger tout l'historique (magnitude 6 et plus depuis 1900)")
    a = p.parse_args()
    base = os.path.join(a.dossier, "seismes")
    os.makedirs(base, exist_ok=True)
    chemin = os.path.join(base, "catalogue.json.gz")
    doc = {"source": "USGS Earthquake Catalog (ComCat), domaine public", "lien": "https://earthquake.usgs.gov/earthquakes/search/",
           "champs": CHAMPS, "historique_complet": False, "seismes": {}}
    if os.path.exists(chemin):
        with gzip.open(chemin, "rt", encoding="utf-8") as f:
            doc = json.load(f)
    cat = doc.setdefault("seismes", {})
    avant = len(cat)
    echecs = 0
    if a.demo:
        nouveaux = [demo()]
    else:
        nouveaux = []
        if a.complet or not doc.get("historique_complet"):
            ok = True
            for debut, fin in PERIODES:
                r = telecharger(debut, fin, 6)
                print(f"  {debut} → {fin or 'aujourd’hui'} : {'échec' if r is None else len(r)} séismes M6+")
                if r is None:
                    ok, echecs = False, echecs + 1
                else:
                    nouveaux.append(r)
            doc["historique_complet"] = ok
        r = telecharger((datetime.now(timezone.utc) - timedelta(days=45)).strftime("%Y-%m-%d"), None, 4.5)
        print(f"  45 derniers jours : {'échec' if r is None else len(r)} séismes M4,5+")
        if r is None:
            echecs += 1
        else:
            nouveaux.append(r)
    if not nouveaux:
        c.journal("seismes", "echec", raison="USGS injoignable", seismes=len(cat))
        raise SystemExit("Séismes : aucune donnée téléchargée, catalogue conservé.")
    for r in nouveaux:
        cat.update(r)  # magnitude révisée = remplacée ; aucun séisme n'est retiré
    doc["maj"] = c.horodatage()
    with open(chemin + ".tmp", "wb") as f:
        f.write(gzip.compress(json.dumps(doc, ensure_ascii=False, separators=(",", ":")).encode(), 9, mtime=0))
    os.replace(chemin + ".tmp", chemin)
    with open(os.path.join(base, "compte.json"), "w", encoding="utf-8") as f:
        json.dump({"seismes": len(cat), "maj": doc["maj"], "historique_complet": doc.get("historique_complet")}, f)
    c.journal("seismes", "ok" if not echecs else "partiel", seismes=len(cat), ajoutes=len(cat) - avant, echecs=echecs,
              informations=len(cat) * 5, mode="démo" if a.demo else "réel")
    print(f"Séismes : {len(cat)} gardés (+{len(cat) - avant}), {echecs} requête(s) en échec.")


if __name__ == "__main__":
    main()
