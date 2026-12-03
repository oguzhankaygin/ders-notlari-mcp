import assert from 'node:assert/strict';
import { existsSync, readFileSync } from 'node:fs';
import test from 'node:test';
import vm from 'node:vm';

import { yapilandirmaOlustur } from '../docs/lib/yapilandirma.js';

const kok = new URL('../docs/', import.meta.url);
const oku = (ad) => readFileSync(new URL(ad, kok), 'utf8');

test('Windows ters bölüleri ve boşluklar geçerli Desktop JSON üretir', () => {
  const ders = String.raw`C:\Users\Öğrenci\Ders Notlarım`;
  const depo = String.raw`D:\Benim Projelerim\ders-notlari-mcp`;
  const sonuc = yapilandirmaOlustur('windows', ders, depo);
  assert.ok(sonuc.desktop.includes(ders.replaceAll('\\', '\\\\')));
  assert.deepEqual(JSON.parse(sonuc.desktop).mcpServers['ders-notlari'], {
    command: 'python',
    args: ['-m', 'ders_notlari', '--kok', ders],
    env: { PYTHONPATH: depo },
  });
  assert.ok(sonuc.komut.includes(`'PYTHONPATH=${depo}'`));
  assert.ok(sonuc.komut.includes("' --transport stdio ders-notlari -- python "));
  assert.ok(sonuc.komut.endsWith(`--kok '${ders}'`));
  assert.equal(sonuc.kabuk, 'PowerShell');
  assert.ok(yapilandirmaOlustur('windows', String.raw`\\sunucu\paylasim\Ders`, depo));
});

test('POSIX yolları kabuk için tek tırnaklarla güvenli biçimde aktarılır', () => {
  const ders = "/home/arda/Arda'nın Dersleri $(pwd)";
  const sonuc = yapilandirmaOlustur('linux', ders, '/home/arda/Proje Deposu');
  assert.equal(JSON.parse(sonuc.desktop).mcpServers['ders-notlari'].args.at(-1), ders);
  assert.ok(sonuc.komut.endsWith(`--kok '/home/arda/Arda'"'"'nın Dersleri $(pwd)'`));
  assert.ok(yapilandirmaOlustur('macos', '/Users/arda/Ders', '/Users/arda/Depo')
    .dosya.includes('Application Support'));
});

test('göreli, sürücüye göreli ve geçersiz yollar reddedilir', () => {
  for (const [sistem, ders] of [
    ['linux', '~/Ders'], ['macos', 'Ders'], ['windows', 'C:Ders'],
    ['windows', String.raw`\Ders`], ['windows', String.raw`C:\Ders:akıs`],
    ['windows', String.raw`C:\Ders?`], ['linux', '/Ders\n../'], ['toString', '/Ders'],
  ]) {
    assert.throws(() => yapilandirmaOlustur(sistem, ders, '/depo'));
  }
  assert.throws(() => yapilandirmaOlustur('linux', '/ders', '/depo:klasor'), /PYTHONPATH/u);
  assert.throws(() => yapilandirmaOlustur('windows', 'C:/Ders', 'C:/Depo;Klasor'), /PYTHONPATH/u);
});

function worker(ortam = {}) {
  const dinleyiciler = {};
  const kapsam = vm.createContext({
    URL,
    self: {
      addEventListener: (ad, fn) => { dinleyiciler[ad] = fn; },
      location: { origin: 'https://example.test' },
      registration: { scope: 'https://example.test/ders-notlari-mcp/' },
      skipWaiting: async () => {},
      clients: { claim: async () => {} },
    },
    ...ortam,
  });
  vm.runInContext(oku('sw.js'), kapsam);
  return { dinleyiciler, kapsam };
}

test('service worker tüm statik dosyaları ve şefin ekleyeceği PNG yollarını içerir', async () => {
  const eklenen = [];
  const { dinleyiciler } = worker({ caches: { open: async (ad) => {
    assert.equal(ad, 'ders-notlari-mcp-v2');
    return {
      addAll: async (dosyalar) => eklenen.push(...dosyalar),
      add: async (dosya) => {
        eklenen.push(dosya);
        if (!existsSync(new URL(dosya, kok))) throw new Error('Bulunamadı');
      },
    };
  } } });
  let islem;
  dinleyiciler.install({ waitUntil: (soz) => { islem = soz; } });
  await islem;
  assert.deepEqual(eklenen.sort(), [
    './', './.nojekyll', './app.js', './ikon-192.png', './ikon-512.png',
    './ikon.svg', './index.html', './lib/yapilandirma.js', './manifest.webmanifest',
    './stil.css', './sw.js',
  ].sort());
  for (const dosya of eklenen) {
    const url = new URL(dosya, kok);
    if (!dosya.endsWith('.png') || existsSync(url)) assert.ok(existsSync(url), dosya);
  }
});

test('service worker önce ağı dener, ağ hatasında sorguyu yok sayar ve diğer istekleri atlar', async () => {
  const istek = { method: 'GET', url: 'https://example.test/ders-notlari-mcp/?mod=1' };
  const yanit = { ok: true, status: 200, clone: () => 'kopya' };
  const cagrilar = [];
  let agVar = true;
  const { dinleyiciler } = worker({
    fetch: async (deger) => {
      cagrilar.push('ağ');
      assert.equal(deger, istek);
      if (!agVar) throw new Error('çevrimdışı');
      return yanit;
    },
    caches: { open: async () => ({
      put: async (deger, kopya) => {
        assert.equal(deger, istek);
        assert.equal(kopya, 'kopya');
        cagrilar.push('yaz');
      },
      match: async (deger, secenek) => {
        assert.equal(deger, istek);
        assert.equal(secenek.ignoreSearch, true);
        cagrilar.push('oku');
        return 'önbellekten';
      },
    }) },
  });
  const getir = (request) => {
    let sonuc;
    dinleyiciler.fetch({ request, respondWith: (soz) => { sonuc = soz; } });
    return sonuc;
  };
  assert.equal(await getir(istek), yanit);
  agVar = false;
  assert.equal(await getir(istek), 'önbellekten');
  assert.equal(getir({ ...istek, method: 'POST' }), undefined);
  assert.equal(getir({ ...istek, url: 'https://baska.test/ders-notlari-mcp/' }), undefined);
  assert.deepEqual(cagrilar, ['ağ', 'yaz', 'ağ', 'oku']);
});

test('service worker sadece projenin eski önbelleklerini temizler', async () => {
  const silinen = [];
  const { dinleyiciler } = worker({ caches: {
    keys: async () => ['ders-notlari-mcp-v0', 'ders-notlari-mcp-v1', 'ders-notlari-mcp-v2', 'baska-proje-v0'],
    delete: async (ad) => silinen.push(ad),
  } });
  let islem;
  dinleyiciler.activate({ waitUntil: (soz) => { islem = soz; } });
  await islem;
  assert.deepEqual(silinen, ['ders-notlari-mcp-v0', 'ders-notlari-mcp-v1']);
});

test('kurulum sayfası tekrar soruları ve kart aktarımı için adımları gösterir', () => {
  const html = oku('index.html');
  for (const metin of ['tekrar_sorulari', 'tekrar_quizi', 'python3 -m ders_notlari sorular',
    'Veri Yapıları notlarımdan 10 tekrar sorusu', 'https://oguzhankaygin.github.io/tekrar-kartlari/']) {
    assert.ok(html.includes(metin), metin);
  }
  assert.match(oku('stil.css'), /input, select, textarea\s*\{[^}]*font-size:\s*max\(1rem, 16px\)/u);
});

test('manifest ana ekrana ekleme alanlarını ve ikonları tanımlar', () => {
  const manifest = JSON.parse(oku('manifest.webmanifest'));
  for (const k of ['name', 'short_name', 'description', 'background_color', 'theme_color']) {
    assert.ok(manifest[k], k);
  }
  assert.ok([...manifest.short_name].length <= 15);
  assert.equal(manifest.lang, 'tr');
  assert.equal(manifest.start_url, './');
  assert.equal(manifest.scope, './');
  assert.equal(manifest.display, 'standalone');
  assert.deepEqual(manifest.icons.map(({ src, sizes, purpose }) => [src, sizes, purpose]), [
    ['./ikon.svg', 'any', 'any'],
    ['./ikon-192.png', '192x192', 'any'],
    ['./ikon-512.png', '512x512', 'any'],
    ['./ikon-512.png', '512x512', 'maskable'],
  ]);
  for (const { src, sizes } of manifest.icons) {
    const url = new URL(src, kok);
    if (src.endsWith('.png')) {
      if (!existsSync(url)) continue;
      const dosya = readFileSync(url);
      const [genislik, yukseklik] = sizes.split('x').map(Number);
      assert.equal(dosya.subarray(1, 4).toString(), 'PNG');
      assert.equal(dosya.readUInt32BE(16), genislik);
      assert.equal(dosya.readUInt32BE(20), yukseklik);
    } else {
      assert.match(oku(src), /viewBox="0 0 512 512"/u);
    }
  }
  const html = oku('index.html');
  assert.match(html, /name="theme-color" content="#16355b"/u);
  assert.match(html, /rel="manifest" href="\.\/manifest\.webmanifest"/u);
  assert.match(html, /rel="apple-touch-icon" href="\.\/ikon-192\.png"/u);
  assert.doesNotMatch(oku('app.js'), /innerHTML/u);
});
