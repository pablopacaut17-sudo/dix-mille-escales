#!/usr/bin/env python3
"""
Robot Lieux (version OpenStreetMap directe) : au lieu d'interroger des serveurs partagés et saturés ville par ville,
il télécharge les fichiers OpenStreetMap complets, région par région, depuis Geofabrik (gratuit), en extrait tous
les lieux utiles et les répartit entre les villes du guide :
  - cercle urbain de chaque ville : restaurants, cafés, bars, hôtels, musées, monuments, parcs, boutiques,
    activités, gares… ;
  - cercle des alentours (50 km, 30 km pour les petites villes) : sites notables (fiche Wikidata, patrimoine mondial,
    plages, cascades, sommets, parcs nationaux, randonnées…).

Plusieurs robots se partagent les régions du monde (--part / --parts). Chaque région est retraitée au plus une fois
par semaine (usage raisonnable des serveurs de Geofabrik). Le robot s'arrête proprement à --duree-max.

Outils : osmium-tool (tri rapide en ligne de commande) et pyosmium (lecture), installés par la tâche GitHub.
Données : © contributeurs OpenStreetMap, licence ODbL ; fichiers fournis par Geofabrik GmbH.

  python3 robots/robot_osm.py --part 0 --parts 4
  python3 robots/robot_osm.py --fichier test.osm.pbf     # test sur un fichier local
"""
import argparse, gzip, json, math, os, re, shutil, subprocess, sys, time, urllib.request, zlib
from datetime import datetime, timedelta
import commun as c
import robot_lieux as L

INDEX = "https://download.geofabrik.de/index-v1-nogeom.json"
COMPOSITES = {"alps", "britain-and-ireland", "dach", "us-midwest", "us-northeast", "us-pacific", "us-south", "us-west"}
FREQUENCE_JOURS = 7
VERSION_FILTRES = 9  # 9 (29/12/2026) : en famille (table à langer, chaises hautes, coin enfants : champ « enfants ») ; 8 (15/12/2026 au soir) : rues et promenades piétonnes avec fiche Wikidata, parcs à chiens, végétarien / végan et chiens acceptés ; 7 (15/12/2026) : édifices religieux, ponts, places, tours, palais, remparts notables (itinéraires) ; 6 (01/12/2026) : bornes de recharge, coworking, Wi-Fi ; 5 (30/11/2026) : toilettes publiques et eau potable ; 4 (29/11/2026) : sport, quartiers, location de vélos, aires de jeux ; à augmenter quand on ajoute des catégories : toutes les régions sont alors retraitées
TRAVAIL = os.path.join(os.environ.get("RUNNER_TEMP", "/tmp"), "osm")
FILTRES = [
    "nwr/amenity=restaurant,cafe,bar,pub,fast_food,ice_cream,marketplace,bus_station,ferry_terminal,bicycle_rental",
    "nwr/tourism=hotel,hostel,guest_house,museum,attraction,viewpoint,gallery,zoo,aquarium,theme_park,camp_site",
    "nwr/historic=monument,castle,memorial,ruins,archaeological_site,fort,monastery,city_gate,church,cathedral,chapel,tower,palace,manor,city_wall,aqueduct,bridge",
    "nwr/amenity=place_of_worship", "nwr/man_made=bridge", "nwr/place=square",  # gardés seulement si notables (robot_lieux.NOTABLES_SEULS)
    "nwr/leisure=park,garden,nature_reserve,water_park,marina,golf_course,swimming_area,beach_resort,ice_rink,horse_riding,sports_centre,fitness_centre,swimming_pool,stadium,playground,dog_park",
    "w/highway=pedestrian",  # gardées seulement avec une fiche Wikidata (robot_lieux.NOTABLES_SEULS), 15/12/2026
    "nwr/sport=climbing", "nwr/place=suburb,neighbourhood,quarter",
    "nwr/shop=books,wine,deli,bakery,pastry,craft,art,antiques,gift,chocolate,sports,outdoor,bicycle,laundry,dry_cleaning",  # laveries et pressings : 02/01/2027
    "nwr/natural=beach,waterfall,peak,cave_entrance,bay,cliff,volcano,glacier",
    "nwr/landuse=winter_sports", "nwr/boundary=national_park,protected_area", "nwr/railway=station", "nwr/heritage=1",
    "r/route=hiking",
    "nwr/amenity=hospital,clinic,pharmacy,doctors,dentist,embassy", "nwr/office=diplomatic",
    "nwr/amenity=toilets,drinking_water,charging_station,coworking_space,luggage_locker,left_luggage,atm,bureau_de_change,bicycle_repair_station",  # stations de réparation de vélos : 02/01/2027 "nwr/office=coworking",  # consignes à bagages : 01/01/2027 ; distributeurs et bureaux de change : 01/01/2027 (19 h 15)
    "r/route=bus,trolleybus,tram,subway,light_rail,monorail,ferry,train",
]
COMMODITES = ("toilets", "drinking_water", "charging_station", "luggage_locker", "left_luggage", "atm", "bureau_de_change", "laundry", "dry_cleaning", "bicycle_repair_station")  # 01/01/2027 : bornes sans nom aussi (comme robot_lieux.py, 40 par ville au plus)  # gardées même sans nom (toilettes publiques, eau potable)
MODES = {"bus": "bus", "trolleybus": "bus", "tram": "tram", "subway": "metro", "light_rail": "tram", "monorail": "metro", "ferry": "ferry", "train": "train"}
PAYS_REPRESENTES = {"FR", "BE", "CH", "CA"}  # ambassades et consulats recherchés


def diplomatiques(points):
    """Ambassades et consulats de France, Belgique, Suisse et Canada présents dans la région."""
    res = []
    for typ, ident, lat, lon, t in points:
        if (t.get("office") == "diplomatic" or t.get("amenity") == "embassy") and t.get("country") in PAYS_REPRESENTES:
            if t.get("diplomatic") in ("liaison", "non_diplomatic"):
                continue
            rue = " ".join(x for x in (t.get("addr:street"), t.get("addr:housenumber")) if x)
            res.append({"id": f"osm:{typ}/{ident}", "pays": t["country"], "type": t.get("diplomatic", "embassy"),
                        "nom": t.get("name:fr") or t.get("name", ""), "lat": round(lat, 5), "lon": round(lon, 5),
                        "adresse": ", ".join(x for x in (rue, t.get("addr:postcode"), t.get("addr:city")) if x),
                        "telephone": t.get("phone") or t.get("contact:phone", ""), "site": t.get("website") or t.get("contact:website", ""),
                        "cible": t.get("target", "")})
    return res
NOTABLES = {"Château", "Site archéologique", "Monastère", "Fort", "Ruines", "Parc national", "Espace naturel protégé", "Réserve naturelle",
            "Cascade", "Sommet", "Grotte", "Volcan", "Glacier", "Plage", "Baie", "Falaise", "Sentier de randonnée", "Station de ski",
            "Parc d’attractions", "Parc aquatique", "Zoo", "Aquarium", "Musée", "Site à voir", "Belvédère", "Monument"}


def dist(a, b, c_, d):
    t = math.pi / 180
    x = math.sin((c_ - a) * t / 2) ** 2 + math.cos(a * t) * math.cos(c_ * t) * math.sin((d - b) * t / 2) ** 2
    return 2 * 6371 * math.asin(math.sqrt(x))


# ---------- Régions Geofabrik ----------
def regions(part, parts):
    brut = c.http(INDEX, timeout=120, essais=5, delai=20)
    if brut:
        feats = [f["properties"] for f in json.loads(brut)["features"]]
        c.ecrire("geofabrik_index.json", feats, compact=True)  # copie de secours
    else:
        feats = c.lire("geofabrik_index.json")
        if not feats:
            raise SystemExit("Index de Geofabrik injoignable et aucune copie de secours.")
        print("Index de Geofabrik injoignable : copie de secours utilisée.")
    parents = {p.get("parent") for p in feats}
    feuilles = [p for p in feats if p["id"] not in parents and p["id"] not in COMPOSITES and p.get("urls", {}).get("pbf")]
    # Répartition stable entre robots (même région → même robot, d'une nuit à l'autre)
    return [p for p in sorted(feuilles, key=lambda p: p["id"]) if zlib.crc32(p["id"].encode()) % parts == part]


def candidats(url):
    """Adresses possibles d'un même fichier : Geofabrik (actuelle, datées des jours précédents, ancienne), puis OpenStreetMap France."""
    from datetime import date, timedelta
    out = [url]
    if url.endswith("-latest.osm.pbf"):
        base = url[:-len("-latest.osm.pbf")]
        for j in (1, 2, 3):
            out.append(base + "-" + (date.today() - timedelta(days=j)).strftime("%y%m%d") + ".osm.pbf")
    chemin = url.split("download.geofabrik.de/", 1)[-1]
    morceaux = chemin.split("/")
    if len(morceaux) >= 3 and morceaux[-1] == morceaux[-2] + "-latest.osm.pbf":
        ancien = "/".join(morceaux[:-2] + [morceaux[-1]])  # ancien rangement : dossier/pays-latest.osm.pbf
        out.append("https://download.geofabrik.de/" + ancien)
        out.append("https://download.openstreetmap.fr/extracts/" + ancien)
    else:
        out.append("https://download.openstreetmap.fr/extracts/" + chemin)
    return out


def telecharger(url, chemin):
    """Télécharge le fichier d'une région en essayant plusieurs adresses (curl suit les redirections, en IPv4)."""
    dernier = ""
    for u in candidats(url):
        r = subprocess.run(["curl", "-4", "-sS", "-L", "--fail", "--retry", "2", "--retry-delay", "10", "-m", "1500",
                            "-A", c.USER_AGENT, "-o", chemin, u], capture_output=True, text=True)
        if r.returncode == 0 and os.path.exists(chemin) and os.path.getsize(chemin) > 1000:
            if u != url:
                print(f"   fichier obtenu à une adresse de secours : {u}")
            return
        dernier = (r.stderr or "").strip()[:160]
    raise RuntimeError("fichier introuvable à toutes les adresses (" + dernier + ")")


def trier(source, cible):
    """Premier tri avec osmium-tool (très rapide) ; si l'outil manque, on lit directement le fichier complet."""
    if shutil.which("osmium"):
        r = subprocess.run(["osmium", "tags-filter", "--overwrite", "-o", cible, source, *FILTRES], capture_output=True, text=True)
        if r.returncode == 0:
            return cible
        print("   tri osmium impossible :", r.stderr[:200])
    return source


# ---------- Lecture des lieux d'un fichier ----------
def lire_lieux(fichier):
    import osmium

    cles = set(L.CLES)
    membres, relations = set(), []

    class Relations(osmium.SimpleHandler):
        def relation(self, r):
            t = {k.k: k.v for k in r.tags}
            if t.get("type") == "route" and t.get("route") in MODES:  # ligne de transport en commun
                ws = [m.ref for m in r.members if m.type == "w"][::10][:12]  # quelques tronçons suffisent pour la situer
                membres.update(ws)
                relations.append((r.id, t, ws))
                return
            if "name" in t and (any(k in t for k in cles) or t.get("heritage") == "1"):
                ws = [m.ref for m in r.members if m.type == "w"][:50]
                membres.update(ws)
                relations.append((r.id, t, ws))

    Relations().apply_file(fichier)
    centres_ways, points = {}, []

    class Elements(osmium.SimpleHandler):
        def node(self, n):
            if len(n.tags) and ("name" in n.tags or n.tags.get("amenity") in COMMODITES):
                t = {k.k: k.v for k in n.tags}
                points.append(("node", n.id, n.location.lat, n.location.lon, t))

        def way(self, w):
            utile = "name" in w.tags or w.tags.get("amenity") in COMMODITES
            if utile and w.tags.get("highway") == "pedestrian" and "wikidata" not in w.tags and len(w.tags) <= 6:
                utile = False  # rues piétonnes ordinaires : seules les célèbres (fiche Wikidata) sont gardées (15/12/2026)
            if not utile and w.id not in membres:
                return
            try:
                lats = [x.lat for x in w.nodes if x.location.valid()]
                lons = [x.lon for x in w.nodes if x.location.valid()]
            except osmium.InvalidLocationError:
                return
            if not lats:
                return
            centre = (sum(lats) / len(lats), sum(lons) / len(lons))
            if w.id in membres:
                centres_ways[w.id] = centre
            if utile:
                t = {k.k: k.v for k in w.tags}
                points.append(("way", w.id, centre[0], centre[1], t))

    Elements().apply_file(fichier, locations=True, idx="flex_mem")
    for rid, t, ws in relations:
        cs = [centres_ways[w] for w in ws if w in centres_ways]
        if cs:
            points.append(("relation", rid, sum(x[0] for x in cs) / len(cs), sum(x[1] for x in cs) / len(cs), t))
    return points


# ---------- Répartition entre les villes ----------
class Grille:
    def __init__(self, villes):
        self.cases = {}
        for v in villes:
            self.cases.setdefault((int(math.floor(v["lat"] / 0.5)), int(math.floor(v["lon"] / 0.5))), []).append(v)

    def proches(self, lat, lon, km):
        n = int(km / 50) + 1
        gi, gj = int(math.floor(lat / 0.5)), int(math.floor(lon / 0.5))
        for di in range(-n, n + 1):
            for dj in range(-n - 1, n + 2):
                for v in self.cases.get((gi + di, gj + dj), []):
                    yield v


NUIT = re.compile(r"night|nuit|nacht|notte|nocturn|\bnatt(?:åg|tåg|tog)|nočn|nocn|nocny|sleeper|couchette|\bEN\s?\d|euronight|nightjet|schlaf|liegewagen|ночн", re.I)


def train_de_nuit(t):
    """Trains de nuit (01/01/2027, Regard du voyageur « Voyager en train de nuit ») : route=train avec service=night,
    ou nom / marque de train de nuit (Nightjet, EuroNight, Intercités de nuit, Caledonian Sleeper…)."""
    if t.get("route") != "train":
        return None
    txt = " ".join(t.get(k, "") for k in ("name", "brand", "service", "ref"))
    if t.get("service") != "night" and not NUIT.search(txt):
        return None
    x = {k: t[k][:80] for k in ("name", "ref", "from", "to", "operator", "brand") if t.get(k)}
    return x if (x.get("from") and x.get("to")) or x.get("name") else None


def transports(points, grille, accu_t):
    """Lignes de transport en commun : comptées pour chaque ville dont le cercle urbain contient le centre de la ligne."""
    for typ, ident, lat, lon, t in points:
        if typ != "relation" or t.get("route") not in MODES:
            continue
        tn = train_de_nuit(t)
        if tn:
            accu_t.setdefault("_nuit", {})[str(ident)] = tn
        for v in grille.proches(lat, lon, 15):
            if dist(v["lat"], v["lon"], lat, lon) <= max(v["_r"], 5):
                x = accu_t.setdefault(v["id"], {"lignes": {}, "reseaux": {}})
                m = MODES[t["route"]]
                ref = t.get("ref") or t.get("name", "")
                x["lignes"].setdefault(m, set()).add(ref)
                res_ = t.get("network") or t.get("operator")
                if res_:
                    x["reseaux"][res_] = x["reseaux"].get(res_, 0) + 1


def repartir(points, grille, date, accu):
    """Chaque lieu va à la ville la plus proche dont il est dans le cercle urbain ; les lieux notables vont aussi
    dans les « alentours » des villes situées à moins de 50 km (30 km pour les petites)."""
    for typ, ident, lat, lon, t in points:
        if typ == "relation" and t.get("route") in MODES:
            continue
        el = {"type": typ, "id": ident, "lat": lat, "lon": lon, "tags": t}
        dedans = set()
        for v in grille.proches(lat, lon, 15):  # toutes les villes (et quartiers) dont le lieu est dans le cercle urbain
            if dist(v["lat"], v["lon"], lat, lon) <= v["_r"]:
                f = L.normaliser(el, date, v)
                if f:
                    accu.setdefault(v["id"], {})[f["id"]] = f
                    dedans.add(v["id"])
        notable = t.get("wikidata") or t.get("heritage") == "1" or t.get("route") == "hiking" or \
            t.get("natural") in ("beach", "waterfall", "peak", "volcano", "glacier") or t.get("landuse") == "winter_sports"
        if not notable:
            continue
        for v in grille.proches(lat, lon, 50):
            if v["id"] in dedans:
                continue
            d = dist(v["lat"], v["lon"], lat, lon)
            if v["_r"] < d <= v["_ra"]:
                f = L.normaliser(el, date, v, alentours=True)
                if f and f["type"] in NOTABLES:
                    accu.setdefault(v["id"], {})[f["id"]] = f


MAX_AUTRES = 400
niveaux, rayons = {}, {}
# Journal des lieux (07/12/2026, PRIORITÉ N°1 de Pablo, point 5 : « archives pour tout ») : à chaque rafraîchissement
# d'une région, ce qui a changé (nouveau lieu, nom, horaires, adresse…) est gardé avec sa date au lieu d'être écrasé.
# Rangement : lieux/journal-<part>/AAAA-MM.json.gz = {id ville: [[date, quoi, lieu, champ, avant, après], …]}
JOURNAL_CHAMPS = ("nom", "horaires", "adresse", "type", "payant", "site", "telephone", "fauteuil")
JOURNAL_MAX = 30  # changements gardés par ville et par passage (les plus utiles d'abord : nouveaux lieux, horaires)
journal_lieux = {}


def journaliser(vid, anc_lieux, nouveaux, date):
    if not anc_lieux:
        return  # premier passage de la ville : rien à comparer
    a = {f["id"]: f for f in anc_lieux}
    ch = []
    for i, f in nouveaux.items():
        if f.get("rubrique") in ("alentours", "pratique") or not f.get("nom"):
            continue
        if i not in a:
            ch.append([date[:10], "nouveau", f["nom"], f.get("type", ""), None, None])
            continue
        for k in JOURNAL_CHAMPS:
            if a[i].get(k) != f.get(k) and (a[i].get(k) or f.get(k)):
                ch.append([date[:10], "modifié", f["nom"], k, a[i].get(k), f.get(k)])
    if ch:
        ordre = {"nouveau": 0, "horaires": 1, "nom": 2, "adresse": 3}
        ch.sort(key=lambda x: ordre.get(x[1] if x[1] == "nouveau" else x[3], 9))
        journal_lieux.setdefault(str(vid), []).extend(ch[:JOURNAL_MAX])


# Fermetures (08/12/2026, suite du point 5) : un lieu que la lecture d'OpenStreetMap ne voit plus depuis
# DISPARU_JOURS (fermé, démoli ou retiré par les contributeurs) est retiré de la fiche, mais gardé dans le journal :
# [date, "disparu", nom, catégorie, « vu pour la dernière fois » (AAAA-MM-JJ), None]. Délai large, car une ville à
# cheval sur deux régions Geofabrik reçoit ses lieux en deux passages ; garde-fou : si plus de 30 % des lieux d'une
# ville disparaissaient d'un coup (lecture incomplète ?), rien n'est retiré.
DISPARU_JOURS = 45


def disparus(vid, fusion, nouveaux, date):
    if not nouveaux:
        return []
    seuil = (datetime.fromisoformat(date[:10]) - timedelta(days=DISPARU_JOURS)).date().isoformat()
    urb = [f for f in fusion.values() if f.get("rubrique") not in ("alentours", "pratique")]
    l = [f for i, f in fusion.items() if i not in nouveaux and f.get("rubrique") not in ("alentours", "pratique")
         and str(f.get("verifie_le") or date)[:10] < seuil]
    if not l or len(l) > 0.3 * max(1, len(urb)):
        return []
    if any(f.get("nom") for f in l):
        journal_lieux.setdefault(str(vid), []).extend(
            [[date[:10], "disparu", f["nom"], f.get("type", ""), str(f.get("verifie_le"))[:10], None] for f in l if f.get("nom")][:JOURNAL_MAX])
    return [f["id"] for f in l]


def enregistrer_journal(part):
    if not journal_lieux:
        return 0
    mois = c.horodatage()[:7]
    nom = f"lieux/journal-{part}/{mois}.json.gz"
    doc = c.lire_gz_brut(nom) or {"source": "OpenStreetMap (ODbL), changements relevés par le guide", "villes": {}}
    n = 0
    for vid, l in journal_lieux.items():
        anc = doc["villes"].setdefault(vid, [])
        for x in l:
            if x not in anc:
                anc.append(x); n += 1
    c.ecrire_gz(nom, doc)
    journal_lieux.clear()
    return n


def ecrire(accu, part, date):
    for vid, lieux in accu.items():
        anc = c.lire_gz_brut(f"lieux/osm-{part}/{vid}.json.gz") or {}
        try:
            journaliser(vid, anc.get("lieux") or [], lieux, date)
        except Exception as e:  # le journal ne doit jamais empêcher d'enregistrer les lieux
            print(f"    journal des lieux : {e}")
        fusion = {f["id"]: f for f in anc.get("lieux", [])}
        try:
            for i in disparus(vid, fusion, lieux, date):
                fusion.pop(i, None)
        except Exception as e:  # jamais bloquant
            print(f"    lieux disparus : {e}")
        fusion.update(lieux)
        liste = list(fusion.values())
        autour = sorted([f for f in liste if f["rubrique"] == "alentours"], key=lambda f: f.get("distance_km", 99))[:300]
        urbains = [f for f in liste if f["rubrique"] not in ("alentours", "pratique")]
        pratique = []
        for t_, n_ in (("Toilettes publiques", 60), ("Eau potable", 60), ("Borne de recharge", 40), ("Espace de coworking", 40), ("Consigne à bagages", 20), ("Distributeur de billets", 20), ("Bureau de change", 10), ("Laverie", 15), ("Pressing", 8), ("Réparation de vélos", 15)):  # les plus proches du centre suffisent (poids des données)
            pratique += sorted([f for f in liste if f["rubrique"] == "pratique" and f["type"] == t_], key=lambda f: f.get("distance_km", 99))[:n_]
        if niveaux.get(vid) == "autre" and len(urbains) > MAX_AUTRES:  # petites villes et quartiers : les plus complets
            urbains = sorted(urbains, key=lambda f: -f["infos"])[:MAX_AUTRES]
        liste = urbains + pratique + autour
        c.ecrire_gz(f"lieux/osm-{part}/{vid}.json.gz", {"ville": vid, "date": date, "source": "OpenStreetMap (Geofabrik)",
                                                         "rayon_km": rayons.get(vid, (3, 30))[0], "rayon_alentours_km": rayons.get(vid, (3, 30))[1],
                                                         "lieux": liste})


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--part", type=int, default=0)
    p.add_argument("--parts", type=int, default=1)
    p.add_argument("--duree-max", type=float, default=320)
    p.add_argument("--fichier", help="tester sur un fichier .osm.pbf local")
    p.add_argument("--region", help="traiter une seule région Geofabrik (ex. portugal), pour un test")
    a = p.parse_args()
    debut, t0 = time.monotonic(), c.maintenant()
    villes = c.villes()
    for v in villes:
        v["_r"], v["_ra"] = L.rayon_km(v), L.rayon_alentours_km(v)
        niveaux[v["id"]] = v["niveau"]
        rayons[v["id"]] = (round(v["_r"], 1), v["_ra"])
    grille = Grille(villes)
    suivi_f = f"lieux/_osm_suivi_{a.part}.json"
    suivi = c.lire(suivi_f, {}) or {}
    if suivi.get("_version") != VERSION_FILTRES:  # nouvelles catégories (ex. santé) : tout retraiter
        suivi = {"_version": VERSION_FILTRES}
    os.makedirs(TRAVAIL, exist_ok=True)
    if a.fichier:
        a_faire = [{"id": "test", "name": "fichier de test", "urls": {"pbf": None}}]
    elif a.region:
        a_faire = [r for r in regions(0, 1) if r["id"] == a.region]
    else:
        a_faire = []
        for r in regions(a.part, a.parts):
            d = suivi.get(r["id"]) if r["id"] != "_version" else None
            if not d or (t0 - datetime.fromisoformat(d)).days >= FREQUENCE_JOURS:
                a_faire.append(r)
        a_faire.sort(key=lambda r: str(suivi.get(r["id"], "")))  # jamais faites d'abord, puis les plus anciennes
    print(f"{len(a_faire)} région(s) à traiter.")
    diplo = {x["id"]: x for x in (c.lire(f"diplomatie/osm-{a.part}.json", []) or [])}
    accu_t = {}
    faites = ech = nb_lieux = nb_changements = 0
    villes_touchees = set()
    for r in a_faire:
        if time.monotonic() - debut > a.duree_max * 60:
            print("Durée maximale atteinte : les autres régions passeront la nuit prochaine.")
            break
        date = c.horodatage()
        source = a.fichier or os.path.join(TRAVAIL, "region.osm.pbf")
        try:
            t1 = time.monotonic()
            if not a.fichier:
                telecharger(r["urls"]["pbf"], source)
            fichier = trier(source, os.path.join(TRAVAIL, "tri.osm.pbf"))
            points = lire_lieux(fichier)
            for x in diplomatiques(points):
                diplo[x["id"]] = x
            accu = {}
            repartir(points, grille, date, accu)
            transports(points, grille, accu_t)
            for v in villes:
                if v["id"] in accu:
                    villes_touchees.add(v["id"])
            ecrire(accu, a.part, date)
            nb_lieux += sum(len(x) for x in accu.values())
            suivi[r["id"]] = t0.isoformat()
            faites += 1
            print(f"{r['name']} : {len(points)} lieux lus, {len(accu)} villes servies, {round(time.monotonic() - t1)} s")
        except Exception as e:
            ech += 1
            print(f"{r.get('name', r['id'])} : échec ({e})")
        finally:
            for f in ("region.osm.pbf", "tri.osm.pbf"):
                if not a.fichier and os.path.exists(os.path.join(TRAVAIL, f)):
                    os.remove(os.path.join(TRAVAIL, f))
        c.ecrire(suivi_f, suivi, compact=True)
        nb_changements += enregistrer_journal(a.part)
        c.ecrire(f"diplomatie/osm-{a.part}.json", list(diplo.values()), compact=True)
        if accu_t:
            anc_t = c.lire(f"transports/osm-{a.part}.json", {}) or {}
            for ident, x in accu_t.pop("_nuit", {}).items():
                anc_t["nuit:" + ident] = x  # trains de nuit : une clé par ligne (archivée comme les autres par l'archiveur)
            for vid, x in accu_t.items():
                anc_t[str(vid)] = {"lignes": {m: len(s_) for m, s_ in x["lignes"].items()},
                                   "reseaux": [n for n, _ in sorted(x["reseaux"].items(), key=lambda y: -y[1])[:5]]}
            c.ecrire(f"transports/osm-{a.part}.json", anc_t, compact=True)
    c.journal(f"lieux_{a.part}", "ok" if ech == 0 else "partiel", regions_traitees=faites, echecs=ech,
              villes_servies=len(villes_touchees), lieux=nb_lieux, changements_archives=nb_changements, regions_restantes=max(0, len(a_faire) - faites - ech),
              mode="test" if a.fichier else "réel")
    print(f"Terminé : {faites} régions, {ech} échecs, {len(villes_touchees)} villes servies, {nb_lieux} lieux.")


if __name__ == "__main__":
    main()
