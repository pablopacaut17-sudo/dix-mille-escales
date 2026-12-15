#!/usr/bin/env python3
"""
Outils partagés des robots de contrôle (demande de Pablo du 14/12/2026 : « le site doit vraiment être vérifié »).

  - échantillon tournant de villes (grandes, moyennes, petites, tous les continents), en privilégiant celles
    qui n'ont pas encore été contrôlées : fichier controles/couverture.json de la branche « controles » ;
  - rapport lisible daté (controles/<robot>/AAAA-MM-JJ_HHMM.md) + dernier.md + dernier.json, historique gardé
    dans la branche « controles » (les 200 derniers rapports de chaque robot) ;
  - problèmes graves dans controles/graves.json (lu par la veille de Cotes & Routes, par raw.githubusercontent.com) ;
  - issue GitHub « Robot de contrôle : <nom> » ouverte ou complétée s'il y a des problèmes, fermée quand tout va bien.

Aucun appel payant, aucun secret : seul le GITHUB_TOKEN fourni par GitHub Actions est utilisé (issues, envoi).
"""
import json, math, os, random, re, subprocess, sys, tempfile, time, unicodedata, urllib.request
from datetime import datetime, timezone

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE = os.environ.get("DME_SITE", "https://pablopacaut17-sudo.github.io/dix-mille-escales/")
DEPOT = os.environ.get("GITHUB_REPOSITORY", "pablopacaut17-sudo/dix-mille-escales")
BRANCHE = "controles"
RAW = f"https://raw.githubusercontent.com/{DEPOT}/{BRANCHE}/"
NOM_GIT, MAIL_GIT = "robot-dix-mille-escales", "robot-dix-mille-escales@users.noreply.github.com"
GARDER = 200  # rapports gardés par robot
CONTINENTS = {"EU": "Europe", "AF": "Afrique", "AS": "Asie", "NA": "Amérique du Nord", "SA": "Amérique du Sud", "OC": "Océanie", "AN": "Antarctique"}


def maintenant():
    return datetime.now(timezone.utc)


def norm(t):
    t = unicodedata.normalize("NFKD", str(t or "")).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", " ", t).strip()


def km(a, b, c, d):
    r = math.radians
    x = math.sin(r(c - a) / 2) ** 2 + math.cos(r(a)) * math.cos(r(c)) * math.sin(r(d - b) / 2) ** 2
    return 12742 * math.asin(min(1, math.sqrt(x)))


def lire_url(url, timeout=40, essais=2):
    for i in range(essais):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "robot-controle-dme"}), timeout=timeout) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return None
        except Exception:
            pass
        time.sleep(2)
    return None


def villes_et_pays():
    V = json.load(open(os.path.join(RACINE, "data", "villes.json"), encoding="utf-8"))
    P = json.load(open(os.path.join(RACINE, "data", "pays.json"), encoding="utf-8"))
    return V, P


def taille(v):
    p = v.get("population") or 0
    return "grande" if p >= 1_000_000 else "moyenne" if p >= 100_000 else "petite"


def couverture():
    b = lire_url(RAW + "controles/couverture.json")
    try:
        return json.loads(b) if b else {}
    except Exception:
        return {}


def echantillon(n, robot, graine=None, V=None, P=None):
    """n villes, réparties entre continents × tailles, en commençant par celles jamais (ou le moins récemment) vues par ce robot."""
    if V is None:
        V, P = villes_et_pays()
    vu = couverture().get(robot, {})
    rnd = random.Random(graine if graine is not None else int(time.time() // 3600))
    groupes = {}
    for v in V:
        cont = (P.get(v.get("pays"), {}) or {}).get("continent", "?")
        groupes.setdefault((cont, taille(v)), []).append(v)
    for g in groupes.values():  # jamais vues d'abord, puis les plus anciennes ; hasard à égalité
        rnd.shuffle(g)
        g.sort(key=lambda v: vu.get(v["slug"], ""))
    cles = sorted(groupes, key=lambda k: (k[1] != "grande", k[1] != "moyenne", k[0]))
    rnd.shuffle(cles)
    choisies, i = [], 0
    while len(choisies) < n and any(groupes.values()):
        k = cles[i % len(cles)]
        if groupes[k]:
            choisies.append(groupes[k].pop(0))
        i += 1
    return choisies


# ------------------------------------------------------------------ rapport
class Rapport:
    """Problèmes classés par gravité : « grave » (fiche qui ne s'ouvre pas, boîte à questions cassée, réponse fausse),
    « a_corriger » (erreur visible), « a_surveiller » (doute, à regarder)."""

    def __init__(self, robot, titre):
        self.robot, self.titre, self.debut = robot, titre, maintenant()
        self.problemes, self.verifie, self.notes, self.villes, self.corrige = [], {}, [], [], []

    def compter(self, quoi, n=1):
        self.verifie[quoi] = self.verifie.get(quoi, 0) + n

    def probleme(self, gravite, categorie, ou, detail):
        cle = (gravite, categorie, ou, detail[:160])
        if cle not in {(p["gravite"], p["categorie"], p["ou"], p["detail"][:160]) for p in self.problemes}:
            self.problemes.append({"gravite": gravite, "categorie": categorie, "ou": ou, "detail": detail[:400]})

    def graves(self):
        return [p for p in self.problemes if p["gravite"] == "grave"]

    def markdown(self):
        d = self.debut
        G = {"grave": "🔴 Graves", "a_corriger": "🟠 À corriger", "a_surveiller": "🟡 À surveiller"}
        L = [f"# {self.titre} — {d:%d/%m/%Y %H:%M} UTC", "",
             f"Durée : {(maintenant() - d).total_seconds() / 60:.0f} min. "
             + "Vérifié : " + ", ".join(f"{v} {k}" for k, v in self.verifie.items()) + ".", ""]
        if self.villes:
            L += ["Villes contrôlées : " + ", ".join(self.villes[:80]) + (" …" if len(self.villes) > 80 else ""), ""]
        if not self.problemes:
            L += ["✅ Aucun problème trouvé.", ""]
        for g, nom in G.items():
            ps = [p for p in self.problemes if p["gravite"] == g]
            if not ps:
                continue
            L += [f"## {nom} ({len(ps)})", ""]
            par = {}
            for p in ps:
                par.setdefault(p["categorie"], []).append(p)
            for cat, l in sorted(par.items(), key=lambda x: -len(x[1])):
                L.append(f"### {cat} ({len(l)})")
                L += [f"- **{p['ou']}** : {p['detail']}" for p in l[:40]]
                if len(l) > 40:
                    L.append(f"- … et {len(l) - 40} autres (voir dernier.json)")
                L.append("")
        if self.corrige:
            L += ["## Corrigé automatiquement", ""] + [f"- {x}" for x in self.corrige] + [""]
        if self.notes:
            L += ["## Notes", ""] + [f"- {x}" for x in self.notes] + [""]
        return "\n".join(L)

    def json(self):
        return {"robot": self.robot, "titre": self.titre, "date": self.debut.strftime("%Y-%m-%dT%H:%M:%SZ"),
                "verifie": self.verifie, "villes": self.villes, "problemes": self.problemes, "corrige": self.corrige,
                "totaux": {g: sum(p["gravite"] == g for p in self.problemes) for g in ("grave", "a_corriger", "a_surveiller")}}


def git(*args, cwd=None, ok=False):
    r = subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True)
    if r.returncode and not ok:
        print("git", *args[:2], ":", r.stderr.strip()[:300], file=sys.stderr)
    return r.returncode


def url_depot():
    jeton = os.environ.get("GITHUB_TOKEN")
    return f"https://x-access-token:{jeton}@github.com/{DEPOT}.git" if jeton else f"https://github.com/{DEPOT}.git"


def enregistrer(R, demo=False):
    """Écrit le rapport (et l'envoie dans la branche « controles » si on est sur GitHub Actions)."""
    md, js = R.markdown(), R.json()
    print(md)
    if demo or not os.environ.get("GITHUB_ACTIONS"):
        dossier = os.path.join(RACINE, "journal", "controles", R.robot)
        os.makedirs(dossier, exist_ok=True)
        open(os.path.join(dossier, "dernier.md"), "w", encoding="utf-8").write(md)
        json.dump(js, open(os.path.join(dossier, "dernier.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        print(f"\n(rapport local : {dossier})")
        return
    for essai in range(5):
        tmp = tempfile.mkdtemp()
        if git("clone", "-q", "--depth", "5", "--branch", BRANCHE, url_depot(), tmp, ok=True):
            git("init", "-q", "-b", BRANCHE, tmp)
            git("remote", "add", "origin", url_depot(), cwd=tmp)
        git("config", "user.name", NOM_GIT, cwd=tmp); git("config", "user.email", MAIL_GIT, cwd=tmp)
        d = os.path.join(tmp, "controles", R.robot)
        os.makedirs(d, exist_ok=True)
        open(os.path.join(d, f"{R.debut:%Y-%m-%d_%H%M}.md"), "w", encoding="utf-8").write(md)
        open(os.path.join(d, "dernier.md"), "w", encoding="utf-8").write(md)
        json.dump(js, open(os.path.join(d, "dernier.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        anciens = sorted(f for f in os.listdir(d) if re.match(r"\d{4}-\d\d-\d\d_\d{4}\.md$", f))
        for f in anciens[:-GARDER]:
            os.remove(os.path.join(d, f))
        # couverture : quelles villes ce robot a vues, et quand
        pc = os.path.join(tmp, "controles", "couverture.json")
        cv = json.load(open(pc, encoding="utf-8")) if os.path.exists(pc) else {}
        cr = cv.setdefault(R.robot, {})
        for s in R.villes:
            cr[s] = R.debut.strftime("%Y-%m-%d")
        json.dump(cv, open(pc, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
        # graves : un tableau par robot, lu par la veille de Cotes & Routes
        pg = os.path.join(tmp, "controles", "graves.json")
        g = json.load(open(pg, encoding="utf-8")) if os.path.exists(pg) else {}
        g.setdefault("robots", {})[R.robot] = {"date": js["date"], "graves": R.graves()[:30],
                                               "rapport": f"https://github.com/{DEPOT}/blob/{BRANCHE}/controles/{R.robot}/dernier.md"}
        g["date"] = js["date"]
        g["nb_graves"] = sum(len(x["graves"]) for x in g["robots"].values())
        json.dump(g, open(pg, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        sommaire(os.path.join(tmp, "controles"))
        git("add", "-A", cwd=tmp)
        t = js["totaux"]
        git("commit", "-qm", f"{R.titre} : {t['grave']} grave(s), {t['a_corriger']} à corriger, {t['a_surveiller']} à surveiller", cwd=tmp)
        if git("push", "-q", "origin", f"HEAD:{BRANCHE}", cwd=tmp, ok=True) == 0:
            print(f"Rapport enregistré : branche {BRANCHE}, controles/{R.robot}/dernier.md")
            return
        time.sleep(5 + 5 * essai)  # un autre robot a écrit entre-temps : on recommence sur sa version
    print("⚠️ Rapport non enregistré après 5 essais", file=sys.stderr)


def sommaire(dossier):
    L = ["# Contrôles automatiques de Dix Mille Escales", "",
         "Rapports des robots de contrôle (dernier passage de chacun). Historique : un fichier daté par passage dans chaque dossier.", "",
         "| Robot | Dernier passage | 🔴 Graves | 🟠 À corriger | 🟡 À surveiller | Rapport |", "|---|---|---|---|---|---|"]
    for r in sorted(os.listdir(dossier)):
        p = os.path.join(dossier, r, "dernier.json")
        if os.path.exists(p):
            j = json.load(open(p, encoding="utf-8"))
            t = j.get("totaux", {})
            L.append(f"| {j.get('titre', r)} | {j.get('date', '')[:16].replace('T', ' ')} | {t.get('grave', 0)} | {t.get('a_corriger', 0)} | {t.get('a_surveiller', 0)} | [dernier.md]({r}/dernier.md) |")
    open(os.path.join(dossier, "README.md"), "w", encoding="utf-8").write("\n".join(L) + "\n")


# ------------------------------------------------------------------ issue GitHub
def issue(R, seuil=("grave", "a_corriger")):
    jeton = os.environ.get("GITHUB_TOKEN")
    if not jeton or not os.environ.get("GITHUB_ACTIONS"):
        return
    titre = f"Robot de contrôle : {R.titre}"

    def api(methode, chemin, corps=None):
        r = urllib.request.Request(f"https://api.github.com/repos/{DEPOT}{chemin}", method=methode,
                                   data=json.dumps(corps).encode() if corps is not None else None,
                                   headers={"Authorization": f"Bearer {jeton}", "Accept": "application/vnd.github+json"})
        try:
            with urllib.request.urlopen(r, timeout=60) as x:
                return json.loads(x.read() or b"null")
        except Exception as e:
            print("API GitHub :", e, file=sys.stderr)
            return None
    ouvertes = [i for i in (api("GET", "/issues?state=open&labels=robot-controle&per_page=50") or [])
                if i.get("title", "").startswith(titre) and "pull_request" not in i]
    ps = [p for p in R.problemes if p["gravite"] in seuil]
    lien = f"https://github.com/{DEPOT}/blob/{BRANCHE}/controles/{R.robot}/dernier.md"
    if ps:
        corps = (f"Passage du {R.debut:%d/%m/%Y à %H:%M} UTC : **{len(R.graves())} grave(s)**, "
                 f"**{sum(p['gravite'] == 'a_corriger' for p in R.problemes)} à corriger**. Rapport complet : {lien}\n\n"
                 + "\n".join(f"- {'🔴' if p['gravite'] == 'grave' else '🟠'} **{p['categorie']}** — {p['ou']} : {p['detail'][:250]}" for p in ps[:50]))
        if ouvertes:
            api("POST", f"/issues/{ouvertes[0]['number']}/comments", {"body": corps})
        else:
            api("POST", "/issues", {"title": titre, "body": corps, "labels": ["robot-controle"]})
    else:
        for i in ouvertes:
            api("POST", f"/issues/{i['number']}/comments", {"body": f"Passage du {R.debut:%d/%m/%Y à %H:%M} UTC : plus rien à corriger. Signalement fermé. Rapport : {lien}"})
            api("PATCH", f"/issues/{i['number']}", {"state": "closed"})


# ------------------------------------------------------------------ textes suspects
SUSPECTS = [(re.compile(r"\bundefined\b"), "« undefined »"), (re.compile(r"\bNaN\b"), "« NaN »"),
            (re.compile(r"\[object Object\]"), "« [object Object] »"), (re.compile(r"(?<![\w’'-])null(?![\w’'-])"), "« null »"),
            (re.compile(r"\{\{|\}\}|\$\{"), "gabarit non rempli ({{ … }})")]


def textes_suspects(texte):
    out = []
    for rx, nom in SUSPECTS:
        m = rx.search(texte)
        if m:
            a = max(0, m.start() - 60)
            out.append((nom, " ".join(texte[a:m.end() + 60].split())))
    return out
