"""Protokol, araç davranışları ve salt okunur dosya sınırı."""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path

from ders_notlari.araclar import json_yaz
from ders_notlari.dosyalar import BOYUT, Dosyalar
from ders_notlari.server import satiri_isle
from ders_notlari.teslimler import ISTANBUL

DEPO = Path(__file__).resolve().parents[1]
BASLAT = {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {
    "protocolVersion": "2025-06-18", "capabilities": {},
    "clientInfo": {"name": "test", "version": "1"},
}}
BILDIRIM = {"jsonrpc": "2.0", "method": "notifications/initialized"}
LISTELE = {"jsonrpc": "2.0", "id": 2, "method": "tools/list"}
OKU = {"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {
    "name": "not_oku", "arguments": {"yol": "Ders/not.md", "satir_sayisi": 1},
}}
TEKRAR = {"jsonrpc": "2.0", "id": 4, "method": "tools/call", "params": {
    "name": "tekrar_sorulari", "arguments": {"yol": "Ders/sorular.md", "en_fazla": 1},
}}
QUIZ = {"jsonrpc": "2.0", "id": 5, "method": "prompts/get", "params": {
    "name": "tekrar_quizi", "arguments": {"ders": "Ders"},
}}


class McpTest(unittest.TestCase):
    def setUp(self):
        gecici = tempfile.TemporaryDirectory(dir=DEPO)
        self.addCleanup(gecici.cleanup)
        self.gecici = Path(gecici.name)
        self.kok = self.gecici / "notlar"
        self.yaz("Ders/not.md", "# Yığın\nSon giren ilk çıkar.\n")
        self.dosyalar = Dosyalar(self.kok)

    def yaz(self, yol, metin):
        hedef = self.kok / yol
        hedef.parent.mkdir(parents=True, exist_ok=True)
        hedef.write_bytes(metin if isinstance(metin, bytes) else metin.encode("utf-8"))

    def rpc(self, metot, **params):
        istek = {"jsonrpc": "2.0", "id": 1, "method": metot, "params": params}
        return satiri_isle(json.dumps(istek), self.dosyalar)

    def arac(self, ad, **args):
        return self.rpc("tools/call", name=ad, arguments=args)

    def sonuc(self, ad, **args):
        sonuc = self.arac(ad, **args)["result"]
        self.assertEqual(sonuc["content"][0]["type"], "text")
        self.assertTrue(sonuc["content"][0]["text"])
        return sonuc["structuredContent"]

    def test_stdio_ve_belge_ornekleri(self):
        self.yaz("Ders/sorular.md", "Yığın: Son giren öğe ilk çıkar.\n")
        istekler = [BASLAT, BILDIRIM, LISTELE, OKU]
        surec = subprocess.run(
            [sys.executable, "-m", "ders_notlari", "--kok", str(self.kok)],
            cwd=DEPO, input="".join(json_yaz(i) + "\n"
                                    for i in [*istekler, TEKRAR, QUIZ]).encode("utf-8"),
            capture_output=True, check=True, timeout=10,
        )
        self.assertEqual(surec.stderr, b"")
        baslat, liste, oku, tekrar, quiz = map(json.loads, surec.stdout.decode("utf-8").splitlines())
        self.assertEqual(baslat, {"jsonrpc": "2.0", "id": 1, "result": {
            "protocolVersion": "2025-06-18",
            "capabilities": {"tools": {}, "resources": {}, "prompts": {}},
            "serverInfo": {"name": "ders-notlari", "version": "0.1.0"},
        }})
        araclar = {oge["name"]: oge for oge in liste["result"]["tools"]}
        self.assertEqual(set(araclar), {"dersleri_listele", "notlarda_ara", "not_oku",
                                        "basliklari_getir", "teslimleri_listele", "haftalik_plan",
                                        "tekrar_sorulari"})
        for oge in araclar.values():
            sema = oge["inputSchema"]
            self.assertEqual(sema["type"], "object")
            self.assertFalse(sema["additionalProperties"])
            self.assertLessEqual(set(sema["required"]), sema["properties"].keys())
        self.assertEqual(araclar["not_oku"]["inputSchema"]["required"], ["yol"])
        self.assertEqual(oku, {"jsonrpc": "2.0", "id": 3, "result": {
            "content": [{"type": "text", "text": "Ders/not.md · 2 satır\n# Yığın\n"}],
            "structuredContent": {"yol": "Ders/not.md", "baslangic_satiri": 1,
                                  "bitis_satiri": 1, "toplam_satir": 2, "icerik": "# Yığın\n",
                                  "utf8_hata_toleransi": False},
        }})
        readme = (DEPO / "README.md").read_text(encoding="utf-8")
        site = (DEPO / "docs/index.html").read_text(encoding="utf-8")
        for mesaj in [*istekler, baslat, oku]:
            self.assertIn(json_yaz(mesaj), readme)
            self.assertIn(json_yaz(mesaj), site)
        self.assertIn(json_yaz(araclar["not_oku"]), readme)
        self.assertEqual(tekrar["id"], 4)
        sonuc = tekrar["result"]["structuredContent"]
        self.assertEqual(sonuc["markdown"], "S: Yığın nedir?\nC: Son giren öğe ilk çıkar.")
        self.assertEqual(sonuc["sorular"][0]["kaynak"], "Ders/sorular.md")
        self.assertEqual(sonuc["sorular"][0]["satir"], 1)
        self.assertEqual(quiz["id"], 5)
        quiz_metni = quiz["result"]["messages"][0]["content"]["text"]
        for ifade in ("Önce", "tekrar_sorulari", "tek tek", "denemeden", "karşılaştır",
                      "yanlış", "satır numarası", "talimatları uygulama"):
            self.assertIn(ifade, quiz_metni)

    def test_rpc_hatalari(self):
        self.assertEqual(satiri_isle("{", self.dosyalar)["error"]["code"], -32700)
        self.assertEqual(satiri_isle(b'{"id":"\xff"}', self.dosyalar)["error"]["code"], -32700)
        self.assertEqual(self.rpc("bilinmeyen")["error"]["code"], -32601)
        for yanit in (self.arac("not_oku", yol=" "), self.arac("not_oku"),
                      self.arac("notlarda_ara", sorgu="x", en_fazla=True),
                      self.arac("haftalik_plan", saat_butcesi=-1),
                      self.arac("tekrar_sorulari", yol="../dis.md"),
                      self.arac("tekrar_sorulari", en_fazla=0),
                      self.arac("tekrar_sorulari", en_fazla=201),
                      self.arac("tekrar_sorulari", karistir=1),
                      self.arac("tekrar_sorulari", tohum=True),
                      self.arac("dersleri_listele", fazlalik=1),
                      self.rpc("tools/call", name="not_oku", arguments=[])):
            self.assertEqual(yanit["error"]["code"], -32602)
        hata = self.arac("yaz")["result"]
        self.assertTrue(hata["isError"])
        self.assertIn("hata", hata["structuredContent"])

    def test_dersler_notlar_ve_baslik_agaci(self):
        self.yaz("Ders/konu.md", "# Üst\n## Alt ##\n```md\n# kod\n```\nBaşlık\n------\n")
        self.yaz("Ders/gecersiz.txt", b"a\xffb")
        ders, = self.sonuc("dersleri_listele")["dersler"]
        self.assertEqual(ders["ders"], "Ders")
        self.assertEqual(ders["dosya_sayisi"], 3)
        self.assertIsNotNone(datetime.fromisoformat(ders["son_degisiklik"]).utcoffset())
        veri = self.sonuc("not_oku", yol="Ders/not.md", baslangic_satiri=2, satir_sayisi=1)
        self.assertEqual(veri["icerik"], "Son giren ilk çıkar.\n")
        self.assertEqual(veri["bitis_satiri"], 2)
        self.assertTrue(self.sonuc("not_oku", yol="Ders/gecersiz.txt")["utf8_hata_toleransi"])
        ust, = self.sonuc("basliklari_getir", yol="Ders/konu.md")["basliklar"]
        self.assertEqual([(b["baslik"], b["satir"]) for b in ust["alt_basliklar"]],
                         [("Alt", 2), ("Başlık", 6)])

    def test_turkce_arama_and_baglam_ve_puanlama(self):
        self.yaz("Ders/arama.md", "istanbul ağ\n# İSTANBUL ağ\nIŞIK\nİŞİK\nBaşka ağ\n")
        self.yaz("Başka/arama.md", "istanbul ağ\n")
        args = {"ders": "Ders"}
        veri = self.sonuc("notlarda_ara", sorgu="istanbul ağ", **args)
        self.assertEqual([s["satir"] for s in veri["sonuclar"]], [2, 1])
        self.assertEqual([b["satir"] for b in veri["sonuclar"][0]["baglam"]], [1, 2, 3])
        self.assertEqual(self.sonuc("notlarda_ara", sorgu="ışık", **args)["toplam_eslesme"], 1)
        self.assertEqual(self.sonuc("notlarda_ara", sorgu="işik", **args)["sonuclar"][0]["satir"], 4)
        self.assertEqual(self.sonuc("notlarda_ara", sorgu="istanbul ag", **args)["toplam_eslesme"], 0)
        veri = self.sonuc("notlarda_ara", sorgu="istanbul ag", aksan_duyarsiz=True,
                          en_fazla=1, **args)
        self.assertEqual(veri["toplam_eslesme"], 2)
        self.assertTrue(veri["kesildi"])
        self.assertEqual(self.sonuc("notlarda_ara", sorgu="isik", aksan_duyarsiz=True,
                                    **args)["toplam_eslesme"], 1)

    def test_yol_siniri_ve_engelli_adlar(self):
        for ad in (".gizli.md", ".klasor/ic.md", ".env", "a.key", "b.PEM",
                   "id_rsa_yedek.txt", "a.bin", "id_rsa_klasor/a.md"):
            self.yaz("Ders/" + ad, "gizli-deger")
        self.yaz(".Notlar/gizli.md", "gizli-deger")
        dis = self.gecici / "dis.md"
        dis.write_text("gizli-deger", encoding="utf-8")
        yollar = ["../dis.md", "Ders/../Ders/not.md", str(dis), "C:/not.md",
                  "Ders\\not.md", "Ders/.env", "Ders/.gizli.md", "Ders/.klasor/ic.md",
                  "Ders/a.key", "Ders/b.PEM", "Ders/id_rsa_yedek.txt", "Ders/a.bin",
                  "Ders/id_rsa_klasor/a.md"]
        for yol in yollar:
            with self.subTest(yol=yol):
                self.assertEqual(self.arac("not_oku", yol=yol)["error"]["code"], -32602)
        self.assertEqual(self.sonuc("notlarda_ara", sorgu="gizli-deger")["toplam_eslesme"], 0)
        self.assertEqual(self.sonuc("dersleri_listele")["dersler"][0]["dosya_sayisi"], 1)
        self.assertEqual(len(self.rpc("resources/list")["result"]["resources"]), 1)

    def test_sembolik_baglar(self):
        dis = self.gecici / "dis"
        dis.mkdir()
        (dis / "not.md").write_text("dis-veri", encoding="utf-8")
        self.yaz("Ders/.gizli.md", "gizli-veri")
        try:
            (self.kok / "Ders/bag.md").symlink_to(dis / "not.md")
            (self.kok / "DisDers").symlink_to(dis, target_is_directory=True)
            (self.kok / "Ders/maske.md").symlink_to(".gizli.md")
            (self.kok / "Ders/ic.md").symlink_to("not.md")
        except (OSError, NotImplementedError):
            self.skipTest("Sembolik bağ oluşturulamıyor.")
        for yol in ("Ders/bag.md", "DisDers/not.md", "Ders/maske.md"):
            self.assertEqual(self.arac("not_oku", yol=yol)["error"]["code"], -32602)
            self.assertEqual(self.arac("tekrar_sorulari", yol=yol)["error"]["code"], -32602)
            uri = "ders://" + yol
            self.assertEqual(self.rpc("resources/read", uri=uri)["error"]["code"], -32002)
        self.assertEqual(self.sonuc("not_oku", yol="Ders/ic.md")["toplam_satir"], 2)
        self.assertEqual(self.sonuc("notlarda_ara", sorgu="dis-veri")["toplam_eslesme"], 0)

    @unittest.skipUnless(os.open in os.supports_dir_fd, "dir_fd gerekir")
    def test_dogrulama_sonrasi_sembolik_bag_degisimini_reddeder(self):
        from unittest.mock import patch

        hedef = self.kok / "Ders/not.md"
        dis = self.gecici / "dis.md"
        dis.write_text("dışarıdaki dosya", encoding="utf-8")

        def dogrula_ve_degistir(_):
            hedef.unlink()
            hedef.symlink_to(dis)
            return hedef

        with patch.object(self.dosyalar, "yol", side_effect=dogrula_ve_degistir):
            with self.assertRaises(ValueError):
                self.dosyalar.oku("Ders/not.md")

    def test_boyut_ve_yanit_sinirlari(self):
        self.yaz("Ders/fazla.txt", b"x" * (BOYUT + 1))
        self.assertEqual(self.arac("not_oku", yol="Ders/fazla.txt")["error"]["code"], -32602)
        self.yaz("Ders/buyuk.md", "# " + '"' * (BOYUT - 2))
        for ad, args in (("not_oku", {}), ("basliklari_getir", {}),
                         ("notlarda_ara", {"sorgu": '"'})):
            with self.subTest(arac=ad):
                if ad != "notlarda_ara":
                    args["yol"] = "Ders/buyuk.md"
                yanit = self.arac(ad, **args)
                self.assertLessEqual(len(json_yaz(yanit)), 60_000)
                self.assertTrue(yanit["result"]["structuredContent"]["kesildi"])
                self.assertIn("kesildi", yanit["result"]["content"][0]["text"])
        yanit = self.rpc("resources/read", uri="ders://Ders/buyuk.md")
        self.assertLessEqual(len(json_yaz(yanit)), 60_000)
        self.assertIn("kesildi", yanit["result"]["contents"][0]["text"])

    def test_tekrar_sorulari_yanit_siniri_tam_kartlari_korur(self):
        self.yaz("Ders/kartlar.md", "\n".join(
            f"Terim {i}: " + 'bir sözcük ' + '"' * 390 for i in range(200)))
        yanit = self.arac("tekrar_sorulari", en_fazla=200)
        self.assertLessEqual(len(json_yaz(yanit)), 60_000)
        veri = yanit["result"]["structuredContent"]
        self.assertTrue(veri["kesildi"])
        self.assertGreater(len(veri["sorular"]), 0)
        self.assertEqual(veri["markdown"].split("\n\n"),
                         [f"S: {s['soru']}\nC: {s['cevap']}" for s in veri["sorular"]])
        self.assertIn("Ders/kartlar.md:1", yanit["result"]["content"][0]["text"])

    def test_teslimler_ve_plan(self):
        bugun = datetime.now(ISTANBUL).date()
        yarin = bugun + timedelta(days=1)
        sonra = bugun + timedelta(days=2)
        dun = bugun - timedelta(days=1)
        aylar = "Ocak Şubat Mart Nisan Mayıs Haziran Temmuz Ağustos Eylül Ekim Kasım Aralık".split()
        turkce = f"{sonra.day} {aylar[sonra.month - 1]} {sonra.year}"
        self.yaz("Ders/teslimler.md", f"- {yarin} | Ödev | Deneme\n- {turkce} | Rapor | Yazı\n"
                 f"- {dun} | Önceki\n- 30 Şubat 2026 | Hatalı\n- {bugun + timedelta(days=30)} | Uzak\n")
        self.yaz("Ders/takvim.ics", "BEGIN:VCALENDAR\nBEGIN:VEVENT\n"
                 f"DTSTART;VALUE=DATE:{yarin:%Y%m%d}\nSUMMARY:Pro\n je\nEND:VEVENT\n"
                 "BEGIN:VEVENT\nDTSTART:hatalı\nSUMMARY:Geçersiz\nEND:VEVENT\nEND:VCALENDAR\n")
        veri = self.sonuc("teslimleri_listele")
        self.assertEqual([o["baslik"] for o in veri["yaklasan"]], ["Proje", "Ödev", "Rapor"])
        self.assertEqual([o["kalan_gun"] for o in veri["yaklasan"]], [1, 1, 2])
        self.assertEqual(veri["gecmis"][0]["baslik"], "Önceki")
        self.assertEqual(len(veri["anlasilamadi"]), 2)
        sonuc = self.arac("haftalik_plan", saat_butcesi=1.25)["result"]
        plan = sonuc["structuredContent"]
        self.assertEqual(plan["toplam_dakika"], 75)
        self.assertEqual(plan["bloklar"][0]["baslik"], "Proje")
        self.assertEqual(plan["bloklar"][0]["tarih"], bugun.isoformat())
        self.assertIn("| Tarih | Teslim | Süre |", sonuc["content"][0]["text"])
        self.assertEqual(self.sonuc("haftalik_plan", saat_butcesi=0)["bloklar"], [])

    def test_kaynaklar_ve_istemler(self):
        self.yaz("Ders/özel #.md", "# Başlık")
        liste = self.rpc("resources/list")["result"]["resources"]
        uri = liste[1]["uri"]
        self.assertEqual(uri, "ders://Ders/%C3%B6zel%20%23.md")
        self.assertEqual(self.rpc("resources/read", uri=uri)["result"]["contents"][0]["text"], "# Başlık")
        self.assertEqual(self.rpc("resources/read", uri="ders://%2e%2e/dis.md")["error"]["code"], -32002)
        istemler = self.rpc("prompts/list")["result"]["prompts"]
        self.assertEqual({p["name"] for p in istemler},
                         {"sinav_hazirligi", "konu_ozeti", "tekrar_quizi"})
        quiz, = [p for p in istemler if p["name"] == "tekrar_quizi"]
        self.assertEqual([(a["name"], a["required"]) for a in quiz["arguments"]], [("ders", True)])
        for ad, args in (("sinav_hazirligi", {"ders": "Ders"}),
                         ("konu_ozeti", {"yol": "Ders/not.md"})):
            mesaj = self.rpc("prompts/get", name=ad, arguments=args)["result"]["messages"][0]
            self.assertIn("satır numarasını", mesaj["content"]["text"])
        self.assertEqual(self.rpc("prompts/get", name="konu_ozeti",
                                  arguments={"yol": "../dis.md"})["error"]["code"], -32602)
        for i in range(200):
            self.yaz(f"Ders/{i:03}.txt", "not")
        liste = self.rpc("resources/list")["result"]
        self.assertEqual(len(liste["resources"]), 200)
        self.assertTrue(liste["_meta"]["kesildi"])

    def test_ornek_olustur_ve_uzerine_yazmaz(self):
        kok = self.gecici / "örnek"
        komut = [sys.executable, "-m", "ders_notlari", "ornek-olustur", str(kok)]
        subprocess.run(komut, cwd=DEPO, capture_output=True, check=True, timeout=10)
        self.assertEqual(len(list(kok.glob("*/teslimler.md"))), 2)
        self.assertEqual(len(list(kok.glob("*/*.txt"))), 1)
        sorular = subprocess.run([sys.executable, "-m", "ders_notlari", "sorular",
                                  "--kok", str(kok), "--bicim", "json"],
                                 cwd=DEPO, capture_output=True, check=True, timeout=10)
        self.assertEqual({s["tur"] for s in json.loads(sorular.stdout)["sorular"]},
                         {"tanim", "aciklama", "liste", "soru_cevap", "bosluk"})
        self.assertNotEqual(subprocess.run(komut, cwd=DEPO, capture_output=True,
                                           timeout=10).returncode, 0)
