"""Adının içinde görünmez karakter olan kişi, birim, konu ve cihaz ikiye bölünmez (denetim bulgusu, 1 Ocak 2027): dökümde
"Can\\u200b Ak" ile "Can Ak" iki kişi sayılıyor, risk haritasında kişinin payı bölünüyordu."""
from datetime import datetime, timedelta

import pytest

from emanet import api
from emanet import cagri_formu as F
from emanet import otomasyon as A
from emanet import degisim, ice_aktar, risk, yerel
from emanet.db import baglan
from emanet.dil import eslesme_anahtari, gorunen

from test_emanet import con  # noqa: F401
from test_cok_goz_ekran import adres, bekle, git, sayfa  # noqa: F401

B = "tarih;birim;konu;cozen;sure_dk\n"


def _gun(i):
    return (datetime(2026, 11, 1, 9) + timedelta(hours=i)).strftime("%Y-%m-%d %H:%M")


def _dokum(*satirlar):
    return B + "".join(f"{_gun(i)};{b};{k};{c};20\n" for i, (b, k, c) in enumerate(satirlar))


@pytest.fixture()
def bos():
    c = baglan(":memory:")
    yield c
    c.close()


@pytest.mark.parametrize("a,b", [
    ("Can\u200b Ak", "Can Ak"), ("Can \ufeff Ak", "Can Ak"), ("Ali\u200cRıza", "AliRıza"), ("Can\u00ad Ak\u200e", "Can Ak"),
    ("علی\u200cرضا", "علی\u200cرضا"), ("علی\u200c", "علی"), ("\u200fعلی\u200cرضا", "علی\u200cرضا"),   # ZWNJ adın parçasıdır
    ("葛\U000e0100", "葛\U000e0100"), ("Can  Ak", "Can  Ak"), ("\u200b", "\u200b")])
def test_anahtar(a, b):
    assert eslesme_anahtari(a) == b and eslesme_anahtari(b) == b


def test_dokumde_ayni_gorunen_ad_tek_kisi_konu_ve_birimdir(bos):
    r = ice_aktar.yukle(bos, _dokum(("BT", "Yazıcı", "Can Ak"), ("B\u200bT", "Yazı\u00adcı", "Can\u200b Ak"), ("BT\u2060", "Yazıcı", "Can Ak"),
                                    ("BT", "Ağ", "علی\u200cرضا"), ("BT", "Ağ", "علیرضا")))
    assert (r["yeni_birim"], r["yeni_konu"], r["yeni_kisi"]) == (1, 2, 3)
    assert bos.execute("SELECT COUNT(*) FROM cagri c JOIN kisi p ON p.id=c.cozen_kisi_id WHERE p.ad='Can Ak'").fetchone()[0] == 3


def test_risk_haritasinda_pay_bolunmez():
    satir = [("BT", "Yazıcı", "Can\u200b Ak" if i % 2 else "Can Ak") for i in range(60)]
    h = ice_aktar.analiz_et(_dokum(*satir))["konular"]
    assert [(k["ad"], k["en_cok_cozen"]["ad"], k["en_cok_cozen"]["pay"]) for k in h] == [("Yazıcı", "Can Ak", 1.0)]


def test_eskiden_bolunmus_kayitlar_degismez_yeni_satirlar_birlesir(bos):
    bos.executescript("INSERT INTO birim(id,ad) VALUES(1,'BT\u200b'),(2,'BT');"
                      "INSERT INTO kisi(id,ad,birim_id,rol,vardiya) VALUES(1,'Can Ak',2,'x','gunduz'),(2,'Can\u200b Ak',1,'x','gunduz'),(3,'Ece\u200b Su',1,'x','gunduz');"
                      "INSERT INTO kategori(id,kod,ad,birim_id,kritiklik,anahtar_kelimeler,aciklama,ogrenme_saati,temel_sure_dk) "
                      "VALUES(1,'D001','Yazıcı',1,2,'','',5,20),(2,'D002','Yazıcı\u200b',1,2,'','',5,20);")
    eski = [[tuple(r) for r in bos.execute(f"SELECT * FROM {t} ORDER BY id")] for t in ("birim", "kisi", "kategori")]
    r = ice_aktar.yukle(bos, _dokum(("BT", "Yazıcı", "Can\u200b Ak"), ("BT", "Yazıcı", "Can Ak"), ("BT", "Yazıcı", "Ece Su"), ("BT", "Ağ", "Ece Su")))
    assert (r["yeni_birim"], r["yeni_kisi"], r["yeni_konu"]) == (0, 0, 1), "numara çakışmadan yalnız yeni konu açılır"
    simdi = [[tuple(r) for r in bos.execute(f"SELECT * FROM {t} ORDER BY id")] for t in ("birim", "kisi", "kategori")]
    assert simdi[:2] == eski[:2] and simdi[2][:2] == eski[2]
    assert [tuple(r) for r in bos.execute("SELECT cozen_kisi_id, kategori_id FROM cagri ORDER BY id")] == [(1, 1), (1, 1), (3, 1), (3, 3)]


def test_ariza_defteri_sicili():
    satir = lambda i, kod, ad: f"{i};E1;HID;{_gun(i)};{_gun(i + 1)};{kod};{ad}"
    s, *_ = ice_aktar.oku("\n".join(["Kayıt no;Ekipman;Arıza türü;Başlangıç;Bitiş;Çözen;Çözen adı", satir(1, "K-1", "Can Ak"),
                                     satir(2, "K-\u200b1", "Can\u200b Ak"), satir(3, "K-2", "Ece Su")]))
    assert [x["cozen"] for x in s] == ["Can Ak", "Can Ak", "Ece Su"]


def test_kendi_verinle_kurulumda_takma_ad_gorunmez_karakterli_adi_da_gizler(bos):
    s = [f"{_gun(i)};{'Can\u200b Ak yazıcıyı kapattı' if i % 2 else 'Ağ kesildi'};{'Yazıcı' if i % 2 else 'Ağ'};BT;"
         f"{['Ece Su', 'Can\u200b Ak', 'Ece Su', 'Can Ak'][i % 4]};20" for i in range(yerel.EN_AZ_CAGRI + 4)]
    yerel.usta_yukle(bos, "tarih;metin;konu;birim;cozen;sure_dk\n" + "\n".join(s), takma_ad=True)
    assert sorted(r[0] for r in bos.execute("SELECT ad FROM kisi")) == ["Kişi 01", "Kişi 02"]
    assert not bos.execute("SELECT 1 FROM cagri WHERE metin LIKE '%Can%'").fetchone()


def test_cihaz_numarasi_ve_eskiden_gorunmez_yazilmis_cihaz(con):  # noqa: F811
    assert F.cihaz_no("YZ\u200b07") == F.cihaz_no("yz 7\u2060") == "YZ-07"
    con.execute("INSERT INTO cihaz(no,tur,model,durum) VALUES('YZ\u200b-95','yazici','Eski','aktif')")
    assert F.cihaz_kaydi(con, F.cihaz_no("yz-95"))["model"] == "Eski" and F.cihaz_gecmisi(con, "YZ-95")["kayit"]["model"] == "Eski"
    for no in ("YZ-95", "YZ-\u200b95"):
        r = F.envanter_ice_aktar(con, f"no;tur;model\n{no};yazici;Yeni\n")
        assert (r["eklenen"], r["guncellenen"]) == (0, 1)
    assert [tuple(r) for r in con.execute("SELECT no, model FROM cihaz WHERE no LIKE '%95'")] == [("YZ\u200b-95", "Yeni")]
    r = F.envanter_ice_aktar(con, "no;tur;model\nYZ-95;yazici;Yeni\n", tam=True, deneme=True)
    assert "YZ\u200b-95" not in r["kapanacak"], "listede olan cihaz hurdaya ayrılmaz"


def test_ayni_gorunen_adla_ikinci_kisi_eklenmez(con):  # noqa: F811
    birim = con.execute("SELECT id FROM birim LIMIT 1").fetchone()[0]
    degisim.kisi_ekle(con, "Zeki Deneme", birim, "gunduz")
    with pytest.raises(ValueError):
        degisim.kisi_ekle(con, "Zeki\u200b Deneme", birim, "gunduz")


# ---- İşe giriş ve çıkış hesabı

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


# ---- Aynı anahtarda çalışan kayıt kazanır (denetim: eslesme-ayrilan)

@pytest.mark.parametrize("adlar", [("Can Ak", "Can\u200b Ak"), ("Can\u200b Ak", "Can Ak"), ("Can Ak", "Can Ak")])
@pytest.mark.parametrize("calisan", [1, 2])
def test_bolunmus_kiside_yeni_satirlar_calisana_yazilir(bos, adlar, calisan):
    bos.execute("INSERT INTO birim(id,ad) VALUES(1,'BT')")
    bos.executemany("INSERT INTO kisi(id,ad,birim_id,rol,vardiya,aktif) VALUES(?,?,1,'x','gunduz',?)",
                    [(i, ad, int(i == calisan)) for i, ad in enumerate(adlar, start=1)])
    r = ice_aktar.yukle(bos, _dokum(*[("BT", "Ağ", ["Can\u200b Ak", "Can Ak"][i % 2]) for i in range(10)]))
    assert r["yeni_kisi"] == 0
    assert [r[0] for r in bos.execute("SELECT DISTINCT cozen_kisi_id FROM cagri")] == [calisan]


def test_ayrilan_kayda_yazilmayan_pay_riski_sisirmez(bos):
    bos.executescript("INSERT INTO birim(id,ad) VALUES(1,'BT');"
                      "INSERT INTO kisi(id,ad,birim_id,rol,vardiya,aktif) VALUES(1,'Can Ak',1,'x','gunduz',0),(2,'Can\u200b Ak',1,'x','gunduz',1),(3,'Ece Su',1,'x','gunduz',1);")
    ice_aktar.yukle(bos, _dokum(*[("BT", "Ağ", "Ece Su" if i % 5 == 0 else "Can Ak") for i in range(50)]))
    k = next(x for x in risk.risk_haritasi(bos, datetime(2026, 11, 4)) if x["ad"] == "Ağ")
    assert (gorunen(k["en_cok_cozen"]["ad"]), k["en_cok_cozen"]["pay"]) == ("Can Ak", 0.8)


def test_kapanmis_konu_yerine_acik_olan_eslesir(bos):
    bos.executescript("INSERT INTO birim(id,ad) VALUES(1,'BT');"
                      "INSERT INTO kategori(id,kod,ad,birim_id,kritiklik,anahtar_kelimeler,aciklama,ogrenme_saati,temel_sure_dk,emeklilik) "
                      "VALUES(1,'D001','Ağ\u200b',1,2,'','',5,20,NULL),(2,'D002','Ağ',1,2,'','',5,20,'2026-01-01');")
    assert ice_aktar.yukle(bos, _dokum(("BT", "Ağ", "Ece Su")))["yeni_konu"] == 0
    assert bos.execute("SELECT kategori_id FROM cagri").fetchone()[0] == 1


def test_etkin_hesap_kapanmisin_onune_gecer(kopya):
    con = kopya
    con.executemany("INSERT INTO hesap(ad,birim,gorev,sicil,roller,yazilimlar,durum) VALUES(?,'Depolama','x',?,'[]','[]',?)",
                    [("Zeki Deneme", "99001", "kapali"), ("Zeki\u200b Deneme", "99002", "aktif")])
    assert A._hesap(con, "Zeki Deneme")["sicil"] == "99002"
    with pytest.raises(ValueError, match="aktif bir hesap zaten var"):
        _gir(con, "Zeki Deneme")
    A.isten_cikis(con, "Zeki Deneme")
    assert _durum(con) == {"99001": "kapali", "99002": "kapali"}
