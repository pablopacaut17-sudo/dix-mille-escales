#!/usr/bin/env python3
"""
Robot « Retrait des thèmes recopiés dans les dépôts de réserve » (préparé le 01/01/2027, ne tourne pour de vrai qu'une fois
la copie vérifiée deux passages nocturnes de suite, et seulement si data/reserve-retrait.json dit « actif »).

Pourquoi : 9 thèmes lourds de la branche « archives » (datatourisme ; notoriete, incontournables ; encyclopedie, histoires,
guides ; redaction, photos, liens ≈ 256 Mo, ≈ 90 % de la croissance quotidienne des archives le 01/01/2027) sont recopiés
chaque nuit dans dix-mille-escales-donnees-3…6. Les effacer simplement du dernier état ne libère rien (l'historique git les
garde) ; et les dépôts de réserve viennent chercher les nouveaux fichiers ICI (recopier-archives.yml : cp -rn, index.json
recopié tel quel). Donc :
  - on garde, pour ces thèmes, index.json (complet, jamais réduit) et les fichiers des GARDER_JOURS derniers jours ;
  - on retire les fichiers plus anciens, seulement s'ils sont dans le dépôt de réserve avec la même empreinte git ;
  - on republie la branche archives en UN commit sans parent (même contenu pour tous les autres thèmes) : les anciennes
    versions deviennent inaccessibles et GitHub les efface à son prochain ménage (la taille du dépôt baisse alors).
Le site lit ces thèmes dans les dépôts de réserve d'abord (static/archives.js, RESERVE), avec repli ici ; l'archiveur
reconstruit ses empreintes en lisant aussi le dépôt de réserve si son cache est perdu (robot_archiveur.py).

  python3 robots/robot_retrait_reserve.py --demo     # essai sans réseau (dépôt git local)
  python3 robots/robot_retrait_reserve.py --essai    # calcule ce qui serait retiré, ne pousse rien
  python3 robots/robot_retrait_reserve.py            # pour de vrai (exige pret_a_retirer et data/reserve-retrait.json actif)
"""
import argparse, json, os, re, subprocess, sys, tempfile
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from robot_reserve import RESERVE, PROPRIO, SOURCE, arbre, journal_precedent  # noqa: E402

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DONNEES = os.environ.get("DME_DONNEES") or os.path.join(RACINE, "donnees")
GARDER_JOURS = 14
AGE_MAX_VERIF_H = 8


def git(*a, cwd=None, env=None, entree=None):
    r = subprocess.run(["git", *a], cwd=cwd, env=env, input=entree, capture_output=True, text=True)
    if r.returncode:
        raise RuntimeError(f"git {' '.join(a[:3])} : {r.stderr.strip()[:300]}")
    return r.stdout


def a_retirer(src, copies, aujourdhui, garder=GARDER_JOURS):
    """Chemins de la source à retirer : thèmes de réserve, hors index.json, datés d'avant la fenêtre, présents à l'identique."""
    limite = (aujourdhui - timedelta(days=garder)).isoformat()
    res, gardes = [], 0
    for chemin, emp in src.items():
        t = chemin.split("/", 1)[0]
        if t not in RESERVE or chemin.endswith("/index.json"):
            continue
        m = re.search(r"(\d{4}-\d{2}-\d{2})", chemin)
        if not m or m.group(1) >= limite:
            gardes += 1
            continue
        c = copies.get(RESERVE[t]) or {}
        if c.get(chemin) == emp:
            res.append(chemin)
        else:
            gardes += 1
    return sorted(res), gardes


def republier(dossier, retirer, message):
    """Nouveau commit sans parent = arbre actuel moins les chemins retirés (sans télécharger les fichiers)."""
    idx = os.path.join(tempfile.mkdtemp(), "index")
    env = dict(os.environ, GIT_INDEX_FILE=idx)
    git("read-tree", "HEAD", cwd=dossier, env=env)
    if retirer:
        git("update-index", "--force-remove", "-z", "--stdin", cwd=dossier, env=env, entree="\0".join(retirer) + "\0")
    arbre_id = git("write-tree", cwd=dossier, env=env).strip()
    return git("commit-tree", arbre_id, "-m", message, cwd=dossier).strip()


def demo():
    d = tempfile.mkdtemp()
    git("init", "-q", "-b", "archives", cwd=d)
    git("config", "user.name", "demo", cwd=d); git("config", "user.email", "demo@example.org", cwd=d)
    for p in ["meteo/2026/2026-11-01.json.gz", "datatourisme/index.json", "datatourisme/2026/12/2026-12-01.json.gz",
              "datatourisme/2026/12/2026-12-30.json.gz", "liens/2026/12/2026-12-02/03.json.gz", "liens/index.json"]:
        os.makedirs(os.path.join(d, os.path.dirname(p)), exist_ok=True)
        open(os.path.join(d, p), "w").write(p)
    git("add", "-A", cwd=d); git("commit", "-qm", "avant", cwd=d)
    ls = git("ls-tree", "-r", "HEAD", cwd=d)
    src = {l.split("\t")[1]: l.split()[2] for l in ls.splitlines()}
    copies = {3: {k: v for k, v in src.items() if k.startswith("datatourisme/")}, 6: {}}
    ret, gardes = a_retirer(src, copies, datetime(2027, 1, 3).date())
    assert ret == ["datatourisme/2026/12/2026-12-01.json.gz"], ret  # liens absent de la réserve : gardé
    nouveau = republier(d, ret, "essai")
    apres = git("ls-tree", "-r", "--name-only", nouveau, cwd=d).split()
    assert "datatourisme/2026/12/2026-12-01.json.gz" not in apres and "datatourisme/index.json" in apres
    assert "meteo/2026/2026-11-01.json.gz" in apres and "liens/2026/12/2026-12-02/03.json.gz" in apres
    assert git("log", "--format=%P", "-1", nouveau, cwd=d).strip() == ""  # sans parent
    print(f"Démo : OK (retirés {ret}, gardés {gardes})")
    return 0


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--demo", action="store_true")
    p.add_argument("--essai", action="store_true", help="ne pousse rien")
    p.add_argument("--garder-jours", type=int, default=GARDER_JOURS)
    a = p.parse_args()
    if a.demo:
        return demo()
    maintenant = datetime.now(timezone.utc)
    journal = {"date": maintenant.isoformat(timespec="seconds"), "essai": a.essai, "etat": "rien fait"}
    rsv = journal_precedent()
    try:
        actif = json.load(open(os.path.join(RACINE, "data", "reserve-retrait.json"), encoding="utf-8")).get("actif")
    except (OSError, ValueError):
        actif = False
    age = (maintenant - datetime.fromisoformat(rsv["date"])).total_seconds() / 3600 if rsv.get("date") else 1e9
    if not (rsv.get("pret_a_retirer") and rsv.get("identique") and age < AGE_MAX_VERIF_H):
        journal["etat"] = (f"attente : copie pas encore vérifiée deux nuits de suite ({rsv.get('jours_identiques_de_suite', 0)} / "
                           f"{rsv.get('jours_requis', 2)}, vérification il y a {age:.0f} h)")
        if not a.essai:
            return fin(journal)
    if not actif and not a.essai:
        journal["etat"] = "attente : data/reserve-retrait.json n'est pas « actif » (premier retrait fait par une séance)"
        return fin(journal)
    tmp = tempfile.mkdtemp()
    jeton, depot = os.environ.get("GITHUB_TOKEN"), os.environ.get("GITHUB_REPOSITORY") or f"{PROPRIO}/{SOURCE}"
    url = f"https://x-access-token:{jeton}@github.com/{depot}.git" if jeton else f"https://github.com/{depot}.git"
    dossier = os.path.join(tmp, "src")
    git("clone", "--quiet", "--depth", "1", "--filter=blob:none", "--no-checkout", "--single-branch", "--branch", "archives", url, dossier)
    ancien = git("rev-parse", "HEAD", cwd=dossier).strip()
    src = {l.split("\t")[1]: l.split()[2] for l in git("ls-tree", "-r", "HEAD", cwd=dossier).splitlines()}
    copies = {}
    for n in sorted(set(RESERVE.values())):
        copies[n], _ = arbre(f"{SOURCE}-donnees-{n}", os.path.join(tmp, f"d{n}"))
        if copies[n] is None:
            journal["etat"] = f"abandon : dépôt de réserve -{n} injoignable"
            return fin(journal)
    ret, gardes = a_retirer(src, copies, maintenant.date(), a.garder_jours)
    par_theme = {}
    for c in ret:
        par_theme[c.split("/", 1)[0]] = par_theme.get(c.split("/", 1)[0], 0) + 1
    journal.update({"fichiers_avant": len(src), "retires": len(ret), "gardes_recents_ou_absents": gardes, "par_theme": par_theme,
                    "ancien_commit": ancien})
    print(json.dumps(journal, ensure_ascii=False, indent=1))
    if a.essai or not ret:
        journal["etat"] = "essai (rien poussé)" if a.essai else "rien à retirer"
        return fin(journal)
    nouveau = republier(dossier, ret, f"Archives : {len(ret)} fichiers anciens des thèmes recopiés dans les dépôts de réserve "
                                      f"retirés le {maintenant:%Y-%m-%d} (un seul commit, sans l'historique : place libérée)")
    git("push", "--quiet", f"--force-with-lease=archives:{ancien}", "origin", f"{nouveau}:refs/heads/archives", cwd=dossier)
    journal.update({"etat": "fait", "nouveau_commit": nouveau})
    return fin(journal)


def fin(journal):
    print(journal["etat"])
    os.makedirs(os.path.join(DONNEES, "journal"), exist_ok=True)
    with open(os.path.join(DONNEES, "journal", "retrait_reserve.json"), "w", encoding="utf-8") as f:
        json.dump(journal, f, ensure_ascii=False, indent=1)
    return 0


if __name__ == "__main__":
    sys.exit(main())
