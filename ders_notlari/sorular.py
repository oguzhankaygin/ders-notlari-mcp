"""Markdown ve düz metin notlardan çevrimdışı tekrar kartları çıkarır."""

import random
import re
from pathlib import PurePosixPath

from .teslimler import tr_kucuk

BASLIK = re.compile(r"^ {0,3}#{1,6}(?:[ \t]+|$)(.*)")
CIT = re.compile(r"^ {0,3}(`{3,}|~{3,})(.*)")
SETEXT = re.compile(r"^ {0,3}(?:=+|-+)[ \t]*$")
MADDE = re.compile(r"^(?:[-*+]|[0-9]{1,9}[.)])[ \t]+(.+)")
SORU = re.compile(r"^(?:soru|s):\s*", re.IGNORECASE)
CEVAP = re.compile(r"^(?:cevap|c):\s*", re.IGNORECASE)
AYIRICI = re.compile(r":[ \t]| [—-] ")
BOSLUK = re.compile(r"(?<!\{)\{\{([^{}]+)\}\}(?!\})")
EKLER = ("dır.", "dir.", "dur.", "dür.", "tır.", "tir.", "tur.", "tür.")
TANIM_BITISLERI = (" olarak tanımlanır", " anlamına gelir", " denir")
ETIKETLER = {"not", "notlar", "uyarı", "hatırlatma", "dikkat", "kaynak", "link", "saat"}
UZANTILAR = {".md", ".txt"}
SAAT = re.compile(r"\d{1,2}[:.]\d{2}\b")


def not_satirlari(metin):
    """Atlanan bölümleri sınır olarak tutar ve satır numaralarını korur."""
    cit = None
    yaml = False
    for no, ham in enumerate(metin.removeprefix("\ufeff").splitlines(), 1):
        if no == 1 and ham.rstrip() == "---":
            yaml = True
            yield "atla", ""
            continue
        if yaml:
            yaml = ham.rstrip() not in ("---", "...")
            yield "atla", ""
            continue
        isaret = CIT.match(ham) if ham[:4].lstrip(" ").startswith(("`", "~")) else None
        if cit or isaret:
            if cit:
                if isaret and isaret[1].startswith(cit) and not isaret[2].strip():
                    cit = None
            else:
                cit = isaret[1]
            yield "atla", ""
            continue
        satir = ham.strip()
        baslik = BASLIK.match(ham) if satir.startswith("#") else None
        if baslik:
            ad = baslik[1].strip()
            govde = ad.rstrip("#")
            yield "baslik", govde.rstrip() if govde[-1:].isspace() or not govde else ad
        elif not satir:
            yield "bos", ""
        elif ham.startswith(("    ", "\t")):
            yield "atla", ""
        elif satir.startswith(("=", "-")) and SETEXT.fullmatch(ham):
            yield "cizgi", ""
        elif (madde := MADDE.fullmatch(satir)):
            yield "madde", madde[1]
        else:
            yield "metin", satir


def tanim_ayir(satir):
    if satir.startswith("**"):
        terim, isaret, cevap = satir[2:].partition("**")
        if isaret:
            return terim.strip(), cevap.strip().removeprefix(":").lstrip()
    ayirici = AYIRICI.search(satir, 0, 84)
    if ayirici:
        return satir[:ayirici.start()].strip(), satir[ayirici.end():].strip()
    sonu = tr_kucuk(satir[-24:]).rstrip(".")
    for bitis in TANIM_BITISLERI:
        if sonu.endswith(bitis):
            govde = satir.removesuffix(".")[:-len(bitis)].rstrip()
            terim, ayrac, cevap = govde.partition(",")
            if ayrac and len(terim) <= 80:
                return terim.strip(), cevap.strip()
            # Virgülsüz kalıplarda yalnızca ilk sözcüğü terim say.
            parcalar = govde.split(maxsplit=1)
            if len(parcalar) == 2 and tr_kucuk(parcalar[0]) not in {"bir", "bu", "şu", "o"}:
                return parcalar[0], parcalar[1]
            return "", ""
    if tr_kucuk(satir[-5:]).endswith(EKLER):
        terim, _, cevap = satir.partition(",")
        return terim.strip(), cevap.strip()
    return "", ""


def tanim(satir):
    terim, cevap = tanim_ayir(satir)
    if (not 1 <= len(terim) <= 80 or not terim[0].isalpha()
            or not all(h.isalnum() or h in " -'’()" for h in terim)
            or tr_kucuk(terim) in ETIKETLER
            or len(cevap) < 5 or cevap.startswith(("http://", "https://"))
            or SAAT.match(cevap)
            or sum(h.isalpha() for h in cevap[:10]) < 2):
        return None
    return f"{terim} nedir?", cevap


def baslik_sorulari(satirlar, i, ad):
    if len(ad) < 3:
        return
    j = i + 1
    while j < len(satirlar) and satirlar[j][0] == "bos":
        j += 1
    if j == len(satirlar):
        return
    tur, ilk = satirlar[j]
    if tur == "metin":
        bas = j
        while j < len(satirlar) and satirlar[j][0] == "metin":
            j += 1
        ilk = "\n".join(satir for _, satir in satirlar[bas:j])
    if tur in ("metin", "madde") and len(ilk) >= 20:
        yield f"{ad} konusunu açıkla.", ilk, "aciklama"
    while j < len(satirlar) and satirlar[j][0] != "baslik":
        if satirlar[j][0] != "madde":
            j += 1
            continue
        bas = j
        while j < len(satirlar) and satirlar[j][0] == "madde":
            j += 1
        sayi = j - bas
        if 3 <= sayi <= 8:
            cevap = "\n".join(satir for _, satir in satirlar[bas:j])
            yield f"{ad}: {sayi} öğeyi say.", cevap, "liste"
            return


def satir_sorulari(satir, sonraki):
    sonraki_tur, sonraki_metin = sonraki
    soru_etiketi = SORU.match(satir) if satir.startswith(("s", "S")) else None
    if soru_etiketi or satir.endswith("?"):
        soru = satir[soru_etiketi.end():] if soru_etiketi else satir
        cevap_etiketi = CEVAP.match(sonraki_metin)
        if (soru and sonraki_tur in ("metin", "madde")
                and (cevap_etiketi or (soru.endswith("?") and not SORU.match(sonraki_metin)
                                      and not sonraki_metin.endswith("?")))):
            cevap = sonraki_metin[cevap_etiketi.end():] if cevap_etiketi else sonraki_metin
            if cevap:
                yield soru, cevap, "soru_cevap"
    elif len(satir) >= 7 and not CEVAP.match(satir) and (cift := tanim(satir)):
        yield cift[0], cift[1], "tanim"

    if "{{" not in satir:
        return
    parcalar, cevaplar = [], []
    son = 0
    for eslesme in BOSLUK.finditer(satir):
        cevap = eslesme[1].strip()
        if cevap:
            parcalar.extend((satir[son:eslesme.start()], "[…]"))
            cevaplar.append(cevap)
            son = eslesme.end()
    if cevaplar:
        parcalar.append(satir[son:])
        yield "".join(parcalar), "; ".join(cevaplar), "bosluk"


def soru_uret(metin, kaynak):
    satirlar = list(not_satirlari(metin))
    for i in range(1, len(satirlar)):
        if satirlar[i][0] == "cizgi" and satirlar[i - 1][0] == "metin":
            satirlar[i - 1] = ("baslik", satirlar[i - 1][1])
            satirlar[i] = ("bos", "")
    gorulen = set()
    for i, (tur, satir) in enumerate(satirlar):
        if tur == "baslik":
            adaylar = baslik_sorulari(satirlar, i, satir)
        elif tur in ("metin", "madde"):
            sonraki = satirlar[i + 1] if i + 1 < len(satirlar) else ("atla", "")
            adaylar = satir_sorulari(satir, sonraki)
        else:
            continue
        for soru, cevap, soru_turu in adaylar:
            anahtar = soru_anahtari(soru)
            if anahtar in gorulen:
                continue
            gorulen.add(anahtar)
            yield {"soru": soru, "cevap": cevap if len(cevap) <= 400 else cevap[:399].rstrip() + "…",
                   "tur": soru_turu, "kaynak": kaynak, "satir": i + 1}


def soru_anahtari(soru):
    return " ".join(tr_kucuk(soru).rstrip(" ?.").split())


def kart_satiri(oge):
    # Tekrar Kartları "S:" satırını ve hemen ardından gelen "C:" satırını tek kart olarak okur.
    soru = " ".join(oge["soru"].split())
    cevap = "; ".join(" ".join(s.split()) for s in oge["cevap"].splitlines() if s.strip())
    return f"S: {soru}\nC: {cevap}"


def tekrar_sorulari(dosyalar, ders=None, yol=None, en_fazla=30, karistir=False, tohum=0):
    if ders is not None and ders not in dosyalar.dersler():
        raise ValueError("Ders, kökteki erişilebilir bir ders klasörü olmalı.")
    if yol is not None:
        if ders is not None and yol != ders and not yol.startswith(ders + "/"):
            raise ValueError("Yol, belirtilen dersin içinde olmalı.")
        try:
            dosyalar.yol(yol, klasor=True)
        except ValueError:
            dosyalar.yol(yol)
            if PurePosixPath(yol).suffix.lower() not in UZANTILAR:
                raise ValueError("Tekrar soruları için bir .md veya .txt dosyası seçin.")
            yollar = (yol,)
        else:
            yollar = (ad for ad, _ in dosyalar.listele(yol))
    else:
        yollar = (ad for ad, _ in dosyalar.listele(ders))

    benzersiz = {}
    uyarilar = []
    for ad in yollar:
        if PurePosixPath(ad).suffix.lower() not in UZANTILAR:
            continue
        try:
            metin, bozuk = dosyalar.oku(ad)
        except ValueError:
            if ad == yol:
                raise
            uyarilar.append(f"{ad} okunamadı.")
            continue
        if bozuk:
            uyarilar.append(f"{ad} UTF-8 hata toleransıyla okundu.")
        for oge in soru_uret(metin, ad):
            benzersiz.setdefault(soru_anahtari(oge["soru"]), oge)

    sorular = list(benzersiz.values())
    if karistir:
        random.Random(tohum).shuffle(sorular)
    sonuc = sorular[:en_fazla]
    return {"sorular": sonuc, "markdown": "\n\n".join(map(kart_satiri, sonuc)),
            "kesildi": len(sorular) > len(sonuc), "uyarilar": uyarilar}
