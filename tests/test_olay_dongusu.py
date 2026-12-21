"""Ara katman olay döngüsünde küresel kilidi beklemez (gece yük testi, 20 Aralık 2026).

Bulunan hata: kurum kipinde 1000 kullanıcıda statik dosyalar bile 3-5 sn sürdü, bağlantılar birikti ve eşzamanlı bağlantı
sınırında (200) 503 döndü (%7,21 hata; girişi 503 alan kullanıcının sonraki istekleri de 401). Neden: her /api isteğinin
geçtiği ara katman (async) gece sıfırlaması denetimini ve oturum çözümünü KILIT altında, olay döngüsünün kendi iş
parçacığında yapıyordu. Ağır bir uç (risk, öneri) kilidi tutarken döngü durdu; o sırada hiçbir istek, sağlık denetimi
dahil, yanıt alamadı. Bu test kilidi bir uç gibi tutar ve aynı anda bir API isteği ile statik dosya ister: statik dosya
ve sağlık denetimi kilit bırakılmadan gelmelidir. Eski kodda kırmızı görüldü.
"""
import socket
import threading
import time
import urllib.request

import uvicorn

from emanet import api


def _bos_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def _sure(url: str, zaman_asimi: float) -> float | None:
    bas = time.monotonic()
    try:
        urllib.request.urlopen(url, timeout=zaman_asimi).read()
    except OSError:
        return None
    return time.monotonic() - bas


def test_kilit_tutulurken_statik_dosya_ve_saglik_bekletilmez():
    port = _bos_port()
    sunucu = uvicorn.Server(uvicorn.Config(api.app, host="127.0.0.1", port=port, log_level="warning", lifespan="off"))
    t = threading.Thread(target=sunucu.run, daemon=True)
    t.start()
    url = f"http://127.0.0.1:{port}"
    for _ in range(100):
        if sunucu.started:
            break
        time.sleep(0.05)
    assert _sure(url + "/api/tanimlar", 30) is not None   # ısınma: veri üretilir, model yüklenir
    try:
        with api.KILIT:   # ağır bir uç kilidi tutuyor
            arka = threading.Thread(target=_sure, args=(url + "/api/tanimlar", 10), daemon=True)
            arka.start()
            time.sleep(0.3)   # API isteği ara katmana ulaşsın (eski kodda döngü burada kilitte durur)
            statik = _sure(url + "/stil.css", 2)
            saglik = _sure(url + "/healthz", 2)
        arka.join(10)
        assert statik is not None and statik < 1, f"statik dosya kilit bırakılmadan gelmedi ({statik})"
        assert saglik is not None and saglik < 1, f"sağlık denetimi kilit bırakılmadan gelmedi ({saglik})"
    finally:
        sunucu.should_exit = True
        t.join(10)


def test_sifre_ozeti_esazamanli_sinirli(monkeypatch):
    """scrypt her hesapta 16 MB alır; olay döngüsü serbest kalınca vardiya başı girişler aynı anda hesaplanır.
    Aynı anda en çok SIFRE_ESZAMANLI hesap yapılmalı (bellek tavanı); ön simülasyonda sınırsızken bellek 709 MB'a çıktı."""
    import hashlib
    from emanet import yetki
    etkin = en_cok = 0
    kilit = threading.Lock()
    gercek = hashlib.scrypt

    def say(*a, **k):
        nonlocal etkin, en_cok
        with kilit:
            etkin += 1
            en_cok = max(en_cok, etkin)
        time.sleep(0.02)
        try:
            return gercek(*a, **k)
        finally:
            with kilit:
                etkin -= 1
    monkeypatch.setattr(hashlib, "scrypt", say)
    ozet = yetki.sifre_ozeti("dogru-sifre-12345")
    isler = [threading.Thread(target=yetki.sifre_dogru, args=("dogru-sifre-12345", ozet)) for _ in range(24)]
    for t in isler:
        t.start()
    for t in isler:
        t.join(30)
    assert 1 < en_cok <= yetki.SIFRE_ESZAMANLI, en_cok
