#!/usr/bin/env python3
"""
Robot Langues des régions (31/12/2026, feuille de route « langue de la ville plutôt que du pays ») : Montréal affichait
« Anglais, français » (langues du Canada), Barcelone « espagnol » seulement, Genève et Zurich les quatre langues suisses.
Pour les villes des pays où la langue change selon la région, ce robot lit dans Wikidata (CC0) la langue officielle
(P37) de la ville elle-même ou de la région, de la province ou du canton qui la contient (P131, sans le pays).
Les villes sont retrouvées par leur numéro GeoNames (P1566), le même que celui du guide.

Sortie : langues_regions.json (branche donnees-base) {"villes": {id: {"langues": [...], "date"}}, "source", "maj"} ;
affiché sur la fiche (« Langues »), dans la boîte à questions (« Quelle langue parle-t-on à Montréal ? »),
archivé par robot_archiveur.py (thème « langues_regions »). Relu tous les 90 jours (une langue officielle change rarement).

  python3 robots/robot_langues_regions.py            # passage normal
  python3 robots/robot_langues_regions.py --demo
  python3 robots/robot_langues_regions.py --essai montreal-ca,barcelone-es,geneve-ch   # affiche, n'enregistre rien
"""
import argparse, json, re, time, urllib.parse
import commun as c

SPARQL = "https://query.wikidata.org/sparql"
# pays où la langue officielle dépend de la région (code pays → numéro Wikidata du pays)
PAYS = {"CA": "Q16", "BE": "Q31", "CH": "Q39", "ES": "Q29", "IT": "Q38", "FI": "Q33", "IN": "Q668", "ZA": "Q258",
        "RU": "Q159", "CN": "Q148", "BO": "Q750", "PK": "Q843", "NG": "Q1033", "ET": "Q115", "MX": "Q96", "PH": "Q928",
        "GB": "Q145", "FR": "Q142", "DE": "Q183", "AT": "Q40", "NL": "Q55", "DK": "Q35", "NO": "Q20", "SE": "Q34", "US": "Q30"}
RELECTURE_JOURS = 90
LOT = 150
REQUETE = """SELECT ?gn ?l ?lLabel WHERE {
  VALUES ?gn { %s }
  ?v wdt:P1566 ?gn ; wdt:P17 wd:%s ; wdt:P131* ?r .
  ?r wdt:P37 ?l .
  FILTER(?r != wd:%s)
  SERVICE wikibase:label { bd:serviceParam wikibase:language "fr". }
}"""


# 31/12/2026 (2e séance) : Barcelone, Genève, Zurich restaient sans langue : leur numéro GeoNames dans Wikidata n'est pas
# celui du guide. Deuxième essai par le numéro Wikidata de la fiche (encyclo/_qid.json, robot Encyclopédie).
REQUETE_QID = """SELECT ?v ?l ?lLabel WHERE {
  VALUES ?v { %s }
  ?v wdt:P131* ?r .
  ?r wdt:P37 ?l .
  FILTER(?r != wd:%s)
  SERVICE wikibase:label { bd:serviceParam wikibase:language "fr". }
}"""


def interroger(lot, pays_cc, table_qid=None):
    """Langues par id de ville. Avec table_qid ({id: qid}), interroge par numéro Wikidata au lieu de GeoNames."""
    if table_qid is not None:
        par_q = {table_qid[str(v["id"])]: str(v["id"]) for v in lot if re.match(r"^Q\d+$", table_qid.get(str(v["id"]), ""))}
        if not par_q:
            return {}
        q = REQUETE_QID % (" ".join("wd:" + x for x in par_q), PAYS[pays_cc])
    else:
        par_q = None
        q = REQUETE % (" ".join(json.dumps(str(v["id"])) for v in lot), PAYS[pays_cc], PAYS[pays_cc])
    brut = c.http(SPARQL + "?" + urllib.parse.urlencode({"query": q, "format": "json"}), delai=30, timeout=120)
    if brut is None:
        return None
    try:
        lignes = json.loads(brut)["results"]["bindings"]
    except (ValueError, KeyError):
        return None
    res = {}
    for b in lignes:
        nom = b.get("lLabel", {}).get("value", "")
        if not nom or re.match(r"^Q\d+$", nom) or "langue des signes" in nom.lower():
            continue
        nom = re.sub(r"^langue ", "", nom)
        # 31/12/2026 (essai) : « anglais britannique », « néerlandais belge » → la langue elle-même
        nom = re.sub(r" (britannique|belge|de Belgique|américain|canadien|suisse|de Suisse|du Canada|du Québec|d'Afrique du Sud)$", "", nom)
        cle = par_q.get(b["v"]["value"].rsplit("/", 1)[-1]) if par_q is not None else b["gn"]["value"]
        if not cle:
            continue
        l = res.setdefault(cle, [])
        if nom not in l:
            l.append(nom)
    return res


def utile(langues, langues_pays):
    """On garde la langue de la région seulement si elle dit quelque chose de plus que la liste du pays."""
    if not langues:
        return False
    lp = [x.lower() for x in (langues_pays or [])]
    return sorted(x.lower() for x in langues) != sorted(lp)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--max", type=int, default=6000, help="villes par passage")
    ap.add_argument("--duree-max", type=float, default=25, help="minutes")
    ap.add_argument("--demo", action="store_true")
    ap.add_argument("--essai", help="slugs séparés par des virgules : interroge et affiche, n'enregistre rien")
    a = ap.parse_args()
    pays = c.lire("pays.json", {}) or {}
    table = c.lire("encyclo/_qid.json", {}) or {}
    if a.essai:
        par_slug = {v["slug"]: v for v in c.villes()}
        for s_ in a.essai.split(","):
            v = par_slug.get(s_.strip())
            if not v or v["pays"] not in PAYS:
                print(s_, ": ville inconnue ou pays non suivi"); continue
            r = interroger([v], v["pays"])
            l = (r or {}).get(str(v["id"]), [])
            if not l and table.get(str(v["id"])):
                time.sleep(1.5)
                l = (interroger([v], v["pays"], table) or {}).get(str(v["id"]), [])
            print(f"{s_} : {', '.join(l) or '—'}  (pays : {', '.join((pays.get(v['pays']) or {}).get('langues', []))})"
                  f"{'' if utile(l, (pays.get(v['pays']) or {}).get('langues')) else '  → rien de plus que le pays'}")
            time.sleep(1.5)
        return
    doc = c.lire("langues_regions.json", {}) or {}
    vs = doc.setdefault("villes", {})
    jour = c.horodatage()[:10]
    faits = echecs = 0
    if a.demo:
        vs["6077243"] = {"langues": ["français"], "date": jour}
        vs["3128760"] = {"langues": ["catalan", "espagnol", "occitan"], "date": jour}
        faits = 2
    else:
        limite = time.strftime("%Y-%m-%d", time.gmtime(time.time() - RELECTURE_JOURS * 86400))
        villes = [v for v in c.villes() if v["pays"] in PAYS]
        villes.sort(key=lambda v: -(v.get("population") or 0))
        # 31/12/2026 : les villes restées sans langue avant le 2e essai (numéro Wikidata) sont relues une fois, tout de suite
        a_faire = [v for v in villes if str(v["id"]) not in vs] + \
            [v for v in villes if str(v["id"]) in vs and not vs[str(v["id"])].get("langues")
             and not vs[str(v["id"])].get("q") and table.get(str(v["id"]))] + \
            sorted((v for v in villes if str(v["id"]) in vs and vs[str(v["id"])].get("date", "") < limite),
                   key=lambda v: vs[str(v["id"])].get("date", ""))
        a_faire = a_faire[:a.max]
        par_pays = {}
        for v in a_faire:
            par_pays.setdefault(v["pays"], []).append(v)
        t0 = time.time()
        for cc, lv in par_pays.items():
            lp = (pays.get(cc) or {}).get("langues", [])
            for i in range(0, len(lv), LOT):
                if time.time() - t0 > a.duree_max * 60 or echecs >= 6:
                    break
                lot = lv[i:i + LOT]
                r = interroger(lot, cc)
                if r is None:
                    echecs += 1
                    time.sleep(20 * echecs)
                    continue
                # 2e essai par le numéro Wikidata pour les villes sans réponse par GeoNames
                sans = [v for v in lot if not r.get(str(v["id"])) and table.get(str(v["id"]))]
                if sans:
                    time.sleep(2)
                    r2 = interroger(sans, cc, table)
                    if r2 is None:
                        echecs += 1
                    else:
                        r.update({k: x for k, x in r2.items() if x})
                for v in lot:
                    l = r.get(str(v["id"]), [])
                    # on garde aussi les villes « sans plus » (liste vide) pour ne pas les relire chaque nuit
                    vs[str(v["id"])] = {"langues": l if utile(l, lp) else [], "date": jour}
                    if table.get(str(v["id"])):
                        vs[str(v["id"])]["q"] = 1  # 2e essai (numéro Wikidata) fait
                    faits += 1
                time.sleep(2)  # une requête à la fois (règles d'usage de query.wikidata.org)
    doc["source"] = "Wikidata (CC0) : langue officielle (P37) de la ville ou de sa région, province, canton (P131)"
    doc["licence"] = "CC0"
    doc["maj"] = c.horodatage()
    c.ecrire("langues_regions.json", doc, compact=True)
    avec = sum(1 for x in vs.values() if x.get("langues"))
    c.journal("langues_regions", "ok" if faits or not echecs else "echec", villes=len(vs), releves=faits, villes_langue_propre=avec,
              echecs=echecs, informations=avec, mode="démo" if a.demo else "réel")
    print(f"Langues des régions : {faits} villes relues, {avec} avec une langue propre à leur région, {echecs} échecs.")


if __name__ == "__main__":
    main()
