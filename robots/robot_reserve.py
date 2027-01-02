#!/usr/bin/env python3
"""
Robot « Vérification des dépôts de réserve » (01/01/2027).

Les dépôts publics dix-mille-escales-donnees-3 à -6 (installés le 01/01/2027 depuis la conversation avec Pablo) recopient
chaque nuit (4 h 23 UTC, .github/workflows/recopier-archives.yml de chacun) 9 thèmes lourds de la branche « archives » de
ce dépôt. Avant de retirer ces thèmes d'ici (jamais avant), la copie doit être vérifiée identique deux passages nocturnes
de suite : même liste de fichiers et même index.json pour chaque thème. Ce robot fait cette vérification chaque matin,
sans jeton (dépôts publics), sans télécharger les fichiers (arbres git seuls), et tient journal/reserve.json
(branche donnees-reserve) : état par thème, historique par jour, nombre de jours identiques de suite, « pret_a_retirer ».
Le rapport du matin le lit (robot_surveillance.py).

  python3 robots/robot_reserve.py            # vérification réelle (réseau)
  python3 robots/robot_reserve.py --demo     # essai sans réseau
"""
import argparse, json, os, subprocess, sys, tempfile
from datetime import datetime, timezone

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DONNEES = os.environ.get("DME_DONNEES") or os.path.join(RACINE, "donnees")
PROPRIO = "pablopacaut17-sudo"
SOURCE = "dix-mille-escales"
# même répartition que static/archives.js (RESERVE) et outils/reserve/recopier-archives.yml
RESERVE = {"datatourisme": 3, "notoriete": 4, "incontournables": 4, "encyclopedie": 5, "histoires": 5, "guides": 5,
           "redaction": 6, "photos": 6, "liens": 6}
HEURE_COPIE = 4 * 60 + 23  # la copie nocturne part à 4 h 23 UTC
# Un contrôle ne compte comme « passage nocturne » qu'entre 4 h 43 et 11 h 30 UTC : avant, la copie n'a pas eu lieu ; après
# 11 h 41, l'archiveur ajoute les données du jour (pas encore recopiées) ; une copie lancée à la main dans la journée (premier
# passage du 01/01/2027 à 13 h 15 UTC) ne compte pas non plus.
FENETRE = (HEURE_COPIE + 20, 11 * 60 + 30)
JOURS_REQUIS = 2


def arbre(depot, dossier):
    """{chemin: empreinte git} de la branche archives d'un dépôt public, sans télécharger les fichiers ; None si injoignable."""
    url = f"https://github.com/{PROPRIO}/{depot}.git"
    for _ in range(3):
        subprocess.run(["rm", "-rf", dossier])
        r = subprocess.run(["git", "clone", "--quiet", "--depth", "1", "--filter=blob:none", "--no-checkout", "--single-branch",
                            "--branch", "archives", url, dossier], capture_output=True, text=True)
        if r.returncode == 0:
            break
    else:
        print(f"{depot} : injoignable ({r.stderr.strip()[:200]})", file=sys.stderr)
        return None, None
    ls = subprocess.run(["git", "-C", dossier, "ls-tree", "-r", "HEAD"], capture_output=True, text=True).stdout
    res = {}
    for ligne in ls.splitlines():
        meta, _, chemin = ligne.partition("\t")
        res[chemin] = meta.split()[2]
    date = subprocess.run(["git", "-C", dossier, "log", "-1", "--format=%cI"], capture_output=True, text=True).stdout.strip()
    return res, date


def comparer(src, copies):
    """src : arbre de la source ; copies : {n: arbre du dépôt -n ou None}. Renvoie l'état par thème."""
    themes = {}
    for t, n in RESERVE.items():
        a = {k: v for k, v in src.items() if k.startswith(t + "/")}
        c = copies.get(n)
        if c is None:
            themes[t] = {"depot": n, "source": len(a), "copie": None, "manque": None, "index_identique": False, "identique": False}
            continue
        b = {k: v for k, v in c.items() if k.startswith(t + "/")}
        manque = sorted(set(a) - set(b))
        differents = sorted(k for k in set(a) & set(b) if a[k] != b[k] and not k.endswith("/index.json"))
        idx = a.get(t + "/index.json") is not None and a.get(t + "/index.json") == b.get(t + "/index.json")
        themes[t] = {"depot": n, "source": len(a), "copie": len(b), "manque": len(manque), "exemples_manquants": manque[:5],
                     "differents": len(differents), "index_identique": idx,
                     "identique": not manque and not differents and idx and len(a) > 0}
    return themes


def suite_identique(historique):
    """Nombre de jours consécutifs (en remontant depuis le dernier) où la copie était identique après la copie nocturne."""
    n, jour_prec = 0, None
    for h in sorted(historique, key=lambda x: x["jour"], reverse=True):
        if not h.get("apres_copie"):
            continue
        if not h.get("identique"):
            break
        if jour_prec is not None:
            ecart = (datetime.fromisoformat(jour_prec) - datetime.fromisoformat(h["jour"])).days
            if ecart != 1:
                break
        n, jour_prec = n + 1, h["jour"]
    return n


def journal_precedent():
    chemin = os.path.join(DONNEES, "journal", "reserve.json")
    try:
        return json.load(open(chemin, encoding="utf-8"))
    except (OSError, ValueError):
        pass
    try:
        r = subprocess.run(["curl", "-sfL", "--retry", "3",
                            f"https://raw.githubusercontent.com/{PROPRIO}/{SOURCE}/donnees-reserve/journal/reserve.json"],
                           capture_output=True, text=True, timeout=120)
        return json.loads(r.stdout) if r.returncode == 0 else {}
    except Exception:
        return {}


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--demo", action="store_true")
    a = p.parse_args()
    maintenant = datetime.now(timezone.utc)
    if a.demo:
        src = {f"{t}/index.json": f"i{t}" for t in RESERVE}
        src.update({f"{t}/2027/01/2027-01-0{j}.json.gz": f"{t}{j}" for t in RESERVE for j in (1, 2)})
        copies = {n: dict(src) for n in (3, 4, 5, 6)}
        del copies[6]["liens/2027/01/2027-01-02.json.gz"]
        dates = {n: "2027-01-02T04:30:00+00:00" for n in copies}
        prec = {"historique": [{"jour": "2027-01-01", "identique": True, "apres_copie": True}]}
    else:
        tmp = tempfile.mkdtemp()
        src, _ = arbre(SOURCE, os.path.join(tmp, "src"))
        if src is None:
            print("Branche archives de dix-mille-escales injoignable.", file=sys.stderr)
            return 1
        copies, dates = {}, {}
        for n in sorted(set(RESERVE.values())):
            copies[n], dates[n] = arbre(f"{SOURCE}-donnees-{n}", os.path.join(tmp, f"d{n}"))
        prec = journal_precedent()
    themes = comparer(src, copies)
    identique = all(t["identique"] for t in themes.values())
    jour = maintenant.date().isoformat()
    # 02/01/2027 : les dépôts de réserve recopient aussi toutes les 6 h (GitHub a sauté le passage de 4 h 23 UTC du 02/01) ;
    # une copie vérifiée identique arbre par arbre compte pour le jour, quelle que soit l'heure du contrôle (la source
    # change deux fois par jour avec l'archiveur : deux jours identiques de suite prouvent deux recopies réussies).
    apres = identique or FENETRE[0] <= maintenant.hour * 60 + maintenant.minute <= FENETRE[1]
    hist = [h for h in (prec.get("historique") or []) if h.get("jour") != jour]
    hist.append({"jour": jour, "heure": maintenant.strftime("%H:%M"), "identique": identique, "apres_copie": apres,
                 "themes_identiques": sum(t["identique"] for t in themes.values()), "themes": len(themes),
                 "copies": {str(n): d for n, d in dates.items()}})
    hist = sorted(hist, key=lambda h: h["jour"])[-60:]
    suite = suite_identique(hist)
    j = {"date": maintenant.isoformat(timespec="seconds"), "identique": identique, "themes": themes,
         "jours_identiques_de_suite": suite, "jours_requis": JOURS_REQUIS, "pret_a_retirer": suite >= JOURS_REQUIS,
         "copies": {str(n): d for n, d in dates.items()}, "historique": hist,
         "note": "Copie des 9 thèmes lourds dans dix-mille-escales-donnees-3…6 (branche archives). Retrait de la branche archives "
                 "d'ici seulement quand pret_a_retirer est vrai (deux passages nocturnes identiques de suite)."}
    if a.demo:
        print(json.dumps(j, ensure_ascii=False, indent=1)[:1500])
        assert not themes["liens"]["identique"] and themes["datatourisme"]["identique"] and suite == 0
        copies[6]["liens/2027/01/2027-01-02.json.gz"] = src["liens/2027/01/2027-01-02.json.gz"]
        assert all(t["identique"] for t in comparer(src, copies).values())
        h2 = [{"jour": "2027-01-01", "identique": True, "apres_copie": True}, {"jour": "2027-01-02", "identique": True, "apres_copie": True}]
        assert suite_identique(h2) == 2
        assert suite_identique(h2 + [{"jour": "2027-01-03", "identique": True, "apres_copie": False}]) == 2
        assert suite_identique([{"jour": "2027-01-01", "identique": True, "apres_copie": True}, {"jour": "2027-01-03", "identique": True, "apres_copie": True}]) == 1
        print("Démo : OK")
        return 0
    os.makedirs(os.path.join(DONNEES, "journal"), exist_ok=True)
    with open(os.path.join(DONNEES, "journal", "reserve.json"), "w", encoding="utf-8") as f:
        json.dump(j, f, ensure_ascii=False, indent=1)
    for t, e in themes.items():
        print(f"{t} (-{e['depot']}) : source {e['source']}, copie {e['copie']}, manque {e['manque']}, index {'=' if e['index_identique'] else '≠'}")
    print(f"Identique : {identique} ; jours identiques de suite : {suite} / {JOURS_REQUIS} ; prêt à retirer : {suite >= JOURS_REQUIS}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
