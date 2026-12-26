"""Kurumda ağır özet ekranları en çok dakikada bir yeniden hesaplanır (karar C1, 25 Aralık 2026).

Bulunan sorun: kurum kaydında (EMANET_ZIYARETCI=0) herkes tek veritabanına yazar. Vardiya başında saniyede birkaç
çağrı açılınca her yazma okuma önbelleğini bozuyor, özet (~40 ms işlemci) ve risk haritası her istekte baştan
hesaplanıyordu; ortak gece yük testinin komşu kipinde tek kilitte sıra p95'i saniyelere çıkardı. Bu ekranlar eğilim
gösterir: veri değişse de ESKIME_SN saniyeden genç sonuç döner ve `veri_yasi_sn` ile ne kadar eski olduğu söylenir.
Eskime yalnız ESKIYEBILIR listesindeki ekranlar içindir; diğer uçlar yazınca hemen yeni sonuç verir.
"""
import time

import pytest

from emanet import api


@pytest.fixture
def eskime(monkeypatch):
    saat = {"t": 1000.0}
    monkeypatch.setattr(api, "ESKIME_SN", 60)
    monkeypatch.setattr(api.time, "monotonic", lambda: saat["t"])
    api._eski.clear()
    api._sonuclar.clear()
    yield saat
    api._eski.clear()
    api._sonuclar.clear()


def _yaz():
    with api.KILIT:
        api.ana_con.execute("INSERT OR REPLACE INTO meta(anahtar, deger) VALUES('test_eskime', ?)", (str(time.time_ns()),))
        api.ana_con.commit()


def _oku(ad, sayac):
    def hesapla():
        sayac["n"] += 1
        return {"n": sayac["n"]}
    with api.KILIT:
        return api._onbellekli(ad, hesapla)


def test_ozet_veri_yazmasinda_dakika_dolana_dek_eski_sonucu_yasiyla_dondurur(eskime):
    sayac = {"n": 0}
    assert _oku("ozet", sayac) == {"n": 1, "veri_yasi_sn": 0}
    _yaz()
    eskime["t"] += 25
    assert _oku("ozet", sayac) == {"n": 1, "veri_yasi_sn": 25}, "veri yazması özeti dakika dolmadan yeniden hesaplattı"
    eskime["t"] += 36   # 61 sn
    assert _oku("ozet", sayac) == {"n": 2, "veri_yasi_sn": 0}, "dakika dolunca yeniden hesaplanmadı"


def test_eskiyemeyen_uc_veri_yazmasini_hemen_gorur(eskime):
    sayac = {"n": 0}
    assert _oku("tanimlar", sayac) == {"n": 1}
    _yaz()
    eskime["t"] += 1
    assert _oku("tanimlar", sayac) == {"n": 2}, "listede olmayan uç eski sonuç döndürdü"


def test_demoda_eskime_kapali(monkeypatch):
    monkeypatch.setattr(api, "ESKIME_SN", 0)
    api._sonuclar.clear()
    sayac = {"n": 0}
    assert _oku("ozet", sayac) == {"n": 1}
    _yaz()
    time.sleep(0.01)
    assert _oku("ozet", sayac) == {"n": 2}
    api._sonuclar.clear()


def test_agir_ekranlar_listede_kisinin_kendi_isi_degil():
    assert api.ESKIYEBILIR >= {"ozet", "risk", "risk_seyri"}
    assert not api.ESKIYEBILIR & {"tanimlar", "cagri", "benim"}
