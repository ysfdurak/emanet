"""Kör test ön testi (18 Aralık 2026): yetkiyi aşan ve sahada olamayacak işleme izin veren yollar.

Her test önce eski kodda kırmızı görüldü (bulgular: ysfdurak.com hata defteri, bulan=on-kontrol / hoyrat-test).
  - Lider başka ekibin bekleyen otomasyon mesajını, çalışmasını ve toplu arızasını okuyordu (/api/otomasyon, MCP).
  - Lider başka ekibin çağrısındaki onay mesajına cevap verebiliyordu (mesaj denetimi yalnız role bakıyordu).
  - Çağrı açan, öneri ve çağrı açma yanıtında başkalarının çağrı metnini, çözeni ve modelin kişi sıralamasını alıyordu
    (önizleme süzülüyordu, öneri ve açma süzülmüyordu).
  - Kendi verisiyle kurulumda (yerel) çağrı ekranı örnekleri herkesin en yeni çağrı metniydi.
  - "Demo" düğmeleri (simüle et, devri ilerlet, senaryo) arayüzde gizliydi ama sunucu yerel veride sahte çağrı üretiyordu.
  - Yeniden atama ayrılan kişiye yapılabiliyordu; ayrılan kişiye izin yazılabiliyordu.
  - Çok büyük sayı (2^63) 500 veriyordu; kurum kurulumunda /api/sifirla oturumsuz çağrılabiliyordu.
"""
import pytest
from fastapi.testclient import TestClient

from emanet import api
from emanet.db import meta_yaz


@pytest.fixture(scope="module")
def uygulama():
    c = TestClient(api.app, base_url="https://testserver")
    c.get("/api/oturum")
    return c


@pytest.fixture(autouse=True)
def _sayaclar():
    """Bu modül çok kez girer ve demo alanı açar: giriş (dakikada 20) ve günlük alan sayaçları sonraki modülü etkilemesin."""
    yield
    api._pencere.clear()
    api.ziyaretciler.ip_sayac.clear()


@pytest.fixture()
def gir(uygulama, monkeypatch):
    monkeypatch.delenv("EMANET_DEMO_VARSAYILAN_ROL", raising=False)

    def _gir(rol, alan=None):
        c = TestClient(api.app, base_url="https://testserver")
        if alan:
            c.cookies.set("emanet_z", alan)
        r = c.post("/api/oturum", json={"islem": "demo", "rol": rol})
        assert r.status_code == 200, r.text
        return c
    return _gir


def _bt():
    return api.con.execute("SELECT id FROM birim WHERE ad='BT Destek'").fetchone()[0]


def _cagri_birimi(cid):
    r = api.con.execute("SELECT k.birim_id FROM cagri c JOIN kategori k ON k.id=c.kategori_id WHERE c.id=?", (cid,)).fetchone()
    return r[0] if r else None


def test_lider_baska_ekibin_otomasyonunu_gormez(gir):
    y = gir("yonetici")
    r = y.post("/api/otomasyon/senaryo", json={"ad": "rapor"})          # Depo Sistemleri'nin konusu
    assert r.status_code == 200, r.text
    rapor = r.json()["oto"]["id"]
    alan = y.cookies.get("emanet_z")
    assert any(o["cagri_id"] == r.json()["cagri_id"] for o in y.get("/api/otomasyon").json()["calismalar"])
    lider = gir("lider", alan)
    o = lider.get("/api/otomasyon").json()
    for m in o["bekleyen"]:
        assert m["cagri_id"] is None or lider.get(f"/api/cagri/{m['cagri_id']}").status_code == 200, m
    for c in o["calismalar"]:
        assert c["cagri_id"] is None or lider.get(f"/api/cagri/{c['cagri_id']}").status_code == 200, c["cagri_id"]
    assert all(t.get("birim_id") in (None, _bt()) for t in o["toplu"])
    assert lider.get(f"/api/otomasyon/{rapor}").status_code == 403
    # Ortak demodaki #903 (Depo Sistemleri) mesajı: yönetici görür, lider görmez
    baska = [m for m in y.get("/api/otomasyon").json()["bekleyen"] if m["cagri_id"] and _cagri_birimi(m["cagri_id"]) not in (None, _bt())]
    assert baska, "demo verisinde başka ekibin bekleyen mesajı olmalı"
    assert not {m["id"] for m in baska} & {m["id"] for m in o["bekleyen"]}


def test_lider_baska_ekibin_onay_mesajina_cevap_veremez(gir):
    disari = api.con.execute("SELECT c.id FROM cagri c JOIN kategori k ON k.id=c.kategori_id WHERE k.birim_id<>? "
                             "AND c.kaynak='usta' AND c.durum='acik' LIMIT 1", (_bt(),)).fetchone()[0]
    mid = api.con.execute("INSERT INTO mesaj(cagri_id,kime,rol,tur,metin,secenekler,serbest,zaman) "
                          "VALUES(?,'Birim yöneticisi','yonetici','onay','Onay?','[\"Onayla\",\"Reddet\"]',0,'2026-12-18T10:00')",
                          (disari,)).lastrowid
    api.con.commit()
    try:
        lider = gir("lider")
        r = lider.post(f"/api/mesaj/{mid}/cevap", json={"cevap": "Onayla"})
        assert r.status_code == 403, r.text
    finally:
        api.con.execute("DELETE FROM mesaj WHERE id=?", (mid,))
        api.con.commit()


def _ic_bilgi_yok(d):
    y = d.get("yol") or {}
    assert "cagrilar" not in y, "başkalarının çağrı metni"
    for g in y.get("yollar") or []:
        assert not {"ornek", "kisiler"} & set(g), g.keys()
    assert not {"siralama", "olasilik", "kisi_id"} & set(d.get("atama") or {}), "modelin kişi sıralaması"


def test_cagri_acan_baskalarinin_cagrisini_oneride_de_gormez(gir):
    t = gir("talep")
    metin = "El terminali ağa bağlanmıyor, Wi-Fi simgesi yok"
    o = t.post("/api/cagri/oneri", json={"metin": metin})
    assert o.status_code == 200 and o.json()["yol"]["yollar"], o.text
    _ic_bilgi_yok(o.json())
    _ic_bilgi_yok(t.post("/api/cagri/onizle", json={"metin": metin, "kategori_id": 1}).json())
    c = t.post("/api/cagri", json={"metin": metin, "aciliyet": 2})
    assert c.status_code == 200, c.text
    _ic_bilgi_yok(c.json())
    assert not {"cihaz_gecmisi", "toplu_olay", "oneri", "koordinator"} & set(c.json()), "çağrı ayrıntısıyla aynı kural"
    # Destek ekibi iç bilgiyi görmeye devam eder
    u = gir("uzman")
    assert "cagrilar" in u.post("/api/cagri/oneri", json={"metin": metin}).json()["yol"]


@pytest.fixture()
def yerel(gir):
    """Kendi verisiyle kurulum: şifreyle girilen talep ve yönetici."""
    from emanet import yetki
    meta_yaz(api.con, "mod", "yerel")
    for ad, rol, birim in (("ot.talep", "talep", "Sevkiyat"), ("ot.yonetici", "yonetici", None)):
        api.con.execute("INSERT INTO kullanici(kullanici_adi, ad, rol, acan_birim, sifre) VALUES(?,?,?,?,?)",
                        (ad, "Ön Test " + rol, rol, birim, yetki.sifre_ozeti("uzun-bir-sifre-1")))
    api.con.commit()

    def _gir(ad):
        c = TestClient(api.app, base_url="https://testserver")
        assert c.post("/api/oturum", json={"islem": "giris", "kullanici_adi": ad, "sifre": "uzun-bir-sifre-1"}).status_code == 200
        return c
    try:
        yield _gir
    finally:
        api.con.execute("DELETE FROM kullanici WHERE kullanici_adi LIKE 'ot.%'")
        api.con.execute("DELETE FROM meta WHERE anahtar='mod'")
        api.con.commit()


def test_yerel_veride_ornekler_kendi_cagrisindan_ve_demo_dugmeleri_kapali(yerel):
    t = yerel("ot.talep")
    ornek = t.get("/api/tanimlar").json()["ornek_metinler"]
    baskalari = {r[0][:90] for r in api.con.execute("SELECT metin FROM cagri WHERE kaynak='usta'")}
    assert not set(ornek) & baskalari, "çağrı açan başkalarının çağrı metnini örnek olarak görmez"
    y = yerel("ot.yonetici")
    assert y.get("/api/tanimlar").json()["ornek_metinler"], "yönetici örnekleri görür"
    once = api.con.execute("SELECT COUNT(*) FROM cagri").fetchone()[0]
    for yol, govde in (("/api/gecis/simule", {}), ("/api/personel/simule", {}), ("/api/plan/simule", {}),
                       ("/api/otomasyon/senaryo", {"ad": "sifre"})):
        r = y.post(yol, json=govde)
        assert r.status_code == 400 and "Demo" in r.json()["detail"], (yol, r.text)
    assert api.con.execute("SELECT COUNT(*) FROM cagri").fetchone()[0] == once, "gerçek veriye sahte çağrı yazılmaz"


def test_ayrilan_kisiye_atama_ve_izin_yazilmaz(gir):
    y = gir("yonetici")
    bt = _bt()
    kisi = api.con.execute("SELECT id FROM kisi WHERE birim_id=? AND aktif=1 AND koordinator=0 AND id NOT IN "
                           "(SELECT kisi_id FROM kullanici WHERE kisi_id IS NOT NULL) ORDER BY id DESC LIMIT 1", (bt,)).fetchone()[0]
    assert y.post(f"/api/personel/{kisi}/ayrildi", json={"tarih": "2026-12-18"}).status_code == 200
    cagri = y.get("/api/cagri?durum=acik&limit=5").json()[0]["id"]
    r = y.post(f"/api/cagri/{cagri}/yeniden-ata", json={"kisi_id": kisi})
    assert r.status_code == 400, r.text
    assert y.post(f"/api/cagri/{cagri}/yeniden-ata", json={"kisi_id": 987654}).status_code == 400
    r = y.post("/api/izin/kaydet", json={"kisi_id": kisi, "baslangic": "2026-12-28", "bitis": "2026-12-29"})
    assert r.status_code == 400, r.text


def test_cok_buyuk_sayi_500_vermez(gir):
    y = gir("yonetici")
    for yol in ("/api/cagri/9223372036854775808", "/api/cagri/form/9223372036854775808",
                "/api/cagri?kisi_id=9223372036854775808", "/api/tek-kisiye-kalanlar?gun_sayisi=9223372036854775808"):
        assert y.get(yol).status_code in (400, 404, 422), yol


def test_kurum_kurulumunda_sifirlama_oturum_ister(monkeypatch):
    monkeypatch.setattr(api, "ZIYARETCI_ACIK", False)
    monkeypatch.setattr(api, "_KURUM", True)
    monkeypatch.delenv("EMANET_DEMO_VARSAYILAN_ROL", raising=False)
    imi = api.meta_al(api.con, "uretim_tarihi"), api.con.execute("SELECT COUNT(*) FROM cagri").fetchone()[0]
    c = TestClient(api.app, base_url="https://testserver")
    assert c.post("/api/sifirla").status_code == 401, "oturumsuz biri kurumun verisini sıfırlayamaz"
    assert (api.meta_al(api.con, "uretim_tarihi"), api.con.execute("SELECT COUNT(*) FROM cagri").fetchone()[0]) == imi


def test_lider_bugun_ekraninda_baska_ekibin_kisisini_gormez(gir):
    """Bugün ekranı (/api/ozet): en riskli konular ve dikkat listesi başka ekibin konusunu ve kişisini adıyla
    değerlendiriyordu ("ERP entegrasyon hatası: çağrıların %100'ünü … çözüyor, yedeği yok")."""
    bt = _bt()
    baska_konu = {r[0] for r in api.con.execute("SELECT ad FROM kategori WHERE birim_id<>?", (bt,))}
    baska_kisi = {r[0] for r in api.con.execute("SELECT ad FROM kisi WHERE birim_id<>?", (bt,))}
    y = gir("yonetici").get("/api/ozet").json()
    assert {r["ad"] for r in y["en_riskli"]} & baska_konu, "yönetici bütün ekipleri görür"
    assert any(any(a in m["metin"] for a in baska_kisi) for m in y["dikkat"]), "demo verisinde başka ekipten kişi uyarısı olmalı"
    lider = gir("lider")
    o = lider.get("/api/ozet").json()
    assert not {r["ad"] for r in o["en_riskli"]} & baska_konu, o["en_riskli"]
    for m in o["dikkat"]:
        assert not [a for a in baska_kisi if a in m["metin"]], m["metin"]
    assert o["emanet"] == y["emanet"], "şirket toplamları yerinde kalır"
    d = lider.get("/api/degisim").json()
    assert all(r["birim"] == "BT Destek" for r in d["ayrilanlar"])
    assert all(g["birim_id"] == bt for g in d["gecisler"])


def test_cagri_destek_ekibi_disindaki_kisiye_verilmez(gir):
    """Müdür kararı ve yeniden atama: ekrandaki seçim destek ekipleriyle sınırlı, istekle bakım teknisyenine veriliyordu."""
    y = gir("yonetici")
    bakim = api.con.execute("SELECT p.id FROM kisi p JOIN birim b ON b.id=p.birim_id WHERE b.ad='Bakım' AND p.aktif=1 "
                            "AND p.koordinator=0 LIMIT 1").fetchone()[0]
    cagri = y.get("/api/cagri?durum=acik&limit=5").json()[0]["id"]
    assert y.post(f"/api/cagri/{cagri}/yeniden-ata", json={"kisi_id": bakim}).status_code == 400
    assert y.post(f"/api/cagri/{cagri}/mudur-karari", json={"kisi_id": bakim}).status_code == 400
