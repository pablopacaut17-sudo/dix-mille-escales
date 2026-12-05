#!/usr/bin/env python3
"""
Robot Archives des conseils aux voyageurs (05/12/2026, PRIORITÉ N°1 de Pablo, point 4) : chaque changement du niveau
de sécurité d'un pays est gardé avec sa date, au lieu d'être écrasé par le suivant.

Sources (déjà collectées par robot_securite.py et robot_conseils.py, branche donnees-base, aucun appel réseau ici) :
  - Département d'État américain (niveau 1 à 4, date de l'avis) : securite.json ;
  - Gouvernement du Canada, voyage.gc.ca (niveau 0 à 3, texte, date de mise à jour, nature du changement) : conseils/<CC>.json.
Rangement (branche « archives ») : conseils/historique.json = {CC: [{"jour", "src": "us"|"ca", "niveau", "texte",
"maj"}, …]} ; une ligne n'est ajoutée que si le niveau ou le texte du niveau change (la première ligne = relevé initial).
Lecture sur le site : section « Sécurité » de chaque fiche (build.py, static/fiche.js).

  python3 robots/robot_archives_conseils.py --dossier <archives>
  python3 robots/robot_archives_conseils.py --dossier <archives> --demo
"""
import argparse, json, os
from datetime import date
import commun as c


def etats(demo):
    """{(CC, src): {"niveau", "texte", "maj"}} pour l'état du jour."""
    res = {}
    if demo:
        return {("TH", "us"): {"niveau": 1, "texte": "Exercise Normal Precautions", "maj": "Wed, 02 Dec 2026"},
                ("TH", "ca"): {"niveau": 1, "texte": "Faire preuve d'un degré élevé de prudence", "maj": "30 novembre 2026"}}
    for cc, x in ((c.lire("securite.json", {}) or {}).get("pays") or {}).items():
        if isinstance(x, dict) and isinstance(x.get("niveau"), int):
            res[(cc, "us")] = {"niveau": x["niveau"], "texte": (x.get("titre") or "").split(": ", 1)[-1], "maj": x.get("date", "")}
    dc = os.path.join(c.DATA, "conseils")
    for fn in sorted(os.listdir(dc)) if os.path.isdir(dc) else []:
        if fn.endswith(".json") and len(fn) == 7:
            x = c.lire(f"conseils/{fn}", {}) or {}
            if isinstance(x.get("niveau"), int):
                res[(fn[:2], "ca")] = {"niveau": x["niveau"], "texte": x.get("niveau_texte", ""), "maj": x.get("mise_a_jour", ""),
                                       **({"regional": True} if x.get("avertissement_regional") else {})}
    return res


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--dossier", required=True)
    p.add_argument("--demo", action="store_true")
    a = p.parse_args()
    jour = date.today().isoformat()
    chemin = os.path.join(a.dossier, "conseils", "historique.json")
    try:
        hist = json.load(open(chemin, encoding="utf-8"))
    except (OSError, ValueError):
        hist = {}
    actuel = etats(a.demo)
    if not actuel:
        c.journal("archives_conseils", "echec", raison="securite.json et conseils/ absents")
        raise SystemExit("Archives des conseils : aucune donnée source, archives conservées.")
    ajouts = 0
    for (cc, src), x in sorted(actuel.items()):
        l = hist.setdefault(cc, [])
        dernier = next((e for e in reversed(l) if e.get("src") == src), None)
        if dernier and dernier.get("niveau") == x["niveau"] and dernier.get("texte") == x["texte"] and bool(dernier.get("regional")) == bool(x.get("regional")):
            continue
        l.append({"jour": jour, "src": src, **x})
        ajouts += 1
    os.makedirs(os.path.dirname(chemin), exist_ok=True)
    with open(chemin, "w", encoding="utf-8") as f:
        json.dump(dict(sorted(hist.items())), f, ensure_ascii=False, separators=(",", ":"))
    n = sum(len(l) for l in hist.values())
    c.journal("archives_conseils", "ok", pays=len(hist), changements_archives=n, ajoutes=ajouts, informations=n * 4,
              mode="démo" if a.demo else "réel")
    print(f"Archives des conseils : {len(hist)} pays, {n} niveaux archivés (+{ajouts}).")


if __name__ == "__main__":
    main()
