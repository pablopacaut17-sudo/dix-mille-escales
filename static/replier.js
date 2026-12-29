/* Dix Mille Escales – pages Pays et Outils : même logique que les fiches de villes (15/12/2026, chantier « design et navigation »).
   Un résumé « Sur cette page » (un lien par rubrique) en tête, puis les rubriques au-delà des 3 premières repliées : on lit le
   titre, un toucher ouvre. Un lien vers une ancre (#pays-visa, #convertisseur…) déplie la rubrique visée. Rien n'est retiré. */
(function () {
  var main = document.getElementById('contenu'); if (!main) return;
  var secs = Array.prototype.filter.call(main.querySelectorAll('section'), function (s) {
    return s.parentElement === main && !s.classList.contains('hero') && !s.classList.contains('facts') && s.querySelector(':scope > h2');
  });
  if (secs.length < 3) return;  // pages Pays : faits clés + 3 rubriques (villes, carte, liste) ; Outils : les cartes servent déjà de sommaire
  var st = document.createElement('style');
  st.textContent = '.rp-som{display:flex;flex-wrap:wrap;gap:.4rem;margin:.8rem 0 1rem}.rp-som a{font-size:1rem;min-height:44px;display:inline-flex;align-items:center;padding:.3rem .75rem;border:1px solid var(--line);border-radius:999px;background:var(--surface);color:var(--ink);text-decoration:none}'
    + '.rp-rep > h2{cursor:pointer;position:relative;padding-right:2rem;min-height:44px;display:flex;align-items:center}.rp-rep > h2::after{content:"−";position:absolute;right:.2rem;top:0;color:var(--muted);font-weight:400}'
    + '.rp-ferme > h2::after{content:"+"}.rp-ferme > :not(h2){display:none !important}';
  document.head.appendChild(st);
  var nav = document.createElement('nav'); nav.className = 'rp-som'; nav.setAttribute('aria-label', 'Sur cette page');
  secs.forEach(function (s, k) {
    if (!s.id) s.id = 'rubrique-' + (k + 1);
    var h = s.querySelector(':scope > h2'), a = document.createElement('a');
    a.href = '#' + s.id; a.textContent = h.textContent.replace(/\s+/g, ' ').trim().slice(0, 40); nav.appendChild(a);
    s.classList.add('rp-rep'); h.setAttribute('role', 'button'); h.tabIndex = 0;
    var ferme = k >= 3; if (ferme) s.classList.add('rp-ferme'); h.setAttribute('aria-expanded', ferme ? 'false' : 'true');
    function basculer() { var f = s.classList.toggle('rp-ferme'); h.setAttribute('aria-expanded', f ? 'false' : 'true'); }
    h.addEventListener('click', function (e) { if (e.target.closest('a, button, input, select')) return; basculer(); });
    h.addEventListener('keydown', function (e) { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); basculer(); } });
  });
  secs[0].parentNode.insertBefore(nav, secs[0]);
  function ouvrirAncre() {
    var id = decodeURIComponent(location.hash.slice(1)); if (!id) return;
    var c = document.getElementById(id); if (!c) return;
    var s = c.closest('section.rp-ferme'); if (s) { s.classList.remove('rp-ferme'); var h = s.querySelector(':scope > h2'); if (h) h.setAttribute('aria-expanded', 'true'); }
    setTimeout(function () { c.scrollIntoView(); }, 30);
  }
  window.addEventListener('hashchange', ouvrirAncre); ouvrirAncre();
})();
