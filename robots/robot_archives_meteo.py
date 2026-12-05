#!/usr/bin/env python3
"""
Robot Archives météo (05/12/2026, PRIORITÉ N°1 de Pablo : « des archives pour absolument tout ») :
chaque jour, le temps qu'il a fait LA VEILLE dans chacune des 69 441 villes, gardé pour toujours (un fichier par jour,
jamais remplacé) : températures minimale et maximale, pluie, vent maximal, durée d'ensoleillement.

Source : Open-Meteo (données CC BY 4.0), jour écoulé (meilleur modèle, recalé sur les observations).
Rangement : ARCHIVES/meteo/AAAA/AAAA-MM-JJ.json.gz (branche « archives » du dépôt, sans jamais réécrire un jour passé).
Poids mesuré : ≈ 0,7 Mo par jour compressé pour toutes les villes (≈ 250 Mo par an).

  python3 robots/robot_archives_meteo.py --dossier <archives>            # la veille
  python3 robots/robot_archives_meteo.py --dossier <archives> --jour 2026-12-01
  python3 robots/robot_archives_meteo.py --dossier <archives> --demo     # 3 villes, sans réseau
"""
import argparse, gzip, json, os, time, urllib.parse
from datetime import date, timedelta
import commun as c

LOT = 100  # coordonnées par appel (Open-Meteo accepte des listes séparées par des virgules)
CHAMPS = ["tmax_c", "tmin_c", "pluie_mm", "vent_max_kmh", "soleil_h"]
DAILY = "temperature_2m_max,temperature_2m_min,precipitation_sum,wind_speed_10m_max,sunshine_duration"


def url(lot, jour):
    cle = os.environ.get("OPENMETEO_KEY")
    base = "https://customer-api.open-meteo.com/v1/forecast" if cle else "https://api.open-meteo.com/v1/forecast"
    q = {"latitude": ",".join(str(v["lat"]) for v in lot), "longitude": ",".join(str(v["lon"]) for v in lot),
         "daily": DAILY, "timezone": "auto", "start_date": jour, "end_date": jour}
    if cle:
        q["apikey"] = cle
    return base + "?" + urllib.parse.urlencode(q)


def ligne(d):
    """Une ville → [tmax, tmin, pluie, vent, soleil en heures] ; None si une valeur manque ou est impossible."""
    j = (d or {}).get("daily") or {}
    try:
        tmax, tmin, pl, vent, sol = (j[k][0] for k in DAILY.split(","))
    except (KeyError, IndexError, TypeError):
        return None
    if None in (tmax, tmin) or not (-90 <= tmin <= tmax <= 60) or (pl is not None and not 0 <= pl <= 2000) \
            or (vent is not None and not 0 <= vent <= 450):
        return None
    return [round(tmax, 1), round(tmin, 1), None if pl is None else round(pl, 1), None if vent is None else round(vent),
            None if sol is None else round(sol / 3600, 1)]


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--dossier", required=True, help="dossier des archives (copie de la branche « archives »)")
    p.add_argument("--jour", default=(date.today() - timedelta(days=1)).isoformat())
    p.add_argument("--demo", action="store_true")
    p.add_argument("--duree-max", type=int, default=150, help="minutes au plus")
    a = p.parse_args()
    villes = [v for v in c.villes() if isinstance(v.get("lat"), (int, float))]
    if a.demo:
        villes = villes[:3]
    chemin = os.path.join(a.dossier, "meteo", a.jour[:4], a.jour + ".json.gz")
    deja = {}
    if os.path.exists(chemin):  # passage interrompu : on complète, on ne refait pas
        with gzip.open(chemin, "rt", encoding="utf-8") as f:
            deja = json.load(f).get("villes", {})
    reste = [v for v in villes if str(v["id"]) not in deja]
    if not reste:
        print(f"Archives météo : {a.jour} déjà complet ({len(deja)} villes).")
        c.journal("archives_meteo", "ok", jour=a.jour, villes=len(deja), ajoutees=0, echecs=0)
        return
    t0, echecs, ajout, refus, quota = time.monotonic(), 0, 0, 0, False
    for i in range(0, len(reste), LOT):
        if time.monotonic() - t0 > a.duree_max * 60:
            print("Durée maximale atteinte : le reste sera fait au prochain passage.")
            break
        lot = reste[i:i + LOT]
        if a.demo:
            rep = [{"daily": {"temperature_2m_max": [12.3], "temperature_2m_min": [4.1], "precipitation_sum": [0.4],
                              "wind_speed_10m_max": [18.0], "sunshine_duration": [14400.0]}} for _ in lot]
        else:
            brut = c.http(url(lot, a.jour), essais=3, delai=20, timeout=120)
            try:
                rep = json.loads(brut) if brut else None
            except ValueError:
                rep = None
            if isinstance(rep, dict):
                rep = [rep]
        if not isinstance(rep, list) or len(rep) != len(lot):
            echecs += len(lot)
            refus += 1
            if refus >= 5:  # quota gratuit d'Open-Meteo épuisé (erreur 429 en série) : inutile d'insister 2 h (05/12/2026)
                print("Open-Meteo refuse 5 lots de suite (quota du jour atteint) : arrêt, le passage suivant complétera.")
                quota = True
                break
            continue
        refus = 0
        for v, d in zip(lot, rep):
            l = ligne(d)
            if l:
                deja[str(v["id"])] = l
                ajout += 1
            else:
                echecs += 1
        time.sleep(0.2)
    os.makedirs(os.path.dirname(chemin), exist_ok=True)
    with open(chemin + ".tmp", "wb") as f:
        f.write(gzip.compress(json.dumps({"jour": a.jour, "source": "Open-Meteo (CC BY 4.0)", "champs": CHAMPS,
                                          "cle": "identifiant GeoNames de la ville (data/villes.json, champ id)",
                                          "villes": deja}, separators=(",", ":")).encode(), 9, mtime=0))
    os.replace(chemin + ".tmp", chemin)
    taille = os.path.getsize(chemin)
    # Décompte de toutes les archives (meteo/compte.json : informations par jour) : lu par build.py pour le compteur du site,
    # sans télécharger les jours passés (05/12/2026, chantier « Compteur »).
    cpt_ = os.path.join(a.dossier, "meteo", "compte.json")
    try:
        compte = json.load(open(cpt_, encoding="utf-8"))
    except (OSError, ValueError):
        compte = {}
    compte[a.jour] = len(deja) * len(CHAMPS)
    with open(cpt_, "w", encoding="utf-8") as f:
        json.dump(dict(sorted(compte.items())), f, separators=(",", ":"))
    etat = "ok" if len(deja) >= 0.98 * len(villes) else ("partiel" if deja else "echec")
    c.journal("archives_meteo", etat, jour=a.jour, villes=len(deja), ajoutees=ajout, echecs=echecs, quota_atteint=quota,
              taille_ko=round(taille / 1024), informations=len(deja) * len(CHAMPS))
    print(f"Archives météo {a.jour} : {len(deja)} villes ({ajout} ajoutées, {echecs} échecs), {taille / 1024:.0f} Ko.")


if __name__ == "__main__":
    main()
