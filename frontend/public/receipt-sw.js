/* Deal receipt SW — network-only, never falls back to the app shell (iOS PWA safe). */
self.addEventListener("install", (event) => {
  event.waitUntil(self.skipWaiting());
});

self.addEventListener("activate", (event) => {
  event.waitUntil(self.clients.claim());
});

self.addEventListener("fetch", (event) => {
  const url = new URL(event.request.url);
  if (!url.pathname.startsWith("/receipt/") && !url.pathname.startsWith("/r/")) {
    return;
  }
  // Always network; never cache HTML slips (avoids blank/login flash on iOS).
  event.respondWith(fetch(event.request));
});
