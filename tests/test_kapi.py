"""API kapısı ve bağlantı sınırı (gece yük testi, 19-22 Aralık 2026).

Bulunan hata: kurum kurulumu komşu yükünde üç gece üst üste %5,8-11,1, demo kurulumu 22 Aralık'ta %9,2 hata verdi;
hataların çoğu 503'tü ve stil.css gibi düz dosyalarda da çıkıyordu. İki neden: (1) uvicorn'un 200'lük sınırı boşta
bekleyen keep-alive bağlantılarını da sayıyordu; (2) kilit ya da şifre sırası bekleyen API istekleri iş parçacığı
havuzunu doldurunca statik dosyalar da sıraya giriyordu. Aşağıdaki iki sunucu testi eski kodda kırmızı görüldü.
"""
import asyncio
import socket
import threading
import time
import urllib.error
import urllib.request

import uvicorn

from emanet import api, kapi
from emanet.__main__ import baglanti_siniri


def _bos_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def _iste(url: str, zaman_asimi: float):
    """(durum kodu, süre) ya da (None, None)."""
    bas = time.monotonic()
    try:
        with urllib.request.urlopen(url, timeout=zaman_asimi) as y:
            y.read()
            return y.status, time.monotonic() - bas
    except urllib.error.HTTPError as h:
        return h.code, time.monotonic() - bas
    except OSError:
        return None, None


class _Sunucu:
    def __init__(self):
        self.port = _bos_port()
        self.url = f"http://127.0.0.1:{self.port}"
        self.sunucu = uvicorn.Server(uvicorn.Config(api.app, host="127.0.0.1", port=self.port, log_level="warning",
                                                    lifespan="off", limit_concurrency=baglanti_siniri()))
        self.t = threading.Thread(target=self.sunucu.run, daemon=True)

    def __enter__(self):
        self.t.start()
        for _ in range(200):
            if self.sunucu.started:
                break
            time.sleep(0.05)
        assert _iste(self.url + "/api/tanimlar", 60)[0] == 200   # ısınma: veri üretilir, model yüklenir
        return self

    def __exit__(self, *_):
        self.sunucu.should_exit = True
        self.t.join(10)


def test_bosta_bekleyen_baglantilar_503_doldurmaz():
    """300 boşta bağlantı açıkken statik dosya ve API yine 200 döner (eski sınır 200 bağlantıydı: hepsi 503)."""
    with _Sunucu() as s:
        bostakiler = []
        try:
            for _ in range(300):
                b = socket.create_connection(("127.0.0.1", s.port))
                bostakiler.append(b)
            time.sleep(0.3)
            assert _iste(s.url + "/stil.css", 5)[0] == 200
            assert _iste(s.url + "/api/tanimlar", 5)[0] == 200
        finally:
            for b in bostakiler:
                b.close()


def test_kilit_beklerken_havuz_dolmaz_statik_dosya_bekletilmez():
    """Kilit tutulurken iş parçacığı sayısından fazla API isteği gelir. Eski kodda hepsi havuzda kilidi bekliyor,
    havuzu dolduruyor, statik dosya da sıraya giriyordu. Şimdi fazlası olay döngüsünde bekler; kilit bırakılınca hepsi
    200 alır."""
    with _Sunucu() as s:
        sonuclar = []
        with api.KILIT:   # ağır bir uç kilidi tutuyor
            isler = [threading.Thread(target=lambda: sonuclar.append(_iste(s.url + "/api/tanimlar", 30)[0]), daemon=True)
                     for _ in range(kapi.HAVUZ + 10)]
            for i in isler:
                i.start()
            time.sleep(1.0)   # istekler ara katmana ulaşsın
            durum, sure = _iste(s.url + "/stil.css", 3)
        for i in isler:
            i.join(30)
        assert durum == 200 and sure < 1, f"statik dosya kilit bırakılmadan gelmedi ({durum}, {sure})"
        assert sonuclar.count(200) == len(isler), sonuclar


def test_sirada_suresi_dolan_istek_reddedilir_bosalan_yer_doldurulur():
    async def dene():
        k = kapi.Kapi(1, 0.2)
        assert await k.gir()
        bas = time.monotonic()
        assert not await k.gir()            # yer yok, 0,2 sn sonra vazgeçer
        assert 0.15 < time.monotonic() - bas < 1
        k.cik()
        assert await k.gir()                # boşalan yer yeniden kullanılır
        assert k.bekleyen == 0
    asyncio.run(dene())


def test_kapi_secimi():
    assert kapi.kapi_sec("GET", "/stil.css") is None
    assert kapi.kapi_sec("GET", "/healthz") is None
    assert kapi.kapi_sec("POST", "/mcp") is None            # akış bağlantısı yer tutmasın
    assert kapi.kapi_sec("GET", "/api/tanimlar") is kapi.genel
    assert kapi.kapi_sec("POST", "/api/oturum") is kapi.giris
    assert kapi.kapi_sec("GET", "/api/oturum") is kapi.genel
    assert kapi.GENEL_SINIR + kapi.GIRIS_SINIRI <= kapi.HAVUZ - kapi.STATIGE_KALAN


def test_baglanti_siniri_bostaki_baglantiyla_dolmayacak_kadar_yuksek():
    assert baglanti_siniri({}) > 200                                  # boşta bekleyen bağlantıyla dolmaz
    assert baglanti_siniri({"EMANET_ESZAMANLI": "200"}) > 200          # eski ayar yükseltilir
    assert baglanti_siniri({"EMANET_BAGLANTI": "abc"}) > 200
