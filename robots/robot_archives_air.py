#!/usr/bin/env python3
"""
Robot Archives de la qualité de l'air (07/12/2026, PRIORITÉ N°1 de Pablo, point 3 : « des archives pour absolument
tout »). Le robot Météo relève plusieurs fois par jour la qualité de l'air des villes phares (indice européen et
particules fines PM2,5, Open-Meteo Air Quality, CC BY 4.0) et remplace chaque fois la valeur précédente. Ce robot
garde chaque relevé avec son heure, au lieu de le laisser écraser.

Aucun appel réseau (le quota gratuit d'Open-Meteo est déjà entièrement utilisé) : lecture de meteo/<id>.json
(branche donnees-base, copiée dans DME_DONNEES par le workflow Archives).
Rangement (branche « archives ») : air/AAAA-MM.json.gz = {"champs": […], "villes": {id GeoNames: [[horodatage UTC,
indice, PM2,5], …]}} (un relevé n'est ajouté qu'une fois : même horodatage = déjà gardé) ; air/compte.json = nombre
de relevés gardés. Lecture sur le site : « La qualité de l'air relevée ces derniers jours » sur la fiche des villes
phares (build.py) et « qualité de l'air à X le 3 décembre » dans la boîte à questions.

  python3 robots/robot_archives_air.py --dossier <archives>
  python3 robots/robot_archives_air.py --dossier <archives> --demo
"""
import argparse, glob, gzip, json, os, random
from datetime import datetime, timedelta, timezone
import commun as c

CHAMPS = ["horodatage UTC", "indice européen de qualité de l'air", "PM2,5 (µg/m³)"]


def releves(demo):
    """{id: (horodatage, indice, pm25)} : dernier relevé de chaque ville."""
    if demo:
        res = {}
        for k, v in enumerate([v for v in c.villes() if v["niveau"] == "phare"][:5]):
            for h in (6, 18):
                t = (datetime.now(timezone.utc) - timedelta(days=k % 3)).replace(hour=h, minute=0, second=0).strftime("%Y-%m-%dT%H:%M:%SZ")
                res.setdefault(str(v["id"]), []).append((t, random.randint(10, 90), random.randint(3, 40)))
        return res
    res = {}
    for f in glob.glob(os.path.join(c.DATA, "meteo", "*.json")):
        try:
            d = json.load(open(f, encoding="utf-8"))
        except (OSError, ValueError):
            continue
        air = d.get("air") or {}
        if isinstance(air.get("indice"), (int, float)) and d.get("date"):
            res[os.path.basename(f)[:-5]] = [(d["date"], round(air["indice"]), round(air.get("pm25") or 0))]
    return res


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--dossier", required=True)
    p.add_argument("--demo", action="store_true")
    a = p.parse_args()
    actuel = releves(a.demo)
    if not actuel:
        c.journal("archives_air", "echec", raison="aucun relevé de qualité de l'air dans meteo/ (robot Météo)")
        raise SystemExit("Archives de l'air : aucune donnée source, archives conservées.")
    base = os.path.join(a.dossier, "air")
    os.makedirs(base, exist_ok=True)
    par_mois = {}
    for gid, l in actuel.items():
        for t, i, pm in l:
            par_mois.setdefault(t[:7], []).append((gid, t, i, pm))
    ajouts = 0
    for mois, l in sorted(par_mois.items()):
        chemin = os.path.join(base, mois + ".json.gz")
        doc = {"mois": mois, "source": "Open-Meteo Air Quality (CC BY 4.0), relevés du robot Météo du guide", "champs": CHAMPS, "villes": {}}
        if os.path.exists(chemin):
            with gzip.open(chemin, "rt", encoding="utf-8") as f:
                doc = json.load(f)
        vil = doc.setdefault("villes", {})
        for gid, t, i, pm in l:
            lst = vil.setdefault(gid, [])
            if any(x[0] == t for x in lst):
                continue
            lst.append([t, i, pm]); lst.sort()
            ajouts += 1
        with open(chemin + ".tmp", "wb") as f:
            f.write(gzip.compress(json.dumps(doc, separators=(",", ":")).encode(), 9, mtime=0))
        os.replace(chemin + ".tmp", chemin)
    n = 0
    for f in glob.glob(os.path.join(base, "*.json.gz")):
        with gzip.open(f, "rt", encoding="utf-8") as fh:
            n += sum(len(x) for x in (json.load(fh).get("villes") or {}).values())
    with open(os.path.join(base, "compte.json"), "w", encoding="utf-8") as f:
        json.dump({"releves": n, "villes": len(actuel)}, f)
    c.journal("archives_air", "ok", villes=len(actuel), releves=n, ajoutes=ajouts, informations=n * 2, mode="démo" if a.demo else "réel")
    print(f"Archives de l'air : {len(actuel)} villes, {n} relevés gardés (+{ajouts}).")


if __name__ == "__main__":
    main()
