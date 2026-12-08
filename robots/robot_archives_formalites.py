#!/usr/bin/env python3
"""
Robot Archives des formalités et du coût de la vie (08/12/2026, PRIORITÉ N°1 de Pablo : « des archives pour
absolument tout »). Les règles d'entrée (visa, durée de séjour) et l'indice du coût de la vie changent : chaque
changement est gardé avec sa date au lieu d'être écrasé par le relevé suivant.

Sources (déjà collectées, branche donnees-base, aucun appel réseau ici) :
  - formalites.json (robot_formalites.py, Passport Index Data, licence MIT, avec les corrections vérifiées à la main) :
    exigence pour les passeports français, belge, suisse et canadien vers chaque pays ;
  - cout_series.json (robot_cout.py, Banque mondiale, CC BY 4.0) : niveau des prix de chaque pays année par année depuis
    1990, comparé à la France la même année (à défaut, cout.json : dernier indice et son année).
Rangement (branche « archives ») :
  - formalites/historique.json = {DEST: [{"jour", "p": passeport, "v": exigence}, …]} ; une ligne n'est ajoutée que si
    l'exigence change (la première ligne = relevé initial du 08/12/2026) ;
  - cout/historique.json = {CC: {"AAAA": indice}} ; une année déjà connue n'est jamais effacée (une révision de la
    Banque mondiale remplace la valeur de la même année, l'ancienne est gardée dans "revisions").
Lecture sur le site : section « Formalités et sécurité » (« Archives des formalités ») et section « Budget » de chaque
fiche (build.py, static/fiche.js) ; compteur des archives.

  python3 robots/robot_archives_formalites.py --dossier <archives>
  python3 robots/robot_archives_formalites.py --dossier <archives> --demo
"""
import argparse, json, os
from datetime import date
import commun as c


def charger(chemin, defaut):
    try:
        return json.load(open(chemin, encoding="utf-8"))
    except (OSError, ValueError):
        return defaut


def ecrire(chemin, donnees):
    os.makedirs(os.path.dirname(chemin), exist_ok=True)
    tmp = chemin + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(donnees, f, ensure_ascii=False, separators=(",", ":"), sort_keys=True)
    os.replace(tmp, chemin)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--dossier", required=True)
    p.add_argument("--demo", action="store_true")
    a = p.parse_args()
    jour = date.today().isoformat()
    if a.demo:
        form = {"FR": {"JP": "90", "TH": "30", "US": "eta"}, "CA": {"JP": "90", "TH": "30", "US": "visa free"}}
        cout = {"JP": [{"indice": 0.74, "annee": "2015"}, {"indice": 0.71, "annee": "2025"}], "TH": {"indice": 0.42, "annee": "2025"}}
    else:
        form = (c.lire("formalites.json", {}) or {}).get("passeports") or {}
        cout = (c.lire("cout.json", {}) or {}).get("pays") or {}
        series = (c.lire("cout_series.json", {}) or {}).get("pays") or {}
        if series:  # séries année par année depuis 1990 (robot_cout.py, 08/12/2026) : elles priment sur le seul dernier relevé
            cout = {cc: [{"indice": x, "annee": an} for an, x in ans.items()] for cc, ans in series.items()}
    if not form and not cout:
        c.journal("archives_formalites", "echec", raison="formalites.json et cout.json absents")
        raise SystemExit("Archives des formalités : aucune donnée source, archives conservées.")

    # Formalités : une ligne par changement d'exigence (passeport, destination)
    ch_f = os.path.join(a.dossier, "formalites", "historique.json")
    hist = charger(ch_f, {})
    aj_f = 0
    for pp, dests in sorted(form.items()):
        for dest, val in sorted((dests or {}).items()):
            if not isinstance(val, str) or not val:
                continue
            l = hist.setdefault(dest, [])
            dernier = next((e for e in reversed(l) if e.get("p") == pp), None)
            if dernier and dernier.get("v") == val:
                continue
            l.append({"jour": jour, "p": pp, "v": val})
            aj_f += 1
    if form:
        ecrire(ch_f, hist)
    n_f = sum(len(l) for l in hist.values())
    changements = sum(1 for l in hist.values() for i, e in enumerate(l)
                      if any(x.get("p") == e["p"] for x in l[:i]))  # lignes qui ne sont pas un relevé initial

    # Coût de la vie : une valeur par pays et par année, jamais effacée
    ch_c = os.path.join(a.dossier, "cout", "historique.json")
    hc = charger(ch_c, {})
    aj_c = 0
    for cc, xs in sorted(cout.items()):
        for x in (xs if isinstance(xs, list) else [xs]):
            if not isinstance(x, dict) or not isinstance(x.get("indice"), (int, float)) or not str(x.get("annee") or "").isdigit():
                continue
            e = hc.setdefault(cc, {})
            an = str(x["annee"])
            if e.get(an) == x["indice"]:
                continue
            if an in e:  # révision de la Banque mondiale : l'ancienne valeur reste lisible
                e.setdefault("revisions", []).append([jour, an, e[an]])
            e[an] = x["indice"]
            aj_c += 1
    if cout:
        ecrire(ch_c, hc)
    n_c = sum(sum(1 for k in e if k.isdigit()) for e in hc.values())

    ecrire(os.path.join(a.dossier, "formalites", "compte.json"),
           {"lignes": n_f, "changements": changements, "destinations": len(hist), "cout_valeurs": n_c, "cout_pays": len(hc),
            "depuis": min((e["jour"] for l in hist.values() for e in l), default=jour), "maj": c.horodatage()})
    c.journal("archives_formalites", "ok", destinations=len(hist), lignes=n_f, changements=changements, ajoutes=aj_f,
              cout_pays=len(hc), cout_valeurs=n_c, cout_ajoutes=aj_c, informations=n_f * 3 + n_c * 2,
              mode="démo" if a.demo else "réel")
    print(f"Archives des formalités : {len(hist)} destinations, {n_f} lignes (+{aj_f}, dont {changements} changements) ; "
          f"coût de la vie : {len(hc)} pays, {n_c} valeurs (+{aj_c}).")


if __name__ == "__main__":
    main()
