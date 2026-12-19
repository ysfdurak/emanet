"""Giriş sınırı ve formdaki cihaz bakışı: gece yük testinin 19 Aralık 2026'da bulduğu iki hata.

1. Giriş sınırı (yetki, #53) her denemeyi sayıyordu: tek IP'den dakikada 21. giriş 429 aldı. Kurumda bütün vardiya
   aynı dış IP'den (NAT) girer; gece yük testinde 1000 kişinin %60'ı giremedi, ardından her istek 401 döndü.
   7 Aralık'taki kural ("kaba kuvvet koruması yanlış tahmini sayar, başarılı girişi değil") yeni girişte unutulmuştu.
2. Çağrı formunda cihaz numarası yazılınca form /api/cihaz/<no> ister; bu uç yalnız destek rollerine açıktı, çağrıyı
   açan çalışan (talep) her numarada 403 alıyordu. Talep rolü envanter kaydını ve sayıları görür, eski çağrıları görmez.
Her iki test eski kodda kırmızı görüldü.
"""
import pytest
from fastapi.testclient import TestClient

from emanet import api

YANLIS = {"islem": "giris", "kullanici_adi": "olmayan.kisi", "sifre": "yanlis-sifre-123"}


@pytest.fixture(autouse=True)
def _sayaclar(monkeypatch):
    monkeypatch.delenv("EMANET_DEMO_VARSAYILAN_ROL", raising=False)
    api._pencere.clear()
    yield
    api._pencere.clear()
    api.ziyaretciler.ip_sayac.clear()


def test_tek_ipden_vardiya_basi_giris_sinira_takilmaz():
    """Aynı IP'den 60 başarılı giriş (vardiya başı, şirket NAT'ı): hepsi 200."""
    c = TestClient(api.app, base_url="https://testserver")
    durumlar = [c.post("/api/oturum", json={"islem": "demo", "rol": rol}).status_code
                for rol in ["talep", "uzman", "lider", "yonetici"] * 15]
    assert durumlar.count(200) == 60, durumlar


def test_yanlis_denemeler_yine_sinira_girer():
    """Kaba kuvvet koruması duruyor: dakikada 20 yanlış denemeden sonra doğru şifre bile 429 alır."""
    c = TestClient(api.app, base_url="https://testserver")
    yanlis = [c.post("/api/oturum", json=YANLIS).status_code for _ in range(20)]
    assert set(yanlis) == {401}, yanlis
    assert c.post("/api/oturum", json={"islem": "demo", "rol": "talep"}).status_code == 429


def test_basarili_giris_yanlis_sayacini_doldurmaz():
    """Başarılı girişler araya girse de 19 yanlış deneme sınıra ulaşmaz."""
    c = TestClient(api.app, base_url="https://testserver")
    for _ in range(19):
        assert c.post("/api/oturum", json=YANLIS).status_code == 401
        assert c.post("/api/oturum", json={"islem": "demo", "rol": "talep"}).status_code == 200


def test_cagri_acan_cihaz_numarasinda_kaydi_gorur_eski_cagrilari_gormez():
    c = TestClient(api.app, base_url="https://testserver")
    assert c.post("/api/oturum", json={"islem": "demo", "rol": "talep"}).status_code == 200
    no = api.con.execute("SELECT cihaz FROM cagri WHERE cihaz IS NOT NULL GROUP BY cihaz ORDER BY COUNT(*) DESC LIMIT 1").fetchone()[0]
    r = c.get("/api/cihaz/" + no)
    assert r.status_code == 200, r.text
    g = r.json()
    assert g["cagrilar"] == [], "çağrı açan başkalarının çağrı metinlerini görmez"
    assert "toplam" in g and "tekrarlayan" in g, "sayı ve tekrarlayan arıza uyarısı formda kalır"
    # Destek rolü listeyi görmeye devam eder
    u = TestClient(api.app, base_url="https://testserver")
    assert u.post("/api/oturum", json={"islem": "demo", "rol": "uzman"}).status_code == 200
    assert u.get("/api/cihaz/" + no).json()["cagrilar"], "uzman cihazın geçmişini görür"
