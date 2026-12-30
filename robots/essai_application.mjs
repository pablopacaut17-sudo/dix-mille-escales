#!/usr/bin/env node
/* Essai « application hors ligne » de bout en bout (séance « Réparation hors ligne » du 30/12/2026, demande de Pablo :
   « Le hors ligne ne marche pas sur les deux sites »). Même fichier dans les deux dépôts (Cotes & Routes et Dix Mille Escales).

   Scénario, pour chaque navigateur (Chromium en Pixel 7 = Android, WebKit en iPhone 13 = Safari) :
     1. ouvrir la page de départ du manifeste en 4G LENTE (serveur intermédiaire qui ralentit tout : 1,6 Mbit/s, 150 ms),
        attendre que le service worker contrôle la page et que l'application se dise prête (temps, fichiers gardés, poids) ;
     2. ouvrir 3 pages ;
     3. couper le réseau ;
     4. recharger l'accueil, les 3 pages et une page jamais vue (jamais de page blanche ni d'erreur du navigateur) ;
     5. fermer, rouvrir avec le même stockage, toujours sans réseau (comme une application relancée en mode avion).
   Plus un scénario « ouverture courte » : l'application ouverte 12 s seulement (--court) en 4G lente, fermée, rouverte en mode avion.

   node essai_application.mjs --site cr|dme [--dossier <copie locale>] [--distant https://…/] [--rapide]
        [--navigateurs chromium,webkit] [--json rapport.json]
   Par défaut : le site EN LIGNE passé par le serveur ralentisseur (http://127.0.0.1, sûr pour un service worker). */
import http from 'node:http';
import https from 'node:https';
import fs from 'node:fs';
import path from 'node:path';
import zlib from 'node:zlib';
import os from 'node:os';
import { createRequire } from 'node:module';
const require = createRequire(import.meta.url);
let pw;
try { pw = require('playwright'); } catch (e) { pw = require(path.join(process.cwd(), 'node_modules', 'playwright')); }

const arg = (n, d) => { const i = process.argv.indexOf('--' + n); return i < 0 ? d : (process.argv[i + 1] && !process.argv[i + 1].startsWith('--') ? process.argv[i + 1] : true); };
const SITE = arg('site', 'cr');
const CONF = {
  cr: { chemin: '/cotes-et-routes/', distant: 'https://pablopacaut17-sudo.github.io', depart: './#accueil',
        pages: ['#aeroport', 'f/air-france.html', 'f/airbus-a320.html'], jamais: 'f/airbus-a380.html', voyant: '#crVoyant' },
  dme: { chemin: '/dix-mille-escales/', distant: 'https://pablopacaut17-sudo.github.io', depart: './',
         pages: (process.env.DME_VILLES || 'villes/lyon-fr/,villes/annecy-fr/,carnet/').split(','), jamais: process.env.DME_JAMAIS || 'villes/nantes-fr/', voyant: '#dmeVoyant' },
}[SITE];
if (arg('pages')) CONF.pages = String(arg('pages')).split(',');
if (arg('jamais')) CONF.jamais = String(arg('jamais'));
const DOSSIER = arg('dossier', ''), RAPIDE = !!arg('rapide'), DISTANT = arg('distant', CONF.distant);
const NAVS = String(arg('navigateurs', 'chromium,webkit')).split(',');
const COURT = +arg('court', 12); // secondes d'ouverture du scénario « ouverture courte »
const DEBIT = (RAPIDE ? 50e6 : +arg('debit', 1.6) * 1e6) / 8, LATENCE = RAPIDE ? 5 : +arg('latence', 150); // octets/s, ms (--debit en Mbit/s)

/* ---------- Serveur ralentisseur : copie locale (comme GitHub Pages) ou relais vers le site en ligne ---------- */
let libre = 0; // débit partagé par toutes les réponses (une seule « antenne »)
function envoyerLent(res, buf) {
  let i = 0; const morceau = 16384;
  (function suite() {
    if (i >= buf.length) return res.end();
    const b = buf.subarray(i, i + morceau); i += morceau;
    const t = Date.now(); libre = Math.max(libre, t) + (b.length / DEBIT) * 1000;
    setTimeout(() => { if (!res.destroyed) { res.write(b); suite(); } }, Math.max(0, libre - t));
  })();
}
const TYPES = { '.html': 'text/html; charset=utf-8', '.js': 'application/javascript; charset=utf-8', '.mjs': 'application/javascript', '.css': 'text/css; charset=utf-8',
  '.json': 'application/json; charset=utf-8', '.webmanifest': 'application/manifest+json', '.svg': 'image/svg+xml', '.png': 'image/png', '.jpg': 'image/jpeg',
  '.webp': 'image/webp', '.woff2': 'font/woff2', '.txt': 'text/plain; charset=utf-8', '.xml': 'application/xml', '.gz': 'application/gzip', '.ico': 'image/x-icon' };
const COMPRIMER = /^(text|application\/(javascript|json|manifest|xml))|svg/;
const compteur = { requetes: 0, octets: 0 };
let coupe = false; // réseau coupé : le serveur refuse tout (vrai mode avion, même pour le service worker)
function servir(req, res) {
  if (coupe) return req.socket.destroy();
  const u = new URL(req.url, 'http://x');
  setTimeout(async () => {
    compteur.requetes++;
    try {
      if (!u.pathname.startsWith(CONF.chemin)) { res.writeHead(404); return res.end('404'); }
      let corps, type, statut = 200, entetes = {};
      if (DOSSIER) {
        let p = path.join(DOSSIER, decodeURIComponent(u.pathname.slice(CONF.chemin.length)));
        if (fs.existsSync(p) && fs.statSync(p).isDirectory()) {
          if (!u.pathname.endsWith('/')) { res.writeHead(301, { Location: u.pathname + '/' + u.search }); return res.end(); }
          p = path.join(p, 'index.html');
        }
        if (!fs.existsSync(p)) { statut = 404; corps = Buffer.from('<!doctype html><title>404</title><h1>404</h1>'); type = TYPES['.html']; }
        else { corps = fs.readFileSync(p); type = TYPES[path.extname(p)] || 'application/octet-stream'; const st = fs.statSync(p);
          entetes['Last-Modified'] = st.mtime.toUTCString(); entetes.ETag = '"' + st.size + '-' + (+st.mtime) + '"'; }
        entetes['Cache-Control'] = 'max-age=600';
        if (entetes.ETag && req.headers['if-none-match'] === entetes.ETag) { res.writeHead(304, entetes); return res.end(); } // comme GitHub Pages
      } else {
        const r = await new Promise((ok, ko) => https.get(DISTANT + u.pathname + u.search, { headers: { 'Accept-Encoding': 'identity', 'User-Agent': 'essai-application' } }, ok).on('error', ko));
        const bouts = []; for await (const b of r) bouts.push(b); corps = Buffer.concat(bouts);
        statut = r.statusCode; type = r.headers['content-type'] || 'application/octet-stream';
        for (const k of ['last-modified', 'etag', 'cache-control', 'location']) if (r.headers[k]) entetes[k] = String(r.headers[k]).replace(DISTANT, '');
      }
      entetes['Content-Type'] = type; entetes.Vary = 'Accept-Encoding';
      if (COMPRIMER.test(type) && /gzip/.test(req.headers['accept-encoding'] || '') && corps.length > 1000) { corps = zlib.gzipSync(corps); entetes['Content-Encoding'] = 'gzip'; }
      entetes['Content-Length'] = corps.length; compteur.octets += corps.length;
      res.writeHead(statut, entetes);
      if (req.method === 'HEAD') return res.end();
      envoyerLent(res, corps);
    } catch (e) { try { res.writeHead(502); res.end(String(e)); } catch (x) {} }
  }, LATENCE);
}

/* ---------- Outils de page ---------- */
const etatApp = page => page.evaluate(async (voyant) => {
  const sw = 'serviceWorker' in navigator;
  const reg = sw ? await navigator.serviceWorker.getRegistration() : null;
  let n = 0, poids = 0, noms = [];
  try { noms = await caches.keys(); for (const k of noms) { const c = await caches.open(k); const ks = await c.keys(); n += ks.length;
    for (const q of ks) { const r = await c.match(q); poids += +(r.headers.get('content-length') || r.headers.get('x-cr-taille') || 0); } } } catch (e) {}
  const v = document.querySelector(voyant);
  return { sw, controle: sw && !!navigator.serviceWorker.controller, actif: !!(reg && reg.active && reg.active.state === 'activated'),
    installe: !!(reg && reg.installing), attente: !!(reg && reg.waiting), fichiers: n, poids, caches: noms, voyant: v ? v.textContent.trim().replace(/\s+/g, ' ') : '' };
}, CONF.voyant).catch(e => ({ erreur: String(e).slice(0, 120) }));
async function lirePage(page) {
  return page.evaluate(() => {
    const t = (document.body && document.body.innerText || '').trim();
    return { url: location.href, titre: document.title, texte: t.length, debut: t.slice(0, 140).replace(/\s+/g, ' '),
      horsConnexion: /hors connexion|pas de connexion|hors ligne/i.test(t.slice(0, 3000)),
      listeGardees: !!document.querySelector('[data-pages-gardees] a, #hlListe a') };
  }).catch(e => ({ erreur: String(e).slice(0, 120) }));
}
async function ouvrir(page, url, attente) {
  const r = { url };
  try { const rep = await page.goto(url, { waitUntil: 'load', timeout: 90000 }); r.statut = rep ? rep.status() : 0; }
  catch (e) { r.erreur = String(e.message || e).split('\n')[0].slice(0, 140); }
  await page.waitForTimeout(attente || 1500);
  Object.assign(r, await lirePage(page));
  r.blanche = !r.erreur && (r.texte || 0) < 40;
  r.bon = !r.erreur && !r.blanche && !/^chrome-error|^about:blank/.test(r.url || '') && !/ERR_|net::|introuvable/i.test(r.titre || '');
  return r;
}

async function scenario(nom, BASE) {
  const type = nom === 'webkit' ? pw.webkit : pw.chromium;
  const appareil = nom === 'webkit' ? pw.devices['iPhone 13'] : pw.devices['Pixel 7'];
  const { defaultBrowserType, ...opts } = appareil;
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'essai-' + nom + '-'));
  const R = { navigateur: nom === 'webkit' ? 'WebKit (iPhone 13, Safari)' : 'Chromium (Pixel 7, Android)', etapes: [], problemes: [] };
  const pb = t => { R.problemes.push(t); console.log('  ✗ ' + t); };
  let ctx = await type.launchPersistentContext(dir, { ...opts, locale: 'fr-FR', serviceWorkers: 'allow' });
  let page = ctx.pages()[0] || await ctx.newPage();
  const erreursJs = []; page.on('pageerror', e => erreursJs.push(String(e).slice(0, 120)));
  // 1. Ouverture en 4G lente
  const t0 = Date.now(); const avant = { ...compteur };
  const a = await ouvrir(page, BASE + CONF.depart, 500);
  R.accueil_en_ligne = { charge_s: +((Date.now() - t0) / 1000).toFixed(1), bon: a.bon };
  let controle = null, pret = null, e = {};
  for (let i = 0; i < 240; i++) { // au plus 4 min
    e = await etatApp(page); const s = (Date.now() - t0) / 1000;
    if (e.controle && controle == null) controle = s;
    if (e.controle && pret == null && (/prêt/i.test(e.voyant) || (!e.voyant && e.actif && !e.installe && i > 5))) pret = s;
    if (controle != null && pret != null) break;
    await page.waitForTimeout(1000);
  }
  R.service_worker = { controle_s: controle, pret_s: pret, fichiers: e.fichiers, poids_ko: Math.round((e.poids || 0) / 1024), caches: e.caches, voyant: e.voyant,
    requetes: compteur.requetes - avant.requetes, transfere_ko: Math.round((compteur.octets - avant.octets) / 1024) };
  console.log(`  service worker : contrôle ${controle} s, prêt ${pret} s, ${e.fichiers} fichiers gardés (${R.service_worker.poids_ko} Ko), voyant « ${e.voyant} »`);
  if (controle == null) pb('le service worker ne contrôle jamais la page (4 min)');
  if (pret == null) pb('l’application ne se dit jamais prête (4 min)');
  if (!e.voyant) pb('pas de voyant « Hors ligne » sur l’accueil');
  // 2. Trois pages
  for (const p of CONF.pages) { const r = await ouvrir(page, BASE + p, 3000); R.etapes.push({ etape: 'en ligne', ...r }); if (!r.bon) pb('en ligne, page en échec : ' + p); }
  await page.waitForTimeout(3000);
  // 3-4. Réseau coupé
  await ctx.setOffline(true); coupe = true;
  for (const p of [CONF.depart, ...CONF.pages]) { const r = await ouvrir(page, BASE + p); R.etapes.push({ etape: 'hors ligne', ...r }); if (!r.bon) pb('hors ligne, page en échec : ' + p + ' (' + (r.erreur || (r.blanche ? 'page blanche' : r.titre)) + ')'); }
  const j = await ouvrir(page, BASE + CONF.jamais); R.etapes.push({ etape: 'hors ligne, jamais vue', ...j });
  if (!j.bon || !j.horsConnexion) pb('page jamais vue : pas de page « hors connexion » (' + (j.erreur || j.debut) + ')');
  else if (!j.listeGardees) pb('page jamais vue : pas de liste des pages gardées');
  await ctx.close();
  // 5. Relance de l'application, en mode avion
  ctx = await type.launchPersistentContext(dir, { ...opts, locale: 'fr-FR', serviceWorkers: 'allow', offline: true });
  page = ctx.pages()[0] || await ctx.newPage();
  for (const p of [CONF.depart, CONF.pages[1], CONF.jamais]) { const r = await ouvrir(page, BASE + p, 2500); R.etapes.push({ etape: 'relancée hors ligne', ...r });
    if (p === CONF.depart) R.voyant_hors_ligne = (await etatApp(page)).voyant;
    if (!r.bon) pb('relancée hors ligne, page en échec : ' + p + ' (' + (r.erreur || (r.blanche ? 'page blanche' : r.titre)) + ')'); }
  await ctx.close(); fs.rmSync(dir, { recursive: true, force: true }); coupe = false;
  // Ouverture courte : COURT s en 4G lente (on regarde l'accueil puis on ferme), puis mode avion
  const dir2 = fs.mkdtempSync(path.join(os.tmpdir(), 'essai-court-'));
  ctx = await type.launchPersistentContext(dir2, { ...opts, locale: 'fr-FR', serviceWorkers: 'allow' });
  page = ctx.pages()[0] || await ctx.newPage();
  const tc = Date.now(); await ouvrir(page, BASE + CONF.depart, 200); await page.waitForTimeout(Math.max(0, COURT * 1000 - (Date.now() - tc)));
  await ctx.close(); coupe = true;
  ctx = await type.launchPersistentContext(dir2, { ...opts, locale: 'fr-FR', serviceWorkers: 'allow', offline: true });
  page = ctx.pages()[0] || await ctx.newPage();
  const c = await ouvrir(page, BASE + CONF.depart, 2500); R.ouverture_courte = { secondes: COURT, ...c };
  if (!c.bon) pb('ouverte ' + COURT + ' s puis mode avion : la page de départ ne s’ouvre pas (' + (c.erreur || (c.blanche ? 'page blanche' : c.titre)) + ')');
  await ctx.close(); fs.rmSync(dir2, { recursive: true, force: true }); coupe = false;
  R.erreurs_js = [...new Set(erreursJs)].slice(0, 8);
  return R;
}

const serveur = http.createServer(servir);
await new Promise(ok => serveur.listen(0, '127.0.0.1', ok));
const BASE = `http://127.0.0.1:${serveur.address().port}${CONF.chemin}`;
console.log(`Essai application hors ligne — ${SITE} — ${DOSSIER ? 'copie locale ' + DOSSIER : 'site en ligne ' + DISTANT + CONF.chemin} — ${RAPIDE ? 'réseau rapide' : 'réseau lent (' + (DEBIT * 8 / 1e6).toLocaleString('fr-FR') + ' Mbit/s, ' + LATENCE + ' ms)'}`);
const rapport = { site: SITE, date: new Date().toISOString().slice(0, 16).replace('T', ' '), source: DOSSIER ? 'copie locale' : DISTANT + CONF.chemin, reseau: RAPIDE ? 'rapide' : '4G lente', resultats: [] };
for (const n of NAVS) {
  console.log('— ' + n);
  try { rapport.resultats.push(await scenario(n, BASE)); }
  catch (e) { console.log('  ✗ essai impossible : ' + String(e.message || e).split('\n')[0]); rapport.resultats.push({ navigateur: n, problemes: ['essai impossible : ' + String(e.message || e).split('\n')[0].slice(0, 200)] }); }
}
serveur.close();
const total = rapport.resultats.reduce((s, r) => s + r.problemes.length, 0);
rapport.problemes = total;
console.log(total ? `\n${total} problème(s).` : '\nTout passe.');
if (arg('json')) fs.writeFileSync(String(arg('json')), JSON.stringify(rapport, null, 1));
process.exit(0);
