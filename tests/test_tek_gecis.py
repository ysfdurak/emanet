"""İstek başına işlemci (gece yük testi, 23-24 Aralık 2026).

Bulunan hata: komşu yükünde (ortak makinede bütün projeler yüklüyken) demo kurulumunda bütün uçlar p95 3 sn, kurumda
4-5 sn sürdü; tek kipte 54 ms / 0,5 sn. Bütün uçların birlikte yavaşlaması işin uca değil sürecin işlemcisine bağlı
olduğunu gösteriyordu. Yerel ölçümde (tek çekirdek) istek başına ~3 ms işlemcinin büyük kısmı iki yere gidiyordu:
  1. Ara katman demo kipinde her istekte kilidi üç ayrı iş parçacığı geçişinde alıyordu (gece sıfırlaması, ziyaretçi
     kopyası, oturum); her geçiş bir uyandırma ve bir kilit alımı.
  2. Her ekran açılışında istenen tanımlar ile risk seyri ve otomasyon fırsatları her istekte yeniden hesaplanıyordu.
Bu testler eski kodda kırmızı görüldü.
"""
import pytest
from fastapi.testclient import TestClient

from emanet import api, takip


@pytest.fixture(scope="module")
def c():
    # Yaşam döngüsü başlatılmaz: MCP oturum yöneticisi süreç başına bir kez çalışır, başka test modülü onu başlatmış olabilir
    istemci = TestClient(api.app)
    assert istemci.get("/api/tanimlar").status_code == 200   # ısınma: veri üretilir
    return istemci


@pytest.mark.skipif(not api.ZIYARETCI_ACIK, reason="tek geçiş ziyaretçi demosuna özgü")
def test_demo_istegi_kilidi_tek_geciste_alir(c, monkeypatch):
    gecisler = []
    gercek = api.run_in_threadpool

    async def say(f, *a, **k):
        gecisler.append(getattr(f, "__name__", str(f)))
        return await gercek(f, *a, **k)
    monkeypatch.setattr(api, "run_in_threadpool", say)
    r = c.get("/api/cagri")
    assert r.status_code == 200
    assert gecisler == ["_demo_hazirla"], f"ara katman birden çok geçiş yaptı: {gecisler}"


def test_tanimlar_ve_risk_ekranlari_onbellekten(c, monkeypatch):
    sayac = {"tanimlar": 0, "seyri": 0, "firsat": 0}
    t, s, f = api._tanimlar, takip.risk_seyri, takip.otomasyon_firsatlari

    def say(ad, gercek):
        def ic(*a, **k):
            sayac[ad] += 1
            return gercek(*a, **k)
        return ic
    monkeypatch.setattr(api, "_tanimlar", say("tanimlar", t))
    monkeypatch.setattr(takip, "risk_seyri", say("seyri", s))
    monkeypatch.setattr(takip, "otomasyon_firsatlari", say("firsat", f))
    api._sonuclar.clear()
    ilk = [c.get(u).json() for u in ("/api/tanimlar", "/api/risk/seyri", "/api/risk/firsatlar")]
    ikinci = [c.get(u).json() for u in ("/api/tanimlar", "/api/risk/seyri", "/api/risk/firsatlar")]
    assert sayac == {"tanimlar": 1, "seyri": 1, "firsat": 1}, sayac
    assert ilk == ikinci
    assert ilk[0]["simdiki_vardiya"]   # vardiya önbelleğe girmez, her istekte hesaplanır


def test_onbellekteki_tanimlar_kisiye_gore_degistirilmez(c):
    """Kişiye özel alanlar (izinliler, hesaplar) kopyada değişir: önbellekteki ortak sonuç bozulmaz."""
    api._sonuclar.clear()
    c.get("/api/tanimlar")
    ortak = next(v[1] for k, v in api._sonuclar.items() if k[0] == "tanimlar")
    once = {a: ortak[a] for a in ("izinliler", "hesaplar")}
    if api.giris_kipi() == "demo":
        giris = c.post("/api/oturum", json={"islem": "demo", "rol": "uzman"})
        assert giris.status_code == 200
        cerez = giris.headers["set-cookie"].split(";")[0]   # Secure çerez http'de kendiliğinden gönderilmez
        d = c.get("/api/tanimlar", headers={"cookie": cerez}).json()
        assert d["izinliler"] == [] and d["hesaplar"] == []   # uzman yönetim bilgisini görmez
    assert {a: ortak[a] for a in ("izinliler", "hesaplar")} == once, "önbellekteki ortak tanımlar değişti"
