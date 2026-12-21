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
    ("prague-cz", "Que faire en 2 jours ?", ["Pont Charles|pont Charles", "Vieille-Ville|Vieille Ville|Staroměstské", "Château|château"], []),
    ("prague-cz", "Les incontournables ?", ["Pont Charles|pont Charles", "Týn|Tyn", "Horloge|horloge"], []),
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
    ("lisbonne-pt", "Que faire en 2 jours ?", ["Jour 1|jour 1"], []),
]
RECHERCHES = [
    ("tour Eiffel", ["Tour Eiffel|tour Eiffel"]),
    ("Colisée", ["Colisée|Rome"]),
    ("Sagrada", ["Sagrada"]),
    ("paella", ["Valence"]),
    ("végétarien Prague", ["Prague"]),
    ("manger Londres", ["Londres"]),
]
PAGES = [("prague-cz", ["Itinéraires", "Autour de moi"]), ("lisbonne-pt", ["Itinéraires|incontournables"]),
         ("kyoto-jp", ["Itinéraires"])]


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
                    while time.time() - t0 < 25:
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
