"""Oturum yazması okuma önbelleğini boşaltmaz (ortak gece yük testi, 23-24 Aralık 2026).

Bulunan hata: kurum kaydı (EMANET_ZIYARETCI=0, herkes tek veritabanına yazar) komşu kipinde iki gece üst üste p95 4 sn
verdi, tek kipte 38 ms. Bütün uçlar (oturum, tanımlar, çağrı listesi) aynı ~5 sn'de: iş uçta değil tek kilidin
önündeki sıradaydı. Kurum kaydı aynı istek sayısında demodan iki kat işlemci harcıyordu (%36'ya %18). Önbellek anahtarı
dosyanın değişme zamanını ve bağlantının yazma sayacını içerdiği için her giriş (oturum satırı) bütün önbelleği
boşaltıyordu: vardiya başında 1000 kişinin girişi saniyede birkaç kez yazdı, özet 4 → 40 ms, risk seyri 3 → 33 ms
işlemciyle her seferinde baştan hesaplandı. Ortak makinenin işlemci baskısı bunu sıraya çevirdi.
Hiçbir ekran oturum tablosunu okumaz: oturum yazması önbelleği bozmamalı; gerçek veri yazması yine bozmalı.
Bu test eski kodda kırmızı görüldü.
"""
import time

import pytest
from fastapi.testclient import TestClient

from emanet import api


def _say():
    sayac = {"n": 0}

    def hesapla():
        sayac["n"] += 1
        return sayac["n"]
    return sayac, hesapla


def _oku(hesapla):
    with api.KILIT:
        return api._onbellekli("test_oturum", hesapla)


def _giris(c):
    """Giriş: oturum satırı yazılır (demo ve şifreli giriş aynı jeton_uret yolundan geçer)."""
    r = c.post("/api/oturum", json={"islem": "demo", "rol": "uzman"})
    assert r.status_code == 200, r.text


@pytest.mark.skipif(api.giris_kipi() != "demo", reason="demo girişiyle sınanır (aynı oturum yazma yolu)")
def test_giris_onbellegi_bozmaz_veri_yazmasi_bozar():
    c = TestClient(api.app)
    assert c.get("/api/tanimlar").status_code == 200   # ısınma: veri üretilir
    api._sonuclar.clear()
    sayac, hesapla = _say()
    _oku(hesapla)
    for _ in range(3):
        _giris(c)
        time.sleep(0.01)   # dosya zamanı ilerlesin
        _oku(hesapla)
    assert sayac["n"] == 1, "oturum yazması önbelleği boşalttı"

    with api.KILIT:   # gerçek veri yazması
        api.ana_con.execute("INSERT OR REPLACE INTO meta(anahtar, deger) VALUES('test_onbellek', ?)", (str(time.time_ns()),))
        api.ana_con.commit()
    _oku(hesapla)
    assert sayac["n"] == 2, "veri yazması önbelleği boşaltmadı"

    # Önce veri, hemen ardından giriş: veri yazması yine görülür (giriş izi onu örtmez)
    with api.KILIT:
        api.ana_con.execute("INSERT OR REPLACE INTO meta(anahtar, deger) VALUES('test_onbellek', ?)", (str(time.time_ns()),))
        api.ana_con.commit()
    _giris(c)
    _oku(hesapla)
    assert sayac["n"] == 3, "giriş, önceki veri yazmasını örttü"
    _giris(c)
    _oku(hesapla)
    assert sayac["n"] == 3
