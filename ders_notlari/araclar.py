"""Araç şemaları, doğrulama ve Türkçe sonuçların oluşturulması."""

import json
import re
import unicodedata
from datetime import datetime
from pathlib import PurePosixPath

from .sorular import kart_satiri, tekrar_sorulari
from .teslimler import ISTANBUL, plan, teslimler, tr_kucuk

YANIT_SINIRI = 60_000


def json_yaz(deger):
    return json.dumps(deger, ensure_ascii=False, separators=(",", ":")).encode(
        "utf-8", errors="backslashreplace").decode("utf-8")


def tam(sinir, varsayilan=None, minimum=1):
    sema = {"type": "integer", "minimum": minimum, "maximum": sinir}
    if varsayilan is not None:
        sema["default"] = varsayilan
    return sema


METIN = {"type": "string", "minLength": 1, "maxLength": 4096}
SAAT = {"type": "number", "minimum": 0, "maximum": 168, "default": 10}


def arac(ad, aciklama, alanlar, zorunlu=()):
    return {"name": ad, "description": aciklama, "inputSchema": {
        "type": "object", "properties": alanlar, "required": list(zorunlu),
        "additionalProperties": False,
    }}


ARACLAR = [
    arac("dersleri_listele", "Ders klasörlerini, not sayılarını ve son değişiklikleri gösterir.", {}),
    arac("notlarda_ara", "Notlarda aynı satırda geçen tüm sözcükleri arar.",
         {"sorgu": METIN, "ders": METIN, "en_fazla": tam(200, 20),
          "aksan_duyarsiz": {"type": "boolean", "default": False}}, ("sorgu",)),
    arac("not_oku", "Bir metin notunu veya belirtilen satır aralığını okur.",
         {"yol": METIN, "baslangic_satiri": tam(524289, 1),
          "satir_sayisi": tam(524289)}, ("yol",)),
    arac("basliklari_getir", "Markdown başlık ağacını ve satır numaralarını çıkarır.",
         {"yol": METIN}, ("yol",)),
    arac("teslimleri_listele", "Yaklaşan ve geçmiş teslimleri, tarih hatalarıyla birlikte gösterir.",
         {"gun": tam(3650, 14, minimum=0)}),
    arac("haftalik_plan", "Teslimlerden, saat bütçesine uyan günlük çalışma blokları önerir.",
         {"saat_butcesi": SAAT}),
    arac("tekrar_sorulari", "Notlardan kaynaklı tekrar soruları ve aktarılabilir Markdown çıkarır.",
         {"ders": METIN, "yol": METIN, "en_fazla": tam(200, 30),
          "karistir": {"type": "boolean", "default": False}, "tohum": {"type": "integer"}}),
]
SEMALAR = {oge["name"]: oge["inputSchema"] for oge in ARACLAR}


def dogrula(sema, argumanlar):
    alanlar = sema["properties"]
    if not isinstance(argumanlar, dict):
        raise ValueError("arguments bir nesne olmalı.")
    if set(argumanlar) - alanlar.keys():
        raise ValueError("Bilinmeyen parametre.")
    if set(sema["required"]) - argumanlar.keys():
        raise ValueError("Zorunlu parametre eksik.")
    for ad, deger in argumanlar.items():
        kural = alanlar[ad]
        tur = kural["type"]
        if tur == "string":
            gecerli = (isinstance(deger, str) and bool(deger.strip())
                       and len(deger) <= kural["maxLength"])
        elif tur == "boolean":
            gecerli = type(deger) is bool
        else:
            tipler = (int,) if tur == "integer" else (int, float)
            gecerli = (type(deger) in tipler
                       and ("minimum" not in kural or deger >= kural["minimum"])
                       and ("maximum" not in kural or deger <= kural["maximum"]))
        if not gecerli:
            raise ValueError(f"Geçersiz parametre ({ad}).")


def dersleri_listele(dosyalar):
    sonuc = []
    for ders in dosyalar.dersler():
        zaman = dosyalar.yol(ders, klasor=True).stat().st_mtime
        sayi = 0
        for _, durum in dosyalar.listele(ders):
            sayi += 1
            zaman = max(zaman, durum.st_mtime)
        sonuc.append({"ders": ders, "dosya_sayisi": sayi,
                      "son_degisiklik": datetime.fromtimestamp(zaman, ISTANBUL).isoformat()})
    return {"dersler": sonuc}


BASLIK = re.compile(r"^ {0,3}(#{1,6})(?:[ \t]+|$)(.*)")
CIT = re.compile(r"^ {0,3}(`{3,}|~{3,})(.*)$")
SETEXT = re.compile(r"^ {0,3}(=+|-+)[ \t]*$")


def arama_metni(metin, aksan_duyarsiz):
    metin = tr_kucuk(metin)
    if aksan_duyarsiz:
        metin = "".join(harf for harf in unicodedata.normalize("NFD", metin)
                        if not unicodedata.combining(harf))
    return metin


def notlarda_ara(dosyalar, sorgu, ders=None, en_fazla=20, aksan_duyarsiz=False):
    if ders is not None and ("/" in ders or ders not in dosyalar.dersler()):
        raise ValueError("Ders, kökteki erişilebilir bir ders klasörü olmalı.")
    terimler = set(arama_metni(sorgu, aksan_duyarsiz).split())
    if not terimler:
        raise ValueError("Sorgu en az bir arama terimi içermeli.")
    gruplar = {2: [], 1: []}
    uyarilar = []
    sayi = 0
    for yol, _ in dosyalar.listele(ders):
        try:
            metin, bozuk = dosyalar.oku(yol)
        except ValueError:
            uyarilar.append(f"{yol} okunamadı.")
            continue
        if bozuk:
            uyarilar.append(f"{yol} UTF-8 hata toleransıyla okundu.")
        satirlar = metin.splitlines()
        for i, satir in enumerate(satirlar):
            kucuk = arama_metni(satir, aksan_duyarsiz)
            if not all(terim in kucuk for terim in terimler):
                continue
            sayi += 1
            puan = 2 if BASLIK.match(satir) else 1
            if len(gruplar[puan]) == en_fazla:
                continue
            gruplar[puan].append({"yol": yol, "satir": i + 1, "puan": puan, "baglam": [
                {"satir": j + 1, "metin": satirlar[j]}
                for j in range(max(0, i - 1), min(len(satirlar), i + 2))
            ]})
    return {"sonuclar": (gruplar[2] + gruplar[1])[:en_fazla], "toplam_eslesme": sayi,
            "kesildi": sayi > en_fazla, "uyarilar": uyarilar}


def not_oku(dosyalar, yol, baslangic_satiri=1, satir_sayisi=None):
    metin, bozuk = dosyalar.oku(yol)
    satirlar = metin.splitlines(keepends=True)
    bas = baslangic_satiri - 1
    son = min(len(satirlar), bas + satir_sayisi) if satir_sayisi is not None else len(satirlar)
    return {"yol": yol, "baslangic_satiri": baslangic_satiri,
            "bitis_satiri": son if son > bas else None, "toplam_satir": len(satirlar),
            "icerik": "".join(satirlar[bas:son]), "utf8_hata_toleransi": bozuk}


def basliklari_getir(dosyalar, yol):
    if PurePosixPath(yol).suffix.lower() != ".md":
        raise ValueError("Başlık ağacı için bir .md dosyası seçin.")
    metin, bozuk = dosyalar.oku(yol)
    satirlar = metin.splitlines()
    agac = []
    yigin = []
    cit = None
    onceki = None
    for no, satir in enumerate(satirlar, 1):
        isaret = CIT.match(satir)
        if cit:
            if (isaret and isaret[1].startswith(cit) and not isaret[2].strip()):
                cit = None
            continue
        if isaret:
            cit = isaret[1]
            onceki = None
            continue
        eslesme = BASLIK.match(satir)
        alt_cizgi = SETEXT.match(satir)
        if eslesme:
            duzey = len(eslesme[1])
            baslik = re.sub(r"(?:^|[ \t]+)#+[ \t]*$", "", eslesme[2]).strip()
            baslik_no = no
        elif alt_cizgi and onceki:
            duzey = 1 if alt_cizgi[1][0] == "=" else 2
            baslik_no, baslik = onceki
        else:
            onceki = None
            if satir.strip() and not alt_cizgi and not re.match(r"^(?: {4}|\t| {0,3}(?:[>-]|[*+] ))", satir):
                onceki = (no, satir.strip())
            continue
        onceki = None
        while yigin and yigin[-1]["duzey"] >= duzey:
            yigin.pop()
        oge = {"baslik": baslik, "duzey": duzey, "satir": baslik_no, "alt_basliklar": []}
        hedef = yigin[-1]["alt_basliklar"] if yigin else agac
        hedef.append(oge)
        yigin.append(oge)
    return {"yol": yol, "basliklar": agac, "utf8_hata_toleransi": bozuk}


def tablo_hucresi(metin):
    return metin.replace("\\", "\\\\").replace("|", "\\|").replace("\n", " ").replace("\r", " ")


def plan_araci(dosyalar, saat_butcesi=10):
    return plan(teslimler(dosyalar, gun=7), saat_butcesi)


ISLEMLER = {islem.__name__: islem for islem in (
    dersleri_listele, notlarda_ara, not_oku, basliklari_getir, tekrar_sorulari)}
ISLEMLER.update(teslimleri_listele=teslimler, haftalik_plan=plan_araci)


def okunabilir(ad, veri):
    if ad == "dersleri_listele":
        return ["Dersler"] + [f"{d['ders']} · {d['dosya_sayisi']} dosya · {d['son_degisiklik']}"
                              for d in veri["dersler"]]
    if ad == "notlarda_ara":
        satirlar = [f"{veri['toplam_eslesme']} eşleşme"]
        for oge in veri["sonuclar"]:
            satirlar.append(f"{oge['yol']} · satır {oge['satir']}")
            satirlar.extend(f"{b['satir']} | {b['metin']}" for b in oge["baglam"])
        return satirlar
    if ad == "not_oku":
        return [f"{veri['yol']} · {veri['toplam_satir']} satır", veri["icerik"]]
    if ad == "tekrar_sorulari":
        return [f"{len(veri['sorular'])} tekrar sorusu",
                *(f"{s['soru']} → {s['cevap']} ({s['kaynak']}:{s['satir']})" for s in veri["sorular"])]
    if ad == "basliklari_getir":
        def agaci_yaz(ogeler, girinti=0):
            for oge in ogeler:
                yield f"{'  ' * girinti}- {oge['baslik']} (satır {oge['satir']})"
                yield from agaci_yaz(oge["alt_basliklar"], girinti + 1)

        return [f"{veri['yol']} · İçindekiler", *agaci_yaz(veri["basliklar"])]
    if ad == "teslimleri_listele":
        satirlar = [f"Bugün {veri['bugun']}"]
        for grup, etiket in (("yaklasan", "Yaklaşan"), ("gecmis", "Geçmiş")):
            satirlar.append(f"{etiket} teslimler")
            for oge in veri[grup]:
                satirlar.append(f"- {oge['tarih']} · {oge['baslik']} ({oge['kalan_gun']} gün) "
                                 f"· {oge['yol']}:{oge['satir']} · {oge['aciklama']}")
        satirlar.append("Anlaşılamadı")
        satirlar.extend(f"- {o['yol']}:{o['satir']} · {o['metin']}" for o in veri["anlasilamadi"])
        return satirlar
    return [f"Çalışma planı · {veri['toplam_dakika']} dakika önerildi",
            "", "| Tarih | Teslim | Süre |", "| --- | --- | ---: |",
            *(f"| {b['tarih']} | {tablo_hucresi(b['baslik'])} | {b['dakika']} dk |"
              for b in veri["bloklar"])]


def kisalt(metin, butce):
    """JSON kaçışlarının da sınır içinde kaldığı en uzun ön eki seçer."""
    alt, ust = 0, min(len(metin), max(0, butce))
    while alt < ust:
        orta = (alt + ust + 1) // 2
        if len(json_yaz(metin[:orta])) - 2 <= butce:
            alt = orta
        else:
            ust = orta - 1
    return metin[:alt]


def veri_kisalt(deger, butce):
    # İçerik büyüdüğünde liste ön ekini ve tek bir büyük öğenin alanlarını koru.
    if isinstance(deger, str):
        return kisalt(deger, butce - 2)
    if isinstance(deger, list):
        sonuc = []
        kalan = butce - 2
        for oge in deger:
            boyut = len(json_yaz(oge)) + bool(sonuc)
            if boyut > kalan:
                if not sonuc and kalan >= 256:
                    sonuc.append(veri_kisalt(oge, kalan))
                break
            sonuc.append(oge)
            kalan -= boyut
        return sonuc
    if isinstance(deger, dict):
        sabit = {k: v for k, v in deger.items() if not isinstance(v, (list, str, dict))}
        alanlar = {k: v for k, v in deger.items() if k not in sabit}
        kalan = butce - len(json_yaz({**sabit, **dict.fromkeys(alanlar)}))
        for sira, (ad, oge) in enumerate(alanlar.items()):
            pay = max(0, kalan // (len(alanlar) - sira))
            sinirli = veri_kisalt(oge, pay)
            kalan -= len(json_yaz(sinirli)) - 4
            sabit[ad] = sinirli
        return sabit
    return deger


def kartlari_kisalt(veri, butce):
    # Sorular ve Markdown çıktısı aynı tam kartları içersin.
    sonuc = {"sorular": [], "markdown": "", "kesildi": True, "uyarilar": []}
    kalan = butce - len(json_yaz(sonuc))
    satirlar = []
    for oge in veri["sorular"]:
        satir = kart_satiri(oge)
        boyut = len(json_yaz(oge)) + len(json_yaz(satir)) - 2 + (4 if satirlar else 0)
        if boyut > kalan:
            break
        kalan -= boyut
        sonuc["sorular"].append(oge)
        satirlar.append(satir)
    sonuc["markdown"] = "\n\n".join(satirlar)
    sonuc["uyarilar"] = veri_kisalt(veri["uyarilar"], kalan + 2)
    return sonuc


def calistir(ad, argumanlar, dosyalar):
    if ad not in SEMALAR:
        mesaj = "Bilinmeyen araç."
        return {"isError": True, "content": [{"type": "text", "text": mesaj}],
                "structuredContent": {"hata": mesaj}}
    dogrula(SEMALAR[ad], argumanlar)
    veri = ISLEMLER[ad](dosyalar, **argumanlar)
    butce = (YANIT_SINIRI - 2048) // 2
    if len(json_yaz(veri)) > butce:
        veri = (kartlari_kisalt(veri, butce) if ad == "tekrar_sorulari"
                else veri_kisalt(veri, butce))
        veri["kesildi"] = True
    satirlar = okunabilir(ad, veri)
    if veri.get("utf8_hata_toleransi"):
        satirlar.append("Dosya UTF-8 hata toleransıyla okundu.")
    satirlar.extend(veri.get("uyarilar", []))
    metin = "\n".join(satirlar)
    if len(json_yaz(metin)) > butce:
        metin = kisalt(metin, butce - 2)
        veri["kesildi"] = True
    if veri.get("kesildi"):
        metin += "\nSonuç sınır nedeniyle kesildi."
    return {"content": [{"type": "text", "text": metin}], "structuredContent": veri}
