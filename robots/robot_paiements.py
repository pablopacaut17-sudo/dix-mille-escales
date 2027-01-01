#!/usr/bin/env python3
"""
Robot Paiements (01/01/2027, « Regard du voyageur » : « Espèces ou carte bancaire ? », 2e partie) : pour chaque pays,
comment on paie, d'après la Banque mondiale (licence CC BY 4.0) :
  - « numerique » : part des adultes (15 ans et plus) qui ont fait ou reçu un paiement numérique (carte, téléphone,
    virement) dans l'année (enquête Global Findex, un relevé tous les 3 ou 4 ans : 2011, 2014, 2017, 2021, 2024…) ;
  - « carte » : part des adultes qui ont payé un achat en magasin par carte ou téléphone (Global Findex, fin25e2) ;
  - « compte » : part des adultes qui ont un compte en banque ou de monnaie mobile (Global Findex, aussi dans les WDI) ;
  - « atm » : nombre de distributeurs de billets pour 100 000 adultes (FMI, Financial Access Survey, dans les WDI).
Les codes des indicateurs Global Findex (source 28 de l'API) sont retrouvés par leur nom à chaque passage (ils changent
d'une édition à l'autre) et notés dans le fichier ; un indicateur introuvable est simplement absent.

Sortie : paiements.json (branche donnees-base) {"pays": {"JP": {"numerique": [97.9, "2021"], "carte": [...], "compte": [...],
"atm": [...]}}, "indicateurs": {...}, "source", "licence", "maj"} ; affiché sur la fiche (Pratique, « Paiements »), dans la
boîte à questions (« faut-il des espèces à Tokyo ? », « peut-on payer par carte à Lisbonne ? »), archivé par
robot_archiveur.py (thème « paiements », lisible à une date passée sur la fiche).
Relu tous les 30 jours (les chiffres changent au plus une fois par an).

  python3 robots/robot_paiements.py            # passage normal
  python3 robots/robot_paiements.py --demo
  python3 robots/robot_paiements.py --force    # relire même si le fichier a moins de 30 jours
"""
import argparse, json, re, time
import commun as c

API = "https://api.worldbank.org/v2"
RELECTURE_JOURS = 30
ANNEE_MIN = "2014"  # chiffre plus ancien écarté
# clé -> (source de l'API, code connu ou None, motif du nom à chercher parmi les indicateurs de la source)
INDICATEURS = {
    "numerique": (28, None, r"^made or received a digital payment"),
    # 01/01/2027 (diagnostic depuis GitHub) : « fin25e2 » (Findex 2025) ; à défaut « fin3 » (carte ou téléphone, tout paiement)
    "carte": (28, None, [r"^used (a )?mobile phone or card to pay for (an )?in-?store purchase", r"^used a card or mobile phone to make payments"]),
    "compte": (2, "FX.OWN.TOTL.ZS", None),
    "atm": (2, "FB.ATM.TOTL.P5", None),
}


def lire_json(url, timeout=180):
    brut = c.http(url, timeout=timeout, delai=20)
    if not brut:
        return None
    try:
        return json.loads(brut)
    except ValueError:
        return None


_LISTES = {}


def trouver_code(source, motifs):
    """Code de l'indicateur de la source dont le nom commence par le premier motif qui trouve, total des 15 ans et plus."""
    if source not in _LISTES:
        _LISTES[source] = lire_json(f"{API}/sources/{source}/indicators?format=json&per_page=5000")
    rep = _LISTES[source]
    if not (isinstance(rep, list) and len(rep) > 1 and rep[1]):
        return None, None
    for motif in ([motifs] if isinstance(motifs, str) else motifs):
        code, nom = _choisir(rep[1], motif)
        if code:
            return code, nom
    return None, None


def _choisir(liste, motif):
    cand = []
    for x in liste:
        nom = (x.get("name") or "").strip()
        n = nom.lower()
        if not re.search(motif, n) or "% age 15+" not in n:
            continue
        # le total des adultes seulement : pas « , female », « , poorest 40% », « older adults », « rural »…
        if re.search(r", (women|men)\b", n) or re.search(r"(female|male|poorest|richest|young|older|primary|secondary|tertiary|rural|urban|in labor|out of labor|income)", n):
            continue
        cand.append((len(nom), nom, x.get("id")))
    if not cand:
        return None, None
    cand.sort()
    return cand[0][2], cand[0][1]


def serie(source, code):
    """{ISO2: [valeur arrondie, année]} : valeur la plus récente de chaque pays (agrégats écartés), ou None."""
    src = "" if source == 2 else f"&source={source}"
    for url in (f"{API}/country/all/indicator/{code}?format=json&per_page=20000&mrnev=1{src}",
                f"{API}/country/all/indicator/{code}?format=json&per_page=20000&date=2010:2027{src}"):
        rep = lire_json(url)
        if not (isinstance(rep, list) and len(rep) > 1 and rep[1]):
            continue
        res = {}
        for l in rep[1]:
            pays = (l.get("country") or {}).get("id", "")
            cc3, v, an = l.get("countryiso3code") or "", l.get("value"), str(l.get("date", ""))
            # les agrégats (« 1W », « ZH », « EU »…) n'ont pas de code ISO3 de pays ou ont un chiffre dans le code
            if v is None or len(pays) != 2 or not pays.isalpha() or len(cc3) != 3 or pays in ("EU", "XK") and cc3 != "XKX":
                continue
            if an[:4] < ANNEE_MIN:  # 01/01/2027 : distributeurs des États-Unis de 2009 au diagnostic : trop ancien pour un voyageur
                continue
            if pays not in res or an > res[pays][1]:
                res[pays] = [round(float(v), 1), an[:4]]
        if res:
            return res
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--demo", action="store_true")
    ap.add_argument("--force", action="store_true")
    a = ap.parse_args()
    doc = c.lire("paiements.json", {}) or {}
    limite = time.strftime("%Y-%m-%dT", time.gmtime(time.time() - RELECTURE_JOURS * 86400))
    if not a.demo and not a.force and doc.get("pays") and doc.get("maj", "") > limite:
        print("Paiements : relus ce mois-ci, rien à faire.")
        c.journal("paiements", "ok", pays=len(doc["pays"]), informations=0, mode="réel", note="relus il y a moins de 30 jours")
        return
    if a.demo:
        pays = {"JP": {"numerique": [97.9, "2021"], "carte": [71.3, "2024"], "compte": [98.4, "2021"], "atm": [112.4, "2022"]},
                "FR": {"numerique": [98.5, "2021"], "carte": [86.0, "2021"], "compte": [99.0, "2021"], "atm": [85.3, "2022"]},
                "PT": {"numerique": [91.9, "2021"], "carte": [70.2, "2021"], "compte": [93.2, "2021"], "atm": [158.0, "2022"]},
                "IN": {"numerique": [35.2, "2021"], "carte": [5.8, "2021"], "compte": [77.5, "2021"], "atm": [20.9, "2022"]}}
        codes = {"numerique": {"code": "demo", "nom": "Made or received a digital payment (% age 15+)"}}
    else:
        pays, codes = {}, {}
        for cle, (source, code, motif) in INDICATEURS.items():
            nom = None
            if not code:
                code, nom = trouver_code(source, motif)
                if not code:
                    print(f"Paiements : indicateur « {cle} » introuvable dans la source {source}.")
                    continue
            s = serie(source, code)
            print(f"Paiements : {cle} = {code} ({nom or 'WDI'}) : {len(s or {})} pays.")
            if not s:
                continue
            codes[cle] = {"code": code, "source": source, **({"nom": nom} if nom else {})}
            for cc, val in s.items():
                pays.setdefault(cc, {})[cle] = val
    if not pays:
        c.journal("paiements", "echec", pays=len(doc.get("pays", {})), informations=0, mode="réel")
        print("Paiements : la Banque mondiale n'a pas répondu, données précédentes gardées.")
        return
    doc = {"pays": pays, "indicateurs": codes,
           "source": "Banque mondiale : Global Findex (paiements numériques, cartes, comptes) et FMI Financial Access Survey (distributeurs), via l'API des indicateurs",
           "licence": "CC BY 4.0", "maj": c.horodatage()}
    c.ecrire("paiements.json", doc, compact=True)
    n = sum(len(x) for x in pays.values())
    c.journal("paiements", "ok", pays=len(pays), informations=n, indicateurs=sorted(codes), mode="démo" if a.demo else "réel")
    print(f"Paiements : {len(pays)} pays, {n} chiffres ({', '.join(sorted(codes))}).")


if __name__ == "__main__":
    main()
