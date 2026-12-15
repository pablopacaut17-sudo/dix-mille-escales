#!/usr/bin/env python3
"""
Robot Notoriété (15/12/2026, demande de Pablo du 14/12 : « à Prague, que des musées » ; les incontournables d'abord).

Pour chaque lieu à voir (ou des alentours) qui porte un identifiant Wikidata dans OpenStreetMap, compte le nombre de
Wikipédia (langues) qui lui consacrent un article : c'est la mesure de notoriété la plus simple et la plus libre
(Wikidata, CC0). Le Pont Charles en a plus de 60, un petit musée de quartier 1 ou 2.

Respect du service : API wbgetentities de Wikidata, 50 identifiants par requête, une requête à la fois avec une pause,
User-Agent identifié, un nombre limité d'identifiants par passage (--max) : les nouveaux d'abord, puis ceux relevés il y a
plus de 90 jours. Historique gardé : notoriete.json (branche donnees-base) = {Q: [nombre, date du relevé]} ; un
identifiant n'en est jamais retiré.
Lecture : build.py ajoute le champ « n » aux lieux (ordre des lieux gardés et montrés, notoriete()) ; static/visite.js
s'en sert pour les incontournables et les itinéraires.

  python3 robots/robot_notoriete.py --max 30000 --duree-max 40
  python3 robots/robot_notoriete.py --demo
"""
import argparse, gzip, json, os, random, time, urllib.parse
import commun as c

API = "https://www.wikidata.org/w/api.php"
HORS_WIKIPEDIA = {"commonswiki", "specieswiki", "metawiki", "wikidatawiki", "mediawikiwiki", "sourceswiki", "outreachwiki", "wikimaniawiki"}
RELEVE_JOURS = 90


def identifiants():
    """Identifiants Wikidata des lieux à voir et des alentours, dans les fichiers de lieux réunis par preparer.py."""
    base, res = os.path.join(c.DATA, "lieux"), set()
    for racine, _, fichiers in os.walk(base):
        for fn in fichiers:
            if not (fn.endswith(".json") or fn.endswith(".json.gz")) or fn.startswith("_"):
                continue
            p = os.path.join(racine, fn)
            try:
                with (gzip.open if fn.endswith(".gz") else open)(p, "rt", encoding="utf-8") as f:
                    d = json.load(f)
            except (OSError, ValueError):
                continue
            for x in d.get("lieux", []) if isinstance(d, dict) else []:
                q = x.get("wikidata") or ""
                if x.get("rubrique") in ("voir", "alentours") and q.startswith("Q") and q[1:].isdigit():
                    res.add(q)
    return res


def compter(ids):
    brut = c.http(API + "?" + urllib.parse.urlencode({"action": "wbgetentities", "ids": "|".join(ids), "props": "sitelinks",
                                                      "format": "json", "maxlag": 5}), delai=20, timeout=60)
    if not brut:
        return None
    ent = json.loads(brut).get("entities") or {}
    res = {}
    for q, e in ent.items():
        if "missing" in e:
            res[q] = 0
            continue
        res[q] = sum(1 for k in (e.get("sitelinks") or {}) if k.endswith("wiki") and k not in HORS_WIKIPEDIA)
    return res


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--max", type=int, default=30000)
    p.add_argument("--duree-max", type=float, default=40, help="minutes")
    p.add_argument("--demo", action="store_true")
    a = p.parse_args()
    doc = c.lire("notoriete.json", {}) or {}
    noto = doc.setdefault("lieux", {})
    jour = c.horodatage()[:10]
    tous = {f"Q{k}" for k in range(1, 200)} if a.demo else identifiants()
    limite = time.strftime("%Y-%m-%d", time.gmtime(time.time() - RELEVE_JOURS * 86400))
    a_faire = sorted(q for q in tous if q not in noto) + sorted((q for q in tous if q in noto and noto[q][1] < limite), key=lambda q: noto[q][1])
    a_faire = a_faire[:a.max]
    t0, faits, echecs = time.time(), 0, 0
    for i in range(0, len(a_faire), 50):
        if time.time() - t0 > a.duree_max * 60:
            break
        lot = a_faire[i:i + 50]
        r = {q: random.randint(0, 80) for q in lot} if a.demo else compter(lot)
        if r is None:
            echecs += 1
            if echecs >= 5:
                break
            time.sleep(60 * echecs)  # 15/12/2026 : après une erreur 429, ralentir au lieu d'abandonner le passage
            continue
        echecs = 0
        for q, n in r.items():
            noto[q] = [n, jour]
        faits += len(r)
        if not a.demo:
            time.sleep(2)
    doc["source"] = "Wikidata (CC0) : nombre de Wikipédia consacrant un article au lieu"
    doc["maj"] = c.horodatage()
    c.ecrire("notoriete.json", doc, compact=True)
    c.journal("notoriete", "ok" if faits or not a_faire else "echec", lieux=len(noto), releves=faits, en_attente=max(0, len(a_faire) - faits),
              identifiants_vus=len(tous), informations=len(noto), mode="démo" if a.demo else "réel")
    print(f"Notoriété : {faits} relevés ce passage, {len(noto)} lieux connus, {len(tous)} identifiants dans les lieux.")


if __name__ == "__main__":
    main()
