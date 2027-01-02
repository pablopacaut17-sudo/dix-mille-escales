#!/usr/bin/env python3
"""
Dix Mille Escales – générateur du site.

Lit les données (data/) produites par les robots et fabrique le site complet dans le dossier site/ :
  - la page d'accueil avec la carte des villes ;
  - une page par ville (villes/<nom-pays>/), ou la page rédigée à la main si elle existe dans pages/ ;
  - l'index de recherche, les pages « Nos sources » et « État des robots », le plan du site.

  python3 build.py                  # génère tout
  python3 build.py --limite 50      # seulement les 50 premières villes (test rapide)
Variable facultative : SITE_URL (ex. https://dixmilleescales.fr) pour le plan du site.
"""
import argparse, gzip, html, json, math, os, re, shutil, sys, unicodedata
from datetime import date, datetime, timedelta, timezone
from urllib.parse import quote as quote_url

RACINE = os.path.dirname(os.path.abspath(__file__))
DATA, SITE = os.path.join(RACINE, "data"), os.path.join(RACINE, "site")
DONNEES = os.environ.get("DME_DONNEES") or os.path.join(RACINE, "donnees")  # données des robots (branches donnees-…)
LIMITE_SITE = 950 * 1024 * 1024  # GitHub Pages accepte 1 Go : alerte au-delà de 950 Mo
EN_LIGNE = {"phare": 20, "intermediaire": 10, "autre": 8}  # adresses écrites dans la page par rubrique ; la suite se charge à la demande
SECTIONS_AUTRES = ("histoire", "patrimoine", "gastronomie")  # petites villes : sections Wikipédia gardées dans la page
E = html.escape
CONTINENTS = {"EU": "Europe", "AF": "Afrique", "AS": "Asie", "NA": "Amérique du Nord et centrale",
              "SA": "Amérique du Sud", "OC": "Océanie", "AN": "Antarctique"}
NIVEAUX = {"phare": "Ville phare", "intermediaire": "Ville intermédiaire", "autre": "Ville du guide"}
FREQ = {"phare": "chaque semaine", "intermediaire": "chaque mois", "autre": "tous les trois mois"}
RUBRIQUES = [("voir", "À voir", "Monuments, musées, belvédères, parcs et sites recensés autour du centre-ville."),
             ("manger", "Manger et boire", "Restaurants, cafés, bars et glaciers."),
             ("dormir", "Dormir", "Hôtels, auberges de jeunesse et maisons d’hôtes."),
             ("faire", "Activités", "Plages, baignade, sports nautiques, parcs d’attractions, golf, ski et autres loisirs."),
             ("acheter", "Acheter", "Marchés, librairies, épiceries fines, artisanat et souvenirs."),
             ("bouger", "Gares et stations", "Gares, stations, gares routières et terminaux de ferry.")]
GUIDE = [("comprendre", "Comprendre {ville}"), ("aller", "S’y rendre"), ("circuler", "Se déplacer"), ("voir", "Le guide : que voir"),
         ("faire", "Le guide : que faire"), ("manger", "Le guide : où manger"), ("sortir", "Sortir le soir"), ("loger", "Le guide : où dormir"),
         ("acheter", "Le guide : shopping"), ("securite", "Sécurité sur place"), ("sante", "Santé"), ("communiquer", "Communiquer"),
         ("respecter", "Coutumes et savoir-vivre"), ("environs", "Le guide : aux environs")]
MAX_PAR_RUBRIQUE = 250
METEO = [((0,), "Ensoleillé"), ((1, 2), "Peu nuageux"), ((3,), "Couvert"), ((45, 48), "Brouillard"),
         ((51, 53, 55, 56, 57), "Bruine"), ((61, 63, 65, 66, 67), "Pluie"), ((71, 73, 75, 77), "Neige"),
         ((80, 81, 82), "Averses"), ((85, 86), "Averses de neige"), ((95, 96, 99), "Orage")]
JOURS = {"Mo": "lun", "Tu": "mar", "We": "mer", "Th": "jeu", "Fr": "ven", "Sa": "sam", "Su": "dim",
         "PH": "jours fériés", "off": "fermé", "24/7": "24 h/24, 7 j/7"}
UE = set("AT BE BG HR CY CZ DK EE FI FR DE GR HU IE IT LV LT LU MT NL PL PT RO SK SI ES SE IS LI NO CH".split())
NIVEAU_ALERTE = {1: ("Précautions normales", "#2F7D6D"), 2: ("Vigilance renforcée", "#C99A00"),
                 3: ("Voyage déconseillé sauf raison impérative", "#D9822B"), 4: ("Voyage formellement déconseillé", "#B5485D")}
PASSEPORTS = {"FR": "Passeport français", "BE": "Passeport belge", "CH": "Passeport suisse", "CA": "Passeport canadien"}
DIPLO = "https://www.diplomatie.gouv.fr/fr/conseils-aux-voyageurs/conseils-par-pays-destination/"
MOIS_LONG = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre", "novembre", "décembre"]
MOIS = ["janv.", "févr.", "mars", "avr.", "mai", "juin", "juil.", "août", "sept.", "oct.", "nov.", "déc."]
LOGO = ('<svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="10" fill="none" stroke="currentColor" '
        'stroke-width="2"/><path d="M2 12h20M12 2c3 3.2 3 16.8 0 20M12 2c-3 3.2-3 16.8 0 20" fill="none" '
        'stroke="currentColor" stroke-width="1.4"/><circle cx="15.5" cy="8" r="2.6" fill="#F2B705"/></svg>')
FONTS = ('<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>'
         '<link href="https://fonts.googleapis.com/css2?family=Bricolage+Grotesque:opsz,wght@12..96,400;12..96,600;12..96,800'
         '&family=Literata:ital,wght@0,400;0,600;1,400&display=swap" rel="stylesheet" media="print" onload="this.media=\'all\'">')
# 09/12/2026 : polices chargées sans bloquer l'affichage (le texte paraît aussitôt avec la police du téléphone, puis bascule)


def lire(nom, defaut=None):
    for base in (DONNEES, DATA):
        p = os.path.join(base, nom)
        if os.path.exists(p):
            with open(p, encoding="utf-8") as f:
                return json.load(f)
    return defaut


def lire_gz(nom):
    for base in (DONNEES, DATA):
        p = os.path.join(base, nom)
        if os.path.exists(p):
            with gzip.open(p, "rt", encoding="utf-8") as f:
                return json.load(f)
    return None


def ecrire_gz(chemin, objet):
    """Fichier JSON compressé (5 à 10 fois plus léger), décompressé par le navigateur."""
    p = os.path.join(SITE, chemin)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "wb") as f:
        f.write(gzip.compress(json.dumps(objet, ensure_ascii=False, separators=(",", ":")).encode(), 9, mtime=0))


def ecrire(chemin, texte):
    p = os.path.join(SITE, chemin)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8") as f:
        f.write(texte)


def nombre(n):
    return f"{n:,}".replace(",", "\u202f")


def dist(a, b):
    t = math.pi / 180
    x = (math.sin((b[0] - a[0]) * t / 2) ** 2 +
         math.cos(a[0] * t) * math.cos(b[0] * t) * math.sin((b[1] - a[1]) * t / 2) ** 2)
    return 2 * 6371 * math.asin(math.sqrt(x))


def doublons_villes(villes):
    """Deux fiches pour la même ville (chantier « Fiabilité », 08/12/2026 ; mêmes règles que robot_controle) :
    même arrondissement sous deux noms à moins de 4 km (« Paris 13 Gobelins » / « Paris 13e Arrondissement »), ou même
    nom dans le même pays à moins de 3 km (deux entrées GeoNames). La moins peuplée devient secondaire : retirée de la
    recherche et marquée sur sa fiche d'un renvoi vers la fiche principale. Renvoie le nombre de fiches secondaires."""
    import unicodedata

    def nrm(t):
        t = unicodedata.normalize("NFKD", t or "").encode("ascii", "ignore").decode().lower()
        return re.sub(r"[^a-z0-9]+", " ", t).strip()
    groupes = {}
    for v in villes:
        groupes.setdefault(("n", v["pays"], nrm(v["nom"])), []).append(v)
        m = re.match(r"^(\D+?)\s+0*(\d{1,2})(?:e|er|ème|ᵉ)?\b", v.get("nom") or "")
        if m and "/" not in v["nom"]:
            groupes.setdefault(("a", v["pays"], nrm(m.group(1)), int(m.group(2))), []).append(v)
    n = 0
    for cle_, l in groupes.items():
        if len(l) < 2:
            continue
        seuil = 4 if cle_[0] == "a" else 3
        l = sorted(l, key=lambda w: (-(w.get("population") or 0), w.get("rang", 0)))
        for i, w in enumerate(l):
            if w.get("doublon_de"):
                continue
            for p_ in l[:i]:
                # 15/12/2026 (robot Cohérence) : région GeoNames (admin1, robot_villes) : deux villes jumelles de part et
                # d'autre d'une frontière d'État (Kansas City KS/MO, Texarkana, Bristol TN/VA, Bluefield) ne sont pas des
                # doublons ; dans la même région, deux entrées du même nom sont fusionnées jusqu'à 6 km (La Ceiba, Ezhou).
                r1, r2 = w.get("admin1"), p_.get("admin1")
                if r1 and r2 and r1 != r2:
                    continue
                s_ = 6 if (r1 and r1 == r2 and cle_[0] == "n") else seuil
                if not p_.get("doublon_de") and dist((w["lat"], w["lon"]), (p_["lat"], p_["lon"])) < s_:
                    w["doublon_de"] = (p_["slug"], p_["nom"])
                    n += 1
                    break
    return n


def date_fr(iso):
    try:
        d = date.fromisoformat(iso[:10])
        return f"{d.day} {MOIS[d.month - 1]} {d.year}"
    except Exception:
        return iso


def horaires_fr(h):
    for k, v in JOURS.items():
        h = h.replace(k, v)
    return h.replace(";", " ; ").replace(",", ", ")


def _n_gare(t):
    t = unicodedata.normalize("NFKD", str(t or "").lower())
    return " ".join(re.sub(r"[^a-z0-9]+", " ", "".join(ch for ch in t if not unicodedata.combining(ch))).split())


GENERIQUES_GARE = {"saint", "sainte", "san", "santa", "sankt", "st", "bad", "gare", "station", "new", "nord", "sud", "est", "ouest",
                   "la", "le", "les", "el", "los", "las", "port", "porto", "villa", "ville", "mont", "val", "bahnhof", "central"}


def index_trains_nuit(trains):
    """Trains de nuit (OpenStreetMap, 01/01/2027) rangés par nom de gare de départ ou d'arrivée : « Paris Est » → paris,
    paris est ; « Wien Hbf » → wien, wien hbf. Une ville les retrouve par son nom français ou local."""
    ix = {}
    for ident, x in trains.items():
        for cle in ("from", "to"):
            mots = _n_gare(x.get(cle)).split()
            for n in range(1, min(3, len(mots)) + 1):
                ix.setdefault(" ".join(mots[:n]), set()).add(ident)
    return ix


def trains_nuit_ville(v, ctx):
    ix = ctx.get("nuit_index") or {}
    if not ix:
        return []
    ids = set()
    for nom in {_n_gare(v.get("nom")), _n_gare(v.get("nom_local"))}:
        if len(nom) >= 3 and nom not in GENERIQUES_GARE and (ctx.get("nuit_nom", {}).get(nom, (v.get("id"),))[0] == v.get("id")):
            ids |= ix.get(nom, set())
    res = []
    for i in sorted(ids):
        x = ctx["trains_nuit"][i]
        y = {k: x[k] for k in ("name", "from", "to", "operator") if x.get(k)}
        y["id"] = str(i)  # 01/01/2027 : clé d'archive « nuit:<id> » (thème transports_villes), lecture à une date passée
        res.append(y)
    vus, out = set(), []
    for x in sorted(res, key=lambda y: (y.get("from", ""), y.get("to", ""))):
        k = (x.get("from"), x.get("to"), x.get("name"))
        if k not in vus:
            vus.add(k); out.append(x)
    return out[:12]


def sans_gabarit(t):
    """Modèles Wikivoyage laissés dans le texte (« {{Tableau des destinations | Aeroflot… », contrôle Cohérence du
    01/01/2027) : modèles complets retirés, modèle ouvert coupé jusqu'à la fin de sa ligne, accolades seules retirées."""
    if "{{" not in t and "}}" not in t:
        return t
    for _ in range(3):
        t = re.sub(r"\{\{[^{}]*\}\}", "", t)
    t = re.sub(r"\{\{[^\n]*", "", t).replace("}}", "")
    return re.sub(r"[ \t]+\n", "\n", re.sub(r"[ \t]{2,}", " ", t)).strip()


def texte_html(t, ouvert=3):
    """Texte brut Wikipédia -> paragraphes ; les lignes courtes sans point deviennent des intertitres.
    Les premiers paragraphes sont visibles, la suite est repliée."""
    blocs = []
    for ligne in [x.strip() for x in t.split("\n") if x.strip()]:
        if len(ligne) < 70 and not ligne.endswith((".", ":", "»", ")", "]")):
            blocs.append(f"<h4>{E(ligne)}</h4>")
        else:
            blocs.append(f"<p>{E(ligne)}</p>")
    paras = [i for i, b in enumerate(blocs) if b.startswith("<p>")]
    if len(paras) <= ouvert + 1:
        return '<div class="prose">' + "".join(blocs) + "</div>"
    coupe = paras[ouvert]
    return ('<div class="prose">' + "".join(blocs[:coupe]) + '<details class="more"><summary>Lire la suite</summary>'
            + "".join(blocs[coupe:]) + "</details></div>")


FRANCE_OM = {"GF", "GP", "MQ", "RE", "YT", "BL", "MF", "PM", "NC", "PF", "WF", "TF"}


# Territoires absents de la source des formalités (Passport Index) (chantier « Fiabilité », 08/12/2026 : 23 alertes
# « aucune formalité ») : ceux qui appliquent les règles d'entrée de leur pays (Porto Rico, Guam, îles Vierges et
# Mariannes du Nord : États-Unis ; Åland : Finlande) reprennent sa valeur ; les autres ont leurs propres règles,
# dites comme telles avec un renvoi vers les Conseils aux voyageurs, au lieu de « Information non disponible ».
MEMES_REGLES = {"PR": "US", "GU": "US", "VI": "US", "MP": "US", "AX": "FI"}
REGLES_PROPRES = {"AS": "aux États-Unis", "AW": "aux Pays-Bas", "CW": "aux Pays-Bas", "SX": "aux Pays-Bas", "BQ": "aux Pays-Bas",
                  "BM": "au Royaume-Uni", "GI": "au Royaume-Uni", "KY": "au Royaume-Uni", "TC": "au Royaume-Uni", "VG": "au Royaume-Uni",
                  "SH": "au Royaume-Uni", "GG": "à la Couronne britannique", "JE": "à la Couronne britannique", "IM": "à la Couronne britannique",
                  "CK": "à la Nouvelle-Zélande", "FO": "au Danemark", "GL": "au Danemark", "AI": "au Royaume-Uni", "MS": "au Royaume-Uni",
                  "FK": "au Royaume-Uni", "PN": "au Royaume-Uni", "NU": "à la Nouvelle-Zélande", "TK": "à la Nouvelle-Zélande",
                  "NF": "à l’Australie", "CX": "à l’Australie", "CC": "à l’Australie", "SJ": "à la Norvège"}


def completer_formalites(f):
    """Ajoute aux formalités de chaque passeport les territoires qui appliquent les règles de leur pays (MEMES_REGLES)."""
    n = 0
    for pp, dests in (f or {}).items():
        for t, s_ in MEMES_REGLES.items():
            if t not in dests and dests.get(s_) and t != pp:
                dests[t] = dests[s_]; n += 1
    return n


def formalite_fr(val, passeport, dest):
    if MEMES_REGLES.get(dest) == passeport:
        return "Ressortissants du pays"
    if dest == "AX" and passeport != "AX":
        dest = "FI"  # Åland : Finlande, espace Schengen
    if not val and dest in REGLES_PROPRES and dest != passeport:
        return (f"Territoire rattaché {REGLES_PROPRES[dest]}, avec ses propres règles d’entrée : "
                "à vérifier avant le départ dans les Conseils aux voyageurs")
    if dest == "EH" and not val:
        return "Sahara occidental (territoire au statut non réglé, accès par le Maroc) : à vérifier dans les Conseils aux voyageurs"
    if dest == passeport or val == "-1":
        return "Ressortissants du pays"
    if passeport == "FR" and dest in FRANCE_OM:
        # outre-mer absent de la source (Guyane, Saint-Barthélemy… « Information non disponible » ; 29/11/2026)
        return "Territoire français : carte d’identité ou passeport"
    if passeport in UE and dest in UE and passeport != "CH" or (passeport == "CH" and dest in UE):
        return "Libre circulation : carte d’identité ou passeport"
    if val.isdigit():
        return f"Sans visa, séjour jusqu’à {val} jours"
    return {"visa free": "Sans visa", "visa on arrival": "Visa délivré à l’arrivée",
            "eta": "Autorisation électronique à demander avant le départ (type ESTA ou ETA)",
            "e-visa": "Visa électronique à demander en ligne avant le départ",
            "visa required": "Visa obligatoire, à demander auprès de l’ambassade",
            "no admission": "Entrée non autorisée actuellement"}.get(val, val or "Information non disponible")


def meilleurs_mois(mois):
    """Mois agréables pour visiter : chaleur modérée et peu de jours de pluie."""
    out = []
    for i, m in enumerate(mois):
        if m["tmax"] is None:
            continue
        jp = m.get("jours_pluie")
        sec_ = jp <= 8 if jp is not None else m["pluie_mm"] <= 70       # sans nombre de jours de pluie : cumul mensuel
        assez_sec = jp <= 13 if jp is not None else m["pluie_mm"] <= 130
        if 18 <= m["tmax"] <= 29 and sec_:
            out.append((i, "ideal"))
        elif 12 <= m["tmax"] <= 33 and assez_sec:
            out.append((i, "possible"))
    return dict(out)


def qualite_air(i):
    for seuil, t in ((20, "bonne"), (40, "correcte"), (60, "moyenne"), (80, "médiocre"), (100, "mauvaise")):
        if i <= seuil:
            return t
    return "très mauvaise"


def fmt_prix(x):
    if x < 10:
        return f"{x:.1f} €".replace(".", ",")
    return f"{round(x / 5) * 5 if x > 40 else round(x)} €"


CARTE_BOUTON = ('<div class="carte-zone" data-lat="{lat}" data-lon="{lon}" data-rayon="{rayon}"><button type="button" class="tout-voir carte-ouvrir">'
                'Ouvrir la carte interactive (zoom, tous les lieux, détails)</button></div>')
BOITE_QUESTIONS = ('<section class="block questions" id="questions" data-ville="{slug}"><h2>Une question sur {nom} ?</h2>'
                   '<form class="q-form" onsubmit="return false"><label for="question" class="vh">Votre question</label>'
                   '<input id="question" class="q-input" type="text" autocomplete="off" placeholder="Par exemple : faut-il un visa ? Quel temps en avril ?">'
                   '<button type="submit" class="q-btn">Demander</button></form><div class="q-sugg"></div><div class="q-rep" aria-live="polite"></div></section>')


def couper_txt(t, n):
    t = " ".join(t.split())
    if len(t) <= n:
        return t
    c = t[:n]
    fin = c.rfind(". ")
    return (c[:fin + 1] if fin > n * 0.5 else c) + " […]"


def maj(t):
    return t[:1].upper() + t[1:]


def meteo_fr(code):
    return next((t for codes, t in METEO if code in codes), "Variable")


SITE_URL = "https://pablopacaut17-sudo.github.io/dix-mille-escales/"
CR_AERO = "https://pablopacaut17-sudo.github.io/cotes-et-routes/#aeroport="  # fiche d'un aéroport sur l'autre site (code IATA)
PROMO_VOISIN = '<a class="voisin" href="https://pablopacaut17-sudo.github.io/cotes-et-routes/#accueil"><svg viewBox="0 0 64 64" width="40" height="40" aria-hidden="true"><rect width="64" height="64" rx="16" fill="#FFC72C"/><path d="M8 46C22 46 30 30 46 22" fill="none" stroke="#1B2A38" stroke-width="3.5" stroke-linecap="round" stroke-dasharray="1 7"/><path d="M8 54h48M8 50v8M56 50v8" stroke="#1B2A38" stroke-width="2.5"/><path fill="#1B2A38" d="M47 9c1.6 0 2.6 1.6 2.4 3.4l-.7 7.4 9.3 4.6-.4 3.4-9.5-2.6-.8 7.9 3 2.2-.3 2.4-4.2-1.4-4.4.6.3-2.4 3.4-1.7.8-7.9-9.8.8.4-3.4 9.6-2.9.7-7.4C45 10.6 45.6 9 47 9z"/></svg><span><b>Découvrez aussi Cotes &amp; Routes</b><span>L’encyclopédie de l’aviation civile : avions, aéroports, compagnies, vols.</span></span></a>'  # encart vers l’autre site, en pied de page


# Lecture des gros fichiers des villes dans le deuxième espace d'abord, puis à l'ancienne adresse (sécurité pendant le déménagement).
ESPACE2_JS = ("<script>(function(){var F=window.fetch;if(!F||window.__e2)return;window.__e2=1;"
              "var R=/(?:^|\\/)villes\\/([^\\/?#]+)\\/(lieux|donnees)\\.json\\.gz(?:[?#].*)?$/;"
              # Deux espaces (moitié des villes chacun, même calcul que espace_de() de build.py), puis copies de secours
              "var E2='https://pablopacaut17-sudo.github.io/dme-donnees/villes/',"
              "E3='https://raw.githubusercontent.com/pablopacaut17-sudo/dix-mille-escales-donnees-2/donnees/villes/',"
              "B='https://raw.githubusercontent.com/pablopacaut17-sudo/dix-mille-escales/';"
              "window.fetch=function(u,o){var s=typeof u==='string'?u:(u&&u.url)||'',m=R.exec(s),t=this,a=arguments;"
              "if(!m)return F.apply(t,a);"
              # 01/01/2027 : fiche sans aucun lieu (marque data-sans-lieux, ex. Mwene) : plus 4 requêtes 404 (Explorateur), même réponse qu'avant
              "if(m[2]==='lieux'&&document.querySelector('[data-sans-lieux=\"'+m[1]+'\"]'))return Promise.resolve(new Response('{}',{status:404}));"
              "var h=0;for(var i=0;i<m[1].length;i++)h+=m[1].charCodeAt(i);"
              "var f=m[1]+'/'+m[2]+'.json.gz',L=h%2?[E3+f,B+'espace3/villes/'+f,E2+f]:[E2+f,B+'espace2/villes/'+f,E3+f];"
              "function essai(k){if(k>=L.length)return F.apply(t,a);"
              "return F.call(t,L[k]).then(function(r){return r.ok?r:essai(k+1);},function(){return essai(k+1);});}"
              "return essai(0);};})();</script>")


# Application installée sur iPhone (écran d'accueil) : plein écran et nom court (29/12/2026)
APPLE_META = ('<meta name="apple-mobile-web-app-capable" content="yes"><meta name="mobile-web-app-capable" content="yes"><meta name="apple-mobile-web-app-title" content="Dix Mille Escales"><meta name="apple-mobile-web-app-status-bar-style" content="default">')


def tetes(root, titre, description, image=None):
    """Icône, écran d'accueil du téléphone et aperçu quand on partage un lien (WhatsApp, Messenger, réseaux sociaux)."""
    img = image or SITE_URL + "static/icones/og.jpg"
    return (ESPACE2_JS + f'<link rel="icon" href="{root}static/icones/favicon.svg" type="image/svg+xml"><link rel="apple-touch-icon" href="{root}static/icones/apple-touch-icon.png">'
            f'<link rel="manifest" href="{root}static/manifest.webmanifest"><meta name="theme-color" content="#12313B">' + APPLE_META +
            f'<meta property="og:type" content="website"><meta property="og:site_name" content="Dix Mille Escales"><meta property="og:locale" content="fr_FR">'
            f'<meta property="og:title" content="{E(titre)}"><meta property="og:description" content="{E(description)}">'
            f'<meta property="og:image" content="{E(img)}"><meta name="twitter:card" content="summary_large_image">')


def page(root, titre, description, corps, recherche=True, image=None):
    """Gabarit commun à toutes les pages générées. root = chemin relatif vers la racine du site."""
    rech = ('<form class="search" role="search" onsubmit="return false"><label for="q" class="vh">Chercher une ville</label>'
            '<input id="q" type="search" autocomplete="off" placeholder="Ville, pays, lieu, question…">'
            '<ul id="results"></ul></form>') if recherche else ""
    return f"""<!DOCTYPE html>
<html lang="fr"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>{E(titre)}</title><meta name="description" content="{E(description)}">{tetes(root, titre, description, image)}
{FONTS}<link rel="stylesheet" href="{root}static/style.css"></head>
<body data-root="{root}">
<a class="vh vh-focus" href="#contenu">Aller au contenu</a>
<header class="top"><div class="top-in"><a class="brand" href="{root}">{LOGO}<span>Dix Mille Escales</span></a>
<nav class="nav-top" aria-label="Navigation principale"><a href="{root}pays/">Destinations</a><a href="{root}outils/">Préparer</a><a href="{root}premier-voyage/">Premier voyage</a><a href="{root}carnet/">Mon carnet</a></nav>{rech}
<button type="button" class="theme-btn" id="theme-btn" aria-label="Changer le thème d’affichage">Thème : auto</button></div></header>
<main class="wrap" id="contenu">{corps}</main>
<footer class="foot" id="pied"><div class="in">{PROMO_VOISIN}<p class="foot-note"><span data-compteur>…</span> informations · mis à jour le <span data-maj>…</span> · <a href="{root}mentions-legales/">Mentions légales</a></p></div></footer>
<script src="{root}static/app.js"></script><script src="{root}static/fiche.js"></script>{_script_questions(root, corps)}<script src="{root}static/recherche.js"></script><script src="{root}static/lieux.js"></script><script src="{root}static/onglets.js"></script><script src="{root}static/carte.js"></script><script src="{root}static/carnet.js"></script><script src="{root}static/nav.js"></script><script src="{root}static/langue.js"></script><script src="{root}static/hors-ligne.js"></script></body></html>"""


def _script_questions(root, corps):
    """29/12/2026 (vitesse) : static/questions.js (≈ 210 Ko) n'est écrit que dans les pages qui ont une boîte à questions
    ou « Voir à une date passée » ; ailleurs (Outils, Carnet, Destinations, pays…) static/recherche.js le charge à la
    première question posée ou au premier toucher du champ de recherche."""
    if re.search(r'class="[^"]*\bquestions\b', corps) or "arch-passe" in corps or 'class="q-input' in corps:
        return f'<script src="{root}static/questions.js"></script>'
    return ""


SCRIPTS = ("app.js", "fiche.js", "questions.js", "recherche.js", "lieux.js", "onglets.js", "carte.js", "carnet.js", "nav.js", "langue.js", "hors-ligne.js")


def page_legere(root, titre, description, corps, image=None):
    """Gabarit minimal des fiches légères (plus de 60 000 pages) : l'en-tête, le pied de page, la boîte à questions et les
    scripts sont ajoutés dans le navigateur par static/leger.js. Environ 2,5 Ko de moins par page, soit plus de 150 Mo
    gagnés sur le site, sans aucune information en moins (le site doit rester sous 1 Go)."""
    return (f'<!DOCTYPE html><html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">'
            f'<title>{E(titre)}</title><meta name="description" content="{E(description)}">'
            + (f'<meta property="og:image" content="{E(image)}">' if image else "")  # le reste (icônes) est ajouté par static/leger.js : pages légères
            + f'<link rel="stylesheet" href="{root}static/style.css"></head>'
            f'<body data-root="{root}"><main class="wrap" id="contenu">{corps}</main><script src="{root}static/leger.js"></script></body></html>')


# Recherche universelle (demande de Pablo du 14/12/2026 : « une réponse à n'importe quoi ») : static/recherche.json
# (pays et leurs autres noms) et static/mots/xx.json.gz (index plein texte léger des textes rédigés : pour chaque mot,
# les 10 villes les plus peuplées dont la fiche le mentionne, par leur rang dans static/index.json). Chargés à la demande.
AUTRES_NOMS_PAYS = {"GB": ["Angleterre", "Grande-Bretagne", "Écosse", "Pays de Galles", "UK"], "US": ["USA", "Amérique", "Etats-Unis d'Amérique"],
                    "NL": ["Hollande"], "CZ": ["République tchèque"], "KR": ["Corée"], "AE": ["Dubaï émirats", "Emirats"], "RU": ["Russie"],
                    "MM": ["Birmanie"], "CI": ["Côte d'Ivoire"], "VN": ["Vietnam", "Viet Nam"], "CD": ["RDC"], "LK": ["Ceylan"], "MK": ["Macédoine"]}
MOTS_VIDES_TEXTE = set("""avec dans pour plus sont cette elle elles leur leurs nous vous mais comme tout tous toute toutes aussi bien encore
entre depuis sans sous chez donc alors avant apres pendant tres peut etre fait faire font sera seront avoir etait ainsi autre autres
quelques plusieurs chaque meme celle celui ceux dont lors vers selon notamment souvent environ moins deja ville villes votre vos
prevoyez pensez quand partir habitants habitant centre lieu lieux site sites peuvent permet offre propose proposent""".split())


def index_recherche(villes_idx, pays):
    import unicodedata
    def n_(t):
        t = unicodedata.normalize("NFKD", str(t)).encode("ascii", "ignore").decode().lower()
        return re.sub(r"[^a-z0-9]+", " ", t)
    codes = {v["pays"] for v in villes_idx}
    lp = []
    for cc, p_ in sorted(pays.items()):
        if cc not in codes or not p_.get("nom"):
            continue
        alts = [x for x in [p_.get("nom_en")] + AUTRES_NOMS_PAYS.get(cc, []) if x and x != p_["nom"]]
        lp.append([cc.lower(), p_["nom"], alts, p_.get("capitale", "")])
    ecrire("static/recherche.json", json.dumps({"pays": lp}, ensure_ascii=False, separators=(",", ":")))

    def textes(x):
        if isinstance(x, str):
            yield x
        elif isinstance(x, dict):
            for y in x.values():
                yield from textes(y)
        elif isinstance(x, list):
            for y in x:
                yield from textes(y)
    post, lus = {}, 0
    for pos, v in enumerate(villes_idx):
        red = lire(f"redaction/{v['id']}.json")
        if not red:
            continue
        lus += 1
        nomv = set(n_(v["nom"]).split())
        for w in set(re.findall(r"[a-z]{4,}", n_(" ".join(textes(red))))) - MOTS_VIDES_TEXTE - nomv:
            post.setdefault(w, []).append(pos)
    paquets = {}
    for w, l in post.items():
        if len(l) > max(300, lus // 12):  # mot trop courant : il ne distingue aucune ville
            continue
        l.sort(key=lambda i: -(villes_idx[i].get("population") or 0))
        paquets.setdefault(w[:2], {})[w] = l[:10]
    for cle, d in paquets.items():
        ecrire_gz(f"static/mots/{cle}.json.gz", d)
    print(f"Recherche universelle : {len(lp)} pays, {sum(len(d) for d in paquets.values())} mots indexés dans {lus} textes rédigés ({len(paquets)} fichiers).")


def script_leger():
    """static/leger.js : reconstruit dans le navigateur les parties communes des fiches légères (identiques à page())."""
    rech = ('<form class="search" role="search" onsubmit="return false"><label for="q" class="vh">Chercher une ville</label>'
            '<input id="q" type="search" autocomplete="off" placeholder="Chercher une ville"><ul id="results"></ul></form>')
    entete = (f'<a class="vh vh-focus" href="#contenu">Aller au contenu</a><header class="top"><div class="top-in"><a class="brand" href="__R__">{LOGO}<span>Dix Mille Escales</span></a>'
              '<nav class="nav-top" aria-label="Navigation principale"><a href="__R__pays/">Destinations</a><a href="__R__outils/">Préparer</a><a href="__R__premier-voyage/">Premier voyage</a><a href="__R__carnet/">Mon carnet</a></nav>'
              + rech + '<button type="button" class="theme-btn" id="theme-btn" aria-label="Changer le thème d’affichage">Thème : auto</button></div></header>')
    pied = ('<footer class="foot" id="pied"><div class="in">' + PROMO_VOISIN + '<p class="foot-note"><span data-compteur>…</span> informations · mis à jour le <span data-maj>…</span> · '
            '<a href="__R__mentions-legales/">Mentions légales</a></p></div></footer>')
    boite = BOITE_QUESTIONS.replace("{nom}", "__NOM__").replace("{slug}", "__SLUG__")
    fontes = FONTS
    # 02/12/2026 : les fiches légères n'avaient pas le relais vers les espaces 2 et 3 (ESPACE2_JS n'est que dans page()) :
    # test-espaces.yml voyait leurs fichiers lus sur le site principal et ne donnait jamais le feu vert. Relais installé ici,
    # avant le chargement de fiche.js et des autres scripts (ajoutés plus bas par ce même fichier).
    relais = ESPACE2_JS[len("<script>"):-len("</script>")]
    return ("/* Dix Mille Escales : parties communes des fiches légères (généré par build.py). */\n" + relais + "\n(function () {\n"
            f"  var r = document.body.getAttribute('data-root') || '', E = {json.dumps(entete, ensure_ascii=False)}, P = {json.dumps(pied, ensure_ascii=False)}, B = {json.dumps(boite, ensure_ascii=False)};\n"
            f"  document.head.insertAdjacentHTML('beforeend', {json.dumps(fontes, ensure_ascii=False)} + '<link rel=\"icon\" href=\"' + r + 'static/icones/favicon.svg\" type=\"image/svg+xml\"><link rel=\"apple-touch-icon\" href=\"' + r + 'static/icones/apple-touch-icon.png\"><link rel=\"manifest\" href=\"' + r + 'static/manifest.webmanifest\"><meta name=\"theme-color\" content=\"#12313B\">' + {json.dumps(APPLE_META)});\n"
            "  function esc(t) { return String(t).replace(/[&<>\"]/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '\"': '&quot;' }[c]; }); }\n"
            "  document.body.insertAdjacentHTML('afterbegin', E.replace(/__R__/g, r));\n"
            "  var dyn = document.getElementById('fiche-dyn'), h1 = document.querySelector('h1.city');\n"
            "  if (dyn) dyn.insertAdjacentHTML('afterend', B.replace(/__NOM__/g, esc(h1 ? h1.textContent.trim() : '')).replace(/__SLUG__/g, esc(dyn.getAttribute('data-slug') || '')));\n"
            "  var s = document.querySelector('script[src$=\"leger.js\"]');\n"
            "  (s || document.body.lastChild).insertAdjacentHTML('beforebegin', P.replace(/__R__/g, r));\n"
            f"  {json.dumps(list(SCRIPTS))}.forEach(function (n) {{ var x = document.createElement('script'); x.src = r + 'static/' + n; x.async = false; document.body.appendChild(x); }});\n"
            "})();\n")


def carte_lieux(v, lieux, rayon):
    """Petite carte SVG des lieux autour du centre-ville (sans fond de carte externe)."""
    if not lieux:
        return ""
    W = H = 600
    k = math.cos(v["lat"] * math.pi / 180)
    def xy(f):
        dx = (f["lon"] - v["lon"]) * 111.32 * k
        dy = (f["lat"] - v["lat"]) * 110.57
        return W / 2 + dx / rayon * (W / 2 - 20), H / 2 - dy / rayon * (H / 2 - 20)
    pts = []
    # 200 points suffisent pour l'aperçu (lieux célèbres et fiches les plus complètes d'abord) ; la carte interactive montre tout
    choisis = sorted(lieux, key=lambda f: (not (f.get("wikidata") or f.get("patrimoine_mondial")), -f.get("infos", 0)))[:200]
    for f in choisis:
        x, y = xy(f)
        if 0 <= x <= W and 0 <= y <= H:
            pts.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="4" fill="var(--{f["rubrique"]})" fill-opacity=".85">'
                       f'<title>{E(f["nom"])} · {E(f["type"])}</title></circle>')
    km = 1 if rayon <= 5 else 2
    barre = km / rayon * (W / 2 - 20)
    return (f'<figure class="placemap" style="margin:0"><svg viewBox="0 0 {W} {H}" role="img" aria-label="Carte des lieux recensés autour du centre de {E(v["nom"])}">'
            f'<circle cx="{W/2}" cy="{H/2}" r="{W/2-20}" fill="none" stroke="var(--grid)" stroke-width="1.5"/>'
            f'<circle cx="{W/2}" cy="{H/2}" r="{(W/2-20)/2}" fill="none" stroke="var(--grid)" stroke-dasharray="4 6"/>'
            + "".join(pts) +
            f'<circle cx="{W/2}" cy="{H/2}" r="7" fill="var(--buoy)" stroke="var(--ink)" stroke-width="2"/>'
            f'<line x1="24" y1="{H-24}" x2="{24+barre:.1f}" y2="{H-24}" stroke="var(--ink)" stroke-width="3"/>'
            f'<text x="24" y="{H-32}" font-family="system-ui" font-size="14" fill="var(--muted)">{km} km</text></svg>'
            '<figcaption class="legend"><span style="--c:var(--buoy)">Centre-ville</span><span style="--c:var(--voir)">À voir</span>'
            '<span style="--c:var(--manger)">Manger et boire</span><span style="--c:var(--dormir)">Dormir</span>'
            '<span style="--c:var(--faire)">Activités</span><span style="--c:var(--acheter)">Acheter</span></figcaption></figure>')


VILLE_EN_COURS = {}  # ville dont on fabrique la page (pour les liens d'avis)
DEPOT = os.environ.get("GITHUB_REPOSITORY", "pablopacaut17-sudo/dix-mille-escales")


def lien_avis(nom, ident, ville_nom, ville_slug):
    """Formulaire GitHub prérempli pour déposer un avis de lecteur (publié après approbation)."""
    from urllib.parse import quote
    corps = (f"Lieu : {nom}\nIdentifiant : {ident}\nVille : {ville_slug}\n\nNote (de 1 à 5) : \n\nVotre avis :\n\n\n"
             "Date de la visite (mois et année) : \n\n(Votre avis sera publié sur Dix Mille Escales après relecture. Restez courtois et factuel.)")
    return f"https://github.com/{DEPOT}/issues/new?title={quote('Avis – ' + nom + ' – ' + ville_nom)}&body={quote(corps)}"


def lien_maps(nom, ville_nom):
    from urllib.parse import quote
    return "https://www.google.com/maps/search/?api=1&query=" + quote(f"{nom} {ville_nom}")


def carac_txt(c_):
    """Dimensions et caractéristiques d'un lieu (Wikidata), en clair."""
    if not c_:
        return ""
    def m(x):
        return (str(round(x, 1)).replace(".", ",").replace(",0", "") if x < 100 else nombre(round(x))) + " m"
    def surf(x):
        return (str(round(x / 1e6, 2)).replace(".", ",") + " km²") if x >= 1e6 else (nombre(round(x / 1e4)) + " ha") if x >= 1e4 else nombre(round(x)) + " m²"
    def an(x):
        return f"{-x} av. J.-C." if x < 0 else str(x)
    p = []
    if c_.get("hauteur"): p.append("hauteur " + m(c_["hauteur"]))
    if c_.get("longueur"): p.append("longueur " + m(c_["longueur"]))
    if c_.get("largeur"): p.append("largeur " + m(c_["largeur"]))
    if c_.get("superficie"): p.append("superficie " + surf(c_["superficie"]))
    if c_.get("altitude") is not None and c_.get("altitude"): p.append("altitude " + m(c_["altitude"]))
    for k, lib in (("creation", "date"), ("debut", "début"), ("ouverture", "ouverture")):
        if c_.get(k):
            p.append(f"{lib} : {an(c_[k])}"); break
    if c_.get("architecte"): p.append("architecte : " + ", ".join(c_["architecte"]))
    if c_.get("style"): p.append("style : " + ", ".join(c_["style"]))
    if c_.get("visiteurs_an"): p.append(f'{nombre(c_["visiteurs_an"])} visiteurs par an')
    if c_.get("protection"): p.append("protection : " + ", ".join(c_["protection"]))
    return " · ".join(p)


def note_fr(x):
    return str(round(x, 1)).replace(".", ",")


# Notoriété d'un lieu à voir (demande de Pablo du 14/12/2026 : « à Prague, que des musées ») : les lieux gardés et montrés
# d'abord ne sont plus les fiches OpenStreetMap les plus remplies (souvent des musées, avec horaires et site), mais les plus
# connus : patrimoine mondial, fiche Wikidata, nombre de Wikipédia (« n », robot Notoriété), citation Wikivoyage, nom
# traduit en français ; plaques et pavés de mémoire sans fiche Wikidata en dernier. Même logique que static/visite.js.
TYPES_BAS = {"Galerie": -18, "Musée": -6, "Mémorial": -30}


def auteur_photo(a):
    """31/12/2026 (feuille de route) : crédit photo affiché comme une adresse web (Montréal : « https://www.pxfuel.com/ ») :
    on montre le nom du site (« pxfuel.com »), et « auteur inconnu » pour un crédit vide ou « unknown »."""
    a = re.sub(r"\s+", " ", str(a or "")).strip()
    if not a or re.fullmatch(r"(?i)(unknown|inconnu|unknown author|auteur inconnu|anonymous|anonyme)( author)?", a):
        return "auteur inconnu"
    m_ = re.fullmatch(r"(?i)(?:https?://)?(?:www\.)?([a-z0-9.-]+\.[a-z]{2,})(?:/\S*)?", a)
    return m_.group(1) if m_ else a


def sepultures_html(sep):
    """02/01/2027 : lieux de sépulture de la ville et personnalités qui y reposent (Wikidata, CC0)."""
    h = ""
    for l in sep[:6]:
        ps = l.get("personnes") or []
        vie = lambda x: f' <small>({x["n"] if x.get("n") is not None else "?"}-{x["d"] if x.get("d") is not None else "?"})</small>' if x.get("n") is not None or x.get("d") is not None else ""
        h += (f'<p class="lead"><b><a href="https://www.wikidata.org/wiki/{E(l["q"])}" rel="noopener" target="_blank">{E(l["nom"][:1].upper() + l["nom"][1:])}</a></b>'
              f' : {l.get("nb", len(ps))} personnalité{"s" if l.get("nb", len(ps)) > 1 else ""} connue{"s" if l.get("nb", len(ps)) > 1 else ""} y repose{"nt" if l.get("nb", len(ps)) > 1 else ""}, dont '
              + ", ".join(f'<a href="https://fr.wikipedia.org/wiki/Special:GoToLinkedPage/frwiki/{E(x["q"])}" rel="noopener" target="_blank">{E(x["nom"])}</a>{vie(x)}' for x in ps[:8]) + ".</p>")
    return h + ('<p class="note">Source : Wikidata (CC0), propriété « lieu de sépulture » des personnalités présentes dans au moins 15 Wikipédia. '
                'Demandez « qui est enterré au… » ou « où est enterré… » dans la boîte à questions.</p>')


def tournages_html(tn):
    """02/01/2027 : films et séries tournés dans la ville ou dans un lieu précis tout près (Wikidata, CC0)."""
    h = ""
    for l in tn[:8]:
        os_ = l.get("oeuvres") or []
        n = l.get("nb", len(os_))
        an = lambda x: f' <small>({x["a"]})</small>' if x.get("a") else ""
        t = (f'Tournés dans la ville : {n} film{"s" if n > 1 else ""} ou série{"s" if n > 1 else ""} connu{"s" if n > 1 else ""}, dont ' if l.get("ville") else
             f'<b><a href="https://www.wikidata.org/wiki/{E(l["q"])}" rel="noopener" target="_blank">{E(l["nom"][:1].upper() + l["nom"][1:])}</a></b> : ')
        h += (f'<p class="lead">{t}'
              + ", ".join(f'<a href="https://fr.wikipedia.org/wiki/Special:GoToLinkedPage/frwiki/{E(x["q"])}" rel="noopener" target="_blank">{E(x["nom"])}</a>{an(x)}' for x in os_[:10]) + ".</p>")
    return h + ('<p class="note">Source : Wikidata (CC0), propriété « lieu de tournage » des films et séries présents dans au moins 15 Wikipédia. '
                'Demandez « films tournés à… » ou « où a été tourné… » dans la boîte à questions.</p>')


def paiements_txt(pm):
    """01/01/2027 : « carte ou téléphone : 98 % des adultes (2021) · carte : 68 % · 112 distributeurs pour 100 000 adultes »."""
    p = []
    if pm.get("numerique"):
        p.append(f'paiement par carte, téléphone ou virement : <b>{round(pm["numerique"][0])} %</b> des adultes ({E(pm["numerique"][1])})')
    if pm.get("carte"):
        p.append(f'achats en magasin par carte ou téléphone : {round(pm["carte"][0])} %')
    if pm.get("atm"):
        p.append(f'{nombre(round(pm["atm"][0]))} distributeurs pour 100 000 adultes')
    return maj(" · ".join(p))

def img_commons(u, alt):
    """Photo Commons (vignette 800 px du robot Photos) : 480 px sur téléphone, 800 px sur grand écran (21/12/2026, robot
    Vitesse : Lisala à 2,8 Mo sur téléphone à cause des photos)."""
    u = u or ""
    if "/800px-" in u and "upload.wikimedia.org" in u:
        p = u.replace("/800px-", "/480px-")
        return (f'<img src="{E(p)}" srcset="{E(p)} 480w, {E(u)} 800w" sizes="(max-width: 700px) 92vw, 420px" alt="{E(alt)}" '
                'loading="lazy" decoding="async">')
    return f'<img src="{E(u)}" alt="{E(alt)}" loading="lazy" decoding="async">'


def hero_srcset(u):
    """Photo de tête (Special:FilePath …?width=1600) : 960 px sur téléphone, 1 280 ou 1 600 px sur grand écran
    (29/12/2026, Finition et vitesse : jusqu'à 1,2 Mo pour la seule photo de Sarlat sur téléphone)."""
    if "Special:FilePath" in u and re.search(r"[?&]width=\d+", u):
        l = [re.sub(r"([?&]width=)\d+", lambda m: m.group(1) + str(w), u) + f" {w}w" for w in (960, 1280, 1600)]
        # séance 2 : les téléphones (2 ou 3 pixels par point) prenaient la 1 280 ou la 1 600 px ; « 320px » sur téléphone
        # leur fait prendre la 960 px (≈ 40 % de moins, encore nette sur l'écran d'un téléphone).
        return f' srcset="{E(", ".join(l))}" sizes="(max-width: 700px) 320px, 100vw"'
    return ""


def notoriete(f):
    s = 60 * bool(f.get("patrimoine_mondial")) + 25 * bool(f.get("wikidata")) + 25 * bool(f.get("wikivoyage"))
    s += min(45, (f.get("n") or 0) * 0.9) + 6 * bool((f.get("histoire") or {}).get("t"))
    s += TYPES_BAS.get(f.get("type"), 0) + (12 if f.get("type") == "Galerie" and f.get("wikidata") else 0)
    s -= 4 * max(0, (f.get("distance_km") or 0) - 2)
    return s


def specialites_site():
    """Spécialités à goûter (robot_specialites.py, Wikidata CC0) : les 12 plats et 6 boissons les plus connus de chaque pays,
    dans specialites.json.gz (≈ 100 Ko), chargé à la demande par static/visite.js (« que manger à X », onglet Manger)."""
    doc = lire("specialites.json", {}) or {}
    res = {}
    for cc, g in (doc.get("pays") or {}).items():
        e = {}
        for genre, n in (("plats", 12), ("boissons", 6)):
            l = sorted((g.get(genre) or {}).values(), key=lambda x: (-(x.get("n") or 0), x.get("nom", "")))[:n]
            if l:
                e[genre] = [{"nom": x["nom"], **({"desc": x["desc"]} if x.get("desc") else {})} for x in l]
        if e:
            res[cc] = e
    # 15/12/2026 (robot Explorateur : 404 sur chaque fiche tant que robot_specialites n'a rien rapporté) : fichier toujours écrit, même vide
    ecrire_gz("specialites.json.gz", res)
    print(f"Spécialités à goûter : {len(res)} pays.")


def liste_lieux(rub, items, niveau="phare"):
    # Repères : lieux célèbres, puis recommandés par Wikivoyage, puis notés par les lecteurs, puis les fiches les plus complètes
    items = sorted(items, key=lambda f: (not (f.get("wikidata") or f.get("patrimoine_mondial")), not f.get("wikivoyage"),
                                         -(f.get("avis_moy") or 0), -f["infos"], f["nom"]))
    def li(f):
        meta = " · ".join(x for x in (f["type"], f.get("cuisine"), (f["etoiles"] + " étoiles") if f.get("etoiles") else "",
                                      "payant" if f.get("payant") == "oui" else "gratuit" if f.get("payant") == "non" else "",
                                      "accessible en fauteuil" if f.get("fauteuil") == "oui" else "",
                                      "terrasse" if f.get("terrasse") == "oui" else "",
                                      f.get("vege", ""),  # végétarien / végan (OSM diet:*), 15/12/2026
                                      "chiens acceptés" + (" en terrasse" if f.get("chiens") == "en terrasse" else "") if f.get("chiens") in ("oui", "en terrasse") else "",
                                      f.get("enfants", ""),  # table à langer, chaises hautes, coin enfants (OSM), 29/12/2026
                                      "Wi-Fi payant" if f.get("wifi") == "payant" else "Wi-Fi" if f.get("wifi") == "oui" else "",
                                      "service d’urgences" if f.get("urgences") == "oui" else "") if x)
        reperes = []
        if f.get("wikidata") or f.get("patrimoine_mondial"):
            reperes.append("★ incontournable")
        if f.get("wikivoyage"):
            reperes.append("✓ recommandé par Wikivoyage")
        if f.get("avis_n"):
            reperes.append(f'{note_fr(f["avis_moy"])}/5 ({f["avis_n"]} avis de lecteurs)')
        meta_html = "".join(f'<span class="rep">{E(x)}</span>' for x in reperes) + "".join(f"<span>{E(x)}</span>" for x in meta.split(" · ") if x)
        infos = []
        if f.get("adresse"):
            infos.append(E(f["adresse"]))
        if f.get("horaires"):
            infos.append("Horaires : " + E(horaires_fr(f["horaires"])))
        liens = []
        if f.get("site", "").startswith("http"):
            liens.append(f'<a href="{E(f["site"])}" rel="nofollow noopener" target="_blank">Site</a>')
        if f.get("telephone"):
            liens.append(f'<a href="tel:{E(f["telephone"].replace(" ", ""))}">{E(f["telephone"])}</a>')
        _osm = str(f.get("id") or "")[4:].split("/")
        if len(_osm) == 2 and all(_osm):  # identifiant OSM « osm:type/numéro » ; les lieux d'autres sources (Wikidata…) n'ont pas de lien Carte
            liens.append(f'<a href="https://www.openstreetmap.org/{_osm[0]}/{_osm[1]}" rel="nofollow noopener" target="_blank">Carte</a>')
        vn, vs = VILLE_EN_COURS.get("nom", ""), VILLE_EN_COURS.get("slug", "")
        liens.append(f'<a href="{E(lien_maps(f["nom"], vn))}" rel="nofollow noopener" target="_blank">Avis et photos</a>')
        liens.append(f'<a href="#" class="donner-avis" data-n="{E(f["nom"])}" data-i="{E(f["id"])}" rel="nofollow">Donner mon avis</a>')  # formulaire fabriqué au clic
        plus = ""
        if f.get("wikivoyage"):
            plus += f'<div class="i wv">« {E(f["wikivoyage"])} » <small>(Wikivoyage)</small></div>'
        if f.get("histoire"):
            h_ = f["histoire"]
            ph = (h_.get("f") or {}).get("photo")
            if ph:
                plus += (f'<figure class="vignette">{img_commons(ph["u"], f["nom"])}'
                         f'<figcaption><a href="{E(ph["page"])}" rel="noopener" target="_blank">{E(auteur_photo(ph.get("a")))}{(" · " + E(ph["l"])) if ph.get("l") else ""}</a></figcaption></figure>')
            if h_.get("f"):
                plus += f'<div class="i carac">{E(carac_txt(h_["f"]))}</div>'
            if h_.get("r"):
                plus += (f'<details class="histoire"><summary>Histoire</summary><p>{E(h_["r"])}</p>'
                         f'<p><a href="https://fr.wikipedia.org/wiki/{E(h_["t"].replace(" ", "_"))}" rel="noopener" target="_blank">Lire l’article Wikipédia</a></p></details>')
        for a_ in (f.get("avis") or [])[:2]:
            plus += f'<div class="i avis-l">{a_["note"]}/5 · « {E(a_["texte"][:300])} » <small>{E(a_.get("date", ""))}</small></div>'
        return (f'<li data-type="{E(f["type"])}" style="--c:var(--{rub})"><h3>{E(f["nom"])}</h3><div class="m">{meta_html}</div>'
                + "".join(f'<div class="i">{x}</div>' for x in infos) + plus + f'<div class="i liens">{" ".join(liens)}</div></li>')
    visibles = items[:EN_LIGNE.get(niveau, 15)]
    html_ = f'<ul class="places" id="l-{rub}">' + "".join(li(f) for f in visibles) + "</ul>"
    if len(items) > len(visibles):
        html_ += (f'<button type="button" class="tout-voir" data-rub="{rub}" data-n="{len(items)}">Voir les {nombre(len(items))} adresses, '
                  f'avec recherche et filtres</button>')
    return html_


def infos_histoires(tous, ctx):
    """Informations apportées par l'histoire des lieux célèbres : résumé, photo, dimensions, date, architecte…"""
    n = 0
    for f in tous:
        h_ = ctx["histoires"].get(f.get("wikidata", "")) if f.get("wikidata") else None
        if isinstance(h_, dict):
            n += (1 if h_.get("r") else 0) + len(h_.get("f") or {})
    return n


MOIS_NUM = {m: i for i, m in enumerate(MOIS_LONG)}


def editions_html(eds):
    """« Éditions passées » d'un festival (les 5 dernières, la plus récente d'abord), archives du 08/12/2026."""
    if not eds:
        return ""
    l = sorted(eds, key=lambda x: (x[0], x[1] or ""))[-5:][::-1]
    return ('<span class="d">Éditions passées : ' + " ; ".join(E(edition_txt(x)) for x in l)
            + (f" (et {len(eds) - 5} plus anciennes)" if len(eds) > 5 else "") + "</span>")


LANGUE_WP = {"en": "anglais", "es": "espagnol", "de": "allemand", "it": "italien", "pt": "portugais", "nl": "néerlandais"}


def wikipedia_autre_html(v, wa):
    """Petites villes (08/12/2026) : résumé de l'article Wikipédia d'une autre langue quand il n'en existe pas en
    français (robot_encyclopedie.py, champ wikipedia_autre), présenté comme tel, avec sa source et sa licence."""
    lg = LANGUE_WP.get(wa.get("langue"), wa.get("langue", ""))
    return (f'<section class="block" id="wikipedia-autre"><h2>{E(v["nom"])} sur Wikipédia en {E(lg)}</h2>'
            f'<p class="lead">Il n’existe pas encore d’article sur {E(v["nom"])} dans Wikipédia en français ; voici le début de l’article en {E(lg)}.</p>'
            f'<blockquote lang="{E(wa.get("langue", ""))}"><p>{E(wa["resume"])}</p></blockquote>'
            f'<p class="note">Source : article « <a href="{E(wa["url"])}" rel="noopener" target="_blank">{E(wa.get("titre", ""))}</a> » de Wikipédia en {E(lg)}, '
            'sous licence <a href="https://creativecommons.org/licenses/by-sa/4.0/deed.fr" rel="noopener" target="_blank">CC BY-SA 4.0</a> (texte non traduit).</p></section>')


TITRES_WV_AUTRE = (("voir", "À voir"), ("faire", "À faire"), ("manger", "Où manger"), ("loger", "Où dormir"))


def wikivoyage_autre_html(v, g):
    """Petites villes (08/12/2026) : introduction et rubriques de l'article Wikivoyage d'une autre langue (robot_guides,
    champ « langue ») quand il n'existe pas d'article en français, présentées comme un texte non traduit."""
    lg = LANGUE_WP.get(g.get("langue"), g.get("langue", ""))
    secs = g.get("sections") or {}
    h = (f'<section class="block" id="wikivoyage-autre"><h2>{E(v["nom"])} sur Wikivoyage en {E(lg)}</h2>'
         f'<p class="lead">Wikivoyage en français n’a pas encore d’article sur {E(v["nom"])} ; voici des extraits du guide en {E(lg)}, écrit par des voyageurs.</p>')
    if g.get("intro"):
        h += f'<blockquote lang="{E(g.get("langue", ""))}"><p>{E(g["intro"])}</p></blockquote>'
    for k, t in TITRES_WV_AUTRE:
        x = secs.get(k)
        if isinstance(x, dict) and x.get("texte"):
            h += f'<h3>{t}</h3><blockquote lang="{E(g.get("langue", ""))}"><p>{E(x["texte"])}</p></blockquote>'
    return h + (f'<p class="note">Source : article « <a href="{E(g["url"])}" rel="noopener" target="_blank">{E(g.get("titre", ""))}</a> » de Wikivoyage en {E(lg)}, '
                'sous licence <a href="https://creativecommons.org/licenses/by-sa/4.0/deed.fr" rel="noopener" target="_blank">CC BY-SA 4.0</a> (texte non traduit).</p></section>')


def decouvertes(v, ctx):
    """Sections apportées par les nouveaux robots : photos de la ville (Wikimedia Commons), fêtes et festivals (Wikidata),
    réseaux de transport et libre-service (Mobility Database), sites et événements officiels (DATAtourisme, France).
    Renvoie le HTML (déjà échappé) et le nombre d'informations ajoutées. Volontairement compact : le site doit rester sous 1 Go."""
    h, infos, nom = [], 0, E(v["nom"])
    ph = (lire(f"photos/{v['id']}.json") or {}).get("photos", [])
    if ph:
        infos += len(ph) * 3
        # 08/12/2026 : petites villes sans photo dans leur catégorie Commons : photos géolocalisées prises à moins de 10 km,
        # présentées comme « aux alentours » avec leur distance (jamais comme des photos de la ville elle-même).
        alent = any("km" in x for x in ph)
        dist = lambda x: (f'<br><span class="d">Prise à {str(x["km"]).replace(".", ",")} km du centre de {nom}</span>' if x.get("km", 0) >= 0.5
                          else f'<br><span class="d">Prise à {nom}</span>' if "km" in x else "")
        h.append(f'<section class="block" id="photos-ville"><h2>{"Photos aux alentours de " if alent else "Photos de "}{nom}</h2><div class="galerie">'
                 + "".join(f'<figure>{img_commons(x["u"], x.get("t") or v["nom"])}'
                           f'<figcaption>{E(x.get("t", ""))}{dist(x)}<br><a href="{E(x["page"])}" rel="noopener" target="_blank">{E(x.get("a", ""))}'
                           f'{(" · " + E(x["l"])) if x.get("l") else ""}</a></figcaption></figure>' for x in ph)
                 + '</div><p class="note">Photos : Wikimedia Commons, sous licences libres (auteurs et licences indiqués sous chaque photo).'
                 + (' Aucune photo de la ville elle-même n’est classée sur Commons : ce sont des photos géolocalisées prises à moins de 10 km, '
                    'les plus proches d’abord.' if alent else '') + '</p></section>')
    dt = ctx["datatourisme"].get(str(v["id"])) or {}
    evts = dt.get("evenements", [])
    if evts:
        infos += sum(3 + (1 if x.get("d") else 0) + (1 if x.get("w") else 0) + (1 if x.get("a") else 0) for x in evts)
        lignes = "".join(f'<li><b>{E(x["n"])}</b><span class="d">{date_fr(x["du"])}'
                         + (f' au {date_fr(x["au"])}' if x.get("au") and x["au"] != x["du"] else "")
                         + (f' · {E(x["a"])}' if x.get("a") else "") + "</span>"
                         + (f'<span class="d">{E(x["d"])}</span>' if x.get("d") else "")
                         + (f'<span class="d"><a href="{E(x["w"])}" rel="noopener nofollow" target="_blank">Site</a></span>' if x.get("w") else "") + "</li>"
                         for x in evts)
        h.append(f'<section class="block" id="agenda"><h2>Agenda : les prochains événements à {nom}</h2><ul class="excursions">{lignes}</ul>'
                 '<p class="note">Source : DATAtourisme, données des offices de tourisme (Licence Ouverte). Dates à confirmer auprès des organisateurs.</p></section>')
    fetes = (lire(f"fetes/{v['id']}.json") or {}).get("fetes", [])
    fetes = [x for x in fetes if not re.search(r"\b(?:1[5-9]|20)\d\d\b", x.get("nom") or "")]  # éditions uniques (voir plus bas)
    if fetes:
        infos += sum(2 + sum(1 for k in ("desc", "site", "depuis", "mois") if x.get(k)) for x in fetes)
        # 29/12/2026 (relecture) : sous « Les rendez-vous qui reviennent chaque année », Biarritz listait « Championnat de France
        # d'échecs 1926 » ou « Championnat européen de snooker EBSA 1997 » : une édition unique (année dans le nom) n'y a pas sa place
        fetes = sorted(fetes, key=lambda x: (MOIS_NUM.get(x.get("mois", ""), 12), x["nom"]))
        lignes = "".join(f'<li><b>{E(x["nom"])}</b><span class="d">'
                         + " · ".join(y for y in ((E(maj(x["mois"])) if x.get("mois") else ""), (E(x["desc"]) if x.get("desc") else ""),
                                                  (f'depuis {E(x["depuis"])}' if x.get("depuis") else "")) if y)
                         + "</span>" + (f'<span class="d"><a href="{E(x["site"])}" rel="noopener nofollow" target="_blank">Site officiel</a></span>' if x.get("site") else "")
                         + editions_html(ctx.get("fetes_ed", {}).get(x.get("qid") or ""))
                         + "</li>" for x in fetes)
        n_ed = sum(len(ctx.get("fetes_ed", {}).get(x.get("qid") or "") or []) for x in fetes)
        infos += 3 * n_ed
        h.append(f'<section class="block" id="fetes"><h2>Fêtes et festivals de {nom}</h2><p class="lead">Les rendez-vous qui reviennent chaque année.</p>'
                 f'<ul class="excursions">{lignes}</ul><p class="note">Source : Wikidata (CC0).'
                 + (' Éditions passées : archives du guide (dates, numéro et fréquentation datés de Wikidata, gardés même quand la liste change). '
                    'Demandez par exemple « dates du festival en 2019 » dans la boîte à questions.' if n_ed else '') + '</p></section>')
    sites = dt.get("sites", [])
    if sites:
        infos += sum(2 + (1 if x.get("d") else 0) + (1 if x.get("w") else 0) + (1 if x.get("a") else 0) for x in sites)
        par_cat = {}
        for x in sites:
            par_cat.setdefault(x["c"], []).append(x)
        blocs = "".join(f'<h3>{E(cat)}</h3><ul class="excursions">'
                        + "".join(f'<li><b>{E(x["n"])}</b><span class="d">' + " · ".join(y for y in ((E(x["a"]) if x.get("a") else ""),
                                  (f'{str(x["km"]).replace(".", ",")} km du centre' if x.get("km") else "")) if y) + "</span>"
                                  + (f'<span class="d">{E(x["d"])}</span>' if x.get("d") else "")
                                  + (f'<span class="d"><a href="{E(x["w"])}" rel="noopener nofollow" target="_blank">Site</a></span>' if x.get("w") else "")
                                  + "</li>" for x in l) + "</ul>" for cat, l in par_cat.items())
        h.append(f'<section class="block" id="office-tourisme"><h2>Sélection des offices de tourisme</h2><p class="lead">Musées, patrimoine, '
                 f'nature et visites autour de {nom}, d’après les offices de tourisme.</p>{blocs}'
                 '<p class="note">Source : DATAtourisme, base nationale des données touristiques (Licence Ouverte).</p></section>')
    rs = ctx["reseaux"].get(str(v["id"]), [])
    if rs:
        infos += len(rs) * 3
        tc = [x for x in rs if x["t"] == "gtfs"]
        ls = [x for x in rs if x["t"] == "gbfs"]
        corps_ = ""
        if tc:
            corps_ += ('<h3>Réseaux de transport en commun</h3><ul>' + "".join(f'<li><b>{E(x["e"])}</b>{(" · " + E(x["n"])) if x.get("n") else ""}'
                                                                              f'{" · réseau officiel" if x.get("o") else ""}</li>' for x in tc) + "</ul>")
        if ls:
            corps_ += ('<h3>Vélos et trottinettes en libre-service</h3><ul>' + "".join(f'<li><b>{E(x["e"])}</b>{(" · " + E(x["n"])) if x.get("n") else ""}</li>' for x in ls) + "</ul>")
        h.append(f'<section class="block" id="reseaux"><h2>Se déplacer à {nom} : réseaux et libre-service</h2>{corps_}'
                 '<p class="note">Source : Mobility Database (MobilityData). Horaires, tarifs et applications : voir le site de chaque exploitant.</p></section>')
    return "".join(h), infos


MOTS_LIEN = {"de", "du", "des", "la", "le", "les", "l", "d", "et", "a", "au", "aux", "en", "sur", "sous", "the", "of"}


def noms_francais(villes):
    """Nom français des villes (robot_noms, libellé Wikidata) : « Pise » au lieu de « Pisa ». Le nom choisi à la main
    (NOMS_FR de robot_villes) reste prioritaire. Par prudence, le nom n'est pris que s'il est en alphabet latin et
    qu'il ressemble au nom actuel ou figure parmi ses autres noms ; l'ancien nom reste trouvable par la recherche."""
    import unicodedata
    def n(t):
        return re.sub(r"[^a-z]", "", unicodedata.normalize("NFKD", t).encode("ascii", "ignore").decode().lower())
    table = (lire_gz("noms.json.gz") or {}).get("villes", {})
    latin = re.compile(r"^[A-Za-zÀ-ÖØ-öø-ÿĀ-ž' .\-]+$")
    k = 0
    for v in villes:
        x = table.get(str(v["id"]))
        if not x or not x[1] or v["nom"] != v.get("nom_local"):
            continue
        fr = re.sub(r"\s*\(.*\)$", "", x[1]).strip()
        if not fr or fr == v["nom"] or len(fr) > 40 or not latin.match(fr):
            continue
        if re.match(r"(place|rue|avenue|boulevard|square|gare|parc|pont) ", fr, re.I):
            continue  # place ou rue qui partage l'identifiant GeoNames (« Paris 09 Opéra » → « place de l'Opéra », 01/12/2026)
        if n(fr) in {n(a) for a in v.get("alts", [])} or n(fr)[:3] == n(v["nom"])[:3]:
            v["alts"] = [v["nom"]] + [a for a in v.get("alts", []) if a != fr]
            v["nom"] = fr
            k += 1
    return k


# Détecteur de chiffres aberrants : Wikidata contient parfois des erreurs de saisie (un musée à 281 millions de
# visiteurs, une place de 25 000 km², une date de création en 9999). Une valeur impossible est retirée avant
# publication : mieux vaut ne rien afficher qu'un chiffre faux.
BORNES = {"hauteur": (0.5, 900), "longueur": (0.05, 25_000_000), "largeur": (0.05, 2_000_000), "superficie": (1, 1e12),
          "altitude": (-450, 8849), "visiteurs_an": (1, 120_000_000), "capacite": (1, 400_000), "frequentation": (1, 2_000_000_000)}
DOMAINE = re.compile(r"^(?:www\.)?[a-z0-9][a-z0-9-]*(?:\.[a-z0-9-]+)*\.[a-z]{2,}(?:[/?#]\S*)?$", re.I)

def reparer_site(s):
    """Adresses web d'OpenStreetMap réparables sans risque (robot de contrôle, « liens_mal_formes », 03/12/2026) :
    plusieurs adresses séparées par « ; » → la première ; « https://africacoffeeandtea com » → point oublié avant l'extension."""
    s = (s or "").strip()
    if ";" in s:
        s = s.split(";")[0].strip()
    m = re.match(r"^(https?://\S+|www\.\S+)\s(com|org|net|fr|de|it|es|uk|be|ch|ca|au|ro|ru|jp|br|pl|nl|info|co\.uk|com\.au)(/\S*)?$", s, re.I)
    if m:
        s = m.group(1) + "." + m.group(2) + (m.group(3) or "")
    return s
AV_JC = re.compile(r"(\d{1,4})\s*(?:av\.?\s*J\.?-?C\.?|avant J(?:ésus)?\.?-?C(?:hrist)?\.?|av\. notre ère|avant notre ère)", re.I)
PAYS_PIEDS = {"US", "PR", "GU", "VI", "AS", "MP", "UM", "LR", "MM", "GB", "CA", "BS", "BZ", "KY", "BM", "TC", "VG", "AG"}  # = robot_encyclopedie
BIO_PERSONNE = re.compile(r"^[^.]{0,250}?(,|\)) (né|née|nés|nées) (le |à |en |vers |dans |au |\d)")
BIO_LIEU = re.compile(r"^(musée|maison|statue|monument|mémorial|place|rue|avenue|tombe|tombeau|mausolée|église|chapelle|parc|jardin|"
                      r"square|pont|gare|école|lycée|collège|université|stade|théâtre|bibliothèque|fontaine|buste|cimetière|villa|"
                      r"château|palais|hôtel|centre|institut|salle)\b|museum", re.I)


def lire_json_config(nom):
    """Fichier du dépôt principal (data/), par exemple data/corrections.json ; {} s'il manque."""
    try:
        with open(os.path.join(RACINE, "data", nom), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


# Restes de la mise en page Wikipédia dans les extraits (chasseur d'erreurs, 29/11/2026) : « Portail des Philippines »,
# titre de section seul en dernière ligne (« Histoire »), lien d'image collé à la fin (« https://postimg.cc/… »).
WP_PORTAIL = re.compile(r"(?:\s*\n\s*|\s{2,}|(?<=[.!?])\s+)Portail (?:de la |de l[’']|des |du |de |d[’'])[^\n.]{1,60}\s*$")
WP_QUEUE = re.compile(r"(?<=[.!?»)])[ \t]*\n\s*(?:[A-ZÉÈÀÂÎÔ][\w’'-]*(?: [\w’'-]+){0,2}|https?://\S+)\s*$")


def nettoyer_wp(t, queue=True):
    """Retire de la fin d'un extrait Wikipédia les portails, un titre de section orphelin ou une adresse web seule
    (queue=False pour les sections, dont la dernière ligne peut être un élément de liste)."""
    if not isinstance(t, str):
        return t
    t0 = None
    while t0 != t:
        t0 = t
        t = WP_PORTAIL.sub("", t).rstrip()
        t = WP_QUEUE.sub("", t).rstrip() if queue else t
        t = re.sub(r"\s+https?://\S+$", "", t).rstrip() if re.search(r"[.!?»]\s+https?://\S+$", t) else t
    return t


# Pays où la « fondation » de Wikidata est presque toujours la création de la municipalité actuelle (chasseur d'erreurs,
# 29/11/2026 : 1 164 villes japonaises « fondées » en 1889 ou après une fusion de communes).
PAYS_MUNICIPAUX = {"JP", "KR", "CN", "TW", "HK", "MO", "VN", "TH", "PH", "ID", "IN",
                   # France, outre-mer et Europe : date au jour près = création ou fusion de la commune, ou quartier
                   # administratif (Dunkerque « 9 décembre 2010 », Mamoudzou « 31 mars 2011 », Marseille 1er « 1946 »)
                   # (chasseur d'erreurs, 01/12/2026)
                   "FR", "RE", "YT", "GP", "MQ", "GF", "PM", "BL", "MF", "NC", "PF", "WF", "IT", "ES", "PT", "DE",
                   "AT", "CH", "BE", "NL", "LU", "HU", "CZ", "SK", "PL", "UA", "TR", "SE", "GB"}

# Noms des jours fériés dans la boîte à questions et les fiches légères : le nom local en écriture coréenne,
# chinoise, arabe… (« 크리스마스 ») n'aide pas un lecteur francophone (chasseur d'erreurs, 29/11/2026).
FERIES_FR = {"new year's day": "Jour de l’an", "christmas day": "Noël", "christmas": "Noël", "lunar new year": "Nouvel An lunaire",
             "chinese new year": "Nouvel An chinois", "spring festival": "Fête du Printemps (Nouvel An chinois)",
             "labour day": "Fête du Travail", "labor day": "Fête du Travail", "may day": "Fête du Travail",
             "independence day": "Fête de l’indépendance", "national day": "Fête nationale", "good friday": "Vendredi saint",
             "easter sunday": "Pâques", "easter monday": "Lundi de Pâques", "ascension day": "Ascension", "whit monday": "Lundi de Pentecôte",
             "assumption day": "Assomption", "all saints' day": "Toussaint", "boxing day": "Lendemain de Noël",
             "children's day": "Fête des enfants", "constitution day": "Fête de la Constitution", "buddha's birthday": "Anniversaire de Bouddha",
             "mid-autumn festival": "Fête de la mi-automne", "dragon boat festival": "Fête des bateaux-dragons",
             "eid al-fitr": "Aïd el-Fitr", "eid al-adha": "Aïd el-Kébir", "islamic new year": "Nouvel An musulman",
             "memorial day": "Jour du souvenir", "liberation day": "Fête de la Libération", "republic day": "Fête de la République",
             "new year's eve": "Saint-Sylvestre", "christmas eve": "Veille de Noël", "epiphany": "Épiphanie", "corpus christi": "Fête-Dieu",
             "immaculate conception": "Immaculée Conception", "victory day": "Jour de la Victoire", "thanksgiving day": "Thanksgiving"}


# Alsace-Moselle (Bas-Rhin, Haut-Rhin, Moselle) : deux jours fériés de plus, le Vendredi saint et le 26 décembre
# (Saint-Étienne), absents de la liste nationale (Strasbourg, Metz, Colmar, Mulhouse… ; chasseur d'erreurs, 01/12/2026).
ALSACE_MOSELLE = re.compile(r"Bas-Rhin|Haut-Rhin|(?<!Meurthe-et-)\bMoselle\b")


def feries_alsace_moselle(feries):
    from datetime import date as _d, timedelta as _td
    jours = list(feries.get("jours") or [])
    for j in list(jours):
        if (j.get("nom") or "") == "Easter Monday":
            jours.append({"date": (_d.fromisoformat(j["date"]) - _td(3)).isoformat(), "nom": "Good Friday", "nom_local": "Vendredi saint (Alsace-Moselle)"})
        if j["date"][5:] == "12-25":
            jours.append({"date": j["date"][:5] + "12-26", "nom": "St. Stephen's Day", "nom_local": "Saint-Étienne (Alsace-Moselle)"})
    return dict(feries, jours=sorted(jours, key=lambda j: j["date"]))


def nom_ferie(j):
    """Nom local s'il s'écrit en alphabet latin, sinon traduction française (ou nom anglais suivi du nom local)."""
    loc, en = (j.get("nom_local") or "").strip(), (j.get("nom") or "").strip()
    if loc and all(ord(ch) < 0x370 or 0x1E00 <= ord(ch) <= 0x1EFF or ch in "’‘–—" for ch in loc):
        return loc
    fr = FERIES_FR.get(en.lower().replace("’", "'"))
    return fr or (f"{en} ({loc})" if en and loc else en or loc)


def est_biographie(h):
    """Résumé Wikipédia d'une personne (« X, né le 2 octobre 1869 à Porbandar… »), et non d'un lieu."""
    return isinstance(h, dict) and bool(BIO_PERSONNE.search((h.get("r") or "")[:300])) and not BIO_LIEU.search(h.get("t") or "")


_AGGLO = {}


_POP_HIST = {}


def populations(v, enc):
    """Habitants de la ville et de l'agglomération (demande de Pablo, 30/11/2026).
    Ville : Wikidata (datée) quand elle est cohérente avec GeoNames, sinon GeoNames (qui donne tantôt la commune,
    tantôt l'agglomération : Oslo 1 082 575 pour ≈ 711 000 habitants dans la commune).
    Agglomération : projection de l'ONU (World Urbanization Prospects, agglomérations de plus de 300 000 habitants,
    robot_agglomerations) ; à défaut, le chiffre GeoNames quand il dépasse nettement celui de la ville.
    Renvoie {"ville", "an", "agglo", "agglo_src"} (agglo = None si inconnue)."""
    if "villes" not in _AGGLO:
        d = lire("agglomerations.json") or {}
        _AGGLO.update(villes=d.get("villes") or {}, annee=d.get("annee"))
    pg, pv = v["population"], (enc or {}).get("population_ville") or {}
    serie = _POP_HIST.get(str(v["id"])) or []  # séries archivées (robot_archives_population.py), 07/12/2026
    if serie and (not isinstance(pv.get("n"), (int, float)) or (pv.get("an") or 0) < serie[-1][0]) and 0.15 * pg <= serie[-1][1] <= 1.2 * pg:
        pv = {"n": serie[-1][1], "an": serie[-1][0]}  # chiffre plus récent que celui de la fiche encyclopédique
    n = pv.get("n") if isinstance(pv.get("n"), (int, float)) else None
    if n and 0.15 * pg <= n <= 1.2 * pg and n >= 100:
        po = {"ville": int(n), "an": pv.get("an"), "agglo": None, "agglo_src": None}
    else:
        po = {"ville": pg, "an": None, "agglo": None, "agglo_src": None}
    onu = _AGGLO["villes"].get(str(v["id"]))
    if onu and onu.get("n", 0) > 1.1 * po["ville"]:
        po.update(agglo=round(onu["n"], -3), agglo_src=f"projection ONU {_AGGLO['annee']}" if _AGGLO.get("annee") else "ONU")
    elif po["ville"] != pg and pg > 1.2 * po["ville"]:
        po.update(agglo=round(pg, -3) if pg >= 10000 else pg, agglo_src="GeoNames")
    return po


def texte_population(po):
    # Chiffre d'avant 2000 (Ouzbékistan, Azerbaïdjan : recensement soviétique de 1989) : dit comme tel (08/12/2026)
    an_ = po.get("an")
    t = f'{nombre(po["ville"])} habitants' + ((f' ({an_}, dernier chiffre connu)' if isinstance(an_, int) and an_ < 2000 else f' ({an_})') if an_ else "")
    return t + (f', ≈ {nombre(po["agglo"])} avec l’agglomération' if po.get("agglo") else "")


def chiffres_plausibles(f):
    """Retire d'un dictionnaire de caractéristiques les valeurs impossibles ; renvoie le nombre de valeurs retirées."""
    if not isinstance(f, dict):
        return 0
    an, n = datetime.now().year, 0
    for k in list(f):
        v = f[k]
        if not isinstance(v, (int, float)) or isinstance(v, bool):
            continue
        b = BORNES.get(k)
        if (b and not b[0] <= v <= b[1]) or (k in ("creation", "ouverture", "debut") and (v > an or 0 <= v < 10)):
            del f[k]
            n += 1
    return n


def rattacher_celebres_proches(ctx, villes):
    """Lieu célèbre trouvé seulement dans les « alentours » d'une ville : rattaché à la ville du guide la plus proche
    (au moins 5 000 habitants) plutôt qu'à la première ville voisine lue. La cathédrale d'Amiens était donnée
    à Albert, à 28 km (chasseur d'erreurs, 01/12/2026)."""
    import math
    grille, par_slug = {}, {v["slug"]: v for v in villes}
    for v in villes:
        if v["population"] >= 5000:
            grille.setdefault((int(v["lat"] * 4), int(v["lon"] * 4)), []).append(v)
    n = 0
    for qid, (la, lo) in (ctx.get("_cel_pos") or {}).items():
        x = ctx["celebres"].get(qid)
        if not x or not x[2]:
            continue
        gi, gj = int(la * 4), int(lo * 4)
        cos = math.cos(math.radians(la))
        def d2(v):
            return (v["lat"] - la) ** 2 + ((v["lon"] - lo) * cos) ** 2
        proches = [v for di in (-1, 0, 1) for dj in (-1, 0, 1) for v in grille.get((gi + di, gj + dj), [])]
        if not proches:
            continue
        best = min(proches, key=d2)
        act = par_slug.get(x[0])
        # seulement quand la ville actuelle est loin (> 15 km) : Croke Park reste à Dublin, pas au quartier de Marino
        if act and d2(act) ** 0.5 * 111 <= 15:
            continue
        if best["slug"] != x[0] and (not act or d2(best) * 4 < d2(act)):
            ctx["celebres"][qid] = (best["slug"], best["nom"], True)
            n += 1
    print(f"Lieux célèbres des alentours rattachés à la ville la plus proche : {n}")


def index_celebres(ctx):
    """Index des lieux célèbres (titre de leur article Wikipédia en français), pour que la boîte à questions réponde
    à « hauteur de la tour Montparnasse » sans que la ville soit citée. Découpé par les deux premières lettres
    du premier mot du titre (petits fichiers chargés à la demande). Volontairement compact : titre, ville et
    quelques mesures seulement (le site doit rester sous 1 Go)."""
    import unicodedata
    paquets = {}
    chiffres = {x["q"]: x for x in (lire_gz("chiffres.json.gz") or {}).get("lieux", [])}

    def compact(m):
        m = dict(m)
        for k1, k2 in (("fr", "frequentation"), ("vi", "visiteurs_an"), ("ca", "capacite")):
            if k1 in m and not BORNES[k2][0] <= m[k1] <= BORNES[k2][1]:
                del m[k1]
                m.pop(k1 + "_an", None)
        return {k2: m[k1] for k1, k2 in (("fr", "fr"), ("fr_an", "fa"), ("vi", "vi"), ("vi_an", "va"), ("ca", "ca")) if m.get(k1)}
    for qid, (slug, ville, _) in ctx["celebres"].items():
        h_ = ctx["histoires"].get(qid) or {}
        titre = h_.get("t")
        if not titre:
            continue
        n = unicodedata.normalize("NFKD", titre).encode("ascii", "ignore").decode().lower()
        mots = [m for m in re.sub(r"[^a-z0-9]+", " ", n).split() if m not in MOTS_LIEN]
        if not mots or len("".join(mots)) < 4:
            continue
        f_ = h_.get("f") or {}
        mesures = {k[:2]: f_[k] for k in ("hauteur", "longueur", "superficie", "largeur", "altitude", "visiteurs_an") if isinstance(f_.get(k), (int, float))}
        for k in ("creation", "ouverture"):  # les deux : « construction 1887 · ouverture 1889 »
            if isinstance(f_.get(k), int):
                mesures[k[:2]] = f_[k]
        if f_.get("architecte"):
            mesures["ar"] = f_["architecte"][:2]
        ph_ = f_.get("photo") or {}
        if "File:" in (ph_.get("page") or ""):  # photo du lieu (Wikimedia Commons) : seul le nom du fichier, pour rester léger
            mesures["ph"] = ph_["page"].split("File:", 1)[1][:120]
        x_ = chiffres.pop(qid, None)
        if x_:
            mesures.update(compact(x_["m"]))
        paquets.setdefault(mots[0][:2], []).append([titre, slug, ville, mesures] if mesures else [titre, slug, ville])
    # Grands chiffres (robot_chiffres : fréquentation des gares et aéroports, visiteurs, capacité des stades) des lieux
    # qui n'ont pas encore leur histoire, sous leur nom et leurs autres noms français
    for x_ in chiffres.values():
        mesures = compact(x_["m"])
        # autres noms tout en capitales de plus de 4 lettres (« RIO DE JANEIRO », « HYDERABAD ») : ce sont les villes
        # desservies par les aéroports, pas des noms du lieu ; ils volaient la réponse à « hauteur de Rio Star à
        # Rio de Janeiro » ou « Bouddha de Hyderabad » (robot testeur, 05, 10 et 12/12/2026). Les codes OACI restent.
        autres = [a for a in x_.get("a", []) if not (a.isupper() and len(a.replace(" ", "")) > 4)]
        for nom in [x_["t"]] + autres:
            n = unicodedata.normalize("NFKD", nom).encode("ascii", "ignore").decode().lower()
            mots = [m for m in re.sub(r"[^a-z0-9]+", " ", n).split() if m not in MOTS_LIEN]
            if mots and len("".join(mots)) >= 4:
                paquets.setdefault(mots[0][:2], []).append([nom[:1].upper() + nom[1:], x_["s"], x_["v"], mesures])
    for cle, l in paquets.items():
        ecrire_gz(f"static/celebres/{cle}.json.gz", l)
    print(f"Index des lieux célèbres : {sum(len(l) for l in paquets.values())} lieux, {len(paquets)} fichiers.")


def maj_paris():
    """« jeudi 26 novembre 2026 à 8 h 03 » : date et heure de la publication, à l'heure de Paris."""
    from zoneinfo import ZoneInfo
    from datetime import datetime as dt_
    t = dt_.now(ZoneInfo("Europe/Paris"))
    jours = ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"]
    mois = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre", "novembre", "décembre"]
    return f"{jours[t.weekday()]} {t.day} {mois[t.month - 1]} {t.year} à {t.hour} h {t.minute:02d}"


LIENS_MORTS = set()



def finir_phrase(t):
    """Résumé coupé en plein milieu (« … en région Île-de-France » sans point) : on s'arrête à la dernière phrase
    complète s'il y en a une assez longue, sinon on ajoute le point final (765 résumés relevés par robot_controle)."""
    t = (t or "").strip()
    if len(t) <= 40 or re.search(r"[.!?»…)\]\"”]$", t):
        return t
    m = re.match(r"^(.*[.!?»])\s+[^.!?»]*$", t, re.S)
    return m.group(1) if m and len(m.group(1)) >= 80 else t + "."

NOTORIETE = None  # {Q: [nombre de Wikipédia, date]} : robot_notoriete.py (15/12/2026)


def lieux_ville(chemins):
    """Lit et fusionne les fichiers de lieux d'une ville (plusieurs robots ou régions peuvent l'avoir servie)."""
    global NOTORIETE
    if NOTORIETE is None:
        NOTORIETE = (lire("notoriete.json", {}) or {}).get("lieux") or {}
        print(f"Notoriété des lieux (nombre de Wikipédia) : {len(NOTORIETE)} identifiants.")
    res = _lieux_ville(chemins)
    if res and NOTORIETE:
        for x in res.get("lieux", []):
            n_ = NOTORIETE.get(x.get("wikidata") or "")
            if n_ and n_[0]:
                x["n"] = n_[0]
    return res


try:  # mêmes traductions que le robot Lieux (robots/robot_lieux.py, CUISINES)
    sys.path.insert(0, os.path.join(RACINE, "robots"))
    from robot_lieux import CUISINES as _CUI_FR
except Exception:
    _CUI_FR = {}
_CUI_RE = re.compile(r"\b(?:" + "|".join(re.escape(k.replace("_", " ")) for k in sorted(_CUI_FR, key=len, reverse=True) if k.isascii()) + r")\b") if _CUI_FR else re.compile(r"(?!)")
LIEUX_PAS_A_VOIR = re.compile(r"\b(?:centre de rétention|centre pénitentiaire|maison d.arrêt|maison centrale|établissement pénitentiaire|"
                              r"prison (?:de|d.|du|centrale)|commissariat|gendarmerie|hôtel de police|centre de détention|"
                              r"detention center|correctional|penitentiary|police station)\b", re.I)


LIEU_DEMO_ID = re.compile(r"^osm:(?:node|way|relation)/\d{1,2}$")
LIEU_DEMO_NOM = re.compile(r"\b(?:Exemple|Fictif|Fictive)\b")


def _lieux_ville(chemins):
    if not chemins:
        return None
    res = None
    for p in chemins:
        ouvrir = gzip.open if p.endswith(".gz") else open
        try:
            with ouvrir(p, "rt", encoding="utf-8") as f:
                d = json.load(f)
        except (OSError, ValueError):
            continue
        # Lieux trop loin de la ville (même règle que robot_controle : golfes, longs sentiers, point mal placé) : écartés
        r_, ra_ = d.get("rayon_km") or 10, d.get("rayon_alentours_km") or 50
        d["lieux"] = [x for x in d.get("lieux", []) if not isinstance(x.get("distance_km"), (int, float))
                      or x["distance_km"] <= (ra_ * 3 if x.get("rubrique") == "alentours"
                                              else r_ + 5 if x.get("rubrique") in ("manger", "acheter", "dormir")  # 15/12/2026 : marché à 43 km de São Paulo (robot Cohérence)
                                              else r_ * 2 + 10)]
        # 29/12/2026 (relecture) : « Centre de rétention administrative Paris 1 » proposé comme « Château » dans les idées
        # d'excursions de Paris (bâtiment dans un ancien fort) : lieux d'enfermement, de police ou militaires écartés des lieux à voir
        d["lieux"] = [x for x in d["lieux"] if not (x.get("rubrique") in ("voir", "alentours") and LIEUX_PAS_A_VOIR.search(x.get("nom") or ""))]
        # 02/01/2027 : « Belvédère Exemple », « Aire de jeux Exemple » (osm:node/4 et /7, lieux de démonstration de robot_lieux.py --demo)
        # trouvés dans les lieux EN LIGNE de Lisbonne : tout lieu de démonstration (identifiant OSM < 100 et nom « … Exemple / Fictif ») écarté
        d["lieux"] = [x for x in d["lieux"] if not (LIEU_DEMO_ID.match(str(x.get("id") or "")) and LIEU_DEMO_NOM.search(x.get("nom") or ""))]
        for x in d.get("lieux", []):
            if x.get("cuisine") and _CUI_RE.search(x["cuisine"]):  # cuisines relevées avant le 29/12/2026 restées en anglais
                x["cuisine"] = ", ".join(_CUI_FR.get(c.strip().replace(" ", "_"), c.strip()) for c in x["cuisine"].split(","))
            s_ = reparer_site(x.get("site"))
            if s_ and not s_.startswith("http") and DOMAINE.match(s_):
                x["site"] = s_ = "https://" + s_  # « www.statemuseumpa.org » : 22 000 sites sans « https:// » qui n'étaient pas affichés
            if s_.startswith("http") and " " in s_:
                x["site"] = s_ = re.sub(r"(?<=://)\s+|(?<=www\.)\s+", "", s_)  # « https://www. instagram.com/… »
            if s_ and not re.match(r"https?://[^\s/]+\.[^\s]+$", s_):
                x["site"] = s_ = ""  # courriel, téléphone ou nom pris pour un site (« alem-tejo@sapo.pt ») : lien cassé sur les pages des grandes villes
            if LIENS_MORTS and s_ in LIENS_MORTS:
                x["site"] = ""
        if res is None:
            res = d
            continue
        fusion = {x["id"]: x for x in res["lieux"]}
        fusion.update({x["id"]: x for x in d["lieux"]})
        res = dict(res, lieux=list(fusion.values()), date=max(res.get("date", ""), d.get("date", "")),
                   rayon_km=d.get("rayon_km") or res.get("rayon_km"), rayon_alentours_km=d.get("rayon_alentours_km") or res.get("rayon_alentours_km"))
    return res


INCONTOURNABLES = None  # {id GeoNames: {"date", "lieux": [[Q, nom, lat, lon, nb Wikipédia, type, classe]]}} : robot_incontournables.py
DIRECTIONS_ = ["au nord", "au nord-est", "à l’est", "au sud-est", "au sud", "au sud-ouest", "à l’ouest", "au nord-ouest"]


def _direction(v, lat, lon):
    t = math.pi / 180
    y = math.sin((lon - v["lon"]) * t) * math.cos(lat * t)
    x = math.cos(v["lat"] * t) * math.sin(lat * t) - math.sin(v["lat"] * t) * math.cos(lat * t) * math.cos((lon - v["lon"]) * t)
    return DIRECTIONS_[int(((math.degrees(math.atan2(y, x)) + 360) % 360 + 22.5) // 45) % 8]


def ajouter_incontournables(v, rubs):
    """Lieux très connus (Wikidata, robot Incontournables, 15/12/2026 : pont Charles, place de la Vieille-Ville et Týn à
    Prague, Fushimi Inari à Kyoto) ajoutés à « À voir » quand OpenStreetMap ne les a pas. Un lieu OSM de même identifiant
    Wikidata, ou de même nom à moins de 300 m, est gardé et reçoit la notoriété (n). Les tronçons OSM d'une même rue
    (même identifiant Wikidata) ne comptent qu'une fois dans « À voir »."""
    global INCONTOURNABLES
    if INCONTOURNABLES is None:
        INCONTOURNABLES = (lire("incontournables.json", {}) or {}).get("villes") or {}
        print(f"Incontournables (Wikidata) : {len(INCONTOURNABLES)} villes relevées.")
    e = INCONTOURNABLES.get(str(v["id"]))
    if not e or not e.get("lieux"):
        return rubs
    if rubs is None:
        rubs = {"date": e.get("date", ""), "rayon_km": 3, "rayon_alentours_km": 30, "lieux": []}
    lieux = rubs.setdefault("lieux", [])
    par_q, vus_q = {}, set()
    garde = []
    for x in lieux:  # rues découpées en tronçons : un seul « À voir » par identifiant Wikidata
        q = x.get("wikidata")
        if q and x.get("rubrique") == "voir":
            if q in vus_q:
                continue
            vus_q.add(q)
        garde.append(x)
        if q:
            par_q.setdefault(q, []).append(x)
    lieux[:] = garde

    global PAYS_LANGUES
    if PAYS_LANGUES is None:
        PAYS_LANGUES = {k: x.get("langues") or [] for k, x in (lire("pays.json", {}) or {}).items()}
    francophone = "français" in PAYS_LANGUES.get(v.get("pays"), ["français"])

    def nrm(t):
        import unicodedata
        t = unicodedata.normalize("NFKD", t or "").encode("ascii", "ignore").decode().lower()
        return re.sub(r"[^a-z0-9]+", " ", t).strip()
    voir = [x for x in lieux if x.get("rubrique") in ("voir", "alentours") and isinstance(x.get("lat"), (int, float))]
    ajoutes = 0
    # 21/12/2026 : bâtiments détruits, entités disparues, marques et œuvres exposées dans un musée écartés (mêmes règles que
    # robot_incontournables.py, appliquées ici aux relevés faits avant la correction)
    releves = _oeuvres_au_musee([x for x in e["lieux"] if not _DISPARUS.search(x[6] or "")])
    # 29/12/2026 : « Université pontificale catholique de Valparaíso » était gardée comme « Pont » (le mot « pont » dans
    # « pontificale ») et passait en tête des incontournables : universités écartées, type « Pont » seulement pour un vrai pont
    # (même correction dans robot_incontournables.py ; s'applique aux relevés faits avant)
    releves = [x if x[5] != "Pont" or re.search(r"\bpont\b|\bponts\b|bridge", (x[6] or "") + " " + (x[1] or ""), re.I)
               else x[:5] + ["Site à voir"] + x[6:] for x in releves if not re.search(r"universit|école|school|college", x[6] or "", re.I)]
    # 21/12/2026 : notoriété empruntée. Un lieu OSM dont l'étiquette wikidata vise une espèce, une organisation ou un concept
    # (enclos « pandy červené » du zoo de Prague → panda roux, n = 112 ; chapelle mormone → l'Église elle-même, n = 93) passait
    # devant le pont Charles. Le robot Incontournables a relevé TOUS les lieux géolocalisés de ce rayon au-dessus du seuil :
    # un identifiant plus connu que le seuil mais absent de son relevé n'est pas un lieu d'ici (ou pas une visite) → n plafonné.
    rayon_i = {"phare": 15, "intermediaire": 12}.get(v.get("niveau"), 8)
    # seuils du robot : 12 / 12 / 10 Wikipédia jusqu'à la version 2, 12 / 8 / 5 depuis la version 3 (29/12/2026)
    seuil_i = min(x[4] for x in e["lieux"]) if len(e["lieux"]) >= 120 else (
        {"phare": 12, "intermediaire": 8}.get(v.get("niveau"), 5) if (e.get("v") or 1) >= 3 else {"phare": 12, "intermediaire": 12}.get(v.get("niveau"), 10))
    connus_q = {x[0] for x in e["lieux"]}
    for x in lieux:
        if x.get("wikidata") and x["wikidata"] not in connus_q and (x.get("n") or 0) > seuil_i \
                and (x.get("distance_km") or 0) <= rayon_i - 1 and x.get("rubrique") in ("voir", "alentours"):
            x["n"] = seuil_i  # plafonné au seuil du relevé : il garde un peu de notoriété mais ne passe plus devant les vrais incontournables
    for q, nom, lat, lon, n, typ, _cl in releves:
        if par_q.get(q):
            for x in par_q[q]:
                x["n"] = max(x.get("n") or 0, n)
                if x.get("rubrique") == "voir" and re.search(r"[\u3040-\u30ff\u4e00-\u9fff\u0400-\u04ff\u0600-\u06ff]", x.get("nom", "")) \
                        and not re.search(r"[\u3040-\u30ff\u4e00-\u9fff\u0400-\u04ff\u0600-\u06ff]", nom):
                    x["nom_local"], x["nom"] = x["nom"], nom  # 金閣寺 → « Kinkaku-ji » (nom français ou anglais de Wikidata)
                elif x.get("rubrique") == "voir" and not francophone and n >= 20 and nom and nom[:1] and not re.match(r"^Q\d+$", nom) \
                        and not x.get("nom_local") and not (set(nrm(nom).split()) & set(nrm(x.get("nom")).split()) - _PETITS_MOTS):  # aucun mot commun : nom local
                    # 21/12/2026 : « Matka Boží před Týnem » → « Église de Notre-Dame de Týn » (nom français de Wikidata, lieux très
                    # connus des pays non francophones ; le nom local reste affiché à côté)
                    x["nom_local"], x["nom"] = x["nom"], nom[:1].upper() + nom[1:]
            continue
        n_ = nrm(nom)
        proche = next((x for x in voir if nrm(x.get("nom")) == n_ and dist((lat, lon), (x["lat"], x["lon"])) < 0.3), None)
        if proche:
            proche.setdefault("wikidata", q)
            proche["n"] = max(proche.get("n") or 0, n)
            continue
        d_ = dist((v["lat"], v["lon"]), (lat, lon))
        # « À voir » dans le cercle de la ville, ou jusqu'à 10 km pour les très connus (≥ 20 Wikipédia : Fushimi Inari à 6 km
        # de Kyoto) ; au-delà, « Aux alentours » (visite.js les reprend dans les itinéraires s'ils sont très connus)
        rub_ = "voir" if d_ <= (rubs.get("rayon_km") or 3) or (n >= 20 and d_ <= 10) else "alentours"
        lieux.append({"id": "wd" + q, "nom": nom[:1].upper() + nom[1:], "type": typ, "rubrique": rub_, "lat": lat, "lon": lon,
                      "distance_km": round(d_, 1), "direction": _direction(v, lat, lon), "wikidata": q, "n": n,
                      "infos": 5, "source": "Wikidata"})
        ajoutes += 1
    if ajoutes:
        CTX_INCONT[0] += 1
        CTX_INCONT[1] += ajoutes
    return rubs


_DISPARUS = re.compile(r"(détruit|destroyed|démoli|demolished|disparu|defunct|former\b|ancien(ne)? (bâtiment|édifice|palais|château|église)|"
                       r"haute couture|fashion house|maison de couture|\bmarque\b|\bbrand\b|œuvre d'art|work of art|artwork|tableau|painting|"
                       r"peinture|entité territoriale)", re.I)  # copie de robots/robot_incontournables.py (DISPARUS)


def _oeuvres_au_musee(res):
    """Statue ou sculpture à moins de 150 m d'un musée plus connu qu'elle (Vénus de Milo dans le Louvre) : écartée."""
    musees = [x for x in res if x[5] == "Musée"]
    return [x for x in res if not (re.search(r"statue|sculpture", x[6] or "", re.I) and
                                   any(m[4] >= x[4] and abs(m[2] - x[2]) < 0.00135 and abs(m[3] - x[3]) < 0.0019 for m in musees))]


BAIGNADE = None  # robot_baignade.py (21/12/2026) : {"sites": [[nom, lat, lon, qualité, commune, type]], "lien"}


def baignade_proche(v, ctx):
    """Sites de baignade classés à moins de 10 km du centre (France et outre-mer), les plus proches d'abord :
    [nom, qualité, km, type d'eau, commune]."""
    global BAIGNADE
    if v.get("pays") not in ("FR", "GP", "MQ", "GF", "RE", "YT", "PM", "BL", "MF"):
        return []
    if BAIGNADE is None:
        BAIGNADE = lire("baignade.json", {}) or {}
        BAIGNADE["_grille"] = {}
        for x in BAIGNADE.get("sites", []):
            BAIGNADE["_grille"].setdefault((int(x[1] * 10), int(x[2] * 10)), []).append(x)
    g = BAIGNADE.get("_grille") or {}
    i, j = int(v["lat"] * 10), int(v["lon"] * 10)
    res = []
    for a in range(i - 2, i + 3):
        for b in range(j - 2, j + 3):
            for x in g.get((a, b), []):
                d_ = dist((v["lat"], v["lon"]), (x[1], x[2]))
                if d_ <= 10:
                    res.append([x[0], x[3], round(d_, 1), x[5], x[4]])
    res.sort(key=lambda r: r[2])
    return res[:12]


_PETITS_MOTS = {"de", "la", "le", "les", "du", "des", "d", "l", "et", "a", "en"}
PAYS_LANGUES = None  # code pays → langues (data/pays.json), pour les noms français des incontournables (21/12/2026)
CTX_INCONT = [0, 0]  # villes complétées, lieux ajoutés (bilan du build)
SPEC_LOCALES = None  # grille 1° × 1° des plats et boissons à lieu d'origine connu (robot_specialites.py, « locales »)


def specialites_locales(v):
    """Spécialités régionales ou de la ville (15/12/2026) : plats et boissons dont le lieu d'origine (Wikidata P1071, P2341,
    P131) est à moins de 30 km de la ville (lieu de moins de 2 000 km², une ville) ou de 150 km (une région). Le lieu
    d'origine est toujours affiché : jamais un plat d'une région présenté comme celui de la ville."""
    global SPEC_LOCALES
    if SPEC_LOCALES is None:
        SPEC_LOCALES = {}
        for q, e in ((lire("specialites.json", {}) or {}).get("locales") or {}).items():
            for lieu, la, lo, aire in e.get("origines") or []:
                if aire > 50000:
                    continue  # Belgique, Maghreb, Québec… : un pays ou une grande région, déjà couverts par les spécialités du pays
                SPEC_LOCALES.setdefault((int(la // 1), int(lo // 1)), []).append((la, lo, aire, lieu, q, e))
        print(f"Spécialités régionales : {sum(len(x) for x in SPEC_LOCALES.values())} lieux d'origine.")
    if not SPEC_LOCALES:
        return []
    res, vus = [], set()
    i0, j0 = int(v["lat"] // 1), int(v["lon"] // 1)
    for i in range(i0 - 2, i0 + 3):
        for j in range(j0 - 2, j0 + 3):
            for la, lo, aire, lieu, q, e in SPEC_LOCALES.get((i, j), ()):
                if q in vus:
                    continue
                d_ = dist((v["lat"], v["lon"]), (la, lo))
                ville_ = 0 < aire < 2000
                if d_ <= (30 if ville_ else 15 if not aire else 150):  # superficie inconnue (« Chine », « Europe centrale ») : 15 km seulement
                    vus.add(q)
                    res.append((0 if ville_ and d_ <= 30 else 1, -(e.get("n") or 0), {"nom": e["nom"], "lieu": lieu,
                                **({"desc": e["desc"]} if e.get("desc") else {}), **({"ici": 1} if ville_ and d_ <= 15 else {})}))
    res.sort(key=lambda x: (x[0], x[1]))
    return [x[2] for x in res[:8]]


ARCH_JOURS = 7  # « Le temps des derniers jours » : jours d'archives montrés sur chaque fiche


def archives_meteo():
    """Archives météo (branche « archives », copiées dans DONNEES/archives par la publication) :
    les ARCH_JOURS derniers jours par ville (identifiant GeoNames) et le décompte de toutes les archives (compte.json,
    tenu par robot_archives_meteo.py, complété par les fichiers présents). Règle de Pablo du 05/12/2026 : toute donnée
    archivée doit pouvoir être lue sur le site et être comptée."""
    base = os.path.join(DONNEES, "archives", "meteo")
    par_ville, compte = {}, {}
    try:
        compte = {k: int(x) for k, x in (json.load(open(os.path.join(base, "compte.json"))) or {}).items()}
    except (OSError, ValueError, TypeError, AttributeError):
        pass
    fichiers = []
    if os.path.isdir(base):
        for an in sorted(os.listdir(base)):
            if os.path.isdir(os.path.join(base, an)):
                fichiers += [os.path.join(base, an, fn) for fn in sorted(os.listdir(os.path.join(base, an))) if fn.endswith(".json.gz")]
    for chemin in sorted(fichiers, key=os.path.basename)[-ARCH_JOURS:]:
        try:
            with gzip.open(chemin, "rt", encoding="utf-8") as fh:
                j = json.load(fh)
        except (OSError, ValueError):
            continue
        champs, jour = j.get("champs") or [], j.get("jour") or os.path.basename(chemin)[:10]
        stations = j.get("stations") or {}  # villes complétées par une station NOAA (robot_archives_noaa.py)
        noms = j.get("noms") or {}  # format compact du rattrapage : stations[ville] = [station, km], noms[station] = nom
        stations = {g: (st + [noms.get(st[0], st[0])] if len(st) == 2 else st) for g, st in stations.items()}
        compte.setdefault(jour, len(j.get("villes") or {}) * len(champs))
        for gid, val in (j.get("villes") or {}).items():
            x = dict(zip(champs, val))
            if x.get("tmax_c") is None or x.get("tmin_c") is None:
                continue
            par_ville.setdefault(gid, []).append({"date": jour, "max": x["tmax_c"], "min": x["tmin_c"], "pluie": x.get("pluie_mm"),
                                                   "vent": x.get("vent_max_kmh"), "soleil": x.get("soleil_h"),
                                                   **({"station": f"{stations[gid][2]} ({str(stations[gid][1]).replace('.', ',')} km)"}
                                                      if len(stations.get(gid) or []) >= 3 else {})})
    return par_ville, {"jours": len(compte), "informations": sum(compte.values()), "dernier": max(compte) if compte else "",
                       "premier": min(compte) if compte else ""}


def archives_air(jours=7):
    """Archives de la qualité de l'air (robot_archives_air.py, branche « archives », copiées dans DONNEES/archives/air) :
    {id: [[horodatage, indice, pm25], …]} des `jours` derniers jours, et nombre total de relevés gardés."""
    base = os.path.join(DONNEES, "archives", "air")
    res, n = {}, 0
    try:
        n = int(json.load(open(os.path.join(base, "compte.json"), encoding="utf-8")).get("releves") or 0)
    except (OSError, ValueError, TypeError, AttributeError):
        pass
    limite = (date.today() - timedelta(days=jours)).isoformat()
    fichiers = sorted(f for f in os.listdir(base) if f.endswith(".json.gz")) if os.path.isdir(base) else []
    for fn in fichiers[-2:]:
        try:
            with gzip.open(os.path.join(base, fn), "rt", encoding="utf-8") as fh:
                vil = json.load(fh).get("villes") or {}
        except (OSError, ValueError):
            continue
        for gid, l in vil.items():
            res.setdefault(gid, []).extend(x for x in l if x[0][:10] >= limite)
    return {g: sorted(l) for g, l in res.items() if l}, n


SEISME_KM, SEISME_RECENT_KM, VOLCAN_KM = 300, 250, 150  # rayons de recherche autour de chaque ville


def archives_risques():
    """Séismes (robot_seismes.py, USGS, domaine public) et volcans (robot_volcans.py, Wikidata CC0), branche « archives »
    copiée dans DONNEES/archives/{seismes,volcans} : index par case de 1° × 1° pour la recherche autour des villes."""
    grille_s, grille_v, n_s, n_v = {}, {}, 0, 0
    try:
        with gzip.open(os.path.join(DONNEES, "archives", "seismes", "catalogue.json.gz"), "rt", encoding="utf-8") as f:
            for sid, s in (json.load(f).get("seismes") or {}).items():
                grille_s.setdefault((math.floor(s[1]), math.floor(s[2])), []).append(s)
                n_s += 1
    except (OSError, ValueError, TypeError, IndexError):
        pass
    try:
        with gzip.open(os.path.join(DONNEES, "archives", "volcans", "volcans.json.gz"), "rt", encoding="utf-8") as f:
            for q, x in (json.load(f).get("volcans") or {}).items():
                grille_v.setdefault((math.floor(x["lat"]), math.floor(x["lon"])), []).append(x)
                n_v += 1
    except (OSError, ValueError, TypeError, KeyError):
        pass
    # Éruptions datées (robot_eruptions.py), tsunamis (robot_tsunamis.py) et cyclones (robot_cyclones.py) : NOAA NCEI,
    # domaine public, séance « Nouvelles sources » du 08/12/2026 au soir.
    grille_e, grille_t, grille_c, tempetes, n_e, n_t, n_c = {}, {}, {}, {}, 0, 0, 0
    try:
        with gzip.open(os.path.join(DONNEES, "archives", "eruptions", "eruptions.json.gz"), "rt", encoding="utf-8") as f:
            for x in (json.load(f).get("eruptions") or {}).values():
                grille_e.setdefault((math.floor(x[4]), math.floor(x[5])), []).append(x)
                n_e += 1
    except (OSError, ValueError, TypeError, IndexError):
        pass
    try:
        with gzip.open(os.path.join(DONNEES, "archives", "tsunamis", "tsunamis.json.gz"), "rt", encoding="utf-8") as f:
            ts = json.load(f)
        evs, causes = ts.get("evenements") or {}, ts.get("causes") or {}
        for x in (ts.get("observations") or {}).values():
            e = evs.get(x[1])
            if e and e[1] is not None and e[1] < 3:
                continue  # tsunami douteux ou erroné selon la NOAA
            cause = causes.get(str(e[2])) if e and e[2] is not None else None
            grille_t.setdefault((math.floor(x[4]), math.floor(x[5])), []).append(x + [cause])
            n_t += 1
    except (OSError, ValueError, TypeError, IndexError):
        pass
    try:
        with gzip.open(os.path.join(DONNEES, "archives", "cyclones", "cyclones.json.gz"), "rt", encoding="utf-8") as f:
            for sid, t in (json.load(f).get("tempetes") or {}).items():
                tempetes[sid] = (t.get("n") or "", t.get("s") or "")
                for pt in t.get("p") or ():
                    grille_c.setdefault((math.floor(pt[1]), math.floor(pt[2])), []).append((sid, pt))
                n_c += 1
    except (OSError, ValueError, TypeError, IndexError):
        pass
    grille_m, n_m = {}, 0  # séismes significatifs de la NOAA NCEI (robot_seismes_meurtriers.py) : seuls ceux qui ont fait des victimes
    try:
        with gzip.open(os.path.join(DONNEES, "archives", "seismes_ncei", "seismes.json.gz"), "rt", encoding="utf-8") as f:
            for x in (json.load(f).get("seismes") or {}).values():
                n_m += 1
                if x[6]:
                    grille_m.setdefault((math.floor(x[3]), math.floor(x[4])), []).append(x)
    except (OSError, ValueError, TypeError, IndexError):
        pass
    grille_p, n_p = {}, 0  # parcs nationaux (robot_parcs.py, Wikidata CC0), 14/12/2026
    grille_a, n_a = {}, 0
    try:
        with gzip.open(os.path.join(DONNEES, "archives", "parcs", "parcs.json.gz"), "rt", encoding="utf-8") as f:
            doc_p = json.load(f)
            for x in (doc_p.get("parcs") or {}).values():
                grille_p.setdefault((math.floor(x["lat"]), math.floor(x["lon"])), []).append(x)
                n_p += 1
            for x in (doc_p.get("autres") or {}).values():  # parcs naturels régionaux et réserves naturelles, 15/12/2026
                grille_a.setdefault((math.floor(x["lat"]), math.floor(x["lon"])), []).append(x)
                n_a += 1
    except (OSError, ValueError, TypeError, KeyError):
        pass
    return {"a": grille_a, "n_a": n_a, "p": grille_p, "n_p": n_p, "s": grille_s, "v": grille_v, "n_s": n_s, "n_v": n_v, "e": grille_e, "t": grille_t, "c": grille_c,
            "tempetes": tempetes, "n_e": n_e, "n_t": n_t, "n_c": n_c, "m": grille_m, "n_m": n_m}


TSUNAMI_KM, CYCLONE_KM = 50, 150
PARC_KM = 100  # parcs nationaux dont le centre est à moins de PARC_KM km de la ville


def parcs_ville(v, ctx):
    """Parcs nationaux proches (robot_parcs.py, Wikidata CC0) : [[nom, km, km², année, catégorie UICN, article fr], …],
    les plus proches d'abord (6 au plus), ou []."""
    r = ctx.get("risques") or {}
    if not r.get("n_p"):
        return []
    p, res = (v["lat"], v["lon"]), []
    for x in _autour(r["p"], v["lat"], v["lon"], PARC_KM):
        d = dist(p, (x["lat"], x["lon"]))
        if d <= PARC_KM:
            res.append([x["nom"], round(d), x.get("km2"), x.get("an"), x.get("uicn"), x.get("wiki")])
    vus, out = set(), []
    for x in sorted(res, key=lambda x: x[1]):
        if x[0] not in vus:
            vus.add(x[0])
            out.append(x)
    return out[:6]


AUTRES_KM = 50  # parcs naturels régionaux et réserves naturelles dont le centre est à moins de AUTRES_KM km


def parcs_autres_ville(v, ctx):
    """Parcs naturels régionaux et réserves naturelles proches (robot_parcs.py, Wikidata CC0, 15/12/2026) :
    [[nom, km, « regional » ou « reserve », km², article fr], …], les plus proches d'abord (8 au plus)."""
    r = ctx.get("risques") or {}
    if not r.get("n_a"):
        return []
    p, res, vus = (v["lat"], v["lon"]), [], set()
    for x in _autour(r["a"], v["lat"], v["lon"], AUTRES_KM):
        d = dist(p, (x["lat"], x["lon"]))
        if d <= AUTRES_KM and x["nom"] not in vus:
            vus.add(x["nom"])
            res.append([x["nom"], round(d), x.get("g", "reserve"), x.get("km2"), x.get("wiki")])
    res.sort(key=lambda x: (x[2] != "regional", x[1]))
    return res[:8]


def voyageurs_html(nom, tous):
    """Section « Végétariens, chiens, petit budget » (15/12/2026, OpenStreetMap ODbL) : quelques adresses de chaque besoin,
    les plus proches du centre, et la question à poser pour la liste complète. Même rendu que voyageurs() de fiche.js."""
    def pres(l):
        return sorted(l, key=lambda f: (f.get("distance_km") or 99, f["nom"]))[:5]
    groupes = [
        ("Végétarien et végan", pres([f for f in tous if f.get("rubrique") == "manger" and f.get("vege")]), "restaurant végétarien à "),
        ("Avec son chien", pres([f for f in tous if f.get("chiens") in ("oui", "en terrasse") or f.get("type") == "Parc à chiens"]), "hôtel acceptant les chiens à "),
        ("En famille", pres([f for f in tous if f.get("enfants") and f.get("rubrique") in ("manger", "dormir")]), "restaurant avec chaise haute à "),
        ("Dormir pas cher", pres([f for f in tous if f.get("rubrique") == "dormir" and f.get("type") in ("Auberge de jeunesse", "Camping", "Maison d’hôtes")]), "dormir pas cher à "),
        ("Manger pas cher", pres([f for f in tous if f.get("type") == "Restauration rapide" or (f.get("rubrique") == "acheter" and f.get("type") in ("Marché", "Boulangerie"))]), "manger pas cher à "),
    ]
    blocs = []
    for titre, l, q in groupes:
        if not l:
            continue
        det = lambda f: " · ".join(x for x in (f.get("type"), f.get("vege") if titre.startswith("Vég") else "",
                                              ("chiens acceptés" + (" en terrasse" if f.get("chiens") == "en terrasse" else "")) if titre.startswith("Avec") and f.get("chiens") else "",
                                              f.get("enfants") if titre.startswith("En famille") else "",
                                              (str(f["distance_km"]).replace(".", ",") + " km") if f.get("distance_km") is not None else "") if x)
        blocs.append(f'<p><b>{titre}</b> <span class="note">(« {E(q + nom)} » dans la boîte à questions)</span></p><ul>'
                     + "".join(f"<li>{E(f['nom'])} <span class=\"note\">{E(det(f))}</span></li>" for f in l) + "</ul>")
    if not blocs:
        return ""
    return ('<section class="block" id="voyageurs"><h2>Végétariens, chiens et petit budget</h2>' + "".join(blocs)
            + '<p class="note">Source : OpenStreetMap (ODbL), régimes « diet », animaux « dog » / « pets », familles « changing_table » / « highchair » / « kids_area », types d’hébergement ; '
              'OpenStreetMap ne donne pas les prix. Distance depuis le centre.</p></section>')


def parcs_autres_html(nom, l):
    if not l:
        return ""
    li = []
    for x in l:
        n = (f'<a href="https://fr.wikipedia.org/wiki/{quote_url(x[4].replace(" ", "_"))}" target="_blank" rel="noopener">{E(x[0])}</a>' if x[4] else E(x[0]))
        det = ["parc naturel régional" if x[2] == "regional" else "réserve naturelle", f"centre à {x[1]} km"]
        if x[3]:
            det.append(f"{nombre(x[3]) if x[3] >= 100 else str(x[3]).replace('.', ',')} km²")
        li.append(f"<li><b>{n}</b> : {', '.join(det)}</li>")
    return (f'<section class="block" id="parcs-regionaux"><h2>Parcs naturels régionaux et réserves naturelles</h2><p class="lead">Dont le centre est à moins de {AUTRES_KM} km :</p><ul>'
            + "".join(li) + '</ul><p class="note">Source : Wikidata (CC0) ; distance à vol d’oiseau jusqu’au point central. Demandez par exemple « réserves naturelles près de '
            + E(nom) + ' » dans la boîte à questions.</p></section>')


def parcs_html(nom, parcs):
    """Section « Parcs nationaux » (même rendu que fiche.js)."""
    if not parcs:
        return ""
    li = []
    for x in parcs:
        n = (f'<a href="https://fr.wikipedia.org/wiki/{quote_url(x[5].replace(" ", "_"))}" target="_blank" rel="noopener">{E(x[0])}</a>'
             if x[5] else E(x[0]))
        det = [f"centre à {x[1]} km"]
        if x[2]:
            det.append(f"{nombre(x[2]) if x[2] >= 100 else str(x[2]).replace('.', ',')} km²")
        if x[3]:
            det.append(f"créé en {x[3]}")
        if x[4]:
            det.append(f"catégorie UICN {x[4]}")
        li.append(f"<li><b>{n}</b> : {', '.join(det)}</li>")
    return (f'<section class="block" id="parcs"><h2>Parcs nationaux</h2><p class="lead">Parc{"s" if len(parcs) > 1 else ""} national{"aux" if len(parcs) > 1 else ""} '
            f'dont le centre est à moins de {PARC_KM} km :</p><ul>' + "".join(li) + '</ul><p class="note">Source : Wikidata (CC0), parcs nationaux ; '
            'distance à vol d’oiseau jusqu’au point central du parc. Demandez par exemple « parcs nationaux près de ' + E(nom) + ' » dans la boîte à questions.</p></section>')


def date_ncei_fr(d):
    """« 1883-08-27 » → « 27 août 1883 » ; « 1883-08-00 » → « août 1883 » ; « 1600-00-00 » → « 1600 » ; années négatives
    → « 4360 av. J.-C. »."""
    neg = d.startswith("-")
    a, m, j = (d[1:] if neg else d).split("-")[:3]
    an = f"{int(a)} av. J.-C." if neg else str(int(a))
    if int(m or 0) and int(j or 0):
        return f"{int(j)} {MOIS_LONG[int(m) - 1]} {an}"
    if int(m or 0):
        return f"{MOIS_LONG[int(m) - 1]} {an}"
    return an


def _autour(grille, lat, lon, km):
    dl = int(km / 111) + 1
    dlon = min(180, int(km / (111 * max(0.05, math.cos(math.radians(lat))))) + 1)
    la0, lo0 = math.floor(lat), math.floor(lon)
    for i in range(la0 - dl, la0 + dl + 1):
        for j in range(lo0 - dlon, lo0 + dlon + 1):
            yield from grille.get((i, ((j + 180) % 360) - 180), ())


def risques_ville(v, ctx):
    """{"seismes": [[date, magnitude, km, profondeur], …] (les plus forts, M6+ à moins de SEISME_KM km depuis 1900),
    "seismes_n": nombre, "recents": […] (M4,5+ à moins de SEISME_RECENT_KM km, 12 derniers mois), "volcans": [[nom, km,
    altitude, type, n° GVP], …]} ou {} quand il n'y a rien."""
    r = ctx.get("risques")
    if not r or not (r["n_s"] or r["n_v"] or r.get("n_e") or r.get("n_t") or r.get("n_c") or r.get("n_m")):
        return {}
    p, res = (v["lat"], v["lon"]), {}
    forts, recents, lim = [], [], (date.today() - timedelta(days=365)).isoformat()
    for s in _autour(r["s"], v["lat"], v["lon"], SEISME_KM):
        d = dist(p, (s[1], s[2]))
        if s[3] >= 6 and d <= SEISME_KM:
            forts.append([s[0][:10], s[3], round(d), s[4]])
        if s[0][:10] >= lim and d <= SEISME_RECENT_KM:
            recents.append([s[0][:10], s[3], round(d), s[4]])
    if forts:
        res["seismes_n"] = len(forts)
        res["seismes"] = sorted(forts, key=lambda x: (-x[1], x[2]))[:6]
    if recents:
        res["recents"] = sorted(recents, reverse=True)[:5]
    vol = []
    for x in _autour(r["v"], v["lat"], v["lon"], VOLCAN_KM):
        d = dist(p, (x["lat"], x["lon"]))
        if d <= VOLCAN_KM:
            vol.append([x["nom"], round(d), x.get("alt"), (x.get("types") or [""])[0], x.get("gvp", "")])
    if vol:
        res["volcans"] = sorted(vol, key=lambda x: x[1])[:5]
    # Séismes meurtriers à moins de SEISME_KM (NOAA NCEI) : [date, lieu, km, magnitude, morts], les plus meurtriers d'abord
    mt = [[x[0], x[1], round(dist(p, (x[3], x[4]))), x[5], x[6]] for x in _autour(r.get("m", {}), v["lat"], v["lon"], SEISME_KM)]
    mt = [x for x in mt if x[2] <= SEISME_KM]
    if mt:
        res["meurtriers_n"], res["meurtriers_morts"] = len(mt), sum(x[4] for x in mt)
        res["meurtriers"] = sorted(mt, key=lambda x: -x[4])[:5]
    # Éruptions datées à moins de VOLCAN_KM : [date, volcan, km, VEI, morts], les plus récentes d'abord
    eru = [[x[0], x[1], round(dist(p, (x[4], x[5]))), x[6], x[7]] for x in _autour(r.get("e", {}), v["lat"], v["lon"], VOLCAN_KM)]
    eru = [x for x in eru if x[2] <= VOLCAN_KM]
    if eru:
        cle = lambda x: (-int(x[0][1:5]) if x[0].startswith("-") else int(x[0][:4]), x[0][-5:])
        eru.sort(key=cle, reverse=True)
        res["eruptions_n"], res["eruptions"] = len(eru), eru[:5]
    # Tsunamis observés à moins de TSUNAMI_KM : un par événement (plus haute vague), [date, lieu, km, hauteur, morts, cause]
    ev = {}
    for x in _autour(r.get("t", {}), v["lat"], v["lon"], TSUNAMI_KM):
        d = dist(p, (x[4], x[5]))
        if d > TSUNAMI_KM:
            continue
        cle = x[1] or x[0]
        o = [x[0], x[2], round(d), x[6], x[7], x[8]]
        if cle not in ev or (o[3] or 0) > (ev[cle][3] or 0):
            ev[cle] = o
    if ev:
        l = sorted(ev.values(), key=lambda x: (-int(x[0][1:5]) if x[0].startswith("-") else int(x[0][:4]), x[0][-5:]), reverse=True)
        res["tsunamis_n"], res["tsunamis"] = len(l), l[:5]
        hm = max(l, key=lambda x: x[3] or 0)
        if hm[3]:
            res["tsunami_max"] = [hm[3], hm[0], hm[1]]
    # Cyclones passés à moins de CYCLONE_KM depuis 1980 : par tempête, vent le plus fort dans le rayon et distance minimale
    tp = {}
    for sid, pt in _autour(r.get("c", {}), v["lat"], v["lon"], CYCLONE_KM):
        d = dist(p, (pt[1], pt[2]))
        if d > CYCLONE_KM:
            continue
        e = tp.setdefault(sid, [pt[0][:10], pt[3], round(d)])
        if pt[3] > e[1]:
            e[0], e[1] = pt[0][:10], pt[3]
        e[2] = min(e[2], round(d))
    if tp:
        noms = r.get("tempetes", {})
        l = [[e[0], noms.get(sid, ("", ""))[0], round(e[1] * 1.852), e[2]] for sid, e in tp.items()]
        mois = [0] * 12
        for x in l:
            mois[int(x[0][5:7]) - 1] += 1
        res["cyclones_n"] = len(l)
        res["ouragans_n"] = sum(1 for x in l if x[2] >= 119)  # 64 nœuds : ouragan / typhon / cyclone tropical
        res["cyclones_mois"] = mois
        res["cyclones"] = sorted(l, key=lambda x: (-x[2], x[3]))[:5]
        res["cyclone_dernier"] = max(l)
    return res


def _cle_mois(mois):
    """Mois les plus exposés aux cyclones (au moins 15 % des tempêtes, 4 au plus), dans l'ordre de l'année."""
    tot = sum(mois) or 1
    top = sorted(range(12), key=lambda i: -mois[i])[:4]
    return [i for i in sorted(top) if mois[i] and mois[i] / tot >= 0.15] or [max(range(12), key=lambda i: mois[i])]


def tsunamis_cyclones_html(nom, rq):
    """Section « Tsunamis et cyclones » (même rendu que fiche.js) ou "" s'il n'y a rien."""
    if not (rq.get("tsunamis") or rq.get("cyclones")):
        return ""
    h = '<section class="block" id="tsunamis-cyclones"><h2>Tsunamis et cyclones</h2>'
    if rq.get("cyclones"):
        n, o = rq["cyclones_n"], rq.get("ouragans_n", 0)
        h += (f'<p class="lead">{nombre(n)} tempête{"s" if n > 1 else ""} tropicale{"s" if n > 1 else ""} {"sont passées" if n > 1 else "est passée"} à moins de {CYCLONE_KM} km depuis 1980'
              + (f', dont {nombre(o)} à la force d’un ouragan, typhon ou cyclone (119 km/h ou plus)' if o else '') + '.</p>'
              f'<p>Saison la plus exposée : <b>{", ".join(MOIS_LONG[i] for i in _cle_mois(rq["cyclones_mois"]))}</b>.'
              f' Dernière en date : {E(rq["cyclone_dernier"][1] or "tempête sans nom")}, {date_fr(rq["cyclone_dernier"][0])}.</p>'
              '<div class="table-scroll"><table><thead><tr><th>Tempête</th><th>Date</th><th>Vent max. dans les parages</th><th>Distance</th></tr></thead><tbody>'
              + "".join(f'<tr><td>{E(x[1] or "sans nom")}</td><td>{date_fr(x[0])}</td><td><b>{x[2]} km/h</b></td><td>{x[3]} km</td></tr>' for x in rq["cyclones"])
              + '</tbody></table></div>')
    if rq.get("tsunamis"):
        n = rq["tsunamis_n"]
        cl = "" if rq.get("cyclones") else ' class="lead"'
        h += (f'<p{cl}>{nombre(n)} tsunami{"s" if n > 1 else ""} observé{"s" if n > 1 else ""} sur les côtes à moins de {TSUNAMI_KM} km'
              + (f' ; la plus haute vague : <b>{str(rq["tsunami_max"][0]).replace(".", ",")} m</b> ({date_ncei_fr(rq["tsunami_max"][1])}, {E(rq["tsunami_max"][2])})' if rq.get("tsunami_max") else '')
              + ('. Les plus récents :' if n > 1 else ' :') + '</p><ul>'
              + "".join(f'<li>{date_ncei_fr(x[0])} : {E(x[1])} ({x[2]} km)' + (f', vague de {str(x[3]).replace(".", ",")} m' if x[3] else '')
                        + (f', {nombre(x[4])} mort{"s" if x[4] > 1 else ""}' if x[4] else '') + (f', cause : {E(x[5])}' if x[5] else '') + '</li>' for x in rq["tsunamis"]) + '</ul>')
    return (h + '<p class="note">Cyclones : trajectoires IBTrACS de la NOAA (domaine public), tempêtes d’au moins 63 km/h depuis 1980. '
            'Tsunamis : base mondiale des tsunamis historiques de la NOAA NCEI (domaine public), tsunamis jugés probables ou certains. '
            'Demandez par exemple « cyclones à ' + E(nom) + ' » ou « tsunamis à ' + E(nom) + ' » dans la boîte à questions.</p></section>')


def risques_html(nom, rq):
    """Section « Séismes et volcans » (même rendu que fiche.js)."""
    if not (rq.get("seismes") or rq.get("recents") or rq.get("volcans") or rq.get("eruptions") or rq.get("meurtriers")):
        return tsunamis_cyclones_html(nom, rq)
    h = '<section class="block" id="seismes-volcans"><h2>Séismes et volcans</h2>'
    mag = lambda m: str(m).replace(".", ",")
    if rq.get("seismes"):
        h += (f'<p class="lead">{nombre(rq["seismes_n"])} séisme{"s" if rq["seismes_n"] > 1 else ""} de magnitude 6 ou plus '
              f'depuis 1900 à moins de {SEISME_KM} km de la ville{". Les plus forts :" if rq["seismes_n"] > 1 else " :"}</p><div class="table-scroll"><table><thead><tr>'
              '<th>Date</th><th>Magnitude</th><th>Distance</th><th>Profondeur</th></tr></thead><tbody>'
              + "".join(f'<tr><td>{date_fr(s[0])}</td><td><b>{mag(s[1])}</b></td><td>{s[2]} km</td><td>{s[3]} km</td></tr>' for s in rq["seismes"])
              + '</tbody></table></div>')
    elif rq.get("volcans") or rq.get("recents") or rq.get("eruptions") or rq.get("meurtriers"):
        h += f'<p class="lead">Aucun séisme de magnitude 6 ou plus recensé depuis 1900 à moins de {SEISME_KM} km.</p>'
    if rq.get("recents"):
        h += (f'<p>Séismes ressentis possibles ces 12 derniers mois (magnitude 4,5 ou plus, à moins de {SEISME_RECENT_KM} km) : '
              + " ; ".join(f'{date_fr(s[0])}, magnitude {mag(s[1])} à {s[2]} km' for s in rq["recents"]) + '.</p>')
    if rq.get("meurtriers"):
        n = rq["meurtriers_n"]
        h += (f'<p>{nombre(n)} séisme{"s" if n > 1 else ""} meurtrier{"s" if n > 1 else ""} recensé{"s" if n > 1 else ""} depuis l’Antiquité à moins de {SEISME_KM} km'
              f' ({nombre(rq["meurtriers_morts"])} victime{"s" if rq["meurtriers_morts"] > 1 else ""} au total){", les plus meurtriers" if n > 1 else ""} :</p><ul>'
              + "".join(f'<li>{date_ncei_fr(x[0])} : {E(x[1])} ({x[2]} km)' + (f', magnitude {mag(x[3])}' if x[3] else '') + f', <b>{nombre(x[4])} mort{"s" if x[4] > 1 else ""}</b></li>'
                        for x in rq["meurtriers"]) + '</ul>')
    if rq.get("volcans"):
        h += (f'<p>Volcans actifs depuis la dernière glaciation à moins de {VOLCAN_KM} km :</p><ul>'
              + "".join(f'<li><a href="https://volcano.si.edu/volcano.cfm?vn={E(x[4])}" target="_blank" rel="noopener">{E(x[0])}</a>'
                        f' : {x[1]} km' + (f', {nombre(x[2])} m' if x[2] is not None else "") + (f', {E(x[3])}' if x[3] else "") + '</li>'
                        for x in rq["volcans"]) + '</ul>')
    if rq.get("eruptions"):
        n = rq["eruptions_n"]
        h += (f'<p>{nombre(n)} éruption{"s" if n > 1 else ""} significative{"s" if n > 1 else ""} (victimes, dégâts ou forte explosivité) à moins de {VOLCAN_KM} km'
              + (', les plus récentes' if n > 1 else '') + ' :</p><ul>'
              + "".join(f'<li>{date_ncei_fr(x[0])} : {E(x[1])} ({x[2]} km)' + (f', indice d’explosivité {x[3]}' if x[3] is not None else '')
                        + (f', {nombre(x[4])} mort{"s" if x[4] > 1 else ""}' if x[4] else '') + '</li>' for x in rq["eruptions"]) + '</ul>')
    return (h + '<p class="note">Séismes : catalogue de l’USGS (Institut d’études géologiques des États-Unis), domaine public. '
            'Volcans : Wikidata (CC0), volcans recensés par le Global Volcanism Program du Smithsonian (lien vers sa fiche). '
            + ('Séismes meurtriers : base des séismes significatifs de la NOAA NCEI (domaine public). ' if rq.get("meurtriers") else '')
            + ('Éruptions : base des éruptions volcaniques significatives de la NOAA NCEI (domaine public). ' if rq.get("eruptions") else '')
            + 'Demandez par exemple « séismes à ' + E(nom) + ' » dans la boîte à questions.</p></section>' + tsunamis_cyclones_html(nom, rq))


def archives_carburants():
    """Prix des carburants des villes françaises (robot_carburants.py, flux instantané officiel, Licence Ouverte 2.0),
    copiés dans DONNEES/archives/carburants : {id: {"n", "prix", "moins_cheres", "hist": [[jour, gazole, e10, sp98], …]
    (30 derniers jours)}}, date du relevé et nombre de points d'historique gardés."""
    base, res, maj, pts = os.path.join(DONNEES, "archives", "carburants"), {}, "", 0
    try:
        with gzip.open(os.path.join(base, "actuel.json.gz"), "rt", encoding="utf-8") as f:
            a = json.load(f)
        res, maj = a.get("villes") or {}, a.get("maj", "")
        with gzip.open(os.path.join(base, "historique.json.gz"), "rt", encoding="utf-8") as f:
            for gid, l in (json.load(f).get("villes") or {}).items():
                pts += len(l)
                if gid in res and len(l) >= 2:
                    res[gid]["hist"] = [x[:4] for x in l[-30:]]
    except (OSError, ValueError, TypeError, AttributeError):
        pass
    return res, maj, pts


CARB_FR = {"Gazole": "Gazole", "E10": "SP95-E10", "SP98": "SP98", "SP95": "SP95", "E85": "E85 (superéthanol)", "GPLc": "GPL"}


def carburants_html(x, maj):
    """Section « Prix des carburants » (villes françaises ; même rendu que fiche.js)."""
    eur = lambda p: f"{p:.3f}".replace(".", ",") + " €" if p is not None else "–"
    lignes = "".join(f'<tr><td>{CARB_FR.get(cb, cb)}</td><td><b>{eur(m)}</b></td><td>{eur(mn)}</td></tr>' for cb, (m, mn) in x["prix"].items())
    h = (f'<section class="block" id="carburants"><h2>Prix des carburants</h2><p class="lead">{nombre(x["n"])} station{"s" if x["n"] > 1 else ""} '
         f'à moins de 5 km du centre, relevé du {date_fr(maj[:10])}.</p><div class="table-scroll"><table><thead><tr><th>Carburant</th>'
         f'<th>Prix médian le litre</th><th>Le moins cher</th></tr></thead><tbody>{lignes}</tbody></table></div>')
    if x.get("moins_cheres"):
        h += ('<p>Les stations les moins chères :</p><ul>' + "".join(
            f'<li>{CARB_FR.get(cb, cb)} à <b>{eur(p)}</b> : {E(ad)}, {E(vi)} ({str(km).replace(".", ",")} km)</li>' for cb, p, ad, vi, km in x["moins_cheres"]) + '</ul>')
    if len(x.get("hist") or []) >= 2:
        h += ('<p>Évolution du prix médian (archives du guide) : ' + " ; ".join(
            f'{date_fr(j[0])[:-5]} : gazole {eur(j[1])}' + (f', E10 {eur(j[2])}' if j[2] is not None else "") for j in x["hist"][-6:]) + '.</p>')
    return (h + '<p class="note">Source : prix des carburants en France, flux instantané du ministère de l’Économie '
            '(prix-carburants.gouv.fr, Licence Ouverte 2.0). Les prix changent plusieurs fois par jour : vérifiez à la pompe. '
            'Demandez par exemple « prix du gazole » dans la boîte à questions.</p></section>')


def archives_popularite(villes):
    """Popularité (robot_popularite.py, lectures de l'article Wikipédia, Wikimedia CC0), copiée dans
    DONNEES/archives/popularite : {id: {"annuel": [[année, lectures], …] (années complètes), "douze": lectures des 12
    derniers mois, "evol": % par rapport aux 12 mois d'avant, "pic": [mois les plus lus], "rang": [rang, villes du pays],
    "wiki": "fr"|"en"}}, nombre de mois gardés."""
    try:
        with gzip.open(os.path.join(DONNEES, "archives", "popularite", "vues.json.gz"), "rt", encoding="utf-8") as f:
            doc = json.load(f)
    except (OSError, ValueError):
        return {}, 0
    a0, m0 = int(doc.get("debut", "2015-07")[:4]), int(doc.get("debut", "2015-07")[5:7])
    res, n, pays_ = {}, 0, {str(v["id"]): v["pays"] for v in villes}
    for gid, (projet, titre, serie) in (doc.get("villes") or {}).items():
        n += len(serie)
        if len(serie) < 13 or gid not in pays_:
            continue
        annuel, par_mois = {}, [[] for _ in range(12)]
        for k, x in enumerate(serie):
            an, mo = a0 + (m0 - 1 + k) // 12, (m0 - 1 + k) % 12
            annuel.setdefault(an, []).append(x)
            if x:
                par_mois[mo].append(x)
        douze, avant = sum(serie[-12:]), sum(serie[-24:-12]) if len(serie) >= 24 else 0
        moy = [sum(l) / len(l) if l else 0 for l in par_mois]
        top = max(moy) or 1
        res[gid] = {"annuel": [[an, sum(l)] for an, l in sorted(annuel.items()) if len(l) == 12], "douze": douze,
                    "evol": round((douze / avant - 1) * 100) if avant else None,
                    "pic": [i for i in sorted(range(12), key=lambda i: -moy[i]) if moy[i] >= 0.9 * top][:3],
                    "wiki": projet[:2], "titre": titre}
    par_pays = {}
    for gid, x in res.items():
        par_pays.setdefault(pays_[gid], []).append((x["douze"], gid))
    for l in par_pays.values():
        l.sort(reverse=True)
        for k, (_, gid) in enumerate(l):
            res[gid]["rang"] = [k + 1, len(l)]
    return res, n


def popularite_html(nom, x):
    """Section « Popularité » (même rendu que fiche.js)."""
    h = (f'<section class="block" id="popularite"><h2>Popularité</h2><p class="lead">L’article Wikipédia sur {E(nom)} a été lu '
         f'<b>{nombre(x["douze"])} fois</b> ces 12 derniers mois'
         + (f' ({"+" if x["evol"] >= 0 else "−"}{abs(x["evol"])} % sur un an)' if x.get("evol") is not None else "")
         + (f', {x["rang"][0]}<sup>e</sup> ville la plus consultée du pays sur {nombre(x["rang"][1])} suivies' if x.get("rang") and x["rang"][1] > 1 else "")
         + '.' + (f' Mois de plus forte curiosité : {", ".join(MOIS_LONG[i] for i in x["pic"])}.' if x.get("pic") else "") + '</p>')
    if x.get("annuel"):
        h += ('<div class="table-scroll"><table><thead><tr><th>Année</th><th>Lectures</th></tr></thead><tbody>'
              + "".join(f'<tr><td>{an}</td><td>{nombre(n)}</td></tr>' for an, n in reversed(x["annuel"])) + '</tbody></table></div>')
    return (h + f'<p class="note">Lectures humaines de l’article Wikipédia en {"français" if x.get("wiki") == "fr" else "anglais"} « {E(x.get("titre", ""))} », '
            'mois par mois depuis juillet 2015 (statistiques Wikimedia, CC0), gardées dans les archives du guide. '
            'Demandez par exemple « popularité de ' + E(nom) + ' » dans la boîte à questions.</p></section>')


def archives_mer():
    """Température de la mer des villes côtières (robot_mer.py, NOAA OISST v2.1, libre), copiée dans
    DONNEES/archives/mer : {id: {"jours": [[jour, °C], …] (7 derniers), "il_y_a_un_an": [jour, °C] ou absent}}, relevés gardés."""
    base, res, n = os.path.join(DONNEES, "archives", "mer"), {}, 0
    try:
        n = int(json.load(open(os.path.join(base, "compte.json"), encoding="utf-8")).get("releves") or 0)
    except (OSError, ValueError, TypeError, AttributeError):
        pass
    fichiers = sorted(f for f in os.listdir(base) if f.endswith(".json.gz")) if os.path.isdir(base) else []
    tout = {}
    for fn in fichiers[-2:]:
        try:
            with gzip.open(os.path.join(base, fn), "rt", encoding="utf-8") as fh:
                for gid, l in (json.load(fh).get("villes") or {}).items():
                    tout.setdefault(gid, []).extend(l)
        except (OSError, ValueError):
            continue
    for gid, l in tout.items():
        l.sort()
        x = {"jours": l[-7:]}
        an = (date.fromisoformat(l[-1][0]) - timedelta(days=365)).isoformat()
        vieux = [y for y in l if abs((date.fromisoformat(y[0]) - date.fromisoformat(an)).days) <= 3]
        if vieux:
            x["il_y_a_un_an"] = vieux[0]
        res[gid] = x
    return res, n


def mer_html(x):
    """« Température de la mer » (même rendu que fiche.js)."""
    deg = lambda t: str(t).replace(".", ",") + " °C"
    j, t = x["jours"][-1]
    h = (f'<section class="block" id="mer"><h2>Température de la mer</h2><p class="lead">La mer est à <b>{deg(t)}</b> au large '
         f'(relevé du {date_fr(j)})' + (f', contre {deg(x["il_y_a_un_an"][1])} il y a un an' if x.get("il_y_a_un_an") else "") + '.</p>')
    if len(x["jours"]) >= 2:
        h += '<p>Derniers jours : ' + " ; ".join(f'{date_fr(a)[:-5]} : {deg(b)}' for a, b in reversed(x["jours"])) + '.</p>'
    return (h + '<p class="note">Température de surface de la mer, case de 0,25° la plus proche (moins de 30 km) : NOAA OISST v2.1 '
            '(serveur ERDDAP de NOAA CoastWatch, réutilisation libre), gardée chaque jour dans les archives du guide. '
            'Près du rivage, l’eau peut être plus chaude ou plus froide. Demandez par exemple « température de la mer » dans la boîte à questions.</p></section>')


GDACS_TYPES = {"EQ": "séisme", "TC": "cyclone tropical", "FL": "inondation", "VO": "éruption volcanique", "DR": "sécheresse", "WF": "feu de forêt"}
GDACS_PLURIEL = {"EQ": "séismes", "TC": "cyclones tropicaux", "FL": "inondations", "VO": "éruptions volcaniques", "DR": "sécheresses", "WF": "feux de forêt"}
GDACS_NIV = {"Red": "rouge", "Orange": "orange", "Green": "verte"}


def archives_gdacs():
    """Alertes GDACS (robot_gdacs.py, Commission européenne, CC BY 4.0), copiées dans DONNEES/archives/gdacs :
    {iso3: {"en_cours": […], "recentes": […] (12 derniers mois, orange et rouges), "graves": nombre d'alertes orange
    et rouges depuis 2000, "par_type": {type: nombre}}}, nombre d'événements gardés."""
    try:
        with gzip.open(os.path.join(DONNEES, "archives", "gdacs", "evenements.json.gz"), "rt", encoding="utf-8") as f:
            ev = json.load(f).get("evenements") or {}
    except (OSError, ValueError):
        return {}, 0
    auj = date.today()
    lim_cours, lim_an = (auj - timedelta(days=10)).isoformat(), (auj - timedelta(days=365)).isoformat()
    res = {}
    for t, niv, isos, deb, fin, nom, lat, lon, lien in ev.values():
        for iso in isos or []:
            x = res.setdefault(iso, {"en_cours": [], "recentes": [], "graves": 0, "par_type": {}})
            e = [t, niv, deb, fin, nom, lien]
            if (fin or deb) >= lim_cours:
                x["en_cours"].append(e)
            if niv in ("Orange", "Red"):
                x["graves"] += 1
                x["par_type"][t] = x["par_type"].get(t, 0) + 1
                if deb >= lim_an:
                    x["recentes"].append(e)
    for x in res.values():
        x["en_cours"] = sorted(x["en_cours"], key=lambda e: e[2], reverse=True)[:6]
        x["recentes"] = sorted(x["recentes"], key=lambda e: e[2], reverse=True)[:6]
    return {k: x for k, x in res.items() if x["en_cours"] or x["graves"]}, len(ev)


def gdacs_html(nom_pays, x):
    """Section « Catastrophes naturelles » (même rendu que fiche.js)."""
    li = lambda e: (f'<li><b>{GDACS_TYPES.get(e[0], e[0]).capitalize()}</b>, alerte {GDACS_NIV.get(e[1], e[1].lower())}, '
                    f'{date_fr(e[2]) if e[2] else ""}' + (f' – {E(e[4])}' if e[4] else "")
                    + (f' (<a href="{E(e[5])}" target="_blank" rel="noopener">rapport</a>)' if e[5].startswith("http") else "") + '</li>')
    h = f'<section class="block" id="catastrophes"><h2>Catastrophes naturelles</h2>'
    if x["en_cours"]:
        h += f'<p class="lead">Alertes en cours ou de ces 10 derniers jours ({E(nom_pays)}) :</p><ul>' + "".join(li(e) for e in x["en_cours"]) + '</ul>'
    else:
        h += f'<p class="lead">Aucune alerte en cours pour le pays ({E(nom_pays)}).</p>'
    if x["recentes"]:
        h += '<p>Alertes orange et rouges des 12 derniers mois :</p><ul>' + "".join(li(e) for e in x["recentes"]) + '</ul>'
    if x["graves"]:
        h += (f'<p>Depuis 2000 : {nombre(x["graves"])} alerte{"s" if x["graves"] > 1 else ""} orange ou rouge'
              + ' (' + ", ".join(f'{n} {GDACS_PLURIEL.get(t, t) if n > 1 else GDACS_TYPES.get(t, t)}'
                                 for t, n in sorted(x["par_type"].items(), key=lambda y: -y[1])) + ').</p>')
    return (h + '<p class="note">Source : GDACS (système mondial d’alerte et de coordination en cas de catastrophe, Commission européenne et '
            'Nations unies), CC BY 4.0. Alertes calculées automatiquement : suivez toujours les consignes des autorités locales. '
            'Demandez par exemple « catastrophes naturelles » dans la boîte à questions.</p></section>')


def air_passe_html(l):
    """« La qualité de l'air relevée ces derniers jours » : par jour, le meilleur et le pire relevé."""
    par_jour = {}
    for t, i, pm in l:
        par_jour.setdefault(t[:10], []).append((i, pm))
    lignes = "".join(f'<tr><td>{date_fr(j)[:-5]}</td><td>{qualite_air(min(x[0] for x in r))}'
                     + (f' à {qualite_air(max(x[0] for x in r))}' if qualite_air(max(x[0] for x in r)) != qualite_air(min(x[0] for x in r)) else '')
                     + f'</td><td>{min(x[0] for x in r)}{"" if len(r) == 1 else "–" + str(max(x[0] for x in r))}</td>'
                     f'<td>{min(x[1] for x in r)}{"" if len(r) == 1 else "–" + str(max(x[1] for x in r))} µg/m³</td></tr>'
                     for j, r in sorted(par_jour.items(), reverse=True))
    return ('<h3 style="margin-top:1.2rem">La qualité de l’air relevée ces derniers jours</h3><div class="table-scroll"><table>'
            '<thead><tr><th>Jour</th><th>Qualité</th><th>Indice européen</th><th>PM2,5</th></tr></thead>'
            f'<tbody>{lignes}</tbody></table></div><p class="note">Archives du guide : chaque relevé de qualité de l’air est gardé avec son heure '
            '(Open-Meteo Air Quality, CC BY 4.0). Demandez par exemple « qualité de l’air le 3 décembre » dans la boîte à questions.</p>')


def archives_fetes():
    """Archives des fêtes (robot_archives_fetes.py, 08/12/2026), copiées dans DONNEES/archives/fetes :
    {qid: [[année, début, fin, nom, fréquentation, numéro], …]}, nombre d'éditions et de festivals suivis."""
    base = os.path.join(DONNEES, "archives", "fetes")
    ed, vus = {}, {}
    try:
        with gzip.open(os.path.join(base, "editions.json.gz"), "rt", encoding="utf-8") as fh:
            ed = json.load(fh)
    except (OSError, ValueError):
        pass
    try:
        vus = json.load(open(os.path.join(base, "vus.json"), encoding="utf-8"))
    except (OSError, ValueError):
        pass
    return ed, vus


def edition_txt(x):
    """« 2019 : du 4 au 23 juillet · 54e édition · 120 000 visiteurs » (même rendu que static/questions.js)."""
    an, deb, fin, _nom, vis, num = (list(x) + [None] * 6)[:6]
    t = str(an)
    if deb and fin and fin != deb:
        t += f" : du {date_fr(deb)} au {date_fr(fin)}"
    elif deb:
        t += f" : le {date_fr(deb)}"
    if num:
        t += f" · {num}{'re' if str(num) == '1' else 'e'} édition"
    if vis:
        t += f" · {nombre(vis)} visiteurs"
    return t


def archives_population():
    """Séries de population (robot_archives_population.py, Wikidata CC0), copiées dans DONNEES/archives/population :
    {id GeoNames: [[année, habitants], …]} et nombre de valeurs gardées."""
    base = os.path.join(DONNEES, "archives", "population")
    res = {}
    if os.path.isdir(base):
        for fn in sorted(os.listdir(base)):
            if fn.endswith(".json.gz"):
                try:
                    with gzip.open(os.path.join(base, fn), "rt", encoding="utf-8") as fh:
                        res.update(json.load(fh).get("villes") or {})
                except (OSError, ValueError):
                    continue
    return res, sum(len(x) for x in res.values())


def population_hist_html(serie):
    """« La population au fil du temps » (même rendu que static/fiche.js) : les 15 dernières valeurs datées."""
    l = serie[-15:]
    lignes = "".join(f'<tr><td>{an}</td><td class="num">{nombre(n)}</td><td class="num">'
                     + ("" if k == 0 else f'{"+" if n >= l[k - 1][1] else "−"}{str(round(abs(n / l[k - 1][1] - 1) * 100, 1)).replace(".", ",")} %')
                     + '</td></tr>' for k, (an, n) in enumerate(l) if n)
    return ('<section class="block" id="population-histoire"><h2>La population au fil du temps</h2><div class="table-scroll"><table>'
            f'<thead><tr><th>Année</th><th>Habitants</th><th>Évolution</th></tr></thead><tbody>{lignes}</tbody></table></div>'
            '<p class="note">Archives du guide : recensements et estimations datés de Wikidata (CC0), gardés même quand une valeur plus récente '
            'arrive. Demandez par exemple « population en 1990 » dans la boîte à questions.</p></section>')


def journal_lieux_tous():
    """Journal des lieux (robot_osm.py, lieux/journal-<n°>/AAAA-MM.json.gz) : {id ville: [[date, quoi, lieu, champ,
    avant, après], …]} des deux derniers mois, les plus récents d'abord (07/12/2026, archives pour tout)."""
    res = {}
    for base in (DONNEES, DATA):
        dl = os.path.join(base, "lieux")
        if not os.path.isdir(dl):
            continue
        for d in sorted(os.listdir(dl)):
            if not d.startswith("journal-") or not os.path.isdir(os.path.join(dl, d)):
                continue
            for fn in sorted(os.listdir(os.path.join(dl, d)))[-2:]:
                try:
                    with gzip.open(os.path.join(dl, d, fn), "rt", encoding="utf-8") as fh:
                        for g, l in (json.load(fh).get("villes") or {}).items():
                            res.setdefault(g, []).extend(l)
                except (OSError, ValueError):
                    continue
        if res:
            break
    return {g: sorted(l, key=lambda x: x[0], reverse=True) for g, l in res.items()}


CHAMP_LIEU = {"nom": "nom", "horaires": "horaires", "adresse": "adresse", "type": "catégorie", "payant": "entrée payante",
              "site": "site web", "telephone": "téléphone", "fauteuil": "accès en fauteuil"}


def changements_html(l):
    """« Ce qui a changé récemment » (même rendu que static/fiche.js) : les 12 derniers changements relevés."""
    def ligne(x):
        if x[1] == "nouveau":
            return f'<li><b>{date_fr(x[0])[:-5]}</b> : nouveau lieu, <b>{E(x[2])}</b>{" (" + E(x[3]) + ")" if x[3] else ""}</li>'
        if x[1] == "disparu":  # fermetures (08/12/2026)
            return (f'<li><b>{date_fr(x[0])[:-5]}</b> : <b>{E(x[2])}</b>{" (" + E(x[3]) + ")" if x[3] else ""} n’apparaît plus dans OpenStreetMap '
                    f'(fermé ou retiré ?), vu pour la dernière fois le {date_fr(x[4]) if x[4] else "?"} ; retiré de la fiche</li>')
        return (f'<li><b>{date_fr(x[0])[:-5]}</b> : {E(x[2])}, {E(CHAMP_LIEU.get(x[3], x[3]))} : '
                f'{E(str(x[4])) if x[4] not in (None, "") else "non renseigné"} → {E(str(x[5])) if x[5] not in (None, "") else "retiré"}</li>')
    return ('<section class="block" id="changements"><h2>Ce qui a changé récemment</h2><ul>' + "".join(ligne(x) for x in l[:12]) + '</ul>'
            '<p class="note">Archives du guide : à chaque nouvelle lecture d’OpenStreetMap (contributeurs, ODbL), les nouveaux lieux, les '
            'changements d’horaires, de nom ou d’adresse et les lieux qui ont disparu sont gardés avec leur date.</p></section>')


def source_meteo_passee(jours):
    """Même texte que srcMeteo() de static/fiche.js."""
    st = sorted({j["station"] for j in jours if j.get("station")})
    if not st:
        return "Open-Meteo, CC BY 4.0"
    return ("Open-Meteo, CC BY 4.0 ; " if any(not j.get("station") for j in jours) else "") + \
        "relevés de la station météo " + E(", ".join(st)) + ", NOAA GHCN-Daily, domaine public"


def meteo_passee_html(jours):
    """Tableau « Le temps des derniers jours » (même rendu que static/fiche.js)."""
    lignes = "".join(f'<tr><td>{date_fr(j["date"])[:-5]}</td><td>{round(j["min"])} à {round(j["max"])} °C</td>'
                     f'<td>{(str(j["pluie"]).replace(".", ",") + " mm") if j.get("pluie") else "–"}</td>'
                     f'<td>{"" if j.get("vent") is None else str(round(j["vent"])) + " km/h"}</td>'
                     f'<td>{"" if j.get("soleil") is None else str(j["soleil"]).replace(".", ",") + " h"}</td></tr>' for j in reversed(jours))
    return ('<section class="block" id="meteo-passee"><h2>Le temps des derniers jours</h2><div style="overflow-x:auto">'
            '<table class="tab-meteo"><thead><tr><th>Jour</th><th>Températures</th><th>Pluie</th><th>Vent max</th><th>Soleil</th></tr></thead>'
            f'<tbody>{lignes}</tbody></table></div><p class="note">Archives du guide : le temps de chaque jour est gardé pour toujours '
            f'({source_meteo_passee(jours)}). Demandez par exemple « quel temps faisait-il le 4 décembre ? » dans la boîte à questions.</p></section>')


def archives_change():
    """Archives du change (robot_archives_change.py, branche « archives », copiées dans DONNEES/archives/change par la
    publication) : résumé par devise et nombre de taux archivés."""
    base = os.path.join(DONNEES, "archives", "change")
    try:
        res = json.load(open(os.path.join(base, "resume.json"), encoding="utf-8")).get("devises") or {}
    except (OSError, ValueError, AttributeError):
        res = {}
    try:
        n = int(json.load(open(os.path.join(base, "compte.json"), encoding="utf-8")).get("taux") or 0)
    except (OSError, ValueError, TypeError, AttributeError):
        n = 0
    return res, n


LIGNES_CHANGE = (("dernier", "Dernier taux connu"), ("mois_1", "Il y a un mois"), ("an_1", "Il y a un an"), ("ans_5", "Il y a 5 ans"),
                 ("ans_10", "Il y a 10 ans"), ("haut_12m", "Plus haut sur 12 mois"), ("bas_12m", "Plus bas sur 12 mois"), ("premier", "Premier taux archivé"))


def fmt_taux(t):
    return (f"{t:,.4f}" if t < 10 else f"{t:,.2f}").replace(",", "\u202f").replace(".", ",")


def change_html(r, devise, monnaie):
    """Section « Le change dans le temps » (même rendu que static/fiche.js)."""
    lignes = "".join(f'<tr><td>{n}</td><td class="num">1 € = {fmt_taux(r[k][1])} {E(devise)}</td><td>{date_fr(r[k][0])}</td></tr>'
                     for k, n in LIGNES_CHANGE if r.get(k))
    return (f'<section class="block" id="change-histoire"><h2>Le change dans le temps</h2><p class="lead">Valeur de l’euro en {E(monnaie or devise)} '
            f'({E(devise)}) selon les taux de référence de la Banque centrale européenne.</p><div class="table-scroll"><table><tbody>{lignes}</tbody></table></div>'
            '<p class="note">Archives du guide : chaque taux publié par la BCE depuis le 4 janvier 1999 est gardé. Demandez par exemple '
            '« combien valait l’euro le 15 août 2015 ? » dans la boîte à questions.</p></section>')


ARCH_PASSE = ('<details class="more arch-passe"><summary>Voir à une date passée (sécurité, change, prévisions, aéroports, transports, photos, textes du guide, incontournables…)</summary>'
              '<p class="note">Chargement des archives…</p></details>')


def securite_hist(cc, ctx):
    """Archives des niveaux de sécurité du pays (robot_archives_conseils.py) : [[jour, source, niveau en français], …],
    du plus récent au plus ancien."""
    res = []
    for e in (ctx.get("conseils_hist") or {}).get(cc) or []:
        if e.get("src") == "us" and e.get("niveau") in NIVEAU_ALERTE:
            res.append([e["jour"], "États-Unis", f'niveau {e["niveau"]} sur 4 : {NIVEAU_ALERTE[e["niveau"]][0].lower()}'])
        elif e.get("src") == "ca" and e.get("texte"):
            res.append([e["jour"], "Canada", e["texte"]])
    return sorted(res, key=lambda x: x[0], reverse=True)[:20]


def securite_hist_html(l):
    """Même rendu que static/fiche.js."""
    return ('<details class="more"><summary>Archives des niveaux de sécurité</summary><ul>'
            + "".join(f'<li>{date_fr(j)} · {E(src)} : {E(t)}</li>' for j, src, t in l)
            + '</ul><p class="note">Chaque changement de niveau des conseils officiels des États-Unis (Département d’État) et du Canada '
            '(voyage.gc.ca) est gardé avec sa date depuis le 5 décembre 2026.</p></details>')


def form_hist(cc, ctx):
    """Archives des formalités (robot_archives_formalites.py, 08/12/2026) : [[jour, passeport, exigence en français], …],
    du plus récent au plus ancien (relevé initial puis chaque changement de visa ou de durée de séjour)."""
    res = [[e["jour"], PASSEPORTS[e["p"]], formalite_fr(e["v"], e["p"], cc)]
           for e in (ctx.get("form_hist") or {}).get(cc) or [] if e.get("p") in PASSEPORTS and e.get("jour") and e.get("v")]
    return sorted(res, key=lambda x: x[0], reverse=True)[:16]


def form_hist_html(l):
    """Même rendu que static/fiche.js."""
    return ('<details class="more"><summary>Archives des formalités</summary><ul>'
            + "".join(f'<li>{date_fr(j)} · {E(pp)} : {E(t)}</li>' for j, pp, t in l)
            + '</ul><p class="note">Exigences d’entrée relevées chaque jour (Passport Index Data, licence MIT) et gardées depuis le '
            '8 décembre 2026 : la première date est le relevé initial, chaque ligne suivante un changement de visa ou de durée de séjour.</p></details>')


def cout_hist(cc, ctx):
    """Indice du coût de la vie par année (robot_archives_formalites.py, Banque mondiale) : [[année, indice], …] croissant."""
    e = (ctx.get("cout_hist") or {}).get(cc) or {}
    # 29/12/2026 (relecture) : les années 1990 donnaient « Canada 1990 : 565 % », « Sénégal 336 % », « Pérou 208 % » : avant l'euro,
    # la Banque mondiale donne la parité de la France en euros mais son change en francs (facteur ≈ 6,56, voir robot_cout.py) ;
    # la fiche part de 2000 (l'archive garde les valeurs déjà relevées)
    l = sorted([[k, x] for k, x in e.items() if k.isdigit() and int(k) >= 2000 and isinstance(x, (int, float))])
    # séries depuis 1990 : une année sur cinq et la dernière, pour rester lisible
    choix = [x for x in l if int(x[0]) % 5 == 0 or x is l[-1]] if len(l) > 8 else l
    return choix[-9:]


def visiteurs_ville(v, ctx):
    """« D'où viennent les visiteurs » (Eurostat, robot_visiteurs.py). RÈGLE DE FIABILITÉ : chaque chiffre est donné au
    niveau où il existe (région NUTS 2 ou pays), jamais comme celui de la ville. None si rien pour cette ville."""
    vis = ctx.get("visiteurs") or {}
    res = {}
    code = (vis.get("villes") or {}).get(v["slug"])
    r = (vis.get("regions") or {}).get(code) if code else None
    if r and isinstance(r.get("etrangers_pct"), (int, float)) and 0 <= r["etrangers_pct"] <= 100:
        res["region"] = {"nom": r.get("nom") or "", "code": code, "annee": r.get("annee", ""), "etrangers_pct": r["etrangers_pct"],
                         "nuitees": r.get("nuitees")}
    o = (vis.get("pays") or {}).get(v["pays"])
    if o and o.get("origines"):
        noms = ctx["pays"]
        res["pays"] = {"annee": o.get("annee", ""), "origines": [[cc, (noms.get(cc) or {}).get("nom", cc), pct]
                                                                for cc, pct in o["origines"] if isinstance(pct, (int, float)) and 0 < pct <= 100]}
        if o.get("source") == "OCDE":
            res["pays"].update(source="OCDE", type=o.get("type", "visiteurs"))
    elif o and o.get("arrivees") and o.get("source") == "OCDE":  # hors Europe, total non publié : les nombres seuls (08/12/2026)
        noms = ctx["pays"]
        res["pays"] = {"annee": o.get("annee", ""), "source": "OCDE", "type": o.get("type", "visiteurs"), "origines": [],
                       "arrivees": [[cc, (noms.get(cc) or {}).get("nom", cc), n] for cc, n in o["arrivees"] if isinstance(n, (int, float)) and n > 0]}
    return res or None


def visiteurs_note(x):
    """Source de la section « D'où viennent les visiteurs » (même texte que static/fiche.js)."""
    src = ("OCDE, statistiques du tourisme international (CC BY 4.0)" if (x.get("pays") or {}).get("source") == "OCDE"
           else "Eurostat (statistiques du tourisme, réutilisation libre)")
    return (f'<p class="note">{src}. Aucun chiffre officiel n’existe à l’échelle de chaque ville : ces parts valent pour la région ou le pays, '
            'comme indiqué. Demandez « d’où viennent les touristes ? » dans la boîte à questions.</p>')


def visiteurs_html(x, v, nom_pays):
    """Section « D'où viennent les visiteurs » (même rendu que static/fiche.js)."""
    h = []
    r = x.get("region")
    if r:
        reg = f'la région {E(r["nom"])}' if r["nom"] else f'sa région (code européen {E(r["code"])})'
        h.append(f'<p class="lead">Dans {reg}, où se trouve {E(v["nom"])}, <b>{str(r["etrangers_pct"]).replace(".", ",")} %</b> des nuitées '
                 f'en hébergement touristique (hôtels, campings, locations) sont le fait de visiteurs venus de l’étranger ({E(r["annee"])}).</p>')
    p = x.get("pays")
    quoi = ("part des arrivées de " + ("touristes" if p.get("type") == "touristes" else "visiteurs")) if p and p.get("source") == "OCDE" else "part des nuitées"
    if p and not p["origines"] and p.get("arrivees"):
        mx = max(o[2] for o in p["arrivees"]) or 1
        h.append(f'<p class="lead">Pour l’ensemble du pays ({E(nom_pays)}), d’où viennent les voyageurs (arrivées de {"touristes" if p.get("type") == "touristes" else "visiteurs"} '
                 f'selon le pays de résidence, principaux pays, {E(p["annee"])}) :</p><div class="table-scroll"><table class="tab-visiteurs"><tbody>'
                 + "".join(f'<tr><td>{E(nom)}</td><td class="num">{nombre(n)}</td><td style="width:45%"><span style="display:block;height:.6rem;border-radius:3px;'
                           f'background:var(--sea);width:{max(2, round(n / mx * 100))}%"></span></td></tr>' for cc, nom, n in p["arrivees"])
                 + '</tbody></table></div>')
    if p and p["origines"]:
        mx = max(o[2] for o in p["origines"]) or 1
        h.append(f'<p class="lead">Pour l’ensemble du pays ({E(nom_pays)}), d’où viennent les voyageurs ({quoi} selon le pays de résidence, {E(p["annee"])}) :</p>'
                 '<div class="table-scroll"><table class="tab-visiteurs"><tbody>'
                 + "".join(f'<tr><td>{E(nom)}{" <small>(habitants du pays)</small>" if cc == v["pays"] else ""}</td><td class="num">{str(pct).replace(".", ",")} %</td>'
                           f'<td style="width:45%"><span style="display:block;height:.6rem;border-radius:3px;background:var(--sea);width:{max(2, round(pct / mx * 100))}%"></span></td></tr>'
                           for cc, nom, pct in p["origines"])
                 + '</tbody></table></div>')
    return ('<section class="block" id="visiteurs"><h2>D’où viennent les visiteurs</h2>' + "".join(h) + visiteurs_note(x) + '</section>')


# 29/12/2026 (relecture de 10 fiches, Finition et vitesse séance 2) : l'IA de rédaction parle parfois de ses propres sources au
# lecteur (« Les faits fournis ne comportent aucune normale climatique, je ne peux donc pas… », « les horaires ne figurent pas dans
# nos informations ») : 15 164 villes rédigées sur 28 879 avaient au moins une phrase de ce genre (Paris, Dakar, Cuzco…).
# Ces phrases sont retirées à la publication (le texte rédigé lui-même n'est pas touché, la Rédaction n'est pas relancée).
META_REDACTION = re.compile(
    r"\b(?:faits|données|informations|éléments|sources|renseignements)\s+(?:fournis|fournies|disponibles|vérifié(?:e|s|es)?|transmis|transmises|"
    r"recueilli(?:e|s|es)?|à (?:ma|notre) disposition|de ce guide|du guide|dont (?:je|nous) dispos\w*)"
    r"|\b(?:nos|mes) (?:faits|données|informations|sources|renseignements)\b|\bdont (?:je|nous) dispos\w*"
    r"|\bje ne (?:peux|dispose|suis|sais)\b|\bnous ne (?:pouvons|disposons|savons)\b|\bje n.ai pas\b"
    r"|\bil n.est donc pas possible\b|\bne (?:sont|est) pas précisé(?:e|s|es)? ici\b|\bce guide s.en tient\b"
    r"|\bfourni(?:e|s|es)? ici\b|\ben tant qu.(?:IA|assistant)"
    # 31/12/2026 (Mubi, contrôle de cohérence) : « Ces seules données ne suffisent pas à décrire ses lieux…, et ce guide se limite
    # donc à ce qui est établi. »
    r"|\bces (?:seules )?(?:données|informations|éléments)\b|\bne suffisent pas à (?:décrire|dire|présenter)\b"
    r"|\bce guide se (?:limite|borne|contente)\b|\bà ce qui est établi\b"
    # 31/12/2026 (4e séance, Chikhli, contrôle de cohérence) : « Ce guide s'appuie donc sur ce que l'on sait du climat et du coût
    # de la vie pour préparer un séjour sans rien inventer. »
    r"|\bce guide s.appuie\b|\bsans rien inventer\b", re.I)


def sans_meta(t):
    """Retire d'un texte rédigé les phrases où l'IA parle de ses sources (« les faits fournis… », « je ne peux pas… »)."""
    if not t or not META_REDACTION.search(t):
        return t
    phrases = re.split(r"(?<=[.!?…])\s+(?=[A-ZÀ-ÖØ-Þ«])", t)
    return " ".join(p for p in phrases if not META_REDACTION.search(p)).strip()


def normaliser_redaction(red):
    """09/12/2026 : l'IA renvoie parfois une liste au lieu d'une phrase (ou l'inverse) ; la publication plantait.
    On remet chaque champ dans la forme attendue au lieu d'arrêter tout le site."""
    if not isinstance(red, dict):
        return {}
    def texte(x):
        if isinstance(x, list):
            return " ".join(texte(e) for e in x if e)
        if isinstance(x, dict):
            return " ".join(texte(e) for e in x.values() if e)
        return "" if x is None else str(x)
    r = dict(red)
    for k in ("accroche", "pour_qui", "quand_partir"):
        if k in r:
            r[k] = texte(r[k]).strip()
    for k in ("pourquoi", "conseils", "a_eviter", "un_jour", "trois_jours"):
        if k in r:
            x = r[k]
            if isinstance(x, dict):
                x = list(x.values())
            if not isinstance(x, list):
                x = [x] if x else []
            r[k] = [t for t in (texte(e).strip() for e in x) if t]
    # phrases où l'IA parle de ses sources (voir META_REDACTION) ; « Quand partir » sans normales : tout le texte part
    # (la phrase calculée sur les normales, « Les mois les plus agréables… », reste affichée par la fiche)
    if r.get("quand_partir") and META_REDACTION.search(r["quand_partir"]):
        r["quand_partir"] = ""
    for k in ("accroche", "pour_qui"):
        if r.get(k):
            r[k] = sans_meta(r[k])
    for k in ("pourquoi", "conseils", "a_eviter", "un_jour", "trois_jours"):
        if r.get(k):
            r[k] = [t for t in (sans_meta(e) for e in r[k]) if t and len(t) > 15]
    return r


def page_ville(v, ctx):
    pays = ctx["pays"].get(v["pays"], {})
    nom_pays = pays.get("nom", v["pays"])
    cont = CONTINENTS.get(pays.get("continent", ""), "")
    rubs = ajouter_incontournables(v, lieux_ville(ctx["lieux"].get(v["id"])))
    tous = rubs["lieux"] if rubs else []
    quartiers = sorted([f for f in tous if f["rubrique"] == "quartiers"], key=lambda f: (f.get("distance_km", 99), f["nom"]))
    tous = [f for f in tous if f["rubrique"] != "quartiers"]  # les quartiers ne sont pas des adresses : liste compacte à part
    # Toilettes publiques et eau potable (30/11/2026) : les plus proches du centre, en liste compacte à part (ni rubrique ni carte)
    pratique_ = [f for f in tous if f["rubrique"] == "pratique"]
    tous = [f for f in tous if f["rubrique"] != "pratique"]
    lieux = [f for f in tous if f["rubrique"] != "alentours"]
    essentiels = {}
    essentiels["_types_sport"] = ("Magasin de sport", "Magasin d’outdoor (randonnée, camping)", "Magasin de vélos", "Centre sportif",
                                  "Salle de sport", "Piscine", "Escalade", "Location de vélos")
    for cle_, types_q in (("plages", ("Plage", "Plage aménagée", "Baignade")), ("marches", ("Marché",)),
                          ("randonnees", ("Sentier de randonnée",)),
                          ("sport", ("Magasin de sport", "Magasin d’outdoor (randonnée, camping)", "Magasin de vélos", "Centre sportif",
                                     "Salle de sport", "Piscine", "Escalade", "Location de vélos", "Stade", "Golf", "Patinoire"))):
        l_ = sorted([f for f in tous if f["type"] in types_q], key=lambda f: (not f.get("wikidata"), f.get("distance_km", 0), f["nom"]))
        if cle_ == "marches":  # 21/12/2026 : un marché sert sur place (São Paulo : « Antigo Mercado » à 43 km) : cercle de la ville + 5 km
            l_ = [f for f in l_ if (f.get("distance_km") or 0) <= ((rubs or {}).get("rayon_km") or 3) + 5]
        vus_ = set()
        l_ = [f for f in l_ if not (f["nom"].lower() in vus_ or vus_.add(f["nom"].lower()))]
        if l_:
            essentiels[cle_] = [{k: f[k] for k in ("nom", "type", "lat", "lon", "distance_km", "direction") if f.get(k) not in (None, "")}
                             for f in l_[:20]]
            essentiels["nb_" + cle_] = len(l_)
    infos_pratique = 0
    # Bornes de recharge et espaces de coworking (01/12/2026) : mêmes listes compactes
    for cle_, type_, n_max in (("toilettes", "Toilettes publiques", 10), ("eau_potable", "Eau potable", 5),
                               ("bornes", "Borne de recharge", 6), ("coworking", "Espace de coworking", 10), ("consignes", "Consigne à bagages", 6),
                               ("distributeurs", "Distributeur de billets", 6), ("bureaux_change", "Bureau de change", 4),
                               ("laveries", "Laverie", 6), ("pressings", "Pressing", 3), ("reparation_velo", "Réparation de vélos", 5)):  # laveries : 02/01/2027  # peu, pour le poids du site ; espèces : 01/01/2027
        l_ = sorted([f for f in pratique_ if f["type"] == type_], key=lambda f: f.get("distance_km", 99))
        if l_:
            champs_ = ("nom", "lat", "lon", "distance_km", "direction", "payant", "fauteuil", "table_a_langer", "horaires") if cle_ in ("toilettes", "eau_potable") \
                else ("nom", "lat", "lon", "distance_km", "direction", "payant", "prises", "puissance_kw", "exploitant") if cle_ == "bornes" \
                else ("nom", "lat", "lon", "distance_km", "direction", "adresse", "horaires", "exploitant", "fauteuil") if cle_ in ("distributeurs", "bureaux_change") \
                else ("nom", "lat", "lon", "distance_km", "direction", "adresse", "horaires", "site", "wifi", "fauteuil")
            essentiels[cle_] = [{k: (round(f[k], 5) if k in ("lat", "lon") else f[k]) for k in champs_
                                 if f.get(k) not in (None, "") and not (k == "nom" and f[k] == type_)} for f in l_[:n_max]]
            essentiels["nb_" + cle_] = len(l_)
            infos_pratique += sum(len(x) for x in essentiels[cle_])  # chaque champ affiché (position, gratuit, fauteuil, table à langer…)
    if quartiers:
        vus_ = set()
        q_ = [f for f in quartiers if not (f["nom"].lower() in vus_ or vus_.add(f["nom"].lower()))]
        essentiels["quartiers"] = [{"nom": f["nom"], "lat": f["lat"], "lon": f["lon"]} for f in q_[:60]]
        essentiels["nb_quartiers"] = len(q_)
    autour = sorted([f for f in tous if f["rubrique"] == "alentours"], key=lambda f: f.get("distance_km", 0))
    meteo = lire(f"meteo/{v['id']}.json")
    enc = lire(f"encyclo/{v['id']}.json") or {}
    if "_corr_villes" not in ctx:  # corrections locales des villes (data/corrections.json), lues une fois
        ctx["_corr_villes"] = lire_json_config("corrections.json").get("villes") or {}
    corr_v = ctx["_corr_villes"].get(str(v["id"]))
    if corr_v:
        enc = dict(enc, **{k: x for k, x in corr_v.items() if not k.startswith("_")})
        enc = {k: x for k, x in enc.items() if x is not None}
    if not corr_v and v.get("population", 0) >= 100000 and enc.get("qid") and not enc.get("wikipedia") and not enc.get("wikipedia_autre"):
        # Grande ville rattachée à un élément Wikidata sans aucun article Wikipédia (Puyang, 3,6 millions d'habitants →
        # « sous-district chinois ») : élément secondaire presque à coup sûr ; rien n'en est montré (même règle que
        # robot_controle « encyclopedie_sans_article », chantier Fiabilité, 08/12/2026)
        enc = {}
    elif not corr_v and v.get("population", 0) >= 5000 and re.match(r"(place|rue|avenue|boulevard|square|gare|butte|parc|pont)\b", enc.get("description") or "", re.I):
        # Élément Wikidata d'une gare, d'une place, d'un parc… et non de la ville (même règle que robot_controle,
        # « encyclopedie_mauvais_element ») : rien de cet élément n'est montré tant que robot_encyclopedie ne l'a pas
        # rattachée au bon (chantier Fiabilité, masquage automatique des données signalées, 07/12/2026)
        enc = {}
    if re.match(r"^\d{1,2} \S+ (18[5-9]\d|19\d\d|20\d\d)$", str(enc.get("fondation") or "")) and v["pays"] in PAYS_MUNICIPAUX:
        # Wikidata date souvent la commune moderne (Kyoto « 1 avril 1889 », Taipei 1967, Hong Kong 1997) : « Statut actuel depuis »
        enc = dict(enc, fondation_libelle="Statut actuel depuis")
    if enc.get("unites") != 2 and v["pays"] in PAYS_PIEDS:
        # Fiches d'avant la conversion des unités : altitudes en pieds et superficies en miles carrés de Wikidata
        # affichées comme des mètres (Phoenix « 1 086 m » au lieu de 331 m). Masquées jusqu'à leur nouvelle lecture.
        enc = {k: x for k, x in enc.items() if k not in ("altitude_m", "superficie_km2")}
    if not -430 <= (enc.get("altitude_m") if isinstance(enc.get("altitude_m"), (int, float)) else 0) <= 5100:
        enc = {k: x for k, x in enc.items() if k != "altitude_m"}
    if "superficie_km2" in enc and not (isinstance(enc["superficie_km2"], (int, float)) and 0 < enc["superficie_km2"] <= 3e5):
        enc = {k: x for k, x in enc.items() if k != "superficie_km2"}
    if re.match(r"^\d{1,4}$", str(enc.get("fondation") or "")) and int(enc["fondation"]) > date.today().year:
        enc = {k: x for k, x in enc.items() if k != "fondation"}  # « fondée en 3000 » (même règle que robot_controle)
    if isinstance(enc.get("photo"), dict) and enc["photo"].get("auteur"):
        enc = dict(enc, photo=dict(enc["photo"], auteur=auteur_photo(enc["photo"]["auteur"])))
    guide = lire_gz(f"guides/{v['id']}.json.gz") or {}
    guide_en = {}
    if guide.get("langue") and guide["langue"] != "fr":  # petites villes : guide Wikivoyage en anglais (08/12/2026)
        guide_en, guide = guide, {}
    gs = {k: (dict(x, texte=sans_gabarit(x["texte"])) if isinstance(x, dict) and isinstance(x.get("texte"), str) else x)
          for k, x in (guide.get("sections") or {}).items()}  # « {{Tableau des destinations » (Almaty, 01/01/2027)
    # Introduction de l'article Wikivoyage : collectée par robot_guides mais jamais affichée (audit « toute donnée
    # lisible », 08/12/2026) : placée en tête de « Comprendre », ou seule sous ce titre, sauf si le texte la reprend déjà
    intro_g = " ".join((guide.get("intro") or "").split())
    if intro_g and len(intro_g) >= 40:
        comp = gs.get("comprendre") if isinstance(gs.get("comprendre"), dict) else None
        if not comp:
            gs = dict(gs, comprendre={"texte": intro_g})
        elif intro_g[:60] not in " ".join((comp.get("texte") or "").split()):
            gs = dict(gs, comprendre=dict(comp, texte=intro_g + "\n\n" + (comp.get("texte") or "")))
    aeros = ctx["aeroports"].get(str(v["id"]), [])
    clim = (lire(f"climat/{v['id']}.json") or {})
    if clim.get("source") == "NASA POWER" and clim.get("methode") != "T2M±T2M_RANGE/2":
        # Anciennes normales NASA POWER : températures EXTRÊMES du mois prises pour des moyennes (Calcutta : 3 °C
        # la nuit en janvier). Masquées jusqu'à leur nouveau calcul par robot_climat (chasseur d'erreurs, 28/11/2026).
        clim = {}
    if clim.get("mois") and clim.get("source") != "NASA POWER":
        # Heures de soleil de l'archive ERA5 (Open-Meteo, « sunshine_duration ») : 30 à 90 % trop élevées (Paris
        # ≈ 2 880 h par an au lieu de ≈ 1 660, Dublin 10 h par jour en juillet au lieu de 5 à 6). Masquées tant
        # qu'aucune source fiable n'est branchée (chasseur d'erreurs, 30/11/2026).
        clim = dict(clim, mois=[dict(m, soleil_h=None) for m in clim["mois"]])
    red = normaliser_redaction(lire(f"redaction/{v['id']}.json") or {})
    alerte = ctx["securite"].get("pays", {}).get(v["pays"])
    cout = ctx["cout"].get("pays", {}).get(v["pays"])
    vis_ = visiteurs_ville(v, ctx)
    wp = enc.get("wikipedia") or {}
    if wp.get("resume"):
        wp["resume"] = finir_phrase(nettoyer_wp(wp["resume"]))
    for x in (wp.get("sections") or {}).values():
        if isinstance(x, dict) and x.get("texte"):
            x["texte"] = nettoyer_wp(x["texte"], queue=False)
    wps = wp.get("sections", {})
    if v["niveau"] == "autre":
        wps = {k: x for k, x in wps.items() if k in SECTIONS_AUTRES}
    feries = ctx["feries"].get(v["pays"])
    if feries and v["pays"] == "FR" and ALSACE_MOSELLE.search(enc.get("description") or ""):
        feries = feries_alsace_moselle(feries)
    d_paris = dist((48.8566, 2.3522), (v["lat"], v["lon"]))
    trajet = (f"≈ {nombre(round(d_paris))} km, train ou voiture" if d_paris < 350
              else f"≈ {nombre(int(round(d_paris, -1)))} km à vol d’oiseau, ≈ {max(1, round(d_paris / 800 + .5))} h de vol")
    devise = pays.get("monnaie", "")
    change = ""
    if devise and devise != "EUR" and devise in ctx["change"].get("taux", {}):
        t = ctx["change"]["taux"][devise]
        change = f"1 € = {t:,.2f} {devise}".replace(",", "\u202f").replace(".", ",")
    capitale = ctx["capitales"].get(v["pays"], pays.get("capitale", ""))
    infos_base = 12 + sum(1 for k in ("fondation", "altitude_m", "superficie_km2", "maire", "site_officiel") if enc.get(k)) \
        + len(enc.get("evenements", [])) * 2 + len(enc.get("jumelages", [])) + len(enc.get("unesco", [])) \
        + len(enc.get("personnalites", [])) * 3 + len(enc.get("surnoms", [])) + len(enc.get("anciens_noms", [])) \
        + sum(max(1, len(x["texte"]) // 300) for x in wps.values()) + (1 if wp.get("resume") else 0) + (1 if enc.get("photo") else 0) \
        + (60 if clim.get("mois") else 0) + (8 if cout else 0) + (4 if ctx["formalites"] else 0) + (1 if alerte else 0) \
        + sum(len(red.get(k, [])) for k in ("pourquoi", "conseils", "a_eviter", "un_jour", "trois_jours")) + (3 if red else 0) \
        + sum(max(1, len(x["texte"]) // 300) for x in gs.values()) + len(aeros) * 4 \
        + infos_histoires(tous, ctx) \
        + (((1 if vis_.get("region") else 0) + len((vis_.get("pays") or {}).get("origines", []))) if vis_ else 0)
    total_infos = infos_base + sum(f["infos"] + (2 if f.get("distance_km") else 0) for f in tous) + (len(meteo["jours"]) * 4 if meteo else 0) + (len(feries["jours"]) * 2 if feries else 0)
    dec_html, dec_infos = decouvertes(v, ctx)
    wa = enc.get("wikipedia_autre") or {}
    if not wp.get("resume") and wa.get("resume") and wa.get("url"):  # petites villes sans article en français (08/12/2026)
        dec_html = wikipedia_autre_html(v, wa) + dec_html
        dec_infos += 1
    if guide_en.get("url") and (guide_en.get("intro") or guide_en.get("sections")):
        dec_html = wikivoyage_autre_html(v, guide_en) + dec_html
        dec_infos += 1 + len(guide_en.get("sections") or {})
    total_infos += dec_infos + infos_pratique
    coords = (f'{abs(v["lat"]):.2f}° {"N" if v["lat"] >= 0 else "S"} / {abs(v["lon"]):.2f}° {"E" if v["lon"] >= 0 else "O"}').replace(".", ",")
    badge = f'<span class="badge">{NIVEAUX[v["niveau"]]}</span>' if v["niveau"] == "phare" else ""

    po = populations(v, enc)
    facts = [("Pays", nom_pays), ("Habitants (ville)", nombre(po["ville"]) + (f' ({po["an"]})' if po["an"] else ""))]
    if po["agglo"]:
        facts.append(("Agglomération", "≈ " + nombre(po["agglo"]) + " habitants" + (f' ({po["agglo_src"]})' if po.get("agglo_src") else "")))
    facts += [("Rang dans le guide", f'{nombre(v["rang"])}ᵉ ville'),
             ("Heure locale", f'<span data-tz="{E(v["fuseau"])}">–</span>'), ("Décalage", f'<span data-offset="{E(v["fuseau"])}">–</span>'),
             ("Saison", f'<span data-season="{v["lat"]}">–</span>'),
             ("Soleil aujourd’hui", f'<span data-sun="{v["lat"]},{v["lon"]}" data-suntz="{E(v["fuseau"])}">–</span>'),
             # 31/12/2026 (Regard du voyageur, « Ciel de nuit ») : phase de la lune ce soir et prochaine pleine lune, calculées dans le navigateur
             ("Lune ce soir", f'<span data-moon="{v["lat"]}" data-moontz="{E(v["fuseau"])}">–</span>'),
             # 01/01/2027 (Regard du voyageur, « Jour de repos hebdomadaire ») : jours du week-end du pays, données CLDR du navigateur
             ("Week-end", f'<span data-weekend="{E(v["pays"])}">–</span>'),
             ("Depuis Paris", trajet)]
    pr = ctx["pratique"].get(v["pays"], {})
    if pr.get("prises"):
        facts.append(("Prises électriques", "type " + ", ".join(pr["prises"]) + (f' · {pr["tension"]} V' if pr.get("tension") else "")
                      + (f', {pr["frequence"]} Hz' if pr.get("frequence") else "") + (" (pas d’adaptateur pour les prises françaises)" if set(pr["prises"]) <= {"C", "E", "F"} else " (adaptateur nécessaire)")))
    if pr.get("conduite"):
        facts.append(("Conduite", "à " + pr["conduite"]))
    pe_ = ctx.get("pourboire_eau", {}).get(v["pays"], {})  # 21/12/2026 : phrases de Wikivoyage (robot_pourboire_eau.py)
    for cle_, lib_ in (("pourboire", "Pourboire"), ("eau", "Eau du robinet")):
        if pe_.get(cle_):
            facts.append((lib_, E(pe_[cle_][0]) + f' <a href="{E(pe_.get("url", ""))}" rel="noopener" target="_blank">(Wikivoyage, CC BY-SA)</a>'))
    if aeros:
        facts.append(("Aéroport le plus proche", f'{aeros[0][1]} ({aeros[0][0]}), {nombre(aeros[0][2])} km'))
    if enc.get("fondation"):
        facts.append((enc.get("fondation_libelle", "Fondation"), enc["fondation"]))
    if enc.get("altitude_m") is not None:
        facts.append(("Altitude", f'{nombre(enc["altitude_m"])} m'))
    if enc.get("superficie_km2"):
        facts.append(("Superficie", f'{str(enc["superficie_km2"]).replace(".", ",")} km²'))
        if enc["superficie_km2"] > 0.5:
            facts.append(("Densité", f'{nombre(round(po["ville"] / enc["superficie_km2"]))} habitants par km²'))
    if enc.get("eaux"):
        facts.append(("Au bord de", ", ".join(enc["eaux"])))
    if enc.get("maire"):
        facts.append(("Maire", enc["maire"]))
    if enc.get("surnoms"):
        facts.append(("Surnom", enc["surnoms"][0]))
    if pays.get("monnaie_nom"):
        facts.append(("Monnaie", E(maj(pays["monnaie_nom"])) + (f"<br><small>{change}</small>" if change else "")))
    lg_ici = ctx.get("langues_regions", {}).get(str(v["id"]))
    if lg_ici:
        # 31/12/2026 : la langue de la ville ou de sa région d'abord (Montréal : « Français · Canada : anglais, français »)
        facts.append(("Langues", E(maj(", ".join(lg_ici))) + (f"<br><small>{E(nom_pays)} : {E(', '.join(pays['langues']))}</small>"
                                                                if pays.get("langues") else "")))
    elif pays.get("langues"):
        facts.append(("Langues", E(maj(", ".join(pays["langues"])))))
    ls_ = ctx.get("langue_signes", {}).get(v["pays"], [])
    if ls_:  # 31/12/2026 (Regard du voyageur : voyageurs sourds ou malentendants)
        facts.append(("Langue des signes", ", ".join(f'<a href="https://www.wikidata.org/wiki/{E(x["qid"])}" rel="noopener" target="_blank">{E(x["nom"])}</a>' for x in ls_)
                      + " <small>(Wikidata, CC0)</small>"))
    pm_ = ctx.get("paiements", {}).get(v["pays"])
    if pm_ and (pm_.get("numerique") or pm_.get("carte")):  # 01/01/2027 : espèces ou carte (Banque mondiale, Global Findex)
        facts.append(("Paiements", paiements_txt(pm_) + ' <small>(Banque mondiale, Global Findex, CC BY 4.0)</small>'))
    if pays.get("indicatif"):
        facts.append(("Indicatif", E(pays["indicatif"])))
    if capitale and capitale != v["nom"]:
        facts.append(("Capitale du pays", E(capitale)))
    elif capitale:
        facts.append(("Statut", "Capitale du pays"))
    dl = "".join(f"<div><dt>{k}</dt><dd>{val if k in ('Heure locale', 'Décalage', 'Saison', 'Monnaie', 'Soleil aujourd’hui', 'Lune ce soir', 'Week-end') else (val if '<' in str(val) else E(str(val)))}</dd></div>" for k, val in facts)

    photo = ""
    if enc.get("photo"):
        ph = enc["photo"]
        credit = " · ".join(x for x in (ph.get("auteur"), ph.get("licence")) if x)
        photo = (f'<figure class="hero-photo"><img src="{E(ph["url"])}"{hero_srcset(ph["url"])} alt="Vue de {E(v["nom"])}" loading="eager" fetchpriority="high" decoding="async">'
                 f'<figcaption>Photo : <a href="{E(ph["page"])}" rel="noopener" target="_blank">{E(credit or "Wikimedia Commons")}</a></figcaption></figure>')
    blason = (f'<img class="blason" src="{E(enc["blason"]["url"])}" alt="Blason de {E(v["nom"])}" loading="lazy">' if enc.get("blason") else "")
    corps = [photo + f'''<section class="hero"><p class="crumbs"><a href="../../">Accueil</a> › <a href="../../pays/#{pays.get("continent", "")}">{E(cont)}</a> › <a href="../../pays/{v["pays"].lower()}/">{E(nom_pays)}</a></p>
<h1 class="city">{blason}{E(v["nom"])}{badge}</h1><p class="coords">{coords}{(" · " + E(v["nom_local"])) if v["nom_local"] != v["nom"] else ""}</p>
<p class="tagline">{E(v["nom"])}, {texte_population(po)}, {E(nom_pays)}. {nombre(total_infos)} informations dans cette fiche, collectées et vérifiées automatiquement.</p></section>
<section class="facts" aria-label="Fiche d’identité"><dl>{dl}</dl></section>''']
    if v.get("doublon_de"):
        corps.append(f'<p class="note" id="doublon">Cette fiche fait double emploi avec la fiche principale de <a href="../{E(v["doublon_de"][0])}/">{E(v["doublon_de"][1])}</a> '
                     '(même ville, enregistrée deux fois dans GeoNames) : elle n’apparaît plus dans la recherche, et ses informations peuvent être moins complètes.</p>')
    if alerte and alerte["niveau"] >= 2:
        lib, coul = NIVEAU_ALERTE[alerte["niveau"]]
        corps.append(f'<p class="alerte" style="--a:{coul}"><b>Sécurité : niveau {alerte["niveau"]} sur 4, {lib.lower()}.</b> '
                     f'Avant de partir, consultez les <a href="{DIPLO}" rel="noopener" target="_blank">Conseils aux voyageurs</a> du ministère des Affaires étrangères. '
                     f'<a href="#formalites">Détails</a></p>')

    sommaire_pos = len(corps)
    # En bref
    if wp.get("resume"):
        corps.append(f'<section class="block" id="en-bref"><h2>En bref</h2>{texte_html(wp["resume"], 4)}</section>')
    # Notre avis (rédigé par IA à partir des données)
    if red.get("accroche"):
        li = lambda l: "".join(f"<li>{E(x)}</li>" for x in l)
        h = f'<section class="block" id="avis"><h2>Notre avis</h2><p class="accroche">{E(red["accroche"])}</p>'
        if red.get("pourquoi"):
            h += f'<h3>Pourquoi y aller</h3><ul class="avis">{li(red["pourquoi"])}</ul>'
        if red.get("pour_qui"):
            h += f'<p class="lead"><b>Pour qui ?</b> {E(red["pour_qui"])}</p>'
        if red.get("conseils"):
            h += f'<h3>Conseils d’initiés</h3><ul class="avis">{li(red["conseils"])}</ul>'
        if red.get("a_eviter"):
            h += f'<h3>Les erreurs à éviter</h3><ul class="avis eviter">{li(red["a_eviter"])}</ul>'
        if red.get("un_jour") or red.get("trois_jours"):
            h += '<div class="progs">'
            if red.get("un_jour"):
                h += f'<div><h3>Une journée</h3><ol>{li(red["un_jour"])}</ol></div>'
            if red.get("trois_jours"):
                h += f'<div><h3>Trois jours</h3><ol>{li(red["trois_jours"])}</ol></div>'
            h += "</div>"
        h += f'<p class="note">Rédigé par une intelligence artificielle à partir des données vérifiées de cette fiche, le {date_fr(red["date"])}.</p>'
        corps.append(h + "</section>")

    # Histoire : frise + texte
    frise = []
    if enc.get("fondation"):
        frise.append((enc.get("fondation_libelle", "Fondation"), enc["fondation"], True))
    frise += [(x["nom"], x["date"], False) for x in enc.get("evenements", [])]
    if frise or "histoire" in wps or enc.get("anciens_noms"):
        h = '<section class="block" id="histoire"><h2>Histoire</h2>'
        if enc.get("anciens_noms"):
            h += f'<p class="lead">Anciens noms : {E(", ".join(enc["anciens_noms"]))}.</p>'
        if frise:
            h += '<ol class="timeline">' + "".join(f'<li class="{"big" if big else ""}"><b>{E(d) or "Date inconnue"}</b>{E(n)}</li>' for n, d, big in frise) + "</ol>"
        if "histoire" in wps:
            h += texte_html(wps["histoire"]["texte"], 4)
        corps.append(h + "</section>")

    # Météo
    if meteo:
        jours = "".join(f'<div><p class="d" style="margin:0">{date_fr(j["date"])[:-5]}</p><p class="w">{meteo_fr(j["code"])}</p>'
                        f'<p class="t" style="margin:0">{round(j["max"])}°</p><p class="d" style="margin:0">{round(j["min"])}°</p>'
                        f'<p class="r" style="margin:0">{(str(j["pluie_mm"]).replace(".", ",") + " mm") if j["pluie_mm"] else "&nbsp;"}</p></div>'
                        for j in meteo["jours"])
        corps.append(f'<section class="block" id="meteo"><h2>Météo des 7 prochains jours</h2><div class="weather">{jours}</div>'
                     + (f'<p class="lead" style="margin-top:1rem">Qualité de l’air : <b>{qualite_air(meteo["air"]["indice"])}</b> '
                        f'(indice européen {meteo["air"]["indice"]}, particules fines PM2,5 : {meteo["air"]["pm25"]} µg/m³).</p>' if meteo.get("air") else "")
                     + f'<p class="note">Prévisions Open-Meteo, mises à jour le {date_fr(meteo["date"])}.</p>'
                     + (air_passe_html(ctx["air_hist"][str(v["id"])]) if ctx.get("air_hist", {}).get(str(v["id"])) else "") + '</section>')
    passe = ctx.get("meteo_passee", {}).get(str(v["id"]))
    if passe:
        corps.append(meteo_passee_html(passe))
    ph = ctx.get("pop_hist", {}).get(str(v["id"]))
    if ph and len(ph) >= 2:
        corps.append(population_hist_html(ph))
    rq_ = risques_ville(v, ctx)  # séismes (USGS) et volcans (Wikidata), 08/12/2026
    if rq_:
        corps.append(risques_html(v["nom"], rq_))
    pc_ = parcs_ville(v, ctx)  # parcs nationaux (Wikidata), 14/12/2026
    if pc_:
        corps.append(parcs_html(v["nom"], pc_))
    vy_ = voyageurs_html(v["nom"], tous)  # végétariens, chiens, petit budget (OSM), 15/12/2026
    if vy_:
        corps.append(vy_)
    pa_ = parcs_autres_ville(v, ctx)  # parcs naturels régionaux et réserves naturelles (Wikidata), 15/12/2026
    if pa_:
        corps.append(parcs_autres_html(v["nom"], pa_))
    gd_ = ctx.get("gdacs", {}).get(pays.get("iso3", ""))  # alertes GDACS du pays, 08/12/2026
    if gd_:
        corps.append(gdacs_html(nom_pays, gd_))
    if ctx.get("mer", {}).get(str(v["id"])):  # température de la mer (NOAA OISST), 08/12/2026
        corps.append(mer_html(ctx["mer"][str(v["id"])]))
    if ctx.get("popularite", {}).get(str(v["id"])):  # popularité (lectures Wikipédia, Wikimedia CC0), 08/12/2026
        corps.append(popularite_html(v["nom"], ctx["popularite"][str(v["id"])]))
    if ctx.get("carburants", {}).get(str(v["id"])):  # prix des carburants (villes françaises), 08/12/2026
        corps.append(carburants_html(ctx["carburants"][str(v["id"])], ctx.get("carburants_maj", "")))
    if clim.get("mois"):
        mois = clim["mois"]
        best = meilleurs_mois(mois)
        tmax = max((m["tmax"] or 0) for m in mois) or 1
        tmin = min((m["tmin"] or 0) for m in mois)
        bas = min(0, tmin)
        barres = "".join(
            f'<div class="m {best.get(i, "")}"><span class="v">{round(m["tmax"])}°</span><span class="b" style="height:{max(4, round(((m["tmax"] or 0) - bas) / (tmax - bas) * 100))}%"></span>'
            f'<span class="p" style="height:{min(100, round(m["pluie_mm"] / 3))}%"></span><span class="l">{MOIS[i].rstrip(".")}</span></div>'
            for i, m in enumerate(mois))
        ideaux = [MOIS_LONG[i] for i, k in best.items() if k == "ideal"]
        possibles = [MOIS_LONG[i] for i, k in best.items() if k == "possible"]
        # 29/12/2026 (relecture) : Paris lisait « Aucun mois n’est vraiment tempéré et sec » sans aucun mois proposé
        phrase = (f"Les mois les plus agréables pour visiter {E(v['nom'])} : {', '.join(ideaux)}." if ideaux
                  else f"Pas de mois vraiment sec à {E(v['nom'])} : les plus agréables, avec des averses possibles, sont {', '.join(possibles)}." if possibles
                  else "Aucun mois n’est vraiment tempéré et sec : choisissez selon la chaleur et la pluie que vous tolérez.")
        avec_soleil = any(m.get("soleil_h") is not None for m in mois)
        lignes = "".join(f'<tr><td>{MOIS_LONG[i].capitalize()}</td><td>{round(m["tmax"]) if m["tmax"] is not None else "–"}°</td>'
                         f'<td>{round(m["tmin"]) if m["tmin"] is not None else "–"}°</td><td>{m["pluie_mm"]} mm</td><td>{m["jours_pluie"] if m.get("jours_pluie") is not None else "–"}</td>'
                         + (f'<td>{str(m["soleil_h"]).replace(".", ",") + " h" if m["soleil_h"] is not None else "–"}</td>' if avec_soleil else "") + '</tr>' for i, m in enumerate(mois))
        corps.append(f'<section class="block" id="quand-partir"><h2>Quand partir</h2><p class="lead">{phrase} {E(red.get("quand_partir", ""))}</p>'
                     f'<div class="climat" aria-hidden="true">{barres}</div>'
                     '<p class="legend"><span style="--c:var(--sea)">Période idéale</span><span style="--c:var(--dot)">Possible</span>'
                     '<span style="--c:#c5ced0">Moins favorable</span><span style="--c:#5B8DC9">Pluie</span></p>'
                     f'<details class="more"><summary>Voir le tableau mois par mois</summary><div class="table-scroll"><table><thead><tr><th>Mois</th><th>Max.</th><th>Min.</th>'
                     f'<th>Pluie</th><th>Jours de pluie</th>{"<th>Soleil par jour</th>" if avec_soleil else ""}</tr></thead><tbody>{lignes}</tbody></table></div></details>'
                     f'<p class="note">Moyennes {clim["periode"].replace("-", " à ")}, '
                     + ("normales climatiques de la NASA (POWER)" if clim.get("source") == "NASA POWER" else "archive météo ERA5 (Open-Meteo)")
                     + (f", reprises de {E(clim["partage_avec"])}, ville voisine." if clim.get("partage_avec") else ".") + '</p></section>')

    # Lieux
    if lieux:
        corps.append(f'<section class="block" id="carte-lieux"><h2>Les lieux de {E(v["nom"])} sur la carte</h2><p class="lead">{nombre(len(lieux))} lieux recensés dans un rayon de '
                     f'{str(rubs.get("rayon_km", "")).replace(".", ",")} km autour du centre, et {nombre(len(autour))} sites notables aux alentours. Données vérifiées le {date_fr(rubs["date"])}.</p>'
                     + CARTE_BOUTON.format(lat=v["lat"], lon=v["lon"], rayon=rubs.get("rayon_km", 3))
                     + carte_lieux(v, lieux, rubs.get("rayon_km", 3)) + "</section>")
        for rub, titre, desc in RUBRIQUES:
            if rub == "sante":
                continue
            items = [f for f in lieux if f["rubrique"] == rub]
            if items:
                corps.append(f'<section class="block" id="{rub}"><h2>{titre}</h2><p class="lead">{desc} {nombre(len(items))} adresse{"s" if len(items) > 1 else ""}.</p>{liste_lieux(rub, items, v["niveau"])}</section>')
    if ctx.get("journal_lieux", {}).get(str(v["id"])):
        corps.append(changements_html(ctx["journal_lieux"][str(v["id"])]))
    if autour or v["proches"]:
        corps.append(section_alentours(v, autour, rubs))
    if not lieux:
        corps.append(f'<section class="block" id="lieux"><h2>Lieux, adresses et visites</h2><p class="empty">Les robots n’ont pas encore exploré {E(v["nom"])}. '
                     f'Les villes de ce niveau sont visitées {FREQ[v["niveau"]]} : monuments, musées, restaurants, hôtels et boutiques '
                     f'apparaîtront ici après leur premier passage.</p></section>')

    # Budget
    if cout:
        k = cout["indice"]
        prix = [("Café", 2.5), ("Repas simple", 15), ("Dîner au restaurant", 35), ("Ticket de transport", 2.2),
                ("Bière ou verre de vin", 5), ("Nuit en hôtel de milieu de gamme", 110)]
        lignes = "".join(f'<tr><td>{n}</td><td class="num">≈ {fmt_prix(p * k)}</td></tr>' for n, p in prix)
        jours = "".join(f'<tr><td>{n}</td><td class="num">≈ {fmt_prix(p * k)}</td></tr>'
                        for n, p in (("Petit budget", 70), ("Budget moyen", 150), ("Confort", 300)))
        chc_ = cout_hist(v["pays"], ctx)  # archives du coût de la vie (08/12/2026) : montrées dès qu'il y a deux années
        evol_ = ('<p>Au fil des années (niveau des prix du pays comparé à celui de la France la même année, Banque mondiale) : '
                 + " ; ".join(f'{a} : {round(x * 100)} %' for a, x in chc_) + '.</p>') if len(chc_) >= 2 and v["pays"] != "FR" else ""
        # 29/12/2026 (relecture) : « Pays : France. Les prix y sont en moyenne à 100 % de ceux de la France » sur les villes françaises
        intro_ = ("Prix moyens en France, estimations par personne :" if v["pays"] == "FR" else
                  f"Pays : {E(nom_pays)}. Les prix y sont en moyenne à <b>{round(k * 100)} %</b> de ceux de la France. Estimations par personne :")
        corps.append(f'<section class="block" id="budget"><h2>Budget</h2><p class="lead">{intro_}</p>'
                     f'<div class="cols"><div class="table-scroll"><table><tbody>{lignes}</tbody></table></div>'
                     f'<div class="table-scroll"><table><thead><tr><th>Par jour, hébergement compris</th><th></th></tr></thead><tbody>{jours}</tbody></table></div></div>'
                     f'{evol_}<p class="note">Estimation tirée du niveau général des prix du pays (Banque mondiale, {cout["annee"]}). Les grandes villes touristiques sont souvent plus chères que la moyenne nationale.</p></section>')
    ch_ = ctx.get("change_hist", {}).get(devise) if devise and devise != "EUR" else None
    if ch_:
        corps.append(change_html(ch_, devise, pays.get("monnaie_nom", "")))
    if vis_:
        corps.append(visiteurs_html(vis_, v, nom_pays))
    # Formalités et sécurité
    if ctx["formalites"] or alerte:
        h = '<section class="block" id="formalites"><h2>Formalités et sécurité</h2>'
        if ctx["formalites"]:
            lignes = "".join(f'<tr><td>{n}</td><td>{E(formalite_fr(ctx["formalites"].get(pp, {}).get(v["pays"], ""), pp, v["pays"]))}</td></tr>'
                             for pp, n in PASSEPORTS.items())
            h += f'<h3>Entrée dans le pays pour un séjour touristique</h3><div class="table-scroll"><table><tbody>{lignes}</tbody></table></div>'
        if alerte:
            lib, coul = NIVEAU_ALERTE[alerte["niveau"]]
            h += (f'<h3 style="margin-top:1.4rem">Niveau de sécurité</h3><p class="alerte" style="--a:{coul}"><b>Niveau {alerte["niveau"]} sur 4 : {lib}.</b> '
                  f'Indicateur des autorités américaines, mis à jour en continu.</p>')
        fh_ = form_hist(v["pays"], ctx) if ctx["formalites"] else []
        if fh_:
            h += form_hist_html(fh_)
        sh_ = securite_hist(v["pays"], ctx)
        if sh_:
            h += securite_hist_html(sh_)
        h += ARCH_PASSE  # « Voir à une date passée » (archiveur, 16/12/2026) : static/archives.js chargé à l'ouverture
        h += (f'<p class="note">Les règles d’entrée et la situation sécuritaire changent. Avant tout départ, vérifiez sur les '
              f'<a href="{DIPLO}" rel="noopener" target="_blank">Conseils aux voyageurs</a> du ministère français des Affaires étrangères '
              f'et sur le site de l’ambassade du pays.</p>')
        corps.append(h + "</section>")

    # Repères : recommandations Wikivoyage, histoire des lieux célèbres, avis des lecteurs
    VILLE_EN_COURS.update(nom=v["nom"], slug=v["slug"])
    av_ville = ctx["avis"].get(v["slug"], {})
    textes_wv = {"voir": gs.get("voir", {}).get("texte", "") + gs.get("faire", {}).get("texte", ""), "faire": gs.get("faire", {}).get("texte", ""),
                 "manger": gs.get("manger", {}).get("texte", "") + gs.get("sortir", {}).get("texte", ""), "dormir": gs.get("loger", {}).get("texte", ""),
                 "acheter": gs.get("acheter", {}).get("texte", "")}
    for f in tous:
        t_wv = textes_wv.get(f["rubrique"], "")
        if t_wv and len(f["nom"]) >= 5:
            i_ = t_wv.lower().find(f["nom"].lower())
            if i_ > -1:
                deb = max(t_wv.rfind(". ", 0, i_) + 2, t_wv.rfind("\n", 0, i_) + 1, 0)
                fin = min([x for x in (t_wv.find(". ", i_), t_wv.find("\n", i_)) if x > -1] or [len(t_wv)])
                f["wikivoyage"] = t_wv[deb:fin + 1].strip()[:260]
        if f.get("wikidata") and f["wikidata"] in ctx["histoires"]:
            f["histoire"] = ctx["histoires"][f["wikidata"]]
            ancien = ctx["celebres"].get(f["wikidata"])
            if not ancien or (ancien[2] and f["rubrique"] != "alentours"):  # un lieu célèbre est rattaché à sa ville plutôt qu'aux villes voisines
                ctx["celebres"][f["wikidata"]] = (v["slug"], v["nom"], f["rubrique"] == "alentours")
                if f["rubrique"] == "alentours" and isinstance(f.get("lat"), (int, float)) and isinstance(f.get("lon"), (int, float)):
                    ctx.setdefault("_cel_pos", {})[f["wikidata"]] = (f["lat"], f["lon"])
        la = av_ville.get(f["id"])
        if la:
            f["avis"] = la
            f["avis_n"] = len(la)
            f["avis_moy"] = sum(x["note"] for x in la) / len(la)

    # Galerie : les lieux célèbres qui ont une photo
    gal = [f for f in tous if isinstance(f.get("histoire"), dict) and (f["histoire"].get("f") or {}).get("photo")]
    gal.sort(key=lambda f: (not f.get("patrimoine_mondial"), f["rubrique"] == "alentours", -f["infos"]))
    if gal:
        corps.append(f'<section class="block" id="galerie"><h2>{E(v["nom"])} en images</h2><div class="galerie">'
                     + "".join(f'<figure>{img_commons(f["histoire"]["f"]["photo"]["u"], f["nom"])}'
                               f'<figcaption><b>{E(f["nom"])}</b><br><a href="{E(f["histoire"]["f"]["photo"]["page"])}" rel="noopener" target="_blank">'
                               f'{E(auteur_photo(f["histoire"]["f"]["photo"].get("a")))}{(" · " + E(f["histoire"]["f"]["photo"]["l"])) if f["histoire"]["f"]["photo"].get("l") else ""}</a></figcaption></figure>' for f in gal[:12])
                     + '</div><p class="note">Photos : Wikimedia Commons, sous licences libres (auteurs et licences indiqués sous chaque photo).</p></section>')

    if dec_html:
        corps.append(dec_html)

    # S'y rendre : aéroports, gares, gares routières, ports (distances depuis le centre)
    acces = {}
    for f in lieux:
        if f["rubrique"] == "bouger" and f.get("lat") is not None:
            genre = "gares" if f["type"] == "Gare ferroviaire" else "routieres" if f["type"] == "Gare routière" else \
                "ports" if f["type"] in ("Port (ferry)", "Terminal de ferry") else None
            if genre:
                acces.setdefault(genre, []).append((dist((v["lat"], v["lon"]), (f["lat"], f["lon"])), f))
    for k in acces:
        acces[k] = sorted(acces[k], key=lambda x: x[0])[:4]
    if aeros or "aller" in gs or acces:
        h = f'<section class="block" id="guide-aller"><h2>S’y rendre et accès</h2>'
        if aeros:
            h += ('<h3>En avion</h3><div class="table-scroll"><table><thead><tr><th>Aéroport</th><th>Code</th><th>Distance</th><th>Trajet estimé</th></tr></thead><tbody>'
                  + "".join(f'<tr><td><a href="{CR_AERO}{E(x[0])}" title="Fiche de l’aéroport sur Cotes &amp; Routes">{E(x[1])}</a>{" · international" if x[3] else ""}</td><td class="num">{E(x[0])}</td><td class="num">{nombre(x[2])} km</td>'
                            f'<td>≈ {duree(x[2])} de route</td></tr>' for x in aeros) + "</tbody></table></div>")
        for k, titre_a in (("gares", "En train"), ("routieres", "En bus ou en car"), ("ports", "En bateau")):
            if acces.get(k):
                h += (f'<h3>{titre_a}</h3><div class="table-scroll"><table><tbody>'
                      + "".join(f'<tr><td><b>{E(f["nom"])}</b>{("<br><small>" + E(f["adresse"]) + "</small>") if f.get("adresse") else ""}</td>'
                                f'<td class="num">{str(round(d_, 1)).replace(".", ",")} km du centre</td><td>{acces_temps(d_)}</td></tr>' for d_, f in acces[k])
                      + "</tbody></table></div>")
        if "aller" in gs:
            h += texte_html(gs["aller"]["texte"], 3)
        corps.append(h + "</section>")
    for cle, titre_g in GUIDE:
        if cle in gs and cle != "aller":
            corps.append(f'<section class="block" id="guide-{cle}"><h2>{E(titre_g.format(ville=v["nom"]))}</h2>{texte_html(gs[cle]["texte"], 3)}</section>')

    cv = ctx["conseils"].get(v["pays"])
    cite = [x for x in (extraits_ville(cv, [v["nom"], v["nom_local"]] + v["alts"][:2]) if cv else []) if x and len(re.sub(r"[\s.,;:·–-]+", "", x)) > 1]  # lignes vides (Belém, 15/12/2026)
    if cv:
        zones = [t for g, t in cv["sections"].get("avertissements", []) if g == "t"][1:]
        corps.append(f'<section class="block" id="conseils"><h2>Conseils officiels aux voyageurs</h2>'
                     f'<p class="alerte" style="--a:{COULEURS_NIVEAU.get(cv.get("niveau", 0), "#56707A")}"><b>{E(nom_pays)} : {E(cv.get("niveau_texte", ""))}.</b></p>'
                     + (f'<p class="lead">Zones à éviter ou à risque dans le pays :</p><ul class="unesco">' + "".join(f"<li>{E(z)}</li>" for z in zones[:8]) + "</ul>" if zones else "")
                     + ((f'<p class="lead">Ce que disent les conseils officiels de {E(v["nom"])} :</p><ul>' + "".join(f"<li>{E(x)}</li>" for x in cite) + "</ul>") if cite else "")
                     + ((f'<p class="lead">Arnaques signalées dans le pays :</p><ul>' + "".join(f"<li>{E(t)}</li>" for g, t in extraits_arnaques(cv, 3) if g != "t") + "</ul>") if extraits_arnaques(cv, 3) else "")
                     + f'<p><a class="tout-voir" style="display:inline-block;text-decoration:none" href="../../pays/{v["pays"].lower()}/conseils/">Sécurité, santé et vaccins, lois et coutumes, transports, catastrophes naturelles : tous les conseils</a></p>'
                     f'<p class="note">Source : gouvernement du Canada (données ouvertes). Pour les voyageurs français, la '
                     f'<a href="https://www.diplomatie.gouv.fr/fr/conseils-aux-voyageurs/conseils-par-pays-destination/{slug_fd(nom_pays)}/" rel="noopener" target="_blank">fiche du ministère des Affaires étrangères</a> fait foi.</p></section>')
    langues_ = sorted(pays.get("langues", [])[:3], key=lambda l: l == "anglais")  # la langue locale avant l'anglais
    langues_ = [l for l in ctx.get("langues_regions", {}).get(str(v["id"]), []) if l != "anglais"] + langues_  # 31/12/2026 : catalan à Barcelone
    lg_nom = next((l for l in langues_ if l in ctx["langues"]), "")
    lg = ctx["langues"].get(lg_nom) if lg_nom else None
    if lg:
        corps.append(f'<section class="block" id="langue"><h2>Quelques mots utiles en {E(lg_nom)}</h2><div class="table-scroll"><table><tbody>'
                     + "".join(f'<tr><td>{E(x.split(":", 1)[0].strip())}</td><td><b>{E(x.split(":", 1)[1].strip())}</b></td></tr>' if ":" in x else f'<tr><td colspan="2">{E(x)}</td></tr>' for x in lg["lignes"][:20])
                     + f'</tbody></table></div><p class="note">D’après le <a href="{E(lg["url"])}" rel="noopener" target="_blank">{E(lg["titre"])}</a> de Wikivoyage (licence CC BY-SA), qui en contient bien plus.</p></section>')
    tr = ctx["transports"].get(v["id"])
    tnuit = trains_nuit_ville(v, ctx)
    if tnuit:  # 01/01/2027 : trains de nuit au départ ou à l'arrivée (OpenStreetMap)
        corps.append(f'<section class="block" id="trains-nuit"><h2>Trains de nuit</h2><p class="lead">{len(tnuit)} ligne{"s" if len(tnuit) > 1 else ""} de train de nuit passe{"nt" if len(tnuit) > 1 else ""} par {E(v["nom"])} :</p><ul>'
                     + "".join(f'<li><b>{E(x.get("from", "?"))} → {E(x.get("to", "?"))}</b>' + (f' · {E(x["name"])}' if x.get("name") else "") + (f' ({E(x["operator"])})' if x.get("operator") else "") + '</li>' for x in tnuit)
                     + '</ul><p class="note">D’après OpenStreetMap (ODbL). Jours de circulation et réservation : site de l’exploitant.</p></section>')
    if tr and tr.get("lignes"):
        NOMS_MODES = [("metro", "métro"), ("tram", "tram"), ("bus", "bus"), ("train", "train"), ("ferry", "ferry")]
        parts = [f'<b>{nombre(tr["lignes"][m])}</b> ligne{"s" if tr["lignes"][m] > 1 else ""} de {n}' for m, n in NOMS_MODES if tr["lignes"].get(m)]
        corps.append(f'<section class="block" id="transports-communs"><h2>Transports en commun</h2><p class="lead">{", ".join(parts)} recensées dans et autour de {E(v["nom"])}.</p>'
                     + (f'<p>Réseaux et exploitants : {E(", ".join(tr["reseaux"]))}.</p>' if tr.get("reseaux") else "")
                     + f'<p class="note">D’après OpenStreetMap. Horaires et tarifs : voir le site de l’exploitant. Pour comparer avion, train, bus et voiture vers une autre ville : '
                     f'<a href="../../trajets/#de={v["slug"]}">comparateur de trajets</a>.</p></section>')
    av_v = av_ville.get("ville", [])
    corps.append(f'<section class="block" id="avis-lecteurs"><h2>Avis des lecteurs</h2>'
                 + ("".join(f'<p class="avis-l"><b>{x["note"]}/5</b> · « {E(x["texte"])} » <small>{E(x.get("date", ""))}</small></p>' for x in av_v[:10])
                    if av_v else f'<p class="lead">Pas encore d’avis sur {E(v["nom"])}. Vous y êtes allé ? Partagez votre expérience.</p>')
                 + f'<p><a class="tout-voir" style="display:inline-block;text-decoration:none" href="{E(lien_avis(v["nom"], "ville", v["nom"], v["slug"]))}" target="_blank" rel="noopener">Donner mon avis sur {E(v["nom"])}</a></p>'
                 '<p class="note">Les avis sont publiés après relecture (compte GitHub gratuit nécessaire). Pour les avis sur une adresse, utilisez le lien « Donner mon avis » sous chaque lieu.</p></section>')
    sec_sante = section_sante(v, ctx, lieux, nom_pays)
    if sec_sante:
        corps.append(sec_sante)

    # Plages, marchés, randonnées et quartiers (listes compactes, OpenStreetMap)
    blocs_q = []
    for cle_, titre_ in (("plages", "Plages et baignade"), ("marches", "Marchés"), ("randonnees", "Sentiers de randonnée"), ("sport", "Sport (magasins, salles, piscines, vélos)"), ("quartiers", "Quartiers")):
        if essentiels.get(cle_):
            n_ = essentiels["nb_" + cle_]
            blocs_q.append(f'<p class="lead"><b>{titre_}</b> ({n_}) : ' + ", ".join(E(x["nom"]) for x in essentiels[cle_][:15]) + (" …" if n_ > 15 else "") + "</p>")
    bq_ = baignade_proche(v, ctx)  # 21/12/2026 : classement officiel des eaux de baignade (France)
    if bq_:
        blocs_q.append('<p class="lead" id="baignade"><b>Qualité des eaux de baignade</b> (classement officiel sur 4 saisons) : '
                       + ", ".join(f'{E(x[0])} ({E(x[4]) + ", " if x[4] and x[4] != v["nom"] else ""}{nombre(x[2]) if x[2] >= 1 else "moins de 1"} km) : <b>{E(x[1] or "non classé")}</b>' for x in bq_[:8])
                       + f'. <span class="note">Source : <a href="{E(BAIGNADE.get("lien", ""))}" rel="noopener" target="_blank">data.gouv.fr</a>, données du ministère de la Santé, Licence Ouverte 2.0.</span></p>')
    for cle_, titre_ in (("toilettes", "Toilettes publiques"), ("eau_potable", "Points d’eau potable")):
        l_ = essentiels.get(cle_)
        if l_:
            n_ = essentiels["nb_" + cle_]
            det_ = []
            if cle_ == "toilettes":
                for k_, lib_ in (("payant", "gratuite"), ("fauteuil", "accessible en fauteuil"), ("table_a_langer", "avec table à langer")):
                    m_ = sum(1 for x in l_ if x.get(k_) == ("non" if k_ == "payant" else "oui"))
                    if m_:
                        det_.append(f"{m_} " + (lib_.replace("gratuite", "gratuites").replace("accessible ", "accessibles ") if m_ > 1 else lib_))
            proche_ = l_[0]
            if cle_ in ("bornes", "coworking"):
                continue
            blocs_q.append(f'<p class="lead"><b>{titre_}</b> ({n_}) : {"la plus proche" if cle_ == "toilettes" else "le plus proche"} du centre à {str(proche_.get("distance_km", 0)).replace(".", ",")} km'
                           + (f" {E(proche_['direction'])}" if proche_.get("direction") and proche_.get("distance_km", 0) >= 0.3 else "")
                           + (f" ; parmi les {len(l_)} plus proches : " + ", ".join(det_) if det_ else "") + ". Demandez « " + ("toilettes" if cle_ == "toilettes" else "point d’eau potable") + " près de… » dans la boîte à questions.</p>")
    if essentiels.get("bornes"):
        l_ = essentiels["bornes"]
        p_ = [x["puissance_kw"] for x in l_ if x.get("puissance_kw")]
        rap_ = sum(1 for x in p_ if x >= 50)
        prises_ = sorted({y.strip() for x in l_ for y in x.get("prises", "").split(",") if y.strip()})
        blocs_q.append(f'<p class="lead"><b>Bornes de recharge pour voitures électriques</b> ({essentiels["nb_bornes"]}) : la plus proche du centre à {str(l_[0].get("distance_km", 0)).replace(".", ",")} km'
                       + (f" {E(l_[0]['direction'])}" if l_[0].get("direction") and l_[0].get("distance_km", 0) >= 0.3 else "")
                       + (f" ; prises : {E(', '.join(prises_))}" if prises_ else "")
                       + (f" ; {rap_} rapide{'s' if rap_ > 1 else ''} (50 kW ou plus)" + (f" parmi les {len(l_)} plus proches" if len(l_) > 1 else "") if rap_ else "")
                       + ". Demandez « borne de recharge près de… » dans la boîte à questions.</p>")
    if essentiels.get("coworking"):
        l_ = essentiels["coworking"]
        n_ = essentiels["nb_coworking"]
        blocs_q.append(f'<p class="lead"><b>Espaces de coworking</b> ({n_}) : ' + ", ".join(E(x.get("nom", "")) + (" <span class=\"d\">(Wi-Fi)</span>" if x.get("wifi") == "oui" else "") for x in l_[:10]) + (" …" if n_ > 10 else "") + "</p>")
    if essentiels.get("consignes"):  # 01/01/2027 (Regard du voyageur : bagages le jour du départ)
        l_ = essentiels["consignes"]
        blocs_q.append(f'<p class="lead"><b>Consignes à bagages</b> ({essentiels["nb_consignes"]}) : la plus proche du centre à {str(l_[0].get("distance_km", 0)).replace(".", ",")} km'
                       + (f" {E(l_[0]['direction'])}" if l_[0].get("direction") and l_[0].get("distance_km", 0) >= 0.3 else "")
                       + (f" ({E(l_[0]['nom'])})" if l_[0].get("nom") else "") + ". Demandez « où laisser mes bagages… » dans la boîte à questions.</p>")
    if essentiels.get("distributeurs") or essentiels.get("bureaux_change"):  # 01/01/2027 (19 h 15) : retirer ou changer de l'argent
        for k_, t_ in (("distributeurs", "Distributeurs de billets"), ("bureaux_change", "Bureaux de change")):
            l_ = essentiels.get(k_)
            if l_:
                blocs_q.append(f'<p class="lead"><b>{t_}</b> ({essentiels["nb_" + k_]}) : le plus proche du centre à {str(l_[0].get("distance_km", 0)).replace(".", ",")} km'
                               + (f" {E(l_[0]['direction'])}" if l_[0].get("direction") and l_[0].get("distance_km", 0) >= 0.3 else "")
                               + (f" ({E(l_[0].get('nom') or l_[0].get('exploitant'))})" if l_[0].get("nom") or l_[0].get("exploitant") else "") + ". Demandez « où retirer de l’argent… » dans la boîte à questions.</p>")
    if essentiels.get("laveries") or essentiels.get("pressings"):  # 02/01/2027 (Regard du voyageur : lessive en voyage)
        for k_, t_ in (("laveries", "Laveries"), ("pressings", "Pressings")):
            l_ = essentiels.get(k_)
            if l_:
                blocs_q.append(f'<p class="lead"><b>{t_}</b> ({essentiels["nb_" + k_]}) : la plus proche du centre à {str(l_[0].get("distance_km", 0)).replace(".", ",")} km'
                               + (f" {E(l_[0]['direction'])}" if l_[0].get("direction") and l_[0].get("distance_km", 0) >= 0.3 else "")
                               + (f" ({E(l_[0]['nom'])})" if l_[0].get("nom") else "") + ". Demandez « où faire une lessive… » dans la boîte à questions.</p>")
    if essentiels.get("reparation_velo"):  # 02/01/2027 (Regard du voyageur : voyager à vélo)
        l_ = essentiels["reparation_velo"]
        blocs_q.append(f'<p class="lead"><b>Stations de réparation de vélos en libre-service</b> ({essentiels["nb_reparation_velo"]}) : la plus proche du centre à {str(l_[0].get("distance_km", 0)).replace(".", ",")} km'
                       + (f" {E(l_[0]['direction'])}" if l_[0].get("direction") and l_[0].get("distance_km", 0) >= 0.3 else "")
                       + (f" ({E(l_[0]['nom'])})" if l_[0].get("nom") else "") + ". Demandez « où réparer mon vélo… » dans la boîte à questions.</p>")
    if blocs_q:
        corps.append('<section class="block" id="essentiels"><h2>Plages, marchés, randonnées, sport, quartiers et commodités</h2>' + "".join(blocs_q)
                     + '<p class="note">Source : OpenStreetMap (contributeurs, ODbL).</p></section>')

    # 02/01/2027 (Regard du voyageur : cimetières célèbres et lieux de mémoire) : robot_sepultures.py (Wikidata CC0)
    sep_ = ctx.get("sepultures", {}).get(str(v["id"]))
    if sep_:
        corps.append('<section class="block" id="sepultures"><h2>Cimetières et lieux de mémoire</h2>' + sepultures_html(sep_) + "</section>")
    # 02/01/2027 (Regard du voyageur : lieux de tournage de films et séries) : robot_tournages.py (Wikidata CC0)
    tn_ = ctx.get("tournages", {}).get(str(v["id"]))
    if tn_:
        corps.append('<section class="block" id="tournages"><h2>Lieux de tournage</h2>' + tournages_html(tn_) + "</section>")

    # Patrimoine
    if enc.get("unesco") or "patrimoine" in wps:
        h = '<section class="block" id="patrimoine"><h2>Patrimoine</h2>'
        if enc.get("unesco"):
            h += '<p class="lead">Inscrit au patrimoine mondial de l’UNESCO :</p><ul class="unesco">' + "".join(unesco_li(x) for x in (enc.get("unesco_details") or [{"nom": n} for n in enc["unesco"]])) + "</ul>"
        if "patrimoine" in wps:
            h += texte_html(wps["patrimoine"]["texte"])
        corps.append(h + "</section>")
    for rub, titre in (("culture", "Culture"), ("gastronomie", "Gastronomie"), ("geographie", "Géographie et climat"),
                       ("economie", "Économie"), ("sport", "Sport"), ("transports", "Transports")):
        if rub in wps:
            corps.append(f'<section class="block" id="{rub}"><h2>{titre}</h2>{texte_html(wps[rub]["texte"])}</section>')
    if enc.get("personnalites"):
        pers = "".join(f'<li><b>{E(x["nom"])}</b><span>{E(x["description"])}{(" · né en " + x["naissance"]) if x["naissance"] else ""}</span></li>'
                       for x in enc["personnalites"])
        corps.append(f'<section class="block" id="personnalites"><h2>Ils sont nés à {E(v["nom"])}</h2><ul class="persons">{pers}</ul>'
                     '<p class="note">Classées par notoriété internationale (nombre d’articles Wikipédia).</p></section>')
    enc["jumelages"] = [x for x in (enc.get("jumelages") or []) if x and len(re.sub(r"[\s.,;:·–-]+", "", x)) > 1]  # lignes vides (Geelong, 15/12/2026)
    if enc.get("jumelages"):
        corps.append(f'<section class="block" id="jumelages"><h2>Villes jumelées</h2><p class="lead">{E(v["nom"])} est jumelée avec : {E(", ".join(enc["jumelages"]))}.</p></section>')

    # Jours fériés à venir
    if feries:
        auj = date.today().isoformat()
        a_venir = [j for j in feries["jours"] if j["date"] >= auj][:12]
        if a_venir:
            lignes = "".join(f'<tr><td>{date_fr(j["date"])}</td><td>{E(j["nom_local"])}</td><td>{E(j["nom"])}</td></tr>' for j in a_venir)
            corps.append(f'<section class="block" id="feries"><h2>Jours fériés à venir</h2><div class="table-scroll"><table><thead><tr><th>Date</th>'
                         f'<th>Nom local</th><th>Nom anglais</th></tr></thead><tbody>{lignes}</tbody></table></div>'
                         f'<p class="note">Jours fériés nationaux, source Nager.Date. Commerces et musées peuvent être fermés.</p></section>')

    # Villes proches
    proches = "".join(f'<a href="../{w["slug"]}/">{E(w["nom"])}<span>{nombre(round(d))} km</span></a>' for d, w in v["proches"])
    corps.append(f'<section class="block" id="proches"><h2>Villes proches</h2><div class="near">{proches}</div></section>')
    ancres = [("en-bref", "En bref"), ("avis", "Notre avis"), ("histoire", "Histoire"), ("quand-partir", "Quand partir"), ("budget", "Budget"), ("formalites", "Formalités"),
              ("faire", "Activités"), ("alentours", "Aux alentours"), ("voir", "À voir"), ("manger", "Manger et boire"), ("dormir", "Dormir"),
              ("acheter", "Acheter"), ("patrimoine", "Patrimoine"), ("culture", "Culture"), ("gastronomie", "Gastronomie"),
              ("geographie", "Géographie"), ("personnalites", "Personnalités")]
    presentes = [(a, t) for a, t in ancres if any(f'id="{a}"' in b for b in corps)]
    if len(presentes) >= 3:
        corps.insert(sommaire_pos, '<nav class="sommaire" aria-label="Dans cette fiche">' + "".join(f'<a href="#{a}">{t}</a>' for a, t in presentes) + "</nav>")
    if guide:
        corps.append(f'<p class="note">Les rubriques « Le guide », « S’y rendre », « Se déplacer » et voisines reprennent l’article <a href="{E(guide["url"])}" rel="noopener" target="_blank">'
                     f'{E(guide["titre"])}</a> de Wikivoyage, le guide de voyage libre, sous licence <a href="https://creativecommons.org/licenses/by-sa/3.0/deed.fr" rel="noopener" target="_blank">CC BY-SA</a>.</p>')
    if wp:
        corps.append(f'<p class="note">Les textes « En bref », « Histoire » et suivants reprennent l’article <a href="{E(wp["url"])}" rel="noopener" target="_blank">'
                     f'{E(wp["titre"])}</a> de Wikipédia en français, sous licence <a href="https://creativecommons.org/licenses/by-sa/4.0/deed.fr" rel="noopener" target="_blank">CC BY-SA 4.0</a> '
                     f'(auteurs : voir l’historique de l’article). Faits historiques et jumelages : Wikidata.</p>')
    corps.append(f'<p class="note" style="margin-top:2.5rem">Fiche mise à jour le {ctx["maj_txt"]}. Une erreur ? Utilisez le lien « Signaler une erreur » en bas de chaque onglet.</p>')

    # Boîte à questions sur la ville
    corps.insert(sommaire_pos + (1 if len(presentes) >= 3 else 0), BOITE_QUESTIONS.format(nom=E(v["nom"]), slug=v["slug"]))

    # Export des données de la fiche, utilisées par la boîte à questions de tout le site
    def top(rub, n):
        return [{"nom": f["nom"], "type": f["type"], **({"cuisine": f["cuisine"]} if f.get("cuisine") else {}),
                 **({"adresse": f["adresse"]} if f.get("adresse") else {})}
                for f in sorted([f for f in lieux if f["rubrique"] == rub], key=lambda f: (-(notoriete(f) if rub == "voir" else 0), -f["infos"], f["nom"]))[:n]]
    donnees = {"nom": v["nom"], **({"nom_local": v["nom_local"]} if v.get("nom_local") and v["nom_local"] != v["nom"] else {}),  # carte « taxi » (31/12/2026)
               "slug": v["slug"], "gid": v["id"], "cc": v["pays"], "pays": nom_pays, "population": v["population"], "rang": v["rang"],
               "pop": populations(v, enc),
               "niveau": v["niveau"], "fuseau": v["fuseau"], "lat": v["lat"], "lon": v["lon"], "distance_paris": round(d_paris),
               "monnaie": pays.get("monnaie_nom", ""), "devise": devise, "taux": ctx["change"].get("taux", {}).get(devise),
               "langues": pays.get("langues", []), "indicatif": pays.get("indicatif", ""), "capitale": capitale,
               "langues_ici": ctx.get("langues_regions", {}).get(str(v["id"]), []),
               "signes": [x["nom"] for x in ctx.get("langue_signes", {}).get(v["pays"], [])],
               **({"paiements": {**ctx["paiements"][v["pays"]], **({"fr": ctx["paiements"]["FR"]} if v["pays"] != "FR" and ctx["paiements"].get("FR") else {})}}
                  if ctx.get("paiements", {}).get(v["pays"]) else {}),
               **({"sepultures": ctx["sepultures"][str(v["id"])]} if ctx.get("sepultures", {}).get(str(v["id"])) else {}),  # 02/01/2027
               **({"tournages": ctx["tournages"][str(v["id"])]} if ctx.get("tournages", {}).get(str(v["id"])) else {}),  # 02/01/2027
               "infos": total_infos, "maj": ctx["date_txt"]}
    if v.get("doublon_de"):
        donnees["doublon_de"] = v["doublon_de"][0]
    for k in ("fondation", "fondation_libelle", "altitude_m", "superficie_km2", "maire", "surnoms", "eaux", "anciens_noms", "unesco", "unesco_details", "site_officiel", "description"):
        if enc.get(k):
            donnees[k] = enc[k]
    if enc.get("jumelages"):
        donnees["jumelages"] = enc["jumelages"][:12]
    if enc.get("personnalites"):
        donnees["personnalites"] = [{"nom": x["nom"], "description": x["description"]} for x in enc["personnalites"][:8]]
    if wp.get("resume"):
        donnees["resume"] = couper_txt(wp["resume"], 700)
    if "histoire" in wps:
        donnees["histoire"] = couper_txt(wps["histoire"]["texte"], 900)
    if "gastronomie" in wps:
        donnees["gastronomie"] = couper_txt(wps["gastronomie"]["texte"], 600)
    if enc.get("evenements"):
        donnees["evenements"] = [{"date": e["date"], "nom": e["nom"]} for e in enc["evenements"][:12]]
    if ctx.get("meteo_passee", {}).get(str(v["id"])):
        donnees["meteo_passee"] = ctx["meteo_passee"][str(v["id"])]
    if ctx.get("journal_lieux", {}).get(str(v["id"])):
        donnees["changements"] = ctx["journal_lieux"][str(v["id"])][:30]  # 30 depuis le 01/01/2027 (boîte : « qu'est-ce qui a changé à X ? »), la fiche en montre 12
    fh_ = [[x["nom"], sorted(ctx["fetes_ed"][x["qid"]], key=lambda y: (y[0], y[1] or ""))[-12:]]
           for x in ((lire(f"fetes/{v['id']}.json") or {}).get("fetes") or []) if x.get("qid") in ctx.get("fetes_ed", {})]
    if fh_:
        donnees["fetes_hist"] = fh_[:10]  # éditions passées des festivals (boîte à questions), 08/12/2026
    rq_ = risques_ville(v, ctx)
    if rq_:
        donnees["risques"] = rq_  # séismes et volcans proches (fiche.js, boîte à questions), 08/12/2026
    pc_ = parcs_ville(v, ctx)
    if pc_ or (ctx.get("risques") or {}).get("n_p"):
        donnees["parcs_autres"] = parcs_autres_ville(v, ctx)  # régionaux et réserves (15/12/2026) : [] = aucun ou liste pas encore lue
        donnees["parcs"] = pc_  # [] = aucun parc proche (liste lue) ; absent = liste pas encore lue  # parcs nationaux proches (fiche.js, boîte à questions), 14/12/2026
    if ctx.get("gdacs", {}).get(pays.get("iso3", "")):
        donnees["catastrophes"] = ctx["gdacs"][pays["iso3"]]
    if ctx.get("mer", {}).get(str(v["id"])):
        donnees["mer"] = ctx["mer"][str(v["id"])]
    if ctx.get("popularite", {}).get(str(v["id"])):
        donnees["popularite"] = ctx["popularite"][str(v["id"])]
    if ctx.get("carburants", {}).get(str(v["id"])):
        donnees["carburants"] = dict(ctx["carburants"][str(v["id"])], maj=ctx.get("carburants_maj", "")[:10])
    if len(ctx.get("pop_hist", {}).get(str(v["id"])) or []) >= 2:
        donnees["population_hist"] = ctx["pop_hist"][str(v["id"])][-15:]
    if meteo:
        donnees["meteo"] = [{"date": j["date"], "max": j["max"], "min": j["min"], "pluie": j["pluie_mm"], "ciel": meteo_fr(j["code"])} for j in meteo["jours"]]
        if meteo.get("air"):
            donnees["air"] = dict(meteo["air"], qualite=qualite_air(meteo["air"]["indice"]))
    if clim.get("mois"):
        donnees["climat"] = clim["mois"]
        donnees["meilleurs_mois"] = [MOIS_LONG[i] for i, k in meilleurs_mois(clim["mois"]).items() if k == "ideal"]
        donnees["mois_possibles"] = [MOIS_LONG[i] for i, k in meilleurs_mois(clim["mois"]).items() if k == "possible"]
    if cout:
        donnees["cout"] = {"indice": cout["indice"], "annee": cout["annee"],
                           "prix": {"café": round(2.5 * cout["indice"], 1), "repas simple": round(15 * cout["indice"]),
                                    "dîner au restaurant": round(35 * cout["indice"]), "ticket de transport": round(2.2 * cout["indice"], 1),
                                    "nuit d’hôtel moyen": round(110 * cout["indice"]), "budget par jour (moyen)": round(150 * cout["indice"])}}
    if vis_:
        donnees["visiteurs"] = vis_
    if devise and devise != "EUR" and ctx.get("change_hist", {}).get(devise):
        donnees["change_hist"] = ctx["change_hist"][devise]
    if ctx["formalites"]:
        donnees["formalites"] = {n: formalite_fr(ctx["formalites"].get(pp, {}).get(v["pays"], ""), pp, v["pays"]) for pp, n in PASSEPORTS.items()}
    if securite_hist(v["pays"], ctx):
        donnees["securite_hist"] = securite_hist(v["pays"], ctx)
    if ctx["formalites"] and form_hist(v["pays"], ctx):
        donnees["formalites_hist"] = form_hist(v["pays"], ctx)
    if cout and len(cout_hist(v["pays"], ctx)) >= 2:
        donnees["cout"]["hist"] = cout_hist(v["pays"], ctx)
    if alerte:
        donnees["securite"] = {"niveau": alerte["niveau"], "libelle": NIVEAU_ALERTE[alerte["niveau"]][0]}
    if feries:
        auj = date.today().isoformat()
        donnees["feries"] = [{"date": date_fr(j["date"]), "nom": nom_ferie(j)} for j in feries["jours"] if j["date"] >= auj][:6]
    for rub, n in (("voir", 10), ("manger", 10), ("dormir", 8), ("faire", 8), ("acheter", 6)):
        t = top(rub, n)
        if t:
            donnees[rub] = t
            donnees["nb_" + rub] = sum(1 for f in lieux if f["rubrique"] == rub)
    donnees.update({k: x for k, x in essentiels.items() if not k.startswith("_")})
    if autour:
        donnees["alentours"] = [{"nom": f["nom"], "type": f["type"], "km": f["distance_km"], "direction": f["direction"],
                                 "patrimoine_mondial": f.get("patrimoine_mondial", False)} for f in autour[:10]]
    sl_ = specialites_locales(v)
    if sl_:
        donnees["specialites_locales"] = sl_
    donnees["proches"] = [{"nom": w["nom"], "slug": w["slug"], "km": round(d)} for d, w in v["proches"]]
    if ctx["urgences"].get(v["pays"]):
        donnees["urgences"] = ctx["urgences"][v["pays"]]
    if tr and tr.get("lignes"):
        donnees["transports"] = tr
    if tnuit:
        donnees["trains_nuit"] = tnuit
    if av_ville.get("ville"):
        donnees["avis_ville"] = av_ville["ville"][:10]
    if lg:
        donnees["phrases"] = {"langue": lg_nom, "lignes": lg["lignes"][:20], "url": lg["url"], "titre": lg["titre"]}
    if pr:
        donnees["pratique"] = pr
    bq2_ = baignade_proche(v, ctx)
    if bq2_:
        donnees["baignade"] = bq2_
    # 31/12/2026 (4e séance, Regard du voyageur « événements datés ») : agenda DATAtourisme lisible par la boîte (« agenda à Blaye »,
    # « que faire ce week-end à Blaye »), jusque-là seulement dans la section HTML des fiches complètes ; événements passés écartés.
    auj_ = date.today().isoformat()
    ag_ = [x for x in ((ctx.get("datatourisme") or {}).get(str(v["id"])) or {}).get("evenements", [])
           if x.get("n") and x.get("du") and (x.get("au") or x["du"]) >= auj_]
    if ag_:
        donnees["agenda"] = [[x["n"], x["du"], x.get("au") or x["du"], x.get("a") or ""] for x in sorted(ag_, key=lambda x: x["du"])[:15]]
    pe_ = ctx.get("pourboire_eau", {}).get(v["pays"], {})
    if pe_.get("pourboire") or pe_.get("eau"):
        donnees["pourboire_eau"] = {k: pe_[k] for k in ("pourboire", "eau", "url", "titre") if pe_.get(k)}
    if cv:
        donnees["conseils_ville"] = cite
        donnees["arnaques"] = [t for g, t in extraits_arnaques(cv, 4) if g != "t"][:3]
        donnees["conseils"] = {"niveau": cv.get("niveau", 0), "texte": cv.get("niveau_texte", ""),
                               "zones": [t for g, t in cv["sections"].get("avertissements", []) if g == "t"][1:9], "fd": slug_fd(nom_pays)}
    if v.get("representations"):
        donnees["representations"] = [{k: x[k] for k in ("pays", "type", "nom", "adresse", "telephone", "site", "km")} for x in v["representations"]]
    sante_ = [f for f in lieux if f["rubrique"] == "sante"]
    if sante_:
        sante_.sort(key=lambda f: (f.get("urgences") != "oui", f["type"] not in ("Hôpital", "Clinique"), -f["infos"]))
        donnees["sante"] = [{"nom": f["nom"], "type": f["type"], "adresse": f.get("adresse", ""), "telephone": f.get("telephone", ""),
                             "urgences": f.get("urgences", "")} for f in sante_[:8]]
        donnees["nb_sante"] = len(sante_)
    if aeros:
        _co = ctx.get("aeroports_coords", {})  # 31/12/2026 : coordonnées (robot_aeroports.py, aeroports_meta.json « coords »)
        donnees["aeroports"] = [{"code": x[0], "nom": x[1], "km": x[2], "international": bool(x[3]),
                                 **({"lat": _co[x[0]][0], "lon": _co[x[0]][1]} if x[0] in _co else {})} for x in aeros]
    if gs.get("aller"):
        donnees["aller"] = couper_txt(gs["aller"]["texte"], 700)
    if acces:
        donnees["acces"] = {k: [{"nom": f["nom"], "km": round(d_, 1), "adresse": f.get("adresse", "")} for d_, f in l] for k, l in acces.items()}
    red_ok = {k: red[k] for k in ("accroche", "conseils", "a_eviter", "quand_partir", "un_jour") if red.get(k)}
    if red_ok:
        donnees["avis"] = red_ok
    if dec_html:
        donnees["decouvertes"] = dec_html
    ecrire_gz(f"villes/{v['slug']}/donnees.json.gz", donnees)
    if tous:
        cles = ("nom", "type", "rubrique", "adresse", "horaires", "cuisine", "etoiles", "payant", "site", "telephone",
                "fauteuil", "terrasse", "wifi", "distance_km", "direction", "patrimoine_mondial", "id", "lat", "lon", "wikidata", "n", "urgences",
                "wikivoyage", "histoire", "avis_moy", "avis_n", "avis", "vege", "chiens", "nom_local", "enfants")  # enfants : 29/12/2026  # vege, chiens : 15/12/2026 ; nom_local : 21/12/2026
        export = [{k: f[k] for k in cles if f.get(k)} for f in sorted(tous, key=lambda f: (f["rubrique"], -(notoriete(f) if f["rubrique"] == "voir" else 0), -f["infos"], f["nom"]))]
        plafond = {"phare": 600, "intermediaire": 60, "autre": 15}[v["niveau"]]  # adresses par rubrique (poids du site)
        plafond_voir = {"phare": 600, "intermediaire": 80, "autre": 25}[v["niveau"]]  # lieux à voir : de quoi composer 2 à 3 jours d'itinéraires (14/12/2026)
        gardes = {}
        # Les adresses de sport (magasins, salles, piscines, vélos) ont leur propre quota de 30 : elles ne chassent pas les autres
        # et les aires de jeux (pour les familles) un quota de 10 (29/11/2026)
        sport_ = set(essentiels.get("_types_sport", ()))
        # 29/12/2026 : nouvelles rubriques (végétarien / végan, chiens acceptés, dormir pas cher) avec leur propre quota : dans les
        # grandes villes, les 600 adresses « manger » triées par richesse d'informations ne laissaient AUCUN restaurant végétarien
        # (Sydney, Kyoto) et la boîte répondait « aucun signalé »
        q_ = {"phare": 1, "intermediaire": 0, "autre": 0}[v["niveau"]]
        def quota_(f):
            t_ = f.get("type")
            if t_ in sport_:
                return ("sport", max(plafond, 30))
            if t_ == "Aire de jeux":
                return ("jeux", 10)
            if f["rubrique"] == "manger" and f.get("vege"):
                return ("vege", 80 if q_ else 15)
            if f.get("chiens") in ("oui", "en terrasse") and f["rubrique"] in ("manger", "dormir"):
                return ("chiens", 40 if q_ else 10)
            if f.get("enfants") and f["rubrique"] in ("manger", "dormir"):  # en famille, 29/12/2026
                return ("enfants", 40 if q_ else 10)
            if f["rubrique"] == "dormir" and t_ in ("Auberge de jeunesse", "Camping", "Maison d’hôtes"):
                return ("budget", 80 if q_ else 10)
            return (f["rubrique"], plafond_voir if f["rubrique"] == "voir" else plafond)
        export = [f for f in export if gardes.setdefault(quota_(f)[0], []).append(1) or len(gardes[quota_(f)[0]]) <= quota_(f)[1]]
        ecrire_gz(f"villes/{v['slug']}/lieux.json.gz", {"date": rubs["date"], "rayon_km": rubs.get("rayon_km"),
                                                         "rayon_alentours_km": rubs.get("rayon_alentours_km"), "lieux": export})
    # Ligne compacte pour les outils (itinéraire, « où partir », comparateur)
    types_ = [f["type"] for f in tous]
    culture = sum(1 for t in types_ if t in ("Musée", "Monument", "Château", "Site archéologique", "Galerie", "Monastère", "Fort", "Ruines")) + 5 * len(enc.get("unesco", []))
    nature = sum(1 for t in types_ if t in ("Parc national", "Réserve naturelle", "Espace naturel protégé", "Cascade", "Sommet", "Grotte", "Volcan", "Glacier", "Sentier de randonnée"))
    plage = any(t in ("Plage", "Plage aménagée", "Baignade") for t in types_)
    ski = "Station de ski" in types_
    nbr = {r: sum(1 for f in lieux if f["rubrique"] == r) for r in ("voir", "manger", "dormir", "faire")}
    cm = clim.get("mois")
    ctx["monde"].append([v["slug"], v["nom"], v["pays"], round(v["lat"], 2), round(v["lon"], 2), v["population"],
                         {"phare": 0, "intermediaire": 1, "autre": 2}[v["niveau"]],
                         [round(m["tmax"]) for m in cm] if cm else 0, [round(m["tmin"]) for m in cm] if cm else 0,
                         [m["pluie_mm"] for m in cm] if cm else 0,
                         nbr["voir"], nbr["manger"], nbr["dormir"], nbr["faire"], culture, nature, 1 if plage else 0, 1 if ski else 0,
                         [aeros[0][0], aeros[0][2]] if aeros else 0])
    cpt = ctx["compteur"]
    cpt["informations"] += total_infos
    cpt["lieux"] += len(tous)
    cpt["textes"] += len(wps) + (1 if wp.get("resume") else 0)
    cpt["photos"] += (1 if enc.get("photo") else 0) + dec_html.count("<figure>")
    cpt["villes_enrichies"] += 1 if (tous or enc) else 0
    cpt["villes_pauvres"] = cpt.get("villes_pauvres", 0) + (1 if total_infos < 10000 else 0)  # petites villes (08/12/2026)
    cpt["wikipedia_autre"] = cpt.get("wikipedia_autre", 0) + (1 if 'id="wikipedia-autre"' in dec_html else 0)
    cpt["wikivoyage_autre"] = cpt.get("wikivoyage_autre", 0) + (1 if 'id="wikivoyage-autre"' in dec_html else 0)
    cpt["photos_alentours"] = cpt.get("photos_alentours", 0) + (1 if ">Photos aux alentours de " in dec_html else 0)
    # 29/12/2026 : villes dont l'itinéraire est complet (static/visite.js) : au moins 4 lieux « À voir » situés et une adresse
    # pour déjeuner = une vraie journée ; 8 lieux = deux journées ; « avec incontournable » = au moins un lieu connu (≥ 5 Wikipédia
    # ou patrimoine mondial). Mesure publiée dans static/compteur.json (« itineraires »).
    nv_ = sum(1 for f in tous if f.get("rubrique") == "voir" and isinstance(f.get("lat"), (int, float)))
    nm_ = any(f.get("rubrique") == "manger" and isinstance(f.get("lat"), (int, float)) for f in tous)
    it_ = cpt.setdefault("itineraires", {"un_jour": 0, "deux_jours": 0, "avec_incontournable": 0, "villes": 0})
    it_["villes"] += 1
    it_["un_jour"] += 1 if nv_ >= 4 and nm_ else 0
    it_["deux_jours"] += 1 if nv_ >= 8 and nm_ else 0
    it_["avec_incontournable"] += 1 if any(f.get("rubrique") in ("voir", "alentours") and ((f.get("n") or 0) >= 5 or f.get("patrimoine_mondial"))
                                           for f in tous) else 0

    desc = f"Guide de voyage de {v['nom']} ({nom_pays}) : lieux à voir, où manger, où dormir, météo, jours fériés et infos pratiques."
    if v["niveau"] == "phare" and (wps or gs or wp):
        ecrire_gz(f"villes/{v['slug']}/textes.json.gz", {"resume": wp.get("resume", ""), "textes": {k: x["texte"] for k, x in wps.items()},
                                                        "guide": {k: x["texte"] for k, x in gs.items()}})
    if v["niveau"] != "phare" and not ctx.get("pages_completes"):  # pages légères (poids du site) : tout sauf les villes phares
        # Page légère : le reste de la fiche est construit dans le navigateur à partir des fichiers compressés
        donnees["complet"] = {"textes": {k: x["texte"] for k, x in wps.items()}, "resume": wp.get("resume", ""),
                              "guide": {k: x["texte"] for k, x in gs.items()},
                              "guide_source": {"titre": guide.get("titre"), "url": guide.get("url")} if guide else None,
                              "wikipedia": {"titre": wp.get("titre"), "url": wp.get("url")} if wp else None,
                              "evenements": enc.get("evenements", []), "photo": enc.get("photo"), "blason": enc.get("blason"),
                              "alentours": [{"nom": f["nom"], "type": f["type"], "km": f.get("distance_km"), "direction": f.get("direction"),
                                             "patrimoine_mondial": f.get("patrimoine_mondial", False), "id": f["id"]} for f in autour[:40]],
                              "facts": [(k, val) for k, val in facts]}
        ecrire_gz(f"villes/{v['slug']}/donnees.json.gz", donnees)
        leger = (f'<section class="hero"><p class="crumbs"><a href="../../">Accueil</a> › <a href="../../pays/#{pays.get("continent", "")}">{E(cont)}</a> › <a href="../../pays/{v["pays"].lower()}/">{E(nom_pays)}</a></p>'
                 f'<h1 class="city">{E(v["nom"])}</h1><p class="coords">{coords}</p>'
                 f'<p class="tagline">{E(v["nom"])}, {texte_population(populations(v, enc))}, {E(nom_pays)}. {nombre(total_infos)} informations dans cette fiche.</p></section>'
                 + (f'<p class="note" id="doublon">Cette fiche fait double emploi avec la fiche principale de <a href="../{E(v["doublon_de"][0])}/">{E(v["doublon_de"][1])}</a> '
                    '(même ville, enregistrée deux fois dans GeoNames) : elle n’apparaît plus dans la recherche, et ses informations peuvent être moins complètes.</p>' if v.get("doublon_de") else "")
                 + f'<div id="fiche-dyn" data-slug="{v["slug"]}" data-niveau="{v["niveau"]}"' + ('' if tous else f' data-sans-lieux="{v["slug"]}"') + '><p class="note">Chargement de la fiche…</p></div>')
        return page_legere("../../", f"{v['nom']} ({nom_pays}) – Dix Mille Escales", desc, leger, image=(enc.get("photo") or {}).get("url"))
    if not tous:  # 01/01/2027 : aucun lieux.json.gz écrit → le navigateur ne le demande plus (ESPACE2_JS)
        corps.append(f'<i hidden data-sans-lieux="{v["slug"]}"></i>')
    return page("../../", f"{v['nom']} ({nom_pays}) – Dix Mille Escales", desc, "\n".join(corps), image=(enc.get("photo") or {}).get("url"))


def section_alentours(v, autour, rubs):
    """Aux alentours : idées d'excursions à la journée, puis tous les sites notables classés par distance."""
    h = '<section class="block" id="alentours"><h2>Aux alentours</h2>'
    # Idées d'excursions : patrimoine mondial, grands sites et villes voisines, à moins de 2 h
    poids = {"Parc national": 3, "Château": 3, "Site archéologique": 3, "Monastère": 2, "Cascade": 2, "Grotte": 2,
             "Plage": 1, "Espace naturel protégé": 2, "Volcan": 3, "Glacier": 3, "Parc d’attractions": 2, "Sommet": 1}
    idees = sorted(autour, key=lambda f: (-(5 if f.get("patrimoine_mondial") else 0) - poids.get(f["type"], 0) - (1 if f.get("wikidata") else 0),
                                          f.get("distance_km", 99)))[:6]
    villes = [(d, w) for d, w in v["proches"] if 15 <= d <= 150][:4]
    if idees or villes:
        h += '<h3>Idées d’excursions à la journée</h3><ul class="excursions">'
        for f in idees:
            badge = '<span class="unesco-tag">Patrimoine mondial</span>' if f.get("patrimoine_mondial") else ""
            h += (f'<li><b>{E(f["nom"])}{badge}</b><span class="d">{E(f["type"])} · {str(f["distance_km"]).replace(".", ",")} km {E(f["direction"])}'
                  f' · ≈ {duree(f["distance_km"])} de route</span></li>')
        for d, w in villes:
            h += (f'<li><b><a href="../{w["slug"]}/">{E(w["nom"])}</a></b><span class="d">Ville voisine · {nombre(round(d))} km · ≈ {duree(d)} de route</span></li>')
        h += "</ul><p class=\"note\">Temps de route estimés à vol d’oiseau, à titre indicatif.</p>"
    if autour:
        types = {}
        for f in autour:
            types[f["type"]] = types.get(f["type"], 0) + 1
        h += (f'<h3 style="margin-top:1.6rem">Tous les sites notables à moins de {rubs.get("rayon_alentours_km", 50)} km</h3>'
              f'<div class="chips" data-filter-for="l-alentours"></div><ul class="places" id="l-alentours">')
        limite_ = {"phare": 60, "intermediaire": 25, "autre": 12}.get(v["niveau"], 25)
        for f in autour[:limite_]:
            _osm = str(f.get("id") or "")[4:].split("/")
            _carte = (f'<div class="i"><a href="https://www.openstreetmap.org/{_osm[0]}/{_osm[1]}" rel="nofollow noopener" target="_blank">Carte</a></div>'
                      if len(_osm) == 2 and all(_osm) else "")
            h += (f'<li data-type="{E(f["type"])}" style="--c:var(--alentours)"><h3>{E(f["nom"])}</h3>'
                  f'<div class="m">{E(f["type"])} · {str(f["distance_km"]).replace(".", ",")} km {E(f["direction"])}'
                  f'{" · patrimoine mondial" if f.get("patrimoine_mondial") else ""}</div>'
                  + (f'<div class="i">Horaires : {E(horaires_fr(f["horaires"]))}</div>' if f.get("horaires") else "")
                  + _carte + '</li>')
        h += "</ul>"
        if len(autour) > limite_:
            h += f'<button type="button" class="tout-voir" data-rub="alentours" data-n="{len(autour)}">Voir les {nombre(len(autour))} sites des alentours</button>'
    return h + "</section>"


def acces_temps(km):
    """Temps depuis le centre : à pied jusqu'à 1,5 km, sinon en voiture ou en taxi."""
    if km < 1.5:
        return f"≈ {max(2, round(km / 4.5 * 60))} min à pied"
    return f"≈ {duree(km)} en taxi"


def duree(km):
    h = km * 1.3 / 70  # détours de la route, 70 km/h de moyenne
    if h < 1:
        return f"{max(10, round(h * 60 / 5) * 5)} min"
    return f"{int(h)} h {round((h % 1) * 60 / 5) * 5:02d}".replace(" 00", "")


def avec_robots(txt, v=None):
    """Ajoute à une fiche rédigée à la main le bloc des données collectées par les robots (rendu dans le navigateur)."""
    # 29/12/2026 : Lisbonne (écrite à la main) n'avait pas de boîte à questions : ni « que faire en 1 jour ? », ni les
    # incontournables, ni végétarien / chiens / pas cher dans la boîte. Même boîte que les fiches générées, avec ses scripts.
    boite = ""
    if v and 'class="q-input"' not in txt and 'id="questions"' not in txt:  # (« q-input » figure déjà dans le CSS de la page)
        boite = BOITE_QUESTIONS.format(nom=E(v["nom"]), slug=v["slug"])
        # 29/12/2026 (séance 2) : la page écrite à la main n'a pas les styles de la boîte : les exemples débordaient sur téléphone
        boite += ('<style>#questions .q-form{display:flex;gap:.5rem;flex-wrap:wrap}#questions .q-input{flex:1 1 12rem;min-width:0}'
                  '#questions .q-sugg{display:flex;flex-wrap:wrap;gap:.4rem;margin:.8rem 0 0}#questions .q-sugg button{max-width:100%;white-space:normal;'
                  'font-size:.86rem;padding:.3rem .75rem;border-radius:999px;border:1px solid #ccc;background:transparent;cursor:pointer}'
                  '#questions .q-rep{overflow-wrap:anywhere}#questions .q-rep img,#questions .q-rep table{max-width:100%}'
                  '@media (max-width:700px){#questions .q-sugg button,#questions .q-btn{font-size:1rem;min-height:44px}}</style>')  # 16 px / 44 px sur téléphone
        if "static/questions.js" not in txt:
            boite += '<script src="../../static/questions.js" defer></script>'
    bloc = (boite + '<section id="donnees-robots" data-root="../../" aria-label="Données mises à jour chaque nuit"></section>'
            '<script src="../../static/robots-fiche.js" defer></script><script src="../../static/onglets.js" defer></script>'
            '<script src="../../static/hors-ligne.js" defer></script>')  # application hors ligne (29/12/2026)
    # 29/12/2026 (séance 2, vérification en ligne) : sur Lisbonne, la boîte répondait « Impossible de charger la fiche » :
    # la page écrite à la main n'avait pas le relais vers les espaces de données (donnees.json.gz y est déplacé)
    if "window.__e2" not in txt:
        txt = re.sub(r"(<head[^>]*>)", lambda m_: m_.group(1) + ESPACE2_JS, txt, count=1) if re.search(r"<head[^>]*>", txt) else ESPACE2_JS + txt
    return txt.replace("</main>", bloc + "</main>", 1) if "</main>" in txt else txt.replace("</body>", bloc + "</body>", 1)


PAYS_JS = """<script>
(function(){var q=document.getElementById('pays-q');if(!q)return;var box=document.getElementById('pays-liste'),note=document.getElementById('pays-note'),nomp=box.getAttribute('data-pays'),L=null;
function n(t){return (t||'').toLowerCase().normalize('NFD').replace(/[\\u0300-\\u036f]/g,'');}
function E(t){return String(t).replace(/[&<>"]/g,function(c){return {'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c];});}
function rendre(){var t=n(q.value.trim()),l=L.filter(function(r){return !t||n(r[0]+' '+r[4]).indexOf(t)>-1;});
box.innerHTML=l.slice(0,300).map(function(r){return '<a href="../../villes/'+r[1]+'/">'+E(r[0])+'<span>'+new Intl.NumberFormat('fr-FR').format(r[3])+' hab.</span></a>';}).join('');
note.textContent=l.length>300?'300 premières villes sur '+l.length+' : affinez la recherche.':(l.length?'':'Aucune ville ne correspond.');}
fetch('villes.json').then(function(r){if(!r.ok)throw 0;return r.json();}).then(function(d){L=d;rendre();}).catch(function(){
fetch('../../static/index.json').then(function(r){return r.json();}).then(function(d){L=d.filter(function(r){return r[2]===nomp;});rendre();});});
q.addEventListener('input',function(){if(L)rendre();});})();
</script>"""


def outils(ctx):
    """Pages des outils : planificateur d'itinéraire, « où partir », comparateur, préparation, carnet, convertisseur."""
    pp = "".join(f'<option>{n}</option>' for n in PASSEPORTS.values())
    def outil(chemin, titre, desc, corps, scripts):
        sc = "".join(f'<script src="../static/{x}.js"></script>' for x in ["outils-commun"] + scripts + ["langue"])
        html_ = page("../", f"{titre} – Dix Mille Escales", desc,
                     f'<section class="hero"><p class="crumbs"><a href="../">Accueil</a> › <a href="../outils/">Outils</a></p>'
                     f'<h1 class="city" style="font-size:clamp(2.2rem,6.5vw,4.2rem)">{titre}</h1><p class="tagline">{desc}</p></section>{corps}')
        ecrire(f"{chemin}/index.html", html_.replace("</body>", sc + "</body>"))
    outil("itineraire", "Planificateur d’itinéraire", "Choisissez vos villes, vos dates et vos envies : l’ordre des étapes, les trajets, le programme jour par jour, le budget et la préparation sont calculés pour vous.",
          f'''<form id="itin" class="o-form">
<div class="o-champ o-large"><label for="itin-q">Ajouter une ville</label><input id="itin-q" type="search" autocomplete="off" placeholder="Tapez le nom d’une ville…"></div>
<ul id="itin-villes" class="o-choix"></ul>
<label class="o-coche"><input type="checkbox" id="itin-depart" checked> La première ville est mon point de départ</label>
<div class="o-grille">
<div class="o-champ"><label for="itin-jours">Nombre de jours</label><input id="itin-jours" type="number" min="1" max="120" value="10"></div>
<div class="o-champ"><label for="itin-mois">Mois du voyage</label><select id="itin-mois"></select></div>
<div class="o-champ"><label for="itin-pers">Voyageurs</label><input id="itin-pers" type="number" min="1" max="20" value="2"></div>
<div class="o-champ"><label for="itin-budget">Budget</label><select id="itin-budget"><option value="petit">Petit budget</option><option value="moyen" selected>Moyen</option><option value="confort">Confort</option></select></div>
<div class="o-champ"><label for="itin-passeport">Passeport</label><select id="itin-passeport">{pp}</select></div>
</div>
<fieldset class="o-envies"><legend>Vos envies</legend><div id="itin-envies"></div></fieldset>
<button type="submit" class="o-go">Créer mon itinéraire</button></form><div id="itin-res" class="o-res" aria-live="polite"></div>''', ["itineraire"])
    outil("ou-partir", "Où partir ?", "Un mois, une température, vos envies : les villes idéales du monde entier, parmi toutes celles du guide.",
          '''<form id="op" class="o-form"><div class="o-grille">
<div class="o-champ"><label for="op-mois">Mois</label><select id="op-mois"></select></div>
<div class="o-champ"><label for="op-tmin">Température l’après-midi, au moins</label><input id="op-tmin" type="number" value="20"></div>
<div class="o-champ"><label for="op-tmax">Au plus</label><input id="op-tmax" type="number" value="30"></div>
<div class="o-champ"><label for="op-pluie">Pluie du mois, au plus (mm)</label><input id="op-pluie" type="number" value="80"></div>
<div class="o-champ"><label for="op-envie">Envie</label><select id="op-envie"><option value="tout">Peu importe</option><option value="plage">Plage</option><option value="culture">Culture et monuments</option><option value="nature">Nature</option><option value="gastronomie">Gastronomie</option><option value="ski">Ski</option></select></div>
<div class="o-champ"><label for="op-cont">Continent</label><select id="op-cont"><option value="">Partout</option><option value="EU">Europe</option><option value="AF">Afrique</option><option value="AS">Asie</option><option value="NA">Amérique du Nord et centrale</option><option value="SA">Amérique du Sud</option><option value="OC">Océanie</option></select></div>
<div class="o-champ"><label for="op-budget">Budget</label><select id="op-budget"><option value="">Peu importe</option><option value="moyen">Moins cher que la France</option><option value="petit">Bien moins cher</option></select></div>
<div class="o-champ"><label for="op-taille">Villes</label><select id="op-taille"><option value="">Toutes</option><option value="grandes">Grandes villes</option><option value="petites">Petites villes</option></select></div>
<div class="o-champ"><label for="op-dist">Distance de Paris, au plus</label><select id="op-dist"><option value="0">Peu importe</option><option value="1500">1 500 km</option><option value="3000">3 000 km</option><option value="6000">6 000 km</option></select></div>
</div><label class="o-coche"><input type="checkbox" id="op-visa"> Sans visa pour un passeport français</label> <label class="o-coche"><input type="checkbox" id="op-sur" checked> Pays sûrs seulement (niveau 1 ou 2)</label>
<button type="submit" class="o-go">Trouver</button></form><div id="op-res" class="o-res" aria-live="polite"></div>''', ["ou-partir"])
    outil("comparer", "Comparer des villes", "Deux à quatre villes côte à côte : climat, budget, visa, sécurité, nombre de lieux, accès.",
          '''<form id="cmp" class="o-form" onsubmit="return false"><div class="o-grille"><div class="o-champ o-large"><label for="cmp-q">Ajouter une ville</label><input id="cmp-q" type="search" autocomplete="off" placeholder="Tapez le nom d’une ville…"></div>
<div class="o-champ"><label for="cmp-mois">Mois du voyage</label><select id="cmp-mois"></select></div></div><ul id="cmp-villes" class="o-choix"></ul></form><div id="cmp-res" class="o-res"></div>''', ["comparer"])
    outil("preparer", "Préparer son départ", "Papiers, argent, valise, santé : la liste à cocher pour vos destinations et votre mois de voyage.",
          f'''<form id="prep" class="o-form" onsubmit="return false"><div class="o-grille"><div class="o-champ o-large"><label for="prep-q">Ajouter une destination</label><input id="prep-q" type="search" autocomplete="off" placeholder="Tapez le nom d’une ville…"></div>
<div class="o-champ"><label for="prep-mois">Mois</label><select id="prep-mois"></select></div><div class="o-champ"><label for="prep-pp">Passeport</label><select id="prep-pp">{pp}</select></div></div>
<ul id="prep-villes" class="o-choix"></ul></form><div id="prep-res" class="o-res"></div>
<script>document.addEventListener("DOMContentLoaded",function(){{var D=window.DME,E=D.E,ch=[],f=document.getElementById("prep"),m=f.querySelector("#prep-mois");
m.innerHTML=D.MOIS.map(function(x,i){{return "<option value="+i+">"+x+"</option>";}}).join("");m.value=String(new Date().getMonth());
function r(){{var ul=f.querySelector("#prep-villes");ul.innerHTML=ch.map(function(s,i){{var v=D.ville(s);return "<li>"+E(v?v.nom:s)+" <button type=button data-i="+i+">✕</button></li>";}}).join("")||"<li class=o-vide>Ajoutez une ou plusieurs destinations.</li>";
ul.querySelectorAll("button").forEach(function(b){{b.onclick=function(){{ch.splice(+b.getAttribute("data-i"),1);r();}};}});
if(!ch.length){{document.getElementById("prep-res").innerHTML="";return;}}var L=D.preparation(ch.map(D.ville),+m.value,f.querySelector("#prep-pp").value);
document.getElementById("prep-res").innerHTML="<div class=o-prep>"+Object.keys(L).map(function(k){{return "<div><h3>"+E(k)+"</h3><ul class=o-cases>"+L[k].map(function(x){{return "<li><label><input type=checkbox> "+x+"</label></li>";}}).join("")+"</ul></div>";}}).join("")+"</div><div class=o-actions><button type=button onclick=window.print()>Imprimer la liste</button></div>";}}
D.chargerMonde().then(function(){{D.choixVille(f.querySelector("#prep-q"),function(s){{if(ch.indexOf(s)<0)ch.push(s);r();}});r();}});m.onchange=r;f.querySelector("#prep-pp").onchange=r;}});</script>''', [])
    ecrire("assurance/index.html", page("../", "Assurance, santé et rapatriement – Dix Mille Escales", "Ce qu’il faut vérifier avant de partir, et que faire en cas de problème de santé à l’étranger.",
           '''<section class="hero"><p class="crumbs"><a href="../">Accueil</a> › <a href="../outils/">Outils</a></p>
<h1 class="city" style="font-size:clamp(2.2rem,6.5vw,4.2rem)">Assurance, santé et rapatriement</h1>
<p class="tagline">Ce qu’il faut vérifier avant de partir, et les bons réflexes en cas de problème de santé à l’étranger. Guide général : il ne remplace pas votre contrat ni l’avis d’un professionnel.</p></section>
<div class="prose">
<h2>1. Ce que vous avez peut-être déjà</h2>
<p><b>La carte européenne d’assurance maladie</b> (CEAM), gratuite et délivrée par votre caisse d’assurance maladie, permet d’être soigné dans les pays de l’Union européenne, de l’Espace économique européen, en Suisse et au Royaume-Uni, aux conditions du pays. Elle ne couvre pas le rapatriement. Demandez-la au moins deux semaines avant le départ.</p>
<p><b>Votre carte bancaire</b> inclut souvent une assistance et une assurance voyage, surtout les cartes haut de gamme, à condition d’avoir payé le voyage avec elle. Lisez la notice : montants, durée maximale du séjour, pays exclus.</p>
<p><b>Votre mutuelle ou complémentaire santé</b> prend parfois en charge des soins à l’étranger : renseignez-vous avant de partir.</p>
<h2>2. Ce qu’un bon contrat doit couvrir</h2>
<ul>
<li><b>Les frais médicaux et d’hospitalisation à l’étranger</b>, avec un plafond élevé hors d’Europe : une hospitalisation aux États-Unis, au Canada ou au Japon peut coûter plusieurs dizaines de milliers d’euros.</li>
<li><b>Le rapatriement médical</b> vers votre pays, sans plafond ou avec un plafond très élevé.</li>
<li><b>L’avance des frais</b> : sinon, il faut payer sur place et se faire rembourser au retour.</li>
<li>Une <b>assistance joignable jour et nuit</b>, dans votre langue.</li>
<li>Les <b>activités prévues</b> : sports à risque, plongée, randonnée en altitude ou ski sont souvent exclus sans option.</li>
<li>La <b>durée</b> et les <b>pays</b> du voyage, la <b>franchise</b>, et les éventuelles <b>exclusions</b> (maladies déjà connues, grossesse).</li>
</ul>
<p>Pour certains pays, une assurance est obligatoire pour obtenir le visa ou entrer sur le territoire : vérifiez dans les formalités de la fiche du pays et sur les Conseils aux voyageurs.</p>
<h2>3. Avant de partir</h2>
<ul>
<li>Notez le numéro d’assistance et le numéro de contrat, gardez-les sur vous et en version numérique.</li>
<li>Consultez votre médecin ou un centre de vaccinations internationales 4 à 6 semaines avant le départ (vaccins, traitement préventif du paludisme selon la destination). Voir le <a href="https://www.pasteur.fr/fr/centre-medical/preparer-son-voyage" rel="noopener" target="_blank">centre médical de l’Institut Pasteur</a>.</li>
<li>Emportez vos médicaments habituels en quantité suffisante, dans leur boîte, avec l’ordonnance (traduite si possible).</li>
<li>Inscrivez-vous sur le service <b>Ariane</b> du ministère des Affaires étrangères, pour être prévenu et joint en cas de crise.</li>
</ul>
<h2>4. En cas de problème sur place</h2>
<ul>
<li><b>Urgence vitale</b> : appelez les secours du pays (numéros indiqués dans la rubrique « Santé et urgences » de chaque fiche de ville ; le 112 fonctionne dans de nombreux pays).</li>
<li><b>Appelez votre assistance avant d’engager des frais</b>, sauf urgence vitale : elle peut orienter vers un établissement, avancer les frais et organiser un rapatriement.</li>
<li>Gardez <b>toutes les factures et comptes rendus médicaux</b> pour le remboursement.</li>
<li>En cas de difficulté grave (hospitalisation, perte de papiers), contactez l’<b>ambassade ou le consulat</b> : ses coordonnées figurent dans chaque fiche de ville. Le consulat ne paie pas les frais médicaux, mais peut aider à contacter la famille, l’assureur ou un médecin.</li>
</ul>
<p class="note">Dix Mille Escales ne vend pas d’assurance et ne reçoit aucune rémunération d’assureurs : ce guide est neutre. Comparez plusieurs offres et lisez toujours les conditions générales.</p>
</div>'''))
    outil("trajets", "Comparateur de trajets", "Avion, train, bus ou voiture entre deux villes : durée, prix et émissions de CO₂ estimés, avec des liens pour chercher les vrais billets.",
          '''<form id="tj" class="o-form" onsubmit="return false"><div class="o-grille">
<div class="o-champ"><label for="tj-a">Départ</label><input id="tj-a" type="search" autocomplete="off" placeholder="Ville de départ…"><p id="tj-a-v" class="o-nb"></p></div>
<div class="o-champ"><label for="tj-b">Arrivée</label><input id="tj-b" type="search" autocomplete="off" placeholder="Ville d’arrivée…"><p id="tj-b-v" class="o-nb"></p></div>
<div class="o-champ"><label for="tj-n">Voyageurs</label><input id="tj-n" type="number" min="1" max="9" value="1"></div></div></form><div id="tj-res" class="o-res" aria-live="polite"></div>''', ["trajets"])
    with open(os.path.join(RACINE, "pages_outils", "premier-voyage.html"), encoding="utf-8") as f_:
        ecrire("premier-voyage/index.html", page("../", "Guide du premier voyage – Dix Mille Escales",
               "Tout ce qu’il faut savoir quand on n’a jamais voyagé : papiers, réservation, argent, téléphone, aéroport, sécurité, que faire en cas de problème.", f_.read()))
    outil("carnet", "Mon carnet", "Vos villes et vos itinéraires gardés sur cet appareil.", '<div id="carnet-page" class="o-res"></div>', [])
    cartes = [("premier-voyage", "Guide du premier voyage", "Jamais voyagé ? Papiers, réservation, argent, téléphone, aéroport, sécurité : tout, étape par étape."),
              ("itineraire", "Planificateur d’itinéraire", "Plusieurs villes, un ou plusieurs pays : ordre des étapes, trajets, programme jour par jour, budget."),
              ("ou-partir", "Où partir ?", "Les villes idéales du monde pour un mois, une température et vos envies."),
              ("comparer", "Comparer des villes", "Deux à quatre villes côte à côte."),
              ("preparer", "Préparer son départ", "La liste à cocher : papiers, argent, valise, santé."),
              ("trajets", "Comparateur de trajets", "Avion, train, bus ou voiture : durée, prix et CO₂ estimés, liens vers les vols."),
              ("carnet", "Mon carnet", "Vos villes et itinéraires gardés."),
              ("assurance", "Assurance, santé et rapatriement", "Ce qu’il faut vérifier avant de partir, et que faire en cas de problème.")]
    corps = ('<div class="o-cartes">' + "".join(f'<a class="o-carte" href="../{c}/"><b>{t}</b><span>{d}</span></a>' for c, t, d in cartes) + "</div>"
             + '''<section class="block" id="convertisseur"><h2>Convertisseur de monnaie</h2><form id="conv" class="o-form" onsubmit="return false"><div class="o-grille">
<div class="o-champ"><label for="conv-montant">Montant</label><input id="conv-montant" type="text" inputmode="decimal" value="100"></div>
<div class="o-champ"><label for="conv-de">De</label><select id="conv-de"></select></div><div class="o-champ"><label for="conv-vers">Vers</label><select id="conv-vers"></select></div>
</div><button type="button" id="conv-inverser" class="o-petit">Inverser</button><p class="o-conv" id="conv-res" aria-live="polite"></p><p class="note" id="conv-date"></p></form></section>''')
    html_ = page("../", "Outils de voyage – Dix Mille Escales", "Planificateur d’itinéraire, où partir, comparateur, préparation, carnet et convertisseur.",
                 '<section class="hero"><h1 class="city" style="font-size:clamp(2.4rem,7vw,4.5rem)">Outils de voyage</h1><p class="tagline">Pour préparer un voyage avec les données de toutes les villes du guide.</p></section>' + corps)
    ecrire("outils/index.html", html_.replace("</body>", '<script src="../static/outils-commun.js"></script><script src="../static/convertisseur.js"></script><script src="../static/langue.js"></script><script src="../static/replier.js"></script></body>'))


def representations(villes, ctx):
    """Pour chaque ville : l'ambassade ou le consulat le plus proche de France, Belgique, Suisse et Canada, dans le même pays."""
    cases = {}
    for v in villes:
        cases.setdefault((int(v["lat"] // 2), int(v["lon"] // 2)), []).append(v)
    par_hote = {}
    for x in ctx["diplo"]:
        hote = x.get("cible", "")
        if not hote:  # pays hôte = pays de la ville du guide la plus proche
            ci, cj = int(x["lat"] // 2), int(x["lon"] // 2)
            cand = [w for i in (ci - 1, ci, ci + 1) for j in (cj - 1, cj, cj + 1) for w in cases.get((i, j), [])]
            if not cand:
                continue
            hote = min(cand, key=lambda w: dist((w["lat"], w["lon"]), (x["lat"], x["lon"])))["pays"]
        par_hote.setdefault((x["pays"], hote), []).append(x)
    for v in villes:
        rep_ = []
        for pp in ("FR", "BE", "CH", "CA"):
            l = par_hote.get((pp, v["pays"]))
            if l and pp != v["pays"]:
                x = min(l, key=lambda y: dist((v["lat"], v["lon"]), (y["lat"], y["lon"])))
                rep_.append(dict(x, km=round(dist((v["lat"], v["lon"]), (x["lat"], x["lon"])))))
        v["representations"] = rep_


def contacts(x):
    """Téléphone et site d'une représentation diplomatique."""
    out = []
    if x.get("telephone"):
        out.append(f'<a href="tel:{E(x["telephone"].replace(" ", ""))}">{E(x["telephone"])}</a>')
    if x.get("site", "").startswith("http"):
        out.append(f'<a href="{E(x["site"])}" rel="noopener" target="_blank">Site</a>')
    return "<br>".join(out)


NOMS_REPR = {"FR": "France", "BE": "Belgique", "CH": "Suisse", "CA": "Canada"}
TYPES_REPR = {"embassy": "Ambassade", "consulate": "Consulat", "consulate_general": "Consulat général", "honorary_consul": "Consul honoraire",
              "delegation": "Délégation", "high_commission": "Haut-commissariat"}


def section_sante(v, ctx, lieux, nom_pays):
    items = [f for f in lieux if f["rubrique"] == "sante"]
    urg = ctx["urgences"].get(v["pays"], [])
    rep_ = v.get("representations", [])
    if not (items or urg or rep_):
        return ""
    h = '<section class="block" id="sante"><h2>Santé et urgences</h2>'
    if urg:
        h += ('<div class="urgences"><p class="lead"><b>Numéros d’urgence (' + E(nom_pays) + ')</b></p><ul>'
              + "".join(f'<li><a href="tel:{E(x["numero"].replace(" ", ""))}"><b>{E(x["numero"])}</b></a>'
                        f'{(" : " + E(", ".join(x["services"]))) if x["services"] else ""}</li>' for x in urg)
              + '</ul><p class="note">Le 112 fonctionne dans toute l’Union européenne et dans de nombreux pays depuis un téléphone mobile. Vérifiez les numéros sur place.</p></div>')
    if items:
        nb_h = sum(1 for f in items if f["type"] in ("Hôpital", "Clinique"))
        nb_p = sum(1 for f in items if f["type"] == "Pharmacie")
        items.sort(key=lambda f: (f.get("urgences") != "oui", f["type"] not in ("Hôpital", "Clinique"), -f["infos"]))
        h += (f'<h3>Soins autour de {E(v["nom"])}</h3><p class="lead">{nombre(nb_h)} hôpital{"aux" if nb_h > 1 else ""} ou clinique{"s" if nb_h > 1 else ""}, '
              f'{nombre(nb_p)} pharmacie{"s" if nb_p > 1 else ""}, {nombre(len(items) - nb_h - nb_p)} médecins et dentistes recensés. Les hôpitaux avec service d’urgences sont en tête.</p>'
              + liste_lieux("sante", items, v["niveau"]))
    if rep_:
        h += ('<h3>Ambassades et consulats</h3><div class="table-scroll"><table><tbody>'
              + "".join(f'<tr><td>{NOMS_REPR[x["pays"]]}</td><td><b>{E(x["nom"] or TYPES_REPR.get(x["type"], "Représentation"))}</b><br>'
                        f'<small>{E(TYPES_REPR.get(x["type"], ""))}{(" · " + E(x["adresse"])) if x["adresse"] else ""}</small></td>'
                        f'<td class="num">{nombre(x["km"])} km</td><td>{contacts(x)}</td></tr>' for x in rep_)
              + '</tbody></table></div><p class="note">D’après OpenStreetMap : vérifiez les coordonnées sur le site officiel de la représentation avant de vous déplacer.</p>')
    h += (f'<p class="note">Santé en voyage : consultez la rubrique « Santé » des <a href="{DIPLO}" rel="noopener" target="_blank">Conseils aux voyageurs</a> '
          'et les recommandations du <a href="https://www.pasteur.fr/fr/centre-medical/preparer-son-voyage" rel="noopener" target="_blank">centre médical de l’Institut Pasteur</a>. '
          'Assurance et rapatriement : voir notre <a href="../../assurance/">guide</a>.</p>')
    return h + "</section>"


TITRES_CONSEILS = [("avertissements", "Niveau de risque et zones à éviter"), ("securite", "Sécurité : criminalité, transports, arnaques…"),
                   ("sante", "Santé et vaccins"), ("lois_culture", "Lois et coutumes"), ("catastrophes_climat", "Catastrophes naturelles et climat"),
                   ("entree_sortie", "Entrée et sortie (règles pour les voyageurs canadiens)"), ("aide", "Services d’urgence et aide sur place")]
COULEURS_NIVEAU = {0: "#2F7D6D", 1: "#C99A00", 2: "#D9822B", 3: "#B5485D"}



def unesco_li(u):
    """Un site UNESCO : nom, année d’inscription, critères et lien vers la fiche officielle (whc.unesco.org)."""
    det = []
    if u.get("annee"):
        det.append(f"inscrit en {u['annee']}")
    if u.get("criteres"):
        det.append("critères " + ", ".join(f"({c})" for c in u["criteres"]))
    nom = E(u["nom"])
    if u.get("lien"):
        nom = f'<a href="{E(u["lien"])}" rel="noopener" target="_blank">{nom}</a>'
    return f"<li>{nom}" + (f' <span class="d">({E(" ; ".join(det))})</span>' if det else "") + "</li>"

def slug_fd(nom):
    """Adresse probable de la fiche du ministère français (diplomatie.gouv.fr) pour un pays."""
    import unicodedata
    t = unicodedata.normalize("NFKD", nom).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", t).strip("-")


def blocs_html(bl, visibles=8):
    """Blocs (titre, paragraphe, élément de liste) -> HTML ; au-delà de « visibles » paragraphes, « Lire la suite »."""
    out, liste, n, coupe = [], False, 0, None
    for i, (g, t) in enumerate(bl):
        if g != "l" and liste:
            out.append("</ul>"); liste = False
        if g == "t":
            out.append(f"<h4>{E(t)}</h4>")
        elif g == "l":
            if not liste:
                out.append("<ul>"); liste = True
            out.append(f"<li>{E(t)}</li>")
        else:
            out.append(f"<p>{E(t)}</p>")
            n += 1
        if coupe is None and n >= visibles and g != "l" and i < len(bl) - 3:
            coupe = len(out)
    if liste:
        out.append("</ul>")
    if coupe:
        return '<div class="prose">' + "".join(out[:coupe]) + '<details class="more"><summary>Lire la suite</summary>' + "".join(out[coupe:]) + "</details></div>"
    return '<div class="prose">' + "".join(out) + "</div>"


def extraits_arnaques(cv, n=10):
    """Passages des conseils de sécurité qui parlent d'arnaques et de fraudes."""
    bl, out, dedans = cv["sections"].get("securite", []), [], False
    for g, t in bl:
        if g == "t":
            dedans = bool(re.search(r"fraude|arnaque|escroquer|escroc", t, re.I))
            continue
        if dedans or (g != "t" and re.search(r"\barnaque|escroquer", t, re.I)):
            out.append([g, t])
        if len(out) >= n:
            break
    return out


def extraits_ville(cv, noms, n=5):
    """Passages des conseils qui citent la ville (quartiers, plages, gares à éviter…)."""
    out = []
    motifs = [re.compile(r"\b" + re.escape(x) + r"\b", re.I) for x in noms if x and len(x) > 3]
    for k in ("avertissements", "securite", "catastrophes_climat", "lois_culture"):
        for g, t in cv["sections"].get(k, []):
            if g != "t" and any(m.search(t) for m in motifs) and t not in out:
                out.append(t)
                if len(out) >= n:
                    return out
    return out


def page_conseils(cc, nomp, cv):
    niv = cv.get("niveau", 0)
    zones = [t for g, t in cv["sections"].get("avertissements", []) if g == "t"]
    nav = "".join(f'<a href="#{k}">{E(t.split(" :")[0].split(" (")[0])}</a>' for k, t in TITRES_CONSEILS if k in cv["sections"])
    corps = (f'<section class="hero"><p class="crumbs"><a href="../../../">Accueil</a> › <a href="../">{E(nomp)}</a></p>'
             f'<h1 class="city" style="font-size:clamp(2.2rem,6.5vw,4.2rem)">Conseils aux voyageurs : {E(nomp)}</h1>'
             f'<p class="tagline">Sécurité, zones à éviter, santé et vaccins, lois et coutumes, catastrophes naturelles, transports.</p></section>'
             f'<p class="alerte" style="--a:{COULEURS_NIVEAU.get(niv, "#56707A")}"><b>{E(cv.get("niveau_texte", ""))}</b>'
             f'{(" · Zones concernées : " + E(", ".join(zones[1:6])) + ("…" if len(zones) > 6 else "")) if len(zones) > 1 else ""}</p>'
             f'<p class="note">Source : <a href="{E(cv["url"])}" rel="noopener" target="_blank">Conseils aux voyageurs et avertissements du gouvernement du Canada</a> '
             f'(mis à jour le {E(cv.get("mise_a_jour", ""))}), en français, sous Licence du gouvernement ouvert – Canada. '
             f'<b>Pour les voyageurs français, la fiche du ministère de l’Europe et des Affaires étrangères fait foi :</b> '
             f'<a href="https://www.diplomatie.gouv.fr/fr/conseils-aux-voyageurs/conseils-par-pays-destination/{slug_fd(nomp)}/" rel="noopener" target="_blank">'
             f'Conseils aux voyageurs – {E(nomp)} (diplomatie.gouv.fr)</a>. Inscrivez-vous aussi sur Ariane.</p>'
             f'<div class="chips" style="margin:1rem 0 .5rem"><input type="search" class="recherche-lieux" id="cv-q" placeholder="Chercher dans ces conseils (vaccin, taxi, alcool, séisme…)" aria-label="Chercher dans les conseils"></div>'
             f'<nav class="og-sous" aria-label="Rubriques">{nav}</nav>')
    arn = extraits_arnaques(cv)
    if arn:
        corps += f'<section class="block cv-sec" id="arnaques"><h2>Arnaques et fraudes signalées</h2>{blocs_html(arn, 10)}</section>'
    for k, t in TITRES_CONSEILS:
        if k in cv["sections"]:
            corps += f'<section class="block cv-sec" id="{k}"><h2>{E(t)}</h2>{blocs_html(cv["sections"][k], 12 if k == "avertissements" else 8)}</section>'
    js = ("<script>(function(){var q=document.getElementById('cv-q');if(!q)return;function n(t){return (t||'').toLowerCase().normalize('NFD').replace(/[\\u0300-\\u036f]/g,'');}"
          "q.addEventListener('input',function(){var t=n(q.value.trim());document.querySelectorAll('.cv-sec').forEach(function(s){var vu=0;"
          "s.querySelectorAll('p,li,h4').forEach(function(e){var ok=!t||n(e.textContent).indexOf(t)>-1;e.style.display=ok?'':'none';if(ok&&t)vu++;});"
          "s.querySelectorAll('details').forEach(function(d){if(t)d.open=true;});s.style.display=(!t||vu)?'':'none';});});})();</script>")
    return page("../../../", f"Conseils aux voyageurs {nomp} – Dix Mille Escales", f"Sécurité, santé, vaccins, lois et coutumes, zones à éviter : {nomp}.", corps).replace("</body>", js + "</body>")


# Deuxième espace de 1 Go : https://pablopacaut17-sudo.github.io/dme-donnees/ (dépôt pablopacaut17-sudo.github.io).
# build.py prépare dans espace2/ une copie des gros fichiers des villes ; robots.yml l'envoie sur la branche « espace2 »
# de ce dépôt, et le dépôt pablopacaut17-sudo.github.io la publie (workflow publier-dme-donnees.yml).
# Le navigateur lit d'abord le deuxième espace, puis l'ancienne adresse si besoin (voir ESPACE2_JS dans tetes()).
# Étape 1 (27/11/2026) : copie seulement. Étape 2 (28/11/2026, copie vérifiée en ligne) : les fichiers sont retirés du site
# principal, qui passe d'environ 730 Mo à 130 Mo. ESPACE2_DEPLACER=0 (variable d'environnement) revient à l'étape 1.
ESPACE2_URL = "https://pablopacaut17-sudo.github.io/dme-donnees/"
# Déplacement des fichiers des villes hors du site principal : seulement quand le robot test-espaces.yml a vérifié, dans un
# vrai navigateur sur le site en ligne, que les fiches se chargent depuis les espaces (fichier data/espaces-ok.txt).
# S'il échoue plus tard, il retire ce fichier et les fichiers reviennent sur le site principal au passage suivant.
ESPACE2_DEPLACER = os.environ.get("ESPACE2_DEPLACER") == "1" or (os.environ.get("ESPACE2_DEPLACER") != "0" and os.path.exists(os.path.join(RACINE, "data", "espaces-ok.txt")))


def espace_de(slug):
    """Répartition stable des villes entre le deuxième espace (0) et le troisième (1) ; même calcul dans ESPACE2_JS."""
    return sum(ord(ch) for ch in slug) % 2
ESPACE2_MAX = 950 * 1024 * 1024
VILLES_ALLEGER = []  # villes (avec leur niveau), renseignées par main() avant preparer_espace2


def preparer_espace2(cpt):
    dossier = os.path.join(os.path.dirname(os.path.abspath(SITE)), "espace2")
    dossier3 = os.path.join(os.path.dirname(os.path.abspath(SITE)), "espace3")
    shutil.rmtree(dossier, ignore_errors=True)
    shutil.rmtree(dossier3, ignore_errors=True)
    base = os.path.join(SITE, "villes")
    tailles = {}
    for r, _, fs in os.walk(SITE):
        for f in fs:
            k = f if f in ("lieux.json.gz", "donnees.json.gz", "index.html") and r.startswith(base) else "autres"
            k = "pages des villes" if k == "index.html" else k
            tailles[k] = tailles.get(k, 0) + os.path.getsize(os.path.join(r, f))
    cpt["tailles_mo"] = {k: round(v / 1024 / 1024) for k, v in sorted(tailles.items())}
    noms = ["lieux.json.gz"]
    if tailles.get("lieux.json.gz", 0) + tailles.get("donnees.json.gz", 0) < ESPACE2_MAX:
        noms.append("donnees.json.gz")
    elif tailles.get("lieux.json.gz", 0) >= ESPACE2_MAX:
        print("Deuxième espace : les fichiers de lieux dépassent à eux seuls 950 Mo, rien n'est déplacé.")
        cpt["espace2"] = {"fichiers": [], "taille_mo": 0, "deplace": False}
        return
    n = poids = poids3 = 0
    for slug in os.listdir(base) if os.path.isdir(base) else []:
        for nom in noms:
            src = os.path.join(base, slug, nom)
            if not os.path.exists(src):
                continue
            if espace_de(slug):
                poids3 += os.path.getsize(src)
            dst = os.path.join(dossier3 if espace_de(slug) else dossier, "villes", slug, nom)
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            shutil.copy2(src, dst)
            n += 1
            poids += os.path.getsize(src)
            if ESPACE2_DEPLACER:
                os.remove(src)
    os.makedirs(dossier, exist_ok=True)
    os.makedirs(dossier3, exist_ok=True)
    with open(os.path.join(dossier3, "version.txt"), "w") as f:
        f.write(datetime.now().strftime("%Y-%m-%d %H:%M") + "\n")
    poids -= poids3  # le deuxième espace ne porte plus que sa moitié des villes
    if poids > ESPACE2_MAX and VILLES_ALLEGER:  # deuxième espace plein lui aussi : réduction en tout dernier recours, signalée
        poids, mesure = alleger(VILLES_ALLEGER, poids, racine=dossier)
        cpt["allegement_espace2"] = mesure
        print(f"Deuxième espace au-delà de 950 Mo : allègement en dernier recours ({mesure}).")
    with open(os.path.join(dossier, "version.txt"), "w") as f:
        f.write(datetime.now().strftime("%Y-%m-%d %H:%M") + "\n")
    cpt["espace2"] = {"fichiers": noms, "nombre": n, "taille_mo": round(poids / 1024 / 1024), "taille_espace3_mo": round(poids3 / 1024 / 1024), "deplace": ESPACE2_DEPLACER}
    print(f"Deuxième espace : {n} fichiers ({', '.join(noms)}), {poids / 1024 / 1024:.0f} Mo"
          + (" déplacés hors du site principal." if ESPACE2_DEPLACER else " copiés (le site principal les garde encore)."))


def taille_site(racine=None):
    return sum(os.path.getsize(os.path.join(r, f)) for r, _, fs in os.walk(racine or SITE) for f in fs)


def alleger(villes, taille, racine=None):
    """Dernier recours (depuis le 28/11/2026, les gros fichiers des villes sont DÉPLACÉS vers le deuxième espace au lieu
    d'être réduits, voir preparer_espace2). Si un espace (site principal, ou deuxième espace avec racine=) dépasse 950 Mo, il s'allège tout seul pour rester sous la limite de 1 Go de GitHub Pages :
    on réduit pas à pas le nombre d'adresses dans les fichiers téléchargés (petites villes, puis grandes villes),
    jusqu'à repasser sous 900 Mo. Les pages et les autres informations ne changent pas."""
    cible = 900 * 1024 * 1024
    niveau = {v["slug"]: v["niveau"] for v in villes}
    etapes = [("autre", 10), ("autre", 6), ("intermediaire", 30), ("autre", 3), ("intermediaire", 12), ("phare", 200)]
    mesure = "aucune"
    for niv, plafond in etapes:
        if taille <= cible:
            break
        base = os.path.join(racine or SITE, "villes")
        for slug in os.listdir(base):
            if niveau.get(slug) != niv:
                continue
            p = os.path.join(base, slug, "lieux.json.gz")
            if not os.path.exists(p):
                continue
            with gzip.open(p, "rt", encoding="utf-8") as f:
                d = json.load(f)
            vus, garde = {}, []
            for x in d.get("lieux", []):  # déjà triés : les lieux les plus importants d'abord
                vus[x["rubrique"]] = vus.get(x["rubrique"], 0) + 1
                if vus[x["rubrique"]] <= plafond:
                    garde.append(x)
            if len(garde) < len(d.get("lieux", [])):
                d["lieux"] = garde
                with open(p, "wb") as f:
                    f.write(gzip.compress(json.dumps(d, ensure_ascii=False, separators=(",", ":")).encode(), 9, mtime=0))
        taille = taille_site(racine)
        mesure = f"{plafond} adresses par rubrique pour les villes de niveau « {niv} »"
        print(f"  allègement : {mesure} → {taille / 1024 / 1024:.0f} Mo")
    return taille, mesure


def proches(villes, n=6):
    """Pour chaque ville, ses n plus proches voisines du guide (recherche par cases de 5°)."""
    cases = {}
    for v in villes:
        cases.setdefault((int(v["lat"] // 5), int(v["lon"] // 5)), []).append(v)
    for v in villes:
        ci, cj = int(v["lat"] // 5), int(v["lon"] // 5)
        r, cand = 1, []
        while len(cand) < 3 * n and r <= 8:
            cand = [w for i in range(ci - r, ci + r + 1) for j in range(cj - r, cj + r + 1) for w in cases.get((i, j), [])]
            r += 1
        dd = sorted(((dist((v["lat"], v["lon"]), (w["lat"], w["lon"])), w) for w in cand if w is not v), key=lambda x: x[0])
        loin = [x for x in dd if x[0] >= 8]  # éviter les quartiers d’une même métropole
        dd = loin if len(loin) >= n else dd
        v["proches"] = dd[:n]


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--limite", type=int, help="ne générer que les N premières villes")
    a = p.parse_args()
    t0 = datetime.now()
    villes = lire("villes.json", [])
    if not villes:
        sys.exit("data/villes.json introuvable.")
    for i, v in enumerate(villes, 1):
        v["rang"] = i
    print(f"Noms français : {noms_francais(villes)} villes affichées sous leur nom français (Pise, Cologne…).")
    pays = lire("pays.json", {})
    ctx = {"pays": pays, "change": lire("change.json", {}) or {}, "journal": lire("journal.json", {}) or {},
           "date_txt": date_fr(date.today().isoformat()), "maj_txt": maj_paris()}
    # Lieux et jours fériés déjà collectés
    # Lieux : on ne note ici que l'emplacement des fichiers ; ils sont lus ville par ville (des millions de lieux)
    ctx["lieux"] = {}
    for base in (DATA, DONNEES):
        dl = os.path.join(base, "lieux")
        for racine, _, fichiers in (os.walk(dl) if os.path.isdir(dl) else []):
            for fn in fichiers:
                if fn.startswith("_") or not (fn.endswith(".json") or fn.endswith(".json.gz")):
                    continue
                try:
                    vid = int(fn.split(".")[0])
                except ValueError:
                    continue
                ctx["lieux"].setdefault(vid, []).append(os.path.join(racine, fn))
    ctx["securite"] = lire("securite.json", {}) or {}
    ctx["cout"] = lire("cout.json", {}) or {}
    ctx["visiteurs"] = lire("visiteurs.json", {}) or {}  # robot_visiteurs.py (Eurostat), affiché depuis le 05/12/2026
    ctx["formalites"] = (lire("formalites.json", {}) or {}).get("passeports", {})
    print(f"Formalités des territoires reprises de leur pays (Porto Rico, Guam, Åland…) : {completer_formalites(ctx['formalites'])}")
    ctx["aeroports"] = {}
    for base in (DONNEES, DATA):
        p_ = os.path.join(base, "aeroports.json.gz")
        if os.path.exists(p_):
            with gzip.open(p_, "rt", encoding="utf-8") as f:
                ctx["aeroports"] = json.load(f)
            break
    ctx["aeroports_coords"] = (lire("aeroports_meta.json", {}) or {}).get("coords", {}) or {}
    # Liens morts (robot_liens : deux échecs nets à un jour d'écart) : le site web du lieu n'est plus affiché
    LIENS_MORTS.clear()
    LIENS_MORTS.update(u for u, e in (lire_gz("liens.json.gz") or {}).items() if e[2] >= 2)
    ctx["urgences"] = (lire("urgences.json", {}) or {}).get("pays", {})
    ctx["pratique"] = (lire("pratique.json", {}) or {}).get("pays", {})
    ctx["pourboire_eau"] = (lire("pourboire_eau.json", {}) or {}).get("pays", {})  # 21/12/2026
    ctx["paiements"] = (lire("paiements.json", {}) or {}).get("pays", {})  # 01/01/2027 : robot_paiements.py (Banque mondiale, CC BY 4.0)
    ctx["langue_signes"] = (lire("langue_signes.json", {}) or {}).get("pays", {})  # 31/12/2026 : robot_langue_signes.py (Wikidata CC0)
    ctx["sepultures"] = (lire("sepultures.json", {}) or {}).get("villes", {})  # 02/01/2027 : robot_sepultures.py (Wikidata CC0)
    ctx["tournages"] = (lire("tournages.json", {}) or {}).get("villes", {})  # 02/01/2027 : robot_tournages.py (Wikidata CC0)
    ctx["langues"] = (lire("langues.json", {}) or {}).get("langues", {})
    # 31/12/2026 : langue officielle de la ville ou de sa région (Montréal : français, Barcelone : catalan…), robot_langues_regions.py
    ctx["langues_regions"] = {k: x["langues"] for k, x in ((lire("langues_regions.json", {}) or {}).get("villes", {}) or {}).items()
                              if x.get("langues")}
    ctx["histoires"] = {}
    dh = os.path.join(DONNEES, "histoires")
    if os.path.isdir(dh):
        for fn in os.listdir(dh):
            if fn.endswith(".json") and not fn.startswith("_"):  # _suivi.json : dates de passage, pas des histoires
                ctx["histoires"].update({k: x for k, x in (lire(f"histoires/{fn}") or {}).items() if isinstance(x, dict)})
        # Biographies prises pour l'histoire d'un lieu : statue ou plaque dont l'étiquette OpenStreetMap « wikidata »
        # désigne la personne représentée (Gandhi « haut de 1,64 m »). Retirées (chasseur d'erreurs, 28/11/2026).
        bios = [k for k, x in ctx["histoires"].items() if est_biographie(x)]
        for k in bios:
            del ctx["histoires"][k]
        print(f"Biographies de personnes écartées des histoires de lieux : {len(bios)}")
        # Histoires coupées ou terminées par les portails Wikipédia (« … Portail de Budapest   Portail du judaïsme ») :
        # même nettoyage que les résumés des villes (chantier « Fiabilité », 08/12/2026 : 538 textes signalés)
        n_coupees = 0
        for x in ctx["histoires"].values():
            r_ = x.get("r")
            if isinstance(r_, str) and r_.strip():
                r2 = finir_phrase(nettoyer_wp(r_))
                if r2 != r_:
                    x["r"] = r2; n_coupees += 1
        print(f"Histoires de lieux nettoyées (portails Wikipédia, phrase coupée) : {n_coupees}")
        # Corrections locales vérifiées à la main quand Wikidata lui-même se trompe (data/corrections.json)
        for k, corr in (lire_json_config("corrections.json").get("histoires") or {}).items():
            if k in ctx["histoires"]:
                f_ = ctx["histoires"][k].setdefault("f", {})
                f_.update({c_: x for c_, x in corr.items() if not c_.startswith("_")})
                for c_ in [c_ for c_, x in f_.items() if x is None]:
                    del f_[c_]  # null : valeur fausse retirée
        # Dates avant Jésus-Christ enregistrées sans signe moins (Erebouni « 782 » alors que le texte dit 782 av. J.-C.)
        n_av = 0
        for x in ctx["histoires"].values():
            f_ = x.get("f")
            av_ = {int(n_) for n_ in AV_JC.findall(x.get("r") or "")} if isinstance(f_, dict) else ()
            antique = isinstance(f_, dict) and re.search(r"av\. ?J\.?-?C|avant J[ée]sus|avant notre [èe]re|n[ée]olithique|[âa]ge du bronze|mill[ée]naire av|antiquit[ée]|pr[ée]histo|il y a (plus de )?\d[\d  ]* ans", x.get("r") or "", re.I)
            if av_ or antique:
                for k in ("creation", "ouverture", "debut"):
                    # nombre suivi de « av. J.-C. » dans le texte, ou « date » postérieure à cette année pour un site antique (Skara Brae « 3180 »)
                    if isinstance(f_.get(k), int) and (f_[k] in av_ or (antique and f_[k] > datetime.now().year)):
                        f_[k] = -f_[k]; n_av += 1
        print(f"Dates avant J.-C. remises au bon signe : {n_av}")
        ecartes = sum(chiffres_plausibles(x.get("f")) for x in ctx["histoires"].values())
        print(f"Chiffres aberrants écartés des histoires : {ecartes}")
    ctx["avis"] = (lire("avis.json", {}) or {}).get("villes", {})
    ctx["celebres"] = {}
    ctx["reseaux"] = (lire("reseaux.json", {}) or {}).get("villes", {})
    ctx["datatourisme"] = (lire_gz("datatourisme.json.gz") or {}).get("villes", {})
    ctx["transports"], ctx["trains_nuit"] = {}, {}
    dtr = os.path.join(DONNEES, "transports")
    if os.path.isdir(dtr):
        for fn in os.listdir(dtr):
            if fn.endswith(".json"):
                for k, x in (lire(f"transports/{fn}") or {}).items():
                    if k.startswith("nuit:"):
                        ctx["trains_nuit"][k[5:]] = x  # trains de nuit (robot_osm, 01/01/2027)
                    elif k.isdigit():
                        ctx["transports"][int(k)] = x
    ctx["nuit_index"] = index_trains_nuit(ctx["trains_nuit"])
    # homonymes (Vienne en Isère / Vienne en Autriche, « to=Vienne ») : seule la ville la plus peuplée d'un nom reçoit ses trains
    ctx["nuit_nom"] = {}
    for v_ in villes if ctx["nuit_index"] else []:
        for nom_ in {_n_gare(v_.get("nom")), _n_gare(v_.get("nom_local"))}:
            if nom_ in ctx["nuit_index"] and (v_.get("population") or 0) > ctx["nuit_nom"].get(nom_, (0, 0))[1]:
                ctx["nuit_nom"][nom_] = (v_["id"], v_.get("population") or 0)
    ctx["conseils"] = {}
    dcv = os.path.join(DONNEES, "conseils")
    if os.path.isdir(dcv):
        for fn in os.listdir(dcv):
            if fn.endswith(".json"):
                ctx["conseils"][fn[:-5]] = lire(f"conseils/{fn}")
    diplo = {}
    dd = os.path.join(DONNEES, "diplomatie")
    if os.path.isdir(dd):
        for fn in os.listdir(dd):
            if fn.endswith(".json"):
                for x in lire(f"diplomatie/{fn}") or []:
                    diplo[x["id"]] = x
    ctx["diplo"] = list(diplo.values())
    ctx["monde"] = []
    ctx["compteur"] = {"informations": 0, "lieux": 0, "textes": 0, "photos": 0, "villes_enrichies": 0}
    ctx["meteo_passee"], arch = archives_meteo()
    ctx["compteur"]["archives"] = {"meteo_jours": arch["jours"], "meteo_informations": arch["informations"], "meteo_dernier": arch["dernier"], "meteo_premier": arch["premier"]}
    ctx["compteur"]["informations"] += arch["informations"]  # les archives comptent (chantier « Compteur », 05/12/2026)
    try:  # archives des conseils aux voyageurs (robot_archives_conseils.py), copiées par la publication
        ctx["conseils_hist"] = json.load(open(os.path.join(DONNEES, "archives", "conseils", "historique.json"), encoding="utf-8"))
    except (OSError, ValueError):
        ctx["conseils_hist"] = {}
    ctx["compteur"]["archives"]["conseils_niveaux"] = sum(len(l) for l in ctx["conseils_hist"].values())
    ctx["compteur"]["informations"] += 4 * ctx["compteur"]["archives"]["conseils_niveaux"]
    try:  # archives des jours fériés (robot_archives_feries.py), 07/12/2026
        fe = json.load(open(os.path.join(DONNEES, "archives", "feries", "compte.json"), encoding="utf-8"))
        ctx["compteur"]["archives"]["feries_jours"], ctx["compteur"]["archives"]["feries_depuis"] = int(fe.get("jours") or 0), fe.get("depuis")
        ctx["compteur"]["informations"] += 2 * ctx["compteur"]["archives"]["feries_jours"]
    except (OSError, ValueError, TypeError, AttributeError):
        pass
    ctx["journal_lieux"] = journal_lieux_tous()  # journal des lieux (robot_osm.py), 07/12/2026
    ctx["compteur"]["archives"]["lieux_changements"] = sum(len(l) for l in ctx["journal_lieux"].values())
    ctx["compteur"]["informations"] += 2 * ctx["compteur"]["archives"]["lieux_changements"]
    try:  # archives des formalités et du coût de la vie (robot_archives_formalites.py), 08/12/2026
        ctx["form_hist"] = json.load(open(os.path.join(DONNEES, "archives", "formalites", "historique.json"), encoding="utf-8"))
    except (OSError, ValueError):
        ctx["form_hist"] = {}
    try:
        ctx["cout_hist"] = json.load(open(os.path.join(DONNEES, "archives", "cout", "historique.json"), encoding="utf-8"))
    except (OSError, ValueError):
        ctx["cout_hist"] = {}
    ctx["compteur"]["archives"]["formalites_lignes"] = sum(len(l) for l in ctx["form_hist"].values())
    ctx["compteur"]["archives"]["cout_valeurs"] = sum(sum(1 for k in e if k.isdigit()) for e in ctx["cout_hist"].values())
    ctx["compteur"]["informations"] += 3 * ctx["compteur"]["archives"]["formalites_lignes"] + 2 * ctx["compteur"]["archives"]["cout_valeurs"]
    ctx["pop_hist"], n_pop = archives_population()  # séries de population (robot_archives_population.py), 07/12/2026
    ctx["compteur"]["archives"]["population_valeurs"] = n_pop
    _POP_HIST.update(ctx["pop_hist"])
    ctx["compteur"]["informations"] += 2 * n_pop
    ctx["fetes_ed"], fetes_vus = archives_fetes()  # archives des fêtes et festivals (robot_archives_fetes.py), 08/12/2026
    ctx["compteur"]["archives"]["fetes_editions"] = sum(len(x) for x in ctx["fetes_ed"].values())
    ctx["compteur"]["archives"]["fetes_suivis"] = len(fetes_vus)
    ctx["compteur"]["informations"] += 3 * ctx["compteur"]["archives"]["fetes_editions"] + 3 * len(fetes_vus)
    ctx["risques"] = archives_risques()  # séismes (USGS, domaine public) et volcans (Wikidata, CC0), 08/12/2026
    ctx["compteur"]["archives"]["seismes"], ctx["compteur"]["archives"]["volcans"] = ctx["risques"]["n_s"], ctx["risques"]["n_v"]
    ctx["compteur"]["informations"] += 5 * ctx["risques"]["n_s"] + 4 * ctx["risques"]["n_v"]
    ctx["compteur"]["archives"]["parcs"] = ctx["risques"]["n_p"]  # parcs nationaux (Wikidata), 14/12/2026
    ctx["compteur"]["informations"] += 5 * ctx["risques"]["n_p"]
    # éruptions, tsunamis et cyclones (NOAA NCEI, domaine public), 08/12/2026 au soir
    ctx["compteur"]["archives"]["eruptions"], ctx["compteur"]["archives"]["tsunamis"], ctx["compteur"]["archives"]["cyclones"] = ctx["risques"]["n_e"], ctx["risques"]["n_t"], ctx["risques"]["n_c"]
    ctx["compteur"]["informations"] += 6 * ctx["risques"]["n_e"] + 6 * ctx["risques"]["n_t"] + 20 * ctx["risques"]["n_c"]
    ctx["compteur"]["archives"]["seismes_ncei"] = ctx["risques"]["n_m"]
    ctx["compteur"]["informations"] += 7 * ctx["risques"]["n_m"]
    ctx["gdacs"], n_gd = archives_gdacs()  # alertes de catastrophes naturelles (GDACS, CC BY 4.0), 08/12/2026
    ctx["compteur"]["archives"]["gdacs"] = n_gd
    ctx["compteur"]["informations"] += 6 * n_gd
    ctx["mer"], n_mer = archives_mer()  # température de la mer (NOAA OISST, libre), 08/12/2026
    ctx["compteur"]["archives"]["mer_releves"] = n_mer
    ctx["compteur"]["informations"] += n_mer
    ctx["popularite"], n_pop_w = archives_popularite(villes)  # popularité (Wikimedia pageviews, CC0), 08/12/2026
    ctx["compteur"]["archives"]["popularite_mois"] = n_pop_w
    ctx["compteur"]["informations"] += n_pop_w
    ctx["carburants"], ctx["carburants_maj"], n_carb = archives_carburants()  # prix des carburants (France), 08/12/2026
    ctx["compteur"]["archives"]["carburants_points"] = n_carb
    ctx["compteur"]["informations"] += 3 * n_carb
    ctx["air_hist"], n_air = archives_air()  # archives de la qualité de l'air (robot_archives_air.py), 07/12/2026
    ctx["compteur"]["archives"]["air_releves"] = n_air
    ctx["compteur"]["informations"] += 2 * n_air
    ctx["change_hist"], n_change = archives_change()
    ctx["compteur"]["archives"]["change_taux"] = n_change
    ctx["compteur"]["informations"] += n_change
    print(f"Archives du change : {len(ctx['change_hist'])} devises, {nombre(n_change)} taux archivés.")
    print(f"Archives météo : {arch['jours']} jour(s), {nombre(arch['informations'])} informations ; {nombre(len(ctx['meteo_passee']))} villes avec « Le temps des derniers jours ».")
    ctx["feries"] = {}
    for base in (DATA, DONNEES):
        df = os.path.join(base, "feries")
        if os.path.isdir(df):
            for fn in os.listdir(df):
                ctx["feries"][fn[:-5]] = lire(f"feries/{fn}")
    journal = dict(ctx["journal"])
    dj = os.path.join(DONNEES, "journal")
    if os.path.isdir(dj):
        for fn in os.listdir(dj):
            if fn.endswith(".json"):
                journal[fn[:-5]] = lire(f"journal/{fn}")
    ctx["journal"] = journal
    # Capitales en français quand la ville est dans le guide
    ctx["capitales"] = {}
    for cc, pz in pays.items():
        m = next((v for v in villes if v["pays"] == cc and v["nom_local"] == pz.get("capitale")), None)
        ctx["capitales"][cc] = m["nom"] if m else pz.get("capitale", "")
    proches(villes)
    representations(villes, ctx)

    if os.path.isdir(SITE):
        shutil.rmtree(SITE)
    shutil.copytree(os.path.join(RACINE, "static"), os.path.join(SITE, "static"))
    # Application hors ligne (29/12/2026) : sw.js à la racine (portée du site), avec la date de la publication comme numéro de
    # version : chaque publication change le fichier, les téléphones installent la nouvelle version tout seuls.
    with open(os.path.join(RACINE, "static", "sw.js"), encoding="utf-8") as f_sw:
        sw_txt = f_sw.read().replace("__VERSION__", datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"))
    with open(os.path.join(SITE, "sw.js"), "w", encoding="utf-8") as f_sw:
        f_sw.write(sw_txt)
    ecrire("static/leger.js", script_leger())

    # Index de recherche
    # Noms alternatifs faits uniquement de petits mots (« a la » pour Arrah dans GeoNames : la question « SuperSplash
    # à la Panne » partait en Inde, 05/12/2026) : écartés de l'index, la boîte à questions les ignore aussi.
    _petits = {"a", "au", "aux", "de", "des", "du", "en", "et", "la", "le", "les", "l", "d", "un", "une", "y", "o", "e", "el", "al", "il", "lo", "da", "do", "di"}
    for v in villes:
        v["alts"] = [a for a in v.get("alts", []) if not set(re.split(r"[\s'’\-]+", a.lower().strip())) <= _petits]
    print(f"Fiches en double (même ville, deux entrées) : {doublons_villes(villes)} fiches secondaires retirées de la recherche.")
    index = [[v["nom"], v["slug"], pays.get(v["pays"], {}).get("nom", v["pays"]), v["population"],
              "|".join(v["alts"]) if (v["population"] >= 30000 or v["niveau"] != "autre") else "|".join(v["alts"][:1]),
              1 if v["niveau"] == "phare" else 0] for v in villes if not v.get("doublon_de")]
    ecrire("static/index.json", json.dumps(index, ensure_ascii=False, separators=(",", ":")))
    index_recherche([v for v in villes if not v.get("doublon_de")], pays)
    # Lien vers l'autre site : pour chaque aéroport, la ville la plus proche (Cotes & Routes l'affiche sur la fiche de l'aéroport)
    par_code = {}
    for v in villes:
        for x in ctx["aeroports"].get(str(v["id"]), []):
            try:
                mun = (x[4] if len(x) > 4 else "") or ""
                d_ = float(x[2])
                # La ville que l'aéroport dessert : la plus peuplée compte davantage que la plus proche (Roissy-CDG → Paris et non
                # Villepinte) ; un nom de commune identique à la ville desservie l'emporte.
                poids_ = (v.get("population") or 0) / (1 + d_ / 10) ** 2 * (10 if mun and (mun == v.get("nom_local") or mun == v["nom"] or mun in v.get("alts", [])) else 1)
                cle_ = (-poids_, d_)
            except Exception:
                continue
            if x[0] and cle_[1] <= 60 and (x[0] not in par_code or cle_ < par_code[x[0]][0]):
                par_code[x[0]] = (cle_, [v["slug"], v["nom"], pays.get(v["pays"], {}).get("nom", v["pays"])])
    ecrire("liens-aeroports.json", json.dumps({k: w[1] for k, w in sorted(par_code.items())}, ensure_ascii=False, separators=(",", ":")))

    # Pages de villes
    lot = villes[:a.limite] if a.limite else villes
    if os.environ.get("DME_VILLES"):  # essais : quelques fiches précises en plus (DME_VILLES=prague-cz,kyoto-jp), 15/12/2026
        en_plus = set(os.environ["DME_VILLES"].split(","))
        lot = lot + [v for v in villes if v["slug"] in en_plus and v not in lot]
    perso = 0
    for v in lot:
        chemin_perso = os.path.join(RACINE, "pages", v["slug"] + ".html")
        if os.path.exists(chemin_perso):
            txt = open(chemin_perso, encoding="utf-8").read().replace('class="brand" href="#"', 'class="brand" href="../../"')
            page_ville(v, ctx)  # pour exporter donnees.json et lieux.json (le HTML automatique est ignoré)
            ecrire(f"villes/{v['slug']}/index.html", avec_robots(txt, v))
            perso += 1
        else:
            ecrire(f"villes/{v['slug']}/index.html", page_ville(v, ctx))
    # Pages rédigées à la main pour des villes hors du lot de test
    for fn in os.listdir(os.path.join(RACINE, "pages")):
        slug = fn[:-5]
        if fn.endswith(".html") and not os.path.exists(os.path.join(SITE, "villes", slug, "index.html")):
            txt = open(os.path.join(RACINE, "pages", fn), encoding="utf-8").read().replace('class="brand" href="#"', 'class="brand" href="../../"')
            v = next((w for w in villes if w["slug"] == slug), None)
            if v:
                page_ville(v, ctx)
            ecrire(f"villes/{slug}/index.html", avec_robots(txt, v))
            perso += 1

    # Fichier mondial pour les outils, et pages des outils
    monde_pays = {}
    for cc, pz in pays.items():
        alerte_ = ctx["securite"].get("pays", {}).get(cc)
        cout_ = ctx["cout"].get("pays", {}).get(cc)
        dev = pz.get("monnaie", "")
        monde_pays[cc] = {"nom": pz.get("nom", cc), "cont": pz.get("continent", ""), "devise": dev, "monnaie": pz.get("monnaie_nom", ""),
                          "taux": ctx["change"].get("taux", {}).get(dev) if dev != "EUR" else 1, "langues": pz.get("langues", []),
                          "secu": alerte_["niveau"] if alerte_ else 0, "cout": cout_["indice"] if cout_ else None,
                          "visa": {pp: formalite_fr(ctx["formalites"].get(pp, {}).get(cc, ""), pp, cc) for pp in PASSEPORTS} if ctx["formalites"] else {},
                          "conseils": (ctx["conseils"].get(cc) or {}).get("niveau_texte", ""),
                          "prises": ctx["pratique"].get(cc, {}).get("prises", []), "conduite": ctx["pratique"].get(cc, {}).get("conduite"),
                          "palu": any(re.search(r"paludisme", t, re.I) for g, t in (ctx["conseils"].get(cc) or {}).get("sections", {}).get("sante", [])),
                          "dengue": any(re.search(r"dengue|chikungunya|zika", t, re.I) for g, t in (ctx["conseils"].get(cc) or {}).get("sections", {}).get("sante", [])),
                          "urgences": [x["numero"] + (" (" + ", ".join(x["services"]) + ")" if x["services"] else "") for x in ctx["urgences"].get(cc, [])]}
    ecrire_gz("static/monde.json.gz", {"date": ctx["date_txt"], "villes": ctx["monde"], "pays": monde_pays,
                                       "change": ctx["change"].get("taux", {}), "change_date": ctx["change"].get("jour_bce", "")})
    # 15/12/2026 (robot Vitesse : pages Outils et Planificateur à 5,3 Mo sur téléphone) : le convertisseur ne lit plus que les
    # taux de change (quelques Ko) au lieu de monde.json.gz (toutes les villes), chargé seulement quand un outil en a besoin.
    ecrire("static/change.json", json.dumps({"change": ctx["change"].get("taux", {}), "change_date": ctx["change"].get("jour_bce", "")},
                                            ensure_ascii=False, separators=(",", ":")))
    outils(ctx)

    # Compteur de données
    cpt = ctx["compteur"]
    cpt["villes"] = len(villes)
    cpt["informations"] += sum(1500 for fn in os.listdir(os.path.join(RACINE, "pages")) if fn.endswith(".html"))  # fiches rédigées à la main
    cpt["date"] = ctx["date_txt"]
    ecrire("static/compteur.json", json.dumps(cpt, ensure_ascii=False))

    # Accueil
    tzs, tzi, rows = [], {}, []
    for v in [w for w in villes if w["rang"] <= 15000 or w["niveau"] == "phare"]:
        if v["fuseau"] not in tzi:
            tzi[v["fuseau"]] = len(tzs); tzs.append(v["fuseau"])
        rows.append([v["nom"], v["pays"], v["lat"], v["lon"], v["population"], tzi[v["fuseau"]], "|".join(v["alts"]),
                     1 if v["niveau"] == "phare" else 0, v["slug"]])
    cont_n = {}
    for v in villes:
        k = pays.get(v["pays"], {}).get("continent", "")
        cont_n[k] = cont_n.get(k, 0) + 1
    tot = {"villes": len(villes), "pays": len({v["pays"] for v in villes}), "habitants": sum(v["population"] for v in villes), "continents": cont_n}
    donnees = json.dumps({"c": rows, "tz": tzs, "cont": {cc: pz["continent"] for cc, pz in pays.items()}, "tot": tot},
                         ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    accueil = open(os.path.join(RACINE, "templates", "accueil.html"), encoding="utf-8").read()
    # La page d'accueil a sa propre tête (pas tetes()) : sans ce relais, sa boîte à questions cherchait les données des
    # villes à l'ancienne adresse, vide depuis le déménagement vers le deuxième espace (chasseur d'erreurs, 28/11/2026).
    accueil = accueil.replace("<head>", "<head>" + ESPACE2_JS, 1)
    accueil = accueil.replace('<meta name="theme-color" content="#12313B">', '<meta name="theme-color" content="#12313B">' + APPLE_META, 1)
    # 30/12/2026 (« Réparation hors ligne ») : service worker enregistré dès la tête de l'accueil (= start_url du manifeste),
    # sans attendre la fin de la page : l'application est protégée hors ligne quelques secondes plus tôt.
    accueil = accueil.replace("</head>", '<script>if("serviceWorker"in navigator&&window.isSecureContext)navigator.serviceWorker.register("sw.js",{updateViaCache:"none"}).catch(function(){})</script></head>', 1)
    accueil = accueil.replace("</body>", '<script src="static/hors-ligne.js"></script></body>', 1)  # application hors ligne (29/12/2026)
    # 09/12/2026 (confort de lecture) : la liste des villes de la carte et de la recherche part dans static/accueil.json au lieu
    # d'être écrite dans la page (1,5 Mo de moins à lire avant d'afficher l'accueil sur téléphone) ; aucune donnée en moins.
    import hashlib
    ecrire("static/accueil.json", donnees)
    # 29/12/2026 (vitesse) : static/accueil-1.json, villes phares + 1 000 premières grandes villes, sans les autres noms,
    # avec leur rang (10e colonne) : la carte et les listes de l'accueil s'affichent avant l'arrivée de accueil.json.
    rows1, n_np = [], 0
    for i_, r_ in enumerate(rows):
        if r_[7] != 1:
            n_np += 1
            if n_np > 1000:
                continue
        rows1.append(r_[:6] + [""] + r_[7:9] + [i_])
    donnees1 = json.dumps({"c": rows1, "tz": tzs, "cont": {cc: pz["continent"] for cc, pz in pays.items()}, "tot": tot},
                          ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    ecrire("static/accueil-1.json", donnees1)
    accueil = accueil.replace("__DATAV1__", hashlib.sha1(donnees1.encode("utf-8")).hexdigest()[:10])
    accueil = accueil.replace("__DATAV__", hashlib.sha1(donnees.encode("utf-8")).hexdigest()[:10])
    ecrire("index.html", accueil.replace("__DATE__", ctx["maj_txt"])
           .replace("__INFOS__", str(cpt["informations"])).replace("__LIEUX__", nombre(cpt["lieux"]))
           .replace("__TEXTES__", nombre(cpt["textes"])).replace("__ENRICHIES__", nombre(cpt["villes_enrichies"])))

    # Pages Pays : toutes les villes d'un pays, et l'index des pays par continent
    par_pays = {}
    for v in villes:
        par_pays.setdefault(v["pays"], []).append(v)
    blocs_cont = {}
    # 29/12/2026 (Finition et vitesse) : la liste « Toutes les villes » d'une page pays lit son propre petit fichier
    # (pays/xx/villes.json) au lieu des 69 000 villes de static/index.json (1,7 Mo transférés sur chaque page pays).
    index_pays = {}
    for r in index:
        index_pays.setdefault(r[2], []).append(r[:5])
    for cc, lv in par_pays.items():
        pz = pays.get(cc, {})
        nomp = pz.get("nom", cc)
        blocs_cont.setdefault(pz.get("continent", ""), []).append((nomp, cc, len(lv)))
        phares = [v for v in lv if v["niveau"] == "phare"]
        grandes = [v for v in lv if v["niveau"] != "phare"][:60]
        visa = formalite_fr(ctx["formalites"].get("FR", {}).get(cc, ""), "FR", cc) if ctx["formalites"] else ""
        alerte = ctx["securite"].get("pays", {}).get(cc)
        cout = ctx["cout"].get("pays", {}).get(cc)
        faits = [("Continent", CONTINENTS.get(pz.get("continent", ""), "")), ("Capitale", ctx["capitales"].get(cc, pz.get("capitale", ""))),
                 ("Langues", maj(", ".join(pz.get("langues", [])))), ("Monnaie", maj(pz.get("monnaie_nom", ""))), ("Indicatif", pz.get("indicatif", "")),
                 ("Villes dans le guide", nombre(len(lv))), ("Visa (passeport français)", visa)]
        if alerte:
            faits.append(("Sécurité", f'{alerte["niveau"]} sur 4, {NIVEAU_ALERTE[alerte["niveau"]][0].lower()}'))
        if cout:
            faits.append(("Niveau des prix", f'{round(cout["indice"] * 100)} % de la France'))
        # 15/12/2026 : ancres pour la recherche universelle (« visa Japon » → #pays-visa, « monnaie au Maroc » → #pays-monnaie)
        ancres = {"Capitale": "pays-capitale", "Langues": "pays-langue", "Monnaie": "pays-monnaie", "Visa (passeport français)": "pays-visa",
                  "Sécurité": "pays-securite", "Niveau des prix": "pays-prix", "Indicatif": "pays-indicatif"}
        dl = "".join(f'<div{f" id={chr(34)}{ancres[k]}{chr(34)}" if k in ancres else ""}><dt>{E(k)}</dt><dd>{E(x)}</dd></div>' for k, x in faits if x)
        lien = lambda w: f'<a href="../../villes/{w["slug"]}/">{E(w["nom"])}<span>{nombre(w["population"])} hab.</span></a>'
        corps = (f'<section class="hero"><p class="crumbs"><a href="../../">Accueil</a> › <a href="../#{pz.get("continent", "")}">{E(CONTINENTS.get(pz.get("continent", ""), ""))}</a></p>'
                 f'<h1 class="city">{E(nomp)}</h1><p class="tagline">{nombre(len(lv))} villes de plus de 5 000 habitants dans le guide.</p></section>'
                 f'<section class="facts"><dl>{dl}</dl></section>'
                 + (f'<section class="block"><h2>Villes phares</h2><div class="near">{"".join(lien(w) for w in phares)}</div></section>' if phares else "")
                 + f'<section class="block"><h2>Les plus grandes villes</h2><div class="near">{"".join(lien(w) for w in grandes)}</div></section>'
                 + (f'<section class="block"><h2>Toutes les villes ({nombre(len(lv))})</h2><div class="chips"><input type="search" class="recherche-lieux" id="pays-q" '
                    f'placeholder="Chercher parmi les {nombre(len(lv))} villes de ce pays…" aria-label="Chercher une ville du pays"></div>'
                    f'<div class="near" id="pays-liste" data-pays="{E(nomp)}"></div><p class="note" id="pays-note"></p></section>' if len(lv) > len(phares) + len(grandes) else ""))
        if len(lv) > len(phares) + len(grandes):
            ecrire(f"pays/{cc.lower()}/villes.json", json.dumps(index_pays.get(nomp, []), ensure_ascii=False, separators=(",", ":")))
        cv = ctx["conseils"].get(cc)
        if cv:
            ecrire(f"pays/{cc.lower()}/conseils/index.html", page_conseils(cc, nomp, cv))
            ecrire_gz(f"pays/{cc.lower()}/conseils.json.gz", {"url": cv.get("url"), "sections": cv["sections"]})
            corps = corps.replace('<section class="facts">', f'<p class="alerte" style="--a:{COULEURS_NIVEAU.get(cv.get("niveau", 0), "#56707A")}"><b>{E(cv.get("niveau_texte", ""))}.</b> '
                                  f'<a href="conseils/">Lire les conseils aux voyageurs : sécurité, santé et vaccins, lois, transports…</a></p><section class="facts">', 1)
        ecrire(f"pays/{cc.lower()}/index.html", page("../../", f"{nomp} : toutes les villes – Dix Mille Escales",
               f"Guide de voyage {nomp} : {len(lv)} villes, visa, sécurité, monnaie, langues.", corps).replace("</body>", PAYS_JS + '<script src="../../static/replier.js"></script></body>'))
    cont_html = ""
    for code in ("EU", "AS", "AF", "NA", "SA", "OC", "AN"):
        l = sorted(blocs_cont.get(code, []))
        if l:
            cont_html += (f'<section class="block" id="{code}"><h2>{CONTINENTS[code]}</h2><div class="near">'
                          + "".join(f'<a href="{cc.lower()}/">{E(n)}<span>{nombre(k)} villes</span></a>' for n, cc, k in l) + "</div></section>")
    ecrire("pays/index.html", page("../", "Tous les pays – Dix Mille Escales", "Les pays du guide et leurs villes, par continent.",
           f'<section class="hero"><h1 class="city" style="font-size:clamp(2.4rem,7vw,4.5rem)">Tous les pays</h1>'
           f'<p class="tagline">{len(par_pays)} pays et territoires, {nombre(len(villes))} villes. Choisissez un pays pour voir toutes ses villes.</p></section>' + cont_html))

    # Page Sources
    sources = [("GeoNames", "https://www.geonames.org/", "Liste des villes, population, coordonnées, fuseaux horaires", "CC BY 4.0"),
               ("Nations unies, World Urbanization Prospects 2018", "https://zenodo.org/records/10475196", "Population des agglomérations de plus de 300 000 habitants (projections)", "CC BY 3.0 IGO"),
               ("OpenStreetMap", "https://www.openstreetmap.org/copyright", "Lieux, adresses, horaires", "© contributeurs OpenStreetMap, ODbL"),
               ("Open-Meteo", "https://open-meteo.com/", "Prévisions météo et archives quotidiennes", "CC BY 4.0"),
               ("NOAA GHCN-Daily", "https://www.ncei.noaa.gov/products/land-based-station/global-historical-climatology-network-daily", "Archives météo quotidiennes (relevés des stations)", "Domaine public"),
               ("Nager.Date", "https://date.nager.at/", "Jours fériés", "Données publiques"),
               ("Prix des carburants en France (flux instantané)", "https://www.data.gouv.fr/datasets/prix-des-carburants-en-france-flux-instantane-v2-amelioree", "Prix des carburants des villes françaises", "Licence Ouverte 2.0"),
               ("Wikimedia (statistiques de consultation)", "https://wikimedia.org/api/rest_v1/", "Popularité des villes (lectures de Wikipédia depuis 2015)", "CC0"),
               ("NOAA OISST v2.1 (CoastWatch ERDDAP)", "https://coastwatch.pfeg.noaa.gov/erddap/griddap/ncdcOisst21NrtAgg.html", "Température de la mer des villes côtières", "Réutilisation libre (gouvernement des États-Unis)"),
               ("GDACS (Commission européenne, Nations unies)", "https://www.gdacs.org/", "Alertes de catastrophes naturelles en cours et passées", "CC BY 4.0"),
               ("USGS Earthquake Catalog", "https://earthquake.usgs.gov/earthquakes/search/", "Séismes près de chaque ville depuis 1900", "Domaine public"),
               ("Base des fuseaux horaires IANA (tz)", "https://www.iana.org/time-zones", "Heure locale, décalage et prochain changement d’heure (calculés par le navigateur)", "Domaine public"),
               ("NOAA NCEI, séismes significatifs", "https://www.ngdc.noaa.gov/hazel/view/hazards/earthquake/search", "Séismes meurtriers près de chaque ville depuis l’Antiquité", "Domaine public"),
               ("NOAA NCEI, éruptions volcaniques significatives", "https://www.ngdc.noaa.gov/hazel/view/hazards/volcano/event-search", "Éruptions datées près de chaque ville", "Domaine public"),
               ("NOAA NCEI, base mondiale des tsunamis historiques", "https://www.ngdc.noaa.gov/hazel/view/hazards/tsunami/event-search", "Tsunamis observés sur les côtes proches", "Domaine public"),
               ("NOAA IBTrACS (trajectoires des cyclones tropicaux)", "https://www.ncei.noaa.gov/products/international-best-track-archive", "Cyclones passés près de chaque ville depuis 1980, saison des cyclones", "Domaine public"),
               ("Wikidata (parcs nationaux)", "https://www.wikidata.org/wiki/Q46169", "Parcs nationaux proches de chaque ville", "CC0"),
               ("Wikidata (volcans du Global Volcanism Program)", "https://www.wikidata.org/wiki/Property:P1886", "Volcans actifs proches de chaque ville", "CC0"),
               ("Banque centrale européenne", "https://www.ecb.europa.eu/", "Taux de change de référence", "Données publiques"),
               ("CLDR (Unicode)", "https://cldr.unicode.org/", "Noms des pays, langues et monnaies en français", "Licence Unicode"),
               ("Wikidata", "https://www.wikidata.org/", "Fondation, événements, maires, jumelages, patrimoine, personnalités, langue officielle des régions", "CC0"),
               ("Wikipédia en français", "https://fr.wikipedia.org/", "Résumés et sections Histoire, Culture, Gastronomie…", "CC BY-SA 4.0, textes repris avec lien vers l’article"),
               ("Wikipédia en anglais, espagnol, allemand, italien, portugais, néerlandais", "https://www.wikipedia.org/", "Début de l’article des petites villes sans article en français (non traduit)", "CC BY-SA 4.0, textes repris avec lien vers l’article"),
               ("Eurostat", "https://ec.europa.eu/eurostat/", "D’où viennent les visiteurs, en Europe (nuitées par région et par pays de résidence)", "réutilisation libre, mention de la source"),
               ("OCDE, statistiques du tourisme", "https://data-explorer.oecd.org/", "D’où viennent les visiteurs, hors Europe (arrivées par pays de résidence)", "CC BY 4.0"),
               ("Wikimedia Commons", "https://commons.wikimedia.org/", "Photos, blasons et drapeaux", "Licence propre à chaque image, créditée sous la photo"),
               ("DATAtourisme", "https://www.datatourisme.fr/", "Sites, musées, patrimoine et agenda des villes françaises (offices de tourisme)", "Licence Ouverte 2.0"),
               ("Qualité des sites de baignade (data.gouv.fr)", "https://www.data.gouv.fr/datasets/qualite-des-sites-de-baignade-1", "Classement officiel des eaux de baignade en France (données du ministère de la Santé)", "Licence Ouverte 2.0"),
               ("Wikivoyage (articles des pays)", "https://fr.wikivoyage.org/", "Pourboire et eau du robinet : phrases citées telles quelles", "CC BY-SA 4.0"),
               ("Mobility Database", "https://mobilitydatabase.org/", "Réseaux de transport en commun et services de vélos ou trottinettes en libre-service", "Catalogue ouvert de MobilityData"),
               ("Open-Meteo, archive ERA5", "https://open-meteo.com/", "Qualité de l’air (et premières normales climatiques)", "CC BY 4.0"),
               ("NASA POWER", "https://power.larc.nasa.gov/", "Normales climatiques mois par mois (2001-2025 ; moyenne et écart jour/nuit)", "Données ouvertes de la NASA"),
               ("Passport Index Data", "https://github.com/imorte/passport-index-data", "Visas et durées de séjour", "MIT"),
               ("U.S. Department of State", "https://travel.state.gov/", "Niveau de sécurité par pays", "Domaine public"),
               ("Banque mondiale", "https://data.worldbank.org/", "Niveau des prix par pays (PA.NUS.PPPC.RF)", "CC BY 4.0"),
               ("Claude (Anthropic)", "https://www.anthropic.com/", "Rédaction des conseils à partir des données", "Textes originaux du site"),
               ("Wikivoyage en français", "https://fr.wikivoyage.org/", "Conseils de voyage : s’y rendre, se déplacer, voir, manger, se loger…", "CC BY-SA 3.0, textes repris avec lien vers l’article"),
               ("OurAirports", "https://ourairports.com/data/", "Aéroports les plus proches", "Domaine public"),
               ("OpenFreeMap", "https://openfreemap.org/", "Fond de la carte interactive", "Gratuit, données © OpenStreetMap"),
               ("Gouvernement du Canada, Conseils aux voyageurs", "https://voyage.gc.ca/", "Niveaux de risque, zones à éviter, sécurité, santé, lois, catastrophes naturelles", "Licence du gouvernement ouvert – Canada"),
               ("Geofabrik", "https://download.geofabrik.de/", "Fichiers OpenStreetMap par région", "Données © OpenStreetMap (ODbL)")]
    lignes = "".join(f'<tr><td><a href="{u}" rel="noopener">{E(n)}</a></td><td>{E(r)}</td><td>{E(l)}</td></tr>' for n, u, r, l in sources)
    ecrire("sources/index.html", page("../", "Nos sources – Dix Mille Escales", "Sources et licences des données du guide.",
           f'<section class="hero"><h1 class="city" style="font-size:clamp(2.4rem,7vw,4.5rem)">Nos sources</h1>'
           f'<p class="tagline">Toutes les données du guide viennent de sources ouvertes ou officielles. Leur licence impose de les citer.</p></section>'
           f'<div class="table-scroll"><table><thead><tr><th>Source</th><th>Ce qu’elle apporte</th><th>Licence</th></tr></thead><tbody>{lignes}</tbody></table></div>'))

    # Page État des robots
    suivi = {}
    for base in (DATA, DONNEES):
        dl = os.path.join(base, "lieux")
        if os.path.isdir(dl):
            for fn in os.listdir(dl):
                if fn.startswith("_suivi") and fn.endswith(".json"):
                    with open(os.path.join(dl, fn), encoding="utf-8") as f:
                        suivi.update(json.load(f))
    noms = {"guides": "Guides (Wikivoyage)", "aeroports": "Aéroports (OurAirports)", "surveillance_etat": "Surveillance (rapport du matin)", "villes": "Liste des villes (GeoNames)", "lieux_0": "Lieux, robot 1 (OpenStreetMap)", "lieux_1": "Lieux, robot 2 (OpenStreetMap)",
            "lieux_2": "Lieux, robot 3 (OpenStreetMap)", "lieux_3": "Lieux, robot 4 (OpenStreetMap)", "conseils": "Conseils aux voyageurs (Canada)", "pratique": "Prises, tension, conduite (Wikidata)", "langues": "Mots utiles (Wikivoyage)", "histoires": "Histoire des lieux (Wikipédia)", "avis": "Avis des lecteurs", "urgences": "Numéros d’urgence (Wikidata)", "meteo": "Météo (Open-Meteo)", "redaction": "Rédaction (IA)", "climat": "Climat (NASA POWER)", "archives_meteo": "Archives météo (Open-Meteo)", "archives_noaa": "Archives météo (stations NOAA)", "archives_rattrapage": "Archives météo, rattrapage du passé (stations NOAA)", "archives_change": "Archives du change (BCE)", "archives_conseils": "Archives des conseils aux voyageurs", "archives_air": "Archives de la qualité de l’air (Open-Meteo)", "archives_feries": "Archives des jours fériés (Nager.Date)", "archives_population": "Archives de la population (Wikidata)", "archives_fetes": "Archives des fêtes et festivals (Wikidata)", "seismes": "Séismes (USGS)", "gdacs": "Catastrophes naturelles (GDACS)", "mer": "Température de la mer (NOAA)", "popularite": "Popularité (Wikimedia)", "carburants": "Prix des carburants (France)", "volcans": "Volcans (Wikidata)", "parcs": "Parcs nationaux (Wikidata)", "eruptions": "Éruptions (NOAA NCEI)", "seismes_meurtriers": "Séismes meurtriers (NOAA NCEI)", "tsunamis": "Tsunamis (NOAA NCEI)", "cyclones": "Cyclones (NOAA IBTrACS)", "visiteurs": "Visiteurs (Eurostat, OCDE)", "controle": "Contrôle automatique des données", "securite": "Sécurité (Département d’État)",
            "formalites": "Formalités (Passport Index)", "cout": "Coût de la vie (Banque mondiale)", "encyclopedie": "Encyclopédie (Wikidata, Wikipédia)", "lieux": "Lieux (OpenStreetMap)", "meteo": "Météo (Open-Meteo)", "feries": "Jours fériés (Nager.Date)", "change": "Change (BCE)", "photos": "Photos des villes (Wikimedia Commons)", "fetes": "Fêtes et festivals (Wikidata)", "reseaux": "Réseaux de transport (Mobility Database)", "datatourisme": "Offices de tourisme (DATAtourisme)", "baignade": "Eaux de baignade (data.gouv.fr, ministère de la Santé)", "pourboire_eau": "Pourboire et eau du robinet (Wikivoyage)", "langues_regions": "Langues des régions (Wikidata)", "langue_signes": "Langue des signes (Wikidata)"}
    lignes = ""
    for k, n in noms.items():
        j = ctx["journal"].get(k)
        if j:
            det = ", ".join(f"{kk.replace('_', ' ')} : {vv}" for kk, vv in j.items() if kk not in ("etat", "dernier_passage") and not isinstance(vv, (dict, list)))
            lignes += f'<tr><td>{n}</td><td>{E(j["etat"])}</td><td>{date_fr(j["dernier_passage"])} à {j["dernier_passage"][11:16]} UTC</td><td>{E(det)}</td></tr>'
        else:
            lignes += f'<tr><td>{n}</td><td>pas encore lancé</td><td>–</td><td></td></tr>'
    couv = {niv: sum(1 for v in villes if v["niveau"] == niv and str(v["id"]) in suivi) for niv in NIVEAUX}
    tot = {niv: sum(1 for v in villes if v["niveau"] == niv) for niv in NIVEAUX}
    infos = sum(s.get("infos", 0) for s in suivi.values())
    couverture = "".join(f'<tr><td>{NIVEAUX[n]}</td><td>{nombre(couv[n])} / {nombre(tot[n])}</td><td>{FREQ[n]}</td></tr>' for n in NIVEAUX)
    ar = ctx["compteur"].get("archives") or {}  # compteur des archives (07/12/2026) : lisible, pas seulement compté
    larch = ""
    if ar.get("meteo_jours"):
        larch += (f'<tr><td>Météo de chaque ville (Open-Meteo, stations NOAA)</td><td>{nombre(ar["meteo_jours"])} jours, du {date_fr(ar["meteo_premier"])} '
                  f'au {date_fr(ar["meteo_dernier"])}</td><td>{nombre(ar.get("meteo_informations", 0))}</td><td>« quel temps faisait-il à Lyon le 3 décembre ? »</td></tr>')
    if ar.get("air_releves"):
        larch += f'<tr><td>Qualité de l’air des grandes villes (Open-Meteo)</td><td>chaque relevé, avec son heure, depuis le 7 décembre 2026</td><td>{nombre(2 * ar["air_releves"])}</td><td>fiche des grandes villes, section Météo</td></tr>'
    if ar.get("seismes"):
        larch += f'<tr><td>Séismes (catalogue de l’USGS)</td><td>magnitude 6 ou plus depuis 1900, 4,5 ou plus depuis décembre 2026, jamais retirés</td><td>{nombre(5 * ar["seismes"])}</td><td>fiche, section Séismes et volcans ; « séismes à Tokyo »</td></tr>'
    if ar.get("gdacs"):
        larch += f'<tr><td>Alertes de catastrophes naturelles (GDACS)</td><td>alertes orange et rouges depuis 2000, toutes les alertes depuis décembre 2026</td><td>{nombre(6 * ar["gdacs"])}</td><td>fiche, section Catastrophes naturelles ; « catastrophes naturelles au Japon »</td></tr>'
    if ar.get("mer_releves"):
        larch += f'<tr><td>Température de la mer des villes côtières (NOAA OISST)</td><td>un relevé par jour depuis décembre 2026</td><td>{nombre(ar["mer_releves"])}</td><td>fiche des villes côtières ; « température de la mer à Nice »</td></tr>'
    if ar.get("popularite_mois"):
        larch += f'<tr><td>Popularité de chaque ville (lectures de son article Wikipédia, Wikimedia)</td><td>mois par mois depuis juillet 2015</td><td>{nombre(ar["popularite_mois"])}</td><td>fiche, section Popularité ; « popularité de Rome »</td></tr>'
    if ar.get("carburants_points"):
        larch += f'<tr><td>Prix des carburants des villes françaises (flux officiel)</td><td>prix médians de chaque jour depuis le 8 décembre 2026</td><td>{nombre(3 * ar["carburants_points"])}</td><td>fiche des villes françaises ; « prix du gazole à Lyon »</td></tr>'
    if ar.get("seismes_ncei"):
        larch += f'<tr><td>Séismes significatifs (NOAA NCEI : victimes et dégâts)</td><td>depuis l’Antiquité, jamais retirés</td><td>{nombre(7 * ar["seismes_ncei"])}</td><td>fiche, section Séismes et volcans ; « séismes meurtriers à Lisbonne »</td></tr>'
    if ar.get("eruptions"):
        larch += f'<tr><td>Éruptions volcaniques significatives (NOAA NCEI)</td><td>depuis l’Antiquité, jamais retirées</td><td>{nombre(6 * ar["eruptions"])}</td><td>fiche, section Séismes et volcans ; « éruptions près de Naples »</td></tr>'
    if ar.get("tsunamis"):
        larch += f'<tr><td>Tsunamis observés sur les côtes (NOAA NCEI)</td><td>{nombre(ar["tsunamis"])} observations, jamais retirées</td><td>{nombre(6 * ar["tsunamis"])}</td><td>fiche, section Tsunamis et cyclones ; « tsunamis à Lisbonne »</td></tr>'
    if ar.get("cyclones"):
        larch += f'<tr><td>Cyclones tropicaux (NOAA IBTrACS)</td><td>{nombre(ar["cyclones"])} tempêtes depuis 1980, jamais retirées</td><td>{nombre(20 * ar["cyclones"])}</td><td>fiche, section Tsunamis et cyclones ; « cyclones à La Réunion »</td></tr>'
    if ar.get("volcans"):
        larch += f'<tr><td>Volcans actifs (Wikidata)</td><td>{nombre(ar["volcans"])} volcans, jamais retirés</td><td>{nombre(4 * ar["volcans"])}</td><td>fiche, section Séismes et volcans ; « volcans près de Naples »</td></tr>'
    if ar.get("parcs"):
        larch += f'<tr><td>Parcs nationaux (Wikidata)</td><td>{nombre(ar["parcs"])} parcs, jamais retirés</td><td>{nombre(5 * ar["parcs"])}</td><td>fiche, section Parcs nationaux ; « parcs nationaux près de Grenoble »</td></tr>'
    if ar.get("feries_jours"):
        larch += f'<tr><td>Jours fériés de chaque pays (Nager.Date)</td><td>depuis {ar.get("feries_depuis")}, années passées et à venir</td><td>{nombre(2 * ar["feries_jours"])}</td><td>« jours fériés en France en 2015 »</td></tr>'
    if ar.get("fetes_suivis"):
        larch += (f'<tr><td>Fêtes et festivals (Wikidata)</td><td>{nombre(ar["fetes_suivis"])} festivals suivis, {nombre(ar.get("fetes_editions", 0))} éditions passées datées</td>'
                  f'<td>{nombre(3 * (ar["fetes_suivis"] + ar.get("fetes_editions", 0)))}</td><td>fiche, section Fêtes et festivals ; « dates du festival en 2019 »</td></tr>')
    if ar.get("population_valeurs"):
        larch += f'<tr><td>Population de chaque ville au fil des recensements (Wikidata)</td><td>toutes les valeurs datées, gardées</td><td>{nombre(2 * ar["population_valeurs"])}</td><td>« population de Lyon en 1990 »</td></tr>'
    if ar.get("lieux_changements"):
        larch += f'<tr><td>Changements des lieux (OpenStreetMap)</td><td>nouveaux lieux, horaires, noms, adresses, avec leur date (2 derniers mois sur les fiches)</td><td>{nombre(2 * ar["lieux_changements"])}</td><td>fiche de chaque ville, « Ce qui a changé récemment »</td></tr>'
    if ar.get("change_taux"):
        larch += f'<tr><td>Taux de change (BCE)</td><td>chaque jour ouvré depuis le 4 janvier 1999</td><td>{nombre(ar["change_taux"])}</td><td>« combien valait le yen le 15 août 2015 ? »</td></tr>'
    if ar.get("formalites_lignes"):
        larch += (f'<tr><td>Formalités d’entrée (Passport Index Data) et coût de la vie (Banque mondiale)</td><td>chaque changement de visa '
                  f'ou de durée de séjour, avec sa date ; {nombre(ar.get("cout_valeurs", 0))} indices annuels</td>'
                  f'<td>{nombre(3 * ar["formalites_lignes"] + 2 * ar.get("cout_valeurs", 0))}</td><td>fiche de chaque ville, sections Formalités et Budget</td></tr>')
    if ar.get("conseils_niveaux"):
        larch += f'<tr><td>Niveaux des conseils aux voyageurs (États-Unis, Canada)</td><td>chaque changement, avec sa date</td><td>{nombre(4 * ar["conseils_niveaux"])}</td><td>fiche de chaque ville, section Formalités et sécurité</td></tr>'
    try:  # robot Archiveur (16/12/2026) : toutes les données que les robots écrasent, gardées jour après jour
        cat_ = json.load(open(os.path.join(DONNEES, "archives", "catalogue.json"), encoding="utf-8")).get("themes") or {}
    except (OSError, ValueError):
        cat_ = {}
    if cat_:
        dep_ = min(x.get("depuis", "9999") for x in cat_.values())
        larch = (f'<tr><td>Toutes les données que les robots remplacent (sécurité, conseils du Canada, prévisions, urgences, textes, photos…)</td>'
                 f'<td>depuis le {date_fr(dep_)}, {len(cat_)} données, seules les différences</td><td>{nombre(sum(x.get("cles", 0) for x in cat_.values()))} éléments suivis</td>'
                 f'<td>fiche, « Voir à une date passée » ; <a href="../archives/">page Archives</a></td></tr>') + larch
    bloc_arch = ('<section class="block" id="archives"><h2>Les archives du guide</h2><p class="lead">Ce qui change est gardé jour après jour, jamais remplacé. <a href="../archives/">Toutes les archives et comment les consulter</a></p>'
                 '<div class="table-scroll"><table><thead><tr><th>Archive</th><th>Période</th><th>Informations</th><th>Pour la lire</th></tr></thead>'
                 f'<tbody>{larch}</tbody></table></div></section>') if larch else ""
    ecrire("etat/index.html", page("../", "État des robots – Dix Mille Escales", "Fraîcheur des données du guide.",
           f'<section class="hero"><h1 class="city" style="font-size:clamp(2.4rem,7vw,4.5rem)">État des robots</h1>'
           f'<p class="tagline">{nombre(infos)} informations de lieux collectées à ce jour. Page régénérée le {ctx["date_txt"]}.</p></section>'
           f'{bloc_arch}<section class="block"><h2>Derniers passages</h2><div class="table-scroll"><table><thead><tr><th>Robot</th><th>État</th><th>Dernier passage</th><th>Détails</th></tr></thead><tbody>{lignes}</tbody></table></div></section>'
           f'<section class="block"><h2>Couverture des villes</h2><div class="table-scroll"><table><thead><tr><th>Niveau</th><th>Villes explorées</th><th>Rythme de passage</th></tr></thead><tbody>{couverture}</tbody></table></div></section>'))

    # Page « Archives » (16/12/2026, Pablo : « des archives sur absolument tout ») : tout ce qui est archivé, depuis quand,
    # et comment le lire ; le catalogue du robot Archiveur est lu en direct sur la branche « archives » (static/archives.js).
    ecrire("archives/index.html", page("../", "Les archives du guide – Dix Mille Escales",
           "Tout ce que le guide garde jour après jour : sécurité, change, météo, air, fêtes, lieux, textes… et comment le consulter à une date passée.",
           '<section class="hero"><h1 class="city" style="font-size:clamp(2.4rem,7vw,4.5rem)">Les archives du guide</h1>'
           '<p class="tagline">Chaque donnée qui change est gardée jour après jour au lieu d’être remplacée. Voici tout ce qui est archivé, depuis quand, et comment le lire.</p></section>'
           '<section class="block"><h2>Comment consulter une donnée à une date passée</h2><ul>'
           '<li>Sur la fiche de chaque ville, section <b>Formalités et sécurité</b> : « <b>Voir à une date passée</b> » (niveau de sécurité, conseils du Canada, taux de change, prévisions météo, numéros d’urgence, climat) et le bouton « Évolution ».</li>'
           '<li>Dans la boîte à questions ou la recherche en haut de page, par exemple : « conseils aux voyageurs Thaïlande en novembre », « taux de change du yen il y a un mois », '
           '« combien valait le dollar le 15 août 2015 ? », « quel temps faisait-il à Lyon le 3 décembre ? », « qualité de l’air à Paris hier », « population de Lyon en 1990 », '
           '« jours fériés en France en 2015 », « dates du festival d’Avignon en 2019 ».</li>'
           '<li>Les fichiers bruts (JSON compressé, licences des sources) sont publics : <a href="https://github.com/pablopacaut17-sudo/dix-mille-escales/tree/archives" rel="noopener">branche « archives » du dépôt</a>.</li></ul></section>'
           '<section class="block"><h2>Toutes les données gardées chaque jour (robot Archiveur)</h2><div id="archives-catalogue"><p class="note">Chargement du catalogue…</p></div>'
           '<p class="note">Seul ce qui a changé est enregistré (différences par ville ou par pays) ; le premier jour garde l’état complet. '
           'Une donnée très lourde n’est gardée en entier qu’une fois par semaine, avec chaque jour la liste de ce qui a changé.</p></section>'
           + (f'<section class="block"><h2>Archives thématiques (séries longues)</h2><div class="table-scroll"><table><thead><tr><th>Archive</th><th>Période</th><th>Informations</th><th>Pour la lire</th></tr></thead><tbody>{larch}</tbody></table></div></section>' if larch else "")
           + '<script src="../static/archives.js" defer></script>'))

    # Mentions légales
    ecrire("mentions-legales/index.html", page("../", "Mentions légales – Dix Mille Escales", "Mentions légales du site Dix Mille Escales.",
           '<section class="hero"><h1 class="city" style="font-size:clamp(2.4rem,7vw,4.5rem)">Mentions légales</h1></section><div class="prose">'
           '<h2>Éditeur du site</h2><p>Dix Mille Escales est un site personnel et non commercial. Éditeur : <b>Pablo Pacaut</b>, '
           'joignable via <a href="https://github.com/' + os.environ.get("GITHUB_REPOSITORY", "pablopacaut17-sudo/dix-mille-escales") + '/issues">les « issues » du dépôt GitHub</a>.</p>'
           '<h2>Hébergement</h2><p>GitHub Pages, service de GitHub, Inc., 88 Colin P. Kelly Jr. Street, San Francisco, CA 94107, États-Unis.</p>'
           '<h2>Données personnelles et cookies</h2><p>Le site ne crée pas de compte, ne dépose aucun cookie. La fréquentation est mesurée de façon anonyme par GoatCounter (sans cookie, sans donnée personnelle conservée) : seuls les totaux de visites par page sont comptés. '
           'Seul le choix du thème (clair ou sombre) est mémorisé dans votre navigateur, sans quitter votre appareil. L’hébergeur peut conserver '
           'des journaux techniques de connexion (adresse IP) pour la sécurité du service.</p>'
           '<h2>Contenus et licences</h2><p>Les données proviennent de sources ouvertes listées sur la page <a href="../sources/">Nos sources</a>, '
           'avec leurs licences : © contributeurs OpenStreetMap (ODbL), Wikipédia et Wikivoyage (CC BY-SA), Wikidata (CC0), GeoNames et Open-Meteo (CC BY 4.0)… '
           'Les textes repris de Wikipédia et de Wikivoyage restent sous licence CC BY-SA.</p>'
           '<h2>Exactitude des informations</h2><p>Les informations sont collectées automatiquement et vérifiées régulièrement, mais peuvent contenir des erreurs '
           'ou être devenues inexactes. Vérifiez toujours les informations importantes (visa, sécurité, santé, horaires) auprès des sources officielles avant de partir. '
           'Chaque fiche propose un lien « Signaler une erreur ».</p></div>'))

    # Page 404, plan du site, robots.txt
    ecrire("404.html", page("/", "Page introuvable – Dix Mille Escales", "Page introuvable.",
           '<section class="hero"><h1 class="city" style="font-size:clamp(2.4rem,7vw,4.5rem)">Cette page n’existe pas</h1>'
           '<p class="tagline">Cherchez une ville avec le champ en haut de page, ou revenez à la <a href="/">carte du monde</a>.</p></section>'))
    # 05/12/2026 : plan du site toujours publié (Google n'accepte que 50 000 adresses par fichier : un index + des morceaux)
    base = (os.environ.get("SITE_URL") or "https://pablopacaut17-sudo.github.io/dix-mille-escales").rstrip("/")
    urls = [f"{base}/"] + [f"{base}/villes/{v['slug']}/" for v in lot]
    jour = date.today().isoformat()
    morceaux = [urls[i:i + 40000] for i in range(0, len(urls), 40000)]
    for n, m in enumerate(morceaux, 1):
        ecrire(f"sitemap-{n}.xml", '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
               + "".join(f"<url><loc>{E(u)}</loc><lastmod>{jour}</lastmod></url>" for u in m) + "</urlset>")
    ecrire("sitemap.xml", '<?xml version="1.0" encoding="UTF-8"?>\n<sitemapindex xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
           + "".join(f"<sitemap><loc>{base}/sitemap-{n}.xml</loc><lastmod>{jour}</lastmod></sitemap>" for n in range(1, len(morceaux) + 1))
           + "</sitemapindex>")
    ecrire("robots.txt", f"User-agent: *\nAllow: /\nSitemap: {base}/sitemap.xml\n")

    rattacher_celebres_proches(ctx, villes)
    index_celebres(ctx)
    VILLES_ALLEGER[:] = villes
    specialites_site()
    print(f"Incontournables Wikidata ajoutés aux fiches : {CTX_INCONT[1]} lieux dans {CTX_INCONT[0]} villes.")
    preparer_espace2(cpt)
    taille = taille_site()
    print(f"Taille du site : {taille / 1024 / 1024:.0f} Mo sur 1 024 Mo autorisés par GitHub Pages.")
    if taille > LIMITE_SITE:
        taille, mesure = alleger(villes, taille)
        cpt["allegement"] = mesure
        print(f"Site allégé automatiquement ({mesure}) : {taille / 1024 / 1024:.0f} Mo.")
    ctx["taille_site"] = taille
    cpt["taille_site_mo"] = round(taille / 1024 / 1024)
    cpt["mis_a_jour"] = ctx["maj_txt"]
    ecrire("static/compteur.json", json.dumps(cpt, ensure_ascii=False))
    nb = len(lot) + (perso if a.limite else 0)
    print(f"Site généré dans site/ : accueil + {nombre(len(lot))} pages de villes ({perso} rédigées à la main), "
          f"{len(ctx['lieux'])} villes avec des lieux, en {(datetime.now() - t0).seconds} s.")


if __name__ == "__main__":
    main()
