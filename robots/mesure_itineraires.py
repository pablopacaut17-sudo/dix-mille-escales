#!/usr/bin/env python3
"""
Mesure des itinéraires complets sur les fichiers PUBLIÉS (29/12/2026, journée « Dix Mille Escales », séance 1).

Lit les lieux.json.gz des villes tels qu'ils sont servis au navigateur (branches espace2 et espace3, clonées par
diagnostic.yml) et compte, avec les mêmes règles que build.py (compteur « itineraires ») :
  - un jour : au moins 4 lieux « À voir » situés et une adresse pour déjeuner (itinéraire d'une journée de static/visite.js) ;
  - deux jours : au moins 8 lieux « À voir » ;
  - avec incontournable : au moins un lieu connu (≥ 5 Wikipédia ou patrimoine mondial) dans « À voir » ou « alentours ».

  python3 robots/mesure_itineraires.py <dossier espace2> <dossier espace3> [...]
"""
import gzip, json, os, sys
from collections import Counter


def mesurer(L):
    voir = sum(1 for f in L if f.get("rubrique") == "voir" and isinstance(f.get("lat"), (int, float)))
    manger = any(f.get("rubrique") == "manger" and isinstance(f.get("lat"), (int, float)) for f in L)
    connu = any(f.get("rubrique") in ("voir", "alentours") and ((f.get("n") or 0) >= 5 or f.get("patrimoine_mondial")) for f in L)
    return voir >= 4 and manger, voir >= 8 and manger, connu


def main():
    niveaux = {}
    try:
        niveaux = {v["slug"]: v.get("niveau", "autre") for v in json.load(open(os.path.join(os.path.dirname(__file__), "..", "data", "villes.json")))}
    except Exception:
        pass
    total, c = Counter(), Counter()
    vus = set()
    for racine in sys.argv[1:]:
        d = os.path.join(racine, "villes")
        if not os.path.isdir(d):
            print(f"{racine} : pas de dossier villes/"); continue
        for slug in os.listdir(d):
            f = os.path.join(d, slug, "lieux.json.gz")
            if slug in vus or not os.path.exists(f):
                continue
            vus.add(slug)
            try:
                x = json.load(gzip.open(f))
            except Exception:
                continue
            L = x.get("lieux", []) if isinstance(x, dict) else x
            n = niveaux.get(slug, "autre")
            un, deux, connu = mesurer(L)
            for k in ("tout", n):
                total[k] += 1
                c[k, "un_jour"] += un
                c[k, "deux_jours"] += deux
                c[k, "connu"] += connu
    nb_villes = len(niveaux) or total["tout"]
    print(f"Itinéraires (fichiers publiés) : {len(vus)} villes avec un fichier de lieux sur {nb_villes}")
    for k in ("tout", "phare", "intermediaire", "autre"):
        if total[k]:
            print(f"  {k} : {total[k]} villes · itinéraire d'un jour complet {c[k, 'un_jour']} ({100 * c[k, 'un_jour'] / total[k]:.1f} %)"
                  f" · deux jours {c[k, 'deux_jours']} · avec incontournable {c[k, 'connu']} ({100 * c[k, 'connu'] / total[k]:.1f} %)")


if __name__ == "__main__":
    main()
