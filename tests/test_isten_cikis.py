"""İşten çıkan kişinin aynı görünen ikinci hesabı açık kalmaz (1 Ocak 2027). Bir kez görünmez karakterli, bir kez temiz adla işe
giren kişinin iki etkin hesabı oluyordu; çıkışta biri kapanıyor, öteki haber verilmeden etkin kalıyordu."""
import random
import unicodedata

import pytest

from emanet import api, degisim
from emanet import otomasyon as A
from emanet.db import baglan
from emanet.dil import eslesme_anahtari

from test_emanet import con  # noqa: F401
from test_cok_goz_ekran import adres, bekle, git, sayfa  # noqa: F401
from test_hesap_ve_yanit import roller  # noqa: F401


def NFD(metin):
    """Mac kaynaklı metin: harf ile işareti ayrı karakter."""
    return unicodedata.normalize("NFD", metin)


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
    with pytest.raises(ValueError, match="hiçbiri kapatılmadı"):   # kapanmış ikiz de sayılır: yinelenen istek olabilir
        A.isten_cikis(con, "Zeki Deneme")
    with pytest.raises(ValueError, match="Hiçbir hesap kapatılmadı"):
        A.isten_cikis(con, "Zeki Deneme", b)
    A.isten_cikis(con, "Zeki Deneme", a)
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
    ad = sayfa.evaluate("() => { const o = document.querySelector('#cad').options[1]; o.setAttribute('data-ikiz', ''); o.setAttribute('data-no', '7'); return o.value; }")
    sayfa.select_option("#cad", ad)
    sayfa.fill("#csicil", "12")
    sayfa.click("#cikis")
    with sayfa.expect_response(lambda r: r.url.endswith("isten-cikis")) as y:
        sayfa.click("#cikis")
    assert y.value.request.post_data_json == {"ad": ad, "sicil": "12", "hesap_no": 7}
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
    assert sum(bool(x.get("ikiz")) for x in h) == 2 and all(x["no"] for x in h) and not any("sicil" in x for x in h)


def test_etkin_hesap_kapanmisin_onune_gecer(kopya):
    con = kopya
    con.executemany("INSERT INTO hesap(ad,birim,gorev,sicil,roller,yazilimlar,durum) VALUES(?,'Depolama','x',?,'[]','[]',?)",
                    [("Zeki Deneme", "99001", "kapali"), ("Zeki\u200b Deneme", "99002", "aktif")])
    assert A._hesap(con, "Zeki Deneme")["sicil"] == "99002"
    with pytest.raises(ValueError, match="aktif bir hesap zaten var"):
        _gir(con, "Zeki Deneme")
    A.isten_cikis(con, "Zeki Deneme", "99002")
    assert _durum(con) == {"99001": "kapali", "99002": "kapali"}


# ---- Aynı sicilli ikizler ve Emanet giriş hesabı (denetim, 1 Ocak 2027)

def _ekle(con, ad, sicil, birim="Depolama", durum="aktif"):
    return con.execute("INSERT INTO hesap(ad,birim,gorev,sicil,roller,yazilimlar,durum) VALUES(?,?,'x',?,'[]','[]',?)", (ad, birim, sicil, durum)).lastrowid


def _giris(con, ka, ad, rol="talep"):
    con.execute("INSERT INTO kullanici(kullanici_adi,ad,rol,acan_birim,aktif,demo) VALUES(?,?,?,'Depolama',1,0)", (ka, ad, rol))


def _giris_durum(con, ka):
    return tuple(con.execute("SELECT aktif, oturum_surumu FROM kullanici WHERE kullanici_adi=?", (ka,)).fetchone())


def test_ayni_sicilli_ikizler_hesap_numarasiyla_kapanir(kopya):
    con = kopya
    a, b = _ekle(con, "Zeki Deneme", "20007"), _ekle(con, "Zeki\u200b Deneme", "20007", "Sevkiyat")
    _giris(con, "20007", "Zeki Deneme")
    etkin = lambda: {r[0] for r in con.execute("SELECT rowid FROM hesap WHERE ad LIKE 'Zeki%Deneme' AND durum='aktif'")}
    for secim in ({}, {"hesap_no": a}, {"sicil": "20007"}, {"sicil": "20007", "hesap_no": 999999}, {"sicil": "1", "hesap_no": a}):
        with pytest.raises(ValueError, match="(?i)hiçbir") as e:
            A.isten_cikis(con, "Zeki Deneme", **secim)
        assert f"hesap no {a}" in str(e.value) and f"hesap no {b}" in str(e.value) and "Sevkiyat" in str(e.value)
    assert etkin() == {a, b}
    o = A.isten_cikis(con, "Zeki Deneme", "20007", b)
    assert etkin() == {a} and o["durum"] == "kismi" and f"hesap no {a}" in str(o["gunluk"])
    assert _giris_durum(con, "20007") == (1, 1), "aynı sicilde etkin hesap dururken giriş hesabının kimin olduğu kesin değildir"
    for secim in ({"sicil": "20007", "hesap_no": b}, {"hesap_no": b}, {"sicil": "20007"}, {}):   # yineleme ve eski sekme
        with pytest.raises(ValueError, match="(?i)hiçbir"):
            A.isten_cikis(con, "Zeki Deneme", **secim)
    assert etkin() == {a}
    A.isten_cikis(con, "Zeki Deneme", hesap_no=a)
    assert etkin() == set() and _giris_durum(con, "20007") == (0, 2)


def test_yeni_giriste_sicil_ve_cihaz_ikinci_kez_verilmez(kopya):
    con = kopya
    for ad in ("Ali Deneme", "Ali Deneme", "Veli Deneme", "Can Deneme"):
        A.ise_giris(con, ad, "Depolama", "Vardiya sorumlusu")
        if ad == "Ali Deneme":
            A.isten_cikis(con, ad)
    for s in ("sicil", "cihaz"):
        no = [r[0] for r in con.execute(f"SELECT {s} FROM hesap WHERE {s} IS NOT NULL")]
        assert len(no) == len(set(no)), s


def test_giris_hesabi_sicille_kapanir_yalniz_ad_tutuyorsa_soylenir(kopya):
    con = kopya
    _ekle(con, "Zeki Deneme", "99010"); _ekle(con, "Nur Deneme", "99011"); _ekle(con, "Ece Deneme", "99012")
    _giris(con, "99010", "Zeki\u200b Deneme"); _giris(con, "nur.deneme", "Nur Deneme"); _giris(con, "99012", "Başka Biri")
    o = A.isten_cikis(con, "Zeki Deneme")
    assert _giris_durum(con, "99010") == (0, 2) and o["durum"] == "basarili" and "giriş hesabı kapatıldı" in str(o["gunluk"])
    assert con.execute("SELECT islem FROM yetki_kaydi WHERE hedef='99010'").fetchone()[0] == "ayrildi"
    o = A.isten_cikis(con, "Nur Deneme")
    assert _giris_durum(con, "nur.deneme") == (1, 1) and o["durum"] == "kismi" and "açık kaldı: nur.deneme" in str(o["gunluk"])
    o = A.isten_cikis(con, "Ece Deneme")
    assert _giris_durum(con, "99012") == (1, 1) and o["durum"] == "kismi", "ad farklı: kapatılmaz ama söylenir"
    assert "açık kaldı: 99012" in str(o["gunluk"]) and "Başka Biri" in str(o["gunluk"])


def test_son_yonetici_kapanmaz_soylenir(kopya):
    con = kopya
    con.execute("UPDATE kullanici SET aktif=0 WHERE rol='yonetici' AND demo=0")
    _ekle(con, "Zeki Deneme", "99010"); _giris(con, "99010", "Zeki Deneme", "yonetici")
    o = A.isten_cikis(con, "Zeki Deneme")
    assert _giris_durum(con, "99010") == (1, 1) and o["durum"] == "kismi"
    assert "açık kaldı: 99010. Kurumun son yöneticisi" in str(o["gunluk"]) and "başka biri olabilir" not in str(o["gunluk"])


def test_yeniden_giriste_kapali_giris_hesabi_acilmaz_soylenir(kopya):
    con = kopya
    _ekle(con, "Zeki Deneme", "99010"); _giris(con, "99010", "Zeki Deneme")
    A.isten_cikis(con, "Zeki Deneme")
    o = A.ise_giris(con, "Zeki Deneme", "Depolama", "Vardiya sorumlusu")
    assert _giris_durum(con, "99010") == (0, 2) and "kapalı Emanet giriş hesabı var: 99010" in str(o["gunluk"])
    assert con.execute("SELECT sicil, durum FROM hesap WHERE ad='Zeki Deneme'").fetchone()["sicil"] != "99010"


def test_api_oturum_duser_yalniz_yonetici_calistirir(roller, monkeypatch):  # noqa: F811
    monkeypatch.delenv("EMANET_DEMO_VARSAYILAN_ROL", raising=False)
    y, z = roller["yonetici"], roller["yonetici"].cookies.get("emanet_z")
    db = api.ziyaretciler.baglanti(z)
    try:
        kim = db.execute("SELECT ad FROM kullanici WHERE demo=1 AND rol='talep' AND bolum_sefi=0").fetchone()[0]
        db.execute("DELETE FROM hesap WHERE ad=?", (kim,))
        _ekle(db, kim, "99010")
        db.execute("UPDATE kullanici SET kullanici_adi='99010' WHERE demo=1 AND rol='talep' AND bolum_sefi=0"); db.commit()
    finally:
        api.ziyaretciler.birak(z)
    assert roller["talep"].get("/api/cagri").status_code == 200
    for r in ("talep", "sef", "lider"):
        assert roller[r].post("/api/otomasyon/isten-cikis", json={"ad": kim}).status_code == 403
    r = y.post("/api/otomasyon/isten-cikis", json={"ad": kim}, headers={"accept-language": "en"})
    assert r.status_code == 200 and "99010" in r.text
    assert [roller["talep"].get(x).status_code for x in ("/api/cagri", "/api/tanimlar")] == [401, 401]


def test_eski_sekmedeki_istek_yeniden_girenin_hesabini_kapatmaz(kopya):
    con = kopya
    _gir(con, "Zeki Deneme")
    no = lambda: con.execute("SELECT rowid FROM hesap WHERE ad='Zeki Deneme' AND durum='aktif'").fetchone()[0]
    eski = no()
    A.isten_cikis(con, "Zeki Deneme", hesap_no=eski)
    _gir(con, "Zeki Deneme")
    assert no() != eski
    with pytest.raises(ValueError, match="Hiçbir hesap kapatılmadı"):
        A.isten_cikis(con, "Zeki Deneme", hesap_no=eski)
    assert _durum(con).popitem()[1] == "aktif"


def test_rastgele_hesap_bilesimlerinde_acik_hesap_sessiz_kalmaz(kopya):
    """Son denetimin ilkesi: etkin kalan her ilişkili hesap iletide geçer, ilişkisiz hesap kapanmaz, yinelenen istek bir şey
    değiştirmez. İlişkiyi test kendi bilir (kaydı hangi kişi için ürettiği), koddaki karşılaştırmayı kullanmaz."""
    con, r = kopya, random.Random(20270101)
    kisiler = {0: ["Zeki Işık", "Zeki\u200b Işık", "ZEKİ IŞIK", "Zeki  Işık", NFD("Zeki Işık")], 1: ["Nur Ak", "Nur Ak\u2060", "nur ak"], 2: ["Ece Su", "Ece \u200bSu"], 3: ["Gül Öz", NFD("Gül Öz"), NFD("GÜL ÖZ")]}
    con.execute("UPDATE kullanici SET aktif=0")
    oldu = kaldi = ikizli = 0
    for tur in range(600):
        con.execute("DELETE FROM hesap"); con.execute("DELETE FROM kullanici WHERE demo=0")
        hesap, giris = {}, {}
        for ad, kisi in r.sample([(a, k) for k, v in kisiler.items() for a in v], r.randint(1, 6)):
            sicil = r.choice(["101", "102", "103"])
            no = _ekle(con, ad, sicil, durum=r.choice(["aktif", "aktif", "kapali"]))
            hesap[no] = (kisi, ad, sicil)
        for ka in r.sample(["101", "102", "103", "zeki.i", "nur.a", "gul.oz", "yonetim"], r.randint(0, 5)):
            kisi = r.choice([0, 1, 2, 3])
            _giris(con, ka, r.choice(kisiler[kisi]), r.choice(["talep", "talep", "yonetici"]))
            giris[ka] = kisi
        h_etkin = lambda: {x[0] for x in con.execute("SELECT rowid FROM hesap WHERE durum='aktif'")}
        g_etkin = lambda: {x[0] for x in con.execute("SELECT kullanici_adi FROM kullanici WHERE aktif=1")}
        hedef = r.choice(list(hesap))
        kisi, ad, sicil = hesap[hedef]
        istek = dict(ad=ad, sicil=r.choice([None, sicil, sicil, "102"]), hesap_no=r.choice([None, hedef, hedef, r.choice(list(hesap))]))
        once = h_etkin(), g_etkin()
        try:
            o = A.isten_cikis(con, **istek)
        except ValueError:
            assert (h_etkin(), g_etkin()) == once, istek
            continue
        oldu += 1
        h, g = h_etkin(), g_etkin()
        kapanan = once[0] - h
        assert len(kapanan) == 1 and not h - once[0], istek
        kapanan = kapanan.pop()
        k_kisi, _, k_sicil = hesap[kapanan]
        assert k_kisi == kisi and istek["hesap_no"] in (None, kapanan) and istek["sicil"] in (None, k_sicil), istek
        assert all(giris[x] == k_kisi and x == k_sicil for x in once[1] - g), "ilişkisiz giriş hesabı kapandı"
        assert not any(x == hesap[n][2] for x in once[1] - g for n in h), "aynı sicilde etkin hesap dururken giriş hesabı kapandı"
        ileti = " | ".join(str(x) for x in o["gunluk"])
        kalan_h = {n for n in h if hesap[n][0] == k_kisi or hesap[n][2] == k_sicil}
        kalan_g = {x for x in g if giris[x] == k_kisi or x == k_sicil}
        assert all(f"hesap no {n})" in ileti for n in kalan_h), (istek, ileti)
        assert all(f"giriş hesabı açık kaldı: {x}." in ileti for x in kalan_g), (istek, ileti)
        assert ileti.count("açık kaldı:") == len(kalan_h) + len(kalan_g), "ilişkisiz hesap söylenmez"
        assert o["durum"] == ("kismi" if kalan_h or kalan_g else "basarili")
        kaldi += bool(kalan_g); ikizli += bool(kalan_h)
        with pytest.raises(ValueError):
            A.isten_cikis(con, **istek)
        assert (h_etkin(), g_etkin()) == (h, g), "yinelenen istek sonucu değiştirdi"
    assert min(oldu, kaldi, ikizli) > 50, (oldu, kaldi, ikizli)


def test_ayrisik_unicode_adla_ikinci_hesap_acilmaz_eskisi_soylenir(kopya):
    con = kopya
    _gir(con, "Gül Özşen")
    with pytest.raises(ValueError, match="aktif bir hesap zaten var"):
        _gir(con, NFD("Gül Özşen"))
    no = _ekle(con, NFD("Gül Özşen"), "99050")   # eski sürümde açılmış
    _giris(con, "gul.ozsen", NFD("GÜL ÖZŞEN"))
    o = A.isten_cikis(con, "Gül Özşen", con.execute("SELECT sicil FROM hesap WHERE ad='Gül Özşen'").fetchone()[0])
    assert f"hesap no {no})" in str(o["gunluk"]) and "giriş hesabı açık kaldı: gul.ozsen." in str(o["gunluk"]) and o["durum"] == "kismi"


@pytest.mark.parametrize("oteki", ["ECE YALIN", "Ece  Yalın", "Başka Biri"])
def test_ayni_sicilde_etkin_hesap_dururken_giris_hesabi_kapanmaz(kopya, oteki):
    con = kopya
    a, b = _ekle(con, "Ece Yalın", "99051"), _ekle(con, oteki, "99051")
    _giris(con, "99051", "Ece Yalın")
    o = A.isten_cikis(con, "Ece Yalın")
    assert _giris_durum(con, "99051") == (1, 1) and o["durum"] == "kismi"
    assert f"hesap no {b})" in str(o["gunluk"]) and "giriş hesabı açık kaldı: 99051." in str(o["gunluk"])
