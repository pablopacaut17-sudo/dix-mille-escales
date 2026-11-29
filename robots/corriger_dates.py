#!/usr/bin/env python3
"""
Correction des dates des histoires (une seule fois par version).

L'ancienne lecture des dates de Wikidata transformait « 3180 av. J.-C. » en « 3180 » (Skara Brae, Caral,
Mycènes…). Le robot Histoires est corrigé, mais il ne revoit chaque lieu que tous les 180 jours : ce script
relit tout de suite, par paquets de 250, les dates de création, de début et d'ouverture de tous les lieux
qui en ont une, et remet le bon signe. Il note sa progression et s'arrête de lui-même une fois tout corrigé.

Version 2 (chasseur d'erreurs, 29/11/2026) : retire aussi les dates enregistrées avant la correction du robot Histoires
qui n'étaient connues qu'au siècle ou au millénaire près (Pétra « 800 » pour « VIIIᵉ siècle av. J.-C. »,
Parthénon « 500 av. J.-C. » au lieu de 447) : Wikidata les note avec une précision inférieure à 8 (décennie).

  python3 robots/corriger_dates.py --duree-max 40
"""
import argparse, json, re, time, urllib.parse
import commun as c

SPARQL = "https://query.wikidata.org/sparql"
PROPS = {"creation": "P571", "debut": "P580", "ouverture": "P1619"}
REQUETE = """SELECT ?i ?p ?d ?prec WHERE { VALUES ?i { %s }
  VALUES (?p ?st_ ?v_) { ("creation" p:P571 psv:P571) ("debut" p:P580 psv:P580) ("ouverture" p:P1619 psv:P1619) }
  ?i ?st_ ?st . ?st wikibase:rank ?rang . FILTER(?rang != wikibase:DeprecatedRank)
  ?st ?v_ ?val . ?val wikibase:timeValue ?d ; wikibase:timePrecision ?prec }"""
VERSION = 2


def appliquer(f, dates):
    """Corrige les dates d'un lieu. dates : {cle: [(annee, precision), …]} lues dans Wikidata. Renvoie (signes, retirees)."""
    signes = retirees = 0
    for k in PROPS:
        vals = dates.get(k)
        if k not in f or not vals or not isinstance(f[k], int):
            continue
        precises = [an for an, p in vals if p >= 8]
        if precises:
            juste = precises[0]
            if juste < 0 and f[k] == -juste:
                f[k] = juste
                signes += 1
            elif f[k] not in precises and any(abs(f[k]) == abs(an) for an, p in vals if p < 8):
                f[k] = juste  # la valeur au siècle près avait été prise à la place de l'année précise
                retirees += 1
        elif any(abs(f[k]) == abs(an) for an, _ in vals):
            del f[k]  # date au siècle ou au millénaire près, lue comme une année
            retirees += 1
    return signes, retirees
DEBUT = time.monotonic()


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--duree-max", type=int, default=40, help="minutes")
    a = p.parse_args()
    etat = c.lire("histoires/_dates.json", {}) or {}
    if etat.get("fini") and etat.get("version", 1) >= VERSION:
        print("Dates déjà corrigées.")
        return
    faits = set(etat.get("faits", []) if etat.get("version", 1) >= VERSION else [])
    seaux = {f"h{i:02d}": c.lire(f"histoires/h{i:02d}.json", {}) or {} for i in range(100)}
    a_voir = [(s, q) for s, d in seaux.items() for q, h in d.items()
              if isinstance(h, dict) and isinstance(h.get("f"), dict) and any(k in h["f"] for k in PROPS) and q not in faits]
    print(f"{len(a_voir)} lieux à relire.")
    corriges = retirees = ech = 0
    modifies = set()
    for i in range(0, len(a_voir), 250):
        if time.monotonic() - DEBUT > a.duree_max * 60:
            print("Durée maximale atteinte : la suite passera la prochaine fois.")
            break
        paquet = a_voir[i:i + 250]
        brut = c.http(SPARQL, donnees=urllib.parse.urlencode({"query": REQUETE % " ".join("wd:" + q for _, q in paquet), "format": "json"}).encode(),
                      delai=20, timeout=90)
        if not brut:
            ech += 1
            continue
        dates = {}
        for r in json.loads(brut)["results"]["bindings"]:
            m_ = re.match(r"(-?)(\d+)-", r["d"]["value"])  # en SPARQL, les années av. J.-C. commencent par « - »
            if m_:
                q, k = r["i"]["value"].rsplit("/", 1)[-1], r["p"]["value"]
                an = int(m_.group(2)) * (-1 if m_.group(1) else 1)
                dates.setdefault(q, {}).setdefault(k, []).append((an, int(r.get("prec", {}).get("value", 9))))
        for s, q in paquet:
            n1, n2 = appliquer(seaux[s][q]["f"], dates.get(q, {}))
            corriges += n1
            retirees += n2
            if n1 or n2:
                modifies.add(s)
            faits.add(q)
    for s in modifies:
        c.ecrire(f"histoires/{s}.json", seaux[s], compact=True)
    fini = len(faits) >= len(faits | {q for _, q in a_voir})
    c.ecrire("histoires/_dates.json", {"fini": fini, "version": VERSION, "faits": [] if fini else sorted(faits)}, compact=True)
    print(f"{corriges} dates remises avant Jésus-Christ ; {retirees} dates au siècle près retirées ; {len(faits)} lieux relus ; paquets en échec : {ech}.")
    c.journal("corriger_dates", "ok" if not ech else "partiel", corriges=corriges, retirees=retirees, relus=len(faits), fini=fini)


if __name__ == "__main__":
    main()
