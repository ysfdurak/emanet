"""Ö-025: Usta öneri kartında konunun son önerilerdeki isabeti ve belirgin değişimin nedeni."""
from datetime import date

import pytest

from emanet import db, usta, veri_uret


@pytest.fixture()
def con():
    c = db.baglan(":memory:")
    veri_uret.uret(c, date(2026, 12, 14))
    return c


def _kat(con, ad):
    return con.execute("SELECT id FROM kategori WHERE ad=?", (ad,)).fetchone()[0]


def _ekle(con, oneri, gercek, gun, adet):
    for i in range(adet):
        con.execute("INSERT INTO cagri(metin,acan_birim,aciliyet,kategori_id,onerilen_kategori_id,durum,acilis,kaynak) "
                    "VALUES('t','Depolama',2,?,?,'kapali',?,'usta')", (gercek, oneri, f"2027-01-{gun:02d}T0{i % 10}:00"))


def test_demo_verisinde_isabet_gercekci_ve_degisim_yok(con):
    e = usta.konu_isabet_egilimi(con, _kat(con, "Barkod okunmuyor"))
    assert e["son"]["n"] == 30 and 0.6 < e["son"]["oran"] < 1.0   # her öneri doğru olsaydı güven ayarı anlamsızdı
    assert e["yon"] is None and e["neden"] is None                 # rastlantı oynaması "düştü" sayılmaz


def test_dusus_en_cok_karisan_konuyla_aciklanir(con):
    a, b = _kat(con, "Barkod okunmuyor"), _kat(con, "WMS adres ve yerleştirme hatası")
    _ekle(con, a, a, 1, 30)            # önceki 30: hepsi doğru
    _ekle(con, a, a, 10, 15)           # son 30: yarısı yanlış, yanlışlar hep aynı konu
    _ekle(con, a, b, 11, 15)
    e = usta.konu_isabet_egilimi(con, a)
    assert e["son"]["oran"] == 0.5 and e["onceki"]["oran"] == 1.0 and e["yon"] == "dustu"
    assert "WMS adres ve yerleştirme hatası" in e["neden"] and "15" in e["neden"]


def test_dusus_gecisle_aciklanir(con):
    a = _kat(con, "Barkod okunmuyor")
    b = _kat(con, "WMS adres ve yerleştirme hatası")
    _ekle(con, a, a, 1, 30)
    _ekle(con, a, a, 10, 15)
    _ekle(con, a, b, 11, 15)
    con.execute("INSERT INTO gecis(eski_kategori_id,yeni_kategori_id,tarih,olusturma) VALUES(?,?,'2027-01-10','2027-01-01')", (a, b))
    assert "geçişinden sonra" in usta.konu_isabet_egilimi(con, a)["neden"]


def test_duzelme_ve_az_veri(con):
    a, b = _kat(con, "Barkod okunmuyor"), _kat(con, "WMS adres ve yerleştirme hatası")
    _ekle(con, a, b, 1, 15)
    _ekle(con, a, a, 2, 15)
    _ekle(con, a, a, 10, 30)
    e = usta.konu_isabet_egilimi(con, a)
    assert e["yon"] == "duzeldi" and "eğitime girdi" in e["neden"]
    yeni = con.execute("SELECT id FROM kategori ORDER BY id DESC LIMIT 1").fetchone()[0]
    con.execute("DELETE FROM cagri WHERE onerilen_kategori_id=?", (yeni,))
    _ekle(con, yeni, yeni, 1, 4)
    assert usta.konu_isabet_egilimi(con, yeni)["son"]["oran"] is None   # 4 öneriyle oran gösterilmez


def test_oneri_kartinda_isabet_var(con):
    o = usta.kategori_oner(con, "el terminali ağa bağlanmıyor")
    assert o["isabet"]["son"]["n"] > 0
