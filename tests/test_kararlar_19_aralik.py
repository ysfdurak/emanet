"""19 Aralık 2026 kullanıcı kararları (Tur 2 soruları, Emanet):
- MCP araç listesi rolün açabildiği araçlarla sınırlı (eskiden her anahtar 28 aracın hepsini görüyordu).
- Çalışanın yazdığı serbest metin MCP yanıtında ayrı, işaretli alanda ({"kullanici_metni": …}); çağrı kapatan,
  aktaran ve mesaja cevap veren araçlar yıkıcı işaretli (istemci her çağrıda onay ister).
(Çıkışın yalnız o cihazı kapatması: tests/test_yetki.py › test_cikis_yalniz_o_cihazi_kapatir_kopyalanmis_jeton_calismaz.)"""
import json
import os
import subprocess
import sys

BETIK = r'''
import json
from fastapi.testclient import TestClient
from emanet.api import app
from emanet import api, yetki
B = {"accept": "application/json, text/event-stream", "MCP-Protocol-Version": "2025-06-18"}
def rpc(c, anahtar, metod, params=None, ek=None):
    h = {**B, **({"authorization": "Bearer " + anahtar} if anahtar else {}), **(ek or {})}
    return c.post("/mcp", headers=h, json={"jsonrpc": "2.0", "id": 2, "method": metod, "params": params or {}}).json()
def cagir(c, anahtar, ad, arg):
    r = rpc(c, anahtar, "tools/call", {"name": ad, "arguments": arg})["result"]
    if r.get("isError"):
        return {"hata": r["content"][0]["text"]}
    r = r.get("structuredContent", r)
    return r["result"] if isinstance(r, dict) and set(r) == {"result"} else r
s = {}
with TestClient(app) as c:
    for ad, anahtar in (("talep", "A" * 30), ("uzman", "U" * 30), ("lider", "L" * 30), ("yonetici", "Y" * 30)):
        araclar = rpc(c, anahtar, "tools/list")["result"]["tools"]
        s[ad] = sorted(t["name"] for t in araclar)
        s[ad + "_yikici"] = sorted(t["name"] for t in araclar if (t.get("annotations") or {}).get("destructiveHint"))
    s["roller"] = {a: sorted(r) for a, r in yetki.ARAC_ROLLERI.items()}
    # Sahte kimlik başlığıyla liste genişlemez
    s["sahte"] = sorted(t["name"] for t in rpc(c, "A" * 30, "tools/list", ek={"x-emanet-kim": "yonetici"})["result"]["tools"])
    # Listede olmayan araç çağrıda da kapalı
    s["talep_risk"] = cagir(c, "A" * 30, "risk_haritasi", {})
    # Serbest metin işaretli alanda
    s["liste"] = cagir(c, "Y" * 30, "cagrilari_listele", {"durum": "hepsi", "limit": 3})
    s["nasil"] = cagir(c, "Y" * 30, "nasil_cozuldu", {"sorun": "El terminali ağa bağlanmıyor"})
print(json.dumps(s, ensure_ascii=False, default=str))
'''


def _kos(tmp_path):
    env = {**os.environ, "EMANET_DB": str(tmp_path / "m.db"), "EMANET_GUVENLI_CEREZ": "0", "EMANET_MCP": "1",
           "EMANET_MCP_ANAHTARLARI": f"talep:{'A' * 30},uzman:{'U' * 30},lider:{'L' * 30},yonetici:{'Y' * 30}"}
    env.pop("EMANET_MCP_HERKESE", None)
    r = subprocess.run([sys.executable, "-c", BETIK], env=env, capture_output=True, text=True)
    assert r.returncode == 0, r.stderr[-2500:]
    return json.loads(r.stdout.strip().splitlines()[-1])


def test_mcp_listesi_rolle_sinirli_metin_isaretli_yikicilar_onayli(tmp_path):
    s = _kos(tmp_path)
    roller = {"talep": "talep", "uzman": "uzman", "lider": "lider", "yonetici": "yonetici"}
    for ad, rol in roller.items():
        beklenen = sorted(a for a, r in s["roller"].items() if rol in r)
        assert s[ad] == beklenen, f"{ad} yalnız rolünün açabildiği araçları görür"
    assert "risk_haritasi" not in s["talep"] and "ya_giderse" not in s["talep"], "çağrı açan risk ve kişi araçlarını görmez"
    assert len(s["yonetici"]) == 28 and len(s["talep"]) < 10
    assert s["sahte"] == s["talep"], "kimlik başlığıyla liste genişlemez"
    assert "hata" in s["talep_risk"]
    assert s["yonetici_yikici"] == ["cagri_aktar", "cagriyi_kapat", "mesaja_cevap_ver"]
    assert s["uzman_yikici"] == ["cagri_aktar", "cagriyi_kapat", "mesaja_cevap_ver"]
    assert s["talep_yikici"] == ["mesaja_cevap_ver"]
    assert s["liste"] and all(set(c["metin"]) == {"kullanici_metni"} for c in s["liste"]), "çağrı metni işaretli alanda"
    benzer = s["nasil"]["benzer_cagrilar"]
    assert benzer and all(set(b["metin"]) == {"kullanici_metni"} for b in benzer)
    assert all(isinstance(b.get("kac_kez", 0), int) for b in benzer), "işaret yalnız serbest metne uygulanır"


# --- Eski çağrıları hesaplara bağlama, sonra ad eşleşmesi kapanır (kullanıcı kararı B) -------------------------------
import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from emanet import api  # noqa: E402


@pytest.fixture(scope="module")
def uygulama():
    c = TestClient(api.app, base_url="https://testserver")
    c.get("/api/oturum")
    return c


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
    yield _gir
    api._pencere.clear()
    api.ziyaretciler.ip_sayac.clear()


def _sifreyle(alan, kullanici_adi, sifre):
    c = TestClient(api.app, base_url="https://testserver")
    c.cookies.set("emanet_z", alan)
    r = c.post("/api/oturum", json={"islem": "giris", "kullanici_adi": kullanici_adi, "sifre": sifre})
    assert r.status_code == 200, r.text
    if r.json()["kim"]["sifre_degistir"]:   # şifreyi yönetici verdi: ilk girişte kişi kendi şifresini koyar (24 Aralık 2026)
        assert c.post("/api/sifrem", json={"eski": sifre, "yeni": sifre + "-yeni"}).status_code == 200
    return c


def _idler(c):
    return {x["id"] for x in c.get("/api/cagri?durum=hepsi&limit=500").json()}


def test_eski_cagrilar_bir_kez_hesaba_baglanir_sonra_ad_eslesmesi_kapanir(gir):
    y = gir("yonetici")
    assert y.post("/api/otomasyon/senaryo", json={"ad": "sifre"}).status_code == 200
    alan = y.cookies.get("emanet_z")
    hedef = api.ziyaretciler.baglanti(alan)
    try:
        talep = hedef.execute("SELECT id, ad, acan_birim FROM kullanici WHERE kullanici_adi='talep'").fetchone()
        ad, birim = talep["ad"], talep["acan_birim"]
        cagrilar = [r[0] for r in hedef.execute("SELECT id FROM cagri ORDER BY id LIMIT 3")]
        # Hesaptan önce açılmış (döküm) iki çağrı talep edenin adıyla, biri ayrılmış bir çalışanın adıyla
        for cid, kim in zip(cagrilar, (ad, ad, "Eski Çalışan")):
            hedef.execute("UPDATE cagri SET acan_kullanici_id=NULL, acan_kisi=?, acan_birim=? WHERE id=?", (kim, birim, cid))
        hedef.commit()
        # Aynı bölümde aynı adlı ikinci çalışan: ad eşleşmesiyle ötekinin eski çağrılarını görüyordu (Tur 2 bulgusu)
        assert y.post("/api/kullanicilar", json={"kullanici_adi": "ikiz.calisan", "ad": ad, "rol": "talep",
                                                 "acan_birim": birim, "sifre": "ikiz-uzun-sifre-1"}).status_code == 200
        ikiz = _sifreyle(alan, "ikiz.calisan", "ikiz-uzun-sifre-1")
        assert set(cagrilar[:2]) <= _idler(ikiz), "eski hâl: ad eşleşmesi ikize de gösterir"
        # Ekran ve uç yalnız yöneticiye
        t = gir("talep", alan)
        assert t.get("/api/eslestir").status_code == 403
        assert gir("lider", alan).post("/api/eslestir/kapat").status_code == 403
        liste = y.get("/api/eslestir").json()
        assert liste["ad_eslesmesi"] is True
        grup = next(g for g in liste["gruplar"] if g["ad"] == ad and g["birim"] == birim)
        assert grup["sayi"] >= 2 and grup["aday_sayisi"] == 2 and grup["oneri_id"] is None, "iki aday varsa öneri yok"
        eski = next(g for g in liste["gruplar"] if g["ad"] == "Eski Çalışan")
        assert eski["aday_sayisi"] == 0 and eski["oneri_id"] is None
        # Yalnız açık çağrı açan hesabına bağlanır
        uzman = hedef.execute("SELECT id FROM kullanici WHERE kullanici_adi='uzman'").fetchone()[0]
        r = y.post("/api/eslestir", json={"eslesmeler": [{"ad": ad, "birim": birim, "kullanici_id": uzman}]})
        assert r.status_code == 400
        r = y.post("/api/eslestir", json={"eslesmeler": [{"ad": ad, "birim": birim, "kullanici_id": talep["id"]}]})
        assert r.status_code == 200 and r.json()["baglanan"] >= 2, r.text
        assert set(cagrilar[:2]) <= _idler(t), "bağlanan hesap görür"
        assert not set(cagrilar[:2]) & _idler(ikiz), "aynı adlı öteki çalışan artık görmez"
        assert ikiz.get(f"/api/cagri/{cagrilar[0]}").status_code == 403
        # Bağlanmamış grup ad eşleşmesi kapanana kadar adı tutana görünür, kapanınca kimseye (ekip ve yönetici hariç)
        assert y.post("/api/kullanicilar", json={"kullanici_adi": "eski.calisan", "ad": "Eski Çalışan", "rol": "talep",
                                                 "acan_birim": birim, "sifre": "eski-uzun-sifre-1"}).status_code == 200
        e = _sifreyle(alan, "eski.calisan", "eski-uzun-sifre-1")
        assert cagrilar[2] in _idler(e)
        r = y.post("/api/eslestir/kapat")
        assert r.status_code == 200 and r.json()["ad_eslesmesi"] is False and r.json()["kalan"] >= 1
        assert cagrilar[2] not in _idler(e) and e.get(f"/api/cagri/{cagrilar[2]}").status_code == 403
        assert y.get(f"/api/cagri/{cagrilar[2]}").status_code == 200, "yönetici görmeye devam eder"
        assert set(cagrilar[:2]) <= _idler(t), "bağlanmış çağrılar kapanıştan etkilenmez"
        gecmis = [g["islem"] for g in y.get("/api/kullanicilar/gecmis?limit=20").json()]
        assert "eslestirme" in gecmis and "ad_eslesmesi_kapandi" in gecmis
    finally:
        hedef.execute("DELETE FROM meta WHERE anahtar='ad_eslesmesi'")
        hedef.commit()
