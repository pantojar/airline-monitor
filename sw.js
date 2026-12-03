// Service worker for the TWU Airline Industry Monitor app.
// It lets the page open fast and work with no signal. It never stops fresh data from loading:
//  - the page itself and data/*.json: try the network first, fall back to the last saved copy when offline;
//  - d3, logos, icons and fonts: use the saved copy, and refresh it in the background.
// Bump VERSION when this file's caching rules change; old saved copies are then cleared.
const VERSION = 'v1';
const SHELL = 'am-shell-' + VERSION;
const DATA = 'am-data-' + VERSION;
const PRECACHE = [
  './',
  'index.html',
  'manifest.webmanifest',
  'vendor/d3.min.js',
  'img/twu-logo-64.png',
  'img/twu-logo-96.png',
  'img/twu-logo-128.png',
  'img/app-icon-192.png',
  'img/app-icon-512.png',
  'favicon.png',
];

self.addEventListener('install', (e) => {
  e.waitUntil(caches.open(SHELL).then((c) => c.addAll(PRECACHE)).then(() => self.skipWaiting()));
});

self.addEventListener('activate', (e) => {
  e.waitUntil(
    caches.keys()
      .then((keys) => Promise.all(keys.filter((k) => k.startsWith('am-') && k !== SHELL && k !== DATA).map((k) => caches.delete(k))))
      .then(() => self.clients.claim())
  );
});

// network first; on failure, the last saved copy (query strings ignored: data URLs carry a ?t= cache-buster)
async function networkFirst(req, cacheName) {
  const cache = await caches.open(cacheName);
  const key = new URL(req.url); key.search = '';
  try {
    const res = await fetch(req);
    if (res.ok) cache.put(key.href, res.clone());
    return res;
  } catch (err) {
    const hit = await cache.match(key.href);
    if (hit) return hit;
    throw err;
  }
}

// saved copy first, refreshed in the background
async function staleWhileRevalidate(req, cacheName) {
  const cache = await caches.open(cacheName);
  const hit = await cache.match(req);
  const net = fetch(req).then((res) => { if (res.ok || res.type === 'opaque') cache.put(req, res.clone()); return res; }).catch(() => hit);
  return hit || net;
}

self.addEventListener('fetch', (e) => {
  const req = e.request;
  if (req.method !== 'GET') return;
  const url = new URL(req.url);
  if (url.origin === self.location.origin) {
    if (req.mode === 'navigate' || url.pathname.endsWith('/index.html') || url.pathname.endsWith('/')) {
      e.respondWith(networkFirst(req, SHELL).catch(() => caches.match('index.html')));
    } else if (url.pathname.includes('/data/')) {
      e.respondWith(networkFirst(req, DATA));
    } else {
      e.respondWith(staleWhileRevalidate(req, SHELL));
    }
  } else if (url.hostname === 'fonts.googleapis.com' || url.hostname === 'fonts.gstatic.com') {
    e.respondWith(staleWhileRevalidate(req, SHELL));
  }
  // everything else (visitor counter, news links) goes straight to the network
});
