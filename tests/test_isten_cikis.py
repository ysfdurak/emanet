"""İşten çıkan kişinin aynı görünen ikinci hesabı açık kalmaz (1 Ocak 2027). Bir kez görünmez karakterli, bir kez temiz adla işe
giren kişinin iki etkin hesabı oluyordu; çıkışta biri kapanıyor, öteki haber verilmeden etkin kalıyordu."""
import pytest

from emanet import api, degisim
from emanet import otomasyon as A
from emanet.db import baglan
from emanet.dil import eslesme_anahtari

from test_emanet import con  # noqa: F401
from test_cok_goz_ekran import adres, bekle, git, sayfa  # noqa: F401


def test_anahtar_gorunmezi_atar_farsca_zwnj_ve_ayri_adi_korur():
    k = eslesme_anahtari
    assert {k(x) for x in ("Can Ak", "Can\u200b Ak", "Can \ufeff Ak", "\u200fCan Ak\u00ad")} == {"Can Ak"}
    assert k("علی\u200cرضا") != k("علیرضا") and k("Işıl Ak") != k("Isıl Ak")


@pytest.fixture()
def kopya(con):  # noqa: F811
    """Ortak veritabanı testler arasında paylaşılır; hesap açıp kapatan test kendi kopyasında koşar."""
    c = baglan(":memory:")
    con.backup(c)
    yield c
    c.close()


def _gir(con, ad):
    A.ise_giris(con, ad, "Depolama", "Vardiya sorumlusu")


def _ikizler(con):
    """Eski sürümün bıraktığı durum: aynı kişiye aynı görünen iki etkin hesap."""
    _gir(con, "Zeki Deneme")
    con.execute("INSERT INTO hesap(ad,birim,gorev,sicil,roller,yazilimlar) VALUES('Zeki\u200b Deneme','Sevkiyat','Vardiya sorumlusu','99001','[]','[]')")
    return con.execute("SELECT sicil FROM hesap WHERE ad='Zeki Deneme'").fetchone()[0], "99001"


def _durum(con):
    return {r["sicil"]: r["durum"] for r in con.execute("SELECT sicil, durum FROM hesap WHERE birim IN ('Depolama','Sevkiyat') AND ad LIKE 'Zeki%Deneme'")}


def test_gorunmez_karakterli_adla_acilan_hesap_cikista_kapanir(kopya):
    con = kopya
    con.execute("INSERT INTO hesap(ad,birim,gorev,sicil,roller,yazilimlar) VALUES('Zeki\u200b Deneme','Sevkiyat','x','99001','[]','[]')")
    with pytest.raises(ValueError, match="aktif bir hesap zaten var"):
        _gir(con, "Zeki Deneme")
    A.isten_cikis(con, "Zeki Deneme")
    assert _durum(con) == {"99001": "kapali"}
    _gir(con, "Zeki \u200bDeneme")   # yeniden giriş kapanmış kaydın yerine geçer, ikinci hesap açılmaz
    assert [r[0] for r in con.execute("SELECT ad FROM hesap WHERE ad LIKE 'Zeki%Deneme'")] == ["Zeki Deneme"]
    with pytest.raises(ValueError, match="aktif bir hesap zaten var"):
        _gir(con, "Zeki\u2060 Deneme")


def test_ayni_gorunen_iki_hesapta_tahmin_edilmez(kopya):
    con = kopya
    a, b = _ikizler(con)
    for ad in ("Zeki Deneme", "Zeki\u200b Deneme"):
        with pytest.raises(ValueError, match="hiçbiri kapatılmadı") as e:
            A.isten_cikis(con, ad)
        assert a in str(e.value) and b in str(e.value)
    with pytest.raises(ValueError, match="Hiçbir hesap kapatılmadı"):
        A.isten_cikis(con, "Zeki Deneme", "12")
    assert _durum(con) == {a: "aktif", b: "aktif"}
    o = A.isten_cikis(con, "Zeki Deneme", b)
    assert _durum(con) == {a: "aktif", b: "kapali"} and o["durum"] == "kismi"
    assert any("açık kaldı" in str(g) and a in str(g) for g in o["gunluk"])
    A.isten_cikis(con, "Zeki Deneme")   # tek etkin hesap kaldı: sicil gerekmez
    assert _durum(con) == {a: "kapali", b: "kapali"}


def test_cagridaki_kisi_hesaba_tek_yerden_eslenir(kopya):
    con = kopya
    _gir(con, "Zeki Deneme")
    assert A._hesap(con, "Zeki\u200b Deneme")["ad"] == "Zeki Deneme"
    con.execute("INSERT INTO hesap(ad,birim,gorev,sicil,roller,yazilimlar) VALUES('Zeki\u200b Deneme','Sevkiyat','x','99001','[]','[]')")
    assert A._hesap(con, "Zeki Deneme")["ad"] == "Zeki Deneme", "birebir adlı hesap kendisidir"
    assert A._hesap(con, "Zeki\u2060 Deneme") is None, "hangisi olduğu belli değilse iş insana gider"


def test_ayrilan_kisinin_oteki_kayda_bagli_giris_hesabi_soylenir(kopya):
    con = kopya
    birim = con.execute("SELECT id FROM birim LIMIT 1").fetchone()[0]
    ids = [con.execute("INSERT INTO kisi(ad,birim_id,rol,vardiya) VALUES(?,?,'x','gunduz')", (ad, birim)).lastrowid for ad in ("Can Ak", "Can\u200b Ak")]
    con.execute("INSERT INTO kullanici(kullanici_adi,ad,rol,kisi_id,aktif,demo) VALUES('can.ak','Can Ak','uzman',?,1,0)", (ids[1],))
    r = degisim.kisi_ayrildi(con, ids[0])
    assert (r["hesap_kapandi"], r["acik_kalan_hesaplar"]) == (0, ["can.ak"])
    assert con.execute("SELECT aktif FROM kullanici WHERE kullanici_adi='can.ak'").fetchone()[0] == 1, "başka kişi olabilir: kapatılmaz"
    assert degisim.kisi_ayrildi(con, ids[1])["acik_kalan_hesaplar"] == []


def test_ekranda_ikiz_hesap_sicille_secilir(sayfa):  # noqa: F811
    git(sayfa, "otomasyon")
    bekle(sayfa, "#cikis")
    assert sayfa.locator("#csicildiv").is_hidden()
    ad = sayfa.evaluate("() => { const o = document.querySelector('#cad').options[1]; o.setAttribute('data-ikiz', ''); return o.value; }")
    sayfa.select_option("#cad", ad)
    sayfa.fill("#csicil", "12")
    sayfa.click("#cikis")
    with sayfa.expect_response(lambda r: r.url.endswith("isten-cikis")) as y:
        sayfa.click("#cikis")
    assert y.value.status == 400 and "Hiçbir hesap kapatılmadı" in y.value.json()["detail"]


def test_tanimlarda_ikiz_isareti_var_sicil_yok(kopya):
    con = kopya
    _ikizler(con)
    with api.KILIT:
        t = api._etkin.set(con)
        try:
            h = api._hesap_listesi()
        finally:
            api._etkin.reset(t)
    assert sum(bool(x.get("ikiz")) for x in h) == 2 and not any("sicil" in x for x in h)


def test_etkin_hesap_kapanmisin_onune_gecer(kopya):
    con = kopya
    con.executemany("INSERT INTO hesap(ad,birim,gorev,sicil,roller,yazilimlar,durum) VALUES(?,'Depolama','x',?,'[]','[]',?)",
                    [("Zeki Deneme", "99001", "kapali"), ("Zeki\u200b Deneme", "99002", "aktif")])
    assert A._hesap(con, "Zeki Deneme")["sicil"] == "99002"
    with pytest.raises(ValueError, match="aktif bir hesap zaten var"):
        _gir(con, "Zeki Deneme")
    A.isten_cikis(con, "Zeki Deneme")
    assert _durum(con) == {"99001": "kapali", "99002": "kapali"}
