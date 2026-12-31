// Service worker: makes the app work offline.
//
// IMPORTANT: change VERSION every time any app file changes. That is what makes
// phones that already have the app download the new files.
const VERSION = "1.5.1";

const SHELL = `shell-${VERSION}`;
const IMAGES = "posters-v1";
const MAX_IMAGES = 300;

const FILES = [
  "./",
  "index.html",
  "manifest.webmanifest",
  "css/app.css",
  "js/app.js",
  "js/util.js",
  "js/movies.js",
  "js/store.js",
  "js/config.js",
  "js/cloud.js",
  "js/sync.js",
  "js/omdb.js",
  "js/ui.js",
  "js/state.js",
  "js/shell.js",
  "js/i18n.js",
  "js/fa.js",
  "js/theme.js",
  "js/tour.js",
  "js/screens/login.js",
  "js/screens/library.js",
  "js/screens/detail.js",
  "js/screens/form.js",
  "js/screens/stats.js",
  "js/screens/review.js",
  "js/screens/settings.js",
  "js/screens/help.js",
  "icons/icon-192.png",
  "icons/icon-512.png",
  "icons/maskable-512.png",
  "icons/apple-touch-icon.png",
];

self.addEventListener("install", (event) => {
  event.waitUntil(
    // cache: "reload" skips the browser's own HTTP cache, so a new version can never
    // store an old copy of a file.
    caches.open(SHELL)
      .then((cache) => cache.addAll(FILES.map((file) => new Request(file, { cache: "reload" }))))
      .then(() => self.skipWaiting())
  );
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches.keys()
      .then((names) => Promise.all(
        names.filter((name) => name.startsWith("shell-") && name !== SHELL).map((name) => caches.delete(name))
      ))
      .then(() => self.clients.claim())
  );
});

async function poster(request) {
  const cache = await caches.open(IMAGES);
  const hit = await cache.match(request);
  if (hit) return hit;

  const response = await fetch(request);

  // Posters come from another website, so the browser hands them over as
  // "opaque" responses. They can still be stored and shown offline.
  if (response.ok || response.type === "opaque") {
    cache.put(request, response.clone()).then(async () => {
      const keys = await cache.keys();
      if (keys.length > MAX_IMAGES) await cache.delete(keys[0]);
    });
  }
  return response;
}

self.addEventListener("fetch", (event) => {
  const request = event.request;
  if (request.method !== "GET") return;

  const url = new URL(request.url);

  if (url.origin === self.location.origin) {
    // app files: from the cache first, so the app opens instantly and offline
    event.respondWith(caches.match(request, { ignoreSearch: true }).then((hit) => hit || fetch(request)));
    return;
  }

  if (request.destination === "image") {
    event.respondWith(poster(request).catch(() => Response.error()));
  }
  // anything else (the OMDb lookup) goes straight to the network
});
