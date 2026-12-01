#!/usr/bin/env python3
"""
Robot Noms : le nom français de chaque ville (« Pise » et non « Pisa », « Cologne » et non « Köln ») et le bon
élément Wikidata de chaque ville.

Source : Wikidata (CC0), par l'identifiant GeoNames de la ville (P1566), par paquets de 250 villes.
Quand plusieurs éléments Wikidata portent le même identifiant GeoNames (la commune, un quartier, une gare…),
le robot garde celui qui a le plus d'articles Wikipédia : c'est la ville elle-même. Le robot Encyclopédie s'en
sert pour corriger ses correspondances (Pisa était rattachée à un mauvais élément), et build.py pour afficher
le nom français. Le nom choisi à la main dans robot_villes.py (NOMS_FR) reste prioritaire.

Rythme : toutes les villes tous les 60 jours.

  python3 robots/robot_noms.py --duree-max 40
"""
import argparse, json, re, time, urllib.parse
from datetime import datetime
import commun as c

SPARQL = "https://query.wikidata.org/sparql"
FREQUENCE = 60
REQUETE = """SELECT ?gn ?item ?liens ?fr ?desc WHERE { VALUES ?gn { %s } ?item wdt:P1566 ?gn ; wikibase:sitelinks ?liens .
  OPTIONAL { ?item rdfs:label ?fr FILTER(LANG(?fr) = "fr") }
  OPTIONAL { ?item schema:description ?desc FILTER(LANG(?desc) = "fr") } }"""
# Version 2 (chasseur d'erreurs, 01/12/2026) : quand une place, un quartier ou une butte partage l'identifiant GeoNames
# d'un arrondissement, l'élément le plus cité n'est pas la ville (« Paris 09 Opéra » → « place de l'Opéra »,
# « Paris 18 » → « Montmartre », « Paris 20 » → « Ménilmontant ») : ces éléments passent après les autres, et toutes
# les villes sont relues une fois.
VERSION = 2
SECONDAIRE = re.compile(r"^(place|butte|rue|avenue|boulevard|square|gare|station|parc|jardin|pont|colline|"
                        r"cimetière|église|basilique|cathédrale|château|monument|musée|aéroport|port|lieu-dit|hameau|"
                        r"ancienne commune|ancien|ancienne)\b", re.I)
# Un arrondissement ou une commune passe devant un simple quartier (« Paris 20 » : 20e arrondissement, pas Ménilmontant)
ADMIN = re.compile(r"^(\d+\s*(e|er|ᵉ)\s+)?(arrondissement|commune|ville|municipalit|chef-lieu|capitale|cité)", re.I)
DEBUT = time.monotonic()


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--duree-max", type=int, default=40, help="minutes")
    a = p.parse_args()
    V = c.villes()
    noms = c.lire_gz_brut("noms.json.gz") or {}
    villes, suivi = noms.get("villes", {}), noms.get("suivi", {})
    t = c.maintenant()
    if noms.get("version") != VERSION:  # nouvelle règle de choix : tout relire une fois
        suivi = {}
    lot = [str(v["id"]) for v in sorted(V, key=lambda v: -v["population"])
           if not suivi.get(str(v["id"])) or (t - datetime.fromisoformat(suivi[str(v["id"])])).days >= FREQUENCE]
    print(f"{len(lot)} villes à relire.")
    lus = ech = changes = 0
    for i in range(0, len(lot), 250):
        if time.monotonic() - DEBUT > a.duree_max * 60:
            print("Durée maximale atteinte : la suite passera la prochaine fois.")
            break
        paquet = lot[i:i + 250]
        brut = c.http(SPARQL, donnees=urllib.parse.urlencode({"query": REQUETE % " ".join(f'"{g}"' for g in paquet), "format": "json"}).encode(),
                      delai=20, timeout=90)
        if not brut:
            ech += 1
            continue
        meilleur = {}
        for r in json.loads(brut)["results"]["bindings"]:
            g, q, n = r["gn"]["value"], r["item"]["value"].rsplit("/", 1)[-1], int(r["liens"]["value"])
            desc = r.get("desc", {}).get("value", "")
            rang = (0 if SECONDAIRE.match(desc) else 2 if ADMIN.match(desc) else 1, n)
            if g not in meilleur or rang > meilleur[g][1]:
                meilleur[g] = (q, rang, r.get("fr", {}).get("value", ""))
        h = c.horodatage()
        for g in paquet:
            if g in meilleur:
                q, _, fr = meilleur[g]
                nouveau = [q, fr]
                if villes.get(g) != nouveau:
                    changes += 1
                villes[g] = nouveau
            suivi[g] = h
        lus += len(paquet)
    if lus:
        c.ecrire_gz("noms.json.gz", {"date": c.horodatage(), "version": VERSION, "villes": villes, "suivi": suivi})
    V_id = {str(v["id"]): v for v in V}
    differents = sum(1 for g, (q, fr) in villes.items() if fr and g in V_id and fr != V_id[g]["nom"])
    print(f"{lus} villes relues, {changes} changements, {differents} villes dont le nom français diffère du nom actuel.")
    c.journal("noms", "ok" if not ech else ("partiel" if lus else "échec"), relues=lus, changements=changes,
              villes=len(villes), noms_francais_differents=differents, paquets_en_echec=ech)


if __name__ == "__main__":
    main()
