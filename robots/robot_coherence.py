#!/usr/bin/env python3
"""
Robot Cohérence des données (contrôle automatique, 15/12/2026) — complète robot_controle.py sans refaire ses contrôles.

Sur toute la liste des villes (data/villes.json + data/pays.json) :
  - population nulle, négative ou impossible ; doublons (même nom, même pays, à moins de 3 km) ; adresse de page en double ;
  - fuseau horaire incohérent avec le pays (fuseau d'un autre continent, ou décalage horaire très loin de la longitude) ;
  - monnaie, langue, indicatif du pays comparés à une table de référence (pays principaux).
Sur un échantillon tournant de fiches (fichiers donnees.json.gz des espaces de données, ≈ 250 villes par passage) :
  - même valeur au même endroit : population, coordonnées, pays, monnaie, langues, fuseau identiques à la liste ;
  - distance à Paris recalculée, distances et directions des lieux recalculées depuis leurs coordonnées, lieux trop loin ;
  - villes proches : distance recalculée ; aéroports à une distance plausible ;
  - climat : 12 mois, maximum ≥ minimum, bornes réalistes, été du bon côté de l'année selon l'hémisphère ;
  - météo passée : bornes réalistes ;
  - adresses françaises dont le code postal est d'un autre département que la ville (lieu d'une autre ville) ;
  - textes rédigés (résumé, accroche) qui ne citent pas la ville mais en citent une autre ; « undefined », « NaN »… dans les textes.
Ce robot signale ; les corrections sûres se font à la source (robot qui produit la donnée, data/corrections.json ou build.py),
par la séance Amélioration qui lit le rapport (ex. 15/12/2026 : langues de la Nouvelle-Zélande corrigées dans robot_villes.py).

  python3 robots/robot_coherence.py --demo        # jeu d'essai : chaque contrôle doit trouver son erreur
  python3 robots/robot_coherence.py --fiches 250  # passage normal
"""
import argparse, difflib, gzip, json, math, os, re, sys, time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import controles_commun as cc

try:
    from zoneinfo import ZoneInfo
except Exception:  # pragma: no cover
    ZoneInfo = None

PARIS = (48.8566, 2.3522)
DEPOT = cc.DEPOT
SOURCES = [f"https://raw.githubusercontent.com/{DEPOT}/espace2/villes/{{}}/donnees.json.gz",
           f"https://raw.githubusercontent.com/{DEPOT}/espace3/villes/{{}}/donnees.json.gz",
           cc.SITE + "villes/{}/donnees.json.gz",
           "https://pablopacaut17-sudo.github.io/dme-donnees/villes/{}/donnees.json.gz"]
# Référence vérifiée (ISO 4217, langue officielle principale telle qu'écrite dans pays.json, indicatif)
REF = {"FR": ("EUR", "français", "+33"), "DE": ("EUR", "allemand", "+49"), "ES": ("EUR", "espagnol", "+34"), "IT": ("EUR", "italien", "+39"),
       "PT": ("EUR", "portugais", "+351"), "BE": ("EUR", None, "+32"), "NL": ("EUR", "néerlandais", "+31"), "GB": ("GBP", "anglais", "+44"),
       "IE": ("EUR", None, "+353"), "CH": ("CHF", None, "+41"), "AT": ("EUR", "allemand", "+43"), "PL": ("PLN", "polonais", "+48"),
       "CZ": ("CZK", "tchèque", "+420"), "GR": ("EUR", "grec", "+30"), "SE": ("SEK", "suédois", "+46"), "NO": ("NOK", None, "+47"),
       "DK": ("DKK", "danois", "+45"), "FI": ("EUR", "finnois", "+358"), "HU": ("HUF", "hongrois", "+36"), "RO": ("RON", "roumain", "+40"),
       "HR": ("EUR", "croate", "+385"), "TR": ("TRY", "turc", "+90"), "RU": ("RUB", "russe", "+7"), "UA": ("UAH", "ukrainien", "+380"),
       "US": ("USD", "anglais", "+1"), "CA": ("CAD", None, "+1"), "MX": ("MXN", "espagnol", "+52"), "BR": ("BRL", "portugais", "+55"),
       "AR": ("ARS", "espagnol", "+54"), "CL": ("CLP", "espagnol", "+56"), "CO": ("COP", "espagnol", "+57"), "PE": ("PEN", "espagnol", "+51"),
       "JP": ("JPY", "japonais", "+81"), "CN": ("CNY", None, "+86"), "KR": ("KRW", "coréen", "+82"), "IN": ("INR", None, "+91"),
       "TH": ("THB", "thaï", "+66"), "VN": ("VND", "vietnamien", "+84"), "ID": ("IDR", "indonésien", "+62"), "AU": ("AUD", "anglais", "+61"),
       "NZ": ("NZD", "anglais", "+64"), "MA": ("MAD", "arabe", "+212"), "TN": ("TND", "arabe", "+216"), "DZ": ("DZD", "arabe", "+213"),
       "EG": ("EGP", "arabe", "+20"), "ZA": ("ZAR", None, "+27"), "SN": ("XOF", "français", "+221"), "CI": ("XOF", "français", "+225"),
       "MG": ("MGA", None, "+261"), "KE": ("KES", None, "+254"), "NG": ("NGN", "anglais", "+234"), "IL": ("ILS", "hébreu", "+972"),
       "AE": ("AED", "arabe", "+971"), "SA": ("SAR", "arabe", "+966"), "IS": ("ISK", "islandais", "+354"), "HK": ("HKD", None, "+852")}
# continent → préfixes de fuseaux admis
FUSEAUX = {"EU": ("Europe/", "Atlantic/", "Asia/", "Arctic/"), "AF": ("Africa/", "Atlantic/", "Indian/", "Europe/"),
           "AS": ("Asia/", "Europe/", "Indian/"), "NA": ("America/", "Pacific/", "Atlantic/"), "SA": ("America/", "Atlantic/", "Pacific/"),
           "OC": ("Pacific/", "Australia/", "Asia/", "Antarctica/", "Indian/"), "AN": ("Antarctica/", "Indian/", "Atlantic/", "Pacific/")}
DIRS = ["au nord", "au nord-est", "à l’est", "au sud-est", "au sud", "au sud-ouest", "à l’ouest", "au nord-ouest"]
LIEUX_COORD = {"marches": 40, "randonnees": 150, "sport": 40, "toilettes": 30, "eau_potable": 30, "bornes": 40, "coworking": 40}


def cap(a, b, c, d):
    r = math.radians
    y = math.sin(r(d - b)) * math.cos(r(c))
    x = math.cos(r(a)) * math.sin(r(c)) - math.sin(r(a)) * math.cos(r(c)) * math.cos(r(d - b))
    return (math.degrees(math.atan2(y, x)) + 360) % 360


def secteur(angle):
    return DIRS[int((angle + 22.5) // 45) % 8]


def decalage_h(fuseau):
    if not ZoneInfo:
        return None
    try:
        return ZoneInfo(fuseau).utcoffset(datetime(2026, 1, 15)).total_seconds() / 3600
    except Exception:
        return None


# ------------------------------------------------------------------ liste des villes
def controler_liste(R, V, P):
    par_cle, slugs = {}, {}
    fuseaux_pays = {}
    for v in V:
        fuseaux_pays.setdefault(v.get("pays"), {}).setdefault((v.get("fuseau") or "").split("/")[0], 0)
        fuseaux_pays[v.get("pays")][(v.get("fuseau") or "").split("/")[0]] += 1
    for v in V:
        R.compter("villes de la liste")
        ou = f"{v.get('nom')} ({v.get('pays')}, {v.get('slug')})"
        pop = v.get("population")
        if not isinstance(pop, (int, float)) or pop <= 0:
            R.probleme("a_corriger", "Population nulle ou absente", ou, f"population = {pop!r}")
        elif pop > 40_000_000:
            R.probleme("a_corriger", "Population impossible", ou, f"{pop:,} habitants".replace(",", " "))
        if v.get("slug") in slugs:
            R.probleme("grave", "Deux villes avec la même adresse de page", ou, f"même adresse que {slugs[v['slug']]} : l'une des deux fiches est inaccessible")
        slugs[v.get("slug")] = v.get("nom")
        cle = (cc.norm(v.get("nom")), v.get("pays"))
        for w in par_cle.get(cle, []):
            k = cc.km(v["lat"], v["lon"], w["lat"], w["lon"])
            # 15/12/2026 : à moins de 3 km, build.py (doublons_villes) fait déjà de la moins peuplée une fiche secondaire avec renvoi :
            # simple compte dans les notes (16 fausses alertes au premier passage). Entre 3 et 6 km, rien n'est fait : à regarder.
            r1, r2 = v.get("admin1"), w.get("admin1")  # 15/12/2026 : région GeoNames (robot_villes) quand elle est connue
            if r1 and r2 and r1 != r2:
                R.compter("villes jumelles de part et d'autre d'une limite de région (pas des doublons)")
            elif k < 3 or (k < 6 and r1 and r1 == r2):
                R.compter("doublons déjà renvoyés par build.py")
            elif k < 6 and (v.get("population") or 0) > 0 and (w.get("population") or 0) > 0:
                R.probleme("a_surveiller", "Doublon probable", ou, f"même nom et à {k:.1f} km de {w['slug']} ({w.get('population')} hab.) : non traité par build.py (seuil 3 km)")
        par_cle.setdefault(cle, []).append(v)
        p = P.get(v.get("pays"))
        if not p:
            R.probleme("a_corriger", "Pays inconnu", ou, f"code pays {v.get('pays')!r} absent de pays.json")
            continue
        fz = v.get("fuseau") or ""
        cont = p.get("continent")
        if fz and cont in FUSEAUX and fz not in ("Africa/Ceuta",) and not fz.startswith(FUSEAUX[cont]) and fz.split("/")[0] != max(fuseaux_pays[v["pays"]], key=fuseaux_pays[v["pays"]].get):
            R.probleme("a_corriger", "Fuseau horaire d'un autre continent", ou, f"fuseau {fz} pour un pays de {cc.CONTINENTS.get(cont, cont)}")
        h = decalage_h(fz) if fz else None
        if h is not None and v.get("lon") is not None:
            ecart = h - v["lon"] / 15
            if ecart > 12: ecart -= 24
            if ecart < -12: ecart += 24
            if abs(ecart) > 4.5:
                R.probleme("a_surveiller", "Heure locale loin de la longitude", ou, f"fuseau {fz} (UTC{h:+g}) alors que la longitude {v['lon']} donne ≈ UTC{v['lon'] / 15:+.0f}")
    for code, (dev, langue, ind) in REF.items():
        p = P.get(code)
        if not p:
            continue
        R.compter("pays comparés à la référence")
        if dev and p.get("monnaie") != dev:
            R.probleme("grave", "Monnaie du pays fausse", f"{p.get('nom')} ({code})", f"{p.get('monnaie')} au lieu de {dev}")
        if langue and langue not in (p.get("langues") or []):
            R.probleme("a_corriger", "Langue du pays", f"{p.get('nom')} ({code})", f"{p.get('langues')} ne contient pas « {langue} »")
        if ind and p.get("indicatif") != ind:
            R.probleme("a_corriger", "Indicatif téléphonique", f"{p.get('nom')} ({code})", f"{p.get('indicatif')} au lieu de {ind}")


# ------------------------------------------------------------------ fiches
def lire_fiche(slug):
    for s in SOURCES:
        b = cc.lire_url(s.format(slug), timeout=30, essais=1)
        if b:
            try:
                return json.loads(gzip.decompress(b) if b[:2] == b"\x1f\x8b" else b)
            except Exception:
                return {"__illisible__": s.format(slug)}
    return None


GRANDES = {}  # nom normalisé → (nom, lat, lon) des villes du guide de plus de 100 000 habitants (rempli par main / demo)


def grandes(V):
    for x in V:
        n_ = cc.norm(x.get("nom"))
        if (x.get("population") or 0) >= 100000 and len(n_) > 3 and n_ not in GRANDES:
            GRANDES[n_] = (x["nom"], x["lat"], x["lon"])


def cite(texte, noms):
    """La ville est-elle citée ? Tolère les graphies françaises (Nijni Novgorod / Nizhniy Novgorod, Atchkhoï / Achkhoy)."""
    mots = cc.norm(texte).split()
    for n in noms:
        nm = n.split()
        if not nm:
            continue
        if len(nm) > 1 and len(nm[0]) >= 3 and nm[0] in mots:  # « Rio » pour Rio de Janeiro
            return True
        for i in range(len(mots) - len(nm) + 1):
            if difflib.SequenceMatcher(None, " ".join(mots[i:i + len(nm)]), n).ratio() >= 0.66:
                return True
    return False


def textes(d, prefixe=""):
    if isinstance(d, str):
        yield prefixe, d
    elif isinstance(d, dict):
        for k, x in d.items():
            if k not in ("decouvertes",):
                yield from textes(x, f"{prefixe}.{k}" if prefixe else k)
    elif isinstance(d, list):
        for i, x in enumerate(d[:200]):
            yield from textes(x, f"{prefixe}[{i}]")


def controler_fiche(R, v, d, P, index_noms):
    ou = f"{v['nom']} ({v['pays']}, {v['slug']})"
    if "__illisible__" in d:
        R.probleme("grave", "Fichier de fiche illisible", ou, d["__illisible__"])
        return
    R.compter("fiches lues")
    p = P.get(v["pays"], {})
    # même valeur au même endroit
    for cle, attendu in (("slug", v["slug"]), ("cc", v["pays"]), ("fuseau", v.get("fuseau"))):
        if d.get(cle) not in (None, attendu):
            R.probleme("a_corriger", "Valeur différente de la liste des villes", ou, f"{cle} = {d.get(cle)!r} sur la fiche, {attendu!r} dans la liste")
    if isinstance(d.get("lat"), (int, float)) and cc.km(d["lat"], d["lon"], v["lat"], v["lon"]) > 2:
        R.probleme("a_corriger", "Coordonnées différentes de la liste", ou, f"fiche ({d['lat']}, {d['lon']}) / liste ({v['lat']}, {v['lon']})")
    if d.get("devise") and p.get("monnaie") and d["devise"] != p["monnaie"]:
        R.probleme("a_corriger", "Monnaie différente du pays", ou, f"fiche : {d['devise']}, pays : {p['monnaie']}")
    if d.get("langues") and p.get("langues") and not set(d["langues"]) & set(p["langues"]):
        R.probleme("a_surveiller", "Langues différentes du pays", ou, f"fiche : {d['langues']}, pays : {p['langues']}")
    if d.get("population") and v.get("population") and not (0.2 <= d["population"] / v["population"] <= 5):
        R.probleme("a_surveiller", "Population différente de la liste", ou, f"fiche : {d['population']}, liste : {v['population']}")
    if isinstance(d.get("distance_paris"), (int, float)):
        k = cc.km(v["lat"], v["lon"], *PARIS)
        if abs(d["distance_paris"] - k) > max(10, 0.05 * k):
            R.probleme("a_corriger", "Distance à Paris fausse", ou, f"affichée {d['distance_paris']} km, calculée {k:.0f} km")
    # climat
    cl = d.get("climat")
    if isinstance(cl, list) and cl:
        R.compter("climats")
        if len(cl) != 12:
            R.probleme("a_corriger", "Climat incomplet", ou, f"{len(cl)} mois au lieu de 12")
        tx = []
        for i, m in enumerate(cl):
            if not isinstance(m, dict):
                continue
            a, b = m.get("tmax"), m.get("tmin")
            if isinstance(a, (int, float)) and isinstance(b, (int, float)):
                tx.append((a, i))
                if a < b:
                    R.probleme("a_corriger", "Climat : maximum sous le minimum", ou, f"mois {i + 1} : max {a} °C < min {b} °C")
                if not (-50 <= b <= 40 and -40 <= a <= 50):
                    R.probleme("a_corriger", "Climat : température impossible", ou, f"mois {i + 1} : {b} / {a} °C")
            pl = m.get("pluie_mm")
            if isinstance(pl, (int, float)) and not (0 <= pl <= 1500):
                R.probleme("a_corriger", "Climat : pluie impossible", ou, f"mois {i + 1} : {pl} mm")
        if len(tx) == 12 and abs(v["lat"]) > 30:
            chaud = max(tx)[1] + 1
            nord = v["lat"] > 0
            if (nord and chaud in (11, 12, 1, 2, 3)) or (not nord and chaud in (5, 6, 7, 8, 9)):
                R.probleme("a_corriger", "Climat : été du mauvais côté de l'année", ou, f"mois le plus chaud : {chaud} (hémisphère {'nord' if nord else 'sud'})")
    for j in d.get("meteo_passee") or []:
        if isinstance(j, dict) and isinstance(j.get("max"), (int, float)) and not (-60 <= j["max"] <= 56):
            R.probleme("a_corriger", "Météo passée impossible", ou, f"{j.get('date')} : max {j['max']} °C")
    # lieux avec coordonnées : distance et direction recalculées
    for rub, lim in LIEUX_COORD.items():
        for l in d.get(rub) or []:
            if not isinstance(l, dict) or not isinstance(l.get("lat"), (int, float)):
                continue
            R.compter("distances de lieux")
            k = cc.km(v["lat"], v["lon"], l["lat"], l["lon"])
            nom = l.get("nom") or rub
            if isinstance(l.get("distance_km"), (int, float)) and abs(l["distance_km"] - k) > max(0.3, 0.15 * k):
                R.probleme("a_corriger", "Distance d'un lieu fausse", ou, f"{rub} « {nom} » : affiché {l['distance_km']} km, calculé {k:.1f} km")
            if k > lim:
                R.probleme("a_surveiller", "Lieu très loin de la ville", ou, f"{rub} « {nom} » à {k:.0f} km")
            if l.get("direction") and k > 0.3 and l["direction"] != secteur(cap(v["lat"], v["lon"], l["lat"], l["lon"])):
                a = cap(v["lat"], v["lon"], l["lat"], l["lon"])
                voisins = {secteur(a - 20), secteur(a + 20)}
                if l["direction"] not in voisins:
                    R.probleme("a_corriger", "Direction d'un lieu fausse", ou, f"{rub} « {nom} » : « {l['direction']} » alors qu'il est {secteur(a)}")
    for x in d.get("alentours") or []:
        if isinstance(x, dict) and isinstance(x.get("km"), (int, float)) and x["km"] > 150:
            R.probleme("a_surveiller", "Lieu des alentours très loin", ou, f"« {x.get('nom')} » à {x['km']} km")
    for x in d.get("proches") or []:
        w = index_noms.get(x.get("slug")) if isinstance(x, dict) else None
        if w and isinstance(x.get("km"), (int, float)):
            k = cc.km(v["lat"], v["lon"], w["lat"], w["lon"])
            if abs(x["km"] - k) > max(3, 0.1 * k):
                R.probleme("a_corriger", "Distance vers une ville proche fausse", ou, f"{x.get('nom')} : affiché {x['km']} km, calculé {k:.0f} km")
    for a in d.get("aeroports") or []:
        if isinstance(a, dict) and isinstance(a.get("km"), (int, float)) and a["km"] > 400:
            R.probleme("a_surveiller", "Aéroport le plus proche très loin", ou, f"{a.get('code')} {a.get('nom')} à {a['km']} km")
    # adresses françaises d'un autre département
    if v["pays"] == "FR":
        cps = []
        for rub in ("voir", "manger", "dormir", "faire", "acheter", "sante"):
            for l in d.get(rub) or []:
                m = re.search(r"\b(\d{5})\b", (l.get("adresse") or "") if isinstance(l, dict) else "")
                if m:
                    cps.append((m.group(1), rub, l.get("nom")))
        if len(cps) >= 5:
            deps = {}
            for c_, _, _ in cps:
                deps[c_[:2]] = deps.get(c_[:2], 0) + 1
            dep = max(deps, key=deps.get)
            for c_, rub, nom in cps:
                if c_[:2] != dep and deps[c_[:2]] <= 2 and not (dep in ("20", "2A", "2B")):
                    # souvent un département voisin (lieu juste hors de la ville) ou un code postal mal saisi dans OpenStreetMap
                    R.probleme("a_surveiller", "Adresse d'une autre ville (code postal d'un autre département)", ou, f"{rub} « {nom} » : code postal {c_} (la ville est dans le {dep})")
    # textes rédigés
    noms_ville = {cc.norm(v["nom"]), cc.norm(v.get("nom_local"))} | {cc.norm(a) for a in v.get("alts", [])[:30] if len(a) > 3}
    noms_ville.discard("")
    for cle in ("resume",):
        t = d.get(cle)
        if isinstance(t, str) and len(t) > 80:
            if not cite(t[:600], noms_ville):
                R.probleme("a_surveiller", "Texte qui ne cite pas la ville", ou, f"{cle} : « {t[:140]}… »")
    acc = (d.get("avis") or {}).get("accroche") if isinstance(d.get("avis"), dict) else None
    if isinstance(acc, str) and len(acc) > 60:
        nom_fr = re.split(r" \(| est | – ", d.get("resume") or "")[0][:60]  # nom français donné par l'encyclopédie
        if not cite(acc, noms_ville | ({cc.norm(nom_fr)} if nom_fr else set())):
            # 21/12/2026 : une accroche qui ne nomme pas la ville (« Ici, l'histoire se lit dans les rues… ») ou qui nomme la
            # grande ville dont elle est un quartier (Kyivskyi, quartier de Poltava) n'est pas fausse : à surveiller seulement.
            # « À corriger » quand elle nomme une ville du guide éloignée de plus de 40 km.
            mots = " " + cc.norm(acc) + " "
            # 31/12/2026 : Calgary « réserves naturelles d'Inglewood » (quartier de Calgary, homonyme d'Inglewood, Californie) :
            # un nom qui figure aussi dans les lieux ou quartiers de la fiche est un nom local, pas une autre ville.
            locaux = " ".join(" " + cc.norm(x) + " " for x in noms_fiche(d))
            loin = [nom for n_, (nom, la, lo) in GRANDES.items() if " " + n_ + " " in mots
                    and cc.km(v["lat"], v["lon"], la, lo) > 40 and " " + n_ + " " not in locaux]
            if loin:
                R.probleme("a_corriger", "Texte rédigé qui parle d'une autre ville", ou, f"l'accroche cite {loin[0]} et pas {v['nom']} : « {acc[:160]}… »")
            else:
                R.probleme("a_surveiller", "Accroche rédigée qui ne nomme pas la ville", ou, f"« {acc[:160]}… »")
    for chemin, t in textes(d):
        for nom, extrait in cc.textes_suspects(t):
            R.probleme("a_corriger", "Texte suspect dans les données", ou, f"{chemin} : {nom} — « {extrait} »")


def noms_fiche(d, prof=0):
    """Tous les noms de lieux, quartiers et sites de la fiche (champs « nom », listes de couples [nom, …])."""
    out = []
    if prof > 4:
        return out
    if isinstance(d, dict):
        for k, x in d.items():
            if k in ("nom", "quartier", "adresse") and isinstance(x, str):
                out.append(x)
            elif isinstance(x, (dict, list)):
                out += noms_fiche(x, prof + 1)
    elif isinstance(d, list):
        for x in d[:400]:
            if isinstance(x, list) and x and isinstance(x[0], str):
                out.append(x[0])
            elif isinstance(x, (dict, list)):
                out += noms_fiche(x, prof + 1)
    return out


# ------------------------------------------------------------------ démo
def demo():
    V = [{"nom": "Testville", "slug": "testville-fr", "pays": "FR", "lat": 45.0, "lon": 5.0, "population": 50000, "fuseau": "Europe/Paris", "alts": []},
         {"nom": "Testville", "slug": "testville-fr", "pays": "FR", "lat": 45.01, "lon": 5.0, "population": 0, "fuseau": "America/Lima", "alts": []},
         {"nom": "Testville", "slug": "testville-fr-2", "pays": "FR", "lat": 45.04, "lon": 5.0, "population": 900, "fuseau": "Europe/Paris", "alts": []},
         {"nom": "Sudville", "slug": "sudville-ar", "pays": "AR", "lat": -40.0, "lon": -64.0, "population": 99_000_000, "fuseau": "America/Argentina/Buenos_Aires", "alts": []}]
    P = {"FR": {"nom": "France", "continent": "EU", "monnaie": "USD", "langues": ["français"], "indicatif": "+33"},
         "AR": {"nom": "Argentine", "continent": "SA", "monnaie": "ARS", "langues": ["espagnol"], "indicatif": "+54"}}
    R = cc.Rapport("coherence", "Cohérence des données (démo)")
    GRANDES["grenoble"] = ("Grenoble", 45.19, 5.72)
    controler_liste(R, V, P)
    clim = [{"tmax": 5 + i, "tmin": 0 + i, "pluie_mm": 50} for i in range(12)]  # le plus chaud en décembre : faux au nord
    clim[3] = {"tmax": 2, "tmin": 9, "pluie_mm": 3000}
    d = {"slug": "testville-fr", "cc": "FR", "lat": 45.0, "lon": 5.0, "devise": "EUR", "langues": ["français"], "population": 50000,
         "distance_paris": 100, "climat": clim, "meteo_passee": [{"date": "2026-12-01", "max": 70}],
         "marches": [{"nom": "Marché", "lat": 45.05, "lon": 5.0, "distance_km": 0.4, "direction": "au sud"}],
         "proches": [{"nom": "Sudville", "slug": "sudville-ar", "km": 12}],
         "manger": [{"nom": f"R{i}", "adresse": "Rue 1, 38000"} for i in range(6)] + [{"nom": "Ibis de Meaux", "adresse": "Rue 2, 77100"}],
         "resume": "Lyon est une commune française située dans le département du Rhône, connue pour sa gastronomie et ses traboules.",
         "avis": {"accroche": "Grenoble, capitale des Alpes, séduit par ses montagnes, son téléphérique et ses bulles."},
         "voir": [{"nom": "Musée undefined", "type": "Musée"}]}
    controler_fiche(R, V[0], d, {"FR": {"monnaie": "EUR", "langues": ["français"]}}, {v["slug"]: v for v in V})
    R2 = cc.Rapport("coherence", "démo nom local")
    d2 = dict(d, voir=[{"nom": "Parc de Grenoble", "type": "Parc"}], avis={"accroche": "Testville et le parc de Grenoble, au bord de l'eau."})
    controler_fiche(R2, V[0], d2, {"FR": {"monnaie": "EUR", "langues": ["français"]}}, {v["slug"]: v for v in V})
    if any(p["categorie"] == "Texte rédigé qui parle d'une autre ville" for p in R2.problemes):
        print("❌ nom local (lieu de la fiche) pris pour une autre ville"); sys.exit(1)
    print("✅ nom local (lieu de la fiche) non signalé")
    attendus = ["Population nulle ou absente", "Population impossible", "Deux villes avec la même adresse de page", "Doublon probable",
                "Fuseau horaire d'un autre continent", "Monnaie du pays fausse", "Distance à Paris fausse", "Climat : maximum sous le minimum",
                "Climat : pluie impossible", "Climat : été du mauvais côté de l'année", "Météo passée impossible", "Distance d'un lieu fausse",
                "Direction d'un lieu fausse", "Distance vers une ville proche fausse", "Adresse d'une autre ville (code postal d'un autre département)",
                "Texte qui ne cite pas la ville", "Texte rédigé qui parle d'une autre ville", "Texte suspect dans les données"]
    trouves = {p["categorie"] for p in R.problemes}
    manque = [a for a in attendus if a not in trouves]
    for a in attendus:
        print(("✅ " if a in trouves else "❌ ") + a)
    if manque:
        print("Contrôles muets :", manque)
        sys.exit(1)
    print("Démo réussie : chaque contrôle trouve son erreur.")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--demo", action="store_true")
    ap.add_argument("--fiches", type=int, default=250)
    ap.add_argument("--villes", default="", help="adresses de pages à contrôler en plus (chalon-sur-saone-fr,paris-fr)")
    a = ap.parse_args()
    if a.demo:
        return demo()
    V, P = cc.villes_et_pays()
    grandes(V)
    R = cc.Rapport("coherence", "Cohérence des données")
    controler_liste(R, V, P)
    idx = {v["slug"]: v for v in V}
    ech = [idx[s] for s in a.villes.split(",") if s in idx] + cc.echantillon(a.fiches, "coherence", V=V, P=P)
    with ThreadPoolExecutor(8) as ex:
        fiches = list(ex.map(lambda v: (v, lire_fiche(v["slug"])), ech))
    absentes = []
    for v, d in fiches:
        R.villes.append(v["slug"])
        if d is None:
            absentes.append(v)
            continue
        controler_fiche(R, v, d, P, idx)
    if absentes:
        g = "grave" if len(absentes) > len(ech) * 0.2 else "a_surveiller"
        R.probleme(g, "Fichier de données introuvable", f"{len(absentes)} fiche(s) sur {len(ech)}",
                   ", ".join(x["slug"] for x in absentes[:30]) + " (aucun des espaces de données ne répond pour ces villes)")
    R.notes.append(f"Échantillon tournant : {len(ech)} fiches choisies parmi celles jamais contrôlées, réparties entre continents et tailles.")
    cc.enregistrer(R)
    cc.issue(R)


if __name__ == "__main__":
    main()
