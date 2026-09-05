{% load static %}const CACHE_VERSION = "v1";
const CACHE_NAME = "banco-shell-" + CACHE_VERSION;
const OFFLINE_URL = "{% url 'offline' %}";

const PRECACHE_URLS = [
  OFFLINE_URL,
  "{% static 'core/estilos.css' %}",
  "{% static 'core/manifest.json' %}",
  "{% static 'core/iconos/icon-192.png' %}",
  "{% static 'core/iconos/icon-512.png' %}",
];

self.addEventListener("install", (event) => {
  event.waitUntil(
    caches.open(CACHE_NAME)
      .then((cache) => cache.addAll(PRECACHE_URLS))
      .then(() => self.skipWaiting())
  );
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches.keys()
      .then((keys) => Promise.all(keys.filter((k) => k !== CACHE_NAME).map((k) => caches.delete(k))))
      .then(() => self.clients.claim())
  );
});

self.addEventListener("fetch", (event) => {
  const { request } = event;
  if (request.method !== "GET") return;

  // Navegación entre páginas: red primero, si falla se muestra la página sin conexión.
  if (request.mode === "navigate") {
    event.respondWith(
      fetch(request).catch(() => caches.match(OFFLINE_URL))
    );
    return;
  }

  // Archivos estáticos (css, iconos, manifest): cache primero, luego red.
  if (request.url.includes("/static/")) {
    event.respondWith(
      caches.match(request).then((cached) => {
        if (cached) return cached;
        return fetch(request).then((response) => {
          const copia = response.clone();
          caches.open(CACHE_NAME).then((cache) => cache.put(request, copia));
          return response;
        });
      })
    );
  }
});
