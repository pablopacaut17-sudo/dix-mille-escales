#!/usr/bin/env python3
"""
Robot Parcs (14/12/2026, chantier « Nouvelles sources » de la feuille de route : parcs nationaux proches).

Source : Wikidata (CC0, sans clé) : tous les parcs nationaux (P31 = Q46169 « parc national », ou une sous-classe directe,
par ex. « parc national du Japon ») encore existants (sans date de dissolution P576), avec leurs coordonnées, leur
superficie normalisée (P2046, ramenée en km²), leur année de création (P571), leur catégorie UICN (P814) et l'article
de Wikipédia en français s'il existe.
Natural Earth, d'abord envisagé, a été écarté : sa couche « parcs et terres protégées » ne couvre que l'Amérique du
Nord ; les données de Protected Planet (WDPA) sont réservées à un usage non commercial.

Historique gardé : parcs/parcs.json.gz sur la branche « archives » ; un parc n'en est jamais retiré, la date à laquelle
le robot l'a vu pour la première fois est notée. parcs/compte.json = nombre de parcs. Interrogation une fois par
semaine (la liste bouge peu) ; --force pour interroger quand même.
Lecture sur le site : build.py (parcs_ville) → section « Parcs nationaux » de chaque fiche, et
« parcs nationaux près de X » dans la boîte à questions.

  python3 robots/robot_parcs.py --dossier <archives>
  python3 robots/robot_parcs.py --dossier <archives> --demo
"""
import argparse, time, gzip, json, os, random, re, urllib.parse
from datetime import datetime, timedelta, timezone
import commun as c

SPARQL = "https://query.wikidata.org/sparql"
REQUETE = """SELECT ?p ?pLabel ?c ?aire ?debut ?iucnLabel ?art WHERE {
  { ?p wdt:P31 wd:Q46169 } UNION { ?p wdt:P31 ?t . ?t wdt:P279 wd:Q46169 }
  ?p wdt:P625 ?c .
  FILTER NOT EXISTS { ?p wdt:P576 [] }
  OPTIONAL { ?p p:P2046/psn:P2046/wikibase:quantityAmount ?aire }
  OPTIONAL { ?p wdt:P571 ?debut }
  OPTIONAL { ?p wdt:P814 ?iucn }
  OPTIONAL { ?art schema:about ?p ; schema:isPartOf <https://fr.wikipedia.org/> }
  SERVICE wikibase:label { bd:serviceParam wikibase:language "fr,en". }
}"""
# 15/12/2026, diagnostic depuis GitHub : Q174782 est la « place » (square), pas le parc naturel régional (Place de la Concorde et
# Arènes d'Arles sortaient « parcs régionaux ») : la classe est désormais trouvée par son libellé français exact.
# Parcs naturels régionaux et réserves naturelles (15/12/2026 au soir, idée du 14/12) : mêmes champs, avec au moins un
# article dans une Wikipédia (les petites réserves sans article ne sont pas des buts de sortie). Gardés dans « autres ».
# Deux requêtes (la requête unique expirait après 360 s au diagnostic) : réserves naturelles (Q179049 et ses sous-classes),
# puis parcs naturels régionaux (classe trouvée d'abord par son libellé, instances directes seulement).
AUTRES_CLASSES = {
    "reserve": """VALUES (?classe ?g) { (wd:Q179049 "reserve") }
  { ?p wdt:P31 ?classe } UNION { ?p wdt:P31 ?t . ?t wdt:P279 ?classe }""",
    "regional": """VALUES ?classe { %s } BIND("regional" AS ?g)
  ?p wdt:P31 ?classe .""",
}
API = "https://www.wikidata.org/w/api.php"


def classes_regionales():
    """Identifiant(s) Wikidata de la classe « parc naturel régional » (recherche par libellé exact via l'API, rapide ; la
    même recherche en SPARQL expirait au diagnostic du 15/12/2026)."""
    brut = c.http(API + "?" + urllib.parse.urlencode({"action": "wbsearchentities", "search": "parc naturel régional", "language": "fr",
                                                       "type": "item", "limit": 10, "format": "json"}), delai=10, timeout=60)
    try:
        res = json.loads(brut or "{}").get("search") or []
    except ValueError:
        return []
    ids = [x["id"] for x in res if (x.get("label") or "").strip().lower() in ("parc naturel régional", "parcs naturels régionaux")]
    if not ids:  # libellé un peu différent : premier résultat dont le libellé ou la description parle de parc naturel régional
        ids = [x["id"] for x in res if "parc naturel régional" in ((x.get("label") or "") + " " + (x.get("description") or "")).lower()][:1]
    return ids
AUTRES = """SELECT ?p ?pLabel ?c ?aire ?debut ?iucnLabel ?art ?g WHERE {
  %s
  ?p wdt:P625 ?c ; wikibase:sitelinks ?sl . FILTER(?sl >= 1)
  FILTER NOT EXISTS { ?p wdt:P576 [] }
  OPTIONAL { ?p p:P2046/psn:P2046/wikibase:quantityAmount ?aire }
  OPTIONAL { ?p wdt:P571 ?debut }
  OPTIONAL { ?p wdt:P814 ?iucn }
  OPTIONAL { ?art schema:about ?p ; schema:isPartOf <https://fr.wikipedia.org/> }
  SERVICE wikibase:label { bd:serviceParam wikibase:language "fr,en". }
}"""
UICN = re.compile(r"\b(Ia|Ib|II|III|IV|V|VI)\b")


def lire(bindings):
    """Réponse SPARQL → {Q: {nom, lat, lon, km2?, an?, uicn?, wiki?}} (une ligne par combinaison d'options)."""
    res = {}
    for b in bindings:
        q = b["p"]["value"].rsplit("/", 1)[-1]
        pt = b["c"]["value"]  # « Point(lon lat) »
        try:
            lon, lat = (float(x) for x in pt[pt.index("(") + 1:pt.index(")")].split())
        except ValueError:
            continue
        if not (-90 <= lat <= 90 and -180 <= lon <= 180):
            continue
        nom = b.get("pLabel", {}).get("value", "")
        if not nom or nom == q:
            continue
        nom = nom[0].upper() + nom[1:]  # libellés Wikidata en minuscule initiale (« parc national des Écrins »)
        e = res.setdefault(q, {"nom": nom, "lat": round(lat, 4), "lon": round(lon, 4)})
        if b.get("aire"):
            try:
                km2 = float(b["aire"]["value"]) / 1e6  # valeur normalisée en m²
                if 0.01 <= km2 <= 1e6:
                    e["km2"] = max(e.get("km2", 0), round(km2, 1) if km2 < 100 else round(km2))
            except ValueError:
                pass
        if b.get("debut"):
            m = re.match(r"^(\d{4})-", b["debut"]["value"])
            if m and 1800 <= int(m.group(1)) <= datetime.now().year:
                e["an"] = min(e.get("an", 9999), int(m.group(1)))
        m = UICN.search(b.get("iucnLabel", {}).get("value", ""))
        if m:
            e["uicn"] = m.group(1)
        if b.get("art"):
            e["wiki"] = urllib.parse.unquote(b["art"]["value"].rsplit("/wiki/", 1)[-1])
        if b.get("g"):
            e["g"] = "regional" if "regional" in (e.get("g"), b["g"]["value"]) else b["g"]["value"]
    return res


def interroger_autres():
    res, ok = {}, 0
    for g, partie in AUTRES_CLASSES.items():
        if g == "regional":
            ids = classes_regionales()
            print(f"Classe « parc naturel régional » : {ids or 'introuvable'}")
            if not ids:
                continue
            partie = partie % " ".join("wd:" + q for q in ids)
        brut = c.http(SPARQL + "?" + urllib.parse.urlencode({"query": AUTRES % partie, "format": "json"}), delai=30, timeout=300)
        if not brut:
            print(f"Parcs « {g} » : Wikidata n'a pas répondu.")
            continue
        try:
            r = lire(json.loads(brut)["results"]["bindings"])
        except (ValueError, KeyError):
            continue
        ok += 1
        print(f"Parcs « {g} » : {len(r)} relevés.")
        for q, e in r.items():
            if q not in res or g == "regional":
                res[q] = e
        time.sleep(5)
    return res if ok else None


def interroger():
    brut = c.http(SPARQL + "?" + urllib.parse.urlencode({"query": REQUETE, "format": "json"}), delai=30, timeout=300)
    if not brut:
        return None
    try:
        return lire(json.loads(brut)["results"]["bindings"])
    except (ValueError, KeyError):
        return None


def demo():
    res = {}
    for k, v in enumerate([v for v in c.villes() if v["niveau"] == "phare"][:25]):
        res[f"Qdemo{k}"] = {"nom": f"Parc national de démonstration {k}", "lat": round(v["lat"] + random.uniform(-0.5, 0.5), 4),
                            "lon": round(v["lon"] + random.uniform(-0.5, 0.5), 4), "km2": random.randint(20, 9000),
                            "an": random.randint(1900, 2020), "uicn": "II"}
        if k % 2:
            res[f"Qdemo{k}"]["wiki"] = "Parc national des Écrins"
    return res


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--dossier", required=True)
    p.add_argument("--demo", action="store_true")
    p.add_argument("--force", action="store_true")
    a = p.parse_args()
    base = os.path.join(a.dossier, "parcs")
    os.makedirs(base, exist_ok=True)
    chemin = os.path.join(base, "parcs.json.gz")
    doc = {"source": "Wikidata (CC0), parcs nationaux", "parcs": {}}
    if os.path.exists(chemin):
        with gzip.open(chemin, "rt", encoding="utf-8") as f:
            doc = json.load(f)
    parcs = doc.setdefault("parcs", {})
    avant = len(parcs)
    if not (a.demo or a.force) and parcs and doc.get("maj") and doc.get("autres"):  # 15/12 : relu tant que régionaux et réserves manquent
        try:
            if datetime.now(timezone.utc) - datetime.fromisoformat(doc["maj"].replace("Z", "+00:00")) < timedelta(days=7):
                print(f"Parcs : {avant} gardés, liste relue il y a moins de 7 jours.")
                c.journal("parcs", "ok", parcs=avant, ajoutes=0, informations=avant * 5, mode="attente")
                return
        except ValueError:
            pass
    neuf = demo() if a.demo else interroger()
    if not neuf:
        c.journal("parcs", "echec", raison="Wikidata injoignable ou réponse vide", parcs=avant)
        raise SystemExit("Parcs : aucune donnée, fichier conservé.")
    jour = c.horodatage()[:10]
    for q, e in neuf.items():
        e["vu_le"] = (parcs.get(q) or {}).get("vu_le") or jour
        parcs[q] = e  # mis à jour, jamais retiré
    autres = doc.setdefault("autres", {})
    neuf_a = ({"Qdr1": {"nom": "Parc naturel régional de démonstration", "lat": 45.3, "lon": 5.8, "km2": 767, "g": "regional", "an": 1995}}
              if a.demo else interroger_autres())
    if neuf_a:
        for q, e in neuf_a.items():
            if q in parcs:
                continue
            e["vu_le"] = (autres.get(q) or {}).get("vu_le") or jour
            autres[q] = e  # mis à jour, jamais retiré
    print(f"Parcs naturels régionaux et réserves naturelles : {len(autres)} gardés" + ("" if neuf_a else " (Wikidata n'a pas répondu ce passage)"))
    doc["maj"] = c.horodatage()
    with open(chemin + ".tmp", "wb") as f:
        f.write(gzip.compress(json.dumps(doc, ensure_ascii=False, separators=(",", ":")).encode(), 9, mtime=0))
    os.replace(chemin + ".tmp", chemin)
    with open(os.path.join(base, "compte.json"), "w", encoding="utf-8") as f:
        json.dump({"parcs": len(parcs), "autres": len(autres), "maj": doc["maj"]}, f)
    c.journal("parcs", "ok", parcs=len(parcs), regionaux_reserves=len(autres), ajoutes=len(parcs) - avant,
              informations=(len(parcs) + len(autres)) * 5, mode="démo" if a.demo else "réel")
    print(f"Parcs : {len(parcs)} gardés (+{len(parcs) - avant}).")


if __name__ == "__main__":
    main()
