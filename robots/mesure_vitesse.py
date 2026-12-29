#!/usr/bin/env python3
"""
Mesure de vitesse « téléphone en 4G » (séance « Finition et vitesse » du 29/12/2026, demande de Pablo du 28/12).

Sur le site EN LIGNE (ou une copie locale : DME_SITE=http://127.0.0.1:8000/), Chromium à 390 px, réseau 4G simulé
(4 Mbit/s descendant, 1,5 Mbit/s montant, 150 ms d'aller-retour) et processeur ralenti 2 fois, cache vide :
  - « utilisable » = la page affichée, ses scripts exécutés (DOMContentLoaded) et son contenu principal visible ;
  - « chargée » = fin du chargement (événement load) ; « au calme » = plus aucune requête pendant 0,5 s ;
  - poids au démarrage (tout ce qui est transféré jusqu'à « utilisable ») et poids total, plus gros fichiers ;
  - sur les fiches : temps d'ouverture des onglets À faire, Manger, Autour, Météo (contenu affiché) ;
  - recherche : temps entre la frappe de « Lyon » et la première suggestion.

  python3 robots/mesure_vitesse.py            # tableau Markdown sur la sortie
  python3 robots/mesure_vitesse.py --rapide   # sans ralentissement (pour comparer)
"""
import argparse, json, os, sys, time

SITE = os.environ.get("DME_SITE", "https://pablopacaut17-sudo.github.io/dix-mille-escales/")
PAGES = [
    ("Accueil", ""),
    ("Fiche grande ville (Lyon)", "villes/lyon-fr/"),
    ("Fiche grande ville (Prague)", "villes/prague-cz/"),
    ("Fiche ville moyenne (Annecy)", "villes/annecy-fr/"),
    ("Fiche petite ville (Sarlat)", "villes/sarlat-la-caneda-fr/"),
    ("Fiche petite ville (Paraty)", "villes/paraty-br/"),
    ("Fiche légère (Kakamega)", "villes/kakamega-ke/"),
    ("Fiche écrite à la main (Lisbonne)", "villes/lisbonne-pt/"),
    ("Fiche légère (Tāfuna, débordait)", "villes/tafuna-as/"),
    ("Fiche (Fresnillo, débordait)", "villes/fresnillo-mx/"),
    ("Fiche (Campinas, la plus lourde du robot Vitesse)", "villes/campinas-br/"),
    ("Fiche (Somerfield, la plus lente du robot Vitesse)", "villes/somerfield-nz/"),
    ("Page pays (France)", "pays/fr/"),
    ("Page pays (Japon)", "pays/jp/"),
    ("Destinations", "pays/"),
    ("Outils", "outils/"),
    ("Planificateur", "itineraire/"),
    ("Carnet", "carnet/"),
    ("Premier voyage", "premier-voyage/"),
    ("Archives", "archives/"),
]
ONGLETS = [("À faire", "faire"), ("Manger", "manger"), ("Autour", "autour"), ("Météo", "meteo"), ("Pratique", "pratique")]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--rapide", action="store_true")
    ap.add_argument("--json", default="")
    ap.add_argument("--pages", default="", help="chemins séparés par des virgules (sinon la liste fixe)")
    a = ap.parse_args()
    from playwright.sync_api import sync_playwright
    pages = [(c, c) for c in a.pages.split(",")] if a.pages else PAGES
    res = []
    with sync_playwright() as p:
        nav = p.chromium.launch()
        for nom, chemin in pages:
            try:
                res.append(mesurer(nav, nom, SITE + chemin, a.rapide))
            except Exception as e:
                res.append({"nom": nom, "url": SITE + chemin, "erreur": str(e)[:200]})
            r = res[-1]
            print(f"# {nom}: {json.dumps(r, ensure_ascii=False)[:600]}", file=sys.stderr, flush=True)
        nav.close()
    tableau(res, a.rapide)
    if a.json:
        open(a.json, "w").write(json.dumps(res, ensure_ascii=False, indent=1))


def mesurer(nav, nom, url, rapide):
    ctx = nav.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True, locale="fr-FR",
                          device_scale_factor=2, service_workers="block",
                          user_agent="Mozilla/5.0 (Linux; Android 14; Pixel 7) AppleWebKit/537.36 Chrome/131 Mobile Safari/537.36 mesure-vitesse")
    page = ctx.new_page()
    cdp = ctx.new_cdp_session(page)
    cdp.send("Network.enable")
    if not rapide:
        cdp.send("Network.emulateNetworkConditions", {"offline": False, "latency": 150,
                                                      "downloadThroughput": 4_000_000 / 8, "uploadThroughput": 1_500_000 / 8})
        cdp.send("Emulation.setCPUThrottlingRate", {"rate": 2})
    fichiers, erreurs = {}, []
    t0 = [0.0]

    def fin(ev):
        rid = ev["requestId"]
        if rid in fichiers:
            fichiers[rid]["ko"] = ev.get("encodedDataLength", 0) / 1024
            fichiers[rid]["t"] = time.time() - t0[0]
    cdp.on("Network.requestWillBeSent", lambda ev: fichiers.setdefault(ev["requestId"], {"url": ev["request"]["url"], "ko": 0, "t": None}))
    cdp.on("Network.loadingFinished", fin)
    page.on("console", lambda m: erreurs.append(m.text[:160]) if m.type == "error" else None)
    page.on("pageerror", lambda e: erreurs.append("JS : " + str(e)[:160]))
    t0[0] = time.time()
    page.goto(url, wait_until="domcontentloaded", timeout=60000)
    try:  # contenu principal visible : titre de la page (h1) ou, sur les fiches, la barre d'onglets
        page.wait_for_selector("h1, .og-tab", state="visible", timeout=20000)
        if "/villes/" in url:
            page.wait_for_selector(".og-tab", state="visible", timeout=20000)
    except Exception:
        pass
    utilisable = time.time() - t0[0]
    ko_demarrage = sum(f["ko"] for f in fichiers.values())
    try:
        page.wait_for_load_state("load", timeout=30000)
    except Exception:
        pass
    charge = time.time() - t0[0]
    calme = attendre_calme(page, fichiers, t0)
    perf = page.evaluate("""() => { const n = performance.getEntriesByType('navigation')[0] || {};
      const f = performance.getEntriesByName('first-contentful-paint')[0]; return {fcp: f ? f.startTime / 1000 : null,
      dcl: n.domContentLoadedEventEnd / 1000, scrollW: document.documentElement.scrollWidth}; }""")
    r = {"nom": nom, "url": url, "fcp": perf["fcp"], "dcl": perf["dcl"], "utilisable": round(utilisable, 2),
         "charge": round(charge, 2), "calme": round(calme, 2), "ko_demarrage": round(ko_demarrage), "requetes": len(fichiers),
         "ko_total": round(sum(f["ko"] for f in fichiers.values())), "deborde": perf["scrollW"] > 392}
    if "/villes/" in url:
        r["onglets"] = {}
        for nom_o, id_o in ONGLETS:
            r["onglets"][nom_o] = onglet(page, id_o, fichiers, t0)
        r["ko_total"] = round(sum(f["ko"] for f in fichiers.values()))
    if url.rstrip("/") == SITE.rstrip("/"):
        r["recherche"] = recherche(page)
    gros = sorted(fichiers.values(), key=lambda f: -f["ko"])[:8]
    r["gros"] = [f"{f['url'].replace(SITE, '/')[:90]} {f['ko']:.0f} Ko" for f in gros if f["ko"] > 15]
    r["erreurs"] = [e for e in erreurs if "relais-ia" not in e][:6]
    ctx.close()
    return r


def attendre_calme(page, fichiers, t0, maxi=25):
    n, stable = -1, 0
    while time.time() - t0[0] < maxi:
        en_cours = sum(1 for f in fichiers.values() if f["t"] is None and not f["url"].startswith("data:"))
        if len(fichiers) == n and en_cours == 0:
            stable += 1
            if stable >= 2:
                break
        else:
            stable = 0
        n = len(fichiers)
        page.wait_for_timeout(250)
    return time.time() - t0[0]


def onglet(page, id_o, fichiers, t0):
    b = page.query_selector("#tab-" + id_o)
    if not b:
        return None
    avant = sum(f["ko"] for f in fichiers.values())
    t = time.time()
    try:
        b.click()
        page.wait_for_function("""id => { const p = document.getElementById('onglet-' + id); if (!p || p.hidden) return false;
          const t = p.innerText || ''; return t.trim().length > 40 && !/Chargement|chargement en cours/.test(t.slice(0, 300)); }""",
                               arg=id_o, timeout=15000)
        d = round(time.time() - t, 2)
    except Exception:
        d = "> 15"
    page.wait_for_timeout(300)
    large = page.evaluate("() => document.documentElement.scrollWidth")
    return {"s": d, "ko": round(sum(f["ko"] for f in fichiers.values()) - avant), "deborde": large if large > 392 else 0}


def recherche(page):
    q = page.query_selector("#q, input[type=search]")
    if not q:
        return None
    t = time.time()
    try:
        q.click()
        q.type("Lyon", delay=60)
        page.wait_for_function("() => [...document.querySelectorAll('#results li, .sugg li, [role=option]')].some(e => /Lyon/.test(e.innerText))", timeout=15000)
        return round(time.time() - t - 0.24, 2)
    except Exception:
        return "> 15"


def tableau(res, rapide):
    print(f"Mesure du {time.strftime('%d/%m/%Y %H:%M', time.gmtime())} UTC — {SITE} — téléphone 390 px, "
          + ("réseau rapide" if rapide else "4G simulée (4 Mbit/s, 150 ms), processeur ÷2") + ", cache vide\n")
    print("| Page | Premier affichage | Utilisable | Chargée | Au calme | Démarrage | Total | Requêtes | Onglets (s) |")
    print("|---|---|---|---|---|---|---|---|---|")
    for r in res:
        if "erreur" in r:
            print(f"| {r['nom']} | erreur : {r['erreur'][:80]} |||||||")
            continue
        og = " ; ".join(f"{k} {v['s']}" + (f" (DÉBORDE : {v['deborde']} px)" if v.get("deborde") else "") for k, v in (r.get("onglets") or {}).items() if v)
        if r.get("recherche") is not None:
            og = f"recherche « Lyon » {r['recherche']} s"
        fcp = f"{r['fcp']:.1f} s" if r["fcp"] else "?"
        print(f"| {r['nom']} | {fcp} | {r['utilisable']:.1f} s | {r['charge']:.1f} s | {r['calme']:.1f} s | {r['ko_demarrage']} Ko | {r['ko_total']} Ko | {r['requetes']} | {og} |")
    print()
    for r in res:
        if r.get("gros") or r.get("erreurs") or r.get("deborde"):
            print(f"- **{r['nom']}** : " + ", ".join(r.get("gros", [])) + ((" — ERREURS : " + " | ".join(r["erreurs"])) if r.get("erreurs") else "")
                  + (" — DÉBORDE à 390 px" if r.get("deborde") else ""))


if __name__ == "__main__":
    main()
