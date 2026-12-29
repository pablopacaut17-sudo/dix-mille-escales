/* Dix Mille Escales – visiter une ville : incontournables variés, itinéraires (½ journée, 1, 2, 3 jours) regroupés à pied,
   carte de l'itinéraire, « autour de moi / de mon hébergement », où manger et spécialités à goûter.
   Demande de Pablo du 14/12/2026 (« à Prague, que des musées ») : chaque réponse mélange les types de lieux
   (au plus 1 musée par demi-journée), les plus connus d'abord.
   Tout se calcule dans le navigateur à partir des lieux de la fiche (OpenStreetMap, ODbL ; Wikidata, CC0) ; le script
   n'est chargé qu'à la première question de ce genre, la carte (Leaflet + tuiles OpenStreetMap) seulement à l'ouverture.
   Aucune position ni adresse n'est envoyée à un service tiers ; les étapes « faites » restent sur l'appareil. */
(function () {
  if (window.DMEV) return;
  var root = document.body.getAttribute('data-root') || '';
  var V = window.DMEV = { ctx: {}, plans: {} };
  var LEAFLET = 'https://cdn.jsdelivr.net/npm/leaflet@1.9.4/dist/';
  var TUILES = 'https://tile.openstreetmap.org/{z}/{x}/{y}.png';
  var CREDIT = '© <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener">contributeurs OpenStreetMap</a>';

  function E(t) { return String(t == null ? '' : t).replace(/[&<>"]/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]; }); }
  function norm(t) { return (t || '').toLowerCase().normalize('NFD').replace(/[̀-ͯ]/g, '').replace(/[’'`\-|?!.,;:()«»"]/g, ' ').replace(/\s+/g, ' ').trim(); }
  function virg(x) { return String(x).replace('.', ','); }
  function km(a, b) { var t = Math.PI / 180, x = Math.sin((b.lat - a.lat) * t / 2), y = Math.sin((b.lon - a.lon) * t / 2); return 12742 * Math.asin(Math.sqrt(x * x + Math.cos(a.lat * t) * Math.cos(b.lat * t) * y * y)); }
  function minutes(k) { return Math.max(1, Math.round(k * 1.3 / 4.5 * 60)); }  // détours des rues (× 1,3), 4,5 km/h
  function duree(mn) { return mn < 60 ? mn + ' min' : Math.floor(mn / 60) + ' h' + (mn % 60 ? ' ' + String(mn % 60).padStart(2, '0') : ''); }
  function dist(k) { return k < 1 ? (Math.round(k * 1000 / 50) * 50 || 50) + ' m' : virg(Math.round(k * 10) / 10) + ' km'; }
  function aV(nom) { return /^Le /.test(nom) ? 'au ' + nom.slice(3) : /^Les /.test(nom) ? 'aux ' + nom.slice(4) : /^La /.test(nom) ? 'à la ' + nom.slice(3) : 'à ' + nom; }
  function lireStock(k) { try { return JSON.parse(localStorage.getItem(k) || '{}') || {}; } catch (e) { return {}; } }
  function garderStock(k, v) { try { localStorage.setItem(k, JSON.stringify(v)); } catch (e) {} }
  function lireJson(url) {
    return fetch(url).then(function (r) { if (!r.ok) throw new Error(r.status); return r.arrayBuffer(); }).then(function (b) {
      var o = new Uint8Array(b);
      if (o[0] === 0x1f && o[1] === 0x8b) return new Response(new Blob([b]).stream().pipeThrough(new DecompressionStream('gzip'))).json();
      return JSON.parse(new TextDecoder().decode(o));
    });
  }

  /* 1. Familles de lieux : d'après le type OpenStreetMap, puis le nom (dans la langue du pays) quand le type est vague */
  var FAM = {
    monument: ['Monument et édifice', '🏛'], chateau: ['Château et palais', '🏰'], eglise: ['Édifice religieux', '⛪'], pont: ['Pont', '🌉'],
    place: ['Place', '⛲'], rue: ['Rue', '🚶'], quartier: ['Quartier à flâner', '🏘'], vue: ['Point de vue', '🔭'], parc: ['Parc et jardin', '🌳'],
    marche: ['Marché', '🧺'], musee: ['Musée', '🖼'], sortie: ['Sortie et loisir', '🎡'], nature: ['Nature', '🏞'], plage: ['Plage', '🏖'], memorial: ['Mémorial', '🕯']
  };
  var R_EGLISE = /(cath[eé]dra|basili|[eé]glise|church|chapel|chapelle|kostel|chr[aá]m|bo[zž][ií]|svat[aéý]|kirche|\bdom\b|m[uü]nster|ko[sś]ci[oó][lł]|katedr|chiesa|duomo|iglesia|igreja|templo|mosqu|mezquita|moschee|masjid|cami(i)?\b|me[sš]ita|synago|temple|tempel|-(ji|dera|in|gu)\b|jing[uū]|sanctuaire|santuario|shrine|jinja|taisha|pagod|\bwat\b|abbaye|abbey|monast|couvent|klo[sš]ter|convento|minster|sobor|tserkov|cerkiew)/i;
  var R_PONT = /(\bpont\b|bridge|\bmost\b|br[uü]cke|ponte\b|puente|brug\b|k[oö]pr[uü])/i;
  var R_PLACE = /(\bplace\b|square|n[aá]m[eě]st[ií]|\bplatz|piazza|plaza|pra[cç]a|\bplein\b|rynek|\btorget|\btorv\b|meydan)/i;
  var R_RUE = /(\brue\b|street|ulice|stra[sß]e|\bvia\b|calle|\brua\b|avenue|boulevard|promenade|gasse|ulica)/i;
  var R_VUE = /(belv[eé]d|viewpoint|mirador|miradouro|rozhledn|aussicht|observ|panoram|tower|\btour\b|torre\b|\bturm\b|v[eě][zž])/i;
  var R_CHATEAU = /(ch[aâ]teau|castle|palais|palace|pal[aá]c|schloss|burg\b|castillo|castello|pala(zz|c)|hrad\b|z[aá]mek|alc[aá]zar|forteresse|citadel)/i;
  function famille(f) {
    var t = f.type || '', n = f.nom || '';
    if (f._fam) return f._fam;
    var k = t === 'Quartier' ? 'quartier' : t === 'Marché' ? 'marche' : /^(Musée|Galerie)$/.test(t) ? 'musee'
      : /^(Parc|Jardin|Réserve naturelle|Parc national|Espace naturel protégé)$/.test(t) ? 'parc'
      : /^(Belvédère|Sommet|Falaise)$/.test(t) ? 'vue' : /^(Zoo|Aquarium|Parc d’attractions|Parc aquatique|Théâtre|Cinéma)$/.test(t) ? 'sortie'
      : /^(Plage|Plage aménagée|Baignade)$/.test(t) ? 'plage' : /^(Cascade|Grotte|Baie|Volcan|Glacier)$/.test(t) ? 'nature'
      : /^(Église|Lieu de culte|Monastère)$/.test(t) ? 'eglise' : t === 'Pont' ? 'pont' : t === 'Place' ? 'place' : t === 'Rue' ? 'rue'
      : t === 'Château' ? 'chateau' : t === 'Mémorial' ? 'memorial' : '';
    if (!k || k === 'monument' || /^(Site à voir|Monument|Mémorial)$/.test(t)) {
      if (R_EGLISE.test(n) && t !== 'Musée') k = 'eglise';
      else if (R_PONT.test(n)) k = 'pont';
      else if (R_PLACE.test(n) && !/(museum|mus[eé])/i.test(n)) k = 'place';
      else if (R_CHATEAU.test(n)) k = 'chateau';
      else if (R_VUE.test(n) && t !== 'Mémorial') k = 'vue';
      else if (R_RUE.test(n) && t === 'Site à voir') k = 'rue';
      else if (!k) k = 'monument';
    }
    return (f._fam = k);
  }
  V.famille = famille;

  /* 2. Notoriété : patrimoine mondial, fiche Wikidata, nombre de Wikipédia (champ « n » quand le robot l'a relevé),
     citation du guide Wikivoyage, nom traduit en français dans OpenStreetMap, distance au centre. */
  var BASE = { monument: 30, chateau: 32, eglise: 28, pont: 30, place: 30, rue: 22, quartier: 26, vue: 26, parc: 18, marche: 22, musee: 16, sortie: 12, nature: 22, plage: 24, memorial: -5 };
  var FRANCO = { FR: 1, BE: 1, CH: 1, LU: 1, MC: 1, CA: 1, SN: 1, CI: 1, MA: 1, TN: 1, DZ: 1, RE: 1, GP: 1, MQ: 1, GF: 1, PF: 1, NC: 1, HT: 1 };
  function note(f, d) {
    if (f._note != null) return f._note;
    var k = famille(f), s = BASE[k] || 10;
    if (f.type === 'Galerie' && !f.wikidata) s = 2;  // galeries marchandes sans fiche encyclopédique
    if (k === 'memorial' && !f.wikidata) s = -30;     // plaques et pavés de mémoire : pas une visite
    // 15/12/2026 (Grand chantier) : quand la notoriété est mesurée (n), elle compte davantage et le patrimoine mondial moins :
    // à Kyoto, 17 temples sont au patrimoine mondial et passaient tous devant Fushimi Inari-taisha (55 Wikipédia, hors liste).
    if (f.patrimoine_mondial) s += f.n ? 30 : 60;
    if (f.wikidata) s += 25;
    if (f.n) s += Math.min(70, f.n * 1.2);             // nombre de langues Wikipédia (robot Notoriété)
    if (f.wikivoyage) s += 25;
    if (f.histoire && f.histoire.f && f.histoire.f.photo) s += 6;
    if (f.histoire && f.histoire.t) s += 6;
    if (!FRANCO[d.cc] && /^(Cathédrale|Château|Pont|Place|Horloge|Mur|Musée|Palais|Tour|Église|Basilique|Jardin|Vieille|Porte|Quartier|Rue|Colline|Fontaine|Statue|Monastère|Synagogue|Mosquée|Temple|Cimetière|Marché)\b|\b(de la|du|des)\b/.test(f.nom || '')) s += 15;
    if (f.horaires) s += 2;
    // 15/12/2026 (soir) : les palais urbains sans notoriété mesurée (Kaunický palác, Palais Buquoy… à Prague, il y en a des
    // dizaines avec une fiche Wikidata) ne passent plus devant les vrais incontournables ; le robot Notoriété (champ n) tranche.
    if (k === 'chateau' && !f.patrimoine_mondial && !(f.n >= 12) && /(pal[aá]c|palais|palazz|palacio|palau|palast|pałac|palat)/i.test(f.nom || '')) s -= 14;
    var c = d.lat != null && f.lat != null ? km(d, f) : (f.distance_km || 0);
    f._dc = c;
    s -= ((f.n || 0) >= 20 || f.patrimoine_mondial ? 2 : 4) * Math.max(0, c - 2);  // très connus : la distance pèse moitié moins (15/12/2026)
    return (f._note = s);
  }
  V.note = note;

  /* Lieux candidats d'une ville : à voir + quartiers + marchés + plages, sans doublon de nom */
  function candidats(d, L) {
    var cle = d.slug;
    if (V.ctx[cle] && V.ctx[cle].cand) return V.ctx[cle].cand;
    var vus = {}, res = [];
    function ajoute(f) {
      if (f.lat == null || f.lon == null || !f.nom) return;
      var n = norm(f.nom);
      if (vus[n] || (f.wikidata && vus[f.wikidata])) return; vus[n] = 1; if (f.wikidata) vus[f.wikidata] = 1;  // une rue = plusieurs tronçons OSM, un seul identifiant Wikidata
      res.push(f);
    }
    // 15/12/2026 (chantier « incontournables ») : les lieux les plus connus d'abord (patrimoine mondial, notoriété Wikidata), pour que
    // le nom gardé soit le leur ; puis les alentours très connus (Arashiyama, Château de Fushimi à Kyoto) dans le rayon élargi ci-dessous.
    (L || []).slice().sort(function (a, b) { return (b.n || 0) - (a.n || 0); }).forEach(function (f) {
      if (f.rubrique === 'alentours' && f.wikidata && ((f.n || 0) >= 20 || f.patrimoine_mondial)) ajoute(f);
      else if (f.rubrique === 'voir' || (f.rubrique === 'acheter' && f.type === 'Marché') || (f.rubrique === 'faire' && /^(Plage|Plage aménagée|Zoo|Aquarium|Parc d’attractions|Parc aquatique)$/.test(f.type))) ajoute(f);
    });
    // Quartiers : seulement ceux dont le nom s'écrit en lettres latines (à Kyoto, les « quartiers » OSM sont des pâtés de
    // maisons, 丁子風呂町… : ni une visite ni un repère lisible pour un lecteur francophone)
    (d.quartiers || []).slice(0, 12).forEach(function (q) { if (latin(q.nom)) ajoute({ nom: q.nom, type: 'Quartier', lat: q.lat, lon: q.lon, _q: 1 }); });
    (d.marches || []).forEach(function (m) { ajoute({ nom: m.nom, type: 'Marché', lat: m.lat, lon: m.lon }); });
    var rayon = { phare: 8, intermediaire: 6 }[d.niveau] || 5;
    // Rayon élargi pour les lieux très connus (Fushimi Inari-taisha à 6 km de Kyoto, Arashiyama à 8 km) : jusqu'à 15 km (phare),
    // 12 km (intermédiaire) ou 8 km quand Wikipédia leur consacre au moins 20 articles ou qu'ils sont au patrimoine mondial.
    var rayonCelebre = { phare: 15, intermediaire: 12 }[d.niveau] || 8;
    res = res.filter(function (f) { note(f, d); return (f._dc <= rayon || (f._dc <= rayonCelebre && ((f.n || 0) >= 20 || f.patrimoine_mondial))) && f._note > -10; });
    res.sort(function (a, b) { return b._note - a._note; });
    // Un seul arrêt pour des lieux à moins de 100 m l'un de l'autre (Horloge astronomique et Hôtel de Ville de la Vieille Ville
    // à 27 m, Château de Prague et Cathédrale Saint-Guy à 90 m) : le plus connu garde l'étape, les autres sont « sur place aussi ».
    var gardes = [];
    res.forEach(function (f) {
      var g = null;
      // 15/12/2026 (Grand chantier) : jusqu'à 200 m pour deux lieux de même famille (Kinkaku-ji et « Pavillon d'Or » à 150 m,
      // deux objets Wikidata pour un même temple ; deux églises d'une même place)
      for (var i = 0; i < gardes.length && !g; i++) if (!gardes[i]._q && !f._q && (km(gardes[i], f) < 0.1 || (km(gardes[i], f) < 0.2 && (famille(gardes[i]) === famille(f) || ((gardes[i].n || 0) >= 20 && (gardes[i].n || 0) >= (f.n || 0)))))) g = gardes[i];
      // 21/12/2026 : un lieu très connu à moins de 200 m d'un plus connu encore (Notre-Dame de Týn à 160 m de l'Horloge, sur la
      // place de la Vieille-Ville) était une étape à part… souvent écartée du programme : il est désormais « sur place aussi »
      if (g) { if ((f._note >= 22 || (f.n || 0) >= 20) && famille(f) !== 'memorial' && (g._aussi = g._aussi || []).length < 4) g._aussi.push(f.nom); return; }
      gardes.push(f);
    });
    (V.ctx[cle] = V.ctx[cle] || {}).cand = gardes;
    return gardes;
  }
  function latin(t) { return /[A-Za-zÀ-ɏ]{3}/.test(t || ''); }
  /* Thèmes de l'itinéraire : « s'il pleut » (lieux couverts) et « avec des enfants » (sorties, parcs, moins d'étapes) */
  var THEMES = {
    pluie: { nom: '☔ S’il pleut', garde: /^(musee|eglise|chateau|monument|marche|sortie|memorial)$/, bonus: { musee: 30, eglise: 12, chateau: 12, sortie: 18, marche: 8 }, plafond: { musee: 3, eglise: 2, chateau: 2, monument: 2, marche: 1, sortie: 2, memorial: 0 } },
    soir: { nom: '🌙 Le soir', garde: /^(vue|place|pont|quartier|rue|chateau|monument|eglise|sortie)$/, bonus: { vue: 30, pont: 22, place: 20, quartier: 18, rue: 15, sortie: 10, musee: -40 }, plafond: { vue: 1, pont: 1, place: 1, quartier: 1, rue: 1, chateau: 1, monument: 1, eglise: 1, sortie: 1 } },
    enfants: { nom: '🧒 Avec des enfants', garde: /^(sortie|parc|plage|vue|chateau|place|pont|monument|nature|marche|musee|quartier)$/, bonus: { sortie: 45, parc: 28, plage: 22, nature: 15, vue: 12, chateau: 10, musee: -6 }, plafond: { sortie: 2, parc: 2, plage: 1, nature: 1, vue: 1, chateau: 1, place: 1, pont: 1, monument: 1, marche: 1, musee: 1, quartier: 1 } }
  };
  function candidatsTheme(d, L, theme) {
    var c = candidats(d, L), T = THEMES[theme];
    if (!T) return c;
    return c.filter(function (f) { return T.garde.test(famille(f)) && !(theme === 'pluie' && f.type === 'Zoo') && !(theme === 'soir' && /^(Zoo|Aquarium|Parc d’attractions|Parc aquatique)$/.test(f.type)); })
      .map(function (f) { return [f, f._note + (T.bonus[famille(f)] || 0)]; }).sort(function (a, b) { return b[1] - a[1]; }).map(function (x) { return x[0]; });
  }
  V.candidats = candidats;

  /* 3. Incontournables : les mieux notés, avec un mélange de familles (au plus 2 de chaque dans les 10 premiers) */
  function melanger(cand, n, plafond) {
    var cpt = {}, res = [], reste = [], vedettes = 0;
    cand.forEach(function (f) {
      var k = famille(f), max = (plafond && plafond[k] != null) ? plafond[k] : 2;
      // 15/12/2026 (Grand chantier) : un lieu très connu (≥ 30 Wikipédia) passe même si son type est déjà pris deux fois
      // (Kyoto : Kiyomizu-dera, Kinkaku-ji ET Fushimi Inari-taisha sont trois lieux de culte), dans la limite de la moitié de la liste
      var vedette = (f.n || 0) >= 30 && vedettes < Math.ceil(n / 2) && max > 0;
      if (res.length < n && ((cpt[k] || 0) < max || vedette)) { if ((cpt[k] || 0) >= max) vedettes++; cpt[k] = (cpt[k] || 0) + 1; res.push(f); } else reste.push(f);
    });
    for (var i = 0; res.length < n && i < reste.length; i++) if (famille(reste[i]) !== 'memorial') res.push(reste[i]);
    return res;
  }

  /* 4. Itinéraires : k = 0,5 / 1 / 2 / 3 jours ; 6 étapes par jour (3 le matin, 3 l'après-midi) */
  var PLAFOND_JOUR = { musee: 2, eglise: 2, chateau: 2, monument: 3, place: 2, pont: 1, rue: 1, quartier: 1, vue: 1, parc: 1, marche: 1, sortie: 1, nature: 1, plage: 1, memorial: 0 };
  function ordonner(etapes, depart) {  // ordre qui fait le moins marcher (plus proche voisin depuis chaque départ possible, ou depuis l'hébergement)
    if (etapes.length < 2 || (etapes.length < 3 && !depart)) return etapes.slice();
    var mieux = null, lg = 1e9;
    var departs = depart ? [etapes.slice().sort(function (a, b) { return km(depart, a) - km(depart, b); })[0]] : etapes;
    departs.forEach(function (dep) {
      var reste = etapes.filter(function (x) { return x !== dep; }), o = [dep], t = 0;
      while (reste.length) { var der = o[o.length - 1], im = 0; reste.forEach(function (f, i) { if (km(der, f) < km(der, reste[im])) im = i; }); t += km(der, reste[im]); o.push(reste.splice(im, 1)[0]); }
      if (t < lg) { lg = t; mieux = o; }
    });
    return mieux;
  }
  function composer(d, L, k, depart, theme) {
    var T = THEMES[theme], PJ = T ? T.plafond : PLAFOND_JOUR;
    if (theme === 'soir') k = 0.5;  // une soirée : 3 étapes en plein air ou éclairées, puis dîner et un verre
    var cand = candidatsTheme(d, L, theme), nj = Math.max(1, Math.ceil(k)), parJour = k < 1 ? 3 : (theme === 'enfants' ? 4 : 6);
    var plafondTotal = {}; Object.keys(PJ).forEach(function (x) { plafondTotal[x] = PJ[x] ? Math.max(1, Math.ceil(PJ[x] * Math.max(k, 0.5))) : 0; });
    if (k < 1 && theme !== 'pluie') plafondTotal.musee = 1;
    var pool = melanger(cand, nj * parJour + 4, plafondTotal);
    if (!pool.length) return null;
    nj = Math.max(1, Math.min(nj, Math.ceil(pool.length / 3)));
    // germes : les mieux notés, à plus de 1,2 km les uns des autres (un secteur par jour)
    var germes = [];
    pool.forEach(function (f) { if (germes.length < nj && germes.every(function (g) { return km(g, f) > 1.2; })) germes.push(f); });
    pool.forEach(function (f) { if (germes.length < nj && germes.indexOf(f) < 0) germes.push(f); });
    var jours = germes.map(function (g) { var c = {}; c[famille(g)] = 1; return { e: [g], c: c }; });
    // 15/12/2026 (soir) : une journée reste dans un secteur : au plus 3 km du lieu qui ouvre la journée (5 km dans les très
    // grandes villes, où les incontournables sont loin les uns des autres : Kyoto) ; les trajets de plus de 2 km proposent
    // la station de métro, de tram ou la gare la plus proche (marche()).
    var rj = d.niveau === 'phare' ? 5 : 3;
    pool.forEach(function (f) {
      if (germes.indexOf(f) > -1) return;
      var best = null, dm = 1e9, kf = famille(f);
      jours.forEach(function (j) {
        if (j.e.length >= parJour || (j.c[kf] || 0) >= (k < 1 && kf === 'musee' && theme !== 'pluie' ? 1 : PJ[kf] || 1) || km(j.e[0], f) > rj) return;
        var dd = Math.min.apply(null, j.e.map(function (x) { return km(x, f); }));
        if (dd < dm) { dm = dd; best = j; }
      });
      if (best && dm < 3.5) { best.e.push(f); best.c[kf] = (best.c[kf] || 0) + 1; }
    });
    // journées trop courtes après ce resserrement : on complète avec les lieux suivants du même secteur
    cand.forEach(function (f) {
      if (pool.indexOf(f) > -1 || famille(f) === 'memorial') return;
      var kf = famille(f);
      jours.forEach(function (j) {
        if (f._pris || j.e.length >= Math.min(parJour, 5) || (j.c[kf] || 0) >= (PJ[kf] || 1) || km(j.e[0], f) > rj * 0.7) return;
        if (Math.min.apply(null, j.e.map(function (x) { return km(x, f); })) < 1.2) { j.e.push(f); j.c[kf] = (j.c[kf] || 0) + 1; f._pris = 1; }
      });
    });
    cand.forEach(function (f) { delete f._pris; });
    var restos = (L || []).filter(function (f) { return f.rubrique === 'manger' && f.lat != null; }), pris = {};
    var soirs = (L || []).filter(function (f) { return f.rubrique === 'manger' && /^(Bar|Pub)$/.test(f.type) && f.lat != null; });
    var plan = { k: k, jours: [] };
    jours.forEach(function (j, i) {
      var e = ordonner(j.e, depart), m = k < 1 ? e.length : Math.ceil(e.length / 2);
      var matin = e.slice(0, m), apm = e.slice(m);
      // au plus 1 musée par demi-journée : échange avec l'étape la plus proche de l'autre moitié
      if (theme !== 'pluie') [[matin, apm], [apm, matin]].forEach(function (p) {
        var mus = p[0].filter(function (f) { return famille(f) === 'musee'; });
        if (mus.length > 1 && !p[1].some(function (f) { return famille(f) === 'musee'; })) {
          var x = mus[1], y = p[1].slice().sort(function (a, b) { return km(a, x) - km(b, x); })[0];
          if (y) { p[0][p[0].indexOf(x)] = y; p[1][p[1].indexOf(y)] = x; }
        }
      });
      matin = ordonner(matin, depart); apm = apm.length ? ordonner(apm) : apm;
      if (apm.length && matin.length && km(matin[matin.length - 1], apm[apm.length - 1]) < km(matin[matin.length - 1], apm[0])) apm.reverse();
      var midi = matin[matin.length - 1], dernier = (apm.length ? apm[apm.length - 1] : midi);
      var dej = k < 1 ? null : restoPres(midi, restos, pris, d), diner = k < 1 && theme !== 'soir' ? null : restoPres(dernier, restos, pris, d);
      var verre = null, dv = 1e9; soirs.forEach(function (b) { var x = km(dernier, b); if (!pris[b.nom] && x < dv && x < 0.9) { dv = x; verre = b; } });
      if (verre) pris[verre.nom] = 1;
      if (theme === 'enfants') verre = null;
      var tous = matin.concat(apm), lg = 0; for (var t = 1; t < tous.length; t++) lg += km(tous[t - 1], tous[t]);
      // pauses selon le thème : aire de jeux et glace (enfants), café au chaud (pluie), toujours à moins de 600 m
      var pauses = [];
      function proche(p, test, max) { var b = null, db = max || 0.6; (L || []).forEach(function (f) { if (f.lat == null || pris[f.nom] || !test(f)) return; var x = km(p, f); if (x < db) { db = x; b = f; } }); if (b) { pris[b.nom] = 1; b._dp = db; } return b; }
      if (theme === 'enfants') {
        var aj = proche(midi, function (f) { return f.type === 'Aire de jeux'; }); if (aj) pauses.push(['🛝', 'Aire de jeux après le déjeuner', aj]);
        var gl = proche(dernier, function (f) { return f.type === 'Glacier'; }); if (gl) pauses.push(['🍦', 'Une glace en fin de journée', gl]);
      }
      if (theme === 'pluie' && apm.length) { var cf = proche(apm[0], function (f) { return f.rubrique === 'manger' && f.type === 'Café'; }, 0.5); if (cf) pauses.push(['☕', 'Pause au chaud', cf]); }
      plan.jours.push({ matin: matin, apm: apm, dej: dej, diner: diner, verre: verre, km: lg, titre: titreJour(tous, d, i), pauses: pauses });
    });
    plan.theme = theme || '';
    return plan;
  }
  V.composer = composer;
  var LOCALE = { CZ: 'czech|tchèque', FR: 'française|french|régionale', IT: 'italienne|italian|pizza', ES: 'espagnole|spanish|tapas', PT: 'portugaise', JP: 'japonaise|japanese|ramen|sushi|udon|soba|izakaya', DE: 'german|allemande', AT: 'austrian|autrichienne', GB: 'british|fish_and_chips', GR: 'grecque', TR: 'turque|kebab', MA: 'moroccan|marocaine', TH: 'thaïe', VN: 'vietnamienne', CN: 'chinoise', IN: 'indienne', MX: 'mexicaine', PL: 'polish|polonaise', HU: 'hungarian|hongroise', BE: 'belgian|belge', US: 'américaine|burger', KR: 'coréenne', LB: 'libanaise', PE: 'peruvian|péruvienne', BR: 'brésilienne', AR: 'argentinian|steak' };
  function local(f, d) { var r = LOCALE[d.cc]; return !!(f.cuisine && (new RegExp('(' + (r ? r + '|' : '') + 'régionale|regional|local|traditional)', 'i')).test(f.cuisine)); }
  V.local = local;
  function restoPres(p, restos, pris, d) {
    var best = null, bs = -1e9;
    restos.forEach(function (r) {
      if (pris[r.nom] || !/^(Restaurant|Café|Pub|Restauration rapide)$/.test(r.type)) return;
      var x = km(p, r); if (x > 1) return;
      var s = -x * 10 + (local(r, d) ? 6 : 0) + (r.type === 'Restaurant' ? 2 : 0) + (r.horaires ? 1 : 0) + (r.avis_moy ? r.avis_moy : 0);
      if (s > bs) { bs = s; best = r; }
    });
    if (best) { pris[best.nom] = 1; best._dp = km(p, best); }
    return best;
  }
  function titreJour(e, d, i) {  // « Jour 1 · autour de Malá Strana » : quartier le plus proche du centre de la journée
    if (!e.length || !(d.quartiers || []).length) return '';
    var c = { lat: e.reduce(function (s, f) { return s + f.lat; }, 0) / e.length, lon: e.reduce(function (s, f) { return s + f.lon; }, 0) / e.length }, q = null, dq = 1e9;
    d.quartiers.forEach(function (x) { if (x.lat != null && latin(x.nom)) { var y = km(c, x); if (y < dq) { dq = y; q = x; } } });
    return q && dq < 1.5 ? 'autour de ' + q.nom : '';
  }

  /* 5. Petits défis et anecdotes : l'anecdote vient des données (Wikivoyage, histoire du lieu), le défi de la famille du lieu */
  var DEFIS = {
    eglise: 'Défi : trouvez une date gravée sur la façade ou à l’entrée.', pont: 'Défi : comptez les arches (ou les statues) du pont.',
    place: 'Défi : repérez le plus vieux bâtiment de la place.', vue: 'Défi : photographiez la ville et retrouvez sur la photo une étape du jour.',
    parc: 'Défi : trouvez l’arbre le plus grand du parc.', marche: 'Défi : goûtez un produit que vous ne connaissez pas.',
    musee: 'Défi : choisissez votre œuvre préférée et photographiez son cartel.', quartier: 'Défi : quinze minutes sans carte, au hasard des rues.',
    chateau: 'Défi : trouvez des armoiries (blason) sur les murs ou les grilles.', monument: 'Défi : cherchez l’inscription ou la plaque qui raconte le lieu.',
    rue: 'Défi : levez les yeux : enseignes anciennes, balcons, dates sur les façades.', plage: 'Défi : trouvez le plus beau coquillage (et laissez-le sur place).',
    nature: 'Défi : écoutez une minute en silence : combien de sons différents ?', sortie: 'Défi : notez votre moment préféré de la visite.', memorial: 'Un moment de recueillement.'
  };
  /* Horaires OpenStreetMap en français (« Mo-Su 09:00-17:00 » → « lun.-dim. 9 h-17 h ») ; le reste est laissé tel quel */
  var JOURS = { Mo: 'lun.', Tu: 'mar.', We: 'mer.', Th: 'jeu.', Fr: 'ven.', Sa: 'sam.', Su: 'dim.', PH: 'jours fériés' };
  var MOIS = { Jan: 'janv.', Feb: 'févr.', Mar: 'mars', Apr: 'avr.', May: 'mai', Jun: 'juin', Jul: 'juil.', Aug: 'août', Sep: 'sept.', Oct: 'oct.', Nov: 'nov.', Dec: 'déc.' };
  function heures(h) {
    h = String(h || '').trim();
    if (/^24\/7$/.test(h)) return 'tous les jours, 24 h sur 24';
    return h.replace(/\b(Mo|Tu|We|Th|Fr|Sa|Su|PH)\b/g, function (x) { return JOURS[x]; }).replace(/\b(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)\b/g, function (x) { return MOIS[x]; })
      .replace(/\b0?(\d{1,2}):(\d{2})\b/g, function (x, a, b) { return +a + ' h' + (b === '00' ? '' : ' ' + b); }).replace(/\boff\b|\bclosed\b/g, 'fermé')
      .replace(/24\/7/g, '24 h sur 24').replace(/\s*;\s*/g, ' ; ').replace(/,(?=\S)/g, ', ');
  }
  V.heures = heures;
  /* « Ouvert en ce moment » à l'heure de la ville (fuseau de la fiche) : seulement pour les horaires OpenStreetMap simples
     (« Mo-Fr 09:00-17:00; Sa 10:00-14:00 », « Nov-Mar … », « 24/7 », « off ») ; sinon rien plutôt qu'une erreur. */
  var JN = { Mo: 1, Tu: 2, We: 3, Th: 4, Fr: 5, Sa: 6, Su: 0 }, MN = { Jan: 0, Feb: 1, Mar: 2, Apr: 3, May: 4, Jun: 5, Jul: 6, Aug: 7, Sep: 8, Oct: 9, Nov: 10, Dec: 11 };
  function maintenant(fuseau) {
    try {
      var p = {}; new Intl.DateTimeFormat('en-GB', { timeZone: fuseau || undefined, weekday: 'short', month: 'short', hour: '2-digit', minute: '2-digit', hourCycle: 'h23' }).formatToParts(new Date()).forEach(function (x) { p[x.type] = x.value; });
      return { j: JN[p.weekday.slice(0, 2)], m: MN[p.month], mn: (+p.hour) * 60 + (+p.minute) };
    } catch (e) { return null; }
  }
  function dansPlage(v, a, b, n) { return a <= b ? v >= a && v <= b : v >= a || v <= b; }  // plages qui passent par dimanche ou décembre
  function ouvert(h, fuseau) {
    h = String(h || '').trim(); if (!h) return null;
    if (h === '24/7') return true;
    var t = maintenant(fuseau); if (!t || t.j == null) return null;
    var res = null, sur = true;
    h.split(/\s*;\s*/).forEach(function (r) {
      if (!r || !sur) return;
      var m = r.match(/^(?:((?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)(?:-(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec))?)\s+)?((?:(?:Mo|Tu|We|Th|Fr|Sa|Su)(?:-(?:Mo|Tu|We|Th|Fr|Sa|Su))?)(?:,(?:Mo|Tu|We|Th|Fr|Sa|Su)(?:-(?:Mo|Tu|We|Th|Fr|Sa|Su))?)*)?\s*(off|closed|(?:\d{1,2}:\d{2}-\d{1,2}:\d{2})(?:,\s*\d{1,2}:\d{2}-\d{1,2}:\d{2})*)$/);
      if (!m) { sur = false; return; }
      if (m[1]) { var mm = m[1].split('-'); if (!dansPlage(t.m, MN[mm[0]], MN[mm[1] || mm[0]])) return; }
      if (m[2] && !m[2].split(',').some(function (g) { var x = g.split('-'); return dansPlage(t.j, JN[x[0]], JN[x[1] || x[0]]); })) return;
      if (/^(off|closed)$/.test(m[3])) { res = false; return; }
      res = m[3].split(/,\s*/).some(function (pl) { var x = pl.match(/(\d+):(\d+)-(\d+):(\d+)/), a = +x[1] * 60 + +x[2], b = +x[3] * 60 + +x[4]; return b <= a ? t.mn >= a || t.mn < b : t.mn >= a && t.mn < b; });
    });
    if (!sur) return null;
    return res === null ? false : res;  // aucune règle pour aujourd'hui : fermé
  }
  V.ouvert = ouvert;
  function anecdote(f) {
    var t = (f.histoire && f.histoire.t) || f.wikivoyage || '';
    t = String(t).replace(/\s+/g, ' ').trim();
    var nt = norm(t), nn = norm(f.nom);
    if (t.length < 40 || nt.indexOf(nn) === 0 && nt.length < nn.length + 25 || nn.indexOf(nt) > -1) return '';  // simple nom du lieu (titre Wikivoyage) : pas une anecdote
    if (t.length > 220) t = t.slice(0, 210).replace(/\s\S*$/, '') + '…';
    return t;
  }

  /* 6. Rendu */
  var DUREES = [[0.5, '½ journée'], [1, '1 jour'], [2, '2 jours'], [3, '3 jours']];
  var idSeq = 0;
  function cleFait(d) { return 'dme-fait-' + d.slug; }
  function ligneEtape(f, n, d, fait) {
    var k = famille(f), fa = FAM[k] || FAM.monument, a = anecdote(f), id = f.id || ('n:' + norm(f.nom));
    return '<li class="dv-e' + (fait[id] ? ' dv-ok' : '') + '"><label><input type="checkbox" data-dv-fait="' + E(id) + '"' + (fait[id] ? ' checked' : '') + '> <span class="dv-n">' + n + '</span> <b>' + E(f.nom) + '</b></label>'
      + '<span class="dv-t">' + fa[1] + ' ' + E(f._q ? fa[0] : (f.type && f.type !== 'Site à voir' && f.type !== 'Quartier' ? f.type : fa[0])) + ((f.patrimoine_mondial || f.wikidata) ? ' · ★' : '') + (f.payant === 'non' ? ' · gratuit' : f.payant === 'oui' ? ' · payant' : '') + '</span>'
      + (f._aussi ? '<span class="dv-t">📍 Sur place aussi : ' + E(f._aussi.join(', ')) + '</span>' : '')
      + (f.horaires ? '<span class="dv-h">🕒 ' + E(heures(f.horaires)) + etatOuvert(f, d) + '</span>' : '')
      + (a ?'<span class="dv-a">« ' + E(a) + ' »</span>' : '') + '<span class="dv-d">' + (DEFIS[k] || '') + '</span></li>';
  }
  function etatOuvert(f, d) { var o = ouvert(f.horaires, d.fuseau); return o === true ? ' <b class="dv-ouv">· ouvert en ce moment</b>' : o === false ? ' <b class="dv-ferme">· fermé en ce moment</b>' : ''; }
  /* Entre deux étapes éloignées (plus de 2 km) : la station de métro, de tram ou la gare la plus proche de chaque étape
     (lieux « Se déplacer » de la fiche, OpenStreetMap), pour prendre les transports au lieu de marcher une heure. */
  var stations = [];
  function station(p) { var b = null, db = 0.8; stations.forEach(function (s) { var x = km(p, s); if (x < db) { db = x; b = s; } }); return b ? [b, db] : null; }
  function marche(a, b) {
    var x = km(a, b), sa = x > 2 ? station(a) : null, sb = sa ? station(b) : null;
    if (sa && sb && sa[0] !== sb[0]) return '<li class="dv-m">🚇 ' + dist(x) + ' : prenez les transports, de <b>' + E(sa[0].nom) + '</b> (' + E(sa[0].type.toLowerCase()) + ', ' + dist(sa[1]) + ') à <b>' + E(sb[0].nom) + '</b> (' + dist(sb[1]) + ' de l’étape) · ou ' + duree(minutes(x)) + ' à pied</li>';
    return '<li class="dv-m">🚶 ' + duree(minutes(x)) + ' à pied (' + dist(x) + ')' + (x > 2.5 ? ' · ou transports en commun' : '') + '</li>';
  }
  function resto(r, quand, d) {
    if (!r) return '';
    return '<li class="dv-r">🍽 <b>' + quand + '</b> : ' + E(r.nom) + ' <span class="dv-t">' + E((r.type || '').toLowerCase()) + (r.cuisine && !/^(local|locale)$/i.test(r.cuisine) ? ', cuisine ' + E(r.cuisine) : '') + (local(r, d) || /^(local|locale)$/i.test(r.cuisine || '') ? ' · cuisine locale' : '') + ' · ' + dist(r._dp || 0) + '</span></li>';
  }
  function lienCartes(pts) {
    if (!pts.length) return '#';
    var o = pts[0], z = pts[pts.length - 1], w = pts.slice(1, -1).slice(0, 8);
    return 'https://www.google.com/maps/dir/?api=1&travelmode=walking&origin=' + o.lat + ',' + o.lon + '&destination=' + z.lat + ',' + z.lon + (w.length ? '&waypoints=' + encodeURIComponent(w.map(function (p) { return p.lat + ',' + p.lon; }).join('|')) : '');
  }
  function rendrePlan(d, L, k, depart, theme) {
    stations = (L || []).filter(function (f) { return f.rubrique === 'bouger' && f.lat != null && /^(Station de métro|Station de tram|Gare ferroviaire)$/.test(f.type); });
    var plan = composer(d, L, k, depart, theme), id = 'dv' + (++idSeq), fait = lireStock(cleFait(d));
    if (theme && (!plan || !plan.jours.length || plan.jours[0].matin.length < 2)) {  // thème sans assez de lieux : itinéraire classique, avec un mot
      var r0 = rendrePlan(d, L, k, depart, '');
      r0.html = '<p class="dv-astuce">' + (theme === 'pluie' ? 'Pas assez de lieux couverts recensés (musées, églises, marchés) pour une journée de pluie : voici l’itinéraire habituel.' : theme === 'soir' ? 'Pas assez de points de vue, places ou ponts recensés pour une soirée : voici l’itinéraire habituel.' : 'Pas assez de sorties pour enfants recensées (zoo, parcs, aires de jeux) : voici l’itinéraire habituel.') + '</p>' + r0.html;
      return r0;
    }
    if (!plan || !plan.jours.length || plan.jours[0].matin.length < 2) return { id: id, html: petiteVille(d, L) };
    var h = '', tout = [], p0 = theme;
    k = plan.k;
    plan.jours.forEach(function (j, i) {
      var e = j.matin.concat(j.apm), n = 0, pts = e.slice();
      tout = tout.concat(e);
      h += '<div class="dv-jour"><h4>' + (k < 1 && p0 === 'soir' ? 'Une soirée' : k < 1 ? 'Une demi-journée' : 'Jour ' + (i + 1)) + (j.titre ? ' · ' + E(j.titre) : '') + '</h4>'
        + '<p class="dv-meta">' + e.length + ' étapes · ' + dist(j.km) + ' à pied, ≈ ' + duree(minutes(j.km)) + ' de marche' + (j.km > 6 ? ' (prenez un ticket de transport à la journée)' : '') + '</p><ol class="dv-l">';
      h += '<li class="dv-mo">' + (k < 1 && p0 === 'soir' ? '🌆 À la tombée du jour' : k < 1 ? '☀️ Le parcours' : '☀️ Matin') + '</li>';
      if (depart) h += '<li class="dv-r">🏨 <b>Départ</b> : ' + E(depart.nom === 'votre position' ? 'votre position' : depart.nom === 'le point choisi' ? 'votre hébergement (point choisi sur la carte)' : depart.nom) + '</li>' + marche(depart, j.matin[0]);
      j.matin.forEach(function (f, x) { if (x) h += marche(j.matin[x - 1], f); h += ligneEtape(f, ++n, d, fait); });
      if (k >= 1) {
        h += '<li class="dv-mo">🥗 Midi</li>' + (j.dej ? resto(j.dej, 'Déjeuner', d) : '<li class="dv-r">🍽 Pique-nique ou en-cas près de « ' + E(j.matin[j.matin.length - 1].nom) + ' » (pas de restaurant recensé à moins d’1 km).</li>');
        if (j.apm.length) {
          h += '<li class="dv-mo">🌤 Après-midi</li>' + marche(j.matin[j.matin.length - 1], j.apm[0]);
          j.apm.forEach(function (f, x) { if (x) h += marche(j.apm[x - 1], f); h += ligneEtape(f, ++n, d, fait); });
        }
        h += '<li class="dv-mo">🌙 Soir</li>' + (j.diner ? resto(j.diner, 'Dîner', d) : '') + (j.verre ? '<li class="dv-r">🍷 <b>Un verre</b> : ' + E(j.verre.nom) + ' <span class="dv-t">' + E(j.verre.type.toLowerCase()) + '</span></li>' : '')
          + (!j.diner && !j.verre ? '<li class="dv-r">Retour vers le centre ; demandez « où manger » pour une adresse proche.</li>' : '');
      }
      if (k < 1 && p0 === 'soir') {
        h += '<li class="dv-mo">🍽 Puis</li>' + (j.diner ? resto(j.diner, 'Dîner', d) : '<li class="dv-r">Demandez « où manger » pour une adresse proche.</li>') + (j.verre ? '<li class="dv-r">🍷 <b>Un verre</b> : ' + E(j.verre.nom) + ' <span class="dv-t">' + E(j.verre.type.toLowerCase()) + '</span></li>' : '');
      }
      if (k >= 1) {
        if ((j.pauses || []).length) h += '<li class="dv-mo">✨ Pauses</li>' + j.pauses.map(function (p) { return '<li class="dv-r">' + p[0] + ' <b>' + p[1] + '</b> : ' + E(p[2].nom) + ' <span class="dv-t">' + dist(p[2]._dp || 0) + '</span></li>'; }).join('');
        if (j.dej) pts.splice(j.matin.length, 0, j.dej);
      }
      h += '</ol><p class="dv-act"><button type="button" class="dv-b" data-dv="carte" data-j="' + i + '">🗺 Voir sur la carte</button> <a class="dv-b" href="' + E(lienCartes(e)) + '" target="_blank" rel="noopener">📱 Ouvrir dans mon application de cartes</a></p><div class="dv-carte" data-j="' + i + '" hidden></div></div>';
    });
    var faits = tout.filter(function (f) { return fait[f.id || ('n:' + norm(f.nom))]; }).length;
    var tete = '<p class="dv-prog" data-total="' + tout.length + '">' + (faits ? '✅ ' + faits + ' / ' + tout.length + ' étapes faites' : 'Cochez les étapes au fil de la visite : elles restent sur votre appareil.') + '</p>';
    V.plans[id] = { d: d, L: L, plan: plan, k: k, depart: depart, theme: theme || '' };
    if (theme) tete = '<p class="dv-astuce">' + (theme === 'pluie' ? '☔ Version « s’il pleut » : lieux couverts (musées, églises, palais, marchés), trajets courts et une pause au café.' : theme === 'soir' ? '🌙 Version « le soir » : points de vue, ponts, places et rues à voir à la tombée du jour (les musées sont fermés), puis dîner et un verre à deux pas.' : '🧒 Version « avec des enfants » : 4 étapes par jour, zoo, parcs, points de vue, une aire de jeux et une glace quand il y en a à côté.') + '</p>' + tete;
    return { id: id, html: tete + h + '<p class="dv-act"><button type="button" class="dv-b" data-dv="partager">🔗 Partager l’itinéraire</button></p>'
      + '<p class="note">Itinéraire calculé à partir des lieux de la fiche : les plus connus d’abord (patrimoine mondial, Wikidata, Wikivoyage), ' + (theme === 'pluie' ? 'des lieux couverts (musées, églises, palais, marchés)' : theme === 'enfants' ? 'des sorties qui plaisent aux enfants (zoo, parcs, points de vue, châteaux)' : theme === 'soir' ? 'des lieux à voir le soir (points de vue, ponts, places, rues)' : 'un mélange de monuments, places, églises, parcs, points de vue et musées (au plus un musée par demi-journée)') + ', regroupés pour marcher le moins possible. Distances à vol d’oiseau corrigées des détours ; ★ = incontournable. Vérifiez les horaires avant de partir. Données © contributeurs OpenStreetMap (ODbL), Wikidata (CC0).</p>' };
  }
  function petiteVille(d, L) {  // peu de lieux : balade courte + alentours + villes proches, jamais de réponse vide
    var cand = candidats(d, L), h = '';
    if (cand.length) {
      h += '<p>' + E(d.nom) + ' est une petite ville : une balade de quelques heures suffit pour en faire le tour.</p><ol class="dv-l">';
      var o = ordonner(cand.slice(0, 5));
      o.forEach(function (f, i) { if (i) h += marche(o[i - 1], f); h += ligneEtape(f, i + 1, d, lireStock(cleFait(d))); });
      h += '</ol>';
    } else h += '<p>Le guide ne recense pas encore de monument ni de musée dans ' + E(d.nom) + ' même. Flânez dans le centre, puis partez à la découverte des alentours :</p>';
    // 15/12/2026 (robot Questions-réponses) : « une demi-journée ou une journée » : pas au-delà de 80 km (An Nuhūd proposait 163 km)
    var al = (d.alentours || []).filter(function (x) { return x.type !== 'Sentier de randonnée' && !(x.km > 80); }).slice(0, 6);
    if (al.length) h += '<p><b>Aux alentours</b> (une demi-journée ou une journée) :</p><ul>' + al.map(function (x) { return '<li><b>' + E(x.nom) + '</b>, ' + E((x.type || '').toLowerCase()) + ', ' + virg(x.km) + ' km ' + E(x.direction || '') + (x.patrimoine_mondial ? ' · patrimoine mondial' : '') + '</li>'; }).join('') + '</ul>';
    var pr = (d.proches || []).slice(0, 5);
    if (pr.length) h += '<p><b>Villes proches</b> : ' + pr.map(function (p) { return '<a href="' + root + 'villes/' + E(p.slug) + '/">' + E(p.nom) + '</a> (' + p.km + ' km)'; }).join(', ') + '.</p>';
    if (!cand.length && !al.length && !pr.length) h += '<p>Demandez « où manger » ou « autour de moi » : je liste ce qui se trouve à pied.</p>';
    return h;
  }

  /* API pour la boîte à questions et les fiches */
  V.itineraire = function (d, L, k, depart, theme) {
    V.ctx[d.slug] = V.ctx[d.slug] || {}; V.ctx[d.slug].d = d; V.ctx[d.slug].L = L;
    theme = THEMES[theme] ? theme : '';
    var r = rendrePlan(d, L, k, depart, theme);
    return '<div class="dmev" id="' + r.id + '" data-slug="' + E(d.slug) + '" data-k="' + k + '" data-theme="' + theme + '"' + (depart ? ' data-depart="' + E(JSON.stringify(depart)) + '"' : '') + '>' + onglets(k, theme) + '<div class="dv-corps">' + r.html + '</div></div>';
  };
  function onglets(k, theme) {
    return '<div class="dv-tabs" role="group" aria-label="Durée de la visite">' + DUREES.map(function (x) { return '<button type="button" data-dv="duree" data-k="' + x[0] + '"' + (x[0] === k ? ' aria-pressed="true"' : '') + '>' + x[1] + '</button>'; }).join('') + '</div>'
      + '<div class="dv-tabs dv-themes" role="group" aria-label="Version de l’itinéraire">' + [['', '🗺 Classique']].concat(Object.keys(THEMES).map(function (t) { return [t, THEMES[t].nom]; })).map(function (x) { return '<button type="button" data-dv="theme" data-t="' + x[0] + '"' + (x[0] === (theme || '') ? ' aria-pressed="true"' : '') + '>' + x[1] + '</button>'; }).join('') + '</div>';
  }
  V.incontournables = function (d, L, n, kDefaut) {
    var cand = candidats(d, L), top = melanger(cand, n || 10), fait = lireStock(cleFait(d));
    V.ctx[d.slug].d = d; V.ctx[d.slug].L = L;
    var r = kDefaut ? rendrePlan(d, L, kDefaut) : null;
    if (top.length < 3) return '<div class="dmev" data-slug="' + E(d.slug) + '">' + petiteVille(d, L) + '</div>';
    var fams = {}; top.forEach(function (f) { fams[FAM[famille(f)][0]] = 1; });
    return '<div class="dmev"' + (r ? ' id="' + r.id + '"' : '') + ' data-slug="' + E(d.slug) + '"><p>Les incontournables ' + E(aV(d.nom).replace(/^à /, 'de ').replace(/^au /, 'du ').replace(/^aux /, 'des ').replace(/^à la /, 'de la ')) + ', les plus connus d’abord, avec un mélange de ' + Object.keys(fams).slice(0, 5).map(function (x) { return x.toLowerCase(); }).join(', ') + ' :</p><ol class="dv-l">'
      + top.map(function (f, i) { return ligneEtape(f, i + 1, d, fait).replace('</label>', '</label><span class="dv-t">' + (f._dc != null ? ' · ' + dist(f._dc) + ' du centre' : '') + '</span>'); }).join('') + '</ol>'
      + '<p><b>Organiser la visite</b> : choisissez une durée, je regroupe les étapes pour marcher le moins possible.</p>' + onglets(kDefaut || 0) + '<div class="dv-corps">' + (r ? r.html : '') + '</div>'
      + '<p class="note">Classement : patrimoine mondial, fiche Wikidata, citation Wikivoyage, nom traduit en français, proximité du centre ; au plus deux lieux de chaque type. Données © contributeurs OpenStreetMap (ODbL), Wikidata (CC0).</p></div>';
  };

  /* 7. Manger : spécialités (Wikidata, CC0, robot Spécialités), cuisine locale, marchés, cafés */
  var specCache = null;
  V.specialites = function () {
    if (!specCache) specCache = lireJson(root + 'specialites.json.gz').catch(function () { return {}; });
    return specCache;
  };
  V.manger = function (d, L, spec, seulementSpec) {
    var s = spec && d.cc && spec[d.cc], h = '';
    // 15/12/2026 : spécialités de la ville ou de la région d'abord (Wikidata, lieu d'origine toujours écrit)
    if ((d.specialites_locales || []).length) h += '<p><b>Spécialités de la ville et de la région</b> :</p><ul>' + d.specialites_locales.map(function (p) { return '<li><b>' + E(p.nom) + '</b>' + (p.desc ? ' : ' + E(p.desc) : '') + ' <span class="note">(' + (p.ici ? 'spécialité de ' : 'origine : ') + E(p.lieu) + ')</span></li>'; }).join('') + '</ul>';
    if (s && (s.plats || []).length) {
      h += '<p><b>Spécialités à goûter</b> (' + E(d.pays || d.cc) + ') :</p><ul>' + s.plats.slice(0, 10).map(function (p) { return '<li><b>' + E(p.nom) + '</b>' + (p.desc ? ' : ' + E(p.desc) : '') + '</li>'; }).join('') + '</ul>';
      if ((s.boissons || []).length) h += '<p><b>À boire</b> : ' + s.boissons.slice(0, 6).map(function (p) { return E(p.nom); }).join(', ') + '.</p>';
    } else if (d.gastronomie) h += '<p>' + E(d.gastronomie) + '</p>';
    else h += '<p>Les spécialités de ' + E(d.pays || 'ce pays') + ' ne sont pas encore relevées par le guide (robot Spécialités, Wikidata) : cherchez les plats marqués « cuisine locale » ci-dessous.</p>';
    if (seulementSpec && h.indexOf('<ul>') > -1) h += '';
    var M = (L || []).filter(function (f) { return f.rubrique === 'manger' && f.lat != null; });
    M.forEach(function (f) { f._dc = d.lat != null ? km(d, f) : (f.distance_km || 0); });
    var loc = M.filter(function (f) { return local(f, d) && f.type !== 'Restauration rapide'; }).sort(function (a, b) { return a._dc - b._dc; });
    var restos = M.filter(function (f) { return f.type === 'Restaurant' && !local(f, d); }).sort(function (a, b) { return (b.avis_moy || 0) - (a.avis_moy || 0) || a._dc - b._dc; });
    var cafes = M.filter(function (f) { return /^(Café|Glacier)$/.test(f.type); }).sort(function (a, b) { return a._dc - b._dc; });
    var bars = M.filter(function (f) { return /^(Bar|Pub)$/.test(f.type); }).sort(function (a, b) { return a._dc - b._dc; });
    var vite = M.filter(function (f) { return f.type === 'Restauration rapide'; }).sort(function (a, b) { return a._dc - b._dc; });
    var marches = (d.marches || []).slice(0, 5);
    function bloc(t, l, n) { return l.length ? '<p><b>' + t + '</b></p><ul>' + l.slice(0, n).map(function (f) { return '<li><b>' + E(f.nom) + '</b>' + (f.cuisine ? ', ' + E(f.cuisine) : '') + (f.adresse ? ' · ' + E(f.adresse) : '') + ' · ' + dist(f._dc != null ? f._dc : (f.distance_km || 0)) + ' du centre' + (f.terrasse === 'oui' ? ' · terrasse' : '') + (f.horaires ? ' · 🕒 ' + E(heures(f.horaires)) + etatOuvert(f, d) : '') + '</li>'; }).join('') + '</ul>' : ''; }
    h += bloc('Cuisine locale', loc, 8) + bloc('Restaurants près du centre', restos.sort(function (a, b) { return a._dc - b._dc; }), 6) + bloc('Marchés (produits frais, en-cas)', marches, 5)
      + bloc('Cafés et glaciers', cafes, 5) + bloc('Bars et pubs', bars, 4) + bloc('Sur le pouce', vite, 3);
    if (!M.length && !marches.length) h += '<p>Aucun restaurant n’est encore recensé dans ' + E(d.nom) + ' par OpenStreetMap. ' + ((d.proches || []).length ? 'Le plus proche choix est sans doute à ' + E(d.proches[0].nom) + ' (' + d.proches[0].km + ' km).' : '') + '</p>';
    h += '<p>Pour une adresse à deux pas : <button type="button" class="dv-b" data-dv="autour-ouvrir" data-quoi="manger">📍 Restaurants autour de moi</button></p>';
    return '<div class="dmev" data-slug="' + E(d.slug) + '">' + h + '<p class="note">Spécialités : Wikidata (CC0), plats et boissons originaires du pays, les plus connus d’abord. Adresses : © contributeurs OpenStreetMap (ODbL) ; « cuisine locale » d’après le champ cuisine d’OpenStreetMap. Horaires à vérifier.</p></div>';
  };

  /* 8. Autour de moi / de mon hébergement : position du navigateur, point choisi sur la carte, ou nom de l'hôtel (cherché
     dans les lieux de la fiche, rien n'est envoyé ailleurs) ; rayon 500 m à 5 km ; lieux triés par distance. */
  V.autour = function (d, L, opts) {
    opts = opts || {};
    V.ctx[d.slug] = V.ctx[d.slug] || {}; V.ctx[d.slug].d = d; V.ctx[d.slug].L = L;
    var r = opts.km || 1, id = 'dva' + (++idSeq);
    var h = '<div class="dmev dv-autour" id="' + id + '" data-slug="' + E(d.slug) + '" data-quoi="' + E(opts.quoi || '') + '">'
      + '<p class="dv-act"><button type="button" class="dv-b dv-p" data-dv="geo">📍 Ma position</button> <button type="button" class="dv-b" data-dv="choisir">🗺 Choisir sur la carte</button> <button type="button" class="dv-b" data-dv="centre">Centre-ville</button></p>'
      + '<p class="dv-act"><label>Mon hébergement : <input type="text" class="dv-hotel" placeholder="Nom de l’hôtel ou du logement" autocomplete="off"></label> <button type="button" class="dv-b" data-dv="hotel">Chercher</button></p>'
      + '<p class="dv-act"><label><input type="checkbox" class="dv-ouvert"> Ouvert en ce moment seulement</label></p>'
      + '<p class="dv-act"><label>Rayon : <select class="dv-rayon">' + [[0.5, '500 m'], [1, '1 km'], [2, '2 km'], [5, '5 km']].map(function (x) { return '<option value="' + x[0] + '"' + (x[0] === r ? ' selected' : '') + '>' + x[1] + '</option>'; }).join('') + '</select></label></p>'
      + '<div class="dv-carte" hidden></div><div class="dv-res" aria-live="polite"></div>'
      + '<p class="note">Votre position et le nom de votre hébergement restent dans votre navigateur : rien n’est envoyé à un service tiers (seules les tuiles de la carte sont téléchargées depuis OpenStreetMap).</p></div>';
    setTimeout(function () {
      var el = document.getElementById(id); if (!el) return;
      if (opts.point) { el._pt = opts.point; afficherAutour(el); }
      else if (opts.geo) actions.geo(el);
      else { el._pt = { lat: d.lat, lon: d.lon, nom: 'le centre' }; afficherAutour(el); }
    }, 0);
    return h;
  };
  var RUB_AUTOUR = [['voir', 'À voir', function (f) { return f.rubrique === 'voir' || (f.rubrique === 'faire' && /^(Plage|Parc d’attractions|Escalade)$/.test(f.type)); }],
    ['manger', 'Restaurants', function (f) { return f.rubrique === 'manger' && /^(Restaurant|Restauration rapide)$/.test(f.type); }],
    ['cafes', 'Cafés, bars, glaces', function (f) { return f.rubrique === 'manger' && /^(Café|Bar|Pub|Glacier)$/.test(f.type); }],
    ['acheter', 'Marchés et commerces de bouche', function (f) { return f.rubrique === 'acheter' && /^(Marché|Boulangerie|Pâtisserie|Épicerie fine|Caviste|Chocolatier)$/.test(f.type); }],
    ['pratique', 'Pratique', function (f) { return f.rubrique === 'sante' && f.type === 'Pharmacie' || f.rubrique === 'bouger' || f.type === 'Toilettes publiques'; }]];
  function afficherAutour(el) {
    var c = V.ctx[el.getAttribute('data-slug')], pt = el._pt, r = +(el.querySelector('.dv-rayon') || {}).value || 1;
    if (!c || !pt) return;
    var d = c.d, L = c.L || [], quoi = el.getAttribute('data-quoi'), res = el.querySelector('.dv-res'), h = '', tous = [];
    if (km(pt, d) > 40) h += '<p>Ce point est à ' + dist(km(pt, d)) + ' ' + (/^[AEIOUYÉH]/i.test(d.nom) ? 'd’' : 'de ') + E(d.nom) + ' : le guide ne connaît que les lieux de la ville et de ses environs.</p>';
    var rubs = quoi ? RUB_AUTOUR.filter(function (x) { return x[0] === quoi || (quoi === 'manger' && x[0] === 'cafes'); }).concat(RUB_AUTOUR.filter(function (x) { return x[0] !== quoi && !(quoi === 'manger' && x[0] === 'cafes'); })) : RUB_AUTOUR;
    rubs.forEach(function (x) {
      var seulOuv = (el.querySelector('.dv-ouvert') || {}).checked;
      var l = L.filter(function (f) { return f.lat != null && x[2](f) && (!seulOuv || ouvert(f.horaires, d.fuseau) === true); }).map(function (f) { return [f, km(pt, f)]; }).filter(function (y) { return y[1] <= r; });
      if (x[0] === 'voir') { var dd = c.d; l.forEach(function (y) { note(y[0], dd); }); l = l.filter(function (y) { return y[0]._note >= 22 || y[0].type === 'Belvédère' || famille(y[0]) === 'parc'; }); }  // plaques, pavés de mémoire et galeries marchandes écartés
      l.sort(function (a, b) { return a[1] - b[1]; });
      if (!l.length) return;
      var n = x[0] === 'pratique' ? 4 : 8;
      tous = tous.concat(l.slice(0, n).map(function (y) { return y[0]; }));
      h += '<details' + (x[0] === (quoi || 'voir') || (!quoi && x[0] === 'manger') ? ' open' : '') + '><summary><b>' + x[1] + '</b> (' + l.length + ')</summary><ul class="dv-ar">' + l.slice(0, n).map(function (y) {
        var f = y[0]; return '<li><b>' + E(f.nom) + '</b> <span class="dv-t">' + E((f.type || '').toLowerCase()) + (f.cuisine ? ', ' + E(f.cuisine) : '') + '</span> · <b>' + dist(y[1]) + '</b>, ' + duree(minutes(y[1])) + ' à pied' + etatOuvert(f, d)
          + ' <a href="https://www.google.com/maps/dir/?api=1&travelmode=walking&origin=' + pt.lat + ',' + pt.lon + '&destination=' + f.lat + ',' + f.lon + '" target="_blank" rel="noopener" aria-label="Itinéraire à pied vers ' + E(f.nom) + '">↗</a></li>';
      }).join('') + '</ul></details>';
    });
    res.innerHTML = '<p>Autour ' + (pt.nom === 'votre position' ? 'de <b>votre position</b>' : pt.nom === 'le centre' ? 'du <b>centre</b>' : pt.nom === 'le point choisi' ? 'du <b>point choisi sur la carte</b>' : 'de <b>' + E(pt.nom) + '</b>') + ', dans un rayon de <b>' + dist(r) + '</b> (à pied, ≈ ' + duree(minutes(r)) + ') :</p>'
      + (h || ((el.querySelector('.dv-ouvert') || {}).checked ? '<p>Rien d’ouvert en ce moment dans ce rayon d’après les horaires connus (beaucoup de lieux n’ont pas d’horaires dans OpenStreetMap) : décochez « Ouvert en ce moment seulement » ou élargissez le rayon.</p>' : '<p>Rien de recensé dans ce rayon : élargissez-le (2 km ou 5 km).</p>')) + '<p class="dv-act"><button type="button" class="dv-b" data-dv="carte-autour">🗺 Voir sur la carte</button> <button type="button" class="dv-b" data-dv="itin-depuis">🚶 Itinéraire d’une journée depuis ce point</button></p><div class="dv-itin"></div>';
    el._tous = tous;
    var cz = el.querySelector('.dv-carte'); if (cz && !cz.hidden) carteAutour(el);
  }
  V.afficherAutour = afficherAutour;

  /* 9. Carte (Leaflet, tuiles OpenStreetMap), chargée seulement au premier clic */
  var leaflet = null;
  function chargerLeaflet() {
    if (window.L && window.L.map) return Promise.resolve(window.L);
    if (leaflet) return leaflet;
    leaflet = new Promise(function (ok, ko) {
      var l = document.createElement('link'); l.rel = 'stylesheet'; l.href = LEAFLET + 'leaflet.css'; document.head.appendChild(l);
      var s = document.createElement('script'); s.src = LEAFLET + 'leaflet.js'; s.onload = function () { ok(window.L); }; s.onerror = function () { leaflet = null; ko(new Error('carte')); }; document.head.appendChild(s);
    });
    return leaflet;
  }
  function icone(Lf, txt, coul) { return Lf.divIcon({ className: 'dv-pin', html: '<span style="background:' + coul + '">' + E(txt) + '</span>', iconSize: [28, 28], iconAnchor: [14, 14] }); }
  function nouvelleCarte(zone, Lf) {
    if (zone._carte) return zone._carte;
    zone.hidden = false; zone.style.height = '320px';
    var m = Lf.map(zone, { scrollWheelZoom: false });
    Lf.tileLayer(TUILES, { maxZoom: 19, attribution: CREDIT }).addTo(m);
    zone._carte = m; zone._couche = Lf.layerGroup().addTo(m);
    return m;
  }
  function cartePlan(div, j) {
    var p = V.plans[div.id], zone = div.querySelector('.dv-carte[data-j="' + j + '"]');
    if (!p || !zone) return;
    if (!zone.hidden && zone._carte) { zone.hidden = true; return; }
    zone.hidden = false; zone.innerHTML = zone._carte ? zone.innerHTML : '<p class="note">Chargement de la carte…</p>';
    chargerLeaflet().then(function (Lf) {
      if (!zone._carte) zone.innerHTML = '';
      var m = nouvelleCarte(zone, Lf), jj = p.plan.jours[j], e = jj.matin.concat(jj.apm), pts = [];
      zone._couche.clearLayers();
      e.forEach(function (f, i) { pts.push([f.lat, f.lon]); Lf.marker([f.lat, f.lon], { icon: icone(Lf, i + 1, '#2F7D6D'), title: f.nom }).bindPopup('<b>' + (i + 1) + '. ' + E(f.nom) + '</b><br>' + E(FAM[famille(f)][0])).addTo(zone._couche); });
      [[jj.dej, 'Déjeuner'], [jj.diner, 'Dîner']].forEach(function (x) { if (x[0]) Lf.marker([x[0].lat, x[0].lon], { icon: icone(Lf, '🍽', '#B5485D'), title: x[0].nom }).bindPopup(x[1] + ' : <b>' + E(x[0].nom) + '</b>').addTo(zone._couche); });
      Lf.polyline(pts, { color: '#2F7D6D', weight: 4, opacity: .75, dashArray: '6 6' }).addTo(zone._couche);
      m.invalidateSize(); m.fitBounds(pts, { padding: [24, 24], maxZoom: 16 });
    }).catch(function () { zone.innerHTML = '<p class="note">La carte n’a pas pu être chargée (connexion ?). Utilisez « Ouvrir dans mon application de cartes ».</p>'; });
  }
  function carteAutour(el, choisir) {
    var zone = el.querySelector('.dv-carte'), c = V.ctx[el.getAttribute('data-slug')];
    zone.hidden = false; if (!zone._carte) zone.innerHTML = '<p class="note">Chargement de la carte…</p>';
    chargerLeaflet().then(function (Lf) {
      if (!zone._carte) zone.innerHTML = '';
      var m = nouvelleCarte(zone, Lf), pt = el._pt || { lat: c.d.lat, lon: c.d.lon }, r = +(el.querySelector('.dv-rayon') || {}).value || 1;
      zone._couche.clearLayers();
      Lf.circle([pt.lat, pt.lon], { radius: r * 1000, color: '#2E6DB4', weight: 1, fillOpacity: .06 }).addTo(zone._couche);
      Lf.marker([pt.lat, pt.lon], { icon: icone(Lf, '★', '#2E6DB4') }).bindPopup(choisir ? 'Touchez la carte pour placer votre hébergement' : 'Point de départ').addTo(zone._couche);
      (el._tous || []).forEach(function (f) { var mg = f.rubrique === 'manger'; Lf.marker([f.lat, f.lon], { icon: icone(Lf, mg ? '🍽' : '•', mg ? '#B5485D' : '#2F7D6D'), title: f.nom }).bindPopup('<b>' + E(f.nom) + '</b><br>' + E(f.type || '') + ' · ' + dist(km(pt, f))).addTo(zone._couche); });
      m.invalidateSize(); m.setView([pt.lat, pt.lon], r <= 0.5 ? 16 : r <= 1 ? 15 : r <= 2 ? 14 : 12);
      if (!zone._clic) { zone._clic = 1; m.on('click', function (ev) { if (!el._choix) return; el._choix = 0; el._pt = { lat: ev.latlng.lat, lon: ev.latlng.lng, nom: 'le point choisi' }; afficherAutour(el); }); }
      if (choisir) { el._choix = 1; el.querySelector('.dv-res').insertAdjacentHTML('afterbegin', '<p class="dv-astuce"><b>Touchez la carte</b> à l’endroit de votre hôtel ou de votre logement.</p>'); }
    }).catch(function () { zone.innerHTML = '<p class="note">La carte n’a pas pu être chargée (connexion ?). Utilisez « Ma position » ou le nom de votre hébergement.</p>'; });
  }

  /* 10. Actions (délégation : fonctionne aussi quand la réponse est recopiée ailleurs dans la page) */
  var actions = {
    duree: function (el, b) {
      var c = V.ctx[el.getAttribute('data-slug')] || {}, k = +b.getAttribute('data-k'), th = el.getAttribute('data-theme') || '';
      if (!c.d) return;
      var dep = null; try { dep = JSON.parse(el.getAttribute('data-depart') || 'null'); } catch (e) {}
      var r = rendrePlan(c.d, c.L, k, dep, th);
      if (el.id && V.plans[el.id]) delete V.plans[el.id];
      el.id = r.id; V.plans[r.id] = V.plans[r.id] || null; el.setAttribute('data-k', k);
      el.querySelector('.dv-corps').innerHTML = r.html;
      el.querySelectorAll('.dv-tabs:not(.dv-themes) button').forEach(function (x) { x.setAttribute('aria-pressed', x === b ? 'true' : 'false'); });
    },
    theme: function (el, b) {  // ☔ s'il pleut, 🧒 avec des enfants : même durée, autre choix de lieux
      el.setAttribute('data-theme', b.getAttribute('data-t') || '');
      el.querySelectorAll('.dv-themes button').forEach(function (x) { x.setAttribute('aria-pressed', x === b ? 'true' : 'false'); });
      var kb = el.querySelector('.dv-tabs:not(.dv-themes) button[aria-pressed="true"]') || el.querySelector('.dv-tabs:not(.dv-themes) button[data-k="1"]');
      if (kb) actions.duree(el, kb);
    },
    carte: function (el, b) { cartePlan(el, +b.getAttribute('data-j')); },
    partager: function (el) {
      var p = V.plans[el.id]; if (!p) return;
      var t = (p.theme === 'pluie' ? '☔ ' : p.theme === 'enfants' ? '🧒 ' : '') + 'Itinéraire ' + (p.k < 1 ? 'd’une demi-journée' : 'de ' + p.k + ' jour' + (p.k > 1 ? 's' : '')) + ' ' + aV(p.d.nom) + ' (Dix Mille Escales)\n';
      p.plan.jours.forEach(function (j, i) { t += (p.k >= 1 ? '\nJour ' + (i + 1) + ' : ' : '\n') + j.matin.concat(j.apm).map(function (f) { return f.nom; }).join(' → ') + (j.dej ? ' (déjeuner : ' + j.dej.nom + ')' : ''); });
      var url = new URL(root + 'villes/' + p.d.slug + '/', location.href).href;
      t += '\n\n' + url + '#itineraires';
      if (navigator.share) navigator.share({ title: 'Itinéraire ' + aV(p.d.nom), text: t }).catch(function () {});
      else (navigator.clipboard ? navigator.clipboard.writeText(t) : Promise.reject()).then(function () { el.querySelector('[data-dv="partager"]').textContent = '✓ Copié : collez-le dans un message'; }, function () { window.prompt('Copiez cet itinéraire :', t.replace(/\n+/g, ' | ')); });
    },
    'autour-ouvrir': function (el, b) {
      var c = V.ctx[el.getAttribute('data-slug')]; if (!c) return;
      var z = document.createElement('div'); z.innerHTML = V.autour(c.d, c.L, { quoi: b.getAttribute('data-quoi') || '' });
      b.parentNode.replaceWith(z.firstChild);
    },
    geo: function (el) {
      var res = el.querySelector('.dv-res');
      if (!navigator.geolocation) { res.innerHTML = '<p>Votre navigateur ne donne pas la position : choisissez le point sur la carte.</p>'; return; }
      res.innerHTML = '<p>Recherche de votre position…</p>';
      navigator.geolocation.getCurrentPosition(function (p) { el._pt = { lat: p.coords.latitude, lon: p.coords.longitude, nom: 'votre position' }; afficherAutour(el); },
        function () { res.innerHTML = '<p>Position refusée ou indisponible : choisissez le point sur la carte, ou tapez le nom de votre hébergement.</p>'; }, { timeout: 10000, maximumAge: 300000 });
    },
    choisir: function (el) { carteAutour(el, true); },
    centre: function (el) { var c = V.ctx[el.getAttribute('data-slug')]; el._pt = { lat: c.d.lat, lon: c.d.lon, nom: 'le centre' }; afficherAutour(el); },
    hotel: function (el) {
      var c = V.ctx[el.getAttribute('data-slug')], v = norm(el.querySelector('.dv-hotel').value);
      if (!v) return;
      var mots = v.split(' ').filter(function (w) { return w.length > 2 && !/^(hotel|hostel|the|les|des|chez)$/.test(w); });
      var h = (c.L || []).filter(function (f) { return f.lat != null && f.nom; }).map(function (f) { var n = norm(f.nom), s = mots.filter(function (w) { return n.indexOf(w) > -1; }).length; return [f, s + (f.rubrique === 'dormir' ? 0.5 : 0)]; })
        .filter(function (x) { return x[1] >= Math.max(1, mots.length - 0.5); }).sort(function (a, b) { return b[1] - a[1]; })[0];
      if (!h) { el.querySelector('.dv-res').innerHTML = '<p>Je ne trouve pas « ' + E(el.querySelector('.dv-hotel').value) + ' » parmi les ' + (c.L || []).filter(function (f) { return f.rubrique === 'dormir'; }).length + ' hébergements de la fiche. Touchez « Choisir sur la carte » pour placer votre logement (un appartement ou un BnB n’y figure pas toujours).</p>'; return; }
      el._pt = { lat: h[0].lat, lon: h[0].lon, nom: h[0].nom }; afficherAutour(el);
    },
    'carte-autour': function (el) { carteAutour(el); },
    'itin-depuis': function (el) {  // la visite commence (et chaque journée repart) de l'hébergement ou de la position
      var c = V.ctx[el.getAttribute('data-slug')], z = el.querySelector('.dv-itin'); if (!c || !el._pt || !z) return;
      z.innerHTML = V.itineraire(c.d, c.L, 1, { lat: el._pt.lat, lon: el._pt.lon, nom: el._pt.nom });
      z.scrollIntoView({ behavior: 'smooth', block: 'start' });
    }
  };
  document.addEventListener('click', function (ev) {
    var b = ev.target.closest && ev.target.closest('[data-dv]'); if (!b) return;
    var el = b.closest('.dmev'); if (!el || !actions[b.getAttribute('data-dv')]) return;
    ev.preventDefault(); actions[b.getAttribute('data-dv')](el, b);
  });
  document.addEventListener('change', function (ev) {
    var t = ev.target, el = t.closest && t.closest('.dmev'); if (!el) return;
    if (t.classList.contains('dv-rayon') || t.classList.contains('dv-ouvert')) { afficherAutour(el); return; }
    var id = t.getAttribute('data-dv-fait'); if (!id) return;
    var k = 'dme-fait-' + el.getAttribute('data-slug'), s = lireStock(k);
    if (t.checked) s[id] = 1; else delete s[id];
    garderStock(k, s);
    var li = t.closest('li'); if (li) li.classList.toggle('dv-ok', t.checked);
    var pr = el.querySelector('.dv-prog'); if (pr) { var tot = +pr.getAttribute('data-total'), n = el.querySelectorAll('.dv-e input:checked').length; pr.textContent = n ? (n === tot ? '🎉 Bravo : toutes les étapes sont faites !' : '✅ ' + n + ' / ' + tot + ' étapes faites') : 'Cochez les étapes au fil de la visite : elles restent sur votre appareil.'; }
  });
  document.addEventListener('keydown', function (ev) { if (ev.key === 'Enter' && ev.target.classList && ev.target.classList.contains('dv-hotel')) { ev.preventDefault(); var el = ev.target.closest('.dmev'); if (el) actions.hotel(el); } });

  /* 11. Styles (injectés une fois) */
  var css = '.dmev{margin:.4rem 0}.dmev ol.dv-l{list-style:none;padding:0;margin:.4rem 0}.dmev .dv-e{padding:.45rem .55rem;margin:.25rem 0;border:1px solid var(--line,#ddd);border-radius:12px;background:var(--surface,#fff)}'
    + '.dmev .dv-e label{display:flex;gap:.45rem;align-items:center;cursor:pointer}.dmev .dv-e input{width:22px;height:22px;flex:none}.dmev .dv-ok{opacity:.6}.dmev .dv-ok b{text-decoration:line-through}'
    + '.dmev .dv-n{display:inline-flex;align-items:center;justify-content:center;min-width:24px;height:24px;border-radius:50%;background:#2F7D6D;color:#fff;font-size:.8rem;font-weight:700;flex:none}'
    + '.dmev .dv-t,.dmev .dv-h,.dmev .dv-a,.dmev .dv-d{display:block;font-size:.86rem;opacity:.85;margin-left:2.4rem}.dmev .dv-a{font-style:italic}.dmev .dv-d{color:var(--sea,#2F7D6D)}'
    + '.dmev .dv-e label .dv-t{display:inline;margin:0}.dmev .dv-m{font-size:.85rem;opacity:.8;padding:.1rem 0 .1rem 2.6rem}.dmev .dv-mo{font-weight:700;margin:.7rem 0 .2rem}.dmev .dv-r{padding:.35rem .55rem;margin:.2rem 0;border-left:3px solid #B5485D;background:rgba(181,72,93,.06);border-radius:6px}'
    + '.dmev .dv-r .dv-t{display:inline;margin:0}.dmev h4{margin:1rem 0 .1rem;font-size:1.05rem}.dmev .dv-meta{margin:.1rem 0;font-size:.9rem;opacity:.85}'
    + '.dmev .dv-tabs{display:flex;flex-wrap:wrap;gap:.35rem;margin:.5rem 0}.dmev .dv-tabs button,.dmev .dv-b{font:inherit;font-size:.92rem;min-height:40px;padding:.35rem .8rem;border-radius:999px;border:1px solid var(--line,#ccc);background:var(--surface,#fff);color:var(--ink,#222);cursor:pointer;text-decoration:none;display:inline-flex;align-items:center}'
    + '.dmev .dv-tabs button[aria-pressed=true],.dmev .dv-p{background:var(--ink,#222);color:var(--bg,#fff)}.dmev .dv-act{display:flex;flex-wrap:wrap;gap:.4rem;align-items:center;margin:.5rem 0}'
    + '.dmev .dv-carte{width:100%;border-radius:12px;overflow:hidden;margin:.4rem 0;border:1px solid var(--line,#ddd)}.dmev .dv-hotel,.dmev .dv-rayon{font:inherit;min-height:40px;padding:.3rem .6rem;border-radius:10px;border:1px solid var(--line,#ccc);max-width:100%}'
    + '.dmev .dv-ar{padding-left:1.1rem}.dmev .dv-ar li{margin:.25rem 0}.dmev details{margin:.3rem 0}.dmev summary{cursor:pointer;min-height:36px;display:list-item}.dmev .dv-prog{font-weight:600}'
    + '.dv-pin span{display:flex;align-items:center;justify-content:center;width:28px;height:28px;border-radius:50%;color:#fff;font:700 13px system-ui;border:2px solid #fff;box-shadow:0 1px 4px rgba(0,0,0,.4)}.dmev .dv-astuce{background:rgba(46,109,180,.1);padding:.4rem .6rem;border-radius:8px}.dmev .dv-ouv{color:#1F7A3A;font-weight:600}.dmev .dv-ferme{color:#A3333D;font-weight:600}.dmev .dv-themes button{font-size:.88rem}';
  var st = document.createElement('style'); st.textContent = css; document.head.appendChild(st);
})();
