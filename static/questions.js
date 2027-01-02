/* Dix Mille Escales – boîte à questions.
   Comprend une question en français sur n'importe quelle ville du guide, trouve la ville citée
   (ou celle de la page), charge le fichier donnees.json de sa fiche et répond. Sans IA, sans frais. */
(function () {
  var boites = document.querySelectorAll('.questions');  // 15/12/2026 : plus de sortie anticipée, la recherche universelle ouvre une boîte à la demande
  var root = document.body.getAttribute('data-root') || '';
  var MOIS = ['janvier', 'fevrier', 'mars', 'avril', 'mai', 'juin', 'juillet', 'aout', 'septembre', 'octobre', 'novembre', 'decembre'];
  var MOIS_AFF = ['janvier', 'février', 'mars', 'avril', 'mai', 'juin', 'juillet', 'août', 'septembre', 'octobre', 'novembre', 'décembre'];
  var MOIS_Q = ['janvier', 'février', 'mars', 'avril', 'mai', 'juin', 'juillet', 'août', 'septembre', 'octobre', 'novembre', 'décembre'];
  var VIDES = ('a au aux avec ce ces dans de des du en est et il ils je la le les leur ma me mes mon ne on ou par pas pour qu que quel quelle quelles quels qui sa se ses son sur ta te tes ton tu un une va vos votre y faut il fait faire voir aller temps prix cout visa meteo heure quand partir bien bon belle beau grand grande ville villes pays combien comment pourquoi est-ce ca cela mois jour jours nuit plage ski tour port mer centre rio sale bar mons bonne ete etait sont construit construite ouvert ouverte manger mange restaurant restaurants resto restos specialites specialite incontournables incontournable gouter itineraire hotel eau robinet potable boire dormir langue langues parle parler monnaie proche commerces rayon autour quartier quartiers budget culinaires habitants numero urgence prises electriques visiter deplacer securite sure change hier taux niveau conseils conseil voyageurs archives archive yen yens cher chere chers chiens chien animaux vegetarien vegan vegans vegetariens promener promenade balade lune miel noces amoureux romantique pourboire laisser').split(' ');  // « a été construit » : pas la ville d'Ete (Nigeria), 01/12/2026 ; « l'eau du robinet » : pas Eau Claire (États-Unis) ; langue, rayon, habitants… (Langue au Honduras, Rayón, Vieux-Habitants) : correctif du 15/12 à 6 h perdu dans une fusion, rétabli le même jour (robot Questions-réponses)
  var vide = {}; VIDES.forEach(function (m) { vide[m] = 1; });
  // mots courants qui sont aussi d'autres noms de villes (« Manger » = Munger, Inde) : jamais pris seuls pour une ville
  // (« Où manger ? » sur la fiche de Londres répondait pour Munger, recherche universelle, 15/12/2026)
  ('manger dormir boire sortir visiter voyager loger acheter nager marcher').split(' ').forEach(function (m) { vide[m] = 1; });
  // 01/01/2027 : « dernier jour à Tokyo avant mon vol » comparait Tokyo et Vólos (Grèce, alias « Vol ») : mots du départ jamais pris seuls pour une ville
  ('vol vols avion depart demain soir dernier derniere chambre valise valises bagages escale').split(' ').forEach(function (m) { vide[m] = 1; });
  var index = null, noms = null, paysNoms = null, prim = {}, codeSeul = {}, cache = {};

  function norm(t) { return (t || '').toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g, '').replace(/[’'`\-|?!.,;:()«»"]/g, ' ').replace(/\s+/g, ' ').trim(); }
  function E(t) { return String(t == null ? '' : t).replace(/[&<>"]/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]; }); }
  function nb(n) { return new Intl.NumberFormat('fr-FR').format(n); }
  function virg(x) { return String(x).replace('.', ','); }

  function poids(r) { return r[3] + (r[5] ? 1e10 : 0); }  // homonymes : la ville phare d'abord, puis la plus peuplée
  function chargerIndex(cb) {
    if (index) return cb();
    fetch(root + 'static/index.json').then(function (r) { return r.json(); }).then(function (d) {
      index = d; noms = {}; paysNoms = {}; prim = {}; codeSeul = {};
      d.forEach(function (r) { var k = norm(r[2]); if (k && (!paysNoms[k] || paysNoms[k][3] < r[3])) paysNoms[k] = r; });
      d.forEach(function (r) {
        var kp = norm(r[0]); if (kp && /[^\x00-\x7f]/.test(r[0]) && (!prim[kp] || poids(prim[kp]) < poids(r))) prim[kp] = r;  // nom accentué écrit tel quel (02/01/2027, Maní)
        var cand = [r[0]].concat((r[4] || '').split('|'));
        cand.forEach(function (n) {
          var k = norm(n); if (!k) return;
          var sans = k.replace(/^(le|la|les|l) /, '');
          var code = n !== r[0] && /^[A-Z]{3}$/.test(n);  // code d'aéroport (ILE, ART, MER…) : ne vaut ville qu'écrit en majuscules (02/01/2027)
          [k, sans].forEach(function (x) { if (x.length >= 3 && !x.split(' ').every(function (m) { return vide[m]; }) && (!noms[x] || poids(noms[x]) < poids(r))) { noms[x] = r; if (code) codeSeul[x] = n; else delete codeSeul[x]; } });  // nom fait de petits mots (« a la », alias GeoNames d'Arrah, 05/12/2026) : ignoré
        });
      });
      // 02/01/2027 : lieux connus sous un autre nom que leur ville (« île de Pâques » = Hanga Roa, Chili)
      var EXTRA = { 'ile de paques': 'hanga-roa-cl', 'rapa nui': 'hanga-roa-cl', 'compostelle': 'santiago-de-compostela-es', 'saint jacques de compostelle': 'santiago-de-compostela-es' };  // + Compostelle (02/01/2027, 10 h 35)
      d.forEach(function (r) { Object.keys(EXTRA).forEach(function (k) { if (EXTRA[k] === r[1] && !noms[k]) noms[k] = r; }); });
      cb();
    }).catch(function () { cb('erreur'); });
  }

  // 23/12/2026 (contrôle questions-réponses) : « Quel temps fait-il à Apprompron en mars ? » répondait pour Mars (États-Unis) :
  // un nom de mois seul n'est pris pour une ville qu'en dernier recours (après les autres villes et les pays), jamais devant
  // la ville de la page (trouverVille)
  var parMois = false;
  var COURANTS = { change: 1, taux: 1, prix: 1, temps: 1, semaine: 1, hier: 1, demain: 1, avant: 1, apres: 1, centre: 1, plage: 1, ville: 1, gare: 1, port: 1, pont: 1, marche: 1, eglise: 1, musee: 1, parc: 1,
    ile: 1, iles: 1,  // 02/01/2027 : « île de Pâques » → Killeen (code d'aéroport ILE)
    dire: 1, aller: 1, montrer: 1, emmener: 1, conduire: 1, adresse: 1, chauffeur: 1 };  // 31/12/2026 : « dire au taxi… » → Diré (Mali)
  function trouverVilleIndex(q) {  // parMois = vrai si la ville trouvée n'est qu'un nom de mois
    parMois = false;
    return trouverVilleIndex1(q, false) || trouverVilleIndex1(q, true);
  }
  function trouverVilleIndex1(q, mois) {
    var mots = norm(q).replace(/(^| )il y a \S+ (jours?|semaines?|mois|ans?|annees?)( |$)/, ' ').trim().split(' '), meilleur = null, long = 0;  // « il y a 3 ans » : pas la ville d'Ans (16/12/2026)
    if (mois) { for (var i = 0; i < mots.length; i++) if (MOIS.indexOf(mots[i]) > -1 && noms[mots[i]]) { parMois = true; return noms[mots[i]]; } return null; }
    for (i = 0; i < mots.length; i++) {
      for (var l = Math.min(5, mots.length - i); l >= 1; l--) {
        var g = mots.slice(i, i + l).join(' ');
        if (l === 1 && (vide[g] || g.length < 3 || MOIS.indexOf(g) > -1)) continue;
        // 29/12/2026 : mot courant qui n'est une ville qu'une fois les accents ôtés (« taux de change du yen » → Changé) : ville retenue seulement si écrite telle quelle
        if (l === 1 && codeSeul[g] && !new RegExp('(^|[^A-Za-z])' + codeSeul[g] + '([^A-Za-z]|$)').test(String(q))) continue;
        if (l === 1 && COURANTS[g] && noms[g] && String(q).toLowerCase().indexOf(String(noms[g][0]).toLowerCase()) < 0) continue;
        if (noms[g] && (l > long || (l === long && poids(noms[g]) > poids(meilleur)))) { meilleur = noms[g]; long = l; break; }
      }
    }
    // 02/01/2027 (contrôle questions-réponses, issue 109) : « Quelle monnaie à Maní ? » répondait pour Man (Côte d’Ivoire, dont
    // « Mani » est un autre nom) : une ville au nom accentué écrit tel quel dans la question passe devant un homonyme trouvé par un autre nom
    if (meilleur) { var km = norm(meilleur[0]), gm = null;
      for (i = 0; i < mots.length && !gm; i++) for (l = Math.min(5, mots.length - i); l >= 1; l--) { g = mots.slice(i, i + l).join(' '); if (prim[g] && noms[g] === meilleur && km !== g && ecritTel(q, prim[g][0])) { gm = prim[g]; break; } }
      return gm || meilleur; }
    // Pas de ville citée : un pays ? On prend sa plus grande ville du guide.
    for (i = 0; i < mots.length; i++) {
      for (l = Math.min(4, mots.length - i); l >= 1; l--) {
        g = mots.slice(i, i + l).join(' ');
        if (paysNoms[g]) return paysNoms[g];
      }
    }
    return null;
  }

  function ecritTel(q, nom) {  // nom écrit tel quel (accents compris), comme un mot entier
    var t = String(q || '').toLowerCase(), n = String(nom || '').toLowerCase(), i = t.indexOf(n);
    while (i > -1) { var a = t.charAt(i - 1), b = t.charAt(i + n.length); if (!/[a-z\u00c0-\u024f]/.test(a) && !/[a-z\u00c0-\u024f]/.test(b)) return true; i = t.indexOf(n, i + 1); }
    return false;
  }
  function paysCite(q) {  // pays nommé dans la question → sa plus grande ville du guide (archives des conseils, 16/12/2026)
    var mots = norm(q).split(' ');
    for (var i = 0; i < mots.length; i++) for (var l = Math.min(4, mots.length - i); l >= 1; l--) { var g = mots.slice(i, i + l).join(' '); if (paysNoms[g]) return paysNoms[g]; }
    return null;
  }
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
  function charger(slug, cb) {
    if (cache[slug]) return cb(cache[slug]);
    lireJson(root + 'villes/' + slug + '/donnees.json.gz')
      .then(function (d) { cache[slug] = d; cb(d); }).catch(function () { cb(null); });
  }

  function aV(nom, maj) {  // « à Lisbonne », « au Caire », « aux Sables », « à la Havane »
    var r = /^Le /.test(nom) ? 'au ' + nom.slice(3) : /^Les /.test(nom) ? 'aux ' + nom.slice(4) : /^La /.test(nom) ? 'à la ' + nom.slice(3) : /^L[’']/.test(nom) ? 'à l’' + nom.slice(2) : 'à ' + nom;
    r = E(r); return maj ? r.charAt(0).toUpperCase() + r.slice(1) : r;
  }
  function deV(nom) {  // « de Lisbonne », « du Caire », « des Sables », « d’Athènes »
    var r = /^Le /.test(nom) ? 'du ' + nom.slice(3) : /^Les /.test(nom) ? 'des ' + nom.slice(4) : /^La /.test(nom) ? 'de la ' + nom.slice(3) : /^L[’']/.test(nom) ? 'de l’' + nom.slice(2) : /^[AEIOUYÉÈÂÎÔH]/i.test(nom) ? 'd’' + nom : 'de ' + nom;
    return E(r);
  }
  function cpt(n, un, plusieurs) { return nb(n) + ' ' + (n > 1 ? plusieurs : un); }
  function lien(d, ancre, txt) { return ' <a href="' + root + 'villes/' + d.slug + '/' + (ancre ? '#' + ancre : '') + '">' + (txt || 'Voir la fiche ' + deV(d.nom)) + '</a>'; }
  function liste(l, f) { return '<ul>' + l.map(function (x) { return '<li>' + f(x) + '</li>'; }).join('') + '</ul>'; }
  function manque(d, quoi) { return 'Les robots n’ont pas encore collecté ' + quoi + ' pour ' + E(d.nom) + '. Ils passent régulièrement : revenez bientôt.' + lien(d); }

  function soleil(d, mois, q) {
    var quand = Date.now(), dit = 'Aujourd’hui';
    // jour précis : « coucher du soleil à Nice le 14 juillet » (calcul dans le navigateur, 0 octet de données, 14/12/2026)
    var jq = (q || '').match(/\b(1er|[0-9]{1,2}) (janvier|fevrier|mars|avril|mai|juin|juillet|aout|septembre|octobre|novembre|decembre)\b/);
    var jour = jq ? (jq[1] === '1er' ? 1 : +jq[1]) : 15;
    if (jq) mois = MOIS.indexOf(jq[2]);
    if (jour < 1 || jour > 31) jour = 15;
    if (mois > -1) {  // « lever du soleil à Reykjavik en juin » : le 15 du mois cité (à venir)
      var n0 = new Date(), an = n0.getFullYear() + (mois < n0.getMonth() || (mois === n0.getMonth() && jq && jour < n0.getDate()) ? 1 : 0);
      quand = Date.UTC(an, mois, jour, 12); dit = 'Le ' + (jour === 1 ? '1er' : jour) + ' ' + MOIS_AFF[mois];
    }
    var R = Math.PI / 180, jd = quand / 864e5 + 2440587.5, n = Math.round(jd - 2451545 - 0.0009 + d.lon / 360), Js = n + 0.0009 - d.lon / 360;
    var M = (357.5291 + 0.98560028 * Js) % 360, C = 1.9148 * Math.sin(M * R) + 0.02 * Math.sin(2 * M * R) + 0.0003 * Math.sin(3 * M * R);
    var L = (M + C + 282.9372) % 360, Jt = 2451545 + Js + 0.0053 * Math.sin(M * R) - 0.0069 * Math.sin(2 * L * R);
    var sd = Math.sin(L * R) * Math.sin(23.4397 * R), cd = Math.cos(Math.asin(sd));
    var cw = (Math.sin(-0.833 * R) - Math.sin(d.lat * R) * sd) / (Math.cos(d.lat * R) * cd);
    if (cw < -1) return (mois > -1 ? 'En ' + MOIS_AFF[mois] + ', le' : 'Le') + ' soleil ne se couche pas ' + (mois > -1 ? '' : 'en ce moment ') + aV(d.nom) + ' (soleil de minuit).';
    if (cw > 1) return (mois > -1 ? 'En ' + MOIS_AFF[mois] + ', le' : 'Le') + ' soleil ne se lève pas ' + (mois > -1 ? '' : 'en ce moment ') + aV(d.nom) + ' (nuit polaire).';
    var w = Math.acos(cw) / R, f = function (j) { return new Intl.DateTimeFormat('fr-FR', { timeZone: d.fuseau, hour: '2-digit', minute: '2-digit' }).format(new Date((j - 2440587.5) * 864e5)); };
    var duree = w / 180 * 24;
    var texte = dit + ' ' + aV(d.nom) + ', le soleil se lève vers <b>' + f(Jt - w / 360) + '</b> et se couche vers <b>' + f(Jt + w / 360) + '</b> (heure locale), soit environ ' + Math.floor(duree) + ' h ' + String(Math.round(duree % 1 * 60)).padStart(2, '0') + ' de jour.';
    // heure dorée (soleil sous 6° au-dessus de l'horizon) et heure bleue (entre 4° et 6° sous l'horizon), pour les photographes
    var angle = function (h) { var c = (Math.sin(h * R) - Math.sin(d.lat * R) * sd) / (Math.cos(d.lat * R) * cd); return c < -1 || c > 1 ? null : Math.acos(c) / R; };
    var w6 = angle(6), wb = angle(-4), wb2 = angle(-6);
    if (/(heure doree|golden hour|heure bleue|blue hour|lumiere|photograph)/.test(q || '')) {
      texte += w6 != null ? ' <b>Heure dorée</b> : de ' + f(Jt - w / 360) + ' à ' + f(Jt - w6 / 360) + ' le matin, de ' + f(Jt + w6 / 360) + ' à ' + f(Jt + w / 360) + ' le soir.'
        : ' Le soleil reste bas toute la journée : lumière dorée presque continue.';
      if (wb != null && wb2 != null) texte += ' <b>Heure bleue</b> : de ' + f(Jt - wb2 / 360) + ' à ' + f(Jt - wb / 360) + ' le matin, de ' + f(Jt + wb / 360) + ' à ' + f(Jt + wb2 / 360) + ' le soir.';
      texte += ' <span class="note">Calcul astronomique (à quelques minutes près ; relief et météo non pris en compte).</span>';
    }
    return texte;
  }

  // Ciel de nuit (14/12/2026) : phases de la lune, calcul astronomique dans le navigateur (Meeus, chap. 49 ; à quelques minutes près), 0 octet de données
  function phaseLune(k) {  // k entier : nouvelle lune ; k + 0,5 : pleine lune → jour julien (UTC à une minute près)
    var R = Math.PI / 180, T = k / 1236.85, E = 1 - 0.002516 * T;
    var M = (2.5534 + 29.1053567 * k) * R, Mp = (201.5643 + 385.81693528 * k) * R, F = (160.7108 + 390.67050284 * k) * R, Om = (124.7746 - 1.56375588 * k) * R;
    var pl = k % 1 !== 0, s = Math.sin;
    return 2451550.09766 + 29.530588861 * k + 0.00015437 * T * T
      + (pl ? -0.40614 : -0.4072) * s(Mp) + (pl ? 0.17302 : 0.17241) * E * s(M) + (pl ? 0.01614 : 0.01608) * s(2 * Mp) + (pl ? 0.01043 : 0.01039) * s(2 * F)
      + (pl ? 0.00734 : 0.00739) * E * s(Mp - M) - (pl ? 0.00515 : 0.00514) * E * s(Mp + M) + (pl ? 0.00209 : 0.00208) * E * E * s(2 * M)
      - 0.00111 * s(Mp - 2 * F) - 0.00057 * s(Mp + 2 * F) + 0.00056 * E * s(2 * Mp + M) - 0.00042 * s(3 * Mp) - 0.00017 * s(Om) - 0.0008 / 864;  // dernière constante : ΔT ≈ 70 s
  }
  function leverLune(d, an, mois, jour) {  // heures locales de lever et de coucher de la lune ce jour-là (position simplifiée, à quelques minutes près)
    var R = Math.PI / 180, fmt = function (t) { return new Intl.DateTimeFormat('fr-FR', { timeZone: d.fuseau, hour: '2-digit', minute: '2-digit' }).format(new Date(t)); };
    var jourL = function (t) { return +new Intl.DateTimeFormat('en-US', { timeZone: d.fuseau, day: 'numeric' }).format(new Date(t)); };
    var haut = function (t) {
      var j = t / 864e5 + 2440587.5 - 2451545, L = (218.316 + 13.176396 * j) * R, M = (134.963 + 13.064993 * j) * R, F = (93.272 + 13.22935 * j) * R;
      var l = L + 6.289 * R * Math.sin(M), b = 5.128 * R * Math.sin(F), e = 23.4397 * R;
      var ra = Math.atan2(Math.sin(l) * Math.cos(e) - Math.tan(b) * Math.sin(e), Math.cos(l)), dec = Math.asin(Math.sin(b) * Math.cos(e) + Math.cos(b) * Math.sin(e) * Math.sin(l));
      var H = (280.16 + 360.9856235 * j) * R + d.lon * R - ra;
      return Math.asin(Math.sin(d.lat * R) * Math.sin(dec) + Math.cos(d.lat * R) * Math.cos(dec) * Math.cos(H)) / R - 0.133;
    };
    var res = { lever: '', coucher: '', haut: false }, pas = 6e5, t0 = Date.UTC(an, mois, jour) - d.lon / 15 * 36e5 - 4 * 36e5, h0 = haut(t0);
    for (var t = t0 + pas; t <= t0 + 32 * 36e5; t += pas) {
      var h1 = haut(t);
      if ((h0 < 0) !== (h1 < 0)) {
        var tx = t - pas + pas * h0 / (h0 - h1);
        if (jourL(tx) === jour) { if (h1 >= 0 && !res.lever) res.lever = fmt(tx); if (h1 < 0 && !res.coucher) res.coucher = fmt(tx); }
      }
      if (jourL(t) === jour && h1 >= 0) res.haut = true;
      h0 = h1;
    }
    return res;
  }
  function luneQ(q0) {  // question sur la lune ou le ciel de nuit (avant les lieux : un bar « La Pleine Lune » ne doit pas voler la réponse)
    var q = ' ' + norm(q0) + ' ';
    return /( lunes? |pleine lune|nouvelle lune|lunaire|sans lune|nuit noire|ciel noir|voir les etoiles|observer (les etoiles|le ciel)|etoiles? filantes?|perseides?|geminides?|voie lactee)/.test(q) && !/lune de miel/.test(q) && !/(nouvel an lunaire|calendrier lunaire|fete lunaire)/.test(q);  // 01/01/2027 : Nouvel An lunaire → lunaireQ
  }
  function lune(d, mois, q) {
    var jd = function (t) { return t / 864e5 + 2440587.5; }, ms = function (j) { return (j - 2440587.5) * 864e5; };
    var jq = (q || '').match(/\b(1er|[0-9]{1,2}) (janvier|fevrier|mars|avril|mai|juin|juillet|aout|septembre|octobre|novembre|decembre)\b/);
    var jour = jq ? (jq[1] === '1er' ? 1 : +jq[1]) : 0, n0 = new Date();
    if (jq) mois = MOIS.indexOf(jq[2]);
    if (/(perseide|etoiles? filantes?)/.test(q || '') && mois < 0) { mois = 7; jour = 12; }
    if (/geminide/.test(q || '') && mois < 0) { mois = 11; jour = 14; }
    if (jour > 31) jour = 0;
    var an = mois < 0 ? n0.getFullYear() : n0.getFullYear() + (mois < n0.getMonth() || (mois === n0.getMonth() && jour && jour < n0.getDate()) ? 1 : 0);
    var date = function (j, h) { return new Intl.DateTimeFormat('fr-FR', h ? { timeZone: d.fuseau, weekday: 'long', day: 'numeric', month: 'long', hour: '2-digit', minute: '2-digit' } : { timeZone: d.fuseau, weekday: 'long', day: 'numeric', month: 'long' }).format(new Date(ms(j))); };
    var t = mois < 0 ? Date.now() : Date.UTC(an, mois, jour || 1, 22) - d.lon / 15 * 36e5;  // vers 22 h, heure solaire locale
    var k = Math.floor((jd(t) - 2451550.09766) / 29.530588861) - 1;
    while (phaseLune(k + 1) <= jd(t)) k++;
    var nl = phaseLune(k), pl = phaseLune(k + 0.5), nl2 = phaseLune(k + 1), pl2 = phaseLune(k + 1.5), j = jd(t);
    var fr = (j - nl) / (nl2 - nl), ecl = Math.round((1 - Math.cos(2 * Math.PI * fr)) / 2 * 100);
    var nom = j - nl < 1 || nl2 - j < 1 ? 'nouvelle lune (invisible)' : Math.abs(j - pl) < 1 ? 'pleine lune' : fr < 0.23 ? 'premier croissant' : fr < 0.27 ? 'premier quartier' : j < pl ? 'gibbeuse croissante' : fr < 0.73 ? 'gibbeuse décroissante' : fr < 0.77 ? 'dernier quartier' : 'dernier croissant';
    var dit = mois < 0 ? 'En ce moment' : jour ? 'Le ' + (jour === 1 ? '1er' : jour) + ' ' + MOIS_AFF[mois] + ' ' + an + ' au soir' : 'Début ' + MOIS_AFF[mois] + ' ' + an;
    var texte = dit + ' ' + aV(d.nom) + ', la lune est <b>' + nom + '</b>, éclairée à ' + ecl + ' %.';
    if (mois > -1 && !jour) {  // « pleine lune en août » : toutes les phases du mois cité
      var pls = [], nls = [];
      for (var i = -1; i < 3; i++) {
        var a1 = phaseLune(k + i + 0.5), a2 = phaseLune(k + i);
        [[a1, pls], [a2, nls]].forEach(function (x) { var dd = new Date(ms(x[0]) + 0); var mm = +new Intl.DateTimeFormat('en-US', { timeZone: d.fuseau, month: 'numeric' }).format(dd) - 1; if (mm === mois && x[1].indexOf(x[0]) < 0) x[1].push(x[0]); });
      }
      texte = 'En ' + MOIS_AFF[mois] + ' ' + an + ' ' + aV(d.nom) + ' : pleine lune ' + (pls.length ? pls.map(function (x) { return 'le <b>' + date(x, 1) + '</b>'; }).join(' et ') : 'aucune ce mois-là')
        + ' ; nouvelle lune ' + (nls.length ? nls.map(function (x) { return 'le <b>' + date(x, 1) + '</b>'; }).join(' et ') : 'aucune ce mois-là') + ' (heure locale).';
    } else {
      var proPl = pl > j ? pl : pl2;
      texte += ' Prochaine pleine lune : <b>' + date(proPl, 1) + '</b> ; prochaine nouvelle lune : <b>' + date(nl2, 1) + '</b> (heure locale).';
    }
    if (/(sans lune|nuit noire|ciel noir|etoile|perseide|geminide|voie lactee|astro|observer le ciel)/.test(q || '')) {
      var noire = ecl <= 25 ? 'C’est une bonne période : la lune gêne peu l’observation des étoiles.' : ecl >= 75 ? 'La lune, très éclairée, illumine le ciel une grande partie de la nuit : période peu favorable aux étoiles.' : 'La lune éclaire une partie de la nuit.';
      texte += ' ' + noire + ' Nuits les plus noires : autour de la nouvelle lune du <b>' + date(mois > -1 && j - nl < nl2 - j ? nl : nl2) + '</b> (de 3 jours avant à 3 jours après), loin des lumières de la ville.';
      if (/perseide/.test(q || '')) texte += ' Les Perséides culminent vers le 12-13 août.';
      if (/geminide/.test(q || '')) texte += ' Les Géminides culminent vers le 13-14 décembre.';
    }
    if (/( lev(e|er|ent)? | couch(e|er|ent)? |heure de la lune|moonrise|moonset)/.test(' ' + (q || '') + ' ')) {  // « lever de la lune », « à quelle heure se couche la lune »
      var jl = mois < 0 ? new Intl.DateTimeFormat('en-CA', { timeZone: d.fuseau, year: 'numeric', month: '2-digit', day: '2-digit' }).format(new Date()).split('-').map(Number) : [an, mois + 1, jour || 15];
      var lc = leverLune(d, jl[0], jl[1] - 1, jl[2]), qd = mois < 0 ? 'Aujourd’hui' : 'Le ' + (jl[2] === 1 ? '1er' : jl[2]) + ' ' + MOIS_AFF[jl[1] - 1] + ' ' + jl[0];
      texte = qd + ' ' + aV(d.nom) + ', ' + (lc.lever || lc.coucher ? 'la lune ' + [lc.lever ? 'se lève vers <b>' + lc.lever + '</b>' : '', lc.coucher ? 'se couche vers <b>' + lc.coucher + '</b>' : ''].filter(Boolean).join(' et ') + ' (heure locale)' + (!lc.lever ? ' ; elle ne se lève pas ce jour-là' : !lc.coucher ? ' ; elle ne se couche pas ce jour-là' : '') : lc.haut ? 'la lune reste au-dessus de l’horizon toute la journée' : 'la lune reste sous l’horizon toute la journée') + '. ' + texte;
    }
    return texte + ' <span class="note">Calcul astronomique (à quelques minutes près).</span>';
  }

  function heure(d) {
    var now = new Date(), h = new Intl.DateTimeFormat('fr-FR', { timeZone: d.fuseau, weekday: 'long', hour: '2-digit', minute: '2-digit' }).format(now);
    function t(z) { var o = {}; new Intl.DateTimeFormat('en-US', { timeZone: z, hour12: false, year: 'numeric', month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit' }).formatToParts(now).forEach(function (x) { o[x.type] = x.value; }); return Date.UTC(+o.year, +o.month - 1, +o.day, +o.hour % 24, +o.minute); }
    var dec = (t(d.fuseau) - t('Europe/Paris')) / 36e5;
    var txt = dec === 0 ? 'la même heure qu’à Paris' : (Math.abs(dec) + ' h ' + (dec > 0 ? 'de plus' : 'de moins') + ' qu’à Paris').replace('.5 h', ' h 30');
    return aV(d.nom, 1) + ', il est <b>' + h + '</b>, soit ' + txt + '.';
  }

  function jetlag(d) {
    var now = new Date();
    function t(z) { var o = {}; new Intl.DateTimeFormat('en-US', { timeZone: z, hour12: false, year: 'numeric', month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit' }).formatToParts(now).forEach(function (x) { o[x.type] = x.value; }); return Date.UTC(+o.year, +o.month - 1, +o.day, +o.hour % 24, +o.minute); }
    var dec = Math.round((t(d.fuseau) - t('Europe/Paris')) / 36e5);
    if (Math.abs(dec) < 3) return '<p>Depuis la France, l’écart est faible : pas de vrai décalage horaire à prévoir.</p>';
    var est = dec > 0;
    return '<p>Depuis la France, vous partez vers l’<b>' + (est ? 'est' : 'ouest') + '</b> (' + Math.abs(dec) + ' fuseaux) : ' + (est ? 'c’est le sens le plus difficile, il faut avancer son horloge interne' : 'c’est le sens le plus facile, il suffit de se coucher plus tard') + '. On compte souvent environ un jour d’adaptation par heure de décalage.</p><ul>'
      + '<li>Vivez tout de suite à l’heure locale (repas, coucher), en évitant une longue sieste le jour de l’arrivée (20 à 30 minutes au plus).</li>'
      + '<li>' + (est ? 'Cherchez la lumière du jour le <b>matin</b> et évitez les écrans et la lumière forte le soir.' : 'Cherchez la lumière du jour en <b>fin de journée</b> pour retarder le sommeil.') + ' Heures du soleil : « lever du soleil ' + aV(d.nom) + ' ».</li>'
      + '<li>Buvez de l’eau pendant le vol, limitez l’alcool et la caféine après le milieu de journée.</li></ul>'
      + '<p class="note">Conseils généraux, pas un avis médical : en cas de traitement à heure fixe (insuline, pilule…), demandez à votre médecin comment le décaler.</p>';
  }
  function moisCite(q) { for (var i = 0; i < 12; i++) if ((' ' + q + ' ').indexOf(' ' + MOIS[i] + ' ') > -1) return i; return -1; }

  function climatMois(d, i) {
    var m = d.climat[i];
    return 'En ' + MOIS_AFF[i] + ' ' + aV(d.nom) + ' : environ <b>' + Math.round(m.tmax) + ' °C</b> l’après-midi et ' + Math.round(m.tmin) + ' °C la nuit, '
      + m.pluie_mm + ' mm de pluie' + (m.jours_pluie != null ? ' en ' + m.jours_pluie + ' jours' : '') + (m.soleil_h != null ? ', ' + virg(m.soleil_h) + ' h de soleil par jour' : '') + '. '
      + (d.meilleurs_mois && d.meilleurs_mois.indexOf(MOIS_AFF[i]) > -1 ? 'C’est l’un des meilleurs mois pour y aller.' : (d.meilleurs_mois && d.meilleurs_mois.length ? 'Les mois les plus agréables sont : ' + d.meilleurs_mois.join(', ') + '.' : ''));
  }

  var VIDES = ' le la les un une des du de d l a au aux et ou en dans sur pour par avec sans est sont etre faut il elle on y quel quelle quels quelles que qui quoi comment combien pourquoi ou quand ce cet cette ces mon ma mes ton ta tes son sa ses leur leurs je tu nous vous ils elles peut peux pouvoir faire fait se ne pas plus moins tres bien bon bonne avoir ville est-ce ';
  function mots(t, ville) {
    var v = ' ' + norm(ville || '') + ' ';
    return norm(t).replace(/[^a-z0-9 ]/g, ' ').split(/\s+/).filter(function (w) { return w.length >= 3 && VIDES.indexOf(' ' + w + ' ') < 0 && v.indexOf(' ' + w + ' ') < 0; })
      .map(function (w) { return w.length > 4 ? w.replace(/(x|s)$/, '') : w; });
  }
  function carac(c) {
    if (!c) return '';
    var p = [];
    function m(x) { return (x < 100 ? String(Math.round(x * 10) / 10).replace('.', ',') : nb(Math.round(x))) + ' m'; }
    if (c.hauteur) p.push('hauteur ' + m(c.hauteur)); if (c.longueur) p.push('longueur ' + m(c.longueur));
    if (c.superficie && !(c.hauteur && c.superficie >= 1e4)) p.push('superficie ' + (c.superficie >= 1e6 ? String(Math.round(c.superficie / 1e4) / 100).replace('.', ',') + ' km²' : c.superficie >= 1e4 ? nb(Math.round(c.superficie / 1e4)) + ' ha' : nb(Math.round(c.superficie)) + ' m²'));
    function an(x) { return x < 0 ? (-x) + ' av. J.-C.' : String(x); }
    var dt = c.creation || c.debut || c.ouverture;  // « tour Eiffel : construction 1887 · ouverture 1889 » plutôt qu'une « date » ambiguë
    if (dt && c.ouverture && c.ouverture > dt && c.ouverture - dt <= 60) p.push('construction : ' + an(dt) + ' · ouverture : ' + an(c.ouverture));
    else if (dt) p.push('date : ' + an(dt));
    if (c.architecte) p.push((c.architecte.length > 1 ? 'architectes : ' : 'architecte : ') + c.architecte.join(' et ')); if (c.style) p.push('style : ' + c.style.join(', '));
    if (c.frequentation) p.push('fréquentation : ' + nb(c.frequentation) + ' voyageurs par an' + (c.frequentation_annee ? ' (' + c.frequentation_annee + ')' : ''));
    if (c.visiteurs_an) p.push(nb(c.visiteurs_an) + ' visiteurs par an' + (c.visiteurs_annee ? ' (' + c.visiteurs_annee + ')' : ''));
    if (c.capacite) p.push('capacité : ' + nb(c.capacite) + ' places');
    return p.join(' · ');
  }
  /* Lieux célèbres de tout le guide (titres Wikipédia) : répond à « hauteur de la tour Montparnasse » sans ville citée */
  var LIENS = { de: 1, du: 1, des: 1, la: 1, le: 1, les: 1, l: 1, d: 1, et: 1, a: 1, au: 1, aux: 1, en: 1, sur: 1, sous: 1, the: 1, of: 1 };
  var CLES = { ha: 'hauteur', lo: 'longueur', su: 'superficie', la: 'largeur', al: 'altitude', vi: 'visiteurs_an', va: 'visiteurs_annee', cr: 'creation', ou: 'ouverture', ar: 'architecte', fr: 'frequentation', fa: 'frequentation_annee', ca: 'capacite' };
  var celebresCache = {};
  var GENERIQUES = { avenue: 1, rue: 1, boulevard: 1, place: 1, quai: 1, parc: 1, jardin: 1, jardins: 1, square: 1, cours: 1, esplanade: 1 };
  var GENERIQUES = /^(the|restaurants?|resto|cafes?|bars?|hotels?|reserves?|naturelles?|naturels?|nationale?s?|parcs?|jardins?|musees?|museum|eglises?|places?|plages?|marches?|gares?|ports?|ponts?|tours?|vegetariens?|vegans?|chiens?|pas|cher|centre|vieille|ville|old|town|new|grand|grande|petit|petite|bon|bonne|maison|chez)$/;
  function motsLieu(t) { return norm(t).replace(/[^a-z0-9 ]/g, ' ').split(/\s+/).filter(function (m) { return m && !LIENS[m]; }); }
  function chercherCelebre(q, vc) {
    // 15/12/2026 (robot Questions-réponses : Katmandou, Lille) : « quel est l'aéroport / la gare la plus proche de X ? » demande
    // les accès de la ville, pas la fiche « Aéroport de Katmandou » (lieu célèbre rattaché à Madhyapur Thimi)
    if (/(aeroports?|gares?) (le |la )?plus proches?|plus proches? (aeroports?|gares?)|quels? (est |sont )?(l |les )?(aeroports?|gares?) (de|pour|a|d|desserv)/.test(' ' + norm(q).replace(/[^a-z0-9 ]/g, ' ').replace(/\s+/g, ' ') + ' ')) return Promise.resolve(null);
    var mq = motsLieu(q), present = {};
    // un « lieu » qui ne porte que le nom de la ville citée (autre nom d'un aéroport : « RIO DE JANEIRO ») n'est pas
    // le lieu demandé : « hauteur de Rio Star à Rio de Janeiro » (robot testeur, 12/12/2026)
    var nomVille = vc ? motsLieu(vc[0]).join(' ') : '';
    mq.forEach(function (m) { present[m] = 1; present[m.replace(/s$/, '')] = 1; });
    // mots de 2 lettres compris (« Sa Perda Pinta », « El Capitan ») : l'index est rangé par le début du premier mot
    var cles = mq.filter(function (m) { return m.length >= 2; }).map(function (m) { return m.slice(0, 2); })
      .filter(function (c, i, l) { return l.indexOf(c) === i; }).slice(0, 14);
    if (!cles.length) return Promise.resolve(null);
    return Promise.all(cles.map(function (c) {
      return celebresCache[c] ? Promise.resolve(celebresCache[c]) : lireJson(root + 'static/celebres/' + c + '.json.gz').then(function (l) { celebresCache[c] = l; return l; }).catch(function () { celebresCache[c] = []; return []; });
    })).then(function (listes) {
      var meilleur = null, lg = 0, pmax = -1;
      listes.forEach(function (l) {
        l.forEach(function (x) {
          var mt = motsLieu(x[0]);
          if (mt.length > 2 && GENERIQUES[mt[0]]) mt = mt.slice(1);  // « avenue des Champs-Élysées » : « Champs-Élysées » suffit
          // « cathédrale de Chartres » = « Cathédrale Notre-Dame de Chartres » (chasseur d'erreurs, 01/12/2026)
          if (mt.length > 2 && mt.indexOf('notre') > 0 && !present.notre) mt = mt.filter(function (m) { return m !== 'notre' && m !== 'dame'; });
          if (mt.length > 2 && mt[mt.length - 1] === 'etoile' && !present.etoile) mt = mt.slice(0, -1);  // « Arc de triomphe » = celui de l'Étoile
          if (!mt.length) return;
          if (nomVille && motsLieu(x[0]).join(' ') === nomVille) return;
          if (!mt.every(function (m) { return present[m] || present[m.replace(/s$/, '')]; })) return;
          // les mots du lieu doivent venir dans le même ordre que dans la question (au plus 2 mots intercalés) :
          // « Penshaw Monument à Washington » n'est pas le « Washington Monument »
          var pos = -1, ordre = mt.every(function (m) {
            for (var j = pos + 1; j < mq.length && j <= pos + 3 + (pos < 0 ? mq.length : 0); j++) {
              if (mq[j] === m || mq[j].replace(/s$/, '') === m.replace(/s$/, '')) { pos = j; return true; }
            }
            return false;
          });
          if (!ordre) return;
          // longueur comptée sur la forme écrite dans la question (« Saut des Cuves » ne bat pas « Saut de la Cuve ») ;
          // les mots qui ne sont que le nom de la ville comptent peu : « Monument de la Paix à Washington » n'est pas le « Washington Monument »
          var ecrit = function (m) { return present[m] ? m : m.replace(/s$/, ''); };
          var s0 = mt.map(ecrit).join('');
          if (mt.length < 2 && s0.length < 6) return;
          var mv = {}; motsLieu(x[2]).forEach(function (m) { mv[m] = 1; });
          var s = mt.filter(function (m) { return !mv[m]; }).map(ecrit).join('') || s0.slice(0, 5);
          if (s.length < lg) return;
          // à nom égal (« Gare centrale »), la ville citée dans la question l'emporte, puis le lieu le plus fréquenté
          var me = x[3] || {}, poids = (motsLieu(x[2]).every(function (m) { return present[m]; }) ? 1e12 : 0) + (me.fr || 0) + (me.vi || 0) + (me.ca || 0);
          if (s.length > lg || poids > pmax) { meilleur = x; lg = s.length; pmax = poids; }
        });
      });
      return meilleur;
    });
  }
  function repCelebre(x) {
    var c = {}, m = x[3] || {};
    Object.keys(m).forEach(function (k) { if (CLES[k]) c[CLES[k]] = m[k]; });
    var infos = carac(c);
    var photo = m.ph ? '<figure class="q-photo" style="margin:.4rem 0 .8rem"><img src="https://commons.wikimedia.org/wiki/Special:FilePath/' + encodeURIComponent(m.ph) + '?width=640" alt="' + E(x[0]) + '" loading="lazy" decoding="async" style="width:100%;max-height:300px;object-fit:cover;border-radius:12px">'
      + '<figcaption class="note">Photo : <a href="https://commons.wikimedia.org/wiki/File:' + encodeURIComponent(m.ph) + '" target="_blank" rel="noopener">Wikimedia Commons (auteur et licence)</a></figcaption></figure>' : '';
    return '<div class="q-ville">' + E(x[2]) + '</div>' + photo + '<div class="q-texte"><b>' + E(x[0]) + '</b>' + (infos ? ' : ' + E(infos) + '.' : '.')
      + ' <a href="' + root + 'villes/' + x[1] + '/">Ouvrir la fiche ' + deV(x[2]) + '</a>'
      + ' · <a href="https://fr.wikipedia.org/wiki/' + encodeURIComponent(x[0].replace(/ /g, '_')) + '" target="_blank" rel="noopener">Article Wikipédia</a>'
      + '<p class="note">D’après Wikidata et Wikipédia.</p></div>';
  }
  var lieuxCache = {}, textesCache = {};
  function chargerLieux(slug) {
    if (lieuxCache[slug]) return Promise.resolve(lieuxCache[slug]);
    return lireJson(root + 'villes/' + slug + '/lieux.json.gz').then(function (x) { lieuxCache[slug] = x.lieux || []; return lieuxCache[slug]; }).catch(function () { return []; });
  }
  /* Un lieu cité dans la question (tous les mots significatifs de son nom y figurent) */
  var MOTS_COURANTS = { cafe: 1, cafes: 1, bar: 1, bars: 1, restaurant: 1, resto: 1, hotel: 1, hostel: 1, auberge: 1, musee: 1, gare: 1,
    eglise: 1, parc: 1, plage: 1, marche: 1, boulangerie: 1, pharmacie: 1, hopital: 1, cinema: 1, theatre: 1, piscine: 1,
    the: 1, pizza: 1, pizzeria: 1, brasserie: 1, bistro: 1, bistrot: 1, snack: 1, kebab: 1, sushi: 1, glacier: 1, tabac: 1,
    supermarche: 1, banque: 1, poste: 1, taxi: 1, metro: 1, bus: 1, aeroport: 1, port: 1, centre: 1, ville: 1, vieux: 1 };
  /* Mots d'une question de voyageur : un lieu dont le nom n'a que ces mots (« Avec le temps », boulangerie de Montréal)
     n'est pas cité par « Quel temps fait-il à Montréal en décembre ? » (robot Questions-réponses, issue 106, 01/01/2027) */
  var MOTS_QUESTION = { temps: 1, meteo: 1, climat: 1, pluie: 1, soleil: 1, neige: 1, chaud: 1, froid: 1, heure: 1, heures: 1,
    prix: 1, cout: 1, budget: 1, visa: 1, monnaie: 1, langue: 1, langues: 1, jours: 1, semaine: 1, week: 1, end: 1, mois: 1,
    voir: 1, manger: 1, dormir: 1, boire: 1, sortir: 1, partir: 1, visiter: 1, faire: 1, quoi: 1, combien: 1, securite: 1,
    decembre: 1, janvier: 1, fevrier: 1, mars: 1, avril: 1, mai: 1, juin: 1, juillet: 1, aout: 1, septembre: 1, octobre: 1, novembre: 1,
    aujourd: 1, hui: 1, demain: 1, maintenant: 1, soir: 1, matin: 1, nuit: 1 };
  function lieuCite(q0, lieux, ville) {
    var qn = ' ' + norm(q0).replace(/[^a-z0-9 ]/g, ' ') + ' ', meilleur = null, lg = 0;
    var vn = ' ' + norm(ville || '').replace(/[^a-z0-9 ]/g, ' ') + ' ';
    lieux.forEach(function (f) {
      var ws = norm(f.nom).replace(/[^a-z0-9 ]/g, ' ').split(/\s+/).filter(function (w) { return w.length >= 3 && VIDES.indexOf(' ' + w + ' ') < 0; });
      if (!ws.length || ws.join('').length < 5) return;
      if (ws.every(function (w) { return vn.indexOf(' ' + w + ' ') > -1; })) return;  // « Quimper » (la gare) : c'est le nom de la ville, pas un lieu cité
      // « DS Café Bordeaux » : hors nom de la ville, il ne reste qu'un mot courant ; « combien coûte un café à Bordeaux ? »
      // demande un prix, pas ce bar (chasseur d'erreurs, 01/12/2026)
      if (!ws.some(function (w) { return vn.indexOf(' ' + w + ' ') < 0 && !MOTS_COURANTS[w] && !(MOTS_QUESTION[w] && qn.indexOf(' ' + norm(f.nom).replace(/[^a-z0-9 ]/g, ' ').replace(/\s+/g, ' ').trim() + ' ') < 0); })) return;
      if (ws.every(function (w) { return qn.indexOf(' ' + w + ' ') > -1 || qn.indexOf(' ' + w.replace(/s$/, '') + ' ') > -1; }) && ws.join('').length > lg) { meilleur = f; lg = ws.join('').length; }
    });
    return meilleur;
  }
  /* « Mo-Sa 09:30-19:00; Su off » → « lun.-sam. 9 h 30-19 h ; dim. fermé » */
  function heuresFr(t) {
    var J = { Mo: 'lun.', Tu: 'mar.', We: 'mer.', Th: 'jeu.', Fr: 'ven.', Sa: 'sam.', Su: 'dim.', PH: 'jours fériés' };
    return String(t).replace(/\b(Mo|Tu|We|Th|Fr|Sa|Su|PH)\b/g, function (m) { return J[m]; })
      .replace(/\b0?(\d{1,2}):(\d\d)\b/g, function (m, hh, mm) { return +hh + ' h' + (mm === '00' ? '' : ' ' + mm); })
      .replace(/\boff\b|\bclosed\b/g, 'fermé').replace(/24\/7/, '24 h sur 24, 7 jours sur 7').replace(/;\s*/g, ' ; ').replace(/,(?=\S)/g, ', ');
  }
  /* « Restaurants ouverts maintenant à Lyon », « pharmacie ouverte dimanche à Nice », « le Louvre est-il ouvert le mardi ? »
     (feuille de route, 03/12/2026) : horaires OpenStreetMap de la fiche lus ici, à l'heure locale de la ville (fuseau).
     Sous-ensemble sûr du format : jours (Mo-Fr, Sa,Su), plages horaires, « off », 24/7 ; tout le reste (mois, semaines,
     jours fériés seuls, « sunrise », « 18:00+ ») est compté comme horaire inconnu plutôt que deviné. */
  var JOURS_OSM = ['Mo', 'Tu', 'We', 'Th', 'Fr', 'Sa', 'Su'], JOURS_FR = ['lundi', 'mardi', 'mercredi', 'jeudi', 'vendredi', 'samedi', 'dimanche'];
  function planHoraires(h) {
    h = String(h || '').trim();
    if (/^24\/7$/.test(h)) return 'toujours';
    if (!h || /(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec|week|sunrise|sunset|dawn|dusk|easter|\+|"|\[)/i.test(h)) return null;
    var plan = [[], [], [], [], [], [], []], ok = false;
    var segs = h.split(/\s*;\s*/);
    for (var i = 0; i < segs.length; i++) {
      if (!segs[i]) continue;
      // « Su,Tu-Th 09:30-17:30 » : une liste de jours n'est coupée qu'après une heure ou « off » (01/01/2027)
      var parts = segs[i].replace(/(\d|off|closed)\s*,\s*(?=(?:Mo|Tu|We|Th|Fr|Sa|Su|PH)\b)/g, '$1\u0001').split('\u0001'), remis = {};
      for (var k = 0; k < parts.length; k++) {
        var m = parts[k].match(/^((?:(?:Mo|Tu|We|Th|Fr|Sa|Su|PH)(?:-(?:Mo|Tu|We|Th|Fr|Sa|Su))?\s*,?\s*)*)\s*(.*)$/);
        if (!m) return null;
        var jours = [], dj = m[1].replace(/\s/g, ''), reste = m[2].trim();
        if (!dj) jours = [0, 1, 2, 3, 4, 5, 6];
        else dj.split(',').forEach(function (t) {
          if (!t || t === 'PH') return;
          var ab = t.split('-'), a = JOURS_OSM.indexOf(ab[0]), b = ab[1] ? JOURS_OSM.indexOf(ab[1]) : a;
          for (var j = a; ; j = (j + 1) % 7) { jours.push(j); if (j === b) break; }
        });
        if (!jours.length) continue;  // « PH off » seul : jours fériés, ignorés
        var plages = [];
        if (/^(off|closed)$/i.test(reste)) plages = [];
        else if (/^24\/7$/.test(reste)) plages = [[0, 1440]];
        else {
          var tr = reste.split(/\s*,\s*/);
          for (var t = 0; t < tr.length; t++) {
            var x = tr[t].match(/^(\d{1,2}):(\d\d)\s*-\s*(\d{1,2}):(\d\d)$/);
            if (!x) return null;
            var d0 = +x[1] * 60 + +x[2], d1 = +x[3] * 60 + +x[4];
            if (d1 <= d0) d1 += 1440;
            plages.push([d0, d1]);
          }
        }
        jours.forEach(function (j) { if (!remis[j]) { plan[j] = []; remis[j] = 1; } plan[j] = plan[j].concat(plages); });
        ok = true;
      }
    }
    return ok ? plan : null;
  }
  // true / false / null (inconnu) ; mn = minutes depuis minuit ; mn < 0 : « ouvert ce jour-là » à n'importe quelle heure
  function ouvertA(h, j, mn) {
    var p = planHoraires(h);
    if (p === 'toujours') return true;
    if (!p) return null;
    if (mn < 0) return p[j].length > 0;
    var veille = p[(j + 6) % 7];
    return p[j].some(function (r) { return r[0] <= mn && mn < r[1]; }) || veille.some(function (r) { return r[1] > 1440 && mn < r[1] - 1440; });
  }
  function fermeA(h, j, mn) {  // heure de fermeture de la plage en cours, pour « jusqu'à 22 h »
    var p = planHoraires(h), f = null;
    if (!p || p === 'toujours') return null;
    p[j].forEach(function (r) { if (r[0] <= mn && mn < r[1]) f = r[1]; });
    p[(j + 6) % 7].forEach(function (r) { if (r[1] > 1440 && mn < r[1] - 1440) f = r[1] - 1440; });
    return f == null ? null : f % 1440;
  }
  function hmFr(mn) { var hh = Math.floor(mn / 60) % 24, mm = mn % 60; if (!hh && !mm) return 'minuit'; return hh + ' h' + (mm ? ' ' + (mm < 10 ? '0' : '') + mm : ''); }
  function heureLocale(z) {
    var o = {};
    try { new Intl.DateTimeFormat('en-US', { timeZone: z || undefined, hour12: false, weekday: 'short', hour: '2-digit', minute: '2-digit' }).formatToParts(new Date()).forEach(function (x) { o[x.type] = x.value; }); }
    catch (e) { var n = new Date(); return [(n.getDay() + 6) % 7, n.getHours() * 60 + n.getMinutes()]; }
    return [['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'].indexOf(o.weekday), (+o.hour % 24) * 60 + +o.minute];
  }
  function ouvertQ(q0, d, L, f) {
    var qn = ' ' + norm(q0).replace(/[^a-z0-9 ]/g, ' ').replace(/\s+/g, ' ') + ' ';
    if (!/ (ouverts?|ouvertes?|ouvre|open) /.test(qn) && !/ (24 ?h ?(sur |\/ ?)?24|toute la nuit) /.test(qn)) return '';
    var quand = qn.match(/ (maintenant|en ce moment|actuellement|tout de suite|ce soir|cette nuit|la nuit|tard|aujourd hui|demain|lundi|mardi|mercredi|jeudi|vendredi|samedi|dimanche|le week end|24 ?h|toute la nuit|now) /);
    if (!quand) return '';
    var hl = heureLocale(d.fuseau), j = hl[0], mn = hl[1], w = quand[1], libelle;
    var jn = JOURS_FR.indexOf(w);
    if (jn >= 0) { j = jn; mn = -1; libelle = 'le ' + w; }
    else if (w === 'demain') { j = (j + 1) % 7; mn = -1; libelle = 'demain (' + JOURS_FR[j] + ')'; }
    else if (w === 'le week end') { j = 6; mn = -1; libelle = 'le dimanche'; }
    else if (w === 'ce soir') { mn = Math.max(mn, 21 * 60); libelle = 'ce soir à ' + hmFr(mn); }
    else if (/nuit|tard/.test(w)) { mn = 23 * 60 + 30; libelle = 'tard le soir (23 h 30)'; }
    else if (/24/.test(w)) { mn = -2; libelle = '24 h sur 24'; }
    else if (w === 'aujourd hui') { mn = -1; libelle = 'aujourd’hui (' + JOURS_FR[j] + ')'; }
    else libelle = 'en ce moment (' + JOURS_FR[j] + ' ' + hmFr(mn) + ', heure locale)';
    var etat = function (x) { return mn === -2 ? (/^24\/7$/.test(String(x.horaires || '').trim()) ? true : (x.horaires ? false : null)) : ouvertA(x.horaires, j, mn); };
    if (f) {  // un lieu nommé : sa réponse à lui
      if (!f.horaires) return '<p>Les horaires de <b>' + E(f.nom) + '</b> ne sont pas renseignés dans OpenStreetMap. Vérifiez sur son site ou par téléphone avant de vous déplacer.</p>';
      var e1 = etat(f);
      return '<p><b>' + E(f.nom) + '</b> : ' + (e1 == null ? 'horaires trop particuliers pour que je les lise sans risque d’erreur' : e1 ? '<b>ouvert</b> ' + libelle : '<b>fermé</b> ' + libelle) + '.</p><p>Horaires : ' + E(heuresFr(f.horaires)) + '</p><p class="note">D’après OpenStreetMap ; jours fériés et fermetures exceptionnelles non pris en compte.</p>';
    }
    var R = { manger: /(restaurant|resto|manger|boire|bar|bars|cafe|cafes|diner|dejeuner|brasserie|pizz)/, acheter: /(magasin|commerce|boutique|supermarche|superette|epicerie|boulangerie|courses|acheter|shopping)/,
      sante: /(pharmacie|medecin|sante|dentiste)/, voir: /(musee|musees|monument|visiter|voir|galerie|exposition)/, faire: /(piscine|sport|cinema|activite|loisir)/ };
    var rub = Object.keys(R).filter(function (r) { return R[r].test(qn); });
    // type précis demandé (« pharmacie », « boulangerie », « supermarché ») : seulement ce type
    var types = {}; (L || []).forEach(function (x) { if (x.type) types[x.type] = 1; });
    var tq = Object.keys(types).filter(function (t) { var n = norm(t).replace(/[^a-z0-9 ]/g, ' ').trim(); return n.length >= 3 && (qn.indexOf(' ' + n + ' ') > -1 || qn.indexOf(' ' + n + 's ') > -1); });
    var cand = (L || []).filter(function (x) { return x.rubrique && !/^(alentours|quartiers|pratique)$/.test(x.rubrique) && (tq.length ? tq.indexOf(x.type) > -1 : !rub.length || rub.indexOf(x.rubrique) > -1); });
    if (!cand.length) return '';
    var connus = cand.filter(function (x) { return x.horaires; }), ouverts = connus.filter(function (x) { return etat(x) === true; })
      .sort(function (a, b) { return (a.distance_km || 99) - (b.distance_km || 99); });
    var quoi = tq.length ? tq.join(', ').toLowerCase() : rub.length ? rub.map(function (r) { return { manger: 'restaurants, cafés et bars', acheter: 'commerces', sante: 'santé', voir: 'lieux à visiter', faire: 'activités' }[r]; }).join(', ') : 'adresses';
    var h = '<p><b>Ouverts ' + libelle + '</b> (' + E(quoi) + ') : ' + (ouverts.length ? nb(ouverts.length) + ' adresse' + (ouverts.length > 1 ? 's' : '') + ', les plus proches du centre d’abord.' : 'aucune parmi celles dont les horaires sont connus.') + '</p>';
    // 02/01/2027 (séance de 12 h 15, Regard du voyageur « soldes », 2e partie) : « les magasins sont-ils ouverts le dimanche à
    // Munich ? » : part des commerces de la fiche ouverts ce jour-là (horaires OpenStreetMap) et règle générale du pays (0 octet)
    if (j === 6 && mn === -1 && (rub.indexOf('acheter') > -1 || /(magasin|commerce|boutique|supermarche|shopping|courses)/.test(qn))) {
      if (connus.length >= 5) h += '<p>🛍️ Sur <b>' + nb(connus.length) + '</b> commerces dont les horaires sont connus ' + aV(d.nom) + ', <b>' + Math.round(100 * ouverts.length / connus.length) + ' %</b> ouvrent le dimanche.</p>';
      if (DIMANCHE_PAYS[d.cc]) h += '<p>' + E(d.pays || '') + ' : ' + DIMANCHE_PAYS[d.cc] + '</p>';
    }
    if (ouverts.length) h += liste(ouverts.slice(0, 12), function (x) {
      var fin = mn >= 0 ? fermeA(x.horaires, j, mn) : null;
      return '<b>' + E(x.nom) + '</b>, ' + E((x.type || '').toLowerCase()) + (x.distance_km != null ? ' · ' + virg(x.distance_km) + ' km du centre' : '') + (fin != null && !/^24\/7$/.test(x.horaires) ? ' · jusqu’à ' + hmFr(fin) : '') + (mn < 0 ? ' · ' + E(heuresFr(x.horaires)) : '');
    });
    return h + '<p class="note">Horaires OpenStreetMap connus pour ' + nb(connus.length) + ' adresse' + (connus.length > 1 ? 's' : '') + ' sur ' + nb(cand.length) + ' ; jours fériés et fermetures exceptionnelles non pris en compte. Vérifiez avant de vous déplacer.</p>';
  }
  // Gratuités nationales connues des musées (02/01/2027) : règles générales et stables, présentées comme à vérifier
  var GRATUITE_PAYS = {
    FR: 'les collections permanentes des musées et monuments nationaux sont gratuites pour les moins de 26 ans résidant dans l’Union européenne ; beaucoup de musées (dont ceux de la Ville de Paris pour leurs collections permanentes) sont gratuits toute l’année, et de nombreux musées nationaux le sont le premier dimanche du mois (parfois seulement d’octobre à mars) ; Journées européennes du patrimoine en septembre.',
    IT: '« Domenica al museo » : les musées et sites archéologiques de l’État sont gratuits le premier dimanche du mois (réservation souvent obligatoire pour les plus courus).',
    ES: 'beaucoup de musées publics ont des heures gratuites (le Prado et le Reina Sofía à Madrid en fin de journée, par exemple) et la plupart des musées d’État sont gratuits le 18 mai (Journée internationale des musées) et le 12 octobre.',
    GB: 'les grands musées nationaux (British Museum, National Gallery, Tate, musées d’histoire naturelle et des sciences…) sont gratuits pour leurs collections permanentes ; les expositions temporaires sont payantes.',
    US: 'à Washington, les musées de la Smithsonian Institution et la National Gallery of Art sont gratuits ; ailleurs, beaucoup de musées ont un soir ou un jour gratuit par mois.',
    DE: 'de nombreuses villes ont un jour gratuit ou à prix réduit dans leurs musées (à Berlin, un dimanche par mois dans beaucoup de musées ; à Munich, les musées de l’État à 1 € le dimanche).',
    PT: 'les musées et monuments nationaux sont gratuits les dimanches et jours fériés pour les résidents au Portugal (pas pour les touristes).',
    BE: 'à Bruxelles, beaucoup de musées sont gratuits le premier mercredi du mois l’après-midi.',
    NL: 'peu de gratuités ; la carte musées (Museumkaart) rend l’entrée moins chère si l’on visite plusieurs musées.'
  };
  // Règle générale d'ouverture des commerces le dimanche (lois nationales connues et stables ; exceptions locales possibles)
  var DIMANCHE_PAYS = {
    DE: 'la loi ferme presque tous les magasins le dimanche (Ladenschluss) ; restent ouverts les boulangeries quelques heures le matin, les commerces des gares et des aéroports, les stations-service et quelques « dimanches ouverts » (verkaufsoffener Sonntag) par an.',
    AT: 'les magasins sont fermés le dimanche, sauf dans les gares, les aéroports, les stations-service et quelques zones touristiques.',
    CH: 'la plupart des magasins sont fermés le dimanche ; restent ouverts ceux des gares, des aéroports et des stations-service, et certains commerces des zones touristiques.',
    PL: 'depuis 2018, la loi interdit l’ouverture de la plupart des commerces presque tous les dimanches (quelques dimanches marchands par an, surtout avant Noël et Pâques) ; petites épiceries tenues par leur propriétaire, gares et stations-service exceptées.',
    FR: 'beaucoup de commerces ferment le dimanche ; les commerces d’alimentation ouvrent souvent le matin, et les grands magasins restent ouverts dans les zones touristiques (à Paris notamment) ; les maires peuvent autoriser jusqu’à 12 dimanches par an.',
    NO: 'la plupart des magasins sont fermés le dimanche ; seules les petites épiceries (surface limitée), les stations-service et les commerces des gares ouvrent.',
    BE: 'le dimanche est en principe un jour de repos des commerces (grandes surfaces souvent fermées) ; boulangeries, commerces de proximité et centres touristiques ouvrent souvent.',
    NL: 'l’ouverture le dimanche dépend de chaque commune : ouverte presque partout dans les grandes villes (Amsterdam, Rotterdam), plus rare dans les petites villes et dans les régions protestantes.',
    IT: 'l’ouverture le dimanche est libre depuis 2012 : dans les villes, beaucoup de magasins et de centres commerciaux ouvrent, au moins l’après-midi.',
    ES: 'chaque région fixe ses dimanches d’ouverture : à Madrid l’ouverture est libre, ailleurs les grandes surfaces n’ouvrent que quelques dimanches par an, sauf dans les zones touristiques.',
    GB: 'les magasins ouvrent le dimanche, mais les grandes surfaces d’Angleterre et du pays de Galles ne peuvent ouvrir que 6 heures (souvent de 10 h ou 11 h à 16 h ou 17 h).',
    US: 'les magasins ouvrent presque tous le dimanche, parfois avec des horaires réduits.',
    JP: 'les magasins et les grands magasins ouvrent le dimanche, l’un des jours les plus animés pour les courses.'
  };
  /* « Dans un rayon de 1 km autour de mon hôtel X / du centre / de moi : quoi faire, manger, commerces ? »
     Lieux de la fiche (OpenStreetMap) à vol d'oiseau du point choisi, rangés par rubrique. Rien n'est envoyé ni gardé. */
  function rayonQ(q0) {
    var qn = ' ' + norm(q0) + ' ';
    var m = qn.match(/(\d+(?:[.,]\d+)?)\s*(km|kilometres?|m|metres?)\b/), km = 1;
    // « Que faire autour de Barcelone ? » demande les excursions (rubrique alentours), pas un rayon de 1 km autour du
    // centre : « autour de » ne vaut rayon que suivi d'un point précis ou d'une distance (chasseur d'erreurs, 30/11/2026)
    var autour = / autour (de |d |du )?(mon|ma|mes|notre|nos|moi|nous|l hotel|hotel|la gare|l appartement|l airbnb|chez|du centre|centre|ici)\b/.test(qn);
    // 29/12/2026 (contrôle questions-réponses, Montreuil) : « l'aéroport le plus proche de Montreuil » était lu « proche de mon… » : mots entiers
    if (!/(rayon|a moins de|a proximite|pres de (mon|l hotel|notre|chez)\b|proche de (mon|l hotel|notre)\b|a cote de (mon|l hotel|notre)\b|a pied de)/.test(qn)
        && !(/autour d/.test(qn) && (autour || m))) return null;
    if (m) { km = parseFloat(m[1].replace(',', '.')); if (/^m/.test(m[2])) km = km / 1000; }
    return Math.max(0.1, Math.min(km, 10));
  }
  function distKm(a, b, c, e) { var t = Math.PI / 180, x = Math.sin((c - a) * t / 2), y = Math.sin((e - b) * t / 2); return 12742 * Math.asin(Math.sqrt(x * x + Math.cos(a * t) * Math.cos(c * t) * y * y)); }
  function autourDe(q0, d, L, lat, lon, nomCentre, km) {
    var qn = ' ' + norm(q0) + ' ', R = [['voir', 'À voir'], ['manger', 'Manger et boire'], ['acheter', 'Commerces et marchés'], ['faire', 'Activités et sport'], ['bouger', 'Transports'], ['sante', 'Santé']];
    var veut = R.filter(function (r) { return ({ voir: /(voir|visiter|monument|musee|faire)/, manger: /(manger|restaurant|resto|boire|bar|cafe|dejeuner|diner)/, acheter: /(commerce|magasin|boutique|acheter|shopping|courses|marche|supermarche)/, faire: /(faire|activite|sport|loisir)/, bouger: /(gare|metro|bus|transport|tram)/, sante: /(pharmacie|medecin|hopital|sante)/ })[r[0]].test(qn); });
    if (!veut.length) veut = R.slice(0, 4);
    var proches = (L || []).filter(function (f) { return f.lat != null && f.rubrique !== 'alentours'; }).map(function (f) { return [distKm(lat, lon, f.lat, f.lon), f]; }).filter(function (x) { return x[0] <= km && x[0] > 0.005; }).sort(function (a, b) { return a[0] - b[0]; });
    var txtKm = km < 1 ? Math.round(km * 1000) + ' m' : virg(km) + ' km';
    var h = '<p>Dans un rayon de <b>' + txtKm + '</b> autour ' + (nomCentre ? (/^[aeiouyhéèêàâîôû]/i.test(nomCentre) ? 'd’' : 'de ') + '<b>' + E(nomCentre) + '</b>' : 'du centre ' + deV(d.nom)) + ' (à vol d’oiseau) :</p>', n = 0;
    veut.forEach(function (r) {
      var l = proches.filter(function (x) { return x[1].rubrique === r[0]; });
      if (!l.length) return; n += l.length;
      h += '<p><b>' + r[1] + '</b> (' + l.length + ')</p>' + liste(l.slice(0, 8), function (x) { var mt = Math.round(x[0] * 1000 / 10) * 10; return '<b>' + E(x[1].nom) + '</b>, ' + E((x[1].type || '').toLowerCase()) + ' · ' + (mt < 1000 ? mt + ' m' : virg(Math.round(x[0] * 10) / 10) + ' km') + ' (≈ ' + Math.max(1, Math.round(x[0] * 13)) + ' min à pied)' + (x[1].horaires ? ' · ' + E(heuresFr(x[1].horaires)) : ''); });
    });
    if (!n) h += '<p>Aucune adresse recensée dans ce rayon pour le moment. Essayez un rayon plus grand (« dans un rayon de 2 km »).</p>';
    return h + '<p class="note">Adresses OpenStreetMap de la fiche ; temps à pied estimés (≈ 4,5 km/h). Vérifiez les horaires.</p>';
  }
  /* Archives météo (05/12/2026, règle de Pablo « toute donnée doit pouvoir être lue ») : « quel temps faisait-il à Chalon
     le 3 décembre ? », « a-t-il plu hier à Lyon ? ». Le robot Archives garde chaque jour le temps de la veille de chaque
     ville (branche « archives », un fichier par jour, Open-Meteo CC BY 4.0) ; le navigateur lit le fichier du jour demandé. */
  var ARCH = 'https://raw.githubusercontent.com/pablopacaut17-sudo/dix-mille-escales/archives/meteo/', ARCH_DEBUT = '2026-11-25', archCache = {};
  function iso(dt) { return dt.getFullYear() + '-' + ('0' + (dt.getMonth() + 1)).slice(-2) + '-' + ('0' + dt.getDate()).slice(-2); }
  function jourPasse(q0) {
    var q = ' ' + norm(q0) + ' ';
    if (!/(meteo|quel temps|temps (faisait|a t il fait|il a fait|avez|du)|il faisait|a t il (plu|neige|fait)|il a (plu|neige|fait)|pleuvait|pluie|temperature|faisait (il )?(chaud|froid)|neigeait|vent )/.test(q)) return null;
    if (/(lever|coucher|prevision|demain|cette semaine|climat|en moyenne|d habitude| fera | va faire | prevu)/.test(q)) return null;
    return dateCitee(q);
  }
  function dateCitee(q, libre) {  // date passée citée dans la question normalisée (« le 3 décembre », « 04/12/2026 », « hier ») ou null ; libre : aujourd'hui et l'avenir acceptés si l'année est écrite
    var auj = new Date(), dt = null, m;
    var NBR = { un: 1, une: 1, deux: 2, trois: 3, quatre: 4, cinq: 5, six: 6, sept: 7, huit: 8, neuf: 9, dix: 10, quinze: 15 };
    if ((m = q.match(/ il y a (\d{1,3}|une?|deux|trois|quatre|cinq|six|sept|huit|neuf|dix|quinze) (jours?|semaines?|mois|ans?|annees?) /))) {  // « il y a un mois » (archives, 16/12/2026)
      var nn = NBR[m[1]] || +m[1], u = m[2].charAt(0);
      dt = u === 'j' ? new Date(auj.getFullYear(), auj.getMonth(), auj.getDate() - nn) : u === 's' ? new Date(auj.getFullYear(), auj.getMonth(), auj.getDate() - 7 * nn)
        : u === 'm' ? new Date(auj.getFullYear(), auj.getMonth() - nn, auj.getDate()) : new Date(auj.getFullYear() - nn, auj.getMonth(), auj.getDate());
      return iso(dt);
    }
    if (/ avant hier /.test(q)) dt = new Date(auj.getFullYear(), auj.getMonth(), auj.getDate() - 2);
    else if (/ hier /.test(q)) dt = new Date(auj.getFullYear(), auj.getMonth(), auj.getDate() - 1);
    else if ((m = q.match(/ (?:le )?(1er|\d{1,2}) (janvier|fevrier|mars|avril|mai|juin|juillet|aout|septembre|octobre|novembre|decembre)(?: (\d{4}))? /))) {
      var j = m[1] === '1er' ? 1 : +m[1], mo = MOIS.indexOf(m[2]), an = m[3] ? +m[3] : auj.getFullYear();
      dt = new Date(an, mo, j); if (!m[3] && dt >= new Date(auj.getFullYear(), auj.getMonth(), auj.getDate())) dt = new Date(an - 1, mo, j);
    } else if ((m = q.match(/ (\d{1,2})\/(\d{1,2})(?:\/(\d{2,4}))? /))) {
      var a2 = m[3] ? (+m[3] < 100 ? 2000 + +m[3] : +m[3]) : auj.getFullYear();
      dt = new Date(a2, +m[2] - 1, +m[1]); if (!m[3] && dt >= new Date(auj.getFullYear(), auj.getMonth(), auj.getDate())) dt = new Date(a2 - 1, +m[2] - 1, +m[1]);
    }
    if (!dt || isNaN(dt)) return null;
    if (dt >= new Date(auj.getFullYear(), auj.getMonth(), auj.getDate()) && !(libre && (m && m[3] || dt < new Date(auj.getFullYear(), auj.getMonth(), auj.getDate() + 1)))) return null;
    return iso(dt);
  }
  /* 29/12/2026 (journée « Dix Mille Escales », séance 2, règle « archives de tout ») : toute donnée archivée de la ville
     ou de son pays, à une date passée ou en évolution, par la boîte : « aéroports près de Lyon le 20 décembre »,
     « ambassade de France au Maroc il y a une semaine », « évolution des lignes de bus à Lyon », « prévisions faites hier
     pour Rome ». Même lecture que « Voir à une date passée » (static/archives.js, fonction choix). */
  var ARCH_Q = [
    [/(previsions?|prevoyait|annoncait)/, 'previsions'], [/(aeroports?)/, 'aeroports'], [/(ambassade|consulat)/, 'diplomatie'],
    [/ trains? de nuit /, 'trains_nuit'], [/(lignes? de (bus|tram|metro)|transports? en commun|lignes? de transport)/, 'transports_villes'], [/(reseaux? de transport|velos? en libre service|vls )/, 'reseaux'],
    [/(incontournables|lieux les plus connus)/, 'incontournables'], [/(photos?)/, 'photos'], [/(numeros? d urgence|urgences?)/, 'urgences'],
    [/(pourboire|eau du robinet)/, 'pourboire_eau'], [/(cout de la vie)/, 'cout_jour'], [/(plats?|specialites)/, 'specialites'],
    [/(visa|formalites|passeport)/, 'formalites_jour'], [/(festivals?|fetes)/, 'fetes_releves'], [/(infos? pratiques|prises? electriques?)/, 'pratique'],
    [/(article wikipedia|wikipedia|encyclopedi)/, 'encyclopedie'], [/(wikivoyage|guide de voyage)/, 'guides'], [/(texte du guide|conseils du guide)/, 'redaction'],
    [/(nom francais|nom en francais|s appelait)/, 'noms'],
    // 31/12/2026 (2e séance) : agglomération, langue de la région, visiteurs du pays, mots utiles
    [/(agglomeration|aire urbaine)/, 'agglomerations'], [/(langues? des signes)/, 'langue_signes'], [/(mots utiles|phrases utiles)/, 'langues'],
    [/(langues? (officielles?|parlees?)|quelle langue|langue de la region)/, 'langues_regions'], [/(chiffres des lieux|capacite|nombre de places|frequentation des (lieux|monuments|musees))/, 'chiffres'], [/((visiteurs|touristes)( etrangers)? (dans|de) la region|nuitees)/, 'visiteurs_region'], [/(visiteurs|touristes etrangers)/, 'visiteurs'],
    [/(especes ou (la )?carte|paiements? (par|en) carte|payer par carte|distributeurs? (de billets )?pour 100)/, 'paiements'],  // 01/01/2027 (23 h 15) : robot_paiements.py
    [/(baignade|qualite de l eau)/, 'baignade'], [/(datatourisme|offices? de tourisme|agenda|evenements)/, 'datatourisme']  // 31/12/2026 (4e séance)
  ];
  function archivesQ(q0) {
    var q = ' ' + norm(q0) + ' ', j = dateCitee(q), ev = /( evolution | historique | a change| ont change| changements? | archives? )/.test(q);
    if (!j && !ev) return null;
    for (var i = 0; i < ARCH_Q.length; i++) if (ARCH_Q[i][0].test(q)) return { theme: ARCH_Q[i][1], jour: j, ev: !j };
    return null;
  }
  function chargerArchives(cb) {
    if (window.DME_archives) return cb(window.DME_archives);
    var sc = document.createElement('script'); sc.src = root + 'static/archives.js';
    sc.onload = function () { cb(window.DME_archives); }; sc.onerror = function () { cb(null); }; document.head.appendChild(sc);
  }
  function archivesRep(x, d) {
    return new Promise(function (ok) {
      chargerArchives(function (A) {
        var cs = A && A.choix ? A.choix(d).filter(function (e) { return (e[4] || e[0]) === x.theme; }) : [], c = cs[0] || null;
        // 01/01/2027 : donnée à plusieurs clés (trains de nuit : une par ligne) : toutes lues et réunies
        if (cs.length > 1 && !x.ev) {
          Promise.all(cs.slice(0, 12).map(function (e) { return A.valeur(e[0], e[1], x.jour).then(function (r) { return r.valeur === undefined ? '' : '<li><b>' + E(e[2]) + '</b> (relevé du ' + A.dateFr(r.jour) + ')' + e[3](r.valeur) + '</li>'; }, function () { return ''; }); })).then(function (t) {
            var h = t.filter(Boolean);
            ok(h.length ? '<p>' + E(d.nom) + ' au ' + A.dateFr(x.jour) + ' : ' + h.length + ' donnée(s) archivée(s).</p><ul>' + h.join('') + '</ul><p class="note">Archives du guide (robot Archiveur).</p>' : '<p>Rien d’archivé au ' + A.dateFr(x.jour) + ' pour ' + E(d.nom) + ' (donnée ajoutée récemment : première archive au prochain passage du robot Archiveur). <a href="' + root + 'archives/">Toutes les archives</a></p>');
          });
          return;
        }
        if (!c) { ok('<p>Cette donnée n’est pas encore archivée pour ' + E(d.nom) + '. <a href="' + root + 'archives/">Toutes les archives</a></p>'); return; }
        var note = '<p class="note">Archives du guide (robot Archiveur, depuis le 16 décembre 2026). Sur la fiche : « Voir à une date passée ». <a href="' + root + 'archives/">Toutes les archives</a></p>';
        if (x.ev) {
          A.evolution(c[0], c[1], 12).then(function (r) {
            if (!r.liste.length) { ok('<p>Aucun changement archivé récemment pour « ' + E(c[2]) + ' » (' + E(d.nom) + ').</p>' + note); return; }
            ok('<p><b>' + E(c[2]) + '</b> (' + E(d.nom) + ') : ' + r.liste.length + ' relevé(s) différent(s) depuis le ' + A.dateFr(r.depuis) + '.</p><ul>' + r.liste.map(function (e) { return '<li>' + A.dateFr(e.jour) + ' : ' + (e.retire ? 'retiré' : c[3](e.valeur)) + '</li>'; }).join('') + '</ul>' + note);
          }).catch(function () { ok('<p>Archives de « ' + E(c[2]) + ' » indisponibles pour le moment (donnée ajoutée récemment : première archive au prochain passage du robot Archiveur).</p>' + note); });
          return;
        }
        A.valeur(c[0], c[1], x.jour).then(function (r) {
          if (r.valeur === undefined) ok('<p>' + (r.retire ? 'Donnée retirée le ' + A.dateFr(r.retire) + '.' : '« ' + E(c[2]) + ' » n’était pas encore archivé au ' + A.dateFr(x.jour) + (r.depuis ? ' : les archives commencent le ' + A.dateFr(r.depuis) + '.' : '.')) + '</p>' + note);
          else ok('<p><b>' + E(c[2]) + '</b> (' + E(d.nom) + ') au ' + A.dateFr(x.jour) + ' (relevé du ' + A.dateFr(r.jour) + ') :</p>' + c[3](r.valeur) + '<p class="note">Source : ' + E(r.source || '') + '.</p>' + note);
        }).catch(function () { ok('<p>Archives de « ' + E(c[2]) + ' » indisponibles pour le moment (donnée ajoutée récemment : première archive au prochain passage du robot Archiveur).</p>' + note); });
      });
    });
  }
  /* Archives du change (robot_archives_change.py, BCE depuis le 4 janvier 1999), 05/12/2026 :
     « combien valait le yen le 15 août 2015 ? », « taux de change euro dollar en 2010 » */
  var ARCHC = 'https://raw.githubusercontent.com/pablopacaut17-sudo/dix-mille-escales/archives/change/';
  var DEV_NOMS = [[/franc suisse|chf/, 'CHF'], [/dollar canadien|cad /, 'CAD'], [/dollar australien|aud /, 'AUD'], [/dollar (americain|us)|usd| dollars? /, 'USD'], [/ yens? |jpy/, 'JPY'], [/livre turque|lire turque|try /, 'TRY'], [/livre|sterling|gbp/, 'GBP'],
    [/yuan|renminbi|cny/, 'CNY'], [/couronne suedoise|sek/, 'SEK'], [/couronne norvegienne|nok/, 'NOK'], [/couronne danoise|dkk/, 'DKK'], [/zloty|pln/, 'PLN'], [/forint|huf/, 'HUF'], [/ wons? |krw/, 'KRW'], [/roupie indienne|inr/, 'INR'], [/real|reais|brl/, 'BRL'], [/peso mexicain|mxn/, 'MXN'], [/rand|zar/, 'ZAR'], [/baht|thb/, 'THB']];
  function derniersJours(q0, d) {
    var q = ' ' + norm(q0) + ' ';
    if (!/(ces derniers jours|derniers jours|la semaine derniere|cette semaine|depuis une semaine|ces jours ci)/.test(q)) return null;
    if (!/(plu|pluie|pleuv|neig|temps|meteo|chaud|froid|boue|sec |secheresse|temperature)/.test(q) || / (fera|va |prevision|demain|prochain)/.test(q)) return null;
    var l = d.meteo_passee || [];
    if (!l.length) return '<p>Les archives météo de ' + E(d.nom) + ' ne sont pas encore disponibles sur la fiche (aucun relevé des derniers jours).</p>';
    var pl = l.reduce(function (s_, j) { return s_ + (j.pluie || 0); }, 0), jp = l.filter(function (j) { return j.pluie >= 1; }).length;
    var lignes = l.slice().reverse().map(function (j) { return '<li>' + dateLongue(j.date) + ' : ' + Math.round(j.min) + ' à ' + Math.round(j.max) + ' °C' + (j.pluie >= 0.1 ? ', ' + virg(j.pluie) + ' mm' : ', sec') + '</li>'; }).join('');
    var bilan = pl < 1 ? 'Temps <b>sec</b> : pratiquement pas de pluie' : '<b>' + virg(Math.round(pl * 10) / 10) + ' mm</b> de pluie au total, ' + jp + ' jour' + (jp > 1 ? 's' : '') + ' de pluie (1 mm ou plus)';
    return '<p>Les ' + l.length + ' derniers jours archivés ' + aV(d.nom) + ' : ' + bilan + '.' + (pl >= 20 ? ' Sentiers probablement boueux et cours d’eau hauts : prudence en randonnée.' : '') + '</p><ul>' + lignes + '</ul>'
      + '<p class="note">Archives du guide (' + (l.some(function (j) { return j.station; }) ? 'relevés de station NOAA et ' : '') + 'Open-Meteo, CC BY 4.0).</p>';
  }
  /* Archives des conseils aux voyageurs (16/12/2026, « des archives sur absolument tout ») : « conseils aux voyageurs
     Thaïlande en novembre », « niveau de sécurité du Mali il y a un mois ». Niveaux gardés depuis le 5/12/2026
     (conseils/historique.json, robot_archives_conseils.py) ; texte complet du Canada chaque jour depuis le 16/12/2026
     (robot Archiveur, static/archives.js). */
  function conseilsPasseQ(q0) {
    var q = ' ' + norm(q0) + ' ';
    if (!/(conseils? aux voyageurs|niveau de (securite|vigilance|risque|danger|alerte)|securite|dangereu|alerte aux voyageurs|travel advisory)/.test(q)) return null;
    var j = dateCitee(q), m;
    if (!j && (m = q.match(/ (?:en|au mois d|au mois de|debut|fin) ?(janvier|fevrier|mars|avril|mai|juin|juillet|aout|septembre|octobre|novembre|decembre)(?: (\d{4}))? /))) {
      var auj = new Date(), mo = MOIS.indexOf(m[1]), an = m[2] ? +m[2] : auj.getFullYear();
      if (!m[2] && mo > auj.getMonth()) an--;
      var fin = new Date(an, mo + 1, 0); if (fin >= new Date(auj.getFullYear(), auj.getMonth(), auj.getDate())) fin = new Date(auj.getFullYear(), auj.getMonth(), auj.getDate() - 1);
      j = iso(fin);
    }
    if (!j && (m = q.match(/ (?:en|annee) (20\d\d) /)) && +m[1] < new Date().getFullYear()) j = m[1] + '-12-31';
    return j ? { jour: j } : null;
  }
  function conseilsPasse(x, d) {
    var RAWA = 'https://raw.githubusercontent.com/pablopacaut17-sudo/dix-mille-escales/archives/', NIV = { 1: 'faire preuve des précautions normales', 2: 'faire preuve d’une prudence accrue', 3: 'reconsidérer le voyage', 4: 'ne pas voyager' };
    var url = RAWA + 'conseils/historique.json';
    var p = archCache[url] || (archCache[url] = lireJson(url).catch(function () { delete archCache[url]; return null; }));
    return p.then(function (h) {
      var l = ((h || {})[d.cc] || []).slice().sort(function (a, b) { return a.jour < b.jour ? -1 : 1; });
      var us = null, ca = null, prem = l.length ? l[0].jour : '2026-12-05';
      l.forEach(function (e) { if (e.jour <= x.jour) { if (e.src === 'us') us = e; else if (e.src === 'ca') ca = e; } });
      var src = '<p class="note">Archives du guide : chaque changement de niveau des conseils officiels des États-Unis (Département d’État) et du Canada (voyage.gc.ca) est gardé avec sa date depuis le ' + dateLongue(prem) + ' ; la fiche du ministère français des Affaires étrangères fait foi. <a href="' + root + 'archives/">Toutes les archives</a></p>';
      if (!us && !ca) return '<p>Les archives des conseils aux voyageurs pour ' + E(d.pays) + ' commencent le ' + dateLongue(prem) + ' : rien d’archivé au ' + dateLongue(x.jour) + '.</p>' + src;
      var chg = l.filter(function (e) { return e.jour > x.jour; });
      return '<p>Conseils aux voyageurs pour <b>' + E(d.pays) + '</b> au <b>' + dateLongue(x.jour) + '</b> :</p><ul>'
        + (us ? '<li>États-Unis : <b>niveau ' + us.niveau + ' sur 4</b>, ' + E(NIV[us.niveau] || us.texte || '') + ' (relevé du ' + dateLongue(us.jour) + ')</li>' : '')
        + (ca ? '<li>Canada : <b>' + E(ca.texte || ('niveau ' + ca.niveau)) + '</b>' + (ca.regional ? ', avec des avertissements régionaux' : '') + ' (relevé du ' + dateLongue(ca.jour) + ')</li>' : '')
        + '</ul><p>' + (chg.length ? 'Depuis, ' + chg.length + ' changement(s) : ' + chg.slice(-4).map(function (e) { return dateLongue(e.jour) + ' (' + (e.src === 'us' ? 'États-Unis, niveau ' + e.niveau : 'Canada, ' + E(e.texte || e.niveau)) + ')'; }).join(' ; ') + '.' : 'Aucun changement de niveau depuis.') + '</p>' + src;
    });
  }
  function changeQ(q0) {
    var q = ' ' + norm(q0) + ' ';
    if (!/(taux de change| change |valait|valeur de l euro|cours de l euro|cours du|combien (valait|coutait|faisait))/.test(q)) return null;
    if (!/(euro|dollar|yen|livre|franc|yuan|couronne|zloty|forint|won|roupie|real|peso|lire|rand|baht|monnaie|devise| change )/.test(q)) return null;
    var dev = null; DEV_NOMS.some(function (x) { if (x[0].test(q)) { dev = x[1]; return true; } return false; });
    var jour = dateCitee(q), an = !jour && q.match(/ (?:en|annee) (199\d|20\d\d) /);
    if (!jour && !an) return null;
    return { jour: jour, an: an ? an[1] : null, dev: dev };
  }
  function changePasse(x, d) {
    var dev = x.dev || (d.devise !== 'EUR' ? d.devise : null);
    if (!dev) return Promise.resolve('<p>' + aV(d.nom, 1) + ', on paie en euros. Précisez une devise (« combien valait le dollar le 15 août 2015 ? ») pour lire les archives du change.</p>');
    var url = ARCHC + dev + '.json.gz';
    var p = archCache[url] || (archCache[url] = lireJson(url).catch(function () { delete archCache[url]; return null; }));
    return p.then(function (a) {
      var t = a && a.taux, src = '<p class="note">Archives du guide : taux de référence de la Banque centrale européenne, gardés depuis le 4 janvier 1999.</p>';
      if (!t || !t.length) return '<p>Pas d’archives du change pour la devise ' + E(dev) + ' (la BCE ne la publie pas, ou les archives ne sont pas encore prêtes).</p>';
      function f(v) { return virg(v < 10 ? Math.round(v * 10000) / 10000 : Math.round(v * 100) / 100); }
      if (x.an) {
        var l = t.filter(function (y) { return y[0].slice(0, 4) === x.an; });
        if (!l.length) return '<p>Pas de taux ' + E(dev) + ' archivé pour ' + E(x.an) + ' (premier taux : ' + dateLongue(t[0][0]) + ').</p>' + src;
        var moy = l.reduce(function (s_, y) { return s_ + y[1]; }, 0) / l.length, hi = l.reduce(function (m_, y) { return y[1] > m_[1] ? y : m_; }), lo = l.reduce(function (m_, y) { return y[1] < m_[1] ? y : m_; });
        return '<p>En <b>' + E(x.an) + '</b>, 1 € valait en moyenne <b>' + f(moy) + ' ' + E(dev) + '</b> (' + l.length + ' jours de cotation).</p><ul><li>Plus haut : ' + f(hi[1]) + ' ' + E(dev) + ' le ' + dateLongue(hi[0]) + '</li><li>Plus bas : ' + f(lo[1]) + ' ' + E(dev) + ' le ' + dateLongue(lo[0]) + '</li><li>Dernier taux connu : ' + f(t[t.length - 1][1]) + ' ' + E(dev) + ' (' + dateLongue(t[t.length - 1][0]) + ')</li></ul>' + src;
      }
      if (x.jour < t[0][0]) return '<p>Les taux de la BCE commencent le ' + dateLongue(t[0][0]) + ' pour la devise ' + E(dev) + '.</p>' + src;
      var r = null; for (var i = 0; i < t.length && t[i][0] <= x.jour; i++) r = t[i];
      if (!r || r[0] < iso(new Date(new Date(x.jour).getTime() - 10 * 864e5))) return '<p>Pas de taux ' + E(dev) + ' archivé autour du ' + dateLongue(x.jour) + ' (devise plus publiée par la BCE à cette date ?).</p>' + src;
      var der = t[t.length - 1];
      return '<p>Le <b>' + dateLongue(x.jour) + '</b>, 1 € valait <b>' + f(r[1]) + ' ' + E(dev) + '</b>' + (r[0] !== x.jour ? ' (taux du ' + dateLongue(r[0]) + ', dernier jour de cotation avant cette date)' : '') + '.</p>'
        + '<p>Dernier taux connu : ' + f(der[1]) + ' ' + E(dev) + ' (' + dateLongue(der[0]) + '), soit ' + (der[1] >= r[1] ? '+' : '') + virg(Math.round((der[1] / r[1] - 1) * 1000) / 10) + ' % pour l’euro depuis.</p>' + src;
    });
  }
  /* Archives de la qualité de l'air (robot_archives_air.py, 07/12/2026) : chaque relevé du robot Météo gardé avec son
     heure, villes phares, air/AAAA-MM.json.gz sur la branche « archives ». */
  /* Archives des jours fériés (robot_archives_feries.py, 07/12/2026) : feries/<CC>.json, années passées et à venir. */
  function feriesQ(q0) {
    var q = ' ' + norm(q0) + ' ';
    if (!/(ferie|jours? off|pont )/.test(q)) return null;
    var an = q.match(/ (?:en|annee|de) (19\d\d|20\d\d) /), j = dateCitee(q, 1);
    if (j && / (19|20)\d\d /.test(q)) return { jour: j, an: j.slice(0, 4) };
    if (an) return { an: an[1] }; /* 01/01/2027 : l'année en cours aussi (la liste « prochains » n'en donnait que 6) */
    return null;
  }
  function feriesPasses(x, d) {
    var src = '<p class="note">Archives du guide : jours fériés nationaux de chaque pays, années passées et à venir (Nager.Date, licence MIT).</p>';
    var url = ARCH.replace('/meteo/', '/feries/') + d.cc + '.json';
    var p = archCache[url] || (archCache[url] = lireJson(url).catch(function () { delete archCache[url]; return null; }));
    return p.then(function (a) {
      var ans = (a && a.annees) || {}, l = ans[x.an];
      if (!l) { var k = Object.keys(ans).sort(); return '<p>Pas encore de jours fériés archivés en ' + E(x.an) + ' (' + E(d.pays) + ')' + (k.length ? ' (archives de ' + k[0] + ' à ' + k[k.length - 1] + ', elles remontent un peu plus loin chaque jour).' : '.') + '</p>' + src; }
      if (x.jour) {
        var f = l.filter(function (y) { return y.date === x.jour; });
        var fut = x.jour >= iso(new Date()), et = fut ? 'est' : 'était';
        return (f.length ? '<p>Oui : le <b>' + dateLongue(x.jour) + '</b> ' + et + ' un jour férié national (' + E(d.pays) + ' : ' + E(f[0].nom_local || f[0].nom) + ').</p>'
          : '<p>Non : le ' + dateLongue(x.jour) + ' n’' + et + ' pas un jour férié national (' + E(d.pays) + ' ; des fêtes régionales peuvent exister).</p>') + src;
      }
      return '<p>Jours fériés nationaux en <b>' + E(x.an) + '</b> (' + E(d.pays) + ', ' + l.length + ' jours) :</p><ul>' + l.map(function (y) {
        return '<li>' + dateLongue(y.date) + ' : ' + E(y.nom_local || y.nom) + (y.nom && y.nom_local && y.nom !== y.nom_local ? ' (' + E(y.nom) + ')' : '') + '</li>';
      }).join('') + '</ul>' + src;
    });
  }
  /* Archives des fêtes et festivals (robot_archives_fetes.py, Wikidata CC0, 08/12/2026) : « dates du festival
     d'Avignon en 2019 », « éditions passées du carnaval de Nice ». Données de la fiche (fetes_hist). */
  function fetesQ(q0, d) {
    var q = ' ' + norm(q0) + ' ';
    if (!d.fetes_hist || !d.fetes_hist.length) return null;
    if (!/(festival|fete|fetes|carnaval|foire|salon|feria|biennale|semaine|rencontres|nuit|parade|marche de noel)/.test(q)) return null;
    if (/ (jours? )?feries? /.test(q)) return null;
    var an = q.match(/ (?:en|de|annee|edition) (1[5-9]\d\d|20\d\d) /) || q.match(/ (1[5-9]\d\d|20\d\d) /);
    if (!an && !/(edition|historique|quand a eu lieu|derniere fois|annees passees|dates passees|frequentation|combien de (visiteurs|festivaliers|spectateurs))/.test(q)) return null;
    var mots = q.split(' ').filter(function (m) { return m.length > 3 && !/^(festival|fete|fetes|dates|quand|edition|editions|annee|lieu|combien|visiteurs|internationale?|pendant|entre)$/.test(m); });
    var best = null, bs = 0;
    d.fetes_hist.forEach(function (f) {
      var n = ' ' + norm(f[0]) + ' ', sc = 0;
      mots.forEach(function (m) { if (n.indexOf(' ' + m + ' ') >= 0) sc += m.length; });
      if (sc > bs) { bs = sc; best = f; }
    });
    if (!best && d.fetes_hist.length === 1) best = d.fetes_hist[0];
    if (!best) return null;
    return { f: best, an: an ? +an[1] : 0 };
  }
  function editionTxt(x) {
    var N = function (n) { return String(n).replace(/\B(?=(\d{3})+(?!\d))/g, '\u202f'); };
    var t = '<b>' + x[0] + '</b>';
    if (x[1] && x[2] && x[2] !== x[1]) t += ' : du ' + dateLongue(x[1]) + ' au ' + dateLongue(x[2]);
    else if (x[1]) t += ' : le ' + dateLongue(x[1]);
    if (x[5]) t += ' · ' + E(x[5]) + (String(x[5]) === '1' ? 're' : 'e') + ' édition';
    if (x[4]) t += ' · ' + N(x[4]) + ' visiteurs';
    return t;
  }
  function fetesPassees(x) {
    var src = '<p class="note">Archives du guide : éditions datées de Wikidata (CC0), gardées même quand la liste des festivals change. Dates à confirmer auprès des organisateurs.</p>';
    var l = x.f[1] || [], nom = E(x.f[0]);
    if (x.an) {
      var ex = l.filter(function (y) { return y[0] === x.an; });
      if (ex.length) return '<p>' + nom + ' en ' + x.an + ' :</p><ul>' + ex.map(function (y) { return '<li>' + editionTxt(y) + (y[3] ? ' (' + E(y[3]) + ')' : '') + '</li>'; }).join('') + '</ul>' + src;
      return '<p>Pas d’édition archivée de ' + nom + ' pour ' + x.an + '. Éditions connues : ' + l.map(function (y) { return y[0]; }).join(', ') + '.</p>' + src;
    }
    return '<p>Les dernières éditions de ' + nom + ' :</p><ul>' + l.slice(-8).reverse().map(function (y) { return '<li>' + editionTxt(y) + '</li>'; }).join('') + '</ul>' + src;
  }
  /* Archives de la population (robot_archives_population.py, Wikidata CC0, 07/12/2026) : population/<CC>.json.gz */
  function popQ(q0) {
    var q = ' ' + norm(q0) + ' ';
    if (!/(population|habitants|peuplee?)/.test(q)) return null;
    var an = q.match(/ (?:en|de|annee|vers) (1[5-9]\d\d|20\d\d) /);
    if (an) return { an: +an[1] };
    if (/(evolution|au fil|historique|a augmente|a baisse|croissance)/.test(q)) return { an: 0 };
    return null;
  }
  function popPassee(x, d) {
    var src = '<p class="note">Archives du guide : recensements et estimations datés de Wikidata (CC0), gardés même quand une valeur plus récente arrive.</p>';
    var url = ARCH.replace('/meteo/', '/population/') + d.cc + '.json.gz';
    var p = archCache[url] || (archCache[url] = lireJson(url).catch(function () { delete archCache[url]; return null; }));
    return p.then(function (a) {
      var l = (a && a.villes && a.villes[String(d.gid)]) || d.population_hist || [];
      var N = function (n) { return String(n).replace(/\B(?=(\d{3})+(?!\d))/g, '\u202f'); };
      if (!l.length) return '<p>Pas encore de série de population archivée pour ' + E(d.nom) + ' (Wikidata n’a pas de chiffres datés, ou la ville n’a pas encore été relue).</p>' + src;
      if (!x.an) return '<p>La population ' + (/^[aeiouyéèêh]/i.test(d.nom) ? 'd’' : 'de ') + E(d.nom) + ' au fil du temps :</p><ul>' + l.slice(-15).map(function (y) { return '<li>' + y[0] + ' : <b>' + N(y[1]) + '</b> habitants</li>'; }).join('') + '</ul>' + src;
      var ex = l.filter(function (y) { return y[0] === x.an; })[0];
      if (ex) return '<p>En <b>' + x.an + '</b>, ' + E(d.nom) + ' comptait <b>' + N(ex[1]) + ' habitants</b>.</p><p>Dernier chiffre connu : ' + N(l[l.length - 1][1]) + ' (' + l[l.length - 1][0] + ').</p>' + src;
      var av = null, ap = null; l.forEach(function (y) { if (y[0] < x.an) av = y; else if (!ap) ap = y; });
      return '<p>Pas de chiffre archivé pour ' + x.an + '. Les plus proches : ' + [av, ap].filter(Boolean).map(function (y) { return '<b>' + N(y[1]) + '</b> habitants en ' + y[0]; }).join(', ') + '.</p>' + src;
    });
  }
  function airPasseQ(q0) {
    var q = ' ' + norm(q0) + ' ';
    if (!/(qualite de l air|pollution|pollue| pm2| particules)/.test(q)) return null;
    return dateCitee(q, 1);
  }
  function airPasse(jour, d) {
    var src = '<p class="note">Archives du guide : chaque relevé de qualité de l’air est gardé avec son heure depuis le 7 décembre 2026 (Open-Meteo Air Quality, CC BY 4.0 ; grandes villes seulement).</p>';
    if (d.gid == null) return Promise.resolve('<p>Les archives de cette fiche seront lisibles après la prochaine mise à jour du site.</p>');
    var url = ARCH.replace('/meteo/', '/air/') + jour.slice(0, 7) + '.json.gz';
    var p = archCache[url] || (archCache[url] = lireJson(url).catch(function () { delete archCache[url]; return null; }));
    return p.then(function (a) {
      var l = ((a && a.villes && a.villes[String(d.gid)]) || []).filter(function (x) { return x[0].slice(0, 10) === jour; });
      if (!l.length) return '<p>Pas de relevé de la qualité de l’air ' + aV(d.nom) + ' le ' + dateLongue(jour) + ' dans les archives du guide (elles ne couvrent que les grandes villes, depuis le 7 décembre 2026).</p>' + src;
      var Q = function (i) { return i <= 20 ? 'bonne' : i <= 40 ? 'correcte' : i <= 60 ? 'moyenne' : i <= 80 ? 'médiocre' : i <= 100 ? 'mauvaise' : 'très mauvaise'; };
      return '<p>Qualité de l’air ' + aV(d.nom) + ' le <b>' + dateLongue(jour) + '</b> :</p><ul>' + l.map(function (x) {
        return '<li>' + x[0].slice(11, 16).replace(':', ' h ') + ' (UTC) : <b>' + Q(x[1]) + '</b> (indice européen ' + x[1] + ', particules fines PM2,5 : ' + x[2] + ' µg/m³)</li>';
      }).join('') + '</ul>' + src;
    });
  }
  function dateLongue(j) { var p = j.split('-'); return (+p[2] === 1 ? '1er' : +p[2]) + ' ' + MOIS_AFF[+p[1] - 1] + ' ' + p[0]; }
  function meteoPassee(jour, d) {
    var titre = '<p>Le temps ' + aV(d.nom) + ' le <b>' + dateLongue(jour) + '</b> :</p>';
    var repli = function (pourquoi) {
      return '<p>' + pourquoi + '</p>' + (d.climat ? '<p>Climat habituel en ' + MOIS_AFF[+jour.slice(5, 7) - 1] + ' :</p>' + climatMois(d, +jour.slice(5, 7) - 1) : '');
    };
    if (d.gid == null) return Promise.resolve(repli('Les archives météo de cette fiche seront lisibles après la prochaine mise à jour du site.'));
    /* Rattrapage du passé (07/12/2026) : meteo/rattrapage.json dit jusqu'où remontent les archives (robot_archives_noaa.py) */
    var pd = archCache.debut || (archCache.debut = lireJson(ARCH + 'rattrapage.json').then(function (r) { if (r && r.debut && r.debut < ARCH_DEBUT) ARCH_DEBUT = r.debut; return ARCH_DEBUT; }).catch(function () { return ARCH_DEBUT; }));
    return pd.then(function () {
    if (jour < ARCH_DEBUT) return repli('Les archives quotidiennes du guide remontent pour l’instant au ' + dateLongue(ARCH_DEBUT) + ' (elles s’allongent chaque jour vers le passé) : pas encore de relevé pour le ' + dateLongue(jour) + '.');
    var url = ARCH + jour.slice(0, 4) + '/' + jour + '.json.gz';
    var p = archCache[url] || (archCache[url] = lireJson(url).catch(function () { delete archCache[url]; return null; }));
    return p.then(function (a) {
      if (!a) return repli(jour < ARCH_DEBUT ? 'Les archives quotidiennes du guide commencent le ' + dateLongue(ARCH_DEBUT) + ' : pas de relevé pour le ' + dateLongue(jour) + '.' : 'Le relevé du ' + dateLongue(jour) + ' n’est pas encore archivé (il est enregistré le lendemain matin, parfois quelques jours plus tard pour les stations météo).');
      var v = a.villes && a.villes[String(d.gid)], c = a.champs || [];
      if (!v) return repli('Pas de relevé pour ' + E(d.nom) + ' ce jour-là (aucune station météo à moins de 25 km, ou relevé pas encore transmis).');
      var x = {}; c.forEach(function (k, i) { x[k] = v[i]; });
      var l = [];
      if (x.tmax_c != null) l.push('Température : <b>' + Math.round(x.tmin_c) + ' à ' + Math.round(x.tmax_c) + ' °C</b>');
      if (x.pluie_mm != null) l.push(x.pluie_mm >= 0.1 ? 'Pluie (ou neige fondue) : <b>' + virg(x.pluie_mm) + ' mm</b>' : 'Pas de pluie');
      if (x.vent_max_kmh != null) l.push('Vent maximal : <b>' + Math.round(x.vent_max_kmh) + ' km/h</b>');
      if (x.soleil_h != null) l.push('Soleil : <b>' + virg(x.soleil_h) + ' h</b>');
      var st = a.stations && a.stations[String(d.gid)];  // relevé d'une station NOAA (robot_archives_noaa.py)
      var nomSt = st && (st[2] || (a.noms && a.noms[st[0]]) || st[0]);  // format compact des jours rattrapés : noms[station]
      var src = st && st.length >= 2 ? 'relevé de la station météo ' + E(nomSt) + ', à ' + virg(st[1]) + ' km ; NOAA GHCN-Daily, domaine public' : 'Open-Meteo, CC BY 4.0';
      return titre + '<ul><li>' + l.join('</li><li>') + '</li></ul><p class="note">Archives du guide, relevés gardés depuis le ' + dateLongue(ARCH_DEBUT) + ' (' + src + ').</p>';
    });
    });
  }
  /* 01/01/2027 (Regard du voyageur, « Saison touristique et affluence », 2e partie) : vacances scolaires françaises par zone,
     lues par le navigateur dans le calendrier scolaire officiel (ministère de l'Éducation nationale, data.education.gouv.fr,
     Licence Ouverte 2.0 ; API sans clé, CORS ouvert, vérifiée depuis GitHub le 01/01/2027). Rien n'est stocké (0 octet) ; le
     calendrier est publié d'avance et ne change pas, rien à archiver. mois : 0-11 ou -1 (toute l'année scolaire). */
  var VAC_API = 'https://data.education.gouv.fr/api/explore/v2.1/catalog/datasets/fr-en-calendrier-scolaire/records';
  function remplirVacances() {  // appelé pendant la construction de la réponse : remplit la zone juste après son affichage
    var essais = 0;
    (function chercher() {  // la réponse peut être affichée un peu plus tard (lecture des données de la ville)
      var zs = document.querySelectorAll('.q-vacances:not([data-ok])');
      if (!zs.length && ++essais < 40) return setTimeout(chercher, 150);
      [].forEach.call(zs, function (z) {
        z.setAttribute('data-ok', '1'); z.innerHTML = '<p class="note">Vacances scolaires françaises…</p>';
        vacancesFr(+z.getAttribute('data-mois')).then(function (h) { z.innerHTML = h; });
      });
    })();
    return '';
  }
  function vacancesFr(mois) {
    var an = new Date().getFullYear(), m0 = new Date().getMonth(), y = m0 >= 7 ? an : an - 1;
    var annees = '"' + y + '-' + (y + 1) + '","' + (y + 1) + '-' + (y + 2) + '"';
    var u = VAC_API + '?select=description,zones,start_date,end_date&group_by=description,zones,start_date,end_date'
      + '&where=' + encodeURIComponent('annee_scolaire in (' + annees + ') and zones in ("Zone A","Zone B","Zone C")') + '&order_by=start_date&limit=100';
    var jr = function (iso, moins) { var t = new Date(new Date(iso).getTime() - (moins ? 864e5 : 0)); return t.toLocaleDateString('fr-FR', { day: 'numeric', month: 'long', timeZone: 'Europe/Paris' }).replace(/^1 /, '1er '); };
    return fetch(u).then(function (r) { if (!r.ok) throw new Error(r.status); return r.json(); }).then(function (j) {
      var l = (j.results || []).filter(function (x) { return x.start_date && x.end_date && new Date(x.end_date) > new Date(); });
      if (mois > -1) l = l.filter(function (x) {  // vacances qui touchent le mois demandé (prochaine occurrence)
        var a = new Date(x.start_date), b = new Date(x.end_date), yy = mois >= m0 ? an : an + 1, d1 = new Date(Date.UTC(yy, mois, 1)), d2 = new Date(Date.UTC(yy, mois + 1, 1));
        return a < d2 && b > d1;
      });
      if (!l.length) return mois > -1 ? '<p>🇫🇷 Aucune vacance scolaire française ce mois-là : peu de familles françaises en voyage.</p>' : '';
      var par = {};
      var vus = {};  // deux fins possibles pour les mêmes vacances (élèves / enseignants) : la première seulement
      l = l.filter(function (x) { var k = x.description + '|' + x.zones + '|' + x.start_date; if (vus[k]) return false; vus[k] = 1; return true; });
      l.forEach(function (x) { var k = x.description + '|' + x.start_date + '|' + x.end_date; (par[k] = par[k] || { x: x, z: [] }).z.push(String(x.zones).replace('Zone ', '')); });
      return '<p>🇫🇷 <b>Vacances scolaires françaises</b>' + (mois > -1 ? ' ce mois-là' : '') + ' (les familles françaises voyagent, trains et hébergements se remplissent) :</p><ul>'
        + Object.keys(par).slice(0, mois > -1 ? 6 : 9).map(function (k) { var p = par[k]; return '<li>' + E(p.x.description) + ', zone' + (p.z.length > 1 ? 's ' : ' ') + p.z.sort().join(', ') + (p.x.start_date === p.x.end_date ? ' : le ' + jr(p.x.start_date) : ' : du ' + jr(p.x.start_date) + ' au ' + jr(p.x.end_date, 1)) + '</li>'; }).join('')
        + '</ul><p class="note">Calendrier scolaire officiel (ministère de l’Éducation nationale, data.education.gouv.fr, Licence Ouverte 2.0), lu à l’instant ; zone A : Lyon, Bordeaux, Dijon… ; B : Lille, Marseille, Nantes, Strasbourg… ; C : Paris, Montpellier, Toulouse.</p>';
    }).catch(function () { return '<p class="note">Vacances scolaires françaises : calendrier officiel momentanément injoignable (education.gouv.fr/calendrier-scolaire).</p>'; });
  }
  /* Plage : conditions du moment (Open-Meteo, CC BY 4.0) : eau, vagues, vent, UV. Les drapeaux de baignade
     et les alertes officielles ne sont pas en données ouvertes : on le dit, avec le lien officiel. */
  function plageDirect(f, d) {
    var ll = 'latitude=' + f.lat + '&longitude=' + f.lon;
    var mer = fetch('https://marine-api.open-meteo.com/v1/marine?' + ll + '&current=wave_height,sea_surface_temperature&timezone=auto').then(function (r) { return r.ok ? r.json() : {}; }).catch(function () { return {}; });
    var air = fetch('https://api.open-meteo.com/v1/forecast?' + ll + '&current=temperature_2m,wind_speed_10m,wind_gusts_10m&daily=uv_index_max&forecast_days=1&timezone=auto&wind_speed_unit=kmh').then(function (r) { return r.ok ? r.json() : {}; }).catch(function () { return {}; });
    return Promise.all([mer, air]).then(function (x) {
      var m = x[0].current || {}, a = x[1].current || {}, uv = x[1].daily && x[1].daily.uv_index_max ? x[1].daily.uv_index_max[0] : null, l = [], alerte = [];
      if (m.sea_surface_temperature != null) l.push('Eau : <b>' + virg(Math.round(m.sea_surface_temperature * 10) / 10) + ' °C</b>');
      if (m.wave_height != null) l.push('Vagues : <b>' + virg(Math.round(m.wave_height * 10) / 10) + ' m</b>');
      if (a.temperature_2m != null) l.push('Air : <b>' + Math.round(a.temperature_2m) + ' °C</b>');
      if (a.wind_speed_10m != null) l.push('Vent : <b>' + Math.round(a.wind_speed_10m) + ' km/h</b>' + (a.wind_gusts_10m != null ? ' (rafales ' + Math.round(a.wind_gusts_10m) + ' km/h)' : ''));
      if (uv != null) l.push('UV max du jour : <b>' + Math.round(uv) + '</b>');
      if (m.wave_height >= 1.5) alerte.push('mer agitée (vagues de ' + virg(Math.round(m.wave_height * 10) / 10) + ' m) : courants et rouleaux possibles, ne vous baignez que sur une plage surveillée');
      if (a.wind_gusts_10m >= 50) alerte.push('vent fort : risque d’être emporté au large avec un matelas ou un paddle');
      if (m.sea_surface_temperature != null && m.sea_surface_temperature < 16) alerte.push('eau froide : risque de choc thermique, entrez progressivement');
      if (uv >= 8) alerte.push('UV très élevés : protection solaire indispensable');
      if (!l.length) return navigator.onLine === false ? '<p>Hors connexion : les conditions du moment (eau, vagues, vent) ont besoin du réseau. Le reste de la fiche reste lisible.</p>' : '<p>Conditions du moment indisponibles pour cette plage.</p>';  // 29/12/2026 : message hors ligne
      var off = d.cc === 'FR' ? 'la <a href="https://vigilance.meteofrance.fr/" target="_blank" rel="noopener">vigilance Météo-France</a>' : 'les <a href="https://meteoalarm.org/" target="_blank" rel="noopener">alertes officielles (MeteoAlarm)</a>';
      return '<p><b>En ce moment</b> : ' + l.join(' · ') + '.</p>' + (alerte.length ? '<p class="alerte">Attention : ' + alerte.join(' ; ') + '.</p>' : '')
        + '<p class="note">Prévisions Open-Meteo (CC BY 4.0), pas une autorisation de baignade : le drapeau (vert, orange, rouge) et les consignes du poste de secours font foi ; voir aussi ' + off + '.</p>';
    });
  }
  function repLieu(f, d) {
    var h = '<b>' + E(f.nom) + '</b> · ' + E(f.type) + ((f.wikidata || f.patrimoine_mondial) ? ' · ★ incontournable' : '');
    if (f.histoire && f.histoire.f) h += '<p>' + E(carac(f.histoire.f)) + '</p>';
    if (f.histoire && f.histoire.r) h += '<p>' + E(f.histoire.r) + '</p>';
    if (f.adresse) h += '<p>Adresse : ' + E(f.adresse) + '</p>';
    if (f.horaires) h += '<p>Horaires (OpenStreetMap, à vérifier) : ' + E(heuresFr(f.horaires)) + '</p>';
    if (f.fauteuil) h += '<p>Accès en fauteuil (OpenStreetMap) : ' + ({ oui: 'oui', partiel: 'partiel', non: 'non' }[f.fauteuil] || E(f.fauteuil)) + '.</p>';
    if (f.distance_km) h += '<p>À ' + String(f.distance_km).replace('.', ',') + ' km ' + E(f.direction || '') + ' ' + deV(d.nom) + '.</p>';
    if (f.wikivoyage) h += '<p>Wikivoyage : « ' + E(f.wikivoyage) + ' »</p>';
    if (!f.histoire && !f.horaires && !f.adresse) h += '<p>Nous n’avons pas encore de détails sur ce lieu.</p>';
    return h + '<p><a href="https://www.google.com/maps/search/?api=1&query=' + encodeURIComponent(f.nom + ' ' + d.nom) + '" target="_blank" rel="noopener">Avis et photos</a></p>';
  }
  /* « Que faire avec des enfants à Lyon ? » et « lieux accessibles en fauteuil à Nantes » (29/11/2026) : tirés des lieux
     de la fiche (OpenStreetMap, champ wheelchair pour l'accessibilité). Rien n'est stocké en plus. */
  var ENFANTS = [['Les sorties préférées des enfants', /^(Zoo|Aquarium|Parc d’attractions|Parc aquatique)$/],
    ['Pour se dépenser', /^(Aire de jeux|Patinoire|Piscine|Plage|Plage aménagée|Baignade|Équitation)$/],
    ['Parcs et jardins', /^(Parc|Jardin)$/], ['Musées', /^Musée$/]];
  var RUBR = { voir: 'À voir', manger: 'Manger et boire', dormir: 'Dormir', faire: 'Activités', acheter: 'Shopping', bouger: 'Se déplacer', sante: 'Santé', alentours: 'Aux alentours' };
  function thematique(q, d, L) {
    var n = ' ' + norm(q) + ' ', h = '';
    function ligne(f) { return '<b>' + E(f.nom) + '</b>, ' + E((f.type || '').toLowerCase()) + (f.rubrique === 'alentours' && f.distance_km ? ', ' + virg(f.distance_km) + ' km ' + E(f.direction || '') : '') + (f.fauteuil === 'oui' ? ' ♿' : ''); }
    if (/ (enfants?|en famille|famille|familial|bebes?|kids|ados|adolescents?|aires? de jeux|jeux pour) /.test(n)) {
      var vus = {}, tot = 0;
      ENFANTS.forEach(function (g) {
        var l = (L || []).filter(function (f) { var k = norm(f.nom); if (!g[1].test(f.type || '') || vus[k]) return false; vus[k] = 1; return true; })
          .sort(function (a, b) { return (b.wikidata ? 1 : 0) - (a.wikidata ? 1 : 0) || (a.distance_km || 0) - (b.distance_km || 0); });
        if (l.length) { tot += l.length; h += '<p><b>' + g[0] + '</b> (' + l.length + ')</p>' + liste(l.slice(0, 6), ligne); }
      });
      var gl = (L || []).filter(function (f) { return f.type === 'Glacier' && f.rubrique === 'manger'; });
      if (gl.length) h += '<p><b>Une glace pour finir</b></p>' + liste(gl.slice(0, 3), ligne);
      if (!tot) return manque(d, 'les sorties pour les enfants (zoos, aires de jeux, parcs, piscines)');
      return 'Avec des enfants ' + aV(d.nom) + ', ' + cpt(tot, 'idée de sortie recensée', 'idées de sortie recensées') + ' par OpenStreetMap :' + h
        + '<p class="note">Horaires et tarifs à vérifier sur place. ♿ = accessible en fauteuil.</p>' + lien(d, 'faire', 'Voir toutes les activités');
    }
    // 02/01/2027 (séance de 7 h 15, Regard du voyageur « vacances de neige ») : « stations de ski près de Grenoble ? », « où skier autour
    // d'Innsbruck ? » : stations de ski de la fiche et des alentours (OpenStreetMap landuse=winter_sports, déjà collectées), 0 octet
    if (/ (stations? de ski|domaines? skiables?|skier|faire du ski|du ski|pistes? de ski|sports? d hiver|snowboard|ski de fond|ski alpin|luge) /.test(n)) {
      var sk = (L || []).filter(function (f) { return f.type === 'Station de ski'; }).sort(function (x, y) { return (x.distance_km || 0) - (y.distance_km || 0); });
      var vu = {}; sk = sk.filter(function (f) { var k = norm(f.nom); if (vu[k]) return false; vu[k] = 1; return true; });
      if (!sk.length) return 'Aucune station de ski n’est recensée ' + aV(d.nom) + ' ni dans ses alentours par OpenStreetMap' + (d.lat != null && Math.abs(d.lat) < 30 ? ' (ville des tropiques : en dehors des hautes montagnes, il n’y en a presque jamais)' : '') + '.' + lien(d, 'faire', 'Voir les activités');
      return 'Stations de ski ' + aV(d.nom) + (sk.some(function (f) { return f.rubrique === 'alentours'; }) ? ' et dans ses alentours' : '') + ' d’après OpenStreetMap (' + sk.length + ') :'
        + liste(sk.slice(0, 10), function (f) { return '<b>' + E(f.nom) + '</b>' + (f.distance_km ? ', à ' + virg(f.distance_km) + ' km' + (f.direction ? ' ' + E(f.direction) : '') : '') + (f.site ? ' · <a href="' + E(f.site) + '" rel="noopener" target="_blank">site</a>' : ''); })
        + '<p>Pour la neige, demandez « météo ' + aV(d.nom) + ' en février » (climat de la fiche) ; la hauteur de neige et l’ouverture des pistes se lisent sur le site de chaque station.</p>'
        + '<p class="note">Domaines skiables signalés par les contributeurs d’OpenStreetMap (ODbL) ; distances à vol d’oiseau depuis le centre.</p>' + lien(d, 'faire', 'Voir les activités');
    }
    // 02/01/2027 (Regard du voyageur : belvédères et coucher de soleil) : « où voir Lisbonne d'en haut ? », « plus belle vue sur Prague »,
    // « où regarder le coucher de soleil à Porto ? » : belvédères de la fiche (OpenStreetMap tourism=viewpoint) + heure du coucher calculée (0 octet)
    if (/ (belvederes?|miradouros?|miradors?|points? de vue|panoramas?|panoramiques?|(plus )?belles? vues?|vue (sur|d ensemble|imprenable)|d en haut|vue de haut|rooftops?|viewpoints?) /.test(n)
        || (/ (coucher|lever) (du|de) soleil /.test(n) && / (ou |endroits?|meilleurs?|spots?|lieux?|regarder|admirer|voir le) /.test(n))) {
      var bv = (L || []).filter(function (f) { return f.type === 'Belvédère'; }).sort(function (x, y) { return (x.rubrique === 'alentours') - (y.rubrique === 'alentours') || (x.distance_km || 0) - (y.distance_km || 0); });  // ville d'abord, alentours (Sintra) ensuite
      var hauts = (L || []).filter(function (f) { return f.type !== 'Belvédère' && /(^| )(tour|torre|tower|turm|wieza|vez|observatoire|colline|mont|monte|hill|butte|castelo|chateau|château)( |$)/i.test(norm(f.nom)) && /^(voir|alentours)$/.test(f.rubrique); });
      if (!bv.length && !hauts.length) return manque(d, 'les belvédères et points de vue');
      var sl = '';
      try { sl = d.lat != null && d.fuseau ? '<p>' + soleil(d, -1, '') + '</p>' : ''; } catch (e) { sl = ''; }
      return 'Belvédères et points de vue ' + aV(d.nom) + ' d’après OpenStreetMap :' + (bv.length ? '<p><b>Belvédères</b> (' + bv.length + ')</p>' + liste(bv.slice(0, 10), ligne) : '')
        + (hauts.length ? '<p><b>À voir d’en haut aussi</b> (tours, collines, châteaux)</p>' + liste(hauts.slice(0, 5), ligne) : '') + sl
        + '<p class="note">Belvédères signalés par les contributeurs d’OpenStreetMap (ODbL) ; accès et horaires à vérifier sur place, surtout le soir.</p>' + lien(d, 'lieux', 'Voir les lieux sur la carte de la fiche');
    }
    if (/ (gratuite?s?|gratos|sans payer|entree libre|free) /.test(n) && / (musees?|visites?|visiter|voir|faire|sorties?|monuments?|activites?|que faire) /.test(n)) {
      var gr = (L || []).filter(function (f) { return f.payant === 'non' && /^(voir|faire|alentours)$/.test(f.rubrique); });
      var pay = (L || []).filter(function (f) { return f.payant === 'oui' && /^(voir|faire)$/.test(f.rubrique); }).length;
      var parcs = (L || []).filter(function (f) { return !f.payant && /^(Parc|Jardin|Belvédère|Plage)$/.test(f.type) && f.rubrique !== 'alentours'; });
      if (gr.length) h += '<p><b>Signalés gratuits</b> (' + gr.length + ')</p>' + liste(gr.slice(0, 10), ligne);
      if (parcs.length) h += '<p><b>Généralement en accès libre</b> : parcs, jardins, belvédères et plages (' + parcs.length + ')</p>' + liste(parcs.slice(0, 6), ligne);
      // 02/01/2027 (séance de 12 h 15, idée nouvelle « musées gratuits et jours de gratuité ») : règles nationales connues (0 octet)
      var gp = GRATUITE_PAYS[d.cc] ? '<p>🎟️ <b>Jours et publics gratuits</b> (' + E(d.pays || '') + ') : ' + GRATUITE_PAYS[d.cc] + '</p>' : '';
      if (!h && !gp) return manque(d, 'les visites gratuites');
      return 'Visites et sorties gratuites ' + aV(d.nom) + (h ? ' d’après OpenStreetMap' + (pay ? ' (' + cpt(pay, 'autre lieu est signalé payant', 'autres lieux sont signalés payants') + ')' : '') : '') + ' :' + gp + h
        + '<p class="note">Gratuité déclarée par les contributeurs d’OpenStreetMap : elle peut ne concerner que les collections permanentes ou certains jours. Règles nationales générales, qui changent parfois et ont des exceptions : à vérifier sur le site du musée avant de partir.</p>';
    }
    if (/ (fauteuils?|handicap|handicapes?|pmr|mobilite reduite|personnes a mobilite|accessibles? aux? (personnes|handicap)) /.test(n)) {
      var ok = (L || []).filter(function (f) { return f.fauteuil === 'oui'; }), part = (L || []).filter(function (f) { return f.fauteuil === 'partiel'; });
      if (!ok.length && !part.length) return 'Aucun lieu de la fiche ' + deV(d.nom) + ' n’est encore signalé accessible en fauteuil dans OpenStreetMap. Cette information est ajoutée lieu par lieu par les contributeurs : renseignez-vous auprès de chaque lieu.' + lien(d);
      var veut = /(manger|restaurant|resto|cafe|bar )/.test(n) ? 'manger' : /(dormir|hotel|loger|hebergement)/.test(n) ? 'dormir' : /(voir|visiter|musee|monument)/.test(n) ? 'voir' : '';
      Object.keys(RUBR).forEach(function (r) {
        if (veut && r !== veut) return;
        var l = ok.concat(part).filter(function (f) { return f.rubrique === r; });
        if (l.length) h += '<p><b>' + RUBR[r] + '</b> (' + l.length + ')</p>' + liste(l.slice(0, 8), function (f) { return ligne(f) + (f.fauteuil === 'partiel' ? ' (accès partiel)' : ''); });
      });
      if (!h) return 'Aucun lieu de ce type n’est signalé accessible en fauteuil ' + aV(d.nom) + ' dans OpenStreetMap, mais ' + cpt(ok.length + part.length, 'autre lieu l’est', 'autres lieux le sont') + ' (entièrement ou en partie) : demandez « lieux accessibles en fauteuil ' + aV(d.nom) + ' ».' + lien(d);
      return 'Lieux signalés accessibles en fauteuil ' + aV(d.nom) + ' (' + cpt(ok.length, 'lieu', 'lieux') + (part.length ? ', plus ' + cpt(part.length, 'partiellement accessible', 'partiellement accessibles') : '') + ', d’après OpenStreetMap) :' + h
        + '<p class="note">Information déclarée par les contributeurs d’OpenStreetMap, à confirmer auprès du lieu avant de vous déplacer.</p>';
    }
    return '';
  }
  /* « Toilettes publiques à Lyon », « toilettes près de la tour Eiffel », « où boire de l’eau potable à Rome » (30/11/2026) :
     les plus proches du centre (ou du lieu nommé) parmi celles de la fiche (OpenStreetMap), avec gratuité, accès en fauteuil et table à langer. */
  function commodites(q, d, f) {
    var n = ' ' + norm(q) + ' ', eau = !/ robinet /.test(n) && (/ (fontaines? (a eau|d eau|publiques?|pour boire)|points? d eau|gourdes?|(ou|trouver) (boire )?de l eau) /.test(n) || (/ eau potable /.test(n) && / (ou|pres|proche|proches|autour|trouver) /.test(n)));
    if (!eau && !/ (toilettes?|wc|w c|sanitaires?|pipi|urinoirs?|table a langer|changer (un|mon|le) bebe) /.test(n)) return '';
    var cle = eau ? 'eau_potable' : 'toilettes', l = (d[cle] || []).slice(), quoi = eau ? 'point d’eau potable' : 'toilettes publiques';
    if (!l.length) return 'Aucun ' + (eau ? 'point d’eau potable' : 'lieu de toilettes publiques') + ' n’est encore recensé ' + aV(d.nom) + ' dans OpenStreetMap (ou les robots ne sont pas encore passés). Les gares, centres commerciaux et musées en ont généralement.' + lien(d);
    var o = f && f.lat != null ? f : d, de = f && f.lat != null ? 'de ' + E(f.nom) : 'du centre ' + deV(d.nom);
    l.forEach(function (x) { x._d = distKm(o.lat, o.lon, x.lat, x.lon); });
    var bebe = / (table a langer|changer (un|mon|le) bebe|bebes?) /.test(n), grat = / (gratuite?s?|sans payer) /.test(n), pmr = / (fauteuils?|handicap|pmr|accessibles?) /.test(n);
    var filtre = l.filter(function (x) { return (!bebe || x.table_a_langer === 'oui') && (!grat || x.payant === 'non') && (!pmr || x.fauteuil === 'oui'); });
    var note = '';
    if (filtre.length) l = filtre; else if (bebe || grat || pmr) note = '<p>Aucune n’est signalée ' + (bebe ? 'avec table à langer' : grat ? 'gratuite' : 'accessible en fauteuil') + ' parmi celles que nous connaissons : voici les plus proches.</p>';
    l.sort(function (a, b) { return a._d - b._d; });
    var h = (eau ? 'Points d’eau potable' : 'Toilettes publiques') + ' les plus proches ' + de + ' (' + cpt(d['nb_' + cle] || l.length, 'recensé' + (eau ? '' : 'e'), 'recensé' + (eau ? 's' : 'es')) + ' ' + aV(d.nom) + ') :' + note
      + liste(l.slice(0, 6), function (x) {
        var m = x._d < 1 ? Math.max(10, Math.round(x._d * 100) * 10) + ' m' : virg(Math.round(x._d * 10) / 10) + ' km', det = [];
        if (x.payant === 'non') det.push('gratuit'); else if (x.payant === 'oui') det.push('payant');
        if (x.fauteuil === 'oui') det.push('accessible en fauteuil'); else if (x.fauteuil === 'partiel') det.push('accès partiel en fauteuil');
        if (x.table_a_langer === 'oui') det.push('table à langer');
        if (x.horaires) det.push(x.horaires === '24/7' ? 'ouvert 24 h/24' : 'horaires : ' + E(x.horaires));
        return '<b>' + (x.nom ? E(x.nom) : m) + '</b>' + (x.nom ? ', ' + m : '') + ' à vol d’oiseau' + (det.length ? ' (' + det.join(', ') + ')' : '')
          + ' · <a href="https://www.openstreetmap.org/?mlat=' + x.lat + '&mlon=' + x.lon + '#map=19/' + x.lat + '/' + x.lon + '" target="_blank" rel="noopener">voir sur la carte</a>';
      });
    return h + '<p class="note">Source : OpenStreetMap (contributeurs, ODbL). Ouverture et propreté à vérifier sur place.</p>';
  }
  /* Nouvelles rubriques voyageurs (15/12/2026, OpenStreetMap ODbL et Wikidata CC0) : « restaurant végétarien / vegan à X »,
     « hôtel acceptant les chiens à X », « parc à chiens à X », « dormir pas cher à X », « manger pas cher à X »,
     « parcs naturels régionaux / réserves naturelles près de X ». Données de la fiche, triées par distance. */
  /* Carte « taxi » (31/12/2026, Regard du voyageur : voyageurs sourds ou malentendants, et tous ceux qui ne parlent pas la langue) :
     « montrer l'adresse de mon hôtel au taxi », « dire au chauffeur d'aller à la gare » : une carte en gros caractères à montrer
     au chauffeur (nom du lieu, adresse telle qu'écrite dans OpenStreetMap, donc dans la langue du pays, ville, coordonnées)
     et une phrase toute faite dans la langue du pays. Rien à télécharger de plus. */
  var TAXI_PH = { 'anglais': 'Please take me to this address.', 'espagnol': 'Por favor, lléveme a esta dirección.', 'catalan': 'Si us plau, porti’m a aquesta adreça.',
    'italien': 'Mi porti a questo indirizzo, per favore.', 'allemand': 'Bitte bringen Sie mich zu dieser Adresse.', 'portugais': 'Por favor, leve-me a este endereço.',
    'néerlandais': 'Breng me alstublieft naar dit adres.', 'japonais': 'この住所までお願いします。', 'chinois': '请带我去这个地址。', 'mandarin': '请带我去这个地址。',
    'coréen': '이 주소로 가 주세요.', 'russe': 'Отвезите меня, пожалуйста, по этому адресу.', 'turc': 'Lütfen beni bu adrese götürün.', 'grec': 'Παρακαλώ, πηγαίνετέ με σε αυτή τη διεύθυνση.',
    'arabe': 'من فضلك، خذني إلى هذا العنوان.', 'polonais': 'Proszę mnie zawieźć pod ten adres.', 'vietnamien': 'Làm ơn đưa tôi đến địa chỉ này.', 'hindi': 'कृपया मुझे इस पते पर ले चलिए।',
    'thaï': 'กรุณาพาไปที่อยู่นี้', 'indonésien': 'Tolong antar saya ke alamat ini.', 'malais': 'Tolong bawa saya ke alamat ini.', 'tchèque': 'Odvezte mě prosím na tuto adresu.',
    'hongrois': 'Kérem, vigyen el erre a címre.', 'roumain': 'Vă rog să mă duceți la această adresă.', 'suédois': 'Kan du köra mig till den här adressen, tack.', 'croate': 'Molim vas, odvezite me na ovu adresu.' };
  // « Garder dans Mon carnet » (31/12/2026) : la carte taxi est copiée dans le carnet (localStorage « dme-carnet », liste « cartes »,
  // 20 au plus), affichée par la page Mon carnet, lisible sans réseau
  document.addEventListener('click', function (ev) {
    var b = ev.target && ev.target.closest ? ev.target.closest('.q-garder-taxi, .q-garder') : null;
    if (!b) return;
    var html = '';
    if (b.classList.contains('q-garder-taxi')) { var c0 = b.parentNode && b.parentNode.previousElementSibling; html = c0 && c0.classList.contains('q-taxi') ? c0.outerHTML : ''; }
    else {  // toute autre réponse de la boîte : la réponse entière, sans ses boutons
      var w = b.closest('.q-texte'); if (w) { var k = w.cloneNode(true); k.querySelectorAll('.q-btn, .q-ia-rep, button').forEach(function (x) { var pp = x.closest('p.note'); (pp && pp.querySelector('.q-btn') ? pp : x).remove(); }); html = k.innerHTML; }
    }
    if (!html) return;
    try {
      var c = JSON.parse(localStorage.getItem('dme-carnet') || '{}') || {};
      c.cartes = (c.cartes || []).filter(function (x) { return x.titre !== b.getAttribute('data-titre'); });
      c.cartes.unshift({ titre: b.getAttribute('data-titre'), html: html, date: new Date().toISOString().slice(0, 10) });
      c.cartes = c.cartes.slice(0, 20);
      localStorage.setItem('dme-carnet', JSON.stringify(c));
      b.textContent = b.classList.contains('q-garder') ? '✅ Gardée dans Mon carnet' : '✅ Gardée dans Mon carnet'; b.disabled = true;
    } catch (e) { b.textContent = 'Impossible de garder la carte sur cet appareil'; }
  });
  /* 31/12/2026 (4e séance, Regard du voyageur « Voyager avec un traitement médical ») : « puis-je emporter mes médicaments
     au Japon ? », « voyager avec de l'insuline à Rome ». Aucune source ouverte ne donne les règles de chaque pays : règles
     générales sûres + certificat Schengen (art. 75 de la convention d'application) dans l'espace Schengen + renvoi vers la
     fiche officielle du pays. 0 octet de données. */
  var SCHENGEN = ' AT BE BG HR CZ DK EE FI FR DE GR HU IS IT LV LI LT LU MT NL NO PL PT RO SK SI ES SE CH ';
  // 01/01/2027 (Regard du voyageur, idée nouvelle « Voyager pendant le ramadan ») : dates du ramadan et de l'Aïd el-Fitr
  // calculées dans le navigateur (calendrier hégirien Umm al-Qura d'Intl, à un jour près selon l'observation de la lune),
  // usages pour le voyageur dans les pays à majorité musulmane ; 0 octet de données.
  var PAYS_MUSULMANS = ' MA DZ TN LY EG SD MR SN ML NE TD SO DJ KM GM GN SL BF SA AE QA BH KW OM YE JO SY IQ PS TR IR AF PK BD MV ID MY BN UZ KZ KG TJ TM AZ AL XK ';
  function moisHegire(an) {
    var f; try { f = new Intl.DateTimeFormat('en-u-ca-islamic-umalqura', { year: 'numeric', month: 'numeric', day: 'numeric' }); } catch (e) { return null; }
    var r = { deb: null, fin: null };
    for (var t = Date.UTC(an, 0, 1); t < Date.UTC(an + 1, 0, 1); t += 864e5) {
      var p = f.formatToParts(new Date(t + 432e5)), m = 0, j = 0;
      p.forEach(function (x) { if (x.type === 'month') m = +x.value; if (x.type === 'day') j = +x.value; });
      if (m === 9 && j === 1 && !r.deb) r.deb = new Date(t);
      if (m === 10 && j === 1 && r.deb && !r.fin) r.fin = new Date(t);
    }
    return r.deb ? r : null;
  }
  /* 02/01/2027 (séance de 9 h 15, idée nouvelle « pèlerinages et grandes fêtes religieuses », 1re partie) : « quand a lieu le hajj ? »,
     « Tabaski à Dakar », « Aïd al-Adha à Istanbul » : 8 à 13 dhou al-hijja calculés par le calendrier Umm al-Qura du navigateur
     (0 octet) ; effets pour le voyageur (La Mecque, fêtes de plusieurs jours, transports pleins). */
  var ADHA_NOM = { SN: 'Tabaski', ML: 'Tabaski', GN: 'Tabaski', BF: 'Tabaski', NE: 'Tabaski', GM: 'Tabaski', MR: 'Tabaski', CI: 'Tabaski', CM: 'Tabaski', TD: 'Tabaski',
    TR: 'Kurban Bayramı', ID: 'Idul Adha', MY: 'Hari Raya Haji', BN: 'Hari Raya Haji', MA: 'Aïd el-Kébir', DZ: 'Aïd el-Kébir', TN: 'Aïd el-Kébir', BD: 'Eid ul-Adha', PK: 'Eid ul-Adha' };
  function dhouHijja(an) {  // 8 dhou al-hijja (début du hajj) et 10 (Aïd al-Adha) de l'année grégorienne an
    var f; try { f = new Intl.DateTimeFormat('en-u-ca-islamic-umalqura', { month: 'numeric', day: 'numeric' }); } catch (e) { return null; }
    var r = { hajj: null, aid: null };
    for (var t = Date.UTC(an, 0, 1); t < Date.UTC(an + 1, 0, 1); t += 864e5) {
      var p = f.formatToParts(new Date(t + 432e5)), m = 0, j = 0;
      p.forEach(function (x) { if (x.type === 'month') m = +x.value; if (x.type === 'day') j = +x.value; });
      if (m === 12 && j === 8 && !r.hajj) r.hajj = new Date(t);
      if (m === 12 && j === 10 && !r.aid) r.aid = new Date(t);
    }
    return r.aid ? r : null;
  }
  function hajjQ(q0, d) {
    var q = ' ' + norm(q0) + ' ';
    if (!d || !/ (hajj|hadj|haj|pelerinage a la mecque|grand pelerinage|aid al adha|aid el adha|aid el kebir|aid el kabir|eid al adha|eid ul adha|tabaski|kurban bayram\S*|kurban|fete du sacrifice|fete du mouton|idul adha|hari raya haji) /.test(q)) return '';
    var ma = q.match(/ (20\d\d) /), an = ma ? +ma[1] : new Date().getFullYear(), r = dhouHijja(an);
    if (!ma && r && r.aid.getTime() + 4 * 864e5 < Date.now()) { an += 1; r = dhouHijja(an); }
    if (!r) return '';
    var fmt = function (x) { return x ? x.toLocaleDateString('fr-FR', { weekday: 'long', day: 'numeric', month: 'long', year: 'numeric', timeZone: 'UTC' }) : '?'; };
    var fin = r.hajj ? new Date(r.hajj.getTime() + 5 * 864e5) : null, mus = PAYS_MUSULMANS.indexOf(' ' + (d.cc || '') + ' ') >= 0 || ADHA_NOM[d.cc];
    var nom = ADHA_NOM[d.cc] ? ADHA_NOM[d.cc] + ' (Aïd al-Adha)' : 'Aïd al-Adha (fête du Sacrifice)';
    var pel = / (hajj|hadj|haj|pelerinage a la mecque|grand pelerinage) /.test(q), tH = '<b>Hajj ' + an + '</b> (grand pèlerinage à La Mecque) : du <b>' + fmt(r.hajj) + '</b> au ' + fmt(fin) + ' environ', tA = '<b>' + E(nom) + ' ' + an + '</b> : le <b>' + fmt(r.aid) + '</b>';
    var h = '<p>' + (pel ? tH + ' ; ' + tA : tA + ' ; ' + tH) + '. Les dates réelles peuvent varier d’un jour selon le pays et l’observation de la lune.</p>';
    if (d.cc === 'SA') h += '<p>' + E(d.nom) + ' (Arabie saoudite) : La Mecque est interdite aux non-musulmans toute l’année ; pendant le hajj, l’accès à La Mecque et aux lieux saints est réservé aux pèlerins munis d’un permis, et Djeddah comme Médine sont pleines : évitez ces semaines pour un voyage touristique.</p>';
    else if (mus) h += '<p>' + E(d.nom) + ' (' + E(d.pays) + ') : l’' + E(nom) + ' est un jour férié, souvent de plusieurs jours : retours en famille, gares routières, trains et avions pleins, prix en hausse, beaucoup de commerces et d’administrations fermés ; réservez tôt et prévoyez des espèces.</p>';
    else h += '<p>À ' + E(d.nom) + ' (' + E(d.pays) + '), la fête change peu la vie du voyageur ; vols vers l’Arabie saoudite et le Moyen-Orient plus chargés et plus chers autour de ces dates.</p>';
    return h + '<p class="note">Dates calculées par votre navigateur (calendrier hégirien Umm al-Qura) ; usages résumés par Dix Mille Escales, à titre indicatif.</p>' + lien(d);
  }
  /* 02/01/2027 (séance de 10 h 30, « pèlerinages et grandes fêtes religieuses », 2e partie) : Lourdes, Compostelle (année sainte
     calculée : 25 juillet un dimanche), Fátima, Guadalupe, Częstochowa, Kumbh Mela (Nashik-Trimbakeshwar 2027, calendrier annoncé
     par le gouvernement du Maharashtra en juin 2025). 0 octet de données : dates fixes ou calculées par le navigateur. */
  var PELE = [
    { re: / (lourdes) /, t: function (an) { return '<b>Lourdes</b> : saison des pèlerinages d’avril à fin octobre ; grandes affluences le <b>11 février</b> (fête de Notre-Dame de Lourdes), à la mi-mai (pèlerinage militaire international), autour du <b>15 août</b> (Assomption, pèlerinage national) et en septembre-octobre (Rosaire). Lourdes est la 2e ville hôtelière de France après Paris : hôtels complets ces jours-là, mais beaucoup fermés de novembre à mars.'; } },
    { re: / (compostelle|compostela|santiago de compostela|saint jacques de compostelle|camino|chemin de saint jacques|annee sainte|annee jacquaire|jacquaire|xacobeo|credencial|compostela) /, t: function (an) {
        var saint = function (y) { return new Date(Date.UTC(y, 6, 25)).getUTCDay() === 0; }, pro = an; while (!saint(pro)) pro++;
        return '<b>Saint-Jacques-de-Compostelle</b> : fête de saint Jacques le <b>25 juillet</b> (feu d’artifice la veille au soir) ; affluence maximale de juin à septembre sur le chemin et dans la ville. ' + (saint(an) ? '<b>' + an + ' est une année sainte (jacquaire)</b> : le 25 juillet tombe un dimanche, la Porte sainte de la cathédrale est ouverte toute l’année et les pèlerins sont bien plus nombreux ; réservez les hébergements du chemin très tôt.' : 'Prochaine année sainte (jacquaire, 25 juillet un dimanche) : <b>' + pro + '</b>.') + ' La « Compostela » est remise au bureau des pèlerins à qui a fait au moins les 100 derniers kilomètres à pied (200 à vélo), tampons de la crédenciale à l’appui.'; } },
    { re: / (fatima) /, t: function () { return '<b>Fátima</b> : grands pèlerinages les <b>12 et 13 mai</b> et les <b>12 et 13 octobre</b> (plusieurs centaines de milliers de pèlerins, procession aux chandelles le 12 au soir), plus petits le 13 de chaque mois de mai à octobre ; hôtels complets et routes encombrées ces jours-là.'; } },
    { re: / (guadalupe|tepeyac|virgen de guadalupe) /, t: function () { return '<b>Basilique de Guadalupe (Mexico)</b> : fête de la Vierge de Guadalupe le <b>12 décembre</b> ; des millions de pèlerins du 10 au 12 décembre, souvent à pied depuis tout le pays : quartier de la basilique noir de monde, rues fermées, métro (ligne 6, La Villa-Basílica) saturé.'; } },
    { re: / (czestochowa|jasna gora|vierge noire) /, t: function () { return '<b>Częstochowa (Jasna Góra)</b> : grandes fêtes le <b>15 août</b> (Assomption) et le <b>26 août</b> (Notre-Dame de Częstochowa) ; en août arrivent des pèlerinages à pied venus de toute la Pologne (celui de Varsovie marche 9 jours) : hébergements complets.'; } },
    { re: / (kumbh|kumbha|kumbh mela|simhastha|maha kumbh|ardh kumbh) /, t: function (an) { return '<b>Kumbh Mela</b> : plus grand rassemblement religieux du monde, tour à tour à Prayagraj, Haridwar, Nashik-Trimbakeshwar et Ujjain (le dernier Maha Kumbh a eu lieu à Prayagraj en 2025). <b>Simhastha Kumbh de Nashik-Trimbakeshwar</b> : ouvert le 31 octobre 2026 (lever du drapeau), bains principaux (Amrit Snan) les <b>2 août</b>, <b>31 août</b> et <b>11 septembre 2027</b> à Nashik (12 septembre à Trimbakeshwar), clôture prévue le 24 juillet 2028 (calendrier annoncé par le gouvernement du Maharashtra en juin 2025, à revérifier). Les jours de bain, des millions de personnes : trains et bus pris d’assaut, accès aux ghats filtrés, hôtels hors de prix.'; } }
  ];
  function pelerinageQ(q0, d) {
    var q = ' ' + norm(q0) + ' ', n = ' ' + norm((d && d.nom) || '') + ' ';
    var parle = / (pelerinage\S*|pelerin\S*|sanctuaire|procession\S*|kumbh|simhastha|annee sainte|annee jacquaire|jacquaire|xacobeo|camino|compostela|credencial|jasna gora) /.test(q);
    if (!d || !parle) return '';
    var ma = q.match(/ (20\d\d) /), an = ma ? +ma[1] : new Date().getFullYear(), h = '';
    PELE.forEach(function (x) { if (!h && (x.re.test(q) || x.re.test(n))) h = x.t(an); });
    if (!h) return '';
    return '<p>' + h + '</p><p class="note">Dates fixes du calendrier religieux (ou calculées par votre navigateur) ; usages résumés par Dix Mille Escales, à titre indicatif : vérifiez le programme auprès du sanctuaire.</p>' + lien(d);
  }
  function ramadanQ(q0, d) {
    var q = ' ' + norm(q0) + ' ';
    if (!/ (ramadan|ramadhan|ramazan|aid el fitr|aid al fitr|eid|iftar|jeune musulman) /.test(q)) return '';
    var ma = q.match(/ (20\d\d) /), an = ma ? +ma[1] : new Date().getFullYear(), r = moisHegire(an);
    if (!ma && r && r.fin && r.fin < new Date()) { an += 1; r = moisHegire(an); }
    if (!r) return '';
    var fmt = function (x) { return x ? x.toLocaleDateString('fr-FR', { weekday: 'long', day: 'numeric', month: 'long', year: 'numeric', timeZone: 'UTC' }) : '?'; };
    var veille = r.fin ? new Date(r.fin.getTime() - 864e5) : null, mus = PAYS_MUSULMANS.indexOf(' ' + (d.cc || '') + ' ') >= 0;
    return '<p><b>Ramadan ' + an + '</b> : du <b>' + fmt(r.deb) + '</b> au <b>' + fmt(veille) + '</b> environ ; <b>Aïd el-Fitr</b> (fin du jeûne) le ' + fmt(r.fin) + '. Les dates réelles peuvent varier d’un jour selon le pays et l’observation de la lune.</p>'
      + (mus ? '<p>' + E(d.nom) + ' (' + E(d.pays) + ') pendant le ramadan :</p><ul>'
        + '<li>Du lever au coucher du soleil, beaucoup d’habitants ne mangent ni ne boivent : évitez de manger, boire ou fumer <b>en public</b> dans la journée (c’est mal vu, et interdit par la loi dans certains pays) ; hôtels et restaurants pour touristes restent en général ouverts.</li>'
        + '<li>Horaires réduits pour les administrations, boutiques et musées ; restaurants souvent fermés à midi, très animés après la rupture du jeûne (<b>iftar</b>, au coucher du soleil) et tard le soir.</li>'
        + '<li>L’<b>Aïd el-Fitr</b> est un jour férié de plusieurs jours : transports et hébergements pleins, beaucoup de commerces fermés ; réservez tôt.</li>'
        + '<li>Vente d’alcool parfois suspendue ou limitée pendant tout le mois.</li></ul>'
        : '<p>À ' + E(d.nom) + ' (' + E(d.pays) + '), le ramadan change peu la vie quotidienne du voyageur ; les quartiers et restaurants de tradition musulmane vivent surtout le soir, après l’iftar.</p>')
      + '<p>Heure du coucher du soleil (rupture du jeûne) : demandez « coucher du soleil ' + aV(d.nom) + ' le ' + (r.deb ? r.deb.getUTCDate() + ' ' + r.deb.toLocaleDateString('fr-FR', { month: 'long', timeZone: 'UTC' }) : '…') + ' ».</p>'
      + '<p class="note">Dates calculées par votre navigateur (calendrier hégirien Umm al-Qura) ; usages résumés par Dix Mille Escales, à titre indicatif. Voir aussi les Conseils aux voyageurs du ministère des Affaires étrangères.</p>';
  }
  // 01/01/2027 (3e séance, Regard du voyageur, idée nouvelle « Voyager pendant le Nouvel An lunaire ») : date du Nouvel An chinois
  // (Chunjie), du Têt ou du Seollal de l'année citée, calculée par le calendrier chinois (ou coréen « dangi ») intégré au navigateur,
  // et ce qu'il change pour le voyageur (transports pleins, commerces fermés) ; 0 octet.
  var PAYS_LUNAIRE = { CN: 'Nouvel An chinois (fête du Printemps, Chunjie)', TW: 'Nouvel An lunaire (Chunjie)', HK: 'Nouvel An lunaire', MO: 'Nouvel An lunaire',
    SG: 'Nouvel An chinois', MY: 'Nouvel An chinois', VN: 'Têt (Tết Nguyên Đán)', KR: 'Seollal (Nouvel An lunaire coréen)', ID: 'Imlek (Nouvel An chinois)', BN: 'Nouvel An chinois', PH: 'Nouvel An chinois' };
  function nouvelAnLunaire(an, cal) {
    var f; try { f = new Intl.DateTimeFormat('en-u-ca-' + cal, { month: 'numeric', day: 'numeric', timeZone: 'UTC' }); } catch (e) { return null; }
    for (var t = Date.UTC(an, 0, 15); t < Date.UTC(an, 1, 25); t += 864e5) {
      var p = f.formatToParts(new Date(t)), m = '', j = '';
      p.forEach(function (x) { if (x.type === 'month') m = x.value; if (x.type === 'day') j = x.value; });
      if (m === '1' && j === '1') return new Date(t);
    }
    return null;
  }
  // 01/01/2027 (3e séance, idée « Fêtes qui changent le voyage ») : fêtes à date fixe qui remplissent trains et hôtels
  // (Semaine d'or au Japon et en Chine, Nouvel An bouddhiste d'avril en Asie du Sud-Est) ; 0 octet.
  var FETES_VOYAGE = [
    { re: /(golden week|semaine d or)/, cc: 'JP', nom: 'Golden Week (« Semaine d’or »)', deb: [4, 29], fin: [5, 5], txt: 'quatre jours fériés rapprochés (jour de Shōwa, de la Constitution, de la Verdure, des Enfants) : les Japonais partent en masse ; shinkansen, avions et hôtels pleins et plus chers, sites célèbres (Kyoto, Nara, Hakone) bondés. Réservez des mois à l’avance ou évitez ces dates.' },
    { re: /(golden week|semaine d or|fete nationale chinoise|semaine doree)/, cc: 'CN', nom: 'Semaine d’or de la fête nationale', deb: [10, 1], fin: [10, 7], txt: 'sept jours de congé national : des centaines de millions de voyages en Chine ; trains à grande vitesse complets (billets ouverts 15 jours avant), Grande Muraille, Cité interdite et Shanghai (le Bund) saturés, quotas de visiteurs atteints tôt le matin.' },
    { re: /(songkran|nouvel an thai|fete de l eau)/, cc: 'TH', nom: 'Songkran (Nouvel An thaï)', deb: [4, 13], fin: [4, 15], txt: 'grande bataille d’eau dans les rues (Bangkok, et surtout Chiang Mai, parfois toute une semaine) : protégez téléphone et papiers dans une pochette étanche ; beaucoup d’habitants rentrent en province, bus et trains pleins ; routes dangereuses ces jours-là.' },
    { re: /(pi mai|pii mai|nouvel an lao)/, cc: 'LA', nom: 'Pi Mai (Nouvel An lao)', deb: [4, 14], fin: [4, 16], txt: 'fête de l’eau, processions et bains de bouddhas, très vivante à Luang Prabang ; hébergements pleins, réservez.' },
    { re: /(choul chnam|nouvel an khmer)/, cc: 'KH', nom: 'Choul Chnam Thmey (Nouvel An khmer)', deb: [4, 14], fin: [4, 16], txt: 'trois jours fériés : Phnom Penh se vide, Angkor et les provinces se remplissent ; commerces et administrations fermés.' },
    { re: /(thingyan|nouvel an birman)/, cc: 'MM', nom: 'Thingyan (Nouvel An birman)', deb: [4, 13], fin: [4, 16], txt: 'fête de l’eau de plusieurs jours : presque tout ferme (banques, administrations, beaucoup de restaurants).' }];
  function fetesVoyageQ(q0, d) {
    var q = ' ' + norm(q0) + ' ', ma = q.match(/ (20\d\d) /), an = ma ? +ma[1] : new Date().getFullYear();
    var F = FETES_VOYAGE.filter(function (x) { return x.re.test(q); });
    if (!F.length) return '';
    var x = F.filter(function (y) { return y.cc === d.cc; })[0] || F[0];
    if (!ma && new Date(Date.UTC(an, x.fin[0] - 1, x.fin[1])) < new Date()) an += 1;
    var dt = function (m) { return new Date(Date.UTC(an, m[0] - 1, m[1])).toLocaleDateString('fr-FR', { weekday: 'long', day: 'numeric', month: 'long', timeZone: 'UTC' }).replace(/ 1 /, ' 1er '); };
    return '<p><b>' + x.nom + ' ' + an + '</b> : du <b>' + dt(x.deb) + '</b> au <b>' + dt(x.fin) + '</b>' + (x.cc !== d.cc ? ' (' + ({ JP: 'Japon', CN: 'Chine', TH: 'Thaïlande', LA: 'Laos', KH: 'Cambodge', MM: 'Birmanie' })[x.cc] + ')' : '') + '.</p>'
      + '<p>' + (x.cc === d.cc ? 'À ' + E(d.nom) + ' et dans tout le pays : ' : 'Dans ce pays : ') + x.txt + '</p>'
      + '<p>Jours fériés exacts de l’année : demandez « jours fériés ' + aV(d.nom) + ' en ' + an + ' ».</p>'
      + '<p class="note">Dates habituelles de ces fêtes (les jours fériés officiels peuvent être déplacés d’une année à l’autre) ; conseils résumés par Dix Mille Escales, à titre indicatif.</p>';
  }
  /* 01/01/2027 (Regard du voyageur, « Fêtes qui changent le voyage », 2e partie) : Holi et Diwali suivent le calendrier lunaire
     indien, qu'aucun navigateur ne calcule : petite table d'années VÉRIFIÉES sur la liste officielle des jours fériés du
     gouvernement indien (DoPT, O.M. F. No. 12/2/2023-JCA du 16/07/2026, annexe I, Delhi). Ajouter une année seulement après
     vérification sur la liste officielle de cette année-là ; sinon, réponse sans date. 0 octet de données. */
  var FETES_INDE = { 2027: { holi: [3, 23], holika: [3, 22], diwali: [10, 29], naraka: [10, 28] } };
  // 02/01/2027 (Regard du voyageur : cimetières célèbres et lieux de mémoire) : robot_sepultures.py (Wikidata CC0, « lieu de
  // sépulture » P119) : « qui est enterré au Père-Lachaise ? », « où est enterré Chopin à Paris ? », « tombe de Jim Morrison »
  var SEP_Q = / (enterres?|enterrees?|inhumes?|inhumees?|tombe de|tombe d|tombeau|tombeaux|sepultures?|repose (au|a|dans)|reposent) /;  // question de sépulture (02/01/2027)
  var MOTS_SEP = { cimetiere: 1, du: 1, de: 1, des: 1, la: 1, le: 1, les: 1, l: 1, d: 1, et: 1, saint: 0, cemetery: 1, friedhof: 1, cementerio: 1, cimitero: 1, cemiterio: 1 };
  function sepulturesQ(q0, d) {
    var n = ' ' + norm(q0) + ' ';
    if (!/ (enterres?|enterrees?|inhumes?|inhumees?|reposent|repose (au|a|dans|ici)|sepultures?|tombe (de|d)|la tombe|tombes|tombeaux?|cimetieres?|necropoles?|mausolees?|lieux? de memoire|personnalites? (enterrees|inhumees)) /.test(n)) return null;
    if (/ (horaires?|ouverts?|ouverture|fermes?|fermeture|prix|tarifs?|entree|billets?|acces|comment (y )?aller) /.test(n)) return null;  // « horaires du cimetière de Montmartre » : aux lieux
    var S = d.sepultures || [];
    var vie = function (x) { return x.n != null || x.d != null ? ' (' + (x.n != null ? x.n : '?') + '-' + (x.d != null ? x.d : '?') + ')' : ''; };
    var wp = function (x) { return '<a href="https://fr.wikipedia.org/wiki/Special:GoToLinkedPage/frwiki/' + E(x.q) + '" target="_blank" rel="noopener">' + E(x.nom) + '</a>'; };
    var carteL = function (l) { return ' · <a href="https://www.openstreetmap.org/?mlat=' + l.lat + '&mlon=' + l.lon + '#map=17/' + l.lat + '/' + l.lon + '" target="_blank" rel="noopener">voir sur la carte</a>'; };
    var maj = function (t) { return t.charAt(0).toUpperCase() + t.slice(1); };
    var note = '<p class="note">Source : Wikidata (CC0), « lieu de sépulture » des personnalités présentes dans au moins 15 Wikipédia ; emplacement exact de la tombe à demander à l’accueil du cimetière (plans souvent affichés à l’entrée).</p>';
    if (!S.length) return '<p>Aucun lieu de sépulture de personnalité connue n’est relevé ' + aV(d.nom) + ' ni tout près dans Wikidata. Les cimetières de la ville restent visibles sur la carte de la fiche.</p>' + lien(d) + note;
    // une personne citée (nom complet, ou nom de famille d'au moins 4 lettres)
    var trouve = null;
    S.forEach(function (l) { (l.personnes || []).forEach(function (x) {
      if (trouve && trouve.plein) return;
      var nn = norm(x.nom), mots = nn.split(' '), der = mots[mots.length - 1];
      if (n.indexOf(' ' + nn + ' ') >= 0) trouve = { l: l, x: x, plein: true };
      else if (!trouve && der.length >= 4 && n.indexOf(' ' + der + ' ') >= 0 && norm(d.nom).indexOf(der) < 0) trouve = { l: l, x: x };
    }); });
    if (trouve) return '<p><b>' + wp(trouve.x) + '</b>' + vie(trouve.x) + (trouve.x.desc ? ', ' + E(trouve.x.desc) : '') + '. Lieu de sépulture : <b>' + E(maj(trouve.l.nom)) + '</b>' + carteL(trouve.l) + '.</p>' + note;
    // un lieu cité (mots propres de son nom)
    var lc = null;
    S.forEach(function (l) {
      if (lc) return;
      var mots = norm(l.nom).split(' ').filter(function (m) { return m.length >= 3 && !MOTS_SEP[m]; });
      if (mots.length && mots.every(function (m) { return n.indexOf(' ' + m + ' ') >= 0 || n.indexOf(m) >= 0; })) lc = l;
    });
    var un = function (l, k) {
      var ps = l.personnes || [];
      return '<p><b>' + E(maj(l.nom)) + '</b> : ' + cpt(l.nb || ps.length, 'personnalité connue y repose', 'personnalités connues y reposent') + carteL(l) + '</p>'
        + liste(ps.slice(0, k), function (x) { return '<b>' + wp(x) + '</b>' + vie(x) + (x.desc ? ', ' + E(x.desc) : ''); });
    };
    if (lc) return un(lc, 12) + note;
    return '<p>Cimetières et lieux de mémoire ' + deV(d.nom) + ' et tout près (' + cpt(S.length, 'lieu', 'lieux') + ') :</p>' + S.slice(0, 4).map(function (l) { return un(l, 5); }).join('') + note + lien(d, 'sepultures', 'Voir la section « Cimetières et lieux de mémoire » de la fiche');
  }
  // 02/01/2027 (Regard du voyageur : lieux de tournage de films et séries) : robot_tournages.py (Wikidata CC0, « lieu de
  // tournage » P915) : « quels films ont été tournés à Dubrovnik ? », « où a été tourné Amélie Poulain ? », « lieux de tournage à Paris »
  var MOTS_TN = { le: 1, la: 1, les: 1, l: 1, de: 1, du: 1, des: 1, d: 1, et: 1, un: 1, une: 1, the: 1, of: 1, a: 1, en: 1, au: 1 };
  function tournagesQ(q0, d) {
    var n = ' ' + norm(q0) + ' ';
    if (!/ (tournages?|tourne|tournes|tournee|tournees|filme|filmes|filmee|filmees|decors? de (films?|series?|cinema)|films? (cultes?|celebres?|connus?) (a|de|sur|tournes?)|series? tournees?) /.test(n)) return null;
    if (/ (horaires?|ouverts?|prix|tarifs?|billets?|seance|seances|salles? de cinema|cinemas? (ouverts?|pres)) /.test(n)) return null;  // « séances de cinéma » : aux lieux
    var T = d.tournages || [];
    var wp = function (x) { return '<a href="https://fr.wikipedia.org/wiki/Special:GoToLinkedPage/frwiki/' + E(x.q) + '" target="_blank" rel="noopener">' + E(x.nom) + '</a>' + (x.a ? ' (' + x.a + ')' : ''); };
    var carteL = function (l) { return l.ville ? '' : ' · <a href="https://www.openstreetmap.org/?mlat=' + l.lat + '&mlon=' + l.lon + '#map=17/' + l.lat + '/' + l.lon + '" target="_blank" rel="noopener">voir sur la carte</a>'; };
    var maj = function (t) { return t.charAt(0).toUpperCase() + t.slice(1); };
    var nomL = function (l) { return l.ville ? 'Dans la ville même' : maj(l.nom); };
    var note = '<p class="note">Source : Wikidata (CC0), « lieu de tournage » des films et séries présents dans au moins 15 Wikipédia ; les lieux précis (rue, café, château) ne sont connus que pour une partie des œuvres.</p>';
    if (!T.length) return '<p>Aucun lieu de tournage de film ou de série connu n’est relevé ' + aV(d.nom) + ' ni tout près dans Wikidata.</p>' + lien(d) + note;
    // une œuvre citée (titre complet, ou tous ses mots propres d'au moins 4 lettres)
    var tr = null;
    T.forEach(function (l) { (l.oeuvres || []).forEach(function (x) {
      if (tr && tr.plein) return;
      var nn = norm(x.nom), mots = nn.split(' ').filter(function (m) { return m.length >= 4 && !MOTS_TN[m]; });
      if (nn.length >= 3 && n.indexOf(' ' + nn + ' ') >= 0) tr = { x: x, plein: true };
      else if (!tr && mots.length && mots.every(function (m) { return n.indexOf(' ' + m + ' ') >= 0 && norm(d.nom).indexOf(m) < 0; })) tr = { x: x };
    }); });
    if (tr) {
      var ou = T.filter(function (l) { return (l.oeuvres || []).some(function (o) { return o.q === tr.x.q; }); });
      return '<p><b>' + wp(tr.x) + '</b>' + (tr.x.desc ? ', ' + E(tr.x.desc) : '') + '. Tourné ' + aV(d.nom) + ' ou tout près :</p>'
        + liste(ou, function (l) { return '<b>' + E(nomL(l)) + '</b>' + carteL(l); }) + note;
    }
    var un = function (l, k) {
      var os = l.oeuvres || [];
      return '<p><b>' + E(nomL(l)) + '</b> : ' + cpt(l.nb || os.length, 'film ou série connu', 'films ou séries connus') + carteL(l) + '</p>'
        + liste(os.slice(0, k), function (x) { return wp(x) + (x.desc ? ', ' + E(x.desc) : ''); });
    };
    return '<p>Lieux de tournage ' + deV(d.nom) + ' et tout près (' + cpt(T.length, 'lieu', 'lieux') + ') :</p>' + T.slice(0, 4).map(function (l) { return un(l, l.ville ? 8 : 4); }).join('') + note + lien(d, 'tournages', 'Voir la section « Lieux de tournage » de la fiche');
  }
  function indeQ(q0, d) {
    var q = ' ' + norm(q0) + ' ', holi = / (holi|fete des couleurs) /.test(q), diw = / (diwali|deepavali|divali|dipavali|fete des lumieres (en inde|indienne|a )) /.test(q);
    if (!holi && !diw) return '';
    if (diw && / fete des lumieres /.test(q) && / lyon /.test(q)) return '';
    var ma = q.match(/ (20\d\d) /), an = ma ? +ma[1] : new Date().getFullYear(), T = FETES_INDE[an];
    var dt = function (m) { return new Date(Date.UTC(an, m[0] - 1, m[1])).toLocaleDateString('fr-FR', { weekday: 'long', day: 'numeric', month: 'long', timeZone: 'UTC' }).replace(/ 1 /, ' 1er '); };
    var ici = d.cc === 'IN' ? 'À ' + E(d.nom) + ' et dans toute l’Inde' : d.cc === 'NP' ? 'Au Népal (Holi se dit Phagu Purnima, Diwali Tihar)' : ['MU', 'FJ', 'TT', 'GY', 'SR', 'MY', 'SG', 'LK'].indexOf(d.cc) >= 0 ? 'À ' + E(d.nom) + ' (forte communauté hindoue)' : 'En Inde';
    var h = '';
    if (holi) h += '<p><b>Holi ' + an + '</b>' + (T ? ' : le <b>' + dt(T.holi) + '</b> (jour férié national), précédé la veille au soir, le ' + dt(T.holika) + ', des feux de Holika Dahan.' : ' : date fixée chaque année par le calendrier lunaire indien (pleine lune de phalguna, fin février à fin mars) ; je n’ai pas encore de date vérifiée pour cette année.') + '</p>'
      + '<p>' + ici + ' : on se lance poudres colorées et eau dans la rue, de la matinée au début d’après-midi. Portez de vieux vêtements, protégez téléphone et yeux, huilez cheveux et peau ; beaucoup de commerces ferment le matin, les transports roulent moins. Voyageuses : restez en groupe, l’alcool et le bhang (boisson au cannabis) rendent certaines foules pénibles. À Mathura et Vrindavan, les fêtes durent une semaine.</p>';
    if (diw) h += '<p><b>Diwali ' + an + '</b>' + (T ? ' : le <b>' + dt(T.diwali) + '</b> (jour férié national ; dans le sud, Kerala et Tamil Nadu notamment, la fête principale est la veille, le ' + dt(T.naraka) + ').' : ' : date fixée chaque année par le calendrier lunaire indien (nouvelle lune de kartika, mi-octobre à mi-novembre) ; je n’ai pas encore de date vérifiée pour cette année.') + '</p>'
      + '<p>' + ici + ' : fête des lumières sur cinq jours, lampes et guirlandes partout, pétards et feux d’artifice jusque tard (la pollution de l’air monte fortement à Delhi et dans le nord). C’est la grande période des retours en famille : <b>trains et avions pleins et chers</b>, réservez tôt ; commerces très animés avant la fête, fermés le jour même.</p>';
    return h + '<p>Jours fériés exacts : demandez « jours fériés ' + aV(d.nom) + ' en ' + an + ' ».</p>'
      + '<p class="note">' + (T ? 'Dates de la liste officielle des jours fériés ' + an + ' du gouvernement indien (DoPT, Delhi) ; certains États décalent d’un jour. ' : '') + 'Conseils résumés par Dix Mille Escales, à titre indicatif.</p>';
  }
  function lunaireQ(q0, d) {
    var q = ' ' + norm(q0) + ' ';
    if (!/ (nouvel an (chinois|lunaire|vietnamien|coreen)|fete du printemps|chunjie|chun jie|tet|seollal|imlek|annee du (rat|buffle|tigre|lapin|dragon|serpent|cheval|chevre|singe|coq|chien|cochon)) /.test(q)) return '';
    if (/ tet /.test(q) && !/ (fete du tet|nouvel|vietnam|pendant le tet|le tet) /.test(q) && d.cc !== 'VN') return '';
    var ma = q.match(/ (20\d\d) /), an = ma ? +ma[1] : new Date().getFullYear(), cal = d.cc === 'KR' ? 'dangi' : 'chinese';
    var j = nouvelAnLunaire(an, cal);
    if (!ma && j && j.getTime() + 15 * 864e5 < Date.now()) { an += 1; j = nouvelAnLunaire(an, cal); }
    if (!j) return '';
    var fmt = function (x) { return x.toLocaleDateString('fr-FR', { weekday: 'long', day: 'numeric', month: 'long', year: 'numeric', timeZone: 'UTC' }); };
    var ANI = ['du singe', 'du coq', 'du chien', 'du cochon', 'du rat', 'du buffle', 'du tigre', 'du lapin', 'du dragon', 'du serpent', 'du cheval', 'de la chèvre'], nomF = PAYS_LUNAIRE[d.cc || ''];
    var h = '<p><b>' + (nomF || 'Nouvel An lunaire') + ' ' + an + '</b> : le <b>' + fmt(j) + '</b> (année ' + ANI[an % 12] + ' dans le zodiaque chinois)'
      + '. Les fêtes durent plusieurs jours autour de cette date (jusqu’à la fête des Lanternes, quinze jours après, en Chine).</p>';
    if (nomF) h += '<p>' + E(d.nom) + ' (' + E(d.pays) + ') pendant cette période :</p><ul>'
      + '<li>C’est la plus grande fête de l’année : des centaines de millions de personnes rentrent dans leur famille. <b>Trains, avions et bus sont pleins</b> et plus chers pendant les semaines qui l’entourent (en Chine, la « migration du Printemps », chunyun) : réservez très tôt.</li>'
      + '<li>Beaucoup de <b>commerces, restaurants familiaux et administrations ferment</b> de trois jours à une semaine (jours fériés officiels) ; les grands hôtels, centres commerciaux et sites touristiques restent en général ouverts, souvent bondés.</li>'
      + '<li>À voir : décorations rouges, marchés aux fleurs, danses du lion et du dragon, feux d’artifice et pétards (interdits dans certaines grandes villes), temples très fréquentés le premier jour.</li>'
      + '<li>Usages : on offre de l’argent dans des enveloppes rouges ; évitez le blanc et le noir pour un cadeau, et de parler de malheur les premiers jours.</li></ul>';
    else h += '<p>À ' + E(d.nom) + ' (' + E(d.pays) + '), le Nouvel An lunaire n’est pas un jour férié national ; les quartiers chinois ou vietnamiens, s’il y en a, le fêtent souvent (défilés, danses du lion).</p>';
    return h + '<p>Jours fériés du pays cette année-là : demandez « jours fériés ' + aV(d.nom) + ' en ' + an + ' ».</p>'
      + '<p class="note">Date calculée par votre navigateur (calendrier ' + (cal === 'dangi' ? 'lunaire coréen' : 'chinois') + ' intégré, données Unicode CLDR) ; usages résumés par Dix Mille Escales, à titre indicatif.</p>';
  }
  // 01/01/2027 (Regard du voyageur, idée « Jour de repos hebdomadaire ») : jours du week-end du pays d'après les données CLDR
  // intégrées au navigateur (Intl.Locale weekInfo : vendredi-samedi en Arabie saoudite, dimanche seul en Inde…) ; 0 octet.
  // 01/01/2027 (3e séance) : shabbat en Israël (transports arrêtés du vendredi soir au samedi soir).
  /* 02/01/2027 (séance de 7 h 15, Regard du voyageur « soldes ») : « quand sont les soldes à Paris ? », « soldes d'hiver 2027 à Lyon » :
     dates officielles vérifiées (economie.gouv.fr et service-public.gouv.fr, 23/12/2026 ; arrêté du 22/12/2026 : 5 semaines en 2027),
     table à compléter chaque année comme FETES_INDE ; ailleurs, réponse honnête (pas de dates légales relevées). 0 octet. */
  var SOLDES_FR = {
    '2027-hiver': {deb: '2027-01-06', fin: '2027-02-09', note: 'durée portée exceptionnellement à 5 semaines par l’arrêté du 22 décembre 2026 ; Meurthe-et-Moselle, Meuse, Moselle et Vosges : du 2 janvier au 5 février 2027'}
  };
  var SOLDES_OM = {GP: ['du 2 janvier au 5 février 2027', 'Guadeloupe'], PM: ['du 20 janvier au 23 février 2027', 'Saint-Pierre-et-Miquelon'], BL: ['du 1er mai au 4 juin 2027', 'Saint-Barthélemy'], MF: ['du 1er mai au 4 juin 2027', 'Saint-Martin'], RE: ['soldes d’été du 6 février au 12 mars 2027, soldes d’hiver du 4 septembre au 1er octobre 2027', 'La Réunion']};
  function soldesQ(q0, d) {
    var q = ' ' + norm(q0) + ' ';
    if (!d || !d.nom || !/ (soldes|periode des soldes|black friday|rebajas|saldi|sales season|winter sales|summer sales|sommerschlussverkauf|winterschlussverkauf) /.test(q)) return '';
    var src = '<p class="note">Source : <a href="https://www.economie.gouv.fr/particuliers/mes-droits-conso/bien-consommer/les-dates-des-soldes-dhiver-en-2027" rel="noopener" target="_blank">economie.gouv.fr</a> et service-public.gouv.fr (dates fixées par l’article L. 310-3 du code de commerce et l’arrêté du 27 mai 2019). Les ventes en ligne suivent les dates nationales.</p>';
    if (SOLDES_OM[d.cc]) return '<p><b>Soldes ' + aV(d.nom) + '</b> (' + SOLDES_OM[d.cc][1] + ') : ' + SOLDES_OM[d.cc][0] + ' (dates propres au territoire).</p>' + src;
    if (d.cc === 'FR' || d.cc === 'MQ' || d.cc === 'GF' || d.cc === 'YT') {
      var auj = new Date().toISOString().slice(0, 10), h = SOLDES_FR['2027-hiver'];
      if (d.cc !== 'FR') return '<p>Les dates des soldes ' + aV(d.nom) + ' sont fixées localement par la préfecture ; celles de 2027 ne sont pas encore dans le guide. Pour la métropole : du ' + dateLongue(h.deb) + ' au ' + dateLongue(h.fin) + '.</p>' + src;
      var etat = auj < h.deb ? 'commencent le' : auj <= h.fin ? 'ont commencé le' : 'ont eu lieu du';
      return '<p><b>Soldes d’hiver 2027 ' + aV(d.nom) + '</b> : elles ' + etat + ' <b>mercredi ' + dateLongue(h.deb) + ' à 8 h</b>' + (auj > h.fin ? '' : ' et durent jusqu’au <b>mardi ' + dateLongue(h.fin) + '</b> inclus') + (auj > h.fin ? ' au ' + dateLongue(h.fin) : '') + '.</p>'
        + '<p>À noter : ' + h.note + '. Les soldes d’été commencent en général fin juin (dates 2027 publiées au printemps). Hors soldes, un commerçant ne peut pas annoncer de « soldes », seulement des promotions.</p>' + src;
    }
    return 'Le guide ne connaît pas de dates de soldes fixées par la loi dans ce pays (' + E(d.pays) + ') : dans beaucoup de pays, chaque enseigne choisit ses dates (souvent après Noël et en juillet). Renseignez-vous auprès de l’office de tourisme ' + deV(d.nom) + '.' + lien(d);
  }
  function reposQ(q0, d) {
    var q = ' ' + norm(q0) + ' ';
    if (!/ (shabbat|shabbath|chabbat|sabbat|jours? de repos|jour de conge hebdomadaire|repos hebdomadaire|semaine de travail|quels? jours? (est|sont|c est|tombe) (le )?week ?end|week ?end (est|tombe|c est) (quel|le vendredi|le samedi|le jeudi)|le week ?end (au|en|a|aux) [a-z]+ (est|c est|tombe)) /.test(q) || !d.cc) return '';
    var w = null; try { var lc = new Intl.Locale('und-' + d.cc); w = lc.getWeekInfo ? lc.getWeekInfo() : lc.weekInfo; } catch (e) { w = null; }
    if (!w || !w.weekend) return '';
    var J = ['', 'lundi', 'mardi', 'mercredi', 'jeudi', 'vendredi', 'samedi', 'dimanche'];
    var we = w.weekend.map(function (x) { return J[x]; }), std = we.join(',') === 'samedi,dimanche';
    return '<p>Week-end' + (d.pays ? ' (' + E(d.pays) + ')' : '') + ' : <b>' + we.join(' et ') + '</b>' + (we.length < 2 ? ' (un seul jour de repos hebdomadaire)' : '') + ' ; la semaine commence le ' + J[w.firstDay || 1] + '.</p>'
      + (std ? '<p>Comme en France : administrations, banques et bureaux fermés le week-end ; commerces souvent ouverts le samedi.</p>'
        : d.cc === 'IL' ? '' : '<p>Différent de la France : administrations, banques et beaucoup de bureaux sont fermés ' + (we.length > 1 ? 'ces jours-là' : 'ce jour-là') + ' et ouverts le ' + (we.indexOf('dimanche') < 0 ? 'dimanche' : 'samedi') + ' ; les commerces, marchés et centres commerciaux restent souvent ouverts' + (we.indexOf('vendredi') >= 0 && PAYS_MUSULMANS.indexOf(' ' + d.cc + ' ') >= 0 ? ', parfois avec une pause pendant la grande prière du vendredi, vers midi' : '') + '. Prévoyez vos démarches (banque, consulat, change) en conséquence.</p>')
      + (d.cc === 'IL' ? '<p><b>Shabbat</b> : du vendredi au coucher du soleil au samedi soir, la plupart des <b>bus, trains et tramways ne circulent pas</b> (sauf à Haïfa et Eilat, et quelques lignes ou taxis collectifs « sherout »), beaucoup de commerces et restaurants ferment, surtout à Jérusalem ; Tel-Aviv reste plus animée. Dans les hôtels, un « ascenseur de shabbat » s’arrête à chaque étage. Prévoyez vos trajets et vos courses avant le vendredi après-midi ; l’heure exacte du coucher du soleil : demandez « coucher du soleil ' + aV(d.nom) + ' vendredi ».</p>' : '')
      + '<p>Horaires d’un lieu précis : demandez « horaires de … ' + aV(d.nom) + ' » ou « restaurants ouverts le ' + we[0] + ' ' + aV(d.nom) + ' ».</p>'
      + '<p class="note">Jours du week-end d’après les données internationales CLDR (Unicode) intégrées à votre navigateur ; certaines régions ou entreprises font autrement.</p>';
  }
  /* 01/01/2027 (Amélioration, 5e séance ; Regard du voyageur, idée « Premier jour sur place ») : « je viens d'arriver à Lisbonne,
     par quoi commencer ? » : réponse courte qui assemble ce que la fiche sait déjà (heure, météo du jour, argent, urgences, eau,
     pourboire, transports, 3 lieux à voir, prudence), avec les questions à poser ensuite ; 0 octet de données. */
  function premierJourQ(q0, d) {
    var q = ' ' + norm(q0) + ' ';
    if (!/ (je viens d arriver|viens d arriver|vient d arriver|venons d arriver|tout juste arrive|juste arrive|premier jour sur place|premiere journee sur place|premieres heures|a l arrivee par quoi|par quoi commencer|que faire en arrivant|quoi faire en arrivant|en arrivant (a|au|aux|en) [a-z]+ (que|quoi|par)|je debarque|on debarque) /.test(q) || !d.nom) return '';
    var h = '<p><b>Premier jour ' + aV(d.nom) + '</b> : l’essentiel pour bien commencer.</p><ul>';
    try { if (d.fuseau) h += '<li>🕒 Heure locale : <b>' + new Date().toLocaleTimeString('fr-FR', { timeZone: d.fuseau, hour: '2-digit', minute: '2-digit' }) + '</b> (réglez votre téléphone sur l’heure automatique).</li>'; } catch (e) { }
    var auj = new Date().toISOString().slice(0, 10), m = (d.meteo || []).filter(function (x) { return x && x.date === auj; })[0] || (d.meteo || [])[0];
    if (m && m.max != null) h += '<li>🌤️ Météo ' + (m.date === auj ? 'du jour' : 'prévue le ' + E(m.date)) + ' : ' + E(m.ciel || '') + ', ' + Math.round(m.min) + ' à ' + Math.round(m.max) + ' °C' + (m.pluie > 1 ? ', pluie ' + String(m.pluie).replace('.', ',') + ' mm : prenez un parapluie' : '') + '.</li>';
    if (d.monnaie || d.devise) h += '<li>💶 Argent : on paie en <b>' + E(d.monnaie || d.devise) + '</b>' + (d.devise && d.devise !== 'EUR' ? ' (' + E(d.devise) + ') ; retirez au distributeur d’une banque plutôt qu’au bureau de change de l’aéroport, et refusez la conversion en euros proposée par le terminal' : '') + '.</li>';
    var u = (d.urgences || []).map(function (x) { return x && x.numero; }).filter(Boolean);
    if (u.length) h += '<li>🚨 Urgences : <b>' + E(u.slice(0, 3).join(', ')) + '</b>' + (d.indicatif ? ' ; indicatif du pays ' + E(d.indicatif) : '') + '. Notez l’adresse de votre hébergement.</li>';
    var pe = d.pourboire_eau || {};
    if (pe.eau && pe.eau.length) h += '<li>🚰 Eau du robinet, d’après Wikivoyage : « ' + E(String(pe.eau[0]).slice(0, 220)) + ' »</li>';
    else if (d.nb_eau_potable) h += '<li>🚰 ' + d.nb_eau_potable + ' point' + (d.nb_eau_potable > 1 ? 's' : '') + ' d’eau potable connu' + (d.nb_eau_potable > 1 ? 's' : '') + ' en ville (demandez « où remplir ma gourde ' + aV(d.nom) + ' »).</li>';
    var tl = d.transports && d.transports.lignes, TN = { metro: 'métro', tram: 'tram', bus: 'bus', train: 'train', ferry: 'bateau' }, tt = [];
    if (tl) Object.keys(TN).forEach(function (k) { if (tl[k]) tt.push(TN[k] + ' (' + tl[k] + ' ligne' + (tl[k] > 1 ? 's' : '') + ')'); });
    if (tt.length) h += '<li>🚇 Se déplacer : ' + E(tt.join(', ')) + ' ; achetez une carte ou un titre rechargeable dès la première station.</li>';
    var v = (d.voir || []).map(function (x) { return x && x.nom; }).filter(Boolean).slice(0, 3);
    if (v.length) h += '<li>📍 Pour commencer : <b>' + E(v.join(', ')) + '</b>.</li>';
    if (d.conseils_ville && d.conseils_ville.length) h += '<li>⚠️ Prudence : ' + E(String(d.conseils_ville[0]).slice(0, 200)) + '</li>';
    h += '</ul><p>Ensuite, demandez : « pourboire ' + aV(d.nom) + ' », « que faire en 1 jour ' + aV(d.nom) + ' », « où manger ' + aV(d.nom) + ' », « pharmacie ouverte ' + aV(d.nom) + ' », « mots utiles ' + aV(d.nom) + ' ».</p>'
      + '<p class="note">Réponse assemblée à partir de la fiche (météo, OpenStreetMap, Wikivoyage, conseils aux voyageurs) ; vérifiez les horaires sur place.</p>';
    return h;
  }
  /* 01/01/2027 (Amélioration du soir ; Regard du voyageur, idée « Dernier jour et départ ») : « je pars demain de Lisbonne,
     que faire ? », « dernier jour à Rome » : consignes à bagages, aéroport et temps de trajet indicatif, derniers achats
     (marchés, spécialités à rapporter), liquides en cabine, météo du départ ; assemblé depuis la fiche, 0 octet de données. */
  /* 02/01/2027 (séance de 7 h 15, Regard du voyageur « marchés de Noël et marchés saisonniers ») : « marché de Noël à Strasbourg »,
     « quand ouvre le Christkindlmarkt de Vienne ? » : date du premier dimanche de l'Avent calculée (0 octet), marchés de la fiche
     dont le nom parle de Noël (OpenStreetMap, toutes langues), agenda des offices de tourisme en France (DATAtourisme), tradition du pays. */
  var NOEL_NOM = /(noel|weihnacht|christkind|advent|christmas|xmas|navidad|natale|natalizio|kerst|vanocni|vanoce|bozonarodzeniow|karacsony|craciun|julemarked|julmarknad|joulu|bozicn|natal|rozdestven|yule)/;
  var NOEL_PAYS = {DE: 1, AT: 1, CH: 1, FR: 2, CZ: 1, SK: 1, HU: 1, PL: 1, BE: 1, NL: 1, LU: 1, IT: 1, DK: 1, SE: 1, NO: 1, FI: 1, EE: 1, LV: 1, LT: 1, HR: 1, SI: 1, RO: 1, GB: 1, IE: 1};
  function premierAvent(an) {  // premier dimanche de l'Avent : le dimanche entre le 27 novembre et le 3 décembre
    var n = new Date(Date.UTC(an, 11, 25)), j = n.getUTCDay() || 7;  // dimanche = 7
    return new Date(Date.UTC(an, 11, 25 - j - 21));
  }
  function noelQ(q0, d) {
    var q = ' ' + norm(q0) + ' ';
    if (!d || !d.nom || !/ (marches? de (noel|l avent)|marches? (de|du) fin d annee|christkindl?(es)?markt|christkindlmarkt|weihnachtsmarkt|weihnachtsmarkte|adventmarkt|christmas markets?|xmas markets?|mercados? navidenos?|mercatini? di natale|kerstmarkt(en)?|vanocni trhy?) /.test(q)) return '';
    var auj = new Date(), an = +((q.match(/ (20[2-4]\d) /) || [])[1] || 0);
    if (!an) an = auj.getUTCFullYear() + (auj.getUTCMonth() === 11 && auj.getUTCDate() > 24 ? 1 : 0);  // après Noël : la saison suivante
    var av = premierAvent(an), avs = av.toISOString().slice(0, 10);
    var mk = (d.marches || []).filter(function (x) { return x && x.nom && NOEL_NOM.test(norm(x.nom)); });
    var ag = (d.agenda || []).filter(function (x) { return x && x[0] && NOEL_NOM.test(norm(x[0])); });
    var h = '<p><b>Marchés de Noël ' + aV(d.nom) + '</b></p>';
    if (mk.length) h += '<p>Marchés de la fiche dont le nom parle de Noël (OpenStreetMap) :</p>' + liste(mk.slice(0, 8), function (x) { return '<b>' + E(x.nom) + '</b>' + (x.distance_km != null ? ', à ' + virg(x.distance_km) + ' km du centre' : ''); });
    if (ag.length) h += '<p>Annoncés par les offices de tourisme (DATAtourisme) :</p>' + liste(ag.slice(0, 8), function (x) { return '<b>' + E(x[0]) + '</b> · ' + (x[2] && x[2] !== x[1] ? 'du ' + dateLongue(x[1]) + ' au ' + dateLongue(x[2]) : 'le ' + dateLongue(x[1])) + (x[3] ? ' · ' + E(x[3]) : ''); });
    if (!mk.length && !ag.length) h += '<p>Aucun marché de Noël n’est nommé comme tel dans les données de la fiche (OpenStreetMap' + (/^(FR|RE|GP|MQ|GF|YT)$/.test(d.cc || '') ? ', agenda des offices de tourisme' : '') + ').'
      + (NOEL_PAYS[d.cc] ? ' Les chalets s’installent en général sur la place principale ou dans le centre historique : l’office de tourisme publie le programme en novembre.' : ' Les marchés de Noël sont surtout une tradition d’Europe centrale et du Nord ; ailleurs, ils restent rares (parfois un marché dans un quartier européen ou un centre commercial).') + '</p>';
    h += '<p>📅 En ' + an + ', le premier dimanche de l’Avent tombe le <b>' + dateLongue(avs) + '</b> : la plupart des marchés de Noël ouvrent entre la mi-novembre et ce week-end-là, et ferment le 23 ou le 24 décembre ; quelques-uns restent ouverts jusqu’au Nouvel An ou à l’Épiphanie (6 janvier).</p>';
    if (NOEL_PAYS[d.cc]) h += '<p>' + E(d.pays) + ' : pays de tradition des marchés de Noël' + (d.cc === 'FR' ? ' (surtout en Alsace et en Lorraine)' : '') + ' ; les week-ends de décembre sont les plus fréquentés, venez en semaine ou à l’ouverture.</p>';
    return h + '<p class="note">Dates d’ouverture propres à chaque marché, à vérifier sur le site de la ville ou de l’office de tourisme. Date de l’Avent calculée par le guide ; marchés : OpenStreetMap (ODbL)' + (ag.length ? ', DATAtourisme (Licence Ouverte 2.0)' : '') + '.</p>' + lien(d, 'agenda', 'Voir la fiche');
  }
  /* 02/01/2027 (séance de 9 h 15, idée nouvelle « Pâques et Semaine sainte ») : « quand est Pâques à Séville ? », « semaine sainte
     à Antigua », « Pâques orthodoxe à Athènes » : dates calculées par le guide (comput grégorien et julien, 0 octet), jours fériés
     de la fiche, effets sur le voyage (processions, fermetures, affluence) ; rien n'est inventé sur une ville précise. */
  var PAQ_ORTHO = {GR: 1, CY: 1, RU: 1, UA: 1, RO: 1, BG: 1, RS: 1, MK: 1, ME: 1, GE: 1, BY: 1, MD: 1, ET: 1, ER: 1};
  var PAQ_SEMANA = {ES: 1, PT: 1, MT: 1, IT: 1, PH: 1, MX: 1, GT: 1, HN: 1, SV: 1, NI: 1, CR: 1, PA: 1, CO: 1, VE: 1, EC: 1, PE: 1, BO: 1, PY: 1, AR: 1, UY: 1, CL: 1, BR: 1, DO: 1, PR: 1, CU: 1};
  var PAQ_CHRET = {FR: 1, BE: 1, LU: 1, CH: 1, DE: 1, AT: 1, NL: 1, GB: 1, IE: 1, PL: 1, CZ: 1, SK: 1, HU: 1, HR: 1, SI: 1, LT: 1, LV: 1, EE: 1, DK: 1, SE: 1, NO: 1, FI: 1, IS: 1, US: 1, CA: 1, AU: 1, NZ: 1, ZA: 1, RE: 1, GP: 1, MQ: 1, GF: 1, YT: 1, MC: 1, AD: 1, SM: 1, VA: 1, LI: 1};
  function paquesGreg(y) {  // comput de Meeus-Jones-Butcher → [mois 1-12, jour]
    var a = y % 19, b = Math.floor(y / 100), c = y % 100, d = Math.floor(b / 4), e = b % 4, f = Math.floor((b + 8) / 25), g = Math.floor((b - f + 1) / 3),
      h = (19 * a + b - d - g + 15) % 30, i = Math.floor(c / 4), k = c % 4, l = (32 + 2 * e + 2 * i - h - k) % 7, m = Math.floor((a + 11 * h + 22 * l) / 451);
    return Date.UTC(y, Math.floor((h + l - 7 * m + 114) / 31) - 1, ((h + l - 7 * m + 114) % 31) + 1);
  }
  function paquesOrtho(y) {  // comput julien (Meeus) + 13 jours (valable de 1900 à 2099)
    var a = y % 4, b = y % 7, c = y % 19, d = (19 * c + 15) % 30, e = (2 * a + 4 * b - d + 34) % 7;
    return Date.UTC(y, Math.floor((d + e + 114) / 31) - 1, ((d + e + 114) % 31) + 1) + 13 * 864e5;
  }
  function paquesQ(q0, d) {
    var q = ' ' + norm(q0) + ' ';
    if (!d || !d.nom || !/ (paques|paque|semaine sainte|semana santa|settimana santa|holy week|vendredi saint|jeudi saint|rameaux|easter|pasqua|pascua|ostern|osterferien|lundi de paques) /.test(q)) return '';
    if (/ (ile de paques|rapa nui) /.test(q)) return '';  // l'île de Pâques est un lieu, pas la fête
    var auj = Date.now(), an = +((q.match(/ (20[2-9]\d) /) || [])[1] || 0), ortho = !!PAQ_ORTHO[d.cc] || / (orthodoxe?s?|pascha) /.test(q);
    var calc = function (y) { return ortho && !/ (catholique|occidentale?) /.test(q) ? paquesOrtho(y) : paquesGreg(y); };
    if (!an) { an = new Date(auj).getUTCFullYear(); if (calc(an) + 2 * 864e5 < auj) an++; }
    var P = calc(an), J = function (n) { return new Date(P + n * 864e5).toISOString().slice(0, 10); };
    var h = '<p><b>Pâques ' + an + (ortho ? ' (orthodoxe)' : '') + ' ' + aV(d.nom) + '</b> : dimanche <b>' + dateLongue(J(0)) + '</b>.</p>';
    h += '<ul><li>Semaine sainte : du dimanche des Rameaux (' + dateLongue(J(-7)) + ') au dimanche de Pâques.</li><li>' + (ortho ? 'Grand Jeudi' : 'Jeudi saint') + ' : ' + dateLongue(J(-3)) + ' ; ' + (ortho ? 'Grand Vendredi' : 'Vendredi saint') + ' : ' + dateLongue(J(-2)) + '.</li><li>Lundi de Pâques : ' + dateLongue(J(1)) + '.</li></ul>';
    var autre = ortho ? paquesGreg(an) : paquesOrtho(an);
    if (autre !== P) h += '<p>' + (ortho ? 'Pâques catholique et protestante' : 'Pâques orthodoxe') + ' ' + an + ' : ' + dateLongue(new Date(autre).toISOString().slice(0, 10)) + '.</p>';
    else h += '<p>En ' + an + ', Pâques catholique et orthodoxe tombent le même jour.</p>';
    var fr = (d.feries || []).filter(function (f) { return f && f.date && f.date >= J(-3) && f.date <= J(1); });
    if (fr.length) h += '<p>Jours fériés ' + E(d.pays ? 'du pays (' + d.pays + ')' : 'du pays') + ' ces jours-là :</p>' + liste(fr, function (f) { return '<b>' + E(f.date) + '</b> : ' + E(f.nom); });
    if (PAQ_SEMANA[d.cc]) h += '<p>🕯️ ' + E(d.pays) + ' : la Semaine sainte y est un grand moment, avec des processions dans beaucoup de villes et de villages. Hôtels souvent complets et plus chers : réservez tôt ; le Jeudi et le Vendredi saint, beaucoup de commerces, de bureaux et certains musées ferment ou ont des horaires réduits ; les routes et les transports sont chargés au début et à la fin de la semaine.</p>';
    else if (ortho) h += '<p>🕯️ ' + E(d.pays) + ' : Pâques est la plus grande fête de l’année orthodoxe : office et procession aux bougies dans la nuit du samedi au dimanche, repas de famille le dimanche ; beaucoup de commerces ferment le vendredi, le dimanche et souvent le lundi.</p>';
    else if (PAQ_CHRET[d.cc]) h += '<p>🐣 ' + E(d.pays) + ' : week-end prolongé pour beaucoup d’habitants' + (/^(DE|AT|CH|NL|GB|IE|DK|SE|NO|FI|PL|CZ)$/.test(d.cc) ? ' et vacances scolaires autour de Pâques' : '') + ' : sites touristiques plus fréquentés, commerces fermés le dimanche et souvent le lundi ; réservez trains et hébergements à l’avance.</p>';
    else h += '<p>Pâques n’est pas forcément une fête nationale dans ce pays' + (d.pays ? ' (' + E(d.pays) + ')' : '') + ' : regardez les jours fériés de la fiche ; les églises de la ville peuvent néanmoins célébrer la Semaine sainte.</p>';
    return h + '<p class="note">Dates calculées par le guide (comput ' + (ortho ? 'julien de l’Église orthodoxe' : 'grégorien') + ') ; jours fériés : fiche du pays (Nager.Date). Horaires et programmes des célébrations à vérifier auprès de l’office de tourisme.</p>' + lien(d);
  }
  /* 02/01/2027 (séance de 9 h 15, idée nouvelle « Carnavals ») : « quand est le carnaval de Rio en 2027 ? », « Mardi gras à
     La Nouvelle-Orléans », « Rosenmontag à Cologne » : jours gras calculés depuis Pâques (0 octet), carnavals de la fiche
     (Wikidata), usages du pays. Les dates propres à un défilé (Nice, Dunkerque…) ne sont jamais devinées. */
  function carnavalQ(q0, d) {
    var q = ' ' + norm(q0) + ' ';
    if (!d || !d.nom || !/ (carnaval|carnavals|carnival|karneval|fasching|fastnacht|fasnacht|carnevale|mardi gras|jeudi gras|lundi gras|rosenmontag|weiberfastnacht|mercredi des cendres|apokries|lundi pur) /.test(q)) return '';
    if (/ (en|de|annee|edition) (1[5-9]\d\d|200\d|201\d|202[0-5]) /.test(q) || / (editions?|historique|derniere fois|annees passees|dates passees) /.test(q)) return '';  // éditions passées : archives des fêtes
    var ortho = !!PAQ_ORTHO[d.cc], auj = Date.now(), an = +((q.match(/ (20[2-9]\d) /) || [])[1] || 0);
    var calc = function (y) { return ortho ? paquesOrtho(y) : paquesGreg(y); };
    if (!an) { an = new Date(auj).getUTCFullYear(); if (calc(an) - 46 * 864e5 < auj) an++; }
    var P = calc(an), J = function (n) { return dateLongue(new Date(P + n * 864e5).toISOString().slice(0, 10)); };
    var h = '<p><b>Carnaval ' + an + ' ' + aV(d.nom) + '</b></p>';
    if (ortho && /^(RU|UA|BY)$/.test(d.cc)) h += '<p>' + E(d.pays) + ' : la fête d’avant le carême orthodoxe est <b>Maslenitsa</b> (semaine des crêpes, « blinis »), du ' + J(-55) + ' au dimanche du Pardon (' + J(-49) + ') ; le carême commence le Lundi pur (' + J(-48) + ').</p>';
    else if (ortho) h += '<p>' + E(d.pays) + ' : le carnaval orthodoxe' + (/^(GR|CY)$/.test(d.cc) ? ' (Apokries) dure environ trois semaines et' : '') + ' se termine la veille du <b>Lundi pur</b> (' + J(-48) + '), premier jour du carême orthodoxe' + (/^(GR|CY)$/.test(d.cc) ? ', jour férié : pique-niques et cerfs-volants' : '') + '.</p>';
    else h += '<ul><li>Jeudi gras : ' + J(-52) + '</li><li>Dimanche gras : ' + J(-49) + ' ; lundi gras : ' + J(-48) + '</li><li><b>Mardi gras : ' + J(-47) + '</b>, point culminant de la plupart des carnavals</li><li>Mercredi des Cendres : ' + J(-46) + ' (fin du carnaval, début du carême)</li></ul>';
    var notes = {
      BR: 'Au Brésil, le carnaval occupe le pays du vendredi (' + J(-51) + ') au Mercredi des Cendres à midi : défilés des écoles de samba, « blocos » dans les rues, beaucoup de bureaux fermés le lundi et le mardi. Hôtels et vols très chers : réservez des mois à l’avance.',
      DE: 'En Allemagne, les jours forts vont du Weiberfastnacht (jeudi gras) au Mardi gras, avec les grands défilés du Rosenmontag (lundi gras), surtout en Rhénanie (Cologne, Düsseldorf, Mayence).',
      AT: 'En Autriche, le Fasching se termine le Mardi gras, après la saison des bals.',
      CH: 'En Suisse, à Bâle, la Fasnacht commence le lundi qui suit le Mercredi des Cendres (' + J(-41) + ', à 4 h du matin, « Morgestraich ») et dure trois jours ; à Lucerne, elle va du jeudi gras au Mardi gras.',
      IT: 'En Italie, le Carnevale se termine le Mardi gras (à Venise, les festivités durent environ deux semaines avant) ; à Milan, selon le rite ambrosien, il se prolonge jusqu’au samedi suivant (' + J(-43) + ').',
      BE: 'En Belgique, le carnaval de Binche culmine le Mardi gras avec les Gilles ; d’autres carnavals wallons ont lieu pendant le carême.',
      FR: 'En France, chaque carnaval (Nice, Dunkerque, Granville, Limoux…) a ses propres dates, souvent entre janvier et mars : consultez le programme de la ville ou de l’office de tourisme.',
      US: 'Aux États-Unis, Mardi gras est surtout fêté en Louisiane (La Nouvelle-Orléans) et sur la côte du golfe du Mexique : défilés pendant les deux semaines qui précèdent.',
      TT: 'À Trinité-et-Tobago, les deux grands jours sont le lundi et le Mardi gras (J’ouvert à l’aube du lundi).',
      ES: 'En Espagne, les carnavals les plus connus (Cadix, Santa Cruz de Tenerife) culminent autour du Mardi gras et débordent souvent sur le week-end suivant.',
      GB: 'Au Royaume-Uni, le Mardi gras est surtout le « Pancake Day » (jour des crêpes) ; le grand carnaval de Londres, à Notting Hill, a lieu fin août, pendant le week-end du lundi férié d’août (' + (function () { var x = new Date(Date.UTC(an, 7, 31)); x.setUTCDate(31 - ((x.getUTCDay() + 6) % 7)); return dateLongue(x.toISOString().slice(0, 10)); })() + ' en ' + an + ').',
      PT: 'Au Portugal, le Mardi gras (Entrudo) est souvent chômé ; défilés à Torres Vedras, Ovar, Loulé et à Madère.'
    };
    if (notes[d.cc]) h += '<p>' + notes[d.cc] + '</p>';
    else if (!ortho && !PAQ_SEMANA[d.cc] && !PAQ_CHRET[d.cc]) h += '<p>Le carnaval n’est pas une grande tradition dans ce pays' + (d.pays ? ' (' + E(d.pays) + ')' : '') + ' : ces dates comptent surtout pour les communautés chrétiennes et les fêtes organisées par quelques quartiers ou établissements.</p>';
    var ca = (d.fetes_hist || []).filter(function (f) { return f && f[0] && / (carnaval|carnival|karneval|fasching|fastnacht|fasnacht|carnevale|mardi gras) /.test(' ' + norm(f[0]) + ' '); });
    var ag = (d.agenda || []).filter(function (x) { return x && x[0] && / (carnaval|mardi gras) /.test(' ' + norm(x[0]) + ' '); });
    if (ca.length) h += '<p>Carnavals liés à ' + E(d.nom) + ' dans Wikidata : ' + ca.slice(0, 5).map(function (f) { return '<b>' + E(f[0]) + '</b>'; }).join(', ') + '.</p>';
    if (ag.length) h += '<p>Annoncés par les offices de tourisme (DATAtourisme) :</p>' + liste(ag.slice(0, 6), function (x) { return '<b>' + E(x[0]) + '</b>' + (x[1] ? ' · ' + (x[2] && x[2] !== x[1] ? 'du ' + dateLongue(x[1]) + ' au ' + dateLongue(x[2]) : 'le ' + dateLongue(x[1])) : ''); });
    h += '<p>Pendant un grand carnaval : hébergements plus chers et vite complets, rues fermées à la circulation, transports chargés ; gardez papiers et argent dans une poche fermée dans la foule.</p>';
    return h + '<p class="note">Jours gras calculés par le guide à partir de la date de Pâques' + (ortho ? ' orthodoxe' : '') + ' ; le programme de chaque carnaval est publié par la ville : à vérifier avant de partir.</p>' + lien(d);
  }
  function dernierJourQ(q0, d) {
    var q = ' ' + norm(q0) + ' ';
    if (/ (plu|pleuvoir|pleut|neige|neige|temps|meteo|fait il|faisait il) /.test(q) && !/ (je pars|on part|nous partons|avant (mon|notre|le) (depart|vol|avion|train)) /.test(q)) return '';  // « a-t-il plu ces derniers jours à Lyon ? » = archives météo (testeur, 01/01/2027, 19 h 15)
    if (!/ (dernier jour|derniere journee|derniers jours|jour du depart|avant (mon|notre|le) (depart|vol|avion|train)|je pars (demain|ce soir|aujourd hui|dans [a-z0-9]+ (heures?|h))|on part (demain|ce soir|aujourd hui)|nous partons (demain|ce soir)|depart (demain|ce soir)|mon vol est (a|ce soir|demain)|j ai rendu (la|ma) chambre|apres avoir rendu (la|ma) chambre|check out|checkout) /.test(q) || !d.nom) return '';
    var h = '<p><b>Dernier jour ' + aV(d.nom) + '</b> : pour partir sans stress.</p><ul>';
    var dem = new Date(Date.now() + 864e5).toISOString().slice(0, 10), m = (d.meteo || []).filter(function (x) { return x && x.date === dem; })[0];
    if (m && m.max != null) h += '<li>🌤️ Demain : ' + E(m.ciel || '') + ', ' + Math.round(m.min) + ' à ' + Math.round(m.max) + ' °C' + (m.pluie > 1 ? ', pluie ' + String(m.pluie).replace('.', ',') + ' mm : gardez un imperméable hors de la valise' : '') + '.</li>';
    var cg = (d.consignes || []).filter(function (x) { return x && x.nom; });
    h += '<li>🧳 Bagages après avoir rendu la chambre : ' + (cg.length ? 'consignes connues : <b>' + E(cg.slice(0, 3).map(function (x) { return x.nom; }).join(', ')) + '</b> (demandez « où laisser mes bagages ' + aV(d.nom) + ' » pour les plus proches de vous)' : 'demandez d’abord à votre hébergement, beaucoup gardent les valises quelques heures ; les grandes gares ont souvent une consigne') + '.</li>';
    var ap = (d.aeroports || [])[0];
    if (ap) {
      var mn = Math.round(ap.km * 1.3 / 35 * 60 / 5) * 5 + 10;  // route ≈ 1,3 × vol d'oiseau, ≈ 35 km/h en moyenne en ville, + 10 min
      h += '<li>✈️ Aéroport : <b>' + E(ap.nom) + '</b> (' + E(ap.code) + '), à ' + nb(ap.km) + ' km ; comptez grossièrement <b>' + (mn >= 60 ? Math.floor(mn / 60) + ' h ' + (mn % 60 ? String(mn % 60).padStart(2, '0') : '') : mn + ' min') + '</b> de trajet hors embouteillages, puis 2 h avant un vol international (1 h 30 en Europe, espace Schengen).</li>';
    }
    var mk = (d.marches || []).filter(function (x) { return x && x.nom; });
    var sp = (d.specialites_locales || []).map(function (x) { return x && x.nom; }).filter(Boolean);
    if (mk.length || sp.length) h += '<li>🛍️ Derniers achats : ' + (sp.length ? 'spécialités de la ville et de la région : <b>' + E(sp.slice(0, 4).join(', ')) + '</b>' : '') + (sp.length && mk.length ? ' ; ' : '') + (mk.length ? 'marchés : ' + E(mk.slice(0, 3).map(function (x) { return x.nom; }).join(', ')) : '') + '.</li>';
    h += '<li>💧 En cabine : liquides en flacons de 100 ml au plus, dans un sachet transparent d’un litre (règle encore appliquée dans la plupart des aéroports) ; confitures, fromages frais, huile et alcool vont en soute. Hors de l’Union européenne, les produits frais (viande, lait, fruits) sont souvent interdits à l’arrivée.</li>';
    if (d.devise && d.devise !== 'EUR') h += '<li>💶 Monnaie : dépensez ou changez vos derniers ' + E(d.monnaie || d.devise) + ' avant le contrôle de sécurité ; les pièces ne se rachètent presque jamais.</li>';
    h += '</ul><p>Pour la dernière demi-journée, demandez : « que faire en une demi-journée ' + aV(d.nom) + ' », « restaurants ouverts maintenant ' + aV(d.nom) + ' », « comment aller à l’aéroport ' + deV(d.nom).replace(/^de /, 'depuis ') + ' ».</p>'
      + '<p class="note">Réponse assemblée à partir de la fiche (OpenStreetMap, Wikidata, prévisions météo) ; temps de trajet estimé à vol d’oiseau, à vérifier sur le site de l’aéroport ou des transports.</p>';
    return h;
  }
  /* 01/01/2027 (séance de 19 h 15, Regard du voyageur « petit budget transport ») : « pass de transport à Lisbonne, ça vaut
     le coup ? », « ticket journée métro Prague », « carte touristique Rome » : phrases du guide Wikivoyage (rubrique « Se
     déplacer », CC BY-SA, déjà collectée) qui citent un pass, une carte ou un ticket avec un prix, réseau de la fiche, et une
     règle de calcul simple (à partir de combien de trajets un pass se rentabilise) ; 0 octet de plus, aucun appel payant. */
  function passQ(q0, d) {
    var q = ' ' + norm(q0) + ' ';
    if (!d || !/ (pass (de )?transports?|pass (metro|bus|tram|journee|touristique|navigo|illimite)|passe (de )?transports?|(carte|ticket|billet|titre|abonnement)s? (de transports?|touristiques?|journee|journalier|illimite|24 ?h|48 ?h|72 ?h|[1-7] jours?|(de |d )?une journee|semaine|hebdomadaire)|(city ?card|citypass|travelcard|oyster|viva viagem|navegante|lisboa card|roma pass|paris visite)|(prix|cout|combien coute|combien coutent) (d un |du |des |un |une |les )?(ticket|billet|trajet)s? (de |du )?(metro|bus|tram|transport)) /.test(q)) return null;
    var p1 = textesCache[d.slug] ? Promise.resolve(textesCache[d.slug]) : (d.complet ? Promise.resolve({ resume: d.complet.resume, textes: d.complet.textes, guide: d.complet.guide })
      : lireJson(root + 'villes/' + d.slug + '/textes.json.gz').catch(function () { return {}; }));
    return p1.then(function (T) {
      T = T || {}; textesCache[d.slug] = T;
      var G = T.guide || {}, ph = [];
      var MOT = /(pass\b|passe\b|carte|card|ticket|billet|titre|abonnement|forfait|travelcard|oyster|zapping|navegante|viva viagem|journ[ée]e|24 ?h|48 ?h|72 ?h|illimit)/i;
      var PRIX = /(\d+(?:[.,]\d+)?\s?(?:€|euros?|EUR|\$|US\$|£|CHF|Kč|CZK|zł|PLN|Ft|HUF|kr|DKK|SEK|NOK|¥|yens?|JPY|bahts?|THB|dirhams?|MAD|TL|lires?|₺|R\$|pesos?|soles?)|(?:€|\$|£|¥|₺)\s?\d+(?:[.,]\d+)?)/;
      ['circuler', 'aller', 'comprendre', 'voir', 'faire'].forEach(function (k) {
        (G[k] || '').split(/\n+/).forEach(function (par) {
          (par.match(/[^.!?]+(?:[.!?](?=\s|$)|$)/g) || []).forEach(function (x) { x = x.trim(); if (x.length > 25 && x.length < 420 && MOT.test(x) && PRIX.test(x) && ph.indexOf(x) < 0) ph.push(x); });
        });
      });
      var h = '<p><b>Pass et tickets de transport ' + aV(d.nom) + '</b></p>';
      if (d.cout && d.cout.prix && d.cout.prix['ticket de transport'] != null) h += '<p>Ticket simple : ≈ ' + virg(d.cout.prix['ticket de transport']) + ' € (estimation du guide d’après le niveau des prix national, Banque mondiale, ' + E(d.cout.annee) + ').</p>';  // 02/01/2027 : « combien coûte un ticket de métro ? » arrive désormais ici
      if (ph.length) h += '<p>Ce qu’en dit le guide Wikivoyage (rubrique « Se déplacer ») :</p>' + ph.slice(0, 5).map(function (x) { return '<p class="q-extrait">' + E(x) + '</p>'; }).join('')
        + '<p class="note">Texte Wikivoyage (contributeurs, CC BY-SA)' + (d.complet && d.complet.guide_source && d.complet.guide_source.url ? ', <a href="' + E(d.complet.guide_source.url) + '" rel="noopener" target="_blank">article</a>' : '') + ' : les prix changent souvent, vérifiez-les sur le site de l’exploitant avant d’acheter.</p>';
      else h += '<p>Le guide Wikivoyage de ' + E(d.nom) + ' ne donne pas de prix de pass ou de ticket.</p>';
      var L = d.transports && d.transports.lignes;
      if (L) h += '<p>Réseau ' + aV(d.nom) + ' : ' + Object.keys(L).map(function (k) { return L[k] + ' ligne(s) de ' + k.replace('metro', 'métro'); }).join(', ') + '.</p>';
      else h += '<p>Aucun réseau de transport en commun n’est recensé pour ' + E(d.nom) + ' : un pass n’a sans doute pas d’intérêt, le centre se visite à pied, en taxi ou en voiture.</p>';
      h += '<p><b>Le calcul</b> : divisez le prix du pass par celui d’un ticket simple. Un pass d’une journée coûte en général 3 à 5 tickets : il ne vaut le coup que si vous prenez au moins autant de trajets ce jour-là (aller, retour, et 1 ou 2 sauts entre quartiers éloignés). Les itinéraires du guide sont pensés à pied : si vos étapes sont à moins de 2 km les unes des autres, des tickets à l’unité (ou une carte rechargeable) suffisent souvent. Une carte touristique (musées + transports) n’est rentable qu’avec 2 ou 3 entrées payantes par jour.</p>'
        + '<p>Pour préparer : « que faire en 1 jour ' + aV(d.nom) + ' » (distances entre les étapes), « comment aller à l’aéroport ' + deV(d.nom).replace(/^de /, 'depuis ') + ' ».</p>';
      return h;
    });
  }
  /* 02/01/2027 (Regard du voyageur, idée « Prix des courses et du quotidien ») : « combien coûte un café à Tokyo ? »,
     « prix d'une bière à Prague », « combien coûte une chambre en auberge à Lisbonne ? » : estimation du guide (niveau des
     prix national, Banque mondiale) PUIS les phrases du guide Wikivoyage de la ville (rubriques Manger, Sortir, Se loger,
     Se déplacer, CC BY-SA, déjà collectées et archivées avec les guides) qui citent cet article AVEC un montant ; 0 octet,
     aucun appel payant. Les tickets de transport restent à passQ (placé avant). */
  var PRIX_ARTICLES = [
    ['café', /\b(caf[ée]s?|espresso|expresso|cappuccino|cafe con leche|bica|kaffee|coffee)(?![a-zà-ÿ])/i, / (cafe|cafes|expresso|espresso|cappuccino) /, ['manger', 'sortir'], 'café'],
    ['bière', /\b(bi[èe]res?|beers?|pintes?|demis?|pivo|cerveza|cervejas?|birra)(?![a-zà-ÿ])/i, / (bieres?|pintes?|demi|biere pression) /, ['sortir', 'manger'], null],
    ['verre de vin', /\b(vins?|wine|verre)(?![a-zà-ÿ])/i, / (verre de vin|vin|vins|cocktails?) /, ['sortir', 'manger'], null],
    ['repas', /\b(repas|menus?|plats?|d[ée]jeuners?|d[îi]ners?|formules?|buffets?|meals?|lunch|dinner|assiettes?)(?![a-zà-ÿ])/i, / (repas|menu|menus|plat|dejeuner|diner|manger au restaurant|restaurant|formule|buffet) /, ['manger'], 'repas simple'],
    ['sandwich ou en-cas', /\b(sandwichs?|sandwiches|kebabs?|pizzas?|burgers?|hamburgers?|tapas|pastel|past[ée]is|snacks?|en-cas|street food)(?![a-zà-ÿ])/i, / (sandwichs?|kebabs?|pizzas?|burgers?|tapas|pastel de nata|pasteis|en cas|snack|street food) /, ['manger'], null],
    ['glace', /\b(glaces?|gelato|gelati|helados?|ice cream)(?![a-zà-ÿ])/i, / (glaces?|gelato|une glace) /, ['manger'], null],
    ['nuit', /\b(chambres?|nuits?|nuitées?|dortoirs?|lits?|auberges?|h[ôo]tels?|hostels?|rooms?|dorms?)(?![a-zà-ÿ])/i, / (chambres?|nuit d hotel|nuit a l hotel|nuitee|dortoir|lit en dortoir|auberge|hostel|hotel|dormir) /, ['loger'], 'nuit d’hôtel moyen'],
    ['taxi', /\b(taxis?|course|uber|bolt|tuk-?tuks?|vtc)(?![a-zà-ÿ])/i, / (taxi|taxis|course de taxi|uber|bolt|tuk tuk|vtc) /, ['circuler', 'aller'], null]
  ];
  function prixQ(q0, d) {
    var q = ' ' + norm(q0) + ' ';
    if (!d || !d.nom || !/ (combien (coute|coutent|faut il compter|ca coute|payer)|ca coute combien|quel (est le )?prix|prix (d une|d un|du|de la|des|moyen|d|de)|cout (d une|d un|du|de la|des)|tarif (d une|d un|du|de la|des)|est ce cher|c est cher) /.test(q)) return null;
    if (/ (visa|essence|gazole|carburant|diesel|vol|avion|billet d avion|ticket de (metro|bus|tram)|pass|abonnement|loyer|immobilier|appartement a vendre) /.test(q)) return null;
    var art = PRIX_ARTICLES.filter(function (a) { return a[2].test(q); })[0];
    if (!art) return null;
    var p1 = textesCache[d.slug] ? Promise.resolve(textesCache[d.slug]) : (d.complet ? Promise.resolve({ resume: d.complet.resume, textes: d.complet.textes, guide: d.complet.guide })
      : lireJson(root + 'villes/' + d.slug + '/textes.json.gz').catch(function () { return {}; }));
    return p1.then(function (T) {
      T = T || {}; textesCache[d.slug] = T;
      var G = T.guide || {}, ph = [];
      var PRIX = /(\d+(?:[.,]\d+)?\s?(?:€|euros?|EUR|\$|US\$|£|CHF|Kč|CZK|zł|PLN|Ft|HUF|kr|DKK|SEK|NOK|¥|yens?|JPY|bahts?|THB|dirhams?|MAD|TL|lires?|₺|R\$|reais|pesos?|soles?|dongs?|VND|roupies?|Rs|rands?|dinars?|shekels?|₪|wons?|₩|ringgits?|RM|yuans?|CNY|RMB|leks?|lei|levs?|kunas?)|(?:€|\$|£|¥|₺|₪|₩|R\$|US\$|Rs\.?|RM)\s?\d+(?:[.,]\d+)?)/;
      art[3].forEach(function (k) {
        (G[k] || '').split(/\n+/).forEach(function (par) {
          (par.match(/[^.!?]+(?:[.!?](?=\s|$)|$)/g) || []).forEach(function (x) { x = x.trim(); if (x.length > 20 && x.length < 420 && art[1].test(x) && PRIX.test(x) && ph.indexOf(x) < 0) ph.push(x); });
        });
      });
      var h = '<p><b>Prix : ' + E(art[0]) + ' ' + aV(d.nom) + '</b></p>';
      var pr = d.cout && d.cout.prix;
      if (pr && art[4] && pr[art[4]] != null) h += '<ul><li>' + E(art[4].charAt(0).toUpperCase() + art[4].slice(1)) + ' : ≈ ' + virg(pr[art[4]]) + ' € (estimation du guide)</li></ul>'
        + '<p class="note">Estimation à partir du niveau des prix national (Banque mondiale, ' + E(d.cout.annee) + ') : ' + aV(d.nom) + ', les prix sont en moyenne à ' + Math.round(d.cout.indice * 100) + ' % de ceux de la France.</p>';
      else if (d.cout) h += '<p>Niveau des prix ' + aV(d.nom) + ' : en moyenne <b>' + Math.round(d.cout.indice * 100) + ' %</b> de celui de la France (Banque mondiale, ' + E(d.cout.annee) + ') : comptez à peu près ce que vous payeriez en France multiplié par ' + virg(Math.round(d.cout.indice * 100) / 100) + '.</p>';
      if (ph.length) h += '<p>Prix cités par le guide Wikivoyage ' + deV(d.nom) + ' :</p>' + ph.slice(0, 5).map(function (x) { return '<p class="q-extrait">' + E(x) + '</p>'; }).join('')
        + '<p class="note">Texte Wikivoyage (contributeurs, CC BY-SA)' + (d.complet && d.complet.guide_source && d.complet.guide_source.url ? ', <a href="' + E(d.complet.guide_source.url) + '" rel="noopener" target="_blank">article</a>' : '') + ' : ces prix ont été écrits à une date inconnue et peuvent être anciens ; ils donnent un ordre de grandeur, pas un tarif.</p>';
      else h += '<p>Le guide Wikivoyage ' + deV(d.nom) + ' ne cite pas de prix pour cet article.</p>';
      if (d.devise && d.devise !== 'EUR' && d.taux) h += '<p>Change : 1 € ≈ ' + virg(Math.round(d.taux * 100) / 100) + ' ' + E(d.devise) + ' (Banque centrale européenne) ; demandez « convertir 1000 ' + E(d.devise) + ' en euros » pour un montant précis.</p>';
      h += '<p>Pour tout le budget : « budget ' + aV(d.nom) + ' », « manger pas cher ' + aV(d.nom) + ' », « faut-il des espèces ' + aV(d.nom) + ' ? ».</p>';
      return h;
    });
  }
  /* 01/01/2027 (archives de tout : journal des lieux lu par la boîte) : « qu'est-ce qui a changé à Lyon ? », « nouveaux
     restaurants à Lyon », « lieux fermés définitivement à Lyon », « les horaires du musée X ont-ils changé ? » : journal des
     changements OpenStreetMap relevés par le guide (d.changements, 30 derniers, robot_osm.py), 0 octet de plus. */
  var CHAMP_CHG = { nom: 'nom', horaires: 'horaires', adresse: 'adresse', type: 'catégorie', payant: 'entrée payante', site: 'site web', telephone: 'téléphone', fauteuil: 'accès en fauteuil' };
  function changementsQ(q0, d, f) {
    var q = ' ' + norm(q0) + ' ';
    var horaires = / (changements? d horaires?|nouveaux? horaires?) /.test(q) || (/ horaires? /.test(q) && / (change|changes|changees?|bouge|modifies?|modifiees?) /.test(q));
    var nouveaux = / (nouveaux? (lieux?|restaurants?|bars?|cafes?|hotels?|adresses?|commerces?|boutiques?|musees?)|nouvelles? (adresses?|boutiques?)|(ce qui|lieux? qui) (a|ont) ouvert|ouvert recemment|vient d ouvrir|viennent d ouvrir) /.test(q);
    var fermes = / (lieux?|restaurants?|bars?|cafes?|commerces?|boutiques?|hotels?|adresses?) (fermes? definitivement|disparus?|qui (a|ont) (ferme|disparu))|(a|ont) ferme (recemment|definitivement)|fermetures? definitives?/.test(q);
    var tout = / (quoi de neuf|qu est ce qui a change|qu est ce qui change|ce qui a change|nouveautes?|derniers? changements?) /.test(q) && !/ (visa|conseils?|taux|devises?|monnaie|securite|formalites?|meteo|temps|population|heure|fuseau|prix) /.test(q);
    if (!(horaires || nouveaux || fermes || tout)) return '';
    var l = (d.changements || []).slice();
    var nomF = f && f.nom ? norm(f.nom) : '';
    if (nomF) l = l.filter(function (x) { return norm(x[2]) === nomF; });
    if (horaires) l = l.filter(function (x) { return x[1] === 'modifié' && x[3] === 'horaires'; });
    else if (nouveaux && !fermes) l = l.filter(function (x) { return x[1] === 'nouveau'; });
    var TYP = [[/ restaurants? /, /(restaurant|restauration|pizz|brasserie|fast)/i], [/ bars? /, /(bar|pub)/i], [/ cafes? /, /(café|salon de thé)/i], [/ hotels? /, /(hôtel|auberge|hostel|hébergement|maison d.hôtes|appartement)/i], [/ musees? /, /(musée|galerie)/i]];
    var typ = null; TYP.forEach(function (t) { if (!typ && t[0].test(q)) typ = t[1]; });
    if (typ && !nomF) l = l.filter(function (x) { return x[1] !== 'modifié' && typ.test(x[3] || ''); });
    else if (fermes && !nouveaux) l = l.filter(function (x) { return x[1] === 'disparu'; });
    var quoi = horaires ? ['changement d’horaires', 'changements d’horaires'] : nouveaux && !fermes ? ['nouveau lieu', 'nouveaux lieux'] : fermes && !nouveaux ? ['lieu disparu', 'lieux disparus'] : ['changement', 'changements'];
    var note = '<p class="note">Archives du guide : à chaque nouvelle lecture d’OpenStreetMap (contributeurs, ODbL), environ une fois par semaine, les nouveaux lieux, les changements d’horaires, de nom ou d’adresse et les lieux qui ont disparu sont gardés avec leur date (les deux derniers mois ici ; tout l’historique dans la page Archives du guide). Un changement relevé peut aussi être une correction faite par un contributeur.</p>';
    if (!l.length) return '<p>Aucun ' + quoi[0] + ' relevé' + (nomF ? ' pour <b>' + E(f.nom) + '</b>' : '') + ' ' + aV(d.nom) + ' ces deux derniers mois dans les lectures d’OpenStreetMap du guide.</p>' + note;
    var J = function (x) { return '<b>' + E(dateFr(x[0]).slice(0, 5)) + '</b> : '; };
    var li = l.slice(0, 15).map(function (x) {
      if (x[1] === 'nouveau') return '<li>' + J(x) + 'nouveau lieu, <b>' + E(x[2]) + '</b>' + (x[3] ? ' (' + E(x[3]) + ')' : '') + '</li>';
      if (x[1] === 'disparu') return '<li>' + J(x) + '<b>' + E(x[2]) + '</b>' + (x[3] ? ' (' + E(x[3]) + ')' : '') + ' n’apparaît plus dans OpenStreetMap (fermé ou retiré ?), vu pour la dernière fois le ' + E(dateFr(x[4]) || '?') + '</li>';
      return '<li>' + J(x) + E(x[2]) + ', ' + E(CHAMP_CHG[x[3]] || x[3]) + ' : ' + (x[4] == null || x[4] === '' ? 'non renseigné' : E(String(x[4]))) + ' → ' + (x[5] == null || x[5] === '' ? 'retiré' : E(String(x[5]))) + '</li>';
    }).join('');
    return '<p>' + (l.length > 1 ? l.length + ' ' + quoi[1] + ' relevés' : '1 ' + quoi[0] + ' relevé') + (nomF ? ' pour <b>' + E(f.nom) + '</b>' : '') + ' ' + aV(d.nom) + ' (les plus récents d’abord) :</p><ul>' + li + '</ul>' + note;
  }
  /* 01/01/2027 (Regard du voyageur, « Heures de pointe et jours d'affluence d'un lieu ») : « quand éviter la foule au
     Louvre ? » : indices tirés des horaires OpenStreetMap du lieu (jour de fermeture hebdomadaire → lendemain chargé,
     nocturnes plus calmes, heure d'ouverture), présentés comme des indices et non comme une mesure ; 0 octet de plus. */
  function fouleQ(q0, d, f) {
    var q = ' ' + norm(q0) + ' ';
    if (!f || !/ (eviter (la |les )?(foule|monde|queues?|files?( d attente)?|touristes)|moins de (monde|foule|touristes|queue)|sans (la )?(foule|queue)|peu de monde|heures? creuses?|heures? de pointe|affluence|bondee?s?|plein de monde|moment le plus calme|plus calme|faire la queue|files? d attente|attente) /.test(q)) return '';
    // fermetures exceptionnelles datées (« Dec 28-Jan 01 off ») et jours fériés (« PH off ») mises de côté : seule la semaine type compte ici
    var p = planHoraires(String(f.horaires || '').split(/\s*;\s*/).filter(function (x) { return !/^((jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)\b[^;]*|PH)\s*(off|closed)?$/i.test(x.trim()); }).join('; '));
    var note = '<p class="note">Indices tirés des horaires OpenStreetMap du lieu (contributeurs, ODbL), pas une mesure de fréquentation : vacances scolaires, jours fériés, expositions temporaires et gratuités changent tout. Réservez un créneau sur le site officiel quand c’est possible. La saison compte aussi : demandez « ' + E(d.nom) + ' est-elle bondée en août ? ».</p>';
    var gen = '<li>Arrivez <b>à l’ouverture</b> ou dans les <b>deux dernières heures</b> : le milieu de journée (11 h-15 h) est presque partout le plus chargé, avec les groupes.</li><li>Préférez la <b>semaine</b> au week-end, et évitez les jours fériés et les vacances scolaires du pays.</li>';
    if (!p || p === 'toujours') return '<p>Pour éviter la foule, <b>' + E(f.nom) + '</b>' + (p === 'toujours' ? ' (ouvert en permanence d’après OpenStreetMap)' : f.horaires ? ' (horaires trop particuliers pour que je les lise sans risque d’erreur : ' + E(heuresFr(f.horaires)) + ')' : ' (horaires non renseignés dans OpenStreetMap)') + ' :</p><ul>' + (p === 'toujours' ? '<li>Tôt le matin ou tard le soir, c’est presque toujours plus calme.</li>' : '') + gen + '</ul>' + note;
    var ferme = [], fin = [], debut = [];
    for (var j = 0; j < 7; j++) {
      if (!p[j].length) { ferme.push(j); continue; }
      fin[j] = Math.max.apply(null, p[j].map(function (r) { return r[1]; }));
      debut[j] = Math.min.apply(null, p[j].map(function (r) { return r[0]; }));
    }
    var ouverts = [0, 1, 2, 3, 4, 5, 6].filter(function (j) { return ferme.indexOf(j) < 0; });
    var fins = ouverts.map(function (j) { return fin[j]; }).sort(function (a, b) { return a - b; }), mediane = fins[Math.floor(fins.length / 2)];
    var noct = ouverts.filter(function (j) { return fin[j] >= mediane + 90 && fin[j] >= 19 * 60; });
    var li = [];
    if (ferme.length && ferme.length < 7) {
      var lend = ferme.map(function (j) { return (j + 1) % 7; }).filter(function (j) { return ferme.indexOf(j) < 0; });
      li.push('<li>Fermé le <b>' + ferme.map(function (j) { return JOURS_FR[j]; }).join(', ') + '</b>' + (lend.length ? ' : le <b>' + lend.map(function (j) { return JOURS_FR[j]; }).join(', ') + '</b>, lendemain de fermeture, est souvent plus chargé.' : '.') + '</li>');
    }
    if (noct.length) li.push('<li><b>Nocturne</b> le ' + noct.map(function (j) { return JOURS_FR[j] + ' (jusqu’à ' + hmFr(fin[j] % 1440) + ')'; }).join(', ') + ' : la fin de soirée est en général le moment le plus calme.</li>');
    var d0 = ouverts.length ? Math.min.apply(null, ouverts.map(function (j) { return debut[j]; })) : null;
    if (d0 != null) li.push('<li>Ouverture à <b>' + hmFr(d0) + '</b> (selon le jour) : être devant l’entrée un quart d’heure avant évite la première file.</li>');
    return '<p>Pour éviter la foule, <b>' + E(f.nom) + '</b> :</p><ul>' + li.join('') + gen + '</ul><p>Horaires : ' + E(heuresFr(f.horaires)) + '</p>' + note;
  }
  function medicQ(q0, d) {
    var q = ' ' + norm(q0) + ' ';
    if (!/(medicaments?|medocs?|traitement (medical|medicamenteux)|ordonnances?|insuline|seringues?|stupefiants?|psychotropes?|anti ?douleurs?|somniferes?|codeine|tramadol|ritaline|methylphenidate)/.test(q)) return null;
    if (/(pharmacie|ouvert|ou acheter|prix|horaires?)/.test(q) && !/(emporter|apporter|passer|douane|avion|valise|bagage|autoris|interdit|voyager avec|ramener)/.test(q)) return null;
    var sch = SCHENGEN.indexOf(' ' + (d.cc || '') + ' ') >= 0, fr = d.cc === 'FR';
    var fd = d.conseils && d.conseils.fd ? 'https://www.diplomatie.gouv.fr/fr/conseils-aux-voyageurs/conseils-par-pays-destination/' + d.conseils.fd + '/' : 'https://www.diplomatie.gouv.fr/fr/conseils-aux-voyageurs/conseils-par-pays-destination/';
    return '<p>Voyager avec un traitement médical ' + aV(d.nom) + ' (' + E(d.pays) + ') :</p><ul>'
      + '<li>Gardez les médicaments <b>dans leur boîte d’origine</b>, en bagage cabine, avec <b>l’ordonnance</b> (de préférence avec le nom de la molécule, car les noms de marque changent d’un pays à l’autre), en quantité adaptée à la durée du séjour.</li>'
      + '<li>Les médicaments liquides nécessaires pendant le vol échappent à la limite des 100 ml en cabine, sur présentation d’un justificatif ; pour l’insuline, les stylos et les seringues, emportez un certificat médical (en anglais si possible).</li>'
      + (fr ? '<li>Vous êtes déjà en France : pas de formalité pour un traitement personnel venant d’un autre pays de l’espace Schengen, hors stupéfiants et psychotropes (voir ci-dessous).</li>' : '')
      + (sch ? '<li><b>Espace Schengen</b> : pour un médicament classé <b>stupéfiant ou psychotrope</b> (certains antidouleurs, traitements du TDAH, de substitution…), demandez un <b>certificat Schengen</b> (article 75 de la convention d’application de l’accord de Schengen), rempli par le médecin qui prescrit et visé par l’autorité de santé du pays de départ (en France, l’agence régionale de santé) ; il couvre au plus 30 jours de traitement.</li>'
        : '<li><b>Hors espace Schengen</b>, chaque pays a ses règles : certains limitent ou interdisent des médicaments courants en France (codéine, tramadol, somnifères, stimulants du TDAH…) ou demandent une autorisation avant l’arrivée. Interrogez l’<b>ambassade du pays</b> avant de partir ; l’Organe international de contrôle des stupéfiants (OICS, Nations unies) publie aussi les règles déclarées par chaque pays.</li>')
      + '</ul><p>Règles de santé et d’entrée du pays : <a href="' + E(fd) + '" rel="noopener" target="_blank">Conseils aux voyageurs du ministère des Affaires étrangères</a> (rubrique « Santé »), qui font foi.' + lien(d, 'formalites', 'Formalités sur la fiche') + '</p>';
  }
  function taxiQ(q, d, f) {
    var n = ' ' + norm(q) + ' ';
    if (!(/ (taxis?|chauffeurs?|vtc|uber|grab|bolt|tuk tuk|rickshaw) /.test(n) && / (adresse|montrer|dire|emmener|amener|conduire|aller|ecrire|carte|expliquer|comprendre) /.test(n))
        || / (prix|tarifs?|combien|coute|pourboire|appeler|numero|telephone|station de taxi|ou prendre|arnaque) /.test(n)) return '';
    var lg = (d.langues_ici && d.langues_ici.length ? d.langues_ici : d.langues || []).map(function (x) { return String(x).toLowerCase().replace(/ (de |d’|du ).*$/, ''); });
    var ph = lg.map(function (x) { return TAXI_PH[x] ? [x, TAXI_PH[x]] : null; }).filter(Boolean)[0];
    var ville = E(d.nom) + (d.nom_local ? ' (' + E(d.nom_local) + ')' : '') + ', ' + E(d.pays);
    var carte = '<div class="q-taxi" style="border:2px solid currentColor;border-radius:12px;padding:14px;margin:8px 0;font-size:1.35em;line-height:1.35">'
      + (ph && ph[0] !== 'français' ? '<p lang="' + ({ anglais: 'en', espagnol: 'es', italien: 'it', allemand: 'de', portugais: 'pt', japonais: 'ja', chinois: 'zh', mandarin: 'zh', 'coréen': 'ko', russe: 'ru', arabe: 'ar' }[ph[0]] || '') + '" style="margin:0 0 8px">' + E(ph[1]) + '</p>' : '')
      + (f ? '<p style="margin:0"><b>' + E(f.nom_local || f.nom) + '</b>' + (f.nom_local && f.nom_local !== f.nom ? ' <small>(' + E(f.nom) + ')</small>' : '') + '</p>' + (f.adresse ? '<p style="margin:4px 0 0">' + E(f.adresse) + '</p>' : '') : '')
      + '<p style="margin:4px 0 0">' + ville + '</p>'
      + (f && f.lat != null ? '<p style="margin:6px 0 0;font-size:.7em">GPS : ' + f.lat + ', ' + f.lon + ' · <a href="https://www.openstreetmap.org/?mlat=' + f.lat + '&mlon=' + f.lon + '#map=18/' + f.lat + '/' + f.lon + '" target="_blank" rel="noopener">voir sur la carte</a></p>' : '')
      + (f && f.telephone ? '<p style="margin:4px 0 0;font-size:.7em">☎ ' + E(f.telephone) + '</p>' : '') + '</div>';
    return '<p>À montrer au chauffeur' + (ph && ph[0] !== 'français' ? ' (phrase en ' + E(ph[0]) + ')' : '') + ' : tournez l’écran vers lui, il n’y a rien à dire.</p>' + carte
      + '<p><button type="button" class="q-btn q-garder-taxi" data-titre="' + E((f ? (f.nom_local || f.nom) + ', ' : '') + d.nom) + '">📌 Garder dans Mon carnet (lisible sans réseau)</button></p>'
      + (f ? (f.adresse ? '' : '<p class="note">OpenStreetMap ne donne pas l’adresse de ce lieu : montrez aussi la carte (lien ci-dessus) ou le message de confirmation de votre réservation.</p>')
        : '<p class="note">Donnez le nom du lieu (« montrer au taxi l’adresse de l’hôtel Avenida », « aller à la gare en taxi ») pour avoir son adresse sur la carte. Les adresses sont celles d’OpenStreetMap, écrites comme dans le pays.</p>')
      + '<p class="note">Source : OpenStreetMap (contributeurs, ODbL) ; phrase traduite par le guide.</p>';
  }
  // Cuisine demandée (31/12/2026) : [nom affiché, motif cherché dans le champ « cuisine » des lieux (en français, robot_lieux.py)]
  var CUI_Q = [
    [/ (pizzas?|pizzerias?) /, 'Pizzerias', /pizza/], [/ (italiens?|italiennes?) /, 'Restaurants italiens', /italienne|pizza|pâtes/],
    [/ (sushis?|sushi bars?) /, 'Restaurants de sushis', /sushi/], [/ (ramens?) /, 'Restaurants de ramen', /ramen|nouilles/], [/ (japonais|japonaises?) /, 'Restaurants japonais', /japonaise|sushi|ramen/],
    [/ (chinois|chinoises?|dim sum) /, 'Restaurants chinois', /chinoise|dim sum/], [/ (indiens?|indiennes?|curry) /, 'Restaurants indiens', /indienne|curry/],
    [/ (kebabs?|doner|durum) /, 'Kebabs', /kebab|turque/], [/ (burgers?|hamburgers?) /, 'Burgers', /burger/], [/ (crepes?|creperies?|galettes?) /, 'Crêperies', /crêpe|galette/],
    [/ (tapas|espagnols?|espagnoles?|paella) /, 'Restaurants espagnols et bars à tapas', /espagnole|tapas/], [/ (mexicains?|mexicaines?|tacos|burritos?) /, 'Restaurants mexicains', /mexicaine|tacos|tex-mex/],
    [/ (thais?|thailandais|thailandaises?) /, 'Restaurants thaïs', /thaïe/], [/ (vietnamiens?|vietnamiennes?|pho|bo bun) /, 'Restaurants vietnamiens', /vietnamienne/],
    [/ (libanais|libanaises?|falafels?) /, 'Restaurants libanais', /libanaise|falafel|orientale/], [/ (coreens?|coreennes?|bibimbap) /, 'Restaurants coréens', /coréenne/],
    [/ (marocains?|marocaines?|couscous|tajines?) /, 'Restaurants marocains', /marocaine|couscous/], [/ (grecs?|grecques?|gyros) /, 'Restaurants grecs', /grecque/],
    [/ (portugais|portugaises?) /, 'Restaurants portugais', /portugaise/], [/ (fruits de mer|poissons?|huitres?) /, 'Restaurants de poisson et de fruits de mer', /fruits de mer|poisson/],
    [/ (turcs?|turques?) /, 'Restaurants turcs', /turque|kebab/], [/ (africains?|africaines?|senegalais|ethiopiens?) /, 'Restaurants africains', /africaine|sénégalaise|éthiopienne/],
    [/ (glaces? (italiennes?|artisanales?)|glaciers? (artisanal|italien)|marchands? de glaces?|manger une glace|une glace) /, 'Glaciers', /glaces/], [/ (grillades?|steak house|steakhouse|barbecue) /, 'Grillades et barbecue', /grillades|barbecue/]
  ];
  function cuisineQ(n) {
    if (/ (vegan|vegetarien|halal|casher|kasher|sans gluten|enfants?|bebes?|chiens?|toilettes?) /.test(n)) return null;
    // « pizza Lyon » (deux mots), « où manger une pizza », « restaurant italien », mais pas « tour de Pise » ni « italien » seul (langue)
    var resto = / (restaurants?|restos?|manger|diner|dejeuner|ou trouver|meilleurs?|bons?|adresses?|cuisine|plats?|bars?|cafes?) /.test(n);
    for (var i = 0; i < CUI_Q.length; i++) {
      var c = CUI_Q[i];
      if (c[0].test(n) && (resto || i === 0 || / (fruits de mer|huitres?) /.test(n) || /^(Restaurants de sushis|Restaurants de ramen|Kebabs|Burgers|Crêperies)$/.test(c[1]) && !/ (recette|histoire|origine|parle|langue) /.test(n))) return [c[1], c[2]];
    }
    return null;
  }
  function voyageursQ(q, d, f, L) {
    var n = ' ' + norm(q) + ' ';
    function m_(x) { return x < 1 ? Math.max(10, Math.round(x * 100) * 10) + ' m' : virg(Math.round(x * 10) / 10) + ' km'; }
    var o = f && f.lat != null && f.rubrique !== 'manger' ? f : d, de = o === f ? 'de ' + E(f.nom) : 'du centre ' + deV(d.nom);
    function proches(l) { l.forEach(function (x) { x._d = distKm(o.lat, o.lon, x.lat, x.lon); }); return l.sort(function (a, b) { return a._d - b._d; }); }
    function ligne(x, plus) { return '<b>' + E(x.nom) + '</b>, ' + E((x.type || '').toLowerCase()) + (plus ? ' (' + plus + ')' : '') + ', ' + m_(x._d) + (x.adresse ? ' · ' + E(x.adresse) : '') + (x.horaires ? ' · 🕒 ' + E(typeof heuresFr === 'function' ? heuresFr(x.horaires) : x.horaires) : ''); }
    var src = '<p class="note">Source : OpenStreetMap (contributeurs, ODbL). À confirmer sur place.</p>';
    // En famille (29/12/2026, Regard du voyageur « enfants, suite ») : restaurants, cafés, hôtels et magasins signalés avec une
    // table à langer, des chaises hautes ou un coin enfants (OpenStreetMap changing_table, highchair, kids_area : champ « enfants »)
    if (!/ (toilettes?|wc|sanitaires?) /.test(n) && (/ (chaises? hautes?|chaises? bebe|rehausseurs?|coins? (enfants?|jeux)|espaces? (enfants?|jeux)|kids? (area|corner|friendly)|family friendly|tables? a langer|langer) /.test(n)
        || (/ (restaurants?|restos?|cafes?|manger|dejeuner|diner|hotels?|dormir|hebergements?) /.test(n) && / (enfants?|bebes?|famille|familles|familial|familiaux|poussettes?|tout petits?) /.test(n)))) {
      var rubE = / (hotels?|dormir|hebergements?) /.test(n) ? 'dormir' : / (restaurants?|restos?|cafes?|manger|dejeuner|diner) /.test(n) ? 'manger' : '';
      var le = (L || []).filter(function (x) { return x.lat != null && x.enfants && (!rubE || x.rubrique === rubE); });
      if (!le.length) return 'Aucun' + (rubE === 'dormir' ? ' hébergement' : rubE === 'manger' ? ' restaurant ni café' : 'e adresse') + ' ' + aV(d.nom) + ' n’est encore signalé' + (rubE ? '' : 'e') + ' avec une table à langer, des chaises hautes ou un coin enfants dans OpenStreetMap (champs « changing_table », « highchair » et « kids_area », collectés depuis le 29 décembre 2026 : la fiche se complète au fil des passages des robots). Beaucoup d’établissements en ont sans que ce soit renseigné : demandez en réservant. Pour les sorties, essayez « que faire avec des enfants ' + aV(d.nom) + ' ».' + lien(d);
      return (rubE === 'dormir' ? 'Hébergements' : rubE === 'manger' ? 'Restaurants et cafés' : 'Adresses') + ' pratiques avec des enfants ' + aV(d.nom) + ' (' + cpt(le.length, 'adresse signalée', 'adresses signalées') + '), les plus proches ' + de + ' :'
        + liste(proches(le).slice(0, 10), function (x) { return ligne(x, x.enfants); }) + src;
    }
    // 31/12/2026 (feuille de route, Plats) : « pizza à Lyon », « restaurant japonais à Paris », « ramen Paris » : restaurants de la
    // fiche filtrés par leur cuisine OpenStreetMap (champ « cuisine », traduit par robot_lieux.py), les plus proches d'abord.
    var cuiQ = cuisineQ(n);
    if (cuiQ && !/ (horaires?|ouverts?|ferme|telephone|adresse de|prix|coute|combien|histoire|recette|origine) /.test(n)) {
      var lc = (L || []).filter(function (x) { return x.lat != null && x.cuisine && (x.rubrique === 'manger' || /^(Restaurant|Restauration rapide|Café|Glacier)$/.test(x.type)) && cuiQ[1].test(x.cuisine.toLowerCase()); });
      if (!lc.length) return 'Aucune adresse ' + aV(d.nom) + ' n’est encore signalée dans la catégorie « ' + cuiQ[0].toLowerCase() + ' » dans OpenStreetMap (champ « cuisine »). Beaucoup d’adresses n’indiquent pas leur cuisine : voyez la liste complète de la fiche.' + lien(d, 'manger', 'Où manger');
      proches(lc);
      return cuiQ[0] + ' ' + aV(d.nom) + ' (' + cpt(lc.length, 'adresse signalée', 'adresses signalées') + '), les plus proches ' + de + ' :'
        + liste(lc.slice(0, 10), function (x) { return ligne(x, 'cuisine ' + x.cuisine); }) + src + lien(d, 'manger', 'Toutes les adresses pour manger');
    }
    // Arrivée de nuit (31/12/2026, idée du Regard du voyageur) : « j'arrive à 23 h à l'aéroport de Lisbonne », « atterrir de nuit à Rome » :
    // aéroport le plus proche, hôtels autour de lui, adresses ouvertes 24 h/24 (horaires OpenStreetMap), comment rejoindre le centre.
    if (/ (aeroport|atterri[rs]?|atterrissage|vol|avion) /.test(n) && / (nuit|tard|minuit|23 ?h|22 ?h|00 ?h|0 ?h|1 ?h|2 ?h|3 ?h|4 ?h|5 ?h|soir|matin tot|tot le matin) /.test(n)
        && / (arrive|arrivee|arriver|atterri[rs]?|atterrissage|debarque|dormir|hotel|rejoindre|aller) /.test(n) && (d.aeroports || []).length) {
      var ap = d.aeroports[0], hn = '<p>Aéroport le plus proche : <b>' + E(ap.nom) + '</b> (' + E(ap.code) + '), à ' + nb(ap.km) + ' km ' + deV(d.nom) + '.</p>';
      var h24 = function (x) { return /24\/7|24 ?h ?\/ ?24|00:00-24:00/.test(x.horaires || ''); };
      if (ap.lat != null) {
        var pres = (L || []).filter(function (x) { return x.lat != null && (x.rubrique === 'dormir' || h24(x)); });
        pres.forEach(function (x) { x._d = distKm(ap.lat, ap.lon, x.lat, x.lon); });
        var ho = pres.filter(function (x) { return x.rubrique === 'dormir' && x._d <= 8; }).sort(function (a, b) { return a._d - b._d; }).slice(0, 6);
        var ou = pres.filter(function (x) { return x.rubrique !== 'dormir' && h24(x) && x._d <= 10; }).sort(function (a, b) { return a._d - b._d; }).slice(0, 5);
        hn += ho.length ? '<p><b>Dormir près de l’aéroport</b> (à moins de 8 km) :</p>' + liste(ho, function (x) { return ligne(x).replace(/, [\d,]+ (k?m)/, ', ' + m_(x._d) + ' de l’aéroport'); }) : '<p>Aucun hébergement recensé à moins de 8 km de l’aéroport dans OpenStreetMap.</p>';
        if (ou.length) hn += '<p><b>Ouvert 24 h/24 près de l’aéroport</b> :</p>' + liste(ou, function (x) { return ligne(x).replace(/, [\d,]+ (k?m)/, ', ' + m_(x._d) + ' de l’aéroport'); });
      }
      return hn + (d.aller ? '<p><b>Rejoindre le centre</b> : ' + E(d.aller) + '</p>' : '') + '<p class="note">De nuit, les transports en commun s’arrêtent souvent vers minuit : vérifiez le dernier départ sur le site de l’aéroport, et prenez un taxi à la station officielle (pour l’adresse : « montrer au taxi l’adresse de l’hôtel X »).</p>' + src + lien(d, 'guide-aller', 'Voir comment s’y rendre');
    }
    // Végétariens et végans
    if (/ (vegan|vegans|vegane|veganes|vegetalien|vegetaliens|vegetarien|vegetarienne|vegetariens|vegetariennes|veggie|sans viande) /.test(n)) {
      var vg = / (vegan|vegans|vegane|veganes|vegetalien|vegetaliens) /.test(n);
      var l = (L || []).filter(function (x) { return x.rubrique === 'manger' && x.lat != null && x.vege && (!vg || /vég?an|végans/.test(x.vege)); });
      if (!l.length && vg) l = (L || []).filter(function (x) { return x.rubrique === 'manger' && x.lat != null && x.vege; });
      if (!l.length) return 'Aucun restaurant ni café ' + aV(d.nom) + ' n’est encore signalé ' + (vg ? 'végan' : 'végétarien') + ' dans OpenStreetMap (champs « diet » et « cuisine », collectés depuis le 15 décembre 2026 : la fiche se complète au fil des passages des robots). Beaucoup de restaurants proposent des plats sans viande sans que ce soit renseigné.' + lien(d);
      proches(l); l.sort(function (a, b) { return (/^(végan|végétarien)$/.test(b.vege) ? 1 : 0) - (/^(végan|végétarien)$/.test(a.vege) ? 1 : 0) || a._d - b._d; });
      return (vg ? 'Adresses véganes' : 'Adresses végétariennes') + ' ' + aV(d.nom) + ' (' + cpt(l.length, 'adresse signalée', 'adresses signalées') + ') : d’abord les restaurants entièrement ' + (vg ? 'végans' : 'végétariens') + ', puis ceux qui proposent des plats ' + (vg ? 'végans' : 'végétariens') + ', les plus proches ' + de + ' :'
        + liste(l.slice(0, 10), function (x) { return ligne(x, x.vege); }) + src;
    }
    // Voyager avec son chien
    if (/ (chiens?|toutous?|animaux|animal de compagnie|animaux de compagnie|dog friendly|pet friendly) /.test(n) && !/ (chaud|chaude|hot dog) /.test(n)) {
      var parcsC = (L || []).filter(function (x) { return x.type === 'Parc à chiens' && x.lat != null; });
      if (/ (parcs? (a|pour) chiens?|caniparc|espaces? canins?|aires? canines?|promener|promenade|courir|liberte) /.test(n)) {
        if (!parcsC.length) return 'Aucun parc à chiens (espace canin) n’est encore recensé ' + aV(d.nom) + ' dans OpenStreetMap (collecte commencée le 15 décembre 2026). Les grands parcs de la ville acceptent souvent les chiens en laisse : renseignez-vous sur place.' + lien(d);
        return 'Parcs et espaces pour chiens ' + aV(d.nom) + ', les plus proches ' + de + ' :' + liste(proches(parcsC).slice(0, 8), function (x) { return ligne(x); }) + src;
      }
      var rubC = / (hotels?|dormir|logements?|hebergements?|chambres?|auberges?|campings?) /.test(n) ? 'dormir' : / (restaurants?|manger|cafes?|bars?|terrasses?) /.test(n) ? 'manger' : '';
      var lc = (L || []).filter(function (x) { return x.lat != null && (x.chiens === 'oui' || x.chiens === 'en terrasse') && (!rubC || x.rubrique === rubC); });
      if (!lc.length && !parcsC.length) return 'Aucune adresse ' + aV(d.nom) + ' n’est encore signalée comme acceptant les chiens dans OpenStreetMap (champs « dog » et « pets », collectés depuis le 15 décembre 2026). Appelez l’établissement avant de réserver.' + lien(d);
      var hc = lc.length ? (rubC === 'dormir' ? 'Hébergements' : rubC === 'manger' ? 'Restaurants, cafés et bars' : 'Adresses') + ' qui acceptent les chiens ' + aV(d.nom) + ' (' + cpt(lc.length, 'signalée', 'signalées') + '), les plus proches ' + de + ' :' + liste(proches(lc).slice(0, 10), function (x) { return ligne(x, x.chiens === 'en terrasse' ? 'en terrasse seulement' : 'chiens acceptés'); })
        // 21/12/2026 : « hôtel acceptant les chiens à Prague » ne répondait que « Source : OpenStreetMap » (aucun hôtel signalé, mais des parcs à chiens)
        : '<p>Aucun ' + (rubC === 'dormir' ? 'hébergement' : 'restaurant, café ni bar') + ' ' + aV(d.nom) + ' n’est encore signalé comme acceptant les chiens dans OpenStreetMap : appelez l’établissement avant de réserver.</p>';
      if (parcsC.length && (!rubC || !lc.length)) hc += '<p><b>Parcs à chiens</b> :</p>' + liste(proches(parcsC).slice(0, 4), function (x) { return ligne(x); });
      return hc + src;
    }
    // Petit budget : dormir et manger pas cher
    if (/ (pas cher|pas chers|pas chere|bon marche|petit budget|petits budgets|economique|economiques|low cost|moins cher|moins chers|budget serre|routard|backpack) /.test(n)) {
      if (/ (dormir|hotels?|logements?|hebergements?|nuit|nuits|auberges?|hostels?|campings?|chambres?) /.test(n)) {
        var ld = (L || []).filter(function (x) { return x.rubrique === 'dormir' && x.lat != null && /^(Auberge de jeunesse|Camping|Maison d’hôtes)$/.test(x.type); });
        var rang = { 'Auberge de jeunesse': 0, 'Camping': 1, 'Maison d’hôtes': 2 };
        if (!ld.length) return 'Aucune auberge de jeunesse, aucun camping ni maison d’hôtes n’est recensé ' + aV(d.nom) + ' dans OpenStreetMap. Les hôtels de la fiche (onglet « Dormir ») restent la solution ; comparez les prix sur les sites de réservation.' + lien(d);
        proches(ld); ld.sort(function (a, b) { return rang[a.type] - rang[b.type] || a._d - b._d; });
        return 'Dormir pas cher ' + aV(d.nom) + ' : auberges de jeunesse, campings et maisons d’hôtes (' + cpt(ld.length, 'adresse', 'adresses') + '), les plus proches ' + de + '. OpenStreetMap ne donne pas les prix : ce sont les types d’hébergement en général les moins chers.'
          + liste(ld.slice(0, 10), function (x) { return ligne(x); }) + src;
      }
      if (/ (manger|restaurants?|repas|dejeuner|diner|bouffe|snack|sur le pouce|cuisine) /.test(n)) {
        var lm = (L || []).filter(function (x) { return x.lat != null && (x.type === 'Restauration rapide' || (x.rubrique === 'acheter' && /^(Marché|Boulangerie)$/.test(x.type))); });
        (d.marches || []).forEach(function (m) { if (m.lat != null && !lm.some(function (x) { return x.nom === m.nom; })) lm.push({ nom: m.nom, type: 'Marché', lat: m.lat, lon: m.lon }); });
        if (!lm.length) return 'Aucune adresse de restauration rapide, aucun marché ni boulangerie n’est recensé ' + aV(d.nom) + ' dans OpenStreetMap.' + lien(d);
        proches(lm);
        var gr = function (t) { return lm.filter(function (x) { return t.test(x.type); }); };
        var h2 = 'Manger pas cher ' + aV(d.nom) + ', les adresses les plus proches ' + de + ' (OpenStreetMap ne donne pas les prix : ce sont les solutions en général les moins chères) :';
        [['Sur le pouce (restauration rapide, kebabs, sandwichs…)', /^Restauration rapide$/], ['Marchés (produits frais, en-cas)', /^Marché$/], ['Boulangeries', /^Boulangerie$/]].forEach(function (g) {
          var x = gr(g[1]); if (x.length) h2 += '<p><b>' + g[0] + '</b></p>' + liste(x.slice(0, 5), function (y) { return ligne(y); });
        });
        return h2 + src;
      }
    }
    // Parcs naturels régionaux et réserves naturelles (Wikidata, CC0)
    // 29/12/2026 : « parcs naturels près d'ici ? » (sans « régionaux ») partait vers les textes du guide : parcs nationaux ET réserves
    var natG = / (parcs? naturels?|parcs? nature|coins? de nature|nature sauvage) /.test(n) && !/ (regionaux|regional|nationa) /.test(n);
    if (natG || / (parcs? naturels? regionaux|parc naturel regional|parcs? regionaux|reserves? naturelles?|reserve naturelle|aires? protegees?|espaces? naturels?) /.test(n)) {
      var natP = natG && (d.parcs || []).length ? '<p>Parcs nationaux dont le centre est à moins de 100 km : ' + d.parcs.slice(0, 6).map(function (x) { return '<b>' + E(x[0]) + '</b>' + (x[1] != null ? ' (' + x[1] + ' km)' : ''); }).join(', ') + '.' + lien(d, 'parcs', 'Voir') + '</p>' : '';
      if (!d.parcs_autres) return natP || manque(d, 'les parcs naturels régionaux et réserves naturelles proches');
      if (natP && !d.parcs_autres.length) return natP;
      var PA = d.parcs_autres;
      if (/ reserves? /.test(n)) { var r2 = PA.filter(function (x) { return x[2] === 'reserve'; }); if (r2.length) PA = r2; }
      else if (/ regionaux| regional /.test(n)) { var r3 = PA.filter(function (x) { return x[2] === 'regional'; }); if (r3.length) PA = r3; }
      if (!PA.length) return 'Aucun parc naturel régional ni réserve naturelle (avec un article Wikipédia) dont le centre est à moins de 50 km ' + deV(d.nom) + ' (Wikidata, CC0).' + ((d.parcs || []).length ? ' Parcs nationaux proches : ' + d.parcs.map(function (x) { return E(x[0]); }).join(', ') + '.' : '');
      return natP + 'Parcs naturels régionaux et réserves naturelles dont le centre est à moins de 50 km ' + deV(d.nom) + ' :' + liste(PA, function (x) {
        return '<b>' + E(x[0]) + '</b> : ' + (x[2] === 'regional' ? 'parc naturel régional' : 'réserve naturelle') + ', centre à ' + x[1] + ' km' + (x[3] ? ', ' + (x[3] >= 100 ? nb(x[3]) : String(x[3]).replace('.', ',')) + ' km²' : '');
      }) + 'Source : Wikidata (CC0) ; distance à vol d’oiseau jusqu’au point central.' + lien(d, 'parcs-regionaux', 'Voir la fiche');
    }
    return '';
  }
  /* Voyageurs d'affaires et en voiture électrique (01/12/2026) : « borne de recharge près de la gare de Lyon »,
     « coworking à Lisbonne », « café avec wifi à Nantes », « hôtel avec wifi gratuit à Rome ». Données OpenStreetMap de la fiche. */
  function pratiquesPro(q, d, f, L) {
    var n = ' ' + norm(q) + ' ';
    function m_(x) { return x < 1 ? Math.max(10, Math.round(x * 100) * 10) + ' m' : virg(Math.round(x * 10) / 10) + ' km'; }
    function carte(x) { return ' · <a href="https://www.openstreetmap.org/?mlat=' + x.lat + '&mlon=' + x.lon + '#map=19/' + x.lat + '/' + x.lon + '" target="_blank" rel="noopener">voir sur la carte</a>'; }
    var o = f && f.lat != null ? f : d, de = f && f.lat != null ? 'de ' + E(f.nom) : 'du centre ' + deV(d.nom);
    if (/ (superchargeurs?|superchargers?) /.test(n) || (/ (bornes?|recharger?|recharges?) /.test(n) && / (electriques?|voitures?|vehicules?|autos?|tesla|bornes? de recharge) /.test(n) && !/ (telephone|portable|batterie externe|velo) /.test(n))) {
      var l = (d.bornes || []).filter(function (x) { return x.lat != null; });
      if (!l.length) return 'Aucune borne de recharge pour voiture électrique n’est encore recensée ' + aV(d.nom) + ' dans nos données (OpenStreetMap ; les robots les ajoutent au fil des nuits depuis le 1er décembre 2026). Les cartes Chargemap ou Open Charge Map recensent aussi les bornes du monde entier.' + lien(d);
      var rap = / (rapides?|superchargeurs?|superchargers?|ccs|chademo|dc) /.test(n);
      l.forEach(function (x) { x._d = distKm(o.lat, o.lon, x.lat, x.lon); });
      var fl = rap ? l.filter(function (x) { return x.puissance_kw >= 50 || /CCS|CHAdeMO|Tesla|DC/.test(x.prises || ''); }) : l, note = '';
      if (rap && !fl.length) { fl = l; note = '<p>Aucune borne rapide (50 kW ou plus) n’est signalée parmi les plus proches du centre : voici les autres.</p>'; }
      fl.sort(function (a, b) { return a._d - b._d; });
      return 'Bornes de recharge les plus proches ' + de + ' (' + cpt(d.nb_bornes || l.length, 'recensée', 'recensées') + ' ' + aV(d.nom) + ') :' + note
        + liste(fl.slice(0, 6), function (x) {
          var det = [];
          if (x.prises) det.push('prises : ' + E(x.prises));
          if (x.puissance_kw) det.push('jusqu’à ' + virg(x.puissance_kw) + ' kW');
          if (x.payant === 'non') det.push('gratuite'); else if (x.payant === 'oui') det.push('payante');
          if (x.exploitant) det.push(E(x.exploitant));
          return '<b>' + (x.nom ? E(x.nom) : m_(x._d)) + '</b>' + (x.nom ? ', ' + m_(x._d) : '') + ' à vol d’oiseau' + (det.length ? ' (' + det.join(', ') + ')' : '') + carte(x);
        }) + '<p class="note">Source : OpenStreetMap (contributeurs, ODbL). Disponibilité et prix à vérifier dans l’application de l’opérateur avant de vous déplacer.</p>';
    }
    // 01/01/2027 (Regard du voyageur : le jour du départ, après avoir rendu la chambre) : consignes et casiers OpenStreetMap
    if (/ (consignes?|casiers?|bagageries?|left luggage|luggage) /.test(n) || (/ (bagages?|valises?|sacs? a dos) /.test(n) && / (laisser|deposer|garder|stocker|entreposer|ou mettre) /.test(n))) {
      var cg = (d.consignes || []).filter(function (x) { return x.lat != null; });
      if (!cg.length) return 'Aucune consigne à bagages n’est encore recensée ' + aV(d.nom) + ' dans OpenStreetMap (le relevé se complète chaque semaine). Pensez à demander à votre hébergement : beaucoup gardent les valises le jour du départ ; les grandes gares ont souvent une consigne.' + lien(d);
      cg.forEach(function (x) { x._d = distKm(o.lat, o.lon, x.lat, x.lon); });
      cg.sort(function (a, b) { return a._d - b._d; });
      return 'Consignes à bagages les plus proches ' + de + ' (' + cpt(d.nb_consignes || cg.length, 'recensée', 'recensées') + ' ' + aV(d.nom) + ') :'
        + liste(cg.slice(0, 6), function (x) {
          var det = [];
          if (x.adresse) det.push(E(x.adresse));
          if (x.horaires) det.push('horaires : ' + E(typeof heuresFr === 'function' ? heuresFr(x.horaires) : x.horaires));
          return '<b>' + (x.nom ? E(x.nom) : m_(x._d)) + '</b>' + (x.nom ? ', ' + m_(x._d) : '') + ' à vol d’oiseau' + (det.length ? ' (' + det.join(', ') + ')' : '') + carte(x);
        }) + '<p class="note">Source : OpenStreetMap (contributeurs, ODbL). Horaires et prix à vérifier sur place ; votre hébergement peut aussi garder vos valises.</p>';
    }
    // 02/01/2027 (Regard du voyageur : lessive en voyage) : laveries automatiques et pressings OpenStreetMap (shop=laundry, dry_cleaning)
    if (/ (laveries?|laverie automatique|lavomatic|laundromat|laundry|pressings?|teinturerie|lessives?|laver (mon |mes |du |le )?(linge|vetements|affaires)|faire (une |la |ma )?lessive|machine a laver|lave linge|nettoyage a sec) /.test(n)) {
      var psg = / (pressings?|teinturerie|nettoyage a sec) /.test(n);
      var lv = (psg ? (d.pressings || []).concat(d.laveries || []) : (d.laveries || []).concat(d.pressings || [])).filter(function (x) { return x.lat != null; });
      if (!lv.length) return 'Aucune laverie ni aucun pressing n’est encore recensé ' + aV(d.nom) + ' dans OpenStreetMap (relevé depuis le 2 janvier 2027, il se complète chaque semaine). Demandez à votre hébergement : beaucoup d’auberges et d’appartements ont une machine à laver, et certains hôtels proposent un service de blanchisserie.' + lien(d);
      lv.forEach(function (x) { x._d = distKm(o.lat, o.lon, x.lat, x.lon); });
      lv.sort(function (a, b) { return a._d - b._d; });
      var nl_ = (d.nb_laveries || (d.laveries || []).length), np_ = (d.nb_pressings || (d.pressings || []).length);
      return (psg ? 'Pressings et laveries' : 'Laveries et pressings') + ' les plus proches ' + de + ' (' + (nl_ ? cpt(nl_, 'laverie recensée', 'laveries recensées') : '') + (nl_ && np_ ? ', ' : '') + (np_ ? cpt(np_, 'pressing recensé', 'pressings recensés') : '') + ' ' + aV(d.nom) + ') :'
        + liste(lv.slice(0, 6), function (x) {
          var det = [];
          if ((d.pressings || []).indexOf(x) >= 0) det.push('pressing');
          if (x.adresse) det.push(E(x.adresse));
          if (x.horaires) det.push('horaires : ' + E(typeof heuresFr === 'function' ? heuresFr(x.horaires) : x.horaires));
          return '<b>' + (x.nom ? E(x.nom) : m_(x._d)) + '</b>' + (x.nom ? ', ' + m_(x._d) : '') + ' à vol d’oiseau' + (det.length ? ' (' + det.join(', ') + ')' : '') + carte(x);
        }) + '<p class="note">Source : OpenStreetMap (contributeurs, ODbL). Une laverie automatique demande souvent des pièces : prévoyez de la monnaie ; horaires à vérifier sur place.</p>';
    }
    // 02/01/2027 (Regard du voyageur : voyager à vélo) : stations de réparation en libre-service (amenity=bicycle_repair_station),
    // magasins et locations de vélos de la fiche (OpenStreetMap)
    if (/ (reparer (mon |un |le |mes )?velos?|reparation (de |du )?velos?|crevaison|creve|pneu (creve|a plat)|chambre a air|pompe (a velo|pour (mon )?velo)|gonfler (mes |les )?pneus|atelier (de )?velos?|magasins? de velos?|velociste|bike (repair|shop)|louer (un )?velo|location de velos?) /.test(n)) {
      var rv = (d.reparation_velo || []).filter(function (x) { return x.lat != null; });
      var louer_ = / (louer|location) /.test(n);
      var mv = (L || []).filter(function (x) { return x.lat != null && (louer_ ? x.type === 'Location de vélos' : x.type === 'Magasin de vélos'); });
      [rv, mv].forEach(function (l) { l.forEach(function (x) { x._d = distKm(o.lat, o.lon, x.lat, x.lon); }); l.sort(function (a, b) { return a._d - b._d; }); });
      var h_ = '';
      if (!louer_) h_ += rv.length ? 'Stations de réparation de vélos en libre-service (pompe et outils) les plus proches ' + de + ' (' + cpt(d.nb_reparation_velo || rv.length, 'recensée', 'recensées') + ' ' + aV(d.nom) + ') :' + liste(rv.slice(0, 5), function (x) { return '<b>' + (x.nom ? E(x.nom) : m_(x._d)) + '</b>' + (x.nom ? ', ' + m_(x._d) : '') + ' à vol d’oiseau' + carte(x); })
        : '<p>Aucune station de réparation de vélos en libre-service n’est encore recensée ' + aV(d.nom) + ' dans OpenStreetMap (relevé depuis le 2 janvier 2027, il se complète chaque semaine).</p>';
      h_ += mv.length ? (louer_ ? 'Locations de vélos' : 'Magasins et ateliers de vélos') + ' les plus proches ' + de + ' :' + liste(mv.slice(0, 6), function (x) { return '<b>' + E(x.nom) + '</b>, ' + m_(x._d) + (x.adresse ? ' · ' + E(x.adresse) : '') + (x.horaires ? ' · 🕒 ' + E(typeof heuresFr === 'function' ? heuresFr(x.horaires) : x.horaires) : '') + carte(x); })
        : '<p>Aucun' + (louer_ ? 'e location' : ' magasin') + ' de vélos n’est recensé' + (louer_ ? 'e' : '') + ' dans la fiche ' + deV(d.nom) + '.</p>';
      return h_ + '<p class="note">Source : OpenStreetMap (contributeurs, ODbL). À confirmer sur place.</p>';
    }
    // 01/01/2027 (22 h, « espèces ou carte », 2e partie) : robot_paiements.py (Banque mondiale, Global Findex, CC BY 4.0), par pays
    var pmQ = d.paiements || {};
    var pmTxt = function () {
      var l = [];
      if (pmQ.numerique) l.push('<b>' + Math.round(pmQ.numerique[0]) + ' %</b> des adultes du pays' + (d.pays ? ' (' + E(d.pays) + ')' : '') + ' ont payé ou reçu de l’argent par carte, téléphone ou virement dans l’année (' + E(pmQ.numerique[1]) + ')');
      if (pmQ.carte) l.push('<b>' + Math.round(pmQ.carte[0]) + ' %</b> ont payé en magasin par carte ou téléphone (' + E(pmQ.carte[1]) + ')');
      if (pmQ.compte) l.push(Math.round(pmQ.compte[0]) + ' % ont un compte en banque ou de monnaie mobile (' + E(pmQ.compte[1]) + ')');
      if (pmQ.atm) l.push(nb(Math.round(pmQ.atm[0])) + ' distributeurs de billets pour 100 000 adultes (' + E(pmQ.atm[1]) + (pmQ.fr && pmQ.fr.atm ? ' ; en France : ' + nb(Math.round(pmQ.fr.atm[0])) : '') + ')');
      return l.length ? liste(l, function (x) { return x; }) + '<p class="note">Source : Banque mondiale, enquête Global Findex et FMI (Financial Access Survey), CC BY 4.0 ; chiffres du pays entier, les villes paient en général plus par carte que les campagnes.</p>' : '';
    };
    if (/ (faut il (avoir |prendre |emporter )?(des |du )?(especes|liquide|cash|argent liquide)|especes ou (la )?carte|carte ou (des )?especes|payer (par |en |avec )(la |une |ma |les )?cartes?|paiements? (par |en )cartes?|cartes? (bancaires?|bleues?|de credit|visa|mastercard) (est elle |sont elles |est |sont )?(acceptees?|passent|passe|marchent|marche)|accepte(nt)? (t on |t il |t elle |t ils )?(la |les )?cartes?|paie t on (par |en )cartes?|payer sans contact|sans contact) /.test(n)) {
      var pct_ = pmQ.carte ? Math.min(pmQ.carte[0] + 15, pmQ.numerique ? pmQ.numerique[0] : 100) : (pmQ.numerique ? pmQ.numerique[0] : null);  // les achats par carte comptent d'abord (Japon : 98 % de paiements numériques, 68 % d'achats par carte)
      var avis_ = pct_ == null ? 'Nous n’avons pas de chiffre pour ce pays : prévoyez un peu d’espèces en plus de la carte.'
        : pct_ >= 90 ? 'Presque tout le monde paie par carte ou téléphone dans le pays : la carte passe dans la plupart des commerces, mais gardez un peu d’espèces pour les petits commerces, marchés, taxis, pourboires et toilettes payantes.'
        : pct_ >= 65 ? 'La carte passe dans la plupart des commerces des villes, mais les espèces restent courantes : prévoyez-en pour les marchés, petits restaurants, taxis et transports.'
        : 'Les espèces restent le moyen de paiement le plus sûr : retirez au distributeur d’une banque dès l’arrivée et gardez des petites coupures ; la carte sert surtout dans les hôtels et grandes enseignes.';
      var dq_ = (d.distributeurs || []).length;
      return 'Espèces ou carte ' + aV(d.nom) + ' ? ' + avis_ + pmTxt()
        + (d.devise ? '<p>Monnaie : <b>' + E(d.monnaie || d.devise) + '</b>' + (d.devise !== 'EUR' ? ' (' + E(d.devise) + ') ; refusez la « conversion dynamique » (payer dans votre monnaie), presque toujours plus chère' : '') + '.</p>' : '')
        + (dq_ ? '<p>' + cpt(d.nb_distributeurs || dq_, 'distributeur de billets recensé', 'distributeurs de billets recensés') + ' ' + aV(d.nom) + ' dans OpenStreetMap : demandez « où retirer de l’argent ' + aV(d.nom) + ' ? » pour les plus proches.</p>' : '') + lien(d);
    }
    // 01/01/2027 (19 h 15, Regard du voyageur « espèces ou carte ») : distributeurs de billets et bureaux de change OpenStreetMap
    var bch = / (bureaux? de change|changer (de l |mon |mes |des )?(argent|euros?|dollars?|devises?|billets?)|exchange office) /.test(n);
    if (bch || / (distributeurs? (de billets|automatiques?|d argent|de banque)?|dab|gab|atm|retirer (de l )?(argent|especes|liquide|cash)|retrait (d argent|d especes)|ou trouver (de l )?(argent|especes|liquide|cash)) /.test(n)) {
      var dt = ((bch ? d.bureaux_change : d.distributeurs) || []).filter(function (x) { return x.lat != null; });
      var quoi_ = bch ? ['bureau de change', 'recensé', 'recensés', 'Bureaux de change'] : ['distributeur de billets', 'recensé', 'recensés', 'Distributeurs de billets'];
      var cons_ = (d.devise && d.devise !== 'EUR' ? ' Monnaie : ' + E(d.monnaie || d.devise) + '.' : '') + ' Conseil : préférez un distributeur d’une banque (à l’intérieur ou près d’une agence) à ceux des boutiques de souvenirs, refusez la « conversion dynamique » (payer dans votre monnaie) et évitez les bureaux de change des aéroports, souvent plus chers.';
      if (pmQ.atm && !bch) cons_ += ' Dans le pays, on compte ' + nb(Math.round(pmQ.atm[0])) + ' distributeurs pour 100 000 adultes (FMI via la Banque mondiale, ' + E(pmQ.atm[1]) + (pmQ.fr && pmQ.fr.atm ? ' ; en France : ' + nb(Math.round(pmQ.fr.atm[0])) : '') + ').';
      if (!dt.length) return 'Aucun ' + quoi_[0] + ' n’est encore recensé ' + aV(d.nom) + ' dans OpenStreetMap (le relevé se complète chaque semaine, ville par ville).' + cons_ + lien(d);
      dt.forEach(function (x) { x._d = distKm(o.lat, o.lon, x.lat, x.lon); });
      dt.sort(function (a, b) { return a._d - b._d; });
      return quoi_[3] + ' les plus proches ' + de + ' (' + cpt(d['nb_' + (bch ? 'bureaux_change' : 'distributeurs')] || dt.length, quoi_[1], quoi_[2]) + ' ' + aV(d.nom) + ') :'
        + liste(dt.slice(0, 6), function (x) {
          var det = [];
          if (x.exploitant && x.exploitant !== x.nom) det.push(E(x.exploitant));
          if (x.adresse) det.push(E(x.adresse));
          if (x.horaires) det.push('horaires : ' + E(typeof heuresFr === 'function' ? heuresFr(x.horaires) : x.horaires));
          if (x.fauteuil === 'oui') det.push('accessible en fauteuil');
          return '<b>' + (x.nom ? E(x.nom) : m_(x._d)) + '</b>' + (x.nom ? ', ' + m_(x._d) : '') + ' à vol d’oiseau' + (det.length ? ' (' + det.join(', ') + ')' : '') + carte(x);
        }) + '<p>' + cons_.trim() + '</p><p class="note">Source : OpenStreetMap (contributeurs, ODbL) ; frais et plafonds de retrait à vérifier auprès de votre banque.</p>';
    }
    if (/ (co ?working|coworkings?|espaces? de travail partages?|bureaux? partages?) /.test(n)) {
      var c = (d.coworking || []).filter(function (x) { return x.lat != null; });
      if (!c.length) return 'Aucun espace de coworking n’est encore recensé ' + aV(d.nom) + ' dans OpenStreetMap (ou les robots ne sont pas encore passés). Les cafés signalés avec Wi-Fi peuvent dépanner : demandez « café avec wifi ' + aV(d.nom) + ' ».' + lien(d);
      c.forEach(function (x) { x._d = distKm(o.lat, o.lon, x.lat, x.lon); });
      c.sort(function (a, b) { return a._d - b._d; });
      return 'Espaces de coworking ' + aV(d.nom) + ' (' + cpt(d.nb_coworking || c.length, 'recensé', 'recensés') + '), du plus proche au plus loin ' + de + ' :'
        + liste(c.slice(0, 8), function (x) {
          var det = [];
          if (x.adresse) det.push(E(x.adresse));
          if (x.horaires) det.push('horaires : ' + E(typeof heuresFr === 'function' ? heuresFr(x.horaires) : x.horaires));
          if (x.wifi === 'oui') det.push('Wi-Fi');
          if (x.fauteuil === 'oui') det.push('accessible en fauteuil');
          return '<b>' + E(x.nom || 'Espace de coworking') + '</b>, ' + m_(x._d) + (det.length ? ' (' + det.join(', ') + ')' : '')
            + (x.site && /^https?:/.test(x.site) ? ' · <a href="' + E(x.site) + '" target="_blank" rel="noopener nofollow">site</a>' : '') + carte(x);
        }) + '<p class="note">Source : OpenStreetMap (contributeurs, ODbL). Tarifs et réservation sur le site de chaque espace.</p>';
    }
    if ((/ (wifi|wi fi) /.test(n) || (/ internet /.test(n) && / (cafes?|bars?|restaurants?|hotels?) /.test(n))) && !/ (code|mot de passe|carte sim|esim) /.test(n)) {
      if (f && f.rubrique !== 'voir' && !/ (avec|ou|quels?|quelles?|liste) /.test(n.replace(' ' + norm(f.nom) + ' ', ' ')))
        return E(f.nom) + ' : ' + (f.wifi === 'oui' ? 'Wi-Fi signalé' : f.wifi === 'payant' ? 'Wi-Fi payant signalé' : f.wifi === 'non' ? 'pas de Wi-Fi signalé' : 'Wi-Fi non renseigné') + ' dans OpenStreetMap (à confirmer sur place).';
      var rub = / (hotels?|dormir|logements?|auberges?|hebergements?) /.test(n) ? 'dormir' : 'manger';
      var w = (L || []).filter(function (x) { return x.rubrique === rub && (x.wifi === 'oui' || x.wifi === 'payant') && x.lat != null; });
      if (/ gratuits? /.test(n)) w = w.filter(function (x) { return x.wifi === 'oui'; });
      if (rub === 'manger' && / (cafes?|salons? de the) /.test(n)) { var w2 = w.filter(function (x) { return x.type === 'Café'; }); if (w2.length) w = w2; }
      var quoi = rub === 'dormir' ? 'hébergements' : 'cafés, bars et restaurants';
      if (!w.length) return 'Aucun de nos ' + quoi + ' ' + aV(d.nom) + ' n’est signalé avec Wi-Fi dans OpenStreetMap. Beaucoup en proposent sans que ce soit renseigné : demandez sur place.' + lien(d);
      w.forEach(function (x) { x._d = distKm(o.lat, o.lon, x.lat, x.lon); });
      w.sort(function (a, b) { return a._d - b._d; });
      return E(quoi.charAt(0).toUpperCase() + quoi.slice(1)) + ' avec Wi-Fi ' + aV(d.nom) + ' (' + cpt(w.length, 'adresse signalée', 'adresses signalées') + '), les plus proches ' + de + ' :'
        + liste(w.slice(0, 8), function (x) {
          return '<b>' + E(x.nom) + '</b>, ' + E((x.type || '').toLowerCase()) + ', ' + m_(x._d) + (x.wifi === 'payant' ? ' (Wi-Fi payant)' : '') + (x.adresse ? ' · ' + E(x.adresse) : '') + carte(x);
        }) + '<p class="note">Source : OpenStreetMap (contributeurs, ODbL), champ « internet_access ». À confirmer sur place.</p>';
    }
    return '';
  }
  /* Itinéraires, incontournables, où manger, autour de mon hébergement (demande de Pablo du 14/12/2026 : « à Prague, que des
     musées ») : static/visite.js, chargé à la première question de ce genre ; programme() reste la solution de secours. */
  var visiteP = null;
  function visite() {
    if (window.DMEV) return Promise.resolve(window.DMEV);
    if (!visiteP) visiteP = new Promise(function (ok, ko) { var s = document.createElement('script'); s.src = root + 'static/visite.js'; s.onload = function () { ok(window.DMEV); }; s.onerror = function () { visiteP = null; ko(new Error('visite')); }; document.head.appendChild(s); });
    return visiteP;
  }
  function visiteQ(q, rk, f) {
    var n = ' ' + norm(q) + ' ', k = joursDemandes(q);
    var verbe = / (faire|visiter|voir|programme|itineraire|passer|decouvrir|balade|parcours|circuit|propose|proposer|organiser) /.test(n);
    if (!rk && / (agenda|evenements?|manifestations?) /.test(n)) return null;  // « événements ce week-end à X » : l'agenda (31/12/2026)
    if (rk) {
      var quoi = / (manger|restaurants?|resto|dejeuner|diner|boire|bars?|cafes?) /.test(n) ? 'manger' : / (commerces?|magasins?|courses|boulangeries?|marches?|supermarches?) /.test(n) ? 'acheter' : / (voir|visiter|monuments?) /.test(n) ? 'voir' : '';
      if (/ (moi|ici|je suis|ma position) /.test(n)) return { m: 'autour', o: { km: rk, geo: true, quoi: quoi } };
      return { m: 'autour', o: { km: rk, quoi: quoi, point: f ? { lat: f.lat, lon: f.lon, nom: f.nom } : null } };
    }
    // 15/12/2026 (soir) : versions « s'il pleut » (lieux couverts) et « avec des enfants » de l'itinéraire (static/visite.js)
    var th = / (pleut|pleuvoir|pluie|pluvieux|pluvieuse|mauvais temps|temps gris|averses?) /.test(n) ? 'pluie' : / (enfants?|en famille|famille|kids|bambins?) /.test(n) ? 'enfants' : '';
    if (/ (demi journee|demie journee|une matinee|un apres midi|quelques heures|[1-4] ?h(eures?)?|deux heures|trois heures) /.test(n) && verbe) return { m: 'itin', k: 0.5, t: th };
    if (k) return { m: 'itin', k: k, t: th };
    if (th === 'pluie' && / (que faire|quoi faire|on fait quoi|que visiter|quoi visiter|que voir|occuper|activites?|itineraire|programme|visites?) /.test(n) && !/ (va t il|fera t il|prevision|demain|hier|derniers jours|en (janvier|fevrier|mars|avril|mai|juin|juillet|aout|septembre|octobre|novembre|decembre)) /.test(n)) return { m: 'itin', k: 1, t: 'pluie' };
    if (th === 'enfants' && / (itineraire|programme|parcours|circuit|journee) /.test(n) && verbe) return { m: 'itin', k: 1, t: 'enfants' };
    if (/ (ce soir|le soir|en soiree|une soiree|la nuit|cette nuit|sortir le soir|by night|apres le diner|vie nocturne) /.test(n) && / (faire|visiter|voir|sortir|balade|programme|itineraire|soiree|nocturne) /.test(n) && !/ (meteo|temps|temperature|lune|etoiles?|ciel|dormir|hotel|pharmacie|ouverts?) /.test(n)) return { m: 'itin', k: 0.5, t: 'soir' };
    // 21/12/2026 : « lune de miel à Lisbonne » (posée chaque jour depuis le 14/12) : la version « Le soir » (points de vue, ponts, dîner)
    if (/ (lune de miel|voyage de noces|en amoureux|romantiques?|week end a deux|en couple) /.test(n) && !/ (hotel|dormir|meteo|temps) /.test(n)) return { m: 'itin', k: 0.5, t: 'soir' };
    // 21/12/2026 : « Où se promener à X ? » (≈ 300 questions sans réponse) : une balade d'une demi-journée à pied
    if (/ (ou se promener|se promener|se balader|ou flaner|flaner|une promenade|faire une balade|balade a pied|promenade a pied) /.test(n) && !/ (chiens?|velo|voiture|randonnee|bateau) /.test(n)) return { m: 'itin', k: 0.5 };
    if (/ (itineraire|parcours|circuit|balade|programme|aujourd hui|ce week end) /.test(n) && verbe && !/ (velo|voiture|route|randonnee|train) /.test(n)) return { m: 'itin', k: / week end /.test(n) ? 2 : 1 };
    if (/ (crepes?|pizzas?|sushis?|burgers?|kebabs?|tapas|ramen|vegan|vegetarien|halal|casher|kasher|sans gluten|ouverts?|wifi|wi fi|terrasse|fauteuil|enfants?|bebes?|familles?|poussettes?|chaises? hautes?|langer|coins? enfants?|prix|coute|cher) /.test(n)) return null;
    if (/ (specialites?|plats? (typiques?|locaux|locales?|traditionnels?|du pays)|que manger|quoi manger|gouter|cuisine (locale|typique|traditionnelle)|gastronomie|manger local|manger typique) /.test(n)) return { m: 'manger', spec: 1 };
    if (/ (ou manger|manger|restaurants?|resto|ou dejeuner|ou diner|ou boire un verre|bons? restos?) /.test(n)) return { m: 'manger' };
    if (/ (autour|alentours?|environs|excursions?|enfants?|famille|gratuits?|pluie|soir|nuit|sport|plages?|ski|randonn|velo|shopping) /.test(n)) return null;
    if (/ (incontournables?|a ne pas manquer|immanquables?|que voir|quoi voir|a voir|que visiter|quoi visiter|lieux? (a voir|interessants?|a visiter)|meilleurs? (endroits|sites|lieux|choses)|que faire|quoi faire|on fait quoi|sais pas quoi faire|a faire|top \d+|monuments?|visiter) /.test(n)) return { m: 'inc' };
    return null;
  }
  /* « Que faire en 2 jours à Lisbonne ? » : programme jour par jour à partir des lieux à voir de la fiche,
     regroupés par proximité (un quartier par jour), avec une adresse pour manger près de chaque étape. Rien n'est stocké. */
  var NB_JOURS = { un: 1, une: 1, deux: 2, trois: 3, quatre: 4, cinq: 5 };
  function joursDemandes(q) {
    var n = norm(q), m = n.match(/\b([1-5]|un|une|deux|trois|quatre|cinq) (jours?|journees?)\b/);
    var k = m ? (NB_JOURS[m[1]] || +m[1]) : /week ?end/.test(n) ? 2 : 0;
    if (!k || !/(faire|visiter|voir|programme|itineraire|sejour|passer|decouvrir|circuit|week ?end)/.test(n)) return 0;
    return k;
  }
  function kmEntre(a, b) {
    var r = Math.PI / 180, x = (b.lon - a.lon) * r * Math.cos((a.lat + b.lat) * r / 2), y = (b.lat - a.lat) * r;
    return 6371 * Math.sqrt(x * x + y * y);
  }
  function programme(q, d, L) {
    var k = joursDemandes(q);
    if (!k) return null;
    var centre = d.lat != null ? { lat: d.lat, lon: d.lon } : null;
    var voir = L.filter(function (f) { return f.rubrique === 'voir' && f.lat != null && f.lon != null && (!centre || kmEntre(centre, f) < 12); });
    if (voir.length < 2) return null;
    // incontournables d'abord (Wikidata ou patrimoine mondial), puis l'ordre de la fiche (les plus renseignés)
    voir = voir.map(function (f, i) { return [f, (f.patrimoine_mondial ? 0 : f.wikidata ? 1 : 2) * 1e4 + i]; }).sort(function (a, b) { return a[1] - b[1]; }).map(function (x) { return x[0]; });
    var parJour = 4, choix = voir.slice(0, Math.min(voir.length, k * parJour * 2));
    k = Math.max(1, Math.min(k, Math.floor(choix.length / 2)));
    // un point de départ par jour : les lieux les mieux classés, assez éloignés les uns des autres
    var germes = [];
    choix.forEach(function (f) { if (germes.length < k && germes.every(function (g) { return kmEntre(g, f) > 1.2; })) germes.push(f); });
    choix.forEach(function (f) { if (germes.length < k && germes.indexOf(f) < 0) germes.push(f); });
    var jours = germes.map(function (g) { return [g]; });
    choix.forEach(function (f) {
      if (germes.indexOf(f) > -1) return;
      var best = -1, dm = 1e9;
      jours.forEach(function (j, i) { var dd = kmEntre(j[0], f); if (j.length < parJour && dd < dm) { dm = dd; best = i; } });
      if (best > -1 && dm < 6) jours[best].push(f);
    });
    // dans chaque journée, on va de proche en proche
    jours = jours.map(function (j) {
      var reste = j.slice(1), ordre = [j[0]];
      while (reste.length) { var der = ordre[ordre.length - 1], iMin = 0; reste.forEach(function (f, i) { if (kmEntre(der, f) < kmEntre(der, reste[iMin])) iMin = i; }); ordre.push(reste.splice(iMin, 1)[0]); }
      return ordre;
    });
    var manger = L.filter(function (f) { return f.rubrique === 'manger' && f.lat != null && f.lon != null; }), pris = {};
    var h = (k > 1 ? 'Proposition de programme sur <b>' + k + ' jours</b> ' : 'Proposition de programme pour <b>une journée</b> ') + aV(d.nom) + ', un secteur par jour pour limiter les trajets :';
    jours.forEach(function (j, i) {
      var tot = 0; for (var x = 1; x < j.length; x++) tot += kmEntre(j[x - 1], j[x]);
      var mid = j[Math.floor((j.length - 1) / 2)], resto = null, dr = 1e9;
      manger.forEach(function (f) { var dd = kmEntre(mid, f); if (!pris[f.nom] && dd < dr) { dr = dd; resto = f; } });
      if (resto && dr < 1.5) pris[resto.nom] = 1; else resto = null;
      h += '<p><b>' + (k > 1 ? 'Jour ' + (i + 1) : 'Le programme') + '</b> (' + (tot < 1 ? 'moins d’1 km' : 'environ ' + virg(Math.round(tot * 10) / 10) + ' km') + ' entre les étapes)</p>'
        + liste(j, function (f) { return '<b>' + E(f.nom) + '</b>, ' + E((f.type || '').toLowerCase()) + ((f.wikidata || f.patrimoine_mondial) ? ' ★' : '') + (f.horaires ? ' · ' + E(f.horaires) : ''); })
        + (resto ? '<p class="note">Pour manger près de là : ' + E(resto.nom) + (resto.cuisine ? ' (' + E(resto.cuisine) + ')' : '') + ', à ' + (dr < 0.1 ? 'quelques pas' : virg(Math.round(dr * 10) / 10) + ' km') + '.</p>' : '');
    });
    return h + '<p class="note">Programme calculé à partir des lieux de la fiche (OpenStreetMap, Wikidata), regroupés par proximité ; ★ = incontournable. Vérifiez les horaires avant de partir.</p>' + lien(d, 'voir', 'Voir tous les lieux');
  }
  /* Recherche dans tous les textes de la ville (Wikipédia, Wikivoyage) et du pays (conseils officiels) */
  function chercherTextes(q0, d) {
    var cle = d.slug;
    var p1 = textesCache[cle] ? Promise.resolve(textesCache[cle]) : (d.complet ? Promise.resolve({ resume: d.complet.resume, textes: d.complet.textes, guide: d.complet.guide })
      : lireJson(root + 'villes/' + d.slug + '/textes.json.gz').catch(function () { return {}; }));
    var p2 = d.cc ? lireJson(root + 'pays/' + d.cc.toLowerCase() + '/conseils.json.gz').catch(function () { return null; }) : Promise.resolve(null);
    return Promise.all([p1, p2]).then(function (r) {
      textesCache[cle] = r[0];
      var T = r[0] || {}, C = r[1], passages = [];
      var NOMS = { histoire: 'Histoire', geographie: 'Géographie', culture: 'Culture', patrimoine: 'Patrimoine', gastronomie: 'Gastronomie', economie: 'Économie', sport: 'Sport', transports: 'Transports',
        comprendre: 'Comprendre', aller: 'S’y rendre', circuler: 'Se déplacer', voir: 'À voir', faire: 'À faire', manger: 'Manger', sortir: 'Sortir', loger: 'Se loger', acheter: 'Acheter', securite: 'Sécurité', sante: 'Santé', communiquer: 'Communiquer', respecter: 'Coutumes', environs: 'Aux environs',
        avertissements: 'Zones à éviter', entree_sortie: 'Entrée et sortie', lois_culture: 'Lois et coutumes', catastrophes_climat: 'Catastrophes naturelles et climat', aide: 'Aide sur place' };
      function ajouter(texte, src, rub) { (texte || '').split(/\n+/).forEach(function (p) { p = p.trim(); if (p.length > 40) passages.push({ t: p, src: src, rub: rub }); }); }
      if (T.resume) ajouter(T.resume, 'Wikipédia', 'En bref');
      Object.keys(T.textes || {}).forEach(function (k) { ajouter(T.textes[k], 'Wikipédia', NOMS[k] || k); });
      Object.keys(T.guide || {}).forEach(function (k) { ajouter(T.guide[k], 'Wikivoyage', NOMS[k] || k); });
      if (C && C.sections) Object.keys(C.sections).forEach(function (k) {
        var titre = NOMS[k] || k;
        C.sections[k].forEach(function (b) { if (b[0] === 't') titre = b[1]; else if (b[1].length > 40) passages.push({ t: b[1], src: 'Conseils aux voyageurs (Canada)', rub: titre, pays: 1 }); });
      });
      var ws = mots(q0, d.nom);
      if (!ws.length) return null;
      passages.forEach(function (p) {
        var n = norm(p.t), r_ = norm(p.rub), s = 0;
        ws.forEach(function (w) { if (n.indexOf(w) > -1) s += w.length > 6 ? 1.6 : 1; if (r_.indexOf(w) > -1) s += 1; });
        p.s = s;
      });
      var best = passages.reduce(function (m_, p) { return Math.max(m_, p.s); }, 0);
      if (best < 1) return null;
      var top = passages.filter(function (p) { return p.s >= best * 0.6; }).sort(function (a, b) { return b.s - a.s || a.t.length - b.t.length; }).slice(0, 3);
      if (!top.length) return null;
      function surligner(t) { var h = E(t.length > 450 ? t.slice(0, 450) + '…' : t); ws.forEach(function (w) { h = h.replace(new RegExp('(' + w.replace(/[^a-z0-9]/g, '') + '[a-zà-ÿ]*)', 'gi'), '<mark>$1</mark>'); }); return h; }
      return 'Voici ce que disent nos sources :' + top.map(function (p) { return '<p class="q-extrait">' + surligner(p.t) + '<br><small>' + E(p.src) + ' · ' + E(p.rub) + (p.pays ? ' (' + E(d.pays) + ')' : '') + '</small></p>'; }).join('')
        + (C ? '<p><a href="' + root + 'pays/' + d.cc.toLowerCase() + '/conseils/">Tous les conseils pour ' + E(d.pays) + '</a></p>' : '');
    });
  }

  function repondre(q0, d) {
    var q = ' ' + norm(q0) + ' ', nv = norm(d && d.nom), qa = nv.length > 2 ? q.split(' ' + nv + ' ').join(' ') : q;
    // 21/12/2026 : les sujets se lisent sans le nom de la ville (« Burry Port » n'est pas une question de port, « Langue » ou
    // « Vieux-Habitants » ne sont pas des questions de langue ou d'habitants)
    var a = function (re) { return re.test(qa); };
    var m = moisCite(q.trim());
    // Questions précises que les sujets prévus comprendraient mal : directement la recherche dans les textes
    if (luneQ(q)) return lune(d, m, q);
    if (a(/(lever du soleil|coucher du soleil|se leve|se couche|duree du jour|longueur du jour|nuit polaire|soleil de minuit|heure doree|golden hour|heure bleue|blue hour)/)) return soleil(d, m, q);
    // 31/12/2026 (4e séance, « événements datés ») : agenda des offices de tourisme (DATAtourisme, villes françaises)
    if (a(/(agenda|evenements?|manifestations?|que se passe t il|ce week end|marches? de noel|sorties? culturelles?)/) && !a(/(histoire|historiques?|dates? cles)/)) {
      var ag = d.agenda || [];
      if (!ag.length) return (/^(FR|RE|GP|MQ|GF|YT)$/.test(d.cc || '') ? 'Aucun événement à venir n’est annoncé par les offices de tourisme pour ' + E(d.nom) + ' (DATAtourisme).' : 'L’agenda des offices de tourisme n’est collecté que pour la France (DATAtourisme). Pour ' + E(d.nom) + ', voyez les fêtes et festivals de la fiche.') + lien(d, 'fetes', 'Fêtes et festivals');
      var we = a(/ce week end/), auj = new Date(), lim = null;
      if (we) { var j6 = new Date(auj); j6.setDate(auj.getDate() + ((7 - auj.getDay()) % 7)); lim = j6.toISOString().slice(0, 10); }
      var l2 = lim ? ag.filter(function (x) { return x[1] <= lim; }) : ag;
      if (!l2.length) l2 = ag;
      return (lim && l2 !== ag ? 'Ce week-end ' : 'Prochains événements ') + aV(d.nom) + ' (offices de tourisme) :'
        + liste(l2.slice(0, 10), function (x) { return '<b>' + E(x[0]) + '</b> · ' + (x[2] && x[2] !== x[1] ? 'du ' + dateLongue(x[1]) + ' au ' + dateLongue(x[2]) : 'le ' + dateLongue(x[1])) + (x[3] ? ' · ' + E(x[3]) : ''); })
        + '<p class="note">Source : DATAtourisme, données des offices de tourisme (Licence Ouverte 2.0). Dates à confirmer auprès des organisateurs.</p>' + lien(d, 'agenda', 'Agenda sur la fiche');
    }
    // 21/12/2026 : qualité des eaux de baignade (France, classement officiel sur 4 saisons, robot_baignade.py)
    if (a(/(eaux? de baignade|qualite de l eau|eau (est )?(propre|sale|polluee)|se baigner|baignade (propre|surveillee|autorisee|interdite)|sites? de baignade)/) && !a(/robinet/)) {
      if (!d.baignade || !d.baignade.length) return (/^(FR|GP|MQ|GF|RE|YT)$/.test(d.cc || '') ? 'Aucun site de baignade officiellement suivi à moins de 10 km ' + deV(d.nom) + ' (contrôle sanitaire du ministère de la Santé).' : 'Le classement officiel des eaux de baignade n’est encore collecté que pour la France (data.gouv.fr) : pour ' + E(d.pays) + ', consultez les autorités locales ou, en Europe, le site de l’Agence européenne pour l’environnement.') + lien(d);
      return 'Qualité des eaux de baignade autour ' + deV(d.nom) + ' (classement officiel sur 4 saisons, directive européenne 2006/7/CE) :'
        + liste(d.baignade.slice(0, 10), function (x) { return '<b>' + E(x[0]) + '</b>' + (x[4] && x[4] !== d.nom ? ' (' + E(x[4]) + ')' : '') + ', ' + (x[2] < 1 ? 'moins de 1' : virg(x[2])) + ' km' + (x[3] === 'mer' ? ', mer' : x[3] === 'douce' ? ', eau douce' : '') + ' : <b>' + E(x[1] || 'non classé') + '</b>'; })
        + '<p class="note">Source : data.gouv.fr, « Qualité des sites de baignade », données du ministère de la Santé (Licence Ouverte 2.0). En saison, les résultats d’analyses récents sont sur baignades.sante.gouv.fr.</p>';
    }
    // 21/12/2026 : pourboire et eau du robinet, phrases de l'article Wikivoyage du pays (robot_pourboire_eau.py), citées telles quelles
    var pe = d.pourboire_eau, peq = a(/pourboire|service compris|laisser un tip/) ? 'pourboire' : a(/(eau du robinet|robinet|eau potable|boire l eau|eau courante)/) ? 'eau' : '';
    if (peq && pe && pe[peq] && pe[peq].length) return (peq === 'pourboire' ? 'Pourboire ' : 'Eau du robinet ') + '(' + E(d.pays) + '), d’après le guide Wikivoyage du pays :'
      + liste(pe[peq], function (x) { return '« ' + E(x) + ' »'; }) + '<p class="note">Source : <a href="' + E(pe.url || '') + '" rel="noopener" target="_blank">Wikivoyage, ' + E(pe.titre || d.pays) + '</a> (CC BY-SA 4.0). Usages valables pour l’ensemble du pays : vérifiez sur place.</p>';
    // 29/12/2026 (boîte à questions : 161 « Faut-il laisser un pourboire à X ? » sans réponse, Wikivoyage muet pour la plupart
    // des pays) : usage courant résumé par le guide (indicatif, aucun texte recopié), avec le guide Wikivoyage du pays en lien.
    var PB = {"FR": "service compris par la loi (« service compris ») : rien n’est dû ; laisser quelques pièces ou arrondir est un geste apprécié si le service a plu.", "BE": "service compris : arrondir ou laisser quelques euros si vous êtes satisfait, sans obligation.", "CH": "service compris dans les prix : arrondir est courant mais facultatif.", "LU": "service compris : arrondir ou laisser 5 à 10 % si vous êtes satisfait.", "MC": "service compris : arrondir est un geste apprécié, sans obligation.", "DE": "au restaurant, on arrondit ou on ajoute 5 à 10 %, en annonçant le total au serveur au moment de payer.", "AT": "au restaurant, on arrondit ou on ajoute 5 à 10 %, en annonçant le total au moment de payer.", "NL": "service compris : arrondir ou laisser 5 à 10 % si vous êtes satisfait.", "GB": "au restaurant, 10 à 12,5 % (souvent déjà ajouté sur l’addition comme « service charge » : vérifiez) ; pas d’usage au comptoir des pubs.", "IE": "au restaurant, 10 à 12,5 % si le service n’est pas déjà compté sur l’addition ; pas d’usage au comptoir des pubs.", "ES": "pas obligatoire : on laisse la petite monnaie ou quelques euros au restaurant si le service a plu.", "PT": "pas obligatoire : arrondir ou laisser 5 à 10 % au restaurant est apprécié.", "IT": "pas obligatoire : le « coperto » (couvert) figure souvent sur l’addition ; arrondir ou laisser quelques euros si vous êtes satisfait.", "GR": "au restaurant, 5 à 10 % ou l’appoint est apprécié.", "PL": "au restaurant, environ 10 % est courant si le service n’est pas inclus.", "CZ": "au restaurant, on arrondit ou on ajoute environ 10 %, en annonçant le total au moment de payer.", "SK": "au restaurant, on arrondit ou on ajoute 5 à 10 %.", "HU": "au restaurant, 10 à 15 % est courant ; vérifiez si des frais de service figurent déjà sur l’addition.", "BG": "au restaurant, environ 10 % est courant.", "RO": "au restaurant, environ 10 % est courant.", "HR": "pas obligatoire : arrondir ou laisser 5 à 10 % au restaurant est apprécié.", "RU": "au restaurant, 5 à 10 % est courant, sans obligation.", "TR": "au restaurant, 5 à 10 % est courant.", "SE": "service compris : arrondir est facultatif.", "NO": "service compris : arrondir est facultatif.", "DK": "service compris : arrondir est facultatif.", "FI": "service compris : pas d’usage particulier.", "IS": "service compris : pas d’usage de pourboire.", "US": "au restaurant, 15 à 20 % du montant avant taxes est attendu (le personnel en vit) ; 1 à 2 dollars par boisson au bar ; 15 à 20 % pour un taxi.", "PR": "comme aux États-Unis : 15 à 20 % au restaurant est attendu.", "CA": "au restaurant, 15 à 20 % du montant avant taxes est attendu ; de même pour les taxis et les coiffeurs.", "MX": "au restaurant, 10 à 15 % est attendu ; quelques pesos pour les services (porteurs, emballeurs au supermarché).", "AU": "pas d’usage obligatoire (les salaires incluent le service) ; 10 % au restaurant pour un très bon service.", "NZ": "pas d’usage obligatoire ; 10 % au restaurant pour un très bon service.", "JP": "pas de pourboire : il peut même gêner ; le service est compris.", "KR": "pas de pourboire en général ; certains hôtels ajoutent des frais de service.", "CN": "pas d’usage en général, sauf parfois pour les guides et dans les hôtels internationaux.", "TW": "pas d’usage ; des frais de service de 10 % figurent parfois sur l’addition.", "HK": "des frais de service de 10 % sont souvent ajoutés ; laisser en plus la petite monnaie est courant.", "SG": "des frais de service de 10 % sont en général ajoutés : pas de pourboire attendu en plus.", "TH": "pas obligatoire : laisser la monnaie ou 20 à 100 bahts au restaurant est apprécié ; vérifiez si des frais de service sont déjà comptés.", "VN": "pas obligatoire mais apprécié (guides, chauffeurs, restaurants pour touristes).", "KH": "pas obligatoire mais apprécié, surtout pour les guides et chauffeurs.", "LA": "pas obligatoire mais apprécié.", "ID": "des frais de service (5 à 10 %) figurent souvent sur l’addition ; sinon, arrondir est apprécié.", "MY": "des frais de service de 10 % sont souvent inclus ; pas d’usage en plus.", "PH": "des frais de service de 10 % sont souvent inclus ; sinon, environ 10 % est apprécié.", "MM": "pas obligatoire, apprécié pour les guides et le personnel des hôtels.", "IN": "au restaurant, 5 à 10 % si le service n’est pas déjà compté ; de petits pourboires sont courants pour les services.", "NP": "au restaurant, environ 10 % si le service n’est pas inclus ; usage établi pour les guides et porteurs de trek.", "LK": "des frais de service de 10 % sont souvent inclus ; un petit pourboire en plus est apprécié.", "AE": "des frais de service sont parfois inclus ; sinon, 10 % est apprécié.", "IL": "au restaurant, 10 à 15 % est attendu.", "JO": "au restaurant, environ 10 % est courant.", "MA": "usage répandu : environ 10 % au restaurant, quelques dirhams pour les petits services (porteurs, gardiens, guides).", "TN": "usage répandu : quelques dinars ou environ 10 % au restaurant.", "DZ": "pas de règle fixe : laisser la monnaie ou environ 10 % dans les restaurants est apprécié.", "EG": "usage très répandu (« bakchich ») : environ 10 % au restaurant, de petites sommes pour les services.", "ZA": "au restaurant, 10 à 15 % est attendu ; quelques rands aux gardiens de voiture et pompistes.", "BR": "des frais de service de 10 % (« serviço ») sont en général ajoutés à l’addition : rien de plus n’est attendu.", "AR": "au restaurant, environ 10 % est courant.", "CL": "au restaurant, 10 % (« propina ») est d’usage et souvent proposé au moment de payer.", "PE": "au restaurant, environ 10 % est courant.", "CO": "une « propina » de 10 % est souvent proposée sur l’addition (facultative).", "DO": "des frais de service de 10 % sont ajoutés par la loi ; un petit supplément est apprécié.", "CU": "apprécié et courant, au restaurant comme pour les services.", "CR": "des frais de service de 10 % sont inclus ; un supplément est facultatif.", "CI": "pas de règle fixe relevée pour ce pays : dans les restaurants pour voyageurs, environ 10 % est en général apprécié ; vérifiez si l’addition indique déjà des frais de service.", "GN": "pas de règle fixe relevée pour ce pays : dans les restaurants pour voyageurs, environ 10 % est en général apprécié ; vérifiez si l’addition indique déjà des frais de service.", "CD": "pas de règle fixe relevée pour ce pays : dans les restaurants pour voyageurs, environ 10 % est en général apprécié ; vérifiez si l’addition indique déjà des frais de service.", "GH": "pas de règle fixe relevée pour ce pays : dans les restaurants pour voyageurs, environ 10 % est en général apprécié ; vérifiez si l’addition indique déjà des frais de service.", "NG": "pas de règle fixe relevée pour ce pays : dans les restaurants pour voyageurs, environ 10 % est en général apprécié ; vérifiez si l’addition indique déjà des frais de service.", "ET": "pas de règle fixe relevée pour ce pays : dans les restaurants pour voyageurs, environ 10 % est en général apprécié ; vérifiez si l’addition indique déjà des frais de service.", "MG": "pas de règle fixe relevée pour ce pays : dans les restaurants pour voyageurs, environ 10 % est en général apprécié ; vérifiez si l’addition indique déjà des frais de service.", "SL": "pas de règle fixe relevée pour ce pays : dans les restaurants pour voyageurs, environ 10 % est en général apprécié ; vérifiez si l’addition indique déjà des frais de service.", "BW": "pas de règle fixe relevée pour ce pays : dans les restaurants pour voyageurs, environ 10 % est en général apprécié ; vérifiez si l’addition indique déjà des frais de service.", "ZW": "pas de règle fixe relevée pour ce pays : dans les restaurants pour voyageurs, environ 10 % est en général apprécié ; vérifiez si l’addition indique déjà des frais de service.", "SZ": "pas de règle fixe relevée pour ce pays : dans les restaurants pour voyageurs, environ 10 % est en général apprécié ; vérifiez si l’addition indique déjà des frais de service.", "TD": "pas de règle fixe relevée pour ce pays : dans les restaurants pour voyageurs, environ 10 % est en général apprécié ; vérifiez si l’addition indique déjà des frais de service.", "RW": "pas de règle fixe relevée pour ce pays : dans les restaurants pour voyageurs, environ 10 % est en général apprécié ; vérifiez si l’addition indique déjà des frais de service.", "AO": "pas de règle fixe relevée pour ce pays : dans les restaurants pour voyageurs, environ 10 % est en général apprécié ; vérifiez si l’addition indique déjà des frais de service.", "SD": "pas de règle fixe relevée pour ce pays : dans les restaurants pour voyageurs, environ 10 % est en général apprécié ; vérifiez si l’addition indique déjà des frais de service.", "SN": "pas de règle fixe relevée pour ce pays : dans les restaurants pour voyageurs, environ 10 % est en général apprécié ; vérifiez si l’addition indique déjà des frais de service.", "CM": "pas de règle fixe relevée pour ce pays : dans les restaurants pour voyageurs, environ 10 % est en général apprécié ; vérifiez si l’addition indique déjà des frais de service.", "KE": "pas de règle fixe relevée pour ce pays : dans les restaurants pour voyageurs, environ 10 % est en général apprécié ; vérifiez si l’addition indique déjà des frais de service.", "TZ": "pas de règle fixe relevée pour ce pays : dans les restaurants pour voyageurs, environ 10 % est en général apprécié ; vérifiez si l’addition indique déjà des frais de service.", "UG": "pas de règle fixe relevée pour ce pays : dans les restaurants pour voyageurs, environ 10 % est en général apprécié ; vérifiez si l’addition indique déjà des frais de service.", "ML": "pas de règle fixe relevée pour ce pays : dans les restaurants pour voyageurs, environ 10 % est en général apprécié ; vérifiez si l’addition indique déjà des frais de service.", "BF": "pas de règle fixe relevée pour ce pays : dans les restaurants pour voyageurs, environ 10 % est en général apprécié ; vérifiez si l’addition indique déjà des frais de service.", "BJ": "pas de règle fixe relevée pour ce pays : dans les restaurants pour voyageurs, environ 10 % est en général apprécié ; vérifiez si l’addition indique déjà des frais de service.", "TG": "pas de règle fixe relevée pour ce pays : dans les restaurants pour voyageurs, environ 10 % est en général apprécié ; vérifiez si l’addition indique déjà des frais de service."};
    if (peq === 'pourboire') return 'Pourboire (' + E(d.pays) + ') : ' + E(PB[d.cc] || 'pas de règle relevée pour ce pays : regardez si l’addition indique « service compris » ; à défaut, environ 10 % dans les restaurants pour voyageurs est en général bien reçu.')
      + '<p class="note">Usage courant résumé par Dix Mille Escales, à titre indicatif : les habitudes varient d’un établissement à l’autre' + (pe && pe.url ? ' ; voir aussi <a href="' + E(pe.url) + '" rel="noopener" target="_blank">Wikivoyage, ' + E(pe.titre || d.pays) + '</a>' : '') + '.</p>';
    if (a(/(robinet|potable|moustique|piqure|tenue|vetement|pourboire|marchand|taxi|tuk|rickshaw|mendi|voler|vol a la tire|pickpocket|femme seule|enfant|bebe|handicap|animal|chien|chat|drone|alcool|ramadan|religieu|temple|mosquee|eglise|photo)/)) return null;
    // D'où viennent les visiteurs (Eurostat, 05/12/2026) : chiffres de la région ou du pays, jamais présentés comme ceux de la ville
    if (a(/(d ou viennent|d ou vient|origine des (touristes|visiteurs|voyageurs)|nationalite des (touristes|visiteurs)|(touristes|visiteurs|voyageurs) etrangers|clientele etrangere|part des etrangers|combien d etrangers|beaucoup d etrangers|beaucoup de touristes (francais|etrangers|allemands|anglais|britanniques|belges))/)) {
      var vis = d.visiteurs;
      if (!vis) return 'Aucune statistique officielle sur l’origine des visiteurs n’est disponible pour ' + E(d.nom) + ' ni pour sa région (Eurostat couvre l’Europe, l’OCDE une soixantaine d’autres pays).' + lien(d);
      var vOC = vis.pays && vis.pays.source === 'OCDE', vTy = vis.pays && vis.pays.type === 'touristes' ? 'touristes' : 'visiteurs';
      var rv = '';
      if (vis.region) rv += 'Dans ' + (vis.region.nom ? 'la région ' + E(vis.region.nom) + ', où se trouve ' + E(d.nom) : 'la région où se trouve ' + E(d.nom)) + ', <b>' + virg(vis.region.etrangers_pct) + ' %</b> des nuitées en hébergement touristique sont le fait de visiteurs venus de l’étranger (' + E(vis.region.annee) + '). ';
      if (vis.pays && vis.pays.origines.length) rv += 'Pour l’ensemble du pays (' + E(d.pays) + ', ' + E(vis.pays.annee) + '), ' + (vOC ? 'part des arrivées de ' + vTy : 'part des nuitées') + ' selon le pays de résidence :'
        + liste(vis.pays.origines, function (o) { return E(o[1]) + (o[0] === d.cc ? ' (habitants du pays)' : '') + ' : ' + virg(o[2]) + ' %'; });
      else if (vis.pays && vis.pays.arrivees && vis.pays.arrivees.length) rv += 'Pour l’ensemble du pays (' + E(d.pays) + ', ' + E(vis.pays.annee) + '), principaux pays de résidence des ' + vTy + ' arrivés :'
        + liste(vis.pays.arrivees, function (o) { return E(o[1]) + ' : ' + String(o[2]).replace(/\B(?=(\d{3})+(?!\d))/g, '\u202f') + ' arrivées'; });
      return rv + 'Source : ' + (vOC ? 'OCDE (CC BY 4.0)' : 'Eurostat') + '. Aucun chiffre officiel n’existe pour la ville elle-même.' + lien(d, 'visiteurs', 'Voir sur la fiche');
    }
    // 31/12/2026 (4e séance, Regard du voyageur « décalage horaire et jet-lag ») : « comment supporter le jet lag à Tokyo ? »
    if (a(/(jet ?lag|decalage horaire.*(adapter|supporter|recuperer|eviter|fatigue|conseils?|gerer)|(adapter|supporter|recuperer|eviter|gerer|conseils?).*decalage horaire)/)) return heure(d) + jetlag(d);
    if (a(/ (quelle heure|l heure|heure locale|decalage|fuseau)/)) return heure(d);
    if (a(/(visa|passeport|formalit| entrer | entree |frontiere|esta |autorisation)/)) {
      if (!d.formalites) return manque(d, 'les formalités');
      var p = a(/belge/) ? 'Passeport belge' : a(/suisse/) ? 'Passeport suisse' : a(/canad|quebec/) ? 'Passeport canadien' : 'Passeport français';
      return '<b>' + p + '</b> pour aller ' + aV(d.nom) + ' (' + E(d.pays) + ') : ' + E(d.formalites[p]) + '. '
        + liste(Object.keys(d.formalites).filter(function (k) { return k !== p; }), function (k) { return E(k) + ' : ' + E(d.formalites[k]); })
        + (function () { // archives des formalités (08/12/2026) : changements gardés avec leur date
          var h_ = (d.formalites_hist || []).filter(function (x) { return x[1] === p; });
          if (h_.length < 2) return '';
          return 'Changements relevés pour le ' + E(p.toLowerCase()) + ' : ' + h_.slice(0, -1).map(function (x) { return 'le ' + E(+x[0].slice(8, 10) + ' ' + MOIS_Q[+x[0].slice(5, 7) - 1] + ' ' + x[0].slice(0, 4)) + ', « ' + E(x[2]) + ' »'; }).join(' ; ') + ' (avant : « ' + E(h_[h_.length - 1][2]) + ' »). ';
        })()
        + 'Vérifiez toujours avant de partir sur les Conseils aux voyageurs du ministère des Affaires étrangères.' + lien(d, 'formalites', 'Voir les formalités');
    }
    if (a(/(dangereu|danger|securi|risque|vigilance|attentat|est ce sur|est il sur|sans risque| ville sure | (est|c est) (une ville )?sure | est elle sure )/)) {  // « Est-ce que Cambridge est une ville sûre ? » (sans réponse, 29/12/2026)
      if (!d.securite) return manque(d, 'le niveau de sécurité');
      return 'Niveau de sécurité du pays (' + E(d.pays) + ') : <b>' + d.securite.niveau + ' sur 4, ' + E(d.securite.libelle.toLowerCase()) + '</b>, selon l’indicateur des autorités américaines. Consultez aussi les Conseils aux voyageurs du ministère français, qui font foi.' + lien(d, 'formalites', 'Détails');
    }
    // Catastrophes naturelles (GDACS, Commission européenne, CC BY 4.0), 08/12/2026
    // « cyclones à X » sans « alerte » ni « catastrophe » : trajectoires passées (IBTrACS, plus bas), pas les alertes GDACS
    if (a(/(catastrophe|cyclone|ouragan|typhon|inondation|crue|secheresse|incendie de foret|feu de foret|feux de foret|alerte)/) && !(a(/(cyclone|ouragan|typhon)/) && !a(/(alerte|en cours|catastrophe|actuel)/))) {
      var GDq = d.catastrophes, GTq = { EQ: 'séisme', TC: 'cyclone tropical', FL: 'inondation', VO: 'éruption volcanique', DR: 'sécheresse', WF: 'feu de forêt' }, GNq = { Red: 'rouge', Orange: 'orange', Green: 'verte' };
      var gq = function (e) { return '<b>' + (GTq[e[0]] || E(e[0])) + '</b>, alerte ' + (GNq[e[1]] || E(e[1])) + ', ' + (e[2] ? e[2].split('-').reverse().join('/') : '') + (e[4] ? ' – ' + E(e[4]) : ''); };
      if (!GDq) return 'Aucune alerte de catastrophe naturelle n’est enregistrée pour le pays (' + E(d.pays) + ') dans les archives GDACS du guide.';
      return (GDq.en_cours.length ? 'Alertes en cours ou récentes (' + E(d.pays) + ') :' + liste(GDq.en_cours, gq) : 'Aucune alerte en cours pour le pays (' + E(d.pays) + '). ')
        + (GDq.recentes.length ? 'Alertes orange et rouges des 12 derniers mois :' + liste(GDq.recentes, gq) : '')
        + (GDq.graves ? 'Depuis 2000 : <b>' + nb(GDq.graves) + '</b> alerte' + (GDq.graves > 1 ? 's' : '') + ' orange ou rouge. ' : '')
        + 'Source : GDACS, Commission européenne (CC BY 4.0). Suivez toujours les consignes des autorités locales.' + lien(d, 'catastrophes', 'Voir la fiche');
    }
    // Température de la mer (NOAA OISST v2.1, libre), 08/12/2026
    if (a(/(temperature de (la mer|l eau)|eau (est|sera)? ?(chaude|froide|bonne)|mer (est|sera)? ?(chaude|froide|bonne)|temperature de l ocean)/) && !a(/(piscine|plage de|plage du)/)) {
      var MEq = d.mer;
      if (!MEq || !MEq.jours || !MEq.jours.length) return 'Le guide ne relève pas de température de mer ' + aV(d.nom) + ' : aucune case de mer à moins de 30 km du centre (NOAA OISST).';
      var dq2 = MEq.jours[MEq.jours.length - 1];
      return 'La mer ' + aV(d.nom) + ' est à <b>' + String(dq2[1]).replace('.', ',') + ' °C</b> au large (relevé du ' + dq2[0].split('-').reverse().join('/') + ')'
        + (MEq.il_y_a_un_an ? ', contre ' + String(MEq.il_y_a_un_an[1]).replace('.', ',') + ' °C il y a un an' : '') + '. ' + (dq2[1] >= 24 ? 'Baignade très agréable.' : dq2[1] >= 20 ? 'Baignade agréable.' : dq2[1] >= 17 ? 'Fraîche, pour les courageux.' : 'Trop froide pour la plupart des baigneurs.')
        + ' Source : NOAA OISST v2.1 (réutilisation libre).' + lien(d, 'mer', 'Voir la fiche');
    }
    // Popularité (lectures de l'article Wikipédia, Wikimedia CC0), 08/12/2026
    if (a(/(populari|celebre ville|ville connue|consulte|frequente sur internet|tendance|a la mode)/) && !a(/(lieu|monument|musee|restaurant)/)) {
      var POq = d.popularite, MQ = ['janvier', 'février', 'mars', 'avril', 'mai', 'juin', 'juillet', 'août', 'septembre', 'octobre', 'novembre', 'décembre'];
      if (!POq) return manque(d, 'la popularité');
      var anq = (POq.annuel || []).filter(function (x) { var m = q.match(/(20[12][0-9])/); return m && String(x[0]) === m[1]; })[0];
      return (anq ? 'En ' + anq[0] + ', l’article Wikipédia sur ' + E(d.nom) + ' a été lu <b>' + nb(anq[1]) + ' fois</b>. ' : '')
        + 'Ces 12 derniers mois : <b>' + nb(POq.douze) + ' lectures</b> de l’article Wikipédia sur ' + E(d.nom) + (POq.evol != null ? ' (' + (POq.evol >= 0 ? '+' : '−') + Math.abs(POq.evol) + ' % sur un an)' : '')
        + (POq.rang && POq.rang[1] > 1 ? ', ' + POq.rang[0] + '<sup>e</sup> ville la plus consultée du pays sur ' + nb(POq.rang[1]) : '') + '.'
        + (POq.pic && POq.pic.length ? ' On s’y intéresse surtout en ' + POq.pic.map(function (i) { return MQ[i]; }).join(', ') + '.' : '')
        + ' Source : statistiques Wikimedia (CC0).' + lien(d, 'popularite', 'Voir l’évolution depuis 2015');
    }
    // Prix des carburants (villes françaises, flux officiel, Licence Ouverte 2.0), 08/12/2026
    if (a(/(carburant|essence|gazole|diesel|gasoil|sp ?95|sp ?98|e10|e85|gpl|station service|faire le plein)/)) {
      var CBq = d.carburants, eurq = function (p) { return p == null ? '–' : p.toFixed(3).replace('.', ',') + ' €'; }, CBNq = { Gazole: 'Gazole', E10: 'SP95-E10', SP98: 'SP98', SP95: 'SP95', E85: 'E85', GPLc: 'GPL' };
      if (!CBq) return 'Le guide relève les prix des carburants des villes françaises uniquement (flux officiel prix-carburants.gouv.fr)' + (d.cc === 'FR' ? ' : aucune station n’est recensée à moins de 5 km du centre ' + deV(d.nom) + '.' : '.');
      return 'Prix des carburants ' + aV(d.nom) + ' (' + nb(CBq.n) + ' station' + (CBq.n > 1 ? 's' : '') + ' à moins de 5 km, relevé du ' + CBq.maj.split('-').reverse().join('/') + ') :'
        + liste(Object.keys(CBq.prix), function (k) { return (CBNq[k] || E(k)) + ' : <b>' + eurq(CBq.prix[k][0]) + '</b> le litre en moyenne, ' + eurq(CBq.prix[k][1]) + ' au moins cher'; })
        + (CBq.moins_cheres && CBq.moins_cheres.length ? 'Le moins cher : ' + E(CBq.moins_cheres[0][2]) + ', ' + E(CBq.moins_cheres[0][3]) + ' (' + (CBNq[CBq.moins_cheres[0][0]] || '') + ' à ' + eurq(CBq.moins_cheres[0][1]) + '). ' : '')
        + 'Source : prix-carburants.gouv.fr (Licence Ouverte 2.0).' + lien(d, 'carburants', 'Voir la fiche');
    }
    if (a(/(combien|prix|cout|coute|cher|budget|argent)/) && !a(/(habitant|km|kilometre|temps de vol|heure)/)) {
      if (!d.cout) return 'La Banque mondiale ne publie pas de niveau des prix pour ' + E(d.pays || d.nom) + ' : le guide ne peut pas estimer un budget fiable pour ' + E(d.nom) + '.'
        + (d.monnaie || d.devise ? ' On y paie en <b>' + E(d.monnaie || d.devise) + '</b>' + (d.taux ? ' (1 € ≈ ' + virg(Math.round(d.taux * 100) / 100) + ' ' + E(d.devise) + ', Banque centrale européenne)' : '') + '.' : '')
        + ' Comptez plutôt sur les prix affichés par les hébergements et restaurants de la fiche.' + lien(d);  /* Nouméa, 01/01/2027 : territoire absent des données Banque mondiale */
      var pr = d.cout.prix;
      return aV(d.nom, 1) + ', les prix sont en moyenne à <b>' + Math.round(d.cout.indice * 100) + ' %</b> de ceux de la France. Estimations par personne :'
        + liste(Object.keys(pr), function (k) { return E(k.charAt(0).toUpperCase() + k.slice(1)) + ' : ≈ ' + virg(pr[k]) + ' €'; })
        + 'Estimation à partir du niveau des prix national (Banque mondiale, ' + E(d.cout.annee) + ').' + lien(d, 'budget', 'Voir le budget');
    }
    if (a(/(monnaie|devise| change |taux|payer|euros? )/)) {
      return aV(d.nom, 1) + ', on paie en <b>' + E(d.monnaie || 'monnaie locale') + '</b>' + (d.devise ? ' (' + E(d.devise) + ')' : '') + '.'
        + (d.taux ? ' Aujourd’hui, 1 € vaut environ <b>' + virg(Math.round(d.taux * 100) / 100) + ' ' + E(d.devise) + '</b> (Banque centrale européenne).' : (d.devise === 'EUR' ? ' C’est l’euro, comme en France.' : ''));
    }
    // 31/12/2026 (Regard du voyageur : voyageurs sourds ou malentendants) : robot_langue_signes.py (Wikidata CC0), par pays
    if (a(/(langue des signes|langues des signes|sourds?|malentendants?)/)) return d.signes && d.signes.length ? 'Langue(s) des signes en usage ' + (d.pays ? 'dans le pays (' + E(d.pays) + ')' : '') + ' : <b>' + E(d.signes.join(', ')) + '</b> (Wikidata, CC0).' : manque(d, 'la langue des signes');
    if (a(/(langue|parle|parler)/) && d.langues_ici && d.langues_ici.length) return 'Langue(s) officielle(s) ' + aV(d.nom) + ' (ville ou région, Wikidata) : <b>' + E(d.langues_ici.join(', ')) + '</b>.' + (d.langues && d.langues.length ? ' Pour tout le pays (' + E(d.pays) + ') : ' + E(d.langues.join(', ')) + '.' : '');  // 31/12/2026 : Montréal, Barcelone, Genève
    if (a(/(langue|parle|parler)/)) return d.langues && d.langues.length ? 'Langue(s) officielle(s) ou principale(s) du pays (' + E(d.pays) + ') : <b>' + E(d.langues.join(', ')) + '</b>. Selon la région, on n’y parle pas forcément toutes ces langues ' + aV(d.nom) + '.' : manque(d, 'les langues');
    // Changement d'heure (base des fuseaux horaires IANA intégrée au navigateur, domaine public), 08/12/2026
    if (a(/(changement d.heure|change.t.on d.heure|heure d.ete|heure d.hiver)/) && d.fuseau) {
      try {
        var zq = d.fuseau, gq = function (t) { var o = {}; new Intl.DateTimeFormat('en-US', { timeZone: zq, hour12: false, year: 'numeric', month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit' }).formatToParts(t).forEach(function (x) { o[x.type] = x.value; }); return Math.round((Date.UTC(+o.year, +o.month - 1, +o.day, +o.hour % 24, +o.minute) - t.getTime()) / 60000); };
        var n0 = new Date(), t0 = Date.UTC(n0.getUTCFullYear(), n0.getUTCMonth(), n0.getUTCDate(), 12), o0 = gq(new Date(t0)), chg = [];
        for (var k = 1; k <= 400 && chg.length < 2; k++) { var ok = gq(new Date(t0 + k * 864e5)); if (ok !== o0) { var th = t0 + (k - 1) * 864e5; while (gq(new Date(th)) === o0 && th < t0 + k * 864e5) th += 36e5; chg.push([new Date(th), ok - o0]); o0 = ok; } }
        var fq = function (c) { return '<b>' + new Intl.DateTimeFormat('fr-FR', { timeZone: zq, weekday: 'long', day: 'numeric', month: 'long', year: 'numeric' }).format(c[0]) + '</b> : on ' + (c[1] > 0 ? 'avance' : 'recule') + ' les montres de ' + (Math.abs(c[1]) % 60 ? Math.abs(c[1]) + ' min' : Math.abs(c[1]) / 60 + ' h'); };
        return chg.length ? 'Prochains changements d’heure ' + aV(d.nom) + ' (fuseau ' + E(zq) + ') :' + liste(chg, fq) + 'Source : base des fuseaux horaires IANA (domaine public), calcul fait par votre navigateur.'
          : 'Pas de changement d’heure ' + aV(d.nom) + ' : la même heure toute l’année (fuseau ' + E(zq) + ', base des fuseaux horaires IANA, domaine public).';
      } catch (e) { /* navigateur trop ancien : question suivante */ }
    }
    if (a(/(indicatif|telephone)/)) return 'L’indicatif téléphonique est le <b>' + E(d.indicatif) + '</b> (' + E(d.pays) + ').';
    if (a(/capitale/)) return d.capitale === d.nom ? E(d.nom) + ' est la capitale du pays (' + E(d.pays) + ').' : 'La capitale du pays (' + E(d.pays) + ') est <b>' + E(d.capitale) + '</b>.';
    if (a(/ (maire|dirige)/)) return d.maire ? 'Le maire ' + deV(d.nom) + ' est <b>' + E(d.maire) + '</b> (source Wikidata).' : manque(d, 'le nom du maire');
    // Tsunamis (NOAA NCEI) et cyclones (NOAA IBTrACS), domaine public, 08/12/2026 au soir
    var dNq = function (x) { var ML = ['janvier', 'février', 'mars', 'avril', 'mai', 'juin', 'juillet', 'août', 'septembre', 'octobre', 'novembre', 'décembre'], ng = x.charAt(0) === '-', p = (ng ? x.slice(1) : x).split('-'), an = parseInt(p[0], 10) + (ng ? ' av. J.-C.' : ''), m = parseInt(p[1], 10) || 0, j = parseInt(p[2], 10) || 0; return m && j ? j + ' ' + ML[m - 1] + ' ' + an : m ? ML[m - 1] + ' ' + an : String(an); };
    if (a(/(tsunami|raz.de.maree)/)) {
      var TQ = d.risques || {};
      return TQ.tsunamis ? '<b>' + nb(TQ.tsunamis_n) + ' tsunami' + (TQ.tsunamis_n > 1 ? 's' : '') + '</b> observé' + (TQ.tsunamis_n > 1 ? 's' : '') + ' sur les côtes à moins de 50 km ' + deV(d.nom) + (TQ.tsunami_max ? ' ; la plus haute vague : <b>' + String(TQ.tsunami_max[0]).replace('.', ',') + ' m</b> (' + dNq(TQ.tsunami_max[1]) + ')' : '') + (TQ.tsunamis_n > 1 ? '. Les plus récents :' : ' :')
          + liste(TQ.tsunamis, function (x) { return dNq(x[0]) + ' : ' + E(x[1]) + (x[3] ? ', vague de ' + String(x[3]).replace('.', ',') + ' m' : '') + (x[4] ? ', ' + nb(x[4]) + ' mort' + (x[4] > 1 ? 's' : '') : ''); }) + 'Source : base mondiale des tsunamis historiques de la NOAA NCEI (domaine public).' + lien(d, 'tsunamis-cyclones', 'Voir la fiche')
        : 'Aucun tsunami recensé sur les côtes à moins de 50 km ' + deV(d.nom) + ' dans la base mondiale des tsunamis historiques de la NOAA NCEI (domaine public).';
    }
    if (a(/(cyclone|ouragan|typhon|tempete tropicale|saison des pluies cycl)/)) {
      var CQ = d.risques || {}, MLq = ['janvier', 'février', 'mars', 'avril', 'mai', 'juin', 'juillet', 'août', 'septembre', 'octobre', 'novembre', 'décembre'];
      if (!CQ.cyclones) return 'Aucune tempête tropicale (63 km/h ou plus) n’est passée à moins de 150 km ' + deV(d.nom) + ' depuis 1980, d’après les trajectoires IBTrACS de la NOAA (domaine public).';
      var mo = CQ.cyclones_mois, tot = mo.reduce(function (x, y) { return x + y; }, 0) || 1, ix = [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11];
      var top = ix.slice().sort(function (x, y) { return mo[y] - mo[x] || x - y; }).slice(0, 4).sort(function (x, y) { return x - y; }).filter(function (i) { return mo[i] && mo[i] / tot >= 0.15; });
      if (!top.length) top = [ix.reduce(function (x, y) { return mo[y] > mo[x] ? y : x; }, 0)];
      return '<b>' + nb(CQ.cyclones_n) + ' tempête' + (CQ.cyclones_n > 1 ? 's' : '') + ' tropicale' + (CQ.cyclones_n > 1 ? 's' : '') + '</b> ' + (CQ.cyclones_n > 1 ? 'sont passées' : 'est passée') + ' à moins de 150 km ' + deV(d.nom) + ' depuis 1980' + (CQ.ouragans_n ? ', dont ' + nb(CQ.ouragans_n) + ' à la force d’un ouragan, typhon ou cyclone' : '') + '. Saison des cyclones : <b>' + top.map(function (i) { return MLq[i]; }).join(', ') + '</b>. Les plus violentes :'
        + liste(CQ.cyclones, function (x) { return '<b>' + E(x[1] || 'sans nom') + '</b> (' + x[0].slice(8, 10) + '/' + x[0].slice(5, 7) + '/' + x[0].slice(0, 4) + ') : ' + x[2] + ' km/h, à ' + x[3] + ' km'; }) + 'Source : trajectoires IBTrACS de la NOAA (domaine public).' + lien(d, 'tsunamis-cyclones', 'Voir la fiche');
    }
    // Parcs nationaux (Wikidata, CC0), 14/12/2026 : « parcs nationaux près de Grenoble », « y a-t-il un parc national autour de X »
    if (a(/(parcs? nationa|parcs? naturels? nationa|national parks?)/)) {
      if (!d.parcs) return manque(d, 'les parcs nationaux proches');
      var PC = d.parcs;
      if (!PC.length) return 'Aucun parc national recensé dont le centre est à moins de 100 km ' + deV(d.nom) + ' (Wikidata, CC0). Demandez aussi « réserves naturelles près de ' + E(d.nom) + ' ».';
      return (PC.length > 1 ? '<b>' + PC.length + ' parcs nationaux</b> dont le centre est à moins de 100 km ' : 'Un parc national dont le centre est à moins de 100 km ') + deV(d.nom) + ' :' + liste(PC, function (x) {
        return '<b>' + E(x[0]) + '</b> : centre à ' + x[1] + ' km' + (x[2] ? ', ' + (x[2] >= 100 ? nb(x[2]) : String(x[2]).replace('.', ',')) + ' km²' : '') + (x[3] ? ', créé en ' + x[3] : '') + (x[4] ? ', catégorie UICN ' + x[4] : '');
      }) + 'Source : Wikidata (CC0) ; distance à vol d’oiseau jusqu’au point central du parc.' + lien(d, 'parcs', 'Voir la fiche');
    }
    // Séismes (USGS, domaine public) et volcans (Wikidata, CC0), 08/12/2026
    if (a(/(seisme|tremblement|sismi|volcan|eruption)/)) {
      var RQ = d.risques || {}, mgq = function (m) { return String(m).replace('.', ','); }, dq = function (s) { return s.slice(8, 10) + '/' + s.slice(5, 7) + '/' + s.slice(0, 4); };
      if (a(/(meurtri|victime|morts?\b|deadl)/)) return RQ.meurtriers ? '<b>' + nb(RQ.meurtriers_n) + ' séisme' + (RQ.meurtriers_n > 1 ? 's' : '') + ' meurtrier' + (RQ.meurtriers_n > 1 ? 's' : '') + '</b> recensé' + (RQ.meurtriers_n > 1 ? 's' : '') + ' depuis l’Antiquité à moins de 300 km ' + deV(d.nom) + ' (' + nb(RQ.meurtriers_morts) + ' victimes au total)' + (RQ.meurtriers_n > 1 ? '. Les plus meurtriers :' : ' :') + liste(RQ.meurtriers, function (x) { return dNq(x[0]) + ' : ' + E(x[1]) + (x[3] ? ', magnitude ' + mgq(x[3]) : '') + ', <b>' + nb(x[4]) + ' mort' + (x[4] > 1 ? 's' : '') + '</b>'; }) + 'Source : base des séismes significatifs de la NOAA NCEI (domaine public).' + lien(d, 'seismes-volcans', 'Voir la fiche')
        : 'Aucun séisme meurtrier recensé à moins de 300 km ' + deV(d.nom) + ' dans la base des séismes significatifs de la NOAA NCEI (domaine public).';
      if (a(/eruption/) && RQ.eruptions) return '<b>' + nb(RQ.eruptions_n) + ' éruption' + (RQ.eruptions_n > 1 ? 's' : '') + ' significative' + (RQ.eruptions_n > 1 ? 's' : '') + '</b> (victimes, dégâts ou forte explosivité) à moins de 150 km ' + deV(d.nom) + (RQ.eruptions_n > 1 ? ', les plus récentes' : '') + ' :' + liste(RQ.eruptions, function (x) { return dNq(x[0]) + ' : <b>' + E(x[1]) + '</b> (' + x[2] + ' km)' + (x[3] != null ? ', indice d’explosivité ' + x[3] : '') + (x[4] ? ', ' + nb(x[4]) + ' mort' + (x[4] > 1 ? 's' : '') : ''); }) + 'Source : base des éruptions volcaniques significatives de la NOAA NCEI (domaine public).' + lien(d, 'seismes-volcans', 'Voir la fiche');
      if (a(/(volcan|eruption)/)) return RQ.volcans ? 'Volcans actifs depuis la dernière glaciation à moins de 150 km ' + deV(d.nom) + ' :' + liste(RQ.volcans, function (x) { return '<b>' + E(x[0]) + '</b> : ' + x[1] + ' km' + (x[2] != null ? ', ' + nb(x[2]) + ' m' : '') + (x[3] ? ', ' + E(x[3]) : ''); }) + 'Source : Wikidata (CC0), d’après le Global Volcanism Program du Smithsonian.' + lien(d, 'seismes-volcans', 'Voir la fiche')
        : 'Aucun volcan actif recensé à moins de 150 km ' + deV(d.nom) + ' (Wikidata, d’après le Global Volcanism Program du Smithsonian).';
      return RQ.seismes ? '<b>' + nb(RQ.seismes_n) + ' séisme' + (RQ.seismes_n > 1 ? 's' : '') + '</b> de magnitude 6 ou plus depuis 1900 à moins de 300 km ' + deV(d.nom) + (RQ.seismes_n > 1 ? '. Les plus forts :' : ' :') + liste(RQ.seismes, function (s) { return dq(s[0]) + ' : magnitude <b>' + mgq(s[1]) + '</b>, à ' + s[2] + ' km'; })
          + (RQ.recents ? 'Ces 12 derniers mois (magnitude 4,5 ou plus, moins de 250 km) : ' + RQ.recents.map(function (s) { return dq(s[0]) + ', ' + mgq(s[1]); }).join(' ; ') + '. ' : '') + 'Source : catalogue de l’USGS (domaine public).' + lien(d, 'seismes-volcans', 'Voir la fiche')
        : 'Aucun séisme de magnitude 6 ou plus recensé depuis 1900 à moins de 300 km ' + deV(d.nom) + (RQ.recents ? '. Ces 12 derniers mois : ' + RQ.recents.map(function (s) { return dq(s[0]) + ', magnitude ' + mgq(s[1]) + ' à ' + s[2] + ' km'; }).join(' ; ') : '') + ' (catalogue de l’USGS, domaine public).';
    }
    if (a(/(altitude|hauteur)/)) return d.altitude_m != null ? E(d.nom) + ' est à environ <b>' + nb(d.altitude_m) + ' m</b> d’altitude.' : manque(d, 'l’altitude');
    if (a(/(superficie|surface|km2)/)) return d.superficie_km2 ? E(d.nom) + ' s’étend sur <b>' + virg(d.superficie_km2) + ' km²</b>.' : manque(d, 'la superficie');
    if (a(/jumel/)) return d.jumelages ? E(d.nom) + ' est jumelée avec : ' + E(d.jumelages.join(', ')) + '.' : manque(d, 'les jumelages');
    if (a(/(ne a | nee | nes a|celebr|personnalit|connu)/)) return d.personnalites ? 'Personnalités nées ' + aV(d.nom) + ' :' + liste(d.personnalites, function (p) { return '<b>' + E(p.nom) + '</b>' + (p.description ? ', ' + E(p.description) : ''); }) + lien(d, 'personnalites', 'Voir la liste') : manque(d, 'les personnalités');
    if (a(/(unesco|patrimoine)/)) return d.unesco && d.unesco.length ? 'Inscrit au patrimoine mondial de l’UNESCO ' + aV(d.nom) + ' :' + liste(d.unesco_details || d.unesco.map(function (n) { return { nom: n }; }), function (u) { return (u.lien ? '<a href="' + E(u.lien) + '" target="_blank" rel="noopener">' + E(u.nom) + '</a>' : '<b>' + E(u.nom) + '</b>') + (u.annee ? ', inscrit en ' + u.annee : '') + (u.criteres && u.criteres.length ? ' (critères ' + u.criteres.join(', ') + ')' : ''); }) : 'Aucun site du patrimoine mondial n’est recensé dans ' + E(d.nom) + ' même.' + (d.alentours && d.alentours.some(function (x) { return x.patrimoine_mondial; }) ? ' Il y en a aux alentours :' + liste(d.alentours.filter(function (x) { return x.patrimoine_mondial; }), function (x) { return E(x.nom) + ' (' + virg(x.km) + ' km ' + E(x.direction) + ')'; }) : '');
    if (a(/(histoire|historique|fonde|fondation|origine|passe |ancien)/)) {
      if (!d.histoire && !d.fondation && !d.evenements) return manque(d, 'l’histoire');
      return (d.fondation ? '<b>' + E(d.fondation_libelle || 'Fondation') + ' : ' + E(d.fondation) + '.</b> ' : '') + (d.histoire ? '<p>' + E(d.histoire) + '</p>' : '')
        + (d.evenements ? 'Dates clés :' + liste(d.evenements.slice(0, 6), function (e) { return '<b>' + E(e.date || '?') + '</b> : ' + E(e.nom); }) : '') + lien(d, 'histoire', 'Lire toute l’histoire');
    }
    if (a(/(autour|alentour|excursion|environs|a proximite|aux environs|journee| pres de )/)) {
      if (!d.alentours) return manque(d, 'les sites des alentours') + (d.proches ? ' Villes voisines du guide : ' + d.proches.map(function (p) { return E(p.nom) + ' (' + p.km + ' km)'; }).join(', ') + '.' : '');
      return 'À visiter autour ' + deV(d.nom) + ' :' + liste(d.alentours, function (x) { return '<b>' + E(x.nom) + '</b>, ' + E(x.type.toLowerCase()) + ', ' + virg(x.km) + ' km ' + E(x.direction) + (x.patrimoine_mondial ? ' (patrimoine mondial)' : ''); }) + lien(d, 'alentours', 'Voir toutes les excursions');
    }
    // 01/01/2027 (3e séance, idée « Saison touristique et affluence ») : « Venise est-elle bondée en août ? », « quand y a-t-il
    // le moins de touristes à Rome ? » : mois de plus forte curiosité (lectures Wikipédia, déjà dans la fiche) et grandes vacances
    // de l'hémisphère ; réponse honnête : un indice, pas un comptage de visiteurs. 0 octet.
    if (a(/(vacances scolaires|bondee?s?|affluence|foule|beaucoup de (monde|touristes)|moins de (monde|touristes)|peu de touristes|haute saison|basse saison|hors saison|periode creuse|eviter (la foule|les touristes)|envahie? (de|par) (touristes|monde)|surtourisme)/)) {
      var MQa = ['janvier', 'février', 'mars', 'avril', 'mai', 'juin', 'juillet', 'août', 'septembre', 'octobre', 'novembre', 'décembre'];
      var sudA = d.lat != null && d.lat < 0, vac = sudA ? [11, 0] : [6, 7], pic = (d.popularite && d.popularite.pic) || [];
      var forts = pic.concat(vac.filter(function (i) { return pic.indexOf(i) < 0; }));
      var creux = [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11].filter(function (i) { return forts.indexOf(i) < 0 && forts.indexOf((i + 11) % 12) < 0 && forts.indexOf((i + 1) % 12) < 0 && i !== 11 && (sudA || i !== 0); });
      var dit = m > -1 ? (forts.indexOf(m) >= 0 ? '<b>' + MQa[m] + '</b> fait partie des mois les plus demandés : attendez-vous à du monde et à des prix plus élevés.' : '<b>' + MQa[m] + '</b> n’est pas un mois de pointe d’après ces indices : en principe moins de monde qu’en haute saison.') + ' ' : '';
      return dit + 'Indices d’affluence ' + deV(d.nom) + ' : '
        + (pic.length ? 'on s’intéresse le plus à la ville en <b>' + pic.map(function (i) { return MQa[i]; }).join(', ') + '</b> (lectures de l’article Wikipédia, Wikimedia CC0) ; ' : '')
        + 'les grandes vacances de l’hémisphère ' + (sudA ? 'sud tombent en décembre-janvier' : 'nord tombent en juillet-août') + ', avec aussi Noël et le Nouvel An.'
        + (creux.length ? ' Mois sans doute plus calmes : ' + creux.slice(0, 4).map(function (i) { return MQa[i]; }).join(', ') + ' (à croiser avec la météo).' : '')
        + ' Pour éviter la foule sur place : visitez les sites célèbres à l’ouverture ou en fin de journée, et en semaine plutôt que le week-end.'
        + '<p class="note">Indice calculé par Dix Mille Escales, pas un comptage des visiteurs ; les fêtes et salons locaux peuvent remplir la ville à d’autres dates (voir « fêtes ' + aV(d.nom) + ' »).</p>'
        + '<div class="q-vacances" data-mois="' + m + '"></div>' + remplirVacances()
        + lien(d, 'quand-partir', 'Voir le climat mois par mois');
    }
    // « Quel temps en été à Rome ? » : le climat de la saison, pas les prévisions de la semaine (chasseur d'erreurs, 01/12/2026)
    var sai = q.match(/ (en |l )(ete|hiver|printemps|automne) /);
    if (sai && m < 0 && d.climat) {
      var sud = d.lat != null && d.lat < 0, S = { ete: [5, 6, 7], hiver: [11, 0, 1], printemps: [2, 3, 4], automne: [8, 9, 10] }[sai[2]];
      if (sud) S = S.map(function (i) { return (i + 6) % 12; });
      return 'En ' + ({ ete: 'été', hiver: 'hiver', printemps: 'printemps', automne: 'automne' })[sai[2]] + (sud ? ' austral' : '') + ' ' + aV(d.nom) + ' :'
        + liste(S, function (i) { var c = d.climat[i]; return '<b>' + MOIS_AFF[i] + '</b> : ' + Math.round(c.tmax) + ' °C l’après-midi, ' + Math.round(c.tmin) + ' °C la nuit, ' + c.pluie_mm + ' mm de pluie'; })
        + lien(d, 'quand-partir', 'Voir le climat mois par mois');
    }
    // 15/12/2026 (robot Questions-réponses : « quand partir » sans aucun mois pour les climats tropicaux) : les 3 mois les moins pluvieux
    function moinsPluvieux(d) {
      if (!Array.isArray(d.climat) || d.climat.length !== 12) return '';
      var o = d.climat.map(function (c, i) { return [c && typeof c.pluie_mm === 'number' ? c.pluie_mm : 1e9, i]; }).sort(function (x, y) { return x[0] - y[0]; }).slice(0, 3);
      if (o[0][0] >= 1e9) return '';
      return 'Les mois les moins pluvieux : <b>' + o.sort(function (x, y) { return x[1] - y[1]; }).map(function (x) { return MOIS_AFF[x[1]] + ' (' + Math.round(x[0]) + ' mm)'; }).join(', ') + '</b>. ';
    }
    if (m > -1 || a(/(quand partir|quand aller|meilleure periode|meilleur moment|meilleure saison|saison|climat|quel mois)/)) {
      if (!d.climat) return manque(d, 'le climat');
      if (m > -1) return climatMois(d, m) + lien(d, 'quand-partir', 'Voir le climat mois par mois');
      return (d.meilleurs_mois && d.meilleurs_mois.length ? 'Les mois les plus agréables pour visiter ' + E(d.nom) + ' : <b>' + d.meilleurs_mois.join(', ') + '</b>. ' : (d.mois_possibles || []).length ? 'Pas de mois vraiment sec ' + aV(d.nom) + ' : les plus agréables, avec des averses possibles, sont <b>' + d.mois_possibles.join(', ') + '</b>. ' : 'Aucun mois n’est à la fois tempéré et sec ' + aV(d.nom) + '. ' + moinsPluvieux(d))
        + (d.avis && d.avis.quand_partir ? E(d.avis.quand_partir) : '') + lien(d, 'quand-partir', 'Voir le climat mois par mois');
    }
    if (a(/(meteo|quel temps|temps fait|il fait|pleu|pluie|temperature|chaud|froid|neige|demain|cette semaine)/)) {
      if (d.meteo) return 'Prévisions pour ' + E(d.nom) + ' :' + liste(d.meteo, function (j) { return '<b>' + E(j.date.slice(8, 10) + '/' + j.date.slice(5, 7)) + '</b> : ' + E(j.ciel.toLowerCase()) + ', ' + Math.round(j.min) + ' à ' + Math.round(j.max) + ' °C' + (j.pluie ? ', ' + virg(j.pluie) + ' mm' : ''); }) + 'Mises à jour chaque nuit (Open-Meteo).';
      if (d.climat) return 'Pas encore de prévisions pour ' + E(d.nom) + ', mais voici le climat habituel. ' + climatMois(d, new Date().getMonth());
      return manque(d, 'la météo');
    }
    if (a(/ (air|pollution)/)) return d.air ? 'Qualité de l’air ' + aV(d.nom) + ' : <b>' + E(d.air.qualite) + '</b> (indice européen ' + d.air.indice + ', particules fines ' + d.air.pm25 + ' µg/m³).' : manque(d, 'la qualité de l’air');
    if (a(/(lever|coucher|duree du jour|longueur du jour|nuit polaire|soleil de minuit)/) || (a(/soleil/) && !a(/heures? de soleil|ensoleill/))) return soleil(d, m);
    if (a(/(ferie|fete nationale|jours? off)/)) return d.feries ? 'Prochains jours fériés (' + E(d.pays) + ') :' + liste(d.feries, function (f) { return '<b>' + E(f.date) + '</b> : ' + E(f.nom); }) : manque(d, 'les jours fériés');
    // 01/01/2027 (Regard du voyageur : voyager en train de nuit) : lignes de nuit OpenStreetMap (robot_osm.py, build.py trains_nuit)
    if (a(/(trains? de nuit|trains? couchettes?|trains?-couchettes?|night ?trains?|nightjet|euronight|wagons?-lits?|sleeper)/)) {
      var tn = d.trains_nuit || [], qn_ = ' ' + norm(q) + ' ';
      if (!tn.length) return 'Aucune ligne de train de nuit n’est encore connue au départ ou à l’arrivée ' + aV(d.nom) + ' dans OpenStreetMap (le relevé se complète chaque semaine, région par région).' + lien(d, 'transports-communs', 'Voir les transports');
      var cible = tn.filter(function (x) { return (norm((x.from || '') + ' ' + (x.to || '') + ' ' + (x.name || '')).split(' ')).some(function (m) { return m.length > 3 && qn_.indexOf(' ' + m + ' ') >= 0 && norm(d.nom).indexOf(m) < 0; }); });
      var l_ = cible.length ? cible : tn;
      return (cible.length ? 'Train' + (cible.length > 1 ? 's' : '') + ' de nuit correspondant à votre trajet ' : 'Trains de nuit ') + 'passant par <b>' + E(d.nom) + '</b> :'
        + liste(l_, function (x) { return '<b>' + E(x.from || '?') + ' → ' + E(x.to || '?') + '</b>' + (x.name ? ' · ' + E(x.name) : '') + (x.operator ? ' (' + E(x.operator) + ')' : ''); })
        + 'D’après OpenStreetMap (ODbL) ; jours de circulation et réservation : site de l’exploitant.' + lien(d, 'trains-nuit', 'Voir les trains de nuit');
    }
    if (a(/(dormir|hotel|loger|logement|hebergement|auberge|nuit )/)) return d.dormir ? 'Où dormir ' + aV(d.nom) + ' (' + cpt(d.nb_dormir, 'adresse recensée', 'adresses recensées') + ') :' + liste(d.dormir, function (x) { return '<b>' + E(x.nom) + '</b>, ' + E(x.type.toLowerCase()) + (x.adresse ? ', ' + E(x.adresse) : ''); }) + lien(d, 'dormir', 'Voir toutes les adresses') : manque(d, 'les hébergements');
    if (a(/(manger|restaurant|resto|boire| bar |cafe|gastronom|specialit|plat |cuisine)/)) {
      var g = a(/(specialit|plat |gastronom|cuisine locale)/) && d.gastronomie ? '<p>' + E(d.gastronomie) + '</p>' : '';
      return g + (d.manger ? 'Où manger et boire ' + aV(d.nom) + ' (' + cpt(d.nb_manger, 'adresse recensée', 'adresses recensées') + ') :' + liste(d.manger, function (x) { return '<b>' + E(x.nom) + '</b>, ' + E(x.type.toLowerCase()) + (x.cuisine ? ', cuisine ' + E(x.cuisine) : ''); }) + lien(d, 'manger', 'Voir toutes les adresses') : (g || manque(d, 'les restaurants')));
    }
    var ESSQ = [[/(marche|marches|halle)\b/, 'marches', 'Marchés'], [/(randonn|rando\b|trek|sentier|balade a pied)/, 'randonnees', 'Sentiers de randonnée'], [/(quartier)/, 'quartiers', 'Quartiers'], [/(magasin de sport|sportif|salle de sport|fitness|musculation|piscine|nager|natation|escalade|grimpe|velo|footing|courir|running|jogging|decathlon)/, 'sport', 'Pour les sportifs'], [/(plage|baignade|se baigner)/, 'plages', 'Plages et baignade']];
    for (var iq = 0; iq < ESSQ.length; iq++) if (a(ESSQ[iq][0]) && d[ESSQ[iq][1]] && d[ESSQ[iq][1]].length) { var lq = d[ESSQ[iq][1]]; return ESSQ[iq][2] + ' ' + aV(d.nom) + ' (' + (d['nb_' + ESSQ[iq][1]] || lq.length) + ' recensés par OpenStreetMap) :' + liste(lq.slice(0, 12), function (x) { return '<b>' + E(x.nom) + '</b>' + (ESSQ[iq][1] === 'sport' && x.type ? ', ' + E(x.type.toLowerCase()) : '') + (x.distance_km > 3 && x.direction ? ', ' + virg(x.distance_km) + ' km ' + E(x.direction) : ''); }); }
    if (a(/(activite|plage|baign|surf|ski|golf|sport|loisir|que faire|enfant)/)) return d.faire ? 'Activités ' + aV(d.nom) + ' :' + liste(d.faire, function (x) { return '<b>' + E(x.nom) + '</b>, ' + E(x.type.toLowerCase()); }) + lien(d, 'faire', 'Voir toutes les activités') : (d.voir ? 'Pas encore d’activités recensées, mais voici quoi voir :' + liste(d.voir.slice(0, 6), function (x) { return '<b>' + E(x.nom) + '</b>, ' + E(x.type.toLowerCase()); }) : manque(d, 'les activités'));
    if (a(/(voir|visiter|monument|musee|incontournable|site|interessant|decouvrir)/)) return d.voir ? 'À voir ' + aV(d.nom) + ' (' + cpt(d.nb_voir, 'lieu recensé', 'lieux recensés') + ') :' + liste(d.voir, function (x) { return '<b>' + E(x.nom) + '</b>, ' + E(x.type.toLowerCase()); }) + lien(d, 'voir', 'Voir tous les lieux') : manque(d, 'les lieux à visiter');
    if (a(/(conseil|astuce|eviter|erreur|avis|recommand|programme|itineraire)/)) return d.avis ? (d.avis.accroche ? '<p>' + E(d.avis.accroche) + '</p>' : '') + (d.avis.conseils ? 'Conseils :' + liste(d.avis.conseils.slice(0, 6), E) : '') + (d.avis.a_eviter ? 'À éviter :' + liste(d.avis.a_eviter, E) : '') + lien(d, 'avis', 'Lire notre avis') : manque(d, 'nos conseils');
    if (a(/(hopital|hopitaux|clinique|pharmacie|medecin|dentiste|urgence|ambulance|police|pompier|malade|sante)/)) {
      var h = '';
      if (d.urgences) h += 'Numéros d’urgence (' + E(d.pays) + ') :' + liste(d.urgences, function (x) { return '<b>' + E(x.numero) + '</b>' + (x.services.length ? ' : ' + E(x.services.join(', ')) : ''); });
      if (d.sante) h += 'Soins ' + aV(d.nom) + ' (' + cpt(d.nb_sante, 'adresse', 'adresses') + ') :' + liste(d.sante.slice(0, 5), function (x) { return '<b>' + E(x.nom) + '</b>, ' + E(x.type.toLowerCase()) + (x.urgences === 'oui' ? ', urgences' : '') + (x.telephone ? ', ' + E(x.telephone) : ''); });
      return h ? h + lien(d, 'sante', 'Voir la rubrique santé') : manque(d, 'les informations de santé');
    }
    if (a(/(arnaque|escroc|fraude|piege)/) && d.arnaques) return 'Arnaques signalées (' + E(d.pays) + ') :' + liste(d.arnaques, function (x) { return E(x); }) + '<p><a href="' + root + 'pays/' + d.cc.toLowerCase() + '/conseils/#arnaques">Toutes les arnaques signalées</a></p>';
    if (a(/(bonjour|merci|mots|phrase|dire|parler|langue|traduire|traduction)/) && d.phrases) return 'Quelques mots en ' + E(d.phrases.langue) + ' :' + liste(d.phrases.lignes.slice(0, 8), function (x) { return E(x); }) + lien(d, 'langue', 'Voir tous les mots utiles');
    // liste vide = types inconnus : ne pas conclure « vos prises conviennent » (le cas de 209 pays jusqu’au 29/11/2026)
    if (a(/(prise|adaptateur|voltage|tension|electri)/) && d.pratique && !(d.pratique.prises || []).length) return d.pratique.tension ? 'Tension du courant ' + aV(d.nom) + ' : ' + d.pratique.tension + ' V. Les types de prises ne sont pas encore renseignés : vérifiez-les avant de partir.' : manque(d, 'les prises électriques');
    if (a(/(prise|adaptateur|voltage|tension|electri)/) && d.pratique) return 'Prises ' + aV(d.nom) + ' : type ' + E((d.pratique.prises || []).join(', ')) + (d.pratique.tension ? ', ' + d.pratique.tension + ' V' : '') + '. ' + ((d.pratique.prises || []).every(function (x) { return 'CEF'.indexOf(x) > -1; }) ? 'Vos prises françaises conviennent.' : 'Prévoyez un adaptateur.');
    var depl = a(/(se deplacer|deplacements?|circuler|comment bouger|moyens? de transport|transports?)/);  // 21/12/2026 : « Comment se déplacer à X ? »
    if (depl || a(/(metro|tram|bus |transport en commun|transports en commun|conduite|conduire)/)) {
      var tx = '';
      if (d.transports && d.transports.lignes) tx += 'Transports en commun ' + aV(d.nom) + ' : ' + Object.keys(d.transports.lignes).map(function (k) { return d.transports.lignes[k] + ' ligne(s) de ' + k.replace('metro', 'métro'); }).join(', ') + '. ';
      if (d.pratique && d.pratique.conduite) tx += 'On conduit à ' + d.pratique.conduite + '.';
      if (depl && d.aeroports && d.aeroports.length) tx += (tx ? ' ' : '') + 'Pour arriver : ' + E(d.aeroports[0].nom) + ' (' + E(d.aeroports[0].code) + '), à ' + nb(d.aeroports[0].km) + ' km.';
      if (depl && d.acces && d.acces.gares && d.acces.gares.length) tx += ' Gare la plus proche : ' + E(d.acces.gares[0].nom) + ', ' + String(d.acces.gares[0].km).replace('.', ',') + ' km du centre.';
      if (tx) return tx + lien(d, 'transports-communs', 'Voir les transports');
      if (depl) return 'Aucun réseau de transport en commun n’est encore recensé pour ' + E(d.nom) + ' (Mobility Database, OpenStreetMap) : sur place, comptez sur la marche, le taxi ou une voiture.' + lien(d, 'guide-aller', 'Voir comment s’y rendre');
    }
    if (a(/(danger|dangereux|zone|eviter|risque|attentat|terroris|vaccin|paludisme|loi|alcool|drogue|arnaque|seisme|cyclone|mousson| ville sure | (c est|est elle|est il) sure? |securite|securise|en securite)/) && d.conseils) {
      return E(d.pays) + ' : <b>' + E(d.conseils.texte) + '</b>.' + (d.conseils.zones.length ? ' Zones à éviter ou à risque :' + liste(d.conseils.zones, function (z) { return E(z); }) : '')
        + '<p><a href="' + root + 'pays/' + d.cc.toLowerCase() + '/conseils/">Tous les conseils : sécurité, santé et vaccins, lois, transports, catastrophes naturelles</a> (source : gouvernement du Canada ; la fiche du ministère français fait foi).</p>';
    }
    if (a(/(ambassade|consulat|consul)/)) {
      if (!d.representations) return manque(d, 'les ambassades et consulats');
      var NR = { FR: 'France', BE: 'Belgique', CH: 'Suisse', CA: 'Canada' };
      return 'Représentations les plus proches ' + deV(d.nom) + ' :' + liste(d.representations, function (x) { return NR[x.pays] + ' : <b>' + E(x.nom) + '</b>, ' + nb(x.km) + ' km' + (x.telephone ? ', ' + E(x.telephone) : ''); }) + lien(d, 'sante', 'Voir les détails');
    }
    if (a(/(gare|train|(?:^| )port |ferry|bateau|gare routiere|car )/) && d.acces) {  // « aéroport » contient « port » : il allait aux gares (robot Questions-réponses, 15/12/2026, rétabli après fusion)
      var NA = { gares: 'Gares ferroviaires', routieres: 'Gares routières', ports: 'Ports (ferry)' }, out = '';
      Object.keys(NA).forEach(function (k) { if (d.acces[k]) out += NA[k] + ' :' + liste(d.acces[k], function (g) { return '<b>' + E(g.nom) + '</b>, ' + String(g.km).replace('.', ',') + ' km du centre'; }); });
      if (out) return out + lien(d, 'guide-aller', 'Voir les accès');
    }
    if (a(/(aeroport|aller a|s y rendre|comment aller|comment venir|arriver|train pour|bus pour)/)) {
      if (!d.aeroports && !d.aller) return manque(d, 'les moyens d’accès');
      return (d.aeroports ? 'Aéroports les plus proches ' + deV(d.nom).replace(/^de /, 'de ') + ' :' + liste(d.aeroports, function (x) { return '<b>' + E(x.nom) + '</b> (' + E(x.code) + '), ' + nb(x.km) + ' km' + (x.international ? ', international' : ''); }) : '')
        + (d.aller ? '<p>' + E(d.aller) + '</p>' : '') + lien(d, 'guide-aller', 'Voir comment s’y rendre');
    }
    if (a(/(distance|loin| km |kilometre|vol |avion|combien de temps|depuis paris|de paris)/)) return E(d.nom) + ' est à environ <b>' + nb(d.distance_paris) + ' km</b> de Paris à vol d’oiseau' + (d.distance_paris > 15500 ? ' : aucun vol ne la relie à Paris sans escale, comptez au moins ' + (Math.round(d.distance_paris / 800 + 0.5) + 2) + ' h de voyage.' : d.distance_paris > 350 ? ', soit environ ' + Math.max(1, Math.round(d.distance_paris / 800 + 0.5)) + ' h de vol sans escale.' : ', faisable en train ou en voiture.');
    if (a(/(habitant|population|combien de personnes|taille de la ville|grande ville)/)) return E(d.nom) + ' compte <b>' + nb(d.pop ? d.pop.ville : d.population) + ' habitants</b>' + (d.pop && d.pop.an ? ' (' + d.pop.an + ')' : '')
      + (d.pop && d.pop.agglo ? ', et environ <b>' + nb(d.pop.agglo) + '</b> avec son agglomération' : '') + ' ; elle se classe ' + nb(d.rang) + 'ᵉ ville du guide.';
    if (a(/(voisin|proche|ville a cote)/)) return 'Villes du guide les plus proches ' + deV(d.nom) + ' :' + liste(d.proches, function (p) { return '<a href="' + root + 'villes/' + p.slug + '/">' + E(p.nom) + '</a> (' + p.km + ' km)'; });
    return null;  // pas de sujet reconnu : recherche dans les textes (voir chercherTextes)
  }
  var reponses = null;  // réponses rédigées aux questions des lecteurs (static/reponses.json, complété chaque jour)
  function chargerReponses() {
    if (reponses) return Promise.resolve(reponses);
    return fetch(root + 'static/reponses.json').then(function (r) { return r.ok ? r.json() : []; }).catch(function () { return []; })
      .then(function (l) { reponses = l || []; return reponses; });
  }
  function motsCles(t) { return norm(t).split(' ').filter(function (m) { return m.length > 2 && !vide[m]; }); }
  function reponseLecteur(q, d, liste) {
    var mq = motsCles(q), best = null, score = 0;
    if (!mq.length) return null;
    liste.forEach(function (x) {
      if (x.ville && x.ville !== d.slug) return;
      var mx = motsCles(x.q), communs = mq.filter(function (m) { return mx.indexOf(m) > -1; }).length;
      // Tous les mots de la question enregistrée doivent figurer dans celle du lecteur : « fréquentation de la gare
      // du Nord » ne doit pas recevoir la réponse sur la gare de Lyon (2 mots sur 3 en commun, chasseur d'erreurs, 30/11/2026)
      var tous = mx.every(function (m) { return mq.indexOf(m) > -1; });
      var s = tous ? communs / mq.length + 0.2 : communs / Math.max(mq.length, mx.length) - 0.15;
      if (s > score) { score = s; best = x; }
    });
    return score >= 0.6 ? best : null;
  }


  /* Deux villes dans la même question (« distance Paris Rome », « Séville ou Malaga en avril ? », « décalage horaire
     entre Paris et Tokyo ») : la réponse est calculée à partir des fiches des deux villes. */
  // 23/12/2026 (contrôle questions-réponses, panne grave) : sur la fiche de Somerset (Pennsylvanie), « Combien d'habitants à
  // Somerset ? » répondait pour Bellflower, dont un ancien nom (alias GeoNames) est « Somerset ». Dans la boîte d'une fiche, une
  // ville trouvée seulement par un autre nom qui est aussi le nom de la ville de la page cède la place à la ville de la page.
  var lignesPage = {};
  function lignePage(vp) {
    if (!vp || !index) return null;
    if (!(vp in lignesPage)) { lignesPage[vp] = null; for (var i = 0; i < index.length; i++) if (index[i][1] === vp) { lignesPage[vp] = index[i]; break; } }
    return lignesPage[vp];
  }
  function preferePage(r, q, vp) {
    var p = r && vp && r[1] !== vp ? lignePage(vp) : null;
    if (!p) return r;
    var t = ' ' + norm(q) + ' ', np = norm(p[0]), nr = norm(r[0]);
    // 02/01/2027 (issue 109) : mot entier et non morceau de mot (fiche de Maní : « Man » n'est pas dans « mani »)
    if (np.length >= 3 && t.indexOf(' ' + np + ' ') > -1 && t.indexOf(' ' + nr + ' ') < 0 && (' ' + np + ' ').indexOf(' ' + nr + ' ') < 0) return p;
    return r;
  }
  function deuxVilles(q, vp) {
    var mots = norm(q).split(' '), trouves = [], i = 0;
    while (i < mots.length && trouves.length < 3) {
      var pris = 0;
      for (var l = Math.min(5, mots.length - i); l >= 1; l--) {
        var g = mots.slice(i, i + l).join(' ');
        if (l === 1 && (vide[g] || g.length < 3)) continue;
        if (noms[g]) { var rg = prim[g] && prim[g] !== noms[g] && norm(noms[g][0]) !== g && ecritTel(q, prim[g][0]) ? prim[g] : noms[g];  // Maní (02/01/2027)
          if (!trouves.some(function (r) { return r[1] === rg[1]; })) trouves.push(rg); pris = l; break; }
      }
      i += pris || 1;
    }
    if (vp) trouves = trouves.map(function (r) {  // homonyme de la ville de la page : la ville de la page (21/12/2026, Khorol’)
      var b = function (s) { return String(s || '').replace(/-[a-z]{2}(-\d+)?$/, ''); };
      if (r[1] !== vp && b(r[1]) === b(vp)) { r = r.slice(); r[1] = vp; } return preferePage(r, q, vp);
    }).filter(function (r, i, l) { return !l.slice(0, i).some(function (x) { return x[1] === r[1]; }); });
    return trouves.length === 2 ? trouves : null;
  }
  var COMPARE = /(distance|km|kilometre|loin|combien de temps|duree|trajet|vol |en avion| ou | vs |versus|compar|difference|decalage|plus chaud|plus froid|plus de soleil|moins de pluie|plus de pluie|mieux|entre )/;
  function decalage(z1, z2) {
    var now = new Date();
    function t(z) { var o = {}; new Intl.DateTimeFormat('en-US', { timeZone: z, hour12: false, year: 'numeric', month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit' }).formatToParts(now).forEach(function (x) { o[x.type] = x.value; }); return Date.UTC(+o.year, +o.month - 1, +o.day, +o.hour % 24, +o.minute); }
    try { return (t(z2) - t(z1)) / 36e5; } catch (e) { return null; }
  }
  function comparer(a, b, q0) {
    var q = ' ' + norm(q0) + ' ', R = Math.PI / 180, h = '';
    if (a.lat != null && b.lat != null) {
      var x = Math.sin((b.lat - a.lat) * R / 2), y = Math.sin((b.lon - a.lon) * R / 2);
      var km = 2 * 6371 * Math.asin(Math.sqrt(x * x + Math.cos(a.lat * R) * Math.cos(b.lat * R) * y * y));
      var vol = km / 820 + 0.5, hv = Math.floor(vol), mv = Math.round((vol - hv) * 60 / 5) * 5;
      if (mv === 60) { hv++; mv = 0; }
      h += '<p>Distance à vol d’oiseau entre ' + E(a.nom) + ' et ' + E(b.nom) + ' : <b>' + nb(Math.round(km)) + ' km</b>.'
        + (km > 15500 ? ' Aucun vol commercial ne relie ces deux villes sans escale : comptez au moins <b>' + (hv + 2) + ' h</b> de voyage avec une escale (estimation).'
          : km > 250 ? ' En avion, un vol direct dure environ <b>' + hv + ' h ' + String(mv).padStart(2, '0') + '</b> (estimation à 820 km/h de moyenne ; la durée réelle dépend de la route suivie et des vents).' : '')
        + (km < 700 ? ' Sur une telle distance, le train ou la route sont souvent aussi rapides que l’avion, de centre-ville à centre-ville.' : '') + '</p>';
    }
    if (a.fuseau && b.fuseau) {
      var dec = decalage(a.fuseau, b.fuseau);
      if (dec != null) h += '<p>Décalage horaire : ' + (dec === 0 ? 'aucun, c’est la même heure.' : '<b>' + (Math.abs(dec) + ' h').replace('.5 h', ' h 30') + '</b> ' + (dec > 0 ? 'de plus' : 'de moins') + ' ' + aV(b.nom) + ' qu’' + aV(a.nom).replace(/^à /, 'à ') + ' en ce moment.') + '</p>';
    }
    var m = moisCite(q.trim()); if (m < 0) m = new Date().getMonth();
    if (a.climat && b.climat && a.climat[m] && b.climat[m]) {
      var ca = a.climat[m], cb = b.climat[m];
      var plus = Math.abs(ca.tmax - cb.tmax) < 1 ? 'la même chaleur dans les deux villes' : (ca.tmax > cb.tmax ? E(a.nom) : E(b.nom)) + ' est la plus chaude';
      h += '<p>En ' + MOIS_AFF[m] + ' : ' + E(a.nom) + ' ' + Math.round(ca.tmax) + ' °C l’après-midi et ' + ca.pluie_mm + ' mm de pluie' + (ca.soleil_h != null ? ', ' + virg(ca.soleil_h) + ' h de soleil par jour' : '')
        + ' ; ' + E(b.nom) + ' ' + Math.round(cb.tmax) + ' °C et ' + cb.pluie_mm + ' mm' + (cb.soleil_h != null ? ', ' + virg(cb.soleil_h) + ' h de soleil' : '') + '. <b>' + plus + '</b>'
        + (Math.abs(ca.pluie_mm - cb.pluie_mm) >= 10 ? ', et ' + (ca.pluie_mm < cb.pluie_mm ? E(a.nom) : E(b.nom)) + ' est la moins pluvieuse' : '') + '.</p>';
    }
    return h ? h + '<p>' + lien(a, '', 'Fiche ' + deV(a.nom)) + ' · ' + lien(b, '', 'Fiche ' + deV(b.nom)) + '</p>' : '';
  }

  /* Question chiffrée sur un lieu (« fréquentation de la gare de Lyon ») : si le site n'a pas ce chiffre, il le dit
     franchement et propose l'IA, au lieu de répondre à côté avec un autre lieu ou les textes de la ville. */
  var CHIFFRES = [['fr', /(frequentation|voyageurs|passagers|trafic)/, 'la fréquentation'], ['ca', /(capacite|nombre de places|combien de places|spectateurs|jauge)/, 'la capacité'],
    ['vi', /(visiteurs|combien de visites|entrees par an)/, 'le nombre de visiteurs'], ['ha', /(hauteur|combien de metres|quelle taille|mesure t)/, 'la hauteur'],
    ['su', /(superficie|surface)/, 'la superficie'], ['lo', /(longueur|long fait|combien de kilometres de long)/, 'la longueur'],
    ['cr', /(date de construction|construit|construite|batie?|inaugur|annee d ouverture|ouvert en|quand a ete)/, 'la date de construction']];
  var MOTS_LIEUX = /(gare|aeroport|stade|arena|tour |musee|pont |cathedrale|chateau|salle |theatre|opera|monument|basilique|eglise|gratte ciel|immeuble|batiment|zoo|parc d attraction|statue|barrage|phare|palais|mosquee|temple|abbaye|viaduc|tunnel|port |station)/;
  function chiffreDemande(q0) {
    var q = ' ' + norm(q0).replace(/[^a-z0-9 ]/g, ' ') + ' ';
    for (var i = 0; i < CHIFFRES.length; i++) if (CHIFFRES[i][1].test(q)) return CHIFFRES[i];
    return null;
  }
  function lieuDemande(q0) {
    var mots = q0.replace(/[?!.]+\s*$/, '').trim().split(/\s+/);
    for (var i = 0; i < mots.length; i++) {
      var reste = ' ' + norm(mots.slice(i).join(' ')).replace(/[^a-z0-9 ]/g, ' ').replace(/^(l|d) /, '') + ' ', m = reste.match(MOTS_LIEUX);
      if (!m) return '';
      if (reste.indexOf(m[1]) === 1) {
        // « Penshaw Monument » : le nom propre qui précède le mot du lieu en fait partie
        var k = i; while (k > 0 && /^[A-ZÀ-Ý]/.test(mots[k - 1]) && !/^(Quel|Quelle|Quels|Quelles|Combien|Comment|Quand|Le|La|Les|De|Du|Des|À|Au|Aux)$/.test(mots[k - 1])) k--;
        return mots.slice(k).join(' ').replace(/^[ldLD][’']/, '').trim();
      }
    }
    return '';
  }
  /* « hauteur de Sa Perda Pinta à Nuoro » : un nom propre autre que la ville suit le mot du chiffre → c'est un lieu,
     pas la ville (sinon la boîte répondrait l'altitude de Nuoro). Renvoie ce nom, ou '' si c'est la ville elle-même. */
  function nomApresChiffre(q0, d) {
    var m = String(q0).replace(/[?!.]+\s*$/, '').match(/(?:hauteur|longueur|superficie|surface|capacit[ée]|fr[ée]quentation)\s+(?:de la|du|des|de l['’]|d['’]|de)\s*(.+?)(?:\s+(?:à|a|au|aux|en|dans)\s+.+)?$/i);
    if (!m) return '';
    var x = norm(m[1]).replace(/^(la|le|les|l) /, ''), vn = norm(d.nom), vl = norm(d.nom_local || '');
    if (!x || x === vn || x === vl || x === norm(d.pays) || /^(ville|cette ville|la ville|ici)$/.test(x)) return '';
    if (vn.indexOf(x) === 0 || x.indexOf(vn) === 0) return '';
    return m[1].trim();
  }
  function pasLeChiffre(ch, quoi) {
    return '<p class="q-vide">Je n’ai pas encore ' + ch[2] + ' ' + deLieu(quoi) + ' dans le guide. Plutôt que de vous répondre à côté, je vous propose de demander à l’IA.</p>';
  }
  function deLieu(t) { t = String(t || '').trim(); var n = norm(t); return /^(le|la|les|l )/.test(n) ? 'de ' + E(t) : /^(du |de |des |d )/.test(n) ? E(t) : 'de « ' + E(t) + ' »'; }
  var IA_URL = 'https://relais-ia.pablopacaut17.workers.dev';  // relais IA de Pablo (Cloudflare) ; vide = bouton masqué
  function boutonIA(q, d, petit) {
    if (!IA_URL) return '';
    var faux = ' <button type="button" class="q-btn q-faux" data-q="' + E(q) + '" data-slug="' + E(d.slug || '') + '">Signaler une erreur</button>';
    var garde = ' <button type="button" class="q-btn q-garder" data-titre="' + E(q) + (d.nom && norm(q).indexOf(norm(d.nom)) < 0 ? ' (' + E(d.nom) + ')' : '') + '">📌 Garder</button>';  // dans Mon carnet, lisible sans réseau (31/12/2026)
    if (petit) return '<p class="note">Pas la réponse attendue ? <button type="button" class="q-btn q-ia" data-q="' + E(q) + '" data-slug="' + E(d.slug || '') + '">✨ Demander à l’IA</button>' + faux + garde + '</p><div class="q-ia-rep"></div>';
    return '<p><button type="button" class="q-btn q-ia" data-q="' + E(q) + '" data-slug="' + E(d.slug || '') + '">✨ Demander à l’IA</button></p><div class="q-ia-rep"></div>';
  }
  function miseIA(t) {
    var out = '', liste = false;
    E(t).split(/\n+/).forEach(function (l) {
      l = l.trim(); if (!l) return;
      l = l.replace(/\*\*(.+?)\*\*/g, '<b>$1</b>');
      if (/^([-•*]|\d+[.)])\s+/.test(l)) { if (!liste) { out += '<ul>'; liste = true; } out += '<li>' + l.replace(/^([-•*]|\d+[.)])\s+/, '') + '</li>'; }
      else { if (liste) { out += '</ul>'; liste = false; } out += '<p>' + l.replace(/^#+\s/, '') + '</p>'; }
    });
    return out + (liste ? '</ul>' : '');
  }
  /* Questions sans réponse et erreurs signalées : notées gratuitement par le relais (version 3 et plus), puis traitées
     en priorité par les tâches d'amélioration et le chasseur d'erreurs. Rien n'est envoyé si le relais est plus ancien. */
  var relaisV3 = null;
  function versionRelais() {
    if (!relaisV3) relaisV3 = fetch(IA_URL + '?version=1').then(function (r) { return r.ok ? r.json() : {}; }).then(function (j) { return (j.version || 0) >= 3; }).catch(function () { return false; });
    return relaisV3;
  }
  function noter(type, q, slug, extra) {
    if (!IA_URL || !window.fetch) return Promise.resolve(false);
    return versionRelais().then(function (ok) {
      if (!ok) return false;
      var b = { site: 'dix-mille-escales', type: type, question: q, slug: slug || '' };
      for (var k in extra || {}) b[k] = extra[k];
      return fetch(IA_URL, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(b) }).then(function () { return true; });
    }).catch(function () { return false; });
  }
  document.addEventListener('click', function (ev) {
    var b = ev.target.closest && ev.target.closest('.q-faux');
    if (!b) return;
    var zone = b.closest('.q-rep') || document.body, note = window.prompt('Qu’est-ce qui est faux ? (facultatif)', '') ;
    if (note === null) return;
    noter('signal', b.getAttribute('data-q'), b.getAttribute('data-slug'), { reponse: (zone.innerText || '').slice(0, 600), note: note }).then(function (ok) {
      b.textContent = ok ? 'Merci, c’est noté : ce sera vérifié.' : 'Signalement impossible pour le moment.'; b.disabled = true;
    });
  });
  /* Mémoire du relais IA : si la même question a déjà été posée à l'IA, sa réponse s'affiche tout de suite, gratuitement */
  function memoireIA(rep, q, d, trouve) {
    if (!IA_URL || !window.fetch) return;
    if (!trouve) noter('sansreponse', q, (d && d.slug) || '');  // 21/12/2026 : un passage trouvé dans les textes n'est pas « sans réponse »
    fetch(IA_URL + '?site=dix-mille-escales&q=' + encodeURIComponent(q) + '&slug=' + encodeURIComponent((d && d.slug) || ''))
      .then(function (x) { return x.ok ? x.json() : null; })
      .then(function (r) {
        var z = rep.querySelector('.q-ia-rep');
        if (!r || !r.reponse || !z || z.innerHTML) return;
        z.innerHTML = '<p class="note">Réponse de l’IA (Claude) à la même question, donnée le ' + E(dateFr(r.date)) + ' :</p>' + miseIA(r.reponse)
          + '<p class="note">Réponse rédigée par une intelligence artificielle : elle peut contenir des erreurs. Vérifiez les points importants auprès de sources officielles.</p>';
        var b = rep.querySelector('.q-ia'); if (b) b.parentNode.style.display = 'none';
      }).catch(function () {});
  }
  function dateFr(iso) { return iso ? String(iso).slice(8, 10) + '/' + String(iso).slice(5, 7) + '/' + String(iso).slice(0, 4) : ''; }
  document.addEventListener('click', function (ev) {
    var b = ev.target.closest && ev.target.closest('.q-ia');
    if (!b) return;
    var zone = b.parentNode.nextElementSibling, q = b.getAttribute('data-q'), d = cache[b.getAttribute('data-slug')] || {};
    zone.innerHTML = '<p class="q-vide">L’IA rédige sa réponse…</p>';
    var ctx = d.nom ? ('Ville : ' + d.nom + ' (' + (d.pays || '') + '), ' + (d.population || '') + ' habitants. ' + (d.resume || '')).slice(0, 4000) : '';
    fetch(IA_URL, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ site: 'dix-mille-escales', question: q, contexte: ctx, slug: d.slug || '' }) })
      .then(function (x) { return x.json(); })
      .then(function (r) {
        zone.innerHTML = r.reponse ? miseIA(r.reponse) + '<p class="note">Réponse rédigée par une intelligence artificielle (Claude) : elle peut contenir des erreurs. Vérifiez les points importants (visas, santé, sécurité) auprès de sources officielles.</p>'
          : '<p class="q-vide">' + E(r.erreur || 'Pas de réponse.') + '</p>';
      }).catch(function () { zone.innerHTML = navigator.onLine === false ? '<p class="q-vide">Hors connexion : l’IA a besoin du réseau. Les réponses du guide (itinéraires, lieux, météo par mois…) restent disponibles sur les fiches gardées hors ligne.</p>' : '<p class="q-vide">L’IA est injoignable pour le moment. Réessayez dans un instant.</p>'; });  // 29/12/2026 : message hors ligne
  });
  function envoyer(q, d) {  // question sans réponse : transmise aux robots, la réponse est ajoutée au site sous 24 h
    var depot = 'pablopacaut17-sudo/dix-mille-escales', m = location.hostname.match(/^([^.]+)\.github\.io$/), seg = location.pathname.split('/').filter(Boolean);
    if (m && seg.length) depot = m[1] + '/' + seg[0];
    var url = 'https://github.com/' + depot + '/issues/new?labels=question&title=' + encodeURIComponent('Question – ' + d.nom + ' – ' + q.slice(0, 120))
      + '&body=' + encodeURIComponent('Ville : ' + d.nom + ' (' + (d.slug || '') + ')\nQuestion : ' + q + '\n\n(La réponse sera ajoutée au site sous 24 h environ, puis indiquée ici.)');
    return '<p class="q-envoi">Pas la réponse que vous cherchiez ? <a href="' + url + '" target="_blank" rel="noopener">Envoyez votre question</a> : elle sera traitée sous 24 h et sa réponse ajoutée au site (compte GitHub gratuit nécessaire).</p>';
  }
  function portrait(d) {
    return '<b>' + E(d.nom) + '</b> (' + E(d.pays) + '), ' + nb(d.pop ? d.pop.ville : d.population) + ' habitants' + (d.pop && d.pop.agglo ? ' (≈ ' + nb(d.pop.agglo) + ' avec l’agglomération)' : '') + '.' + (d.resume ? '<p>' + E(d.resume) + '</p>' : '')
      + ' Je peux vous répondre sur : visa, météo, quand partir, budget, monnaie, langue, heure, que voir, où manger, où dormir, activités, alentours, histoire, sécurité…'
      + lien(d, '', 'Ouvrir la fiche complète') + ' <span class="q-infos">' + nb(d.infos) + ' informations dans cette fiche.</span>';
  }

  function initBoite(b) {
    if (b.dataset.qInit) return; b.dataset.qInit = '1';
    var input = b.querySelector('.q-input'), rep = b.querySelector('.q-rep'), form = b.querySelector('.q-form'), sugg = b.querySelector('.q-sugg');
    // Question à voix haute (téléphones et navigateurs qui le permettent)
    var Reco = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (Reco && input && !b.querySelector('.q-micro')) {
      var mic = document.createElement('button');
      mic.type = 'button'; mic.className = 'q-btn q-micro'; mic.title = 'Poser la question à voix haute'; mic.setAttribute('aria-label', 'Poser la question à voix haute'); mic.textContent = '🎤';
      input.insertAdjacentElement('afterend', mic);
      mic.addEventListener('click', function () {
        try {
          var r = new Reco(); r.lang = 'fr-FR'; r.interimResults = false; r.maxAlternatives = 1;
          mic.textContent = '…';
          r.onresult = function (e) { input.value = e.results[0][0].transcript; mic.textContent = '🎤'; demander(); };
          r.onerror = r.onend = function () { mic.textContent = '🎤'; };
          r.start();
        } catch (e) { mic.textContent = '🎤'; }
      });
    }
    var villePage = b.getAttribute('data-ville') || '';
    var exemples = villePage
      ? ['Faut-il un visa ?', 'Quel temps fait-il cette semaine ?', 'Quand partir ?', 'Combien coûte un repas ?', 'Les incontournables ?', 'Que faire en 2 jours ?', 'Que faire autour de mon hôtel ?', 'Spécialités à goûter ?', 'Où manger ?', 'Que faire aux alentours ?', 'Quelle heure est-il là-bas ?', 'Est-ce dangereux ?', 'Quelle langue parle-t-on ?', 'Quelle est son histoire ?', 'Qui est né ici ?']
      : ['Faut-il un visa pour Tokyo ?', 'Quel temps fait-il à New York ?', 'Quand partir à Marrakech ?', 'Combien coûte un repas à Lisbonne ?', 'Que voir à Rome ?', 'Que faire en 2 jours à Lisbonne ?', 'Quelle heure est-il à Sydney ?', 'Que faire autour de Barcelone ?', 'Quelle monnaie au Caire ?', 'Qui est né à Vienne ?', 'Quelle est l’histoire de Kyoto ?', 'Où dormir à Prague ?', 'Quel temps en avril à Bangkok ?'];
    sugg.innerHTML = exemples.map(function (e) { return '<button type="button">' + E(e) + '</button>'; }).join('');
    sugg.querySelectorAll('button').forEach(function (bt) { bt.addEventListener('click', function () { input.value = bt.textContent; demander(); }); });
    if (sugg.querySelectorAll('button').length > 5) {  // sur téléphone, 5 exemples d'abord, les autres sur demande
      var plus = document.createElement('button'); plus.type = 'button'; plus.className = 'q-plus'; plus.textContent = 'Plus d’exemples';
      plus.addEventListener('click', function () { sugg.classList.add('tout'); plus.remove(); });
      sugg.appendChild(plus);
    }
    var derniere = villePage;
    // 21/12/2026 (robot Questions-réponses, Khorol’ en Russie pris pour Khorol en Ukraine) : dans la boîte d'une fiche, un
    // homonyme de la ville de la page n'est jamais préféré à elle (même nom de base dans l'adresse de la page)
    function baseSlug(s) { return String(s || '').replace(/-[a-z]{2}(-\d+)?$/, ''); }
    function trouverVille(q) {
      var r = trouverVilleIndex(q);
      if (r && parMois && villePage) return null;
      r = preferePage(r, q, villePage);  // seul un nom de mois ressemble à une ville : c'est la ville de la page
      // 02/01/2027 : « où est enterré Victor Hugo ? » sur la fiche de Paris : « Victor » (autre nom d'une ville) n'est pas une ville citée ;
      // dans une question de sépulture, une ville trouvée seulement par un autre nom (son nom n’est pas écrit) cède la place à la page
      if (r && villePage && r[1] !== villePage && / (enterres?|enterrees?|inhumes?|inhumees?|tombe|tombeau|sepulture|repose|reposent) /.test(' ' + norm(q) + ' ')
          && (' ' + norm(q) + ' ').indexOf(' ' + norm(r[0]) + ' ') < 0) { var lp_ = lignePage(villePage); if (lp_) return lp_; }
      if (r && villePage && r[1] !== villePage && baseSlug(r[1]) === baseSlug(villePage)) {
        var x = r.slice(); x[1] = villePage; return x;
      }
      return r;
    }
    function demander() {
      var q = input.value.trim();
      if (q.length < 3) { rep.innerHTML = '<p class="q-vide">Posez une question, par exemple « Faut-il un visa pour le Japon ? ».</p>'; return; }
      rep.innerHTML = '<div aria-label="Je cherche…" role="status"><span class="sk l"></span><span class="sk c"></span><span class="sk b"></span></div>';
      chargerIndex(function (err) {
        if (err) { rep.innerHTML = navigator.onLine === false ? '<p class="q-vide">Hors connexion : la boîte à questions a besoin de l’index des villes, pas encore gardé sur cet appareil. Ouvrez-la une fois avec du réseau, ensuite elle marchera sans.</p>' : '<p class="q-vide">La recherche est indisponible pour le moment. Réessayez dans un instant.</p>'; return; }  // 29/12/2026 : message hors ligne
        chercherCelebre(q, trouverVille(q)).catch(function () { return null; }).then(function (cel) {
        var vc = trouverVille(q);
        var ch = chiffreDemande(q);
        // un lieu d'un seul mot courant situé dans une autre ville que celle de la question n'est pas la réponse :
        // « Quelle monnaie à Papeete ? » n'est pas le théâtre de « La Monnaie » à Bruxelles (chasseur d'erreurs, 01/12/2026)
        // … sauf si la ville citée porte le même nom (homonymes : « Verbolten à Williamsburg », robot testeur 02/12/2026)
        if (cel && vc && vc[1] !== cel[1] && motsLieu(cel[0]).length < 2 && norm(vc[0]) !== norm(cel[2])) cel = null;
        // 21/12/2026 (vérification en ligne) : dans la fiche de Prague, « Restaurant végétarien ? » ouvrait « The restaurant » de
        // Kingston et « Réserves naturelles près de Prague ? » une « Réserve naturelle » de Villanueva : un lieu d'une autre ville
        // dont le nom n'est fait que de mots courants n'est pas la réponse
        var villeCible = vc ? vc[1] : villePage;
        if (cel && villeCible && cel[1] !== villeCible && !motsLieu(cel[0]).some(function (m) { return m.length > 2 && !GENERIQUES.test(m); })) cel = null;
        if (cel && archivesQ(q)) cel = null;  // 29/12/2026 : « Aéroports proches il y a une semaine ? » n'est pas l'aéroport de Madala
        // 01/01/2027 (robot testeur, issue 98) : « le site du Louvre marchait-il le 30 décembre ? » et « histoire de la tour Eiffel
        // le 20 décembre » s'arrêtaient à la carte du lieu célèbre : ces questions d'archives d'un lieu sont lues dans la fiche de sa ville
        var celVille = null;
        if (cel) { var nqc = ' ' + norm(q) + ' ', dtc = dateCitee(nqc) || / (evolution|historique|a change|archives?) /.test(nqc);
          if (dtc && (/ (site|sites|lien|page web|site web|site internet) /.test(nqc) && / (marche|marchait|fonctionne|fonctionnait|en ligne|mort|casse|accessible|verifie|etat|evolution|historique) /.test(nqc)
            || / (histoire|anecdotes?|notoriete|celebre|connu|wikipedia|description) /.test(nqc))) { celVille = [cel[2], cel[1], cel[0]]; cel = null; } }
        // 02/01/2027 : « qui est enterré au Père-Lachaise ? », « où est enterré Victor Hugo ? » (Maison de Victor Hugo) : réponse lue dans la fiche de la ville (robot Sépultures)
        if (cel && SEP_Q.test(' ' + norm(q) + ' ')) { celVille = [cel[2], cel[1], cel[0]]; cel = null; }
        if (cel && !(vc && motsLieu(cel[0]).join(' ') === motsLieu(vc[0]).join(' '))) {
          var aLe = !ch || (cel[3] || {})[ch[0]] != null || (ch[0] === 'cr' && (cel[3] || {}).ou != null);
          rep.innerHTML = repCelebre(cel) + (aLe ? boutonIA(q, {}, 1) : pasLeChiffre(ch, cel[0]) + boutonIA(q, {})); if (!aLe) memoireIA(rep, q, {}); return;
        }
        var dv = !rayonQ(q) && COMPARE.test((' ' + norm(q) + ' ').replace(/^ ou /, ' ')) ? deuxVilles(q, villePage) : null;
        if (dv) {
          charger(dv[0][1], function (a) { charger(dv[1][1], function (b) {
            var h = a && b ? comparer(a, b, q) : '';
            rep.innerHTML = h ? '<div class="q-ville">' + E(a.nom) + ' · ' + E(b.nom) + '</div><div class="q-texte">' + h + boutonIA(q, {}, 1) + '</div>'
              : '<p class="q-vide">Je n’ai pas pu comparer ces deux villes pour le moment.</p>' + boutonIA(q, {});
          }); });
          return;
        }
        var ld = ch ? lieuDemande(q) : '';
        var v = trouverVille(q), slug;
        // « histoire de la tour de Belém le 30 décembre » : Belém (Brésil) n'est que le nom du lieu, la ville est celle du lieu célèbre
        if (celVille && (!v || (' ' + motsLieu(celVille[2]).join(' ') + ' ').indexOf(' ' + motsLieu(v[0]).join(' ') + ' ') >= 0)) v = celVille;
        if (celVille && v && v !== celVille && SEP_Q.test(' ' + norm(q) + ' ') && (' ' + norm(q) + ' ').indexOf(' ' + norm(v[0]) + ' ') < 0) v = celVille;  // « Victor » n'est pas Victorville
        slug = v ? v[1] : derniere;
        var cp0 = !v && changeQ(q);  // « taux de change du yen il y a un mois » sans ville : la devise suffit (archives, 16/12/2026)
        if (cp0 && cp0.dev) {
          rep.innerHTML = '<div class="q-texte"><p>Lecture des archives du change…</p></div>';
          changePasse(cp0, { nom: '', devise: '' }).then(function (h) { rep.innerHTML = '<div class="q-texte">' + h + boutonIA(q, {}, 1) + '</div>'; });
          return;
        }
        if ((ch && ld) || !slug) {
          // réponses vérifiées (lecteurs, ou réponses de l'IA relues et ajoutées au site) avant de renvoyer vers l'IA
          chargerReponses().catch(function () { return []; }).then(function (liste) {
            var rg = reponseLecteur(q, { slug: v ? v[1] : '' }, liste || []);
            if (rg) { rep.innerHTML = '<div class="q-texte"><p>' + E(rg.r).replace(/\n/g, '<br>') + '</p><p class="note">Réponse vérifiée le ' + E(rg.date || '') + (rg.source ? ' · source : ' + E(rg.source) : '') + '.</p>' + boutonIA(q, {}, 1) + '</div>'; return; }
            if (ch && ld) rep.innerHTML = pasLeChiffre(ch, ld) + boutonIA(q, {});
            else {
              // 15/12/2026 (recherche universelle) : question générale de voyage (valise, décalage horaire, carte bancaire…) → pages du guide
              var cs = window.DME_conseilsPour ? window.DME_conseilsPour(q) : '';
              if (cs) rep.innerHTML = '<div class="q-texte"><p>Le guide en parle ici :</p>' + cs + '<p class="note">Pour une ville précise, ajoutez son nom à la question (« Quel budget pour Lisbonne ? »).</p>' + boutonIA(q, {}, 1) + '</div>';
              else rep.innerHTML = '<p class="q-vide">De quelle ville parlez-vous ? Ajoutez son nom à la question, par exemple « Quel temps fait-il à Lisbonne ? ».</p>' + boutonIA(q, {});
            }
            memoireIA(rep, q, {});
          });
          return;
        }
        derniere = slug;
        charger(slug, function (d) {
          if (!d) { rep.innerHTML = '<p class="q-vide">Impossible de charger la fiche de cette ville pour le moment.</p>'; return; }
          var tete = '<div class="q-ville">' + E(d.nom) + ' · ' + E(d.pays) + '</div><div class="q-texte">';
          chargerLieux(slug).then(function (L) {
            if (luneQ(q)) { var nq = ' ' + norm(q) + ' '; rep.innerHTML = tete + lune(d, moisCite(nq.trim()), nq) + boutonIA(q, d, 1) + '</div>'; return; }  // ciel de nuit (14/12/2026)
            var f = lieuCite(q, L, d.nom);
            var repVisite = function (vq) {  // réponse composée par static/visite.js (chargé à la demande)
              rep.innerHTML = tete + '<div aria-label="Je compose…" role="status"><span class="sk l"></span><span class="sk c"></span><span class="sk b"></span></div></div>';
              visite().then(function (V) {
                return vq.m === 'manger' ? V.specialites().then(function (sp) { return V.manger(d, L, sp, vq.spec); }) : vq.m === 'itin' ? V.itineraire(d, L, vq.k, null, vq.t)
                  : vq.m === 'autour' ? V.autour(d, L, vq.o) : V.incontournables(d, L, 10);
              }).then(function (h) { rep.innerHTML = tete + h + boutonIA(q, d, 1) + '</div>'; })
                .catch(function () { rep.innerHTML = tete + (programme(q, d, L) || repondre(q, d) || portrait(d)) + boutonIA(q, d, 1) + '</div>'; });
            };
            var tnq = tournagesQ(q, d);  // lieux de tournage de films et séries (02/01/2027), avant les lieux cités
            if (tnq) { rep.innerHTML = tete + tnq + boutonIA(q, d, 1) + '</div>'; return; }
            var spq = sepulturesQ(q, d);  // cimetières célèbres et lieux de mémoire (02/01/2027), avant les lieux cités (« Père-Lachaise »)
            if (spq) { rep.innerHTML = tete + spq + boutonIA(q, d, 1) + '</div>'; return; }
            var inq = indeQ(q, d);  // Holi et Diwali, dates vérifiées (01/01/2027, séance du soir)
            if (inq) { rep.innerHTML = tete + inq + boutonIA(q, d, 1) + '</div>'; return; }
            var fvq = fetesVoyageQ(q, d);  // Semaine d'or, Songkran… (01/01/2027, 3e séance)
            if (fvq) { rep.innerHTML = tete + fvq + boutonIA(q, d, 1) + '</div>'; return; }
            var lq = lunaireQ(q, d);  // voyager pendant le Nouvel An lunaire (01/01/2027, 3e séance), avant les archives des fêtes (« fête du Printemps 2027 »)
            if (lq) { rep.innerHTML = tete + lq + boutonIA(q, d, 1) + '</div>'; return; }
            var flq = fouleQ(q, d, f);  // « quand éviter la foule au Louvre ? » (01/01/2027, 4e séance)
            if (flq) { rep.innerHTML = tete + flq + boutonIA(q, d, 1) + '</div>'; return; }
            var chq = changementsQ(q, d, f);  // journal des lieux : nouveaux, fermés, horaires changés (01/01/2027, 4e séance)
            if (chq) { rep.innerHTML = tete + chq + boutonIA(q, d, 1) + '</div>'; return; }
            var pjq = premierJourQ(q, d);  // « je viens d'arriver à Lisbonne, par quoi commencer ? » (01/01/2027, 5e séance)
            if (pjq) { rep.innerHTML = tete + pjq + boutonIA(q, d, 1) + '</div>'; return; }
            var psq = passQ(q, d);  // « pass de transport à Lisbonne, ça vaut le coup ? » (01/01/2027, séance de 19 h 15)
            if (psq) { rep.innerHTML = tete + '<p>Lecture du guide…</p></div>'; psq.then(function (h) { rep.innerHTML = tete + h + boutonIA(q, d, 1) + '</div>'; }); return; }
            var pxq = prixQ(q, d);  // « combien coûte un café à Tokyo ? » : estimation + prix cités par Wikivoyage (02/01/2027)
            if (pxq) { rep.innerHTML = tete + '<p>Lecture du guide…</p></div>'; pxq.then(function (h) { rep.innerHTML = tete + h + boutonIA(q, d, 1) + '</div>'; }); return; }
            var nlq = noelQ(q, d);  // marchés de Noël (02/01/2027, séance de 7 h 15), avant l'agenda
            if (nlq) { rep.innerHTML = tete + nlq + boutonIA(q, d, 1) + '</div>'; return; }
            var djq = dernierJourQ(q, d);  // « je pars demain de Lisbonne, que faire ? » (01/01/2027, séance du soir)
            if (djq) { rep.innerHTML = tete + djq + boutonIA(q, d, 1) + '</div>'; return; }
            var pqq = paquesQ(q, d);  // Pâques et Semaine sainte (02/01/2027, séance de 9 h 15)
            if (pqq) { rep.innerHTML = tete + pqq + boutonIA(q, d, 1) + '</div>'; return; }
            var cvq = carnavalQ(q, d);  // carnavals et jours gras (02/01/2027, séance de 9 h 15)
            if (cvq) { rep.innerHTML = tete + cvq + boutonIA(q, d, 1) + '</div>'; return; }
            var sdq = soldesQ(q, d);  // dates officielles des soldes (02/01/2027, séance de 7 h 15)
            if (sdq) { rep.innerHTML = tete + sdq + boutonIA(q, d, 1) + '</div>'; return; }
            var rpq = reposQ(q, d);  // jours du week-end du pays (01/01/2027), avant « que faire ce week-end »
            if (rpq) { rep.innerHTML = tete + rpq + boutonIA(q, d, 1) + '</div>'; return; }
            var vq0 = visiteQ(q, null, null);
            if (vq0 && vq0.m === 'itin') { repVisite(vq0); return; }
            var dj = derniersJours(q, d);  // « a-t-il plu ces derniers jours ? » (randonneurs, 05/12/2026) : archives de la fiche, 0 octet de plus
            if (dj) { rep.innerHTML = tete + dj + boutonIA(q, d, 1) + '</div>'; return; }
            var cvq = conseilsPasseQ(q);  // « conseils aux voyageurs Thaïlande en novembre » (archives, 16/12/2026)
            if (cvq) {
              rep.innerHTML = tete + '<p>Lecture des archives des conseils aux voyageurs…</p></div>';
              var pc = paysCite(q), cvr = function (dd) { var t2 = '<div class="q-ville">' + E(dd.nom) + ' · ' + E(dd.pays) + '</div><div class="q-texte">'; conseilsPasse(cvq, dd).then(function (h) { rep.innerHTML = t2 + h + boutonIA(q, dd, 1) + '</div>'; }); };
              if (pc && pc[1] !== d.slug) charger(pc[1], function (dd) { cvr(dd || d); }); else cvr(d);  // « Mali » : le pays, pas la ville chinoise de Mali
              return;
            }
            var cp = changeQ(q);
            if (cp) { rep.innerHTML = tete + '<p>Lecture des archives du change…</p></div>'; changePasse(cp, d).then(function (h) { rep.innerHTML = tete + h + boutonIA(q, d, 1) + '</div>'; }); return; }
            var jfe = fetesQ(q, d);  // « dates du festival d'Avignon en 2019 » (archives des fêtes, 08/12/2026)
            if (jfe) { rep.innerHTML = tete + fetesPassees(jfe) + boutonIA(q, d, 1) + '</div>'; return; }
            var jf = feriesQ(q);  // « jours fériés en France en 2015 » (archives des jours fériés, 07/12/2026)
            if (jf) { rep.innerHTML = tete + '<p>Lecture des archives des jours fériés…</p></div>'; feriesPasses(jf, d).then(function (h) { rep.innerHTML = tete + h + boutonIA(q, d, 1) + '</div>'; }); return; }
            // 31/12/2026 (archives de tout) : un lieu nommé à une date passée : histoire (Wikipédia) et notoriété (nombre de Wikipédia)
            // « histoire de la tour Eiffel le 20 décembre », « évolution de la notoriété du Colisée » (clés h<NN>/<Qid> et lieux/<Qid>)
            var nq = ' ' + norm(q) + ' ', jl = dateCitee(nq), evl = / (evolution|historique|a change|archives?) /.test(nq);
            if (f && f.wikidata && /^Q\d+$/.test(f.wikidata) && (jl || evl) && / (histoire|anecdotes?|notoriete|celebre|connu|wikipedia|description) /.test(nq)) {
              var qn = f.wikidata, jour0 = jl || new Date().toISOString().slice(0, 10), noto = / (notoriete|celebre|connu|wikipedia) /.test(nq) && !/ (histoire|anecdotes?|description) /.test(nq);
              rep.innerHTML = tete + '<p>Lecture des archives…</p></div>';
              chargerArchives(function (A) {
                if (!A) { rep.innerHTML = tete + '<p>Archives indisponibles pour le moment.</p>' + boutonIA(q, d, 1) + '</div>'; return; }
                var th = noto ? 'notoriete' : 'histoires', cle = noto ? 'lieux/' + qn : 'h' + ('0' + (+qn.slice(1) % 100)).slice(-2) + '/' + qn;
                var fin = function (h) { rep.innerHTML = tete + h + '<p class="note">Archives du guide (robot Archiveur) ; ' + (noto ? 'Wikidata, CC0' : 'Wikipédia, CC BY-SA 4.0') + '. <a href="' + root + 'archives/">Toutes les archives</a></p>' + boutonIA(q, d, 1) + '</div>'; };
                var aff = function (v) { return noto ? 'présent dans <b>' + nb(v[0] || 0) + ' Wikipédia</b> (relevé du ' + dateFr(v[1] || '') + ')' : (v.r ? '<p>' + E(String(v.r).slice(0, 900)) + '</p>' : '<p>Pas de texte d’histoire relevé.</p>'); };
                (evl && !jl ? A.evolution(th, cle, 10).then(function (ev) {
                  if (!ev.liste.length) return '<p>Aucun changement archivé récemment pour ' + E(f.nom) + ' (' + (noto ? 'notoriété' : 'histoire') + ', archives depuis le ' + dateFr(ev.depuis) + ').</p>';
                  return '<p><b>' + E(f.nom) + '</b>, ' + (noto ? 'notoriété' : 'histoire') + ' : ' + ev.liste.length + ' relevé(s) différent(s).</p><ul>' + ev.liste.map(function (e) { return '<li>' + dateFr(e.jour) + ' : ' + (e.retire ? 'retiré' : noto ? aff(e.valeur) : 'texte mis à jour') + '</li>'; }).join('') + '</ul>';
                }) : A.valeur(th, cle, jour0).then(function (r) {
                  if (r.valeur === undefined) return '<p>' + E(f.nom) + ' : pas encore archivé au ' + dateLongue(jour0) + ' (archives depuis le ' + dateFr(r.depuis) + ').</p>';
                  return '<p><b>' + E(f.nom) + '</b> au ' + dateLongue(jour0) + ' (relevé du ' + dateFr(r.jour) + ') : ' + (noto ? aff(r.valeur) + '.</p>' : '</p>' + aff(r.valeur));
                })).then(fin, function () { fin('<p>Archives indisponibles pour le moment.</p>'); });
              });
              return;
            }
            // 01/01/2027 (archives de tout, dernière donnée lisible seulement par la page Archives) : état du site web d'un lieu
            // nommé, relevé par le robot Liens cassés (thème « liens », une clé par adresse web) : « le site du Louvre marchait-il le 20 décembre ? »
            if (f && !(f.site && /^https?:/.test(f.site)) && (jl || evl) && / (site|sites|page web|site web|site internet) /.test(nq) && / (marche|marchait|fonctionne|fonctionnait|en ligne|mort|casse|accessible|verifie|etat|evolution|historique) /.test(nq)) {
              // 01/01/2027 (issue 98) : lieu sans site web connu : le dire plutôt que montrer la carte du lieu
              rep.innerHTML = tete + '<p>Aucun site web n’est connu pour <b>' + E(f.nom) + '</b> dans les données du guide (OpenStreetMap) : le robot Liens cassés n’a donc rien testé ni archivé pour ce lieu.</p><p class="note"><a href="' + root + 'archives/">Toutes les archives</a></p>' + boutonIA(q, d, 1) + '</div>';
              return;
            }
            if (f && f.site && /^https?:/.test(f.site) && / (site|sites|lien|page web|site web|site internet) /.test(nq) && / (marche|marchait|fonctionne|fonctionnait|en ligne|mort|casse|accessible|verifie|etat|evolution|historique) /.test(nq)) {
              var jour1 = jl || new Date().toISOString().slice(0, 10), u0 = f.site;
              rep.innerHTML = tete + '<p>Lecture des archives des liens…</p></div>';
              chargerArchives(function (A) {
                var fin = function (h) { rep.innerHTML = tete + h + '<p class="note">Archives du guide (robot Liens cassés : un lien n’est déclaré mort qu’après deux échecs nets à un jour d’écart ; les refus d’accès ne comptent pas). <a href="' + root + 'archives/">Toutes les archives</a></p>' + boutonIA(q, d, 1) + '</div>'; };
                if (!A) return fin('<p>Archives indisponibles pour le moment.</p>');
                var etat = function (v) { var ok = /^[23]\d\d$/.test(String(v[1])), mort = (v[2] || 0) >= 2; return mort ? '<b>hors service</b> (' + E(v[1]) + ', ' + v[2] + ' échecs de suite)' : ok ? '<b>en ligne</b> (réponse ' + E(v[1]) + ')' : (v[2] ? 'en échec une fois (' + E(v[1]) + '), à confirmer' : 'sans réponse nette (' + E(v[1]) + ', accès refusé aux robots : souvent normal)'); };
                (evl && !jl ? A.evolution('liens', u0, 10).then(function (ev) {
                  if (!ev.liste.length) return '<p>Aucun changement archivé pour le site de ' + E(f.nom) + ' (archives depuis le ' + dateFr(ev.depuis) + ').</p>';
                  return '<p>Site de <b>' + E(f.nom) + '</b> (' + E(u0) + ') : ' + ev.liste.length + ' relevé(s).</p><ul>' + ev.liste.map(function (e) { return '<li>' + dateFr(e.jour) + ' : ' + (e.retire ? 'plus suivi' : 'testé le ' + dateFr(e.valeur[0]) + ', ' + etat(e.valeur)) + '</li>'; }).join('') + '</ul>';
                }) : A.valeur('liens', u0, jour1).then(function (r) {
                  if (r.valeur === undefined) return '<p>Le site de ' + E(f.nom) + ' n’est pas encore archivé au ' + dateLongue(jour1) + ' (archives depuis le ' + dateFr(r.depuis) + ').</p>';
                  return '<p>Site de <b>' + E(f.nom) + '</b> (<a href="' + E(u0) + '" target="_blank" rel="noopener nofollow">' + E(u0.replace(/^https?:\/\/(www\.)?/, '').slice(0, 60)) + '</a>) au ' + dateLongue(jour1) + ' : dernier test le ' + dateFr(r.valeur[0]) + ', ' + etat(r.valeur) + '.</p>';
                })).then(fin, function () { fin('<p>Archives indisponibles pour le moment.</p>'); });
              });
              return;
            }
            var aq = archivesQ(q);  // « aéroports près de Lyon le 20 décembre », « évolution des lignes de bus à Lyon » (29/12/2026)
            if (aq) { rep.innerHTML = tete + '<p>Lecture des archives…</p></div>'; archivesRep(aq, d).then(function (h) { rep.innerHTML = tete + h + boutonIA(q, d, 1) + '</div>'; }); return; }
            var jpop = popQ(q);  // « population de Lyon en 1990 » (archives de la population, 07/12/2026)
            if (jpop) { rep.innerHTML = tete + '<p>Lecture des archives de la population…</p></div>'; popPassee(jpop, d).then(function (h) { rep.innerHTML = tete + h + boutonIA(q, d, 1) + '</div>'; }); return; }
            var ja = airPasseQ(q);  // « qualité de l'air à X le 3 décembre » (archives de l'air, 07/12/2026)
            if (ja) { rep.innerHTML = tete + '<p>Lecture des archives de la qualité de l’air…</p></div>'; airPasse(ja, d).then(function (h) { rep.innerHTML = tete + h + boutonIA(q, d, 1) + '</div>'; }); return; }
            var jp = jourPasse(q);
            if (jp) { rep.innerHTML = tete + '<p>Lecture des archives météo…</p></div>'; meteoPassee(jp, d).then(function (h) { rep.innerHTML = tete + h + boutonIA(q, d, 1) + '</div>'; }); return; }
            var hjq = hajjQ(q, d);  // hajj et Aïd al-Adha (02/01/2027, séance de 9 h 15), avant le ramadan (« eid »)
            if (hjq) { rep.innerHTML = tete + hjq + boutonIA(q, d, 1) + '</div>'; return; }
            var plq = pelerinageQ(q, d);  // pèlerinages (02/01/2027, séance de 10 h 30)
            if (plq) { rep.innerHTML = tete + plq + boutonIA(q, d, 1) + '</div>'; return; }
            var rq = ramadanQ(q, d);  // voyager pendant le ramadan (01/01/2027)
            if (rq) { rep.innerHTML = tete + rq + boutonIA(q, d, 1) + '</div>'; return; }
            var mq = medicQ(q, d);  // voyager avec un traitement médical (31/12/2026, 4e séance)
            if (mq) { rep.innerHTML = tete + mq + boutonIA(q, d, 1) + '</div>'; return; }
            var tx = taxiQ(q, d, f);  // carte à montrer au chauffeur de taxi (31/12/2026)
            if (tx) { rep.innerHTML = tete + tx + boutonIA(q, d, 1) + '</div>'; return; }
            var ov = ouvertQ(q, d, L, f);
            if (ov) { rep.innerHTML = tete + ov + boutonIA(q, d, 1) + '</div>'; return; }
            var rk = rayonQ(q);
            if (rk && !(f && / (ouvert|horaires?) /.test(' ' + norm(q) + ' '))) {  // autour de moi / de mon hébergement : rayon, carte, distances à pied
              var gen0 = f && /^(the |l |le |la )?(hotel|hostel|auberge|appartement|gare|centre)( (hotel|hostel))?$/.test(norm(f.nom).trim());
              repVisite(visiteQ(q, rk, gen0 ? null : f)); return;
            }
            if (rk && / (moi|ici|je suis|ou je suis|ma position) /.test(' ' + norm(q) + ' ') && navigator.geolocation) {
              rep.innerHTML = tete + '<p>Recherche de votre position…</p></div>';
              navigator.geolocation.getCurrentPosition(function (p) {
                var loin = distKm(p.coords.latitude, p.coords.longitude, d.lat, d.lon) > 40;
                rep.innerHTML = tete + (loin ? '<p>Vous semblez loin ' + deV(d.nom) + ' : voici les adresses autour de son centre.</p>' + autourDe(q, d, L, d.lat, d.lon, '', rk) : autourDe(q, d, L, p.coords.latitude, p.coords.longitude, 'votre position', rk)) + '</div>';
              }, function () { rep.innerHTML = tete + '<p>Position non disponible : voici les adresses autour du centre.</p>' + autourDe(q, d, L, d.lat, d.lon, '', rk) + '</div>'; }, { timeout: 10000, maximumAge: 300000 });
              return;
            }
            // « autour de mon hôtel » sans nom d'hôtel : le mot « hôtel » désignait un établissement appelé « Hotel »
            // (Lisbonne, chasseur d'erreurs, 30/11/2026) ; on répond autour du centre et on demande le nom.
            var gen = rk && f && /^(the |l |le |la )?(hotel|hostel|auberge|appartement|gare|centre)( (hotel|hostel))?$/.test(norm(f.nom).trim());
            if (gen) f = null;
            if (rk) { rep.innerHTML = tete + (gen ? '<p>Donnez le nom de votre hôtel (« autour de l’hôtel Avenida ») pour chercher autour de lui ; en attendant, voici les adresses autour du centre.</p>' : '') + autourDe(q, d, L, f ? f.lat : d.lat, f ? f.lon : d.lon, f ? f.nom : '', rk) + boutonIA(q, d, 1) + '</div>'; return; }
            var vq = voyageursQ(q, d, f, L);  // végétarien, chiens, pas cher, parcs régionaux (15/12/2026)
            if (vq) { rep.innerHTML = tete + vq + boutonIA(q, d, 1) + '</div>'; return; }
            var pp = pratiquesPro(q, d, f, L);
            if (pp) { rep.innerHTML = tete + pp + boutonIA(q, d, 1) + '</div>'; return; }
            var cm = commodites(q, d, f);
            if (cm) { rep.innerHTML = tete + cm + boutonIA(q, d, 1) + '</div>'; return; }
            var th = !f || / (enfants?|famille|gratuite?s?|ski|skier|stations? de ski|sports? d hiver|belvederes?|miradouros?|points? de vue|panoramas?|d en haut|coucher de soleil) /.test(' ' + norm(q) + ' ') ? thematique(q, d, L) : '';
            if (th) { rep.innerHTML = tete + th + boutonIA(q, d, 1) + '</div>'; return; }
            if (f) {
              rep.innerHTML = tete + repLieu(f, d) + (/^(Plage|Plage aménagée|Baignade)$/.test(f.type) ? '<div class="q-plage"><p>Conditions en ce moment…</p></div>' : '') + boutonIA(q, d, 1) + '</div>';
              var zp = rep.querySelector('.q-plage'); if (zp) plageDirect(f, d).then(function (h) { zp.innerHTML = h; });
              return;
            }
            var vq = !ch ? visiteQ(q, null, null) : null;
            if (vq) { repVisite(vq); return; }
            var nl = ch ? nomApresChiffre(q, d) : '';
            if (nl) { rep.innerHTML = tete + pasLeChiffre(ch, nl) + boutonIA(q, d) + '</div>'; memoireIA(rep, q, d); return; }
            var r_ = repondre(q, d);
            if (r_) { rep.innerHTML = tete + r_ + boutonIA(q, d, 1) + '</div>'; return; }
            chargerReponses().then(function (liste) {
            var rl = reponseLecteur(q, d, liste);
            if (rl) { rep.innerHTML = tete + '<p>' + E(rl.r).replace(/\n/g, '<br>') + '</p><p class="note">Réponse rédigée le ' + E(rl.date || '') + ' à la question d’un lecteur' + (rl.source ? ' · source : ' + E(rl.source) : '') + '.</p>' + boutonIA(q, d, 1) + '</div>'; return; }
            rep.innerHTML = tete + '<p class="q-vide">Je cherche dans tous les textes de ' + E(d.nom) + '…</p></div>';
            chercherTextes(q, d).then(function (h) { rep.innerHTML = tete + (h || portrait(d)) + boutonIA(q, d) + envoyer(q, d) + '</div>'; memoireIA(rep, q, d, !!h); }).catch(function () { rep.innerHTML = tete + portrait(d) + boutonIA(q, d) + envoyer(q, d) + '</div>'; });
            });
          });
        });
        });
      });
    }
    form.addEventListener('submit', function (e) { e.preventDefault(); demander(); });
    input.addEventListener('focus', function () { chargerIndex(function () {}); }, { once: true });
  }
  boites.forEach(initBoite);
  window.DME_initQuestions = initBoite;  // panneau de question de la recherche universelle (static/recherche.js)
  /* « Voir à une date passée » (16/12/2026) : static/archives.js chargé seulement quand le lecteur ouvre le bloc */
  document.addEventListener('toggle', function (ev) {
    var el = ev.target;
    if (!el || !el.classList || !el.classList.contains('arch-passe') || !el.open || el.getAttribute('data-pret')) return;
    el.setAttribute('data-pret', '1');
    var sl = (document.querySelector('[data-ville]') || document.getElementById('fiche-dyn') || { getAttribute: function () { return ''; } });
    var slug = sl.getAttribute('data-ville') || sl.getAttribute('data-slug');
    var go = function () { charger(slug, function (d) { if (d && window.DME_archives) window.DME_archives.fiche(el, d); }); };
    if (window.DME_archives) return go();
    var sc = document.createElement('script'); sc.src = root + 'static/archives.js'; sc.onload = go; document.head.appendChild(sc);
  }, true);
})();
