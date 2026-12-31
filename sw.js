const CACHE_NAME = 'sunflip-v63';
const SHELL_ASSETS = [
  './',
  './index.html',
  './tailwind.css?v=5.9.1',
  './sunflip-config.js',
  './manifest.json',
  './seed-spiral.svg',
  './icon.svg',
  './icon-192.png',
  './icon-512.png',
  './icon-maskable-512.png',
  './apple-touch-icon.png'
];

self.addEventListener('install', (event) => {
  event.waitUntil(
    caches.open(CACHE_NAME)
      .then((cache) => Promise.all(
        SHELL_ASSETS.map((asset) =>
          fetch(new Request(asset, { cache: 'reload' }))
            .then((resp) => (resp && resp.ok ? cache.put(asset, resp) : undefined))
            .catch(() => cache.add(asset).catch(() => undefined))
        )
      ))
      .then(() => self.skipWaiting())
  );
});

self.addEventListener('activate', (event) => {
  event.waitUntil(
    caches.keys()
      .then((keys) => Promise.all(keys.filter((k) => k !== CACHE_NAME).map((k) => caches.delete(k))))
      .then(() => self.clients.claim())
  );
});

self.addEventListener('fetch', (event) => {
  if (event.request.method !== 'GET') return;
  const url = new URL(event.request.url);
  if (url.origin !== self.location.origin) return;

  // Network-first with cache fallback for deals.json, deals_free.json & regional feeds/*_free.json
  const regionalMatch = url.pathname.match(/\/feeds\/([a-z0-9_-]+_free\.json)$/);
  if (url.pathname.endsWith('/deals.json') || url.pathname.endsWith('/deals_free.json') || regionalMatch) {
    const cacheKey = regionalMatch
      ? `./feeds/${regionalMatch[1]}`
      : (url.pathname.endsWith('/deals_free.json') ? './deals_free.json' : './deals.json');
    event.respondWith(
      caches.open(CACHE_NAME).then((cache) =>
        fetch(event.request)
          .then((resp) => {
            if (resp && resp.ok) cache.put(cacheKey, resp.clone());
            return resp;
          })
          .catch(() => cache.match(cacheKey))
      )
    );
    return;
  }

  const isDocNav = event.request.mode === 'navigate' || url.pathname.endsWith('/') || url.pathname.endsWith('/index.html');
  // Network-first for HTML navigations so users never receive new HTML paired with stale cached CSS
  if (isDocNav) {
    event.respondWith(
      caches.open(CACHE_NAME).then((cache) =>
        fetch(event.request)
          .then((resp) => {
            if (resp && resp.ok) cache.put('./index.html', resp.clone());
            return resp;
          })
          .catch(() => cache.match('./index.html', { ignoreSearch: true }))
      )
    );
    return;
  }

  // Cache-first with background refresh for versioned static shell assets
  event.respondWith(
    caches.match(event.request).then((cached) => {
      const networkFetch = fetch(event.request)
        .then((resp) => {
          if (resp && resp.ok) {
            const clone = resp.clone();
            caches.open(CACHE_NAME).then((cache) => cache.put(event.request, clone));
          }
          return resp;
        })
        .catch(() => cached || caches.match(event.request, { ignoreSearch: true }));
      return cached || networkFetch;
    })
  );
});
