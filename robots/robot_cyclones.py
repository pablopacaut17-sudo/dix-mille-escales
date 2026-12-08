#!/usr/bin/env python3
"""
Robot Cyclones (08/12/2026, séance « Nouvelles sources »).

Source : NOAA NCEI, IBTrACS v04r01 (International Best Track Archive for Climate Stewardship, doi:10.25921/82ty-9e16),
trajectoires de tous les cyclones tropicaux du monde, fichiers CSV sans clé ni inscription. Données du gouvernement des
États-Unis : domaine public (citer NOAA IBTrACS ; inscription des utilisateurs facultative, non faite).
Seuls les points de trajectoire où le vent soutenu atteint la force d'une tempête tropicale (34 nœuds, 63 km/h) sont
gardés : vent de l'agence américaine (USA_WIND, moyenne sur 1 min) sinon celui de l'OMM (WMO_WIND).

Historique gardé : cyclones/cyclones.json.gz sur la branche « archives » ; une tempête n'en est jamais retirée (mise à
jour quand IBTrACS la corrige). Premier passage : fichier « since1980 » (≈ 150 Mo) ; ensuite : fichier « last3years »
(tempêtes récentes et en cours). cyclones/compte.json = nombres.
Lecture sur le site : build.py (risques_ville) → section « Tsunamis et cyclones » des fiches (tempêtes passées à moins
de 150 km depuis 1980, mois les plus exposés = saison des cyclones), et « cyclones à X » dans la boîte à questions.

  python3 robots/robot_cyclones.py --dossier <archives>
  python3 robots/robot_cyclones.py --dossier <archives> --demo
"""
import argparse, csv, gzip, io, json, os, random
import commun as c

BASE = "https://www.ncei.noaa.gov/data/international-best-track-archive-for-climate-stewardship-ibtracs/v04r01/access/csv/"
COMPLET, RECENT = BASE + "ibtracs.since1980.list.v04r01.csv", BASE + "ibtracs.last3years.list.v04r01.csv"
SEUIL_KT = 34


def lire_csv(brut):
    """{sid: {"n": nom, "s": saison, "b": bassin, "p": [[« AAAA-MM-JJ HH », lat, lon, vent en nœuds], …]}}."""
    res = {}
    for r in csv.DictReader(io.StringIO(brut.decode("utf-8", "replace"))):
        try:
            lat, lon = float(r["LAT"]), float(r["LON"])
        except (KeyError, TypeError, ValueError):
            continue  # 2e ligne d'en-tête (unités) ou point incomplet
        if "spur" in (r.get("TRACK_TYPE") or "").lower():
            continue
        vent = None
        for k in ("USA_WIND", "WMO_WIND"):
            try:
                vent = float(r.get(k) or "")
                break
            except ValueError:
                continue
        sid = (r.get("SID") or "").strip()
        if not sid:
            continue
        nom = (r.get("NAME") or "").strip()
        t = res.setdefault(sid, {"n": "" if nom in ("NOT_NAMED", "UNNAMED") else nom.title(), "s": r.get("SEASON", ""),
                                 "b": (r.get("BASIN") or "").strip(), "p": []})
        if vent is not None and vent >= SEUIL_KT:
            lon = ((lon + 180) % 360) - 180
            t["p"].append([(r.get("ISO_TIME") or "")[:13], round(lat, 2), round(lon, 2), int(vent)])
    return {k: v for k, v in res.items() if v["p"]}


def demo():
    res = {}
    for k, v in enumerate([v for v in c.villes() if v["niveau"] == "phare"][:15]):
        for j in range(3):
            an, la, lo = random.randint(1980, 2025), v["lat"] - 2, v["lon"] - 2
            pts = []
            for h in range(12):
                pts.append([f"{an}-{random.choice([8, 9, 10]):02d}-1{j} {h * 3 % 24:02d}", round(la + h * 0.35, 2), round(lo + h * 0.35, 2),
                            random.randint(34, 140)])
            res[f"DEMO{k}_{j}"] = {"n": f"Démo-{k}{j}", "s": str(an), "b": "WP", "p": pts}
    return res


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--dossier", required=True)
    p.add_argument("--demo", action="store_true")
    p.add_argument("--complet", action="store_true", help="relire tout le fichier depuis 1980")
    a = p.parse_args()
    base = os.path.join(a.dossier, "cyclones")
    os.makedirs(base, exist_ok=True)
    chemin = os.path.join(base, "cyclones.json.gz")
    doc = {"source": "NOAA NCEI, IBTrACS v04r01 (doi:10.25921/82ty-9e16), domaine public",
           "lien": "https://www.ncei.noaa.gov/products/international-best-track-archive",
           "champs": ["heure UTC (AAAA-MM-JJ HH)", "latitude", "longitude", "vent soutenu (nœuds)"],
           "seuil_noeuds": SEUIL_KT, "complet": False, "tempetes": {}}
    if os.path.exists(chemin):
        with gzip.open(chemin, "rt", encoding="utf-8") as f:
            doc = json.load(f)
    tp = doc.setdefault("tempetes", {})
    avant = len(tp)
    if a.demo:
        neuf = demo()
    else:
        complet = a.complet or not doc.get("complet")
        brut = c.http(COMPLET if complet else RECENT, delai=60, timeout=900)
        if not brut:
            c.journal("cyclones", "echec", raison="IBTrACS injoignable", tempetes=avant)
            raise SystemExit("Cyclones : aucune donnée, fichier conservé.")
        neuf = lire_csv(brut)
        print(f"  {len(brut) // 1_000_000} Mo lus, {len(neuf)} tempêtes ({'depuis 1980' if complet else '3 dernières années'}).")
        if complet and len(neuf) > 1000:
            doc["complet"] = True
    if not neuf and not tp:
        c.journal("cyclones", "echec", raison="fichier vide ou illisible", tempetes=0)
        raise SystemExit("Cyclones : fichier vide.")
    tp.update(neuf)  # corrigée = remplacée ; jamais retirée
    doc["maj"] = c.horodatage()
    with open(chemin + ".tmp", "wb") as f:
        f.write(gzip.compress(json.dumps(doc, ensure_ascii=False, separators=(",", ":")).encode(), 9, mtime=0))
    os.replace(chemin + ".tmp", chemin)
    pts = sum(len(t["p"]) for t in tp.values())
    with open(os.path.join(base, "compte.json"), "w", encoding="utf-8") as f:
        json.dump({"tempetes": len(tp), "points": pts, "maj": doc["maj"]}, f)
    c.journal("cyclones", "ok", tempetes=len(tp), points=pts, ajoutees=len(tp) - avant, informations=pts * 3,
              mode="démo" if a.demo else "réel")
    print(f"Cyclones : {len(tp)} tempêtes gardées (+{len(tp) - avant}), {pts} points.")


if __name__ == "__main__":
    main()
