// Offline support for the PWA (MVP8).
//   pages            network-first: always current online, last copy offline
//   /_next/static    cache-first: file names contain a content hash
//   public API reads network-first, last copy offline
// Anything personal (login, favourites, plans, admin) is never stored.
const CACHE = "jtr-v4";
const SHELL = ["/", "/ranking", "/map", "/planner", "/saved", "/manifest.webmanifest", "/icon.svg", "/map/kansai.svg"];
const PUBLIC_API = /^\/api\/v1\/(spots|restaurants|search|rankings|events)(\/|$)/;
const PRIVATE_PAGE = /^\/(admin|login)(\/|$)/;

self.addEventListener("install", (event) => {
  event.waitUntil(caches.open(CACHE).then((c) => c.addAll(SHELL)).catch(() => {}));
  self.skipWaiting();
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches.keys()
      .then((keys) => Promise.all(keys.filter((k) => k !== CACHE).map((k) => caches.delete(k))))
      .then(() => self.clients.claim())
  );
});

async function store(request, response) {
  if (response.ok) {
    const copy = response.clone();
    const cache = await caches.open(CACHE);
    await cache.put(request, copy).catch(() => {}); // e.g. storage quota
  }
  return response;
}

async function networkFirst(request) {
  try {
    return await store(request, await fetch(request));
  } catch (error) {
    const cached = await caches.match(request);
    if (cached) return cached;
    throw error;
  }
}

async function cacheFirst(request) {
  return (await caches.match(request)) || store(request, await fetch(request));
}

self.addEventListener("fetch", (event) => {
  const { request } = event;
  if (request.method !== "GET" || request.headers.has("authorization")) return;
  const url = new URL(request.url);

  if (url.pathname.startsWith("/api/")) {
    if (PUBLIC_API.test(url.pathname)) event.respondWith(networkFirst(request));
  } else if (url.origin === self.location.origin) {
    if (url.pathname.startsWith("/_next/static/")) event.respondWith(cacheFirst(request));
    else if (request.mode === "navigate" && !PRIVATE_PAGE.test(url.pathname)) {
      event.respondWith(networkFirst(request));
    }
  }
});
