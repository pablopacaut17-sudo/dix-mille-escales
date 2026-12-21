#!/usr/bin/env python3
"""
Prépare le dossier des données des robots (variable DME_DONNEES, par défaut ./donnees).

Les données collectées ne sont plus rangées dans l'historique du dépôt principal (il grossirait de plusieurs Go) :
chaque groupe de robots enregistre les siennes dans une branche « donnees-… » qui ne garde que la dernière version.
Ce script réunit toutes ces branches dans un seul dossier, pour que les robots et le générateur du site les lisent.
Au tout premier passage, il reprend les anciennes données rangées dans data/.

  python3 robots/preparer.py                 # réunir les données
  python3 robots/preparer.py --nettoyer-main # en plus, retirer de data/ les anciennes données déjà migrées
"""
import argparse, os, shutil, subprocess, sys, time

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEST = os.environ.get("DME_DONNEES") or os.path.join(RACINE, "donnees")
ANCIENNES = ("lieux", "meteo", "feries", "encyclo", "climat", "redaction", "change.json", "securite.json",
             "formalites.json", "cout.json", "journal.json")


def url_depot():
    jeton, depot = os.environ.get("GITHUB_TOKEN"), os.environ.get("GITHUB_REPOSITORY")
    if jeton and depot:
        return f"https://x-access-token:{jeton}@github.com/{depot}.git"
    r = subprocess.run(["git", "-C", RACINE, "remote", "get-url", "origin"], capture_output=True, text=True)
    return r.stdout.strip()


def branches(url):
    # 21/12/2026 : plusieurs essais ; sans la liste des branches, aucun robot ne doit tourner (voir main)
    for essai in range(5):
        r = subprocess.run(["git", "ls-remote", "--heads", url, "donnees-*"], capture_output=True, text=True)
        if r.returncode == 0 and "refs/heads/" in r.stdout:
            return [l.split("refs/heads/")[1] for l in r.stdout.splitlines() if "refs/heads/" in l]
        time.sleep(20 * (essai + 1))
    return None


def fusionner(src, dst):
    for racine, dossiers, fichiers in os.walk(src):
        dossiers[:] = [d for d in dossiers if d != ".git"]
        cible = os.path.join(dst, os.path.relpath(racine, src))
        os.makedirs(cible, exist_ok=True)
        for f in fichiers:
            shutil.copy2(os.path.join(racine, f), os.path.join(cible, f))


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--nettoyer-main", action="store_true")
    a = p.parse_args()
    os.makedirs(DEST, exist_ok=True)
    url = url_depot()
    liste = branches(url)
    if liste is None:
        print("ERREUR : impossible de lister les branches de données (GitHub injoignable ?). Arrêt : les robots ne doivent pas "
              "tourner sur un dossier vide, leur enregistrement remplacerait les données.", file=sys.stderr)
        return 1
    tmp = os.path.join(RACINE, ".tmp-donnees")
    manquantes = []
    for b in liste:
        d = os.path.join(tmp, b)
        # 21/12/2026 : le 18/12 à 20 h, une panne réseau de GitHub a fait échouer la copie de donnees-redaction ; le robot
        # Rédaction a cru 7 946 villes sans texte, les a réécrites (crédits API épuisés) et l'enregistrement a remplacé la
        # branche (16 702 textes perdus, rétablis depuis les archives le 21/12). Désormais : 4 essais, puis arrêt en erreur.
        for essai in range(4):
            shutil.rmtree(d, ignore_errors=True)
            r = subprocess.run(["git", "clone", "--quiet", "--depth", "1", "--single-branch", "--branch", b, url, d])
            if r.returncode == 0:
                break
            time.sleep(20 * (essai + 1))
        if r.returncode == 0:
            fusionner(d, DEST)
            print(f"Données de « {b} » récupérées.")
        else:
            manquantes.append(b)
    shutil.rmtree(tmp, ignore_errors=True)
    if manquantes:
        print("ERREUR : branches de données non récupérées : " + ", ".join(manquantes) + ". Arrêt (aucun robot ne tourne sur "
              "des données incomplètes ; le passage suivant réessaiera).", file=sys.stderr)
        return 1
    data = os.path.join(RACINE, "data")
    # Fichiers déjà présents dans les branches (ils l'emportent sur les anciennes données de data/)
    dans_branches = set()
    for racine, _, fichiers in os.walk(DEST):
        for f in fichiers:
            dans_branches.add(os.path.relpath(os.path.join(racine, f), DEST))
    anciens = []
    for x in ANCIENNES:
        s = os.path.join(data, x)
        if os.path.isdir(s):
            for racine, _, fichiers in os.walk(s):
                for f in fichiers:
                    anciens.append(os.path.relpath(os.path.join(racine, f), data))
        elif os.path.isfile(s):
            anciens.append(x)
    repris = 0
    for rel in anciens:  # reprise des anciennes données, sans écraser les plus récentes
        if rel not in dans_branches:
            os.makedirs(os.path.dirname(os.path.join(DEST, rel)) or DEST, exist_ok=True)
            shutil.copy2(os.path.join(data, rel), os.path.join(DEST, rel))
            repris += 1
    if repris:
        print(f"{repris} anciens fichiers de data/ repris.")
    if a.nettoyer_main:
        # On ne retire de data/ que les fichiers déjà enregistrés dans une branche « donnees-… »
        a_retirer = [rel for rel in anciens if rel in dans_branches]
        for rel in a_retirer:
            subprocess.run(["git", "-C", RACINE, "rm", "--quiet", "--cached", os.path.join("data", rel)])
            os.remove(os.path.join(data, rel))
        if a_retirer:
            print(f"{len(a_retirer)} anciens fichiers retirés du dépôt principal (ils sont dans les branches donnees-…).")
    print(f"Dossier des données prêt : {DEST}")


if __name__ == "__main__":
    sys.exit(main())
