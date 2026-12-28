/* BasketSpot — service worker : appli disponible hors ligne après la 1re visite. */
const VERSION = 'bs-2026-12-28d';
const SHELL = ['./', 'index.html', 'manifest.webmanifest', 'icons/icon-192.png', 'icons/icon-512.png',
  'vendor/leaflet/leaflet.js', 'vendor/leaflet/leaflet.css', 'vendor/markercluster/leaflet.markercluster.js',
  'vendor/markercluster/MarkerCluster.css', 'vendor/markercluster/MarkerCluster.Default.css',
  'vendor/lucide.min.js', 'vendor/supabase.js', 'data/terrains.js', 'data/photos.js', 'data/clubs.js', 'data/niveaux.js', 'data/en.js',
  'vendor/fonts/archivo-latin-700-normal.woff2', 'vendor/fonts/archivo-latin-800-normal.woff2', 'vendor/fonts/archivo-latin-900-normal.woff2', 'vendor/fonts/archivo-latin-ext-700-normal.woff2', 'vendor/fonts/archivo-latin-ext-800-normal.woff2', 'vendor/fonts/archivo-latin-ext-900-normal.woff2', 'vendor/fonts/fonts.css', 'vendor/fonts/fraunces-latin-500-italic.woff2', 'vendor/fonts/fraunces-latin-500-normal.woff2', 'vendor/fonts/fraunces-latin-ext-500-italic.woff2', 'vendor/fonts/fraunces-latin-ext-500-normal.woff2', 'vendor/fonts/inter-latin-400-normal.woff2', 'vendor/fonts/inter-latin-500-normal.woff2', 'vendor/fonts/inter-latin-600-normal.woff2', 'vendor/fonts/inter-latin-700-normal.woff2', 'vendor/fonts/inter-latin-ext-400-normal.woff2', 'vendor/fonts/inter-latin-ext-500-normal.woff2', 'vendor/fonts/inter-latin-ext-600-normal.woff2', 'vendor/fonts/inter-latin-ext-700-normal.woff2'];
self.addEventListener('install', e => {
  e.waitUntil(caches.open(VERSION).then(c => c.addAll(SHELL)).then(() => self.skipWaiting()));
});
self.addEventListener('activate', e => {
  e.waitUntil(caches.keys().then(keys => Promise.all(keys.filter(k => k !== VERSION).map(k => caches.delete(k)))).then(() => self.clients.claim()));
});
self.addEventListener('fetch', e => {
  const req = e.request;
  if (req.method !== 'GET') return;
  const url = new URL(req.url);
  // Météo et géocodage : toujours en direct (pas de cache).
  if (/open-meteo|geopf|equipements\.sports\.gouv\.fr|supabase\.co/.test(url.hostname)) return;
  if (req.mode === 'navigate') {
    // Seul l'accueil est l'appli : les autres pages (villes, CGU, espace clubs…) ne doivent jamais prendre sa place en cache.
    const home = new URL('./', self.location).pathname;
    if (url.origin !== self.location.origin || (url.pathname !== home && url.pathname !== home + 'index.html')) {
      // Autre page : réseau direct ; sans réseau, retour à l'accueil de l'appli.
      e.respondWith(fetch(req).catch(() => Response.redirect(new URL('./', self.location).href)));
      return;
    }
    // Appli : réseau d'abord (pour recevoir les mises à jour), cache en secours.
    e.respondWith(fetch(req).then(r => { if (r.ok) { const copy = r.clone(); caches.open(VERSION).then(c => c.put('index.html', copy)); } return r; })
      .catch(() => caches.match('index.html')));
    return;
  }
  // Logos, icônes, bibliothèques, fonds de carte : cache d'abord.
  e.respondWith(caches.match(req).then(hit => hit || fetch(req).then(r => {
    if (r.ok || r.type === 'opaque') { const copy = r.clone(); caches.open(VERSION).then(c => c.put(req, copy)); }
    return r;
  })));
});

/* Notifications de match (envoyées par la fonction Supabase « push »). */
self.addEventListener('push', e => {
  let d = {};
  try { d = e.data ? e.data.json() : {}; } catch (_) { d = { title: 'BasketSpot', body: e.data ? e.data.text() : '' }; }
  e.waitUntil(self.registration.showNotification(d.title || 'BasketSpot', {
    body: d.body || '', tag: d.tag || undefined, icon: 'icons/icon-192.png', badge: 'icons/favicon-96.png',
    data: { url: d.url || './' }
  }));
});
self.addEventListener('notificationclick', e => {
  e.notification.close();
  const url = (e.notification.data && e.notification.data.url) || './';
  e.waitUntil(self.clients.matchAll({ type: 'window', includeUncontrolled: true }).then(list => {
    for (const c of list) if ('focus' in c) { c.navigate ? c.navigate(url).then(w => (w || c).focus()).catch(() => c.focus()) : c.focus(); return; }
    return self.clients.openWindow(url);
  }));
});
