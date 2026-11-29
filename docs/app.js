import { yapilandirmaOlustur } from './lib/yapilandirma.js';

const al = (id) => document.getElementById(id);
const sistem = al('sistem');
const ders = al('ders');
const depo = al('depo');
const durum = al('durum');
const sonuclar = al('sonuclar');
const ornekler = {
  macos: ['/Users/ogrenci/Ders Notlarım', '/Users/ogrenci/ders-notlari-mcp'],
  windows: ['C:\\Users\\ogrenci\\Ders Notlarım', 'C:\\Users\\ogrenci\\ders-notlari-mcp'],
  linux: ['/home/ogrenci/Ders Notlarım', '/home/ogrenci/ders-notlari-mcp'],
};

sistem.addEventListener('change', () => {
  [ders.placeholder, depo.placeholder] = ornekler[sistem.value];
});

al('kurulum').addEventListener('input', () => {
  sonuclar.hidden = true;
  durum.textContent = '';
  al('cikti-durum').textContent = '';
});

al('kurulum').addEventListener('submit', (olay) => {
  olay.preventDefault();
  try {
    const yapi = yapilandirmaOlustur(sistem.value, ders.value, depo.value);
    al('desktop').value = yapi.desktop;
    al('komut').value = yapi.komut;
    al('config-yolu').textContent = yapi.dosya;
    al('kabuk').textContent = yapi.kabuk;
    sonuclar.hidden = false;
    durum.textContent = 'Claude Desktop ve Claude Code yapılandırmaları hazır.';
    al('cikti-durum').textContent = '';
  } catch (hata) {
    sonuclar.hidden = true;
    durum.textContent = hata.message;
  }
});

for (const dugme of document.querySelectorAll('[data-kopyala]')) {
  dugme.addEventListener('click', async () => {
    const alan = al(dugme.dataset.kopyala);
    const bildirim = al(alan.id === 'sorular' ? 'soru-durum' : 'cikti-durum');
    try {
      await navigator.clipboard.writeText(alan.value);
      bildirim.textContent = 'Panoya kopyalandı.';
    } catch {
      alan.focus();
      alan.select();
      bildirim.textContent = 'Metin seçildi. Klavye kısayoluyla kopyalayabilirsiniz.';
    }
  });
}

if ('serviceWorker' in navigator) {
  navigator.serviceWorker.register('./sw.js').catch(() => {
    durum.textContent = 'Çevrimdışı önbellek hazırlanamadı.';
  });
}
