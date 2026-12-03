"""Komut satırı giriş noktası ve açıkça istenen örnek üretimi."""

import argparse
import sys
from datetime import datetime, timedelta
from pathlib import Path

from .araclar import SEMALAR, dogrula, json_yaz
from .dosyalar import Dosyalar
from .server import sun
from .sorular import tekrar_sorulari
from .teslimler import ISTANBUL


def ornek_olustur(kok):
    kok.mkdir(parents=True, exist_ok=True)
    bugun = datetime.now(ISTANBUL).date()
    dersler = {
        "Veri Yapıları": {
            "notlar.md": (
                "# Veri Yapıları\n\n## Yığın\nSon eklenen öğe ilk çıkarılır.\n\n"
                "- Ekleme işlemi öğeyi tepeye koyar.\n- Çıkarma işlemi tepedeki öğeyi alır.\n"
                "- Bakma işlemi tepedeki öğeyi gösterir.\n\n"
                "## Kuyruk\nFIFO: İlk giren öğe ilk çıkar.\n\n"
                "Deque — Her iki uçtan işlem yapılabilen kuyruk.\n\n"
                "Dairesel kuyruk - Son konumdan sonra başa dönen kuyruk.\n\n"
                "**Tepe** yığının son eklenen öğesidir.\n\n"
                "S: Kuyrukta hangi öğe önce çıkar?\nC: Kuyruğa ilk eklenen öğe.\n\n"
                "Soru: Yığından hangi öğe önce çıkar?\nCevap: Yığına son eklenen öğe.\n\n"
                "Bakma işlemi yığından öğe çıkarır mı?\nHayır, yalnızca tepeyi gösterir.\n\n"
                "Yığın, {{LIFO}} sırasıyla çalışır.\n"),
            "teslimler.md": f"# Teslimler\n- {bugun + timedelta(days=3)} | Ödev 1 | Yığın uygulaması\n",
        },
        "İşletim Sistemleri": {
            "surecler.txt": (
                "Süreç, çalışan programın bir örneğidir.\n"
                "Bağlam, saklanan işlemci durumuna denir.\n"
                "Zaman dilimi, bir sürece ayrılan süre olarak tanımlanır.\n"
                "Kesme, işlemcinin dikkatini isteyen olay anlamına gelir.\n"),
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


def sorular_komutu():
    ayris = argparse.ArgumentParser(prog="python3 -m ders_notlari sorular")
    ayris.add_argument("--kok", required=True, help="Okunacak ders klasörü")
    ayris.add_argument("--ders", help="Kökteki ders klasörünün adı")
    ayris.add_argument("--en-fazla", type=int, default=30, help="En çok 200 soru (varsayılan 30)")
    ayris.add_argument("--bicim", choices=("markdown", "json"), default="markdown")
    args = ayris.parse_args(sys.argv[2:])
    try:
        dosyalar = Dosyalar(args.kok)
    except (OSError, ValueError, RuntimeError):
        ayris.error("Kök erişilebilir bir klasör olmalı.")
    secenekler = {"en_fazla": args.en_fazla}
    if args.ders is not None:
        secenekler["ders"] = args.ders
    try:
        dogrula(SEMALAR["tekrar_sorulari"], secenekler)
        veri = tekrar_sorulari(dosyalar, **secenekler)
    except ValueError as hata:
        ayris.error(str(hata))
    cikti = json_yaz(veri) if args.bicim == "json" else veri["markdown"]
    if cikti:
        sys.stdout.buffer.write((cikti + "\n").encode("utf-8"))


def main():
    if sys.argv[1:2] == ["sorular"]:
        sorular_komutu()
        return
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
        epilog="Alt komutlar: ornek-olustur YOL, sorular --kok YOL")
    ayris.add_argument("--kok", required=True, help="Paylaşılacak ders klasörü")
    args = ayris.parse_args()
    try:
        dosyalar = Dosyalar(args.kok)
    except (OSError, ValueError, RuntimeError):
        ayris.error("Kök erişilebilir bir klasör olmalı.")
    sun(dosyalar)


if __name__ == "__main__":
    main()
