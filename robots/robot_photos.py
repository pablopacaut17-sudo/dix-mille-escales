#!/usr/bin/env python3
"""
Robot Photos : une galerie de photos pour chaque ville (en plus de la grande photo de la fiche).

Source : Wikimedia Commons (licences libres). Pour chaque ville, le robot lit la « catégorie Commons »
indiquée dans Wikidata (propriété P373), puis choisit les meilleures photos de cette catégorie
(photos JPEG de bonne taille, sans cartes, logos, blasons ni plans). Seuls les liens vers les images
sont enregistrés (les photos restent hébergées par Wikimedia) : le site ne grossit presque pas.

Rythme : villes phares tous les 60 jours, intermédiaires tous les 120 jours, autres tous les 240 jours.

Petites villes (08/12/2026) : quand la catégorie Commons ne donne aucune photo (ou n'existe pas), le robot cherche les
photos géolocalisées prises à moins de 10 km du centre (recherche géographique de Commons). Elles sont gardées avec leur
distance (« km ») et la fiche les présente comme « aux alentours », jamais comme des photos de la ville elle-même.
Les ≈ 35 000 villes déjà vues sans photo sont relues une fois, par lots (--max-proches), suivi dans photos/_proches.json.

  python3 robots/robot_photos.py --max-villes 4000 --duree-max 150
  python3 robots/robot_photos.py --demo
"""
import argparse, json, math, os, re, time, urllib.parse
from datetime import datetime
import commun as c

SPARQL = "https://query.wikidata.org/sparql"
COMMONS = "https://commons.wikimedia.org/w/api.php"
FREQUENCE = {"phare": 60, "intermediaire": 120, "autre": 240}
NOMBRE = {"phare": 16, "intermediaire": 10, "autre": 6}
EXCLUS = re.compile(r"(map|karte|carte|plan|logo|coat|wappen|blason|escudo|flag|drapeau|bandera|seal|sceau|locator|"
                    r"diagram|chart|graph|icon|signature|stamp|timbre|svg|panorama_ch|satellite|sentinel|landsat)", re.I)
# Photos géolocalisées qui ne montrent pas le lieu (sonde sur GitHub, 08/12/2026 : vues de la Terre depuis l'ISS,
# plats, objets, animaux, microscopie…) : écartées d'après le titre, la légende et les catégories Commons.
EXCLUS_PROCHES = re.compile(r"(\bISS\b|expedition \d|view of earth|from space|astronaut|nasa|satellite|"
                            r"\bfood|\bdish|cuisine|recipe|served|\bmeal|breakfast|fries|\begg|dessert|\bcake|\bdrink|beer|wine bottle|"
                            r"\bcats?\b|\bdogs?\b|kitten|puppy|\bgato|\bchien|\bkatze|\bhund\b|insect|butterfl|spider|beetle|\bbird|"
                            r"\bmoth|\bfung|mushroom|bacteri|microscop|macro photo|\bflower\b|\bfleur\b|close-up|closeup|"
                            r"\bssd\b|computer|laptop|smartphone|screenshot|hardware|electronic|product|\bcar\b|automobile|"
                            r"portrait|selfie|people of|\bperson\b|wedding|\bbaby\b|camera trap|"
                            r"red light camera|traffic camera|document|\bbook\b|manuscript|aircraft|airliner|locomotive|"
                            r"eclipse|\bmoon\b|mating|\bwings?\b|larva|caterpillar|lepidoptera|odonata|dragonfl|species|"
                            r"[™®]|\([A-Z][a-z]+,? \d{4}\))", re.I)
RAYON_M = 10000          # rayon de la recherche « aux alentours » (maximum de l'API Commons)
NOMBRE_PROCHES = 6
DEBUT = time.monotonic()


def sparql(requete):
    brut = c.http(SPARQL, donnees=urllib.parse.urlencode({"query": requete, "format": "json"}).encode(), delai=20)
    return json.loads(brut)["results"]["bindings"] if brut else None


def api(**params):
    params.update(format="json", formatversion=2)
    brut = c.http(COMMONS + "?" + urllib.parse.urlencode(params), delai=15)
    return json.loads(brut) if brut else None


def categories(qids):
    """Catégorie Commons (P373) de chaque élément Wikidata, par lots de 200."""
    out = {}
    qids = [q for q in dict.fromkeys(qids) if q]
    for i in range(0, len(qids), 200):
        rep = sparql("SELECT ?v ?cat WHERE { VALUES ?v { %s } ?v wdt:P373 ?cat . }" % " ".join("wd:" + q for q in qids[i:i + 200]))
        for r in rep or []:
            out.setdefault(r["v"]["value"].rsplit("/", 1)[-1], r["cat"]["value"])
        time.sleep(1)
    return out


def texte(html_):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", html_ or "")).strip()


def photos_categorie(cat, n):
    rep = api(action="query", generator="categorymembers", gcmtitle="Category:" + cat, gcmtype="file", gcmlimit=60,
              prop="imageinfo", iiprop="url|size|mime|extmetadata", iiurlwidth=800,
              iiextmetadatafilter="Artist|LicenseShortName|ImageDescription")
    choix = []
    for p in (rep or {}).get("query", {}).get("pages", []):
        ii = (p.get("imageinfo") or [{}])[0]
        titre = p.get("title", "")[5:]
        if ii.get("mime") != "image/jpeg" or EXCLUS.search(titre) or ii.get("width", 0) < 1200 or ii.get("height", 0) < 700:
            continue
        meta = ii.get("extmetadata", {})
        legende = texte(meta.get("ImageDescription", {}).get("value", ""))[:140]
        choix.append({"u": ii.get("thumburl") or ii.get("url"), "page": ii.get("descriptionurl", ""),
                      "a": texte(meta.get("Artist", {}).get("value", ""))[:80] or "Wikimedia Commons",
                      "l": meta.get("LicenseShortName", {}).get("value", ""),
                      "t": legende or re.sub(r"\.[a-z]+$", "", titre, flags=re.I).replace("_", " ")[:140],
                      "_s": ii.get("width", 0) * ii.get("height", 0)})
    choix.sort(key=lambda x: -x["_s"])  # les plus grandes images d'abord (souvent les meilleures)
    for x in choix:
        x.pop("_s")
    return choix[:n]


def km(lat1, lon1, lat2, lon2):
    r = math.radians
    a = math.sin(r(lat2 - lat1) / 2) ** 2 + math.cos(r(lat1)) * math.cos(r(lat2)) * math.sin(r(lon2 - lon1) / 2) ** 2
    return 6371 * 2 * math.asin(math.sqrt(min(1, a)))


def photos_proches(v, n=NOMBRE_PROCHES):
    """Photos géolocalisées de Commons à moins de RAYON_M du centre de la ville, les plus proches d'abord, avec leur distance."""
    rep = api(action="query", generator="geosearch", ggscoord=f"{v['lat']}|{v['lon']}", ggsradius=RAYON_M, ggsnamespace=6,
              ggslimit=50, prop="imageinfo|coordinates|categories", iiprop="url|size|mime|extmetadata", iiurlwidth=800,
              iiextmetadatafilter="Artist|LicenseShortName|ImageDescription", clshow="!hidden", cllimit="max")
    choix = []
    for p in (rep or {}).get("query", {}).get("pages", []):
        ii = (p.get("imageinfo") or [{}])[0]
        co = (p.get("coordinates") or [{}])[0]
        titre = p.get("title", "")[5:]
        if (ii.get("mime") != "image/jpeg" or EXCLUS.search(titre) or ii.get("width", 0) < 1000 or ii.get("height", 0) < 600
                or "lat" not in co):
            continue
        meta = ii.get("extmetadata", {})
        licence = meta.get("LicenseShortName", {}).get("value", "")
        if not licence:  # licence inconnue : on ne montre pas
            continue
        cats_ = " ".join(x.get("title", "") for x in p.get("categories") or [])
        desc_ = texte(meta.get("ImageDescription", {}).get("value", ""))
        if EXCLUS_PROCHES.search(titre) or EXCLUS_PROCHES.search(desc_[:300]) or EXCLUS_PROCHES.search(cats_):
            continue
        d = km(v["lat"], v["lon"], co["lat"], co["lon"])
        if d > RAYON_M / 1000 + 0.5:
            continue
        legende = texte(meta.get("ImageDescription", {}).get("value", ""))[:140]
        choix.append({"u": ii.get("thumburl") or ii.get("url"), "page": ii.get("descriptionurl", ""),
                      "a": texte(meta.get("Artist", {}).get("value", ""))[:80] or "Wikimedia Commons", "l": licence,
                      "t": legende or re.sub(r"\.[a-z]+$", "", titre, flags=re.I).replace("_", " ")[:140],
                      "km": round(d, 1)})
    choix.sort(key=lambda x: x["km"])
    # pas deux photos du même endroit (même légende) : plus de variété
    vus, out = set(), []
    for x in choix:
        cle = x["t"][:40].lower()
        if cle in vus:
            continue
        vus.add(cle)
        out.append(x)
    return out[:n]


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--max-villes", type=int, default=4000)
    p.add_argument("--duree-max", type=int, default=150, help="minutes")
    p.add_argument("--max-proches", type=int, default=4000, help="villes déjà vues sans photo relues une fois (recherche aux alentours)")
    p.add_argument("--demo", action="store_true")
    a = p.parse_args()
    V = c.villes()
    suivi = c.lire("photos/_suivi.json", {})
    t = c.maintenant()
    if a.demo:
        lot = [v for v in V if v["slug"] in ("lisbonne-pt", "porto-pt")]
    else:
        dues = []
        for v in V:
            d = suivi.get(str(v["id"]))
            retard = (t - datetime.fromisoformat(d)).days - FREQUENCE[v["niveau"]] if d else 10**6
            if retard >= 0:
                dues.append(({"phare": 0, "intermediaire": 1, "autre": 2}[v["niveau"]], -retard, -v["population"], v))
        dues.sort(key=lambda x: x[:3])
        lot = [x[3] for x in dues[:a.max_villes]]
    proches_vus = set(c.lire("photos/_proches.json", []) or [])
    rattrapage = []
    if not a.demo:
        deja = {v["id"] for v in lot}
        for v in sorted(V, key=lambda v: -v["population"]):
            if len(rattrapage) >= a.max_proches:
                break
            if (v["id"] not in deja and str(v["id"]) in suivi and str(v["id"]) not in proches_vus and v.get("lat") is not None
                    and not os.path.exists(os.path.join(c.DATA, f"photos/{v['id']}.json"))):
                rattrapage.append(v)
        lot += rattrapage
    else:
        lot.append({"id": -1, "slug": "petite-ville-demo", "nom": "Petite ville (démo)", "niveau": "autre", "population": 800,
                    "lat": 46.78, "lon": 4.85})
    en_rattrapage = {v["id"] for v in rattrapage}
    table = c.lire("encyclo/_qid.json", {}) or {}
    cats = {} if a.demo else categories([table.get(str(v["id"]), "") for v in lot if v["id"] not in en_rattrapage])
    ok = sans = ech = total = alentours = 0
    for v in lot:
        if time.monotonic() - DEBUT > a.duree_max * 60:
            print("Durée maximale atteinte : la suite passera la nuit prochaine.")
            break
        try:
            if a.demo:
                ph = [{"u": "https://upload.wikimedia.org/exemple.jpg", "page": "https://commons.wikimedia.org/wiki/File:Exemple.jpg",
                       "a": "Auteur d’exemple", "l": "CC BY-SA 4.0", "t": f"Vue de {v['nom']}"}] * 3
                if v["id"] == -1:
                    ph = [dict(ph[0], t="Église du village voisin", km=3.4), dict(ph[0], t="Vallée", km=7.9)]
            else:
                cat = None if v["id"] in en_rattrapage else cats.get(table.get(str(v["id"]), ""))
                ph = photos_categorie(cat, NOMBRE[v["niveau"]]) if cat else []
                if not ph and v.get("lat") is not None:
                    ph = photos_proches(v)
                    proches_vus.add(str(v["id"]))
        except Exception as err:  # une catégorie atypique ne doit pas arrêter le robot
            print(f"    {v['nom']} : {err}")
            ech += 1
            continue
        if v["id"] == -1:
            print("    démo aux alentours :", ph)
            continue
        suivi[str(v["id"])] = t.isoformat()
        if ph:
            if any("km" in x for x in ph):
                alentours += 1
            c.ecrire(f"photos/{v['id']}.json", {"date": c.horodatage(), "photos": ph}, compact=True)
            ok += 1
            total += len(ph)
        else:
            sans += 1
        if (ok + sans) % 200 == 0:
            c.ecrire("photos/_suivi.json", suivi, compact=True)
            c.ecrire("photos/_proches.json", sorted(proches_vus), compact=True)
        if not a.demo:
            time.sleep(0.4)
    c.ecrire("photos/_suivi.json", suivi, compact=True)
    if not a.demo:
        c.ecrire("photos/_proches.json", sorted(proches_vus), compact=True)
    c.journal("photos", "ok" if ech == 0 else "partiel", villes_avec_photos=ok, photos=total, sans_photo=sans, echecs=ech,
              villes_photos_alentours=alentours, villes_relues_alentours=len(proches_vus), rattrapage_alentours=len(rattrapage),
              villes_suivies=len(suivi), mode="démo" if a.demo else "réel")
    print(f"Photos : {ok} villes illustrées ({total} photos, dont {alentours} par des photos des alentours), {sans} sans photo, {ech} échecs.")


if __name__ == "__main__":
    main()
