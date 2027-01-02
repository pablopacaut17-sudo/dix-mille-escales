/* Dix Mille Escales – lecture des archives (16/12/2026, demande de Pablo : « des archives sur absolument tout »).
   Le robot Archiveur (robots/robot_archiveur.py) garde chaque jour, sur la branche « archives » du dépôt, ce qui a changé
   dans toutes les données que les robots écrasent : <thème>/AAAA/MM/AAAA-MM-JJ.json.gz (ou …/AAAA-MM-JJ/NN.json.gz en
   16 parts), <thème>/index.json, catalogue.json. La valeur d'une donnée à une date D est celle du dernier fichier ≤ D qui
   la contient. Ce fichier est chargé à la demande (fiche : « Voir à une date passée », boîte à questions, page Archives). */
(function () {
  var RAW = 'https://raw.githubusercontent.com/pablopacaut17-sudo/dix-mille-escales/archives/';
  var MOIS = ['janvier', 'février', 'mars', 'avril', 'mai', 'juin', 'juillet', 'août', 'septembre', 'octobre', 'novembre', 'décembre'];
  var cache = {};
  function E(t) { return String(t == null ? '' : t).replace(/[&<>"]/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]; }); }
  function dateFr(j) { return j ? (+j.slice(8, 10) === 1 ? '1er' : +j.slice(8, 10)) + ' ' + MOIS[+j.slice(5, 7) - 1] + ' ' + j.slice(0, 4) : ''; }
  function lire(url) {
    if (cache[url]) return cache[url];
    return (cache[url] = fetch(url, { cache: 'no-cache' }).then(function (r) { if (!r.ok) throw new Error(r.status); return r.arrayBuffer(); }).then(function (b) {
      var o = new Uint8Array(b);
      if (o[0] === 0x1f && o[1] === 0x8b) {
        if (!('DecompressionStream' in window)) throw new Error('navigateur trop ancien');
        return new Response(new Blob([b]).stream().pipeThrough(new DecompressionStream('gzip'))).json();
      }
      return JSON.parse(new TextDecoder().decode(o));
    }).catch(function (e) { delete cache[url]; throw e; }));
  }
  function part(cle) { var s = 0; for (var i = 0; i < cle.length; i++) s += cle.charCodeAt(i); return s % 16; }  // même calcul que robot_archiveur.py
  /* 21/12/2026 : thèmes lourds destinés aux dépôts de réserve (outils/reserve/recopier-archives.yml, data/archives-inventaire.md).
     Le dépôt de réserve est lu d'abord ; tant qu'il est vide (ou en cas d'erreur), lecture dans dix-mille-escales comme avant. */
  var RES = 'https://raw.githubusercontent.com/pablopacaut17-sudo/dix-mille-escales-donnees-';
  var RESERVE = { datatourisme: 3, notoriete: 4, incontournables: 4, encyclopedie: 5, histoires: 5, guides: 5, redaction: 6, photos: 6, liens: 6 };
  function lire2(theme, chemin) {
    if (!RESERVE[theme]) return lire(RAW + chemin);
    return lire(RES + RESERVE[theme] + '/archives/' + chemin).catch(function () { return lire(RAW + chemin); });
  }
  function index(theme) {  // l'index le plus récent des deux (la réserve n'est recopiée qu'une fois par jour)
    if (!RESERVE[theme]) return lire(RAW + theme + '/index.json');
    var a = lire(RES + RESERVE[theme] + '/archives/' + theme + '/index.json').catch(function () { return null; });
    var b = lire(RAW + theme + '/index.json').catch(function () { return null; });
    return Promise.all([a, b]).then(function (x) {
      if (!x[0] && !x[1]) throw new Error('index');
      if (x[0] && x[1]) { x[0].__res = 1; return (x[0].dernier || '') >= (x[1].dernier || '') ? x[0] : x[1]; }
      return x[0] || x[1];
    });
  }
  function fichier(theme, jour, info, cle) {
    var b = theme + '/' + jour.slice(0, 4) + '/' + jour.slice(5, 7) + '/' + jour;
    return lire2(theme, info.parts ? b + '/' + ('0' + part(cle)).slice(-2) + '.json.gz' : b + '.json.gz');
  }
  /* Valeur d'une clé à une date : {valeur, jour (du relevé), depuis} ; valeur absente = pas encore archivée à cette date. */
  function valeur(theme, cle, jour) {
    return index(theme).then(function (ix) {
      var jours = Object.keys(ix.jours || {}).filter(function (j) { return j <= jour && ix.jours[j].mode !== 'resume'; }).sort().reverse();
      var res = { depuis: ix.depuis, titre: ix.titre, source: ix.source };
      if (!jours.length) return res;
      if (ix.cles_jour) jours = jours.filter(function (j) { return (ix.cles_jour[j] || []).indexOf(cle) >= 0; });
      else jours = jours.filter(function (j) { var p = ix.jours[j].parts; return !p || p.indexOf(part(cle)) >= 0; });
      jours = jours.slice(0, 60);
      var i = 0;
      function suivant() {
        if (i >= jours.length) return res;
        var j = jours[i++];
        return fichier(theme, j, ix.jours[j], cle).then(function (f) {
          if (f.modifies && Object.prototype.hasOwnProperty.call(f.modifies, cle)) { res.valeur = f.modifies[cle]; res.jour = j; return res; }
          if ((f.retires || []).indexOf(cle) >= 0) { res.retire = j; return res; }
          return suivant();
        }, suivant);
      }
      return suivant();
    });
  }
  /* Tous les changements d'une clé (thèmes par pays : liste des clés de chaque jour dans l'index), du plus récent au plus ancien. */
  function evolution(theme, cle, max) {
    return index(theme).then(function (ix) {
      var jours = Object.keys(ix.cles_jour || {}).filter(function (j) { return ix.cles_jour[j].indexOf(cle) >= 0; }).sort().reverse().slice(0, max || 12);
      // 29/12/2026 : thèmes par ville (sans liste des clés dans l'index) : les 10 derniers jours archivés sont relus
      if (!ix.cles_jour) jours = Object.keys(ix.jours || {}).filter(function (j) { var x = ix.jours[j]; return x.mode !== 'resume' && (!x.parts || x.parts.indexOf(part(cle)) >= 0); }).sort().reverse().slice(0, 10);
      return Promise.all(jours.map(function (j) {
        return fichier(theme, j, ix.jours[j], cle).then(function (f) { return { jour: j, valeur: (f.modifies || {})[cle], retire: (f.retires || []).indexOf(cle) >= 0 }; }, function () { return null; });
      })).then(function (l) { return { depuis: ix.depuis, titre: ix.titre, source: ix.source, liste: l.filter(function (e) { return e && (e.valeur !== undefined || e.retire); }) }; });
    });
  }
  var NIV_US = { 1: 'faire preuve des précautions normales', 2: 'faire preuve d’une prudence accrue', 3: 'reconsidérer le voyage', 4: 'ne pas voyager' };
  /* Données d'une fiche consultables à une date passée : [thème, clé, libellé, mise en forme] */
  function choix(d) {
    var l = [
      ['securite', 'pays/' + d.cc, 'Niveau de sécurité (États-Unis)', function (v) { return v.niveau ? 'Niveau <b>' + v.niveau + ' sur 4</b> : ' + E(NIV_US[v.niveau] || '') + (v.date ? ' (avis du ' + E(v.date) + ')' : '') : E(v.titre || ''); }],
      ['conseils_canada', d.cc, 'Conseils aux voyageurs (Canada)', function (v) { return '<b>' + E(v.niveau_texte || '') + '</b>' + (v.avertissement_regional ? ', avec des avertissements régionaux' : '') + (v.mise_a_jour ? ' · mise à jour du ' + E(v.mise_a_jour) : '') + (v.nouveautes ? '<br>Nouveautés : ' + E(v.nouveautes) : ''); }],
      ['urgences', 'pays/' + d.cc, 'Numéros d’urgence', resume],
      ['pratique', 'pays/' + d.cc, 'Infos pratiques du pays', resume],
      ['previsions', String(d.gid), 'Prévisions météo faites ce jour-là', function (v) { return '<ul>' + (v.jours || []).slice(0, 7).map(function (j) { return '<li>' + dateFr(j.date) + ' : ' + Math.round(j.min) + ' à ' + Math.round(j.max) + ' °C' + (j.pluie_mm >= 0.1 ? ', ' + String(j.pluie_mm).replace('.', ',') + ' mm' : '') + '</li>'; }).join('') + '</ul>'; }],
      ['climat', String(d.gid), 'Climat moyen (normales)', resume],
      // 21/12/2026 (Grand chantier, « Reste (archives) » point 5) : textes et incontournables lisibles à une date passée
      ['redaction', String(d.gid), 'Texte rédigé du guide (conseils)', function (v) { return (v.accroche ? '<p>' + E(v.accroche) + '</p>' : '') + (v.conseils ? '<ul>' + v.conseils.slice(0, 6).map(function (x) { return '<li>' + E(x) + '</li>'; }).join('') + '</ul>' : '') + (v.modele ? '<p class="note">Rédigé par IA (' + E(v.modele) + ')' + (v.date ? ' le ' + dateFr(String(v.date).slice(0, 10)) : '') + '.</p>' : ''); }],
      ['encyclopedie', String(d.gid), 'Fiche encyclopédique (Wikipédia, Wikidata)', function (v) { var w = v.wikipedia || {}; return (v.description ? '<p><b>' + E(v.description) + '</b></p>' : '') + (w.resume ? '<p>' + E(String(w.resume).slice(0, 900)) + (String(w.resume).length > 900 ? '…' : '') + '</p>' : '') + (v.population ? '<p>Population : ' + E(v.population) + '</p>' : ''); }],
      ['guides', String(d.gid), 'Guide Wikivoyage', function (v) { return (v.titre ? '<p><b>' + E(v.titre) + '</b>' + (v.langue && v.langue !== 'fr' ? ' (Wikivoyage en ' + E(v.langue) + ')' : '') + '</p>' : '') + (v.intro ? '<p>' + E(String(v.intro).slice(0, 900)) + '</p>' : '') + (v.url ? '<p><a href="' + E(v.url) + '" rel="noopener" target="_blank">Article</a></p>' : ''); }],
      ['incontournables', 'villes/' + d.gid, 'Incontournables relevés (Wikidata)', function (v) { return '<ol>' + ((v && v.lieux) || []).slice(0, 15).map(function (x) { return '<li>' + E(x[1]) + ' · ' + E(x[5]) + ' (' + x[4] + ' Wikipédia)</li>'; }).join('') + '</ol>'; }]
    ];
    // 29/12/2026 (journée « Dix Mille Escales », séance 2, règle « archives de tout ») : toutes les données archivées
    // qui concernent une ville ou son pays sont lisibles à une date passée (clés vérifiées sur la branche archives).
    var g = String(d.gid), cc = d.cc || '';
    function liste(a, f, n) { return '<ul>' + (a || []).slice(0, n || 12).map(function (x) { return '<li>' + f(x) + '</li>'; }).join('') + '</ul>'; }
    l.push(
      ['aeroports', 'aeroports:' + g, 'Aéroports proches', function (v) { return liste(v, function (x) { return E(x[1]) + (x[0] ? ' (' + E(x[0]) + ')' : '') + ' · ' + E(x[2]) + ' km'; }); }],
      ['transports_villes', g, 'Lignes de transport en commun (OpenStreetMap)', function (v) { var li = (v && v.lignes) || {}; return '<p>' + Object.keys(li).map(function (k) { return E(k) + ' : ' + li[k] + ' ligne(s)'; }).join(' · ') + '</p>' + (v && v.reseaux ? '<p>Réseaux : ' + v.reseaux.map(E).join(', ') + '</p>' : ''); }],
      ['langues_regions', 'villes/' + g, 'Langue de la ville ou de sa région', function (v) { return '<p>' + ((v && v.langues && v.langues.length) ? '<b>' + E(v.langues.join(', ')) + '</b>' : 'Les langues du pays (aucune langue propre relevée ce jour-là).') + '</p>'; }],  // 31/12/2026
      ['reseaux', 'villes/' + g, 'Réseaux de transport et vélos en libre-service', function (v) { return liste(v, function (x) { return E(x.e || x.n || '') + (x.t ? ' <small>(' + E(x.t) + ')</small>' : ''); }); }],
      ['fetes_releves', g, 'Fêtes et festivals relevés', function (v) { return liste(v && v.fetes, function (x) { return E(x.nom || ''); }, 20); }],
      ['photos', g, 'Photos de la ville (crédits et licences)', function (v) { return liste(v && v.photos, function (x) { var t = String(x.t || 'Photo').slice(0, 80); return (x.page || x.u ? '<a href="' + E(x.page || x.u) + '" rel="noopener" target="_blank">' + E(t) + '</a>' : E(t)) + (x.a ? ' · ' + E(x.a) : '') + (x.l ? ' · ' + E(x.l) : ''); }); }],
      ['noms', 'villes/' + g, 'Nom de la ville en français', function (v) { return Array.isArray(v) ? '<p><b>' + E(v[1] || '') + '</b>' + (v[0] ? ' (Wikidata ' + E(v[0]) + ')' : '') + '</p>' : resume(v); }],
      ['specialites', 'pays/' + cc, 'Plats et boissons du pays', function (v) { var p = (v && v.plats) || {}; return liste(Object.keys(p).map(function (k) { return p[k]; }).sort(function (a, b) { return (b.n || 0) - (a.n || 0); }), function (x) { return E(x.nom) + (x.desc ? ' <small>(' + E(x.desc) + ')</small>' : ''); }, 15); }],
      ['pourboire_eau', 'pays/' + cc, 'Pourboire et eau du robinet', function (v) { v = v || {}; return (v.pourboire && v.pourboire.length ? '<p><b>Pourboire</b></p>' + liste(v.pourboire, function (x) { return '« ' + E(x) + ' »'; }) : '') + (v.eau && v.eau.length ? '<p><b>Eau du robinet</b></p>' + liste(v.eau, function (x) { return '« ' + E(x) + ' »'; }) : '') + (!(v.pourboire || []).length && !(v.eau || []).length ? '<p>Aucune phrase relevée ce jour-là.</p>' : '') + (v.url ? '<p><a href="' + E(v.url) + '" rel="noopener" target="_blank">Wikivoyage, ' + E(v.titre || '') + '</a></p>' : ''); }],
      ['cout_jour', 'cout:pays/' + cc, 'Coût de la vie du pays', resume],
      ['feries_releves', cc, 'Jours fériés relevés', resume],
      ['formalites_jour', 'passeports', 'Entrée avec un passeport français', function (v) { var x = v && v.FR && v.FR[cc]; return '<p>' + (x ? '<b>' + E(/^\d+$/.test(x) ? 'sans visa, ' + x + ' jours' : x) + '</b>' : 'Pas de donnée pour ce pays.') + '</p>'; }],
      ['diplomatie', cc + '/FR', 'Ambassade et consulats de France', function (v) { return liste(v, function (x) { return E(x.nom || '') + (x.adresse ? ' · ' + E(x.adresse) : '') + (x.telephone ? ' · ' + E(x.telephone) : ''); }); }]
    );
    // 31/12/2026 (inventaire des archives repris) : visiteurs du pays et mots utiles, jusque-là lisibles seulement par la page Archives
    var nomPays = function (c) { try { return new Intl.DisplayNames(['fr'], { type: 'region' }).of(c); } catch (e) { return c; } };
    // 31/12/2026 (2e séance) : agglomérations (ONU), clé par ville « villes/<id> » vérifiée sur la branche archives
    l.push(['agglomerations', 'villes/' + g, 'Population de l’agglomération (ONU)', function (v) { return v && v.n ? '<p>' + (v.nom ? E(v.nom) + ' : ' : '') + '<b>' + Number(v.n).toLocaleString('fr-FR') + ' habitants</b> (Nations unies, World Urbanization Prospects, CC BY 3.0 IGO)</p>' : resume(v); }]);
    // 31/12/2026 (3e séance) : chiffres des lieux (Wikidata : visiteurs, fréquentation, capacité), jusque-là par la page Archives
    // seulement ; la clé « lieux » est la liste de tous les lieux (≈ 650 Ko compressés), filtrée ici sur la ville.
    l.push(['chiffres', 'lieux', 'Chiffres des lieux (visiteurs, fréquentation, capacité)', function (v) {
      var n_ = function (x) { return Number(x).toLocaleString('fr-FR'); };
      var a = (Array.isArray(v) ? v : []).filter(function (x) { return x.s === d.slug; });
      if (!a.length) return '<p>Aucun chiffre de lieu relevé pour cette ville ce jour-là.</p>';
      return liste(a, function (x) { var m = x.m || {}; return '<b>' + E(x.t || '') + '</b> : ' + [m.vi ? n_(m.vi) + ' visiteurs' + (m.vi_an ? ' (' + m.vi_an + ')' : '') : '', m.fr ? n_(m.fr) + ' passages' + (m.fr_an ? ' (' + m.fr_an + ')' : '') : '', m.ca ? n_(m.ca) + ' places' : ''].filter(Boolean).join(', '); }, 20) + '<p class="note">Wikidata, CC0.</p>';
    }]);
    // 31/12/2026 (4e séance) : eaux de baignade (France), clé « sites » (toute la liste), filtrée à 10 km de la ville comme la fiche
    if (cc === 'FR' && d.lat != null) l.push(['baignade', 'sites', 'Qualité des eaux de baignade (sites à moins de 10 km)', function (v) {
      var r = Math.PI / 180, km = function (x) { var a = Math.sin((x[1] - d.lat) * r / 2), b = Math.sin((x[2] - d.lon) * r / 2); return 12742 * Math.asin(Math.sqrt(a * a + Math.cos(d.lat * r) * Math.cos(x[1] * r) * b * b)); };
      var a = (Array.isArray(v) ? v : []).filter(function (x) { return Array.isArray(x) && x[1] != null && km(x) <= 10; }).sort(function (x, y) { return km(x) - km(y); });
      if (!a.length) return '<p>Aucun site de baignade contrôlé à moins de 10 km ce jour-là.</p>';
      return liste(a, function (x) { return '<b>' + E(x[0] || '') + '</b>' + (x[4] ? ' (' + E(x[4]) + ')' : '') + ' : ' + E(x[3] || 'non classé') + (x[5] === 'mer' ? ' · mer' : x[5] === 'douce' ? ' · eau douce' : '') + ' · ' + String(Math.round(km(x) * 10) / 10).replace('.', ',') + ' km'; }, 15) + '<p class="note">Ministère de la Santé (data.gouv.fr), Licence Ouverte 2.0.</p>';
    }]);
    // 31/12/2026 (4e séance) : DATAtourisme (sites et agenda des offices de tourisme), clé « villes/<id> »
    if (/^(FR|RE|GP|MQ|GF|YT|PM|BL|MF)$/.test(cc)) l.push(['datatourisme', 'villes/' + g, 'Sites et agenda des offices de tourisme (DATAtourisme)', function (v) {
      v = v || {}; var si = v.sites || [], ev = v.evenements || [];
      if (!si.length && !ev.length) return '<p>Rien de relevé pour cette ville ce jour-là.</p>';
      return (si.length ? '<p><b>Sites</b> (' + si.length + ')</p>' + liste(si, function (x) { return E(x.n || '') + (x.c ? ' <small>(' + E(x.c) + ')</small>' : '') + (x.km != null ? ' · ' + String(x.km).replace('.', ',') + ' km' : ''); }, 12) : '')
        + (ev.length ? '<p><b>Agenda</b> (' + ev.length + ')</p>' + liste(ev, function (x) { return E(x.n || '') + (x.du ? ' · ' + dateFr(x.du) + (x.au && x.au !== x.du ? ' au ' + dateFr(x.au) : '') : ''); }, 12) : '')
        + '<p class="note">DATAtourisme, Licence Ouverte 2.0.</p>';
    }]);
    // 01/01/2027 : trains de nuit (robot_osm, clé « nuit:<relation> » du thème transports_villes), un choix par ligne ; 5e élément = nom pour la boîte
    (d.trains_nuit || []).forEach(function (t) { if (t && t.id) l.push(['transports_villes', 'nuit:' + t.id, 'Train de nuit ' + (t.name || ((t.from || '?') + ' → ' + (t.to || '?'))), function (v) { return v ? '<p>' + E(v.name || '') + (v.from || v.to ? ' · ' + E(v.from || '?') + ' → ' + E(v.to || '?') : '') + (v.operator ? ' · ' + E(v.operator) : '') + '</p><p class="note">OpenStreetMap, ODbL.</p>' : ''; }, 'trains_nuit']); });
    // 01/01/2027 (23 h 15) : espèces ou carte (robot_paiements.py, Banque mondiale), clé « pays/<CC> »
    l.push(['paiements', 'pays/' + cc, 'Espèces ou carte : paiements par carte et distributeurs du pays (Banque mondiale)', function (v) {
      if (!v) return '';
      var L_ = { numerique: 'paiement par carte, téléphone ou virement', carte: 'achats en magasin par carte ou téléphone', compte: 'compte en banque ou mobile', atm: 'distributeurs pour 100 000 adultes' };
      return '<ul>' + Object.keys(L_).filter(function (k) { return v[k]; }).map(function (k) { return '<li>' + L_[k] + ' : <b>' + String(v[k][0]).replace('.', ',') + (k === 'atm' ? '' : ' %') + '</b> (' + E(v[k][1]) + ')</li>'; }).join('') + '</ul><p class="note">Banque mondiale (Global Findex, FMI), CC BY 4.0.</p>';
    }]);
    // 02/01/2027 : cimetières et lieux de mémoire (robot_sepultures.py, Wikidata CC0), clé « villes/<id> »
    if (d.sepultures && d.sepultures.length) l.push(['sepultures', 'villes/' + g, 'Cimetières et lieux de mémoire (personnalités inhumées)', function (v) {
      return liste(v, function (x) { return '<b>' + E(x.nom || '') + '</b> : ' + (x.personnes || []).slice(0, 6).map(function (p) { return E(p.nom || ''); }).join(', ') + (x.nb > 6 ? '…' : ''); });
    }]);
    // 02/01/2027 : lieux de tournage (robot_tournages.py, Wikidata CC0), clé « villes/<id> »
    if (d.tournages && d.tournages.length) l.push(['tournages', 'villes/' + g, 'Lieux de tournage (films et séries)', function (v) {
      return liste(v, function (x) { return '<b>' + E(x.ville ? 'Dans la ville' : (x.nom || '')) + '</b> : ' + (x.oeuvres || []).slice(0, 6).map(function (o) { return E(o.nom || ''); }).join(', ') + (x.nb > 6 ? '…' : ''); });
    }]);
    l.push(['langue_signes', 'pays/' + cc, 'Langue des signes du pays', function (v) { return liste(v, function (x) { return E(x.nom || ''); }); }]);  // 31/12/2026
    // 31/12/2026 (4e séance) : part des nuitées étrangères de la région NUTS 2 (Eurostat), clé « regions/<code> » ; 5e élément = nom pour la boîte
    var vr = d.visiteurs && d.visiteurs.region;
    if (vr && vr.code) l.push(['visiteurs', 'regions/' + vr.code, 'Visiteurs étrangers dans la région ' + (vr.nom || vr.code) + ' (Eurostat)', function (v) { return v && v.etrangers_pct != null ? '<p>Année ' + E(v.annee || '') + ' : <b>' + String(v.etrangers_pct).replace('.', ',') + ' %</b> des nuitées passées par des visiteurs étrangers' + (v.nuitees ? ' (' + Number(v.nuitees).toLocaleString('fr-FR') + ' nuitées en tout)' : '') + ', dans la région ' + E(v.nom || vr.nom || '') + ', pas seulement la ville.</p><p class="note">Eurostat, CC BY 4.0.</p>' : resume(v); }, 'visiteurs_region']);
    l.push(['visiteurs', 'pays/' + cc, 'D’où viennent les visiteurs du pays', function (v) { return v && v.origines ? '<p>Année ' + E(v.annee || '') + '</p>' + liste(v.origines, function (x) { return E(nomPays(x[0])) + ' : ' + String(x[1]).replace('.', ',') + ' %'; }) : resume(v); }]);
    if (d.phrases && d.phrases.langue) l.push(['langues', 'langues/' + d.phrases.langue, 'Mots utiles en ' + d.phrases.langue, function (v) { return liste(v && v.lignes, function (x) { return E(String(x).replace(/^▸\s*/, '')); }, 10); }]);
    if (d.devise && d.devise !== 'EUR') l.splice(2, 0, ['change_jour', 'taux/' + d.devise, 'Taux de change (1 € en ' + d.devise + ')', function (v) { return '1 € = <b>' + String(v).replace('.', ',') + ' ' + E(d.devise) + '</b>'; }]);
    return l;
  }
  function resume(v) {
    if (v == null) return '';
    if (typeof v !== 'object') return E(v);
    var s = JSON.stringify(v, null, 1);
    return '<pre style="white-space:pre-wrap;font-size:.85rem;max-height:18rem;overflow:auto">' + E(s.length > 3000 ? s.slice(0, 3000) + '…' : s) + '</pre>';
  }
  function hier() { var t = new Date(Date.now() - 864e5); return t.toISOString().slice(0, 10); }
  /* Bloc « Voir à une date passée » d'une fiche (details.arch-passe) */
  function fiche(el, d) {
    Array.prototype.forEach.call(el.querySelectorAll(':scope > p.note'), function (n) { n.remove(); });
    var cible = el.querySelector('.arch-corps') || el.appendChild(document.createElement('div'));
    cible.className = 'arch-corps';
    var c = choix(d), auj = new Date().toISOString().slice(0, 10);
    cible.innerHTML = '<p><label>Donnée <select class="arch-t">' + c.map(function (x, i) { return '<option value="' + i + '">' + E(x[2]) + '</option>'; }).join('') + '</select></label> '
      + '<label>à la date du <input type="date" class="arch-j" value="' + hier() + '" max="' + auj + '"></label> '
      + '<button type="button" class="arch-b">Voir</button> <button type="button" class="arch-e">Évolution</button></p><div class="arch-r" aria-live="polite"></div>'
      + '<p class="note">Archives du guide : chaque donnée qui change est gardée jour après jour (robot Archiveur, depuis le 16 décembre 2026 ; niveaux de sécurité depuis le 5 décembre 2026, taux de la BCE depuis 1999 dans la boîte à questions). <a href="' + (document.body.getAttribute('data-root') || '../../') + 'archives/">Toutes les archives</a></p>';
    var r = cible.querySelector('.arch-r');
    cible.querySelector('.arch-b').onclick = function () {
      var x = c[+cible.querySelector('.arch-t').value], j = cible.querySelector('.arch-j').value || hier();
      r.innerHTML = '<p>Lecture des archives…</p>';
      valeur(x[0], x[1], j).then(function (res) {
        if (res.valeur === undefined) r.innerHTML = '<p>' + (res.retire ? 'Donnée retirée le ' + dateFr(res.retire) + '.' : 'Pas encore archivée à cette date' + (res.depuis ? ' : les archives de « ' + E(x[2]) + ' » commencent le ' + dateFr(res.depuis) + '.' : '.')) + '</p>';
        else r.innerHTML = '<p><b>' + E(x[2]) + '</b> au ' + dateFr(j) + ' (relevé du ' + dateFr(res.jour) + ') :</p>' + x[3](res.valeur) + '<p class="note">Source : ' + E(res.source || '') + '.</p>';
      }).catch(function () { r.innerHTML = '<p>Archives de « ' + E(x[2]) + ' » indisponibles pour le moment (donnée ajoutée récemment : première archive au prochain passage du robot Archiveur, réessayez plus tard).</p>'; });
    };
    cible.querySelector('.arch-e').onclick = function () {
      var x = c[+cible.querySelector('.arch-t').value];
      r.innerHTML = '<p>Lecture des archives…</p>';
      evolution(x[0], x[1], 12).then(function (ev) {
        if (!ev.liste.length) { r.innerHTML = '<p>Aucun changement archivé pour « ' + E(x[2]) + ' » dans les derniers relevés. Utilisez « Voir » avec une date.</p>'; return; }
        r.innerHTML = '<p><b>' + E(x[2]) + '</b> : ' + ev.liste.length + ' relevé(s) différent(s) depuis le ' + dateFr(ev.depuis) + '.</p><ul>' + ev.liste.map(function (e) { return '<li>' + dateFr(e.jour) + ' : ' + (e.retire ? 'retiré' : x[3](e.valeur)) + '</li>'; }).join('') + '</ul>';
      }).catch(function () { r.innerHTML = '<p>Archives indisponibles pour le moment.</p>'; });
    };
  }
  /* Page « Archives » : catalogue des thèmes de l'archiveur */
  function page(el) {
    lire(RAW + 'catalogue.json').then(function (cat) {
      var t = cat.themes || {}, cles = Object.keys(t).sort(function (a, b) { return t[a].titre.localeCompare(t[b].titre, 'fr'); });
      var tot = cles.reduce(function (s, k) { return s + (t[k].octets || 0); }, 0);
      el.innerHTML = '<p>' + cles.length + ' données archivées chaque jour par le robot Archiveur (dernier passage : ' + dateFr(cat.maj) + ', ' + Math.round(tot / 1048576) + ' Mo compressés au total).</p>'
        + '<div class="table-scroll"><table><thead><tr><th>Donnée</th><th>Depuis</th><th>Jours archivés</th><th>Éléments suivis</th><th>Source et licence</th></tr></thead><tbody>'
        + cles.map(function (k) { var x = t[k]; return '<tr><td>' + E(x.titre) + (x.rythme === 'semaine' ? ' <small>(chaque semaine)</small>' : '') + '</td><td>' + dateFr(x.depuis) + '</td><td>' + x.jours + '</td><td>' + (x.cles || 0).toLocaleString('fr-FR') + '</td><td>' + E(x.source) + '</td></tr>'; }).join('')
        + '</tbody></table></div>';
    }).catch(function () { el.innerHTML = '<p>Le catalogue de l’archiveur sera lisible après son premier passage (16 décembre 2026).</p>'; });
  }
  window.DME_archives = { choix: choix, valeur: valeur, evolution: evolution, index: index, fiche: fiche, page: page, dateFr: dateFr, part: part, RAW: RAW };
  var p = document.getElementById('archives-catalogue');
  if (p) page(p);
})();
