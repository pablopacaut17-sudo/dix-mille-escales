#!/usr/bin/env python3
"""
Robot Carburants (08/12/2026, demande de Pablo « trouve toutes les sources gratuites et inclus-les »).

Source : flux instantané officiel des prix des carburants en France (ministère de l'Économie, prix-carburants.gouv.fr,
publié aussi sur data.gouv.fr « Prix des carburants en France – Flux instantané »), Licence Ouverte 2.0 (Etalab),
sans clé ni inscription : https://donnees.roulez-eco.fr/opendata/instantane (ZIP contenant un XML, une balise <pdv>
par station, coordonnées × 100 000, une balise <prix nom= valeur= maj=> par carburant).

Pour chaque ville de France (métropole et outre-mer) de data/villes.json : stations à moins de RAYON km, prix médian
et prix le plus bas de chaque carburant, et les 3 stations les moins chères en gazole et en SP95-E10.

Rangement (branche « archives ») :
- carburants/actuel.json.gz : {"maj", "villes": {id: {"n": stations, "prix": {carburant: [médian, mini]}, "moins_cheres": […]}}}
- carburants/historique.json.gz : {"champs": [...], "villes": {id: [[jour, gazole, e10, sp98, sp95, e85, gpl], …]}}
  (prix médians, un point par jour, jamais réécrit : l'historique grandit chaque jour).
Lecture sur le site : section « Prix des carburants » des fiches des villes françaises (build.py, fiche.js) et
« prix du gazole à X » dans la boîte à questions.

  python3 robots/robot_carburants.py --dossier <archives>
  python3 robots/robot_carburants.py --dossier <archives> --demo
"""
import argparse, gzip, io, json, math, os, random, statistics, zipfile
import xml.etree.ElementTree as ET
import commun as c

URL = "https://donnees.roulez-eco.fr/opendata/instantane"
RAYON = 5  # km autour du centre de la ville
PAYS = {"FR", "GP", "MQ", "GF", "RE", "YT"}
CARBURANTS = ["Gazole", "E10", "SP98", "SP95", "E85", "GPLc"]


def dist(a, b):
    t = math.pi / 180
    x = math.sin((b[0] - a[0]) * t / 2) ** 2 + math.cos(a[0] * t) * math.cos(b[0] * t) * math.sin((b[1] - a[1]) * t / 2) ** 2
    return 2 * 6371 * math.asin(math.sqrt(x))


def stations_reelles():
    brut = c.http(URL, delai=30, timeout=300)
    if not brut:
        return None
    with zipfile.ZipFile(io.BytesIO(brut)) as z:
        xml = z.read(next(n for n in z.namelist() if n.lower().endswith(".xml")))
    res = []
    for pdv in ET.fromstring(xml).iter("pdv"):
        try:
            lat, lon = float(pdv.get("latitude")) / 100000, float(pdv.get("longitude")) / 100000
        except (TypeError, ValueError):
            continue
        prix = {}
        for p in pdv.iter("prix"):
            try:
                val = float(p.get("valeur"))
            except (TypeError, ValueError):
                continue
            if val > 20:  # ancien format en millièmes d'euro
                val /= 1000
            if p.get("nom") in CARBURANTS and 0.3 < val < 5:
                prix[p.get("nom")] = round(val, 3)
        if prix and lat and lon:
            res.append({"lat": lat, "lon": lon, "adresse": (pdv.findtext("adresse") or "").strip().title()[:70],
                        "ville": (pdv.findtext("ville") or "").strip().title()[:40], "cp": pdv.get("cp") or "", "prix": prix})
    return res


def stations_demo(villes):
    res = []
    for v in villes[:40]:
        for k in range(6):
            res.append({"lat": v["lat"] + random.uniform(-0.03, 0.03), "lon": v["lon"] + random.uniform(-0.03, 0.03),
                        "adresse": f"{k + 1} avenue de la Démonstration", "ville": v["nom"], "cp": "00000",
                        "prix": {"Gazole": round(random.uniform(1.6, 1.9), 3), "E10": round(random.uniform(1.65, 1.95), 3),
                                 "SP98": round(random.uniform(1.75, 2.05), 3)}})
    return res


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--dossier", required=True)
    p.add_argument("--demo", action="store_true")
    a = p.parse_args()
    villes = [v for v in c.villes() if v["pays"] in PAYS]
    st = stations_demo(villes) if a.demo else stations_reelles()
    if not st:
        c.journal("carburants", "echec", raison="flux des prix des carburants injoignable ou vide")
        raise SystemExit("Carburants : aucune station, archives conservées.")
    grille = {}
    for s in st:
        grille.setdefault((math.floor(s["lat"] * 10), math.floor(s["lon"] * 10)), []).append(s)
    actuel, jour = {}, c.horodatage()[:10]
    for v in villes:
        proches = []
        i0, j0 = math.floor(v["lat"] * 10), math.floor(v["lon"] * 10)
        for i in range(i0 - 1, i0 + 2):
            for j in range(j0 - 1, j0 + 2):
                for s in grille.get((i, j), ()):
                    if dist((v["lat"], v["lon"]), (s["lat"], s["lon"])) <= RAYON:
                        proches.append(s)
        if not proches:
            continue
        prix = {}
        for cb in CARBURANTS:
            l = [s["prix"][cb] for s in proches if cb in s["prix"]]
            if l:
                prix[cb] = [round(statistics.median(l), 3), min(l)]
        mc = []
        for cb in ("Gazole", "E10"):
            for s in sorted((s for s in proches if cb in s["prix"]), key=lambda s: s["prix"][cb])[:3]:
                mc.append([cb, s["prix"][cb], s["adresse"], s["ville"],
                           round(dist((v["lat"], v["lon"]), (s["lat"], s["lon"])), 1)])
        actuel[str(v["id"])] = {"n": len(proches), "prix": prix, "moins_cheres": mc}
    base = os.path.join(a.dossier, "carburants")
    os.makedirs(base, exist_ok=True)

    def ecrire(nom, doc):
        with open(os.path.join(base, nom + ".tmp"), "wb") as f:
            f.write(gzip.compress(json.dumps(doc, ensure_ascii=False, separators=(",", ":")).encode(), 9, mtime=0))
        os.replace(os.path.join(base, nom + ".tmp"), os.path.join(base, nom))

    ecrire("actuel.json.gz", {"maj": c.horodatage(), "source": "Prix des carburants en France, flux instantané (Licence Ouverte 2.0)",
                              "rayon_km": RAYON, "villes": actuel})
    chemin = os.path.join(base, "historique.json.gz")
    hist = {"champs": ["jour"] + [f"{cb} (€/l, prix médian)" for cb in CARBURANTS], "villes": {}}
    if os.path.exists(chemin):
        with gzip.open(chemin, "rt", encoding="utf-8") as f:
            hist = json.load(f)
    ajouts = 0
    for gid, x in actuel.items():
        l = hist["villes"].setdefault(gid, [])
        if l and l[-1][0] == jour:
            continue  # un point par jour : le premier relevé du jour est gardé
        l.append([jour] + [x["prix"].get(cb, [None])[0] for cb in CARBURANTS])
        ajouts += 1
    ecrire("historique.json.gz", hist)
    points = sum(len(l) for l in hist["villes"].values())
    with open(os.path.join(base, "compte.json"), "w", encoding="utf-8") as f:
        json.dump({"stations": len(st), "villes": len(actuel), "points": points, "maj": c.horodatage()}, f)
    c.journal("carburants", "ok", stations=len(st), villes=len(actuel), points=points, ajoutes=ajouts,
              informations=points * 3, mode="démo" if a.demo else "réel")
    print(f"Carburants : {len(st)} stations, {len(actuel)} villes, {points} points d'historique (+{ajouts}).")


if __name__ == "__main__":
    main()
