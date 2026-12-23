"""API kapısı: aynı anda işlenen /api isteğini sınırlar; fazlası olay döngüsünde sırada bekler (23 Aralık 2026).

Bulunan hata (ortak gece yük testi, 19-22 Aralık 2026): kurum kurulumu komşu yükünde üç gece üst üste %5,8-11,1 hata verdi,
22 Aralık'ta demo kurulumu da %9,2. Hataların neredeyse hepsi 503'tü ve stil.css gibi düz dosyalarda da çıkıyordu.
İki neden birlikte çalışıyordu:

1. uvicorn'un `limit_concurrency` sınırı (200) iş sayısını değil AÇIK BAĞLANTI sayısını sayar; boşta bekleyen
   keep-alive bağlantısı da sayılır. Yanıtlar biraz yavaşlayınca açık bağlantı 200'ü geçiyor, sunucu o andan sonra
   gelen her isteği (statik dosya, giriş) 503 ile geri çeviriyordu. Girişi 503 alan kullanıcının sonraki istekleri de
   401 oluyordu: küçük bir yavaşlama uçurum gibi hataya dönüyordu.
2. Kilit (KILIT) ya da şifre özeti sırası bekleyen API istekleri iş parçacığı havuzunu (anyio, 40 iş parçacığı)
   dolduruyordu. Statik dosyalar da dosyayı bu havuzda okuduğu için sıra bekliyor, 3-6 sn sürüyordu.

Düzeltme: /api istekleri bu kapıdan geçer. Aynı anda en çok GENEL_SINIR istek işlenir (giriş için ayrı, küçük bir
GIRIS_SINIRI); fazlası iş parçacığı tutmadan olay döngüsünde bekler. Havuzda her zaman statik dosyalara ve sağlık
denetimine yer kalır. Sırada BEKLEME_SN'den (girişte GIRIS_BEKLEME_SN) uzun bekleyen istek 503 alır (Retry-After ile); bağlantı sayısı artık
hataya yol açmaz (uvicorn sınırı yalnız dosya tanıtıcısı/bellek emniyeti olarak yükseltildi, __main__.py).
Bellek tavanı korunur: yanıtı aynı anda yalnız sınır kadar istek üretir (eski sınırın asıl amacı buydu).

Test: tests/test_kapi.py (sınırı aşan istek sırada bekler, statik dosya beklemez, süre dolunca 503).
"""
from __future__ import annotations

import asyncio
import os

import anyio.to_thread

HAVUZ = 48         # iş parçacığı havuzu (anyio varsayılanı 40); ilk API isteğinde kurulur (havuz_kur)
STATIGE_KALAN = 10  # API'nin hiçbir zaman kullanamadığı iş parçacığı: statik dosya ve sağlık denetimi


def _sayi(ad: str, varsayilan: int, en_az: int = 1) -> int:
    try:
        return max(en_az, int(os.environ.get(ad, str(varsayilan))))
    except ValueError:
        return varsayilan


# Genel ve giriş sınırının toplamı havuzdan STATIGE_KALAN kadar küçük tutulur. Genel 32: yerel denemede 24 ile 32
# arasında 32 daha düşük gecikme verdi (iş zaten tek çekirdekte; küçük sınır yalnız sırayı uzatıyor).
GIRIS_SINIRI = min(_sayi("EMANET_GIRIS_ESZAMANLI", 6), 8)
GENEL_SINIR = min(_sayi("EMANET_API_ESZAMANLI", 32), HAVUZ - STATIGE_KALAN - GIRIS_SINIRI)
BEKLEME_SN = float(_sayi("EMANET_API_BEKLEME_SN", 20))
# Giriş daha uzun bekleyebilir: vardiya başında sırada beklemek hata almaktan iyidir (tarayıcının fetch'inde süre sınırı yok).
GIRIS_BEKLEME_SN = float(_sayi("EMANET_GIRIS_BEKLEME_SN", 45))


class Kapi:
    """asyncio semaforu ve süre sınırı. Döngüye bağlı nesne ilk kullanımda oluşturulur (testte farklı döngüler)."""

    def __init__(self, sinir: int, bekleme: float):
        self.sinir = sinir
        self.bekleme = bekleme
        self._sem: asyncio.Semaphore | None = None
        self._dongu = None
        self.bekleyen = 0

    def _semafor(self) -> asyncio.Semaphore:
        dongu = asyncio.get_running_loop()
        if self._sem is None or self._dongu is not dongu:
            self._sem, self._dongu = asyncio.Semaphore(self.sinir), dongu
        return self._sem

    async def gir(self, bekleme: float | None = None) -> bool:
        sem = self._semafor()
        self.bekleyen += 1
        try:
            await asyncio.wait_for(sem.acquire(), timeout=self.bekleme if bekleme is None else bekleme)
            return True
        except asyncio.TimeoutError:
            return False
        finally:
            self.bekleyen -= 1

    def cik(self) -> None:
        if self._sem is not None:
            self._sem.release()


genel = Kapi(GENEL_SINIR, BEKLEME_SN)
giris = Kapi(GIRIS_SINIRI, GIRIS_BEKLEME_SN)


def kapi_sec(yontem: str, yol: str) -> Kapi | None:
    """Bu istek hangi kapıdan geçer? Statik dosya, sağlık ve MCP (uzun süren akış bağlantısı tutabilir) geçmez."""
    if not yol.startswith("/api/"):
        return None
    if yol == "/api/oturum" and yontem == "POST":
        return giris   # şifre özeti (scrypt) ağırdır; vardiya başındaki giriş dalgası ötekileri sıraya sokmasın
    return genel


def havuz_kur() -> None:
    """İş parçacığı havuzunu HAVUZ'a sabitler (anyio sürümü varsayılanı değiştirse de kapı hesabı tutsun)."""
    anyio.to_thread.current_default_thread_limiter().total_tokens = HAVUZ
