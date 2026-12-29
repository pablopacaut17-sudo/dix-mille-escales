#!/usr/bin/env python3
"""
Relecture de fiches de villes sur le site EN LIGNE, comme un lecteur sur téléphone (390 px), de bout en bout
(journée « Finition et vitesse », séance 2, 29/12/2026). Lancé depuis GitHub par diagnostic.yml (quoi = relecture) :
le site github.io n'est pas joignable depuis les tâches planifiées.

Pour chaque ville : chaque onglet ouvert, chaque section repliable ouverte, puis le texte de chaque rubrique relevé.
Signale automatiquement :
  - rubrique vide (titre sans contenu, « Chargement… » resté affiché, squelette gris) ;
  - texte d'une autre ville (le portrait ou l'histoire ne nomme pas la ville, ou nomme une homonyme d'un autre pays) ;
  - chiffres invraisemblables (température, altitude, distance, pourcentage, année, population) ;
  - code resté visible (undefined, NaN, null, [object Object], &amp;, <a href…) ;
  - erreurs de console et débordement horizontal ; à 1 280 px, erreurs de console seulement.
Écrit relecture.md (lisible) et relecture.json (tout le texte relevé, pour relire à l'œil) ; captures d'écran en option.

  python3 robots/relecture_fiches.py [--captures DOSSIER] [slug1,slug2…]
  DME_SITE=http://localhost:8000/ python3 robots/relecture_fiches.py
Gratuit, sans IA ni appel payant.
"""
import json, os, re, sys, time

SITE = os.environ.get("DME_SITE", "https://pablopacaut17-sudo.github.io/dix-mille-escales/")
# grande capitale, villes moyennes, petite ville, station balnéaire, Asie, Afrique, Amérique
VILLES = ["paris-fr", "clermont-ferrand-fr", "honfleur-fr", "biarritz-fr", "hanoi-vn", "chiang-mai-th",
          "dakar-sn", "mombasa-ke", "cuzco-pe", "montreal-ca"]

JS_RELEVE = r"""() => {
  const vis = e => { const r = e.getBoundingClientRect(); const s = getComputedStyle(e); return s.display !== 'none' && s.visibility !== 'hidden' && (r.width > 0 || r.height > 0); };
  const out = [];
  const titres = [...document.querySelectorAll('main h1, main h2, main h3, main summary')].filter(vis);
  for (const h of titres) {
    let bloc = h.tagName === 'SUMMARY' ? h.parentElement : (h.closest('section, details, article, .card, li') || h.parentElement);
    if (bloc && bloc.tagName === 'MAIN') bloc = h.parentElement;
    // textContent : les rubriques hors de l'écran sont en content-visibility (innerText les voit vides)
    let t = (bloc ? (bloc.innerText.length > 20 ? bloc.innerText : bloc.textContent) : '').replace(h.textContent, '').replace(/\s+/g, ' ').trim();
    if (!h.textContent.trim()) continue;
    out.push({ titre: h.innerText.trim().slice(0, 90), niveau: h.tagName, texte: t.slice(0, 1500), longueur: t.length,
               html: t.length < 12 && bloc ? bloc.outerHTML.slice(0, 400) : undefined,
               squelette: !!(bloc && bloc.querySelector('.sk, .squelette')) });
  }
  return out;
}"""

MOTS_CODE = re.compile(r"\bundefined\b|\bNaN\b|\[object Object\]|&amp;|&#x?[0-9a-f]+;|<a href|<\/?(?:p|b|li|span)>|\{\{|\}\}|\bnull\b", re.I)


def chiffres_suspects(texte):
    """Valeurs qui ne peuvent pas être vraies pour une ville (relevé grossier, à relire à l'œil)."""
    s = []
    t = texte.replace("\u202f", " ").replace("\xa0", " ")
    for m in re.finditer(r"(-?\d+(?:[,.]\d+)?) ?°C", t):
        v = float(m.group(1).replace(",", "."))
        if v > 52 or v < -65:
            s.append(m.group(0))
    for m in re.finditer(r"(\d{1,3}(?: \d{3})+|\d+) ?m d[’']altitude", t):
        if int(m.group(1).replace(" ", "")) > 5500:
            s.append(m.group(0))
    for m in re.finditer(r"(\d{1,3}(?: \d{3})+|\d+) ?km\b", t):
        if int(m.group(1).replace(" ", "")) > 21000:
            s.append(m.group(0))
    for m in re.finditer(r"(\d+(?:[,.]\d+)?) ?%", t):
        if float(m.group(1).replace(",", ".")) > 100:
            s.append(m.group(0))
    for m in re.finditer(r"\ben (2\d{3})\b", t):
        if int(m.group(1)) > 2027:
            s.append(m.group(0))
    for m in re.finditer(r"(\d{1,3}(?: \d{3}){2,}) (?:habitants|hab\.)", t):
        if int(m.group(1).replace(" ", "")) > 40_000_000:
            s.append(m.group(0))
    return s


def norm(t):
    import unicodedata
    return "".join(c for c in unicodedata.normalize("NFD", (t or "").lower()) if unicodedata.category(c) != "Mn")


def relire(page, slug, mobile, captures):
    url = SITE + "villes/" + slug + "/"
    erreurs, R = [], {"slug": slug, "url": url, "onglets": {}, "alertes": []}
    page.on("console", lambda m: erreurs.append(m.text[:200]) if m.type == "error" else None)
    page.on("pageerror", lambda e: erreurs.append("JS : " + str(e)[:200]))
    t = time.time()
    page.goto(url, wait_until="domcontentloaded", timeout=45000)
    try:
        page.wait_for_selector("h1", timeout=20000)
    except Exception:
        R["alertes"].append("page sans titre (h1) après 20 s")
    page.wait_for_timeout(2500)
    R["titre"] = (page.title() or "")[:120]
    nom = page.evaluate("() => (document.querySelector('h1') || {}).innerText || ''").split("\n")[0].strip()
    R["nom"] = nom
    onglets = page.query_selector_all(".og-tab")
    noms_o = [(o.inner_text() or "").split("\n")[0].strip() or f"onglet {i + 1}" for i, o in enumerate(onglets)] or ["page"]
    for i, no in enumerate(noms_o):
        if onglets:
            try:
                o = page.query_selector_all(".og-tab")[i]
                o.scroll_into_view_if_needed(timeout=3000)
                o.click(timeout=5000)
            except Exception as x:
                R["alertes"].append(f"onglet « {no} » impossible à toucher : {str(x)[:80]}")
                continue
            page.wait_for_timeout(1800)
        for s in page.query_selector_all("main details:not([open]) > summary")[:60]:
            try:
                if s.is_visible():
                    s.click(timeout=2000)
            except Exception:
                pass
        # défiler jusqu'en bas comme un lecteur : les rubriques chargées à l'approche de l'écran se remplissent
        page.evaluate("""async () => { for (let y = 0; y < document.documentElement.scrollHeight; y += 700) { window.scrollTo(0, y); await new Promise(r => setTimeout(r, 120)); } window.scrollTo(0, 0); }""")
        page.wait_for_timeout(1200)
        rub = page.evaluate(JS_RELEVE)
        large = page.evaluate("() => document.documentElement.scrollWidth")
        if mobile and large > 392:
            R["alertes"].append(f"« {no} » : la page déborde ({large} px de large)")
        R["onglets"][no] = rub
        for r in rub:
            ou = f"« {no} » › « {r['titre'][:60]} »"
            txt = r["texte"]
            if r["niveau"] != "H1" and (r["longueur"] < 12 or re.match(r"^(…|\.\.\.|Chargement|chargement)", txt)):
                R["alertes"].append(f"{ou} : rubrique vide ou restée en chargement ({txt[:60]!r})")
            if r["squelette"]:
                R["alertes"].append(f"{ou} : squelette gris encore affiché")
            m = MOTS_CODE.search(txt)
            if m:
                R["alertes"].append(f"{ou} : code visible « {txt[max(0, m.start() - 30):m.end() + 30]} »")
            for c in chiffres_suspects(txt):
                R["alertes"].append(f"{ou} : chiffre invraisemblable « {c} »")
        if captures and mobile:
            os.makedirs(captures, exist_ok=True)
            try:
                page.evaluate("() => window.scrollTo(0, 0)")
                h = min(page.evaluate("() => document.documentElement.scrollHeight"), 5000)
                page.screenshot(path=os.path.join(captures, f"{slug}-{i + 1}.jpg"), type="jpeg", quality=45,
                                clip={"x": 0, "y": 0, "width": 390, "height": h}, full_page=True)
            except Exception:
                pass
    # le portrait et l'histoire parlent-ils bien de cette ville ?
    cle = norm(nom.split(",")[0]).split(" ")[0] if nom else ""
    for no, rub in R["onglets"].items():
        for r in rub:
            if re.search(r"portrait|histoire|en bref|présentation|à savoir|pourquoi venir", norm(r["titre"])) and r["longueur"] > 120:
                if cle and len(cle) > 2 and cle not in norm(r["texte"]):
                    R["alertes"].append(f"« {no} » › « {r['titre'][:60]} » : le texte ne nomme pas {nom} (autre ville ?) : {r['texte'][:160]!r}")
    R["erreurs_console"] = [e for e in erreurs if not re.search(r"googletagmanager|fonts\.g|translate|favicon", e)][:10]
    R["secondes"] = round(time.time() - t, 1)
    return R


def langues(b):
    """Les langues proposées par le site sont des traductions de Google Traduction (static/langue.js) : on vérifie que les
    rubriques récentes (itinéraire d'une journée, végétarien / chiens / pas cher, archives) sont bien traduites."""
    hote = "https://pablopacaut17--sudo-github-io.translate.goog/dix-mille-escales/"
    cas = [("villes/prague-cz/", "Fiche de Prague (onglet À faire, incontournables, itinéraire)"), ("itineraire/", "Itinéraire"),
           ("archives/", "Archives"), ("villes/kakamega-ke/", "Fiche légère (Kakamega)")]
    L = []
    mots_fr = re.compile(r"\b(le|la|les|des|et|du|une|pour|dans|avec|est|sur)\b", re.I)
    for lg in ("en", "es"):
        for chemin, nom in cas:
            ctx = b.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True)
            pg = ctx.new_page()
            try:
                pg.goto(f"{hote}{chemin}?_x_tr_sl=fr&_x_tr_tl={lg}&_x_tr_hl={lg}&_x_tr_pto=wapp", wait_until="domcontentloaded", timeout=45000)
                pg.wait_for_timeout(6000)
                if chemin.startswith("villes/"):
                    try:
                        pg.click("#tab-afaire, .og-tab >> nth=1", timeout=4000); pg.wait_for_timeout(4000)
                    except Exception:
                        pass
                t = pg.evaluate("() => (document.querySelector('main') || document.body).innerText")
                n = len(t.split()) or 1
                fr = len(mots_fr.findall(t))
                L.append(f"- {lg} · {nom} : {n} mots, {round(100 * fr / n, 1)} % de petits mots français"
                         + (" ⚠️ PAS TRADUIT" if fr / n > 0.06 else " ✅"))
            except Exception as x:
                L.append(f"- {lg} · {nom} : échec {str(x)[:100]}")
            ctx.close()
    return L


def main():
    from playwright.sync_api import sync_playwright
    a = sys.argv[1:]
    if "--langues" in a:
        with sync_playwright() as p:
            b = p.chromium.launch()
            L = ["# Langues (Google Traduction) sur les rubriques récentes", ""] + langues(b)
            b.close()
        open("langues.md", "w").write("\n".join(L)); print("\n".join(L))
        return
    captures = None
    if "--captures" in a:
        i = a.index("--captures"); captures = a[i + 1]; del a[i:i + 2]
    villes = a[0].split(",") if a else VILLES
    res = {"date": time.strftime("%d/%m/%Y %H:%M UTC", time.gmtime()), "mobile": [], "ordinateur": []}
    with sync_playwright() as p:
        b = p.chromium.launch()
        for v in villes:
            for mobile in (True, False):
                ctx = b.new_context(viewport={"width": 390, "height": 844} if mobile else {"width": 1280, "height": 900},
                                    device_scale_factor=1, is_mobile=mobile, has_touch=mobile, locale="fr-FR")
                pg = ctx.new_page()
                try:
                    r = relire(pg, v, mobile, captures)
                except Exception as x:
                    r = {"slug": v, "alertes": [f"échec : {str(x)[:150]}"], "onglets": {}, "erreurs_console": []}
                if not mobile:  # à l'ordinateur : seulement les erreurs de console et l'ouverture
                    r = {"slug": v, "alertes": [x for x in r["alertes"] if "impossible" in x or "échec" in x or "sans titre" in x],
                         "erreurs_console": r.get("erreurs_console", [])}
                res["mobile" if mobile else "ordinateur"].append(r)
                ctx.close()
        b.close()
    json.dump(res, open("relecture.json", "w"), ensure_ascii=False, indent=1)
    L = [f"# Relecture de {len(villes)} fiches sur le site en ligne ({res['date']})", ""]
    for r, ro in zip(res["mobile"], res["ordinateur"]):
        n_rub = sum(len(x) for x in r.get("onglets", {}).values())
        L.append(f"## {r.get('nom') or r['slug']} ({r['slug']}) : {n_rub} rubriques, {len(r['alertes'])} alerte(s), "
                 f"console téléphone {len(r.get('erreurs_console', []))}, ordinateur {len(ro.get('erreurs_console', []))}")
        L += ["- " + x for x in r["alertes"]] + ["- console : " + x for x in r.get("erreurs_console", []) + ro.get("erreurs_console", [])] + ro["alertes"]
        L.append("")
    open("relecture.md", "w").write("\n".join(L))
    print("\n".join(L))


if __name__ == "__main__":
    main()
