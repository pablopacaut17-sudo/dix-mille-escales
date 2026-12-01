#!/usr/bin/env python3
"""
Robot Formalités : visa nécessaire ou non, et durée de séjour autorisée, pour les passeports
français, belge, suisse et canadien, vers chaque pays du guide.
Source : Passport Index Data (licence MIT), jeu de données ouvert mis à jour régulièrement.
Les règles changent : le site renvoie toujours vers la source officielle avant de partir.

  python3 robots/robot_formalites.py
  python3 robots/robot_formalites.py --demo
"""
import argparse, csv, io
import commun as c

SOURCE = "https://raw.githubusercontent.com/imorte/passport-index-data/main/passport-index-tidy-iso2.csv"
PASSEPORTS = ["FR", "BE", "CH", "CA"]

# Corrections locales vérifiées à la main quand Passport Index Data n'a pas encore suivi un changement de règle
# (chasseur d'erreurs). Clé : (passeport, destination) ; None = tous les passeports suivis.
CORRECTIONS = {
    # Thaïlande : l'exemption de visa passe de 60 à 30 jours le 15 septembre 2026 (source encore à 60 le 29/11/2026)
    (None, "TH"): "30",
    # Sri Lanka : autorisation électronique (ETA, gratuite pour 40 pays depuis mai 2026) à demander avant le départ
    (None, "LK"): "eta",
    # Géorgie : séjour sans visa d'un an (365 jours) pour l'Union européenne, la Suisse et le Canada ; la source dit 360
    # (chasseur d'erreurs, 30/11/2026)
    (None, "GE"): "365",
    # Côte d'Ivoire : visa obligatoire, demandé en ligne avant le départ (e-visa, pré-enrôlement sur snedai.ci) et
    # remis à l'arrivée à l'aéroport d'Abidjan ; la source dit « eta » (chasseur d'erreurs, 01/12/2026)
    (None, "CI"): "e-visa",
}


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--demo", action="store_true")
    a = p.parse_args()
    if a.demo:
        texte = "Passport,Destination,Requirement\nFR,PT,visa free\nFR,JP,90\nBE,JP,90\nCH,JP,90\nCA,JP,90\nBE,PT,visa free\nCH,PT,visa free\nCA,PT,90\n"
    else:
        brut = c.http(SOURCE)
        if not brut:
            c.journal("formalites", "echec")
            raise SystemExit("Source injoignable, formalités conservées.")
        texte = brut.decode("utf-8")
    res = {pp: {} for pp in PASSEPORTS}
    for l in csv.DictReader(io.StringIO(texte)):
        if l["Passport"] in res:
            res[l["Passport"]][l["Destination"]] = l["Requirement"]
    for (pp, dest), val in CORRECTIONS.items():
        for p_ in ([pp] if pp else PASSEPORTS):
            if res.get(p_) and res[p_].get(dest) not in (None, "visa required", "no admission"):
                res[p_][dest] = val
    if not res["FR"]:
        c.journal("formalites", "echec")
        raise SystemExit("Données vides : format changé ?")
    c.ecrire("formalites.json", {"date": c.horodatage(), "source": "Passport Index Data (MIT)", "passeports": res}, compact=True)
    c.journal("formalites", "ok", destinations=len(res["FR"]), mode="démo" if a.demo else "réel")
    print(f"Formalités : {len(res['FR'])} destinations pour le passeport français.")


if __name__ == "__main__":
    main()
