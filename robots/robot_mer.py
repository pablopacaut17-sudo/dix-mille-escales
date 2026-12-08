#!/usr/bin/env python3
"""
Robot Température de la mer (08/12/2026, demande de Pablo « trouve toutes les sources gratuites et inclus-les »).

Source : NOAA OISST v2.1 (température de surface de la mer, analyse quotidienne, grille de 0,25°), servie par le
serveur ERDDAP de NOAA CoastWatch (coastwatch.pfeg.noaa.gov, jeu ncdcOisst21NrtAgg, version « préliminaire » à un jour
de décalage), sans clé ni inscription. Licence du jeu : « The data may be used and redistributed for free »
(données du gouvernement américain). Aucun appel à Open-Meteo (quota déjà plein).

Un seul téléchargement par passage : la grille mondiale du dernier jour disponible (latitudes −60° à 72°). Une ville
est « côtière » si une case de mer est à moins de RAYON km de son centre : on retient la case la plus proche.

Rangement (branche « archives ») : mer/AAAA.json.gz = {"villes": {id GeoNames: [[jour, °C], …]}} (un point par jour,
jamais réécrit) ; mer/compte.json. Lecture sur le site : « Température de la mer » sur la fiche des villes côtières
(build.py, fiche.js) et « température de la mer à X » dans la boîte à questions.

  python3 robots/robot_mer.py --dossier <archives>
  python3 robots/robot_mer.py --dossier <archives> --jour 2026-12-01     (un jour passé, rattrapage)
  python3 robots/robot_mer.py --dossier <archives> --demo
"""
import argparse, glob, gzip, json, math, os, random
from datetime import datetime, timedelta, timezone
import commun as c

ERDDAP = "https://coastwatch.pfeg.noaa.gov/erddap/griddap/ncdcOisst21NrtAgg.csv"
RAYON = 30  # km


def dist(a, b):
    t = math.pi / 180
    x = math.sin((b[0] - a[0]) * t / 2) ** 2 + math.cos(a[0] * t) * math.cos(b[0] * t) * math.sin((b[1] - a[1]) * t / 2) ** 2
    return 2 * 6371 * math.asin(math.sqrt(x))


def grille(jour):
    """(jour, {(lat, lon): °C}) ; lon ramenée entre −180 et 180."""
    t = f"({jour}T12:00:00Z)" if jour else "(last)"
    brut = c.http(f"{ERDDAP}?sst[{t}][(0.0)][(-59.875):1:(71.875)][(0.125):1:(359.875)]", delai=60, timeout=900)
    if not brut:
        return None, None
    res, quand = {}, None
    for k, ligne in enumerate(brut.decode("utf-8", "replace").splitlines()):
        if k < 2:  # en-tête et unités
            continue
        p = ligne.split(",")
        if len(p) < 5 or p[4] in ("NaN", ""):
            continue
        try:
            lat, lon, sst = float(p[2]), float(p[3]), float(p[4])
        except ValueError:
            continue
        quand = quand or p[0][:10]
        res[(lat, lon - 360 if lon > 180 else lon)] = round(sst, 1)
    return quand, res


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--dossier", required=True)
    p.add_argument("--demo", action="store_true")
    p.add_argument("--jour", help="AAAA-MM-JJ (défaut : dernier jour disponible)")
    a = p.parse_args()
    villes = c.villes()
    if a.demo:
        quand = (datetime.now(timezone.utc) - timedelta(days=1)).strftime("%Y-%m-%d")
        g = {}
        for v in [v for v in villes if v["niveau"] == "phare"][:25]:
            g[(round(v["lat"] * 4) / 4 + 0.125, round(v["lon"] * 4) / 4 + 0.125)] = round(random.uniform(8, 29), 1)
    else:
        quand, g = grille(a.jour)
    if not g:
        c.journal("mer", "echec", raison="serveur ERDDAP de NOAA CoastWatch injoignable ou réponse vide")
        raise SystemExit("Mer : aucune donnée, archives conservées.")
    index = {}
    for (la, lo), t in g.items():
        index.setdefault((math.floor(la), math.floor(lo)), []).append((la, lo, t))
    releves = {}
    for v in villes:
        best = None
        for i in (-1, 0, 1):
            for j in (-1, 0, 1):
                for la, lo, t in index.get((math.floor(v["lat"]) + i, ((math.floor(v["lon"]) + j + 180) % 360) - 180), ()):
                    d = dist((v["lat"], v["lon"]), (la, lo))
                    if d <= RAYON and (best is None or d < best[0]):
                        best = (d, t)
        if best:
            releves[str(v["id"])] = best[1]
    base = os.path.join(a.dossier, "mer")
    os.makedirs(base, exist_ok=True)
    chemin = os.path.join(base, quand[:4] + ".json.gz")
    doc = {"annee": quand[:4], "source": "NOAA OISST v2.1 (CoastWatch ERDDAP), libre de réutilisation", "champs": ["jour", "°C"], "villes": {}}
    if os.path.exists(chemin):
        with gzip.open(chemin, "rt", encoding="utf-8") as f:
            doc = json.load(f)
    ajouts = 0
    for gid, t in releves.items():
        l = doc["villes"].setdefault(gid, [])
        if any(x[0] == quand for x in l):
            continue
        l.append([quand, t]); l.sort(); ajouts += 1
    with open(chemin + ".tmp", "wb") as f:
        f.write(gzip.compress(json.dumps(doc, separators=(",", ":")).encode(), 9, mtime=0))
    os.replace(chemin + ".tmp", chemin)
    n = 0
    for f in glob.glob(os.path.join(base, "*.json.gz")):
        with gzip.open(f, "rt", encoding="utf-8") as fh:
            n += sum(len(x) for x in json.load(fh)["villes"].values())
    with open(os.path.join(base, "compte.json"), "w", encoding="utf-8") as f:
        json.dump({"releves": n, "villes_cotieres": len(releves), "dernier_jour": quand}, f)
    c.journal("mer", "ok", jour=quand, villes=len(releves), releves=n, ajoutes=ajouts, informations=n,
              mode="démo" if a.demo else "réel")
    print(f"Mer : {quand}, {len(releves)} villes côtières, {n} relevés gardés (+{ajouts}).")


if __name__ == "__main__":
    main()
