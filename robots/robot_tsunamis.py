#!/usr/bin/env python3
"""
Robot Tsunamis (08/12/2026, séance « Nouvelles sources »).

Source : NOAA NCEI, base mondiale des tsunamis historiques (Global Historical Tsunami Database, doi:10.7289/V5PN93H7),
service HazEL sans clé ni inscription. Données du gouvernement des États-Unis : domaine public (citer NOAA NCEI).
Deux tables : les événements (cause, validité, magnitude) et les observations de la vague sur les côtes (« run-ups » :
lieu, hauteur atteinte, victimes). Seules les observations d'un tsunami jugé probable ou certain (validité 3 ou 4) sont
affichées sur le site ; toutes sont gardées.

Historique gardé : tsunamis/tsunamis.json.gz sur la branche « archives » (jamais rien de retiré). Premier passage :
toute la base ; ensuite : les deux dernières années. tsunamis/compte.json = nombres.
Lecture sur le site : build.py (risques_ville) → section « Tsunamis et cyclones » des fiches (vagues observées à moins
de 50 km), et « tsunamis à X » dans la boîte à questions.

  python3 robots/robot_tsunamis.py --dossier <archives>
  python3 robots/robot_tsunamis.py --dossier <archives> --demo
"""
import argparse, gzip, json, os, random
from datetime import datetime, timezone
import commun as c
from robot_eruptions import hazel, date_ncei

API = "https://www.ngdc.noaa.gov/hazel/hazard-service/api/v1/tsunamis"
CAUSES = {0: "inconnue", 1: "séisme", 2: "séisme douteux", 3: "séisme et glissement de terrain", 4: "volcan et séisme",
          5: "volcan, séisme et glissement", 6: "volcan", 7: "volcan et glissement", 8: "glissement de terrain",
          9: "météorologique", 10: "explosion", 11: "onde astronomique"}


def nombre(x, ent=False):
    try:
        return int(x) if ent else round(float(x), 2)
    except (TypeError, ValueError):
        return None


def evenements(items):
    res = {}
    for e in items:
        d = date_ncei(e)
        if e.get("id") is None or not d:
            continue
        res[str(e["id"])] = [d, nombre(e.get("eventValidity"), True), nombre(e.get("causeCode"), True),
                             nombre(e.get("eqMagnitude")), (e.get("country") or "").strip()[:40],
                             (e.get("locationName") or "").strip()[:80], nombre(e.get("maxWaterHeight")),
                             nombre(e.get("deathsTotal", e.get("deaths")), True)]
    return res


def observations(items):
    res = {}
    for e in items:
        try:
            lat, lon = float(e["latitude"]), float(e["longitude"])
        except (KeyError, TypeError, ValueError):
            continue
        d = date_ncei(e)
        if e.get("id") is None or not d:
            continue
        res[str(e["id"])] = [d, str(e.get("tsunamiEventId") or ""), (e.get("locationName") or "").strip()[:60],
                             (e.get("country") or "").strip()[:40], round(lat, 3), round(lon, 3),
                             nombre(e.get("runupHt", e.get("runupHtInitial"))), nombre(e.get("deaths"), True)]
    return res


def demo():
    ev, ob = {}, {}
    villes = [v for v in c.villes() if v["niveau"] == "phare"][:20]
    for k, v in enumerate(villes):
        an = random.randint(1800, 2025)
        ev[str(k)] = [f"{an}-0{random.randint(1, 9)}-1{random.randint(0, 9)}", random.choice([3, 4]), 1, 7.5, v.get("pays", ""),
                      "Démonstration", round(random.uniform(0.5, 12), 1), random.choice([None, 0, 25])]
        for j in range(3):
            ob[f"{k}_{j}"] = [ev[str(k)][0], str(k), f"Port de démonstration {j}", v.get("pays", ""),
                              round(v["lat"] + random.uniform(-0.3, 0.3), 3), round(v["lon"] + random.uniform(-0.3, 0.3), 3),
                              round(random.uniform(0.2, 9), 1), random.choice([None, 0, 3])]
    return ev, ob


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--dossier", required=True)
    p.add_argument("--demo", action="store_true")
    p.add_argument("--complet", action="store_true", help="retélécharger toute la base")
    a = p.parse_args()
    base = os.path.join(a.dossier, "tsunamis")
    os.makedirs(base, exist_ok=True)
    chemin = os.path.join(base, "tsunamis.json.gz")
    doc = {"source": "NOAA NCEI, Global Historical Tsunami Database (doi:10.7289/V5PN93H7), domaine public",
           "lien": "https://www.ngdc.noaa.gov/hazel/view/hazards/tsunami/event-search",
           "champs_evenements": ["date", "validité (−1 à 4)", "code de cause", "magnitude du séisme", "pays", "lieu", "hauteur max (m)", "morts"],
           "champs_observations": ["date", "événement", "lieu", "pays", "latitude", "longitude", "hauteur de la vague (m)", "morts"],
           "causes": CAUSES, "complet": False, "evenements": {}, "observations": {}}
    if os.path.exists(chemin):
        with gzip.open(chemin, "rt", encoding="utf-8") as f:
            doc = json.load(f)
    ev, ob = doc.setdefault("evenements", {}), doc.setdefault("observations", {})
    av_e, av_o = len(ev), len(ob)
    if a.demo:
        ne, no = demo()
    else:
        params = {} if (a.complet or not doc.get("complet")) else {"minYear": datetime.now(timezone.utc).year - 2}
        ie = hazel(API + "/events", params)
        io_ = hazel(API + "/runups", params)
        if ie is None and io_ is None:
            c.journal("tsunamis", "echec", raison="service HazEL de la NOAA injoignable", evenements=av_e, observations=av_o)
            raise SystemExit("Tsunamis : aucune donnée, fichier conservé.")
        ne, no = evenements(ie or []), observations(io_ or [])
        if not params and ie is not None and io_ is not None and ne and no:
            doc["complet"] = True
        print(f"  {len(ie or [])} événements, {len(io_ or [])} observations reçus.")
    ev.update(ne)
    ob.update(no)
    doc["maj"] = c.horodatage()
    with open(chemin + ".tmp", "wb") as f:
        f.write(gzip.compress(json.dumps(doc, ensure_ascii=False, separators=(",", ":")).encode(), 9, mtime=0))
    os.replace(chemin + ".tmp", chemin)
    with open(os.path.join(base, "compte.json"), "w", encoding="utf-8") as f:
        json.dump({"evenements": len(ev), "observations": len(ob), "maj": doc["maj"]}, f)
    etat = "ok" if ev and ob else "partiel"
    c.journal("tsunamis", etat, evenements=len(ev), observations=len(ob), ajoutes=len(ev) + len(ob) - av_e - av_o,
              informations=len(ev) * 7 + len(ob) * 6, mode="démo" if a.demo else "réel")
    print(f"Tsunamis : {len(ev)} événements, {len(ob)} observations gardés.")


if __name__ == "__main__":
    main()
