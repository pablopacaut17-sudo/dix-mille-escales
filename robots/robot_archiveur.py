#!/usr/bin/env python3
"""
Robot Archiveur (16/12/2026, demande de Pablo des 05/12 et 15/12 : « des archives sur absolument tout ») :
toutes les données que les robots ÉCRASENT à chaque passage (branches donnees-*, sans historique, voir robots/sauver.py)
sont gardées jour après jour sur la branche « archives », en ne gardant que ce qui a changé.

Principe (aucun appel réseau hors GitHub, aucune clé) :
  - chaque thème = un ou plusieurs fichiers d'une branche donnees-* (THEMES ci-dessous) ;
  - le contenu est découpé en « clés » (un pays, une ville, un lieu, un fichier…), chacune résumée par une empreinte ;
  - les empreintes du passage précédent sont dans --etat (cache du workflow ; si le cache est perdu, elles sont
    reconstruites à partir des fichiers déjà archivés : rien n'est jamais réécrit deux fois) ;
  - seules les clés nouvelles ou modifiées sont écrites, avec leur valeur complète, dans
        <thème>/AAAA/MM/AAAA-MM-JJ.json.gz            (un fichier par jour, petit thème)
        <thème>/AAAA/MM/AAAA-MM-JJ/NN.json.gz         (16 parts, quand le jour dépasse 1 Mo compressé)
    et les clés disparues sont notées dans « retires » (leur dernière valeur reste dans les jours précédents) ;
  - le premier passage d'un thème écrit l'état complet (« base ») : la valeur d'une clé à une date D est celle du
    dernier fichier ≤ D qui la contient ;
  - <thème>/index.json : jours archivés, nombre de changements, octets, parts ; pour les thèmes par pays, la liste des
    clés changées chaque jour (lecture « à une date passée » en un seul fichier) ;
  - catalogue.json (racine de la branche) : tous les thèmes de l'archiveur, depuis quand, poids ; lu par la page Archives.
Place : un thème dont le jour dépasse PLAFOND_JOUR (compressé) ne garde chaque jour que la liste des clés changées
(« résumé ») et l'ensemble des valeurs changées une fois par semaine (le dimanche) ; si le dépôt dépasse PLAFOND_DEPOT,
tout passe en résumé (alerte dans le journal ; la suite ira dans les dépôts de réserve dix-mille-escales-donnees-3…6).

  python3 robots/robot_archiveur.py --sources <dossier des branches> --dossier <archives> --etat <dossier d'état>
  python3 robots/robot_archiveur.py --demo --dossier /tmp/arch --etat /tmp/etat     (essai local sans réseau)
"""
import argparse, gzip, hashlib, json, os, re, subprocess, sys
from datetime import date, datetime, timezone

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PARTS = 16
UN_FICHIER_MAX = 1_000_000           # au-delà (compressé), le jour est découpé en 16 parts
PLAFOND_JOUR = 3_000_000             # au-delà (compressé), résumé quotidien + valeurs le dimanche
PLAFOND_PASSAGE = 8_000_000          # tous thèmes confondus pour un passage (hors première fois) : au-delà, résumés
PLAFOND_SEMAINE = 25_000_000         # le dimanche, par thème : au-delà, résumé (le reste ira dans les dépôts de réserve)
PLAFOND_BASE = 80_000_000            # premier passage d'un thème : au-delà, base découpée mais gardée (une seule fois)
PLAFOND_DEPOT = 3_300_000_000        # Pablo : la branche archives ne doit pas faire dépasser 3,5 Go au dépôt
CLES_LISTEES_MAX = 600               # thèmes « par pays » : liste des clés changées gardée dans l'index
IGNORER = {"date", "maj", "vu_le", "verifie_le", "date_releve", "releve_le", "genere", "duree_s"}

# (thème, titre lisible, branche, chemins, licence / source, rythme : "jour" ou "semaine", normaliseur)
THEMES = [
    ("securite", "Niveaux de sécurité par pays (Département d’État américain)", "donnees-base", ["securite.json"], "travel.state.gov, domaine public", "jour", None),
    ("conseils_canada", "Conseils aux voyageurs du Canada par pays (texte, niveau, nouveautés)", "donnees-base", ["conseils/"], "voyage.gc.ca, Licence du gouvernement ouvert – Canada", "jour", None),
    ("change_jour", "Taux de change du jour (BCE)", "donnees-base", ["change.json"], "Banque centrale européenne, réutilisation libre", "jour", None),
    ("previsions", "Prévisions météo à 7 jours des villes", "donnees-base", ["meteo/"], "Open-Meteo, CC BY 4.0", "jour", None),
    ("urgences", "Numéros d’urgence par pays", "donnees-base", ["urgences.json"], "Wikidata, CC0", "jour", None),
    ("pratique", "Infos pratiques par pays (prises, conduite, eau, pourboire…)", "donnees-base", ["pratique.json"], "Wikidata CC0 et sources citées sur la fiche", "jour", None),
    ("formalites_jour", "Formalités d’entrée par passeport (relevé complet)", "donnees-base", ["formalites.json"], "Wikidata, CC0", "jour", None),
    ("cout_jour", "Coût de la vie par pays (relevé complet)", "donnees-base", ["cout.json", "cout_series.json"], "Banque mondiale, CC BY 4.0", "jour", None),
    ("feries_releves", "Jours fériés relevés par pays", "donnees-base", ["feries/"], "Nager.Date, MIT", "jour", None),
    ("visiteurs", "D’où viennent les visiteurs (Eurostat, OCDE)", "donnees-base", ["visiteurs.json"], "Eurostat CC BY 4.0, OCDE", "jour", None),
    ("langues", "Langues parlées par pays", "donnees-base", ["langues.json"], "Wikidata, CC0", "jour", None),
    ("avis", "Avis des voyageurs relevés", "donnees-base", ["avis.json"], "sources citées sur la fiche", "jour", None),
    ("agglomerations", "Agglomérations (population des aires urbaines)", "donnees-base", ["agglomerations.json"], "ONU World Urbanization Prospects", "jour", None),
    ("specialites", "Plats et boissons de chaque pays", "donnees-base", ["specialites.json"], "Wikidata, CC0", "jour", None),
    ("notoriete", "Notoriété des lieux (nombre de Wikipédia)", "donnees-base", ["notoriete.json"], "Wikidata, CC0", "jour", "premier"),
    # 21/12/2026 (Grand chantier) : robot Incontournables (créé le 15/12) encore écrasé à chaque passage → archivé
    ("incontournables", "Incontournables de chaque ville (lieux les plus connus, Wikidata)", "donnees-base", ["incontournables.json"], "Wikidata, CC0", "jour", None),
    ("baignade", "Qualité des eaux de baignade (France, classement officiel)", "donnees-base", ["baignade.json"], "data.gouv.fr, Licence Ouverte 2.0", "jour", None),
    ("pourboire_eau", "Pourboire et eau du robinet par pays (phrases de Wikivoyage)", "donnees-base", ["pourboire_eau.json"], "Wikivoyage, CC BY-SA 4.0", "jour", None),
    ("langue_signes", "Langues des signes de chaque pays", "donnees-base", ["langue_signes.json"], "Wikidata, CC0", "jour", None),  # 31/12/2026
    ("paiements", "Espèces ou carte : paiements numériques, cartes, comptes et distributeurs par pays", "donnees-base", ["paiements.json"], "Banque mondiale, CC BY 4.0", "jour", None),  # 01/01/2027
    ("sepultures", "Cimetières et lieux de mémoire : personnalités inhumées près de chaque ville", "donnees-base", ["sepultures.json"], "Wikidata, CC0", "jour", None),  # 02/01/2027, clé « villes/<id> »
    ("tournages", "Lieux de tournage de films et séries près de chaque ville", "donnees-base", ["tournages.json"], "Wikidata, CC0", "jour", None),  # 02/01/2027, clé « villes/<id> »
    ("langues_regions", "Langue officielle de la ville ou de sa région (31/12/2026)", "donnees-base", ["langues_regions.json"], "Wikidata, CC0", "jour", None),
    ("aeroports", "Aéroports proches de chaque ville", "donnees-base", ["aeroports.json.gz", "aeroports_meta.json"], "OurAirports, domaine public", "semaine", None),
    ("fetes_releves", "Fêtes et festivals relevés par ville", "donnees-decouvertes", ["fetes/"], "Wikidata CC0, DATAtourisme Licence Ouverte", "jour", None),
    ("reseaux", "Réseaux de transport des villes", "donnees-decouvertes", ["reseaux.json"], "Wikidata, CC0", "jour", None),
    ("datatourisme", "Lieux et événements DATAtourisme (France)", "donnees-decouvertes", ["datatourisme.json.gz"], "DATAtourisme, Licence Ouverte 2.0", "jour", None),
    ("chiffres", "Chiffres clés des villes", "donnees-decouvertes", ["chiffres.json.gz"], "Wikidata, CC0", "jour", None),
    ("noms", "Noms des villes en français et dans les autres langues", "donnees-decouvertes", ["noms.json.gz"], "Wikidata CC0, GeoNames CC BY 4.0", "jour", None),
    ("liens", "Vérification des liens des fiches", "donnees-decouvertes", ["liens.json.gz"], "relevés du guide", "semaine", None),
    ("photos", "Photos des villes (crédits et licences)", "donnees-decouvertes", ["photos/"], "Wikimedia Commons, licences citées", "semaine", None),
    ("encyclopedie", "Textes encyclopédiques des villes", "donnees-encyclopedie", ["encyclo/"], "Wikipédia, CC BY-SA 4.0", "jour", None),
    ("guides", "Guides de voyage des villes", "donnees-guides", ["guides/"], "Wikivoyage, CC BY-SA 4.0", "jour", None),
    ("histoires", "Histoires et anecdotes des villes", "donnees-histoires", ["histoires/"], "Wikipédia / Wikidata, CC BY-SA 4.0 / CC0", "jour", None),
    ("redaction", "Textes rédigés du guide", "donnees-redaction", ["redaction/"], "Dix Mille Escales", "jour", None),
    ("climat", "Climat moyen des villes (normales)", "donnees-climat", ["climat/"], "Open-Meteo, CC BY 4.0", "jour", None),
    ("journaux", "Journaux des robots (ce que chaque robot a fait)", "*", ["journal/"], "Dix Mille Escales", "jour", None),
    # 29/12/2026 (journée « Dix Mille Escales », séance 2, inventaire repris) : deux données de robot_osm encore écrasées
    # sur les branches donnees-lieux-0…3 (diplomatie/osm-N.json, transports/osm-N.json) → archivées ; une clé par
    # « pays d'accueil/pays représenté » (ambassades) et une par ville (lignes et réseaux de transport).
    ("diplomatie", "Ambassades et consulats (OpenStreetMap)", "donnees-lieux-*", ["diplomatie/"], "OpenStreetMap, ODbL", "jour", "ambassades"),
    ("transports_villes", "Lignes et réseaux de transport en commun des villes (OpenStreetMap)", "donnees-lieux-*", ["transports/"], "OpenStreetMap, ODbL", "jour", "par_ville"),
]

PAR_CLE = {"securite": "pays", "urgences": "pays", "pratique": "pays", "visiteurs": "pays", "langues": "langues",
           "cout_jour": "pays", "specialites": "pays", "pourboire_eau": "pays", "langue_signes": "pays", "paiements": "pays", "conseils_canada": "fichier", "feries_releves": "fichier"}


def journal_ecrire(info):
    os.makedirs(os.path.join(DONNEES, "journal"), exist_ok=True)
    chemin = os.path.join(DONNEES, "journal", "archiveur.json")
    try:
        ancien = json.load(open(chemin, encoding="utf-8"))
    except (OSError, ValueError):
        ancien = {}
    hist = (ancien.get("historique") or [])[-59:]
    hist.append({k: info[k] for k in ("date", "jour", "fichiers", "octets", "changements", "branche_octets", "depot_octets") if k in info})
    info["historique"] = hist
    json.dump(info, open(chemin, "w", encoding="utf-8"), ensure_ascii=False, indent=1)


DONNEES = os.environ.get("DME_DONNEES") or os.path.join(RACINE, "donnees")


def empreinte(v):
    return hashlib.blake2b(json.dumps(v, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode(), digest_size=5).hexdigest()


def sans_dates(v, profondeur=0):
    """Valeur sans les horodatages de relevé (qui changent à chaque passage sans que la donnée change)."""
    if isinstance(v, dict) and profondeur < 3:
        return {k: sans_dates(x, profondeur + 1) for k, x in v.items() if k not in IGNORER}
    return v


def part(cle):
    """Numéro de part (0–15) d'une clé : somme des codes des caractères modulo 16 (même calcul dans static/archives.js)."""
    return sum(ord(ch) for ch in cle) % PARTS


def lire_fichier(chemin):
    try:
        if chemin.endswith(".gz"):
            with gzip.open(chemin, "rt", encoding="utf-8") as f:
                return json.load(f)
        if chemin.endswith(".json"):
            return json.load(open(chemin, encoding="utf-8"))
    except (OSError, ValueError, EOFError):
        return None
    return None


def decouper(nom, obj, prefixe=""):
    """Clés d'un fichier : un grand dictionnaire (≥ 20 entrées) donne une clé par entrée ; le reste, une clé par champ."""
    res = {}
    if isinstance(obj, dict):
        grand = len(obj) >= 20
        for k, v in obj.items():
            if not prefixe and k in IGNORER:
                continue
            if not grand and isinstance(v, dict) and len(v) >= 20:
                for kk, vv in v.items():
                    res[f"{prefixe}{k}/{kk}"] = vv
            else:
                res[f"{prefixe}{k}"] = v
    elif obj is not None:
        res[prefixe.rstrip("/") or nom] = obj
    return res


def regrouper(mode, obj):
    """29/12/2026 : clés directement lisibles depuis une fiche (thèmes répartis sur les 4 branches donnees-lieux-N)."""
    res = {}
    if mode == "ambassades" and isinstance(obj, list):
        for x in obj:
            if not isinstance(x, dict):
                continue
            hote = (str(x.get("cible") or "").split(";")[0] or "XX").upper()
            res.setdefault(f"{hote}/{x.get('pays') or 'XX'}", []).append(x)
        for k in res:
            res[k].sort(key=lambda x: str(x.get("id")))
    elif mode == "par_ville" and isinstance(obj, dict):
        res = {str(k): v for k, v in obj.items()}
    return res


def cles_du_theme(sources, theme):
    nom, titre, branche, chemins = theme[:4]
    mode = theme[6] if len(theme) > 6 else None
    res = {}
    if branche == "*":
        branches = sorted(d for d in os.listdir(sources) if d.startswith("donnees-"))
    elif branche.endswith("*"):  # 29/12/2026 : même donnée répartie sur plusieurs branches (donnees-lieux-0…3)
        branches = sorted(d for d in os.listdir(sources) if d.startswith(branche[:-1]) and os.path.isdir(os.path.join(sources, d)))
    else:
        branches = [branche]
    for b in branches:
        base = os.path.join(sources, b)
        for ch in chemins:
            p = os.path.join(base, ch)
            pre_b = (b[8:] + ":") if branche == "*" else ""
            if ch.endswith("/") and os.path.isdir(p):
                for racine, _, fichiers in os.walk(p):
                    for fn in sorted(fichiers):
                        complet = os.path.join(racine, fn)
                        rel = os.path.relpath(complet, p)
                        souche = re.sub(r"\.json(\.gz)?$", "", rel)
                        obj = lire_fichier(complet)
                        if obj is None:
                            continue
                        if mode in ("ambassades", "par_ville"):
                            for k, v in regrouper(mode, obj).items():
                                if k in res and isinstance(res[k], list) and isinstance(v, list):
                                    res[k] = res[k] + v
                                else:
                                    res[k] = v
                            continue
                        if isinstance(obj, dict) and len(obj) >= 50 and nom not in ("conseils_canada", "feries_releves", "previsions", "journaux"):
                            res.update(decouper(souche, obj, pre_b + souche + "/"))
                        else:
                            res[pre_b + souche] = obj
            elif os.path.isfile(p):
                obj = lire_fichier(p)
                souche = re.sub(r"\.json(\.gz)?$", "", os.path.basename(ch))
                d = decouper(souche, obj)
                if len(chemins) > 1:
                    d = {f"{souche}:{k}": v for k, v in d.items()}
                res.update(d)
    return res


def normaliser(nom, v, mode):
    if mode == "premier" and isinstance(v, list) and v:
        return v[0]  # notoriété : [nombre, vu le] → seul le nombre compte
    return sans_dates(v)


def ecrire_gz(chemin, obj):
    os.makedirs(os.path.dirname(chemin), exist_ok=True)
    donnees = json.dumps(obj, ensure_ascii=False, separators=(",", ":")).encode()
    with open(chemin, "wb") as f:
        f.write(gzip.compress(donnees, 9, mtime=0))
    return os.path.getsize(chemin)


def taille_gz(obj):
    return len(gzip.compress(json.dumps(obj, ensure_ascii=False, separators=(",", ":")).encode(), 6))


# même répartition que static/archives.js (RESERVE) et robots/robot_reserve.py
RESERVE_DEPOTS = {"datatourisme": 3, "notoriete": 4, "incontournables": 4, "encyclopedie": 5, "histoires": 5, "guides": 5,
                  "redaction": 6, "photos": 6, "liens": 6}


def reconstruire_etat(arch, nom, mode):
    """Cache perdu : empreintes recalculées à partir des jours déjà archivés (valeurs complètes seulement)."""
    d = os.path.join(arch, nom)
    if os.path.isdir(os.path.join(arch, ".git")):
        subprocess.run(["git", "-C", arch, "sparse-checkout", "add", f"/{nom}/"], capture_output=True)
    etat = {}
    fichiers = []
    for racine, _, fs in os.walk(d):
        for fn in fs:
            if fn.endswith(".json.gz"):
                fichiers.append(os.path.join(racine, fn))
    # 01/01/2027 : les fichiers anciens des thèmes recopiés dans les dépôts de réserve (dix-mille-escales-donnees-3…6) peuvent
    # être retirés d'ici (robot_retrait_reserve.py, 14 derniers jours gardés) : on lit aussi la copie du dépôt de réserve,
    # sinon un cache perdu ferait tout réécrire comme « changé ».
    n_res = RESERVE_DEPOTS.get(nom)
    if n_res:
        copie = os.path.join(os.path.dirname(os.path.abspath(arch)), f"reserve-{n_res}-{nom}")
        if not os.path.isdir(copie):
            url = f"https://github.com/pablopacaut17-sudo/dix-mille-escales-donnees-{n_res}.git"
            r = subprocess.run(["git", "clone", "--quiet", "--depth", "1", "--filter=blob:none", "--no-checkout", "--branch", "archives", url, copie],
                               capture_output=True)
            if r.returncode == 0:
                subprocess.run(["git", "-C", copie, "sparse-checkout", "set", "--no-cone", f"/{nom}/"], capture_output=True)
                subprocess.run(["git", "-C", copie, "checkout", "--quiet", "archives"], capture_output=True)
        deja = {os.path.relpath(f, d) for f in fichiers}
        for racine, _, fs in os.walk(os.path.join(copie, nom)):
            for fn in fs:
                rel = os.path.relpath(os.path.join(racine, fn), os.path.join(copie, nom))
                if fn.endswith(".json.gz") and rel not in deja:
                    fichiers.append(os.path.join(racine, fn))
    jour_de = lambda p: re.search(r"(\d{4}-\d{2}-\d{2})", p).group(1) if re.search(r"(\d{4}-\d{2}-\d{2})", p) else ""
    for p in sorted(fichiers, key=jour_de):
        j = lire_fichier(p) or {}
        for k, v in (j.get("modifies") or {}).items():
            etat[k] = empreinte(normaliser(nom, v, mode))
        for k in j.get("retires") or []:
            etat.pop(k, None)
    return etat


def taille_branche():
    depot = os.environ.get("GITHUB_REPOSITORY") or "pablopacaut17-sudo/dix-mille-escales"
    r = subprocess.run(["gh", "api", f"repos/{depot}/git/trees/archives?recursive=1", "--jq", "[.tree[]|.size // 0]|add"],
                       capture_output=True, text=True)
    r2 = subprocess.run(["gh", "api", f"repos/{depot}", "--jq", ".size"], capture_output=True, text=True)
    try:
        b = int(float(r.stdout.strip()))
    except ValueError:
        b = None
    try:
        d = int(r2.stdout.strip()) * 1024
    except ValueError:
        d = None
    return b, d


def demo_sources(d):
    os.makedirs(os.path.join(d, "donnees-base", "conseils"), exist_ok=True)
    os.makedirs(os.path.join(d, "donnees-base", "journal"), exist_ok=True)
    json.dump({"date": "x", "source": "test", "pays": {"TH": {"niveau": 1, "titre": "Thailand: Exercise Normal Precautions"},
                                                     "JP": {"niveau": 1}}}, open(os.path.join(d, "donnees-base", "securite.json"), "w"))
    json.dump({"date": "x", "niveau": 1, "niveau_texte": "Prudence"}, open(os.path.join(d, "donnees-base", "conseils", "TH.json"), "w"))
    json.dump({"date": "x", "jour_bce": "2026-12-15", "base": "EUR", "taux": {"JPY": 162.1, "USD": 1.05}},
              open(os.path.join(d, "donnees-base", "change.json"), "w"))
    json.dump({"ok": 1}, open(os.path.join(d, "donnees-base", "journal", "change.json"), "w"))


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--sources", help="dossier contenant une copie de chaque branche donnees-* (un sous-dossier par branche)")
    p.add_argument("--dossier", required=True, help="copie de la branche archives")
    p.add_argument("--etat", required=True, help="dossier des empreintes (cache du workflow)")
    p.add_argument("--jour", default=date.today().isoformat())
    p.add_argument("--themes", default="", help="liste de thèmes séparés par des virgules (vide = tous)")
    p.add_argument("--demo", action="store_true")
    a = p.parse_args()
    if a.demo:
        a.sources = a.sources or os.path.join(a.etat, "_sources")
        demo_sources(a.sources)
    jour = a.jour
    dimanche = date.fromisoformat(jour).weekday() == 6
    os.makedirs(a.etat, exist_ok=True)
    br_oct, dep_oct = (None, None) if a.demo else taille_branche()
    sature = bool(dep_oct and dep_oct > PLAFOND_DEPOT)
    choisis = {t for t in a.themes.split(",") if t}
    bilan, fichiers_ecrits, octets_total, chg_total, octets_jour = {}, 0, 0, 0, 0
    catalogue_chemin = os.path.join(a.dossier, "catalogue.json")
    try:
        catalogue = json.load(open(catalogue_chemin, encoding="utf-8"))
    except (OSError, ValueError):
        catalogue = {"titre": "Archives de Dix Mille Escales (robot Archiveur)", "themes": {}}
    for th in THEMES:
        nom, titre, branche, chemins, licence, rythme, mode = th
        if choisis and nom not in choisis:
            continue
        if "*" not in branche and not os.path.isdir(os.path.join(a.sources, branche)):
            bilan[nom] = "branche absente"
            continue
        try:
            cles = cles_du_theme(a.sources, th)
        except Exception as e:  # un thème illisible n'empêche pas les autres
            bilan[nom] = f"erreur de lecture : {e}"[:200]
            continue
        if not cles:
            bilan[nom] = "aucune donnée"
            continue
        idx_chemin = os.path.join(a.dossier, nom, "index.json")
        try:
            index = json.load(open(idx_chemin, encoding="utf-8"))
        except (OSError, ValueError):
            index = {}
        etat_chemin = os.path.join(a.etat, nom + ".json")
        try:
            etat = json.load(open(etat_chemin, encoding="utf-8"))
        except (OSError, ValueError):
            etat = reconstruire_etat(a.dossier, nom, mode) if index.get("jours") else {}
        if jour in (index.get("jours") or {}) and (index["jours"][jour].get("mode") != "resume"):
            bilan[nom] = "jour déjà archivé"
            continue
        premier = not index.get("jours")
        nouv = {k: empreinte(normaliser(nom, v, mode)) for k, v in cles.items()}
        modifies = {k: cles[k] for k, h in nouv.items() if etat.get(k) != h}
        retires = sorted(k for k in etat if k not in nouv)
        if not modifies and not retires:
            bilan[nom] = "rien de changé"
            continue
        if rythme == "semaine" and not premier and not dimanche:
            bilan[nom] = f"{len(modifies)} changements, gardés dimanche (thème hebdomadaire)"
            continue
        poids = taille_gz({"modifies": modifies})
        trop = poids > (PLAFOND_SEMAINE if dimanche else PLAFOND_JOUR) or octets_jour + poids > PLAFOND_PASSAGE * (3 if dimanche else 1)
        resume = (not premier) and (sature or trop)
        if premier and sature:
            bilan[nom] = "dépôt trop plein : base reportée (dépôts de réserve)"
            continue
        a_m = jour[:4] + "/" + jour[5:7]
        entete = {"theme": nom, "titre": titre, "jour": jour, "source": licence, "branche": branche, "chemins": chemins,
                  "base": premier}
        o, parts = 0, None
        if resume:
            o = ecrire_gz(os.path.join(a.dossier, nom, a_m, f"{jour}.resume.json.gz"),
                          {**entete, "resume": True, "cles_changees": sorted(modifies), "retires": retires,
                           "note": "jour trop lourd : valeurs complètes gardées le dimanche suivant"})
            fichiers_ecrits += 1
        elif poids <= UN_FICHIER_MAX:
            o = ecrire_gz(os.path.join(a.dossier, nom, a_m, f"{jour}.json.gz"), {**entete, "modifies": modifies, "retires": retires})
            fichiers_ecrits += 1
        else:
            parts = []
            for n in range(PARTS):
                m = {k: v for k, v in modifies.items() if part(k) == n}
                r = [k for k in retires if part(k) == n]
                if m or r:
                    o += ecrire_gz(os.path.join(a.dossier, nom, a_m, jour, f"{n:02d}.json.gz"), {**entete, "part": n, "modifies": m, "retires": r})
                    parts.append(n)
                    fichiers_ecrits += 1
        if not resume:  # empreintes mises à jour seulement quand les valeurs sont réellement gardées
            json.dump(nouv, open(etat_chemin, "w", encoding="utf-8"), separators=(",", ":"))
        jj = {"n": len(modifies), "r": len(retires), "o": o}
        if parts is not None:
            jj["parts"] = parts
        if resume:
            jj["mode"] = "resume"
        if premier:
            jj["base"] = True
        index.update({"theme": nom, "titre": titre, "source": licence, "branche": branche, "chemins": chemins,
                      "rythme": rythme, "cles": len(nouv), "depuis": index.get("depuis") or jour, "dernier": jour,
                      "decoupage": "somme des codes des caractères de la clé modulo 16"})
        index.setdefault("jours", {})[jour] = jj
        if len(nouv) <= CLES_LISTEES_MAX and not resume:
            index.setdefault("cles_jour", {})[jour] = sorted(set(modifies) | set(retires))
        os.makedirs(os.path.dirname(idx_chemin), exist_ok=True)
        json.dump(index, open(idx_chemin, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
        catalogue["themes"][nom] = {"titre": titre, "source": licence, "depuis": index["depuis"], "dernier": jour,
                                    "jours": len(index["jours"]), "cles": len(nouv),
                                    "octets": sum(x.get("o", 0) for x in index["jours"].values()), "rythme": rythme,
                                    "par_pays": nom in PAR_CLE}
        octets_total += o
        if not premier:
            octets_jour += o
        chg_total += len(modifies) + len(retires)
        bilan[nom] = f"{len(modifies)} changées, {len(retires)} retirées, {o} octets" + (" (base)" if premier else "") + (" (résumé)" if resume else "")
        print(f"{nom} : {bilan[nom]}", flush=True)
    catalogue["maj"] = jour
    json.dump(catalogue, open(catalogue_chemin, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    info = {"date": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "jour": jour, "fichiers": fichiers_ecrits,
            "octets": octets_total, "changements": chg_total, "themes": bilan, "branche_octets": br_oct, "depot_octets": dep_oct,
            "alerte": ("dépôt au-delà de 3,3 Go : archives en résumé, passer aux dépôts de réserve" if sature else "")}
    if not a.demo:
        journal_ecrire(info)
    print(json.dumps({k: info[k] for k in ("jour", "fichiers", "octets", "changements", "branche_octets", "depot_octets")}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
