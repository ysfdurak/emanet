"""Vardiya saatleri tek yerde. Kurum EMANET_VARDIYA_SAATLERI ile değiştirir (gündüz,akşam,gece başlangıcı: 07:00,15:00,23:00).

Saatler dört dosyada ayrı ayrı 08-16-24 yazılıydı; 07-15-23 çalışan kurumda 07:00-08:00 arası açılan çağrı geceye
yazılıyor, "bilen vardiyada mı" ve "vardiya beklemesi" bir saat kayıyordu (24 Aralık 2026).
"""
import os
import re
from datetime import datetime

from .i18n import veri

AD = {"gunduz": "Gündüz", "aksam": "Akşam", "gece": "Gece"}
VARSAYILAN = "08:00,16:00,00:00"


def oku(metin: str | None) -> dict[str, tuple[float, float]]:
    """Başlangıçlar → {vardiya: (başlangıç, bitiş)}, saat olarak. Bitiş 24'ü aşarsa vardiya gece yarısını geçer."""
    parca = [p.strip() for p in (metin or "").split(",") if p.strip()] or VARSAYILAN.split(",")
    es = [re.fullmatch(r"([01]?\d|2[0-3]):([0-5]\d)", p) for p in parca]
    if len(parca) != 3 or not all(es):
        raise RuntimeError("EMANET_VARDIYA_SAATLERI üç saat olmalı: gündüz, akşam ve gece başlangıcı, ör. 07:00,15:00,23:00")
    g, a, n = (int(m[1]) + int(m[2]) / 60 for m in es)
    sonuc = {}
    for ad, bas, bit in (("gunduz", g, a), ("aksam", a, n), ("gece", n, g)):
        sonuc[ad] = (bas, bit if bit > bas else bit + 24)
    if abs(sum(b - x for x, b in sonuc.values()) - 24) > 1e-6:
        raise RuntimeError("EMANET_VARDIYA_SAATLERI sırası gündüz, akşam, gece olmalı ve üç saat birbirinden farklı olmalı")
    return sonuc


SAAT = oku(os.environ.get("EMANET_VARDIYA_SAATLERI"))


def icinde(vardiya: str | None, an: datetime) -> bool:
    """An, vardiyanın saatleri içinde mi? Tanınmayan vardiya hiçbir saatte çalışmıyor sayılır."""
    b0, b1 = SAAT.get(vardiya, (0, 0))
    s = an.hour + an.minute / 60 + an.second / 3600
    return b0 <= s < b1 or b0 <= s + 24 < b1


def bul(an: datetime) -> str:
    return next(v for v in SAAT if icinde(v, an))


def etiketler() -> dict[str, str]:
    """Seçim listesi: "Gündüz (08-16)"."""
    def yaz(x: float) -> str:
        s, d = divmod(round(x * 60), 60)
        return f"{s % 24 if s != 24 else 24:02d}" + (f":{d:02d}" if d else "")
    return {v: f"{veri(AD[v])} ({yaz(b0)}-{yaz(b1)})" for v, (b0, b1) in SAAT.items()}
