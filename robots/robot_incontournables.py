#!/usr/bin/env python3
"""
Robot Incontournables (15/12/2026, demande de Pablo du 14/12 et du 15/12 : « à Prague, il manque le pont Charles, la place
de la Vieille-Ville, Notre-Dame de Týn ; à Kyoto, Fushimi Inari »).

Pourquoi : les lieux des fiches viennent d'OpenStreetMap, dans le cercle urbain de la ville (robot_osm.py). Les lieux très
connus y manquent parfois : un pont ou une place n'est pas un « lieu à voir » pour les filtres OSM, un sanctuaire à 6 km
du centre (Fushimi Inari-taisha) sort du cercle, une rue célèbre est découpée en dizaines de tronçons.
Ce robot demande à Wikidata (CC0, service SPARQL public, sans clé) les lieux géolocalisés autour de chaque ville qui ont
au moins SEUIL Wikipédia (langues) : c'est la notoriété mesurée, pas un choix fait à la main. Une rue ou une promenade
n'est qu'un seul élément Wikidata, quel que soit son nombre de tronçons OSM : elle est donc regroupée d'office.
Traitement automatique de toutes les villes, par lots (les plus peuplées d'abord), chaque ville relue tous les 60 jours.

Rayon : 15 km pour les villes « phare », 12 km pour les intermédiaires, 8 km pour les autres (au-delà, ce sont les
« alentours » de la fiche). Les villes, quartiers, gares, écoles, entreprises, rivières… sont écartés d'après leur classe.

Historique gardé : incontournables.json (branche donnees-base) = {"villes": {id GeoNames: {"date", "lieux": [[Q, nom, lat,
lon, nombre de Wikipédia, type, classe]]}}} ; une ville n'est jamais retirée, un lieu vu reste jusqu'au relevé suivant.
Lecture : build.py ajoute ces lieux à la rubrique « À voir » de la fiche quand OpenStreetMap ne les a pas (même identifiant
Wikidata ou même nom à moins de 300 m : le lieu OSM est gardé et reçoit la notoriété), et static/visite.js les place dans
les incontournables et les itinéraires.

  python3 robots/robot_incontournables.py --max 1500 --duree-max 60
  python3 robots/robot_incontournables.py --demo
"""
import argparse, json, re, time, urllib.parse
import commun as c

SPARQL = "https://query.wikidata.org/sparql"
# 29/12/2026 (séance 1 de la journée « Dix Mille Escales ») : 50 221 villes « autre » sur 66 332 n'avaient AUCUN lieu relevé
# (Annecy : ni le palais de l'Isle ni le pont des Amours ; Paraty, Byron Bay : rien). Un seuil de 10 Wikipédia ne convient
# qu'aux grandes villes : seuil abaissé pour les villes moyennes et petites (même liste de classes, même rayon).
SEUIL = {"phare": 12, "intermediaire": 8, "autre": 5}
# Lignes demandées à Wikidata (avant le tri des classes) : à Bangkok, 250 ne suffisaient pas (districts, stations et
# universités très connus passaient devant Wat Arun) ; 400 pour les villes phares.
LIGNES = {"phare": 400, "intermediaire": 250, "autre": 250}
RAYON = {"phare": 15, "intermediaire": 12, "autre": 8}
RELECTURE_JOURS = 60
# Sous-requête triée par notoriété (15/12/2026, 2e passage) : les 250 lieux les plus connus d'abord, PUIS leurs classes ; sans
# elle, la limite de lignes (un lieu = une ligne par classe) pouvait couper le pont Charles ou Fushimi Inari au hasard.
REQUETE = """SELECT ?i ?iLabel ?c ?sl ?cl ?clLabel WHERE {
  { SELECT ?i ?c ?sl WHERE {
      SERVICE wikibase:around { ?i wdt:P625 ?c . bd:serviceParam wikibase:center "Point(%s %s)"^^geo:wktLiteral ; wikibase:radius "%s" . }
      ?i wikibase:sitelinks ?sl . FILTER(?sl >= %d)
    } ORDER BY DESC(?sl) LIMIT %d }
  OPTIONAL { ?i wdt:P31 ?cl . }
  SERVICE wikibase:label { bd:serviceParam wikibase:language "fr,en,mul". }
}"""

# Classes écartées (libellé de la classe, en français ou en anglais) : ce ne sont pas des visites
EXCLUS = re.compile(
    r"(ville|city|town|village|commune|municipalit|arrondissement|district|borough|ward|quartier administratif|cadastral|"
    r"préfecture|prefecture|province|région|region|county|comté|état fédéré|state of|capitale|capital|agglom|metropol|"
    r"localité|locality|human settlement|établissement humain|suburb|banlieue|census|lieu habité|populated place|lieu-dit|hameau|hamlet|neighbo(u)?rhood|"
    r"chemin de fer|railway|gare|station|halte|aéroport|airport|airfield|héliport|port de|harbou?r|terminal|ligne|line\b|"
    r"université|university|école|school|lycée|college|collège|institut|institute|académie|academy|"
    r"entreprise|company|business|société|organisation|organization|club|équipe|team|ligue|league|parti|"
    r"hôpital|hospital|clinique|ambassade|embassy|consulat|consulate|ministère|ministry|tribunal|court\b|prison|"
    r"rivière|river|fleuve|stream|ruisseau|canal|cours d'eau|watercourse|baie|bay|"
    r"autoroute|motorway|highway|route nationale|route\b|road|échangeur|interchange|tunnel ferroviaire|"
    r"bataille|battle|événement|event|élection|election|massacre|attentat|séisme|earthquake|"
    r"hôtel|hotel|immeuble de bureaux|office building|gratte-ciel de bureaux|centre commercial|shopping|magasin|store|"
    r"stade|stadium|arena|salle omnisports|circuit|hippodrome|"
    r"cimetière militaire|bureau de poste|post office|caserne|barracks|base militaire|military base|centrale|power station|"
    r"bibliothèque universitaire|archive|archives|maison d'édition|journal|newspaper|chaîne|channel|radio|"
    r"paroisse|parish|diocèse|diocese|archidiocèse|archdiocese|église catholique$)", re.I)

# Type affiché sur la fiche (mêmes types que robot_lieux / static/visite.js)
TYPES = [
    (r"\bpont\b|\bponts\b|bridge", "Pont"),  # 29/12/2026 : « pontificale » n'est pas un pont
    (r"place|square|plaza|piazza", "Place"),
    (r"rue|street|avenue|boulevard|promenade|allée|pedestrian|piétonn|esplanade|quai", "Rue"),
    (r"sanctuaire|shrine|temple|église|church|cathédrale|cathedral|basilique|basilica|chapelle|chapel|mosquée|mosque|"
     r"synagogue|monastère|monastery|abbaye|abbey|couvent|convent|pagode|pagoda|lieu de culte|place of worship|jinja|"
     r"édifice religieux|religious building|stupa", "Lieu de culte"),
    (r"château|castle|palais|palace|forteresse|fortress|citadelle|citadel|fort\b|alcazar|kremlin", "Château"),
    (r"musée|museum|galerie d'art|art gallery|pinacothèque", "Musée"),
    (r"jardin|garden|parc|park|bois|forêt|forest|bambouseraie|bamboo", "Parc"),
    (r"zoo|aquarium|parc d'attractions|amusement park", "Zoo"),
    (r"belvédère|viewpoint|observation|tour d'observation|colline|hill|mont\b|montagne|mountain|sommet", "Belvédère"),
    (r"marché|market|bazar|bazaar|souk", "Marché"),
    (r"plage|beach", "Plage"),
    (r"théâtre|theatre|theater|opéra|opera|salle de concert|concert hall", "Théâtre"),
    (r"monument|statue|mémorial|memorial|tour\b|tower|horloge|clock|porte|gate|arc de triomphe|triumphal arch|"
     r"fontaine|fountain|obélisque|obelisk|mur\b|wall|ruines|ruins|site archéologique|archaeological", "Monument"),
]


# Expressions à garder malgré un mot exclu (« porte de ville », « hôtel de ville », « town square »…)
GARDES = re.compile(r"(porte de (la )?ville|hôtel de ville|mur(s)? de (la )?ville|enceinte de (la )?ville|place de (la )?ville|"
                    r"town square|city square|city gate|town gate|city hall|town hall|city wall|town wall|hôtel particulier|"
                    r"tour de (la )?ville|vieille ville|old town|centre historique|historic (city )?cent(er|re)|historic district|"
                    r"quartier historique|station thermale|jardin botanique)", re.I)


# Une classe de visite sûre l'emporte sur une classe exclue (15/12/2026) : le pont Charles est aussi un « pont routier »
# (road), une abbaye contient « bay », une cathédrale peut être « métropolitaine », un château abrite un « musée »…
SURS = re.compile(r"(\bpont\b|\bponts\b|bridge|\bwat\b|vihara|gurdwara|dagoba|cathédrale|cathedral|église|church|basilique|basilica|abbaye|abbey|monastère|monastery|temple|"
                  r"sanctuaire|shrine|mosquée|mosque|synagogue|pagode|pagoda|château|castle|palais|palace|forteresse|fortress|"
                  r"citadelle|citadel|musée|museum|jardin|garden|place publique|town square|city square|piazza|plaza|"
                  r"site archéologique|archaeological site|monument|tour d'observation|observation tower|zoo|aquarium)", re.I)


def exclu(cl):
    return bool(EXCLUS.search(GARDES.sub(" ", cl)))


# Diagnostic du 15/12/2026 depuis GitHub (Prague, Kyoto) : sans liste positive, des États historiques (Tchécoslovaquie,
# royaume de Bohême), régions (Bohême-Centrale), événements (fusillade, insurrection, championnats), métros et entreprises
# passaient. Désormais : exclus d'office ci-dessous, et il faut une classe de visite (TYPES) ou de bâtiment.
EVENEMENTS = re.compile(
    r"(état historique|historical (country|state)|ancien pays|royaume|kingdom|duché|duchy|empire|protectorat|république|republic|"
    r"état satellite|kraj|canton|bourg|oblast|métro|metro\b|subway|underground|opération|rébellion|révolte|insurrection|guerre|"
    r"\bwar\b|coup d'état|incendie|meurtre|fusillade|shooting|attaque|saison sportive|championnat|championship|tournoi|"
    r"procession|mouvement|movement|patrimoine culturel|développeur|developer|studio|maison de disques|label|"
    r"série|groupe de musique|band\b|festival|matsuri)", re.I)
VISITE = re.compile("|".join(m for m, _ in TYPES) + r"|attraction touristique|tourist attraction|bâtiment|building|édifice|"
                    r"structure|complexe|maison|house|villa|manoir|site\b|chemin|sentier|footpath|path\b|trail\b|ensemble architectural|vestige|grotte|cave|cascade|"
                    r"waterfall|lac\b|lake|île|island|volcan|volcano|gratte-ciel|skyscraper|planétarium|observatoire", re.I)


# Grand chantier du 21/12/2026 : bâtiments détruits (Bastille, palais des Tuileries : « bâtiment ou structure détruit », 438 lieux),
# entités disparues (« district de Jiangbei » à Chongqing), marques (Louis Vuitton, « maison de haute couture ») et œuvres
# exposées dans un musée (Vénus de Milo) passaient : écartés même quand une autre classe est « sûre » (château fort, palais).
DISPARUS = re.compile(r"(détruit|destroyed|démoli|demolished|disparu|defunct|former\b|ancien(ne)? (bâtiment|édifice|palais|château|église)|"
                      r"haute couture|fashion house|maison de couture|\bmarque\b|\bbrand\b|œuvre d'art|work of art|artwork|tableau|painting|"
                      r"peinture|entité territoriale)", re.I)
VERSION = 3  # 29/12/2026 : seuils abaissés (intermédiaires 8, autres 5), « pontificale » ≠ pont, wat, chemins ; toutes les villes relues d'abord.
# Avant : 21/12/2026 : DISPARUS + œuvres près d'un musée ; les villes phares et intermédiaires relevées avant sont relues d'abord


def oeuvres_au_musee(res):
    """Statue ou sculpture à moins de 150 m d'un musée plus connu qu'elle (Vénus de Milo dans le Louvre) : écartée."""
    musees = [x for x in res if x[5] == "Musée"]
    def pres(a, b):
        return abs(a[2] - b[2]) < 0.00135 and abs(a[3] - b[3]) < 0.0019
    return [x for x in res if not (re.search(r"statue|sculpture", x[6], re.I) and any(m[4] >= x[4] and pres(m, x) for m in musees))]


def garde(classes):
    """Vrai si le lieu est une visite : une classe de visite sûre, ou une classe de visite / de bâtiment sans classe exclue."""
    if not classes:
        return False
    if any(DISPARUS.search(x) for x in classes):
        return False
    if any(SURS.search(x) for x in classes):
        return True
    if any(exclu(x) or EVENEMENTS.search(x) for x in classes):
        return False
    return any(VISITE.search(x) for x in classes)


def type_de(classes):
    t = " ".join(classes).lower()
    for motif, typ in TYPES:
        if re.search(motif, t):
            return typ
    return "Site à voir"


def interroger(v, niveau):
    r = RAYON.get(niveau, 8)
    q = REQUETE % (v["lon"], v["lat"], r, SEUIL.get(niveau, 5), LIGNES.get(niveau, 250))
    brut = c.http(SPARQL + "?" + urllib.parse.urlencode({"query": q, "format": "json"}), delai=30, timeout=90)
    if brut is None:
        return None
    try:
        lignes = json.loads(brut)["results"]["bindings"]
    except (ValueError, KeyError):
        return None
    par_q = {}
    for b in lignes:
        qid = b["i"]["value"].rsplit("/", 1)[-1]
        e = par_q.setdefault(qid, {"nom": b.get("iLabel", {}).get("value", ""), "c": b["c"]["value"], "sl": int(float(b["sl"]["value"])),
                                    "classes": []})
        cl = b.get("clLabel", {}).get("value", "")
        if cl and not re.match(r"^Q\d+$", cl):
            e["classes"].append(cl)
    res = []
    for qid, e in par_q.items():
        m = re.match(r"Point\(([-\d.]+) ([-\d.]+)\)", e["c"])
        if not m or not e["nom"] or re.match(r"^Q\d+$", e["nom"]):
            continue
        if not garde(e["classes"]):
            continue  # sans classe connue, ou ville, gare, université… : pas une visite
        lon, lat = float(m.group(1)), float(m.group(2))
        res.append([qid, e["nom"], round(lat, 5), round(lon, 5), e["sl"], type_de(e["classes"]), e["classes"][0][:40]])
    res.sort(key=lambda x: -x[4])
    return oeuvres_au_musee(res)[:120]


def demo():
    return {
        "3067696": [["Q180412", "pont Charles", 50.08647, 14.41141, 70, "Pont", "pont"],
                    ["Q190098", "place de la Vieille-Ville", 50.08750, 14.42139, 45, "Place", "place"],
                    ["Q1453427", "Église Notre-Dame de Týn", 50.08750, 14.42259, 40, "Lieu de culte", "église"]],
        "1857910": [["Q1057152", "Fushimi Inari-taisha", 34.96714, 135.77267, 55, "Lieu de culte", "sanctuaire shinto"],
                    ["Q1135138", "Ginkaku-ji", 35.02700, 135.79820, 40, "Lieu de culte", "temple bouddhiste"]],
    }


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--max", type=int, default=1500, help="villes par passage")
    p.add_argument("--duree-max", type=float, default=60, help="minutes")
    p.add_argument("--demo", action="store_true")
    p.add_argument("--essai", help="slugs séparés par des virgules : interroge Wikidata et affiche, sans rien enregistrer (29/12/2026)")
    a = p.parse_args()
    if a.essai:
        par_slug = {v["slug"]: v for v in c.villes()}
        for s_ in a.essai.split(","):
            v = par_slug.get(s_.strip())
            if not v:
                print(s_, ": ville inconnue"); continue
            r = interroger(v, v.get("niveau", "autre"))
            print(f"== {s_} ({v.get('niveau')}, seuil {SEUIL.get(v.get('niveau'), 5)}) : {len(r) if r is not None else 'ÉCHEC'} lieux")
            for x in (r or [])[:25]:
                print(f"   {x[1]} · {x[4]} Wikipédia · {x[5]} · {x[6]}")
            time.sleep(1.5)
        return
    doc = c.lire("incontournables.json", {}) or {}
    vs = doc.setdefault("villes", {})
    jour = c.horodatage()[:10]
    if a.demo:
        for k, l in demo().items():
            vs[k] = {"date": jour, "lieux": l}
        faits, echecs, a_faire = len(vs), 0, []
    else:
        villes = sorted(c.villes(), key=lambda v: -(v.get("population") or 0))
        limite = time.strftime("%Y-%m-%d", time.gmtime(time.time() - RELECTURE_JOURS * 86400))
        jamais = [v for v in villes if str(v["id"]) not in vs]
        anciennes = sorted((v for v in villes if str(v["id"]) in vs and vs[str(v["id"])].get("date", "") < limite),
                           key=lambda v: vs[str(v["id"])].get("date", ""))
        # 21/12/2026 : villes phares et intermédiaires relevées avec les anciens filtres (VERSION) relues en premier
        # 29/12/2026 (VERSION 3) : toutes les villes relevées avant, phares et intermédiaires d'abord, puis les autres par population
        vieilles = [v for v in villes if str(v["id"]) in vs and (vs[str(v["id"])].get("v") or 1) < VERSION]
        vieilles.sort(key=lambda v: v.get("niveau") not in ("phare", "intermediaire"))
        a_faire = (vieilles + jamais + anciennes)[:a.max]
        t0, faits, echecs = time.time(), 0, 0
        for v in a_faire:
            if time.time() - t0 > a.duree_max * 60:
                break
            r = interroger(v, v.get("niveau", "autre"))
            if r is None:
                echecs += 1
                if echecs >= 8:
                    print("Incontournables : Wikidata ne répond plus, la suite au prochain passage.")
                    break
                time.sleep(30 * echecs)
                continue
            echecs = 0
            vs[str(v["id"])] = {"date": jour, "lieux": r, "v": VERSION}
            faits += 1
            time.sleep(1.5)  # une requête à la fois, espacées (règles d'usage de query.wikidata.org)
    doc["source"] = "Wikidata (CC0) : lieux géolocalisés les plus connus autour de chaque ville (nombre de Wikipédia)"
    doc["maj"] = c.horodatage()
    c.ecrire("incontournables.json", doc, compact=True)
    nb = sum(len(x.get("lieux") or []) for x in vs.values())
    c.journal("incontournables", "ok" if faits or not a_faire else "echec", villes=len(vs), releves=faits, lieux=nb,
              en_attente=sum(1 for v in c.villes() if str(v["id"]) not in vs) if not a.demo else 0, informations=nb * 5, mode="démo" if a.demo else "réel")
    print(f"Incontournables : {faits} villes relevées ce passage, {len(vs)} villes connues, {nb} lieux.")


if __name__ == "__main__":
    main()
