#!/usr/bin/env python3
"""
Essai de l'application hors ligne sur le site EN LIGNE (séance « Finition et vitesse » du 29/12/2026).
Chromium à 390 px, service worker autorisé, puis réseau coupé (context.set_offline) :
  accueil, recherche, ville déjà vue (bandeau « données du … »), ville jamais vue (message clair), ville gardée avec
  « Garder hors ligne » (et sa sous-page), carnet (place utilisée), retour en ligne, version du service worker.
  python3 robots/essai_hors_ligne.py           (DME_SITE=… pour une copie locale)
"""
import os, sys

SITE = os.environ.get("DME_SITE", "https://pablopacaut17-sudo.github.io/dix-mille-escales/")
VUE, GARDEE, JAMAIS = [f"villes/{x}/" for x in os.environ.get("DME_VILLES", "lyon-fr,annecy-fr,nantes-fr").split(",")]
bons, mauvais = [], []


def ok(cond, quoi):
    (bons if cond else mauvais).append(quoi)
    print(("OK  " if cond else "NON ") + quoi, flush=True)


def main():
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        nav = p.chromium.launch()
        ctx = nav.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True, locale="fr-FR")
        page = ctx.new_page()
        erreurs = []
        page.on("pageerror", lambda e: erreurs.append(str(e)[:150]))
        page.goto(SITE, wait_until="load", timeout=60000)
        page.wait_for_function("() => navigator.serviceWorker && navigator.serviceWorker.ready.then(() => true)", timeout=30000)
        page.reload(wait_until="load")
        ok(page.evaluate("() => !!navigator.serviceWorker.controller"), "service worker actif sur l'accueil")
        version = page.evaluate("""() => new Promise(r => { navigator.serviceWorker.addEventListener('message', e => e.data.version && r(e.data.version));
            navigator.serviceWorker.controller.postMessage({version: 1}); setTimeout(() => r(''), 4000); })""")
        ok(bool(version) and version != "__VERSION__", f"version du service worker : {version}")
        man = page.evaluate("() => fetch(document.querySelector('link[rel=manifest]').href).then(r => r.json())")
        tailles = " ".join(i.get("sizes", "") + ("/" + i["purpose"] if i.get("purpose") else "") for i in man.get("icons", []))
        ok(man.get("display") == "standalone" and "192x192" in tailles and "512x512" in tailles and "maskable" in tailles,
           f"manifest : start_url {man.get('start_url')}, scope {man.get('scope')}, display {man.get('display')}, icônes {tailles}")
        page.wait_for_timeout(6000)  # coquille gardée à l'installation (index de recherche compris)
        # Une ville vue, une ville gardée exprès
        page.goto(SITE + VUE, wait_until="load", timeout=60000)
        page.wait_for_timeout(4000)
        ok(page.evaluate("() => !!navigator.serviceWorker.controller"), "service worker actif sur une fiche")
        page.goto(SITE + GARDEE, wait_until="load", timeout=60000)
        page.wait_for_timeout(2500)
        b = page.query_selector(".carnet-garder")
        ok(bool(b), "bouton « Garder hors ligne » sur la fiche")
        if b:
            b.click()
            page.wait_for_timeout(12000)
            ok("Gard" in (b.inner_text() or ""), "après le toucher : " + b.inner_text())
        page.goto(SITE + os.environ.get("DME_PAYS", "pays/fr/"), wait_until="load", timeout=60000)
        page.wait_for_timeout(2500)
        ok(bool(page.query_selector(".carnet-garder")), "bouton « Garder hors ligne » sur la page pays")
        page.goto(SITE + "carnet/", wait_until="load", timeout=60000)
        page.wait_for_timeout(3000)
        t = page.inner_text("body")
        ok("Hors ligne" in t and ("Mo" in t or "Ko" in t) and "Tout oublier" in t, "carnet : section Hors ligne, place utilisée, « Tout oublier »")
        # Réseau coupé
        ctx.set_offline(True)
        for quoi, chemin, attendu in [("accueil", "", None), ("ville déjà vue", VUE, "données du"), ("ville gardée", GARDEE, "données du"),
                                      ("carnet", "carnet/", None), ("ville jamais vue", JAMAIS, "Pas de connexion")]:
            try:
                page.goto(SITE + chemin, wait_until="load", timeout=20000)
                page.wait_for_timeout(2500)
                t = page.inner_text("body")
                if attendu:
                    ok(attendu in t, f"sans réseau, {quoi} : « {attendu} » affiché")
                else:
                    ok(len(t) > 300 and "Pas de connexion" not in t, f"sans réseau, {quoi} s'ouvre ({len(t)} caractères)")
                if chemin == GARDEE:
                    og = page.query_selector("#tab-manger")
                    if og:
                        og.click(); page.wait_for_timeout(1500)
                        ok(len(page.inner_text("#onglet-manger")) > 100, "sans réseau, onglet Manger de la ville gardée rempli")
                if chemin == "":
                    q = page.query_selector("#q, input[type=search]")
                    if q:
                        q.click(); q.type("Lyon", delay=50); page.wait_for_timeout(2500)
                        ok("Lyon" in page.inner_text("body"), "sans réseau, la recherche propose Lyon")
            except Exception as e:
                ok(False, f"sans réseau, {quoi} : {str(e)[:120]}")
        ctx.set_offline(False)
        page.goto(SITE + JAMAIS, wait_until="load", timeout=60000)
        ok("Pas de connexion" not in page.inner_text("body"), "retour du réseau : la ville jamais vue s'affiche")
        ok(not erreurs, "aucune erreur JavaScript" + (" : " + " | ".join(erreurs[:4]) if erreurs else ""))
        nav.close()
    print(f"\n{len(bons)} bons, {len(mauvais)} à revoir")


if __name__ == "__main__":
    main()
