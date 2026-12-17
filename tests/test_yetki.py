"""Kim neyi görür, ne yapar (18 Aralık 2026). Kural: emanet/yetki.py.

Çağrı açan (BT dışındaki herkes, bölüm şefi dahil) yalnız kendi çağrılarını görür; destek uzmanı ekibinin kuyruğunu
görür ama yalnız kendine atananda işlem yapar; ekip lideri kendi ekibini görür; yönetici her şeyi.
Bu testler çerezle girer; conftest'teki varsayılan yönetici burada kapatılır.
"""
import pytest
from fastapi.testclient import TestClient

from emanet import api


@pytest.fixture(scope="module")
def uygulama():
    # Yaşam döngüsü (lifespan) açılmaz: MCP oturum yöneticisi süreç başına bir kez çalışır, başka test modülü açar.
    # Demo verisini ilk /api isteği gunluk_kontrol() ile üretir.
    c = TestClient(api.app, base_url="https://testserver")
    c.get("/api/oturum")
    return c


@pytest.fixture()
def gir(uygulama, monkeypatch):
    monkeypatch.delenv("EMANET_DEMO_VARSAYILAN_ROL", raising=False)

    def _gir(rol):
        c = TestClient(api.app, base_url="https://testserver")
        r = c.post("/api/oturum", json={"islem": "demo", "rol": rol})
        assert r.status_code == 200, r.text
        return c, r.json()["kim"]
    return _gir


def _cagrilar(c):
    return c.get("/api/cagri?durum=hepsi&limit=200").json()


def _bt():
    return api.con.execute("SELECT id FROM birim WHERE ad='BT Destek'").fetchone()[0]


def test_oturumsuz_istek_reddedilir(gir):
    c = TestClient(api.app, base_url="https://testserver")
    assert c.get("/api/cagri").status_code == 401
    assert c.get("/api/risk").status_code == 401
    b = c.get("/api/oturum").json()
    assert b["kim"] is None and b["kip"] == "demo" and [r["rol"] for r in b["roller"]] == ["talep", "uzman", "lider", "yonetici"]


def test_cagri_acan_yalniz_kendi_cagrilarini_gorur(gir):
    c, k = gir("talep")
    liste = _cagrilar(c)
    assert liste and all(x["acan_kisi"] == k["ad"] for x in liste)
    baskasi = api.con.execute("SELECT id FROM cagri WHERE kaynak='usta' AND acan_kisi<>? LIMIT 1", (k["ad"],)).fetchone()[0]
    assert c.get(f"/api/cagri/{baskasi}").status_code == 403, "başkasının çağrısı adresle de açılmaz"
    kendi = liste[0]["id"]
    d = c.get(f"/api/cagri/{kendi}").json()
    assert d["id"] == kendi and "yonlendirme" not in d and "benzer" not in d, "iç yönlendirme ayrıntısı gitmez"
    for yol in ("/api/risk", "/api/olcumler", "/api/ozet", "/api/kartlar", "/api/risk.csv", "/api/izinler", "/api/kullanicilar"):
        assert c.get(yol).status_code == 403, yol
    assert c.post(f"/api/cagri/{kendi}/kapat", json={"sure_dk": 5}).status_code == 403, "kendi çağrısını kendisi kapatamaz"


def test_cagri_acan_baskasi_adina_acamaz(gir):
    c, k = gir("talep")
    r = c.post("/api/cagri", json={"metin": "El terminali açılmıyor, şarj olmuyor", "acan_kisi": "Başka Biri",
                                   "acan_birim": "İade", "aciliyet": 2})
    assert r.status_code == 200, r.text
    yeni = r.json()["id"]
    kayit = api.con.execute("SELECT acan_kisi, acan_birim, acan_kullanici_id FROM cagri WHERE id=?", (yeni,)).fetchone()
    # Ziyaretçi kopyası ana veritabanından ayrı olabilir: kayıt yanıttan ve listeden doğrulanır
    if kayit:
        assert kayit["acan_kisi"] == k["ad"] and kayit["acan_kullanici_id"] == k["id"]
    assert yeni in {x["id"] for x in _cagrilar(c)}
    d = c.get(f"/api/cagri/{yeni}").json()
    assert d["acan_kisi"] == k["ad"] and d["acan_birim"] == k["acan_birim"]


def test_destek_uzmani_ekibini_gorur_yalniz_kendi_isinde_islem_yapar(gir):
    c, k = gir("uzman")
    bt = _bt()
    liste = _cagrilar(c)
    assert liste and all(x["birim_id"] == bt or x["atanan_kisi_id"] == k["kisi_id"] for x in
                         [dict(x, birim_id=api.con.execute("SELECT birim_id FROM kategori WHERE id=?", (x["kategori_id"],)).fetchone()[0]) for x in liste])
    baskasinin = next(x for x in liste if x["durum"] == "acik" and x["atanan_kisi_id"] not in (None, k["kisi_id"]))
    assert c.post(f"/api/cagri/{baskasinin['id']}/isleme-al").status_code == 403
    assert c.post(f"/api/cagri/{baskasinin['id']}/yeniden-ata", json={}).status_code == 403
    for yol in ("/api/risk", "/api/olcumler", "/api/tek-kisiye-kalanlar"):
        assert c.get(yol).status_code == 403, yol
    assert c.get(f"/api/personel/{k['kisi_id']}/alisma").status_code == 200, "kendi eğitim ilerlemesini görür"
    baska = api.con.execute("SELECT id FROM kisi WHERE id<>? LIMIT 1", (k["kisi_id"],)).fetchone()[0]
    assert c.get(f"/api/personel/{baska}/alisma").status_code == 403
    assert c.get("/api/kartlar").status_code == 200


def test_ekip_lideri_yalniz_kendi_ekibini_gorur(gir):
    c, k = gir("lider")
    bt = _bt()
    risk = c.get("/api/risk").json()
    satirlar = risk["konular"] if isinstance(risk, dict) and "konular" in risk else risk
    assert satirlar and all(r["birim_id"] == bt for r in satirlar)
    csv = c.get("/api/risk.csv").text
    assert "Depo Sistemleri" not in csv and "BT Destek" in csv
    ekip = {r[0] for r in api.con.execute("SELECT id FROM kisi WHERE birim_id=?", (bt,))}
    assert all(x["kisi_id"] in ekip for x in c.get("/api/olcumler").json()["kisiler"] if "kisi_id" in x)
    baska = api.con.execute("SELECT id FROM kisi WHERE birim_id<>? LIMIT 1", (bt,)).fetchone()[0]
    assert c.post("/api/ya-giderse", json={"kisi_id": baska, "gun": 5}).status_code == 403
    assert c.post("/api/ya-giderse", json={"kisi_id": next(iter(ekip)), "gun": 5}).status_code == 200
    assert c.post("/api/egitim-plani", json={"kaydet": True}).status_code == 403, "plan kaydı yöneticinin kararı"
    disari = api.con.execute("SELECT c.id FROM cagri c JOIN kategori g ON g.id=c.kategori_id WHERE g.birim_id<>? "
                             "AND c.kaynak='usta' LIMIT 1", (bt,)).fetchone()[0]
    assert c.get(f"/api/cagri/{disari}").status_code == 403
    for yol in ("/api/model/egit", "/api/paylastirma", "/api/kullanicilar"):
        assert c.post(yol, json={}).status_code == 403, yol


def test_yonetici_kullanici_ekler_ve_sifreyle_girilir(gir, monkeypatch):
    c, _ = gir("yonetici")
    assert c.get("/api/risk").status_code == 200
    r = c.post("/api/kullanicilar", json={"kullanici_adi": "sevkiyat.sefi", "ad": "Sevkiyat Şefi", "rol": "talep",
                                          "acan_birim": "Sevkiyat", "sifre": "cok-uzun-sifre"})
    assert r.status_code == 200 and any(x["kullanici_adi"] == "sevkiyat.sefi" for x in r.json())
    assert c.post("/api/kullanicilar", json={"kullanici_adi": "eksik", "ad": "Eksik", "rol": "uzman",
                                             "sifre": "cok-uzun-sifre"}).status_code == 400
    # Demoda eklenen kullanıcı ziyaretçinin kendi alanındadır: aynı tarayıcı (aynı alan çerezi) ile girilir
    d = TestClient(api.app, base_url="https://testserver")
    d.cookies.set("emanet_z", c.cookies.get("emanet_z"))
    assert d.post("/api/oturum", json={"islem": "giris", "kullanici_adi": "sevkiyat.sefi", "sifre": "yanlis-sifre"}).status_code == 401
    assert d.post("/api/oturum", json={"islem": "giris", "kullanici_adi": "sevkiyat.sefi", "sifre": "cok-uzun-sifre"}).status_code == 200
    assert d.get("/api/risk").status_code == 403, "bölüm şefi de çağrı açandır: risk haritasını görmez"
    assert all(x["acan_kisi"] == "Sevkiyat Şefi" for x in _cagrilar(d))
    # Şifre değişince eski oturum düşer
    c.post("/api/kullanicilar", json={"kullanici_adi": "sevkiyat.sefi", "ad": "Sevkiyat Şefi", "rol": "talep",
                                      "acan_birim": "Sevkiyat", "sifre": "yeni-uzun-sifre"})
    assert d.get("/api/cagri").status_code == 401
    assert d.post("/api/oturum", json={"islem": "cikis"}).status_code == 200


def test_kurali_yazilmamis_uc_yalniz_yoneticiye_acik():
    from emanet import yetki
    assert yetki.izinli("POST", "/api/yepyeni-uc", "lider") is False
    assert yetki.izinli("POST", "/api/yepyeni-uc", "yonetici") is True
    # Çağrı açana açık uçlar bilinçli bir listedir: yeni bir uç ona açılırsa bu test bunu fark ettirir
    from emanet import yetki
    talep = sorted(f"{m} {r.path}" for r in api.api.routes if getattr(r, "path", "").startswith("/api/")
                   for m in getattr(r, "methods", []) if m in ("GET", "POST")
                   and yetki.izinli(m, r.path.replace("{cagri_id}", "1").replace("{kategori_id}", "1")
                                    .replace("{mesaj_id}", "1"), "talep"))
    assert talep == sorted([
        "GET /api/tanimlar", "POST /api/cagri/oneri", "POST /api/cagri/onizle", "POST /api/cagri/oncelik",
        "POST /api/cagri/kendin-cozdu/{kategori_id}", "GET /api/cagri/form/{kategori_id}", "POST /api/cagri",
        "GET /api/cagri", "GET /api/cagri/{cagri_id}", "POST /api/mesaj/{mesaj_id}/cevap"]), talep
