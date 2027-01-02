#!/usr/bin/env python3
"""
Robot Jours fériés : jours fériés de l'année en cours et de la suivante, pour chaque pays du guide.
Source : Nager.Date (API publique gratuite). Les pays non couverts par la source sont ignorés.
Ne retélécharge un pays que si ses données ont plus de 30 jours.

  python3 robots/robot_feries.py
  python3 robots/robot_feries.py --demo
"""
import argparse, json, time
from datetime import date, datetime, timedelta
import commun as c

# Outre-mer français absents de Nager.Date (La Réunion, Mayotte… « aucun jour férié » sur leur fiche) : jours fériés
# nationaux français, calculés ici, plus la fête locale de l'abolition de l'esclavage (décret du 23 novembre 1983 et
# loi du 30 juin 1983) ou la fête du territoire (chasseur d'erreurs, 01/12/2026).
OUTRE_MER = {"RE": [(12, 20, "Abolition Day", "Fête de l'abolition de l'esclavage")],
             "YT": [(4, 27, "Abolition Day", "Fête de l'abolition de l'esclavage")],
             "BL": [(10, 9, "Abolition Day", "Fête de l'abolition de l'esclavage")],
             "MF": [(5, 28, "Abolition Day", "Fête de l'abolition de l'esclavage")],
             "PM": []}


def paques(y):
    a, b, c_ = y % 19, y // 100, y % 100
    d, e = b // 4, b % 4
    g = (8 * b + 13) // 25
    h = (19 * a + b - d - g + 15) % 30
    i, k = c_ // 4, c_ % 4
    l_ = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 19 * l_) // 433
    mois = (h + l_ - 7 * m + 90) // 25
    return date(y, mois, (h + l_ - 7 * m + 33 * mois + 19) % 32)


def feries_france(y, locaux=()):
    p = paques(y)
    j = [(date(y, 1, 1), "New Year's Day", "Jour de l'an"), (p + timedelta(1), "Easter Monday", "Lundi de Pâques"),
         (date(y, 5, 1), "Labour Day", "Fête du Travail"), (date(y, 5, 8), "Victory in Europe Day", "Victoire 1945"),
         (p + timedelta(39), "Ascension Day", "Ascension"), (p + timedelta(50), "Whit Monday", "Lundi de Pentecôte"),
         (date(y, 7, 14), "Bastille Day", "Fête nationale"), (date(y, 8, 15), "Assumption Day", "Assomption"),
         (date(y, 11, 1), "All Saints' Day", "Toussaint"), (date(y, 11, 11), "Armistice Day", "Armistice 1918"),
         (date(y, 12, 25), "Christmas Day", "Noël")]
    j += [(date(y, m, d), en, fr) for m, d, en, fr in locaux]
    return [{"date": d.isoformat(), "nom": en, "nom_local": fr} for d, en, fr in sorted(j)]


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--demo", action="store_true")
    a = p.parse_args()
    pays = sorted({v["pays"] for v in c.villes()})
    if a.demo:
        pays = ["PT", "JP", "RE"]
    an = date.today().year
    ok = absents = ech = 0
    for cc in pays:
        ancien = c.lire(f"feries/{cc}.json")
        if ancien and not a.demo:
            age = (c.maintenant() - datetime.fromisoformat(ancien["date"].replace("Z", "+00:00"))).days
            # 02/01/2027 (contrôle « feries » : Ouzbékistan sans 2027, années présentes [2026]) : au changement d'année,
            # un pays relu en décembre n'avait plus aucun jour de l'année en cours pendant un mois ; on le relit donc
            # dès qu'il lui manque l'année en cours (au plus une fois tous les 2 jours si la source ne l'a pas encore).
            a_jour = any(str(j.get("date", "")).startswith(str(an)) for j in ancien.get("jours", []))
            if age < (30 if a_jour else 2):
                continue
        jours = []
        for y in (an, an + 1):
            if a.demo and cc in OUTRE_MER:
                continue
            if a.demo:
                jours += [{"date": f"{y}-01-01", "nom": "Jour de l’an", "nom_local": "Ano Novo"},
                          {"date": f"{y}-12-25", "nom": "Noël", "nom_local": "Natal"}]
                continue
            brut = c.http(f"https://date.nager.at/api/v3/PublicHolidays/{y}/{cc}", delai=10)
            if brut is None:
                break
            if brut == b"":
                continue
            for h in json.loads(brut):
                if h.get("global", True):  # fériés nationaux seulement
                    jours.append({"date": h["date"], "nom": h.get("name", ""), "nom_local": h.get("localName", "")})
            time.sleep(0.5)
        if not jours and cc in OUTRE_MER:
            jours = feries_france(an, OUTRE_MER[cc]) + feries_france(an + 1, OUTRE_MER[cc])
        if jours:
            c.ecrire(f"feries/{cc}.json", {"date": c.horodatage(), "jours": jours})
            ok += 1
        else:
            absents += 1
    c.journal("feries", "ok", pays_a_jour=ok, pays_non_couverts=absents, mode="démo" if a.demo else "réel")
    print(f"Jours fériés : {ok} pays mis à jour, {absents} non couverts par la source.")


if __name__ == "__main__":
    main()
