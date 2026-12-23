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
    assert b["kim"] is None and b["kip"] == "demo" and [r["rol"] for r in b["roller"]] == ["talep", "sef", "uzman", "lider", "yonetici"]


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


def test_lider_baska_ekibin_izin_ve_raporunu_gormez(gir):
    """Ek tur (19 Aralık 2026): lider "tek kişiye kalanlar" ve tanımlar ucunda bütün depoların izin ve rapor kayıtlarını
    (kim, hangi tarihler, izin mi rapor mu) görüyordu; satırlarda kişi/ekip numarası olmadığı için ekip süzgeci işlemiyordu."""
    from datetime import date, timedelta
    bt = _bt()
    baska = api.con.execute("SELECT id FROM kisi WHERE birim_id<>? AND aktif=1 ORDER BY id LIMIT 1", (bt,)).fetchone()[0]
    ekipten = api.con.execute("SELECT id FROM kisi WHERE birim_id=? AND aktif=1 ORDER BY id DESC LIMIT 1", (bt,)).fetchone()[0]
    bugun, sonra = date.today().isoformat(), (date.today() + timedelta(days=3)).isoformat()
    for kid in (baska, ekipten):
        api.con.execute("INSERT INTO musaitlik(kisi_id, baslangic, bitis, tur) VALUES(?,?,?,'rapor')", (kid, bugun, sonra))
    api.con.commit()
    try:
        adlar = {kid: api.con.execute("SELECT ad FROM kisi WHERE id=?", (kid,)).fetchone()[0] for kid in (baska, ekipten)}
        c, _ = gir("lider")
        tek = c.get("/api/tek-kisiye-kalanlar?gun_sayisi=59").json()
        gorulen = {i["ad"] for i in tek["izinliler"]}
        assert adlar[baska] not in gorulen and adlar[ekipten] in gorulen, gorulen
        assert {k["birim"] for k in tek["konular"]} <= {"BT Destek"}, tek["konular"]
        t = c.get("/api/tanimlar").json()
        assert adlar[baska] not in {i["ad"] for i in t["izinliler"]}, t["izinliler"]
        assert str(baska) not in t["izinli_bugun"] and str(ekipten) in t["izinli_bugun"], t["izinli_bugun"]
        y, _ = gir("yonetici")
        assert adlar[baska] in {i["ad"] for i in y.get("/api/tek-kisiye-kalanlar?gun_sayisi=58").json()["izinliler"]}
    finally:
        api.con.execute("DELETE FROM musaitlik WHERE tur='rapor' AND baslangic=? AND bitis=? AND kisi_id IN (?,?)", (bugun, sonra, baska, ekipten))
        api.con.commit()


def test_lider_risk_seyrinde_yalniz_ekibinin_konularini_izler(gir):
    """Ek tur (19 Aralık 2026): risk haritası lidere ekibiyle süzülüyordu, risk seyrinin "izlenen konular" listesi ise
    bütün ekiplerin en riskli konularını gösteriyordu (satırda ekip numarası yoktu)."""
    c, _ = gir("lider")
    izlenen = c.get("/api/risk/seyri").json()["izlenen"]
    bt = _bt()
    assert all(i.get("birim_id") == bt for i in izlenen), izlenen
    y, _ = gir("yonetici")
    assert any(i.get("birim_id") != bt for i in y.get("/api/risk/seyri").json()["izlenen"])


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
    assert d.post("/api/sifrem", json={"eski": "cok-uzun-sifre", "yeni": "cok-uzun-sifre-yeni"}).status_code == 200   # yönetici verdi, ilk girişte değişir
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
        "GET /api/cagri", "GET /api/cagri/{cagri_id}", "POST /api/mesaj/{mesaj_id}/cevap",
        "GET /api/onaylarim",   # onaylarım: bölüm şefine ve (şefin kendi talebi, şefsiz bölüm) yöneticiye dolu (18 Aralık 2026)
        "POST /api/sifrem",     # herkes yalnız kendi şifresini değiştirir (24 Aralık 2026)
        "GET /api/cihaz/{no}"]), talep   # çağrı formundaki cihaz numarası: talep yalnız kayıt ve sayılar (19 Aralık 2026)


MCP_BETIK = r'''
import json
from fastapi.testclient import TestClient
from emanet.api import app
from emanet import api
B = {"accept": "application/json, text/event-stream", "MCP-Protocol-Version": "2025-06-18"}
def cagir(c, anahtar, ad, arg, ek=None):
    h = {**B, **({"authorization": "Bearer " + anahtar} if anahtar else {}), **(ek or {})}
    r = c.post("/mcp", headers=h, json={"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": {"name": ad, "arguments": arg}}).json()["result"]
    if r.get("isError"):
        return {"hata": r["content"][0]["text"]}
    r = r.get("structuredContent", r)
    return r["result"] if isinstance(r, dict) and set(r) == {"result"} else r
s = {}
with TestClient(app) as c:
    talep = api.con.execute("SELECT ad FROM kullanici WHERE kullanici_adi='talep'").fetchone()[0]
    bt = api.con.execute("SELECT id FROM birim WHERE ad='BT Destek'").fetchone()[0]
    l = cagir(c, "A" * 30, "cagrilari_listele", {"durum": "hepsi", "limit": 200})
    s["talep_liste"] = [x["acan_kisi"] for x in l]
    s["talep_adi"] = talep
    s["talep_risk"] = cagir(c, "A" * 30, "risk_haritasi", {})
    s["sahte_baslik"] = cagir(c, "A" * 30, "risk_haritasi", {}, {"x-emanet-kim": "yonetici"})
    yeni = cagir(c, "A" * 30, "cagri_ac", {"metin": "El terminali ağa bağlanmıyor", "konu": "El terminali", "acan_kisi": "Başka Biri"})
    s["talep_ac"] = yeni.get("cagri", {}).get("id")
    s["talep_ac_kim"] = api.con.execute("SELECT acan_kisi FROM cagri WHERE id=?", (s["talep_ac"] or -1,)).fetchone()
    s["talep_ac_kim"] = s["talep_ac_kim"][0] if s["talep_ac_kim"] else None
    r = cagir(c, "L" * 30, "risk_haritasi", {})
    s["lider_birimler"] = sorted({x["birim_id"] for x in r["konular"]})
    s["bt"] = bt
    baska = api.con.execute("SELECT id FROM kisi WHERE birim_id<>? AND aktif=1 LIMIT 1", (bt,)).fetchone()[0]
    s["lider_baska_kisi"] = cagir(c, "L" * 30, "ya_giderse", {"kisi": str(baska)})
    birimi = lambda mid: (api.con.execute("SELECT k.birim_id FROM mesaj m JOIN cagri c ON c.id=m.cagri_id JOIN kategori k "
                                          "ON k.id=c.kategori_id WHERE m.id=?", (mid,)).fetchone() or [None])[0]
    s["lider_oto_birim"] = sorted({birimi(m["id"]) for m in cagir(c, "L" * 30, "otomasyon_durumu", {})["bekleyen_mesajlar"]} - {None})
    s["yonetici_oto_birim"] = sorted({birimi(m["id"]) for m in cagir(c, "Y" * 30, "otomasyon_durumu", {})["bekleyen_mesajlar"]} - {None})
    s["talep_siralama"] = yeni.get("atama", {}).get("model_siralamasi")
    s["eski_anahtar"] = len(cagir(c, "Y" * 30, "risk_haritasi", {}).get("konular", []))
    s["tum_birimler"] = len({x["birim_id"] for x in cagir(c, "Y" * 30, "risk_haritasi", {})["konular"]})
print(json.dumps(s, ensure_ascii=False, default=str))
'''


def test_mcp_anahtari_kullanicinin_roluyle_calisir(tmp_path):
    """Anahtar bir kullanıcıya bağlanır: Claude o kişinin göreceği kadarını görür. Sahte kimlik başlığı yok sayılır."""
    import json
    import os
    import subprocess
    import sys
    env = {**os.environ, "EMANET_DB": str(tmp_path / "m.db"), "EMANET_GUVENLI_CEREZ": "0", "EMANET_MCP": "1",
           "EMANET_MCP_ANAHTARLARI": f"talep:{'A' * 30},lider:{'L' * 30},{'Y' * 30}"}
    env.pop("EMANET_MCP_HERKESE", None)
    r = subprocess.run([sys.executable, "-c", MCP_BETIK], env=env, capture_output=True, text=True)
    assert r.returncode == 0, r.stderr[-2500:]
    s = json.loads(r.stdout.strip().splitlines()[-1])
    assert s["talep_liste"] and set(s["talep_liste"]) == {s["talep_adi"]}, "çağrı açan MCP'de de yalnız kendi çağrılarını görür"
    assert "hata" in s["talep_risk"] and "hata" in s["sahte_baslik"], "risk haritası çağrı açana kapalı; başlıkla aşılamaz"
    assert s["talep_ac"] and s["talep_ac_kim"] == s["talep_adi"], "başkası adına çağrı açılamaz"
    assert s["lider_birimler"] == [s["bt"]] and "hata" in s["lider_baska_kisi"], "lider yalnız kendi ekibini görür"
    assert s["tum_birimler"] > 1 and s["eski_anahtar"] > 0, "kullanıcısız (eski biçim) anahtar yönetici yetkisindedir"
    # Ön test (18 Aralık 2026): lider MCP'de başka ekibin bekleyen otomasyon mesajını okuyordu
    assert set(s["yonetici_oto_birim"]) - {s["bt"]}, "demo verisinde başka ekibin bekleyen mesajı olmalı"
    assert set(s["lider_oto_birim"]) <= {s["bt"]}, "lider MCP'de yalnız ekibinin otomasyon mesajlarını görür"
    assert s["talep_siralama"] == [], "çağrı açan modelin kişi sıralamasını MCP'de de görmez"


def test_depo_ayrimi_ve_ayrilan_hesap(gir):
    """Depo verilen lider yalnız o deponun çağrılarını görür; ayrılan kişinin hesabı kapanır; son yönetici kapatılamaz."""
    c, _ = gir("yonetici")
    bt = _bt()
    lider = api.con.execute("SELECT id, lokasyon_id FROM kisi WHERE birim_id=? AND lokasyon_id IS NOT NULL AND aktif=1 AND id NOT IN "
                            "(SELECT kisi_id FROM kullanici WHERE kisi_id IS NOT NULL) LIMIT 1", (bt,)).fetchone()
    assert c.post("/api/kullanicilar", json={"kullanici_adi": "gebze.lider", "ad": "Gebze Lideri", "rol": "lider",
                                             "kisi_id": lider["id"], "birim_id": bt, "lokasyon_id": lider["lokasyon_id"],
                                             "sifre": "cok-uzun-sifre-2"}).status_code == 200
    d = TestClient(api.app, base_url="https://testserver")
    d.cookies.set("emanet_z", c.cookies.get("emanet_z"))
    assert d.post("/api/oturum", json={"islem": "giris", "kullanici_adi": "gebze.lider", "sifre": "cok-uzun-sifre-2"}).status_code == 200
    assert d.post("/api/sifrem", json={"eski": "cok-uzun-sifre-2", "yeni": "cok-uzun-sifre-2-yeni"}).status_code == 200   # yönetici verdi, ilk girişte değişir
    gorulen = {x["id"] for x in _cagrilar(d)}
    disari = api.con.execute("SELECT c.id FROM cagri c JOIN kategori g ON g.id=c.kategori_id WHERE g.birim_id=? AND "
                             "c.kaynak='usta' AND c.lokasyon_id IS NOT NULL AND c.lokasyon_id<>? AND "
                             "COALESCE(c.atanan_kisi_id, -1)<>? LIMIT 1", (bt, lider["lokasyon_id"], lider["id"])).fetchone()[0]
    assert disari not in gorulen and d.get(f"/api/cagri/{disari}").status_code == 403, "başka deponun çağrısı görünmez"
    # Ayrılan kişinin hesabı kapanır, açık oturumu düşer
    assert c.post(f"/api/personel/{lider['id']}/ayrildi", json={}).json()["hesap_kapandi"] == 1
    assert d.get("/api/cagri").status_code == 401
    # Son yönetici kendini de başkasını da kapatamaz (kurum kurulumunda yönetimsiz kalınmasın)
    c.post("/api/kullanicilar", json={"kullanici_adi": "tek.yonetici", "ad": "Tek", "rol": "yonetici", "sifre": "cok-uzun-sifre-3"})
    r = c.post("/api/kullanicilar", json={"kullanici_adi": "tek.yonetici", "ad": "Tek", "rol": "talep", "acan_birim": "Sevkiyat"})
    assert r.status_code == 400 and "Son yönetici" in r.json()["detail"]
    # Her yetki değişikliği kayda geçer: kim, kime, ne; şifrenin kendisi yazılmaz
    g = c.get("/api/kullanicilar/gecmis").json()
    islem = {(x["hedef"], x["islem"]) for x in g}
    assert ("gebze.lider", "eklendi") in islem and ("gebze.lider", "ayrildi") in islem and ("tek.yonetici", "eklendi") in islem
    ekle = next(x for x in g if x["hedef"] == "gebze.lider" and x["islem"] == "eklendi")
    assert ekle["yapan"] == "yonetici" and "Ekip lideri" in ekle["ayrinti"] and "cok-uzun" not in str(g)
    c.post("/api/kullanicilar", json={"kullanici_adi": "tek.yonetici", "ad": "Tek", "rol": "yonetici", "sifre": "yeni-uzun-sifre-4"})
    assert c.get("/api/kullanicilar/gecmis?limit=1").json()[0]["islem"] == "sifre"
    assert d.get("/api/kullanicilar/gecmis").status_code in (401, 403)


def test_cagri_acan_onizlemede_baskalarinin_cagrisini_almaz(gir):
    c, _ = gir("talep")
    r = c.post("/api/cagri/onizle", json={"metin": "El terminali ağa bağlanmıyor", "acan_birim": "Sevkiyat",
                                          "aciliyet": 2, "kategori_id": 1}).json()
    assert "cagrilar" not in r["yol"] and all(set(y) <= {"adimlar", "kac_kez"} for y in r["yol"]["yollar"])
    assert "siralama" not in r["atama"] and "neden" not in r["atama"]
    assert r["yol"]["yollar"] and r["yol"]["yollar"][0]["adimlar"], "kendin dene adımları kalır"


def test_cikis_yalniz_o_cihazi_kapatir_kopyalanmis_jeton_calismaz(gir):
    """Tur 2 (19 Aralık 2026, kötü niyet testi): oturum jetonu imzalı ve sunucuda tutulmuyor; çıkış yalnız tarayıcıdaki
    çerezi siliyordu. Kopyalanmış (paylaşılan depo bilgisayarı, ağ kaydı) jeton çıkıştan sonra 12 saat çalışıyordu.
    Kullanıcı kararı (19 Aralık 2026, B): oturumlar sunucuda tek tek tutulur, çıkış yalnız o cihazı kapatır. Kişinin
    telefondaki oturumu açık kalır; kopyalanmış jeton çalışmaz. Şifre değişimi bütün oturumları kapatmaya devam eder."""
    c, _ = gir("yonetici")
    assert c.post("/api/kullanicilar", json={"kullanici_adi": "cikis.deneme", "ad": "Çıkış Deneme", "rol": "talep",
                                             "acan_birim": "Sevkiyat", "sifre": "cok-uzun-sifre-3"}).status_code == 200

    ilk = TestClient(api.app, base_url="https://testserver")
    ilk.cookies.set("emanet_z", c.cookies.get("emanet_z"))
    assert ilk.post("/api/oturum", json={"islem": "giris", "kullanici_adi": "cikis.deneme", "sifre": "cok-uzun-sifre-3"}).status_code == 200
    assert ilk.post("/api/sifrem", json={"eski": "cok-uzun-sifre-3", "yeni": "kendi-uzun-sifrem"}).status_code == 200

    def cihaz():
        d = TestClient(api.app, base_url="https://testserver")
        d.cookies.set("emanet_z", c.cookies.get("emanet_z"))
        assert d.post("/api/oturum", json={"islem": "giris", "kullanici_adi": "cikis.deneme",
                                           "sifre": "kendi-uzun-sifrem"}).status_code == 200
        return d

    bilgisayar, telefon = cihaz(), cihaz()
    eski = bilgisayar.cookies.get("emanet_o")
    assert bilgisayar.get("/api/cagri").status_code == 200
    assert bilgisayar.post("/api/oturum", json={"islem": "cikis"}).status_code == 200
    saldirgan = TestClient(api.app, base_url="https://testserver")
    saldirgan.cookies.set("emanet_z", c.cookies.get("emanet_z"))
    saldirgan.cookies.set("emanet_o", eski)
    assert saldirgan.get("/api/cagri").status_code == 401, "çıkıştan sonra kopyalanmış jeton çalışmaz"
    assert telefon.get("/api/cagri").status_code == 200, "çıkış kişinin öteki cihazını kapatmaz"
    # İmzası bozuk ya da başka kişinin oturum kimliğini taşıyan jetonla çıkış başkasının oturumunu kapatamaz
    tel = telefon.cookies.get("emanet_o")
    uid, bitis, surum, sid, _ = tel.split(".")
    sahte = TestClient(api.app, base_url="https://testserver")
    sahte.cookies.set("emanet_o", f"{uid}.{bitis}.{surum}.{sid}.{'0' * 64}")
    assert sahte.post("/api/oturum", json={"islem": "cikis"}).status_code == 200
    assert telefon.get("/api/cagri").status_code == 200, "imzasız jetonla çıkış öteki oturumu kapatmaz"
    # Demo rolünde çıkış başka ziyaretçinin aynı roldeki oturumunu düşürmez
    a, _ = gir("lider")
    b, _ = gir("lider")
    a_eski = a.cookies.get("emanet_o")
    assert a.post("/api/oturum", json={"islem": "cikis"}).status_code == 200
    assert b.get("/api/risk").status_code == 200
    kopya = TestClient(api.app, base_url="https://testserver")
    kopya.cookies.set("emanet_o", a_eski)
    assert kopya.get("/api/risk").status_code == 401, "demo rolünde de kopyalanmış jeton çıkıştan sonra çalışmaz"
