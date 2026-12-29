#!/usr/bin/env python3
"""
Vérification EN LIGNE des chantiers « Urgent » (Grand chantier du 21/12/2026) : le site github.io n'est pas joignable depuis
les tâches planifiées, ce script tourne donc sur GitHub Actions (workflow diagnostic.yml) et écrit un compte rendu lisible.

Pour chaque cas : la page, la question (boîte de la fiche) ou la recherche (accueil), et les mots attendus / interdits.
Relève aussi les erreurs de console et l'état du relais IA (lecture seule : ?version=1, aucune question envoyée à l'IA).

  python3 robots/verif_en_ligne.py              # site en ligne
  DME_SITE=http://localhost:8000/ python3 robots/verif_en_ligne.py
"""
import json, os, sys, time, urllib.request

SITE = os.environ.get("DME_SITE", "https://pablopacaut17-sudo.github.io/dix-mille-escales/")
RELAIS = "https://relais-ia.pablopacaut17.workers.dev"

# (ville, question, attendus « a|b » = l'un ou l'autre, interdits)
QUESTIONS = [
    ("prague-cz", "Que faire en 2 jours ?", ["Pont Charles|pont Charles", "Vieille-Ville|Vieille Ville|Staroměstské", "Týn|Tyn", "Château|château"], []),
    ("prague-cz", "Les incontournables ?", ["Pont Charles|pont Charles", "Horloge|horloge", "Château|château"], []),
    ("prague-cz", "Que faire s'il pleut ?", ["☔|pluie|couvert"], []),
    ("prague-cz", "Que faire ce soir ?", ["soir|Soir|🌙"], []),
    ("prague-cz", "Restaurant végétarien ?", ["végétarien|végan|vegan"], ["undefined", "NaN"]),
    ("prague-cz", "Hôtel acceptant les chiens ?", ["chien"], ["undefined"]),
    ("prague-cz", "Manger pas cher ?", ["pas cher|restauration rapide|boulangerie|marché"], []),
    ("prague-cz", "Dormir pas cher ?", ["auberge|camping|maison d"], []),
    ("prague-cz", "Réserves naturelles près de Prague ?", ["réserve|parc"], []),
    ("prague-cz", "Spécialités à goûter ?", ["spécialit|Spécialit"], []),
    ("kyoto-jp", "Que faire en 2 jours ?", ["Fushimi", "Kiyomizu", "Kinkaku"], ["上堀川町"]),
    ("kyoto-jp", "Les incontournables ?", ["Fushimi", "Kiyomizu"], []),
    ("paris-fr", "Les incontournables ?", ["Eiffel", "Louvre"], ["Louis Vuitton", "Vénus de Milo"]),
]
# 29/12/2026 (journée « Dix Mille Escales », séance 1) : 20 villes variées (grandes, moyennes et petites, tous les continents) :
# incontournables très connus, itinéraire d'une journée qui ne soit pas que des musées, et les nouvelles rubriques.
INTERDITS = ["undefined", "NaN", "[object Object]", "Université pontificale"]
VILLES_20 = [
    ("prague-cz", ["Pont Charles|pont Charles", "Horloge|horloge", "Château|château"]),
    ("kyoto-jp", ["Fushimi", "Kiyomizu", "Kinkaku"]),
    ("rome-it", ["Colisée", "Trevi", "Panthéon"]),
    ("lisbonne-pt", ["Belém", "Hiéronymites|Jerónimos", "Saint-Georges|São Jorge"]),
    ("marrakech-ma", ["Koutoubia", "Jemaa", "Majorelle"]),
    ("new-york-us", ["Liberté", "Central Park", "Brooklyn"]),
    ("rio-de-janeiro-br", ["Christ", "Pain de Sucre"]),
    ("bangkok-th", ["Palais royal|Grand Palais", "Émeraude|Emeraude"]),
    ("sydney-au", ["Opéra", "Harbour Bridge"]),
    ("annecy-fr", ["Lac d'Annecy|lac d'Annecy|Lac d’Annecy", "Château|château"]),
    ("sarlat-la-caneda-fr", ["Saint-Sacerdos", "Boétie"]),
    ("essaouira-ma", ["Mogador|Skala"]),
    ("chefchaouen-ma", ["Mosquée|Mosque|Outa"]),
    ("lijiang-cn", ["Vieille Ville|vieille ville"]),
    ("hoi-an-vn", ["Pont Japonais|pont Japonais"]),
    ("savannah-us", ["Forsyth|Saint-Jean|Saint John"]),
    ("banff-ca", ["Cave and Basin|Banff"]),
    ("valparaiso-cl", ["Sotomayor|Ascensor|Baburizza"]),
    ("paraty-br", ["Igreja|Forte|Paraty"]),
    ("rotorua-nz", ["Rotorua|Pohutu"]),
]
for _s, _att in VILLES_20:
    QUESTIONS.append((_s, "Les incontournables ?", _att, INTERDITS))
    QUESTIONS.append((_s, "Que faire en 1 jour ?", ["Jour|jour|Matin|matin|Balade|balade|étape|Étape"], INTERDITS))
# Nouvelles rubriques (végétarien / végan, chiens, pas cher, parcs naturels) dans la boîte d'autres villes que Prague
for _s in ("rome-it", "new-york-us", "lisbonne-pt", "sydney-au", "annecy-fr"):
    QUESTIONS += [
        (_s, "Restaurant végétarien ?", ["végétarien|végan|vegan|Végétarien"], INTERDITS),
        (_s, "Voyager avec son chien ?", ["chien"], INTERDITS),
        (_s, "Dormir pas cher ?", ["auberge|camping|maison d|Auberge|Camping"], INTERDITS),
        (_s, "Manger pas cher ?", ["pas cher|restauration rapide|boulangerie|marché|Restauration rapide"], INTERDITS),
        (_s, "Parcs naturels près d'ici ?", ["parc|Parc|réserve|Réserve"], INTERDITS),
    ]
# 29/12/2026 (séance 2) : pourboire partout, « ville sûre », archives lisibles par la boîte à questions
QUESTIONS += [
    ("sydney-au", "Faut-il laisser un pourboire ?", ["Pourboire"], INTERDITS),
    ("moscou-ru", "Faut-il laisser un pourboire ?", ["Pourboire"], INTERDITS),
    ("edmonton-ca", "Est-ce une ville sûre ?", ["sécurité"], INTERDITS),
    ("lyon-fr", "Aéroports proches il y a une semaine ?", ["Aéroports proches|rchiv"], INTERDITS),
    ("lyon-fr", "Évolution des lignes de transport en commun ?", ["rchiv|transport"], INTERDITS),
]
RECHERCHES = [
    ("tour Eiffel", ["Tour Eiffel|tour Eiffel"]),
    ("Colisée", ["Colisée|Rome"]),
    ("Sagrada", ["Sagrada"]),
    ("paella", ["Valence"]),
    ("végétarien Prague", ["Prague"]),
    ("manger Londres", ["Londres"]),
    ("végétarien Rome", ["Rome"]),           # 29/12/2026 : nouvelles rubriques dans la recherche
    ("chien Lisbonne", ["Lisbonne"]),
    ("pas cher Prague", ["Prague"]),
    ("parc national Sydney", ["Sydney"]),
    ("Fushimi", ["Fushimi"]),
    ("pont Charles", ["Prague"]),
    # 29/12/2026 (séance 3, vérification finale demandée par Pablo)
    ("que faire à Prague en 2 jours", ["Prague"]),
    ("où manger à Lyon", ["Lyon"]),
    ("Kyoto incontournables", ["Kyoto"]),
    ("taux de change du yen il y a un mois", ["yen|Japon|change"]),
    ("restaurant avec chaise haute Lyon", ["Lyon"]),
]
PAGES = [("prague-cz", ["Itinéraires", "Autour de moi", "Végétariens, chiens et petit budget", "Parcs naturels régionaux|Parcs nationaux"]),
         ("lisbonne-pt", ["Itinéraires|incontournables"]), ("kyoto-jp", ["Itinéraires"]),
         ("rome-it", ["Itinéraires", "Végétariens, chiens et petit budget"]), ("annecy-fr", ["Itinéraires|incontournables", "Végétariens, chiens et petit budget"]),
         ("new-york-us", ["Itinéraires", "Végétariens, chiens et petit budget"])]


def ok(txt, attendus, interdits):
    manque = [a for a in attendus if not any(x in txt for x in a.split("|"))]
    trop = [x for x in interdits if x in txt]
    return manque, trop


def relais():
    out = []
    for q in ("?version=1",):
        try:
            with urllib.request.urlopen(RELAIS + q, timeout=20) as r:
                out.append(f"relais {q} : {r.status} {r.read(200)!r}")
        except Exception as e:
            out.append(f"relais {q} : ÉCHEC {e}")
    return out


def main():
    from playwright.sync_api import sync_playwright
    lignes, bons, mauvais = [], 0, 0
    lignes += relais()
    with sync_playwright() as p:
        nav = p.chromium.launch()
        for mobile in (True, False):
            ctx = nav.new_context(viewport={"width": 390, "height": 844} if mobile else {"width": 1280, "height": 900},
                                  is_mobile=mobile, has_touch=mobile, locale="fr-FR")
            page = ctx.new_page()
            erreurs = []
            page.on("console", lambda m: m.type == "error" and erreurs.append(m.text[:200]))
            page.on("pageerror", lambda e: erreurs.append("JS : " + str(e)[:200]))
            app = "téléphone" if mobile else "ordinateur"
            for slug, attendus in PAGES:
                try:
                    page.goto(SITE + f"villes/{slug}/", wait_until="domcontentloaded", timeout=60000)
                except Exception as e:
                    lignes.append(f"❌ [{app}] page {slug} : {str(e)[:120]}"); mauvais += 1; continue
                page.wait_for_timeout(2500)
                t = page.evaluate("document.body.textContent")
                m, _ = ok(t, attendus, [])
                lignes.append(f"{'✅' if not m else '❌'} [{app}] page {slug} : {'manque ' + ', '.join(m) if m else 'rubriques présentes'}")
                bons, mauvais = (bons + 1, mauvais) if not m else (bons, mauvais + 1)
                large = page.evaluate("document.documentElement.scrollWidth > window.innerWidth + 2")
                if large:
                    lignes.append(f"❌ [{app}] page {slug} : défilement horizontal")
            if mobile:
                for slug, q, att, interdits in QUESTIONS:
                  try:
                    page.goto(SITE + f"villes/{slug}/", wait_until="domcontentloaded", timeout=60000)
                    page.wait_for_selector(".q-input", timeout=20000, state="attached")
                    boite = "#questions " if page.locator("#questions .q-input").count() else ""
                    page.evaluate(f"(() => {{ const e = document.querySelector('{boite}.q-input'); e.scrollIntoView(); }})()")
                    page.fill(boite + ".q-input", q)
                    page.press(boite + ".q-input", "Enter")
                    t0, rep = time.time(), ""
                    while time.time() - t0 < 45:
                        page.wait_for_timeout(700)
                        rep = page.inner_text(boite + ".q-rep")
                        if rep.strip() and "Je cherche" not in rep and not rep.strip().endswith("…") and "Lecture" not in rep[:40]:
                            page.wait_for_timeout(1500)
                            rep = page.inner_text(boite + ".q-rep")
                            break
                    m, tr = ok(rep, att, interdits)
                    bon = not m and not tr
                    bons, mauvais = (bons + 1, mauvais) if bon else (bons, mauvais + 1)
                    lignes.append(f"{'✅' if bon else '❌'} {slug} « {q} »" + (f" manque {m}" if m else "") + (f" interdit {tr}" if tr else "")
                                  + " → " + " ".join(rep.split())[:420])
                  except Exception as e:
                    mauvais += 1
                    lignes.append(f"❌ {slug} « {q} » : {str(e).splitlines()[0][:160]}")
                page.goto(SITE, wait_until="domcontentloaded", timeout=60000)
                page.wait_for_timeout(2500)
                for q, att in RECHERCHES:
                    try:
                        page.fill("#q", "")
                        page.click("#q")
                        page.type("#q", q, delay=30)
                        page.wait_for_timeout(3500)
                        t = page.inner_text("#results")
                    except Exception as e:
                        t = f"(erreur {e})"
                    m, _ = ok(t, att, [])
                    bons, mauvais = (bons + 1, mauvais) if not m else (bons, mauvais + 1)
                    lignes.append(f"{'✅' if not m else '❌'} recherche « {q} »" + (f" manque {m}" if m else "") + " → " + " ".join(t.split())[:300])
            if mobile:  # 29/12/2026 : débordements de l'onglet « Pratique » signalés par l'Explorateur (fiches légères) : coupable exact
                for slug in ("kigali-rw", "manaus-br", "nancy-fr", "recife-br", "davenport-us", "lusaka-zm", "wolverhampton-gb", "adelaide-au"):  # + 4 villes de l'Explorateur du 29/12 à 17 h 09
                    try:
                        page.goto(SITE + f"villes/{slug}/", wait_until="domcontentloaded", timeout=60000); page.wait_for_timeout(4000)
                        tabs = page.locator(".og-tab")
                        for i in range(tabs.count()):
                            tabs.nth(i).click(); page.wait_for_timeout(700)
                            w = page.evaluate("document.documentElement.scrollWidth - window.innerWidth")
                            if w > 2:
                                cou = page.evaluate("""() => { const W = innerWidth, o = [];
                                  const dansScroll = e => { for (let p = e.parentElement; p; p = p.parentElement) { const x = getComputedStyle(p).overflowX; if (x === 'auto' || x === 'scroll' || x === 'hidden') return true; } return false; };
                                  document.querySelectorAll('body *').forEach(e => { const r = e.getBoundingClientRect();
                                    if (r.right > W + 2 && r.width > 0 && e.offsetParent !== null && !dansScroll(e)) o.push(e.tagName.toLowerCase() + (e.id ? '#' + e.id : '') + '.' + (typeof e.className === 'string' ? e.className.split(' ').join('.') : '') + ' (' + Math.round(r.left) + '→' + Math.round(r.right) + ' px) « ' + (e.textContent || '').trim().slice(0, 40) + ' »'); });
                                  return o.slice(-6); }""")
                                lignes.append(f"❌ [téléphone] débordement {slug} onglet « {tabs.nth(i).inner_text().strip()} » +{w} px : {cou}")
                                mauvais += 1
                    except Exception as e:
                        lignes.append(f"❌ débordement {slug} : {str(e)[:120]}")
            if mobile:  # « Londres › Où manger » doit ouvrir l'onglet Manger de la fiche
                try:
                    page.goto(SITE, wait_until="domcontentloaded", timeout=60000); page.wait_for_timeout(2000)
                    page.fill("#q", ""); page.click("#q"); page.type("#q", "manger Londres", delay=30); page.wait_for_timeout(3500)
                    liens = page.eval_on_selector_all("#results a", "e => e.map(a => [a.textContent.trim(), a.href])")
                    cible = next((h for t, h in liens if "manger" in t.lower() and "/villes/" in h), None)
                    if cible:
                        page.goto(cible, wait_until="domcontentloaded", timeout=60000); page.wait_for_timeout(3000)
                        actif = page.evaluate("(document.querySelector('[role=tab][aria-selected=true]') || {}).textContent || ''")
                        bon = "anger" in actif
                        bons, mauvais = (bons + 1, mauvais) if bon else (bons, mauvais + 1)
                        lignes.append(f"{'✅' if bon else '❌'} « Londres › Où manger » → {cible} : onglet ouvert « {actif.strip()[:30]} »")
                    else:
                        mauvais += 1; lignes.append(f"❌ « manger Londres » : pas de suggestion « Où manger » ({liens[:4]})")
                except Exception as e:
                    lignes.append(f"❌ « Londres › Où manger » : {e}")
            lignes.append(f"[{app}] erreurs console : {len(erreurs)}" + ("" if not erreurs else " : " + " | ".join(sorted(set(erreurs))[:8])))
            ctx.close()
        nav.close()
    lignes.insert(0, f"Vérification en ligne du {time.strftime('%d/%m/%Y %H:%M', time.gmtime())} UTC : {bons} bons, {mauvais} à revoir ({SITE})")
    print("\n".join(lignes))


if __name__ == "__main__":
    sys.exit(main())
