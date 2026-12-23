"""Yıllar birikmiş kurum verisi (23 Aralık 2026): 30 bin çağrıda bir çağrıyı kapatan herkesi 23 sn bekletiyordu."""
import threading
import time
from datetime import date, datetime

import pytest

from emanet import db, ogrenme, takip, usta, veri_uret


@pytest.fixture
def con(tmp_path):
    c = db.baglan(tmp_path / "e.db")
    veri_uret.uret(c, date(2026, 12, 21), adet=400, gun=180)
    c.commit()
    yield c
    c.close()


def _bekle(kosul, sn=60):
    son = time.time() + sn
    while time.time() < son and not kosul():
        time.sleep(0.05)
    assert kosul()


def _kapat(con):
    c = usta.cagri_ac(con, "Yazıcı etiketleri boş çıkarıyor, ribon bitmiş", vardiya="gunduz")
    usta.cagri_kapat(con, c["id"], None, 20, "Ribon değişti")


def test_uzun_egitim_istegi_bekletmez(con, monkeypatch):
    """Son eğitim uzun sürdüyse kapanan çağrıdan sonra eski model hemen döner, yenisi arkada eğitilir."""
    eski = ogrenme.model(con)
    ogrenme._ob.sureler["model", ogrenme._dosya(con)] = 23.0
    asil, nerede = ogrenme.Model, []
    monkeypatch.setattr(ogrenme, "Model", lambda *a, **k: (nerede.append(threading.current_thread().name), asil(*a, **k))[1])
    _kapat(con)
    assert ogrenme.model(con) is eski
    _bekle(lambda: ogrenme.model(con) is not eski)
    assert nerede and set(nerede) == {"model-egitimi"}
    assert len(ogrenme.model(con).satirlar) == len(eski.satirlar) + 1


def test_uzun_degerlendirme_dunku_olcumu_verir(con, monkeypatch):
    dun = ogrenme.degerlendir(con)
    ogrenme._ob.sureler["olcum", ogrenme._dosya(con)] = 40.0
    con.execute("DELETE FROM cagri WHERE id IN (SELECT id FROM cagri WHERE kaynak='usta' AND durum='kapali' ORDER BY id LIMIT 5)")
    con.commit()
    t = time.perf_counter()
    assert ogrenme.degerlendir(con) is dun
    assert time.perf_counter() - t < 0.3
    _bekle(lambda: ogrenme.degerlendir(con) is not dun)
    assert ogrenme.degerlendir(con)["egitim"] < dun["egitim"]


def test_kucuk_gecmiste_hemen_ogrenir(con):
    eski = ogrenme.model(con)
    ogrenme._ob.sureler["model", ogrenme._dosya(con)] = 0.5
    _kapat(con)
    assert ogrenme.model(con) is not eski


def test_toplu_tahmin_tek_tekle_ayni(con):
    m = ogrenme.model(con)
    s = m.satirlar[:40]
    konular = m.konu_tablosu([x["metin"] for x in s])
    kisiler = m.kisi_tablosu([(x["metin"], x["kategori_id"], x["vardiya"], x["acan_birim"]) for x in s])
    for i, x in enumerate(s):
        assert dict(zip(m.konu.classes_.tolist(), konular[i])) == pytest.approx(dict(m.konu_olasiliklari(x["metin"])))
        assert kisiler[i] == pytest.approx(m.kisi_olasiliklari(x["metin"], x["kategori_id"], x["vardiya"], x["acan_birim"]))


def test_risk_seyri_yillarda_nokta_sayisini_sinirlar(con):
    assert takip.risk_seyri(con, simdi=datetime(2026, 12, 21, 12))["adim_gun"] == 14
    con.execute("UPDATE cagri SET acilis='2023-01-02T08:00' WHERE id=(SELECT MIN(id) FROM cagri)")
    s = takip.risk_seyri(con, simdi=datetime(2026, 12, 21, 12))
    assert len(s["noktalar"]) <= takip.EN_COK_NOKTA + 1 and s["adim_gun"] > 14
