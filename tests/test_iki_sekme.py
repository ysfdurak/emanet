"""Aynı kayıt iki sekmede (ya da iki kişide) açıkken biri ötekinin yazdığını sessizce geri almaz (1 Ocak 2027).

1. Devir görüşmesi: ikinci sekme beş soruyu birden, boşlarıyla gönderiyordu; birincide yazılan cevaplar siliniyordu.
2. Kullanıcılar: eski sekmeden yapılan ad düzeltmesi, arada kapatılan hesabı yeniden açıyor, rolü geri alıyordu."""
import os

import pytest
from fastapi.testclient import TestClient

from emanet import api

pytest.importorskip("playwright.sync_api")
from test_ekran_yarisi import adres  # noqa: F401,E402  (aynı sunucu düzeneği)

SIFRE = "gecici-sifre-1"


@pytest.fixture()
def y():
    api._pencere.clear(); api._hesaplar.clear(); api.ziyaretciler.ip_sayac.clear()
    c = TestClient(api.app, base_url="https://testserver")
    assert c.post("/api/oturum", json={"islem": "demo", "rol": "yonetici"}).status_code == 200
    yield c
    api._hesaplar.clear()


ALANLAR = ("ad", "rol", "kisi_id", "birim_id", "acan_birim", "lokasyon_id", "aktif", "bolum_sefi")


def hesap(y, ad="ali.kaya"):
    return next(({a: bool(u[a]) if a in ("aktif", "bolum_sefi") else u[a] for a in ALANLAR}
                 for u in y.get("/api/kullanicilar").json() if u["kullanici_adi"] == ad), None)


def kaydet(y, gorulen, **degisen):
    return y.post("/api/kullanicilar", json={"kullanici_adi": "ali.kaya", **gorulen, "onceki": gorulen, **degisen})


def yeni(y, **k):
    return y.post("/api/kullanicilar", json={"kullanici_adi": "ali.kaya", "ad": "Ali Kaya", "rol": "talep",
                                             "acan_birim": "Depolama", "sifre": SIFRE, "yeni": True, **k})


def test_eski_sekmedeki_ad_duzeltmesi_kapatilan_hesabi_acmaz(y):
    assert yeni(y).status_code == 200
    ilk = hesap(y)
    assert kaydet(y, ilk, aktif=False).status_code == 200
    assert kaydet(y, ilk, ad="Ali Kaya Demir").status_code == 200
    assert hesap(y) == {**ilk, "ad": "Ali Kaya Demir", "aktif": False}
    g = y.get("/api/kullanicilar/gecmis?limit=5").json()
    assert not any(x["hedef"] == "ali.kaya" and x["islem"] == "acildi" for x in g)
    # Yönetici hesabı bilerek açabilir
    assert kaydet(y, hesap(y), aktif=True).status_code == 200 and hesap(y)["aktif"] is True


def test_eski_sekme_rolu_bolumu_ve_sifreyi_geri_almaz(y):
    yeni(y)
    ilk, bi = hesap(y), y.get("/api/tanimlar").json()["birimler"][0]["id"]
    uzman = dict(rol="uzman", birim_id=bi, acan_birim=None)
    assert kaydet(y, ilk, sifre="yeni-gecici-sifre-2", **uzman).status_code == 200
    assert kaydet(y, ilk).status_code == 200                       # hiç değişmeyen form
    assert hesap(y) == {**ilk, **uzman}
    c = TestClient(api.app, base_url="https://testserver")
    c.cookies.set("emanet_z", y.cookies.get("emanet_z"))
    giris = lambda s: c.post("/api/oturum", json={"islem": "giris", "kullanici_adi": "ali.kaya", "sifre": s}).status_code
    assert giris("yeni-gecici-sifre-2") == 200 and giris(SIFRE) == 401
    # İkisi de yetkiyi değiştirdiyse sonraki durur; aynı değişikliği yaptıysa sorun yok
    r = kaydet(y, ilk, acan_birim="Sevkiyat")
    assert r.status_code == 409 and "başka biri değiştirdi" in r.json()["detail"]
    assert hesap(y) == {**ilk, **uzman}
    assert kaydet(y, ilk, **uzman).status_code == 200


def test_ekle_formu_var_olan_hesabin_ustune_yazmaz(y):
    yeni(y)
    kaydet(y, hesap(y), aktif=False)
    assert yeni(y, ad="Ali Kaya 2").status_code == 409
    assert hesap(y)["aktif"] is False and hesap(y)["ad"] == "Ali Kaya"


def test_eski_onbellekli_ekran_ve_dogrudan_istek_calisir(y):
    """onceki göndermeyen istek eskisi gibi bütün alanları yazar."""
    yeni(y)
    r = y.post("/api/kullanicilar", json={"kullanici_adi": "ali.kaya", "ad": "Ali Kayalı", "rol": "talep", "acan_birim": "Sevkiyat"})
    assert r.status_code == 200 and hesap(y)["acan_birim"] == "Sevkiyat"


BOS = {"cevap": "", "kosul": "", "dogrulayan": ""}


def _devir(y):
    k = next(k["id"] for k in y.get("/api/tanimlar").json()["kisiler"] if k["ad"] == "Elif Kaya")
    return y.post("/api/devir-sureci", json={"kisi_id": k, "cikis_tarihi": "2027-06-01"}).json()["id"]


def test_ayni_cevabi_ikisi_de_yazdiysa_ezilmez(y):
    did = _devir(y)
    p = lambda no, **k: y.post(f"/api/devir-sureci/{did}/gorusme/{no}", json=k)
    g = lambda no: {a: y.get(f"/api/devir-sureci/{did}").json()["gorusme"][no][a] for a in BOS}
    assert p(0, **{**BOS, "cevap": "Önce sigorta"}, onceki=BOS).status_code == 200
    # Eski sekme yalnız doğrulayanı doldurdu: cevap durur, doğrulayan eklenir
    assert p(0, **{**BOS, "dogrulayan": "İlker"}, onceki=BOS).status_code == 200
    assert g(0) == {"cevap": "Önce sigorta", "kosul": "", "dogrulayan": "İlker"}
    assert p(0, **{**BOS, "cevap": "Kablo"}, onceki=BOS).status_code == 409
    assert g(0)["cevap"] == "Önce sigorta"
    # Gören kişi bilerek silebilir; aynı isteğin yinelenmesi (yanıtı kaybolan kayıt) çakışma sayılmaz
    son = g(0)
    assert [p(0, **BOS, onceki=son).status_code for _ in range(2)] == [200, 200]
    assert g(0) == BOS
    assert p(1, cevap="Eski ekran").status_code == 200 and g(1)["cevap"] == "Eski ekran"


# ---- Tarayıcıda, iki gerçek sekme
@pytest.fixture()
def sekmeler(adres):  # noqa: F811
    sync_api = pytest.importorskip("playwright.sync_api")
    with sync_api.sync_playwright() as pw:
        try:
            t = pw.chromium.launch()
        except Exception as e:
            if os.environ.get("TARAYICI_TESTI_ZORUNLU") == "1":
                raise
            pytest.skip(f"Chromium yok: {e}")
        c = t.new_context(locale="tr-TR")
        L = [c.new_page() for _ in range(2)]
        L[0].hatalar = L[1].hatalar = []
        for s in L:
            s.on("pageerror", lambda e: L[0].hatalar.append(str(e)))
            s.goto(adres)
            s.wait_for_selector("#nav button[data-alan]")
        yield L
        assert not L[0].hatalar
        t.close()


def _sonra(s, dugme, yol):
    with s.expect_response(lambda r: r.request.method == "GET" and r.url.endswith(yol)):
        s.click(dugme)
    s.wait_for_timeout(300)


def test_ekranda_gorusme_iki_sekme(sekmeler):
    A, B = sekmeler
    did = A.evaluate("""async () => { const t = await (await fetch('/api/tanimlar')).json();
      const r = await fetch('/api/devir-sureci', {method: 'POST', headers: {'content-type': 'application/json'},
        body: JSON.stringify({kisi_id: t.kisiler.find(k => k.ad === 'Elif Kaya').id, cikis_tarihi: '2027-06-01'})}); return (await r.json()).id; }""")
    for s in (A, B):
        s.evaluate("id => git('devir', String(id))", did)
        s.wait_for_selector("#gr0", state="attached")
        s.evaluate("() => { document.querySelector('#gr0').closest('details').open = true; }")
    oku = lambda: [(g["cevap"], g["dogrulayan"]) for g in A.evaluate("async id => (await (await fetch('/api/devir-sureci/' + id)).json()).gorusme", did)]
    yol = f"/devir-sureci/{did}"
    A.fill("#gr0", "Önce sigorta"); A.fill("#gr2", "Bakım firması")
    _sonra(A, "#grkaydet", yol)
    B.fill("#grd0", "İlker"); B.fill("#gr1", "Kuyruğu temizle"); B.fill("#gr2", "Elektrikçi")
    _sonra(B, "#grkaydet", yol)
    assert oku()[:3] == [("Önce sigorta", "İlker"), ("Kuyruğu temizle", ""), ("Bakım firması", "")]
    # Çakışan soruda yazılan kutuda durur, öteki metin altında görünür; dokunulmamış cevap yeni hâliyle gelir
    assert B.input_value("#gr0") == "Önce sigorta" and B.input_value("#gr2") == "Elektrikçi"
    assert "Bakım firması" in B.inner_text("[data-gcakisma='2']") and "3. soruyu" in B.inner_text("#durum")
    # Görülen metinle birleştirilip kaydedilir; ekrandaki uyarı kalkar
    B.fill("#gr2", "Bakım firması ya da elektrikçi")
    _sonra(B, "#grkaydet", yol)
    assert oku()[2][0] == "Bakım firması ya da elektrikçi" and B.locator("[data-gcakisma]").count() == 0
    # A'da taslak varken başka işlem ekranı yeniler: taslak durur ama B'nin arada yazdığını görmeden ezmez
    A.fill("#gr1", "Servisi yeniden başlat")
    with A.expect_response(lambda r: "/madde/" in r.url):
        A.check("#m-ekipman")
    A.wait_for_timeout(300)
    assert A.input_value("#gr1") == "Servisi yeniden başlat" and A.input_value("#grd0") == "İlker"
    _sonra(A, "#grkaydet", yol)
    assert oku()[1][0] == "Kuyruğu temizle" and "Kuyruğu temizle" in A.inner_text("[data-gcakisma='1']")
    # Tek sekmede yeniden düzeltme ve silme sorunsuz
    A.fill("#gr1", "")
    _sonra(A, "#grkaydet", yol)
    assert oku()[1][0] == "" and A.locator("[data-gcakisma]").count() == 0


def test_ekranda_kapatilan_hesap_ad_duzeltmesiyle_acilmaz(sekmeler):
    A, B = sekmeler
    A.evaluate("""async s => fetch('/api/kullanicilar', {method: 'POST', headers: {'content-type': 'application/json'},
      body: JSON.stringify({kullanici_adi: 'ali.kaya', ad: 'Ali Kaya', rol: 'talep', acan_birim: T.acan_birimler[0], sifre: s})})""", SIFRE)
    for s in (A, B):
        s.evaluate("() => git('kullanicilar')")
        s.click("[data-duzenle='ali.kaya']")
    A.uncheck("#uak")
    _sonra(A, "#ukaydet", "/api/kullanicilar")
    B.fill("#uad", "Ali Kaya Demir")
    _sonra(B, "#ukaydet", "/api/kullanicilar")
    u = A.evaluate("async () => (await (await fetch('/api/kullanicilar')).json()).find(u => u.kullanici_adi === 'ali.kaya')")
    assert (u["ad"], u["aktif"], u["rol"], u["acan_birim"] is not None) == ("Ali Kaya Demir", 0, "talep", True)
    # Eski sekmenin "Kullanıcı ekle" formu da kapalı hesabı açmaz
    B.fill("#uk", "ali.kaya"); B.fill("#uad", "Ali K."); B.select_option("#ua", index=1)
    B.click("#ukaydet")
    B.wait_for_function("() => document.querySelector('#durum').innerText.includes('zaten var')")
    assert B.input_value("#uad") == "Ali K."
