#!/usr/bin/env python3
"""
Robot Langue des signes (31/12/2026, « Regard du voyageur » : voyageurs sourds ou malentendants) : pour chaque pays,
la ou les langues des signes en usage (« langue des signes française », « American Sign Language »…), lues dans
Wikidata (CC0) : éléments « langue des signes » (Q34228) rattachés au pays
par « pays » (P17) ou « langue indigène de » (P2341).

Sortie : langue_signes.json (branche donnees-base) {"pays": {"FR": ["langue des signes française"]}, "source", "licence", "maj"} ;
affiché sur la fiche (« Langue des signes »), dans la boîte à questions (« langue des signes au Japon », « langue des signes
à Lyon »), archivé par robot_archiveur.py (thème « langue_signes », lisible à une date passée sur la fiche).
Relu une fois par semaine (la liste change rarement).

  python3 robots/robot_langue_signes.py            # passage normal
  python3 robots/robot_langue_signes.py --demo
"""
import argparse, json, re, time, urllib.parse
import commun as c

SPARQL = "https://query.wikidata.org/sparql"
RELECTURE_JOURS = 7
REQUETE = """SELECT ?cc ?l ?lfr ?len ?sl WHERE {
  hint:Query hint:optimizer "None" .
  ?l wdt:P31 wd:Q34228 ;
     wdt:P17|wdt:P2341 ?p .
  ?p wdt:P297 ?cc .
  ?l wikibase:sitelinks ?sl .
  OPTIONAL { ?l rdfs:label ?lfr . FILTER(LANG(?lfr) = "fr") }
  OPTIONAL { ?l rdfs:label ?len . FILTER(LANG(?len) = "en") }
}"""  # 31/12/2026 : sans service de libellés ni sous-classes (UNION évaluée sur tout Wikidata : erreurs 500 ; chemin « P17|P2341 » à partir des langues des signes)
MAX_PAR_PAYS = 3


def nettoyer(nom):
    nom = (nom or "").strip()
    if not nom or re.match(r"^Q\d+$", nom):
        return ""
    return nom[0].lower() + nom[1:] if nom.startswith("Langue ") else nom


def interroger():
    brut = c.http(SPARQL + "?" + urllib.parse.urlencode({"query": REQUETE, "format": "json"}), delai=30, timeout=120)
    if brut is None:
        return None
    try:
        lignes = json.loads(brut)["results"]["bindings"]
    except (ValueError, KeyError):
        return None
    res = {}
    for b in lignes:
        cc = b["cc"]["value"].upper()
        nom = nettoyer(b.get("lfr", {}).get("value") or b.get("len", {}).get("value"))
        if not nom:
            continue
        # les langues au nom français d'abord ; on garde le numéro Wikidata pour le lien
        q = b["l"]["value"].rsplit("/", 1)[-1]
        l = res.setdefault(cc, [])
        if not any(x[0] == q for x in l):
            l.append([q, nom, int(float(b.get("sl", {}).get("value", 0) or 0))])
    sortie = {}
    for cc, l in res.items():
        # 31/12/2026 : la langue la plus connue d'abord (nombre de Wikipédia) ; les langues anciennes ou très locales
        # (« Anglo-Saxon Monastic Sign Language », « Marseille Sign Language ») passent après ou sont écartées
        l.sort(key=lambda x: (-x[2], len(x[1])))
        sortie[cc] = [{"nom": x[1], "qid": x[0]} for i, x in enumerate(l[:MAX_PAR_PAYS]) if i == 0 or x[2] >= max(3, l[0][2] // 4)]
    return sortie


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--demo", action="store_true")
    ap.add_argument("--force", action="store_true")
    a = ap.parse_args()
    doc = c.lire("langue_signes.json", {}) or {}
    limite = time.strftime("%Y-%m-%dT", time.gmtime(time.time() - RELECTURE_JOURS * 86400))
    if not a.demo and not a.force and doc.get("pays") and doc.get("maj", "") > limite:
        print("Langue des signes : relue cette semaine, rien à faire.")
        return
    if a.demo:
        res = {"FR": [{"nom": "langue des signes française", "qid": "Q33302"}],
               "US": [{"nom": "langue des signes américaine", "qid": "Q14759"}],
               "JP": [{"nom": "langue des signes japonaise", "qid": "Q747284"}]}
    else:
        res = interroger()
    if not res:
        c.journal("langue_signes", "echec", pays=len(doc.get("pays", {})), informations=0, mode="réel")
        print("Langue des signes : Wikidata n'a pas répondu, données précédentes gardées.")
        return
    doc = {"pays": res, "source": "Wikidata (CC0) : langues des signes (Q34228) par pays (P17) ou langue indigène de (P2341)",
           "licence": "CC0", "maj": c.horodatage()}
    c.ecrire("langue_signes.json", doc, compact=True)
    n = sum(len(x) for x in res.values())
    c.journal("langue_signes", "ok", pays=len(res), langues=n, informations=n, mode="démo" if a.demo else "réel")
    print(f"Langue des signes : {len(res)} pays, {n} langues des signes.")


if __name__ == "__main__":
    main()
