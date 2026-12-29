/* Dix Mille Escales – application hors ligne, côté page (29/12/2026). Chargé sur toutes les pages.
   1. Installe le service worker (sw.js, à la racine) et lui demande de vérifier les mises à jour à chaque ouverture.
   2. Demande au navigateur de ne pas effacer les pages gardées (navigator.storage.persist).
   3. Bandeaux : « Nouvelle version — Recharger », « Hors connexion · données du … », « Connexion retrouvée ».
   La gestion du carnet (« Garder hors ligne », place utilisée, « Tout oublier ») est dans carnet.js. */
(function () {
  if (window.__dmeHL) return; window.__dmeHL = 1;
  var root = document.body.getAttribute('data-root') || '';
  var SW = 'serviceWorker' in navigator && (location.protocol === 'https:' || location.hostname === 'localhost' || location.hostname === '127.0.0.1');
  var MOIS = ['janvier', 'février', 'mars', 'avril', 'mai', 'juin', 'juillet', 'août', 'septembre', 'octobre', 'novembre', 'décembre'];
  function dateFr(iso) { var d = new Date(iso); return isNaN(d) ? '' : d.getDate() + (d.getDate() === 1 ? 'er' : '') + ' ' + MOIS[d.getMonth()] + ' ' + d.getFullYear(); }

  var css = '.hl-bandeau{position:fixed;left:50%;transform:translateX(-50%);bottom:calc(5.2rem + env(safe-area-inset-bottom,0px));z-index:9999;'
    + 'display:flex;align-items:center;gap:.6rem;max-width:calc(100% - 1.5rem);padding:.55rem .6rem .55rem 1rem;border-radius:999px;'
    + 'background:#12313B;color:#fff;font:500 .92rem/1.3 system-ui,sans-serif;box-shadow:0 6px 24px rgba(0,0,0,.25)}'
    + '.hl-bandeau button{font:inherit;font-weight:600;min-height:40px;padding:.35rem .9rem;border:0;border-radius:999px;background:#fff;color:#12313B;cursor:pointer}'
    + '.hl-bandeau .hl-x{background:transparent;color:#fff;padding:.35rem .55rem}'
    + '.hl-bandeau.hl-hors{background:#5b4a12}';
  function bandeau(id, texte, bouton, action, classe) {
    if (document.getElementById(id)) return;
    if (!document.getElementById('hl-css')) { var st = document.createElement('style'); st.id = 'hl-css'; st.textContent = css; document.head.appendChild(st); }
    var d = document.createElement('div'); d.id = id; d.className = 'hl-bandeau' + (classe ? ' ' + classe : ''); d.setAttribute('role', 'status');
    var s = document.createElement('span'); s.textContent = texte; d.appendChild(s);
    if (bouton) { var b = document.createElement('button'); b.type = 'button'; b.textContent = bouton; b.onclick = action; d.appendChild(b); }
    var x = document.createElement('button'); x.type = 'button'; x.className = 'hl-x'; x.setAttribute('aria-label', 'Fermer'); x.textContent = '✕';
    x.onclick = function () { d.remove(); }; d.appendChild(x);
    document.body.appendChild(d);
  }
  function recharger() { location.reload(); }

  // Page servie sans réseau : le service worker y a mis la date de la copie
  var m = document.querySelector('meta[name="dme-hors-ligne"]');
  if (m) {
    var dt = dateFr(m.getAttribute('content'));
    bandeau('hl-hors', 'Hors connexion' + (dt ? ' · données du ' + dt : ' · copie gardée'), '', null, 'hl-hors');
    document.documentElement.setAttribute('data-hors-ligne', '1');
  }
  // Sans réseau, la page peut aussi venir du cache du navigateur (sans le repère du service worker) : on demande alors la date de la copie
  if (!m && navigator.onLine === false) {
    if (SW && navigator.serviceWorker.controller) {
      navigator.serviceWorker.addEventListener('message', function (e) {
        if (!e.data || e.data.dateCopie === undefined) return; var dc = dateFr(e.data.dateCopie);
        bandeau('hl-hors', 'Hors connexion' + (dc ? ' · données du ' + dc : ' · copie gardée'), '', null, 'hl-hors');
      });
      navigator.serviceWorker.controller.postMessage({ date: location.href });
    } else bandeau('hl-hors', 'Hors connexion · copie gardée', '', null, 'hl-hors');
    document.documentElement.setAttribute('data-hors-ligne', '1');
  }
  window.addEventListener('offline', function () { bandeau('hl-hors', 'Hors connexion · les pages gardées restent lisibles', '', null, 'hl-hors'); });
  window.addEventListener('online', function () {
    var h = document.getElementById('hl-hors'); if (h) h.remove();
    if (m) bandeau('hl-maj', 'Connexion retrouvée', 'Recharger', recharger);
  });

  if (!SW) return;
  var avant = !!navigator.serviceWorker.controller, recharge = false;
  navigator.serviceWorker.register(root + 'sw.js', { updateViaCache: 'none' }).then(function (reg) {
    function verifier() { try { reg.update(); } catch (e) {} }
    document.addEventListener('visibilitychange', function () { if (document.visibilityState === 'visible' && navigator.onLine !== false) verifier(); });
    setInterval(function () { if (document.visibilityState === 'visible' && navigator.onLine !== false) verifier(); }, 30 * 60 * 1000);
  }).catch(function () {});
  // Nouvelle version installée pendant que la page est ouverte : petit bandeau (la page suivante sera de toute façon à jour)
  navigator.serviceWorker.addEventListener('controllerchange', function () {
    if (!avant || recharge) { avant = true; return; }
    bandeau('hl-maj', 'Nouvelle version', 'Recharger', function () { recharge = true; recharger(); });
  });
  // Pages gardées : demander qu'elles ne soient pas effacées quand le téléphone manque de place
  try { if (navigator.storage && navigator.storage.persist) navigator.storage.persisted().then(function (p) { if (!p) navigator.storage.persist(); }).catch(function () {}); } catch (e) {}
})();
