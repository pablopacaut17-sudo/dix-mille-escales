#!/usr/bin/env python3
"""
Robot Pratique : informations pratiques par pays d'après Wikidata (CC0) : types de prises électriques (P2853),
tension (P2884), fréquence (P2144), sens de circulation (P1622). Une fois par mois.

  python3 robots/robot_pratique.py
"""
import argparse, json, re, urllib.parse
from datetime import datetime
import commun as c

SPARQL = "https://query.wikidata.org/sparql"
REQUETE = """SELECT ?iso ?priseLabel ?tension ?frequence ?conduiteLabel WHERE {
  ?pays wdt:P297 ?iso .
  OPTIONAL { ?pays wdt:P2853 ?prise }
  OPTIONAL { ?pays wdt:P2884 ?tension }
  OPTIONAL { ?pays wdt:P2144 ?frequence }
  OPTIONAL { ?pays wdt:P1622 ?conduite }
  SERVICE wikibase:label { bd:serviceParam wikibase:language "fr,en". }
}"""

# Types de prises par pays (IEC, « World Plugs ») : Wikidata ne nomme « type X » que quelques prises (les autres
# s'appellent « Europlug », « BS 1363 », « NEMA 5-15 »…) et 209 pays restaient sans type ; la boîte à questions
# répondait alors « vos prises françaises conviennent » aux États-Unis ou au Japon (chasseur d'erreurs, 29/11/2026).
VERSION = 2
PRISES_IEC = {
    "AD": "CF", "AE": "CDG", "AL": "CF", "AM": "CF", "AR": "CI", "AT": "CF", "AU": "I", "AZ": "CF", "BA": "CF", "BB": "AB",
    "BD": "ACDGK", "BE": "CE", "BG": "CF", "BH": "G", "BO": "AC", "BR": "CN", "BS": "AB", "BY": "CF", "CA": "AB", "CH": "CJ",
    "CL": "CL", "CN": "ACI", "CO": "AB", "CR": "AB", "CY": "G", "CZ": "CE", "DE": "CF", "DK": "CEFK", "DO": "AB", "DZ": "CF",
    "EC": "AB", "EE": "CF", "EG": "CF", "ES": "CF", "FI": "CF", "FJ": "I", "FR": "CE", "GB": "G", "GE": "CF", "GH": "DG",
    "GR": "CF", "GT": "AB", "HK": "G", "HR": "CF", "HT": "AB", "HU": "CF", "ID": "CF", "IE": "G", "IL": "CH", "IN": "CDM",
    "IQ": "CDG", "IR": "CF", "IS": "CF", "IT": "CFL", "JM": "AB", "JO": "BCDFGJ", "JP": "AB", "KE": "G", "KH": "ACG",
    "KN": "DG", "KR": "CF", "KW": "CG", "KZ": "CF", "LA": "ABCEF", "LB": "ABCDG", "LK": "DGM", "LT": "CF", "LU": "CF",
    "LV": "CF", "MA": "CE", "MC": "CDEF", "ME": "CF", "MK": "CF", "MM": "CDFGI", "MN": "CE", "MT": "G", "MU": "CG",
    "MV": "CDGJKL", "MX": "AB", "MY": "G", "NG": "DG", "NL": "CF", "NO": "CF", "NP": "CDM", "NZ": "I", "OM": "CG", "PA": "AB",
    "PE": "ABC", "PH": "ABC", "PK": "CD", "PL": "CE", "PT": "CF", "PY": "C", "QA": "DG", "RO": "CF", "RS": "CF", "RU": "CF",
    "SA": "G", "SE": "CF", "SG": "G", "SI": "CF", "SK": "CE", "SN": "CDEK", "TH": "ABCO", "TN": "CE", "TR": "CF", "TW": "AB",
    "TZ": "DG", "UA": "CF", "UG": "G", "US": "AB", "UY": "CFIL", "UZ": "CF", "VE": "AB", "VN": "AC", "ZA": "CDMN",
}


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--demo", action="store_true")
    a = p.parse_args()
    ancien = c.lire("pratique.json")
    if ancien and not a.demo and ancien.get("version") == VERSION and (c.maintenant() - datetime.fromisoformat(ancien["date"].replace("Z", "+00:00"))).days < 30:
        print("Informations pratiques à jour.")
        return
    if a.demo:
        lignes = [{"iso": {"value": "IN"}, "priseLabel": {"value": "prise de type D"}, "tension": {"value": "230"}, "frequence": {"value": "50"}, "conduiteLabel": {"value": "circulation à gauche"}},
                  {"iso": {"value": "IN"}, "priseLabel": {"value": "prise de type C"}}]
    else:
        brut = c.http(SPARQL + "?" + urllib.parse.urlencode({"query": REQUETE, "format": "json"}), timeout=180, delai=30)
        if not brut:
            c.journal("pratique", "echec", raison="Wikidata injoignable")
            raise SystemExit("Wikidata injoignable : informations précédentes conservées.")
        lignes = json.loads(brut)["results"]["bindings"]
    res = {}
    for l in lignes:
        iso = l["iso"]["value"].upper()
        r = res.setdefault(iso, {"prises": [], "tension": None, "frequence": None, "conduite": None})
        pr = l.get("priseLabel", {}).get("value", "")
        m = re.search(r"\b(?:type|Type)\s+([A-N])\b", pr) or re.fullmatch(r"([A-N])", pr.strip())
        if m and m.group(1) not in r["prises"]:
            r["prises"].append(m.group(1))
        for k in ("tension", "frequence"):
            v = l.get(k, {}).get("value")
            if v and r[k] is None:
                try:
                    r[k] = round(float(v))
                except ValueError:
                    pass
        cd = l.get("conduiteLabel", {}).get("value", "").lower()
        if "gauche" in cd or "left" in cd:
            r["conduite"] = "gauche"
        elif ("droite" in cd or "right" in cd) and r["conduite"] is None:
            r["conduite"] = "droite"
    for iso, lettres in PRISES_IEC.items():
        if iso in res:
            res[iso]["prises"] = sorted(set(res[iso]["prises"]) | set(lettres))
    for r in res.values():
        r["prises"].sort()
    if len(res) < 50 and not a.demo:
        c.journal("pratique", "echec", raison=f"seulement {len(res)} pays lus")
        raise SystemExit("Réponse incomplète.")
    c.ecrire("pratique.json", {"date": c.horodatage(), "source": "Wikidata, IEC (types de prises)", "version": VERSION, "pays": res})
    c.journal("pratique", "ok", pays=len(res), mode="démo" if a.demo else "réel")
    print(f"Informations pratiques : {len(res)} pays.")


if __name__ == "__main__":
    main()
