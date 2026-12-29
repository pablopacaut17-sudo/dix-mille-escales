/* Dix Mille Escales – application hors ligne (29/12/2026, demande de Pablo : « qu'elle marche sans réseau et se mette à jour toute seule »).
   Copié à la racine du site par build.py (sw.js), qui met la date de la publication dans VERSION : chaque publication
   change ce fichier, le téléphone installe la nouvelle version tout seul (sans réinstaller l'application).
   - En ligne : toujours le réseau d'abord (la version la plus récente) ; une copie est gardée au passage.
   - Hors ligne : la copie gardée. Trois réserves :
       « coquille » : accueil, page Mon carnet, fichiers static/ (scripts, style, index de recherche, icônes) ;
       « vues »     : les dernières pages consultées (villes, pays…) et leurs données, 300 pages au plus (les plus anciennes effacées) ;
       « carnet »   : les villes et pays gardés exprès (« Garder hors ligne »), sans limite, jusqu'à ce qu'on les retire.
   - Une page jamais vue affiche un message clair. Aucune donnée n'est envoyée nulle part. */
var VERSION = '__VERSION__';
var COQUILLE = 'dme-coquille', VUES = 'dme-vues', CARNET = 'dme-carnet-v1', MAX_PAGES = 300, MAX_DONNEES = 900;
var BASE = new URL('./', self.location).href;  // …/dix-mille-escales/
var ESSENTIELS = ['', 'carnet/', 'static/style.css', 'static/app.js', 'static/fiche.js', 'static/questions.js', 'static/recherche.js', 'static/lieux.js',
  'static/onglets.js', 'static/carte.js', 'static/carnet.js', 'static/nav.js', 'static/langue.js', 'static/leger.js', 'static/hors-ligne.js',
  'static/index.json', 'static/recherche.json', 'static/accueil.json', 'static/accueil-1.json', 'static/compteur.json', 'static/reponses.json', 'static/manifest.webmanifest',
  'static/icones/favicon.svg', 'static/icones/icon-192.png', 'static/icones/icon-512.png', 'static/icones/apple-touch-icon.png'];
// Données des villes rangées hors du site principal (deuxième et troisième espaces, copies de secours)
var DONNEES = /^https:\/\/(pablopacaut17-sudo\.github\.io\/dme-donnees\/|raw\.githubusercontent\.com\/pablopacaut17-sudo\/)/;

function dateDuJour() { return new Date().toISOString(); }
function avecDate(rep) {  // copie de la réponse, avec la date où elle a été gardée (pour « données du … »)
  return rep.clone().blob().then(function (b) {
    var h = new Headers(rep.headers); h.set('X-DME-Garde', dateDuJour());
    return new Response(b, { status: rep.status, statusText: rep.statusText, headers: h });
  });
}
function garderDans(nom, cle, rep) {
  return avecDate(rep).then(function (r) { return caches.open(nom).then(function (c) { return c.put(cle, r); }); }).catch(function () {});
}
function elaguer() {  // 300 pages vues au plus, et leurs données : les plus anciennes partent d'abord
  return caches.open(VUES).then(function (c) {
    return c.keys().then(function (ks) {
      var pages = ks.filter(function (k) { return !/\.json(\.gz)?$/.test(k.url); }), autres = ks.filter(function (k) { return /\.json(\.gz)?$/.test(k.url); });
      var trop = pages.slice(0, Math.max(0, pages.length - MAX_PAGES)).concat(autres.slice(0, Math.max(0, autres.length - MAX_DONNEES)));
      return Promise.all(trop.map(function (k) { return c.delete(k); }));
    });
  }).catch(function () {});
}
function cleDe(url) { var u = new URL(url); u.hash = ''; u.search = ''; return u.href.replace(/\/index\.html$/, '/'); }  // une seule copie par adresse

self.addEventListener('install', function (e) {
  self.skipWaiting();  // la nouvelle version prend la place tout de suite
  e.waitUntil(caches.open(COQUILLE).then(function (c) {
    return Promise.all(ESSENTIELS.map(function (f) {
      return fetch(BASE + f, { cache: 'no-cache' }).then(function (r) { if (r.ok) return avecDate(r).then(function (x) { return c.put(BASE + f, x); }); }).catch(function () {});
    }));
  }));
});
self.addEventListener('activate', function (e) {
  e.waitUntil(caches.keys().then(function (ks) {
    // Anciennes réserves (avant le 29/12/2026) : « dme-statique-v1 » est remplacée par la coquille ; le carnet est gardé.
    return Promise.all(ks.filter(function (k) { return k === 'dme-statique-v1'; }).map(function (k) { return caches.delete(k); }));
  }).then(function () { return self.clients.claim(); }));
});

self.addEventListener('message', function (e) {
  var m = e.data || {};
  if (m.version && e.source) e.source.postMessage({ version: VERSION });
  // Page servie par le cache du navigateur sans réseau (moins de 10 min) : la page demande la date de sa copie gardée
  if (m.date && e.source) e.waitUntil(chercher(cleDe(m.date), null).then(function (x) {
    e.source.postMessage({ dateCopie: (x && x.headers.get('X-DME-Garde')) || '' });
  }).catch(function () {}));
  if (m.garder) e.waitUntil(caches.open(CARNET).then(function (c) {
    return Promise.all(m.garder.map(function (u) {
      return fetch(u, { cache: 'no-cache' }).then(function (r) { if (r.ok) return avecDate(r).then(function (x) { return c.put(cleDe(u), x); }); }).catch(function () {});
    }));
  }).then(function () { if (e.source) e.source.postMessage({ garde: true }); }));
  if (m.oublier) e.waitUntil(caches.open(CARNET).then(function (c) {
    var bout = m.oublier.indexOf('pays:') === 0 ? '/pays/' + m.oublier.slice(5) + '/' : '/villes/' + m.oublier + '/';
    return c.keys().then(function (ks) { return Promise.all(ks.filter(function (k) { return k.url.indexOf(bout) > -1; }).map(function (k) { return c.delete(k); })); });
  }));
});

function pageAbsente() {
  return new Response('<!doctype html><html lang="fr"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>Pas de connexion – Dix Mille Escales</title>'
    + '<body style="font-family:system-ui,sans-serif;padding:1.5em;max-width:34em;margin:auto;line-height:1.5;color:#12313B;background:#EEF3F1">'
    + '<h1 style="font-size:1.5em">Pas de connexion</h1><p>Cette page n’a pas encore été gardée sur cet appareil, elle ne peut donc pas s’afficher sans réseau.</p>'
    + '<p>Ce qui marche sans réseau : l’accueil et la recherche, les pages déjà consultées (les 300 dernières) et les villes et pays gardés avec « Garder hors ligne ».</p>'
    + '<p><a href="' + BASE + '" style="display:inline-block;padding:.7em 1.1em;background:#12313B;color:#fff;border-radius:999px;text-decoration:none;margin:.3em .3em 0 0">Accueil</a>'
    + '<a href="' + BASE + 'carnet/" style="display:inline-block;padding:.7em 1.1em;border:1px solid #12313B;color:#12313B;border-radius:999px;text-decoration:none;margin-top:.3em">Mon carnet</a></p>'
    + '<p><button onclick="location.reload()" style="font:inherit;padding:.6em 1em;border-radius:999px;border:1px solid #888;background:#fff">Réessayer</button></p></body></html>',
    { status: 503, headers: { 'Content-Type': 'text/html; charset=utf-8' } });
}
function chercher(cle, req) {
  return caches.match(cle, { ignoreSearch: true }).then(function (x) { return x || (req ? caches.match(req, { ignoreSearch: true }) : null); });
}
function marquer(rep) {  // page servie sans réseau : on l'indique à la page (bandeau « Hors connexion · données du … »)
  var d = rep.headers.get('X-DME-Garde') || '';
  if (!/text\/html/.test(rep.headers.get('Content-Type') || '')) return rep;
  return rep.text().then(function (t) {
    var meta = '<meta name="dme-hors-ligne" content="' + d + '">';
    t = t.indexOf('</head>') > -1 ? t.replace('</head>', meta + '</head>') : meta + t;
    return new Response(t, { status: 200, headers: { 'Content-Type': 'text/html; charset=utf-8' } });
  });
}
function reseau(req, delai) {  // le réseau, abandonné après « delai » ms quand une copie existe (réseau très lent)
  return new Promise(function (ok, ko) {
    var t = delai ? setTimeout(function () { ko(new Error('lent')); }, delai) : 0;
    fetch(req).then(function (r) { clearTimeout(t); ok(r); }, function (err) { clearTimeout(t); ko(err); });
  });
}

self.addEventListener('fetch', function (e) {
  var r = e.request;
  if (r.method !== 'GET' || r.headers.has('range')) return;
  var url = r.url, meme = url.indexOf(BASE) === 0, donnees = DONNEES.test(url);
  if (!meme && !donnees) return;  // météo du jour, IA, cartes : toujours en direct, jamais gardés
  if (meme && /\/sw\.js$/.test(url)) return;
  var navigation = r.mode === 'navigate' || (r.destination === 'document');
  var statique = meme && url.indexOf(BASE + 'static/') === 0;
  var cle = cleDe(url);
  var reserve = statique ? COQUILLE : (url === BASE || cle === BASE ? COQUILLE : VUES);
  e.respondWith(chercher(cle, null).then(function (copie) {
    return reseau(r, navigation && copie ? 7000 : 0).then(function (rep) {
      var meme_copie = reserve === COQUILLE && copie && rep && rep.headers.get('ETag') && rep.headers.get('ETag') === copie.headers.get('ETag');  // inchangé : pas de réécriture
      if (rep && rep.ok && !meme_copie && (rep.type === 'basic' || rep.type === 'cors' || rep.type === 'default')) {
        e.waitUntil(garderDans(reserve, cle, rep.clone()).then(function () { return reserve === VUES ? elaguer() : null; }));
        // Une page déjà dans le carnet est rafraîchie au passage
        e.waitUntil(caches.open(CARNET).then(function (c) { return c.match(cle).then(function (x) { if (x) return garderDans(CARNET, cle, rep.clone()); }); }).catch(function () {}));
      }
      return rep;
    }).catch(function () {
      if (copie) return navigation ? marquer(copie) : copie;
      return chercher(cle, r).then(function (x) {
        if (x) return navigation ? marquer(x) : x;
        if (navigation) return pageAbsente();
        return Response.error();
      });
    });
  }));
});
