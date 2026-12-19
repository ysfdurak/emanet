"""Ön test kararları (kullanıcı, 18 Aralık 2026). Her test eski kodda kırmızı görüldü, yenide yeşil.

1. Bugün izinli kişiye elle atama ve müdür kararı engellenmez; gerekçe ister, gerekçe çağrının geçmişine yazılır.
2. Yazılım/yetki talebinde birim yöneticisi onayı çağrıyı açanın bölüm şefi hesabına gider; BT lideri ve sistem
   yöneticisi başkası adına onay vermez; şef hesabı yoksa açıkça yazılır. Demo ve kurumda aynı akış.
   (Sonraki karar, 18 Aralık: şefin kendi talebini ve şefi olmayan bölümün talebini sistem yöneticisi onaylar:
   tests/test_sef_onayi.py.)
3. "Zaten bildirildi" kutusu başkasının metnini değil "aynı yerde X dk önce bildirildi, #no" gösterir (API ve MCP).
4. Lider yalnız kendi ekibinin konularında eğitim süresini değiştirir (web ve MCP).
5. Uzman başka ekiplerin eski çağrılarında (eğitim içeriği, cihaz geçmişi, nasıl çözüldü) metin ve çözen yerine çözüm
   adımlarını görür; kendi ekibinde değişmez.
(6. ekran testi her rolde: tests/test_ekran.py; 7. giriş ekranındaki kurulum bağlantısı: tests/test_ekran_yarisi.py)
"""
from datetime import date

import pytest
from fastapi.testclient import TestClient

from emanet import api


@pytest.fixture(scope="module")
def uygulama():
    c = TestClient(api.app, base_url="https://testserver")
    c.get("/api/oturum")
    return c


@pytest.fixture(autouse=True)
def _sayaclar():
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


# ---------------------------------------------------------------- 1. izinli kişiye elle atama

def test_izinli_kisiye_mudur_karari_ve_yeniden_atama_gerekce_ister(gir):
    y = gir("yonetici")
    bugun = date.today().isoformat()
    izinli = api.con.execute(
        "SELECT p.id, p.ad FROM musaitlik m JOIN kisi p ON p.id=m.kisi_id WHERE m.baslangic<=? AND m.bitis>=? AND p.aktif=1 "
        "AND p.koordinator=0 AND p.birim_id IN (SELECT birim_id FROM kategori WHERE kaynak='usta') LIMIT 1",
        (bugun, bugun)).fetchone()
    assert izinli, "demo verisinde bugün izinli bir destek kişisi olmalı"
    cagrilar = [r[0] for r in api.con.execute("SELECT id FROM cagri WHERE kaynak='usta' AND durum='acik' ORDER BY id LIMIT 2")]
    t = y.get("/api/tanimlar").json()
    assert str(izinli["id"]) in t["izinli_bugun"], "müdür kararı seçicisi izinliyi işaretleyebilsin"
    for uc, cid in (("mudur-karari", cagrilar[0]), ("yeniden-ata", cagrilar[1])):
        r = y.post(f"/api/cagri/{cid}/{uc}", json={"kisi_id": izinli["id"]})
        assert r.status_code == 400 and "gerekçe" in r.json()["detail"], (uc, r.text)
        r = y.post(f"/api/cagri/{cid}/{uc}", json={"kisi_id": izinli["id"], "gerekce": "Bu sistemi yalnız o biliyor"})
        assert r.status_code == 200, (uc, r.text)
        olay = [o["aciklama"] or "" for o in r.json()["olaylar"]]
        assert any("Bu sistemi yalnız o biliyor" in o and izinli["ad"] in o for o in olay), olay[-3:]
    assert gir("talep", y.cookies.get("emanet_z")).get("/api/tanimlar").json()["izinli_bugun"] == {}, "izin bilgisi çağrı açana gitmez"


# ---------------------------------------------------------------- 2. bölüm şefi onayı

def _onay_bekleyen(y):
    d = y.post("/api/otomasyon/senaryo", json={"ad": "yetki"}).json()
    cid = d["cagri_id"]
    soru = next(m for m in d["cagri"]["otomasyon"]["mesajlar"] if m["cevap"] is None)
    assert y.post(f"/api/mesaj/{soru['id']}/cevap", json={"cevap": "Sayım ekibinde vardiya sorumlusuyum"}).status_code == 200
    o = y.get(f"/api/cagri/{cid}").json()["otomasyon"]
    return cid, next(m for m in o["mesajlar"] if m["tur"] == "onay" and m["cevap"] is None)


def _alan(y):
    """Ziyaretçi kopyasını açar (ilk yazma isteği) ve numarasını döndürür: roller aynı kopyada buluşur."""
    assert y.post("/api/otomasyon/senaryo", json={"ad": "sifre"}).status_code == 200
    return y.cookies.get("emanet_z")


def test_onayi_yalniz_cagriyi_acanin_bolum_sefi_verir(gir):
    y = gir("yonetici")
    alan = _alan(y)
    cid, onay = _onay_bekleyen(y)
    assert onay["cevaplayabilir"] is False and onay["onaylayan"]["ad"], onay
    for rol in ("yonetici", "lider", "talep", "uzman"):
        c = y if rol == "yonetici" else gir(rol, alan)
        r = c.post(f"/api/mesaj/{onay['id']}/cevap", json={"cevap": "Onayla"})
        # Senaryo çağrıyı şefin bölümünden rastgele birine açtırır; o kişi demo "talep" hesabıysa ret nedeni "kendi talebin"
        # olur (yetki.py). İkisi de doğru ret; önceden test bu durumda yarı yarıya kırmızıydı (CI, 19 Aralık 2026).
        d = r.json()["detail"]
        assert r.status_code == 403 and ("bölüm şefi" in d or (rol == "talep" and "Kendi talebini" in d)), (rol, r.text)
        assert c.get("/api/onaylarim").json() == [], rol
    s = gir("sef", alan)
    bekleyen = s.get("/api/onaylarim").json()
    assert [m["id"] for m in bekleyen] == [onay["id"]] and bekleyen[0]["cevaplayabilir"] is True
    r = s.post(f"/api/mesaj/{onay['id']}/cevap", json={"cevap": "Onayla"})
    # Onaydan sonraki adım demoda %95 tutar (simülasyon); onayın kendisi kaydedilmiş olmalı
    assert r.status_code == 200 and r.json()["bilgiler"]["onay"] == "Onayla", r.text


def test_bolum_sefi_hesabi_yoksa_acikca_yazilir_ve_lider_onay_veremez(gir):
    y = gir("yonetici")
    hedef = api.ziyaretciler.baglanti(_alan(y))
    hedef.execute("UPDATE kullanici SET aktif=0 WHERE bolum_sefi=1")
    hedef.commit()
    try:
        cid, onay = _onay_bekleyen(y)
        assert "hesabı yok" in onay["metin"] and onay["onaylayan"]["ad"] is None, onay
        # Bu durumda onayı sistem yöneticisi verir (tests/test_sef_onayi.py); BT lideri hiçbir durumda veremez
        r = gir("lider", y.cookies.get("emanet_z")).post(f"/api/mesaj/{onay['id']}/cevap", json={"cevap": "Onayla"})
        assert r.status_code == 403 and "hesabı yok" in r.json()["detail"], r.text
    finally:
        hedef.execute("UPDATE kullanici SET aktif=1 WHERE bolum_sefi=1")
        hedef.commit()


def test_bolum_sefi_kendi_talebini_onaylayamaz_ve_isaret_yalniz_cagri_acana(gir):
    y = gir("yonetici")
    r = y.post("/api/kullanicilar", json={"kullanici_adi": "uzman.sef", "ad": "Yanlış", "rol": "uzman", "birim_id": _bt(),
                                          "sifre": "cok-uzun-sifre-9", "bolum_sefi": True})
    assert r.status_code == 400, r.text
    from emanet import yetki
    con = api.con
    sef = yetki.kullanici(con, con.execute("SELECT id FROM kullanici WHERE kullanici_adi='sef'").fetchone()[0])
    cid = con.execute("INSERT INTO cagri(metin,acan_birim,aciliyet,kategori_id,durum,acilis,kaynak,acan_kisi,acan_kullanici_id) "
                      "VALUES('Bana BarTender lazım',?,2,(SELECT MIN(id) FROM kategori WHERE kaynak='usta'),'acik',"
                      "'2026-12-18T10:00','usta',?,?)", (sef["acan_birim"], sef["ad"], sef["id"])).lastrowid
    mid = con.execute("INSERT INTO mesaj(cagri_id,kime,rol,tur,metin,secenekler,serbest,zaman) VALUES(?,?,'yonetici','onay',"
                      "'Onay?','[\"Onayla\",\"Reddet\"]',0,'2026-12-18T10:00')", (cid, sef["ad"])).lastrowid
    try:
        with pytest.raises(PermissionError, match="Kendi talebini"):
            yetki.mesaj_denetle(con, sef, mid)
    finally:
        con.execute("DELETE FROM mesaj WHERE id=?", (mid,))
        con.execute("DELETE FROM cagri WHERE id=?", (cid,))
        con.commit()


# ---------------------------------------------------------------- 3. "zaten bildirildi"

def test_zaten_bildirildi_baskasinin_metnini_gostermez(gir):
    y = gir("yonetici")
    gizli = "Sipariş dalgası açılmıyor, gizli kişisel not 12345"
    kid = y.post("/api/cagri/oneri", json={"metin": gizli}).json()["oneriler"][0]["kategori_id"]
    r = y.post("/api/cagri", json={"metin": gizli, "kategori_id": kid, "yer": "C koridoru", "etki": "yavas",
                                   "kapsam": "ben", "cevaplar": {"dalga": "D-7"}})
    assert r.status_code == 200, r.text
    t = gir("talep", y.cookies.get("emanet_z"))
    f = t.get(f"/api/cagri/form/{kid}?yer=C koridoru").json()
    b = next((x for x in f["benzer"] if x["id"] == r.json()["id"]), None)
    assert b, (r.json()["id"], r.json().get("yer"), f["benzer"])
    assert "metin" not in b and "atanan" not in b and gizli not in str(f), b
    assert b["ozet"] == f"C koridoru: {b['dakika_once']} dk önce bildirildi, #{b['id']}", b


# ---------------------------------------------------------------- 4. lider: yalnız kendi ekibinin konu süresi

def test_lider_yalniz_kendi_ekibinin_konu_suresini_degistirir(gir):
    lider = gir("lider")
    bt = _bt()
    kendi = api.con.execute("SELECT id FROM kategori WHERE birim_id=? AND kaynak='usta' LIMIT 1", (bt,)).fetchone()[0]
    baska = api.con.execute("SELECT id FROM kategori WHERE birim_id<>? AND kaynak='usta' LIMIT 1", (bt,)).fetchone()[0]
    assert lider.post(f"/api/konu-sureleri/{kendi}", json={"kart_saat": 2, "ogrenme_saati": 6}).status_code == 200
    r = lider.post(f"/api/konu-sureleri/{baska}", json={"kart_saat": 2, "ogrenme_saati": 6})
    assert r.status_code == 403, r.text
    satir = {s["kategori_id"]: s for s in lider.get("/api/konu-sureleri").json()}
    assert satir[kendi]["degistirebilir"] and not satir[baska]["degistirebilir"], "ekran düzenlemeyi kapatsın"
    assert gir("yonetici").post(f"/api/konu-sureleri/{baska}", json={"kart_saat": 2, "ogrenme_saati": 6}).status_code == 200


# ---------------------------------------------------------------- 5. uzman: başka ekiplerin eski çağrıları

def test_uzman_baska_ekibin_eski_cagrisinda_yalniz_cozum_adimlarini_gorur(gir):
    u = gir("uzman")
    bt = _bt()
    kendi = api.con.execute("SELECT k.id FROM kategori k WHERE k.birim_id=? AND k.kaynak='usta' AND EXISTS (SELECT 1 FROM "
                            "cagri c WHERE c.kategori_id=k.id AND c.cozum_notu IS NOT NULL) LIMIT 1", (bt,)).fetchone()[0]
    baska = api.con.execute("SELECT k.id FROM kategori k WHERE k.birim_id<>? AND k.kaynak='usta' AND EXISTS (SELECT 1 FROM "
                            "cagri c WHERE c.kategori_id=k.id AND c.cozum_notu IS NOT NULL) LIMIT 1", (bt,)).fetchone()[0]
    ic = u.get(f"/api/egitim-icerigi/{kendi}").json()["yollar"]
    assert ic and all(y.get("belirti") and "cozen" in y for y in ic), "kendi ekibinde değişmez"
    dis = u.get(f"/api/egitim-icerigi/{baska}").json()["yollar"]
    assert dis and all(not {"belirti", "cozen", "cagri_id"} & set(y) and y["adimlar"] and y["baska_ekip"] for y in dis), dis[:1]
    assert gir("lider").get(f"/api/egitim-icerigi/{baska}").json()["yollar"][0].get("belirti"), "lider ve yönetici etkilenmez"
    # Cihaz geçmişi: başka ekibin konusundaki çağrının metni ve çözeni gitmez, çözüm notu kalır
    # (demo verisinde cihaz çağrıları hep BT'nin: başka ekibin konusunda bir cihaz çağrısı eklenir)
    cid = api.con.execute("INSERT INTO cagri(metin,acan_birim,aciliyet,kategori_id,durum,acilis,kapanis,kaynak,cihaz,cozum_notu,"
                          "cozen_kisi_id) VALUES('Gizli: YZ-99 başka ekibin çağrısı','Depolama',2,?,'kapali','2026-12-17T10:00',"
                          "'2026-12-17T11:00','usta','YZ-99','Kuyruğu temizle\nYeniden bas',(SELECT id FROM kisi WHERE birim_id<>? LIMIT 1))",
                          (baska, bt)).lastrowid
    api.con.commit()
    try:
        g = u.get("/api/cihaz/YZ-99").json()["cagrilar"]
        x = next(x for x in g if x.get("baska_ekip"))
        assert not {"metin", "cozen", "id"} & set(x) and x["cozum_notu"].startswith("Kuyruğu temizle"), x
        assert gir("lider").get("/api/cihaz/YZ-99").json()["cagrilar"][0]["metin"].startswith("Gizli"), "lider etkilenmez"
    finally:
        api.con.execute("DELETE FROM cagri WHERE id=?", (cid,))
        api.con.commit()
    # Nasıl çözüldü (öneri/önizleme): başka ekibin benzer çağrısında metin ve çözen yok
    ornek = api.con.execute("SELECT metin FROM cagri WHERE kategori_id=? AND cozum_notu IS NOT NULL LIMIT 1", (baska,)).fetchone()[0]
    o = u.post("/api/cagri/onizle", json={"metin": ornek, "kategori_id": baska}).json()
    cg = o["yol"]["cagrilar"]
    assert cg and all("metin" not in x and "cozen" not in x for x in cg), cg[:1]
    ad = {r[0] for r in api.con.execute("SELECT ad FROM kisi WHERE birim_id<>?", (bt,))}
    assert not any(set(g.get("kisiler") or []) & ad for g in o["yol"]["yollar"]), "başka ekibin çözenleri adıyla gitmez"


# ---------------------------------------------------------------- MCP: aynı kurallar

MCP_BETIK = r'''
import json
from fastapi.testclient import TestClient
from emanet.api import app
from emanet import api
B = {"accept": "application/json, text/event-stream", "MCP-Protocol-Version": "2025-06-18"}
def cagir(c, anahtar, ad, arg):
    h = {**B, "authorization": "Bearer " + anahtar}
    r = c.post("/mcp", headers=h, json={"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": {"name": ad, "arguments": arg}}).json()["result"]
    if r.get("isError"):
        return {"hata": r["content"][0]["text"]}
    r = r.get("structuredContent", r)
    return r["result"] if isinstance(r, dict) and set(r) == {"result"} else r
s = {}
with TestClient(app) as c:
    bt = api.con.execute("SELECT id FROM birim WHERE ad='BT Destek'").fetchone()[0]
    baska = api.con.execute("SELECT ad FROM kategori WHERE birim_id<>? AND kaynak='usta' LIMIT 1", (bt,)).fetchone()[0]
    kendi = api.con.execute("SELECT ad FROM kategori WHERE birim_id=? AND kaynak='usta' LIMIT 1", (bt,)).fetchone()[0]
    s["lider_baska"] = cagir(c, "L" * 30, "konu_suresi_ayarla", {"konu": baska, "kart_saat": 2, "ogretme_saat": 6})
    s["lider_kendi"] = cagir(c, "L" * 30, "konu_suresi_ayarla", {"konu": kendi, "kart_saat": 2, "ogretme_saat": 6})
    s["uzman_egitim"] = cagir(c, "U" * 30, "egitim_icerigi", {"konu": baska})
    s["uzman_nasil"] = cagir(c, "U" * 30, "nasil_cozuldu", {"sorun": "Sipariş dalgası açılmıyor, görev düşmedi"})
    gizli = "Gizli metin: B koridoru yazıcısı kişisel not 98765"
    cagir(c, "Y" * 30, "cagri_ac", {"metin": gizli, "konu": "Etiket yazıcısı", "yer": "B koridoru"})
    s["zaten"] = cagir(c, "A" * 30, "cagri_ac", {"metin": "Etiket yazıcısı basmıyor", "konu": "Etiket yazıcısı", "yer": "B koridoru"}).get("zaten_bildirildi")
    s["gizli"] = gizli
print(json.dumps(s, ensure_ascii=False, default=str))
'''


def test_mcp_ayni_kurallar(tmp_path):
    import json
    import os
    import subprocess
    import sys
    env = {**os.environ, "EMANET_DB": str(tmp_path / "m.db"), "EMANET_GUVENLI_CEREZ": "0", "EMANET_MCP": "1",
           "EMANET_MCP_ANAHTARLARI": f"talep:{'A' * 30},lider:{'L' * 30},uzman:{'U' * 30},yonetici:{'Y' * 30}"}
    env.pop("EMANET_MCP_HERKESE", None)
    r = subprocess.run([sys.executable, "-c", MCP_BETIK], env=env, capture_output=True, text=True)
    assert r.returncode == 0, r.stderr[-2500:]
    s = json.loads(r.stdout.strip().splitlines()[-1])
    assert "hata" in s["lider_baska"] and "hata" not in s["lider_kendi"], s
    assert s["uzman_egitim"]["yollar"] and all("belirti" not in y and "cozen" not in y for y in s["uzman_egitim"]["yollar"])
    assert all("metin" not in x and "cozen" not in x for x in s["uzman_nasil"]["benzer_cagrilar"] if x.get("baska_ekip"))
    assert any(x.get("baska_ekip") for x in s["uzman_nasil"]["benzer_cagrilar"]), s["uzman_nasil"]["benzer_cagrilar"][:2]
    assert s["zaten"] and all(s["gizli"] not in z and "dk önce bildirildi" in z for z in s["zaten"]), s["zaten"]
