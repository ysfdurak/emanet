"""Sorgu bütçesi: yük senaryosunun (tests/yuk/senaryo.py) ekranlarının çağırdığı uçların SQL sayısı veriden bağımsızdır ve
tests/sorgu-butcesi.json'daki bütçeyi aşmaz. Şablon: ysfdurak.com/sablonlar/sorgu-butcesi (kopya: tests/sorgu_butcesi.py).

Neden (25 Aralık 2026): Zimmet'te satır başına sorgu PR testlerinden geçip gece 1000 kullanıcıda p95'i 11 → 433 ms yaptı.
Gece testi gürültülüdür ve birleştikten sonra koşar; sorgu sayısı gürültüsüzdür. Her uç HTTP üzerinden iki veritabanında
çağrılır: demo büyüklüğü (900 çağrı, 180 gün) ve 5 katı (4500 çağrı). Sayı büyürse ya da bütçeyi aşarsa kırmızı; ileti en
çok yinelenen sorguyu söyler. Bütçeyi güncellemek: SORGU_BUTCESI_YAZ=1 python -m pytest -q -s tests/test_sorgu_butcesi.py
"""
import os
import tempfile
from datetime import date
from pathlib import Path

os.environ.setdefault("EMANET_DB", os.path.join(tempfile.mkdtemp(), "sorgu.db"))
os.environ.setdefault("EMANET_GUVENLI_CEREZ", "0")
import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from emanet import api, db, ogrenme, veri_uret  # noqa: E402
from sorgu_butcesi import SorguSayaci, butce_denetle, butce_oku  # noqa: E402

BUTCE = Path(__file__).with_name("sorgu-butcesi.json")


class Ortam:
    """Bir veritabanı: istekler bu veritabanına gider (ortak demo bağlantısının yerine geçer)."""
    def __init__(self, istemci, con):
        self.istemci, self.con = istemci, con
        self.cagri = con.execute("SELECT id FROM cagri WHERE kaynak='usta' AND durum!='kapali' ORDER BY id LIMIT 1").fetchone()[0]
        self.kisi = con.execute("SELECT id FROM kisi WHERE aktif=1 ORDER BY id LIMIT 1").fetchone()[0]

    def iste(self, yol, govde=None):
        api.ana_con = self.con
        r = self.istemci.post(yol, json=govde) if govde is not None else self.istemci.get(yol)
        # Bozuk istek sıfır sorguyla "geçmesin": her uç başarılı yanıt almalı
        assert r.status_code < 300, f"{yol}: {r.status_code} {r.text[:200]}"
        return r


UCLAR = {
    # Çağrı açan (depo çalışanı, şef): form, öneri, açma
    "GET /api/tanimlar": lambda o: o.iste("/api/tanimlar"),
    "POST /api/cagri/oneri": lambda o: o.iste("/api/cagri/oneri", {"metin": "El terminali ağa bağlanmıyor, wifi simgesi gri", "vardiya": "gunduz"}),
    "GET /api/cagri": lambda o: o.iste("/api/cagri"),
    # Çözen (BT/sistem uzmanı): kuyruk, çağrı, çözüm notları, ölçüler
    "GET /api/cagri/{id}": lambda o: o.iste(f"/api/cagri/{o.cagri}"),
    "GET /api/kartlar": lambda o: o.iste("/api/kartlar"),
    "GET /api/olcumler": lambda o: o.iste("/api/olcumler"),
    "GET /api/onaylarim": lambda o: o.iste("/api/onaylarim"),
    # Yönetici: bugün, risk haritası, "biri yoksa", seyir, eğitim planı takibi
    "GET /api/ozet": lambda o: o.iste("/api/ozet"),
    "GET /api/risk": lambda o: o.iste("/api/risk"),
    "GET /api/risk/seyri": lambda o: o.iste("/api/risk/seyri"),
    "GET /api/risk/firsatlar": lambda o: o.iste("/api/risk/firsatlar"),
    "POST /api/ya-giderse": lambda o: o.iste("/api/ya-giderse", {"kisi_id": o.kisi}),
    "GET /api/plan/takip": lambda o: o.iste("/api/plan/takip"),
    "GET /api/izinler": lambda o: o.iste("/api/izinler"),
    "GET /api/cihazlar/ozet": lambda o: o.iste("/api/cihazlar/ozet"),
    "GET /api/cihazlar/tekrarlayan": lambda o: o.iste("/api/cihazlar/tekrarlayan"),
    # Çağrı açma en sonda: yazma (demo kipinde ziyaretçi kopyası açılır, sonraki okumalar oraya gider)
    "POST /api/cagri": lambda o: o.iste("/api/cagri", {"metin": "Yazıcı etiketleri boş çıkarıyor, ribon bitmiş olabilir", "vardiya": "gunduz"}),
}


@pytest.fixture
def istemci(monkeypatch):
    # Model eğitimi istek içinde (2 sn'yi aşan eğitim arkada sürer, sorguları sonraki ölçüme karışırdı)
    monkeypatch.setattr(ogrenme, "ISTEK_ICI_SN", float("inf"))
    # Açılış (lifespan) çalıştırılmaz: süreçte bir kez çalışabiliyor (MCP oturum yöneticisi) ve öteki testler çalıştırıyor;
    # ölçülen veritabanları zaten kurulu.
    eski = api.ana_con
    yield TestClient(api.app)
    api.ana_con = eski


def test_yuk_senaryosu_uclari_sorgu_butcesinde(istemci, tmp_path):
    sayac = SorguSayaci()

    def kur(buyuk, _sayac):
        con = db.baglan(tmp_path / ("buyuk.db" if buyuk else "kucuk.db"))
        # tohum 7: ortak demoyla (tohum 42) aynı veri olmasın; aynı parmak izli veride model önbellekten gelir, sayı düşer
        veri_uret.uret(con, date.today(), tohum=7, adet=4500 if buyuk else 900, gun=180)
        con.commit()
        return Ortam(istemci, con)

    # Bundan sonra açılan her sqlite3 bağlantısı sayılır (iki veritabanı ve demo kipinin ziyaretçi kopyası)
    with sayac.sqlite_connect_yamasi():
        sonuc = butce_denetle(sayac, kur, UCLAR, butce_oku(BUTCE))
    assert len(sonuc["olcum"]) == len(UCLAR)
    assert sonuc["hatalar"] == []
