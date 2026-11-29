import { readdir } from 'node:fs/promises';

const dosyalar = await readdir(new URL('./', import.meta.url));
for (const dosya of dosyalar.filter((ad) => ad.endsWith('.test.js')).sort()) {
  await import(new URL(dosya, import.meta.url));
}
