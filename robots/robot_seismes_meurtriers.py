#!/usr/bin/env python3
"""
Robot Séismes meurtriers (08/12/2026, séance « Nouvelles sources »).

Source : NOAA NCEI, base mondiale des séismes significatifs (Global Significant Earthquake Database,
doi:10.7289/V5TD9V7K), service HazEL sans clé ni inscription. Données du gouvernement des États-Unis : domaine public
(citer NOAA NCEI). Un séisme y figure s'il a fait des victimes, au moins 1 million de dollars de dégâts, une magnitude
d'au moins 7,5, une intensité d'au moins X ou un tsunami. Complète le catalogue de l'USGS (magnitudes) par le bilan
humain, depuis l'Antiquité.

Historique gardé : seismes_ncei/seismes.json.gz sur la branche « archives » (jamais rien de retiré). Premier passage :
toute la base ; ensuite : les deux dernières années.
Lecture sur le site : build.py (risques_ville) → section « Séismes et volcans » (séismes meurtriers à moins de 300 km),
et « séismes meurtriers à X » dans la boîte à questions.

  python3 robots/robot_seismes_meurtriers.py --dossier <archives>
  python3 robots/robot_seismes_meurtriers.py --dossier <archives> --demo
"""
import argparse, gzip, json, os, random
from datetime import datetime, timezone
import commun as c
from robot_eruptions import hazel, date_ncei

API = "https://www.ngdc.noaa.gov/hazel/hazard-service/api/v1/earthquakes"
CHAMPS = ["date", "lieu", "pays", "latitude", "longitude", "magnitude", "morts", "dégâts (millions de dollars)", "intensité"]


def num(x, ent=False):
    try:
        return int(x) if ent else round(float(x), 1)
    except (TypeError, ValueError):
        return None


def convertir(items):
    res = {}
    for e in items:
        try:
            lat, lon = float(e["latitude"]), float(e["longitude"])
        except (KeyError, TypeError, ValueError):
            continue
        d = date_ncei(e)
        if not d:
            continue
        res[str(e.get("id") or f"{d}_{lat}_{lon}")] = [d, (e.get("locationName") or "").strip()[:80], (e.get("country") or "").strip()[:40],
                                                         round(lat, 3), round(lon, 3), num(e.get("eqMagnitude")),
                                                         num(e.get("deathsTotal", e.get("deaths")), True),
                                                         num(e.get("damageMillionsDollarsTotal", e.get("damageMillionsDollars"))), num(e.get("intensity"), True)]
    return res


def demo():
    res = {}
    for k, v in enumerate([v for v in c.villes() if v["niveau"] == "phare"][:20]):
        an = random.randint(1500, 2025)
        res[f"demo{k}"] = [f"{an}-{random.randint(1, 12):02d}-{random.randint(1, 28):02d}", f"Lieu de démonstration {k}", v.get("pays", ""),
                           round(v["lat"] + random.uniform(-1.5, 1.5), 3), round(v["lon"] + random.uniform(-1.5, 1.5), 3),
                           round(random.uniform(5.5, 8.5), 1), random.choice([None, 3, 120, 5400]), random.choice([None, 2.5, 800]), None]
    return res


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--dossier", required=True)
    p.add_argument("--demo", action="store_true")
    p.add_argument("--complet", action="store_true", help="retélécharger toute la base")
    a = p.parse_args()
    base = os.path.join(a.dossier, "seismes_ncei")
    os.makedirs(base, exist_ok=True)
    chemin = os.path.join(base, "seismes.json.gz")
    doc = {"source": "NOAA NCEI, Global Significant Earthquake Database (doi:10.7289/V5TD9V7K), domaine public",
           "lien": "https://www.ngdc.noaa.gov/hazel/view/hazards/earthquake/search", "champs": CHAMPS, "complet": False, "seismes": {}}
    if os.path.exists(chemin):
        with gzip.open(chemin, "rt", encoding="utf-8") as f:
            doc = json.load(f)
    sm = doc.setdefault("seismes", {})
    avant = len(sm)
    if a.demo:
        neuf = demo()
    else:
        params = {} if (a.complet or not doc.get("complet")) else {"minYear": datetime.now(timezone.utc).year - 2}
        items = hazel(API, params)
        if items is None:
            c.journal("seismes_meurtriers", "echec", raison="service HazEL de la NOAA injoignable", seismes=avant)
            raise SystemExit("Séismes meurtriers : aucune donnée, fichier conservé.")
        neuf = convertir(items)
        if not params and len(neuf) > 1000:
            doc["complet"] = True
        print(f"  {len(items)} séismes reçus.")
    if not neuf and not sm:
        c.journal("seismes_meurtriers", "echec", raison="réponse vide", seismes=0)
        raise SystemExit("Séismes meurtriers : réponse vide.")
    sm.update(neuf)
    doc["maj"] = c.horodatage()
    with open(chemin + ".tmp", "wb") as f:
        f.write(gzip.compress(json.dumps(doc, ensure_ascii=False, separators=(",", ":")).encode(), 9, mtime=0))
    os.replace(chemin + ".tmp", chemin)
    with open(os.path.join(base, "compte.json"), "w", encoding="utf-8") as f:
        json.dump({"seismes": len(sm), "maj": doc["maj"]}, f)
    c.journal("seismes_meurtriers", "ok", seismes=len(sm), ajoutes=len(sm) - avant, informations=len(sm) * 7, mode="démo" if a.demo else "réel")
    print(f"Séismes meurtriers : {len(sm)} gardés (+{len(sm) - avant}).")


if __name__ == "__main__":
    main()
