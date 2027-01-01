"""Ekran "oldu" derken gerçekte ne oldu? (1 Ocak 2027)

1. Ortak bilgisayarda öteki sekmede hesap değişince eski sekme eski adı gösteriyor, işlemi yeni kişinin adına yazıyordu.
2. Araya giren giriş ya da vekil sayfası (200, HTML) "Kullanıcı kaydedildi" dedirtiyordu.
3. Çağrı kapanınca bekleyen onay kartı şefin listesinde kalıyor, onaylanınca vazgeçilen yetki gerçekten veriliyordu;
   bekleyen soru cevaplanınca kapalı çağrı "İşlemde" oluyordu."""
import pytest
from fastapi.testclient import TestClient

from emanet import api

pytest.importorskip("playwright.sync_api")
from test_ekran_yarisi import adres, sayfa  # noqa: F401,E402  (aynı sunucu düzeneği)
from test_iki_sekme import sekmeler  # noqa: F401,E402  (tek tarayıcı, iki sekme)


def _gir(rol, z=None):
    c = TestClient(api.app, base_url="https://testserver")
    if z:
        c.cookies.set("emanet_z", z)
    assert c.post("/api/oturum", json={"islem": "demo", "rol": rol}).status_code == 200
    return c


@pytest.fixture()
def roller():
    """Aynı ziyaretçi kopyasında bütün demo rolleri."""
    api._pencere.clear(); api.ziyaretciler.ip_sayac.clear()
    y = _gir("yonetici")
    assert y.post("/api/cirak-modu", json={"acik": False}).status_code == 200   # ilk yazma kopyayı açar
    z = y.cookies.get("emanet_z")
    return {"yonetici": y, **{r: _gir(r, z) for r in ("talep", "sef", "lider")}}


# ---- 1. Hesap değişimi
def test_baska_hesabin_sayfasindan_gelen_istek_yapilmaz(roller):
    t = roller["talep"]
    kim = t.get("/api/oturum").json()["kim"]
    baska = {"x-hesap": str(roller["lider"].get("/api/oturum").json()["kim"]["id"])}
    once = len(t.get("/api/cagri?durum=hepsi").json())
    cagri = {"metin": "Yazıcı arızası, etiket basmıyor", "kategori_id": t.get("/api/tanimlar").json()["kategoriler"][0]["id"]}
    r = t.post("/api/cagri", json=cagri, headers=baska)
    assert r.status_code == 409 and r.json()["kod"] == "hesap_degisti"
    # Okuma durmaz, yanıt oturumdaki hesabı söyler (ekran uyarıyı bundan gösterir)
    r = t.get("/api/cagri?durum=hepsi", headers=baska)
    assert r.status_code == 200 and r.headers["x-hesap"] == str(kim["id"])
    assert len(t.get("/api/cagri?durum=hepsi").json()) == once
    # Kendi sayfasından ve kimliği bildirmeyen eski ekrandan açılır; giriş ve oturum bilgisi her zaman çalışır
    for b in ({"x-hesap": str(kim["id"])}, {}):
        assert t.post("/api/cagri", json=cagri, headers=b).status_code == 200
    assert t.get("/api/oturum", headers=baska).json()["kim"]["id"] == kim["id"]
    assert t.post("/api/oturum", json={"islem": "cikis"}, headers=baska).status_code == 200


def test_ekranda_oteki_sekmede_hesap_degisince_eski_sekme_durur(sekmeler, adres):  # noqa: F811
    A, B = sekmeler
    giris = lambda rol: A.evaluate("async r => (await fetch('/api/oturum', {method: 'POST', headers: {'content-type': 'application/json'}, "
                                   "body: JSON.stringify({islem: 'demo', rol: r})})).status", rol)
    assert giris("yonetici") == 200
    B.goto(adres + "#kullanicilar")
    B.reload()
    B.wait_for_selector("#uk")
    ad = B.inner_text("#oturum-kim") or B.text_content("#oturum-kim")
    assert giris("lider") == 200
    B.fill("#uk", "yeni.kisi"); B.fill("#uad", "Yeni Kişi")
    B.click("#ukaydet")
    B.wait_for_selector("#hesap-uyari")
    assert ad.split(" · ")[0] in B.inner_text("#hesap-uyari")
    assert "kaydedildi" not in B.inner_text("#durum") and B.input_value("#uad") == "Yeni Kişi"
    # Yalnız ekran değiştirmek de uyarır
    B.evaluate("() => { document.querySelector('#hesap-uyari').remove(); git('genel'); }")
    B.wait_for_selector("#hesap-uyari")
    B.click("#hesap-uyari button")
    B.wait_for_function("ad => { const k = document.querySelector('#oturum-kim'); return k && k.textContent && k.textContent !== ad; }", arg=ad)
    assert B.locator("#hesap-uyari").count() == 0
    # Aynı hesap geri gelirse uyarı kendiliğinden kalkar
    assert giris("yonetici") == 200
    B.evaluate("() => git('risk')")
    B.wait_for_selector("#hesap-uyari")
    assert giris("lider") == 200
    B.evaluate("() => git('genel')")
    B.wait_for_function("() => !document.querySelector('#hesap-uyari')")


def test_ekranda_geciken_eski_yanit_yanlis_uyari_cikarmaz(sekmeler, adres):  # noqa: F811
    s = sekmeler[0]
    gir = "async r => { KIM = (await (await fetch('/api/oturum', {method: 'POST', headers: {'content-type': 'application/json'}, body: JSON.stringify({islem: 'demo', rol: r})})).json()).kim; }"
    s.evaluate(gir, "yonetici")
    bekleyen = []
    s.route("**/api/model", lambda r: bekleyen.append((r, r.fetch())))
    s.evaluate("() => { window.eski = api('model').catch(() => 0); }")
    while not bekleyen:
        s.wait_for_timeout(50)
    s.evaluate(gir, "lider")
    bekleyen[0][0].fulfill(response=bekleyen[0][1])   # yöneticinin yanıtı, lider girdikten sonra gelir
    s.evaluate("async () => { await window.eski; }")
    assert s.locator("#hesap-uyari").count() == 0


# ---- 2. JSON olmayan 2xx yanıt
@pytest.mark.parametrize("dil,ileti", [("tr", "doğrulanamadı"), ("en", "could not confirm")])
def test_ekranda_html_yanit_kaydedildi_sayilmaz(sayfa, adres, dil, ileti):  # noqa: F811
    s = sayfa
    s.evaluate("async () => fetch('/api/oturum', {method: 'POST', headers: {'content-type': 'application/json'}, body: JSON.stringify({islem: 'demo', rol: 'yonetici'})})")
    s.goto(f"{adres}?lang={dil}#kullanicilar")
    s.wait_for_selector("#uk")
    html = dict(status=200, content_type="text/html", body="<html>giriş</html>")
    s.route("**/api/**", lambda r: r.fulfill(**html) if r.request.method == "POST" else r.fallback())
    s.fill("#uk", "yeni.kisi"); s.fill("#uad", "Yeni Kişi")
    s.click("#ukaydet")
    s.wait_for_function("t => document.querySelector('#durum').innerText.includes(t)", arg=ileti)
    assert s.input_value("#uad") == "Yeni Kişi"
    s.unroute("**/api/**")
    s.route("**/api/ozet*", lambda r: r.fulfill(**html))
    s.evaluate("() => git('genel')")
    s.wait_for_function("() => !document.querySelector('#ana').innerText.match(/Yükleniyor|Loading/)")
    assert not s.hatalar, s.hatalar


# ---- 3. Kapanan çağrının kartları
def _yetki_talebi(r):
    t = r["talep"]
    k = next(k["id"] for k in t.get("/api/tanimlar").json()["kategoriler"] if "etki" in k["ad"])
    c = t.post("/api/cagri", json={"metin": "İade kabul kullanıcısı yetkisi istiyorum", "kategori_id": k}).json()
    for _ in range(4):
        m = [m for m in r["yonetici"].get(f"/api/cagri/{c['id']}").json()["otomasyon"]["mesajlar"] if m["cevap"] is None and m["tur"] == "soru"]
        if not m:
            break
        assert t.post(f"/api/mesaj/{m[0]['id']}/cevap", json={"cevap": m[0]["secenekler"][0]}).status_code == 200
    kart = [m for m in r["sef"].get("/api/onaylarim").json() if m["cagri_id"] == c["id"]]
    assert len(kart) == 1
    return c["id"], kart[0]["id"]


def _roller(r, ad):
    return next(h for h in r["yonetici"].get("/api/tanimlar").json()["hesaplar"] if h["ad"] == ad)


def test_kapanan_cagrinin_onayi_duser_yetki_verilmez(roller):
    r = roller
    i, m = _yetki_talebi(r)
    oku = lambda: r["yonetici"].get(f"/api/cagri/{i}").json()
    oz = lambda: r["yonetici"].get("/api/otomasyon").json()
    bekleyen = oz()["ozet"]["bekleyen"], oz()["ozet"]["bekleyen_mesaj"]
    assert r["yonetici"].post(f"/api/cagri/{i}/kapat", json={"cozum_notu": "Vazgeçti, gerek kalmadı"}).status_code == 200
    assert all(x["cagri_id"] != i for x in r["sef"].get("/api/onaylarim").json())
    assert m not in [x["id"] for x in oz()["bekleyen"]]
    # onay kartı düşer, kapanış teyidi gelir; otomasyon artık beklemiyor
    assert (oz()["ozet"]["bekleyen"], oz()["ozet"]["bekleyen_mesaj"]) == (bekleyen[0] - 1, bekleyen[1])
    kart = next(x for x in oku()["otomasyon"]["mesajlar"] if x["id"] == m)
    assert kart["gecersiz"] is True and kart["cevaplayabilir"] is False
    # Açık kalmış eski sayfadan da onaylanamaz
    y = r["sef"].post(f"/api/mesaj/{m}/cevap", json={"cevap": "Onayla"})
    assert y.status_code == 400 and "kapandı" in y.json()["detail"]
    d = oku()
    assert d["otomasyon"]["durum"] == "onay_bekliyor" and not any("grubuna eklendi" in g["metin"] for g in d["otomasyon"]["gunluk"])
    # Açan "devam ediyor" derse çağrı da onay kartı da geri gelir ve onay işler
    t = next(x for x in r["talep"].get(f"/api/cagri/{i}").json()["mesajlar"] if x["tur"] == "teyit")
    assert r["talep"].post(f"/api/mesaj/{t['id']}/cevap", json={"cevap": "Hayır, devam ediyor"}).status_code == 200
    assert [x["id"] for x in r["sef"].get("/api/onaylarim").json() if x["cagri_id"] == i] == [m]
    assert r["sef"].post(f"/api/mesaj/{m}/cevap", json={"cevap": "Onayla"}).status_code == 200
    assert oku()["durum"] == "kapali" and oku()["otomasyon"]["durum"] == "basarili"


def test_kapanan_cagrida_soru_cevaplanmaz_asama_bozulmaz(roller):
    r = roller
    k = next(k["id"] for k in r["talep"].get("/api/tanimlar").json()["kategoriler"] if "ilgisayar" in k["ad"])
    i = r["talep"].post("/api/cagri", json={"metin": "Bilgisayar ekranı kararıyor, monitör açılmıyor", "kategori_id": k}).json()["id"]
    assert r["yonetici"].post(f"/api/cagri/{i}/soru", json={"soru": "Kablo takılı mı?"}).status_code == 200
    soru = lambda: next(m for m in r["talep"].get(f"/api/cagri/{i}").json()["mesajlar"] if m["tur"] == "soru")
    assert soru()["cevaplayabilir"] is True
    assert r["yonetici"].post(f"/api/cagri/{i}/kapat", json={"cozum_notu": "Kablo değişti"}).status_code == 200
    assert soru()["gecersiz"] is True
    assert r["talep"].post(f"/api/mesaj/{soru()['id']}/cevap", json={"cevap": "Evet takılıydı"}).status_code == 400
    c = r["yonetici"].get(f"/api/cagri/{i}").json()
    assert (c["durum"], c["asama"]) == ("kapali", "cozuldu")
