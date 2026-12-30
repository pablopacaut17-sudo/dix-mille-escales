#!/usr/bin/env python3
"""
Robot Pourboire et eau du robinet (21/12/2026, demande de Pablo « fais tout ce qui reste ») : pour chaque pays, les phrases
de l'article Wikivoyage en français (CC BY-SA 4.0) qui parlent du pourboire et de l'eau du robinet, citées telles quelles
avec le lien de l'article. Aucune donnée inventée : sans phrase trouvée, rien n'est affiché.

Pourquoi : ≈ 300 questions « Faut-il laisser un pourboire à X ? » et « Peut-on boire l'eau du robinet à X ? » restaient
sans réponse en une semaine ; aucune base de données libre ne donne ces usages pays par pays.

Sortie : pourboire_eau.json (branche donnees-base) {"pays": {CC: {"pourboire": [phrases], "eau": [phrases], "url", "titre",
"date"}}, "source", "licence"} ; relu tous les 30 jours, 60 pays par passage. Lu par build.py (donnees.json.gz des villes) et
par la boîte à questions (static/questions.js). Archivé par robot_archiveur.py (thème « pourboire_eau »).

  python3 robots/robot_pourboire_eau.py
  python3 robots/robot_pourboire_eau.py --demo
"""
import argparse, json, re, time, urllib.parse
import commun as c

API = "https://fr.wikivoyage.org/w/api.php"
RELECTURE_JOURS = 30
POURBOIRE = re.compile(r"pourboire|service (est )?compris|\btips?\b", re.I)
EAU = re.compile(r"eau du robinet|eau (courante|de distribution)|eau (n'est|n’est|est) (pas )?potable|eau potable|boire l'eau|boire l’eau|eau en bouteille", re.I)


VERSION = 2  # 31/12/2026 : phrases choisies par pertinence (Davenport « navette », Lusaka « toilette » pour l'eau)
# une phrase « générale » passe devant une phrase sur un cas particulier (navette d'hôtel, toilettes, douche…)
BON = {"pourboire": re.compile(r"restaurant|serveu|bar\b|café|addition|usage|coutume|obligatoire|attendu|habitude|\d+ ?%|service|taxi|pas nécessaire|inutile", re.I),
       "eau": re.compile(r"robinet|potable|boire|bouteille|bouillie|filtr", re.I)}
MAUVAIS = {"pourboire": re.compile(r"navette|shuttle|guide de (la )?visite|safari|porteurs?|bagagistes?|casino", re.I),
           "eau": re.compile(r"toilettes?|douches?|piscine|baignade|plage|chaude|lessive|électricité", re.I)}
# phrase qui dépend de la précédente (« N'oubliez pas de les donner… », « Ils attendent… ») : incompréhensible seule
SEULE = re.compile(r"^(?:n'oubliez pas de (?:les|leur)|ils |elles |ceux-ci|celles-ci|cela |ça |en revanche|par contre|de même|aussi[, ])", re.I)


def phrases(texte, motif, n=3, theme=None):
    """Phrases (entières) qui contiennent le motif, sans doublon, 400 caractères au plus chacune.
    31/12/2026 : avec un thème, les plus pertinentes d'abord (générales avant cas particuliers), dans l'ordre du texte à égalité."""
    # 21/12/2026 : les titres de rubrique (« == Respecter == ») restaient collés aux phrases citées
    t = re.sub(r"\s*=+\s*[^=\n]{1,80}?\s*=+\s*", ". ", texte or "")
    t = re.sub(r"\s+", " ", t)
    res = []
    for p in re.split(r"(?<=[.!?])\s+(?=[A-ZÀ-ÖØ-Þ«])", t):
        p = re.sub(r"\.\.$", ".", p.strip())
        if 25 <= len(p) <= 400 and motif.search(p) and p not in res:
            res.append(p)
        if len(res) >= n and not theme:
            break
    if theme:
        def note(p):
            x = 2 * len(BON[theme].findall(p)) - 3 * len(MAUVAIS[theme].findall(p)) - (4 if SEULE.search(p) else 0)
            if theme == "eau" and not BON["eau"].search(p):
                x -= 5  # « eau courante » seule : souvent l'eau des toilettes ou de la douche, pas l'eau à boire
            return x
        res = [p for p in sorted(res, key=lambda p: -note(p)) if note(p) > -4][:n]
    return res


def article(titre):
    q = {"action": "query", "format": "json", "prop": "extracts", "explaintext": 1, "redirects": 1, "titles": titre}
    brut = c.http(API + "?" + urllib.parse.urlencode(q), delai=15, timeout=60)
    if not brut:
        return None
    try:
        pages = json.loads(brut)["query"]["pages"]
    except (ValueError, KeyError):
        return None
    for p in pages.values():
        if "missing" not in p and p.get("extract"):
            return p["title"], p["extract"]
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--max", type=int, default=90, help="pays par passage")
    ap.add_argument("--demo", action="store_true")
    a = ap.parse_args()
    doc = c.lire("pourboire_eau.json", {}) or {}
    tous = doc.setdefault("pays", {})
    jour = c.horodatage()[:10]
    if a.demo:
        texte = ("Argent. Le service est compris dans l'addition, mais il est d'usage de laisser un pourboire de 10 % au restaurant. "
                 "Santé. L'eau du robinet est potable dans tout le pays. Bon voyage.")
        tous["ZZ"] = {"titre": "Pays d'exemple", "url": "https://fr.wikivoyage.org/wiki/Exemple", "date": jour,
                      "pourboire": phrases(texte, POURBOIRE, theme="pourboire"), "eau": phrases(texte, EAU, theme="eau"), "v": VERSION}
        faits, echecs = 1, 0
        assert tous["ZZ"]["pourboire"] and tous["ZZ"]["eau"], tous["ZZ"]
    else:
        pays = c.lire("pays.json", {}) or {}
        limite = time.strftime("%Y-%m-%d", time.gmtime(time.time() - RELECTURE_JOURS * 86400))
        a_faire = [k for k in pays if k in tous and (tous[k].get("v") or 1) < VERSION and not tous[k].get("sans_article")] + \
            [k for k in pays if k not in tous] + sorted((k for k in pays if k in tous and tous[k].get("date", "") < limite),
                                                              key=lambda k: tous[k].get("date", ""))
        faits = echecs = 0
        for cc in a_faire[:a.max]:
            nom = pays[cc].get("nom")
            if not nom:
                continue
            r = article(nom)
            if r is None:
                echecs += 1
                tous[cc] = {"date": jour, "sans_article": True}
                time.sleep(1)
                continue
            titre, texte = r
            tous[cc] = {"titre": titre, "url": "https://fr.wikivoyage.org/wiki/" + urllib.parse.quote(titre.replace(" ", "_")),
                        "date": jour, "pourboire": phrases(texte, POURBOIRE, theme="pourboire"), "eau": phrases(texte, EAU, theme="eau"), "v": VERSION}
            faits += 1
            time.sleep(1)  # une requête à la fois (règles d'usage des API Wikimedia)
    doc["source"] = "Wikivoyage en français (articles des pays), phrases citées telles quelles"
    doc["licence"] = "CC BY-SA 4.0"
    doc["maj"] = c.horodatage()
    c.ecrire("pourboire_eau.json", doc)
    avec_p = sum(1 for x in tous.values() if x.get("pourboire"))
    avec_e = sum(1 for x in tous.values() if x.get("eau"))
    c.journal("pourboire_eau", "ok" if faits or not echecs else "echec", pays=len(tous), releves=faits, sans_article=echecs,
              pays_pourboire=avec_p, pays_eau=avec_e, informations=avec_p + avec_e, mode="démo" if a.demo else "réel")
    print(f"Pourboire et eau : {faits} pays relus, {avec_p} avec le pourboire, {avec_e} avec l'eau du robinet.")


if __name__ == "__main__":
    main()
