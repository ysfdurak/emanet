"""24 Aralık 2026 denetimi, ikinci tur. Her test düzeltmeden önceki kodda kırmızıydı.
EM-04: Arıza Defteri'nin kayıt dökümü olduğu gibi okunur (tests/veri/ariza_defteri_*.csv: Arıza Defteri 0.8.0'ın gerçek çıktısı).
EM-06: telefonda üst bölüm. EM-07: belgelerdeki ayar adları ve sürüm. EM-08: model ayarı. MCP'de aynı çağrı iki kez açılmaz."""
import http.server
import json
import re
import threading
import warnings
from datetime import datetime, timedelta
from pathlib import Path

import pytest

from emanet import __version__, ice_aktar, mcp_sunucu as m, ogrenme, veri_uret, yerel, yetki
from emanet.db import baglan
from test_ekran_yarisi import adres, sayfa  # noqa: F401  (Chromium yoksa orada atlanır)

KOK = Path(__file__).resolve().parent.parent
TR = (KOK / "tests/veri/ariza_defteri_tr.csv").read_text(encoding="utf-8")
EN = (KOK / "tests/veri/ariza_defteri_en.csv").read_text(encoding="utf-8")


# ------------------------------------------------------------------ EM-04
@pytest.mark.parametrize("metin,konu,kisi", [(TR, "RT-HID Hidrolik kaçak / basınç düşük", "Oğuz Demir"), (EN, "RT-HID Hydraulic leak / low pressure", None)])
def test_ariza_defteri_dokumu_oldugu_gibi_okunur(metin, konu, kisi):
    s, _, bilgi = ice_aktar.oku(metin)
    assert len(s) == 245, "demo dökümündeki 'örnek' kaynağı şablon satırı sanılmaz"
    assert bilgi["atlanan"] == {"arıza sürüyor": 1}
    assert {x["birim"] for x in s} == {"Bakım"}
    son = [x for x in s if x["konu"] == konu][-1]
    assert (son["tarih"], son["sure_dk"]) == (datetime(2026, 12, 11, 12, 8), 308)
    assert kisi is None or son["cozen"] == kisi
    d = ice_aktar.analiz_et(metin)
    assert d["ozet"]["kirmizi"] + d["ozet"]["sari"] > 0 and any("Arıza Defteri" in n for n in d["yukleme"]["notlar"])


def test_ariza_defteri_kisisiz_dokum_nedenini_soyler():
    bas, *satirlar = TR.splitlines()
    kisisiz = "\n".join([bas, *[";".join(h if i not in (4, 5, 13) else "" for i, h in enumerate(x.split(";"))) for x in satirlar]])
    with pytest.raises(ValueError, match="anahtarsız indirilmiş"):
        ice_aktar.oku(kisisiz)


def test_ayni_adli_iki_kisi_ayri_kalir_ad_sutunu_yoksa_kod_okunur():
    bas = "Ekipman;Arıza türü;Başlangıç;Bitiş;Çözen;Kayıt no"
    satir = "FL-01;FL-HID;2026-12-0{0} 08:00;2026-12-0{0} 09:00;{1};G-{0}"
    s, *_ = ice_aktar.oku("\n".join([bas, satir.format(1, "K-A"), satir.format(2, "K-B")]))
    assert [(x["konu"], x["cozen"]) for x in s] == [("FL-HID", "K-A"), ("FL-HID", "K-B")]
    s, *_ = ice_aktar.oku("\n".join([bas + ";Çözen adı", satir.format(1, "K-A") + ";Ali Kaya", satir.format(2, "K-B") + ";Ali Kaya", satir.format(3, "K-C") + ";Can Er"]))
    assert [x["cozen"] for x in s] == ["Ali Kaya (K-A)", "Ali Kaya (K-B)", "Can Er"]


def test_yerel_kurulum_ariza_defterinden_okuma_anahtariyla_okur(monkeypatch):
    istekler = []

    class Defter(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            istekler.append((self.path, self.headers.get("Authorization")))
            if self.path.startswith("/yonlen"):
                self.send_response(302); self.send_header("Location", "/v1/disa/arizalar.csv"); self.end_headers(); return
            self.send_response(200); self.end_headers(); self.wfile.write(TR.encode("utf-8"))

        def log_message(self, *a):
            pass
    s = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Defter)
    threading.Thread(target=s.serve_forever, daemon=True).start()
    kok = f"http://127.0.0.1:{s.server_port}"
    monkeypatch.setenv("EMANET_ARIZA_OKUMA_ANAHTARI", "o" * 40)
    for ad in ("http_proxy", "HTTP_PROXY"):
        monkeypatch.delenv(ad, raising=False)
    assert len(ice_aktar.oku(yerel.ariza_defterinden(kok + "/"))[0]) == 245
    assert istekler == [("/v1/disa/arizalar.csv?gun=180", "Bearer " + "o" * 40)]
    with pytest.raises(ValueError, match="302"):   # anahtar yönlendirilen adrese gitmez
        yerel.ariza_defterinden(kok + "/yonlen")
    s.shutdown(); s.server_close()
    with pytest.raises(ValueError, match="ulaşılamadı"):
        yerel.ariza_defterinden(kok)


# ------------------------------------------------------------------ EM-08
def test_model_kalkacak_ayari_kullanmaz_sonuc_ayni():
    from sklearn.linear_model import LogisticRegression
    con = baglan(":memory:")
    veri_uret.uret(con)
    satirlar = ogrenme._egitim_verisi(con)
    with warnings.catch_warnings():
        warnings.simplefilter("error", FutureWarning)
        yeni = ogrenme.Model(satirlar)
    assert (yeni.konu.alpha, yeni.kisi.alpha) == (1 / 8, 1 / 4)
    with warnings.catch_warnings():   # paket C'yi kaldırınca (1.14) bu karşılaştırma da kalkar
        warnings.simplefilter("ignore", FutureWarning)
        eski = LogisticRegression(C=8.0, max_iter=3000).fit(yeni.X, [s["kategori_id"] for s in satirlar])
    assert abs(eski.predict_proba(yeni.X) - yeni.konu.predict_proba(yeni.X)).max() < 1e-9


# ------------------------------------------------------------------ MCP: aynı çağrı iki kez açılmaz
METIN = "Paketleme hattındaki etiket yazıcısı boş basıyor"


@pytest.fixture
def mcp(monkeypatch):
    con = baglan(":memory:")
    veri_uret.uret(con)
    monkeypatch.setattr(m, "baglanti", lambda: con)
    kim = {"deger": None}
    monkeypatch.setattr(yetki, "kim", lambda: kim["deger"])
    konu = con.execute("SELECT ad FROM kategori WHERE kod='ETIKET_YAZICI'").fetchone()
    konu = konu[0] if konu else None

    def ac(metin=METIN, **k):
        return m.cagri_ac(metin, konu=k.pop("konu", konu), **k)
    ac.con, ac.kim = con, kim
    ac.sayi = lambda: con.execute("SELECT COUNT(*) FROM cagri WHERE kaynak='usta' AND durum!='kapali'").fetchone()[0]
    return ac


def test_mcp_ayni_kisi_ayni_metin_10_dakikada_tek_cagri(mcp):
    once = mcp.sayi()
    ilk = mcp(acan_kisi="Ayşe")
    tekrar = mcp("  paketleme hattındaki ETİKET yazıcısı  boş basıyor ", acan_kisi="Ayşe")
    assert tekrar["tekrar"] is True and tekrar["cagri"]["id"] == ilk["cagri"]["id"] and mcp.sayi() == once + 1
    assert "tekrar" not in ilk
    assert mcp(acan_kisi="Mehmet")["cagri"]["id"] != ilk["cagri"]["id"], "başka kişinin çağrısı ayrıdır"
    assert "tekrar" not in mcp(METIN + ", ikinci yazıcı", acan_kisi="Ayşe")
    eski = (datetime.now() - timedelta(minutes=11)).isoformat(timespec="minutes")
    mcp.con.execute("UPDATE cagri SET acilis=? WHERE id=?", (eski, ilk["cagri"]["id"]))
    assert "tekrar" not in mcp(acan_kisi="Ayşe"), "10 dakikadan sonra yeni çağrıdır"


def test_mcp_kapanan_cagri_tekrar_sayilmaz_farkli_yer_ayri(mcp):
    ilk = mcp(yer="paketleme hattı 1")["cagri"]["id"]
    assert "tekrar" not in mcp(yer="paketleme hattı 2")
    mcp.con.execute("UPDATE cagri SET durum='kapali' WHERE id=?", (ilk,))
    assert "tekrar" not in mcp(yer="paketleme hattı 1")


def test_mcp_idempotency_anahtari(mcp):
    a = mcp(idempotency_key="istek-0001")
    assert mcp(idempotency_key="istek-0001")["cagri"]["id"] == a["cagri"]["id"]
    assert "tekrar" not in mcp(idempotency_key="istek-0002"), "yeni anahtar yeni çağrıdır"
    with pytest.raises(Exception, match="başka bir çağrıda"):
        mcp("El terminali wifi'den düşüyor", idempotency_key="istek-0001")
    with pytest.raises(Exception, match="8-64"):
        mcp(idempotency_key="' OR 1=1")


def test_mcp_anahtar_ve_metin_baskasinin_cagrisini_gostermez(mcp):
    a = mcp(idempotency_key="istek-0009")
    hesap = dict(mcp.con.execute("SELECT * FROM kullanici WHERE rol='talep' AND aktif=1").fetchone())
    mcp.kim["deger"] = hesap
    b = mcp(idempotency_key="istek-0009", acan_kisi="Ayşe")
    assert b["cagri"]["id"] != a["cagri"]["id"] and "tekrar" not in b
    c = mcp("Şifre ekranı açılmıyor, yazıcı da boş basıyor", acan_kisi="Ayşe")
    d = mcp("Şifre ekranı açılmıyor, yazıcı da boş basıyor", acan_kisi="Fatma")
    assert d["tekrar"] and d["cagri"]["id"] == c["cagri"]["id"], "çağrı açan başkası adına açamaz: ad hesaptan gelir"


# ------------------------------------------------------------------ EM-06
@pytest.mark.parametrize("dil", ["tr", "en"])
def test_telefonda_ust_bolum_kisa_menu_calisir(sayfa, adres, dil):  # noqa: F811
    sayfa.set_viewport_size({"width": 360, "height": 640})
    sayfa.goto(f"{adres}?lang={dil}")
    sayfa.wait_for_selector("#nav button[data-alan]")
    assert sayfa.evaluate("document.querySelector('.ust').offsetHeight") <= 110, "ekranın altıda birinden az (önce 191-237 px)"
    assert not sayfa.is_visible("#oturum-cikis") and not sayfa.is_visible("#dil")
    ust = sayfa.evaluate("document.querySelector('#ana').getBoundingClientRect().top")
    sayfa.click("#menu-dugme")
    assert sayfa.get_attribute("#menu-dugme", "aria-expanded") == "true"
    for k in ("#oturum-kim", "#dil", "#oturum-cikis", ".demo"):
        assert sayfa.is_visible(k), k
    assert sayfa.evaluate("document.querySelector('#ana').getBoundingClientRect().top") == ust, "menü içeriği itmez"
    assert sayfa.evaluate("document.documentElement.scrollWidth") <= 360
    assert sayfa.evaluate("[...document.querySelectorAll('#menu-dugme, #dil, #oturum-cikis')].every(e => e.offsetHeight >= 48)")
    sayfa.keyboard.press("Escape")
    assert not sayfa.is_visible("#oturum-cikis")
    sayfa.set_viewport_size({"width": 1280, "height": 800})
    assert sayfa.is_visible("#oturum-cikis") and sayfa.is_visible("#dil") and not sayfa.is_visible("#menu-dugme")


# ------------------------------------------------------------------ EM-07
def test_belgeler_kodla_celismez():
    durum, oku_beni = ((KOK / f).read_text(encoding="utf-8") for f in ("DURUM.md", "README.md"))
    assert re.search(r"\*\*Sürüm\*\* \| (\S+?)\.? ", durum)[1] == __version__ == json.loads((KOK / "server.json").read_text())["version"]
    kapsam = oku_beni.split("## Kapsam dışı")[1].split("##")[0]
    assert "kullanıcı hesap" not in kapsam, "README aynı anda dört rollü girişi anlatıyor"
    kod = "".join(p.read_text(encoding="utf-8") for p in [*(KOK / "emanet").glob("*.py"), *KOK.glob("*compose*.yml"), *(KOK / "deploy").glob("*.yml"),
                                                             *(KOK / "kurulum").glob("*.yml"), *KOK.glob(".env*"), *(KOK / "kurulum").glob(".env*")])
    for belge in ("README.md", "DURUM.md", "deploy/KURULUM.md", "docs/BAGLAYICI_DIZINI.md", "kurulum/KURULUM.md"):
        for ayar in set(re.findall(r"\b(EMANET_[A-Z_]+|APP_URL|MCP_ENABLED)\b", (KOK / belge).read_text(encoding="utf-8"))):
            assert ayar in kod, f"{belge}: {ayar} kodda yok"


# ------------------------------------------------------------------ Açılış (EM-06 düzeltilirken bulundu)
def test_betik_ve_stil_sikistirilmis_gider_api_yaniti_sikistirilmaz():
    """Üst bölüm kısalınca telefonda ilk ekranda asıl liste görünür oldu ve geç geldiği ölçüldü: app.js 283 KB düz gidiyordu."""
    import gzip
    from fastapi.testclient import TestClient
    from emanet import api
    c = TestClient(api.app, base_url="https://testserver")
    for ad in ("app.js", "i18n-en.js", "stil.css"):
        r = c.get("/" + ad, headers={"accept-encoding": "gzip"})
        assert r.headers["content-encoding"] == "gzip" and r.headers["vary"] == "Accept-Encoding", ad
        assert r.content == (KOK / "web" / ad).read_bytes() and int(r.headers["content-length"]) < len(r.content) / 2.5
        duz = c.get("/" + ad, headers={"accept-encoding": "identity"})
        assert "content-encoding" not in duz.headers and duz.content == r.content
    assert "content-encoding" not in c.get("/api/oturum", headers={"accept-encoding": "gzip"}).headers
