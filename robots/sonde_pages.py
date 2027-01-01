#!/usr/bin/env python3
"""
Sonde des fiches en ligne (01/01/2027) : pour quelques villes, ouvre la fiche sur téléphone (390 px), clique chaque onglet
et relève (1) le débordement horizontal et TOUS les éléments qui dépassent, y compris ceux rangés dans une bande
(l'Explorateur ne les cite pas : « Cornebarrieu, onglet Plus, 131 px : ? »), avec la chaîne de leurs parents ;
(2) la présence des sections attendues (« Itinéraires et incontournables », à Lisbonne et sur les fiches rédigées à la main) ;
(3) 01/01/2027 (chantier Urgent « design », vérifier en ligne sur téléphone) : à l'arrivée, position de la barre d'onglets
(visible sans défiler si < 844 px), hauteur réelle de la photo de tête et saut de mise en page cumulé (CLS, comme Lighthouse :
« aucun saut » si < 0,1).
Aucune écriture, aucun appel payant. Lancé par diagnostic.yml (quoi = sonde, villes = slugs séparés par des virgules).

  python3 robots/sonde_pages.py cornebarrieu-fr,lisbonne-pt
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import controles_commun as cc

JS = """() => {
  const W = document.documentElement.clientWidth, out = [];
  const nom = x => x ? x.tagName.toLowerCase() + (x.id ? '#' + x.id : '') + (x.className && typeof x.className === 'string' ? '.' + x.className.trim().split(/\\s+/).join('.') : '') : '';
  if (document.documentElement.scrollWidth > W + 2) document.querySelectorAll('body *').forEach(e => {
    const r = e.getBoundingClientRect(), cs = getComputedStyle(e);
    if (r.right > W + 2 && r.width > 0 && cs.visibility !== 'hidden' && cs.display !== 'none' && !/fixed/.test(cs.position)) {
      const ch = []; for (let p = e.parentElement, i = 0; p && p !== document.body && i < 4; p = p.parentElement, i++) ch.push(nom(p));
      out.push(nom(e) + ' ← ' + ch.join(' ← ') + ' [' + Math.round(r.left) + '→' + Math.round(r.right) + ' px, ' + cs.position + ', white-space ' + cs.whiteSpace + ', min-width ' + cs.minWidth + ']'
               + (e.children.length ? '' : ' « ' + (e.textContent || '').trim().slice(0, 50) + ' »'));
    }
  });
  return {deborde: document.documentElement.scrollWidth - W, el: out.slice(0, 12),
          sections: [...document.querySelectorAll('section[id], h2')].map(s => s.id || s.textContent.trim().slice(0, 40)).slice(0, 80)};
}"""

ARRIVEE = """() => {
  const b = document.querySelector('.og-barre, .og-tabs, [role=tablist]'), im = document.querySelector('.hero-photo img, .og-photo img, header img');
  return {barre: b ? Math.round(b.getBoundingClientRect().top + scrollY) : null,
          photo: im ? Math.round(im.getBoundingClientRect().height) : null, cls: Math.round((window.__cls || 0) * 1000) / 1000};
}"""


def main():
    from playwright.sync_api import sync_playwright
    slugs = [s for s in (sys.argv[1] if len(sys.argv) > 1 else "cornebarrieu-fr,lisbonne-pt").split(",") if s]
    with sync_playwright() as p:
        nav = p.chromium.launch()
        INIT = "window.__cls=0;try{new PerformanceObserver(l=>{for(const e of l.getEntries()) if(!e.hadRecentInput) window.__cls+=e.value}).observe({type:'layout-shift',buffered:true})}catch(e){}"
        ctx = nav.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True, device_scale_factor=1)
        for s in slugs:
            page = ctx.new_page()
            page.add_init_script(INIT)
            err = []
            page.on("pageerror", lambda e: err.append(str(e)[:120]))
            url = f"{cc.SITE}villes/{s}/"
            print(f"\n=== {s} : {url}")
            try:
                page.goto(url, wait_until="networkidle", timeout=60000)
            except Exception as e:
                print("  chargement :", str(e)[:120])
            page.wait_for_timeout(2500)
            a = page.evaluate(ARRIVEE)
            print(f"  arrivée : barre d'onglets à {a['barre']} px ({'visible sans défiler' if a['barre'] is not None and a['barre'] < 844 else 'HORS ÉCRAN'}),"
                  f" photo de tête {a['photo']} px, saut de mise en page {a['cls']} ({'aucun saut' if a['cls'] < 0.1 else 'SAUT VISIBLE'})")
            r = page.evaluate(JS)
            print("  sections :", ", ".join(r["sections"]))
            print("  itinéraires présents :", any("itin" in x.lower() or "incontournable" in x.lower() for x in r["sections"]))
            tabs = page.locator(".og-tab")
            for i in range(tabs.count()):
                t = tabs.nth(i)
                n = (t.inner_text() or "").strip()
                try:
                    t.click(timeout=5000)
                    page.wait_for_timeout(1500)
                except Exception as e:
                    print(f"  onglet {n} : clic impossible ({str(e)[:60]})")
                    continue
                r = page.evaluate(JS)
                print(f"  onglet {n} : déborde de {r['deborde']} px")
                for x in r["el"]:
                    print("     ", x)
            if err:
                print("  erreurs JavaScript :", err[:5])
            page.close()
        nav.close()


if __name__ == "__main__":
    main()
