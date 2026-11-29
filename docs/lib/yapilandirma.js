const SISTEMLER = {
  macos: {
    python: 'python3',
    dosya: '~/Library/Application Support/Claude/claude_desktop_config.json',
  },
  windows: {
    python: 'python',
    dosya: '%APPDATA%\\Claude\\claude_desktop_config.json',
  },
  linux: {
    python: 'python3',
    dosya: '${XDG_CONFIG_HOME:-$HOME/.config}/Claude/claude_desktop_config.json',
  },
};

function mutlakYol(yol, windows) {
  if (typeof yol !== 'string' || /[\x00-\x1f\x7f]/u.test(yol)) return false;
  if (!windows) return yol.startsWith('/');
  if (/[<>|"*?]/u.test(yol)) return false;
  return /^[a-zA-Z]:[\\/][^:]*$/u.test(yol)
    || /^\\\\[^\\/:]+\\[^\\/:]+(?:\\[^:]*)?$/u.test(yol);
}

function alintila(metin, windows) {
  const tekTirnak = windows ? "''" : "'\"'\"'";
  return "'" + metin.replaceAll("'", tekTirnak) + "'";
}

export function yapilandirmaOlustur(sistem, dersYolu, depoYolu) {
  if (!Object.hasOwn(SISTEMLER, sistem)) throw new Error('Bir işletim sistemi seçin.');
  const windows = sistem === 'windows';
  if (!mutlakYol(dersYolu, windows) || !mutlakYol(depoYolu, windows)) {
    throw new Error('Her iki alan için işletim sisteminize uygun mutlak yol girin.');
  }
  if (depoYolu.includes(windows ? ';' : ':')) {
    throw new Error('Depo yolu PYTHONPATH ayırıcı karakteri içeriyor. Depoyu başka bir konuma taşıyın.');
  }
  const { python, dosya } = SISTEMLER[sistem];
  const args = ['-m', 'ders_notlari', '--kok', dersYolu];
  const desktop = JSON.stringify({
    mcpServers: {
      'ders-notlari': { command: python, args, env: { PYTHONPATH: depoYolu } },
    },
  }, null, 2);
  const env = alintila('PYTHONPATH=' + depoYolu, windows);
  const yol = alintila(dersYolu, windows);
  const komut = `claude mcp add --env ${env} --transport stdio ders-notlari -- ${python} -m ders_notlari --kok ${yol}`;
  return { desktop, komut, dosya, kabuk: windows ? 'PowerShell' : 'Terminal' };
}
