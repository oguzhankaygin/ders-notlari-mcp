"""Bütün dosya erişiminin geçtiği salt okunur sınır."""

import os
import stat
from pathlib import Path, PureWindowsPath

BOYUT = 512 * 1024
UZANTILAR = set(".md .txt .tex .py .java .c .cpp .js .ts .csv .json .ics".split())


def izinli_ad(ad):
    if os.name == "nt" and (ad.endswith((" ", ".")) or PureWindowsPath(ad).is_reserved()):
        return False
    ad = ad.lower()
    return not (ad.startswith((".", "id_rsa")) or ad.endswith((".key", ".pem")))


def windows_acilan_yol(fd):
    """Windows'ta yol yerine açılmış dosyanın gerçek konumunu doğrular."""
    import ctypes
    import msvcrt
    from ctypes import wintypes

    getir = ctypes.WinDLL("kernel32", use_last_error=True).GetFinalPathNameByHandleW
    getir.argtypes = (wintypes.HANDLE, wintypes.LPWSTR, wintypes.DWORD, wintypes.DWORD)
    getir.restype = wintypes.DWORD
    tanitici = msvcrt.get_osfhandle(fd)
    gerekli = getir(tanitici, None, 0, 0)
    if not gerekli:
        raise ctypes.WinError(ctypes.get_last_error())
    tampon = ctypes.create_unicode_buffer(gerekli)
    uzunluk = getir(tanitici, tampon, gerekli, 0)
    if not 0 < uzunluk < gerekli:
        raise OSError("Dosyanın gerçek yolu doğrulanamadı.")
    yol = tampon.value
    if yol.startswith("\\\\?\\UNC\\"):
        yol = "\\\\" + yol[8:]
    else:
        yol = yol.removeprefix("\\\\?\\")
    return Path(yol)


class Dosyalar:
    def __init__(self, kok):
        self.kok = Path(kok).resolve(strict=True)
        if not self.kok.is_dir():
            raise ValueError("Kök bir klasör olmalı.")

    def yol(self, ad, klasor=False):
        windows = PureWindowsPath(ad)
        parcalar = ad.split("/")
        if (windows.anchor or "\\" in ad or ":" in ad or "\0" in ad
                or any(not p or not izinli_ad(p) for p in parcalar)):
            raise ValueError("Yol köke göre yazılmalı ve izinli adlar içermeli.")

        aday = self.kok.joinpath(*parcalar)
        try:
            hedef = aday.resolve(strict=True)
            goreli = hedef.relative_to(self.kok)
            if not goreli.parts or not all(map(izinli_ad, goreli.parts)):
                raise ValueError()
            if klasor and hedef.is_dir():
                return hedef
            if (not klasor and aday.suffix.lower() in UZANTILAR
                    and hedef.suffix.lower() in UZANTILAR
                    and hedef.is_file() and hedef.stat().st_size <= BOYUT):
                return hedef
        except (OSError, ValueError, RuntimeError):
            pass
        raise ValueError("Yol erişilebilir bir klasör veya izinli bir metin dosyası olmalı (en çok 512 KB).")

    def dersler(self):
        for aday in sorted(self.kok.iterdir()):
            try:
                self.yol(aday.name, klasor=True)
            except ValueError:
                continue
            yield aday.name

    def listele(self, ders=None):
        taban = self.yol(ders, klasor=True) if ders else self.kok
        for dizin, altlar, adlar in os.walk(taban):
            dizin = Path(dizin)
            taban_yolu = dizin.relative_to(taban)
            if ders:
                taban_yolu = Path(ders) / taban_yolu
            izinli_altlar = []
            for ad in sorted(altlar):
                try:
                    hedef = self.yol((taban_yolu / ad).as_posix(), klasor=True)
                except ValueError:
                    continue
                # Sembolik dizin bağlarına ve Windows junction'larına girme.
                if hedef == dizin / ad:
                    izinli_altlar.append(ad)
            altlar[:] = izinli_altlar
            for ad in sorted(adlar):
                if not izinli_ad(ad) or Path(ad).suffix.lower() not in UZANTILAR:
                    continue
                yol = (taban_yolu / ad).as_posix()
                try:
                    yield yol, self.yol(yol).stat()
                except (ValueError, OSError):
                    continue

    def oku(self, ad):
        hedef = self.yol(ad)
        try:
            if os.open in os.supports_dir_fd and hasattr(os, "O_NOFOLLOW"):
                # Doğrulama ile açma arasında bir dizin sembolik bağa dönüşebilir.
                klasor_sec = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
                fd = os.open(self.kok.anchor, klasor_sec)
                try:
                    parcalar = hedef.parts[1:]
                    for parca in parcalar[:-1]:
                        alt = os.open(parca, klasor_sec, dir_fd=fd)
                        os.close(fd)
                        fd = alt
                    dosya = os.open(parcalar[-1], os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK,
                                    dir_fd=fd)
                finally:
                    os.close(fd)
                akis = os.fdopen(dosya, "rb")
            else:
                akis = hedef.open("rb")
            with akis:
                if os.name == "nt" and windows_acilan_yol(akis.fileno()) != hedef:
                    raise ValueError("Dosyanın gerçek yolu değişti.")
                durum = os.fstat(akis.fileno())
                if not stat.S_ISREG(durum.st_mode) or durum.st_size > BOYUT:
                    raise ValueError("Dosya düz metin dosyası olmalı ve 512 KB'ı aşmamalı.")
                veri = akis.read(BOYUT + 1)
        except OSError as hata:
            raise ValueError("Dosya okunamadı.") from hata
        if len(veri) > BOYUT:
            raise ValueError("Dosya 512 KB'ı aşıyor.")
        try:
            return veri.decode("utf-8-sig"), False
        except UnicodeDecodeError:
            return veri.decode("utf-8-sig", errors="replace"), True
