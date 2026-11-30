#!/usr/bin/env python3
"""
Robot Agglomérations : la population de l'agglomération des grandes villes (Paris ≈ 11,4 millions, et non les
2,1 millions de la commune), pour afficher « ville » et « agglomération » sur chaque fiche (demande de Pablo, 30/11/2026).

Source : Nations unies, World Urbanization Prospects 2018, « Annual Population of Urban Agglomerations with 300,000
Inhabitants or More », 1950-2035 (fichier F22, 1 860 agglomérations, avec leurs coordonnées), licence CC BY 3.0 IGO,
copie déposée sur Zenodo (enregistrement 10475196). Les chiffres de l'année en cours sont des projections de l'ONU :
le site les présente comme telles (« projection ONU »).

Chaque agglomération est rattachée à la ville du guide de même nom à moins de 30 km de ses coordonnées ; sinon, à la
plus peuplée à moins de 10 km. Rythme : une fois tous les 90 jours (la source ne change pas).

  python3 robots/robot_agglomerations.py
  python3 robots/robot_agglomerations.py --demo
"""
import argparse, json, math, re, unicodedata
from datetime import datetime
import commun as c

ZENODO = "https://zenodo.org/api/records/10475196"
FREQUENCE = 90


def norm(s):
    s = unicodedata.normalize("NFKD", str(s or "")).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "", s)


def noms_onu(nom):
    """« Paris », « Frankfurt am Main », « Sevilla (Seville) », « Kyiv (Kiev) », « Ho Chi Minh City »… → variantes."""
    l = [nom] + re.findall(r"\(([^)]+)\)", nom) + [re.sub(r"\s*\(.*?\)", "", nom)]
    l += [x.split("-")[0] for x in l if "-" in x] + [x.split("/")[0] for x in l if "/" in x]
    return {norm(x) for x in l if norm(x)}


def km(a, b, c_, d):
    t = math.pi / 180
    x, y = math.sin((c_ - a) * t / 2), math.sin((d - b) * t / 2)
    return 12742 * math.asin(math.sqrt(x * x + math.cos(a * t) * math.cos(c_ * t) * y * y))


def lire_lignes(brut):
    import xlrd  # pip install xlrd (format .xls de l'ONU)
    sh = xlrd.open_workbook(file_contents=brut).sheet_by_index(0)
    lignes = [sh.row_values(i) for i in range(sh.nrows)]
    tete = next(i for i, l in enumerate(lignes) if "Urban Agglomeration" in l)
    cols = lignes[tete]
    an = c.maintenant().year
    k_an = next((j for j, x in enumerate(cols) if isinstance(x, float) and int(x) == an), None)
    if k_an is None:  # au-delà de 2035 : dernière année du fichier
        k_an = max(j for j, x in enumerate(cols) if isinstance(x, float))
        an = int(cols[k_an])
    i_nom, i_lat, i_lon, i_pays = cols.index("Urban Agglomeration"), cols.index("Latitude"), cols.index("Longitude"), cols.index("Country or area")
    out = []
    for l in lignes[tete + 1:]:
        try:
            out.append({"nom": str(l[i_nom]).strip(), "pays": str(l[i_pays]).strip(), "lat": float(l[i_lat]), "lon": float(l[i_lon]),
                        "n": round(float(l[k_an]) * 1000)})
        except (TypeError, ValueError):
            continue
    return out, an


def rattacher(aggl, V):
    par_case = {}
    for v in V:
        par_case.setdefault((round(v["lat"]), round(v["lon"])), []).append(v)
    res, sans = {}, []
    for a in aggl:
        proches = []
        for dl in (-1, 0, 1):
            for dm in (-1, 0, 1):
                for v in par_case.get((round(a["lat"]) + dl, round(a["lon"]) + dm), []):
                    d = km(a["lat"], a["lon"], v["lat"], v["lon"])
                    if d <= 30:
                        proches.append((d, v))
        noms = noms_onu(a["nom"])
        meme_nom = [(d, v) for d, v in proches if noms & ({norm(v["nom"]), norm(v.get("nom_local"))} | {norm(x) for x in v.get("alts", [])[:60]})]
        choix = (max(meme_nom, key=lambda x: x[1]["population"]) if meme_nom
                 else max([x for x in proches if x[0] <= 10] or [(0, None)], key=lambda x: x[1]["population"] if x[1] else 0))
        v = choix[1]
        if not v:
            sans.append(a["nom"])
            continue
        g = str(v["id"])
        if g not in res or a["n"] > res[g]["n"]:  # deux agglomérations pour une ville : la plus grande
            res[g] = {"n": a["n"], "nom": a["nom"]}
    return res, sans


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--demo", action="store_true")
    a = p.parse_args()
    ancien = c.lire("agglomerations.json")
    if ancien and not a.demo and (c.maintenant() - datetime.fromisoformat(ancien["date"].replace("Z", "+00:00"))).days < FREQUENCE \
            and ancien.get("annee") == c.maintenant().year:
        print("Agglomérations à jour.")
        return
    if a.demo:
        aggl, an = [{"nom": "Lisboa (Lisbon)", "pays": "Portugal", "lat": 38.72, "lon": -9.14, "n": 2_990_000},
                    {"nom": "Porto", "pays": "Portugal", "lat": 41.15, "lon": -8.61, "n": 1_320_000},
                    {"nom": "Nulle part", "pays": "Océan", "lat": 0.0, "lon": -30.0, "n": 500_000}], c.maintenant().year
        V = [{"id": 2267057, "nom": "Lisbonne", "nom_local": "Lisboa", "alts": ["Lisbon"], "lat": 38.7167, "lon": -9.1333, "population": 517802},
             {"id": 2735943, "nom": "Porto", "nom_local": "Porto", "alts": [], "lat": 41.1496, "lon": -8.611, "population": 249633},
             {"id": 1, "nom": "Amadora", "nom_local": "Amadora", "alts": [], "lat": 38.75, "lon": -9.23, "population": 175000}]
    else:
        V = c.villes()
        meta = c.http(ZENODO)
        if not meta:
            c.journal("agglomerations", "echec", raison="Zenodo injoignable")
            raise SystemExit("Zenodo injoignable : agglomérations conservées.")
        f = next((x for x in json.loads(meta)["files"] if "F22" in x["key"] or "Cities_Over_300K" in x["key"]), None)
        brut = c.http(f["links"]["self"], timeout=300) if f else None
        if not brut:
            c.journal("agglomerations", "echec", raison="fichier de l'ONU introuvable")
            raise SystemExit("Fichier de l'ONU introuvable.")
        aggl, an = lire_lignes(brut)
    res, sans = rattacher(aggl, V)
    if len(res) < (2 if a.demo else 1000):
        c.journal("agglomerations", "echec", raison=f"seulement {len(res)} agglomérations rattachées")
        raise SystemExit("Trop peu d'agglomérations rattachées : format changé ?")
    c.ecrire("agglomerations.json", {"date": c.horodatage(), "annee": an, "source": "Nations unies, World Urbanization Prospects 2018 (projection)",
                                     "licence": "CC BY 3.0 IGO", "villes": res}, compact=True)
    c.journal("agglomerations", "ok", agglomerations=len(aggl), rattachees=len(res), sans_ville=len(sans), annee=an,
              exemples_sans_ville=sans[:10], mode="démo" if a.demo else "réel")
    print(f"Agglomérations : {len(res)} rattachées sur {len(aggl)} (projection {an}) ; sans ville du guide : {len(sans)} {sans[:10]}")


if __name__ == "__main__":
    main()
