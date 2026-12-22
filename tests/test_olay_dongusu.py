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
    assert 1 <= en_cok <= yetki.SIFRE_ESZAMANLI, en_cok


def test_giris_sirasi_is_parcacigi_havuzunu_tutmaz(monkeypatch):
    """Vardiya başı: yüzlerce giriş aynı anda gelir (22 Aralık 2026). #70'teki semafor sırayı iş parçacığının İÇİNDE
    bekletiyordu; 60 giriş havuzun 40 iş parçacığının hepsini tuttu, statik dosya ve öteki uçlar iş parçacığı bulamadı.
    Giriş sırasını olay döngüsünde beklemeli. Eski kodda kırmızı görüldü."""
    import hashlib
    import json
    from emanet import yetki
    gercek = hashlib.scrypt

    def yavas(*a, **k):
        time.sleep(0.25)   # gerçek scrypt'in işlemci süresinin yerine (CI'de ölçüm kararlı olsun)
        return gercek(*a, **k)
    ozet = yetki.sifre_ozeti("vardiya-sifresi-123")
    with api.KILIT:
        api.ana_con.execute("DELETE FROM kullanici WHERE kullanici_adi='vardiya'")
        api.ana_con.execute("INSERT INTO kullanici(kullanici_adi, ad, rol, sifre, demo) VALUES('vardiya','V','talep',?,0)",
                            (ozet,))
        api.ana_con.commit()
    monkeypatch.setattr(hashlib, "scrypt", yavas)
    port = _bos_port()
    sunucu = uvicorn.Server(uvicorn.Config(api.app, host="127.0.0.1", port=port, log_level="warning", lifespan="off"))
    t = threading.Thread(target=sunucu.run, daemon=True)
    t.start()
    url = f"http://127.0.0.1:{port}"
    for _ in range(100):
        if sunucu.started:
            break
        time.sleep(0.05)
    assert _sure(url + "/api/tanimlar", 30) is not None

    def gir():
        istek = urllib.request.Request(url + "/api/oturum", method="POST", headers={"content-type": "application/json"},
                                       data=json.dumps({"islem": "giris", "kullanici_adi": "vardiya",
                                                        "sifre": "vardiya-sifresi-123"}).encode())
        try:
            urllib.request.urlopen(istek, timeout=60).read()
        except OSError:
            pass
    girisler = []
    try:
        girisler = [threading.Thread(target=gir, daemon=True) for _ in range(48)]   # havuz 40
        for g in girisler:
            g.start()
        time.sleep(1.0)   # girişler havuza / sıraya ulaşsın
        statik = _sure(url + "/stil.css", 3)
        uc = _sure(url + "/api/tanimlar", 3)
        assert statik is not None and statik < 1, f"girişler sürerken statik dosya bekletildi ({statik})"
        assert uc is not None and uc < 1, f"girişler sürerken öteki uç iş parçacığı bulamadı ({uc})"
    finally:
        for g in girisler:   # sıradaki girişler bitsin: sunucu kapanırken yarım kalan istek sayacı bozmasın
            g.join(60)
        sunucu.should_exit = True
        t.join(10)
        assert api._sifre_bekleyen == 0
        with api.KILIT:
            api.ana_con.execute("DELETE FROM kullanici WHERE kullanici_adi='vardiya'")
            api.ana_con.commit()


def test_giris_sirasi_dolunca_hemen_503(monkeypatch):
    """Sıra sınırı doluyken giriş bağlantı tutmadan 503 + Retry-After alır; sıra boşalınca girer, sayaç sızmaz."""
    import json
    from fastapi.testclient import TestClient
    from emanet import yetki
    ozet = yetki.sifre_ozeti("vardiya-sifresi-123")
    with api.KILIT:
        api.ana_con.execute("DELETE FROM kullanici WHERE kullanici_adi='vardiya2'")
        api.ana_con.execute("INSERT INTO kullanici(kullanici_adi, ad, rol, sifre, demo) VALUES('vardiya2','V','talep',?,0)",
                            (ozet,))
        api.ana_con.commit()
    c = TestClient(api.app, base_url="https://testserver")
    govde = {"islem": "giris", "kullanici_adi": "vardiya2", "sifre": "vardiya-sifresi-123"}
    try:
        monkeypatch.setattr(api, "SIFRE_SIRA_SINIRI", 2)
        monkeypatch.setattr(api, "_sifre_bekleyen", 2)   # sırada iki giriş varmış gibi
        y = c.post("/api/oturum", json=govde)
        assert y.status_code == 503 and y.headers.get("retry-after") == "3", y.status_code
        assert api._sifre_bekleyen == 2
        monkeypatch.setattr(api, "_sifre_bekleyen", 0)
        assert c.post("/api/oturum", json=govde).status_code == 200
        assert c.post("/api/oturum", json={**govde, "sifre": "yanlis-sifre-12345"}).status_code == 401
        assert api._sifre_bekleyen == 0
    finally:
        with api.KILIT:
            api.ana_con.execute("DELETE FROM kullanici WHERE kullanici_adi='vardiya2'")
            api.ana_con.commit()
