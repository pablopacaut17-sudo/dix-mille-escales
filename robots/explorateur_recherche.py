#!/usr/bin/env python3
"""
Robot Explorateur, volet « recherche universelle » (15/12/2026, demande de Pablo du 14/12 : « le site doit vraiment être
vérifié »). Appelé par robot_explorateur.py, sur téléphone ET ordinateur, sur le site EN LIGNE :

  1. Accueil : tape, comme un visiteur, un lot tournant de recherches témoins (tests/recherches.json, 8 par passage),
     attend les suggestions et vérifie qu'elles existent, qu'elles contiennent ce qui est attendu, sans « undefined »,
     « NaN »… ; ouvre la première suggestion qui mène à une page et vérifie que la page s'ouvre (pas de 404, un titre).
  2. Une fiche de ville : touche l'icône « Chercher » (en-tête ou barre du bas) et vérifie qu'un champ s'ouvre et
     propose des suggestions pour « Lisbonne ».

Gratuit, sans IA ni appel payant. Essai : python3 robots/explorateur_recherche.py --demo
"""
import json, os, re, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import controles_commun as cc

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PAR_PASSAGE = 8


def temoins(n=PAR_PASSAGE, chemin=None):
    try:
        with open(chemin or os.path.join(RACINE, "tests", "recherches.json"), encoding="utf-8") as f:
            l = json.load(f)
    except (OSError, ValueError):
        return []
    if not l:
        return []
    k = int(time.time() // 10800)  # un nouveau lot toutes les 3 h : toutes les recherches passent en une journée
    return [l[(k * n + i) % len(l)] for i in range(min(n, len(l)))]


def suggestions(page, champ, liste, texte, attente=6):
    page.fill(champ, "")
    page.click(champ)
    page.type(champ, texte, delay=25)
    t0, avant = time.time(), None
    while time.time() - t0 < attente:
        page.wait_for_timeout(500)
        try:
            t = page.inner_text(liste)
        except Exception:
            t = ""
        if t.strip() and t == avant:
            return t
        avant = t
    return avant or ""


def attendu_present(texte, attendus):
    """Chaque élément de « contient » doit apparaître (« a|b » : l'un ou l'autre)."""
    manque = []
    for a in attendus:
        if not any(x in texte for x in a.split("|")):
            manque.append(a)
    return manque


def tester_recherche(R, ctx, mobile, site=None, lot=None):
    site = site or cc.SITE
    appareil = "téléphone" if mobile else "ordinateur"
    ou = f"Recherche universelle, accueil [{appareil}]"
    page = ctx.new_page()
    erreurs = []
    page.on("pageerror", lambda e: erreurs.append(str(e)[:200]))
    page.on("dialog", lambda d: d.dismiss())
    try:
        page.goto(site, wait_until="domcontentloaded", timeout=45000)
        page.wait_for_selector("#q", state="attached", timeout=15000)
    except Exception as e:
        R.probleme("grave", "Recherche de l'accueil absente", ou, str(e)[:160])
        page.close()
        return
    if not page.locator("#q").is_visible():  # sur téléphone, le champ peut être derrière l'icône « Chercher »
        for sel in ("#bb-chercher", ".top [aria-label*='hercher']", "button:has-text('Chercher')"):
            if page.locator(sel).count() and page.locator(sel).first.is_visible():
                page.locator(sel).first.click()
                page.wait_for_timeout(600)
                break
    a_ouvrir = None
    for t in (lot if lot is not None else temoins()):
        R.compter("recherches tapées")
        try:
            txt = suggestions(page, "#q", "#results", t["q"])
        except Exception as e:
            R.probleme("a_corriger", "Recherche impossible à taper", ou, f"« {t['q']} » : {str(e)[:120]}")
            continue
        net = " ".join(txt.split())
        if not net:
            R.probleme("a_corriger", "Recherche sans suggestion", ou, f"« {t['q']} » : la liste reste vide")
            continue
        for nom, extrait in cc.textes_suspects(net):
            R.probleme("a_corriger", f"Recherche : texte {nom}", ou, f"« {t['q']} » → {extrait}")
        manque = attendu_present(net, t.get("contient", []))
        if manque:
            R.probleme("a_corriger", "Recherche : suggestion attendue absente", ou, f"« {t['q']} » devrait proposer {', '.join(manque)} → « {net[:160]} »")
        if a_ouvrir is None:
            try:
                h = page.eval_on_selector("#results a[data-i]:not([data-question])", "a => a.href")
                if h and not h.endswith("#") and "#question" not in h:
                    a_ouvrir = (t["q"], h)
            except Exception:
                pass
    # la première suggestion menant à une page : elle doit s'ouvrir
    if a_ouvrir:
        R.compter("suggestions ouvertes")
        try:
            rep = page.goto(a_ouvrir[1], wait_until="domcontentloaded", timeout=45000)
            page.wait_for_timeout(1500)
            titre = page.evaluate("() => (document.querySelector('h1') || {innerText: ''}).innerText.trim()")
            if (rep and rep.status >= 400) or not titre:
                R.probleme("grave" if rep and rep.status == 404 else "a_corriger", "Recherche : la suggestion mène à une page cassée", ou,
                           f"« {a_ouvrir[0]} » → {a_ouvrir[1]} ({rep.status if rep else '?'}, titre « {titre[:40]} »)")
        except Exception as e:
            R.probleme("a_corriger", "Recherche : la suggestion ne s'ouvre pas", ou, f"« {a_ouvrir[0]} » → {a_ouvrir[1]} : {str(e)[:100]}")
    for x in sorted(set(erreurs))[:3]:
        R.probleme("a_corriger", "Erreur JavaScript pendant la recherche", ou, x)
    page.close()


def tester_icone(R, ctx, mobile, url_fiche, nom):
    """Icône « Chercher » d'une fiche : un champ doit s'ouvrir et proposer des suggestions."""
    appareil = "téléphone" if mobile else "ordinateur"
    ou = f"Icône « Chercher » sur la fiche {nom} [{appareil}]"
    page = ctx.new_page()
    page.on("dialog", lambda d: d.dismiss())
    try:
        page.goto(url_fiche, wait_until="domcontentloaded", timeout=45000)
        page.wait_for_timeout(2500)
        bouton = None
        for sel in ("#bb-chercher", ".top button[aria-label*='hercher']", ".top a[aria-label*='hercher']", "header button:has-text('Chercher')"):
            loc = page.locator(sel)
            if loc.count() and loc.first.is_visible():
                bouton = loc.first
                break
        if bouton is None and page.locator("#q").count() and page.locator("#q").first.is_visible():
            # 15/12/2026 : sur ordinateur, le champ de recherche est affiché directement dans l'en-tête (pas d'icône à toucher) :
            # ce n'était pas un défaut (fausse alerte « icône introuvable » sur Poções) ; on vérifie le champ lui-même.
            bouton = page.locator("#q").first
        if bouton is None:
            R.probleme("a_surveiller", "Icône « Chercher » introuvable", ou, "ni #bb-chercher ni bouton « Chercher » visible dans l'en-tête")
            return
        R.compter("icônes « Chercher » touchées")
        bouton.click()
        page.wait_for_timeout(1000)
        champ = page.evaluate("""() => { const a = document.activeElement;
            const ok = a && a.tagName === 'INPUT' ? a : [...document.querySelectorAll('#q, .q-input')].find(e => e.getBoundingClientRect().height > 0);
            if (!ok) return null; if (!ok.id) ok.id = 'robot-champ'; return '#' + ok.id; }""")
        if not champ:
            R.probleme("a_corriger", "Icône « Chercher » qui n'ouvre pas de champ", ou, "aucun champ de recherche visible après le clic")
            return
        liste = "#results" if champ == "#q" else f"{champ} ~ .rch-liste"
        txt = suggestions(page, champ, liste, "Lisbonne")
        if "Lisbonne" not in txt:
            R.probleme("a_corriger", "Icône « Chercher » : pas de suggestion", ou, f"« Lisbonne » tapé dans {champ} → « {' '.join(txt.split())[:120]} »")
    except Exception as e:
        R.probleme("a_surveiller", "Icône « Chercher » impossible à essayer", ou, str(e)[:150])
    finally:
        page.close()


# ------------------------------------------------------------------ démo
DEMO = """<!doctype html><html><body data-root="/"><h1>Accueil</h1><input id="q"><ul id="results"></ul>
<script>
document.getElementById('q').addEventListener('input', function (e) {
  var v = e.target.value.toLowerCase(), r = document.getElementById('results');
  if (v.indexOf('lisb') === 0) r.innerHTML = '<li><a data-i="0" href="/absente/">Lisbonne undefined</a></li>';
  else if (v.indexOf('tok') === 0) r.innerHTML = '<li><a data-i="0" href="/kyoto/">Kyoto</a></li>';
  else r.innerHTML = '';
});
</script></body></html>"""


def demo():
    from playwright.sync_api import sync_playwright
    R = cc.Rapport("explorateur", "Recherche (démo)")
    lot = [{"q": "Lisbonne", "contient": ["Lisbonne"]}, {"q": "tokio", "contient": ["Tokyo"]}, {"q": "xyz", "contient": ["Poser"]}]
    with sync_playwright() as pw:
        nav = pw.chromium.launch()
        ctx = nav.new_context()
        ctx.route("http://demo.invalid/**", lambda route: route.fulfill(status=200, content_type="text/html", body=DEMO)
                  if route.request.url.rstrip("/") == "http://demo.invalid" else route.fulfill(status=404, body="absent"))
        tester_recherche(R, ctx, False, site="http://demo.invalid/", lot=lot)
        nav.close()
    attendus = ["Recherche : texte « undefined »", "Recherche : suggestion attendue absente", "Recherche sans suggestion",
                "Recherche : la suggestion mène à une page cassée"]
    trouves = {p["categorie"] for p in R.problemes}
    for a in attendus:
        print(("✅ " if a in trouves else "❌ ") + a)
    if any(a not in trouves for a in attendus):
        sys.exit(1)
    print("Démo réussie : chaque défaut de la recherche est trouvé.")


if __name__ == "__main__":
    if "--demo" in sys.argv:
        demo()
    else:
        print("Volet du robot Explorateur : lancer robots/robot_explorateur.py (ou --demo ici).")
