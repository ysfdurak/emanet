"""Demo verisi hangi saatte üretilirse üretilsin hiçbir çağrı gelecekte açılmış ya da kapanmış olmamalı.

Gece sıfırlaması 00:00'dan hemen sonra çalışır; açık çağrılar 00:00-08:00 arasına yayıldığı için Ölçüler
ekranında ve MCP'de "en eski -3 sa" görünüyordu (Aralık 2026 portföy denetimi)."""
from datetime import datetime

import pytest

from emanet import db, olcum, usta, veri_uret


def _kur(monkeypatch, an):
    class Saat(datetime):
        @classmethod
        def now(cls, tz=None):
            return an

    class Gun(veri_uret.date):
        @classmethod
        def today(cls):
            return an.date()
    monkeypatch.setattr(veri_uret, "datetime", Saat)
    monkeypatch.setattr(veri_uret, "date", Gun)
    con = db.baglan(":memory:")
    veri_uret.uret(con)
    return con


@pytest.mark.parametrize("an", [
    datetime(2026, 12, 22, 0, 1),     # gece sıfırlaması (salı)
    datetime(2026, 12, 21, 0, 1),     # pazartesi: dünkü çağrılar pazardan bugüne kayar
    datetime(2026, 12, 22, 3, 30),
    datetime(2026, 12, 20, 0, 1),     # pazar
    datetime(2027, 1, 1, 0, 1),       # yılbaşı
    datetime(2026, 12, 22, 14, 0),
], ids=lambda a: a.strftime("%a-%H%M"))
def test_hicbir_kayit_gelecekte_degil(monkeypatch, an):
    con = _kur(monkeypatch, an)
    sinir = an.isoformat(timespec="minutes")
    for tablo, alan in (("cagri", "acilis"), ("cagri", "kapanis"), ("cagri_olay", "zaman"), ("mesaj", "zaman")):
        ek = " AND kaynak='usta'" if tablo == "cagri" else ""
        n = con.execute(f"SELECT COUNT(*) FROM {tablo} WHERE substr({alan},1,16)>?{ek}", (sinir,)).fetchone()[0]
        assert n == 0, f"{tablo}.{alan}: {n} kayıt gelecekte"
    o = olcum.cagri_olculeri(con, 30, an)
    assert o["ozet"]["en_eski_acik_saat"] > 0
    assert all(k["en_eski_saat"] is None or k["en_eski_saat"] >= 0 for k in o["kisiler"])
    assert con.execute("SELECT COUNT(*) FROM cagri WHERE durum='acik' AND kaynak='usta'").fetchone()[0] == 12


@pytest.mark.parametrize("metin", [
    "terminal barkod okumuyor", "el terminali barkodu okumuyor toplama durdu", "barkod okumuyo terminal"])
def test_terminalle_barkod_okunmamasi_barkod_konusudur(metin):
    con = db.baglan(":memory:")
    veri_uret.uret(con)
    assert usta.kategori_oner(con, metin)["oneriler"][0]["kod"] == "BARKOD"


@pytest.mark.parametrize("metin", [
    "el terminali ağa bağlanmıyor", "terminal açılmıyor", "terminalin şarjı bitti açılmıyor",
    "Terminalin tetik tuşu basmıyor, okutamıyoruz."])
def test_terminal_arizasi_terminal_konusunda_kalir(metin):
    con = db.baglan(":memory:")
    veri_uret.uret(con)
    assert usta.kategori_oner(con, metin)["oneriler"][0]["kod"] == "EL_TERMINALI"
