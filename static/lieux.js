/* Dix Mille Escales – listes complètes d'adresses, chargées à la demande sur les fiches automatiques.
   La page ne contient que les meilleures adresses ; le bouton « Voir les … adresses » charge toutes les autres
   depuis le fichier compressé lieux.json.gz de la ville, avec une recherche. */
(function () {
  var root = document.body.getAttribute('data-root') || '';
  var slug = location.pathname.replace(/\/index\.html$/, '').replace(/\/$/, '').split('/').pop();
  var donnees = null;
  var JOURS = { Mo: 'lun', Tu: 'mar', We: 'mer', Th: 'jeu', Fr: 'ven', Sa: 'sam', Su: 'dim', PH: 'jours fériés', off: 'fermé' };
  function lireJson(url) {  // fichiers .json.gz : décompressés dans le navigateur
    return fetch(url).then(function (r) { if (!r.ok) throw new Error(r.status); return r.arrayBuffer(); }).then(function (b) {
      var o = new Uint8Array(b);
      if (o[0] === 0x1f && o[1] === 0x8b) {
        if (!('DecompressionStream' in window)) throw new Error('navigateur trop ancien');
        return new Response(new Blob([b]).stream().pipeThrough(new DecompressionStream('gzip'))).json();
      }
      return JSON.parse(new TextDecoder().decode(o));
    });
  }
  function E(t) { return String(t == null ? '' : t).replace(/[&<>"]/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]; }); }
  function nb(n) { return new Intl.NumberFormat('fr-FR').format(n); }
  function carac(c) {
    if (!c) return '';
    function m(x) { return (x < 100 ? String(Math.round(x * 10) / 10).replace('.', ',') : nb(Math.round(x))) + ' m'; }
    function su(x) { return x >= 1e6 ? String(Math.round(x / 1e4) / 100).replace('.', ',') + ' km²' : x >= 1e4 ? nb(Math.round(x / 1e4)) + ' ha' : nb(Math.round(x)) + ' m²'; }
    function an(x) { return x < 0 ? (-x) + ' av. J.-C.' : String(x); }
    var p = [];
    if (c.hauteur) p.push('hauteur ' + m(c.hauteur)); if (c.longueur) p.push('longueur ' + m(c.longueur)); if (c.largeur) p.push('largeur ' + m(c.largeur));
    if (c.superficie) p.push('superficie ' + su(c.superficie)); if (c.altitude) p.push('altitude ' + m(c.altitude));
    var d = c.creation || c.debut || c.ouverture; if (d) p.push('date : ' + an(d));
    if (c.architecte) p.push('architecte : ' + c.architecte.join(', ')); if (c.style) p.push('style : ' + c.style.join(', '));
    if (c.visiteurs_an) p.push(nb(c.visiteurs_an) + ' visiteurs par an'); if (c.protection) p.push('protection : ' + c.protection.join(', '));
    return p.join(' · ');
  }
  function depot() { var m = location.hostname.match(/^([^.]+)\.github\.io$/), seg = location.pathname.split('/').filter(Boolean); return m && seg.length ? m[1] + '/' + seg[0] : 'pablopacaut17-sudo/dix-mille-escales'; }
  function villeNom() { var h = document.querySelector('h1.city'); return h ? h.textContent.replace(/Ville phare|Fiche complète/g, '').trim() : ''; }
  function extras(f, slug) {
    var vn = villeNom(), h = '';
    if (f.wikivoyage) h += '<div class="i wv">« ' + E(f.wikivoyage) + ' » <small>(Wikivoyage)</small></div>';
    var ph = f.histoire && f.histoire.f && f.histoire.f.photo;
    if (ph) h += '<figure class="vignette"><img src="' + E(ph.u) + '" alt="' + E(f.nom) + '" loading="lazy" decoding="async"><figcaption><a href="' + E(ph.page) + '" rel="noopener" target="_blank">' + E(ph.a) + (ph.l ? ' · ' + E(ph.l) : '') + '</a></figcaption></figure>';
    if (f.histoire && f.histoire.f) h += '<div class="i carac">' + E(carac(f.histoire.f)) + '</div>';
    if (f.histoire && f.histoire.r) h += '<details class="histoire"><summary>Histoire</summary><p>' + E(f.histoire.r) + '</p><p><a href="https://fr.wikipedia.org/wiki/' + encodeURIComponent(f.histoire.t.replace(/ /g, '_')) + '" target="_blank" rel="noopener">Lire l’article Wikipédia</a></p></details>';
    (f.avis || []).slice(0, 2).forEach(function (a) { h += '<div class="i avis-l">' + a.note + '/5 · « ' + E(a.texte.slice(0, 300)) + ' » <small>' + E(a.date || '') + '</small></div>'; });
    var corps = 'Lieu : ' + f.nom + '\nIdentifiant : ' + f.id + '\nVille : ' + slug + '\n\nNote (de 1 à 5) : \n\nVotre avis :\n\n\nDate de la visite (mois et année) : \n\n(Votre avis sera publié sur Dix Mille Escales après relecture. Restez courtois et factuel.)';
    var liens = ' <a href="https://www.google.com/maps/search/?api=1&query=' + encodeURIComponent(f.nom + ' ' + vn) + '" target="_blank" rel="noopener nofollow">Avis et photos</a>'
      + ' <a href="https://github.com/' + depot() + '/issues/new?title=' + encodeURIComponent('Avis – ' + f.nom + ' – ' + vn) + '&body=' + encodeURIComponent(corps) + '" target="_blank" rel="noopener nofollow">Donner mon avis</a>';
    return { avant: h, liens: liens };
  }
  function reperes(f) { return [(f.wikidata || f.patrimoine_mondial) ? '★ incontournable' : '', f.wikivoyage ? '✓ recommandé par Wikivoyage' : '', f.avis_n ? String(Math.round(f.avis_moy * 10) / 10).replace('.', ',') + '/5 (' + f.avis_n + ' avis de lecteurs)' : '']; }
  function norm(t) { return (t || '').toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g, ''); }
  function hfr(h) { Object.keys(JOURS).forEach(function (k) { h = h.split(k).join(JOURS[k]); }); return h.replace(/;/g, ' ; '); }
  function item(f) {
    var meta = reperes(f).concat([f.type, f.cuisine, f.etoiles ? f.etoiles + ' étoiles' : '', f.payant === 'oui' ? 'payant' : f.payant === 'non' ? 'gratuit' : '',
      f.fauteuil === 'oui' ? 'accessible en fauteuil' : '', f.terrasse === 'oui' ? 'terrasse' : '', f.vege || '', f.chiens === 'oui' ? 'chiens acceptés' : f.chiens === 'en terrasse' ? 'chiens acceptés en terrasse' : '', f.enfants || '',
      f.rubrique === 'alentours' && f.distance_km ? String(f.distance_km).replace('.', ',') + ' km ' + (f.direction || '') : '',
      f.patrimoine_mondial ? 'patrimoine mondial' : '', f.urgences === 'oui' ? 'service d’urgences' : '']).filter(Boolean).join(' · ');
    var x_ = extras(f, slug);
    var liens = [];
    if (f.site && /^https?:/.test(f.site)) liens.push('<a href="' + E(f.site) + '" rel="nofollow noopener" target="_blank">Site</a>');
    if (f.telephone) liens.push('<a href="tel:' + E(f.telephone.replace(/\s/g, '')) + '">' + E(f.telephone) + '</a>');
    if (f.id) { var p = f.id.slice(4).split('/'); liens.push('<a href="https://www.openstreetmap.org/' + p[0] + '/' + p[1] + '" rel="nofollow noopener" target="_blank">Carte</a>'); }
    return '<li data-type="' + E(f.type) + '" style="--c:var(--' + f.rubrique + ')"><h3>' + E(f.nom) + '</h3><div class="m">' + meta.split(' · ').filter(Boolean).map(function (x) { return '<span' + (/incontournable|Wikivoyage|avis de lecteurs/.test(x) ? ' class="rep"' : '') + '>' + E(x) + '</span>'; }).join('') + '</div>'
      + (f.adresse ? '<div class="i">' + E(f.adresse) + '</div>' : '') + (f.horaires ? '<div class="i">Horaires : ' + E(hfr(f.horaires)) + '</div>' : '')
      + x_.avant + '<div class="i liens">' + liens.join(' ') + x_.liens + '</div></li>';
  }
  function lier(scope) {
  scope.querySelectorAll('.tout-voir[data-rub]').forEach(function (b) {
    if (b.dataset.lie) return; b.dataset.lie = '1';
    b.addEventListener('click', function () {
      var rub = b.getAttribute('data-rub'), section = b.closest('section'), ul = section.querySelector('ul.places');
      b.disabled = true; b.textContent = 'Chargement…';
      (donnees ? Promise.resolve(donnees) : lireJson(root + 'villes/' + slug + '/lieux.json.gz')).then(function (d) {
        donnees = d;
        var tous = d.lieux.filter(function (f) { return f.rubrique === rub; }).sort(function (x, y) { return ((y.wikidata || y.patrimoine_mondial) ? 2 : 0) + (y.wikivoyage ? 1 : 0) - ((x.wikidata || x.patrimoine_mondial) ? 2 : 0) - (x.wikivoyage ? 1 : 0) || (y.avis_moy || 0) - (x.avis_moy || 0); }), vus = 120, filtre = '', type = '';
        var outils = document.createElement('div');
        outils.className = 'chips';
        var types = {}; tous.forEach(function (f) { types[f.type] = (types[f.type] || 0) + 1; });
        outils.innerHTML = '<input type="search" class="recherche-lieux" placeholder="Chercher un nom, une rue, une cuisine…" aria-label="Chercher une adresse">'
          + '<button type="button" class="chip" data-t="" aria-pressed="true">Tout (' + tous.length + ')</button>'
          + Object.keys(types).sort(function (x, y) { return types[y] - types[x]; }).slice(0, 10).map(function (t) {
            return '<button type="button" class="chip" data-t="' + E(t) + '" aria-pressed="false">' + E(t) + ' (' + types[t] + ')</button>'; }).join('');
        ul.parentNode.insertBefore(outils, ul);
        var plus = document.createElement('button'); plus.type = 'button'; plus.className = 'tout-voir';
        function rendre() {
          var q = norm(filtre), l = tous.filter(function (f) { return (!type || f.type === type) && (!q || norm(f.nom + ' ' + (f.adresse || '') + ' ' + (f.cuisine || '') + ' ' + f.type).indexOf(q) > -1); });
          ul.innerHTML = l.slice(0, vus).map(item).join('') || '<li>Aucune adresse ne correspond.</li>';
          plus.hidden = l.length <= vus; plus.textContent = 'Afficher plus (' + (l.length - vus) + ' restantes)';
        }
        outils.querySelector('input').addEventListener('input', function (e) { filtre = e.target.value; vus = 120; rendre(); });
        outils.querySelectorAll('.chip').forEach(function (c) { c.addEventListener('click', function () { type = c.getAttribute('data-t'); vus = 120;
          outils.querySelectorAll('.chip').forEach(function (x) { x.setAttribute('aria-pressed', x === c ? 'true' : 'false'); }); rendre(); }); });
        plus.addEventListener('click', function () { vus += 240; rendre(); });
        b.replaceWith(plus);
        rendre();
      }).catch(function () { b.disabled = false; b.textContent = 'Chargement impossible, réessayer'; });
    });
  });
  }
  window.DME_lierBoutons = lier;
  lier(document);
})();
