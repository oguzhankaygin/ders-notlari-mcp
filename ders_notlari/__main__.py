"""Komut satırı giriş noktası ve açıkça istenen örnek üretimi."""

import argparse
import sys
from datetime import datetime, timedelta
from pathlib import Path

from .dosyalar import Dosyalar
from .server import sun
from .teslimler import ISTANBUL


def ornek_olustur(kok):
    kok.mkdir(parents=True, exist_ok=True)
    bugun = datetime.now(ISTANBUL).date()
    dersler = {
        "Veri Yapıları": {
            "notlar.md": "# Veri Yapıları\n\n## Yığın\nSon giren ilk çıkar (LIFO).\n",
            "teslimler.md": f"# Teslimler\n- {bugun + timedelta(days=3)} | Ödev 1 | Yığın uygulaması\n",
        },
        "İşletim Sistemleri": {
            "surecler.txt": "Süreç, çalışan programın bir örneğidir.\n",
            "teslimler.md": f"# Teslimler\n- {bugun + timedelta(days=6)} | Proje | Süreç zamanlama\n",
        },
    }
    for ders in dersler:
        hedef = kok / ders
        if hedef.exists() or hedef.is_symlink():
            raise FileExistsError(f"Örnek klasörü zaten var: {hedef}")
    for ders, dosyalar in dersler.items():
        klasor = kok / ders
        klasor.mkdir()
        for ad, metin in dosyalar.items():
            with (klasor / ad).open("x", encoding="utf-8") as akis:
                akis.write(metin)


def main():
    if sys.argv[1:2] == ["ornek-olustur"]:
        ayris = argparse.ArgumentParser(prog="python3 -m ders_notlari ornek-olustur")
        ayris.add_argument("yol", type=Path)
        args = ayris.parse_args(sys.argv[2:])
        try:
            ornek_olustur(args.yol)
        except OSError as hata:
            ayris.exit(1, f"Örnek oluşturulamadı: {hata}\n")
        print(f"Örnek dersler oluşturuldu: {args.yol}")
        return
    ayris = argparse.ArgumentParser(
        prog="python3 -m ders_notlari", description="Salt okunur Ders Notları MCP sunucusu.",
        epilog="Örnek için: python3 -m ders_notlari ornek-olustur YOL")
    ayris.add_argument("--kok", required=True, help="Paylaşılacak ders klasörü")
    args = ayris.parse_args()
    try:
        dosyalar = Dosyalar(args.kok)
    except (OSError, ValueError, RuntimeError):
        ayris.error("Kök erişilebilir bir klasör olmalı.")
    sun(dosyalar)


if __name__ == "__main__":
    main()
