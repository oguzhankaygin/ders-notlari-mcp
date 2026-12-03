"""Çevrimdışı soru kuralları, çıktı biçimleri ve tarama süresi."""

import json
import random
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from time import perf_counter

from ders_notlari.dosyalar import BOYUT, Dosyalar
from ders_notlari.sorular import soru_uret, tekrar_sorulari

DEPO = Path(__file__).resolve().parents[1]
KAYNAK = "Ders/örnek.md"


class SoruTest(unittest.TestCase):
    def test_tanim_kaliplari(self):
        satirlar = [
            ("Kuyruk: İlk eklenen öğe ilk çıkar.", "Kuyruk", "İlk eklenen öğe ilk çıkar."),
            ("Yığın — Son giren öğe ilk çıkar.", "Yığın", "Son giren öğe ilk çıkar."),
            ("Ağaç - Düğümlerden oluşan hiyerarşik yapı.", "Ağaç",
             "Düğümlerden oluşan hiyerarşik yapı."),
            ("**Tepe** son eklenen öğedir.", "Tepe", "son eklenen öğedir."),
            ("Süreç, çalışan programın bir örneğidir.", "Süreç", "çalışan programın bir örneğidir."),
            ("Bağlam saklanan işlemci durumuna denir.", "Bağlam", "saklanan işlemci durumuna"),
            ("Zaman dilimi, ayrılmış süre olarak tanımlanır.", "Zaman dilimi", "ayrılmış süre"),
            ("Kesme, işlemciye gönderilen sinyal anlamına gelir.", "Kesme",
             "işlemciye gönderilen sinyal"),
        ]
        sorular = list(soru_uret("\n".join(s[0] for s in satirlar), KAYNAK))
        self.assertEqual(sorular, [
            {"soru": f"{terim} nedir?", "cevap": cevap, "tur": "tanim",
             "kaynak": KAYNAK, "satir": no}
            for no, (_, terim, cevap) in enumerate(satirlar, 1)
        ])
        for ek in ("dır", "dir", "dur", "dür", "tır", "tir", "tur", "tür"):
            self.assertEqual(len(list(soru_uret(f"Terim, bu tanım{ek}.", KAYNAK))), 1)

    def test_baslik_paragraf_ve_liste(self):
        metin = ("# Temel işlemler ###\n\nİlk paragraf iki satıra\nyayılabilir.\n\n"
                 "- Ekle\n- Sil\n- Bak\n\n"
                 "Kuyruk\n======\n* Öğe sondan kuyruğa eklenir.\n* Öğe baştan alınır.\n"
                 "* Kuyruğun başına bakılır.\n")
        sorular = list(soru_uret(metin, KAYNAK))
        self.assertEqual([(s["soru"], s["satir"], s["tur"], s["cevap"]) for s in sorular], [
            ("Temel işlemler konusunu açıkla.", 1, "aciklama",
             "İlk paragraf iki satıra\nyayılabilir."),
            ("Temel işlemler: 3 öğeyi say.", 1, "liste", "Ekle\nSil\nBak"),
            ("Kuyruk konusunu açıkla.", 10, "aciklama", "Öğe sondan kuyruğa eklenir."),
            ("Kuyruk: 3 öğeyi say.", 10, "liste",
             "Öğe sondan kuyruğa eklenir.\nÖğe baştan alınır.\nKuyruğun başına bakılır."),
        ])
        sekiz = "# Liste\n" + "".join(f"{i}. Öğe\n" for i in range(1, 9))
        self.assertEqual(list(soru_uret(sekiz, KAYNAK))[0]["soru"], "Liste: 8 öğeyi say.")
        gec_liste = "# Liste\nKısa.\n\nBir paragraf daha.\n\n- A\n- B\n- C"
        self.assertEqual(list(soru_uret(gec_liste, KAYNAK))[0]["soru"], "Liste: 3 öğeyi say.")

    def test_soru_cevap_ve_bosluk(self):
        metin = ("S: İlk öğeyi söyle\nC: Kuyruğun başı\n\n"
                 "Soru: Son öğe hangisi?\nCevap: Yığının tepesi\n\n"
                 "LIFO ne zaman kullanılır?\nYığında.\n\n"
                 "Yığın {{LIFO}}, kuyruk {{ FIFO }} ile çalışır.\n"
                 "Talimat: {{Talimat metni}} veri olarak okunur.")
        self.assertEqual([(s["soru"], s["cevap"], s["satir"], s["tur"])
                          for s in soru_uret(metin, KAYNAK) if s["tur"] != "tanim"], [
            ("İlk öğeyi söyle", "Kuyruğun başı", 1, "soru_cevap"),
            ("Son öğe hangisi?", "Yığının tepesi", 4, "soru_cevap"),
            ("LIFO ne zaman kullanılır?", "Yığında.", 7, "soru_cevap"),
            ("Yığın […], kuyruk […] ile çalışır.", "LIFO; FIFO", 10, "bosluk"),
            ("Talimat: […] veri olarak okunur.", "Talimat metni", 11, "bosluk"),
        ])

    def test_yanlis_pozitifler(self):
        durumlar = [
            "Not: yarın sınav yok\nhttps://example.com:123\n14:30\n"
            "Adres: https://example.com\n**Vurgu**\nTerim — kısa\nTerim - kısa\n"
            "Kullanılan bir yöntemdir.\nBir terim olarak tanımlanır\nDers, bugün var.\n"
            "Bu metin bir şeye anlamına gelirse",
            "# AB\nBu içerik yeterince uzun olsa da başlık kısa.\n# Uzun\nKısa\n",
            "- Bir\n- İki\n- Üç\n# Liste\n- Bir\n- İki\n",
            "# Uzun liste\n" + "- Madde\n" * 9,
            "S: Eşleşmeyen soru\nMetin.\nSoru?\n\nAraya boşluk girdi.\n"
            "Diğer soru?\nSon soru?\n## Son",
            "Kapanmamış {{boşluk\nBoş işaret {{ }}\nTek süslü {parantez}\nÜçlü {{{veri}}}",
            "Sınav saati: 14:30, salon B-204.\nVize - 09.00 derslikte.",
        ]
        for metin in durumlar:
            with self.subTest(metin=metin):
                self.assertEqual(list(soru_uret(metin, KAYNAK)), [])

    def test_yaml_kod_citleri_ve_kaynak_satiri(self):
        metin = ("\ufeff---\nBaşlık: Soruya dönüşmemesi gereken alan\n---\n"
                 "# Kod\n````python\nx: int\nGizli: Bu bir kod satırıdır.\n"
                 "```\nGizli: Bu da kod satırıdır.\n````\n\n"
                 "Açık: Bu tanım görünmelidir.\nSoru?\n~~~\nC: Bu cevap kodda.\n"
                 "~~~\nAyrık: Bu tanım da görünmelidir.\n"
                 "~~~md\nKapanmayan: Buradan sonrası kod bloğudur.\n{{gizli}}")
        self.assertEqual([(s["soru"], s["satir"]) for s in soru_uret(metin, KAYNAK)],
                         [("Açık nedir?", 12), ("Ayrık nedir?", 17)])

    def test_tekrar_ve_cevap_siniri(self):
        metin = "İş  Akışı: " + "a" * 401 + "\nİŞ AKIŞI — Bu ikinci açıklamadır."
        soru, = soru_uret(metin, KAYNAK)
        self.assertEqual(len(soru["cevap"]), 400)
        self.assertTrue(soru["cevap"].endswith("…"))
        self.assertEqual(soru["satir"], 1)

    def test_100_kb_tarama_suresi(self):
        for metin in ("x" * 100_000, "# Liste\n" + "- öğe\n" * 16_666,
                      "{{" * 50_000, " " * 99_970 + "Terim: uzun bir açıklama",
                      "{{a}} " * 16_666, "x\n" * 50_000):
            with self.subTest(ilk=metin[:20], uzunluk=len(metin)):
                bas = perf_counter()
                list(soru_uret(metin, KAYNAK))
                self.assertLess(perf_counter() - bas, 0.2)


class SoruAracTest(unittest.TestCase):
    def setUp(self):
        gecici = tempfile.TemporaryDirectory(dir=DEPO)
        self.addCleanup(gecici.cleanup)
        self.klasor = Path(gecici.name)
        self.kok = self.klasor / "notlar"
        (self.kok / "Ders").mkdir(parents=True)
        self.yaz("Ders/a.md", "# İşlem listesi\n- Ekle\n- Sil\n- Bak\n")
        self.yaz("Ders/b.txt", "Yığın: Öğelerin son giren ilk çıkar yapısı.\n"
                 "Kuyruk: Öğelerin ilk giren ilk çıkar yapısı.\n")
        self.yaz("kök.md", "YIĞIN — Aynı soru için başka bir açıklama.\n"
                 "Düğüm: Bir veri yapısının temel birimi.\n")
        self.yaz("dışlanır.py", "Kod: Python uzantılı dosyalar taranmaz.")
        self.dosyalar = Dosyalar(self.kok)

    def yaz(self, yol, metin):
        (self.kok / yol).write_text(metin, encoding="utf-8")

    def test_kapsam_tekrar_sinir_ve_karistirma(self):
        tumu = tekrar_sorulari(self.dosyalar)
        self.assertEqual(len(tumu["sorular"]), 4)
        ders = tekrar_sorulari(self.dosyalar, ders="Ders")
        self.assertEqual(len(ders["sorular"]), 3)
        self.assertEqual(ders, tekrar_sorulari(self.dosyalar, yol="Ders"))
        tek = tekrar_sorulari(self.dosyalar, yol="Ders/a.md")
        self.assertEqual(tek["markdown"], "S: İşlem listesi: 3 öğeyi say.\nC: Ekle; Sil; Bak")
        self.assertEqual(tek["sorular"][0]["kaynak"], "Ders/a.md")
        beklenen = tumu["sorular"][:]
        random.Random(-7).shuffle(beklenen)
        argumanlar = {"en_fazla": 2, "karistir": True, "tohum": -7}
        sonuc = tekrar_sorulari(self.dosyalar, **argumanlar)
        self.assertEqual(sonuc, tekrar_sorulari(self.dosyalar, **argumanlar))
        self.assertTrue(sonuc["kesildi"])
        self.assertEqual(sonuc["sorular"], beklenen[:2])
        self.assertEqual(len(sonuc["markdown"].split("\n\n")), 2)

    def test_yol_dosya_uzantisi_ve_boyut(self):
        dis = self.klasor / "dis.md"
        dis.write_text("Gizli: Bu dosya kökün dışında.", encoding="utf-8")
        self.yaz("büyük.md", "x" * (BOYUT + 1))
        for yol in ("../dis.md", str(dis), "Ders/../kök.md", "dışlanır.py", "büyük.md"):
            with self.subTest(yol=yol), self.assertRaises(ValueError):
                tekrar_sorulari(self.dosyalar, yol=yol)
        for argumanlar in ({"ders": ".."}, {"ders": "Ders", "yol": "kök.md"}):
            with self.assertRaises(ValueError):
                tekrar_sorulari(self.dosyalar, **argumanlar)

    def test_cli(self):
        komut = [sys.executable, "-m", "ders_notlari", "sorular", "--kok", str(self.kok),
                 "--ders", "Ders", "--en-fazla", "1"]
        cikti = subprocess.run(komut, cwd=DEPO, capture_output=True, check=True, timeout=10)
        self.assertEqual(cikti.stdout.decode(), "S: İşlem listesi: 3 öğeyi say.\nC: Ekle; Sil; Bak\n")
        sonuc = subprocess.run([*komut, "--bicim", "json"], cwd=DEPO, capture_output=True,
                               check=True, timeout=10)
        self.assertEqual(json.loads(sonuc.stdout),
                         tekrar_sorulari(self.dosyalar, ders="Ders", en_fazla=1))
        gecersiz = subprocess.run([*komut, "--en-fazla", "201"], cwd=DEPO,
                                  capture_output=True, timeout=10)
        self.assertEqual(gecersiz.returncode, 2)
        self.assertEqual(gecersiz.stdout, b"")


if __name__ == "__main__":
    unittest.main()
