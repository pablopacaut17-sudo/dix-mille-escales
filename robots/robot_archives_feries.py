#!/usr/bin/env python3
"""
Robot Archives des jours fériés (07/12/2026, PRIORITÉ N°1 de Pablo, point 7 : « garder les années passées et à
venir »). Le robot Jours fériés ne garde que l'année en cours et la suivante, et les remplace chaque année. Ce robot :
  1. ajoute aux archives chaque année relevée par le robot Jours fériés (feries/<CC>.json de donnees-base, sans réseau) ;
  2. remonte le passé, quelques années par passage (Nager.Date, API publique gratuite, données sous licence MIT),
     de l'année dernière jusqu'à PLANCHER, pour chaque pays.
Une année déjà archivée n'est jamais réécrite.

Rangement (branche « archives ») : feries/<CC>.json = {"annees": {"AAAA": [{"date", "nom", "nom_local"}, …]}} ;
feries/etat.json = {"prochaine": année à rattraper, "plancher": …} ; feries/compte.json = nombre de jours fériés gardés.
Lecture sur le site : boîte à questions (« jours fériés en France en 2015 », « le 14 juillet 2010 était-il férié en
France ? ») ; outre-mer français : mêmes règles que robot_feries.py (calcul local).

  python3 robots/robot_archives_feries.py --dossier <archives> [--annees 2]
  python3 robots/robot_archives_feries.py --dossier <archives> --demo
"""
import argparse, glob, json, os, time
from datetime import date
import commun as c
from robot_feries import OUTRE_MER, feries_france

PLANCHER = 2000


def lire(chemin, defaut):
    try:
        return json.load(open(chemin, encoding="utf-8"))
    except (OSError, ValueError):
        return defaut


def pays_nager(demo):
    """Pays couverts par Nager.Date (les autres répondent 404 : on ne les demande pas). None si la liste ne vient pas."""
    if demo:
        return {"FR", "JP"}
    brut = c.http("https://date.nager.at/api/v3/AvailableCountries", essais=3, delai=10)
    try:
        return {p["countryCode"] for p in json.loads(brut)}
    except (TypeError, ValueError, KeyError):
        return None


def annee_nager(cc, y, demo, couverts=None):
    """Jours fériés nationaux de l'année y, ou None si la source ne répond pas ; [] si le pays n'est pas couvert."""
    if cc in OUTRE_MER:
        return feries_france(y, OUTRE_MER[cc])
    if couverts is not None and cc not in couverts:
        return []
    if demo:
        return [{"date": f"{y}-01-01", "nom": "New Year's Day", "nom_local": "Jour de l'an"}]
    brut = c.http(f"https://date.nager.at/api/v3/PublicHolidays/{y}/{cc}", essais=2, delai=10)
    if brut is None:
        return None
    if brut == b"":
        return []
    try:
        return [{"date": h["date"], "nom": h.get("name", ""), "nom_local": h.get("localName", "")}
                for h in json.loads(brut) if h.get("global", True)]
    except (ValueError, KeyError, TypeError):
        return None


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--dossier", required=True)
    p.add_argument("--annees", type=int, default=2, help="années du passé rattrapées par passage")
    p.add_argument("--demo", action="store_true")
    a = p.parse_args()
    base = os.path.join(a.dossier, "feries")
    os.makedirs(base, exist_ok=True)
    pays = sorted({v["pays"] for v in c.villes()})
    if a.demo:
        pays = ["FR", "JP", "RE"]
    archives = {cc: lire(os.path.join(base, cc + ".json"), {"annees": {}}) for cc in pays}
    ajouts = 0
    # 1. Années relevées par le robot Jours fériés (sans réseau)
    for cc in pays:
        src = c.lire(f"feries/{cc}.json") if not a.demo else {"jours": [{"date": f"{date.today().year}-12-25", "nom": "Christmas Day", "nom_local": "Noël"}]}
        par_an = {}
        for j in (src or {}).get("jours") or []:
            if isinstance(j, dict) and str(j.get("date", ""))[:4].isdigit():
                par_an.setdefault(j["date"][:4], []).append({"date": j["date"], "nom": j.get("nom", ""), "nom_local": j.get("nom_local", "")})
        for y, l in par_an.items():
            if y not in archives[cc]["annees"]:
                archives[cc]["annees"][y] = sorted(l, key=lambda x: x["date"]); ajouts += len(l)
    # 2. Rattrapage du passé. Correction du 08/12/2026 : Nager.Date répond 404 pour les pays qu'il ne couvre pas,
    # ce qui comptait comme un refus et bloquait tout le rattrapage (« années rattrapées : aucune »). Les pays non
    # couverts sont maintenant écartés d'avance, et un pays qui ne répond pas est noté « à reprendre » au lieu de
    # bloquer l'année : il est redemandé au passage suivant.
    etat_ = os.path.join(base, "etat.json")
    etat = lire(etat_, {})
    prochaine = int(etat.get("prochaine") or date.today().year - 1)
    couverts = pays_nager(a.demo)
    fait, refus = [], 0
    a_reprendre = {k: v for k, v in (etat.get("a_reprendre") or {}).items()}
    # D'abord les trous laissés par les passages précédents
    for y, liste in list(a_reprendre.items()):
        reste = []
        for cc in liste:
            if cc not in archives or y in archives[cc]["annees"]:
                continue
            l = annee_nager(cc, int(y), a.demo, couverts)
            if l is None:
                reste.append(cc); continue
            archives[cc]["annees"][y] = sorted(l, key=lambda x: x["date"]); ajouts += len(l)
        if reste:
            a_reprendre[y] = reste
        else:
            a_reprendre.pop(y, None)
    if couverts is not None:
        for y in range(prochaine, max(PLANCHER, prochaine - a.annees + 1) - 1, -1):
            manque = []
            for cc in pays:
                if str(y) in archives[cc]["annees"]:
                    continue
                l = annee_nager(cc, y, a.demo, couverts)
                if l is None:
                    manque.append(cc); refus += 1
                    continue
                if l:
                    archives[cc]["annees"][str(y)] = sorted(l, key=lambda x: x["date"]); ajouts += len(l)
                if not a.demo and cc in couverts:
                    time.sleep(0.3)
            if len(manque) > 30:  # la source ne répond plus : on reprendra cette année au prochain passage
                break
            if manque:
                a_reprendre[str(y)] = manque
            fait.append(y)
            prochaine = y - 1
    etat["a_reprendre"] = a_reprendre
    for cc, d in archives.items():
        if d["annees"]:
            d["annees"] = dict(sorted(d["annees"].items()))
            with open(os.path.join(base, cc + ".json"), "w", encoding="utf-8") as f:
                json.dump(d, f, ensure_ascii=False, separators=(",", ":"))
    etat.update({"prochaine": prochaine, "plancher": PLANCHER, "source": "Nager.Date (licence MIT)", "maj": c.horodatage()})
    with open(etat_, "w", encoding="utf-8") as f:
        json.dump(etat, f, ensure_ascii=False)
    n = 0
    for f in glob.glob(os.path.join(base, "??.json")):
        n += sum(len(l) for l in (lire(f, {}).get("annees") or {}).values())
    with open(os.path.join(base, "compte.json"), "w", encoding="utf-8") as f:
        json.dump({"jours": n, "pays": sum(1 for d in archives.values() if d["annees"]), "depuis": prochaine + 1}, f)
    c.journal("archives_feries", "ok" if refus == 0 else "partiel", pays=len(pays), jours_feries=n, ajoutes=ajouts,
              annees_rattrapees=",".join(map(str, fait)), depuis=prochaine + 1, informations=n * 2, mode="démo" if a.demo else "réel")
    print(f"Archives des jours fériés : {n} jours gardés (+{ajouts}), années rattrapées : {fait or 'aucune'} ; archives depuis {prochaine + 1}.")


if __name__ == "__main__":
    main()
