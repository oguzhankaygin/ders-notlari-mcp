const ONBELLEK = 'ders-notlari-mcp-v1';
const DOSYALAR = [
  './', './index.html', './stil.css', './app.js', './lib/yapilandirma.js',
  './sw.js', './manifest.webmanifest', './ikon.svg',
];
const EK_DOSYALAR = ['./.nojekyll', './ikon-192.png', './ikon-512.png'];

self.addEventListener('install', (olay) => {
  olay.waitUntil((async () => {
    const onbellek = await caches.open(ONBELLEK);
    await onbellek.addAll(DOSYALAR);
    // Bazı dağıtımlar nokta dosyalarını veya PNG'leri sunmayabilir.
    await Promise.allSettled(EK_DOSYALAR.map((yol) => onbellek.add(yol)));
    await self.skipWaiting();
  })());
});

self.addEventListener('activate', (olay) => {
  olay.waitUntil((async () => {
    const adlar = await caches.keys();
    await Promise.all(adlar.filter((ad) => ad.startsWith('ders-notlari-mcp-') && ad !== ONBELLEK)
      .map((ad) => caches.delete(ad)));
    await self.clients.claim();
  })());
});

self.addEventListener('fetch', (olay) => {
  const istek = olay.request;
  const url = new URL(istek.url);
  if (istek.method !== 'GET' || url.origin !== self.location.origin
      || !url.href.startsWith(self.registration.scope)) return;
  olay.respondWith((async () => {
    const onbellek = await caches.open(ONBELLEK);
    let yanit;
    try {
      yanit = await fetch(istek);
    } catch {
      return await onbellek.match(istek, { ignoreSearch: true }) ?? Response.error();
    }
    if (yanit.ok && yanit.status !== 206) {
      try {
        await onbellek.put(istek, yanit.clone());
      } catch {
        // Depolama kotası dolduğunda ağ yanıtı yine kullanılabilir.
      }
    }
    return yanit;
  })());
});
