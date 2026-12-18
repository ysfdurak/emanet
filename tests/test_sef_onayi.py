"""Bölüm şefi onayında sistem yöneticisinin iki istisnası (kullanıcının kararı, 18 Aralık 2026).

Yazılım ve yetki taleplerinin onayını çağrıyı açanın bölüm şefi verir. Yalnız iki durumda sistem yöneticisi verir:
  (a) talebi bölüm şefinin kendisi açtıysa,
  (b) bölümde bölüm şefi hesabı yoksa.
Hangi durumda onaylandığı çağrının geçmişine ve onay kartına yazılır. Öteki durumlarda yönetici yine onaylayamaz,
BT lideri hiçbir durumda onaylayamaz. Şef hesabı sonradan açılırsa (b)'deki bekleyen talep şefe düşer.
Her test eski kodda kırmızı görüldü, yenide yeşil.
"""
import pytest
from fastapi.testclient import TestClient

from emanet import api, yetki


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


def _alan(y):
    """Ziyaretçi kopyasını açar ve numarasını döndürür: roller aynı kopyada buluşur."""
    assert y.post("/api/otomasyon/senaryo", json={"ad": "sifre"}).status_code == 200
    return y.cookies.get("emanet_z")


def _yetki_talebi(y, once=None):
    """Yetki talebi açar, gerekçe sorusunu cevaplar; `once(cagri_id)` sorudan önce çalışır. Bekleyen onay mesajını döndürür."""
    d = y.post("/api/otomasyon/senaryo", json={"ad": "yetki"}).json()
    cid = d["cagri_id"]
    if once:
        once(cid)
    soru = next(m for m in d["cagri"]["otomasyon"]["mesajlar"] if m["cevap"] is None)
    assert y.post(f"/api/mesaj/{soru['id']}/cevap", json={"cevap": "Sayım ekibinde vardiya sorumlusuyum"}).status_code == 200
    o = y.get(f"/api/cagri/{cid}").json()["otomasyon"]
    return cid, next(m for m in o["mesajlar"] if m["tur"] == "onay" and m["cevap"] is None)


def _gecmis(y, cid):
    d = y.get(f"/api/cagri/{cid}").json()
    return [o.get("aciklama") or "" for o in d["olaylar"]], d


def test_sef_hesabi_yoksa_onayi_yonetici_verir_ve_gecmise_yazilir(gir):
    y = gir("yonetici")
    alan = _alan(y)
    hedef = api.ziyaretciler.baglanti(alan)
    hedef.execute("UPDATE kullanici SET aktif=0 WHERE bolum_sefi=1")
    hedef.commit()
    try:
        cid, onay = _yetki_talebi(y)
        assert "hesabı yok" in onay["metin"] and "sistem yöneticisi verir" in onay["metin"], onay["metin"]
        assert onay["onaylayan"]["durum"] == "sef_yok" and onay["cevaplayabilir"] is True, onay
        r = gir("lider", alan).post(f"/api/mesaj/{onay['id']}/cevap", json={"cevap": "Onayla"})
        assert r.status_code == 403, r.text
        bekleyen = y.get("/api/onaylarim").json()
        assert [(m["id"], m["onaylayan"]["durum"]) for m in bekleyen] == [(onay["id"], "sef_yok")], bekleyen
        r = y.post(f"/api/mesaj/{onay['id']}/cevap", json={"cevap": "Onayla"})
        assert r.status_code == 200 and r.json()["bilgiler"]["onay"] == "Onayla", r.text
        olaylar, d = _gecmis(y, cid)
        assert "Yönetici onayladı: bölümde şef hesabı yok" in olaylar, olaylar
        kart = next(m for m in d["otomasyon"]["mesajlar"] if m["id"] == onay["id"])
        assert kart["cevap_notu"] == "Yönetici onayladı: bölümde şef hesabı yok", kart
        assert any(g["metin"] == "Yönetici onayladı: bölümde şef hesabı yok" for g in d["otomasyon"]["gunluk"])
        assert y.get("/api/onaylarim").json() == []
    finally:
        hedef.execute("UPDATE kullanici SET aktif=1 WHERE bolum_sefi=1")
        hedef.commit()


def test_sefin_kendi_talebini_yonetici_onaylar_sef_ve_lider_onaylayamaz(gir):
    y = gir("yonetici")
    alan = _alan(y)
    hedef = api.ziyaretciler.baglanti(alan)
    sef = hedef.execute("SELECT id, ad, acan_birim FROM kullanici WHERE kullanici_adi='sef'").fetchone()

    def sef_acti(cid):
        hedef.execute("UPDATE cagri SET acan_kullanici_id=?, acan_kisi=?, acan_birim=? WHERE id=?",
                      (sef["id"], sef["ad"], sef["acan_birim"], cid))
        hedef.commit()
    cid, onay = _yetki_talebi(y, sef_acti)
    assert onay["onaylayan"]["durum"] == "sef_kendi" and onay["cevaplayabilir"] is True, onay
    assert "kendisi açtı" in onay["metin"], onay["metin"]
    s = gir("sef", alan)
    r = s.post(f"/api/mesaj/{onay['id']}/cevap", json={"cevap": "Onayla"})
    assert r.status_code == 403 and "Kendi talebini" in r.json()["detail"], r.text
    assert onay["id"] not in [m["id"] for m in s.get("/api/onaylarim").json()], "şefin onay listesinde kendi talebi olmaz"
    r = gir("lider", alan).post(f"/api/mesaj/{onay['id']}/cevap", json={"cevap": "Onayla"})
    assert r.status_code == 403, r.text
    bekleyen = y.get("/api/onaylarim").json()
    assert [(m["id"], m["onaylayan"]["durum"]) for m in bekleyen] == [(onay["id"], "sef_kendi")], bekleyen
    r = y.post(f"/api/mesaj/{onay['id']}/cevap", json={"cevap": "Reddet"})
    assert r.status_code == 200, r.text
    olaylar, d = _gecmis(y, cid)
    assert "Yönetici reddetti: bölüm şefinin kendi talebi" in olaylar, olaylar
    kart = next(m for m in d["otomasyon"]["mesajlar"] if m["id"] == onay["id"])
    assert kart["cevap"] == "Reddet" and kart["cevap_notu"] == "Yönetici reddetti: bölüm şefinin kendi talebi", kart


def test_normal_durumda_yonetici_onaylayamaz_ve_listesi_bos(gir):
    y = gir("yonetici")
    alan = _alan(y)
    cid, onay = _yetki_talebi(y)
    assert onay["onaylayan"]["durum"] == "sef" and onay["cevaplayabilir"] is False, onay
    r = y.post(f"/api/mesaj/{onay['id']}/cevap", json={"cevap": "Onayla"})
    assert r.status_code == 403 and "bölüm şefi" in r.json()["detail"], r.text
    assert y.get("/api/onaylarim").json() == []
    s = gir("sef", alan)
    r = s.post(f"/api/mesaj/{onay['id']}/cevap", json={"cevap": "Onayla"})
    assert r.status_code == 200, r.text
    olaylar, _ = _gecmis(y, cid)
    assert any(o.startswith("Bölüm şefi onayladı") for o in olaylar), olaylar


def test_sef_hesabi_sonradan_acilinca_bekleyen_onay_sefe_duser(gir):
    y = gir("yonetici")
    alan = _alan(y)
    hedef = api.ziyaretciler.baglanti(alan)
    hedef.execute("UPDATE kullanici SET aktif=0 WHERE bolum_sefi=1")
    hedef.commit()
    try:
        cid, onay = _yetki_talebi(y)
        assert [m["id"] for m in y.get("/api/onaylarim").json()] == [onay["id"]]
        birim = hedef.execute("SELECT acan_birim FROM cagri WHERE id=?", (cid,)).fetchone()[0]
        r = y.post("/api/kullanicilar", json={"kullanici_adi": "yeni.sef", "ad": "Yeni Şef", "rol": "talep",
                                              "acan_birim": birim, "sifre": "cok-uzun-sifre-9", "bolum_sefi": True})
        assert r.status_code == 200, r.text
        assert y.get("/api/onaylarim").json() == [], "şef hesabı açılınca yönetici onayı kalkar"
        r = y.post(f"/api/mesaj/{onay['id']}/cevap", json={"cevap": "Onayla"})
        assert r.status_code == 403 and "bölüm şefi" in r.json()["detail"], r.text
        kart = next(m for m in y.get(f"/api/cagri/{cid}").json()["otomasyon"]["mesajlar"] if m["id"] == onay["id"])
        assert kart["onaylayan"] == dict(birim=birim, ad="Yeni Şef", durum="sef"), kart
        yeni = yetki.kullanici(hedef, hedef.execute("SELECT id FROM kullanici WHERE kullanici_adi='yeni.sef'").fetchone()[0])
        yetki.mesaj_denetle(hedef, yeni, onay["id"])   # yeni şef onaylayabilir
    finally:
        hedef.execute("UPDATE kullanici SET aktif=1 WHERE bolum_sefi=1")
        hedef.commit()


MCP_BETIK = r'''
import json
from fastapi.testclient import TestClient
from emanet.api import app
from emanet import api, otomasyon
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
    con = api.con
    con.execute("UPDATE kullanici SET aktif=0 WHERE bolum_sefi=1")
    con.commit()
    d = otomasyon.senaryo(con, "yetki")
    soru = con.execute("SELECT id FROM mesaj WHERE cagri_id=? AND tur='soru' AND cevap IS NULL", (d["cagri_id"],)).fetchone()[0]
    otomasyon.cevapla(con, soru, "Sayım ekibinde vardiya sorumlusuyum")
    onay = con.execute("SELECT id FROM mesaj WHERE cagri_id=? AND tur='onay' AND cevap IS NULL", (d["cagri_id"],)).fetchone()[0]
    s["onay"] = onay
    s["yonetici_liste"] = cagir(c, "Y" * 30, "otomasyon_durumu", {}).get("yonetici_onayi_bekleyen")
    s["lider_liste"] = cagir(c, "L" * 30, "otomasyon_durumu", {}).get("yonetici_onayi_bekleyen")
    s["lider_cevap"] = cagir(c, "L" * 30, "mesaja_cevap_ver", {"mesaj_id": onay, "cevap": "Onayla"})
    s["yonetici_cevap"] = cagir(c, "Y" * 30, "mesaja_cevap_ver", {"mesaj_id": onay, "cevap": "Onayla"})
    s["not"] = con.execute("SELECT cevap_notu FROM mesaj WHERE id=?", (onay,)).fetchone()[0]
print(json.dumps(s, ensure_ascii=False, default=str))
'''


def test_mcp_yonetici_iki_durumu_gorur_ve_onaylar(tmp_path):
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
    assert [(x["mesaj_id"], x["durum"]) for x in s["yonetici_liste"]] == [(s["onay"], "sef_yok")], s
    assert "bölümde şef hesabı yok" in s["yonetici_liste"][0]["neden"], s
    assert not s["lider_liste"], s
    assert "hata" in s["lider_cevap"], s
    assert "hata" not in s["yonetici_cevap"] and s["not"] == "Yönetici onayladı: bölümde şef hesabı yok", s
