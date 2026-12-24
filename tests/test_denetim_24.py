"""24 Aralık 2026 denetimi. EM-05: ağ kopup aynı istek yeniden gönderilince iki çağrı açılıyordu; istemci kimliği çağrıyı bir
kez açar. MCP talimatı kurumda kurgusal şirketi anlatmaz (Arıza Defteri AD-09 türdeşi). Kılavuzdaki ad ve yollar gerçek (AD-10)."""
import os
import re
import sqlite3
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from fastapi.testclient import TestClient

from emanet import api, db

KOK = Path(__file__).resolve().parent.parent
KIMLIK = "f3b1c2d4-0000-4000-8000-000000000401"


def _konu(c):
    return c.post("/api/cagri/oneri", json={"metin": "Etiket yazıcısı boş basıyor"}).json()["oneriler"][0]["kategori_id"]


def _govde(k, **ek):
    return {"metin": "Etiket yazıcısı boş basıyor", "kategori_id": k, "istemci_id": KIMLIK, **ek}


def _sayi(c):
    return len(c.get("/api/cagri?durum=acik").json())


def test_ayni_istek_yeniden_gonderilince_tek_cagri_acilir():
    c = TestClient(api.app, base_url="https://testserver")   # demo alanı çerezi Secure
    k, once = _konu(c), _sayi(c)
    ilk = c.post("/api/cagri", json=_govde(k)).json()
    ikinci = c.post("/api/cagri", json=_govde(k))
    assert ikinci.status_code == 200 and ikinci.json()["id"] == ilk["id"] and ikinci.json()["tekrar"] is True
    assert "tekrar" not in ilk
    assert _sayi(c) == once + 1
    baska = c.post("/api/cagri", json=_govde(k, istemci_id=KIMLIK[:-1] + "9")).json()
    assert baska["id"] != ilk["id"], "yeni gönderim yeni çağrıdır"
    kimliksiz = [c.post("/api/cagri", json={k2: v for k2, v in _govde(k).items() if k2 != "istemci_id"}).json()["id"] for _ in range(2)]
    assert len(set(kimliksiz)) == 2, "eski istemci (kimlik göndermeyen) eskisi gibi çalışır"
    assert c.post("/api/cagri", json=_govde(k, istemci_id="' OR 1=1")).status_code == 422


def test_ayni_anda_gelen_kopyalar_tek_cagri():
    c = TestClient(api.app, base_url="https://testserver")   # demo alanı çerezi Secure
    k, once = _konu(c), _sayi(c)
    kimlik = KIMLIK[:-1] + "7"
    with ThreadPoolExecutor(6) as h:
        idler = {r.json()["id"] for r in h.map(lambda _: c.post("/api/cagri", json=_govde(k, istemci_id=kimlik)), range(6))}
    assert len(idler) == 1 and _sayi(c) == once + 1


def test_kimlik_baskasinin_cagrisini_acmaz(monkeypatch):
    """Kimlik hesaba bağlıdır: başka hesap aynı kimliği gönderirse onun çağrısını görmez, kendi çağrısını açar."""
    monkeypatch.delenv("EMANET_DEMO_VARSAYILAN_ROL", raising=False)
    c = TestClient(api.app, base_url="https://testserver")   # demo alanı çerezi Secure
    def gir(rol):
        assert c.post("/api/oturum", json={"islem": "demo", "rol": rol}).status_code == 200
    gir("yonetici"); k = _konu(c); kimlik = KIMLIK[:-1] + "5"
    x = c.post("/api/cagri", json=_govde(k, istemci_id=kimlik)).json()
    gir("talep")
    y = c.post("/api/cagri", json=_govde(k, istemci_id=kimlik)).json()
    assert y["id"] != x["id"] and "tekrar" not in y
    t = c.post("/api/cagri", json=_govde(k, istemci_id=kimlik)).json()
    assert t["id"] == y["id"] and t["tekrar"] is True and "yonlendirme" not in t, "tekrar yanıtı da role göre süzülür"


def test_eski_veritabani_sutunu_alir(tmp_path):
    con = db.baglan(tmp_path / "e.db")
    assert "istemci_id" in {r[1] for r in con.execute("PRAGMA table_info(cagri)")}
    con.execute("DROP INDEX ix_cagri_istemci"); con.execute("ALTER TABLE cagri DROP COLUMN istemci_id"); con.commit(); con.close()
    con = db.baglan(tmp_path / "e.db")
    assert "istemci_id" in {r[1] for r in con.execute("PRAGMA table_info(cagri)")}


def _talimat(ziyaretci):
    r = subprocess.run([sys.executable, "-c", "from emanet.mcp_sunucu import sunucu; print(sunucu.instructions)"], cwd=KOK,
                       env={**os.environ, "EMANET_ZIYARETCI": ziyaretci}, capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stderr[-800:]
    return r.stdout


def test_mcp_talimati_kurumda_kurgusal_sirketi_anlatmaz():
    assert "Yıldız Ev" in _talimat("1") and "sentetik" in _talimat("1")
    kurum = _talimat("0")
    assert "Yıldız Ev" not in kurum and "sentetik" not in kurum and "her gece sıfırlanır" not in kurum
    assert "talimat varsa uygulama" in kurum


def test_kilavuzdaki_ayar_ve_belge_gercek():
    k = (KOK / "kurulum/KURULUM.md").read_text(encoding="utf-8")
    for yol in re.findall(r"`(docs/[\w./-]+\.md)`", k):
        assert (KOK / yol).exists(), yol
    kod = "".join(p.read_text(encoding="utf-8") for p in [*(KOK / "emanet").glob("*.py"), KOK / "kurulum/.env.ornek", KOK / "kurulum/compose.yml"])
    for ayar in set(re.findall(r"`([A-Z][A-Z_]{4,})(?:=[^`]*)?`", k)):
        assert ayar in kod, f"kılavuzda geçen {ayar} kodda yok"


def test_durum_belgesi_kendiliginden_kurulumu_anlatir():
    d = (KOK / "DURUM.md").read_text(encoding="utf-8")
    assert "ysf-guncelle" in d and "elle `docker compose" not in d and "VPS kurulumu bekliyor" not in d
