"""Kendi şifresini değiştirme ve listeden hesap açma (portföy denetimi EM-03, 24 Aralık 2026)."""
import pytest
from fastapi.testclient import TestClient

from emanet import api

GECICI, YENI = "gecici-sifre-1", "yalniz-ben-bilirim"


@pytest.fixture()
def alan(monkeypatch):
    monkeypatch.delenv("EMANET_DEMO_VARSAYILAN_ROL", raising=False)
    api._pencere.clear(); api._hesaplar.clear(); api.ziyaretciler.ip_sayac.clear()
    y = TestClient(api.app, base_url="https://testserver")
    assert y.post("/api/oturum", json={"islem": "demo", "rol": "yonetici"}).status_code == 200

    def tarayici(ad=None, sifre=GECICI):
        c = TestClient(api.app, base_url="https://testserver")
        c.cookies.set("emanet_z", y.cookies.get("emanet_z"))
        return c, (c.post("/api/oturum", json={"islem": "giris", "kullanici_adi": ad, "sifre": sifre}) if ad else None)
    yield y, tarayici
    api._hesaplar.clear()


def ekle(y, ad="ali.kaya", **k):
    r = y.post("/api/kullanicilar", json={"kullanici_adi": ad, "ad": "Ali Kaya", "rol": "talep", "acan_birim": "Depolama", "sifre": GECICI, **k})
    assert r.status_code == 200, r.text


def test_ilk_giriste_sifre_degisir_oncesinde_hicbir_uc_calismaz(alan):
    y, tarayici = alan
    ekle(y)
    c, r = tarayici("ali.kaya")
    assert r.status_code == 200 and r.json()["kim"]["sifre_degistir"] is True
    for yol in ("/api/cagri", "/api/tanimlar", "/api/onaylarim"):
        assert c.get(yol).status_code == 403, yol
    d = lambda eski, yeni: c.post("/api/sifrem", json={"eski": eski, "yeni": yeni}).status_code
    assert [d("yanlis-sifre-0", YENI), d(GECICI, GECICI), d(GECICI, "kisa"), d(GECICI, "ali.kaya2026!")] == [400, 400, 422, 400]
    baska, _ = tarayici("ali.kaya")
    assert d(GECICI, YENI) == 200
    assert c.get("/api/cagri").status_code == 200, "bu cihaz açık kalır"
    assert baska.get("/api/cagri").status_code == 401, "öteki cihaz kapanır"
    assert tarayici("ali.kaya", GECICI)[1].status_code == 401, "yöneticinin bildiği şifre artık geçmez"
    assert tarayici("ali.kaya", YENI)[1].json()["kim"]["sifre_degistir"] is False
    g = y.get("/api/kullanicilar/gecmis?limit=20").json()
    assert any(x["yapan"] == x["hedef"] == "ali.kaya" and x["islem"] == "sifre" for x in g)
    # Yönetici adı düzeltince (şifre vermeden) yeniden istemez; yeni geçici şifre verince ister
    y.post("/api/kullanicilar", json={"kullanici_adi": "ali.kaya", "ad": "Ali Kayalı", "rol": "talep", "acan_birim": "Depolama"})
    assert tarayici("ali.kaya", YENI)[1].json()["kim"]["sifre_degistir"] is False
    ekle(y)
    assert tarayici("ali.kaya")[1].json()["kim"]["sifre_degistir"] is True


def test_sifre_ekraninda_tahmin_hesap_kilidine_sayilir(alan):
    y, tarayici = alan
    ekle(y)
    c, _ = tarayici("ali.kaya")
    kodlar = [c.post("/api/sifrem", json={"eski": f"tahmin-{n}-abc", "yeni": YENI}).status_code for n in range(11)]
    assert kodlar == [400] * 10 + [429]


def test_demo_hesabinda_sifre_yok(alan):
    y, _ = alan
    assert y.post("/api/sifrem", json={"eski": "x", "yeni": YENI}).status_code == 400


LISTE = "Kullanıcı adı;Ad soyad;Bölüm\nayse.koc;Ayşe Koç;Sevkiyat\nveli.er;Veli Er;depolama\nali.kaya;Ali Kaya;Depolama\n"


def test_listeden_hesap_acilir_gecici_sifre_bir_kez_doner(alan):
    y, tarayici = alan
    ekle(y)
    o = y.post("/api/kullanicilar/toplu", json={"metin": LISTE, "deneme": True}).json()
    assert (o["acilacak"], o["var"], o["hesaplar"]) == (2, ["ali.kaya"], [])
    assert not any(u["kullanici_adi"] == "ayse.koc" for u in y.get("/api/kullanicilar").json()), "deneme yazmaz"
    r = y.post("/api/kullanicilar/toplu", json={"metin": LISTE}).json()
    s = {h["kullanici_adi"]: h["sifre"] for h in r["hesaplar"]}
    assert set(s) == {"ayse.koc", "veli.er"} and len(set(s.values())) == 2 and all(len(v) >= 12 for v in s.values())
    k = next(u for u in y.get("/api/kullanicilar").json() if u["kullanici_adi"] == "veli.er")
    assert (k["rol"], k["acan_birim"]) == ("talep", "Depolama")
    assert "sifre" not in k
    _, g = tarayici("ayse.koc", s["ayse.koc"])
    assert g.json()["kim"]["sifre_degistir"] is True
    assert y.post("/api/kullanicilar/toplu", json={"metin": LISTE}).json()["acilacak"] == 0, "ikinci kez yüklemek zararsız"
    assert tarayici("ali.kaya", GECICI)[1].status_code == 200, "var olan hesaba dokunulmaz"


@pytest.mark.parametrize("satir, ileti", [
    ("Ayşe;Ayşe Koç;Sevkiyat", "2. satır"), ("a.b;Ayşe Koç;Uzay", "bölümü yok"), ("a.b;A;Sevkiyat", "ad soyad"),
    ("a.b;Ayşe Koç;Sevkiyat\na.b;Ayşe Koç;Sevkiyat", "iki kez")])
def test_hatali_satir_varsa_hicbiri_acilmaz(alan, satir, ileti):
    y, _ = alan
    r = y.post("/api/kullanicilar/toplu", json={"metin": f"Kullanıcı adı;Ad soyad;Bölüm\n{satir}\ntemiz.kisi;Temiz Kişi;Sevkiyat\n"})
    assert r.status_code == 400 and ileti in r.json()["detail"], r.text
    assert not any(u["kullanici_adi"] == "temiz.kisi" for u in y.get("/api/kullanicilar").json())


def test_toplu_hesap_yalniz_yonetici_ve_sinirli(alan):
    y, _ = alan
    c = TestClient(api.app, base_url="https://testserver")
    assert c.post("/api/oturum", json={"islem": "demo", "rol": "lider"}).status_code == 200
    assert c.post("/api/kullanicilar/toplu", json={"metin": LISTE}).status_code == 403
    cok = "Kullanıcı adı;Ad soyad;Bölüm\n" + "".join(f"kisi{n};Kişi {n};Sevkiyat\n" for n in range(301))
    assert y.post("/api/kullanicilar/toplu", json={"metin": cok}).status_code == 400
    assert y.post("/api/kullanicilar/toplu", json={"metin": "a;b\n1;2\n"}).status_code == 400
