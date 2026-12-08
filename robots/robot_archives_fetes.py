#!/usr/bin/env python3
"""
Robot Archives des fêtes et festivals (08/12/2026, PRIORITÉ N°1 de Pablo, point 7 : « jours fériés et fêtes : garder
les années passées et à venir »). Le robot Fêtes ne garde que la liste actuelle des festivals de chaque ville et la
remplace tous les 60 jours. Ce robot garde l'historique :
  1. sans réseau : chaque festival relevé est noté avec la date où il a été vu pour la première et la dernière fois
     (un festival qui disparaît de la liste reste dans les archives) ;
  2. Wikidata (CC0) : les éditions passées de chaque festival (élément « édition » rattaché à la série par P179 ;
     sonde du 08/12/2026 sur GitHub : P361 « fait partie de » ramenait les épreuves et cérémonies, il n'est plus lu), avec leurs dates (P580/P582 ou P585), leur numéro (P1545) et leur fréquentation (P1110) quand elles sont
     connues. Une édition déjà archivée n'est jamais supprimée ; les festivals sont relus par tranches, chaque passage
     reprend où le précédent s'est arrêté.

Rangement (branche « archives ») : fetes/vus.json = {qid: [nom, id GeoNames, premier vu, dernier vu]} ;
fetes/editions.json.gz = {qid: [[année, début, fin, nom de l'édition, fréquentation, numéro], …]} ;
fetes/etat.json, fetes/compte.json.
Lecture : « Éditions passées » sous chaque festival de la fiche (build.py) et « festival X en 2019 » dans la boîte
à questions ; tableau des archives de la page État des robots.

  python3 robots/robot_archives_fetes.py --dossier <archives> [--festivals 8000]
  python3 robots/robot_archives_fetes.py --dossier <archives> --demo
"""
import argparse, glob, gzip, json, os, time, urllib.parse
from datetime import date
import commun as c

SPARQL = "https://query.wikidata.org/sparql"
PAQUET = 120
REQUETE = """SELECT ?f ?e ?eLabel ?debut ?fin ?date ?num ?vis WHERE {
  VALUES ?f { %s }
  ?e p:P179 ?st . ?st ps:P179 ?f . OPTIONAL { ?st pq:P1545 ?num }
  OPTIONAL { ?e wdt:P580 ?debut } OPTIONAL { ?e wdt:P582 ?fin } OPTIONAL { ?e wdt:P585 ?date }
  OPTIONAL { ?e wdt:P1110 ?vis }
  FILTER(BOUND(?debut) || BOUND(?date))
  SERVICE wikibase:label { bd:serviceParam wikibase:language "fr,en,[AUTO_LANGUAGE]". }
}"""


def lire(chemin, defaut):
    try:
        if chemin.endswith(".gz"):
            with gzip.open(chemin, "rt", encoding="utf-8") as f:
                return json.load(f)
        return json.load(open(chemin, encoding="utf-8"))
    except (OSError, ValueError):
        return defaut


def ecrire(chemin, doc):
    if chemin.endswith(".gz"):
        with open(chemin + ".tmp", "wb") as f:
            f.write(gzip.compress(json.dumps(doc, ensure_ascii=False, separators=(",", ":")).encode(), 9, mtime=0))
    else:
        with open(chemin + ".tmp", "w", encoding="utf-8") as f:
            json.dump(doc, f, ensure_ascii=False, separators=(",", ":"))
    os.replace(chemin + ".tmp", chemin)


def sparql(qids):
    q = REQUETE % " ".join("wd:" + x for x in qids)
    brut = c.http(SPARQL, donnees=urllib.parse.urlencode({"query": q, "format": "json"}).encode(), essais=3, delai=20, timeout=90)
    try:
        return json.loads(brut)["results"]["bindings"] if brut else None
    except (ValueError, KeyError):
        return None


def jour(v):
    """Date Wikidata (« 2019-07-04T00:00:00Z ») → « 2019-07-04 » ; None si l'année seule est connue (01-01) ou illisible."""
    v = (v or "")[:10]
    if len(v) == 10 and v[:1] in "12" and v[4] == "-":
        return v
    return None


def edition(r):
    """Ligne d'archive [année, début, fin, nom, fréquentation, numéro] d'un résultat SPARQL, ou None."""
    d = jour(r.get("debut", {}).get("value")) or jour(r.get("date", {}).get("value"))
    if not d:
        return None
    an = int(d[:4])
    if not 1000 < an <= date.today().year + 2:
        return None
    fin = jour(r.get("fin", {}).get("value"))
    precis = not d.endswith("-01-01") or (fin and fin != d)
    nom = r.get("eLabel", {}).get("value", "")
    if nom.startswith("Q") and nom[1:].isdigit():
        nom = ""
    try:
        vis = round(float(r["vis"]["value"])) if r.get("vis") else None
    except ValueError:
        vis = None
    num = r.get("num", {}).get("value") if r.get("num") else None
    return [an, d if precis else None, fin if (precis and fin and fin >= d) else None, nom[:120], vis if vis and vis > 0 else None,
            num[:8] if num else None]


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--dossier", required=True)
    p.add_argument("--festivals", type=int, default=8000, help="festivals relus sur Wikidata par passage")
    p.add_argument("--demo", action="store_true")
    a = p.parse_args()
    base = os.path.join(a.dossier, "fetes")
    os.makedirs(base, exist_ok=True)
    aujourd_hui = date.today().isoformat()
    # 1. Festivals relevés par le robot Fêtes (sans réseau) : premier et dernier jour où ils ont été vus
    vus = lire(os.path.join(base, "vus.json"), {})
    nouveaux = 0
    villes = c.villes()
    if a.demo:
        villes = villes[:3]
    for v in villes:
        doc = c.lire(f"fetes/{v['id']}.json") if not a.demo else {"fetes": [{"nom": "Festival d’exemple", "qid": f"Q{v['id']}"}]}
        for x in (doc or {}).get("fetes") or []:
            q = x.get("qid") if isinstance(x, dict) else None
            if not q or not x.get("nom"):
                continue
            if q in vus:
                vus[q][0], vus[q][3] = x["nom"], aujourd_hui
            else:
                vus[q] = [x["nom"], v["id"], aujourd_hui, aujourd_hui]; nouveaux += 1
    ecrire(os.path.join(base, "vus.json"), dict(sorted(vus.items())))
    # 2. Éditions passées (Wikidata), par tranches
    ed_ = os.path.join(base, "editions.json.gz")
    editions = lire(ed_, {})
    etat_ = os.path.join(base, "etat.json")
    etat = lire(etat_, {})
    qids = sorted(vus)
    debut = int(etat.get("position") or 0) % max(1, len(qids))
    lot = (qids[debut:] + qids[:debut])[:min(a.festivals, len(qids))]
    lus, refus, ajouts = 0, 0, 0
    for i in range(0, len(lot), PAQUET):
        paquet = lot[i:i + PAQUET]
        if a.demo:
            rep = [{"f": {"value": "http://www.wikidata.org/entity/" + q}, "e": {"value": "http://www.wikidata.org/entity/Q9" + str(k)},
                    "eLabel": {"value": f"Édition {2020 + k}"}, "debut": {"value": f"{2020 + k}-07-0{k + 1}T00:00:00Z"},
                    "fin": {"value": f"{2020 + k}-07-1{k + 1}T00:00:00Z"}, "vis": {"value": str(1000 * (k + 1))}}
                   for q in paquet for k in range(3)]
        else:
            rep = sparql(paquet)
            if rep is None:
                refus += 1
                if refus >= 5:
                    print("Wikidata refuse 5 fois : arrêt propre, reprise au prochain passage."); break
                time.sleep(30); continue
            time.sleep(1)
        par_f = {}
        for r in rep:
            q = r.get("f", {}).get("value", "").rsplit("/", 1)[-1]
            e = r.get("e", {}).get("value", "").rsplit("/", 1)[-1]
            ligne = edition(r)
            if q in vus and ligne:
                # une ligne par édition (plusieurs fréquentations ou dates possibles : la première lue est gardée)
                par_f.setdefault(q, {}).setdefault(e, ligne)
        for q, eds in par_f.items():
            anc = editions.get(q) or []
            cles = {(x[0], x[3]) for x in anc}
            for ligne in eds.values():
                if (ligne[0], ligne[3]) not in cles:
                    anc.append(ligne); cles.add((ligne[0], ligne[3])); ajouts += 1
            editions[q] = sorted(anc, key=lambda x: (x[0], x[1] or ""))
        lus += len(paquet)
    ecrire(ed_, dict(sorted(editions.items())))
    etat.update({"position": (debut + lus) % max(1, len(qids)), "maj": c.horodatage(), "source": "Wikidata (CC0)"})
    ecrire(etat_, etat)
    n_ed = sum(len(x) for x in editions.values())
    compte = {"festivals": len(vus), "festivals_avec_editions": len(editions), "editions": n_ed}
    ecrire(os.path.join(base, "compte.json"), compte)
    c.journal("archives_fetes", "ok" if refus == 0 else "partiel", festivals=len(vus), nouveaux_festivals=nouveaux,
              festivals_relus=lus, festivals_avec_editions=len(editions), editions=n_ed, ajoutees=ajouts,
              informations=len(vus) * 3 + n_ed * 3, mode="démo" if a.demo else "réel")
    print(f"Archives des fêtes : {len(vus)} festivals suivis (+{nouveaux}), {lus} relus sur Wikidata, "
          f"{len(editions)} avec des éditions passées, {n_ed} éditions (+{ajouts}).")


if __name__ == "__main__":
    main()
