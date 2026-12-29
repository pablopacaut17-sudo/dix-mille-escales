#!/usr/bin/env python3
"""
Robot Coût de la vie : niveau des prix de chaque pays comparé à la France, d'après l'indicateur
« ratio du niveau des prix » de la Banque mondiale (PA.NUS.PPPC.RF, licence CC BY 4.0).
Le site en déduit une estimation des prix courants (repas, café, transport, hôtel, budget par jour).
C'est une moyenne nationale : les grandes villes touristiques sont souvent plus chères.

  python3 robots/robot_cout.py
  python3 robots/robot_cout.py --demo
"""
import argparse, json
import commun as c

# Niveau des prix = facteur de parité de pouvoir d'achat (PA.NUS.PPP) / taux de change officiel (PA.NUS.FCRF),
# deux indicateurs de la Banque mondiale ; puis comparaison avec la France.
INDICATEURS = ("PA.NUS.PPP", "PA.NUS.FCRF")


def serie(code):
    """{code ISO3: (valeur, année)} : valeur la plus récente de chaque pays, ou None."""
    for url in (f"https://api.worldbank.org/v2/country/all/indicator/{code}?format=json&per_page=20000&mrnev=1",
                f"https://api.worldbank.org/v2/country/all/indicator/{code}?format=json&per_page=20000&date=2015:2026"):
        brut = c.http(url, timeout=180, delai=20)
        if not brut:
            continue
        try:
            rep = json.loads(brut)
        except ValueError:
            continue
        if isinstance(rep, list) and len(rep) > 1 and rep[1]:
            res = {}
            for l in rep[1]:
                cc3, v, an = l.get("countryiso3code"), l.get("value"), l.get("date", "")
                if cc3 and v and (cc3 not in res or an > res[cc3][1]):
                    res[cc3] = (v, an)
            if res:
                return res
    return None


def telecharger():
    ppp, change = serie(INDICATEURS[0]), serie(INDICATEURS[1])
    if not ppp or not change:
        return None, "indicateurs de la Banque mondiale indisponibles"
    res = {}
    for cc3, (p, an) in ppp.items():
        if cc3 in change and change[cc3][0]:
            res[cc3] = (p / change[cc3][0], min(an, change[cc3][1]))
    return (res, None) if res else (None, "aucun pays avec les deux indicateurs")


def series_completes():
    """08/12/2026 (archives pour tout) : niveau des prix de chaque pays année par année depuis 1990, comparé à la France
    la même année. {code ISO3: {"AAAA": ratio}} ou None. Deux appels de plus à la Banque mondiale."""
    tables = []
    for code in INDICATEURS:
        brut = c.http(f"https://api.worldbank.org/v2/country/all/indicator/{code}?format=json&per_page=20000&date=1990:2026",
                      timeout=180, delai=20)
        try:
            rep = json.loads(brut) if brut else None
        except ValueError:
            rep = None
        if not (isinstance(rep, list) and len(rep) > 1 and rep[1]):
            return None
        t = {}
        for l in rep[1]:
            cc3, v, an = l.get("countryiso3code"), l.get("value"), str(l.get("date", ""))
            if cc3 and v and an.isdigit():
                t.setdefault(cc3, {})[an] = v
        tables.append(t)
    ppp, change = tables
    return {cc3: {an: p_ / change[cc3][an] for an, p_ in ans.items() if change.get(cc3, {}).get(an)} for cc3, ans in ppp.items()}


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--demo", action="store_true")
    a = p.parse_args()
    iso3 = {p["iso3"]: cc for cc, p in c.lire("pays.json", {}).items() if p.get("iso3")}  # code à 3 lettres -> 2 lettres
    if a.demo:
        valeurs = {"FRA": (0.83, "2024"), "PRT": (0.62, "2024"), "JPN": (0.55, "2024")}
    else:
        valeurs, raison = telecharger()
        if valeurs is None:
            c.journal("cout", "echec", raison=raison)
            raise SystemExit(f"Coût de la vie : {raison}. Données précédentes conservées.")
    brut = {}
    for cc3, (v, an) in valeurs.items():
        cc = iso3.get(cc3)
        if cc:
            brut[cc] = (v, an)
    if "FR" not in brut:
        c.journal("cout", "echec", raison="valeur de la France absente")
        raise SystemExit("Valeur de la France absente : impossible de comparer.")
    fr = brut["FR"][0]
    res = {cc: {"indice": round(v / fr, 3), "annee": an} for cc, (v, an) in brut.items()}
    c.ecrire("cout.json", {"date": c.horodatage(), "source": "Banque mondiale, PA.NUS.PPP / PA.NUS.FCRF", "pays": res})
    # Séries année par année (archives, 08/12/2026) : indice = niveau des prix du pays / celui de la France la même année
    series = {"FRA": {"2023": 0.83, "2024": 0.83}, "PRT": {"2023": 0.6, "2024": 0.62}} if a.demo else series_completes()
    if series and series.get("FRA"):
        frs = series["FRA"]
        hist = {}
        for cc3, ans in series.items():
            cc = iso3.get(cc3)
            if cc:
                # 29/12/2026 (relecture des fiches) : avant l'euro, la Banque mondiale donne la parité de pouvoir d'achat de la
                # France en euros mais son taux de change en francs : le rapport était faux d'un facteur ≈ 6,56 (Canada 1990 :
                # « 565 % » des prix français, Sénégal « 336 % ») ; séries gardées à partir de 1999 seulement.
                e = {an: round(v / frs[an], 3) for an, v in sorted(ans.items()) if frs.get(an) and int(an) >= 1999}
                if e:
                    hist[cc] = e
        c.ecrire("cout_series.json", {"date": c.horodatage(), "source": "Banque mondiale, PA.NUS.PPP / PA.NUS.FCRF, depuis 1990",
                                      "pays": hist}, compact=True)
        print(f"Coût de la vie, séries : {len(hist)} pays, {sum(len(x) for x in hist.values())} valeurs annuelles.")
    c.journal("cout", "ok", pays=len(res), mode="démo" if a.demo else "réel")
    print(f"Coût de la vie : {len(res)} pays.")


if __name__ == "__main__":
    main()
