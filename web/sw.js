/* Keeps EchoGesture on this device, so it opens without internet after the first visit. */
const PAGE = "page-__VERSION__";
const VENDOR = "vendor-__VENDOR__";
const FILES = __FILES__;

self.addEventListener("install", (event) => event.waitUntil(caches.open(PAGE).then((cache) => cache.addAll(FILES)).then(() => self.skipWaiting())));

self.addEventListener("activate", (event) =>
  event.waitUntil(
    caches.keys().then((names) => Promise.all(names.filter((n) => n !== PAGE && n !== VENDOR).map((n) => caches.delete(n)))).then(() => self.clients.claim()),
  ));

self.addEventListener("fetch", (event) => {
  const url = new URL(event.request.url);
  if (event.request.method !== "GET" || url.origin !== self.location.origin) return;
  if (url.pathname.includes("/vendor/")) {
    // These files never change under the same address, so the kept copy is always right
    event.respondWith(
      caches.open(VENDOR).then(async (cache) => {
        const kept = await cache.match(event.request);
        if (kept) return kept;
        const reply = await fetch(event.request);
        if (reply.status === 200) event.waitUntil(cache.put(event.request, reply.clone()));
        return reply;
      }),
    );
  } else {
    // The page itself: the newest one, or the kept copy when there is no internet
    event.respondWith(fetch(event.request).catch(async () => (await caches.match(event.request, { ignoreSearch: true })) ?? (await caches.match("./"))));
  }
});
