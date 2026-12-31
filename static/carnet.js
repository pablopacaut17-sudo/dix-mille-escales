/* Dix Mille Escales – carnet de voyage (gardé sur l'appareil) : boutons sur les fiches, et page « Mon carnet ». */
(function () {
  function lire() { try { return JSON.parse(localStorage.getItem('dme-carnet') || '{}') || {}; } catch (e) { return {}; } }
  function garder(c) { try { localStorage.setItem('dme-carnet', JSON.stringify(c)); } catch (e) {} }
  function E(t) { return String(t == null ? '' : t).replace(/[&<>"]/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]; }); }
  var root = document.body.getAttribute('data-root') || '../../';
  // Hors ligne (29/12/2026) : le service worker (sw.js, installé sur toutes les pages par hors-ligne.js) garde les pages vues ;
  // « Garder hors ligne » met la ville ou le pays dans le carnet ET en garde une copie complète (page, sous-pages, données).
  var SW = 'serviceWorker' in navigator && (location.protocol === 'https:' || location.hostname === 'localhost' || location.hostname === '127.0.0.1');
  function horsLigne(msg) {
    if (!SW) return;
    navigator.serviceWorker.ready.then(function (r) { if (r.active) r.active.postMessage(msg); }).catch(function () {});
  }
  function abs(u) { return new URL(u, location.href).href; }
  function fichiers(s) {  // la fiche, ses sous-pages et ses données, à toutes les adresses possibles (même calcul que le relais ESPACE2_JS)
    var b = abs(root + 'villes/' + s + '/'), h = 0, L = [b];
    for (var i = 0; i < s.length; i++) h += s.charCodeAt(i);
    var E2 = 'https://pablopacaut17-sudo.github.io/dme-donnees/villes/', E3 = 'https://raw.githubusercontent.com/pablopacaut17-sudo/dix-mille-escales-donnees-2/donnees/villes/',
      B = 'https://raw.githubusercontent.com/pablopacaut17-sudo/dix-mille-escales/';
    ['donnees', 'lieux'].forEach(function (n) {
      var f = s + '/' + n + '.json.gz';
      L = L.concat(h % 2 ? [E3 + f, B + 'espace3/villes/' + f, E2 + f] : [E2 + f, B + 'espace2/villes/' + f, E3 + f], [b + n + '.json.gz']);
    });
    document.querySelectorAll('a[href]').forEach(function (a) {  // sous-pages de la fiche (onglets, lieux…)
      var u = a.href.split('#')[0]; if (u.indexOf(b) === 0 && u !== b && L.indexOf(u) < 0 && !/\.(pdf|zip)$/.test(u)) L.push(u);
    });
    return L.concat([abs(root), abs(root + 'carnet/')]);
  }
  function fichiersPays(cc) {
    var b = abs(root + 'pays/' + cc + '/'), L = [b, b + 'conseils/', b + 'villes.json', b + 'conseils.json.gz'];
    document.querySelectorAll('a[href]').forEach(function (a) { var u = a.href.split('#')[0]; if (u.indexOf(b) === 0 && L.indexOf(u) < 0) L.push(u); });
    return L.concat([abs(root), abs(root + 'carnet/'), abs(root + 'pays/')]);
  }
  function boutonGarder(box, dedans, basculer, masc) {
    var bg = box.querySelector('.carnet-garder');
    function maj() { var on = dedans(); bg.textContent = on ? (masc ? '✓ Gardé hors ligne' : '✓ Gardée hors ligne') : '⤓ Garder hors ligne'; bg.classList.toggle('on', on);
      bg.title = on ? 'Dans mon carnet et lisible sans réseau sur cet appareil. Toucher pour retirer.' : 'Met dans mon carnet et garde une copie lisible sans réseau.'; }
    bg.onclick = function () {
      basculer(); maj();
      // 30/12/2026 : « gardée ✓ » seulement quand le service worker confirme que la copie est faite
      if (!dedans() || !SW || !navigator.serviceWorker.controller) return;
      bg.textContent = '⏳ Enregistrement hors ligne…';
      var fini = function () { navigator.serviceWorker.removeEventListener('message', recu); clearTimeout(t); maj(); };
      var recu = function (e) { if (e.data && e.data.garde) fini(); }, t = setTimeout(fini, 30000);
      navigator.serviceWorker.addEventListener('message', recu);
    };
    maj();
  }

  // 1. Boutons sur une fiche de ville
  var h1 = document.querySelector('h1.city');
  if (h1 && /\/villes\//.test(location.pathname)) {
    var slug = location.pathname.replace(/\/index\.html$/, '').replace(/\/$/, '').split('/').pop();
    var nom = h1.textContent.replace(/Ville phare|Fiche complète/g, '').trim();
    var box = document.createElement('div'); box.className = 'carnet-btns';
    box.innerHTML = '<button type="button" class="carnet-garder"></button><button type="button" class="carnet-itin">Ajouter à un itinéraire</button><a href="' + root + 'comparer/#v=' + slug + '">Comparer</a>';
    h1.insertAdjacentElement('afterend', box);
    boutonGarder(box, function () { return (lire().villes || []).some(function (x) { return x.slug === slug; }); }, function () {
      var c = lire(); c.villes = c.villes || [];
      var i = c.villes.findIndex(function (x) { return x.slug === slug; });
      if (i > -1) { c.villes.splice(i, 1); horsLigne({ oublier: slug }); } else { c.villes.unshift({ slug: slug, nom: nom, date: new Date().toISOString().slice(0, 10) }); horsLigne({ garder: fichiers(slug) }); }
      garder(c);
    });
    box.querySelector('.carnet-itin').onclick = function () {
      var c = lire(); c.brouillon = c.brouillon || []; if (c.brouillon.indexOf(slug) < 0) c.brouillon.push(slug); garder(c);
      location.href = root + 'itineraire/';
    };
  }

  // 1 bis. Bouton sur une page pays (pays/xx/ et pays/xx/conseils/)
  var mp = location.pathname.match(/\/pays\/([a-z]{2})\/(?:conseils\/)?(?:index\.html)?$/);
  var h1p = document.querySelector('main h1');
  if (mp && h1p && !/\/villes\//.test(location.pathname)) {
    var cc = mp[1], nomp = h1p.textContent.replace(/\s*:.*$/, '').replace(/^Conseils aux voyageurs\s*[-–:]?\s*/i, '').trim();
    var boxp = document.createElement('div'); boxp.className = 'carnet-btns';
    boxp.innerHTML = '<button type="button" class="carnet-garder"></button><a href="' + root + 'carnet/">Mon carnet</a>';
    h1p.insertAdjacentElement('afterend', boxp);
    boutonGarder(boxp, function () { return (lire().pays || []).some(function (x) { return x.code === cc; }); }, function () {
      var c = lire(); c.pays = c.pays || [];
      var i = c.pays.findIndex(function (x) { return x.code === cc; });
      if (i > -1) { c.pays.splice(i, 1); horsLigne({ oublier: 'pays:' + cc }); } else { c.pays.unshift({ code: cc, nom: nomp, date: new Date().toISOString().slice(0, 10) }); horsLigne({ garder: fichiersPays(cc) }); }
      garder(c);
    }, true);
  }

  // 2. Page « Mon carnet »
  var page = document.getElementById('carnet-page');
  if (!page) return;
  function rendre() {
    var c = lire(), v = c.villes || [], it = c.itineraires || [], pz = c.pays || [];
    // Même logique que les fiches (15/12/2026, chantier « design et navigation ») : résumé en tête, sauvegarde repliée
    page.innerHTML = '<nav class="rp-som" aria-label="Sur cette page" style="display:flex;flex-wrap:wrap;gap:.4rem;margin:.4rem 0 1rem">'
      + [['carnet-villes', '🏙️ ' + v.length + ' ville' + (v.length > 1 ? 's' : '')], ['carnet-hl', '📶 Hors ligne'], ['carnet-itin', '🗺️ ' + it.length + ' itinéraire' + (it.length > 1 ? 's' : '')], ['carnet-sauvegarde', '💾 Sauvegarde']].map(function (x) {
        return '<a href="#' + x[0] + '" style="font-size:1rem;min-height:44px;display:inline-flex;align-items:center;padding:.3rem .75rem;border:1px solid var(--line);border-radius:999px;background:var(--surface);color:var(--ink);text-decoration:none">' + x[1] + '</a>'; }).join('') + '</nav>'
      + '<h2 id="carnet-villes">Mes villes (' + v.length + ')</h2>' + (SW && v.length ? '<p class="note">Les fiches de vos villes restent lisibles sans réseau, sur cet appareil (elles se mettent à jour toutes seules quand vous les ouvrez avec du réseau).</p>' : '') + (v.length ? '<ul class="o-liste">' + v.map(function (x, i) {
      return '<li><a href="' + root + 'villes/' + x.slug + '/"><b>' + E(x.nom) + '</b></a><small>gardée le ' + E(x.date) + '</small><button type="button" data-v="' + i + '">Retirer</button></li>'; }).join('') + '</ul>'
      + '<p><a class="btn-lien" href="' + root + 'itineraire/" id="carnet-vers-itin">Faire un itinéraire avec ces villes</a> · <a class="btn-lien" href="' + root + 'comparer/#v=' + v.slice(0, 4).map(function (x) { return x.slug; }).join(',') + '">Les comparer</a></p>'
      : '<p class="o-vide">Aucune ville gardée. Sur une fiche, touchez « Garder hors ligne ».</p>')
      + (pz.length ? '<h2 id="carnet-pays">Mes pays (' + pz.length + ')</h2><ul class="o-liste">' + pz.map(function (x, i) {
        return '<li><a href="' + root + 'pays/' + E(x.code) + '/"><b>' + E(x.nom) + '</b></a><small>gardé le ' + E(x.date) + '</small><button type="button" data-p="' + i + '">Retirer</button></li>'; }).join('') + '</ul>' : '')
      // 31/12/2026 : cartes taxi gardées depuis la boîte à questions (« montrer au taxi l'adresse de l'hôtel X »)
      + ((c.cartes || []).length ? '<h2 id="carnet-taxi">Mes réponses et cartes taxi (' + c.cartes.length + ')</h2><p class="note">Gardées depuis la boîte à questions (bouton « 📌 Garder ») : lisibles même sans réseau.</p>' + c.cartes.map(function (x, i) {
        return '<details><summary style="cursor:pointer;min-height:44px;display:flex;align-items:center;gap:.5rem"><b>' + E(x.titre) + '</b><small>gardée le ' + E(x.date) + '</small></summary>' + String(x.html || '').replace(/<script[\s\S]*?<\/script>|\son\w+="[^"]*"/gi, '') + '<button type="button" data-taxi="' + i + '">Retirer</button></details>'; }).join('') : '')
      + '<h2 id="carnet-itin">Mes itinéraires (' + it.length + ')</h2>' + (it.length ? '<ul class="o-liste">' + it.map(function (x, i) {
        return '<li><a href="' + E(x.lien) + '"><b>' + E(x.titre) + '</b></a><small>' + x.jours + ' jours · créé le ' + E(x.date) + '</small><button type="button" data-it="' + i + '">Retirer</button></li>'; }).join('') + '</ul>'
        : '<p class="o-vide">Aucun itinéraire gardé.</p>')
      + '<h2 id="carnet-hl">Hors ligne</h2>' + (SW ? '<p class="note">Sans réseau, l’application s’ouvre toujours : accueil, recherche, vos 300 dernières pages consultées et tout ce que vous avez gardé avec « Garder hors ligne » (villes et pays). Elle se met à jour toute seule dès qu’il y a du réseau.</p>'
        + '<p id="carnet-place" class="o-nb">Place utilisée : calcul…</p><div class="o-actions"><button type="button" id="carnet-oublier">Tout oublier</button></div>'
        : '<p class="note">Ce navigateur ne permet pas de garder des pages hors ligne.</p>')
      + '<details id="carnet-sauvegarde"' + (v.length || it.length ? '' : ' open') + '><summary style="cursor:pointer;min-height:44px;display:flex;align-items:center"><h2 style="display:inline;margin:0">Sauvegarde</h2></summary><p class="note">Le carnet est gardé dans ce navigateur. Pour le retrouver sur un autre appareil, exportez-le puis importez-le.</p>'
      + '<div class="o-actions"><button type="button" id="carnet-export">Exporter mon carnet</button><label class="o-bouton">Importer un carnet<input type="file" accept=".json" id="carnet-import" hidden></label><button type="button" id="carnet-vider">Tout effacer</button></div></details>';
    page.querySelectorAll('[data-v]').forEach(function (b) { b.onclick = function () { var c = lire(), x = c.villes.splice(+b.getAttribute('data-v'), 1)[0]; if (x) horsLigne({ oublier: x.slug }); garder(c); rendre(); }; });
    page.querySelectorAll('[data-taxi]').forEach(function (b) { b.onclick = function () { var c = lire(); (c.cartes || []).splice(+b.getAttribute('data-taxi'), 1); garder(c); rendre(); }; });
    page.querySelectorAll('[data-p]').forEach(function (b) { b.onclick = function () { var c = lire(), x = c.pays.splice(+b.getAttribute('data-p'), 1)[0]; if (x) horsLigne({ oublier: 'pays:' + x.code }); garder(c); rendre(); }; });
    place();
    var ob = page.querySelector('#carnet-oublier');
    if (ob) ob.onclick = function () {
      if (!confirm('Effacer de cet appareil toutes les pages gardées hors ligne (pages vues, villes et pays du carnet) ? Vos itinéraires restent.')) return;
      var c = lire(); c.villes = []; c.pays = []; garder(c);
      var w = window.caches;
      (w ? w.keys().then(function (ks) { return Promise.all(ks.filter(function (k) { return k === 'dme-vues' || k === 'dme-carnet-v1'; }).map(function (k) { return w.delete(k); })); }) : Promise.resolve())
        .catch(function () {}).then(rendre);
    };
    page.querySelectorAll('[data-it]').forEach(function (b) { b.onclick = function () { var c = lire(); c.itineraires.splice(+b.getAttribute('data-it'), 1); garder(c); rendre(); }; });
    var vi = page.querySelector('#carnet-vers-itin'); if (vi) vi.onclick = function () { var c = lire(); c.brouillon = (c.villes || []).map(function (x) { return x.slug; }); garder(c); };
    page.querySelectorAll('.rp-som a').forEach(function (a) { a.onclick = function () { var c = document.getElementById(a.getAttribute('href').slice(1)); if (c && c.tagName === 'DETAILS') c.open = true; }; });
    page.querySelector('#carnet-export').onclick = function () {
      var a = document.createElement('a'); a.href = URL.createObjectURL(new Blob([JSON.stringify(lire(), null, 1)], { type: 'application/json' }));
      a.download = 'mon-carnet-dix-mille-escales.json'; a.click();
      // 29/12/2026 : le téléchargement ne se voit pas toujours sur téléphone : une phrase le confirme
      var b = this, n = b.parentNode.querySelector('.carnet-export-ok');
      if (!n) { n = document.createElement('p'); n.className = 'note carnet-export-ok'; n.setAttribute('role', 'status'); b.parentNode.appendChild(n); }
      n.textContent = 'Fichier « mon-carnet-dix-mille-escales.json » enregistré dans vos téléchargements : gardez-le pour retrouver votre carnet sur un autre appareil (« Importer un carnet »).';
    };
    page.querySelector('#carnet-import').onchange = function (e) {
      var fi = e.target.files[0]; if (!fi) return;
      fi.text().then(function (t) { try { var d = JSON.parse(t); var c = lire(); c.villes = (d.villes || []).concat(c.villes || []); c.itineraires = (d.itineraires || []).concat(c.itineraires || []); garder(c); rendre(); } catch (err) { alert('Fichier illisible.'); } });
    };
    page.querySelector('#carnet-vider').onclick = function () { if (confirm('Effacer tout le carnet de cet appareil ?')) { garder({}); rendre(); } };
  }
  function place() {  // place utilisée sur l'appareil, et nombre de pages gardées
    var el = page.querySelector('#carnet-place'); if (!el) return;
    var est = navigator.storage && navigator.storage.estimate ? navigator.storage.estimate() : Promise.resolve({});
    var nb = window.caches ? caches.open('dme-vues').then(function (c) { return c.keys(); }).then(function (ks) { return ks.filter(function (k) { return !/\.json(\.gz)?$/.test(k.url); }).length; }) : Promise.resolve(0);
    var per = navigator.storage && navigator.storage.persisted ? navigator.storage.persisted() : Promise.resolve(false);
    Promise.all([est, nb, per]).then(function (r) {
      var mo = (r[0].usage || 0) / 1048576, c = lire();
      el.textContent = 'Place utilisée : ' + (mo < 10 ? mo.toFixed(1).replace('.', ',') : Math.round(mo)) + ' Mo · ' + r[1] + ' page' + (r[1] > 1 ? 's' : '') + ' vue' + (r[1] > 1 ? 's' : '') + ' gardée' + (r[1] > 1 ? 's' : '') + ' (300 au plus)'
        + ' · ' + (c.villes || []).length + ' ville(s) et ' + (c.pays || []).length + ' pays gardés' + (r[2] ? ' · protégés contre l’effacement automatique' : '');
    }).catch(function () { el.textContent = ''; });
  }
  rendre();
  // Page « Mon carnet » ouverte avec du réseau : les copies des villes et pays gardés sont rafraîchies
  if (SW && navigator.onLine !== false) { (lire().villes || []).slice(0, 50).forEach(function (x) { horsLigne({ garder: fichiers(x.slug) }); }); (lire().pays || []).forEach(function (x) { horsLigne({ garder: fichiersPays(x.code) }); }); }
})();
