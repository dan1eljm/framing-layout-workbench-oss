const shell = 'workbench-shell-v1';
const files = ['/', '/static/app.js', '/static/style.css', '/static/mark.svg', '/static/manifest.webmanifest'];
self.addEventListener('install', event => event.waitUntil(caches.open(shell).then(cache => cache.addAll(files)).then(() => self.skipWaiting())));
self.addEventListener('activate', event => event.waitUntil(caches.keys().then(keys => Promise.all(keys.filter(key => key.startsWith('workbench-shell-') && key !== shell).map(key => caches.delete(key)))).then(() => self.clients.claim())));
self.addEventListener('fetch', event => {
  const url = new URL(event.request.url);
  if (event.request.method === 'GET' && url.origin === location.origin && files.includes(url.pathname)) {
    event.respondWith(fetch(event.request).catch(() => caches.match(event.request)));
  } else if (event.request.method === 'GET' && url.origin === location.origin && /^\/api\/projects\/cedar\/documents\/[a-f0-9]{32}\/1\/render$/.test(url.pathname)) {
    event.respondWith(fetch(event.request).catch(() => caches.match(event.request).then(hit => hit || Response.error())));
  }
});
