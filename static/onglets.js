/* Dix Mille Escales – organisation des fiches de villes.
   Range les rubriques d'une fiche dans 5 onglets, ajoute un tableau de bord « En un coup d'œil »
   et une recherche qui fouille toute la fiche, y compris les milliers d'adresses non affichées.
   Fonctionne sur les trois sortes de fiches : complètes, légères (construites dans le navigateur) et rédigées à la main. */
(function () {
  // Refonte du 15/12/2026 (demande de Pablo : « savoir où est chaque information en quelques secondes ») :
  // toutes les fiches rangées pareil, en 7 onglets courts, lisibles au doigt sur téléphone.
  var IC = {
    faire: '<path d="M12 3l2.6 5.6 6.1.7-4.5 4.2 1.2 6L12 16.6 6.6 19.5l1.2-6L3.3 9.3l6.1-.7z"/>',
    manger: '<path d="M7 3v8M4.5 3v5a2.5 2.5 0 0 0 5 0V3M7 11v10M17 21V3c-2.2 1.3-3.5 3.8-3.5 7v3H17"/>',
    dormir: '<path d="M3 18V7M3 14h18v4M21 14v-2a3 3 0 0 0-3-3h-7v5M7 12.2a1.8 1.8 0 1 0 0-.1"/>',
    autour: '<circle cx="12" cy="11" r="3"/><path d="M12 21s-7-6.2-7-11a7 7 0 0 1 14 0c0 4.8-7 11-7 11z"/>',
    pratique: '<rect x="3" y="7" width="18" height="13" rx="2"/><path d="M9 7V5a1 1 0 0 1 1-1h4a1 1 0 0 1 1 1v2M3 13h18"/>',
    meteo: '<circle cx="9" cy="9" r="3.5"/><path d="M9 2.5v1.5M2.5 9H4M4.4 4.4l1 1M13.6 4.4l-1 1M8 20h9a3.5 3.5 0 0 0 .4-7 5 5 0 0 0-9.4 1.6A2.7 2.7 0 0 0 8 20z"/>',
    plus: '<circle cx="5" cy="12" r="1.6"/><circle cx="12" cy="12" r="1.6"/><circle cx="19" cy="12" r="1.6"/>'
  };
  var ONGLETS = [
    { id: 'faire', nom: 'À faire', long: 'À voir et à faire : incontournables, itinéraires, carte', secs: ['itineraires', 'voir', 'fetes', 'agenda', 'guide-voir', 'faire', 'guide-faire', 'activites', 'galerie', 'photos-ville', 'carte-lieux', 'patrimoine', 'sepultures', 'tournages', 'essentiels', 'lieux', 'acheter', 'guide-acheter', 'shopping'] },
    { id: 'manger', nom: 'Manger', long: 'Manger et sortir', secs: ['manger', 'guide-manger', 'voyageurs', 'sortir', 'guide-sortir', 'gastronomie', 'donnees-robots'] },
    { id: 'dormir', nom: 'Dormir', long: 'Dormir : quartiers et hébergements', secs: ['quartiers', 'guide-loger', 'dormir'] },
    { id: 'autour', nom: 'Autour', long: 'Autour de moi et aux alentours', secs: ['autour-moi', 'alentours', 'guide-environs', 'plages', 'parcs', 'parcs-regionaux', 'proches'] },
    { id: 'pratique', nom: 'Pratique', long: 'Pratique : transports, argent, visa, sécurité, langue', secs: ['guide-aller', 'arriver', 'formalites', 'budget', 'guide-circuler', 'bouger', 'transports-communs', 'trains-nuit', 'conseils', 'conseils-ville', 'securite', 'guide-securite', 'arnaques', 'sante', 'guide-sante', 'urgences', 'langue', 'guide-communiquer', 'guide-respecter', 'pratique', 'lexique', 'feries', 'facts', 'en-direct', 'change-histoire', 'office-tourisme', 'reseaux'] },
    { id: 'meteo', nom: 'Météo', long: 'Météo, climat et archives', secs: ['meteo', 'quand-partir', 'climat', 'meteo-passee', 'mer'] },
    { id: 'plus', nom: 'Plus', long: 'Comprendre la ville : histoire, chiffres, archives', secs: ['en-bref', 'essentiel', 'avis', 'guide-comprendre', 'initie', 'profils', 'faq', 'histoire', 'culture', 'inspirations', 'geographie', 'economie', 'sport', 'transports', 'personnalites', 'jumelages', 'savoir', 'porto', 'quiz', 'popularite', 'visiteurs', 'population-histoire', 'seismes-volcans', 'tsunamis-cyclones', 'catastrophes', 'changements', 'avis-lecteurs', 'wikivoyage-autre'] }
  ];
  var ANCIENS = { essentiel: 'plus', visiter: 'faire', adresses: 'manger', culture: 'plus' };  // anciens liens #onglet-…
  // Liens de la recherche universelle (#manger, #quartiers…) quand la fiche n'a pas cette rubrique précise (15/12/2026)
  var VOISINES = { quartiers: ['dormir'], dormir: ['quartiers'], securite: ['arnaques', 'conseils'], arriver: ['guide-aller', 'transports-communs', 'bouger'],
    plages: ['alentours', 'proches'], 'parcs-regionaux': ['parcs', 'alentours'], voyageurs: ['manger', 'dormir'], 'carte-lieux': ['itineraires', 'lieux', 'voir'], fetes: ['feries'], histoire: ['en-bref'], manger: ['adresses'],
    'autour-moi': ['alentours', 'proches'], langue: ['conseils'], sante: ['conseils'], itineraires: ['voir', 'lieux'], sepultures: ['patrimoine', 'voir'], tournages: ['patrimoine', 'voir'] };
  var ONGLET_DE = { voyageurs: 'manger', 'parcs-regionaux': 'autour', manger: 'manger', quartiers: 'dormir', dormir: 'dormir', itineraires: 'faire', 'carte-lieux': 'faire', fetes: 'faire', plages: 'autour',
    'autour-moi': 'autour', formalites: 'pratique', budget: 'pratique', securite: 'pratique', arriver: 'pratique', langue: 'pratique', sante: 'pratique',
    'quand-partir': 'meteo', meteo: 'meteo', histoire: 'plus' };
  var RUBRIQUE_ONGLET = { voir: 'faire', faire: 'faire', alentours: 'autour', manger: 'manger', dormir: 'dormir', acheter: 'faire' };
  var NOMS_RUB = { voir: 'À voir', faire: 'Activité', alentours: 'Aux alentours', manger: 'Manger et boire', dormir: 'Dormir', acheter: 'Acheter', bouger: 'Se déplacer' };
  var fait = false;

  function E(t) { return String(t == null ? '' : t).replace(/[&<>"]/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]; }); }
  function norm(t) { return (t || '').toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g, ''); }
  function nb(n) { return new Intl.NumberFormat('fr-FR').format(n); }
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

  var css = '\
.og-barre{position:sticky;top:calc(env(safe-area-inset-top,0px) + var(--og-haut,58px));z-index:8;background:var(--bg);border-bottom:1px solid var(--line);margin:1.4rem 0 0;padding:.5rem 0 0}\
.og-ligne{display:flex;gap:.8rem;align-items:center;flex-wrap:wrap}\
.og-tabs{display:flex;gap:.25rem;overflow-x:auto;scrollbar-width:none;flex:1 1 auto;min-width:0}\
.og-tabs::-webkit-scrollbar{display:none}\
.og-tab{all:unset;cursor:pointer;font-family:var(--display,system-ui);font-weight:600;font-size:.98rem;padding:.65rem .95rem;border-radius:10px 10px 0 0;color:var(--muted);white-space:nowrap;border-bottom:3px solid transparent}\
.og-tab:hover{color:var(--ink)}\
.og-tab[aria-selected="true"]{color:var(--ink);border-bottom-color:var(--buoy);background:var(--surface)}\
.og-tab:focus-visible{outline:3px solid var(--buoy)}\
.og-tab .og-n{font-weight:400;font-size:.8rem;color:var(--muted);margin-left:.3rem}\
.og-cherche{position:relative;flex:0 1 320px;min-width:200px;margin-bottom:.4rem}\
.og-cherche input{width:100%;font-family:var(--display,system-ui);font-size:.95rem;padding:.5rem .9rem;border:1px solid var(--line);border-radius:999px;background:var(--surface);color:var(--ink)}\
.og-res{position:absolute;right:0;top:calc(100% + 6px);width:min(560px,92vw);max-height:70vh;overflow:auto;background:var(--surface);border:1px solid var(--line);border-radius:12px;box-shadow:0 14px 34px rgba(18,49,59,.18);padding:.5rem;z-index:9}\
.og-res[hidden]{display:none}\
.og-res h4{font-family:var(--display,system-ui);font-size:.8rem;color:var(--muted);margin:.6rem .5rem .2rem;font-weight:600}\
.og-res button{all:unset;display:block;cursor:pointer;width:calc(100% - 1rem);padding:.45rem .5rem;border-radius:8px;font-size:.93rem;line-height:1.4}\
.og-res button:hover,.og-res button:focus-visible{background:var(--soft,#E2ECE9)}\
.og-res b{font-family:var(--display,system-ui)}\
.og-res small{display:block;color:var(--muted);font-size:.82rem}\
.og-res mark,.og-eclat mark{background:var(--buoy);color:#12313B;border-radius:3px;padding:0 .1em}\
.og-res .og-vide{padding:.6rem;color:var(--muted);font-style:italic}\
.og-panel[hidden]{display:none}\
.og-panel{padding-top:1.4rem}\
.og-sous{display:flex;flex-wrap:wrap;gap:.4rem;margin:0 0 1.6rem}\
.og-sous a{font-family:var(--display,system-ui);font-size:.86rem;padding:.3rem .8rem;border-radius:999px;border:1px solid var(--line);background:var(--surface);color:var(--ink);text-decoration:none}\
.og-sous a:hover{border-color:var(--buoy)}\
.og-panel > section,.og-panel > .og-groupe > section{margin-top:0 !important;margin-bottom:3rem}\
.og-eclat{animation:og-flash 2.2s ease-out}\
@keyframes og-flash{0%{background:rgba(242,183,5,.35)}100%{background:transparent}}\
@media (prefers-reduced-motion:reduce){.og-eclat{animation:none;outline:3px solid var(--buoy)}}\
.og-apercu{display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:.6rem;margin:0 0 2rem}\
.og-carte{display:block;text-decoration:none;color:var(--ink);background:var(--surface);border:1px solid var(--line);border-radius:14px;padding:.85rem 1rem;border-top:4px solid var(--c,var(--sea))}\
.og-carte:hover{border-color:var(--ink)}\
.og-carte span{display:block;font-family:var(--display,system-ui);font-size:.8rem;color:var(--muted)}\
.og-carte b{display:block;font-family:var(--display,system-ui);font-size:1.12rem;line-height:1.25;margin-top:.15rem}\
.og-carte small{display:block;font-family:var(--display,system-ui);font-size:.82rem;color:var(--muted);margin-top:.25rem;line-height:1.35}\
.og-signaler{font-family:var(--display,system-ui);font-size:.88rem;color:var(--muted);margin:1rem 0 0}\
.og-signaler small{font-size:.8rem}\
.og-suivant{display:flex;justify-content:space-between;gap:1rem;flex-wrap:wrap;border-top:1px solid var(--line);padding-top:1rem;margin-top:1rem}\
.og-suivant button{all:unset;cursor:pointer;font-family:var(--display,system-ui);font-weight:600;color:var(--sea)}\
.og-suivant button:focus-visible{outline:3px solid var(--buoy)}\
@media (max-width:700px){.og-cherche{flex:1 1 100%;order:-1}.og-tab{padding:.55rem .7rem;font-size:.92rem}}\
.og-tab{display:flex;flex-direction:column;align-items:center;gap:.1rem;min-height:44px;box-sizing:border-box;text-align:center}\
.og-tab svg{width:22px;height:22px;fill:none;stroke:currentColor;stroke-width:1.8;stroke-linecap:round;stroke-linejoin:round}\
.og-tab[aria-selected="true"] svg{stroke:var(--sea)}\
.og-tab .og-n{display:none}\
.og-resume{margin:1rem 0 0}\
.og-raccourcis{display:flex;flex-wrap:wrap;gap:.4rem;margin:.2rem 0 .8rem}\
.og-racc{font:inherit;font-size:.9rem;min-height:44px;padding:.35rem .75rem;border-radius:999px;border:1px solid var(--line);background:var(--surface);color:var(--ink);cursor:pointer}\
.og-racc:hover,.og-racc:focus-visible{border-color:var(--sea)}\
.og-intro{font-size:1.06rem;line-height:1.6;margin:0;display:-webkit-box;-webkit-line-clamp:3;-webkit-box-orient:vertical;overflow:hidden}\
.og-intro-plus{all:unset;cursor:pointer;font-family:var(--display,system-ui);font-weight:600;color:var(--sea);font-size:.95rem;display:inline-block;padding:.55rem 0;min-height:44px;box-sizing:border-box}\
.og-resume .og-apercu{margin:.4rem 0 .8rem}\
.og-resume .og-cherche{margin:0 0 .4rem;max-width:560px}\
.og-resume .og-cherche input{min-height:46px;font-size:1rem;padding-left:1rem}\
.og-resume .og-res{left:0;right:auto}\
.og-resume .questions{margin:.6rem 0 0 !important;padding:1rem 1.1rem !important}\
.og-resume .questions h2{font-size:1.2rem !important;margin:0 0 .5rem !important}\
.og-panel{animation:og-fondu .18s ease-out}\
@keyframes og-fondu{from{opacity:.3}to{opacity:1}}\
.og-panel > section{content-visibility:auto;contain-intrinsic-size:auto 600px}\
.og-panel > section.og-repliable > h2:first-of-type{cursor:pointer;display:flex;justify-content:space-between;align-items:center;gap:.6rem;min-height:44px}\
.og-panel > section.og-repliable > h2:first-of-type::after{content:\"\";flex:0 0 auto;width:.6em;height:.6em;border-right:2.5px solid var(--muted);border-bottom:2.5px solid var(--muted);transform:rotate(45deg) translate(-2px,-2px);transition:transform .18s}\
.og-panel > section.og-replie > h2:first-of-type::after{transform:rotate(-45deg)}\
.og-panel > section.og-replie{margin-bottom:.6rem !important;border-bottom:1px solid var(--line);padding-bottom:.2rem}\
.og-panel > section.og-replie > :not(h2:first-of-type){display:none !important}\
.og-panel > section.og-replie > h2:first-of-type{font-size:1.25rem;margin:0 !important}\
.og-titre{font-family:var(--display,system-ui);font-size:.95rem;color:var(--muted);margin:0 0 .8rem}\
.og-tout{all:unset;cursor:pointer;font-family:var(--display,system-ui);font-size:.9rem;font-weight:600;color:var(--sea);padding:.5rem 0;min-height:44px;box-sizing:border-box;display:inline-block}\
#autour-moi .am-form{display:flex;flex-wrap:wrap;gap:.5rem;margin:.6rem 0}\
#autour-moi input,#autour-moi select{font:inherit;font-family:var(--display,system-ui);font-size:1rem;min-height:46px;padding:.5rem .8rem;border:1px solid var(--line);border-radius:12px;background:var(--surface);color:var(--ink)}\
#autour-moi input{flex:1 1 220px;min-width:0}\
#autour-moi button{font-family:var(--display,system-ui);font-weight:600;font-size:1rem;min-height:46px;padding:.5rem 1rem;border-radius:12px;border:0;background:var(--ink);color:var(--bg);cursor:pointer}\
#autour-moi .am-geo{background:var(--sea);color:#fff}\
#autour-moi .am-rep:not(:empty){margin-top:1rem;padding-top:1rem;border-top:1px solid var(--line)}\
@media (max-width:700px){\
.og-main-manuelle .hero .map-wrap,.og-main-manuelle .hero .sky-note{display:none}\
.og-barre{margin-left:-1.25rem;margin-right:-1.25rem;padding:0;box-shadow:0 4px 10px rgba(18,49,59,.06)}\
.og-tabs{display:grid;grid-template-columns:repeat(var(--og-nb,7),1fr);gap:0;overflow:visible}\
.og-tab{padding:.45rem .1rem .4rem;font-size:.74rem;border-radius:0;border-bottom-width:3px;white-space:nowrap;letter-spacing:-.01em}\
.og-barre .og-cherche{display:none}\
.og-apercu{grid-template-columns:repeat(2,minmax(0,1fr));gap:.5rem}\
.og-carte{min-width:0;overflow-wrap:anywhere}\
.og-apercu .og-carte{padding:.6rem .75rem}\
.og-apercu .og-carte b{font-size:1rem}\
.og-resume .og-apercu .og-carte:nth-child(n+7){display:none}\
.og-carte b{display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden}\
.hero-photo img{height:180px !important}\
.og-a-intro .hero .tagline{display:none}\
.og-resume-haut{margin-top:.8rem}\
.og-resume-haut .og-intro-plus{padding:.3rem 0;min-height:44px}\
.hero-photo + .hero{margin-top:-2.2rem !important;padding:1rem 1.1rem .9rem !important}\
.hero h1.city{font-size:clamp(2.2rem,11vw,3rem)}\
.carnet-btns{flex-wrap:nowrap !important;overflow-x:auto !important;scrollbar-width:none;margin-right:-1.1rem !important}\
.carnet-btns::-webkit-scrollbar{display:none}\
.carnet-btns button,.carnet-btns a{min-height:44px;font-size:1rem !important;white-space:nowrap}\
.hero .tagline{font-size:1rem;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden;margin-top:.5rem}\
.hero .coords{margin-top:.4rem}\
.og-resume .og-apercu.tout .og-carte{display:block}\
.og-resume .questions h2{font-size:1.05rem !important}\
.og-resume .questions .q-sugg{display:none}\
.og-resume .questions.ouverte .q-sugg{display:flex}\
.og-panel{padding-top:1rem}\
.og-sous{flex-wrap:nowrap;overflow-x:auto;scrollbar-width:none;margin:0 -1.25rem 1rem;padding:0 1.25rem}\
.og-sous::-webkit-scrollbar{display:none}\
.og-sous a{flex:0 0 auto;min-height:40px;display:inline-flex;align-items:center}}\
@media (min-width:701px){.og-tab{flex-direction:row;gap:.45rem;font-size:1rem}.hero-photo img{height:clamp(200px,32vh,340px) !important}.og-a-intro .hero .tagline{display:none}.hero h1.city{font-size:clamp(2.6rem,6vw,4.4rem)}.og-resume .og-cherche{display:none}.og-apercu-plus{display:none}}\
@media (prefers-reduced-motion:reduce){.og-panel{animation:none}}';

  function depot() {  // propriétaire/dépôt GitHub, déduits de l'adresse du site (xxx.github.io/depot/)
    var m = location.hostname.match(/^([^.]+)\.github\.io$/), seg = location.pathname.split('/').filter(Boolean);
    return m && seg.length ? m[1] + '/' + seg[0] : 'pablopacaut17-sudo/dix-mille-escales';
  }
  function signaler(onglet) {
    var ville = (document.querySelector('h1.city') || {}).textContent || document.title;
    ville = ville.replace(/Ville phare|Fiche complète/g, '').trim();
    var titre = 'Signalement – ' + ville + ' – ' + onglet;
    var corps = 'Page : ' + location.href.split('#')[0] + '\nOnglet : ' + onglet + '\n\nQuelle information est fausse ou manquante ?\n\n\nQuelle est la bonne information (et sa source si possible) ?\n';
    var d = document.createElement('p'); d.className = 'og-signaler';
    d.innerHTML = 'Une information fausse ou manquante dans cet onglet ? <a href="https://github.com/' + depot() + '/issues/new?title=' + encodeURIComponent(titre) + '&body=' + encodeURIComponent(corps) + '" target="_blank" rel="noopener">Signaler une erreur</a> <small>(compte GitHub gratuit nécessaire)</small>';
    return d;
  }
  function principal() { return document.querySelector('main') || document.body; }

  function collecter(main) {
    var tout = Array.prototype.slice.call(main.querySelectorAll('section[id], section.facts, div.facts'));
    return tout.filter(function (s) {
      var p = s.parentElement && s.parentElement.closest('section');
      return !p || !main.contains(p) || p === main;
    }).filter(function (s) { return !s.classList.contains('hero'); });
  }

  function ongletDe(sec) {
    var id = sec.id || (sec.classList.contains('facts') ? 'facts' : '');
    for (var i = 0; i < ONGLETS.length; i++) if (ONGLETS[i].secs.indexOf(id) > -1) return ONGLETS[i].id;
    return 'plus';
  }

  function titre(sec) { var h = sec.querySelector('h2'); return h ? h.textContent.replace(/\s+/g, ' ').trim() : (sec.classList.contains('facts') ? 'Fiche d’identité' : ''); }

  function apercu(d, root) {
    if (!d) return null;
    var cartes = [];
    function c(titre, valeur, detail, ancre, coul, cle) { cartes.push('<a class="og-carte"' + (cle ? ' id="cle-' + cle + '"' : '') + ' href="#' + ancre + '" style="--c:' + (coul || 'var(--sea)') + '"><span>' + E(titre) + '</span><b>' + valeur + '</b>' + (detail ? '<small>' + detail + '</small>' : '') + '</a>'); }
    if (d.meteo && d.meteo[0]) c('Météo aujourd’hui', Math.round(d.meteo[0].min) + ' à ' + Math.round(d.meteo[0].max) + ' °C', E(d.meteo[0].ciel), 'meteo', '#2E6DB4', 'meteo');
    else if (d.climat) { var m = d.climat[new Date().getMonth()]; c('Climat ce mois-ci', Math.round(m.tmin) + ' à ' + Math.round(m.tmax) + ' °C', m.jours_pluie != null ? m.jours_pluie + ' jours de pluie' : m.pluie_mm + ' mm de pluie', 'quand-partir', '#2E6DB4', 'meteo'); }
    if (d.meilleurs_mois && d.meilleurs_mois.length) c('Meilleure période', E(d.meilleurs_mois.slice(0, 3).join(', ')) + (d.meilleurs_mois.length > 3 ? '…' : ''), '', 'quand-partir', '#2F7D6D', 'saison');
    if (d.formalites && d.formalites['Passeport français']) c('Visa (passeport français)', E(d.formalites['Passeport français'].replace(/, séjour jusqu’à/, ' ·').replace('Libre circulation : carte d’identité ou passeport', 'Carte d’identité suffit')), 'Belgique, Suisse, Canada : voir le détail', 'formalites', '#7B5EA7', 'visa');
    if (d.cout) c('Budget par jour', '≈ ' + d.cout.prix['budget par jour (moyen)'] + ' €', 'repas simple ≈ ' + d.cout.prix['repas simple'] + ' €', 'budget', '#C9761E', 'budget');
    if (d.securite) c('Sécurité', d.securite.niveau + ' sur 4', E(d.securite.libelle), 'formalites', d.securite.niveau >= 3 ? '#B5485D' : d.securite.niveau === 2 ? '#C99A00' : '#2F7D6D', 'securite');
    if (d.monnaie) c('Monnaie', E(d.monnaie.charAt(0).toUpperCase() + d.monnaie.slice(1)), d.taux ? '1 € ≈ ' + String(Math.round(d.taux * 100) / 100).replace('.', ',') + ' ' + E(d.devise) : '', 'facts', '#56707A', 'monnaie');
    var nl = ['voir', 'manger', 'dormir', 'faire', 'acheter'].reduce(function (s, k) { return s + (d['nb_' + k] || 0); }, 0);
    if (nl) c('Adresses recensées', nb(nl), (d.nb_manger ? nb(d.nb_manger) + ' pour manger · ' : '') + (d.nb_voir ? nb(d.nb_voir) + ' à voir' : ''), d.nb_manger ? 'manger' : 'voir', '#B5485D');
    if (d.langues && d.langues.length) c('Langue', E(d.langues[0].charAt(0).toUpperCase() + d.langues[0].slice(1)), d.langues.length > 1 ? E(d.langues.slice(1).join(', ')) : '', 'facts', '#56707A', 'langue');
    if (!cartes.length) return null;
    var s = document.createElement('section'); s.id = 'apercu'; s.className = 'og-apercu-sec';
    s.innerHTML = '<h2>En un coup d’œil</h2><div class="og-apercu">' + cartes.join('') + '</div>';
    return s;
  }

  function introTexte(d) {  // les 3 lignes du résumé : texte de la fiche, sinon début de « En bref »
    if (d && d.resume) return d.resume;
    var p = document.querySelector('#en-bref .prose p, #en-bref p, #essentiel p, #guide-comprendre p');
    if (p && p.textContent.trim().length > 60) return p.textContent.replace(/\s+/g, ' ').trim();
    var t = document.querySelector('.hero .tagline'); return t ? t.textContent.trim() : '';
  }

  /* Itinéraires, incontournables et « Autour de moi » (demande de Pablo du 14/12/2026) : static/visite.js, chargé seulement
     quand la rubrique apparaît à l'écran, avec les lieux de la fiche (lieux.json.gz). */
  var visiteP = null;
  function visite(root) {
    if (window.DMEV) return Promise.resolve(window.DMEV);
    if (!visiteP) visiteP = new Promise(function (ok, ko) { var s = document.createElement('script'); s.src = root + 'static/visite.js'; s.onload = function () { ok(window.DMEV); }; s.onerror = function () { visiteP = null; ko(new Error('visite')); }; document.head.appendChild(s); });
    return visiteP;
  }
  var lieuxV = null;
  function lieuxVille(root, slug) {
    if (!lieuxV) lieuxV = lireJson(root + 'villes/' + slug + '/lieux.json.gz').then(function (x) { return x.lieux || []; }).catch(function () { return []; });
    return lieuxV;
  }
  function quandVisible(el, fn) {
    if (!('IntersectionObserver' in window)) { fn(); return; }
    var io = new IntersectionObserver(function (e) { if (e.some(function (x) { return x.isIntersecting; })) { io.disconnect(); fn(); } }, { rootMargin: '200px' });
    io.observe(el);
  }
  function sectionVisite(id, titre, sous, d, root, rendre) {
    var s = document.createElement('section'); s.id = id; s.className = 'block';
    s.innerHTML = '<h2>' + titre + '</h2><p class="og-titre">' + sous + '</p><div class="dv-zone"><span class="sk l"></span><span class="sk c"></span><span class="sk b"></span></div>';
    var slug = location.pathname.replace(/\/index\.html$/, '').replace(/\/$/, '').split('/').pop();
    quandVisible(s, function () {
      Promise.all([visite(root), lieuxVille(root, slug)]).then(function (r) { s.querySelector('.dv-zone').innerHTML = rendre(r[0], r[1]); })
        .catch(function () { s.querySelector('.dv-zone').innerHTML = '<p>Cette rubrique n’a pas pu être chargée (connexion ?). Réessayez en rechargeant la page.</p>'; });
    });
    return s;
  }
  function itineraires(d, root) {
    return sectionVisite('itineraires', 'Itinéraires et incontournables', 'Les lieux à ne pas manquer, puis un parcours à pied pour ½ journée, 1, 2 ou 3 jours, avec carte, pause repas et idée de soirée.', d, root,
      function (V, L) { return V.incontournables(d, L, 10, 1); });
  }
  function autourMoi(d, root) {  // « Autour de moi » : position, point sur la carte ou hébergement, rayon 500 m à 5 km
    return sectionVisite('autour-moi', 'Autour de moi', 'Ce qu’il y a à voir, à manger et à acheter à pied autour de vous ou de votre hébergement, avec les minutes de marche.', d, root,
      function (V, L) { return V.autour(d, L, {}); });
  }

  function construire(d) {
    if (fait) return; fait = true;
    var main = principal(), root = document.body.getAttribute('data-root') || '../../';
    var secs = collecter(main);
    if (secs.length < 3) return;
    // 01/01/2027 (feuille de route, design : Lisbonne) : sur une fiche rédigée à la main, la fiche d'identité et le bandeau
    // « en direct » (heure, soleil) sont hors de <main>, entre le décor du haut et les onglets : la barre tombait à ≈ 1 700 px
    // sur téléphone. Ils rejoignent l'onglet Pratique ; la carte du monde du décor est masquée sur téléphone (css).
    if (!main.querySelector('.hero')) {
      var ext = Array.prototype.slice.call(document.querySelectorAll('section.facts, div.facts')).filter(function (s) { return !main.contains(s); });
      if (ext.length) secs = ext.concat(secs);
      var liv = document.querySelector('body > .live');
      if (liv && !main.contains(liv)) { var sl = document.createElement('section'); sl.id = 'en-direct'; sl.className = 'og-en-direct'; sl.appendChild(liv); secs.push(sl); }
      document.body.classList.add('og-main-manuelle');
    }
    var st = document.createElement('style'); st.textContent = css; document.head.appendChild(st);
    var haut = document.querySelector('.top'); if (haut) document.documentElement.style.setProperty('--og-haut', haut.offsetHeight + 'px');
    // Ancien sommaire, chapitres et colonne de sommaire des fiches rédigées : remplacés par les onglets
    document.querySelectorAll('.sommaire, main > .chapter, .chapter').forEach(function (x) { x.remove(); });
    var toc = document.querySelector('.toc'); if (toc) { toc.style.display = 'none'; var b = toc.parentElement; if (b) { b.style.display = 'block'; } }
    var h1 = document.querySelector('h1.city'), nomVille = (d && d.nom) || (h1 ? h1.childNodes[0].textContent.trim() : document.title.split(' – ')[0]);
    var premier = secs.filter(function (x) { return main.contains(x); })[0] || secs[0], parent = premier.parentElement;
    // 1. Résumé de l'essentiel, au-dessus des onglets : 3 lignes, chiffres clés, recherche dans la fiche, boîte à questions
    var resume = document.createElement('div'); resume.className = 'og-resume'; resume.id = 'resume';
    var intro = introTexte(d);
    var introZone = document.createElement('div'); introZone.className = 'og-resume og-resume-haut';
    if (intro) { introZone.innerHTML = '<p class="og-intro">' + E(intro) + '</p>' + (document.getElementById('en-bref') ? '<button type="button" class="og-intro-plus" data-aller="en-bref">Lire la suite</button>' : ''); document.body.classList.add('og-a-intro'); }
    var ap = apercu(d, root);
    if (ap) { var g = ap.querySelector('.og-apercu'); resume.appendChild(g); if (g.children.length > 6) { var tt = document.createElement('button'); tt.type = 'button'; tt.className = 'og-tout og-apercu-plus'; tt.textContent = 'Voir les ' + g.children.length + ' chiffres clés'; tt.addEventListener('click', function () { g.classList.add('tout'); tt.remove(); }); resume.appendChild(tt); } }
    // Raccourcis directs (15/12/2026, mesure des 15 besoins : aéroport, météo d'un mois, fériés, villes proches, archives météo
    // et fêtes demandaient 4 à 5 touchers) : un toucher ouvre l'onglet et déplie la rubrique.
    var RACC = [['arriver', '✈️ Depuis l’aéroport', ['guide-aller', 'transports-communs']], ['climat', '🌦️ Météo par mois', ['quand-partir', 'meteo']],
      ['fetes', '🎉 Fêtes', ['agenda']], ['feries', '📅 Jours fériés', []], ['proches', '📍 Villes proches', ['alentours']], ['meteo-passee', '🗄️ Archives météo', []], ['securite', '🛡️ Sécurité', ['conseils', 'conseils-ville']], ['langue', '🗣️ Langue', []],
      ['parcs', '🏞️ Parcs', ['parcs-regionaux']]];
    var rh = RACC.map(function (r) { var id = [r[0]].concat(r[2]).filter(function (x) { return document.getElementById(x); })[0]; return id ? '<button type="button" class="og-racc" data-aller="' + id + '">' + r[1] + '</button>' : ''; }).join('');
    if (rh) { var rz = document.createElement('nav'); rz.className = 'og-raccourcis'; rz.setAttribute('aria-label', 'Raccourcis'); rz.innerHTML = rh; resume.appendChild(rz); }
    var barre = document.createElement('div'); barre.className = 'og-barre';
    barre.innerHTML = '<div class="og-ligne"><div class="og-tabs" role="tablist" aria-label="Rubriques de la fiche"></div>'
      + '<div class="og-cherche" role="search"><label for="og-q" style="position:absolute;left:-9999px">Chercher dans cette fiche</label>'
      + '<input id="og-q" type="search" autocomplete="off" placeholder="Chercher dans cette fiche…"><div class="og-res" id="og-res" hidden></div></div></div>';
    // Sur téléphone, la recherche dans la fiche passe dans le résumé (la barre fixe ne garde que les 7 onglets)
    var cherche = barre.querySelector('.og-cherche');
    var mq = matchMedia('(max-width:700px)');
    function placerRecherche() { if (mq.matches) { var bq = resume.querySelector('.questions'); resume.insertBefore(cherche, bq || null); } else barre.querySelector('.og-ligne').appendChild(cherche); }
    var bq = document.getElementById('questions');
    if (bq) { resume.appendChild(bq); var inq = bq.querySelector('.q-input'); if (inq) inq.addEventListener('focus', function () { bq.classList.add('ouverte'); }); }
    var boite = document.createElement('div'); boite.className = 'og-panels';
    // Ordre : photo et nom, 3 lignes, barre d'onglets (visible dès l'arrivée sur téléphone), chiffres clés et questions, onglets
    parent.insertBefore(introZone, premier); parent.insertBefore(barre, premier); parent.insertBefore(resume, premier); parent.insertBefore(boite, premier);
    placerRecherche(); if (mq.addEventListener) mq.addEventListener('change', placerRecherche);
    var panels = {}, tabs = barre.querySelector('.og-tabs');
    ONGLETS.forEach(function (o) {
      var p = document.createElement('div'); p.className = 'og-panel'; p.id = 'onglet-' + o.id; p.setAttribute('role', 'tabpanel'); p.hidden = true;
      p.innerHTML = '<p class="og-titre">' + E(o.long) + '</p><nav class="og-sous" aria-label="Dans cet onglet"></nav>';
      panels[o.id] = p; boite.appendChild(p);
    });
    secs.forEach(function (s) { if (s.id === 'questions') return; panels[ongletDe(s)].appendChild(s); if (s.classList.contains('facts') && !s.id) s.id = 'facts'; });
    // Dans chaque onglet, les rubriques suivent l'ordre voulu (les plus demandées d'abord), les inconnues à la fin
    ONGLETS.forEach(function (o) {
      var l = Array.prototype.slice.call(panels[o.id].querySelectorAll(':scope > section'));
      var rang = function (x) { var k = o.secs.indexOf(x.id || (x.classList.contains('facts') ? 'facts' : '')); return k < 0 ? 999 : k; };
      l.sort(function (a, b) { return rang(a) - rang(b); }).forEach(function (x) { panels[o.id].appendChild(x); });
    });
    // Chiffres clés repris en tête de « Pratique » (monnaie, langue, sécurité, visa… en un coup d'œil)
    if (ap) { var pb = document.createElement('div'); pb.id = 'pratique-bref'; pb.className = 'og-apercu tout'; pb.innerHTML = resume.querySelector('.og-apercu').innerHTML.replace(/ id="cle-[^"]*"/g, ''); panels.pratique.insertBefore(pb, panels.pratique.querySelector('.og-sous').nextSibling); }
    // « Autour de moi » en tête de son onglet (s'appuie sur la boîte à questions de la fiche)
    if (d && d.slug && d.lat != null) {
      panels.autour.insertBefore(autourMoi(d, root), panels.autour.querySelector('.og-sous').nextSibling);
      panels.faire.insertBefore(itineraires(d, root), panels.faire.querySelector('.og-sous').nextSibling);
    }
    // Les autres chiffres clés (sécurité, monnaie, langue…) restent aussi dans « Pratique »
    // Onglets vides retirés, sous-sommaire, sections repliables
    var actifs = ONGLETS.filter(function (o) { return panels[o.id].querySelectorAll(':scope > section').length; });
    tabs.style.setProperty('--og-nb', actifs.length);
    actifs.forEach(function (o, i) {
      var p = panels[o.id], liste = p.querySelectorAll(':scope > section');
      var t = document.createElement('button'); t.className = 'og-tab'; t.type = 'button'; t.setAttribute('role', 'tab'); t.id = 'tab-' + o.id;
      t.setAttribute('aria-controls', p.id); t.setAttribute('aria-selected', 'false'); t.tabIndex = -1; t.title = o.long;
      t.innerHTML = '<svg viewBox="0 0 24 24" aria-hidden="true">' + IC[o.id] + '</svg><span>' + E(o.nom) + '</span><span class="og-n">' + liste.length + '</span>';
      t.addEventListener('click', function () { ouvrir(o.id, true); });
      tabs.appendChild(t); p.setAttribute('aria-labelledby', t.id);
      p.querySelector('.og-sous').innerHTML = Array.prototype.map.call(liste, function (s) { var tt = titre(s); return tt && s.id ? '<a href="#' + s.id + '">' + E(tt) + '</a>' : ''; }).join('');
      if (liste.length < 2) p.querySelector('.og-sous').remove();
      // Sections repliables : au-delà des 3 premières, seul le titre est affiché (un toucher pour ouvrir)
      Array.prototype.forEach.call(liste, function (s, k) {
        var h = s.querySelector(':scope > h2'); if (!h || s.id === 'autour-moi') return;
        s.classList.add('og-repliable'); h.setAttribute('role', 'button'); h.tabIndex = 0;
        if (k >= 3 && liste.length > 4 && !s.querySelector('canvas, .maplibregl-map, .leaflet-container')) { s.classList.add('og-replie'); h.setAttribute('aria-expanded', 'false'); } else h.setAttribute('aria-expanded', 'true');
        var basculer = function () { var ferme = !s.classList.toggle('og-replie'); h.setAttribute('aria-expanded', ferme ? 'true' : 'false'); if (ferme) setTimeout(function () { window.dispatchEvent(new Event('resize')); }, 30); };
        h.addEventListener('click', function (e) { if (e.target.closest('a, button')) return; basculer(); });
        h.addEventListener('keydown', function (e) { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); basculer(); } });
      });
      if (liste.length > 4) {
        var tout = document.createElement('button'); tout.type = 'button'; tout.className = 'og-tout'; tout.textContent = 'Tout déplier';
        tout.addEventListener('click', function () { p.querySelectorAll(':scope > section.og-replie').forEach(function (s) { s.classList.remove('og-replie'); var h = s.querySelector(':scope > h2'); if (h) h.setAttribute('aria-expanded', 'true'); }); tout.remove(); window.dispatchEvent(new Event('resize')); });
        var sous = p.querySelector('.og-sous'); p.insertBefore(tout, sous ? sous.nextSibling : p.firstChild.nextSibling);
      }
      var sig = signaler(o.nom); if (sig) p.appendChild(sig);
      var suiv = document.createElement('div'); suiv.className = 'og-suivant';
      suiv.innerHTML = (i > 0 ? '<button type="button" data-o="' + actifs[i - 1].id + '">← ' + E(actifs[i - 1].nom) + '</button>' : '<span></span>')
        + (i < actifs.length - 1 ? '<button type="button" data-o="' + actifs[i + 1].id + '">' + E(actifs[i + 1].nom) + ' →</button>' : '');
      suiv.querySelectorAll('button').forEach(function (b) { b.addEventListener('click', function () { ouvrir(b.getAttribute('data-o'), true); barre.scrollIntoView(); }); });
      p.appendChild(suiv);
    });
    ONGLETS.forEach(function (o) { if (actifs.indexOf(o) < 0) panels[o.id].remove(); });
    // Images des onglets fermés : chargées seulement à l'ouverture de l'onglet
    boite.querySelectorAll('img:not([loading])').forEach(function (im) { im.loading = 'lazy'; });
    tabs.addEventListener('keydown', function (e) {
      var l = Array.prototype.slice.call(tabs.querySelectorAll('.og-tab')), i = l.indexOf(document.activeElement);
      if (e.key === 'ArrowRight' || e.key === 'ArrowLeft') { var j = (i + (e.key === 'ArrowRight' ? 1 : -1) + l.length) % l.length; l[j].focus(); l[j].click(); e.preventDefault(); }
    });
    introZone.addEventListener('click', function (e) { var b = e.target.closest('[data-aller]'); if (b) { var c = document.getElementById(b.getAttribute('data-aller')); if (c) aller(c, true); } });
    resume.addEventListener('click', function (e) { var b = e.target.closest('[data-aller]'); if (b) { var c = document.getElementById(b.getAttribute('data-aller')); if (c) aller(c, true); } });

    function ongletContenant(el) { var p = el && el.closest('.og-panel'); return p ? p.id.replace('onglet-', '') : null; }
    function ouvrir(id, maj) {
      actifs.forEach(function (o) {
        var on = o.id === id; panels[o.id].hidden = !on;
        var t = document.getElementById('tab-' + o.id); t.setAttribute('aria-selected', on ? 'true' : 'false'); t.tabIndex = on ? 0 : -1;
        if (on) tabs.scrollLeft = Math.max(0, t.offsetLeft - (tabs.clientWidth - t.offsetWidth) / 2);  // défilement horizontal seulement
      });
      if (maj && history.replaceState) history.replaceState(null, '', '#onglet-' + id);
      if (maj) { // en changeant d'onglet, on montre le début de l'onglet juste sous la barre
        var y = boite.getBoundingClientRect().top + window.scrollY - barre.offsetHeight - (haut ? haut.offsetHeight : 0) + 2;
        if (window.scrollY > y || boite.getBoundingClientRect().top > innerHeight * 0.55) window.scrollTo(0, y);
      }
      setTimeout(function () { window.dispatchEvent(new Event('resize')); }, 30);  // cartes de l'onglet ouvert
    }
    function aller(cible, eclat) {
      var o = ongletDe2(cible); if (o) ouvrir(o, false);
      if (cible.tagName === 'DETAILS') cible.open = true;
      var det = cible.closest('details'); if (det) det.open = true;
      var rep = cible.closest('section.og-replie'); if (rep) { rep.classList.remove('og-replie'); var hh = rep.querySelector(':scope > h2'); if (hh) hh.setAttribute('aria-expanded', 'true'); }
      setTimeout(function () {
        var y = cible.getBoundingClientRect().top + window.scrollY - barre.offsetHeight - (haut ? haut.offsetHeight : 0) - 12;
        window.scrollTo({ top: y, behavior: matchMedia('(prefers-reduced-motion:reduce)').matches ? 'auto' : 'smooth' });
        if (eclat) { cible.classList.remove('og-eclat'); void cible.offsetWidth; cible.classList.add('og-eclat'); }
        // 15/12/2026 : les rubriques en content-visibility:auto prennent leur vraie hauteur pendant le défilement ; la cible
        // (raccourcis « Jours fériés », « Sécurité »…) arrivait alors hors de l'écran : on recale une ou deux fois.
        [700, 1400].forEach(function (t) { setTimeout(function () {
          var d = cible.getBoundingClientRect().top - barre.offsetHeight - (haut ? haut.offsetHeight : 0) - 12;
          if (Math.abs(d) > 40) window.scrollBy({ top: d, behavior: 'auto' });
        }, t); });
      }, 30);
    }
    function ongletDe2(el) { return ongletContenant(el); }
    function depuisAncre(h, eclat) {
      if (!h) return false;
      var id = decodeURIComponent(h.replace(/^#/, ''));
      if (id.indexOf('onglet-') === 0) { var oid = id.slice(7); oid = panels[oid] ? oid : ANCIENS[oid]; if (oid && panels[oid] && actifs.some(function (o) { return o.id === oid; })) { ouvrir(oid, false); return true; } }
      var el = document.getElementById(id);
      if (el && boite.contains(el)) { aller(el, eclat); return true; }
      // 15/12/2026 (recherche universelle) : rubrique absente de cette fiche → rubrique voisine, sinon le bon onglet
      var alt = (VOISINES[id] || []).map(function (x) { return document.getElementById(x); }).filter(function (x) { return x && boite.contains(x); })[0];
      if (alt) { aller(alt, eclat); return true; }
      var oo = ONGLET_DE[id];
      if (oo && panels[oo] && actifs.some(function (o) { return o.id === oo; })) { ouvrir(oo, false); return true; }
      return false;
    }
    document.addEventListener('click', function (e) {
      var a = e.target.closest('a[href^="#"]'); if (!a) return;
      var h = a.getAttribute('href'); if (h.length < 2) return;
      if (depuisAncre(h, true)) { e.preventDefault(); if (history.replaceState) history.replaceState(null, '', h); }
    });
    window.addEventListener('hashchange', function () { depuisAncre(location.hash, true); });
    if (!depuisAncre(location.hash, false)) ouvrir(actifs[0].id, false);
    window.DME_ouvrirOnglet = function (id) { if (panels[id]) { ouvrir(id, true); barre.scrollIntoView(); } };

    // Recherche dans la fiche
    var q = cherche.querySelector('#og-q'), res = cherche.querySelector('#og-res'), minuterie = null, lieux = null, lieuxCharges = false;
    var slug = location.pathname.replace(/\/index\.html$/, '').replace(/\/$/, '').split('/').pop();
    function chargerLieux() {
      if (lieuxCharges) return Promise.resolve(lieux); lieuxCharges = true;
      return lireJson(root + 'villes/' + slug + '/lieux.json.gz').then(function (x) { lieux = x.lieux || []; return lieux; }).catch(function () { lieux = []; return lieux; });
    }
    function surligner(txt, t) {
      var n = norm(txt), i = n.indexOf(t); if (i < 0) return E(txt.slice(0, 140));
      var deb = Math.max(0, i - 50), fin = Math.min(txt.length, i + t.length + 90);
      return (deb ? '…' : '') + E(txt.slice(deb, i)) + '<mark>' + E(txt.slice(i, i + t.length)) + '</mark>' + E(txt.slice(i + t.length, fin)) + (fin < txt.length ? '…' : '');
    }
    function chercher() {
      var t = norm(q.value.trim());
      if (t.length < 2) { res.hidden = true; return; }
      var trouves = [], vus = new Set();
      boite.querySelectorAll('h2, h3, h4, p, li, td, dd, dt, summary, b').forEach(function (el) {
        if (trouves.length >= 40 || el.closest('.og-sous, .og-suivant, .q-sugg, .og-apercu')) return;
        if (el.querySelector('p, li, h3, td')) return;
        var txt = el.textContent.replace(/\s+/g, ' ').trim();
        if (txt.length < 2 || norm(txt).indexOf(t) < 0) return;
        var cle = txt.slice(0, 80); if (vus.has(cle)) return; vus.add(cle);
        var sec = el.closest('.og-panel > section'), tab = ongletContenant(el);
        trouves.push({ el: el, txt: txt, rub: sec ? titre(sec) : '', tab: tab });
      });
      var html = '';
      ONGLETS.forEach(function (o) {
        var l = trouves.filter(function (x) { return x.tab === o.id; }); if (!l.length) return;
        html += '<h4>' + E(o.nom) + '</h4>' + l.slice(0, 12).map(function (x) { return '<button type="button" data-i="' + trouves.indexOf(x) + '">' + surligner(x.txt, t) + '<small>' + E(x.rub) + '</small></button>'; }).join('');
      });
      res.innerHTML = html + '<div id="og-lieux"></div>' || '';
      res.hidden = false;
      if (window.DME_chercherPartout) {  // recherche universelle (15/12/2026) : rien n'est jamais sans issue
        res.insertAdjacentHTML('beforeend', '<button type="button" class="og-partout">🔎 « ' + E(q.value.trim()) + ' » ailleurs : tout le guide, ou poser la question</button>');
        res.querySelector('.og-partout').addEventListener('click', function () { var v = q.value.trim(); res.hidden = true; if (/\?$/.test(v) || v.split(/\s+/).length >= 3) window.DME_poser(v); else window.DME_chercherPartout(v); });
      }
      res.querySelectorAll('button[data-i]').forEach(function (b) { b.addEventListener('click', function () { var x = trouves[+b.getAttribute('data-i')]; res.hidden = true; aller(x.el, true); }); });
      chargerLieux().then(function (L) {
        if (norm(q.value.trim()) !== t) return;
        var l = (L || []).filter(function (f) { return norm(f.nom + ' ' + (f.adresse || '') + ' ' + (f.cuisine || '') + ' ' + f.type).indexOf(t) > -1; }).slice(0, 15);
        var z = res.querySelector('#og-lieux'); if (!z) return;
        if (l.length) z.innerHTML = '<h4>Adresses (' + l.length + (l.length === 15 ? ' et plus' : '') + ')</h4>' + l.map(function (f, i) {
          return '<button type="button" data-l="' + i + '"><b>' + surligner(f.nom, t) + '</b><small>' + E((NOMS_RUB[f.rubrique] || f.type) + ' · ' + f.type + (f.adresse ? ' · ' + f.adresse : '') + (f.distance_km && f.rubrique === 'alentours' ? ' · ' + String(f.distance_km).replace('.', ',') + ' km' : '')) + '</small></button>';
        }).join('');
        else if (!trouves.length) z.innerHTML = '<p class="og-vide">Rien ne correspond à « ' + E(q.value.trim()) + ' » dans cette fiche.</p>';
        z.querySelectorAll('button[data-l]').forEach(function (b) {
          b.addEventListener('click', function () {
            var f = l[+b.getAttribute('data-l')], sec = document.getElementById(f.rubrique) || document.getElementById('donnees-robots');
            res.hidden = true;
            if (!sec) return;
            aller(sec, false);
            var btn = sec.querySelector('.tout-voir[data-rub]');
            var appliquer = function () { var inp = sec.querySelector('.recherche-lieux, #dr-q'); if (inp) { inp.value = f.nom; inp.dispatchEvent(new Event('input')); } };
            if (btn) { btn.click(); setTimeout(appliquer, 700); } else appliquer();
          });
        });
      });
    }
    q.addEventListener('input', function () { clearTimeout(minuterie); minuterie = setTimeout(chercher, 180); });
    q.addEventListener('focus', function () { if (q.value.trim().length >= 2) res.hidden = false; chargerLieux(); });
    document.addEventListener('click', function (e) { if (!e.target.closest('.og-cherche')) res.hidden = true; });
    q.addEventListener('keydown', function (e) { if (e.key === 'Escape') { res.hidden = true; q.blur(); } if (e.key === 'Enter') { var b = res.querySelector('button'); if (b) b.click(); } });
  }

  function demarrer() {
    if (!/\/villes\//.test(location.pathname)) return; // seulement sur les fiches de villes
    var dyn = document.getElementById('fiche-dyn');
    if (dyn && !dyn.dataset.pret) return; // fiche légère : fiche.js appellera DME_onglets une fois construite
    var root = document.body.getAttribute('data-root') || '../../';
    var slug = location.pathname.replace(/\/index\.html$/, '').replace(/\/$/, '').split('/').pop();
    lireJson(root + 'villes/' + slug + '/donnees.json.gz').then(construire).catch(function () { construire(null); });
  }
  window.DME_onglets = demarrer;
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', demarrer); else demarrer();
})();
