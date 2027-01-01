"""Türkçe sayı ekleri: "%67'sini", "8'i", "3'ünü", "40'ında".

Ek, sayının okunuşunun son sözcüğüne göre seçilir (67 → "altmış yedi" → "yedi" → 'sini').
"""
from __future__ import annotations

import re

from .i18n import etkin_dil

_BIRLER = ["", "bir", "iki", "üç", "dört", "beş", "altı", "yedi", "sekiz", "dokuz"]
_ONLAR = ["", "on", "yirmi", "otuz", "kırk", "elli", "altmış", "yetmiş", "seksen", "doksan"]
_SERT = set("fstkçşhp")
_KALIN = set("aıou")


def _son_sozcuk(n: int) -> str:
    n = abs(int(n))
    if n == 0:
        return "sıfır"
    if n % 10:
        return _BIRLER[n % 10]
    if n % 100:
        return _ONLAR[(n % 100) // 10]
    if n % 1000:
        return "yüz"
    return "bin" if n % 1_000_000 else "milyon"


def ek(n: int, tur: str) -> str:
    """tur: 'i' (8'i), 'si' (%42'si), 'in' (%45'in), 'ini' (%67'sini), 'ine' (%40'ına), 'inde' (3'ünde), 'inden' (%60'ından), 'de' (5'te), 'e' (6'ya)."""
    s = _son_sozcuk(n)
    unlu = next(c for c in reversed(s) if c in "aeıioöuü")
    dort = {"a": "ı", "ı": "ı", "o": "u", "u": "u", "e": "i", "i": "i", "ö": "ü", "ü": "ü"}[unlu]
    iki = "a" if unlu in _KALIN else "e"
    unluyle = s[-1] in "aeıioöuü"
    if tur == "i":
        return ("y" if unluyle else "") + dort
    if tur == "si":
        return ("s" if unluyle else "") + dort
    if tur == "in":
        return ("n" if unluyle else "") + dort + "n"
    if tur == "ini":
        return ("s" if unluyle else "") + dort + "n" + dort
    if tur == "ine":
        return ("s" if unluyle else "") + dort + "n" + iki
    if tur == "inde":
        return ("s" if unluyle else "") + dort + "nd" + iki
    if tur == "inden":
        return ("s" if unluyle else "") + dort + "nd" + iki + "n"
    if tur == "de":
        return ("t" if s[-1] in _SERT else "d") + iki
    if tur == "e":
        return ("y" if unluyle else "") + iki
    raise ValueError(tur)


# Unicode "varsayılan olarak çizilmeyen" karakterler (Default_Ignorable_Code_Point); Zimmet ve Destek'teki \p{DI} ile aynı küme
_GORUNMEZ = re.compile("[\u00ad\u034f\u061c\u115f\u1160\u17b4\u17b5\u180b-\u180f\u200b-\u200f\u202a-\u202e\u2060-\u206f\u3164"
                       "\ufe00-\ufe0f\ufeff\uffa0\ufff0-\ufff8\U0001bca0-\U0001bca3\U0001d173-\U0001d17a\U000e0000-\U000e0fff]")


def gorunen(metin: str | None) -> str:
    """Metnin görünen hâli. strip() yapıştırılan sıfır genişlikli boşluğu (U+200B) silmez: zorunlu alan dolu sayılıyor, kayıtta
    boş görünüyordu. Yalnız denetimde kullanılır; saklanan metin (ör. emoji birleştiricisi) değişmez."""
    return _GORUNMEZ.sub("", metin or "").strip()


# Bazı yazılarda görünmez karakter adı değiştirir: Farsça ZWNJ, Hint yazılarında birleştirici, Moğolca ve Çince biçim seçici
_ANLAMLI = re.compile("[\u034f\u115f\u1160\u17b4\u17b5\u180b-\u180f\u200c\u200d\u3164\ufe00-\ufe0f\uffa0\U000e0100-\U000e01ef]")


def _birlesen_yazi(h: str) -> bool:
    """Harfi görünmez karakterle biçim değiştirebilen yazı (Arap, Hint, Moğol, Doğu Asya…) ya da emoji. Latin, Kiril, rakam değil."""
    return "\u0590" <= h < "\u1d00" or h >= "\u2e80"


def eslesme_anahtari(metin: str) -> str:
    """Adların eşleştiği hâl: aynı görünen "Can\\u200b Ak" ile "Can Ak" tek kişidir. Anlamlı kullanım (Farsça ZWNJ) korunur,
    iki ayrı adı birleştirmez. Görünmez karakteri olmayan ad olduğu gibi döner."""
    if not _GORUNMEZ.search(metin):
        return metin
    out: list[str] = []
    for i, h in enumerate(metin):
        if _GORUNMEZ.match(h):
            if not (_ANLAMLI.match(h) and out and _birlesen_yazi(out[-1])):
                continue
            if h in "\u200c\u200d" and not _birlesen_yazi(next((x for x in metin[i + 1:] if not _GORUNMEZ.match(x)), " ")):
                continue   # sözcüğün sonundaki birleştirici bir şey birleştirmez
        out.append(h)
    return re.sub(" {2,}", " ", "".join(out)).strip() or metin


def kisalt(metin: str, n: int) -> str:
    """En çok n karakter; sözcük ortasından kesmez, kesildiyse "…" ekler."""
    metin = (metin or "").strip()
    if len(metin) <= n:
        return metin
    bas = metin[:n].rsplit(" ", 1)[0] if " " in metin[:n] else metin[:n]
    return bas.rstrip(" ,;:.") + "…"


def sayi(n: int, tur: str) -> str:
    """'8' + ek → "8'i". İngilizce istekte ek yoktur: "8"."""
    return str(n) if etkin_dil() == "en" else f"{n}'{ek(n, tur)}"


def yuzde(oran: float, tur: str) -> str:
    """0,67 → "%67'sini". İngilizce istekte "67%"."""
    n = round(oran * 100)
    return f"{n}%" if etkin_dil() == "en" else f"%{n}'{ek(n, tur)}"
