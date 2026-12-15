#!/usr/bin/env python3
"""
Robot Vitesse et accessibilité (contrôle automatique, 15/12/2026) : sur le site EN LIGNE, sur téléphone (390 px, réseau
rapide simulé), pour l'accueil, quelques outils et un échantillon tournant de fiches :
  - poids total transféré, nombre de requêtes, temps jusqu'à l'affichage (premier contenu) et jusqu'à la fin du chargement ;
  - contraste des textes (WCAG AA : 4,5:1, 3:1 pour les grands textes), boutons et liens trop petits au doigt (< 24 px),
    images sans texte de remplacement, champs sans étiquette, page sans langue ou sans titre.

  python3 robots/robot_vitesse.py --villes 6
  python3 robots/robot_vitesse.py --demo
"""
import argparse, http.server, os, sys, tempfile, threading, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import controles_commun as cc

POIDS_MAX_KO = 2500      # page de ville sur téléphone (hors carte interactive, chargée au toucher)
TEMPS_MAX_S = 6
JS_A11Y = """() => {
  const lum = c => { const m = c.match(/[\\d.]+/g); if (!m) return null; const [r, g, b, a] = m.map(Number); if (a === 0) return null;
    const f = v => { v /= 255; return v <= .03928 ? v / 12.92 : Math.pow((v + .055) / 1.055, 2.4); }; return .2126 * f(r) + .7152 * f(g) + .0722 * f(b); };
  const fond = e => { while (e) { const c = getComputedStyle(e).backgroundColor; const m = c.match(/[\\d.]+/g); if (m && (m.length < 4 || +m[3] > .5) && getComputedStyle(e).backgroundImage === 'none') return c; if (getComputedStyle(e).backgroundImage !== 'none') return null; e = e.parentElement; } return 'rgb(255,255,255)'; };
  const vis = e => { const r = e.getBoundingClientRect(); const s = getComputedStyle(e); return r.width > 0 && r.height > 0 && s.visibility !== 'hidden' && s.display !== 'none' && +s.opacity > .3; };
  const contraste = [], petits = [], sansAlt = [], sansLabel = [];
  document.querySelectorAll('p, li, a, button, span, h1, h2, h3, label, td, summary').forEach(e => {
    if (!vis(e) || e.closest('.vh, .sr-only') || ![...e.childNodes].some(n => n.nodeType === 3 && n.textContent.trim().length > 2)) return;  // .vh : visible au clavier seulement
    const s = getComputedStyle(e), f = fond(e); if (!f) return;
    const a = lum(s.color), b = lum(f); if (a == null || b == null) return;
    const r = (Math.max(a, b) + .05) / (Math.min(a, b) + .05), taille = parseFloat(s.fontSize), gras = +s.fontWeight >= 700;
    const seuil = (taille >= 24 || (taille >= 18.6 && gras)) ? 3 : 4.5;
    if (r < seuil - .05) contraste.push(e.tagName.toLowerCase() + (e.className && typeof e.className === 'string' ? '.' + e.className.split(' ')[0] : '') + ' « ' + e.textContent.trim().slice(0, 30) + ' » ' + r.toFixed(1) + ':1');
  });
  document.querySelectorAll('button, a, input, select, summary, [role=button]').forEach(e => {
    if (!vis(e) || e.closest('.vh, .sr-only') || (e.tagName === 'INPUT' && e.closest('label'))) return;  // case à cocher : l'étiquette entière se touche
    const r = e.getBoundingClientRect();
    // liens dans une ligne de texte (crédits photo, « pages Pays ») : exemptés par le WCAG 2.5.8 ; seuls comptent les liens minuscules
    if (e.tagName === 'A' ? (r.width < 24 && r.height < 24) : (r.width < 24 || r.height < 24)) petits.push(e.tagName.toLowerCase() + ' « ' + (e.innerText || e.getAttribute('aria-label') || '').trim().slice(0, 25) + ' » ' + Math.round(r.width) + '×' + Math.round(r.height));
  });
  document.querySelectorAll('img').forEach(e => { if (vis(e) && !e.hasAttribute('alt')) sansAlt.push(e.src.split('/').pop().slice(0, 50)); });
  document.querySelectorAll('input:not([type=hidden]):not([type=submit]), select, textarea').forEach(e => {
    if (!vis(e)) return; const id = e.id; if (!(id && document.querySelector('label[for="' + id + '"]')) && !e.closest('label') && !e.getAttribute('aria-label') && !e.getAttribute('title')) sansLabel.push((e.id ? '#' + e.id : e.name || e.className || e.type));
  });
  const nav = performance.getEntriesByType('navigation')[0] || {}, fcp = (performance.getEntriesByName('first-contentful-paint')[0] || {}).startTime;
  return {contraste: [...new Set(contraste)], petits: [...new Set(petits)], sansAlt, sansLabel, lang: document.documentElement.lang, titre: document.title,
          fcp: fcp || null, fin: nav.loadEventEnd || null};
}"""


def mesurer(R, nav, url, ou):
    ctx = nav.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True, locale="fr-FR",
                          user_agent="Mozilla/5.0 (Linux; Android 14) robot-controle Mobile")
    page = ctx.new_page()
    poids, n = [0], [0]

    def compte(rq):
        try:
            s = rq.sizes()
            poids[0] += s.get("responseBodySize", 0) + s.get("responseHeadersSize", 0)
            n[0] += 1
        except Exception:
            pass
    page.on("requestfinished", compte)
    try:
        t0 = time.time()
        page.goto(url, wait_until="load", timeout=60000)
        try:
            page.wait_for_load_state("networkidle", timeout=15000)
        except Exception:
            pass
        duree = time.time() - t0
        m = page.evaluate(JS_A11Y)
    except Exception as e:
        R.probleme("grave", "Page qui ne s'ouvre pas", ou, f"{url} : {str(e)[:150]}")
        ctx.close()
        return
    R.compter("pages mesurées")
    ko = poids[0] / 1024
    R.notes.append(f"{ou} : {ko:,.0f} Ko, {n[0]} requêtes, premier affichage {(m['fcp'] or 0) / 1000:.1f} s, chargée en {duree:.1f} s".replace(",", " "))
    if ko > POIDS_MAX_KO:
        R.probleme("a_corriger", "Page trop lourde sur téléphone", ou, f"{ko:,.0f} Ko transférés ({n[0]} requêtes), au-delà de {POIDS_MAX_KO} Ko".replace(",", " "))
    if (m["fcp"] or 0) / 1000 > 3:
        R.probleme("a_surveiller", "Premier affichage lent", ou, f"{m['fcp'] / 1000:.1f} s avant le premier texte")
    if duree > TEMPS_MAX_S:
        R.probleme("a_surveiller", "Chargement complet lent", ou, f"{duree:.1f} s")
    if m["contraste"]:
        R.probleme("a_corriger", "Texte peu lisible (contraste insuffisant)", ou, " ; ".join(m["contraste"][:6]) + (f" … ({len(m['contraste'])} en tout)" if len(m["contraste"]) > 6 else ""))
    if m["petits"]:
        R.probleme("a_corriger", "Boutons ou liens trop petits au doigt (< 24 px)", ou, " ; ".join(m["petits"][:6]) + (f" … ({len(m['petits'])} en tout)" if len(m["petits"]) > 6 else ""))
    if m["sansAlt"]:
        R.probleme("a_surveiller", "Images sans texte de remplacement", ou, ", ".join(m["sansAlt"][:5]))
    if m["sansLabel"]:
        R.probleme("a_corriger", "Champs sans étiquette (lecteur d'écran)", ou, ", ".join(m["sansLabel"][:5]))
    if not m["lang"]:
        R.probleme("a_corriger", "Langue de la page non déclarée", ou, "attribut lang absent")
    if not m["titre"]:
        R.probleme("a_corriger", "Page sans titre", ou, "balise <title> vide")
    ctx.close()


def demo():
    from playwright.sync_api import sync_playwright
    d = tempfile.mkdtemp()
    open(os.path.join(d, "index.html"), "w").write('<!doctype html><html><body style="background:#fff"><p style="color:#ccc">Texte pâle illisible</p>'
                                                    '<button style="width:16px;height:16px;padding:0">x</button><img src="a.png"><input id="z"></body></html>')
    h = http.server.ThreadingHTTPServer(("127.0.0.1", 0), lambda *a: http.server.SimpleHTTPRequestHandler(*a, directory=d))
    threading.Thread(target=h.serve_forever, daemon=True).start()
    R = cc.Rapport("vitesse", "Vitesse (démo)")
    with sync_playwright() as pw:
        nav = pw.chromium.launch()
        mesurer(R, nav, f"http://127.0.0.1:{h.server_port}/index.html", "essai")
        nav.close()
    h.shutdown()
    attendus = ["Texte peu lisible (contraste insuffisant)", "Boutons ou liens trop petits au doigt (< 24 px)", "Images sans texte de remplacement",
                "Champs sans étiquette (lecteur d'écran)", "Langue de la page non déclarée", "Page sans titre"]
    trouves = {p["categorie"] for p in R.problemes}
    for a in attendus:
        print(("✅ " if a in trouves else "❌ ") + a)
    if any(a not in trouves for a in attendus):
        sys.exit(1)
    print("Démo réussie.")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--demo", action="store_true")
    ap.add_argument("--villes", type=int, default=6)
    a = ap.parse_args()
    if a.demo:
        return demo()
    from playwright.sync_api import sync_playwright
    V, P = cc.villes_et_pays()
    villes = cc.echantillon(a.villes, "vitesse", V=V, P=P)
    R = cc.Rapport("vitesse", "Vitesse et accessibilité (téléphone)")
    with sync_playwright() as pw:
        nav = pw.chromium.launch()
        for chemin, nom in [("", "Accueil"), ("outils/", "Outils"), ("itineraire/", "Planificateur d’itinéraire"), ("pays/", "Destinations")]:
            mesurer(R, nav, cc.SITE + chemin, nom)
        for v in villes:
            mesurer(R, nav, f"{cc.SITE}villes/{v['slug']}/", f"{v['nom']} ({cc.taille(v)})")
            R.villes.append(v["slug"])
        nav.close()
    cc.enregistrer(R)
    cc.issue(R, seuil=("grave",))  # vitesse et contraste : rapport seulement, issue pour les pannes


if __name__ == "__main__":
    main()
