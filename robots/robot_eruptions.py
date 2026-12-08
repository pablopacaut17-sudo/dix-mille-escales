#!/usr/bin/env python3
"""
Robot Éruptions (08/12/2026, séance « Nouvelles sources » : « trouve toutes les sources gratuites et inclus-les »).

Source : NOAA NCEI, base mondiale des éruptions volcaniques significatives (Significant Volcanic Eruptions Database,
doi:10.7289/V5JW8BSH), service HazEL sans clé ni inscription. Données du gouvernement des États-Unis : domaine public
(citer NOAA NCEI). Une éruption est « significative » si elle a fait des victimes, des dégâts d'au moins 1 million de
dollars, un indice d'explosivité (VEI) d'au moins 6, ou a provoqué un tsunami ou un séisme majeur.

Historique gardé : eruptions/eruptions.json.gz sur la branche « archives » ; une éruption n'en est jamais retirée
(mise à jour si la NOAA la corrige). Premier passage : toute la base (de −4360 à aujourd'hui) ; ensuite : les deux
dernières années seulement. eruptions/compte.json = nombre d'éruptions.
Lecture sur le site : build.py (risques_ville) → section « Séismes et volcans » de chaque fiche (dernières éruptions à
moins de 150 km), et « éruptions près de X » dans la boîte à questions.

  python3 robots/robot_eruptions.py --dossier <archives>
  python3 robots/robot_eruptions.py --dossier <archives> --demo
"""
import argparse, gzip, json, os, random, time, urllib.parse
from datetime import datetime, timezone
import commun as c

API = "https://www.ngdc.noaa.gov/hazel/hazard-service/api/v1/volcanoes"
CHAMPS = ["date (année-mois-jour, mois et jour inconnus = 00)", "volcan", "lieu", "pays", "latitude", "longitude",
          "VEI (indice d'explosivité)", "morts", "identifiant NCEI"]


def hazel(url, params):
    """Toutes les pages d'un service HazEL de la NOAA ({items, totalPages}). None si la première page échoue."""
    res, page = [], 1
    while True:
        brut = c.http(url + "?" + urllib.parse.urlencode(dict(params, page=page, itemsPerPage=200)), delai=20, timeout=180)
        if brut is None:
            return res if res else None
        doc = json.loads(brut)
        items = doc if isinstance(doc, list) else (doc.get("items") or [])
        res.extend(items)
        total = 1 if isinstance(doc, list) else int(doc.get("totalPages") or 1)
        if page >= total or not items:
            return res
        page += 1
        time.sleep(0.5)


def date_ncei(e):
    an = e.get("year")
    if an is None:
        return None
    m, j = e.get("month") or 0, e.get("day") or 0
    return f"{int(an):05d}-{int(m):02d}-{int(j):02d}" if int(an) < 0 else f"{int(an):04d}-{int(m):02d}-{int(j):02d}"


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
        morts = e.get("deathsTotal", e.get("deaths"))
        res[str(e.get("id") or f"{d}_{lat}_{lon}")] = [d, (e.get("name") or "").strip()[:60], (e.get("location") or "").strip()[:60],
                                                         (e.get("country") or "").strip()[:40], round(lat, 3), round(lon, 3),
                                                         e.get("vei"), int(morts) if isinstance(morts, (int, float)) else None,
                                                         e.get("id")]
    return res


def demo():
    res = {}
    for k, v in enumerate([v for v in c.villes() if v["niveau"] == "phare"][:20]):
        for j in range(2):
            an = random.randint(1700, 2025)
            res[f"demo{k}_{j}"] = [f"{an}-{random.randint(1, 12):02d}-{random.randint(1, 28):02d}", f"Volcan de démonstration {k}",
                                   "Lieu", v.get("pays", ""), round(v["lat"] + random.uniform(-0.8, 0.8), 3),
                                   round(v["lon"] + random.uniform(-0.8, 0.8), 3), random.choice([None, 1, 2, 3, 4]),
                                   random.choice([None, 0, 12, 340]), 9000 + k]
    return res


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--dossier", required=True)
    p.add_argument("--demo", action="store_true")
    p.add_argument("--complet", action="store_true", help="retélécharger toute la base")
    a = p.parse_args()
    base = os.path.join(a.dossier, "eruptions")
    os.makedirs(base, exist_ok=True)
    chemin = os.path.join(base, "eruptions.json.gz")
    doc = {"source": "NOAA NCEI, Significant Volcanic Eruptions Database (doi:10.7289/V5JW8BSH), domaine public",
           "lien": "https://www.ngdc.noaa.gov/hazel/view/hazards/volcano/event-search", "champs": CHAMPS, "complet": False, "eruptions": {}}
    if os.path.exists(chemin):
        with gzip.open(chemin, "rt", encoding="utf-8") as f:
            doc = json.load(f)
    er = doc.setdefault("eruptions", {})
    avant = len(er)
    if a.demo:
        neuf = demo()
    else:
        params = {} if (a.complet or not doc.get("complet")) else {"minYear": datetime.now(timezone.utc).year - 2}
        items = hazel(API, params)
        if items is None:
            c.journal("eruptions", "echec", raison="service HazEL de la NOAA injoignable", eruptions=avant)
            raise SystemExit("Éruptions : aucune donnée, fichier conservé.")
        neuf = convertir(items)
        if not params and neuf:
            doc["complet"] = True
        print(f"  {len(items)} éruptions reçues ({'base complète' if not params else 'deux dernières années'}).")
    if not neuf and not er:
        c.journal("eruptions", "echec", raison="réponse vide", eruptions=0)
        raise SystemExit("Éruptions : réponse vide.")
    er.update(neuf)  # corrigée = remplacée ; jamais retirée
    doc["maj"] = c.horodatage()
    with open(chemin + ".tmp", "wb") as f:
        f.write(gzip.compress(json.dumps(doc, ensure_ascii=False, separators=(",", ":")).encode(), 9, mtime=0))
    os.replace(chemin + ".tmp", chemin)
    with open(os.path.join(base, "compte.json"), "w", encoding="utf-8") as f:
        json.dump({"eruptions": len(er), "maj": doc["maj"]}, f)
    c.journal("eruptions", "ok", eruptions=len(er), ajoutees=len(er) - avant, informations=len(er) * 6, mode="démo" if a.demo else "réel")
    print(f"Éruptions : {len(er)} gardées (+{len(er) - avant}).")


if __name__ == "__main__":
    main()
