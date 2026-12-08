#!/usr/bin/env python3
"""
Robot Popularité (08/12/2026, demande de Pablo « trouve toutes les sources gratuites et inclus-les »).

Source : statistiques de consultation de Wikipédia (Wikimedia REST API « pageviews », données CC0, sans clé ;
un User-Agent qui identifie le robot suffit). Pour chaque ville : nombre de lectures de son article Wikipédia
en français (en anglais s'il n'existe pas en français), mois par mois depuis juillet 2015 (début des statistiques),
visiteurs humains seulement (agent=user). Titres de l'article : Wikidata (CC0), à partir de la table
GeoNames → Wikidata du robot Encyclopédie (encyclo/_qid.json, branche donnees-encyclopedie).

Rangement (branche « archives ») :
- popularite/vues.json.gz : {"debut": "2015-07", "villes": {id GeoNames: [projet, titre, [lectures du mois 1, …]]}}
  (un nombre par mois depuis « debut » ; les mois déjà relevés ne sont jamais effacés, les nouveaux s'ajoutent) ;
- popularite/compte.json : nombre de villes et de mois gardés.
Chaque passage traite d'abord les villes jamais relevées, puis celles dont le dernier mois complet manque
(--villes N par passage, reprise au passage suivant).
Lecture sur le site : section « Popularité » des fiches (build.py, fiche.js) et « popularité de X » dans la boîte.

  python3 robots/robot_popularite.py --dossier <archives> --villes 15000
  python3 robots/robot_popularite.py --dossier <archives> --demo
"""
import argparse, gzip, json, os, random, time, urllib.parse
from concurrent.futures import ThreadPoolExecutor
from datetime import date
import commun as c

DEBUT = "2015-07"
API = "https://wikimedia.org/api/rest_v1/metrics/pageviews/per-article/{p}/all-access/user/{t}/monthly/2015070100/{fin}00"
WIKIDATA = "https://www.wikidata.org/w/api.php"


def mois_index(m):
    return (int(m[:4]) - 2015) * 12 + int(m[5:7]) - 7


def dernier_mois_complet():
    d = date.today().replace(day=1)
    return f"{d.year - (d.month == 1)}-{(d.month - 2) % 12 + 1:02d}"


def titres(qids):
    """{qid: (projet, titre)} via Wikidata (50 éléments par appel)."""
    res = {}
    for i in range(0, len(qids), 50):
        brut = c.http(WIKIDATA + "?" + urllib.parse.urlencode({"action": "wbgetentities", "ids": "|".join(qids[i:i + 50]),
                      "props": "sitelinks", "sitefilter": "frwiki|enwiki", "format": "json"}), delai=10)
        for q, e in ((json.loads(brut) if brut else {}).get("entities") or {}).items():
            sl = e.get("sitelinks") or {}
            for k, pr in (("frwiki", "fr.wikipedia"), ("enwiki", "en.wikipedia")):
                if (sl.get(k) or {}).get("title"):
                    res[q] = (pr, sl[k]["title"])
                    break
        time.sleep(0.2)
    return res


def vues(projet, titre, fin):
    t = urllib.parse.quote(titre.replace(" ", "_"), safe="")
    brut = c.http(API.format(p=projet, t=t, fin=fin.replace("-", "") + "01"), essais=2, delai=5, timeout=60)
    if brut is None:
        return None
    serie = [0] * (mois_index(fin) + 1)
    for it in json.loads(brut).get("items") or []:
        k = mois_index(f'{it["timestamp"][:4]}-{it["timestamp"][4:6]}')
        if 0 <= k < len(serie):
            serie[k] = int(it.get("views") or 0)
    return serie


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--dossier", required=True)
    p.add_argument("--demo", action="store_true")
    p.add_argument("--villes", type=int, default=15000, help="nombre de villes relevées par passage")
    p.add_argument("--fils", type=int, default=8)
    a = p.parse_args()
    base = os.path.join(a.dossier, "popularite")
    os.makedirs(base, exist_ok=True)
    chemin = os.path.join(base, "vues.json.gz")
    doc = {"debut": DEBUT, "source": "Wikimedia pageviews (CC0), lectures humaines de l'article Wikipédia", "villes": {}}
    if os.path.exists(chemin):
        with gzip.open(chemin, "rt", encoding="utf-8") as f:
            doc = json.load(f)
    vil = doc["villes"]
    fin = dernier_mois_complet()
    n_fin = mois_index(fin) + 1
    villes = sorted(c.villes(), key=lambda v: -v["population"])
    if a.demo:
        for v in villes[:60]:
            vil[str(v["id"])] = ["fr.wikipedia", v["nom"], [random.randint(1000, 90000) for _ in range(n_fin)]]
        faits, echecs = 60, 0
    else:
        table = c.lire("encyclo/_qid.json", {}) or {}
        a_faire = [v for v in villes if table.get(str(v["id"])) and str(v["id"]) not in vil]
        a_faire += [v for v in villes if str(v["id"]) in vil and len(vil[str(v["id"])][2]) < n_fin]
        a_faire = a_faire[:a.villes]
        print(f"Popularité : {len(a_faire)} villes à relever (mois complet le plus récent : {fin}).")
        tt = titres(sorted({table[str(v["id"])] for v in a_faire if str(v["id"]) not in vil}))
        travail = []
        for v in a_faire:
            g = str(v["id"])
            if g in vil:
                travail.append((g, vil[g][0], vil[g][1]))
            elif table[g] in tt:
                travail.append((g,) + tt[table[g]])
        faits = echecs = 0

        def un(x):
            return x, vues(x[1], x[2], fin)

        with ThreadPoolExecutor(a.fils) as ex:
            for (g, pr, ti), serie in ex.map(un, travail):
                if serie is None:
                    echecs += 1
                    continue
                anc = (vil.get(g) or [None, None, []])[2]
                serie[:len(anc)] = [max(x, y) for x, y in zip(anc, serie)]  # jamais effacer un mois déjà relevé
                vil[g] = [pr, ti, serie]
                faits += 1
    if not vil:
        c.journal("popularite", "echec", raison="aucune ville relevée (table encyclo/_qid.json absente ou Wikimedia injoignable)")
        raise SystemExit("Popularité : rien à enregistrer.")
    doc["maj"], doc["fin"] = c.horodatage(), fin
    with open(chemin + ".tmp", "wb") as f:
        f.write(gzip.compress(json.dumps(doc, ensure_ascii=False, separators=(",", ":")).encode(), 9, mtime=0))
    os.replace(chemin + ".tmp", chemin)
    mois = sum(len(x[2]) for x in vil.values())
    with open(os.path.join(base, "compte.json"), "w", encoding="utf-8") as f:
        json.dump({"villes": len(vil), "mois": mois, "fin": fin, "maj": doc["maj"]}, f)
    c.journal("popularite", "ok" if faits or not echecs else "echec", villes=len(vil), releves=faits, echecs=echecs,
              informations=mois, mode="démo" if a.demo else "réel")
    print(f"Popularité : {faits} villes relevées, {echecs} échecs, {len(vil)} villes gardées.")


if __name__ == "__main__":
    main()
