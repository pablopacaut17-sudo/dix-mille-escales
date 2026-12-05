#!/usr/bin/env python3
"""
Robot Archives NOAA (05/12/2026, choix de Pablo) : complète les archives météo quotidiennes avec les relevés des
stations météo du monde entier (NOAA GHCN-Daily, domaine public, sans quota), pour les villes qu'Open-Meteo gratuit
n'a pas pu servir (quota d'environ 10 000 appels par jour, soit ≈ 5 000 villes).

Principe : chaque ville sans relevé Open-Meteo reçoit celui de la station la plus proche (à moins de RAYON_KM), si
cette station a mesuré ce jour-là les températures minimale ET maximale (contrôle qualité NOAA réussi). Les stations
transmettent avec quelques jours de retard : le robot repasse sur les JOURS derniers jours et ne fait qu'AJOUTER des
villes (une valeur déjà archivée n'est jamais modifiée).

Source : fichier annuel de GHCN-Daily (une ligne par station, jour et mesure : ID,AAAAMMJJ,ÉLÉMENT,VALEUR,M,Q,S,HEURE),
mis à jour chaque jour ; liste des stations ghcnd-stations.txt (colonnes fixes).
Rangement : même fichier que le robot Archives météo (meteo/AAAA/AAAA-MM-JJ.json.gz), champ « stations » :
{identifiant GeoNames: [station, distance en km, nom]} pour citer la source de chaque valeur.

  python3 robots/robot_archives_noaa.py --dossier <archives>              # les 10 derniers jours
  python3 robots/robot_archives_noaa.py --dossier <archives> --demo       # données inventées, sans réseau
"""
import argparse, gzip, io, json, math, os, sys, time, urllib.request
from datetime import date, timedelta
import commun as c

RAYON_KM = 25          # au-delà, le temps de la station ne dit plus grand-chose de celui de la ville
JOURS = 10             # fenêtre repassée chaque jour (retards de transmission des stations)
CHAMPS = ["tmax_c", "tmin_c", "pluie_mm", "vent_max_kmh", "soleil_h"]  # mêmes champs que robot_archives_meteo.py
MIROIRS = ["https://noaa-ghcn-pds.s3.amazonaws.com/{chemin}",                      # NOAA Open Data (AWS)
           "https://www.ncei.noaa.gov/pub/data/ghcn/daily/{chemin}"]              # NCEI
ELEMENTS = {"TMAX", "TMIN", "PRCP", "WSF2", "TSUN"}


def telecharger(chemin_aws, chemin_ncei):
    """Flux binaire du premier miroir qui répond (gros fichier : lu au fil de l'eau, pas en mémoire)."""
    for m, ch in zip(MIROIRS, (chemin_aws, chemin_ncei)):
        url = m.format(chemin=ch)
        for essai in range(3):
            try:
                return urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": c.USER_AGENT}), timeout=300)
            except Exception as e:
                print(f"    {url} : {e}", file=sys.stderr)
                time.sleep(20 * (essai + 1))
    return None


def stations_noaa():
    """{station: (lat, lon, nom)} d'après ghcnd-stations.txt (ID 1-11, LAT 13-20, LON 22-30, NOM 42-71)."""
    r = telecharger("ghcnd-stations.txt", "ghcnd-stations.txt")
    if not r:
        return None
    st = {}
    for l in io.TextIOWrapper(r, encoding="utf-8", errors="replace"):
        try:
            st[l[0:11]] = (float(l[12:20]), float(l[21:30]), l[41:71].strip())
        except ValueError:
            continue
    return st


def mesures(annees, jours):
    """{jour ISO: {station: {élément: valeur}}} pour les jours voulus, contrôle qualité réussi (drapeau Q vide)."""
    voulus = {j.replace("-", ""): j for j in jours}
    res = {j: {} for j in jours}
    for an in sorted(annees):
        r = telecharger(f"csv.gz/by_year/{an}.csv.gz", f"by_year/{an}.csv.gz")
        if not r:
            print(f"Fichier NOAA {an} introuvable.", file=sys.stderr)
            continue
        n = 0
        for l in io.TextIOWrapper(gzip.GzipFile(fileobj=r), encoding="ascii", errors="replace"):
            p = l.split(",")
            if len(p) < 6 or p[1] not in voulus or p[2] not in ELEMENTS or p[5].strip():
                continue
            try:
                res[voulus[p[1]]].setdefault(p[0], {})[p[2]] = int(p[3])
                n += 1
            except ValueError:
                continue
        print(f"NOAA {an} : {nb(n)} mesures retenues.")
    return res


def valeurs(m):
    """Mesures NOAA (dixièmes de °C, de mm, de m/s ; minutes) → [tmax, tmin, pluie, vent km/h, soleil h] ou None."""
    if "TMAX" not in m or "TMIN" not in m:
        return None
    tmax, tmin = m["TMAX"] / 10, m["TMIN"] / 10
    pl = m["PRCP"] / 10 if "PRCP" in m else None
    vent = round(m["WSF2"] / 10 * 3.6) if "WSF2" in m else None
    sol = round(m["TSUN"] / 60, 1) if "TSUN" in m else None
    if not (-90 <= tmin <= tmax <= 60) or (pl is not None and not 0 <= pl <= 2000) or (vent is not None and not 0 <= vent <= 450) \
            or (sol is not None and not 0 <= sol <= 24):
        return None
    return [round(tmax, 1), round(tmin, 1), None if pl is None else round(pl, 1), vent, sol]


def nb(n):
    return f"{n:,}".replace(",", " ")


def distance(a, b, c_, d):
    r = math.radians
    h = math.sin(r(c_ - a) / 2) ** 2 + math.cos(r(a)) * math.cos(r(c_)) * math.sin(r(d - b) / 2) ** 2
    return 12742 * math.asin(math.sqrt(h))


def plus_proches(villes, stations):
    """{id ville: [(km, station), …]} triés, stations à moins de RAYON_KM (grille de 0,5° pour aller vite)."""
    grille = {}
    for s, (la, lo, _) in stations.items():
        grille.setdefault((int(la // 0.5), int(lo // 0.5)), []).append(s)
    res = {}
    for v in villes:
        gi, gj = int(v["lat"] // 0.5), int(v["lon"] // 0.5)
        l = []
        for i in (gi - 1, gi, gi + 1):
            for j in (gj - 1, gj, gj + 1):
                for s in grille.get((i, j), ()):
                    km = distance(v["lat"], v["lon"], stations[s][0], stations[s][1])
                    if km <= RAYON_KM:
                        l.append((round(km, 1), s))
        if l:
            res[str(v["id"])] = sorted(l)
    return res


def demo_donnees(villes, jours):
    st = {f"DEMO{i:07d}": (v["lat"] + 0.05, v["lon"], f"Station {v['nom']}") for i, v in enumerate(villes)}
    me = {j: {s: {"TMAX": 123, "TMIN": 41, "PRCP": 4, "WSF2": 50} for s in st} for j in jours}
    return st, me


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--dossier", required=True, help="dossier des archives (copie de la branche « archives »)")
    p.add_argument("--jours", type=int, default=JOURS)
    p.add_argument("--demo", action="store_true")
    a = p.parse_args()
    hier = date.today() - timedelta(days=1)
    jours = [(hier - timedelta(days=k)).isoformat() for k in range(a.jours)]
    villes = [v for v in c.villes() if isinstance(v.get("lat"), (int, float))]
    if a.demo:
        villes = villes[:5]
        stations, mes = demo_donnees(villes, jours)
    else:
        stations = stations_noaa()
        if not stations:
            c.journal("archives_noaa", "echec", raison="liste des stations NOAA injoignable")
            print("Liste des stations NOAA injoignable."); return
        mes = mesures({j[:4] for j in jours}, jours)
    proches = plus_proches(villes, stations)
    print(f"{nb(len(stations))} stations ; {nb(len(proches))} villes ont une station à moins de {RAYON_KM} km.")
    bilan, total_ajout = {}, 0
    for jour in jours:
        chemin = os.path.join(a.dossier, "meteo", jour[:4], jour + ".json.gz")
        doc = {"jour": jour, "source": "Open-Meteo (CC BY 4.0)", "champs": CHAMPS,
               "cle": "identifiant GeoNames de la ville (data/villes.json, champ id)", "villes": {}}
        if os.path.exists(chemin):
            with gzip.open(chemin, "rt", encoding="utf-8") as f:
                doc = json.load(f)
        if doc.get("champs") != CHAMPS:
            print(f"{jour} : champs inattendus, jour laissé tel quel."); continue
        vil, st_ = doc.setdefault("villes", {}), doc.setdefault("stations", {})
        m_jour, ajout = mes.get(jour) or {}, 0
        for gid, liste in proches.items():
            if gid in vil:
                continue  # jamais de remplacement : Open-Meteo ou un relevé déjà archivé l'emporte
            for km, s in liste:
                val = valeurs(m_jour.get(s) or {})
                if val:
                    vil[gid], st_[gid] = val, [s, km, stations[s][2].title()]
                    ajout += 1
                    break
        bilan[jour] = ajout
        if not ajout:
            continue
        total_ajout += ajout
        doc["source"] = "Open-Meteo (CC BY 4.0) ; stations NOAA GHCN-Daily (domaine public), voir « stations »"
        os.makedirs(os.path.dirname(chemin), exist_ok=True)
        with open(chemin + ".tmp", "wb") as f:
            f.write(gzip.compress(json.dumps(doc, separators=(",", ":")).encode(), 9, mtime=0))
        os.replace(chemin + ".tmp", chemin)
        cpt_ = os.path.join(a.dossier, "meteo", "compte.json")
        try:
            compte = json.load(open(cpt_, encoding="utf-8"))
        except (OSError, ValueError):
            compte = {}
        compte[jour] = len(vil) * len(CHAMPS)
        with open(cpt_, "w", encoding="utf-8") as f:
            json.dump(dict(sorted(compte.items())), f, separators=(",", ":"))
        print(f"{jour} : {nb(ajout)} villes ajoutées (NOAA), {nb(len(vil))} villes au total.")
    c.journal("archives_noaa", "ok" if proches else "partiel", stations=len(stations), villes_avec_station=len(proches),
              ajoutees=total_ajout, jours={k: v for k, v in bilan.items()}, informations=total_ajout * len(CHAMPS))


if __name__ == "__main__":
    main()
