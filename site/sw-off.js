/* Takes the place of site/sw.js when data/offline.json says off: it removes every copy that visitors kept, and then itself. From then on every page comes from the site. */
addEventListener('install', () => skipWaiting());
addEventListener('activate', e => e.waitUntil((async () => {
  for (const n of await caches.keys()) if (n.startsWith('kept-')) await caches.delete(n);
  await registration.unregister();
})()));
