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
    api._hesaplar.clear()
    yield
    api._pencere.clear()
    api._hesaplar.clear()
    api.ziyaretciler.ip_sayac.clear()


def test_tek_ipden_vardiya_basi_giris_sinira_takilmaz():
    """Aynı IP'den 60 başarılı giriş (vardiya başı, şirket NAT'ı): hepsi 200."""
    c = TestClient(api.app, base_url="https://testserver")
    durumlar = [c.post("/api/oturum", json={"islem": "demo", "rol": rol}).status_code
                for rol in ["talep", "uzman", "lider", "yonetici"] * 15]
    assert durumlar.count(200) == 60, durumlar


def test_ag_siniri_yalniz_yanlisi_durdurur():
    """Aynı ağdan 20 yanlıştan sonra yanlış 429 alır, doğru giriş yine girer (24 Aralık 2026, ZIM-05 türdeşi): bir kişinin
    denemeleri bütün depoyu dışarıda bırakıyordu."""
    c = TestClient(api.app, base_url="https://testserver")
    yanlis = [c.post("/api/oturum", json={**YANLIS, "kullanici_adi": f"olmayan{n}"}).status_code for n in range(20)]
    assert set(yanlis) == {401}, yanlis
    assert c.post("/api/oturum", json={**YANLIS, "kullanici_adi": "olmayan99"}).status_code == 429
    assert c.post("/api/oturum", json={"islem": "demo", "rol": "talep"}).status_code == 200


def test_hesap_kilidi_dogru_sifreyi_de_durdurur():
    """Kaba kuvveti hesap kilidi durdurur: aynı hesaba 10 yanlıştan sonra 15 dakika hiçbir şifre denenmez."""
    c = TestClient(api.app, base_url="https://testserver")
    assert {c.post("/api/oturum", json=YANLIS).status_code for _ in range(10)} == {401}
    assert c.post("/api/oturum", json=YANLIS).status_code == 429
    assert c.post("/api/oturum", json={**YANLIS, "kullanici_adi": "baska.kisi"}).status_code == 401


def test_basarili_giris_yanlis_sayacini_doldurmaz():
    """Başarılı girişler araya girse de 19 yanlış deneme sınıra ulaşmaz."""
    c = TestClient(api.app, base_url="https://testserver")
    for n in range(19):
        assert c.post("/api/oturum", json={**YANLIS, "kullanici_adi": f"olmayan{n}"}).status_code == 401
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


def test_sifre_denetimi_kilidi_tutmaz(monkeypatch, tmp_path):
    """Şifre özeti (scrypt) kilit dışında denetlenir: vardiya başında art arda gelen girişler öteki istekleri bekletmez
    (kurum yük testi, 19 Aralık 2026: statik dosyalar bile p95 2 sn). Eski kodda denetim KILIT altındaydı."""
    import threading
    from emanet import yetki
    from emanet.yetki import sifre_ozeti
    api.con.execute("INSERT OR REPLACE INTO kullanici(kullanici_adi, ad, rol, sifre, demo) VALUES('kilit.deneme','Kilit Deneme','talep',?,0)",
                    (sifre_ozeti("cok-uzun-sifre-9"),))
    api.con.commit()
    asil, kilitte = yetki.sifre_dogru, []

    def izle(sifre, ozet):
        sonuc = {}
        t = threading.Thread(target=lambda: sonuc.setdefault("aldi", api.KILIT.acquire(timeout=2)) and api.KILIT.release())
        t.start()
        t.join()
        kilitte.append(not sonuc.get("aldi"))
        return asil(sifre, ozet)
    monkeypatch.setattr(yetki, "sifre_dogru", izle)
    try:
        c = TestClient(api.app, base_url="https://testserver")
        r = c.post("/api/oturum", json={"islem": "giris", "kullanici_adi": "kilit.deneme", "sifre": "cok-uzun-sifre-9"})
        assert r.status_code == 200, r.text
        assert kilitte == [False], "şifre denetimi sırasında KILIT tutuluyordu"
    finally:
        api.con.execute("DELETE FROM kullanici WHERE kullanici_adi='kilit.deneme'")
        api.con.commit()


def test_ipv6_blogunda_adres_degistirerek_sinir_asilamaz(monkeypatch):
    """DIY-02: tek bağlantı bütün bir /64 bloğu alır; her istekte yeni adres sınırı sıfırlamamalı."""
    from emanet.gercek_ip import sinir_anahtari
    assert sinir_anahtari("2A02:0001:2:3:aaaa:bbbb:cccc:dddd") == sinir_anahtari("2a02:1:2:3::1") == "2a02:1:2:3::/64"
    assert sinir_anahtari("203.0.113.9") == "203.0.113.9"
    monkeypatch.setattr(api, "OKUMA_SINIRI", 5)
    c = TestClient(api.app, base_url="https://testserver", client=("172.18.0.2", 1))   # ters vekil
    kodlar = [c.get("/api/oturum", headers={"x-forwarded-for": f"2001:db8:1:2::{i:x}"}).status_code for i in range(1, 8)]
    assert kodlar[-2:] == [429, 429], kodlar
    assert c.get("/api/oturum", headers={"x-forwarded-for": "2001:db8:1:3::1"}).status_code == 200
