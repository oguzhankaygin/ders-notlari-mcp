"""Teslim tarihlerini okur ve çalışma bloklarına dönüştürür."""

import re
import unicodedata
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

try:
    ISTANBUL = ZoneInfo("Europe/Istanbul")
except ZoneInfoNotFoundError:
    ISTANBUL = timezone(timedelta(hours=3))

AYLAR = "ocak şubat mart nisan mayıs haziran temmuz ağustos eylül ekim kasım aralık".split()


def tr_kucuk(metin):
    metin = unicodedata.normalize("NFC", metin)
    return metin.translate(str.maketrans("Iİ", "ıi")).casefold()


def tarih_oku(metin):
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", metin):
        return date.fromisoformat(metin)
    gun, ay, yil = tr_kucuk(metin).split()
    return date(int(yil), AYLAR.index(ay) + 1, int(gun))


def takvim_tarihi(alan, metin):
    if re.fullmatch(r"[0-9]{8}", metin):
        return datetime.strptime(metin, "%Y%m%d").date()
    utc = metin.endswith("Z")
    an = datetime.strptime(metin.removesuffix("Z"), "%Y%m%dT%H%M%S")
    bolge = re.search(r';TZID="?([^;"]+)', alan)
    if utc:
        an = an.replace(tzinfo=timezone.utc)
    elif bolge:
        an = an.replace(tzinfo=ZoneInfo(bolge[1]))
    else:
        an = an.replace(tzinfo=ISTANBUL)
    return an.astimezone(ISTANBUL).date()


def takvim_satirlari(metin):
    # iCalendar devam satırı boşluk veya sekmeyle başlar.
    baslangic, parcalar = 0, []
    for no, satir in enumerate(metin.splitlines(), 1):
        if parcalar and satir.startswith((" ", "\t")):
            parcalar.append(satir[1:])
        else:
            if parcalar:
                yield baslangic, "".join(parcalar)
            baslangic, parcalar = no, [satir]
    if parcalar:
        yield baslangic, "".join(parcalar)


def takvim_metni(metin):
    return re.sub(r"\\([nN,;\\])", lambda m: "\n" if m[1] in "nN" else m[1], metin)


def takvim_olaylari(metin):
    olay = None
    for no, satir in takvim_satirlari(metin):
        if satir.upper() == "BEGIN:VEVENT":
            olay = {}
            baslangic = no
        elif satir.upper() == "END:VEVENT" and olay is not None:
            for alan in ("DUE", "DTSTART"):
                if alan in olay:
                    break
            baslik = olay.get("SUMMARY", ("", "Takvim etkinliği"))[1]
            aciklama = olay.get("DESCRIPTION", ("", ""))[1]
            try:
                tarih = takvim_tarihi(*olay[alan])
            except (ValueError, KeyError, OverflowError):
                tarih = None
            yield baslangic, tarih, takvim_metni(baslik), takvim_metni(aciklama)
            olay = None
        elif olay is not None and ":" in satir:
            alan, deger = satir.split(":", 1)
            olay[alan.split(";", 1)[0].upper()] = (alan, deger)


def markdown_teslimleri(metin):
    for no, satir in enumerate(metin.splitlines(), 1):
        if not satir.lstrip().startswith(("- ", "* ", "+ ")):
            continue
        alanlar = satir.lstrip()[2:].split("|", 2)
        try:
            if len(alanlar) < 2 or not alanlar[1].strip():
                raise ValueError()
            tarih = tarih_oku(alanlar[0].strip())
        except ValueError:
            yield no, None, satir, ""
            continue
        aciklama = alanlar[2].strip() if len(alanlar) == 3 else ""
        yield no, tarih, alanlar[1].strip(), aciklama


def teslimler(dosyalar, gun=14):
    bugun = datetime.now(ISTANBUL).date()
    sonuc = {"bugun": bugun.isoformat(), "yaklasan": [], "gecmis": [],
             "anlasilamadi": [], "uyarilar": []}
    for yol, _ in dosyalar.listele():
        if yol.lower().endswith(".ics"):
            ayris = takvim_olaylari
        elif "/" in yol and yol.rsplit("/", 1)[1].lower() == "teslimler.md":
            ayris = markdown_teslimleri
        else:
            continue
        try:
            metin, bozuk = dosyalar.oku(yol)
        except ValueError:
            sonuc["uyarilar"].append(f"{yol} okunamadı.")
            continue
        if bozuk:
            sonuc["uyarilar"].append(f"{yol} UTF-8 hata toleransıyla okundu.")
        for no, tarih, baslik, aciklama in ayris(metin):
            kaynak = {"yol": yol, "satir": no}
            if tarih is None:
                sonuc["anlasilamadi"].append({**kaynak, "metin": baslik})
                continue
            kalan = (tarih - bugun).days
            if kalan <= gun:
                grup = "gecmis" if kalan < 0 else "yaklasan"
                sonuc[grup].append({**kaynak, "tarih": tarih.isoformat(), "baslik": baslik,
                                   "aciklama": aciklama, "kalan_gun": kalan})
    for grup in ("yaklasan", "gecmis"):
        sonuc[grup].sort(key=lambda oge: (oge["tarih"], oge["yol"], oge["satir"]))
    return sonuc


def agirlik(teslim):
    metin = tr_kucuk(teslim["baslik"] + " " + teslim["aciklama"])
    if re.search(r"\b(proje|final|bitirme)\b", metin):
        return 3
    if re.search(r"\b(ödev|sınav|vize|rapor)\b", metin):
        return 2
    return 1


def plan(teslim_verisi, saat_butcesi):
    bugun = date.fromisoformat(teslim_verisi["bugun"])
    kalan = int(saat_butcesi * 60)
    bloklar = []
    teslimler = sorted(teslim_verisi["yaklasan"],
                      key=lambda oge: (oge["kalan_gun"], -agirlik(oge)))
    for teslim in teslimler:
        son_gun = min(6, max(0, teslim["kalan_gun"] - 1))
        is_kalan = agirlik(teslim) * 60
        for gun in range(son_gun + 1):
            dakika = min(60, kalan, is_kalan)
            if not dakika:
                break
            bloklar.append({"tarih": (bugun + timedelta(days=gun)).isoformat(),
                            "baslik": teslim["baslik"], "yol": teslim["yol"],
                            "dakika": dakika})
            kalan -= dakika
            is_kalan -= dakika
    bloklar.sort(key=lambda blok: blok["tarih"])
    return {"bloklar": bloklar, "butce_saat": saat_butcesi,
            "toplam_dakika": sum(blok["dakika"] for blok in bloklar),
            "uyarilar": teslim_verisi["uyarilar"]}
