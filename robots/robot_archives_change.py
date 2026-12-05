#!/usr/bin/env python3
"""
Robot Archives du change (05/12/2026, PRIORITÉ N°1 de Pablo : « des archives pour absolument tout », point 2) :
les taux de référence de l'euro publiés par la Banque centrale européenne CHAQUE JOUR OUVRÉ DEPUIS LE 4 JANVIER 1999,
une série par devise, gardée pour toujours : un taux déjà archivé n'est jamais effacé (même si la BCE retire la devise).

Source : BCE, fichier historique eurofxref-hist.zip (réutilisation libre, mention de la source).
Rangement (branche « archives ») :
  change/<DEVISE>.json.gz   {"devise", "source", "taux": [["AAAA-MM-JJ", taux], …]} (ordre chronologique)
  change/resume.json        par devise : dernier taux, il y a 1 mois, 1 an, 5 ans, 10 ans, plus haut et plus bas
                            sur 12 mois, premier taux connu ; lu par build.py (section « Le change dans le temps »)
  change/compte.json        nombre de taux archivés (compteur du site)
Lecture sur le site : fiche de chaque ville hors zone euro, et la boîte à questions (« combien valait le yen le
15 août 2015 ? ») qui lit change/<DEVISE>.json.gz sur la branche « archives ».

  python3 robots/robot_archives_change.py --dossier <archives>
  python3 robots/robot_archives_change.py --dossier <archives> --demo     # sans réseau
"""
import argparse, csv, gzip, io, json, os, zipfile
from datetime import date, timedelta
import commun as c

URL = "https://www.ecb.europa.eu/stats/eurofxref/eurofxref-hist.zip"
SOURCE = "Banque centrale européenne, taux de référence de l'euro"


def lire_csv(texte):
    """CSV de la BCE (Date,USD,JPY,…) → {devise: {jour: taux}}."""
    series = {}
    for ligne in csv.DictReader(io.StringIO(texte)):
        jour = (ligne.pop("Date", "") or "").strip()
        if len(jour) != 10:
            continue
        for dev, val in ligne.items():
            dev, val = (dev or "").strip(), (val or "").strip()
            if len(dev) != 3 or not val or val == "N/A":
                continue
            try:
                t = float(val)
            except ValueError:
                continue
            if t > 0:
                series.setdefault(dev, {})[jour] = t
    return series


def a_la_date(serie, jour):
    """Taux du dernier jour ouvré ≤ jour (serie triée), ou None."""
    r = None
    for j, t in serie:
        if j > jour:
            break
        r = (j, t)
    return r


def resume(serie):
    dernier = serie[-1][0]
    d = date.fromisoformat(dernier)
    res = {"dernier": serie[-1], "premier": serie[0]}
    for cle, jours in (("mois_1", 30), ("an_1", 365), ("ans_5", 5 * 365 + 1), ("ans_10", 10 * 365 + 2)):
        cible = d - timedelta(days=jours)
        x = a_la_date(serie, cible.isoformat())
        if x and x[0] >= (cible - timedelta(days=10)).isoformat():  # pas de taux trop ancien (devise retirée, trou)
            res[cle] = x
    an = [x for x in serie if x[0] > (d - timedelta(days=365)).isoformat()]
    if an:
        res["haut_12m"], res["bas_12m"] = max(an, key=lambda x: x[1]), min(an, key=lambda x: x[1])
    return res


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--dossier", required=True, help="dossier des archives (copie de la branche « archives »)")
    p.add_argument("--demo", action="store_true")
    a = p.parse_args()
    if a.demo:
        texte = "Date,USD,JPY,CYP,\n2026-12-04,1.0801,173.95,N/A,\n2025-12-04,1.05,160.1,N/A,\n1999-01-04,1.1789,133.73,0.58231,\n"
    else:
        brut = c.http(URL, essais=3, delai=30, timeout=180)
        try:
            with zipfile.ZipFile(io.BytesIO(brut)) as z:
                texte = z.read(z.namelist()[0]).decode("utf-8")
        except (TypeError, zipfile.BadZipFile, IndexError, KeyError):
            c.journal("archives_change", "echec", raison="BCE injoignable ou fichier illisible")
            raise SystemExit("Archives du change : BCE injoignable, archives conservées.")
    nouv = lire_csv(texte)
    if not nouv:
        c.journal("archives_change", "echec", raison="format inattendu")
        raise SystemExit("Archives du change : format de la BCE inattendu, archives conservées.")
    dossier = os.path.join(a.dossier, "change")
    os.makedirs(dossier, exist_ok=True)
    total, ajoutes, resumes = 0, 0, {}
    for dev in sorted(set(nouv) | {f[:3] for f in os.listdir(dossier) if f.endswith(".json.gz") and len(f) == 11}):
        chemin = os.path.join(dossier, dev + ".json.gz")
        anciens = {}
        if os.path.exists(chemin):
            try:
                with gzip.open(chemin, "rt", encoding="utf-8") as f:
                    anciens = {j: t for j, t in json.load(f).get("taux", [])}
            except (OSError, ValueError, TypeError):
                anciens = {}
        fusion = dict(anciens)
        for j, t in nouv.get(dev, {}).items():
            if j not in fusion:  # jamais de réécriture d'un taux déjà archivé
                fusion[j] = t
                ajoutes += 1
        serie = sorted(fusion.items())
        if not serie:
            continue
        if fusion != anciens:
            with gzip.open(chemin, "wt", encoding="utf-8", compresslevel=9) as f:
                json.dump({"devise": dev, "source": SOURCE, "taux": [list(x) for x in serie]}, f, separators=(",", ":"))
        total += len(serie)
        resumes[dev] = resume(serie)
    with open(os.path.join(dossier, "resume.json"), "w", encoding="utf-8") as f:
        json.dump({"date": c.horodatage(), "source": SOURCE, "devises": resumes}, f, ensure_ascii=False, separators=(",", ":"))
    with open(os.path.join(dossier, "compte.json"), "w", encoding="utf-8") as f:
        json.dump({"taux": total, "devises": len(resumes)}, f)
    c.journal("archives_change", "ok", devises=len(resumes), taux=total, ajoutes=ajoutes, informations=total,
              dernier=max((r["dernier"][0] for r in resumes.values()), default=""), mode="démo" if a.demo else "réel")
    print(f"Archives du change : {len(resumes)} devises, {total} taux archivés (+{ajoutes}).")


if __name__ == "__main__":
    main()
