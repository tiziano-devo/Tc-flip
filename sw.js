const CACHE_NAME = 'sunflip-v56';
const SHELL_ASSETS = [
  './',
  './index.html',
  './tailwind.css',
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
      .then((cache) => cache.addAll(SHELL_ASSETS))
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

  // Cache-first with background refresh for static shell assets (ignoreSearch supports ?tab=... & ?pricecheck=1 shortcuts offline)
  const isDocNav = event.request.mode === 'navigate' || url.pathname.endsWith('/') || url.pathname.endsWith('/index.html');
  event.respondWith(
    caches.match(event.request, isDocNav ? { ignoreSearch: true } : undefined).then((cached) => {
      const networkFetch = fetch(event.request)
        .then((resp) => {
          if (resp && resp.ok) {
            const clone = resp.clone();
            caches.open(CACHE_NAME).then((cache) => cache.put(isDocNav ? './index.html' : event.request, clone));
          }
          return resp;
        })
        .catch(() => cached);
      return cached || networkFetch;
    })
  );
});
