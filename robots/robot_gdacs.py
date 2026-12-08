#!/usr/bin/env python3
"""
Robot Alertes de catastrophes naturelles (08/12/2026, demande de Pablo « trouve toutes les sources gratuites »).

Source : GDACS (Global Disaster Alert and Coordination System, Commission européenne / Centre commun de recherche et
Nations unies), sans clé ni inscription. Contenu de la Commission européenne réutilisable sous licence CC BY 4.0
(avis juridique de la Commission, décision 2011/833/UE) ; crédit affiché « GDACS, Commission européenne ».
Séismes, cyclones tropicaux, inondations, éruptions volcaniques, sécheresses et feux de forêt, avec le niveau d'alerte
(vert, orange, rouge) et les pays touchés.

- API de recherche : https://www.gdacs.org/gdacsapi/api/events/geteventlist/SEARCH (GeoJSON) :
  premier passage (ou --complet) : alertes orange et rouges depuis 2000, année par année ;
  passages suivants : toutes les alertes des 60 derniers jours (et les alertes en cours).
- Repli si l'API ne répond pas : flux RSS https://www.gdacs.org/xml/rss.xml (alertes du moment).

Historique gardé : gdacs/evenements.json.gz sur la branche « archives », {clé: [type, alerte, [iso3…], début, fin, nom,
lat, lon, lien]} ; un événement n'en est jamais retiré, son niveau d'alerte est mis à jour. gdacs/compte.json.
Lecture sur le site : section « Catastrophes naturelles » des fiches (alertes en cours et passées du pays, build.py,
fiche.js) et « catastrophes naturelles à X » dans la boîte à questions.

  python3 robots/robot_gdacs.py --dossier <archives>
  python3 robots/robot_gdacs.py --dossier <archives> --demo
"""
import argparse, gzip, json, os, random, urllib.parse
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
import commun as c

API = "https://www.gdacs.org/gdacsapi/api/events/geteventlist/SEARCH"
RSS = "https://www.gdacs.org/xml/rss.xml"
TYPES = "EQ;TC;FL;VO;DR;WF"


def recherche(debut, fin, niveaux):
    """{clé: événement} pour la période, ou None si l'API ne répond pas. Pages de 100 événements."""
    res = {}
    for page in range(1, 60):
        q = {"eventlist": TYPES, "fromDate": debut, "toDate": fin, "alertlevel": niveaux, "pagenumber": page}
        brut = c.http(API + "?" + urllib.parse.urlencode(q), essais=2, delai=20, timeout=120)
        if brut is None:
            return res or None
        if not brut.strip():
            break
        try:
            feats = json.loads(brut).get("features") or []
        except ValueError:
            return res or None
        n0 = len(res)
        for f in feats:
            pr = f.get("properties") or {}
            geo = (f.get("geometry") or {}).get("coordinates") or [None, None]
            if not isinstance(geo[0], (int, float)):
                geo = [None, None]
            iso = [x.strip() for x in str(pr.get("iso3") or "").replace(";", ",").split(",") if x.strip()]
            for aff in pr.get("affectedcountries") or []:
                if aff.get("iso3") and aff["iso3"] not in iso:
                    iso.append(aff["iso3"])
            cle = f'{pr.get("eventtype")}{pr.get("eventid")}'
            if not pr.get("eventtype") or not pr.get("eventid"):
                continue
            res[cle] = [pr.get("eventtype"), (pr.get("alertlevel") or "").capitalize(), iso, str(pr.get("fromdate") or "")[:10],
                        str(pr.get("todate") or "")[:10], (pr.get("name") or pr.get("eventname") or "")[:90],
                        geo[1], geo[0], ((pr.get("url") or {}).get("report") or "")]
        if len(feats) < 100 or len(res) == n0:
            break
    return res


def rss():
    brut = c.http(RSS, essais=2, delai=20)
    if not brut:
        return None
    ns = {"gdacs": "http://www.gdacs.org", "geo": "http://www.w3.org/2003/01/geo/wgs84_pos#"}
    res = {}
    for it in ET.fromstring(brut).iter("item"):
        t, i = it.findtext("gdacs:eventtype", "", ns), it.findtext("gdacs:eventid", "", ns)
        if not t or not i:
            continue
        def d(x):
            try:
                return datetime.strptime(x.strip()[:25], "%a, %d %b %Y %H:%M:%S").strftime("%Y-%m-%d")
            except ValueError:
                return ""
        try:
            lat, lon = float(it.findtext("geo:Point/geo:lat", "", ns)), float(it.findtext("geo:Point/geo:long", "", ns))
        except ValueError:
            lat = lon = None
        res[t + i] = [t, it.findtext("gdacs:alertlevel", "", ns).capitalize(), [x for x in it.findtext("gdacs:iso3", "", ns).split(",") if x],
                      d(it.findtext("gdacs:fromdate", "", ns)), d(it.findtext("gdacs:todate", "", ns)), (it.findtext("title") or "")[:90],
                      lat, lon, it.findtext("link") or ""]
    return res


def demo():
    res = {}
    pays = c.lire("pays.json", {})
    for k, cc in enumerate(list(pays)[:40]):
        t = random.choice(["EQ", "TC", "FL", "VO", "DR", "WF"])
        j = (datetime.now(timezone.utc) - timedelta(days=random.randint(0, 900))).strftime("%Y-%m-%d")
        res[f"{t}{900000 + k}"] = [t, random.choice(["Green", "Orange", "Red"]), [pays[cc].get("iso3", "")], j, j,
                                   f"Événement de démonstration {k}", None, None, "https://www.gdacs.org/"]
    return res


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--dossier", required=True)
    p.add_argument("--demo", action="store_true")
    p.add_argument("--complet", action="store_true")
    a = p.parse_args()
    base = os.path.join(a.dossier, "gdacs")
    os.makedirs(base, exist_ok=True)
    chemin = os.path.join(base, "evenements.json.gz")
    doc = {"source": "GDACS, Commission européenne (CC BY 4.0)", "champs": ["type", "alerte", "pays (ISO3)", "début", "fin", "nom", "lat", "lon", "lien"],
           "historique_complet": False, "evenements": {}}
    if os.path.exists(chemin):
        with gzip.open(chemin, "rt", encoding="utf-8") as f:
            doc = json.load(f)
    ev = doc["evenements"]
    avant, echecs, lots = len(ev), 0, []
    auj = datetime.now(timezone.utc)
    if a.demo:
        lots.append(demo())
    else:
        if a.complet or not doc.get("historique_complet"):
            ok = True
            for an in range(2000, auj.year + 1):
                r = recherche(f"{an}-01-01", f"{an}-12-31", "Orange;Red")
                print(f"  {an} : {'échec' if r is None else len(r)} alertes orange et rouges")
                if r is None:
                    ok, echecs = False, echecs + 1
                else:
                    lots.append(r)
            doc["historique_complet"] = ok
        r = recherche((auj - timedelta(days=60)).strftime("%Y-%m-%d"), auj.strftime("%Y-%m-%d"), "Green;Orange;Red")
        print(f"  60 derniers jours : {'échec' if r is None else len(r)} alertes")
        if r is None:
            echecs += 1
            r = rss()
            print(f"  flux RSS (repli) : {'échec' if r is None else len(r)} alertes")
        if r:
            lots.append(r)
    if not any(lots):
        c.journal("gdacs", "echec", raison="GDACS injoignable (API et RSS)", evenements=avant)
        raise SystemExit("GDACS : aucune donnée, archives conservées.")
    for r in lots:
        for k, x in r.items():
            if k in ev and not x[3]:
                continue
            ev[k] = x  # niveau d'alerte et dates mis à jour, jamais retiré
    doc["maj"] = c.horodatage()
    with open(chemin + ".tmp", "wb") as f:
        f.write(gzip.compress(json.dumps(doc, ensure_ascii=False, separators=(",", ":")).encode(), 9, mtime=0))
    os.replace(chemin + ".tmp", chemin)
    with open(os.path.join(base, "compte.json"), "w", encoding="utf-8") as f:
        json.dump({"evenements": len(ev), "maj": doc["maj"], "historique_complet": doc.get("historique_complet")}, f)
    c.journal("gdacs", "ok" if not echecs else "partiel", evenements=len(ev), ajoutes=len(ev) - avant, echecs=echecs,
              informations=len(ev) * 6, mode="démo" if a.demo else "réel")
    print(f"GDACS : {len(ev)} événements gardés (+{len(ev) - avant}), {echecs} requête(s) en échec.")


if __name__ == "__main__":
    main()
