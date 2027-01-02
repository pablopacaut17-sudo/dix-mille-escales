#!/usr/bin/env python3
"""
Robot Surveillance : chaque matin, il vérifie le travail des autres robots et le site, corrige ce qui peut l'être
et publie un rapport (une « issue » GitHub, qui arrive par e-mail ou notification au propriétaire du dépôt).

Vérifications :
  1. le passage de la nuit a bien eu lieu, n'est pas bloqué, et chaque groupe de robots a réussi ;
  2. chaque robot a travaillé récemment, sans échec massif (d'après son journal) ;
  3. les branches de données existent ;
  4. le site répond, le compteur ne s'est pas effondré, le site reste sous la limite de 1 Go.

Corrections automatiques (une seule relance par jour, pour ne jamais tourner en boucle) :
  - groupe de robots en échec ou en retard  -> relance de ce groupe seulement ;
  - passage bloqué depuis plus de 7 h        -> annulation puis relance complète ;
  - aucun passage depuis plus de 26 h         -> relance complète ;
  - site non publié ou injoignable            -> nouvelle publication.
Ce qu'il ne peut pas corriger seul (source qui change de format, site trop lourd, données effondrées) est signalé
en tête du rapport, pour une intervention humaine.

  python3 robots/robot_surveillance.py           # vérifie, corrige, publie le rapport
  python3 robots/robot_surveillance.py --essai   # vérifie seulement, sans rien relancer ni publier
"""
import argparse, json, os, sys, urllib.request
from datetime import datetime, timedelta, timezone
import commun as c

DEPOT = os.environ.get("GITHUB_REPOSITORY", "")
JETON = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN", "")
API = "https://api.github.com/repos/" + DEPOT
FICHIER_ROBOTS = "robots.yml"
GROUPES = {"villes": "villes", "base": "base", "encyclopedie": "encyclopedie", "lieux": "lieux", "guides": "guides", "climat": "climat", "histoires": "histoires", "redaction": "redaction", "decouvertes": "decouvertes", "publier": "publier"}
# robot -> (groupe, âge maximal en heures, nom lisible)
ATTENDUS = {
    "baignade": ("base", 24 * 3, "Eaux de baignade (data.gouv.fr)"),  # 21/12/2026
    "pourboire_eau": ("base", 24 * 3, "Pourboire et eau du robinet (Wikivoyage)"),  # 21/12/2026
    "langues_regions": ("base", 24 * 3, "Langues des régions (Wikidata)"),  # 31/12/2026
    "langue_signes": ("base", 24 * 9, "Langue des signes (Wikidata)"),
    "sepultures": ("base", 24 * 9, "Cimetières et lieux de mémoire (Wikidata)"),  # 02/01/2027, relus chaque semaine  # 31/12/2026, relue chaque semaine
    "tournages": ("base", 24 * 9, "Lieux de tournage (Wikidata)"),  # 02/01/2027, relus chaque semaine
    "paiements": ("base", 24 * 3, "Espèces ou carte (Banque mondiale)"),  # 01/01/2027, journal écrit à chaque passage
    "change": ("base", 30, "Change"), "feries": ("base", 30, "Jours fériés"), "securite": ("base", 30, "Sécurité"),
    "formalites": ("base", 30, "Formalités"), "cout": ("base", 30, "Coût de la vie"), "visiteurs": ("base", 24 * 8, "Visiteurs (Eurostat)"), "meteo": ("base", 30, "Météo"),
    "climat": ("climat", 30, "Climat"), "encyclopedie": ("encyclopedie", 30, "Encyclopédie"),
    "lieux_0": ("lieux", 30, "Lieux, robot 1"), "lieux_1": ("lieux", 30, "Lieux, robot 2"), "lieux_2": ("lieux", 30, "Lieux, robot 3"), "lieux_3": ("lieux", 30, "Lieux, robot 4"),
    "guides": ("guides", 30, "Guides Wikivoyage"), "aeroports": ("base", 24 * 35, "Aéroports"), "urgences": ("base", 24 * 35, "Numéros d’urgence"), "conseils": ("base", 30, "Conseils aux voyageurs (Canada)"), "pratique": ("base", 24 * 35, "Prises et conduite (Wikidata)"), "langues": ("base", 24 * 35, "Mots utiles (Wikivoyage)"), "histoires": ("histoires", 30, "Histoire des lieux (Wikipédia)"), "avis": ("base", 30, "Avis des lecteurs"),
    "photos": ("decouvertes", 30, "Photos des villes (Commons)"), "fetes": ("decouvertes", 30, "Fêtes et festivals (Wikidata)"),
    "reseaux": ("decouvertes", 24 * 9, "Réseaux de transport (Mobility Database)"), "datatourisme": ("decouvertes", 30, "Offices de tourisme (DATAtourisme)"), "chiffres": ("decouvertes", 24 * 8, "Grands chiffres des lieux (Wikidata)"), "noms": ("decouvertes", 30, "Noms français des villes (Wikidata)"), "liens": ("decouvertes", 30, "Liens cassés (sites des lieux)"),
}
BRANCHES = ["donnees-base", "donnees-encyclopedie", "donnees-lieux-0", "donnees-lieux-1", "donnees-lieux-2", "donnees-lieux-3", "donnees-guides", "donnees-climat", "donnees-decouvertes"]
MOIS = ["janv.", "févr.", "mars", "avr.", "mai", "juin", "juil.", "août", "sept.", "oct.", "nov.", "déc."]


def gh(chemin, methode="GET", donnees=None):
    req = urllib.request.Request(API + chemin if chemin.startswith("/") else chemin, method=methode,
                                 data=json.dumps(donnees).encode() if donnees is not None else None,
                                 headers={"Authorization": "Bearer " + JETON, "Accept": "application/vnd.github+json",
                                          "X-GitHub-Api-Version": "2022-11-28", "User-Agent": "dix-mille-escales-surveillance"})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            b = r.read()
            return r.status, (json.loads(b) if b else None)
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode()[:300]
    except Exception as e:
        return 0, str(e)


def date_iso(t):
    return datetime.fromisoformat(t.replace("Z", "+00:00"))


def jour_fr(d):
    return f"{d.day} {MOIS[d.month - 1]} {d.year}"


def nombre(n):
    return f"{n:,}".replace(",", "\u202f")


PLAFOND_DEPOT = 3_300_000_000  # même valeur que robot_archiveur.py


def prevision_plafond(hist, maintenant, jours_fenetre=14, plafond=PLAFOND_DEPOT):
    """Pente (octets par jour, moindres carrés) de la taille du dépôt sur les derniers jours du journal de l'archiveur, et date
    à laquelle le plafond serait atteint. None si moins de 4 mesures sur au moins 3 jours."""
    pts = []
    for h in hist:
        try:
            t, v = date_iso(h["date"]), float(h["depot_octets"])
        except (KeyError, TypeError, ValueError):
            continue
        if (maintenant - t).total_seconds() <= jours_fenetre * 86400:
            pts.append(((t - maintenant).total_seconds() / 86400, v))
    if len(pts) < 4 or max(p[0] for p in pts) - min(p[0] for p in pts) < 3:
        return None
    mx = sum(p[0] for p in pts) / len(pts); my = sum(p[1] for p in pts) / len(pts)
    den = sum((p[0] - mx) ** 2 for p in pts)
    pente = sum((p[0] - mx) * (p[1] - my) for p in pts) / den if den else 0
    actuel = max(pts)[1]
    if pente <= 0:
        return pente, None, None
    jours = max(0.0, (plafond - actuel) / pente)
    return pente, jours, maintenant + timedelta(days=jours)


def heure_paris():
    from zoneinfo import ZoneInfo
    return datetime.now(ZoneInfo("Europe/Paris"))


def adresse_reelle(url_site, chemin):
    """05/12/2026 : les donnees.json.gz / lieux.json.gz des villes ont déménagé vers les espaces 2 et 3 ; le navigateur
    les y lit (ESPACE2_JS de build.py, même répartition par somme des codes du slug). Le robot suit le même chemin,
    sinon il signale à tort des « 404 ». Renvoie la première adresse qui répond, ou l'adresse du site principal."""
    import re
    m = re.match(r"villes/([^/]+)/(lieux|donnees)\.json\.gz$", chemin)
    principale = url_site.rstrip("/") + "/" + chemin
    if not m:
        return principale
    f = m.group(1) + "/" + m.group(2) + ".json.gz"
    e2 = "https://pablopacaut17-sudo.github.io/dme-donnees/villes/" + f
    e3 = "https://raw.githubusercontent.com/pablopacaut17-sudo/dix-mille-escales-donnees-2/donnees/villes/" + f
    b = "https://raw.githubusercontent.com/pablopacaut17-sudo/dix-mille-escales/"
    essais = [e3, b + "espace3/villes/" + f, e2] if sum(ord(ch) for ch in m.group(1)) % 2 else [e2, b + "espace2/villes/" + f, e3]
    for u in essais + [principale]:
        try:
            req = urllib.request.Request(u, method="HEAD", headers={"User-Agent": "dix-mille-escales-surveillance"})
            with urllib.request.urlopen(req, timeout=30) as r:
                if r.status == 200:
                    return u
        except Exception:
            continue
    return principale


def visite(url_site):
    """Visite du site comme un visiteur : accueil, pages principales, outils, et trois fiches de villes au hasard."""
    import gzip, random
    villes = c.villes()
    hasard = random.Random(datetime.now().strftime("%Y%m%d"))
    echantillon = [hasard.choice([v for v in villes if v["niveau"] == n]) for n in ("phare", "intermediaire", "autre")]
    pages = [("Accueil", ""), ("Tous les pays", "pays/"), ("Outils", "outils/"), ("Planificateur d’itinéraire", "itineraire/"),
             ("Premier voyage", "premier-voyage/"), ("Données des outils", "static/monde.json.gz"), ("Recherche", "static/index.json")]
    for v in echantillon:
        pages.append((f"Fiche de {v['nom']}", f"villes/{v['slug']}/"))
        pages.append((f"Données de {v['nom']}", f"villes/{v['slug']}/donnees.json.gz"))
    ok, ko = [], []
    for nom, chemin in pages:
        try:
            req = urllib.request.Request(adresse_reelle(url_site, chemin), headers={"User-Agent": "dix-mille-escales-surveillance"})
            with urllib.request.urlopen(req, timeout=40) as r:
                corps = r.read()
                if r.status != 200 or len(corps) < 200:
                    ko.append(f"{nom} (réponse vide)")
                elif chemin.endswith(".gz"):
                    json.loads(gzip.decompress(corps))
                    ok.append(nom)
                elif chemin.endswith(".json"):
                    json.loads(corps)
                    ok.append(nom)
                else:
                    ok.append(nom)
        except Exception as e:
            ko.append(f"{nom} ({str(e)[:60]})")
    return ok, ko


def non_enregistres():
    """Robots dont le journal n'est jamais enregistré par un workflow (oubli dans « sauver.py --chemins ») :
    leurs données seraient perdues à chaque passage, sans aucune erreur visible (cas de robot_visiteurs le 05/12/2026)."""
    import glob, re
    racine = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    flux = "".join(open(f, encoding="utf-8").read() for f in glob.glob(os.path.join(racine, ".github", "workflows", "*.yml")))
    manque = []
    for f in sorted(glob.glob(os.path.join(racine, "robots", "robot_*.py"))):
        if os.path.basename(f) in ("robot_villes.py",):  # enregistré avec --principal
            continue
        for nom in sorted(set(re.findall(r'c\.journal\(\s*"([^"]+)"', open(f, encoding="utf-8").read()))):
            if f"journal/{nom}.json" not in flux:
                manque.append(f"{os.path.basename(f)} (journal/{nom}.json)")
    return manque


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--essai", action="store_true", help="vérifier seulement : ne rien relancer, ne rien publier")
    p.add_argument("--heure", type=int, default=0, help="heure de Paris minimale du rapport (0 = maintenant)")
    a = p.parse_args()
    if a.heure:
        hp = heure_paris()
        deja = (c.lire("journal/surveillance.json", {}) or {}).get("dernier_rapport", "")
        if hp.hour < a.heure or deja[:10] == datetime.now(timezone.utc).strftime("%Y-%m-%d"):
            print(f"Il est {hp:%H:%M} à Paris : pas de rapport maintenant (prévu à {a.heure} h, une fois par jour).")
            return
    maintenant = c.maintenant()
    problemes, corriges, infos, a_relancer = [], [], [], set()
    journal = c.lire("journal/surveillance.json", {}) or {}
    historique = journal.get("historique", [])

    # 1. Passages des robots
    st, rep = gh(f"/actions/workflows/{FICHIER_ROBOTS}/runs?per_page=20")
    runs = [r for r in (rep or {}).get("workflow_runs", []) if r["event"] != "push"] if st == 200 else []
    if st != 200:
        problemes.append(f"Impossible de lire les passages des robots (erreur {st}).")
    bloques = [r for r in runs if r["status"] in ("in_progress", "queued") and maintenant - date_iso(r["run_started_at"] or r["created_at"]) > timedelta(hours=7)]
    for r in bloques:
        problemes.append(f"Passage du {date_iso(r['created_at']):%d/%m à %H:%M} UTC bloqué depuis plus de 7 h.")
        if not a.essai and gh(f"/actions/runs/{r['id']}/cancel", "POST")[0] == 202:
            corriges.append("Passage bloqué annulé.")
        a_relancer.update(["tout"])
    recents = [r for r in runs if maintenant - date_iso(r["created_at"]) < timedelta(hours=26)]
    # Les passages annulés volontairement (avant d'avoir travaillé) ne comptent pas
    termines = [r for r in recents if r["status"] == "completed" and r["conclusion"] != "cancelled"]
    if not recents:
        problemes.append("Aucun passage des robots depuis plus de 26 h.")
        a_relancer.add("tout")
    elif termines:
        dernier = termines[0]
        st, jobs = gh(f"/actions/runs/{dernier['id']}/jobs?per_page=50")
        for j in (jobs or {}).get("jobs", []) if st == 200 else []:
            groupe = j["name"].split(" ")[0]
            if j["conclusion"] in ("failure", "timed_out", "cancelled") and groupe in GROUPES:
                problemes.append(f"Le groupe « {j['name']} » a échoué ({j['conclusion']}) lors du passage du {date_iso(dernier['created_at']):%d/%m}.")
                a_relancer.add(GROUPES[groupe])
            for s in j.get("steps", []):
                if s["name"].startswith("Enregistrer") and s["conclusion"] == "failure":
                    problemes.append(f"« {j['name']} » n’a pas pu enregistrer ses données.")
                    a_relancer.add(GROUPES.get(groupe, "tout"))
        infos.append(f"Dernier passage terminé : {date_iso(dernier['created_at']):%d/%m à %H:%M} UTC, résultat : {dernier['conclusion']}.")
    else:
        infos.append("Un passage est en cours.")

    # 2. Journaux des robots
    en_cours = any(r["status"] != "completed" for r in recents)
    for robot, (groupe, age_max, nom) in ATTENDUS.items():
        j = c.lire(f"journal/{robot}.json")
        if not j:
            if not en_cours:
                problemes.append(f"{nom} : aucun passage enregistré.")
                a_relancer.add(groupe)
            continue
        age = (maintenant - date_iso(j["dernier_passage"])).total_seconds() / 3600
        detail = ", ".join(f"{k.replace('_', ' ')} {v}" for k, v in j.items() if k not in ("etat", "dernier_passage", "mode"))
        if age > age_max and not en_cours:
            problemes.append(f"{nom} : dernier passage il y a {age:.0f} h.")
            a_relancer.add(groupe)
        elif j.get("etat") in ("echec",):
            problemes.append(f"{nom} : en échec{' (' + detail + ')' if detail else ''}. Les données précédentes sont conservées ; "
                             f"si l’échec se répète plusieurs jours, la source a sans doute changé et le robot doit être adapté.")
        elif robot.startswith("lieux") and j.get("regions_traitees", j.get("villes_traitees", 1)) == 0 and \
                (j.get("echecs", 0) > 0 or j.get("regions_restantes", 0) > 0):  # 0 région faite sans échec = tout est à jour cette semaine
            problemes.append(f"{nom} : aucune ville traitée cette nuit (serveur OpenStreetMap saturé ?).")
            a_relancer.add("lieux")
        else:
            infos.append(f"{nom} : {j.get('etat')} ({detail}).")
    red = c.lire("journal/redaction.json")
    if red and red.get("etat") == "désactivé":
        infos.append("Rédaction : inactive (pas de clé API Claude), c’est normal.")
    if red and red.get("etat") in ("crédits épuisés", "clé refusée"):
        # 21/12/2026 : les crédits étaient épuisés depuis le 19/12 et le rapport n'en disait rien (seul l'échec du robot
        # Questions-réponses de Cotes & Routes, même clé, apparaissait) : la rédaction et la boîte « Demander à l'IA » sont arrêtées
        faites = len([f for f in os.listdir(c._chemin("redaction"))]) if os.path.isdir(c._chemin("redaction")) else None
        problemes.append(f"Rédaction des villes ARRÊTÉE : {red.get('etat')} ({red.get('erreur', '')})"
                         + (f" — {nombre(faites)} villes rédigées sur 29 000 prévues." if faites else ".")
                         + " Les questions-réponses de Cotes & Routes (même clé) échouent pour la même raison.")

    # Archiveur (16/12/2026, « des archives sur absolument tout ») : fichiers archivés au dernier passage, poids de la branche
    arj = c.lire("journal/archiveur.json")
    if arj and arj.get("date"):
        age_a = (maintenant - date_iso(arj["date"])).total_seconds() / 3600
        mo = lambda x: f"{x / 1e6:.1f}".replace(".", ",") + " Mo" if isinstance(x, (int, float)) else "?"
        infos.append(f"Archiveur : {nombre(arj.get('fichiers', 0))} fichier(s) archivé(s) le {arj.get('jour', '?')} ({mo(arj.get('octets'))}, "
                     f"{nombre(arj.get('changements', 0))} données changées) ; branche archives {mo(arj.get('branche_octets'))}, dépôt {mo(arj.get('depot_octets'))}.")
        if age_a > 36 and not en_cours:
            problemes.append(f"Archiveur : dernier passage il y a {age_a:.0f} h (les données changées ne sont plus archivées).")
        if arj.get("alerte"):
            problemes.append(f"Archiveur : {arj['alerte']}. Écrire à Claude depuis la conversation : « relis les bilans » (dépôts de réserve).")
        # 01/01/2027 : la date du plafond (3,3 Go, au-delà l'archiveur ne garde plus que la liste des clés changées) était estimée à
        # la main (« mi-mai 2027 » à 3,4 Mo/jour) alors que le dépôt prend ≈ 19 Mo/jour (branches de données et espaces remplacés
        # à chaque passage, pas seulement les archives) : la date est désormais calculée sur les 14 derniers jours du journal.
        prev = prevision_plafond(arj.get("historique") or [], maintenant)
        if prev:
            pente, jours, quand = prev
            infos.append(f"Place : le dépôt grossit de {pente / 1e6:.1f} Mo par jour (14 derniers jours) ; ".replace(".", ",", 1)
                         + (f"plafond de l'archiveur (3,3 Go) atteint vers le {quand:%d/%m/%Y} (dans {jours:.0f} jours)." if jours is not None
                            else "plafond de l'archiveur (3,3 Go) pas en vue."))
            if jours is not None and jours < 45:
                problemes.append(f"Place : plafond de 3,3 Go du dépôt atteint vers le {quand:%d/%m/%Y} (dans {jours:.0f} jours) ; ensuite "
                                 "l'archiveur ne garde plus que la liste des données changées. "
                                 + ("Dépôts de réserve installés : le retrait des 9 thèmes recopiés (après 2 passages identiques de suite) "
                                    "libérera la place (séance Amélioration)." if c.lire("journal/reserve.json") else
                                    "Pablo : installer les dépôts de réserve dix-mille-escales-donnees-3 à -6 (écrire à Claude depuis la "
                                    "conversation : « installe les dépôts de réserve »)."))
    elif not en_cours:
        problemes.append("Archiveur : aucun passage enregistré (journal/archiveur.json absent de la branche donnees-archiveur).")

    # 01/01/2027 : dépôts de réserve dix-mille-escales-donnees-3…6 (installés le 01/01) : copie vérifiée chaque matin par
    # robot_reserve.py (verifier-reserve.yml) ; les 9 thèmes ne quittent la branche archives qu'après 2 passages identiques.
    rsv = c.lire("journal/reserve.json")
    if rsv and rsv.get("date"):
        th = rsv.get("themes") or {}
        ko = [t for t, e in th.items() if not e.get("identique")]
        infos.append(f"Dépôts de réserve : {len(th) - len(ko)} thème(s) sur {len(th)} recopiés à l'identique ; "
                     f"{rsv.get('jours_identiques_de_suite', 0)} passage(s) nocturne(s) identique(s) de suite sur {rsv.get('jours_requis', 2)} requis"
                     + (" : prêts à être retirés de la branche archives (séance Amélioration)." if rsv.get("pret_a_retirer") else "."))
        age_r = (maintenant - date_iso(rsv["date"])).total_seconds() / 3600
        if ko and age_r < 30:
            problemes.append("Dépôts de réserve : copie incomplète pour " + ", ".join(f"{t} (-{th[t].get('depot')})" for t in ko)
                             + " (recopier-archives.yml du dépôt de réserve en échec ?).")
        # 02/01/2027 : la 1re recopie nocturne (4 h 23 UTC) n'a tourné dans aucun des 4 dépôts : le dire clairement
        vieux = []
        for n, d in (rsv.get("copies") or {}).items():
            try:
                dv = date_iso(rsv["date"])
                nuit = dv.replace(hour=4, minute=0, second=0, microsecond=0)  # recopie à 4 h 23 UTC
                # 02/01/2027 : une recopie sans changement ne fait pas de commit (la date reste ancienne) : ce n'est une panne
                # que si un thème de ce dépôt n'est plus identique (fausse alerte pour -6 le 02/01, thèmes inchangés depuis le 01/01)
                ko_depot = [t for t in ko if str(th[t].get("depot")) == str(n)]
                if dv.hour >= 5 and date_iso(d) < nuit and ko_depot:
                    vieux.append(f"-{n}")
            except Exception:
                pass
        if vieux and age_r < 30:
            problemes.append("Dépôts de réserve : la recopie de la nuit n'a pas tourné dans dix-mille-escales-donnees" + ", ".join(vieux)
                             + " (dernière copie d'avant 4 h UTC ; onglet Actions du dépôt, « Recopier les archives », Run workflow).")
        if age_r > 50:
            problemes.append(f"Dépôts de réserve : dernière vérification il y a {age_r:.0f} h (verifier-reserve.yml arrêté ?).")
    rtr = c.lire("journal/retrait_reserve.json")
    if rtr and rtr.get("date"):
        infos.append(f"Retrait des archives recopiées en réserve ({rtr['date'][:10]}) : {rtr.get('etat', '?')}"
                     + (f", {nombre(rtr['retires'])} fichier(s) anciens retirés de la branche archives" if rtr.get("etat") == "fait" else "") + ".")
        if str(rtr.get("etat", "")).startswith("abandon"):
            problemes.append(f"Retrait des archives recopiées en réserve : {rtr['etat']}.")

    oublis = non_enregistres()
    if oublis:
        problemes.append("Robots dont les données ne sont jamais enregistrées (ajouter leurs fichiers à « sauver.py --chemins » "
                         "dans .github/workflows/robots.yml) : " + ", ".join(oublis) + ".")

    # 3. Branches de données
    st, br = gh("/branches?per_page=100")
    noms = {b["name"] for b in br} if st == 200 else set()
    for b in BRANCHES:
        if st == 200 and b not in noms and not en_cours:
            problemes.append(f"La branche de données « {b} » est absente.")

    # 4. Site
    st, pages = gh("/pages")
    url = (pages or {}).get("html_url") if st == 200 else None
    cpt = None
    if url:
        try:
            with urllib.request.urlopen(url, timeout=30) as r:
                ok = r.status == 200
            with urllib.request.urlopen(url.rstrip("/") + "/static/compteur.json", timeout=30) as r:
                cpt = json.load(r)
            infos.append(f"Site en ligne : {url}")
        except Exception as e:
            problemes.append(f"Le site ne répond pas ({e}).")
            a_relancer.add("publier")
    if url:
        ok_, ko_ = visite(url)
        if ko_:
            problemes.append("Visite du site : pages en erreur : " + "; ".join(ko_))
            a_relancer.add("publier")
        else:
            infos.append(f"Visite du site : {len(ok_)} pages et fichiers vérifiés, tous accessibles (dont " + ", ".join(x for x in ok_ if x.startswith("Fiche")) + ").")
    if cpt:
        inf = cpt.get("informations", 0)
        precedent = historique[-1]["informations"] if historique else None
        ar_ = cpt.get("archives") or {}
        if ar_.get("meteo_jours"):
            infos.append(f"Archives : météo de {nombre(ar_['meteo_jours'])} jour(s), {nombre(ar_.get('meteo_informations', 0))} informations (du {ar_.get('meteo_premier', '')} au {ar_.get('meteo_dernier', '')}).")
        if cpt.get("villes_pauvres") is not None:  # chantier « Petites villes » (08/12/2026) : à suivre de rapport en rapport
            infos.append(f"Petites villes : {nombre(cpt['villes_pauvres'])} villes sous 10 000 informations ; "
                         f"{nombre(cpt.get('wikipedia_autre', 0))} reçoivent le début de l’article Wikipédia d’une autre langue, "
                         f"{nombre(cpt.get('wikivoyage_autre', 0))} des extraits de Wikivoyage en anglais, "
                         f"{nombre(cpt.get('photos_alentours', 0))} des photos des alentours (moins de 10 km).")
        infos.append(f"Compteur : {nombre(inf)} informations" + (f" ({'+' if inf >= precedent else ''}{nombre(inf - precedent)} depuis le dernier rapport)." if precedent else "."))
        if precedent and inf < precedent * 0.9:
            problemes.append(f"Le compteur a baissé de plus de 10 % ({nombre(precedent)} → {nombre(inf)}) : des données ont peut-être été perdues. Intervention humaine conseillée.")
        taille = cpt.get("taille_site_mo")
        if taille:
            infos.append(f"Taille du site : {taille} Mo sur 1 024 Mo.")
            if cpt.get("allegement") and cpt["allegement"] != "aucune":
                infos.append(f"Le site s’est allégé tout seul pour rester sous 1 Go ({cpt['allegement']}).")
            if taille > 950:
                problemes.append(f"Le site approche la limite de 1 Go de GitHub Pages ({taille} Mo). Intervention humaine nécessaire.")
        historique.append({"date": maintenant.strftime("%Y-%m-%d"), "informations": inf, "villes_enrichies": cpt.get("villes_enrichies"),
                           "lieux": cpt.get("lieux")})
        historique = historique[-90:]

    # 5. Signalements des lecteurs (à traiter par un humain)
    signalements = []
    st, ouverts = gh("/issues?state=open&per_page=100")
    for i in ouverts if st == 200 else []:
        if i.get("title", "").startswith("Signalement") and "pull_request" not in i:
            signalements.append(f"[{i['title']}]({i['html_url']})")
        elif i.get("title", "").startswith("Avis –") and "pull_request" not in i and not any(l["name"] == "approuvé" for l in i.get("labels", [])):
            signalements.append(f"À approuver (ajoutez l’étiquette « approuvé » pour publier, ou fermez pour refuser) : [{i['title']}]({i['html_url']})")
    if signalements:
        infos.append(f"{len(signalements)} signalement(s) d’erreur de lecteurs en attente (voir plus bas).")

    # 6. Corrections : une seule relance par jour
    aujourdhui = maintenant.strftime("%Y-%m-%d")
    deja = journal.get("derniere_relance") == aujourdhui
    if a_relancer and not deja and not a.essai and not en_cours:
        groupes = "" if "tout" in a_relancer else ",".join(sorted(a_relancer | ({"publier"} if a_relancer - {"publier"} else set())))
        st, _ = gh(f"/actions/workflows/{FICHIER_ROBOTS}/dispatches", "POST", {"ref": "main", "inputs": {"groupes": groupes}})
        if st == 204:
            corriges.append("Relance lancée pour : " + (groupes.replace(",", ", ") if groupes else "tous les robots") + ".")
            journal["derniere_relance"] = aujourdhui
        else:
            problemes.append(f"La relance automatique a échoué (erreur {st}).")
    elif a_relancer and deja:
        problemes.append("Une relance a déjà été tentée aujourd’hui : pas de nouvelle relance automatique, pour éviter de tourner en boucle.")
    elif a_relancer and en_cours:
        infos.append("Un passage est en cours : la relance attendra le prochain rapport.")

    # 7. Rapport
    restants = len(problemes)
    titre = (f"Rapport du matin – {jour_fr(maintenant)} : " +
             ("tout va bien" if not restants else f"{restants} problème{'s' if restants > 1 else ''}" + (f", {len(corriges)} correction{'s' if len(corriges) > 1 else ''} lancée{'s' if len(corriges) > 1 else ''}" if corriges else "")))
    corps = [f"## {'Tout va bien' if not restants else 'À regarder'}", ""]
    corps += [f"- {x}" for x in problemes] or ["Aucun problème détecté."]
    if corriges:
        corps += ["", "## Corrections automatiques", ""] + [f"- {x}" for x in corriges]
    corps += ["", "## Détails", ""] + [f"- {x}" for x in infos]
    if signalements:
        corps += ["", "## Signalements d’erreurs à vérifier", ""] + [f"- {x}" for x in signalements[:30]]
    if len(historique) > 1:
        corps += ["", "## Progression du compteur", "", "| Date | Informations |", "|---|---|"]
        corps += [f"| {h['date']} | {nombre(h['informations'])} |" for h in historique[-7:]]
    corps += ["", "_Rapport rédigé automatiquement par le robot Surveillance._"]
    texte = "\n".join(corps)
    print(titre + "\n\n" + texte)
    if not a.essai:
        # Ferme les rapports précédents restés ouverts, publie le nouveau
        st, ouverts = gh("/issues?state=open&per_page=50")
        for i in ouverts if st == 200 else []:
            if i.get("title", "").startswith("Rapport du matin") and "pull_request" not in i:
                gh(f"/issues/{i['number']}", "PATCH", {"state": "closed"})
        st, _ = gh("/issues", "POST", {"title": titre, "body": texte})
        if st != 201:
            print(f"Rapport non publié (erreur {st}).", file=sys.stderr)
        journal.update(dernier_rapport=c.horodatage(), problemes=restants, historique=historique)
        c.ecrire("journal/surveillance.json", journal)
    c.journal("surveillance_etat", "ok" if not restants else "alerte", problemes=restants, corrections=len(corriges))


if __name__ == "__main__":
    main()
