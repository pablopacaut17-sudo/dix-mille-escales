/* Dix Mille Escales – recherche universelle (demande de Pablo du 14/12/2026 : « une réponse à n'importe quoi »).
   La même derrière tous les champs de recherche du site : icône « Chercher » de l'en-tête et de la barre du bas,
   recherche de l'accueil, recherche dans une fiche, filtres des listes (via « Chercher partout »).
   1. Reconnaît ce qui est tapé : ville (même sans accents ou avec une faute), pays, aéroport (code), lieu célèbre,
      plat, mois, envie, outil du site, et la rubrique visée (« manger Lyon » → onglet Manger de Lyon).
   2. Cherche dans les textes du guide (index léger static/mots/, chargé à la demande) et dans les réponses vérifiées.
   3. Une question part vers la boîte à questions (ouverte dans un panneau si la page n'en a pas), qui répond à partir
      des données du site et propose toujours « Demander à l'IA ». Jamais de liste vide.
   4. Dernières recherches gardées sur l'appareil (localStorage). Aucun appel payant, aucune donnée envoyée. */
(function () {
  var root = document.body.getAttribute('data-root') || '';
  var MOIS = ['janvier', 'fevrier', 'mars', 'avril', 'mai', 'juin', 'juillet', 'aout', 'septembre', 'octobre', 'novembre', 'decembre'];
  var MOIS_AFF = ['janvier', 'février', 'mars', 'avril', 'mai', 'juin', 'juillet', 'août', 'septembre', 'octobre', 'novembre', 'décembre'];
  var VIDES = {};
  ('a au aux avec ce ces dans de des du en est et il ils je la le les ma me mes mon ne on ou par pas pour qu que quel quelle quelles quels qui sa se ses son sur un une va vos votre y faut fait faire voir aller quand comment combien pourquoi est-ce ca mon ma mes the of to in manger dormir boire sortir visiter voyager loger acheter nager marcher temps').split(' ').forEach(function (m) { VIDES[m] = 1; });

  function norm(t) { return (t || '').toLowerCase().normalize('NFD').replace(/[̀-ͯ]/g, '').replace(/œ/g, 'oe').replace(/æ/g, 'ae').replace(/[’'`\-|?!.,;:()«»"\/]/g, ' ').replace(/\s+/g, ' ').trim(); }
  function E(t) { return String(t == null ? '' : t).replace(/[&<>"]/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]; }); }
  function lireJson(url) {
    return fetch(url).then(function (r) { if (!r.ok) throw new Error(r.status); return r.arrayBuffer(); }).then(function (b) {
      var o = new Uint8Array(b);
      if (o[0] === 0x1f && o[1] === 0x8b) {
        if (!('DecompressionStream' in window)) throw new Error('navigateur trop ancien');
        return new Response(new Blob([b]).stream().pipeThrough(new DecompressionStream('gzip'))).json();
      }
      return JSON.parse(new TextDecoder().decode(o));
    });
  }
  // Distance d'édition bornée (fautes de frappe) : renvoie 9 dès que la borne est dépassée
  function dist(a, b, max) {
    if (Math.abs(a.length - b.length) > max) return 9;
    var p = [], i, j; for (j = 0; j <= b.length; j++) p[j] = j;
    for (i = 1; i <= a.length; i++) {
      var c = [i], mini = i;
      for (j = 1; j <= b.length; j++) { c[j] = Math.min(p[j] + 1, c[j - 1] + 1, p[j - 1] + (a[i - 1] === b[j - 1] ? 0 : 1)); if (c[j] < mini) mini = c[j]; }
      if (mini > max) return 9; p = c;
    }
    return p[b.length];
  }

  /* ---------- Connaissances fixes : rubriques, envies, outils, plats ---------- */
  // mot-clé → [onglet, ancre de rubrique, libellé]
  var RUBRIQUES = [
    [/(autour|alentour|pres de mon|proche de mon|mon hotel|excursion|environs)/, 'autour', 'autour-moi', 'Autour de moi'],
    [/(manger|restaurant|resto|cuisine|plat|specialite|gastronom|diner|dejeuner|petit dejeuner|brunch|cafe|bar|boire|sortir|street food|marche)/, 'manger', 'manger', 'Où manger'],
    [/(dormir|hotel|hebergement|loger|logement|quartier|airbnb|auberge|nuit a)/, 'dormir', 'quartiers', 'Où dormir'],
    [/(itineraire|[0-9] jours?|un jour|deux jours|trois jours|week end|weekend|que faire|quoi faire|que voir|a voir|a faire|visiter|incontournable|programme)/, 'faire', 'itineraires', 'Que voir, que faire'],
    [/(carte|plan )/, 'faire', 'carte-lieux', 'Carte'],
    [/(plage|baignade|mer )/, 'autour', 'plages', 'Plages'],
    [/(meteo|temps|climat|pluie|temperature|chaud|froid|quand partir|saison|neige)/, 'meteo', 'quand-partir', 'Météo et quand partir'],
    [/(visa|passeport|formalite|entree)/, 'pratique', 'formalites', 'Visa et formalités'],
    [/(budget|prix|cout|cher|monnaie|devise|argent|change|euro|dollar)/, 'pratique', 'budget', 'Budget et monnaie'],
    [/(securite|danger|dangereux|arnaque|sur )/, 'pratique', 'securite', 'Sécurité'],
    [/(aeroport|navette|transport|metro|bus|train|taxi|aller a|venir|arriver)/, 'pratique', 'arriver', 'Transports et accès'],
    [/(langue|parler|mots utiles|lexique)/, 'pratique', 'langue', 'Langue'],
    [/(ferie|fete|festival|evenement|agenda)/, 'faire', 'fetes', 'Fêtes et agenda'],
    [/(sante|vaccin|hopital|urgence)/, 'pratique', 'sante', 'Santé et urgences'],
    [/(histoire|fonde|ancien|histor)/, 'plus', 'histoire', 'Histoire'],
    [/(vegan|vegetarien|vegetarienne|veggie|chien|animaux|pas cher|petit budget|bon marche)/, 'manger', 'voyageurs', 'Végétariens, chiens et petit budget'],
    [/(parc naturel|parcs naturels|reserve naturelle|reserves naturelles|parc national|parcs nationaux)/, 'autour', 'parcs-regionaux', 'Parcs et réserves naturelles']
  ];
  // Rubriques présentes sur les pages Pays (ancres posées par build.py, 15/12/2026)
  var PAYS_ANC = { formalites: 'pays-visa', budget: 'pays-monnaie', securite: 'pays-securite', langue: 'pays-langue' };
  var ENVIES = [
    [/(plage|mer|bord de mer|soleil|baignade)/, 'plage', '🏖️ Où partir pour la plage'],
    [/(ski|montagne|neige|station)/, 'ski', '⛷️ Où partir au ski et à la montagne'],
    [/(nature|randonnee|rando|parc national|foret)/, 'nature', '🌲 Où partir pour la nature'],
    [/(gastronomie|bien manger|gourmand)/, 'gastronomie', '🍽️ Où partir pour bien manger'],
    [/(culture|musee|monument|patrimoine|city break|citybreak)/, 'culture', '🏛️ Où partir pour la culture']
  ];
  var OUTILS = [
    ['convertisseur', 'outils/#convertisseur', 'Convertisseur de monnaies et de mesures', 'convertisseur conversion convertir taux de change devise'],
    ['itineraire', 'itineraire/', 'Planificateur d’itinéraire', 'itineraire road trip planifier circuit etapes'],
    ['ou partir', 'ou-partir/', 'Où partir ? (par mois, envie, budget)', 'ou partir destination idee vacances ou aller'],
    ['comparer', 'comparer/', 'Comparer des villes', 'comparer comparaison villes'],
    ['trajets', 'trajets/', 'Comparer des trajets', 'trajet train avion voiture bus co2 duree'],
    ['carnet', 'carnet/', 'Mon carnet de voyage', 'carnet favoris enregistrer sauvegarder'],
    ['archives', 'archives/', 'Les archives du guide (données à une date passée)', 'archives archive historique evolution date passee il y a autrefois avant ancien niveau de securite taux de change previsions'],
    ['preparer', 'preparer/', 'Liste de préparation (valise)', 'preparer valise liste bagages checklist'],
    ['assurance', 'assurance/', 'Assurance et santé en voyage', 'assurance sante voyage carte europeenne'],
    ['premier voyage', 'premier-voyage/', 'Guide du premier voyage', 'premier voyage debutant conseils'],
    ['pays', 'pays/', 'Tous les pays', 'pays destinations liste'],
    ['carte', '#carte', 'Carte du monde', 'carte monde'],
    ['sources', 'sources/', 'Nos sources', 'sources donnees credits'],
    ['etat', 'etat/', 'État des robots', 'etat robots mise a jour'],
    ['outils', 'outils/', 'Tous les outils pour préparer', 'outils preparer']
  ];
  // Questions générales sans ville (« que mettre dans sa valise ? », « comment éviter le décalage horaire ? ») → guide du premier voyage, 15/12/2026
  var CONSEILS = [
    [/(valise|bagage|sac a dos|emporter|mettre dans|liquide|cabine|soute)/, 'premier-voyage/#bagages', 'Les bagages : quoi emporter', 'preparer/', 'Liste de préparation (valise)'],
    [/(passeport|carte d identite|papiers|visa|esta|autorisation)/, 'premier-voyage/#papiers', 'Les papiers : passeport, visa, autorisations'],
    [/(budget|economiser|pas cher|moins cher|combien coute un voyage)/, 'premier-voyage/#budget', 'Le budget du voyage'],
    [/(billet|vol |vols|avion|reserver|reservation|compagnie|low cost|escale)/, 'premier-voyage/#vol', 'Réserver son vol (ou son train)', 'trajets/', 'Comparer des trajets'],
    [/(hebergement|hotel|auberge|airbnb|logement|dormir)/, 'premier-voyage/#hebergement', 'L’hébergement'],
    [/(assurance|sante|vaccin|medicament|malade|trousse|pharmacie)/, 'assurance/', 'Assurance et santé en voyage', 'premier-voyage/#assurance', 'Assurance et santé (premier voyage)'],
    [/(argent|carte bancaire|carte bleue|retirer|distributeur|especes|change|frais bancaires|pourboire)/, 'premier-voyage/#argent', 'L’argent : carte, retraits, change', 'outils/#convertisseur', 'Convertisseur de monnaies'],
    [/(telephone|internet|esim|sim|roaming|forfait|wifi|wi fi|data)/, 'premier-voyage/#telephone', 'Téléphone et internet à l’étranger'],
    [/(aeroport|douane|securite aeroport|embarquement|enregistrement|correspondance)/, 'premier-voyage/#aeroport', 'À l’aéroport'],
    [/(decalage horaire|jet lag|jetlag|fatigue du voyage|arrivee)/, 'premier-voyage/#arrivee', 'L’arrivée (décalage horaire, premiers pas)'],
    [/(perdu|perte|vole|vol de|ambassade|consulat|urgence|probleme|annule|retard)/, 'premier-voyage/#probleme', 'En cas de problème'],
    [/(premier voyage|voyager seul|debutant|partir seul|conseils? de voyage|comment voyager)/, 'premier-voyage/', 'Guide du premier voyage']
  ];
  // Plats célèbres → ville où les goûter (onglet Manger de sa fiche) ; le reste passe par les textes du guide
  var PLATS = {
    'paella': ['Valence', 'Espagne'], 'tapas': ['Séville', 'Espagne'], 'pintxos': ['Saint-Sébastien', 'Espagne'], 'churros': ['Madrid', 'Espagne'],
    'pizza': ['Naples', 'Italie'], 'carbonara': ['Rome', 'Italie'], 'risotto': ['Milan', 'Italie'], 'pesto': ['Gênes', 'Italie'], 'lasagnes': ['Bologne', 'Italie'], 'bolognaise': ['Bologne', 'Italie'], 'gelato': ['Florence', 'Italie'], 'cannoli': ['Palerme', 'Italie'],
    'pasteis de nata': ['Lisbonne', 'Portugal'], 'pastel de nata': ['Lisbonne', 'Portugal'], 'francesinha': ['Porto', 'Portugal'], 'bacalhau': ['Lisbonne', 'Portugal'],
    'bouillabaisse': ['Marseille', 'France'], 'bouchon lyonnais': ['Lyon', 'France'], 'quenelle': ['Lyon', 'France'], 'cassoulet': ['Toulouse', 'France'], 'choucroute': ['Strasbourg', 'France'], 'crepe': ['Quimper', 'France'], 'galette': ['Rennes', 'France'], 'croissant': ['Paris', 'France'], 'macaron': ['Paris', 'France'], 'canele': ['Bordeaux', 'France'], 'socca': ['Nice', 'France'], 'salade nicoise': ['Nice', 'France'], 'fondue': ['Genève', 'Suisse'], 'raclette': ['Annecy', 'France'], 'tartiflette': ['Annecy', 'France'], 'aligot': ['Rodez', 'France'], 'kouign amann': ['Quimper', 'France'], 'calisson': ['Aix-en-Provence', 'France'],
    'moules frites': ['Bruxelles', 'Belgique'], 'gaufre': ['Bruxelles', 'Belgique'], 'waterzooi': ['Gand', 'Belgique'],
    'goulash': ['Budapest', 'Hongrie'], 'schnitzel': ['Vienne', 'Autriche'], 'sachertorte': ['Vienne', 'Autriche'], 'strudel': ['Vienne', 'Autriche'], 'currywurst': ['Berlin', 'Allemagne'], 'bretzel': ['Munich', 'Allemagne'], 'trdelnik': ['Prague', 'Tchéquie'], 'pierogi': ['Cracovie', 'Pologne'],
    'fish and chips': ['Londres', 'Royaume-Uni'], 'haggis': ['Édimbourg', 'Royaume-Uni'], 'guinness': ['Dublin', 'Irlande'],
    'moussaka': ['Athènes', 'Grèce'], 'souvlaki': ['Athènes', 'Grèce'], 'gyros': ['Athènes', 'Grèce'], 'baklava': ['Istanbul', 'Turquie'], 'kebab': ['Istanbul', 'Turquie'], 'meze': ['Beyrouth', 'Liban'], 'houmous': ['Beyrouth', 'Liban'], 'falafel': ['Tel Aviv-Yafo', 'Israël'], 'koshari': ['Le Caire', 'Égypte'],
    'tajine': ['Marrakech', 'Maroc'], 'couscous': ['Fès', 'Maroc'], 'pastilla': ['Fès', 'Maroc'], 'harira': ['Marrakech', 'Maroc'], 'brik': ['Tunis', 'Tunisie'], 'thieboudienne': ['Dakar', 'Sénégal'], 'yassa': ['Dakar', 'Sénégal'], 'bobotie': ['Le Cap', 'Afrique du Sud'],
    'sushi': ['Tokyo', 'Japon'], 'ramen': ['Tokyo', 'Japon'], 'okonomiyaki': ['Osaka', 'Japon'], 'takoyaki': ['Osaka', 'Japon'], 'tempura': ['Tokyo', 'Japon'], 'udon': ['Takamatsu', 'Japon'],
    'pho': ['Hanoï', 'Viêt Nam'], 'banh mi': ['Hô Chi Minh-Ville', 'Viêt Nam'], 'bo bun': ['Hanoï', 'Viêt Nam'], 'pad thai': ['Bangkok', 'Thaïlande'], 'tom yum': ['Bangkok', 'Thaïlande'], 'som tam': ['Bangkok', 'Thaïlande'], 'nasi goreng': ['Jakarta', 'Indonésie'], 'laksa': ['Singapour', 'Singapour'], 'chili crab': ['Singapour', 'Singapour'], 'dim sum': ['Hong Kong', 'Hong Kong'], 'canard laque': ['Pékin', 'Chine'], 'xiaolongbao': ['Shanghai', 'Chine'], 'hot pot': ['Chongqing', 'Chine'], 'kimchi': ['Séoul', 'Corée du Sud'], 'bibimbap': ['Séoul', 'Corée du Sud'], 'curry': ['Bombay', 'Inde'], 'biryani': ['Hyderabad', 'Inde'], 'masala dosa': ['Bangalore', 'Inde'],
    'tacos': ['Mexico', 'Mexique'], 'mole': ['Puebla', 'Mexique'], 'ceviche': ['Lima', 'Pérou'], 'asado': ['Buenos Aires', 'Argentine'], 'empanadas': ['Buenos Aires', 'Argentine'], 'feijoada': ['Rio de Janeiro', 'Brésil'], 'arepa': ['Caracas', 'Venezuela'], 'poutine': ['Montréal', 'Canada'], 'bagel': ['New York', 'États-Unis'], 'cheesecake': ['New York', 'États-Unis'], 'burger': ['New York', 'États-Unis'], 'gumbo': ['La Nouvelle-Orléans', 'États-Unis'], 'barbecue': ['Austin', 'États-Unis'], 'clam chowder': ['Boston', 'États-Unis'], 'cubano': ['Miami', 'États-Unis']
  };

  /* ---------- Données chargées à la demande ---------- */
  var villes = null, parNom = null, pays = null, aeroports = null, reponses = null, celebres = {}, mots = {}, enCours = null;
  function charger() {
    if (enCours) return enCours;
    enCours = Promise.all([
      fetch(root + 'static/index.json').then(function (r) { return r.json(); }),
      fetch(root + 'static/recherche.json').then(function (r) { return r.ok ? r.json() : {}; }).catch(function () { return {}; })
    ]).then(function (x) {
      var EXTRA = { 'hanga-roa-cl': ' | ile de paques | ile paques | rapa nui', 'santiago-de-compostela-es': ' | compostelle | saint jacques de compostelle' };  // 02/01/2027 : lieux connus sous un autre nom que leur ville
      villes = x[0].map(function (r, i) { return { i: i, n: r[0], s: r[1], p: r[2], pop: r[3] + (r[5] ? 1e10 : 0), k: norm(r[0] + ' ' + r[4] + (EXTRA[r[1]] || '')), kn: norm(r[0]) }; });
      parNom = {}; villes.forEach(function (v) { if (!parNom[v.kn] || parNom[v.kn].pop < v.pop) parNom[v.kn] = v; });
      pays = (x[1].pays || []).map(function (p) { return { c: p[0], n: p[1], capitale: p[3] || '', k: norm([p[1]].concat(p[2] || []).join(' | ')), noms: [p[1]].concat(p[2] || []).map(norm) }; });
      return true;
    });
    enCours.catch(function () { enCours = null; });
    return enCours;
  }
  function chargerAeroports() {
    if (aeroports) return Promise.resolve(aeroports);
    return fetch(root + 'liens-aeroports.json').then(function (r) { return r.ok ? r.json() : {}; }).catch(function () { return {}; }).then(function (a) { aeroports = a; return a; });
  }
  function chargerReponses() {
    if (reponses) return Promise.resolve(reponses);
    return fetch(root + 'static/reponses.json').then(function (r) { return r.ok ? r.json() : []; }).catch(function () { return []; }).then(function (l) { reponses = l || []; return reponses; });
  }
  function fichier(cache, dossier, cle) {
    if (cache[cle]) return Promise.resolve(cache[cle]);
    return lireJson(root + 'static/' + dossier + '/' + cle + '.json.gz').catch(function () { return dossier === 'mots' ? {} : []; }).then(function (l) { cache[cle] = l; return l; });
  }

  /* ---------- Analyse de ce qui est tapé ---------- */
  function estQuestion(v) {
    var n = norm(v), m = n.split(' ').filter(Boolean);
    return /\?\s*$/.test(v) || /^(quel|quelle|quels|quelles|comment|combien|pourquoi|ou |faut|est ce|y a t|peut on|puis je|que |qu est|qui |quand|dois je|a quelle|meilleur|meilleure)/.test(n) || m.length >= 4;
  }
  // 29/12/2026 : mots courants qui sont aussi des noms de villes une fois les accents ôtés (« taux de change du yen » → Changé,
  // en France) : la ville n'est retenue que si elle est écrite telle quelle, accents compris
  var COURANTS = { change: 1, taux: 1, mois: 1, jour: 1, jours: 1, prix: 1, temps: 1, semaine: 1, hier: 1, demain: 1, avant: 1, apres: 1, centre: 1, plage: 1, ville: 1, gare: 1, port: 1, pont: 1, marche: 1, eglise: 1, musee: 1, parc: 1 };
  function villeDans(n, brut) {  // la ville la plus longue citée dans le texte (« où manger à Lyon » → Lyon)
    var m = n.split(' '), best = null, lg = 0, b_ = (brut || '').toLowerCase();
    for (var i = 0; i < m.length; i++) for (var l = Math.min(5, m.length - i); l >= 1; l--) {
      var g = m.slice(i, i + l).join(' ');
      if (l === 1 && (VIDES[g] || g.length < 3)) continue;
      var v = parNom[g]; if (v && l === 1 && COURANTS[g] && b_.indexOf(v.n.toLowerCase()) < 0) v = null;
      if (v && (l > lg || (l === lg && v.pop > best.pop))) { best = v; lg = l; break; }
    }
    return best;
  }
  function paysDans(n) {
    var t = ' ' + n + ' ', best = null, lg = 0;
    pays.forEach(function (p) { p.noms.forEach(function (x) { if (x.length >= 4 && x.length > lg && t.indexOf(' ' + x + ' ') > -1) { best = p; lg = x.length; } }); });
    return best;
  }
  function cherche(texte) {
    var n = norm(texte), groupes = [], question = estQuestion(texte);
    var mots_ = n.split(' ').filter(function (m) { return m && !VIDES[m]; });
    var add = function (g, items) { if (items.length) groupes.push([g, items]); };
    var vc = villeDans(n, texte), pc = paysDans(n);
    // 1. Question : la boîte à questions répond (et propose l'IA)
    var q = { t: 'question', label: '💬 ' + (question ? 'Réponse du guide' : 'Poser la question') + ' : « ' + texte.trim() + ' »', sub: vc ? vc.n + ' · ' + vc.p : 'données du guide, puis l’IA si besoin' };
    if (question) add('Votre question', [q]);
    // 2. Rubrique d'une ville citée (« manger Lyon », « visa Japon ») : ouverture directe de la bonne section
    var rub = [], t = ' ' + n + ' ';
    if (vc || pc) {
      var cible = vc || (pc && parNom[norm(pc.capitale || '')]) || null;
      RUBRIQUES.forEach(function (r) {
        if (rub.length < 3 && r[0].test(t)) {
          if (vc) rub.push({ t: 'lien', href: root + 'villes/' + vc.s + '/#' + r[2], label: vc.n + ' › ' + r[3], sub: vc.p, onglet: r[1] });
          else if (pc && PAYS_ANC[r[2]]) rub.push({ t: 'lien', href: root + 'pays/' + pc.c + '/#' + PAYS_ANC[r[2]], label: pc.n + ' › ' + r[3], sub: 'fiche du pays' });
          else if (pc && cible) rub.push({ t: 'lien', href: root + 'villes/' + cible.s + '/#' + r[2], label: cible.n + ' (capitale) › ' + r[3], sub: pc.n });
          else if (pc) rub.push({ t: 'lien', href: root + 'pays/' + pc.c + '/', label: pc.n + ' › ' + r[3], sub: 'fiche du pays' });
        }
      });
    }
    // 15/12/2026 : le nom d'une ville seul (« Londres ») propose aussi ses rubriques les plus demandées (« Londres › Budget »)
    var rubVille = [];  // affichées APRÈS la ville elle-même (la première suggestion reste la fiche, touche Entrée)
    if (vc && !rub.length && !question && norm(vc.n) === (mots_.join(' ') || n)) {
      [['faire', 'itineraires', 'Que voir, itinéraires'], ['manger', 'manger', 'Où manger'], ['meteo', 'quand-partir', 'Météo et quand partir'],
        ['pratique', 'budget', 'Budget et monnaie'], ['pratique', 'arriver', 'Depuis l’aéroport']].forEach(function (r) {
        rubVille.push({ t: 'lien', href: root + 'villes/' + vc.s + '/#' + r[1], label: vc.n + ' › ' + r[2], sub: vc.p, onglet: r[0] });
      });
    }
    // 31/12/2026 : « pizza Lyon », « ramen Paris » (une cuisine + une ville, sans question) : la boîte répond avec les
    // restaurants de cette cuisine dans la fiche (questions.js, cuisineQ)
    var cu = vc && !question && !/ nouvel an /.test(t) && t.match(/ (pizzas?|pizzerias?|sushis?|ramens?|kebabs?|burgers?|crepes?|creperies?|tapas|tacos|italiens?|japonais|chinois|indiens?|thais?|vietnamiens?|libanais|coreens?|marocains?|grecs?|portugais|mexicains?|couscous|falafels?|fruits de mer|pho|curry) /);
    if (cu) rub.unshift({ t: 'question', q: (/^(pizza|sushi|ramen|kebab|burger|crepe|creperie|tapas|tacos|couscous|falafel|fruits de mer|pho|curry)/.test(cu[1]) ? cu[1] : 'restaurant ' + cu[1]) + ' à ' + vc.n, label: '🍽️ ' + cu[1].charAt(0).toUpperCase() + cu[1].slice(1) + ' à ' + vc.n, sub: vc.p + ' · restaurants de la fiche, les plus proches' });
    // 01/01/2027 : « train de nuit Paris », « consigne Lyon » (sans question) : la boîte répond (trains de nuit, consignes à bagages)
    if (vc && !question && / (trains? de nuit|night ?trains?|nightjet|euronight|couchettes?) /.test(t)) rub.unshift({ t: 'question', q: 'train de nuit à ' + vc.n, label: '🚆 Trains de nuit à ' + vc.n, sub: vc.p + ' · lignes OpenStreetMap' });
    // 01/01/2027 (2e séance) : « ramadan Marrakech », « week-end Riyad » → la boîte (dates du ramadan, jours de repos du pays)
    // 01/01/2027 (3e séance) : « nouvel an chinois Pékin », « Têt Hanoï » → la boîte (date de l'année et usages)
    if (vc && !question && / (nouvel an (chinois|lunaire|vietnamien|coreen)|fete du printemps|tet|seollal|imlek) /.test(t)) rub.unshift({ t: 'question', q: 'nouvel an lunaire à ' + vc.n, label: '🧧 Nouvel An lunaire à ' + vc.n, sub: vc.p + ' · date et usages pour le voyageur' });
    if (vc && !question && / (ramadan|ramadhan|ramazan|iftar|aid el fitr) /.test(t)) rub.unshift({ t: 'question', q: 'ramadan à ' + vc.n, label: '🌙 Ramadan à ' + vc.n, sub: vc.p + ' · dates et usages pour le voyageur' });
    if (vc && !question && / (golden week|semaine d or|songkran|pi mai|thingyan|choul chnam) /.test(t)) rub.unshift({ t: 'question', q: t.match(/ (golden week|semaine d or|songkran|pi mai|thingyan|choul chnam) /)[1] + ' à ' + vc.n, label: '🎌 ' + t.match(/ (golden week|semaine d or|songkran|pi mai|thingyan|choul chnam) /)[1].replace(/^./, function (c) { return c.toUpperCase(); }) + ' à ' + vc.n, sub: vc.p + ' · dates et conseils pour le voyageur' });  // 01/01/2027 (3e séance)
    if (vc && !question && / (shabbat|chabbat|sabbat) /.test(t)) rub.unshift({ t: 'question', q: 'shabbat à ' + vc.n, label: '🕯️ Shabbat à ' + vc.n, sub: vc.p + ' · transports et commerces' });  // 01/01/2027 (3e séance)
    if (vc && !question && / (week ?ends?|jours? de repos|repos hebdomadaire) /.test(t)) rub.unshift({ t: 'question', q: 'quels jours est le week-end à ' + vc.n + ' ?', label: '📅 Week-end à ' + vc.n, sub: vc.p + ' · jours de repos du pays' });
    if (vc && !question && / (consignes?|bagages?|casiers?|valises?|luggage) /.test(t)) rub.unshift({ t: 'question', q: 'consigne à bagages à ' + vc.n, label: '🧳 Consignes à bagages à ' + vc.n, sub: vc.p + ' · les plus proches du centre' });
    // 01/01/2027 (5e séance) : « arrivée Lisbonne », « premier jour Lisbonne » → la boîte (l'essentiel pour commencer)
    if (vc && !question && / (premier jour|premiere journee|arrivee|arriver|viens d arriver|par quoi commencer) /.test(t) && !/ (aeroport|nuit|23 h|minuit) /.test(t)) rub.unshift({ t: 'question', q: 'je viens d’arriver à ' + vc.n + ', par quoi commencer ?', label: '👋 Premier jour à ' + vc.n, sub: vc.p + ' · argent, urgences, transports, premiers lieux' });
    // 01/01/2027 (séance de 19 h 15) : « distributeur Tokyo », « bureau de change Lisbonne » → la boîte (OpenStreetMap)
    if (vc && !question && / (distributeurs?|dab|atm|retirer de l argent|bureaux? de change) /.test(t)) rub.unshift({ t: 'question', q: (/ bureaux? de change /.test(t) ? 'bureau de change à ' : 'où retirer de l’argent à ') + vc.n + ' ?', label: (/ bureaux? de change /.test(t) ? '💱 Bureaux de change à ' : '🏧 Distributeurs de billets à ') + vc.n, sub: vc.p + ' · les plus proches du centre' });
    // 01/01/2027 (22 h) : « espèces Tokyo », « carte bancaire Lisbonne » → la boîte (Banque mondiale, Global Findex)
    if (vc && !question && / (especes|cash|liquide|carte bancaire|carte bleue|payer par carte|paiement par carte|sans contact) /.test(t)) rub.unshift({ t: 'question', q: 'faut-il des espèces à ' + vc.n + ' ?', label: '💳 Espèces ou carte à ' + vc.n, sub: vc.p + ' · part des paiements par carte, distributeurs' });
    // 01/01/2027 (séance de 19 h 15) : « pass transport Lisbonne », « ticket journée Prague » → la boîte (prix du guide, calcul)
    if (vc && !question && / (pass|passe|ticket|billet|carte) (de )?(transports?|metro|bus|tram|journee|touristique|24 ?h|48 ?h|72 ?h) /.test(t)) rub.unshift({ t: 'question', q: 'pass de transport à ' + vc.n + ', ça vaut le coup ?', label: '🎫 Pass de transport à ' + vc.n, sub: vc.p + ' · prix du guide, à partir de combien de trajets' });
    // 01/01/2027 (séance du soir) : « dernier jour Lisbonne », « départ Lisbonne » → la boîte (bagages, aéroport, derniers achats)
    if (vc && !question && / (dernier jour|derniere journee|jour du depart|depart|je pars|check out) /.test(t) && !/ (premier|arrivee|train de nuit|trains? de nuit) /.test(t)) rub.unshift({ t: 'question', q: 'dernier jour à ' + vc.n + ' avant le départ, que faire ?', label: '🧳 Dernier jour à ' + vc.n, sub: vc.p + ' · bagages, aéroport, derniers achats' });
    // 02/01/2027 : « cimetière Paris », « tombe Vienne », « qui est enterré à Prague » → la boîte (Wikidata, lieu de sépulture)
    if (vc && !question && / (cimetieres?|tombes?|tombeaux?|enterres?|enterrees?|inhumes?|necropoles?|mausolees?|sepultures?|lieux? de memoire) /.test(t)) rub.unshift({ t: 'question', q: 'qui est enterré à ' + vc.n + ' ?', label: '🪦 Cimetières et lieux de mémoire à ' + vc.n, sub: vc.p + ' · personnalités qui y reposent' });
    // 02/01/2027 (séance de 9 h 15) : « pâques Séville », « semaine sainte Antigua » → la boîte (dates calculées, jours fériés)
    if (vc && !question && / (paques|semaine sainte|semana santa|settimana santa|easter|vendredi saint) /.test(t) && !/ ile de paques /.test(t)) rub.unshift({ t: 'question', q: 'quand est Pâques à ' + vc.n + ' ?', label: '🕯️ Pâques et Semaine sainte à ' + vc.n, sub: vc.p + ' · dates et jours fériés' });
    // 02/01/2027 (séance de 10 h 30) : « pèlerinage Lourdes », « Compostelle année sainte », « kumbh mela Nashik » → la boîte
    if (vc && !question && / (pelerinage\S*|pelerin\S*|kumbh|simhastha|annee sainte|jacquaire|camino) /.test(t)) rub.unshift({ t: 'question', q: 'quand a lieu le pèlerinage à ' + vc.n + ' ?', label: '🙏 Pèlerinages à ' + vc.n, sub: vc.p + ' · dates et affluence' });
    // 02/01/2027 (séance de 9 h 15) : « tabaski Dakar », « aïd al-adha Istanbul » → la boîte (dates du calendrier hégirien)
    if (vc && !question && / (tabaski|aid al adha|aid el adha|aid el kebir|eid al adha|kurban|hajj) /.test(t)) rub.unshift({ t: 'question', q: 'quand est l’Aïd al-Adha à ' + vc.n + ' ?', label: '🐑 Aïd al-Adha et hajj à ' + vc.n, sub: vc.p + ' · dates et jours fériés' });
    // 02/01/2027 (séance de 9 h 15) : « carnaval Rio », « mardi gras La Nouvelle-Orléans » → la boîte (jours gras calculés)
    if (vc && !question && / (carnaval|carnival|karneval|fasching|fasnacht|carnevale|mardi gras) /.test(t)) rub.unshift({ t: 'question', q: 'quand est le carnaval à ' + vc.n + ' ?', label: '🎭 Carnaval à ' + vc.n, sub: vc.p + ' · dates des jours gras' });
    // 02/01/2027 (séance de 12 h 15) : « musée gratuit Londres », « gratuit Rome » → la boîte (lieux gratuits OpenStreetMap et gratuités du pays)
    if (vc && !question && / (gratuite?s?|gratuitement|free|entree libre) /.test(t) && / (musees?|visites?|monuments?|expos?|expositions?|galeries?|a voir|a faire|sorties?|museums?) /.test(t)) rub.unshift({ t: 'question', q: 'quels musées sont gratuits à ' + vc.n + ' ?', label: '🎟️ Musées et visites gratuits à ' + vc.n, sub: vc.p + ' · OpenStreetMap et gratuités du pays' });
    // 02/01/2027 (séance de 12 h 15) : « magasins dimanche Munich », « shopping dimanche Vienne » → la boîte (commerces ouverts le dimanche)
    if (vc && !question && / dimanche /.test(t) && / (magasins?|commerces?|boutiques?|shopping|courses|supermarches?) /.test(t)) rub.unshift({ t: 'question', q: 'les magasins sont-ils ouverts le dimanche à ' + vc.n + ' ?', label: '🛍️ Magasins ouverts le dimanche à ' + vc.n, sub: vc.p + ' · horaires OpenStreetMap et règle du pays' });
    // 02/01/2027 (séance de 7 h 15) : « soldes Paris » → la boîte (dates officielles)
    if (vc && !question && / (soldes|black friday) /.test(t)) rub.unshift({ t: 'question', q: 'quand sont les soldes à ' + vc.n + ' ?', label: '🛍️ Soldes à ' + vc.n, sub: vc.p + ' · dates officielles' });
    // 02/01/2027 (séance de 7 h 15) : « ski Grenoble », « station de ski Innsbruck » → la boîte (stations OpenStreetMap de la fiche et des alentours)
    if (vc && !question && / (ski|skier|stations? de ski|sports? d hiver|snowboard) /.test(t)) rub.unshift({ t: 'question', q: 'stations de ski près de ' + vc.n + ' ?', label: '⛷️ Stations de ski autour de ' + vc.n, sub: vc.p + ' · domaines skiables proches' });
    // 02/01/2027 (séance de 7 h 15) : « marché de Noël Strasbourg », « weihnachtsmarkt Vienne » → la boîte (marchés de la fiche, date de l'Avent)
    if (vc && !question && / (marches? de noel|noel|weihnachtsmarkt|christkindlmarkt|christmas market|mercatini|kerstmarkt) /.test(t) && / (marches?|markt|market|mercatini|kerstmarkt) /.test(t)) rub.unshift({ t: 'question', q: 'marché de Noël à ' + vc.n + ' ?', label: '🎄 Marchés de Noël à ' + vc.n, sub: vc.p + ' · dates et marchés de la fiche' });
    // 02/01/2027 : « tournage Paris », « films tournés à Dubrovnik » → la boîte (Wikidata, lieu de tournage)
    if (vc && !question && / (tournages?|tourne|tournes|tournee|tournees|filme|filmes|films? cultes?|decors? de films?) /.test(t)) rub.unshift({ t: 'question', q: 'quels films ont été tournés à ' + vc.n + ' ?', label: '🎬 Lieux de tournage à ' + vc.n, sub: vc.p + ' · films et séries tournés ici' });
    // 02/01/2027 : « laverie Lisbonne », « lessive Tokyo » → la boîte (OpenStreetMap)
    if (vc && !question && / (laveries?|laundromat|laundry|lavomatic|pressings?|lessive) /.test(t)) rub.unshift({ t: 'question', q: 'où faire une lessive à ' + vc.n + ' ?', label: '🧺 Laveries à ' + vc.n, sub: vc.p + ' · laveries et pressings les plus proches' });
    // 02/01/2027 : « réparer vélo Lyon », « crevaison Lyon » → la boîte (OpenStreetMap)
    if (vc && !question && / (reparer (mon |un )?velo|reparation velo|crevaison|atelier velo|velociste|bike repair) /.test(t)) rub.unshift({ t: 'question', q: 'où réparer mon vélo à ' + vc.n + ' ?', label: '🔧 Réparer un vélo à ' + vc.n, sub: vc.p + ' · stations en libre-service, ateliers' });
    // 02/01/2027 : « prix café Tokyo », « prix bière Prague » → la boîte (estimation + prix cités par Wikivoyage)
    var pxm = t.match(/ (?:prix|cout|combien) (?:d un |d une |du |de la |des |de |d )?(cafe|biere|repas|menu|sandwich|glace|taxi|chambre|nuit|dortoir|verre de vin) /);
    if (vc && !question && pxm) rub.unshift({ t: 'question', q: 'combien coûte ' + ({ cafe: 'un café', biere: 'une bière', repas: 'un repas', menu: 'un menu', sandwich: 'un sandwich', glace: 'une glace', taxi: 'un taxi', chambre: 'une chambre', nuit: 'une nuit d’hôtel', dortoir: 'un lit en dortoir', 'verre de vin': 'un verre de vin' }[pxm[1]]) + ' à ' + vc.n + ' ?', label: '💶 Prix ' + ({ cafe: 'd’un café', biere: 'd’une bière', repas: 'd’un repas', menu: 'd’un menu', sandwich: 'd’un sandwich', glace: 'd’une glace', taxi: 'd’un taxi', chambre: 'd’une chambre', nuit: 'd’une nuit', dortoir: 'd’un dortoir', 'verre de vin': 'd’un verre de vin' }[pxm[1]]) + ' à ' + vc.n, sub: vc.p + ' · estimation et prix cités par le guide' });
    add('Aller directement à', rub);
    // 3. Villes : début du nom ou d'un mot, puis fautes de frappe
    var vl = [], tq = mots_.join(' ') || n;
    if (tq.length >= 2 && !question) {
      for (var i = 0; i < villes.length && vl.length < 40; i++) { var k = villes[i].k; if (k.indexOf(tq) === 0 || k.indexOf(' ' + tq) > -1) vl.push(villes[i]); }
      vl.sort(function (a, b) { return (a.kn.indexOf(tq) === 0 ? 0 : 1) - (b.kn.indexOf(tq) === 0 ? 0 : 1) || b.pop - a.pop; });
      if (vl.length < 3 && tq.length >= 4 && !PLATS[tq] && !(pc && pc.noms.indexOf(tq) > -1) && !OUTILS.some(function (o) { return o[0] === tq; })) {  // « Barcelonne », « Lisbone », « Pragues »
        var max = tq.length >= 8 ? 2 : 1, proches = [];
        villes.forEach(function (v) { if (v.pop < 20000 && v.pop < 1e10) return; var d = dist(tq, v.kn.slice(0, tq.length + 1), max), d2 = d > max ? dist(tq, v.kn, max) : d; if (Math.min(d, d2) <= max && vl.indexOf(v) < 0) proches.push([Math.min(d, d2), v]); });
        proches.sort(function (a, b) { return a[0] - b[0] || b[1].pop - a[1].pop; });
        vl = vl.concat(proches.slice(0, 5).map(function (x) { x[1].faute = 1; return x[1]; }));
      }
    } else if (vc && !rub.length) vl = [vc];
    add('Villes', vl.slice(0, question ? 2 : 6).map(function (v) { return { t: 'lien', href: root + 'villes/' + v.s + '/', label: (v.faute ? 'Vouliez-vous dire ' : '') + v.n, sub: v.p }; }));
    if (rubVille.length) add('Rubriques de ' + vc.n, rubVille);
    // 4. Pays
    var pl = [];
    if (tq.length >= 3) pays.forEach(function (p) { if (pl.length < 3 && (p.k.indexOf(tq) === 0 || p.k.indexOf('| ' + tq) > -1 || p.k.indexOf(' ' + tq) > -1)) pl.push(p); });
    if (pc && pl.indexOf(pc) < 0) pl.unshift(pc);
    if (!pl.length && tq.length >= 5) pays.forEach(function (p) { if (pl.length < 2 && p.noms.some(function (x) { return dist(tq, x, 2) <= (tq.length > 7 ? 2 : 1); })) pl.push(p); });
    add('Pays', pl.slice(0, 3).map(function (p) { return { t: 'lien', href: root + 'pays/' + p.c + '/', label: p.n, sub: 'villes, visa, monnaie, climat' }; }));
    // un nom de pays tapé tel quel (« Japon ») : le pays passe avant les villes qui portent un nom voisin (Japonvar)
    if (pc && pc.noms.indexOf(tq) > -1) { var gi = -1, gv = -1; groupes.forEach(function (g, j) { if (g[0] === 'Pays') gi = j; if (g[0] === 'Villes') gv = j; }); if (gi > -1 && gv > -1 && gv < gi) groupes.splice(gv, 0, groupes.splice(gi, 1)[0]); }
    // 5. Plats
    var pt = [];
    Object.keys(PLATS).forEach(function (p) { if (pt.length < 2 && (t.indexOf(' ' + p) > -1 || (tq.length >= 4 && p.indexOf(tq) === 0))) { var v = parNom[norm(PLATS[p][0])]; if (v) pt.push({ t: 'lien', href: root + 'villes/' + v.s + '/#onglet-manger', label: '🍽️ ' + p.charAt(0).toUpperCase() + p.slice(1) + ' : à goûter à ' + v.n, sub: v.p + ' · où manger' }); } });
    add('Plats', pt);
    // 6. Mois et envies
    var me = [], mi = -1;
    MOIS.forEach(function (m, j) { if (t.indexOf(' ' + m + ' ') > -1 || (tq.length >= 3 && m.indexOf(tq) === 0)) mi = j; });
    var env = null; ENVIES.forEach(function (e) { if (!env && e[0].test(t)) env = e; });
    if (mi > -1 && !vc) me.push({ t: 'lien', href: root + 'ou-partir/?mois=' + mi + (env ? '&envie=' + env[1] : '') + '&auto=1', label: '📅 Où partir en ' + MOIS_AFF[mi] + (env ? ' (' + env[1] + ')' : '') + ' ?', sub: 'les meilleures villes pour ce mois' });
    if (env && !vc && mi < 0) me.push({ t: 'lien', href: root + 'ou-partir/?envie=' + env[1] + '&auto=1', label: env[2], sub: 'idées de destinations' });
    add('Idées de voyage', me);
    // 6 bis. Conseils généraux (question sans ville ni pays)
    var cl = [];
    if (!vc && !pc) CONSEILS.forEach(function (c) { if (cl.length < 3 && c[0].test(t)) { cl.push({ t: 'lien', href: root + c[1], label: '🧭 ' + c[2], sub: 'conseils du guide' }); if (c[3] && cl.length < 3) cl.push({ t: 'lien', href: root + c[3], label: '🧰 ' + c[4], sub: 'outil du guide' }); } });
    add('Conseils de voyage', cl);
    // 7. Outils et pages du site
    var ol = [];
    if (tq.length >= 3) OUTILS.forEach(function (o) { if (ol.length < 2 && (o[0].indexOf(tq) === 0 || (' ' + o[3] + ' ').indexOf(' ' + tq) > -1)) ol.push({ t: 'lien', href: o[1].charAt(0) === '#' ? root + o[1] : root + o[1], label: '🧰 ' + o[2], sub: 'outil du guide' }); });
    add('Outils', ol);
    // 8. Toujours une issue : la question (si ce n'est pas déjà fait)
    if (!question) add('Autre chose ?', [q]);
    return groupes;
  }
  // Compléments asynchrones : aéroport (code), lieux célèbres, textes du guide, réponses vérifiées
  function complements(texte) {
    var n = norm(texte), mots_ = n.split(' ').filter(function (m) { return m.length >= 2 && !VIDES[m]; }), p = [];
    var code = (texte.match(/\b([A-Za-z]{3})\b/g) || []).filter(function (c) { return texte.trim().length === 3 || c === c.toUpperCase(); });
    if (code.length) p.push(chargerAeroports().then(function (a) {
      return ['Aéroports', code.map(function (c) { var x = a[c.toUpperCase()]; return x ? { t: 'lien', href: root + 'villes/' + x[0] + '/#arriver', label: '✈️ ' + c.toUpperCase() + ' : aéroport de ' + x[1], sub: x[2] + ' · venir depuis l’aéroport' } : null; }).filter(Boolean)];
    }));
    if (mots_.length) {
      // textes : seulement les mots qui ne sont ni une ville, ni un pays, ni un mois, ni un mot de question
      var m0 = mots_[0].slice(0, 2), mm = mots_.filter(function (m) { return m.length >= 4 && !parNom[m] && MOIS.indexOf(m) < 0 && !pays.some(function (p) { return p.noms.indexOf(m) > -1; }) && !/^(temps|meteo|visa|monnaie|prix|jours?|plage|hotel|autour|quel|quoi)$/.test(m); });
      if (estQuestion(texte) && villeDans(n, texte)) mm = [];
      p.push(fichier(celebres, 'celebres', m0).then(function (l) {
        var tq = mots_.join(' '), r = [];
        (l || []).forEach(function (x) { if (r.length < 4 && norm(x[0]).replace(/^(le|la|les|l) /, '').indexOf(tq) === 0) r.push(x); });
        if (!r.length && mots_.length > 1) (l || []).forEach(function (x) { var k = norm(x[0] + ' ' + x[2]); if (r.length < 3 && mots_.every(function (m) { return k.indexOf(m) > -1; })) r.push(x); });
        return ['Lieux et monuments', r.map(function (x) { return { t: 'question', q: x[0] + (x[2] ? ' à ' + x[2] : ''), label: '📍 ' + x[0], sub: x[2] + ' · hauteur, date, fréquentation, photo' }; })];
      }));
      if (mm.length && mm.length === mots_.filter(function (m) { return m.length >= 4; }).length || mm.length === 1) p.push(Promise.all(mm.slice(0, 3).map(function (m) { return fichier(mots, 'mots', m.slice(0, 2)).then(function (d) { return d[m] || d[m.replace(/s$/, '')] || null; }); })).then(function (ls) {
        ls = ls.filter(Boolean); if (!ls.length) return ['', []];
        // plusieurs mots : les villes dont le texte les contient tous ; sinon rien (pas de résultat au hasard)
        var compte = {}; ls.forEach(function (l) { l.forEach(function (id, rang) { compte[id] = (compte[id] || 0) + 10 - rang / 10; }); });
        var ids = Object.keys(compte).filter(function (id) { return ls.length === 1 || compte[id] > (ls.length - 1) * 10; }).sort(function (a, b) { return compte[b] - compte[a]; }).slice(0, 4);
        return ['Dans les textes du guide', ids.map(function (id) { var v = villes[+id]; return v ? { t: 'lien', href: root + 'villes/' + v.s + '/', label: '📖 ' + v.n + ' : « ' + mm.join(' ') + ' »', sub: v.p + ' · mentionné dans la fiche' } : null; }).filter(Boolean)];
      }));
    }
    if (mots_.length >= 2) p.push(chargerReponses().then(function (l) {
      var r = (l || []).filter(function (x) { var k = norm(x.q); return mots_.filter(function (m) { return m.length > 2; }).every(function (m) { return k.indexOf(m) > -1; }); }).slice(0, 2);
      return ['Réponses vérifiées', r.map(function (x) { return { t: 'question', q: x.q, label: '✔️ ' + x.q, sub: 'réponse vérifiée du guide' }; })];
    }));
    return Promise.all(p.map(function (x) { return x.catch(function () { return ['', []]; }); }));
  }

  /* ---------- Panneau de question (pages sans boîte à questions) ---------- */
  function boiteQuestions() {
    var b = document.querySelector('.questions .q-input');
    if (b && b.offsetParent !== null) return b.closest('.questions');
    var p = document.getElementById('rch-panneau');
    if (!p) {
      document.body.insertAdjacentHTML('beforeend', '<div class="rch-panneau" id="rch-panneau" role="dialog" aria-modal="false" aria-label="Question au guide"><div class="rch-in">'
        + '<button type="button" class="rch-fermer" aria-label="Fermer">✕</button>'
        + '<section class="questions" aria-label="Question au guide"><h2>Posez votre question</h2><form class="q-form" onsubmit="return false"><label for="rch-question" class="vh">Votre question</label>'
        + '<input id="rch-question" class="q-input" type="text" autocomplete="off" placeholder="Par exemple : que faire à Prague en 2 jours ?"><button type="submit" class="q-btn">Demander</button></form>'
        + '<div class="q-sugg"></div><div class="q-rep" aria-live="polite"></div></section></div></div>');
      p = document.getElementById('rch-panneau');
      p.querySelector('.rch-fermer').addEventListener('click', function () { p.classList.remove('ouvert'); });
      document.addEventListener('keydown', function (e) { if (e.key === 'Escape') p.classList.remove('ouvert'); });
      if (window.DME_initQuestions) window.DME_initQuestions(p.querySelector('.questions'));
    }
    p.classList.add('ouvert');
    return p.querySelector('.questions');
  }
  /* 29/12/2026 (vitesse) : questions.js n'est plus écrit dans les pages sans boîte à questions ; chargé à la demande */
  var attenteQ = null;
  function chargerQuestions(cb) {
    if (window.DME_initQuestions) return cb && cb();
    if (!attenteQ) {
      attenteQ = [];
      var sc = document.createElement('script'); sc.src = root + 'static/questions.js';
      sc.onload = sc.onerror = function () { var l = attenteQ; attenteQ = null; l.forEach(function (f) { f(); }); };
      document.head.appendChild(sc);
    }
    if (cb) attenteQ.push(cb);
  }
  window.DME_chargerQuestions = chargerQuestions;
  function poser(texte) {
    if (!window.DME_initQuestions && !poser.essaye) { poser.essaye = 1; chargerQuestions(function () { poser(texte); }); return; }
    memoriser(texte, '');
    var b = boiteQuestions(), i = b && b.querySelector('.q-input'); if (!i) return;
    i.value = texte.trim();
    var f = i.form || i.closest('form');
    if (!b.closest('.rch-panneau')) b.scrollIntoView({ behavior: 'smooth', block: 'center' });
    if (f && f.requestSubmit) f.requestSubmit(); else if (f) f.dispatchEvent(new Event('submit', { cancelable: true }));
  }
  // Pour la boîte à questions (questions.js) : liens du guide pour une question générale sans ville
  window.DME_conseilsPour = function (texte) {
    var t = ' ' + norm(texte) + ' ', h = [];
    CONSEILS.forEach(function (c) { if (h.length < 4 && c[0].test(t)) { h.push('<li><a href="' + E(root + c[1]) + '">' + E(c[2]) + '</a></li>'); if (c[3]) h.push('<li><a href="' + E(root + c[3]) + '">' + E(c[4]) + '</a></li>'); } });
    return h.length ? '<ul>' + h.join('') + '</ul>' : '';
  };
  window.DME_chercherPartout = function (texte) {
    var q = document.getElementById('q'), top = document.querySelector('.top');
    if (q) {
      if (top) top.classList.add('cherche-ouverte');
      q.value = texte; window.scrollTo({ top: 0 }); q.focus(); q.dispatchEvent(new Event('input'));
    } else poser(texte);
  };
  window.DME_poser = poser;

  /* ---------- Dernières recherches (sur cet appareil seulement) ---------- */
  function recentes() { try { return JSON.parse(localStorage.getItem('dme-recherches') || '[]'); } catch (e) { return []; } }
  function memoriser(texte, href) {
    texte = (texte || '').trim(); if (texte.length < 2) return;
    try { var l = recentes().filter(function (x) { return x[0] !== texte; }); l.unshift([texte, href || '']); localStorage.setItem('dme-recherches', JSON.stringify(l.slice(0, 8))); } catch (e) {}
  }

  /* ---------- Liste de suggestions attachée à un champ ---------- */
  function attacher(input, liste, options) {
    options = options || {};
    var act = -1, items = [], jeton = 0, minut = null;
    function rendre(groupes) {
      items = []; var h = '';
      groupes.forEach(function (g) {
        if (!g[1].length) return;
        h += '<li class="rch-g" role="presentation">' + E(g[0]) + '</li>';
        g[1].forEach(function (x) { items.push(x); var i = items.length - 1; h += '<li role="option"><a id="rch-' + i + '" data-i="' + i + '" href="' + E(x.href || '#question') + '"' + (x.t === 'question' ? ' data-question="1"' : '') + '>' + E(x.label) + (x.sub ? '<span>' + E(x.sub) + '</span>' : '') + '</a></li>'; });
      });
      liste.innerHTML = h; act = -1;
    }
    function vide() {
      var r = recentes(), g = [];
      if (r.length) g.push(['Vos dernières recherches', r.slice(0, 5).map(function (x) { return x[1] ? { t: 'lien', href: x[1], label: '🕘 ' + x[0] } : { t: 'question', q: x[0], label: '🕘 ' + x[0] }; })]);
      var m = new Date().getMonth();
      g.push(['Exemples', [{ t: 'question', q: 'Que faire à Prague en 2 jours ?', label: 'Que faire à Prague en 2 jours ?' }, { t: 'question', q: 'Faut-il un visa pour le Japon ?', label: 'Faut-il un visa pour le Japon ?' },
        { t: 'lien', href: root + 'ou-partir/?mois=' + m + '&auto=1', label: '📅 Où partir en ' + MOIS_AFF[m] + ' ?' }, { t: 'question', q: 'Où manger à Lyon ?', label: 'Où manger à Lyon ?' }]]);
      rendre(g);
    }
    function lancer() {
      var v = input.value, n = norm(v), j = ++jeton;
      if (n.length < 2) { if (options.vide !== false && document.activeElement === input) vide(); else liste.innerHTML = ''; return; }
      charger().then(function () {
        if (j !== jeton) return;
        var g = cherche(v); rendre(g);
        complements(v).then(function (plus) {
          if (j !== jeton) return;
          // les compléments se placent avant « Autre chose ? » (toujours en dernier)
          var fin = g.length && g[g.length - 1][0] === 'Autre chose ?' ? g.pop() : null;
          plus.forEach(function (x) { if (x[1] && x[1].length) g.push(x); }); if (fin) g.push(fin);
          rendre(g);
        });
      }).catch(function () { rendre([['Recherche', [{ t: 'question', q: v, label: '💬 Poser la question : « ' + v.trim() + ' »', sub: 'la liste des villes n’a pas pu être chargée' }]]]); });
    }
    function choisir(i) {
      var x = items[i]; if (!x) return;
      if (x.t === 'question') { liste.innerHTML = ''; poser(x.q || input.value); return; }
      memoriser(input.value || x.label, x.href);
      liste.innerHTML = '';
      var u = new URL(x.href, location.href);
      if (u.pathname === location.pathname && u.hash) { location.hash = u.hash; if (window.DME_ouvrirOnglet && /onglet-/.test(u.hash)) window.DME_ouvrirOnglet(u.hash.slice(8)); }
      else location.href = x.href;
    }
    input.addEventListener('input', function () { clearTimeout(minut); minut = setTimeout(lancer, 120); });
    input.addEventListener('focus', function () { charger(); if (!input.value.trim() && options.vide !== false) vide(); else if (input.value.trim().length >= 2) lancer(); });
    liste.addEventListener('mousedown', function (e) { var a = e.target.closest && e.target.closest('a[data-i]'); if (a) { e.preventDefault(); choisir(+a.getAttribute('data-i')); } });
    liste.addEventListener('click', function (e) { var a = e.target.closest && e.target.closest('a[data-i]'); if (a) e.preventDefault(); });
    input.addEventListener('keydown', function (e) {
      var a = liste.querySelectorAll('a[data-i]');
      if (e.key === 'ArrowDown' || e.key === 'ArrowUp') { if (!a.length) return; act = Math.max(0, Math.min(a.length - 1, act + (e.key === 'ArrowDown' ? 1 : -1))); a.forEach(function (x, i) { x.setAttribute('aria-selected', i === act ? 'true' : 'false'); }); input.setAttribute('aria-activedescendant', a[act].id); e.preventDefault(); }
      else if (e.key === 'Enter') {
        if (options.entreeQuestion && act < 0) { liste.innerHTML = ''; return; }  // boîte à questions : Entrée envoie la question
        e.preventDefault(); var v = input.value.trim(); if (!v) return;
        if (act > -1 && a[act]) { choisir(+a[act].getAttribute('data-i')); return; }
        // Entrée sans choix : une question va à la boîte ; un nom reconnu ouvre la fiche ; sinon la question
        if (estQuestion(v) || !items.length) { poser(v); return; }
        var premier = items[0]; if (premier && premier.t === 'lien') choisir(0); else poser(v);
      } else if (e.key === 'Escape') liste.innerHTML = '';
    });
    input.addEventListener('blur', function () { setTimeout(function () { if (document.activeElement !== input) liste.innerHTML = ''; }, 220); });
  }

  /* ---------- Branchement sur les champs du site ---------- */
  var q = document.getElementById('q'), res = document.getElementById('results');
  if (q && res) {
    q.setAttribute('placeholder', q.getAttribute('placeholder') === 'Chercher une ville' ? 'Ville, pays, lieu, question…' : q.getAttribute('placeholder'));
    var lab = document.querySelector('label[for="q"]'); if (lab) lab.textContent = 'Chercher une ville, un pays, un lieu ou poser une question';
    res.setAttribute('role', 'listbox');
    attacher(q, res);
  }
  // Boîtes à questions : suggestions pendant la frappe (Entrée envoie toujours la question)
  function brancherBoite(inp) {
    if (inp.dataset.rch) return; inp.dataset.rch = '1';
    var ul = document.createElement('ul'); ul.className = 'rch-liste'; ul.setAttribute('role', 'listbox');
    var f = inp.closest('form') || inp; f.style.position = f.style.position || 'relative'; f.appendChild(ul);
    attacher(inp, ul, { vide: false, entreeQuestion: true });
  }
  document.querySelectorAll('.questions .q-input').forEach(brancherBoite);
  document.addEventListener('focusin', function (e) { if (e.target && e.target.classList && e.target.classList.contains('q-input')) brancherBoite(e.target); });
  window.DME_brancherRecherche = brancherBoite;
  // Premier toucher d'un champ de recherche : la boîte à questions se charge pendant que le lecteur tape (29/12/2026)
  document.addEventListener('focusin', function (e) { var t = e.target; if (t && t.tagName === 'INPUT' && !window.DME_initQuestions && (t.id === 'q' || t.type === 'search' || t.closest('.top, .rch, form[role=search]'))) chargerQuestions(); });
  // Champs de filtre (liste des villes d'un pays, conseils, adresses, destinations) : un lien « Chercher partout »
  // apparaît sous le champ, pour qu'aucune recherche ne reste sans réponse.
  document.addEventListener('input', function (e) {
    var i = e.target;
    if (!i || i.tagName !== 'INPUT' || i.id === 'q' || i.classList.contains('q-input') || i.id === 'og-q' || !(i.type === 'search' || i.classList.contains('recherche-lieux'))) return;
    var p = i.parentNode.querySelector('.rch-ailleurs');
    if (!p) { p = document.createElement('p'); p.className = 'rch-ailleurs'; i.insertAdjacentElement('afterend', p); }
    var v = i.value.trim();
    p.innerHTML = v.length >= 2 ? '<button type="button">🔎 Chercher « ' + E(v) + ' » dans tout le guide</button>' : '';
    var b = p.querySelector('button'); if (b) b.addEventListener('click', function () { window.DME_chercherPartout(v); });
  });
})();
