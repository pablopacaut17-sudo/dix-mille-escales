#!/usr/bin/env python3
"""
Robot Explorateur (contrôle automatique, 15/12/2026) : il visite le site EN LIGNE comme un voyageur, sur téléphone
(390 px) ET sur ordinateur (1280 px), et clique partout.

Pages : accueil (recherche, boîte à questions, carte du monde), outils (itinéraire, où partir, comparer, trajets,
préparer, carnet), pages pays, et un échantillon tournant de fiches de villes (grandes, moyennes, petites, tous les
continents ; les villes jamais visitées d'abord : controles/couverture.json).
Sur chaque page : erreurs JavaScript et console, requêtes en échec, fiche qui ne s'ouvre pas, bloc vide, chargement
qui ne finit pas, « undefined » / « NaN » / « null » / « [object Object] », débordement horizontal sur téléphone ;
puis chaque onglet, chaque section repliable, la carte interactive, « Autour de moi » (position simulée au centre
de la ville), les boutons (un bouton qui ne change rien est noté) et les liens internes (404).

  pip install playwright && python3 -m playwright install --with-deps chromium
  python3 robots/robot_explorateur.py --villes 8
  python3 robots/robot_explorateur.py --demo      # pages d'essai fabriquées avec des défauts : chacun doit être trouvé
"""
import argparse, http.server, json, os, re, sys, threading, time, urllib.parse, urllib.request
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import controles_commun as cc

TEL = {"viewport": {"width": 390, "height": 844}, "is_mobile": True, "has_touch": True, "device_scale_factor": 2,
       "user_agent": "Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126 Mobile Safari/537.36 robot-controle"}
PC = {"viewport": {"width": 1280, "height": 900}, "user_agent": "Mozilla/5.0 (X11; Linux x86_64) Chrome/126 Safari/537.36 robot-controle"}
# « Failed to load resource … 4xx » : déjà noté avec son adresse dans « Fichier introuvable » (15/12/2026, évite les doublons sans adresse)
IGNORER_CONSOLE = re.compile(r"favicon|Failed to load resource: the server responded with a status of 4\d\d|Failed to load resource.*(openfreemap|tile|wikimedia|commons|googletagmanager)|ERR_BLOCKED|net::ERR_ABORTED|Service ?Worker|sw\.js|"
                             r"third-party cookie|Permissions policy|DecompressionStream", re.I)
IGNORER_REQ = re.compile(r"openfreemap|tile|wikimedia|commons\.|unpkg|jsdelivr|fonts\.g|basemaps|arcgis|openstreetmap|open-meteo|google", re.I)
VUS_LIENS = {}


# ------------------------------------------------------------------ outils navigateur
JS_ETAT = """() => {
  // 15/12/2026 : les rubriques des onglets ont « content-visibility:auto » ; hors écran, leur texte n'est pas rendu et innerText
  // les voyait vides (231 fausses alertes « Bloc vide » au premier passage) et y ratait les undefined / NaN. On force leur rendu.
  if (!document.getElementById('robot-cv')) { const st = document.createElement('style'); st.id = 'robot-cv';
    st.textContent = '.og-panel > section, .og-panneau > section{content-visibility:visible!important}'; document.head.appendChild(st); }
  const vis = e => { const r = e.getBoundingClientRect(); const s = getComputedStyle(e); return r.width > 0 && r.height > 0 && s.visibility !== 'hidden' && s.display !== 'none'; };
  const vides = [];
  document.querySelectorAll('section.block, .og-panneau > section, .q-rep, .o-res').forEach(s => {
    if (!vis(s)) return;
    const t = s.innerText.replace(s.querySelector('h2,h3') ? s.querySelector('h2,h3').innerText : '', '').trim();
    // rubrique repliée en accordéon (« og-replie », onglet « Plus » sur téléphone) : seul le titre se voit, on juge le contenu caché
    const tc = (s.textContent || '').replace(s.querySelector('h2,h3') ? s.querySelector('h2,h3').textContent : '', '').trim();
    if (t.length < 8 && tc.length < 8 && !s.querySelector('img,canvas,svg,iframe,input,select,button') && !s.matches('.q-rep,.o-res')) vides.push((s.id ? '#' + s.id : s.className) + ' « ' + (s.querySelector('h2,h3') || {innerText: ''}).innerText.slice(0, 60) + ' »');
  });
  const charge = [];
  document.querySelectorAll('body *').forEach(e => {
    if (e.children.length || !vis(e)) return;
    const t = (e.textContent || '').trim();
    if (/^(Chargement|Je cherche|Lecture )[^.]{0,60}…$/.test(t) || e.matches('.sk')) charge.push(t || e.className);
  });
  const W = document.documentElement.clientWidth, deb = [];
  // 29/12/2026 (séance 3) : les éléments fixés à l'écran (barre du bas, « haut de page ») suivent la largeur élargie : ils ne sont pas la cause
  const dansBande = e => { if (/fixed|sticky/.test(getComputedStyle(e).position)) return true; for (let p = e.parentElement; p && p !== document.body; p = p.parentElement) { const cs = getComputedStyle(p), x = cs.overflowX; if (x === 'auto' || x === 'scroll' || x === 'hidden' || x === 'clip' || /fixed|sticky/.test(cs.position)) return true; } return false; };
  if (document.documentElement.scrollWidth > W + 2) {
    document.querySelectorAll('body *').forEach(e => {
      const r = e.getBoundingClientRect();
      // 29/12/2026 (séance 3) : un élément rangé dans une bande qui défile (overflow calculé, ex. .carnet-btns, .og-sous) ne
      // fait pas déborder la page ; on l'écartait seulement par sa classe, et le vrai coupable n'apparaissait pas dans les 4 cités
      if (r.right > W + 2 && r.width > 0 && vis(e) && !e.closest('.og-tabs,.table-scroll,pre,.maplibregl-map,[style*="overflow"]') && !dansBande(e))
        deb.push(e.tagName.toLowerCase() + (e.id ? '#' + e.id : '') + (e.className && typeof e.className === 'string' ? '.' + e.className.split(' ')[0] : '') + ' (' + Math.round(r.right) + ' px' + (e.children.length ? '' : ' « ' + (e.textContent || '').trim().slice(0, 30) + ' »') + ')');
    });
    // 01/01/2027 (Cornebarrieu, « ? ») : aucun coupable hors bandes → on nomme quand même les plus larges, avec leur parent
    if (!deb.length) document.querySelectorAll('body *').forEach(e => {
      const r = e.getBoundingClientRect();
      if (r.right > W + 2 && r.width > 0 && vis(e) && !/fixed|sticky/.test(getComputedStyle(e).position)) {
        const p = e.parentElement, nom = x => x ? x.tagName.toLowerCase() + (x.id ? '#' + x.id : '') + (x.className && typeof x.className === 'string' ? '.' + x.className.split(' ')[0] : '') : '';
        deb.push(nom(e) + ' dans ' + nom(p) + ' (' + Math.round(r.right) + ' px, ' + getComputedStyle(e).position + (e.children.length ? '' : ' « ' + (e.textContent || '').trim().slice(0, 30) + ' »') + ')');
      }
    });
    if (!deb.length) deb.push('aucun élément visible : pseudo-élément ou marge négative (largeur ' + document.documentElement.scrollWidth + ' px)');
  }
  return {texte: document.body ? document.body.innerText : '', vides, charge: charge.slice(0, 5), deborde: document.documentElement.scrollWidth - W, deb: deb.slice(-4),
          titre: (document.querySelector('h1') || {innerText: ''}).innerText};
}"""

JS_OBS = """() => { window.__mut = 0; if (!window.__obs) { window.__obs = new MutationObserver(m => { window.__mut += m.length; });
  window.__obs.observe(document.documentElement, {subtree: true, childList: true, attributes: true, characterData: true}); } return true; }"""


def etat(page):
    try:
        return page.evaluate(JS_ETAT)
    except Exception as e:
        return {"texte": "", "vides": [], "charge": [], "deborde": 0, "deb": [], "titre": "", "erreur": str(e)}


def verifier_etat(R, ou, e, mobile, contexte=""):
    for nom, extrait in cc.textes_suspects(e["texte"]):
        R.probleme("a_corriger", f"Texte {nom} affiché", ou, f"{contexte}« …{extrait}… »")
    for v in e["vides"][:4]:
        R.probleme("a_corriger", "Bloc vide", ou, f"{contexte}{v}")
    if mobile and e["deborde"] > 4:
        R.probleme("a_corriger", "Débordement sur téléphone (390 px)", ou, f"{contexte}la page dépasse de {e['deborde']} px : {', '.join(e['deb']) or '?'}")


def attendre_calme(page, max_ms=8000):
    t0 = time.time()
    try:
        page.wait_for_load_state("networkidle", timeout=max_ms)
    except Exception:
        pass
    return time.time() - t0


def mutations(page):
    try:
        return page.evaluate("() => window.__mut || 0")
    except Exception:
        return -1


# ------------------------------------------------------------------ visite d'une page
def visiter(R, ctx, url, ou, mobile, ville=None, budget=110):
    t_debut = time.time()
    page = ctx.new_page()
    console, req_ko = [], []
    page.on("pageerror", lambda e: console.append("Erreur JavaScript : " + str(e)[:200]))
    # 21/12/2026 : le relais IA (Cloudflare, hors du site) répond 502 depuis que les crédits API sont épuisés (19/12) : il reste
    # signalé « à surveiller » (requête en échec ci-dessous), pas comme une erreur du site
    page.on("console", lambda m: console.append("Console : " + m.text[:200]) if m.type == "error" and not IGNORER_CONSOLE.search(m.text)
            and "relais-ia" not in str((m.location or {}).get("url", "")) else None)
    page.on("response", lambda r: req_ko.append(f"{r.status} {r.url}") if r.status >= 400 and not IGNORER_REQ.search(r.url) and "favicon" not in r.url else None)
    DIALOGUES = [0]  # 15/12/2026 : une fenêtre de saisie (ex. « Signaler une erreur ») est une vraie réaction du bouton
    page.on("dialog", lambda d: (DIALOGUES.__setitem__(0, DIALOGUES[0] + 1), d.dismiss()))
    appareil = "téléphone" if mobile else "ordinateur"
    ou = f"{ou} [{appareil}]"
    try:
        t0 = time.time()
        rep = page.goto(url, wait_until="domcontentloaded", timeout=45000)
        statut = rep.status if rep else 0
    except Exception as e:
        R.probleme("grave", "Page qui ne s'ouvre pas", ou, f"{url} : {str(e)[:150]}")
        page.close()
        return
    if statut >= 400:
        R.probleme("grave", "Page qui ne s'ouvre pas", ou, f"{url} : erreur {statut}")
        page.close()
        return
    attendre_calme(page, 12000)
    page.wait_for_timeout(1500)
    R.compter("pages visitées")
    e = etat(page)
    duree = time.time() - t0
    if duree > 20:
        R.probleme("a_surveiller", "Chargement lent", ou, f"{duree:.0f} s avant la fin du chargement")
    if ville and ("pas pu être chargée" in e["texte"] or not e["titre"].strip()):
        R.probleme("grave", "Fiche qui ne s'ouvre pas", ou, f"{url} : « {e['texte'][:160].strip()} »")
        page.close()
        return
    if e["charge"]:
        page.wait_for_timeout(8000)
        e = etat(page)
        if e["charge"]:
            # 15/12/2026 : « Itinéraires » et « Autour de moi » ne se chargent qu'une fois à l'écran (IntersectionObserver) :
            # on fait défiler jusqu'à chaque squelette restant avant de conclure (16 fausses alertes au premier passage).
            try:
                for _ in range(3):
                    if not page.evaluate("() => { const s = [...document.querySelectorAll('.sk')].find(e => e.getBoundingClientRect().height > 0); if (s) s.scrollIntoView({block: 'center'}); return !!s; }"):
                        break
                    page.wait_for_timeout(6000)
            except Exception:
                pass
            e = etat(page)
        if e["charge"]:
            R.probleme("a_corriger", "Chargement qui ne finit pas", ou, f"encore affiché après 20 s : {', '.join(e['charge'][:3])}")
    verifier_etat(R, ou, e, mobile)
    page.evaluate(JS_OBS)

    # onglets
    onglets = page.locator(".og-tab")
    n = min(onglets.count(), 10)
    for i in range(n):
        if time.time() - t_debut > budget:
            break
        o = onglets.nth(i)
        try:
            nom = o.inner_text().split("\n")[0].strip()
            o.scroll_into_view_if_needed(timeout=3000)
            o.click(timeout=4000)
            page.wait_for_timeout(700)
            R.compter("onglets cliqués")
            if o.get_attribute("aria-selected") != "true":
                R.probleme("a_corriger", "Onglet qui ne s'ouvre pas", ou, f"onglet « {nom} » : il ne devient pas actif au toucher")
            e2 = etat(page)
            verifier_etat(R, ou, e2, mobile, f"onglet « {nom} » : ")
        except Exception as x:
            R.probleme("a_corriger", "Onglet impossible à toucher", ou, f"onglet n° {i + 1} : {str(x)[:120]}")

    # sections repliables
    resumes = page.query_selector_all("details:not([open]) > summary")  # poignées fixes : le sélecteur ne vaut plus une fois ouvert
    vus = 0
    for s in resumes[:40]:
        if time.time() - t_debut > budget:
            break
        try:
            if not s.is_visible():
                continue
            nom = s.inner_text()[:50].strip()
            s.click(timeout=3000)
            page.wait_for_timeout(250)
            vus += 1
            contenu = s.evaluate("el => { const d = el.parentElement; return d.open ? d.innerText.replace(el.innerText, '').trim().length : -1; }")
            if contenu == -1:
                R.probleme("a_corriger", "Section repliable qui ne s'ouvre pas", ou, f"« {nom} »")
            elif contenu < 5:
                R.probleme("a_corriger", "Section repliable vide", ou, f"« {nom} » s'ouvre sur un contenu vide")
        except Exception:
            pass
    R.compter("sections repliables ouvertes", vus)

    # carte interactive
    if time.time() - t_debut < budget:
        try:
            b = page.locator("button, summary, a").filter(has_text=re.compile(r"carte interactive|Ouvrir la carte|Voir la carte", re.I))
            if b.count() and b.first.is_visible():
                b.first.scroll_into_view_if_needed(timeout=3000)
                b.first.click(timeout=4000)
                R.compter("cartes ouvertes")
                try:
                    page.wait_for_selector("canvas.maplibregl-canvas, .leaflet-container, .maplibregl-map canvas", state="visible", timeout=25000)
                except Exception:
                    R.probleme("a_corriger", "Carte qui ne s'affiche pas", ou, "« Ouvrir la carte » touché : aucune carte affichée après 25 s")
        except Exception:
            pass

    # Autour de moi (position simulée au centre de la ville)
    if ville and time.time() - t_debut < budget:
        try:
            am = page.locator("#autour-moi .am-geo")
            if am.count():
                t = page.locator(".og-tab").filter(has_text="Autour")
                if t.count():
                    t.first.click(timeout=3000)
                am.first.scroll_into_view_if_needed(timeout=3000)
                am.first.click(timeout=4000)
                R.compter("« Autour de moi » essayés")
                txt = ""
                for _ in range(20):
                    page.wait_for_timeout(1000)
                    txt = page.locator("#autour-moi .am-rep").inner_text()
                    if len(txt.strip()) > 40 and "…" not in txt[-3:]:
                        break
                if len(txt.strip()) < 40:
                    R.probleme("grave", "« Autour de moi » sans réponse", ou, f"position simulée au centre de {ville['nom']} : rien après 20 s")
                else:
                    for nom, extrait in cc.textes_suspects(txt):
                        R.probleme("a_corriger", f"« Autour de moi » : {nom}", ou, extrait)
                    if re.search(r"n’est pas disponible|aucun lieu|rien trouvé", txt, re.I) and (ville.get("population") or 0) > 200000:
                        R.probleme("a_corriger", "« Autour de moi » vide dans une grande ville", ou, txt[:200])
                    trop = [int(m) for m in re.findall(r"(\d+)\s*min(?:utes)? (?:de marche|à pied)", txt) if int(m) > 60]
                    if trop:
                        R.probleme("a_surveiller", "« Autour de moi » : lieux trop loin à pied", ou, f"{max(trop)} min de marche dans un rayon de 1 km")
        except Exception as x:
            R.probleme("a_surveiller", "« Autour de moi » impossible à essayer", ou, str(x)[:150])

    # boutons : un bouton qui ne change rien
    if time.time() - t_debut < budget:
        boutons = page.locator("main button:visible, .og-panneau button:visible, section button:visible")
        essais = 0
        for i in range(min(boutons.count(), 30)):
            if time.time() - t_debut > budget or essais >= 15:
                break
            b = boutons.nth(i)
            try:
                if b.get_attribute("type") == "submit" or b.is_disabled() or b.evaluate("e => !!e.closest('.og-tabs, #autour-moi, form')"):
                    continue
                nom = (b.inner_text() or b.get_attribute("aria-label") or "?").strip()[:40]
                avant, url_avant, pages_avant, dial_avant = mutations(page), page.url, len(ctx.pages), DIALOGUES[0]
                b.scroll_into_view_if_needed(timeout=2000)
                b.click(timeout=3000)
                page.wait_for_timeout(900)
                essais += 1
                if mutations(page) == avant and page.url == url_avant and len(ctx.pages) == pages_avant and DIALOGUES[0] == dial_avant:
                    R.probleme("a_surveiller", "Bouton qui ne fait rien", ou, f"« {nom} » touché : rien ne change sur la page")
                for p in ctx.pages[pages_avant:]:
                    p.close()
                if page.url != url_avant:
                    page.go_back(timeout=20000)
                    page.wait_for_timeout(800)
                    page.evaluate(JS_OBS)
            except Exception:
                pass
        R.compter("boutons touchés", essais)

    # liens internes
    try:
        liens = page.evaluate("() => [...document.querySelectorAll('a[href]')].map(a => a.href)")
    except Exception:
        liens = []
    base = urllib.parse.urlparse(cc.SITE)
    for l in liens:
        u = urllib.parse.urlparse(l)
        if u.netloc == base.netloc and u.path.startswith(base.path) and u.scheme.startswith("http"):
            VUS_LIENS.setdefault(urllib.parse.urlunparse(u._replace(fragment="", query="")), ou)

    for c in sorted(set(console))[:6]:
        R.probleme("a_corriger", "Erreur JavaScript ou console", ou, c)
    for r_ in sorted(set(req_ko))[:6]:
        R.probleme("a_corriger" if "/dix-mille-escales/" in r_ else "a_surveiller", "Fichier introuvable (requête en échec)", ou, r_)
    page.close()


# ------------------------------------------------------------------ boîte à questions et outils
def tester_boite(R, ctx, mobile):
    ou = f"Accueil, boîte à questions [{'téléphone' if mobile else 'ordinateur'}]"
    page = ctx.new_page()
    try:
        page.goto(cc.SITE, wait_until="domcontentloaded", timeout=45000)
        attendre_calme(page)
        rep = ""
        for q in ("Quel temps fait-il à Lyon en avril ?", "faut-il un visa pour le Japon ?"):
            page.fill(".q-input", q)
            page.press(".q-input", "Enter")
            for _ in range(25):
                page.wait_for_timeout(800)
                rep = page.inner_text(".q-rep").strip()
                if rep and "Je cherche" not in rep and not rep.endswith("…"):
                    break
            R.compter("questions de l'accueil")
            if len(rep) < 30:
                R.probleme("grave", "Boîte à questions cassée", ou, f"« {q} » : pas de réponse après 20 s")
            for nom, extrait in cc.textes_suspects(rep):
                R.probleme("a_corriger", f"Boîte à questions : {nom}", ou, f"« {q} » → {extrait}")
        if rep and "lyon" not in page.inner_text(".q-rep").lower() and "japon" not in rep.lower():
            R.probleme("grave", "Boîte à questions : réponse à côté", ou, f"« faut-il un visa pour le Japon ? » → « {rep[:160]} »")
    except Exception as e:
        R.probleme("grave", "Boîte à questions cassée", ou, str(e)[:200])
    page.close()


def choisir(page, sel, nom):
    page.fill(sel, "")
    page.type(sel, nom, delay=40)
    page.wait_for_timeout(1500)
    page.press(sel, "Enter")
    page.wait_for_timeout(500)


def tester_outils(R, ctx, mobile):
    app = "téléphone" if mobile else "ordinateur"
    essais = [("itineraire", "Planificateur d’itinéraire", [("#itin-q", "Lyon"), ("#itin-q", "Marseille"), ("#itin-q", "Nice")], "#itin .o-go", "#itin-res"),
              ("ou-partir", "Où partir ?", [], "#op .o-go", "#op-res"),
              ("comparer", "Comparer des villes", [("#cmp-q", "Rome"), ("#cmp-q", "Lisbonne")], None, "#cmp-res"),
              ("trajets", "Comparateur de trajets", [("#tj-a", "Paris"), ("#tj-b", "Bordeaux")], None, "#tj-res")]
    for chemin, nom, saisies, bouton, res in essais:
        ou = f"Outil « {nom} » [{app}]"
        page = ctx.new_page()
        erreurs = []
        page.on("pageerror", lambda e: erreurs.append(str(e)[:200]))
        try:
            page.goto(cc.SITE + chemin + "/", wait_until="domcontentloaded", timeout=45000)
            attendre_calme(page)
            for sel, v in saisies:
                choisir(page, sel, v)
            if bouton:
                page.click(bouton, timeout=5000)
            txt = ""
            for _ in range(15):
                page.wait_for_timeout(1000)
                txt = page.inner_text(res).strip()
                if len(txt) > 80:
                    break
            R.compter("outils essayés")
            if len(txt) < 80:
                R.probleme("grave", "Outil sans résultat", ou, f"après saisie de {', '.join(v for _, v in saisies) or 'rien'} : « {txt[:120]} »")
            for n_, extrait in cc.textes_suspects(txt):
                R.probleme("a_corriger", f"Outil : {n_} affiché", ou, extrait)
            if chemin == "itineraire" and txt:
                # cohérence : chaque ville choisie apparaît, pas de durée ni de distance négative ou absurde
                for _, v in saisies:
                    if v.lower() not in txt.lower():
                        R.probleme("a_corriger", "Itinéraire incohérent", ou, f"{v} a été ajoutée mais n'apparaît pas dans l'itinéraire")
                for m in re.findall(r"(\d[\d  ]*)\s*km", txt):
                    if int(re.sub(r"\D", "", m)) > 3000:
                        R.probleme("a_corriger", "Itinéraire incohérent", ou, f"trajet de {m} km entre villes françaises proches")
            verifier_etat(R, ou, etat(page), mobile)
        except Exception as e:
            R.probleme("a_corriger", "Outil impossible à essayer", ou, str(e)[:200])
        for x in sorted(set(erreurs))[:3]:
            R.probleme("a_corriger", "Erreur JavaScript ou console", ou, "Erreur JavaScript : " + x)
        page.close()


def verifier_liens(R, max_liens=250):
    liens = list(VUS_LIENS.items())[:max_liens]

    def statut(u):
        for _ in range(2):
            try:
                with urllib.request.urlopen(urllib.request.Request(u, method="HEAD", headers={"User-Agent": "robot-controle"}), timeout=25) as r:
                    return r.status
            except urllib.error.HTTPError as e:
                if e.code == 404:
                    return 404
            except Exception:
                time.sleep(2)
        return 0
    with ThreadPoolExecutor(8) as ex:
        res = list(ex.map(lambda x: (x, statut(x[0])), liens))
    for (u, ou), s in res:
        R.compter("liens internes vérifiés")
        if s == 404:
            R.probleme("a_corriger", "Lien cassé (404)", ou, u)


# ------------------------------------------------------------------ démo
DEMO = {"index.html": """<!doctype html><html><head><meta name=viewport content="width=device-width"></head><body><main><h1>Essai</h1>
<section class="block" id="vide"><h2>Rubrique sans rien</h2></section>
<div class="og-panel"><section class="block og-replie" id="repliee"><h2>Rubrique repliée</h2><p style="display:none">Contenu bien présent mais replié</p></section></div>
<section class="block"><h2>Prix</h2><p>Budget : NaN € par jour, quartier undefined</p></section>
<div style="width:900px">trop large</div>
<div class="og-tabs"><button class="og-tab" aria-selected="true">Un</button><button class="og-tab" aria-selected="false">Deux</button></div>
<details><summary>Repliable vide</summary></details>
<button id="mort">Bouton mort</button>
<button onclick="document.getElementById('ok').textContent='fait'">Bouton vivant</button><p id="ok"></p>
<a href="absent.html">lien cassé</a><script>undefinedFunction();</script>
<div class="og-panel" style="margin-top:4000px"><section class="block" style="content-visibility:auto;contain-intrinsic-size:auto 600px"><h2>Loin en bas</h2><p>Monnaie : [object Object]</p></section></div></main></body></html>"""}


def demo():
    from playwright.sync_api import sync_playwright
    import tempfile
    d = tempfile.mkdtemp()
    for n, t in DEMO.items():
        open(os.path.join(d, n), "w", encoding="utf-8").write(t)
    h = http.server.ThreadingHTTPServer(("127.0.0.1", 0), lambda *a: http.server.SimpleHTTPRequestHandler(*a, directory=d))
    threading.Thread(target=h.serve_forever, daemon=True).start()
    cc.SITE = f"http://127.0.0.1:{h.server_port}/"
    R = cc.Rapport("explorateur", "Explorateur (démo)")
    with sync_playwright() as pw:
        nav = pw.chromium.launch()
        ctx = nav.new_context(**TEL)
        visiter(R, ctx, cc.SITE + "index.html", "Page d'essai", True, budget=60)
        nav.close()
    verifier_liens(R)
    h.shutdown()
    attendus = ["Bloc vide", "Texte « NaN » affiché", "Texte « undefined » affiché", "Débordement sur téléphone (390 px)", "Onglet qui ne s'ouvre pas",
                "Section repliable vide", "Bouton qui ne fait rien", "Lien cassé (404)", "Erreur JavaScript ou console",
                "Texte « [object Object] » affiché"]  # rubrique hors écran en content-visibility:auto (15/12/2026)
    trouves = {p["categorie"] for p in R.problemes}
    for a in attendus:
        print(("✅ " if a in trouves else "❌ ") + a)
    faux = [p for p in R.problemes if p["categorie"] == "Bouton qui ne fait rien" and "vivant" in p["detail"]]
    if faux:
        print("❌ le bouton vivant est signalé à tort")
    if any(a not in trouves for a in attendus) or faux:
        sys.exit(1)
    print("Démo réussie : chaque défaut de la page d'essai est trouvé.")


# ------------------------------------------------------------------ principal
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--demo", action="store_true")
    ap.add_argument("--villes", type=int, default=8)
    ap.add_argument("--duree-max", type=float, default=38, help="minutes : au-delà, le robot s'arrête et écrit son rapport")
    ap.add_argument("--en-plus", default="", help="adresses de fiches à visiter en plus (paris-fr,lisbonne-pt)")
    a = ap.parse_args()
    if a.demo:
        return demo()
    from playwright.sync_api import sync_playwright
    V, P = cc.villes_et_pays()
    idx = {v["slug"]: v for v in V}
    villes = [idx[s] for s in a.en_plus.split(",") if s in idx] + cc.echantillon(a.villes, "explorateur", V=V, P=P)
    R = cc.Rapport("explorateur", "Explorateur du site (téléphone et ordinateur)")
    h = int(time.time() // 3600)
    pays = sorted({v["pays"] for v in villes})[:2]
    pages = [("", "Accueil"), ("pays/", "Destinations"), ("outils/", "Outils"), ("premier-voyage/", "Premier voyage"),
             ("carnet/", "Mon carnet"), ("preparer/", "Préparer son départ")]
    pages = pages[:2] + [pages[2 + h % 4]] + [(f"pays/{c.lower()}/", f"Pays : {P[c]['nom']}") for c in pays if c in P][:1]
    fin = time.time() + a.duree_max * 60
    vues = []
    with sync_playwright() as pw:
        nav = pw.chromium.launch()
        for mobile, reglages in ((True, TEL), (False, PC)):
            if time.time() > fin:
                break
            ctx = nav.new_context(**reglages, locale="fr-FR")
            for chemin, nom in pages:
                visiter(R, ctx, cc.SITE + chemin, nom, mobile, budget=70)
            tester_boite(R, ctx, mobile)
            tester_outils(R, ctx, mobile)
            try:  # 15/12/2026 : recherche universelle (robots/explorateur_recherche.py) — accueil et icône « Chercher » d'une fiche
                import explorateur_recherche as rch
                rch.tester_recherche(R, ctx, mobile)
                if villes:
                    rch.tester_icone(R, ctx, mobile, f"{cc.SITE}villes/{villes[0]['slug']}/", villes[0]["nom"])
            except Exception as x:
                R.probleme("a_surveiller", "Volet recherche impossible à essayer", f"Recherche [{'téléphone' if mobile else 'ordinateur'}]", str(x)[:150])
            ctx.close()
            for v in villes:
                if time.time() > fin:
                    R.notes.append(f"Durée maximale atteinte : {v['nom']} et les suivantes non visitées sur {'téléphone' if mobile else 'ordinateur'}.")
                    break
                if v["slug"] not in vues:
                    vues.append(v["slug"])
                ctx = nav.new_context(**reglages, locale="fr-FR", geolocation={"latitude": v["lat"], "longitude": v["lon"]}, permissions=["geolocation"])
                taille = cc.taille(v)
                visiter(R, ctx, f"{cc.SITE}villes/{v['slug']}/", f"{v['nom']} ({P.get(v['pays'], {}).get('nom', v['pays'])}, {taille})", mobile, ville=v, budget=80)
                print(f"{time.strftime('%H:%M:%S')} {v['nom']} [{'téléphone' if mobile else 'ordinateur'}] : {len(R.problemes)} problème(s) au total", flush=True)
                ctx.close()
        nav.close()
    R.villes = vues
    verifier_liens(R)
    R.notes.append("Position simulée au centre de chaque ville pour « Autour de moi ». Les tuiles de carte et sites extérieurs ne comptent pas comme erreurs.")
    cc.enregistrer(R)
    cc.issue(R)


if __name__ == "__main__":
    main()
