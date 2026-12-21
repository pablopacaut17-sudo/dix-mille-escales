#!/usr/bin/env python3
"""
Robot Eaux de baignade (21/12/2026, chantier ouvert le 28/11/2026, demande de Pablo « fais tout ce qui reste ») : classement
officiel de la qualité de l'eau de chaque site de baignade de France (métropole et outre-mer), calculé sur 4 saisons selon la
directive européenne 2006/7/CE : excellente, bonne, suffisante, insuffisante.

Source : « Qualité des sites de baignade QSB » sur data.gouv.fr (fichier national, coordonnées et classement, données du
ministère de la Santé), Licence Ouverte 2.0. Les serveurs de l'Agence européenne pour l'environnement refusent les machines
de GitHub (sondes des 30/11 et 01/12/2026) : l'Europe hors France reste à faire.

Sortie : baignade.json (branche donnees-base) {"sites": [[nom, lat, lon, qualite, commune, type d'eau]], "source", "licence",
"maj", "fichier_date"} ; fichier relu une fois par semaine. Lu par build.py (fiches françaises : sites à moins de 10 km) et par
la boîte à questions (« qualité de l'eau de baignade à X »). Archivé par robot_archiveur.py (thème « baignade »).

  python3 robots/robot_baignade.py
  python3 robots/robot_baignade.py --demo
"""
import argparse, csv, io, json, re, time, unicodedata
import commun as c

RESSOURCE = "https://www.data.gouv.fr/api/1/datasets/r/833d4876-0c41-4eba-b812-20da666e5e77"
JEU = "https://www.data.gouv.fr/datasets/qualite-des-sites-de-baignade-1"
RELECTURE_JOURS = 7
CODES = {"1": "excellente", "2": "bonne", "3": "suffisante", "4": "insuffisante", "e": "excellente", "b": "bonne", "s": "suffisante", "i": "insuffisante"}
QUALITES = {"excellente": "excellente", "bonne": "bonne", "suffisante": "suffisante", "insuffisante": "insuffisante",
            "excellent": "excellente", "bon": "bonne", "suffisant": "suffisante", "insuffisant": "insuffisante",
            "excellence": "excellente", "good": "bonne", "sufficient": "suffisante", "poor": "insuffisante"}


def sans_accent(t):
    return unicodedata.normalize("NFKD", t or "").encode("ascii", "ignore").decode().lower().strip()


def colonne(entetes, *motifs, exclure=()):
    for e in entetes:
        s = sans_accent(e)
        if any(re.search(m, s) for m in motifs) and not any(re.search(x, s) for x in exclure):
            return e
    return None


def nombre(x):
    try:
        return float(str(x).replace(",", ".").strip())
    except (TypeError, ValueError):
        return None


def lire_csv(brut):
    """Liste de sites [nom, lat, lon, qualité, commune, type d'eau] ; séparateur et encodage détectés."""
    for enc in ("utf-8-sig", "latin-1"):
        try:
            texte = brut.decode(enc)
            break
        except UnicodeDecodeError:
            continue
    prem = texte.split("\n", 1)[0]
    sep = max((";", ",", "\t", "|"), key=prem.count)
    lignes = list(csv.DictReader(io.StringIO(texte), delimiter=sep))
    if not lignes:
        return [], {}
    E = list(lignes[0].keys())
    cols = {"nom": colonne(E, r"nom.*site", r"^site$", r"nom_?pp", r"^nom"), "lat": colonne(E, r"^lat", r"latitude"),
            "lon": colonne(E, r"^lon", r"longitude", r"^lng"), "q": colonne(E, r"qualit", r"classement", exclure=(r"annee", r"date")),
            "commune": colonne(E, r"libelle_geographique", r"commune", r"libelle_?com"), "type": colonne(E, r"type_?eau", r"type")}
    sites, valeurs = [], {}
    for l in lignes:
        lat, lon = nombre(l.get(cols["lat"])), nombre(l.get(cols["lon"]))
        brut_q = sans_accent(l.get(cols["q"]) or "")
        valeurs[brut_q] = valeurs.get(brut_q, 0) + 1
        # 21/12/2026 : premier essai réel, 3 340 sites et aucun classement reconnu : valeur lue mot par mot, masculin compris
        mots_q = re.findall(r"[a-z]+", brut_q)
        q = next((QUALITES[m] for m in mots_q if m in QUALITES), None) or \
            next((QUALITES[m + "e"] for m in mots_q if m + "e" in QUALITES), None) or CODES.get(brut_q.strip())
        nom = (l.get(cols["nom"]) or "").strip()
        if lat is None or lon is None or not nom or not (-90 <= lat <= 90 and -180 <= lon <= 180):
            continue
        typ = sans_accent(l.get(cols["type"]) or "")
        sites.append([nom[:80], round(lat, 5), round(lon, 5), q or "", (l.get(cols["commune"]) or "").strip()[:60],
                      "mer" if "mer" in typ or "cot" in typ else "douce" if typ else ""])
    cols["valeurs_qualite"] = dict(sorted(valeurs.items(), key=lambda x: -x[1])[:12])  # pour vérifier la lecture (journal)
    return sites, cols


def demo_csv():
    return ("code_geographique;libelle_geographique;nom_site;latitude;longitude;type_eau_norm;statut_donnees;qualite\n"
            "64122;Biarritz;Côte des Basques;43,4785;-1,5664;Mer;classé;Excellente\n"
            "71076;Chalon-sur-Saône;Plage de Saint-Marcel;46,7810;4,8710;Eau douce;classé;Suffisante\n"
            "75056;Paris;Bassin de la Villette;48,8846;2,3730;eau douce;classé;Bonne\n").encode("utf-8")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--demo", action="store_true")
    ap.add_argument("--forcer", action="store_true", help="relire même si le fichier a moins de 7 jours")
    a = ap.parse_args()
    doc = c.lire("baignade.json", {}) or {}
    if not a.demo and not a.forcer and doc.get("maj", "") > time.strftime("%Y-%m-%d", time.gmtime(time.time() - RELECTURE_JOURS * 86400)):
        c.journal("baignade", "ok", sites=len(doc.get("sites", [])), relu=False, informations=len(doc.get("sites", [])) * 3)
        print("Eaux de baignade : déjà relues cette semaine.")
        return
    brut = demo_csv() if a.demo else c.http(RESSOURCE, delai=30, timeout=120)
    if not brut:
        c.journal("baignade", "echec", raison="fichier national injoignable (data.gouv.fr)", sites=len(doc.get("sites", [])))
        print("Eaux de baignade : fichier injoignable, données précédentes gardées.")
        return
    sites, cols = lire_csv(brut)
    if not sites or (doc.get("sites") and len(sites) < 0.7 * len(doc["sites"])):
        c.journal("baignade", "echec", raison=f"fichier illisible ou incomplet ({len(sites)} sites, colonnes {cols})", sites=len(doc.get("sites", [])))
        print("Eaux de baignade : fichier illisible, données précédentes gardées.", cols)
        return
    sites.sort(key=lambda s: (s[4], s[0]))
    doc = {"sites": sites, "source": "Qualité des sites de baignade (QSB), data.gouv.fr — données du ministère de la Santé",
           "lien": JEU, "licence": "Licence Ouverte 2.0", "maj": c.horodatage(), "colonnes": cols}
    c.ecrire("baignade.json", doc, compact=True)
    classes = {}
    for s in sites:
        classes[s[3] or "non classé"] = classes.get(s[3] or "non classé", 0) + 1
    c.journal("baignade", "ok", sites=len(sites), classements=classes, valeurs_lues=cols.get("valeurs_qualite"), relu=True, informations=len(sites) * 3,
              mode="démo" if a.demo else "réel")
    print(f"Eaux de baignade : {len(sites)} sites, {classes}.")


if __name__ == "__main__":
    main()
