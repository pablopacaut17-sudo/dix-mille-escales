#!/usr/bin/env python3
"""
Robot Questions-réponses (contrôle automatique, 15/12/2026) : pour un échantillon tournant de villes (grandes, moyennes,
petites, tous les continents), il pose 35 questions de voyageur dans la boîte à questions de la fiche,
sur le site EN LIGNE, comme sur un téléphone : que faire en 1, 2, 3 jours, incontournables, où manger, spécialités,
météo d'un mois, budget, transports, quartiers, sécurité, autour de mon hôtel, visa, monnaie, langue, aéroport, heure,
habitants, quand partir, jours fériés, prises, urgences.

Il vérifie : qu'il y a une réponse ; qu'elle parle bien de la ville (ou de son pays) ; qu'elle n'est pas la même pour
toutes les villes (réponse générique) ; qu'un itinéraire est varié (pas que des musées) ; que les lieux cités sont à une
distance raisonnable ; que les chiffres sont justes (monnaie, langue, habitants, températures du mois, aéroport)
en les comparant aux données de la fiche.

  python3 robots/robot_questions_villes.py --villes 10
  python3 robots/robot_questions_villes.py --demo     # les vérifications sur des réponses fabriquées
"""
import argparse, os, re, sys, time
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import controles_commun as cc
from robot_coherence import lire_fiche, cite

MOIS = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre", "novembre", "décembre"]
# (clé, question, portée de la réponse : « ville » = doit citer la ville, « pays » = la ville ou le pays)
QUESTIONS = [("1j", "Que faire en 1 jour à {v} ?", "ville"), ("2j", "Que faire en 2 jours à {v} ?", "ville"),
             ("3j", "Que visiter en 3 jours à {v} ?", "ville"), ("incont", "Quels sont les incontournables de {v} ?", "ville"),
             ("manger", "Où manger à {v} ?", "ville"), ("specialites", "Quelles sont les spécialités culinaires à {v} ?", "pays"),
             ("meteo", "Quel temps fait-il à {v} en {m} ?", "ville"), ("budget", "Quel budget prévoir par jour à {v} ?", "pays"),
             ("transports", "Comment se déplacer à {v} ?", "ville"), ("quartiers", "Dans quel quartier dormir à {v} ?", "ville"),
             ("securite", "Est-ce que {v} est une ville sûre ?", "pays"), ("hotel", "Que faire, manger et commerces dans un rayon de 1 km autour du centre de {v}", "ville"),
             ("visa", "Faut-il un visa pour aller à {v} ?", "pays"), ("monnaie", "Quelle monnaie utilise-t-on à {v} ?", "pays"),
             ("langue", "Quelle langue parle-t-on à {v} ?", "pays"), ("aeroport", "Quel est l'aéroport le plus proche de {v} ?", "ville"),
             ("heure", "Quelle heure est-il à {v} ?", "ville"), ("habitants", "Combien d'habitants à {v} ?", "ville"),
             ("quand", "Quand partir à {v} ?", "ville"), ("feries", "Quels sont les jours fériés à {v} ?", "pays"),
             ("prises", "Quelles prises électriques à {v} ?", "pays"), ("urgences", "Quel numéro d'urgence à {v} ?", "pays"),
             # 15/12/2026 (2e séance) : 13 questions de plus, dont les nouveautés « itinéraires, autour de l'hébergement, manger »
             ("demi", "Que faire en une demi-journée à {v} ?", "ville"), ("voir", "Que voir à {v} ?", "ville"),
             ("pluie", "Que faire à {v} quand il pleut ?", "ville"), ("enfants", "Que faire avec des enfants à {v} ?", "ville"),
             ("soir", "Que faire le soir à {v} ?", "ville"), ("balade", "Où se promener à {v} ?", "ville"),
             ("plats", "Que manger à {v} ?", "pays"), ("distance", "Quelle distance entre Paris et {v} ?", "ville"),
             ("decalage", "Quel décalage horaire avec {v} ?", "ville"), ("pres", "Quelles villes visiter près de {v} ?", "ville"),
             ("pourboire", "Faut-il laisser un pourboire à {v} ?", "pays"), ("eau", "Peut-on boire l'eau du robinet à {v} ?", "pays"),
             ("depuis-hotel", "Itinéraire d'une journée depuis mon hôtel à {v}", "ville")]
PARIS = (48.8566, 2.3522)
# 15/12/2026 : villes témoins (chantier « Urgent : itinéraires ») — deux par passage, à tour de rôle : un itinéraire de 2 jours
# doit citer au moins 2 de ces lieux connus (un motif par lieu, écrit comme cc.norm : sans accents, majuscules ni traits d’union).
TEMOINS = {"prague-cz": ["horloge", "chateau|hrad", "pont charles|karluv", "saint guy|vit"],
           "paris-fr": ["eiffel", "louvre", "notre dame", "arc de triomphe", "sacre c|montmartre"],
           "rome-it": ["colisee|colosseo", "vatican|saint pierre", "trevi", "pantheon", "forum"],
           "kyoto-jp": ["kinkaku", "fushimi", "kiyomizu", "ginkaku", "arashiyama"],
           "barcelone-es": ["sagrada", "guell", "batllo", "pedrera|mila", "rambla"],
           "londres-gb": ["tower|tour de londres", "british museum", "westminster|big ben", "buckingham", "national gallery"],
           "istanbul-tr": ["sainte sophie|ayasofya|hagia", "mosquee bleue|sultan ahmet", "topkapi", "grand bazar|kapali", "basilique|citerne"],
           "lisbonne-pt": ["belem", "jeronimos", "alfama", "sao jorge|saint georges", "commerce"]}
VIDE = re.compile(r"je n.ai pas (trouvé|compris)|je ne sais pas|aucune (réponse|information)|pas encore disponible|reformulez", re.I)


def nombre_fr(t):
    return float(t.replace(" ", "").replace("\xa0", "").replace(" ", "").replace(",", "."))


def verifier(R, v, d, pays, cle, q, rep, portee, mois):
    ou = f"{v['nom']} ({pays.get('nom', v['pays'])}, {cc.taille(v)})"
    r = " ".join(rep.split())
    if len(r) < 25:
        R.probleme("a_corriger", "Pas de réponse", ou, f"« {q} » : {('« ' + r + ' »') if r else 'rien'}")
        return False
    for nom, extrait in cc.textes_suspects(r):
        R.probleme("a_corriger", f"Réponse avec {nom}", ou, f"« {q} » → {extrait}")
    noms = {cc.norm(v["nom"]), cc.norm(v.get("nom_local"))} | {cc.norm(a) for a in v.get("alts", [])[:20] if len(a) > 3}
    if d and d.get("nom"):
        noms.add(cc.norm(d["nom"]))
    noms.discard("")
    if portee == "pays":
        noms |= {cc.norm(pays.get("nom")), cc.norm(pays.get("nom_en"))} - {""}
    if not cite(r[:1500], noms):
        R.probleme("a_corriger", "Réponse qui ne parle pas de la ville demandée", ou, f"« {q} » → « {r[:180]} »")
    if VIDE.search(r[:200]) and cle in ("1j", "2j", "incont", "manger", "meteo", "monnaie", "langue", "habitants"):
        R.probleme("a_corriger", "Réponse vide ou évasive", ou, f"« {q} » → « {r[:160]} »")
    # itinéraires : variété et distances
    if cle in ("1j", "2j", "3j", "incont"):
        if cle in ("2j", "3j") and not re.search(r"jour", r, re.I):
            R.probleme("a_surveiller", "Itinéraire sans découpage par jour", ou, f"« {q} » → « {r[:160]} »")
        # 15/12/2026 : on compte les ÉTAPES (une ligne = une étape) qui sont des musées, et non chaque mot « musée » de la réponse
        # (avant : « 18 musées sur ≈ 16 étapes » à Melbourne et Manhattan, à cause des descriptions et des liens).
        etapes = [l for l in re.split(r"\n| · |•", rep) if 4 <= len(l.strip()) <= 220]
        musees = sum(1 for l in etapes if re.search(r"musée|museum|museo|galerie|gallery", l, re.I))
        lieux = max(1, len(etapes))
        if musees >= 5 and musees / lieux > 0.6:
            R.probleme("a_corriger", "Itinéraire monotone (presque que des musées)", ou, f"« {q} » : {musees} musées sur ≈ {lieux} étapes")
        # « Villes proches : X (163 km) » en fin de réponse est une information, pas une étape (15/12/2026, An Nuhūd)
        loin = [nombre_fr(x) for x in re.findall(r"(\d+(?:[,.]\d)?)\s*km", re.split(r"Villes proches", r)[0])]
        if loin and max(loin) > 60 and cle != "incont":
            R.probleme("a_surveiller", "Lieu cité loin de la ville", ou, f"« {q} » : une étape à {max(loin):g} km")
    if cle == "hotel":
        trop = [int(x) for x in re.findall(r"(\d+)\s*min", r) if int(x) > 30]
        if trop:
            R.probleme("a_corriger", "« Autour de mon hôtel » : lieux trop loin", ou, f"{max(trop)} min de marche pour un rayon de 1 km")
    # exactitude, comparée aux données de la fiche et du pays
    if cle == "monnaie" and pays.get("monnaie"):
        mn = pays.get("monnaie_nom") or ""
        if pays["monnaie"] not in r and cc.norm(mn).split(" ")[0] not in cc.norm(r):
            R.probleme("grave", "Réponse fausse : monnaie", ou, f"« {q} » devrait citer {pays['monnaie']} ({mn}) → « {r[:160]} »")
    if cle == "langue" and pays.get("langues"):
        if not any(cc.norm(l) in cc.norm(r) for l in pays["langues"]):
            R.probleme("a_corriger", "Réponse fausse : langue", ou, f"« {q} » devrait citer {', '.join(pays['langues'])} → « {r[:160]} »")
    if cle == "habitants" and v.get("population"):
        nbs = [nombre_fr(x) for x in re.findall(r"(\d{1,3}(?:[\s \xa0]\d{3})+|\d{4,})\s*(?:habitants|hab)", r)]
        mil = re.findall(r"(\d+(?:,\d+)?)\s*million", r)
        nbs += [nombre_fr(x) * 1e6 for x in mil]
        refs = [v["population"]] + [x for x in ((d or {}).get("population"), ((d or {}).get("pop") or {}).get("ville"), ((d or {}).get("pop") or {}).get("agglo")) if x]
        if nbs and not any(0.5 <= n / ref <= 2 for n in nbs for ref in refs):
            R.probleme("grave", "Réponse fausse : nombre d'habitants", ou, f"réponse {nbs[0]:,.0f}, fiche {v['population']:,} → « {r[:140]} »".replace(",", " "))
    if cle == "meteo" and d and isinstance(d.get("climat"), list) and len(d["climat"]) == 12:
        m = d["climat"][mois] or {}
        temps = [nombre_fr(x) for x in re.findall(r"(-?\d+(?:,\d)?)\s*°", r)]
        if not temps:
            R.probleme("a_corriger", "Météo sans température", ou, f"« {q} » → « {r[:160]} »")
        elif isinstance(m.get("tmax"), (int, float)) and not any(abs(t - m["tmax"]) <= 3 or abs(t - (m.get("tmin") or 99)) <= 3 for t in temps):
            R.probleme("grave", "Réponse fausse : températures du mois", ou, f"« {q} » : fiche {m.get('tmin')} / {m['tmax']} °C, réponse {temps[:4]}")
    if cle == "aeroport" and d and d.get("aeroports"):
        a0 = d["aeroports"][0]
        if not any((a.get("code") or "@@") in r or cc.norm(a.get("nom", ""))[:12] in cc.norm(r) for a in d["aeroports"][:3]):
            R.probleme("a_corriger", "Réponse fausse : aéroport", ou, f"la fiche donne {a0.get('code')} {a0.get('nom')} → « {r[:160]} »")
    if cle == "2j" and v.get("slug") in TEMOINS:
        attendus = TEMOINS[v["slug"]]
        trouves = [m for m in attendus if re.search(m, cc.norm(r))]
        if len(trouves) < 2:
            R.probleme("a_corriger", "Itinéraire qui oublie les incontournables (ville témoin)", ou,
                       f"« {q} » ne cite que {len(trouves)} des lieux attendus ({', '.join(m.split('|')[0] for m in attendus)}) → « {r[:160]} »")
    if cle == "distance" and v.get("lat") is not None:
        vrai = cc.km(PARIS[0], PARIS[1], v["lat"], v["lon"])
        kms = [nombre_fr(x) for x in re.findall(r"(\d{1,3}(?:[\s \xa0]\d{3})+|\d+)\s*km", r)]
        if vrai and not kms:
            R.probleme("a_corriger", "Distance sans kilomètres", ou, f"« {q} » → « {r[:160]} »")
        elif vrai and vrai > 30 and not any(abs(k - vrai) <= max(50, 0.25 * vrai) for k in kms):
            R.probleme("grave", "Réponse fausse : distance depuis Paris", ou, f"à vol d'oiseau ≈ {vrai:,.0f} km, réponse {kms[:3]} → « {r[:140]} »".replace(",", " "))
    if cle in ("demi", "voir", "depuis-hotel", "pres") and VIDE.search(r[:200]):
        R.probleme("a_corriger", "Réponse vide ou évasive", ou, f"« {q} » → « {r[:160]} »")
    if cle == "budget" and not re.search(r"€|euro|\d|ne publie pas de niveau des prix", r):
        R.probleme("a_corriger", "Budget sans montant", ou, f"« {r[:160]} »")
    if cle == "quand" and not any(m_ in r.lower() for m_ in MOIS):
        R.probleme("a_surveiller", "« Quand partir » sans mois", ou, f"« {r[:160]} »")
    return True


def poser(page, q):
    boite = "#questions " if page.locator("#questions .q-input").count() else ""
    page.fill(boite + ".q-input", q)
    page.press(boite + ".q-input", "Enter")
    t0, rep = time.time(), ""
    # 21/12/2026 : 22 s ne suffisaient pas toujours (Ladybrand, Peshawar « que faire en 1 jour » : « rien », alors que la
    # réponse vient bien quand la fiche de l'espace 3 a fini de se charger) : 40 s avant de conclure à une absence de réponse
    while time.time() - t0 < 40:
        page.wait_for_timeout(600)
        rep = page.inner_text(boite + ".q-rep")
        if rep.strip() and "Je cherche" not in rep and not rep.strip().endswith("…"):
            page.wait_for_timeout(900)
            return page.inner_text(boite + ".q-rep")
    return rep


def generiques(R, reponses):
    """Même réponse (nom de la ville et chiffres retirés) pour au moins 3 villes de pays différents : réponse générique."""
    par_q = {}
    for (slug, pays, nom, cle), r in reponses.items():
        t = cc.norm(r).replace(cc.norm(nom), "")
        t = re.sub(r"\d+", "", t)[:400]
        if len(t) > 60:
            par_q.setdefault(cle, {}).setdefault(t, set()).add((nom, pays))
    for cle, d in par_q.items():
        if cle in ("visa", "monnaie", "langue", "prises", "urgences", "feries", "securite", "heure", "specialites", "plats", "pourboire", "eau", "decalage", "distance"):  # « distance » : même phrase type, chiffres propres à chaque ville
            continue
        for t, villes in d.items():
            if len(villes) >= 3 and len({p for _, p in villes}) >= 2:
                R.probleme("a_corriger", "Réponse générique (identique d'une ville à l'autre)", f"question « {cle} »",
                           f"même réponse pour {', '.join(sorted(n for n, _ in villes)[:6])} : « {t[:150]} »")


def demo():
    R = cc.Rapport("questions", "Questions-réponses (démo)")
    v = {"nom": "Lyon", "slug": "lyon-fr", "pays": "FR", "population": 520000, "alts": [], "lat": 45.76, "lon": 4.84}
    pays = {"nom": "France", "monnaie": "EUR", "monnaie_nom": "euro", "langues": ["français"]}
    d = {"nom": "Lyon", "climat": [{"tmax": 10 + i, "tmin": 2 + i} for i in range(12)], "aeroports": [{"code": "LYS", "nom": "Lyon Saint-Exupéry"}]}
    cas = [("monnaie", "Quelle monnaie ?", "À Lyon, on paie en dollars américains (USD).", "pays"),
           ("habitants", "Combien ?", "Lyon compte 3 200 000 habitants.", "ville"),
           ("meteo", "Météo ?", "En avril à Lyon : 31 °C l'après-midi, 25 °C la nuit.", "ville"),
           ("1j", "1 jour ?", "Lyon : musée A · musée B · musée C · musée D · musée E · galerie F", "ville"),
           ("manger", "Où manger ?", "Les meilleures adresses de Marseille : bouillabaisse sur le Vieux-Port.", "ville"),
           ("langue", "Langue ?", "À Lyon on parle undefined.", "pays"),
           ("aeroport", "Aéroport ?", "L'aéroport le plus proche de Lyon est Genève (GVA).", "ville"),
           ("2j", "2 jours ?", "", "ville"), ("distance", "Distance ?", "Entre Paris et Lyon : 1 950 km à vol d'oiseau.", "ville")]
    for cle, q, r, portee in cas:
        verifier(R, v, d, pays, cle, q, r, portee, 3)
    verifier(R, {**v, "slug": "prague-cz", "nom": "Prague"}, {"nom": "Prague"}, pays, "2j", "2 jours à Prague ?",
             "Prague en 2 jours. Jour 1 : musée national, café Louvre (rue Národní), parc Letná. Jour 2 : zoo, centre commercial.", "ville", 3)
    rep = {(f"v{i}", p, n, "manger"): f"À {n}, essayez les restaurants du centre et les marchés locaux, ouverts tous les jours de la semaine." for i, (n, p) in enumerate([("Lyon", "FR"), ("Rome", "IT"), ("Oslo", "NO")])}
    generiques(R, rep)
    attendus = ["Réponse fausse : monnaie", "Réponse fausse : nombre d'habitants", "Réponse fausse : températures du mois",
                "Itinéraire monotone (presque que des musées)", "Réponse qui ne parle pas de la ville demandée", "Réponse avec « undefined »",
                "Réponse fausse : aéroport", "Pas de réponse", "Réponse générique (identique d'une ville à l'autre)",
                "Réponse fausse : distance depuis Paris", "Itinéraire qui oublie les incontournables (ville témoin)"]
    trouves = {p["categorie"] for p in R.problemes}
    for a in attendus:
        print(("✅ " if a in trouves else "❌ ") + a)
    if any(a not in trouves for a in attendus):
        sys.exit(1)
    print("Démo réussie : chaque vérification trouve son erreur.")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--demo", action="store_true")
    ap.add_argument("--villes", type=int, default=10)
    ap.add_argument("--en-plus", default="")
    a = ap.parse_args()
    if a.demo:
        return demo()
    from playwright.sync_api import sync_playwright
    V, P = cc.villes_et_pays()
    idx = {v["slug"]: v for v in V}
    jour_t = int(time.time() // 10800)  # un nouveau couple de villes témoins à chaque passage (toutes les 3 h)
    temoins = [sorted(TEMOINS)[(2 * jour_t + i) % len(TEMOINS)] for i in range(2)]
    villes = [idx[s] for s in a.en_plus.split(",") + temoins if s in idx] + cc.echantillon(a.villes, "questions", V=V, P=P)
    villes = list({v["slug"]: v for v in villes}.values())
    with ThreadPoolExecutor(6) as ex:
        donnees = dict(ex.map(lambda v: (v["slug"], lire_fiche(v["slug"])), villes))
    R = cc.Rapport("questions", "Questions-réponses par ville")
    reponses = {}
    mois = int(time.time() // 86400) % 12  # un mois différent chaque jour
    with sync_playwright() as pw:
        nav = pw.chromium.launch()
        ctx = nav.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True, locale="fr-FR",
                              user_agent="Mozilla/5.0 (Linux; Android 14) robot-controle Mobile")
        for v in villes:
            pays = P.get(v["pays"], {})
            d = donnees.get(v["slug"])
            page = ctx.new_page()
            erreurs = []
            page.on("pageerror", lambda e: erreurs.append(str(e)[:200]))
            ou = f"{v['nom']} ({pays.get('nom', v['pays'])}, {cc.taille(v)})"
            try:
                page.goto(f"{cc.SITE}villes/{v['slug']}/", wait_until="domcontentloaded", timeout=45000)
                try:
                    page.wait_for_selector(".q-input", timeout=20000)
                except Exception:
                    page.goto(cc.SITE, wait_until="domcontentloaded", timeout=45000)  # fiche sans boîte : celle de l'accueil
                    R.notes.append(f"{v['nom']} : pas de boîte à questions sur la fiche, questions posées sur l'accueil.")
            except Exception as e:
                R.probleme("grave", "Fiche qui ne s'ouvre pas", ou, str(e)[:160])
                page.close()
                continue
            ok = 0
            for cle, modele, portee in QUESTIONS:
                q = modele.format(v=v["nom"], m=MOIS[mois])
                try:
                    rep = poser(page, q)
                except Exception as e:
                    rep = ""
                    R.notes.append(f"{v['nom']} « {q} » : {str(e)[:100]}")
                R.compter("questions posées")
                reponses[(v["slug"], v["pays"], v["nom"], cle)] = rep
                ok += verifier(R, v, d, pays, cle, q, rep, portee, mois)
            if ok == 0:
                R.probleme("grave", "Boîte à questions cassée", ou, f"aucune réponse aux {len(QUESTIONS)} questions")
            for x in sorted(set(erreurs))[:3]:
                R.probleme("a_corriger", "Erreur JavaScript pendant les questions", ou, x)
            R.villes.append(v["slug"])
            page.close()
        nav.close()
    generiques(R, reponses)
    R.notes.append(f"Mois des questions météo : {MOIS[mois]}. Données de comparaison : fichiers donnees.json.gz des fiches.")
    cc.enregistrer(R)
    cc.issue(R)


if __name__ == "__main__":
    main()
