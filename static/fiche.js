/* Dix Mille Escales – construction des fiches légères (villes de moins de 300 000 habitants environ).
   La page ne contient que le titre et l'introduction ; tout le reste est construit ici, dans le navigateur,
   à partir des fichiers compressés donnees.json.gz et lieux.json.gz de la ville. */
(function () {
  var zone = document.getElementById('fiche-dyn');
  if (!zone) return;
  var root = document.body.getAttribute('data-root') || '../../', slug = zone.getAttribute('data-slug');
  var MOIS = ['janvier', 'février', 'mars', 'avril', 'mai', 'juin', 'juillet', 'août', 'septembre', 'octobre', 'novembre', 'décembre'];
  var MC = ['janv', 'févr', 'mars', 'avr', 'mai', 'juin', 'juil', 'août', 'sept', 'oct', 'nov', 'déc'];
  var RUB = [['voir', 'À voir', 'Monuments, musées, belvédères, parcs et sites.'], ['manger', 'Manger et boire', 'Restaurants, cafés, bars et glaciers.'],
    ['dormir', 'Dormir', 'Hôtels, auberges et maisons d’hôtes.'], ['faire', 'Activités', 'Plages, sports, loisirs.'], ['acheter', 'Acheter', 'Marchés, boutiques et artisanat.'], ['bouger', 'Gares et stations', 'Gares, stations, gares routières et terminaux de ferry.']];
  var GUIDE = [['comprendre', 'Comprendre {v}'], ['circuler', 'Se déplacer'], ['voir', 'Le guide : que voir'], ['faire', 'Le guide : que faire'], ['manger', 'Le guide : où manger'], ['sortir', 'Sortir le soir'], ['loger', 'Le guide : où dormir'], ['acheter', 'Le guide : shopping'], ['securite', 'Sécurité sur place'], ['sante', 'Santé'], ['communiquer', 'Communiquer'], ['respecter', 'Coutumes et savoir-vivre'], ['environs', 'Le guide : aux environs']];
  var JOURS = { Mo: 'lun', Tu: 'mar', We: 'mer', Th: 'jeu', Fr: 'ven', Sa: 'sam', Su: 'dim', PH: 'jours fériés', off: 'fermé' };
  function AUT(a) {  // 31/12/2026 : crédit photo « https://www.pxfuel.com/ » → « pxfuel.com » ; vide ou « unknown » → « auteur inconnu » (même règle que build.py)
    a = String(a || '').replace(/\s+/g, ' ').trim();
    if (!a || /^(unknown|inconnu|unknown author|auteur inconnu|anonymous|anonyme)( author)?$/i.test(a)) return 'auteur inconnu';
    var m = a.match(/^(?:https?:\/\/)?(?:www\.)?([a-z0-9.-]+\.[a-z]{2,})(?:\/\S*)?$/i);
    return m ? m[1] : a;
  }
  // 01/01/2027 : comme build.py, une valeur qui contient « < » est déjà du HTML (lien « Langue des signes » affiché en code brut
  // sur les fiches légères, ligne « Paiements »)
  var HTML_OK = { 'Heure locale': 1, 'Décalage': 1, 'Saison': 1, 'Monnaie': 1, 'Soleil aujourd’hui': 1, 'Lune ce soir': 1, 'Week-end': 1, 'Pourboire': 1, 'Eau du robinet': 1 };  // 29/12/2026 : pourboire et eau (texte déjà échappé par build.py + lien Wikivoyage) s'affichaient en code HTML brut, et la longue adresse faisait déborder l'onglet « Pratique » sur téléphone
  function lireJson(url) {
    return fetch(url).then(function (r) { if (!r.ok) throw new Error(r.status); return r.arrayBuffer(); }).then(function (b) {
      var o = new Uint8Array(b);
      if (o[0] === 0x1f && o[1] === 0x8b) {
        if (!('DecompressionStream' in window)) throw new Error('ancien');
        return new Response(new Blob([b]).stream().pipeThrough(new DecompressionStream('gzip'))).json();
      }
      return JSON.parse(new TextDecoder().decode(o));
    });
  }
  function E(t) { return String(t == null ? '' : t).replace(/[&<>"]/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]; }); }
  function nb(n) { return new Intl.NumberFormat('fr-FR').format(n); }
  function v(x) { return String(x).replace('.', ','); }
  function hfr(h) { Object.keys(JOURS).forEach(function (k) { h = h.split(k).join(JOURS[k]); }); return h.replace(/;/g, ' ; '); }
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
    if (ph) h += '<figure class="vignette"><img src="' + E(ph.u) + '" alt="' + E(f.nom) + '" loading="lazy" decoding="async"><figcaption><a href="' + E(ph.page) + '" rel="noopener" target="_blank">' + E(AUT(ph.a)) + (ph.l ? ' · ' + E(ph.l) : '') + '</a></figcaption></figure>';
    if (f.histoire && f.histoire.f) h += '<div class="i carac">' + E(carac(f.histoire.f)) + '</div>';
    if (f.histoire && f.histoire.r) h += '<details class="histoire"><summary>Histoire</summary><p>' + E(f.histoire.r) + '</p><p><a href="https://fr.wikipedia.org/wiki/' + encodeURIComponent(f.histoire.t.replace(/ /g, '_')) + '" target="_blank" rel="noopener">Lire l’article Wikipédia</a></p></details>';
    (f.avis || []).slice(0, 2).forEach(function (a) { h += '<div class="i avis-l">' + a.note + '/5 · « ' + E(a.texte.slice(0, 300)) + ' » <small>' + E(a.date || '') + '</small></div>'; });
    var corps = 'Lieu : ' + f.nom + '\nIdentifiant : ' + f.id + '\nVille : ' + slug + '\n\nNote (de 1 à 5) : \n\nVotre avis :\n\n\nDate de la visite (mois et année) : \n\n(Votre avis sera publié sur Dix Mille Escales après relecture. Restez courtois et factuel.)';
    var liens = ' <a href="https://www.google.com/maps/search/?api=1&query=' + encodeURIComponent(f.nom + ' ' + vn) + '" target="_blank" rel="noopener nofollow">Avis et photos</a>'
      + ' <a href="https://github.com/' + depot() + '/issues/new?title=' + encodeURIComponent('Avis – ' + f.nom + ' – ' + vn) + '&body=' + encodeURIComponent(corps) + '" target="_blank" rel="noopener nofollow">Donner mon avis</a>';
    return { avant: h, liens: liens };
  }
  function reperes(f) { return [(f.wikidata || f.patrimoine_mondial) ? '★ incontournable' : '', f.wikivoyage ? '✓ recommandé par Wikivoyage' : '', f.avis_n ? String(Math.round(f.avis_moy * 10) / 10).replace('.', ',') + '/5 (' + f.avis_n + ' avis de lecteurs)' : '']; }
  function srcMeteo(l) {  // même texte que source_meteo_passee() de build.py
    var st = l.map(function (j) { return j.station; }).filter(function (x, i, t) { return x && t.indexOf(x) === i; }).sort();
    if (!st.length) return 'Open-Meteo, CC BY 4.0';
    return (l.some(function (j) { return !j.station; }) ? 'Open-Meteo, CC BY 4.0 ; ' : '') + 'relevés de la station météo ' + E(st.join(', ')) + ', NOAA GHCN-Daily, domaine public';
  }
  // Dates de la NOAA NCEI (« 1883-08-00 », années négatives) et mois les plus exposés aux cyclones : comme date_ncei_fr() et _cle_mois() de build.py
  function dNcei(d) { var ML = ['janvier', 'février', 'mars', 'avril', 'mai', 'juin', 'juillet', 'août', 'septembre', 'octobre', 'novembre', 'décembre'], neg = d.charAt(0) === '-', p = (neg ? d.slice(1) : d).split('-'), an = parseInt(p[0], 10) + (neg ? ' av. J.-C.' : ''), m = parseInt(p[1], 10) || 0, j = parseInt(p[2], 10) || 0;
    return m && j ? j + ' ' + ML[m - 1] + ' ' + an : m ? ML[m - 1] + ' ' + an : String(an); }
  function moisCyclones(mo) { var tot = mo.reduce(function (a, b) { return a + b; }, 0) || 1, ix = [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11];
    var top = ix.slice().sort(function (a, b) { return mo[b] - mo[a] || a - b; }).slice(0, 4).sort(function (a, b) { return a - b; }).filter(function (i) { return mo[i] && mo[i] / tot >= 0.15; });
    return top.length ? top : [ix.reduce(function (a, b) { return mo[b] > mo[a] ? b : a; }, 0)]; }
  function sec(id, titre, corps) { return '<section class="block" id="' + id + '"><h2>' + titre + '</h2>' + corps + '</section>'; }
  function prose(t, ouvert) {
    var b = [], p = 0;
    (t || '').split('\n').map(function (l) { return l.trim(); }).filter(Boolean).forEach(function (l) {
      if (l.length < 70 && !/[.:»)\]]$/.test(l)) b.push('<h4>' + E(l) + '</h4>'); else { b.push('<p>' + E(l) + '</p>'); p++; }
    });
    var n = 0, cut = -1;
    for (var i = 0; i < b.length; i++) { if (b[i].indexOf('<p>') === 0) { n++; if (n === (ouvert || 3) + 1) { cut = i; break; } } }
    if (cut < 0) return '<div class="prose">' + b.join('') + '</div>';
    return '<div class="prose">' + b.slice(0, cut).join('') + '<details class="more"><summary>Lire la suite</summary>' + b.slice(cut).join('') + '</details></div>';
  }
  function lieu(f) {
    var x_ = extras(f, slug);
    var meta = reperes(f).concat([f.type, f.cuisine, f.etoiles ? f.etoiles + ' étoiles' : '', f.fauteuil === 'oui' ? 'accessible en fauteuil' : '', f.terrasse === 'oui' ? 'terrasse' : '', f.vege || '', f.chiens === 'oui' ? 'chiens acceptés' : f.chiens === 'en terrasse' ? 'chiens acceptés en terrasse' : '', f.enfants || '', f.wifi === 'payant' ? 'Wi-Fi payant' : f.wifi === 'oui' ? 'Wi-Fi' : '']).filter(Boolean).join(' · ');
    var p = f.id ? f.id.slice(4).split('/') : null;
    return '<li style="--c:var(--' + f.rubrique + ')"><h3>' + E(f.nom) + '</h3><div class="m">' + meta.split(' · ').filter(Boolean).map(function (x) { return '<span' + (/incontournable|Wikivoyage|avis de lecteurs/.test(x) ? ' class="rep"' : '') + '>' + E(x) + '</span>'; }).join('') + '</div>'
      + (f.adresse ? '<div class="i">' + E(f.adresse) + '</div>' : '') + (f.horaires ? '<div class="i">Horaires : ' + E(hfr(f.horaires)) + '</div>' : '')
      + x_.avant + '<div class="i liens">' + (f.site && /^https?:/.test(f.site) ? '<a href="' + E(f.site) + '" rel="nofollow noopener" target="_blank">Site</a> ' : '')
      + (p ? '<a href="https://www.openstreetmap.org/' + p[0] + '/' + p[1] + '" rel="nofollow noopener" target="_blank">Carte</a>' : '') + x_.liens + '</div></li>';
  }
  function duree(km) { var h = km * 1.3 / 70; return h < 1 ? Math.max(10, Math.round(h * 12) * 5) + ' min' : Math.floor(h) + ' h ' + String(Math.round(h % 1 * 12) * 5).padStart(2, '0'); }

  Promise.all([lireJson(root + 'villes/' + slug + '/donnees.json.gz'),
               lireJson(root + 'villes/' + slug + '/lieux.json.gz').catch(function () { return null; })]).then(function (r) {
    var d = r[0], L = r[1], c = d.complet || {}, h = '';
    // Photo
    // Photo de tête : 960 px sur téléphone au lieu de 1 600 (29/12/2026, Finition et vitesse)
    function srcset(u) {
      if (!/Special:FilePath/.test(u) || !/[?&]width=\d+/.test(u)) return '';
      return ' srcset="' + E([960, 1280, 1600].map(function (w) { return u.replace(/([?&]width=)\d+/, '$1' + w) + ' ' + w + 'w'; }).join(', ')) + '" sizes="(max-width: 700px) 320px, 100vw" fetchpriority="high"';  // téléphone : la 960 px (29/12/2026)
    }
    if (c.photo) {
      var cr = [c.photo.auteur && AUT(c.photo.auteur), c.photo.licence].filter(Boolean).join(' · ') || 'Wikimedia Commons';
      document.querySelector('.hero').insertAdjacentHTML('beforebegin', '<figure class="hero-photo"><img src="' + E(c.photo.url) + '"' + srcset(c.photo.url) + ' alt="Vue de ' + E(d.nom) + '" decoding="async"><figcaption>Photo : <a href="' + E(c.photo.page) + '" rel="noopener" target="_blank">' + E(cr) + '</a></figcaption></figure>');
    }
    if (c.blason) document.querySelector('.city').insertAdjacentHTML('afterbegin', '<img class="blason" src="' + E(c.blason.url) + '" alt="Blason de ' + E(d.nom) + '">');
    // Fiche d'identité
    h += '<section class="facts" aria-label="Fiche d’identité"><dl>' + (c.facts || []).map(function (x) { return '<div><dt>' + E(x[0]) + '</dt><dd>' + (HTML_OK[x[0]] || /</.test(x[1]) ? x[1] : E(x[1])) + '</dd></div>'; }).join('') + '</dl></section>';
    if (d.securite && d.securite.niveau >= 2) h += '<p class="alerte" style="--a:#C99A00"><b>Sécurité : niveau ' + d.securite.niveau + ' sur 4, ' + E(d.securite.libelle.toLowerCase()) + '.</b> Consultez les Conseils aux voyageurs du ministère des Affaires étrangères avant de partir.</p>';
    if (c.resume) h += sec('en-bref', 'En bref', prose(c.resume, 4));
    var txt = c.textes || {};
    if (txt.histoire || (c.evenements && c.evenements.length) || d.fondation) {
      var fr = (d.fondation ? [{ nom: d.fondation_libelle || 'Fondation', date: d.fondation, big: 1 }] : []).concat(c.evenements || []);
      h += sec('histoire', 'Histoire', (fr.length ? '<ol class="timeline">' + fr.map(function (e) { return '<li class="' + (e.big ? 'big' : '') + '"><b>' + E(e.date || 'Date inconnue') + '</b>' + E(e.nom) + '</li>'; }).join('') + '</ol>' : '') + (txt.histoire ? prose(txt.histoire, 4) : ''));
    }
    if (d.meteo) h += sec('meteo', 'Météo des 7 prochains jours', '<div class="weather">' + d.meteo.map(function (j) { return '<div><p class="d" style="margin:0">' + E(j.date.slice(8, 10) + '/' + j.date.slice(5, 7)) + '</p><p class="w">' + E(j.ciel) + '</p><p class="t" style="margin:0">' + Math.round(j.max) + '°</p><p class="d" style="margin:0">' + Math.round(j.min) + '°</p></div>'; }).join('') + '</div>');
    // Archives (règle de Pablo du 05/12/2026 : toute donnée doit pouvoir être lue) : même rendu que meteo_passee_html() de build.py
    if (d.meteo_passee && d.meteo_passee.length) h += sec('meteo-passee', 'Le temps des derniers jours', '<div style="overflow-x:auto"><table class="tab-meteo"><thead><tr><th>Jour</th><th>Températures</th><th>Pluie</th><th>Vent max</th><th>Soleil</th></tr></thead><tbody>'
      + d.meteo_passee.slice().reverse().map(function (j) { return '<tr><td>' + E(j.date.slice(8, 10) + '/' + j.date.slice(5, 7)) + '</td><td>' + Math.round(j.min) + ' à ' + Math.round(j.max) + ' °C</td><td>' + (j.pluie ? String(j.pluie).replace('.', ',') + ' mm' : '–') + '</td><td>' + (j.vent == null ? '' : Math.round(j.vent) + ' km/h') + '</td><td>' + (j.soleil == null ? '' : String(j.soleil).replace('.', ',') + ' h') + '</td></tr>'; }).join('')
      + '</tbody></table></div><p class="note">Archives du guide : le temps de chaque jour est gardé pour toujours (' + srcMeteo(d.meteo_passee) + '). Demandez par exemple « quel temps faisait-il le 4 décembre ? » dans la boîte à questions.</p>');
    // Ce qui a changé récemment (journal des lieux, 07/12/2026) : même rendu que changements_html() de build.py
    if (d.changements && d.changements.length) { var CHL_ = { nom: 'nom', horaires: 'horaires', adresse: 'adresse', type: 'catégorie', payant: 'entrée payante', site: 'site web', telephone: 'téléphone', fauteuil: 'accès en fauteuil' };
      h += sec('changements', 'Ce qui a changé récemment', '<ul>' + d.changements.slice(0, 12).map(function (x) { var dt = '<b>' + E(x[0].slice(8, 10) + '/' + x[0].slice(5, 7)) + '</b> : ';
        if (x[1] === 'disparu') return '<li>' + dt + '<b>' + E(x[2]) + '</b>' + (x[3] ? ' (' + E(x[3]) + ')' : '') + ' n’apparaît plus dans OpenStreetMap (fermé ou retiré ?), vu pour la dernière fois le ' + (x[4] ? E(x[4].slice(8, 10) + '/' + x[4].slice(5, 7) + '/' + x[4].slice(0, 4)) : '?') + ' ; retiré de la fiche</li>';
        return x[1] === 'nouveau' ? '<li>' + dt + 'nouveau lieu, <b>' + E(x[2]) + '</b>' + (x[3] ? ' (' + E(x[3]) + ')' : '') + '</li>'
          : '<li>' + dt + E(x[2]) + ', ' + E(CHL_[x[3]] || x[3]) + ' : ' + (x[4] == null || x[4] === '' ? 'non renseigné' : E(String(x[4]))) + ' → ' + (x[5] == null || x[5] === '' ? 'retiré' : E(String(x[5]))) + '</li>'; }).join('')
        + '</ul><p class="note">Archives du guide : à chaque nouvelle lecture d’OpenStreetMap (contributeurs, ODbL), les nouveaux lieux, les changements d’horaires, de nom ou d’adresse et les lieux qui ont disparu sont gardés avec leur date.</p>'); }
    // La population au fil du temps (archives Wikidata, 07/12/2026) : même rendu que population_hist_html() de build.py
    if (d.population_hist && d.population_hist.length >= 2) { var PH = d.population_hist; h += sec('population-histoire', 'La population au fil du temps', '<div class="table-scroll"><table><thead><tr><th>Année</th><th>Habitants</th><th>Évolution</th></tr></thead><tbody>'
      + PH.map(function (x, k) { var e = k ? (x[1] >= PH[k - 1][1] ? '+' : '−') + String(Math.round(Math.abs(x[1] / PH[k - 1][1] - 1) * 1000) / 10).replace('.', ',') + ' %' : ''; return '<tr><td>' + x[0] + '</td><td class="num">' + String(x[1]).replace(/\B(?=(\d{3})+(?!\d))/g, '\u202f') + '</td><td class="num">' + e + '</td></tr>'; }).join('')
      + '</tbody></table></div><p class="note">Archives du guide : recensements et estimations datés de Wikidata (CC0), gardés même quand une valeur plus récente arrive. Demandez par exemple « population en 1990 » dans la boîte à questions.</p>'); }
    // Séismes (USGS, domaine public) et volcans (Wikidata, CC0), 08/12/2026 : même rendu que risques_html() de build.py
    if (d.risques && (d.risques.seismes || d.risques.recents || d.risques.volcans || d.risques.eruptions || d.risques.meurtriers)) {
      var RQ = d.risques, mg = function (m) { return String(m).replace('.', ','); }, df = function (s) { return s.slice(8, 10) + '/' + s.slice(5, 7) + '/' + s.slice(0, 4); }, hq = '';
      if (RQ.seismes) hq += '<p class="lead">' + nb(RQ.seismes_n) + ' séisme' + (RQ.seismes_n > 1 ? 's' : '') + ' de magnitude 6 ou plus depuis 1900 à moins de 300 km de la ville' + (RQ.seismes_n > 1 ? '. Les plus forts :' : ' :') + '</p><div class="table-scroll"><table><thead><tr><th>Date</th><th>Magnitude</th><th>Distance</th><th>Profondeur</th></tr></thead><tbody>'
        + RQ.seismes.map(function (s) { return '<tr><td>' + df(s[0]) + '</td><td><b>' + mg(s[1]) + '</b></td><td>' + s[2] + ' km</td><td>' + s[3] + ' km</td></tr>'; }).join('') + '</tbody></table></div>';
      else hq += '<p class="lead">Aucun séisme de magnitude 6 ou plus recensé depuis 1900 à moins de 300 km.</p>';
      if (RQ.recents) hq += '<p>Séismes ressentis possibles ces 12 derniers mois (magnitude 4,5 ou plus, à moins de 250 km) : ' + RQ.recents.map(function (s) { return df(s[0]) + ', magnitude ' + mg(s[1]) + ' à ' + s[2] + ' km'; }).join(' ; ') + '.</p>';
      if (RQ.meurtriers) hq += '<p>' + nb(RQ.meurtriers_n) + ' séisme' + (RQ.meurtriers_n > 1 ? 's' : '') + ' meurtrier' + (RQ.meurtriers_n > 1 ? 's' : '') + ' recensé' + (RQ.meurtriers_n > 1 ? 's' : '') + ' depuis l’Antiquité à moins de 300 km (' + nb(RQ.meurtriers_morts) + ' victime' + (RQ.meurtriers_morts > 1 ? 's' : '') + ' au total)' + (RQ.meurtriers_n > 1 ? ', les plus meurtriers' : '') + ' :</p><ul>' + RQ.meurtriers.map(function (x) { return '<li>' + dNcei(x[0]) + ' : ' + E(x[1]) + ' (' + x[2] + ' km)' + (x[3] ? ', magnitude ' + mg(x[3]) : '') + ', <b>' + nb(x[4]) + ' mort' + (x[4] > 1 ? 's' : '') + '</b></li>'; }).join('') + '</ul>';
      if (RQ.volcans) hq += '<p>Volcans actifs depuis la dernière glaciation à moins de 150 km :</p><ul>' + RQ.volcans.map(function (x) { return '<li><a href="https://volcano.si.edu/volcano.cfm?vn=' + E(x[4]) + '" target="_blank" rel="noopener">' + E(x[0]) + '</a> : ' + x[1] + ' km' + (x[2] != null ? ', ' + nb(x[2]) + ' m' : '') + (x[3] ? ', ' + E(x[3]) : '') + '</li>'; }).join('') + '</ul>';
      if (RQ.eruptions) hq += '<p>' + nb(RQ.eruptions_n) + ' éruption' + (RQ.eruptions_n > 1 ? 's' : '') + ' significative' + (RQ.eruptions_n > 1 ? 's' : '') + ' (victimes, dégâts ou forte explosivité) à moins de 150 km' + (RQ.eruptions_n > 1 ? ', les plus récentes' : '') + ' :</p><ul>' + RQ.eruptions.map(function (x) { return '<li>' + dNcei(x[0]) + ' : ' + E(x[1]) + ' (' + x[2] + ' km)' + (x[3] != null ? ', indice d’explosivité ' + x[3] : '') + (x[4] ? ', ' + nb(x[4]) + ' mort' + (x[4] > 1 ? 's' : '') : '') + '</li>'; }).join('') + '</ul>';
      h += sec('seismes-volcans', 'Séismes et volcans', hq + '<p class="note">Séismes : catalogue de l’USGS (Institut d’études géologiques des États-Unis), domaine public. Volcans : Wikidata (CC0), volcans recensés par le Global Volcanism Program du Smithsonian (lien vers sa fiche). ' + (RQ.meurtriers ? 'Séismes meurtriers : base des séismes significatifs de la NOAA NCEI (domaine public). ' : '') + (RQ.eruptions ? 'Éruptions : base des éruptions volcaniques significatives de la NOAA NCEI (domaine public). ' : '') + 'Demandez par exemple « séismes à ' + E(d.nom) + ' » dans la boîte à questions.</p>');
    }
    // Végétariens, chiens, petit budget (OpenStreetMap), 15/12/2026 : même rendu que voyageurs_html() de build.py
    // 29/12/2026 : lieux.json.gz est un objet { lieux: [...] } : la section n'apparaissait sur AUCUNE fiche légère (≈ 64 000 villes)
    var LV = L && L.lieux ? L.lieux : (Array.isArray(L) ? L : []);
    if (LV.length) {
      var vyp = function (l) { return l.sort(function (a, b) { return (a.distance_km || 99) - (b.distance_km || 99); }).slice(0, 5); }, vyh = '';
      [['Végétarien et végan', vyp(LV.filter(function (f) { return f.rubrique === 'manger' && f.vege; })), 'restaurant végétarien à '],
       ['Avec son chien', vyp(LV.filter(function (f) { return f.chiens === 'oui' || f.chiens === 'en terrasse' || f.type === 'Parc à chiens'; })), 'hôtel acceptant les chiens à '],
       ['En famille', vyp(LV.filter(function (f) { return f.enfants && (f.rubrique === 'manger' || f.rubrique === 'dormir'); })), 'restaurant avec chaise haute à '],
       ['Dormir pas cher', vyp(LV.filter(function (f) { return f.rubrique === 'dormir' && /^(Auberge de jeunesse|Camping|Maison d’hôtes)$/.test(f.type); })), 'dormir pas cher à '],
       ['Manger pas cher', vyp(LV.filter(function (f) { return f.type === 'Restauration rapide' || (f.rubrique === 'acheter' && /^(Marché|Boulangerie)$/.test(f.type)); })), 'manger pas cher à ']].forEach(function (g) {
        if (!g[1].length) return;
        vyh += '<p><b>' + g[0] + '</b> <span class="note">(« ' + E(g[2] + d.nom) + ' » dans la boîte à questions)</span></p><ul>' + g[1].map(function (f) {
          var det = [f.type, g[0].charAt(0) === 'V' ? f.vege : '', g[0].charAt(0) === 'A' && f.chiens ? 'chiens acceptés' + (f.chiens === 'en terrasse' ? ' en terrasse' : '') : '', g[0].charAt(0) === 'E' ? f.enfants : '', f.distance_km != null ? String(f.distance_km).replace('.', ',') + ' km' : ''].filter(Boolean).join(' · ');
          return '<li>' + E(f.nom) + ' <span class="note">' + E(det) + '</span></li>';
        }).join('') + '</ul>';
      });
      if (vyh) h += sec('voyageurs', 'Végétariens, chiens et petit budget', vyh + '<p class="note">Source : OpenStreetMap (ODbL), régimes « diet », animaux « dog » / « pets », familles « changing_table » / « highchair » / « kids_area », types d’hébergement ; OpenStreetMap ne donne pas les prix. Distance depuis le centre.</p>');
    }
    // Parcs naturels régionaux et réserves naturelles (Wikidata, CC0), 15/12/2026 : même rendu que parcs_autres_html() de build.py
    if (d.parcs_autres && d.parcs_autres.length) {
      h += sec('parcs-regionaux', 'Parcs naturels régionaux et réserves naturelles', '<p class="lead">Dont le centre est à moins de 50 km :</p><ul>' + d.parcs_autres.map(function (x) {
        var det = [x[2] === 'regional' ? 'parc naturel régional' : 'réserve naturelle', 'centre à ' + x[1] + ' km'];
        if (x[3]) det.push((x[3] >= 100 ? nb(x[3]) : String(x[3]).replace('.', ',')) + ' km²');
        return '<li><b>' + (x[4] ? '<a href="https://fr.wikipedia.org/wiki/' + encodeURIComponent(x[4].replace(/ /g, '_')) + '" target="_blank" rel="noopener">' + E(x[0]) + '</a>' : E(x[0])) + '</b> : ' + det.join(', ') + '</li>';
      }).join('') + '</ul><p class="note">Source : Wikidata (CC0) ; distance à vol d’oiseau jusqu’au point central.</p>');
    }
    // Parcs nationaux (Wikidata, CC0), 14/12/2026 : même rendu que parcs_html() de build.py
    if (d.parcs && d.parcs.length) {
      h += sec('parcs', 'Parcs nationaux', '<p class="lead">Parc' + (d.parcs.length > 1 ? 's nationaux' : ' national') + ' dont le centre est à moins de 100 km :</p><ul>' + d.parcs.map(function (x) {
        var det = ['centre à ' + x[1] + ' km'];
        if (x[2]) det.push((x[2] >= 100 ? nb(x[2]) : String(x[2]).replace('.', ',')) + ' km²');
        if (x[3]) det.push('créé en ' + x[3]);
        if (x[4]) det.push('catégorie UICN ' + x[4]);
        return '<li><b>' + (x[5] ? '<a href="https://fr.wikipedia.org/wiki/' + encodeURIComponent(x[5].replace(/ /g, '_')) + '" target="_blank" rel="noopener">' + E(x[0]) + '</a>' : E(x[0])) + '</b> : ' + det.join(', ') + '</li>';
      }).join('') + '</ul><p class="note">Source : Wikidata (CC0), parcs nationaux ; distance à vol d’oiseau jusqu’au point central du parc. Demandez par exemple « parcs nationaux près de ' + E(d.nom) + ' » dans la boîte à questions.</p>');
    }
    // Tsunamis (NOAA NCEI) et cyclones (NOAA IBTrACS), domaine public, 08/12/2026 au soir : même rendu que tsunamis_cyclones_html() de build.py
    if (d.risques && (d.risques.tsunamis || d.risques.cyclones)) {
      var TC = d.risques, ht = '', ML = ['janvier', 'février', 'mars', 'avril', 'mai', 'juin', 'juillet', 'août', 'septembre', 'octobre', 'novembre', 'décembre'];
      var dC = function (s) { var M = ['janv.', 'févr.', 'mars', 'avr.', 'mai', 'juin', 'juil.', 'août', 'sept.', 'oct.', 'nov.', 'déc.']; return parseInt(s.slice(8, 10), 10) + ' ' + M[parseInt(s.slice(5, 7), 10) - 1] + ' ' + s.slice(0, 4); };
      if (TC.cyclones) {
        var cn = TC.cyclones_n, co = TC.ouragans_n || 0;
        ht += '<p class="lead">' + nb(cn) + ' tempête' + (cn > 1 ? 's' : '') + ' tropicale' + (cn > 1 ? 's' : '') + (cn > 1 ? ' sont passées' : ' est passée') + ' à moins de 150 km depuis 1980' + (co ? ', dont ' + nb(co) + ' à la force d’un ouragan, typhon ou cyclone (119 km/h ou plus)' : '') + '.</p>'
          + '<p>Saison la plus exposée : <b>' + moisCyclones(TC.cyclones_mois).map(function (i) { return ML[i]; }).join(', ') + '</b>. Dernière en date : ' + E(TC.cyclone_dernier[1] || 'tempête sans nom') + ', ' + dC(TC.cyclone_dernier[0]) + '.</p>'
          + '<div class="table-scroll"><table><thead><tr><th>Tempête</th><th>Date</th><th>Vent max. dans les parages</th><th>Distance</th></tr></thead><tbody>'
          + TC.cyclones.map(function (x) { return '<tr><td>' + E(x[1] || 'sans nom') + '</td><td>' + dC(x[0]) + '</td><td><b>' + x[2] + ' km/h</b></td><td>' + x[3] + ' km</td></tr>'; }).join('') + '</tbody></table></div>';
      }
      if (TC.tsunamis) {
        var tn = TC.tsunamis_n;
        ht += '<p' + (TC.cyclones ? '' : ' class="lead"') + '>' + nb(tn) + ' tsunami' + (tn > 1 ? 's' : '') + ' observé' + (tn > 1 ? 's' : '') + ' sur les côtes à moins de 50 km' + (TC.tsunami_max ? ' ; la plus haute vague : <b>' + String(TC.tsunami_max[0]).replace('.', ',') + ' m</b> (' + dNcei(TC.tsunami_max[1]) + ', ' + E(TC.tsunami_max[2]) + ')' : '') + (tn > 1 ? '. Les plus récents :' : ' :') + '</p><ul>'
          + TC.tsunamis.map(function (x) { return '<li>' + dNcei(x[0]) + ' : ' + E(x[1]) + ' (' + x[2] + ' km)' + (x[3] ? ', vague de ' + String(x[3]).replace('.', ',') + ' m' : '') + (x[4] ? ', ' + nb(x[4]) + ' mort' + (x[4] > 1 ? 's' : '') : '') + (x[5] ? ', cause : ' + E(x[5]) : '') + '</li>'; }).join('') + '</ul>';
      }
      h += sec('tsunamis-cyclones', 'Tsunamis et cyclones', ht + '<p class="note">Cyclones : trajectoires IBTrACS de la NOAA (domaine public), tempêtes d’au moins 63 km/h depuis 1980. Tsunamis : base mondiale des tsunamis historiques de la NOAA NCEI (domaine public), tsunamis jugés probables ou certains. Demandez par exemple « cyclones à ' + E(d.nom) + ' » ou « tsunamis à ' + E(d.nom) + ' » dans la boîte à questions.</p>');
    }
    // Catastrophes naturelles (GDACS, Commission européenne, CC BY 4.0), 08/12/2026 : même rendu que gdacs_html() de build.py
    if (d.catastrophes) {
      var GD = d.catastrophes, GT = { EQ: 'séisme', TC: 'cyclone tropical', FL: 'inondation', VO: 'éruption volcanique', DR: 'sécheresse', WF: 'feu de forêt' }, GN = { Red: 'rouge', Orange: 'orange', Green: 'verte' };
      var gli = function (e) { var t = GT[e[0]] || e[0]; return '<li><b>' + t.charAt(0).toUpperCase() + t.slice(1) + '</b>, alerte ' + (GN[e[1]] || E(e[1]).toLowerCase()) + ', ' + (e[2] ? e[2].split('-').reverse().join('/') : '') + (e[4] ? ' – ' + E(e[4]) : '') + (/^https?:/.test(e[5]) ? ' (<a href="' + E(e[5]) + '" target="_blank" rel="noopener">rapport</a>)' : '') + '</li>'; };
      var hg = GD.en_cours.length ? '<p class="lead">Alertes en cours ou de ces 10 derniers jours (' + E(d.pays) + ') :</p><ul>' + GD.en_cours.map(gli).join('') + '</ul>' : '<p class="lead">Aucune alerte en cours pour le pays (' + E(d.pays) + ').</p>';
      if (GD.recentes.length) hg += '<p>Alertes orange et rouges des 12 derniers mois :</p><ul>' + GD.recentes.map(gli).join('') + '</ul>';
      if (GD.graves) hg += '<p>Depuis 2000 : ' + nb(GD.graves) + ' alerte' + (GD.graves > 1 ? 's' : '') + ' orange ou rouge (' + Object.keys(GD.par_type).sort(function (a, b) { return GD.par_type[b] - GD.par_type[a]; }).map(function (t) { var n = GD.par_type[t]; return n + ' ' + (n > 1 ? ({ EQ: 'séismes', TC: 'cyclones tropicaux', FL: 'inondations', VO: 'éruptions volcaniques', DR: 'sécheresses', WF: 'feux de forêt' }[t] || t) : (GT[t] || t)); }).join(', ') + ').</p>';
      h += sec('catastrophes', 'Catastrophes naturelles', hg + '<p class="note">Source : GDACS (système mondial d’alerte et de coordination en cas de catastrophe, Commission européenne et Nations unies), CC BY 4.0. Alertes calculées automatiquement : suivez toujours les consignes des autorités locales. Demandez par exemple « catastrophes naturelles » dans la boîte à questions.</p>');
    }
    // Température de la mer (NOAA OISST v2.1, libre), 08/12/2026 : même rendu que mer_html() de build.py
    if (d.mer && d.mer.jours && d.mer.jours.length) {
      var ME = d.mer, dg = function (t) { return String(t).replace('.', ',') + ' °C'; }, dm = function (s) { return s.slice(8, 10) + '/' + s.slice(5, 7); }, dn = ME.jours[ME.jours.length - 1];
      h += sec('mer', 'Température de la mer', '<p class="lead">La mer est à <b>' + dg(dn[1]) + '</b> au large (relevé du ' + dm(dn[0]) + '/' + dn[0].slice(0, 4) + ')' + (ME.il_y_a_un_an ? ', contre ' + dg(ME.il_y_a_un_an[1]) + ' il y a un an' : '') + '.</p>'
        + (ME.jours.length >= 2 ? '<p>Derniers jours : ' + ME.jours.slice().reverse().map(function (x) { return dm(x[0]) + ' : ' + dg(x[1]); }).join(' ; ') + '.</p>' : '')
        + '<p class="note">Température de surface de la mer, case de 0,25° la plus proche (moins de 30 km) : NOAA OISST v2.1 (serveur ERDDAP de NOAA CoastWatch, réutilisation libre), gardée chaque jour dans les archives du guide. Près du rivage, l’eau peut être plus chaude ou plus froide. Demandez par exemple « température de la mer » dans la boîte à questions.</p>');
    }
    // Popularité (lectures de l'article Wikipédia, Wikimedia CC0), 08/12/2026 : même rendu que popularite_html() de build.py
    if (d.popularite) {
      var PO = d.popularite, hp = '<p class="lead">L’article Wikipédia sur ' + E(d.nom) + ' a été lu <b>' + nb(PO.douze) + ' fois</b> ces 12 derniers mois'
        + (PO.evol != null ? ' (' + (PO.evol >= 0 ? '+' : '−') + Math.abs(PO.evol) + ' % sur un an)' : '')
        + (PO.rang && PO.rang[1] > 1 ? ', ' + PO.rang[0] + '<sup>e</sup> ville la plus consultée du pays sur ' + nb(PO.rang[1]) + ' suivies' : '') + '.'
        + (PO.pic && PO.pic.length ? ' Mois de plus forte curiosité : ' + PO.pic.map(function (i) { return MOIS[i]; }).join(', ') + '.' : '') + '</p>';
      if (PO.annuel && PO.annuel.length) hp += '<div class="table-scroll"><table><thead><tr><th>Année</th><th>Lectures</th></tr></thead><tbody>' + PO.annuel.slice().reverse().map(function (x) { return '<tr><td>' + x[0] + '</td><td>' + nb(x[1]) + '</td></tr>'; }).join('') + '</tbody></table></div>';
      h += sec('popularite', 'Popularité', hp + '<p class="note">Lectures humaines de l’article Wikipédia en ' + (PO.wiki === 'fr' ? 'français' : 'anglais') + ' « ' + E(PO.titre || '') + ' », mois par mois depuis juillet 2015 (statistiques Wikimedia, CC0), gardées dans les archives du guide. Demandez par exemple « popularité de ' + E(d.nom) + ' » dans la boîte à questions.</p>');
    }
    // Prix des carburants (villes françaises, flux officiel, Licence Ouverte 2.0), 08/12/2026 : même rendu que carburants_html() de build.py
    if (d.carburants) {
      var CB = d.carburants, CBN = { Gazole: 'Gazole', E10: 'SP95-E10', SP98: 'SP98', SP95: 'SP95', E85: 'E85 (superéthanol)', GPLc: 'GPL' }, eur = function (p) { return p == null ? '–' : p.toFixed(3).replace('.', ',') + ' €'; }, dj = function (s) { return s.slice(8, 10) + '/' + s.slice(5, 7); };
      var hc = '<p class="lead">' + nb(CB.n) + ' station' + (CB.n > 1 ? 's' : '') + ' à moins de 5 km du centre, relevé du ' + dj(CB.maj) + '/' + CB.maj.slice(0, 4) + '.</p><div class="table-scroll"><table><thead><tr><th>Carburant</th><th>Prix médian le litre</th><th>Le moins cher</th></tr></thead><tbody>'
        + Object.keys(CB.prix).map(function (k) { return '<tr><td>' + (CBN[k] || E(k)) + '</td><td><b>' + eur(CB.prix[k][0]) + '</b></td><td>' + eur(CB.prix[k][1]) + '</td></tr>'; }).join('') + '</tbody></table></div>';
      if (CB.moins_cheres && CB.moins_cheres.length) hc += '<p>Les stations les moins chères :</p><ul>' + CB.moins_cheres.map(function (m) { return '<li>' + (CBN[m[0]] || E(m[0])) + ' à <b>' + eur(m[1]) + '</b> : ' + E(m[2]) + ', ' + E(m[3]) + ' (' + String(m[4]).replace('.', ',') + ' km)</li>'; }).join('') + '</ul>';
      if (CB.hist && CB.hist.length >= 2) hc += '<p>Évolution du prix médian (archives du guide) : ' + CB.hist.slice(-6).map(function (j) { return dj(j[0]) + ' : gazole ' + eur(j[1]) + (j[2] != null ? ', E10 ' + eur(j[2]) : ''); }).join(' ; ') + '.</p>';
      h += sec('carburants', 'Prix des carburants', hc + '<p class="note">Source : prix des carburants en France, flux instantané du ministère de l’Économie (prix-carburants.gouv.fr, Licence Ouverte 2.0). Les prix changent plusieurs fois par jour : vérifiez à la pompe. Demandez par exemple « prix du gazole » dans la boîte à questions.</p>');
    }
    if (d.climat) {
      var tmax = Math.max.apply(null, d.climat.map(function (m) { return m.tmax || 0; })), bas = Math.min(0, Math.min.apply(null, d.climat.map(function (m) { return m.tmin || 0; })));
      var best = d.meilleurs_mois || [];
      h += sec('quand-partir', 'Quand partir', '<p class="lead">' + (best.length ? 'Les mois les plus agréables : ' + best.join(', ') + '.' : (d.mois_possibles || []).length ? 'Pas de mois vraiment sec : les plus agréables, avec des averses possibles, sont ' + d.mois_possibles.join(', ') + '.' : 'Aucun mois n’est à la fois tempéré et sec : choisissez selon la chaleur et la pluie que vous tolérez.') + '</p>'
        + '<div class="climat" aria-hidden="true">' + d.climat.map(function (m, i) { return '<div class="m ' + (best.indexOf(MOIS[i]) > -1 ? 'ideal' : '') + '"><span class="v">' + Math.round(m.tmax) + '°</span><span class="b" style="height:' + Math.max(4, Math.round((m.tmax - bas) / ((tmax - bas) || 1) * 100)) + '%"></span><span class="p" style="height:' + Math.min(100, Math.round(m.pluie_mm / 3)) + '%"></span><span class="l">' + MC[i] + '</span></div>'; }).join('') + '</div>'
        + '<details class="more"><summary>Voir le tableau mois par mois</summary><div class="table-scroll"><table><thead><tr><th>Mois</th><th>Max.</th><th>Min.</th><th>Pluie</th><th>Jours de pluie</th></tr></thead><tbody>'
        + d.climat.map(function (m, i) { return '<tr><td>' + MOIS[i] + '</td><td>' + Math.round(m.tmax) + '°</td><td>' + Math.round(m.tmin) + '°</td><td>' + m.pluie_mm + ' mm</td><td>' + (m.jours_pluie != null ? m.jours_pluie : '–') + '</td></tr>'; }).join('') + '</tbody></table></div></details>');
    }
    // S'y rendre et guide Wikivoyage
    var gd = c.guide || {};
    var AC = [['gares', 'En train'], ['routieres', 'En bus ou en car'], ['ports', 'En bateau']], acc = d.acces || {};
    var accH = AC.filter(function (x) { return acc[x[0]]; }).map(function (x) { return '<h3>' + x[1] + '</h3><div class="table-scroll"><table><tbody>' + acc[x[0]].map(function (g) { return '<tr><td><b>' + E(g.nom) + '</b>' + (g.adresse ? '<br><small>' + E(g.adresse) + '</small>' : '') + '</td><td class="num">' + v(g.km) + ' km du centre</td><td>' + (g.km < 1.5 ? '≈ ' + Math.max(2, Math.round(g.km / 4.5 * 60)) + ' min à pied' : '≈ ' + duree(g.km) + ' en taxi') + '</td></tr>'; }).join('') + '</tbody></table></div>'; }).join('');
    if ((d.aeroports && d.aeroports.length) || gd.aller || accH) {
      h += sec('guide-aller', 'S’y rendre et accès', (d.aeroports ? '<h3>En avion</h3><div class="table-scroll"><table><thead><tr><th>Aéroport</th><th>Code</th><th>Distance</th><th>Trajet estimé</th></tr></thead><tbody>'
        + d.aeroports.map(function (x) { return '<tr><td>' + E(x.nom) + (x.international ? ' · international' : '') + '</td><td class="num">' + E(x.code) + '</td><td class="num">' + nb(x.km) + ' km</td><td>≈ ' + duree(x.km) + ' de route</td></tr>'; }).join('') + '</tbody></table></div>' : '')
        + accH + (gd.aller ? prose(gd.aller, 3) : ''));
    }
    GUIDE.forEach(function (g) { if (gd[g[0]]) h += sec('guide-' + g[0], g[1].replace('{v}', E(d.nom)), prose(gd[g[0]], 3)); });
    // Lieux
    var tous = L && L.lieux ? L.lieux : [];
    if (tous.length) {
      h += sec('carte-lieux', 'Les lieux sur la carte', '<div class="carte-zone" data-lat="' + d.lat + '" data-lon="' + d.lon + '" data-rayon="3"><button type="button" class="tout-voir carte-ouvrir">Ouvrir la carte interactive (zoom, tous les lieux, détails)</button></div>');
      RUB.forEach(function (rb) {
        var items = tous.filter(function (f) { return f.rubrique === rb[0]; }).sort(function (x, y) { return ((y.wikidata || y.patrimoine_mondial) ? 1 : 0) - ((x.wikidata || x.patrimoine_mondial) ? 1 : 0); });
        if (!items.length) return;
        var total = d['nb_' + rb[0]] || items.length;
        h += sec(rb[0], rb[1], '<p class="lead">' + rb[2] + ' ' + nb(total) + ' adresse' + (total > 1 ? 's' : '') + '.</p><ul class="places">' + items.slice(0, 8).map(lieu).join('') + '</ul>'
          + (items.length > 8 ? '<button type="button" class="tout-voir" data-rub="' + rb[0] + '" data-n="' + items.length + '">Voir les ' + nb(items.length) + ' adresses, avec recherche et filtres</button>' : ''));
      });
    }
    try {
    var ESS = [['plages', 'Plages et baignade'], ['marches', 'Marchés'], ['randonnees', 'Sentiers de randonnée'], ['sport', 'Sport (magasins, salles, piscines, vélos)'], ['quartiers', 'Quartiers']].filter(function (x) { return d[x[0]] && d[x[0]].length; });
    var COM = [['toilettes', 'Toilettes publiques'], ['eau_potable', 'Points d’eau potable']].filter(function (x) { return d[x[0]] && d[x[0]].length; });
    // Bornes de recharge et espaces de coworking (01/12/2026)
    var BC = '';
    if (d.bornes && d.bornes.length) {
      var lb = d.bornes, rap = lb.filter(function (f) { return f.puissance_kw >= 50; }).length, pr = {};
      lb.forEach(function (f) { (f.prises || '').split(',').forEach(function (y) { y = y.trim(); if (y) pr[y] = 1; }); });
      pr = Object.keys(pr).sort();
      BC += '<p class="lead"><b>Bornes de recharge pour voitures électriques</b> (' + nb(d.nb_bornes || lb.length) + ') : la plus proche du centre à ' + String(lb[0].distance_km || 0).replace('.', ',') + ' km' + (lb[0].direction && lb[0].distance_km >= 0.3 ? ' ' + E(lb[0].direction) : '')
        + (pr.length ? ' ; prises : ' + E(pr.join(', ')) : '') + (rap ? ' ; ' + rap + ' rapide' + (rap > 1 ? 's' : '') + ' (50 kW ou plus)' + (lb.length > 1 ? ' parmi les ' + lb.length + ' plus proches' : '') : '') + '. Demandez « borne de recharge près de… » dans la boîte à questions.</p>';
    }
    if (d.coworking && d.coworking.length) {
      var nc = d.nb_coworking || d.coworking.length;
      BC += '<p class="lead"><b>Espaces de coworking</b> (' + nb(nc) + ') : ' + d.coworking.slice(0, 10).map(function (f) { return E(f.nom || '') + (f.wifi === 'oui' ? ' <span class="d">(Wi-Fi)</span>' : ''); }).join(', ') + (nc > 10 ? ' …' : '') + '</p>';
    }
    if (d.consignes && d.consignes.length) {  // consignes à bagages (01/01/2027)
      var lc = d.consignes;
      BC += '<p class="lead"><b>Consignes à bagages</b> (' + nb(d.nb_consignes || lc.length) + ') : la plus proche du centre à ' + String(lc[0].distance_km || 0).replace('.', ',') + ' km' + (lc[0].direction && lc[0].distance_km >= 0.3 ? ' ' + E(lc[0].direction) : '') + (lc[0].nom ? ' (' + E(lc[0].nom) + ')' : '') + '. Demandez « où laisser mes bagages… » dans la boîte à questions.</p>';
    }
    [['distributeurs', 'Distributeurs de billets'], ['bureaux_change', 'Bureaux de change']].forEach(function (x) {  // espèces (01/01/2027, 19 h 15)
      var l = d[x[0]]; if (!l || !l.length) return;
      BC += '<p class="lead"><b>' + x[1] + '</b> (' + nb(d['nb_' + x[0]] || l.length) + ') : le plus proche du centre à ' + String(l[0].distance_km || 0).replace('.', ',') + ' km' + (l[0].direction && l[0].distance_km >= 0.3 ? ' ' + E(l[0].direction) : '') + (l[0].nom || l[0].exploitant ? ' (' + E(l[0].nom || l[0].exploitant) + ')' : '') + '. Demandez « où retirer de l’argent… » dans la boîte à questions.</p>';
    });
    [['laveries', 'Laveries'], ['pressings', 'Pressings'], ['reparation_velo', 'Stations de réparation de vélos en libre-service']].forEach(function (x) {  // lessive en voyage (02/01/2027)
      var l = d[x[0]]; if (!l || !l.length) return;
      BC += '<p class="lead"><b>' + x[1] + '</b> (' + nb(d['nb_' + x[0]] || l.length) + ') : la plus proche du centre à ' + String(l[0].distance_km || 0).replace('.', ',') + ' km' + (l[0].direction && l[0].distance_km >= 0.3 ? ' ' + E(l[0].direction) : '') + (l[0].nom ? ' (' + E(l[0].nom) + ')' : '') + '. Demandez « ' + (x[0] === 'reparation_velo' ? 'où réparer mon vélo' : 'où faire une lessive') + '… » dans la boîte à questions.</p>';
    });
    if (ESS.length || COM.length || BC) h += sec('essentiels', 'Plages, marchés, randonnées, sport, quartiers et commodités', ESS.map(function (x) {
      var n = d['nb_' + x[0]] || d[x[0]].length;
      return '<p class="lead"><b>' + x[1] + '</b> (' + nb(n) + ') : ' + d[x[0]].slice(0, 15).map(function (f) { return E(f.nom) + (x[0] === 'sport' && f.type ? ' <span class="d">(' + E(f.type.toLowerCase()) + ')</span>' : '') + (f.distance_km > 3 && f.direction ? ' <span class="d">(' + String(f.distance_km).replace('.', ',') + ' km ' + E(f.direction) + ')</span>' : ''); }).join(', ') + (n > 15 ? ' …' : '') + '</p>';
    }).join('') + COM.map(function (x) {
      var l = d[x[0]], p = l[0], det = [];
      if (x[0] === 'toilettes') [['payant', 'non', 'gratuite'], ['fauteuil', 'oui', 'accessible en fauteuil'], ['table_a_langer', 'oui', 'avec table à langer']].forEach(function (k) {
        var m = l.filter(function (f) { return f[k[0]] === k[1]; }).length; if (m) det.push(m + ' ' + (m > 1 ? k[2].replace('gratuite', 'gratuites').replace('accessible ', 'accessibles ') : k[2]));
      });
      return '<p class="lead"><b>' + x[1] + '</b> (' + nb(d['nb_' + x[0]] || l.length) + ') : ' + (x[0] === 'toilettes' ? 'la plus proche' : 'le plus proche') + ' du centre à ' + String(p.distance_km || 0).replace('.', ',') + ' km' + (p.direction && p.distance_km >= 0.3 ? ' ' + E(p.direction) : '')
        + (det.length ? ' ; parmi les ' + l.length + ' plus proches : ' + det.join(', ') : '') + '. Demandez « ' + (x[0] === 'toilettes' ? 'toilettes' : 'point d’eau potable') + ' près de… » dans la boîte à questions.</p>';
    }).join('') + BC + '<p class="note">Source : OpenStreetMap (contributeurs, ODbL).</p>');
    } catch (e3) {}
    if (!tous.length) {
      h += sec('lieux', 'Lieux, adresses et visites', '<p class="empty">Les robots n’ont pas encore exploré ' + E(d.nom) + ' : monuments, restaurants, hôtels et boutiques apparaîtront ici après leur passage.</p>');
    }
    // Conseils officiels aux voyageurs
    if (d.conseils) {
      var CN = ['#2F7D6D', '#C99A00', '#D9822B', '#B5485D'];
      h += sec('conseils', 'Conseils officiels aux voyageurs', '<p class="alerte" style="--a:' + (CN[d.conseils.niveau] || '#56707A') + '"><b>' + E(d.pays) + ' : ' + E(d.conseils.texte) + '.</b></p>'
        + (d.conseils.zones.length ? '<p class="lead">Zones à éviter ou à risque dans le pays :</p><ul class="unesco">' + d.conseils.zones.map(function (z) { return '<li>' + E(z) + '</li>'; }).join('') + '</ul>' : '')
        + '<p><a class="tout-voir" style="display:inline-block;text-decoration:none" href="' + root + 'pays/' + d.cc.toLowerCase() + '/conseils/">Sécurité, santé et vaccins, lois et coutumes, transports, catastrophes naturelles : tous les conseils</a></p>'
        + '<p class="note">Source : gouvernement du Canada (données ouvertes). Pour les voyageurs français, la <a href="https://www.diplomatie.gouv.fr/fr/conseils-aux-voyageurs/conseils-par-pays-destination/' + E(d.conseils.fd) + '/" rel="noopener" target="_blank">fiche du ministère des Affaires étrangères</a> fait foi.</p>');
    }
    // 15/12/2026 (Explorateur : blocs vides à Belém et Geelong) : les lignes vides sont retirées avant de décider d'afficher
    var plein_ = function (l) { return (l || []).filter(function (x) { return x && String(x).replace(/[\s.,;:·–-]+/g, '').length > 1; }); };
    d.conseils_ville = plein_(d.conseils_ville); d.jumelages = plein_(d.jumelages);
    if (d.conseils_ville && d.conseils_ville.length) h += sec('conseils-ville', 'Ce que disent les conseils officiels de ' + E(d.nom), '<ul>' + d.conseils_ville.map(function (x) { return '<li>' + E(x) + '</li>'; }).join('') + '</ul><p class="note">Extraits des conseils aux voyageurs officiels qui citent la ville.</p>');
    if (d.arnaques && d.arnaques.length) h += sec('arnaques', 'Arnaques signalées dans le pays', '<ul>' + d.arnaques.map(function (x) { return '<li>' + E(x) + '</li>'; }).join('') + '</ul><p><a href="' + root + 'pays/' + d.cc.toLowerCase() + '/conseils/#arnaques">Toutes les arnaques signalées</a></p>');
    var avisCorps = 'Lieu : ' + d.nom + '\nIdentifiant : ville\nVille : ' + d.slug + '\n\nNote (de 1 à 5) : \n\nVotre avis :\n\n\nDate de la visite (mois et année) : \n';
    h += sec('avis-lecteurs', 'Avis des lecteurs', (d.avis_ville && d.avis_ville.length ? d.avis_ville.map(function (a) { return '<p class="avis-l"><b>' + a.note + '/5</b> · « ' + E(a.texte) + ' » <small>' + E(a.date || '') + '</small></p>'; }).join('') : '<p class="lead">Pas encore d’avis sur ' + E(d.nom) + '. Vous y êtes allé ? Partagez votre expérience.</p>')
      + '<p><a class="tout-voir" style="display:inline-block;text-decoration:none" target="_blank" rel="noopener" href="https://github.com/' + depot() + '/issues/new?title=' + encodeURIComponent('Avis – ' + d.nom + ' – ' + d.nom) + '&body=' + encodeURIComponent(avisCorps) + '">Donner mon avis sur ' + E(d.nom) + '</a></p><p class="note">Avis publiés après relecture (compte GitHub gratuit nécessaire).</p>');
    if (d.phrases) h += sec('langue', 'Quelques mots utiles en ' + E(d.phrases.langue), '<div class="table-scroll"><table><tbody>' + d.phrases.lignes.map(function (x) { var i = x.indexOf(':'); return i > 0 ? '<tr><td>' + E(x.slice(0, i).trim()) + '</td><td><b>' + E(x.slice(i + 1).trim()) + '</b></td></tr>' : '<tr><td colspan="2">' + E(x) + '</td></tr>'; }).join('') + '</tbody></table></div><p class="note">D’après le <a href="' + E(d.phrases.url) + '" rel="noopener" target="_blank">' + E(d.phrases.titre) + '</a> de Wikivoyage (licence CC BY-SA).</p>');
    if (d.transports && d.transports.lignes) {
      var NM = [['metro', 'métro'], ['tram', 'tram'], ['bus', 'bus'], ['train', 'train'], ['ferry', 'ferry']];
      h += sec('transports-communs', 'Transports en commun', '<p class="lead">' + NM.filter(function (x) { return d.transports.lignes[x[0]]; }).map(function (x) { var k = d.transports.lignes[x[0]]; return '<b>' + nb(k) + '</b> ligne' + (k > 1 ? 's' : '') + ' de ' + x[1]; }).join(', ') + '.</p>'
        + (d.transports.reseaux && d.transports.reseaux.length ? '<p>Réseaux et exploitants : ' + E(d.transports.reseaux.join(', ')) + '.</p>' : '')
        + '<p class="note">D’après OpenStreetMap. Pour comparer avion, train, bus et voiture : <a href="' + root + 'trajets/#de=' + d.slug + '">comparateur de trajets</a>.</p>');
    }
    if (d.trains_nuit && d.trains_nuit.length) h += sec('trains-nuit', 'Trains de nuit', '<p class="lead">' + d.trains_nuit.length + ' ligne' + (d.trains_nuit.length > 1 ? 's' : '') + ' de train de nuit passe' + (d.trains_nuit.length > 1 ? 'nt' : '') + ' par ' + E(d.nom) + ' :</p><ul>'
      + d.trains_nuit.map(function (x) { return '<li><b>' + E(x.from || '?') + ' → ' + E(x.to || '?') + '</b>' + (x.name ? ' · ' + E(x.name) : '') + (x.operator ? ' (' + E(x.operator) + ')' : '') + '</li>'; }).join('')
      + '</ul><p class="note">D’après OpenStreetMap (ODbL). Jours de circulation et réservation : site de l’exploitant.</p>');  // 01/01/2027
    // Santé et urgences
    if ((d.urgences && d.urgences.length) || (d.sante && d.sante.length) || (d.representations && d.representations.length)) {
      var TR = { embassy: 'Ambassade', consulate: 'Consulat', consulate_general: 'Consulat général', honorary_consul: 'Consul honoraire' };
      var NR = { FR: 'France', BE: 'Belgique', CH: 'Suisse', CA: 'Canada' };
      var hs = '';
      if (d.urgences && d.urgences.length) hs += '<div class="urgences"><p class="lead"><b>Numéros d’urgence (' + E(d.pays) + ')</b></p><ul>' + d.urgences.map(function (x) { return '<li><a href="tel:' + E(x.numero.replace(/\s/g, '')) + '"><b>' + E(x.numero) + '</b></a>' + (x.services.length ? ' : ' + E(x.services.join(', ')) : '') + '</li>'; }).join('') + '</ul></div>';
      if (d.sante && d.sante.length) {
        var it = tous.filter(function (x) { return x.rubrique === 'sante'; });
        hs += '<h3>Soins autour de ' + E(d.nom) + '</h3><ul class="places">' + d.sante.map(function (x) { return '<li style="--c:var(--sante)"><h3>' + E(x.nom) + '</h3><div class="m">' + E(x.type) + (x.urgences === 'oui' ? ' · service d’urgences' : '') + '</div>' + (x.adresse ? '<div class="i">' + E(x.adresse) + '</div>' : '') + (x.telephone ? '<div class="i"><a href="tel:' + E(x.telephone.replace(/\s/g, '')) + '">' + E(x.telephone) + '</a></div>' : '') + '</li>'; }).join('') + '</ul>'
          + (it.length > 8 ? '<button type="button" class="tout-voir" data-rub="sante" data-n="' + it.length + '">Voir les ' + nb(d.nb_sante || it.length) + ' adresses de santé</button>' : '');
      }
      if (d.representations && d.representations.length) hs += '<h3>Ambassades et consulats</h3><div class="table-scroll"><table><tbody>' + d.representations.map(function (x) { return '<tr><td>' + NR[x.pays] + '</td><td><b>' + E(x.nom || TR[x.type] || 'Représentation') + '</b><br><small>' + E(TR[x.type] || '') + (x.adresse ? ' · ' + E(x.adresse) : '') + '</small></td><td class="num">' + nb(x.km) + ' km</td><td>' + (x.telephone ? '<a href="tel:' + E(x.telephone.replace(/\s/g, '')) + '">' + E(x.telephone) + '</a>' : '') + '</td></tr>'; }).join('') + '</tbody></table></div>';
      hs += '<p class="note">Santé en voyage : voir les Conseils aux voyageurs et le <a href="https://www.pasteur.fr/fr/centre-medical/preparer-son-voyage" rel="noopener" target="_blank">centre médical de l’Institut Pasteur</a>. Assurance et rapatriement : <a href="' + root + 'assurance/">notre guide</a>.</p>';
      h += sec('sante', 'Santé et urgences', hs);
    }
    var gal = tous.filter(function (x) { return x.histoire && x.histoire.f && x.histoire.f.photo; }).sort(function (a, b) { return (b.patrimoine_mondial ? 1 : 0) - (a.patrimoine_mondial ? 1 : 0); }).slice(0, 12);
    if (gal.length) h += sec('galerie', E(d.nom) + ' en images', '<div class="galerie">' + gal.map(function (x) { var p_ = x.histoire.f.photo; return '<figure><img src="' + E(p_.u) + '" alt="' + E(x.nom) + '" loading="lazy" decoding="async"><figcaption><b>' + E(x.nom) + '</b><br><a href="' + E(p_.page) + '" rel="noopener" target="_blank">' + E(AUT(p_.a)) + (p_.l ? ' · ' + E(p_.l) : '') + '</a></figcaption></figure>'; }).join('') + '</div><p class="note">Photos : Wikimedia Commons, sous licences libres.</p>');
    if (d.decouvertes) h += d.decouvertes;
    var au = c.alentours || [], pr = (d.proches || []).filter(function (p) { return p.km >= 15 && p.km <= 150; }).slice(0, 4);
    if (au.length || pr.length) {
      h += sec('alentours', 'Aux alentours', '<ul class="excursions">' + au.slice(0, 12).map(function (f) { return '<li><b>' + E(f.nom) + (f.patrimoine_mondial ? '<span class="unesco-tag">Patrimoine mondial</span>' : '') + '</b><span class="d">' + E(f.type) + ' · ' + v(f.km) + ' km ' + E(f.direction) + ' · ≈ ' + duree(f.km) + ' de route</span></li>'; }).join('')
        + pr.map(function (p) { return '<li><b><a href="' + root + 'villes/' + p.slug + '/">' + E(p.nom) + '</a></b><span class="d">Ville voisine · ' + nb(p.km) + ' km · ≈ ' + duree(p.km) + ' de route</span></li>'; }).join('') + '</ul>');
    }
    if (d.cout) h += sec('budget', 'Budget', '<p class="lead">' + (d.cout.indice === 1 && /^France$/.test(d.pays) ? 'Prix moyens en France.' : 'Pays : ' + E(d.pays) + '. Les prix y sont en moyenne à <b>' + Math.round(d.cout.indice * 100) + ' %</b> de ceux de la France.') + '</p><div class="table-scroll"><table><tbody>'
      + Object.keys(d.cout.prix).map(function (k) { return '<tr><td>' + E(k.charAt(0).toUpperCase() + k.slice(1)) + '</td><td class="num">≈ ' + v(d.cout.prix[k]) + ' €</td></tr>'; }).join('') + '</tbody></table></div>' + (d.cout.hist && d.cout.hist.length > 1 && d.pays !== 'France' ? '<p>Au fil des années (niveau des prix du pays comparé à celui de la France la même année, Banque mondiale) : ' + d.cout.hist.map(function (x) { return E(x[0]) + ' : ' + Math.round(x[1] * 100) + ' %'; }).join(' ; ') + '.</p>' : '') + '<p class="note">Estimation à partir du niveau des prix national (Banque mondiale, ' + E(d.cout.annee) + ').</p>');
    // Le change dans le temps (archives BCE, 05/12/2026) : même rendu que change_html() de build.py
    if (d.change_hist && d.devise) {
      var CHL = [['dernier', 'Dernier taux connu'], ['mois_1', 'Il y a un mois'], ['an_1', 'Il y a un an'], ['ans_5', 'Il y a 5 ans'], ['ans_10', 'Il y a 10 ans'], ['haut_12m', 'Plus haut sur 12 mois'], ['bas_12m', 'Plus bas sur 12 mois'], ['premier', 'Premier taux archivé']];
      var ftx = function (t) { return new Intl.NumberFormat('fr-FR', { minimumFractionDigits: t < 10 ? 4 : 2, maximumFractionDigits: t < 10 ? 4 : 2 }).format(t); };
      var dfr = function (j) { return +j.slice(8, 10) + ' ' + MOIS[+j.slice(5, 7) - 1] + ' ' + j.slice(0, 4); };
      h += sec('change-histoire', 'Le change dans le temps', '<p class="lead">Valeur de l’euro en ' + E(d.monnaie || d.devise) + ' (' + E(d.devise) + ') selon les taux de référence de la Banque centrale européenne.</p><div class="table-scroll"><table><tbody>'
        + CHL.filter(function (x) { return d.change_hist[x[0]]; }).map(function (x) { var r = d.change_hist[x[0]]; return '<tr><td>' + x[1] + '</td><td class="num">1 € = ' + ftx(r[1]) + ' ' + E(d.devise) + '</td><td>' + dfr(r[0]) + '</td></tr>'; }).join('')
        + '</tbody></table></div><p class="note">Archives du guide : chaque taux publié par la BCE depuis le 4 janvier 1999 est gardé. Demandez par exemple « combien valait l’euro le 15 août 2015 ? » dans la boîte à questions.</p>');
    }
    // D'où viennent les visiteurs (Eurostat, 05/12/2026) : même rendu que visiteurs_html() de build.py
    if (d.visiteurs) {
      var vr = d.visiteurs.region, vp = d.visiteurs.pays, vh = '';
      if (vr) vh += '<p class="lead">Dans ' + (vr.nom ? 'la région ' + E(vr.nom) : 'sa région (code européen ' + E(vr.code) + ')') + ', où se trouve ' + E(d.nom) + ', <b>' + v(vr.etrangers_pct) + ' %</b> des nuitées en hébergement touristique (hôtels, campings, locations) sont le fait de visiteurs venus de l’étranger (' + E(vr.annee) + ').</p>';
      var vOC = vp && vp.source === 'OCDE', vTy = vp && vp.type === 'touristes' ? 'touristes' : 'visiteurs';
      if (vp && !vp.origines.length && vp.arrivees && vp.arrivees.length) {  // hors Europe, total non publié (OCDE, 08/12/2026)
        var amx = Math.max.apply(null, vp.arrivees.map(function (o) { return o[2]; })) || 1;
        vh += '<p class="lead">Pour l’ensemble du pays (' + E(d.pays) + '), d’où viennent les voyageurs (arrivées de ' + vTy + ' selon le pays de résidence, principaux pays, ' + E(vp.annee) + ') :</p><div class="table-scroll"><table class="tab-visiteurs"><tbody>'
          + vp.arrivees.map(function (o) { return '<tr><td>' + E(o[1]) + '</td><td class="num">' + nb(o[2]) + '</td><td style="width:45%"><span style="display:block;height:.6rem;border-radius:3px;background:var(--sea);width:' + Math.max(2, Math.round(o[2] / amx * 100)) + '%"></span></td></tr>'; }).join('') + '</tbody></table></div>';
      }
      if (vp && vp.origines.length) {
        var vmx = Math.max.apply(null, vp.origines.map(function (o) { return o[2]; })) || 1;
        vh += '<p class="lead">Pour l’ensemble du pays (' + E(d.pays) + '), d’où viennent les voyageurs (' + (vOC ? 'part des arrivées de ' + vTy : 'part des nuitées') + ' selon le pays de résidence, ' + E(vp.annee) + ') :</p><div class="table-scroll"><table class="tab-visiteurs"><tbody>'
          + vp.origines.map(function (o) { return '<tr><td>' + E(o[1]) + (o[0] === d.cc ? ' <small>(habitants du pays)</small>' : '') + '</td><td class="num">' + v(o[2]) + ' %</td><td style="width:45%"><span style="display:block;height:.6rem;border-radius:3px;background:var(--sea);width:' + Math.max(2, Math.round(o[2] / vmx * 100)) + '%"></span></td></tr>'; }).join('') + '</tbody></table></div>';
      }
      h += sec('visiteurs', 'D’où viennent les visiteurs', vh + '<p class="note">' + (vOC ? 'OCDE, statistiques du tourisme international (CC BY 4.0)' : 'Eurostat (statistiques du tourisme, réutilisation libre)') + '. Aucun chiffre officiel n’existe à l’échelle de chaque ville : ces parts valent pour la région ou le pays, comme indiqué. Demandez « d’où viennent les touristes ? » dans la boîte à questions.</p>');
    }
    if (d.formalites) h += sec('formalites', 'Formalités et sécurité', '<div class="table-scroll"><table><tbody>' + Object.keys(d.formalites).map(function (k) { return '<tr><td>' + E(k) + '</td><td>' + E(d.formalites[k]) + '</td></tr>'; }).join('') + '</tbody></table></div>'
      + (d.securite ? '<p class="alerte" style="--a:#2F7D6D"><b>Niveau de sécurité : ' + d.securite.niveau + ' sur 4, ' + E(d.securite.libelle.toLowerCase()) + '.</b></p>' : '')
      + (d.securite_hist && d.securite_hist.length ? '<details class="more"><summary>Archives des niveaux de sécurité</summary><ul>' + d.securite_hist.map(function (x) { return '<li>' + E(+x[0].slice(8, 10) + ' ' + MOIS[+x[0].slice(5, 7) - 1] + ' ' + x[0].slice(0, 4)) + ' · ' + E(x[1]) + ' : ' + E(x[2]) + '</li>'; }).join('') + '</ul><p class="note">Chaque changement de niveau des conseils officiels des États-Unis (Département d’État) et du Canada (voyage.gc.ca) est gardé avec sa date depuis le 5 décembre 2026.</p></details>' : '')
      + '<details class="more arch-passe"><summary>Voir à une date passée (sécurité, change, prévisions, aéroports, transports, photos, textes du guide, incontournables…)</summary><p class="note">Chargement des archives…</p></details>'
      + (d.formalites_hist && d.formalites_hist.length ? '<details class="more"><summary>Archives des formalités</summary><ul>' + d.formalites_hist.map(function (x) { return '<li>' + E(+x[0].slice(8, 10) + ' ' + MOIS[+x[0].slice(5, 7) - 1] + ' ' + x[0].slice(0, 4)) + ' · ' + E(x[1]) + ' : ' + E(x[2]) + '</li>'; }).join('') + '</ul><p class="note">Exigences d’entrée relevées chaque jour (Passport Index Data, licence MIT) et gardées depuis le 8 décembre 2026 : la première date est le relevé initial, chaque ligne suivante un changement de visa ou de durée de séjour.</p></details>' : '')
      + '<p class="note">Vérifiez toujours avant de partir sur les <a href="https://www.diplomatie.gouv.fr/fr/conseils-aux-voyageurs/conseils-par-pays-destination/" rel="noopener" target="_blank">Conseils aux voyageurs</a>.</p>');
    if ((d.unesco && d.unesco.length) || txt.patrimoine) h += sec('patrimoine', 'Patrimoine', (d.unesco && d.unesco.length ? '<p class="lead">Patrimoine mondial de l’UNESCO :</p><ul class="unesco">' + (d.unesco_details || d.unesco.map(function (n) { return { nom: n }; })).map(function (u) { var det = [u.annee ? 'inscrit en ' + u.annee : '', u.criteres && u.criteres.length ? 'critères ' + u.criteres.map(function (c) { return '(' + c + ')'; }).join(', ') : ''].filter(Boolean).join(' ; '); return '<li>' + (u.lien ? '<a href="' + E(u.lien) + '" rel="noopener" target="_blank">' + E(u.nom) + '</a>' : E(u.nom)) + (det ? ' <span class="d">(' + E(det) + ')</span>' : '') + '</li>'; }).join('') + '</ul>' : '') + (txt.patrimoine ? prose(txt.patrimoine) : ''));
    if (d.sepultures && d.sepultures.length) h += sec('sepultures', 'Cimetières et lieux de mémoire', d.sepultures.slice(0, 6).map(function (l) {  // 02/01/2027 : robot_sepultures.py (Wikidata CC0)
      var ps = l.personnes || [], n = l.nb || ps.length;
      return '<p class="lead"><b><a href="https://www.wikidata.org/wiki/' + E(l.q) + '" rel="noopener" target="_blank">' + E(l.nom.charAt(0).toUpperCase() + l.nom.slice(1)) + '</a></b> : ' + n + ' personnalité' + (n > 1 ? 's connues y reposent' : ' connue y repose') + ', dont '
        + ps.slice(0, 8).map(function (x) { return '<a href="https://fr.wikipedia.org/wiki/Special:GoToLinkedPage/frwiki/' + E(x.q) + '" rel="noopener" target="_blank">' + E(x.nom) + '</a>' + (x.n != null || x.d != null ? ' <small>(' + (x.n != null ? x.n : '?') + '-' + (x.d != null ? x.d : '?') + ')</small>' : ''); }).join(', ') + '.</p>';
    }).join('') + '<p class="note">Source : Wikidata (CC0), propriété « lieu de sépulture » des personnalités présentes dans au moins 15 Wikipédia. Demandez « qui est enterré au… » ou « où est enterré… » dans la boîte à questions.</p>');
    if (d.tournages && d.tournages.length) h += sec('tournages', 'Lieux de tournage', d.tournages.slice(0, 8).map(function (l) {  // 02/01/2027 : robot_tournages.py (Wikidata CC0)
      var os = l.oeuvres || [], n = l.nb || os.length;
      return '<p class="lead">' + (l.ville ? 'Tournés dans la ville : ' + n + (n > 1 ? ' films ou séries connus, dont ' : ' film ou série connu : ') : '<b><a href="https://www.wikidata.org/wiki/' + E(l.q) + '" rel="noopener" target="_blank">' + E(l.nom.charAt(0).toUpperCase() + l.nom.slice(1)) + '</a></b> : ')
        + os.slice(0, 10).map(function (x) { return '<a href="https://fr.wikipedia.org/wiki/Special:GoToLinkedPage/frwiki/' + E(x.q) + '" rel="noopener" target="_blank">' + E(x.nom) + '</a>' + (x.a ? ' <small>(' + x.a + ')</small>' : ''); }).join(', ') + '.</p>';
    }).join('') + '<p class="note">Source : Wikidata (CC0), propriété « lieu de tournage » des films et séries présents dans au moins 15 Wikipédia. Demandez « films tournés à… » ou « où a été tourné… » dans la boîte à questions.</p>');
    if (txt.gastronomie) h += sec('gastronomie', 'Gastronomie', prose(txt.gastronomie));
    [['geographie', 'Géographie'], ['culture', 'Culture'], ['economie', 'Économie'], ['sport', 'Sport'], ['transports', 'Transports']].forEach(function (x) { if (txt[x[0]]) h += sec(x[0], x[1], prose(txt[x[0]])); });
    if (d.jumelages && d.jumelages.length) h += sec('jumelages', 'Villes jumelées', '<p class="lead">' + E(d.nom) + ' est jumelée avec : ' + E(d.jumelages.join(', ')) + '.</p>');
    if (d.feries) h += sec('feries', 'Jours fériés à venir', '<div class="table-scroll"><table><tbody>' + d.feries.map(function (f) { return '<tr><td>' + E(f.date) + '</td><td>' + E(f.nom) + '</td></tr>'; }).join('') + '</tbody></table></div>');
    if (d.proches) h += sec('proches', 'Villes proches', '<div class="near">' + d.proches.map(function (p) { return '<a href="' + root + 'villes/' + p.slug + '/">' + E(p.nom) + '<span>' + nb(p.km) + ' km</span></a>'; }).join('') + '</div>');
    if (c.guide_source && c.guide_source.url) h += '<p class="note">Rubriques du guide reprises de l’article <a href="' + E(c.guide_source.url) + '" rel="noopener" target="_blank">' + E(c.guide_source.titre) + '</a> de Wikivoyage (licence CC BY-SA).</p>';
    if (c.wikipedia && c.wikipedia.url) h += '<p class="note">Textes repris de l’article <a href="' + E(c.wikipedia.url) + '" rel="noopener" target="_blank">' + E(c.wikipedia.titre) + '</a> de Wikipédia (licence CC BY-SA 4.0). Lieux : © contributeurs OpenStreetMap.</p>';
    h += '<p class="note" style="margin-top:2rem">Fiche mise à jour le ' + E(d.maj) + '.</p>';
    zone.innerHTML = h;
    try { if (window.DME_initVivant) window.DME_initVivant(zone); } catch (e_) { console.log('DME_initVivant', e_); }
    try { if (window.DME_lierBoutons) window.DME_lierBoutons(zone); } catch (e_) { console.log('DME_lierBoutons', e_); }
    try { if (window.DME_lierCarte) window.DME_lierCarte(zone); } catch (e_) { console.log('DME_lierCarte', e_); }
    zone.dataset.pret = '1';
    try { if (window.DME_onglets) window.DME_onglets(); } catch (e_) { console.log('DME_onglets', e_); }
  }).catch(function (er) {
    var msg = String(er && er.message || er || '');
    var ancien = !('DecompressionStream' in window) || /ancien/.test(msg);
    zone.innerHTML = '<p class="empty">' + (ancien ? 'Cette fiche n’a pas pu être chargée. Votre navigateur est peut-être trop ancien : essayez une version récente de Chrome, Firefox, Safari ou Edge.'
      : 'Cette fiche n’a pas pu être chargée (connexion interrompue ou mise à jour du site en cours). <a href="javascript:location.reload()">Réessayer</a>') + '</p><p class="note">Détail technique : ' + E(msg.slice(0, 160)) + '</p>';
  });
})();
