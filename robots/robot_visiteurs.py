#!/usr/bin/env python3
"""
Robot Visiteurs (05/12/2026, demande de Pablo du 04/12 : « d'où viennent les visiteurs » sur chaque fiche).

RÈGLE DE FIABILITÉ : aucune source ouverte ne donne l'origine des visiteurs pour 69 441 villes. Le robot ne collecte
que des chiffres officiels, au niveau où ils existent, et le site devra toujours dire ce niveau :
  1. Région (Europe) : Eurostat tour_occ_nin2, nuitées dans les hébergements touristiques des résidents et des
     non-résidents par région NUTS 2 → « dans la région X, N % des nuitées sont le fait de visiteurs étrangers ».
     Chaque ville européenne est rattachée à sa région NUTS 2 par sa position (contours GISCO, Commission européenne).
  2. Pays (Europe) : nuitées par pays de résidence du touriste (jeu Eurostat cherché parmi plusieurs codes possibles,
     celui qui répond est noté dans le journal) → les 10 premiers pays d'origine.
Source : Eurostat (réutilisation libre, mention de la source). Étape 1 : collecte seulement ; l'affichage viendra
quand les chiffres auront été vérifiés (voir data/feuille-de-route.md).

  python3 robots/robot_visiteurs.py
  python3 robots/robot_visiteurs.py --demo
"""
import argparse, csv, io, json, os
import commun as c

API = "https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data/"
NUTS2 = ("https://gisco-services.ec.europa.eu/distribution/v2/nuts/geojson/NUTS_RG_20M_2021_4326_LEVL_2.geojson",
         "https://gisco-services.ec.europa.eu/distribution/v2/nuts/geojson/NUTS_RG_20M_2016_4326_LEVL_2.geojson")
# Jeux possibles pour les nuitées par pays de résidence (le premier qui répond avec une dimension c_resid détaillée)
JEUX_ORIGINE = ("tour_occ_ninraw", "tour_occ_ninat", "tour_occ_nin_r", "tour_occ_ninrmw")
NUTS_VERS_ISO = {"EL": "GR", "UK": "GB"}
NOMS_REGIONS = {}  # code NUTS 2 → nom (contours GISCO)
AGREGATS = {"TOTAL", "DOM", "FOR", "NAT", "EU27_2020", "EU28", "EU27_2007", "EU_V", "EXT_EU27_2020", "EXT_EU28",
            "EFTA", "OTH", "NSP", "UNK", "WRL_X_REP"}


def jsonstat(code, filtres):
    """Lit un jeu Eurostat (JSON-stat 2.0). Renvoie (dimensions, valeurs) : dimensions = [(id, [codes])], valeurs =
    {tuple de codes: valeur}. None si le jeu ne répond pas."""
    url = API + code + "?format=JSON&lang=FR&" + "&".join(f"{k}={v}" for k, vs in filtres.items() for v in (vs if isinstance(vs, (list, tuple)) else [vs]))
    brut = c.http(url, essais=2, delai=20, timeout=180)
    if not brut:
        return None
    try:
        d = json.loads(brut)
    except ValueError:
        return None
    if not isinstance(d, dict) or "value" not in d or "id" not in d:
        return None
    dims = []
    for i in d["id"]:
        idx = d["dimension"][i]["category"]["index"]
        codes = sorted(idx, key=idx.get) if isinstance(idx, dict) else list(idx)
        dims.append((i, codes))
    tailles = d["size"]
    vals = {}
    for k, v in (d["value"].items() if isinstance(d["value"], dict) else enumerate(d["value"])):
        if v is None:
            continue
        k, combi = int(k), []
        for (i, codes), t in zip(reversed(dims), reversed(tailles)):
            combi.append(codes[k % t]); k //= t
        vals[tuple(reversed(combi))] = v
    return dims, vals


def derniere_annee(dims, vals, cle_geo):
    """{geo: (année, {autre dimension: valeur})} pour l'année la plus récente renseignée de chaque territoire."""
    noms = [i for i, _ in dims]
    res = {}
    for combi, v in vals.items():
        x = dict(zip(noms, combi))
        g, an = x.get(cle_geo), x.get("time")
        if not g or not an:
            continue
        if g not in res or an > res[g][0]:
            res[g] = (an, {})
        if res[g][0] == an:
            res[g][1][x.get("c_resid")] = v
    return res


def regions():
    """Part des non-résidents dans les nuitées de chaque région NUTS 2."""
    r = jsonstat("tour_occ_nin2", {"unit": "NR", "nace_r2": "I551-I553", "c_resid": ["DOM", "FOR", "TOTAL"], "sinceTimePeriod": "2019"})
    if not r:
        return None
    res = {}
    for g, (an, v) in derniere_annee(*r, "geo").items():
        if len(g) != 4:
            continue  # régions NUTS 2 seulement (code à 4 caractères)
        tot = v.get("TOTAL") or ((v.get("DOM") or 0) + (v.get("FOR") or 0))
        if tot and v.get("FOR") is not None and 0 <= v["FOR"] <= tot:
            res[g] = {"annee": an, "nuitees": int(tot), "etrangers_pct": round(100 * v["FOR"] / tot, 1)}
    return res or None


def origines():
    """10 premiers pays de résidence des touristes (nuitées) dans chaque pays européen. (jeu utilisé, résultats)"""
    for code in JEUX_ORIGINE:
        r = jsonstat(code, {"unit": "NR", "nace_r2": "I551-I553", "sinceTimePeriod": "2019"})
        if not r or "c_resid" not in [i for i, _ in r[0]]:
            continue
        res = {}
        for g, (an, v) in derniere_annee(*r, "geo").items():
            if len(g) != 2:
                continue
            pays = {k: x for k, x in v.items() if k and k not in AGREGATS and len(k) == 2 and x}
            tot = v.get("TOTAL") or sum(pays.values())
            if len(pays) < 3 or not tot:
                continue
            top = sorted(pays.items(), key=lambda kv: -kv[1])[:10]
            res[NUTS_VERS_ISO.get(g, g)] = {"annee": an, "origines": [[NUTS_VERS_ISO.get(k, k), round(100 * x / tot, 1)] for k, x in top]}
        if res:
            return code, res
    return None, None


OCDE = ("https://sdmx.oecd.org/public/rest/data/OECD.CFE.TOU,DSD_TOURISM_INTER@DF_INBOUND,1.1/all"
        "?startPeriod=2019&format=csvfilewithlabels")


def iso3_vers_iso2():
    chemin = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "pays.json")
    try:
        pays = json.load(open(chemin, encoding="utf-8"))
    except (OSError, ValueError):
        pays = c.lire("pays.json", {}) or {}
    return {x["iso3"]: cc for cc, x in pays.items() if isinstance(x, dict) and x.get("iso3")}


def ocde(texte=None):
    """Hors Europe (08/12/2026) : OCDE, « Inbound tourism » (DF_INBOUND, CC BY 4.0) : arrivées de visiteurs selon le
    pays de résidence (mesure « Arrivals from top markets »), pour une soixantaine de pays dont le Japon, l'Australie,
    le Mexique, la Thaïlande, le Maroc… {pays ISO2: {"annee", "origines": [[ISO2, part en %], …], "arrivees": [[ISO2,
    nombre], …], "source": "OCDE"}}. La part n'est donnée que si le total des arrivées de la même année et du même
    type de visiteurs est publié ; sinon seuls les nombres sont gardés."""
    if texte is None:
        brut = c.http(OCDE, essais=2, delai=30, timeout=300)
        if not brut:
            return {}
        texte = brut.decode("utf-8-sig", "replace")
    conv = iso3_vers_iso2()
    top, tot = {}, {}
    for r in csv.DictReader(io.StringIO(texte)):
        try:
            v = float(r.get("OBS_VALUE") or "")
        except ValueError:
            continue
        g, o, an, vt = r.get("REF_AREA"), r.get("COUNTERPART_AREA"), r.get("TIME_PERIOD", "")[:4], r.get("VISITOR_TYPE")
        if g not in conv or v <= 0 or r.get("UNIT_MEASURE") != "PS":
            continue
        if r.get("MEASURE") == "TOP_MKT" and o in conv and o != g:
            top.setdefault(g, {}).setdefault((an, vt), {})[conv[o]] = max(v, top.get(g, {}).get((an, vt), {}).get(conv[o], 0))
        elif r.get("MEASURE") == "ARRIVALS" and o in ("_Z", "W", "_T", "WLD"):
            tot.setdefault(g, {})[(an, vt)] = max(v, tot.get(g, {}).get((an, vt), 0))
    res = {}
    for g, par in top.items():
        # dernière année ; à année égale, les touristes (nuitée) d'abord, puis tous les visiteurs
        cles = sorted((k for k, d in par.items() if len(d) >= 3), key=lambda k: (k[0], {"OVERNIGHT": 2, "_T": 1}.get(k[1], 0)), reverse=True)
        if not cles:
            continue
        an, vt = cles[0]
        d = sorted(par[(an, vt)].items(), key=lambda kv: -kv[1])[:10]
        t = tot.get(g, {}).get((an, vt))
        x = {"annee": an, "source": "OCDE", "type": "touristes" if vt == "OVERNIGHT" else "visiteurs",
             "arrivees": [[cc, round(n)] for cc, n in d]}
        if t and sum(n for _, n in d) <= t * 1.01:
            x["origines"] = [[cc, round(100 * n / t, 1)] for cc, n in d]
            x["total"] = round(t)
        res[conv[g]] = x
    return res


def dans(poly, x, y):
    """Point dans un polygone (anneau extérieur moins les trous), lancer de rayon."""
    def anneau(a):
        r, j = False, len(a) - 1
        for i in range(len(a)):
            xi, yi, xj, yj = a[i][0], a[i][1], a[j][0], a[j][1]
            if (yi > y) != (yj > y) and x < (xj - xi) * (y - yi) / (yj - yi) + xi:
                r = not r
            j = i
        return r
    return anneau(poly[0]) and not any(anneau(t) for t in poly[1:])


def rattacher(villes, geo):
    """{slug: code NUTS 2} pour les villes situées dans une région (rectangle englobant d'abord, puis contour)."""
    zones = []
    for f in geo.get("features", []):
        g, code = f.get("geometry") or {}, (f.get("properties") or {}).get("NUTS_ID")
        polys = g.get("coordinates", []) if g.get("type") == "MultiPolygon" else [g.get("coordinates", [])]
        for p in polys:
            if p and p[0]:
                xs, ys = [q[0] for q in p[0]], [q[1] for q in p[0]]
                zones.append((min(xs), max(xs), min(ys), max(ys), code, p))
    res = {}
    for f in geo.get("features", []):  # noms des régions (05/12/2026 soir : la fiche écrit « dans la région X »)
        pr = f.get("properties") or {}
        nom = pr.get("NUTS_NAME") or ""
        if not nom or any(ord(ch) > 0x24F for ch in nom):  # écriture non latine (grec, cyrillique) : nom translittéré
            nom = pr.get("NAME_LATN") or nom
        if pr.get("NUTS_ID") and nom:
            NOMS_REGIONS[pr["NUTS_ID"]] = nom
    for v in villes:
        x, y = v.get("lon"), v.get("lat")
        if x is None or y is None:
            continue
        for x0, x1, y0, y1, code, p in zones:
            if x0 <= x <= x1 and y0 <= y <= y1 and dans(p, x, y):
                res[v["slug"]] = code
                break
    return res


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--demo", action="store_true")
    a = p.parse_args()
    villes = c.villes()
    if a.demo:
        reg = {"FR10": {"annee": "2023", "nuitees": 70000000, "etrangers_pct": 46.2}}
        jeu, org = "démo", {"FR": {"annee": "2023", "origines": [["GB", 12.0], ["DE", 11.5], ["BE", 9.8]]}}
        hors_europe = ocde("REF_AREA,COUNTERPART_AREA,MEASURE,UNIT_MEASURE,VISITOR_TYPE,TIME_PERIOD,OBS_VALUE\n"
                           "JPN,_Z,ARRIVALS,PS,OVERNIGHT,2024,1000\nJPN,KOR,TOP_MKT,PS,OVERNIGHT,2024,300\n"
                           "JPN,CHN,TOP_MKT,PS,OVERNIGHT,2024,200\nJPN,USA,TOP_MKT,PS,OVERNIGHT,2024,100\n"
                           "THA,MYS,TOP_MKT,PS,_T,2023,50\nTHA,CHN,TOP_MKT,PS,_T,2023,90\nTHA,IND,TOP_MKT,PS,_T,2023,20\n")
        carre = [[[2.0, 48.5], [2.8, 48.5], [2.8, 49.1], [2.0, 49.1], [2.0, 48.5]]]
        geo = {"features": [{"properties": {"NUTS_ID": "FR10", "NAME_LATN": "Ile-de-France"}, "geometry": {"type": "Polygon", "coordinates": carre}}]}
    else:
        reg = regions()
        jeu, org = origines()
        hors_europe = ocde()
        geo = None
        for u in NUTS2:
            brut = c.http(u, essais=2, delai=20, timeout=300)
            try:
                geo = json.loads(brut) if brut else None
            except ValueError:
                geo = None
            if geo:
                break
        if not reg and not org and not hors_europe:
            c.journal("visiteurs", "echec", raison="Eurostat ne répond pas")
            raise SystemExit("Visiteurs : Eurostat ne répond pas. Données précédentes conservées.")
    rattache = rattacher(villes, geo) if (geo and reg) else (c.lire("visiteurs.json", {}) or {}).get("villes", {})
    for code, x in (reg or {}).items():
        if NOMS_REGIONS.get(code):
            x["nom"] = NOMS_REGIONS[code]
    if not reg and not org:  # Eurostat muet : on garde les chiffres européens du passage précédent
        anc = c.lire("visiteurs.json", {}) or {}
        reg, org = anc.get("regions") or {}, {k: x for k, x in (anc.get("pays") or {}).items() if x.get("source") != "OCDE"}
    # Hors Europe : OCDE pour les pays qu'Eurostat ne couvre pas (Europe d'abord, chiffres en nuitées)
    org = dict(org or {})
    for cc, x in (hors_europe or {}).items():
        if cc not in org:
            org[cc] = x
    c.ecrire("visiteurs.json", {"date": c.horodatage(), "source": "Eurostat (tour_occ_nin2" + (", " + jeu if jeu else "") + ") ; contours GISCO ; OCDE (Inbound tourism, CC BY 4.0) hors Europe",
                                "regions": reg or {}, "pays": org, "villes": rattache}, compact=True)
    c.journal("visiteurs", "ok" if (reg and org) else "partiel", regions=len(reg or {}), pays=len(org or {}),
              villes_rattachees=len(rattache), jeu_origines=jeu or "aucun", contours="oui" if geo else "non",
              pays_ocde=sum(1 for x in org.values() if x.get("source") == "OCDE"))
    print(f"Visiteurs : {len(reg or {})} régions, {len(org or {})} pays (jeu {jeu}), {len(rattache)} villes rattachées.")


if __name__ == "__main__":
    main()
