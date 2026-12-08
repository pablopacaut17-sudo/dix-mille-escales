#!/usr/bin/env python3
"""
Robot Guides : les conseils de voyage de Wikivoyage en français (licence CC BY-SA), le guide de voyage libre
écrit par des voyageurs : Comprendre, S'y rendre, Se déplacer, Voir, Faire, Acheter, Manger, Sortir, Se loger,
Sécurité, Santé, Aux environs… Repris par sections, avec lien vers l'article et mention de la licence.

Les villes sont retrouvées grâce à leur élément Wikidata (fichier encyclo/_qid.json du robot Encyclopédie).
Rythme : villes phares tous les 30 jours, intermédiaires tous les 90 jours, autres tous les 180 jours.

Petites villes (08/12/2026, chantier de Pablo) : sans article dans Wikivoyage en français, le robot garde l'introduction
et quatre rubriques (voir, faire, manger, se loger) de l'article de Wikivoyage en anglais, présentés sur la fiche comme
un texte non traduit, avec source et licence (champ « langue »: "en"). Les villes déjà vues sans article sont relues
une fois (VERSION 2) pour cela.
Suite (08/12/2026, marathon) : sans article en français ni en anglais, l'article de Wikivoyage en allemand, espagnol,
italien, néerlandais, portugais, polonais ou suédois (dans cet ordre) est repris de la même façon (champ « langue »). Les villes
déjà vues sans article en français ni en anglais sont relues une fois (VERSION 3).

  python3 robots/robot_guides.py --max-villes 5000
  python3 robots/robot_guides.py --demo
"""
import argparse, json, re, time, urllib.parse
from datetime import datetime
import commun as c

WIKIDATA = "https://www.wikidata.org/w/api.php"
WIKIVOYAGE = "https://fr.wikivoyage.org/w/api.php"
VERSION = 3
SECTIONS_EN = {"comprendre": ("understand",), "voir": ("see",), "faire": ("do",), "manger": ("eat",), "loger": ("sleep",)}
# Titres des rubriques dans les autres éditions de Wikivoyage (minuscules, sans accents ; un mot de 4 lettres ou moins
# doit être le titre entier ou son premier mot, pour éviter « se » → « security », « ver » → « verano »…)
SECTIONS_AUTRES = {
    "de": {"comprendre": ("hintergrund",), "voir": ("sehenswurdigkeiten",), "faire": ("aktivitaten",), "manger": ("kuche", "essen"), "loger": ("unterkunft",)},
    "es": {"comprendre": ("entender", "comprender"), "voir": ("ver", "que ver"), "faire": ("hacer", "que hacer"), "manger": ("comer",), "loger": ("dormir",)},
    "it": {"comprendre": ("da sapere",), "voir": ("cosa vedere",), "faire": ("cosa fare",), "manger": ("dove mangiare",), "loger": ("dove alloggiare",)},
    "nl": {"comprendre": ("achtergrond",), "voir": ("bezienswaardigheden", "zien"), "faire": ("activiteiten", "doen"), "manger": ("eten",), "loger": ("slapen", "overnachten")},
    "pt": {"comprendre": ("compreender", "entenda"), "voir": ("veja", "ver", "atracoes"), "faire": ("faca", "fazer"), "manger": ("coma", "comer"), "loger": ("durma", "dormir")},
    "pl": {"comprendre": ("charakterystyka",), "voir": ("warto zobaczyc", "atrakcje"), "faire": ("warto zrobic",), "manger": ("gastronomia", "jedzenie"), "loger": ("noclegi", "nocleg")},
    "sv": {"comprendre": ("forsta",), "voir": ("se",), "faire": ("gora",), "manger": ("ata",), "loger": ("sova",)},
}
LANGUES_AUTRES = ("en",) + tuple(SECTIONS_AUTRES)  # ordre de préférence
GARDEES_EN = ("voir", "faire", "manger", "loger")
LONGUEUR_EN = 700
FREQUENCE = {"phare": 30, "intermediaire": 90, "autre": 180}
LONGUEUR = {"phare": 9000, "intermediaire": 4500, "autre": 2500}
SECTIONS = {  # clé -> titres possibles dans Wikivoyage (début du titre, sans accents)
    "comprendre": ("comprendre",), "aller": ("aller", "se rendre", "arriver"), "circuler": ("circuler", "se deplacer"),
    "voir": ("voir", "a voir"), "faire": ("faire", "a faire", "activites"), "acheter": ("acheter", "achats"),
    "manger": ("manger",), "sortir": ("boire un verre", "sortir", "vie nocturne"), "loger": ("se loger", "logement", "dormir"),
    "securite": ("securite", "rester en securite"), "sante": ("sante",), "communiquer": ("communiquer", "rester en contact"),
    "respecter": ("respecter", "coutumes"), "environs": ("aux environs", "alentours", "environs", "aller plus loin"),
}


def api(base, **q):
    q.update(format="json", formatversion=2)
    brut = c.http(base + "?" + urllib.parse.urlencode(q), delai=15)
    return json.loads(brut) if brut else None


def sans_accents(t):
    import unicodedata
    return unicodedata.normalize("NFD", t.lower()).encode("ascii", "ignore").decode()


def couper(t, n):
    t = re.sub(r"\n{3,}", "\n\n", t).strip()
    if len(t) <= n:
        return t
    x = t[:n]
    fin = max(x.rfind(". "), x.rfind(".\n"))
    return (x[:fin + 1] if fin > n * 0.6 else x) + " […]"


def decouper(texte, maxi, rubriques=None):
    blocs = re.split(r"\n(==+)\s*(.*?)\s*==+\n", "\n" + texte)
    out = {}
    i = 1
    while i < len(blocs) - 2:
        if len(blocs[i]) == 2:
            titre, corps = blocs[i + 1], blocs[i + 2]
            j = i + 3
            while j < len(blocs) - 2 and len(blocs[j]) > 2:
                corps += "\n\n" + blocs[j + 1] + "\n" + blocs[j + 2]
                j += 3
            t = sans_accents(titre)
            for cle, mots in (rubriques or SECTIONS).items():
                if cle not in out and any((t == m or t.startswith(m + " ")) if len(m) <= 4 else t.startswith(m) for m in mots):
                    propre = couper(corps.strip(), maxi)
                    if len(propre) > 80:
                        out[cle] = {"titre": titre, "texte": propre}
            i = j
        else:
            i += 3
    intro = couper(blocs[0].strip(), 1200)
    return intro, out


def guide_anglais(v, titre, lg="en"):
    """Introduction et quatre rubriques de l'article de Wikivoyage en anglais (petites villes, 08/12/2026), ou d'une
    autre langue (lg) quand il n'y en a pas en anglais."""
    if globals().get("_DEMO_EN"):
        texte = _DEMO_EN if lg == "en" else _DEMO_AUTRE
    else:
        rep = api(f"https://{lg}.wikivoyage.org/w/api.php", action="query", prop="extracts", explaintext=1, titles=titre, redirects=1)
        pages = (rep or {}).get("query", {}).get("pages", [])
        texte = pages[0].get("extract") if pages else None
        time.sleep(0.3)
    if not texte:
        return False
    intro, secs = decouper(texte, LONGUEUR_EN, SECTIONS_EN if lg == "en" else SECTIONS_AUTRES[lg])
    intro = couper(intro, LONGUEUR_EN)
    secs = {k: x for k, x in secs.items() if k in GARDEES_EN}
    if not secs and len(intro) < 120:
        return False
    c.ecrire_gz(f"guides/{v['id']}.json.gz", {"date": c.horodatage(), "langue": lg, "titre": titre, "intro": intro,
                "url": f"https://{lg}.wikivoyage.org/wiki/" + urllib.parse.quote(titre.replace(" ", "_")), "sections": secs})
    return True


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--max-villes", type=int, default=5000)
    p.add_argument("--duree-max", type=float, default=320)
    p.add_argument("--demo", action="store_true")
    a = p.parse_args()
    V = c.villes()
    suivi = c.lire("guides/_suivi.json", {}) or {}
    qids = c.lire("encyclo/_qid.json", {}) or {}
    t0 = c.maintenant()
    if a.demo:
        lot = [v for v in V if v["slug"] in ("porto-pt", "tokyo-jp")] + [v for v in V if v["niveau"] == "autre"][:2]
    else:
        dues = []
        for v in V:
            q = qids.get(str(v["id"]))
            if not q:
                continue
            sv = suivi.get(str(v["id"]), {})
            d = sv.get("date")
            retard = (t0 - datetime.fromisoformat(d)).days - FREQUENCE[v["niveau"]] if d else 10**6
            if d and sv.get("article") is False and sv.get("v", 1) < VERSION and not sv.get("en"):
                retard = max(retard, 0)  # déjà vue sans article en français (ni anglais) : à relire une fois pour les autres langues
            if retard >= 0:
                dues.append(({"phare": 0, "intermediaire": 1, "autre": 2}[v["niveau"]], -retard, -v["population"], v))
        dues.sort(key=lambda x: x[:3])
        lot = [x[3] for x in dues[:a.max_villes]]
    print(f"{len(lot)} ville(s) à traiter.")
    debut, ok, sans, ech, en = time.monotonic(), 0, 0, 0, 0
    autres = {}
    if a.demo:  # démo : une petite ville sans article en français, guide anglais d'exemple
        texte_en = ("Exampleville is a small town (demo mode). It is known for its old bridge and its market.\n\n"
                    "== Understand ==\nSome text.\n\n== See ==\nThe old bridge, built in 1820, crosses the river near the market square; "
                    "it is the main sight of the town.\n\n== Eat ==\nSeveral small restaurants around the market square serve local dishes at modest prices.\n")
        globals()["_DEMO_EN"] = texte_en
        globals()["_DEMO_AUTRE"] = ("Beispielstadt ist eine kleine Stadt (Demo).\n\n== Sehenswürdigkeiten ==\nDie alte Kirche aus dem 15. Jahrhundert "
                                    "steht am Marktplatz und ist die wichtigste Sehenswürdigkeit der Stadt.\n\n== Sicherheit ==\nKein Problem.\n")
    else:
        globals()["_DEMO_EN"] = None
    for k in range(0, len(lot), 50):
        if time.monotonic() - debut > a.duree_max * 60:
            print("Durée maximale atteinte : la suite passera la nuit prochaine.")
            break
        paquet = lot[k:k + 50]
        if a.demo:
            titres = {v["id"]: v["nom"] for v in paquet if v["niveau"] != "autre"}
            autres_v = [v for v in paquet if v["niveau"] == "autre"]
            titres_en = {v["id"]: (("Exampleville", "en") if i == 0 else ("Beispielstadt", "de")) for i, v in enumerate(autres_v)}
        else:
            rep = api(WIKIDATA, action="wbgetentities", ids="|".join(qids[str(v["id"])] for v in paquet), props="sitelinks",
                      sitefilter="|".join(l + "wikivoyage" for l in ("fr",) + LANGUES_AUTRES))
            ents = (rep or {}).get("entities", {})
            titres, titres_en = {}, {}
            for v in paquet:
                sls = ents.get(qids[str(v["id"])], {}).get("sitelinks", {})
                if sls.get("frwikivoyage"):
                    titres[v["id"]] = sls["frwikivoyage"]["title"]
                else:
                    for lg in LANGUES_AUTRES:
                        if sls.get(lg + "wikivoyage"):
                            titres_en[v["id"]] = (sls[lg + "wikivoyage"]["title"], lg)
                            break
        for v in paquet:
            titre = titres.get(v["id"])
            if not titre and titres_en.get(v["id"]):
                t_autre, lg = titres_en[v["id"]]
                if guide_anglais(v, t_autre, lg):
                    if lg == "en":
                        en += 1
                    else:
                        autres[lg] = autres.get(lg, 0) + 1
                else:
                    sans += 1
                suivi[str(v["id"])] = {"date": t0.isoformat(), "article": False, "v": VERSION, "en": True, "lg": lg}
                continue
            if not titre:
                sans += 1
                suivi[str(v["id"])] = {"date": t0.isoformat(), "article": False, "v": VERSION}
                continue
            if a.demo:
                texte = ("Porto est une ville d’exemple (mode démo).\n\n== Comprendre ==\nTexte d’exemple pour comprendre la ville, assez long pour être gardé. " * 3
                         + "\n\n== Aller ==\nEn avion, en train ou en bus : texte d’exemple suffisamment long pour être conservé dans le guide.\n\n"
                         + "== Manger ==\nSpécialités et adresses d’exemple, avec assez de texte pour être conservées dans la fiche de la ville.\n")
            else:
                rep = api(WIKIVOYAGE, action="query", prop="extracts", explaintext=1, titles=titre, redirects=1)
                pages = (rep or {}).get("query", {}).get("pages", [])
                texte = pages[0].get("extract") if pages else None
                if texte is None:
                    ech += 1
                    continue
            intro, sections = decouper(texte, LONGUEUR[v["niveau"]])
            if sections or len(intro) > 200:
                c.ecrire_gz(f"guides/{v['id']}.json.gz", {"date": c.horodatage(), "titre": titre, "intro": intro,
                            "url": "https://fr.wikivoyage.org/wiki/" + urllib.parse.quote(titre.replace(" ", "_")), "sections": sections})
                ok += 1
            else:
                sans += 1
            suivi[str(v["id"])] = {"date": t0.isoformat(), "article": True, "sections": len(sections)}
            if not a.demo:
                time.sleep(0.3)
        c.ecrire("guides/_suivi.json", suivi, compact=True)
    c.journal("guides", "ok" if ech == 0 else "partiel", villes_avec_guide=ok, villes_guide_anglais=en, villes_guide_autres_langues=sum(autres.values()),
              guide_autres_langues=autres, sans_article=sans, echecs=ech,
              villes_suivies=len(suivi), mode="démo" if a.demo else "réel")
    print(f"Guides : {ok} villes avec un guide, {en} avec le guide en anglais, {sum(autres.values())} dans une autre langue {autres}, {sans} sans article Wikivoyage, {ech} échecs.")


if __name__ == "__main__":
    main()
