"""EM-01 (farklı cihazlar toplu arıza değildir), EM-02 (kitin gerçek ayar dosyası), kurumun vardiya saatleri (24 Aralık 2026)."""
import os
import re
import subprocess
import sys
from datetime import datetime
from pathlib import Path

import pytest

from emanet import cagri_formu as F
from emanet import risk, usta, vardiya
from emanet.db import baglan

from test_cagri_formu import con, kid  # noqa: F401  (ortak veri kopyası)

KOK = Path(__file__).parents[1]


def yazici(con, no, kapsam="ben", kisi=None):
    ek = F.ek_bilgi_json("ETIKET_YAZICI", {"cihaz": no} if no else {}, "yavas", kapsam, False, None, F.aciliyet_hesapla("yavas", kapsam))
    return usta.cagri_ac(con, "Yazıcı kafası kırık, etiketi yırtıyor", kategori_id=kid(con, "ETIKET_YAZICI"), aciliyet=2, cihaz=no,
                         ek_bilgi=ek, acan_kisi=kisi or f"Kişi {no}")


def test_uc_ayri_yazici_birlesmez_biri_onarilinca_oteki_acik_kalir(con):
    cs = [yazici(con, n) for n in ("YZ-91", "YZ-92", "YZ-93")]
    assert all(c["toplu"] is None for c in cs)
    usta.cagri_kapat(con, cs[0]["id"], cozum_notu="Ribon değişti")
    assert [usta.cagri_detay(con, c["id"])["durum"] for c in cs] == ["kapali", "acik", "acik"]


def test_ayni_yaziciyi_uc_kisi_bildirince_birlesir(con):
    cs = [yazici(con, "YZ-94", kisi=f"Kişi {i}") for i in range(3)]
    assert cs[-1]["toplu"]["cagri_sayisi"] == 3
    usta.cagri_kapat(con, cs[0]["id"], cozum_notu="Kafa değişti")
    assert {usta.cagri_detay(con, c["id"])["durum"] for c in cs} == {"kapali"}


def test_yaygin_arizada_kendi_cihazi_olan_acik_kalir_ve_cozum_bir_kez_sayilir(con):
    """Yazıcı sunucusu durdu: "bütün alan" diyenler birleşir; numarası yazılı olanlar denenmeden kapanmaz."""
    cs = [yazici(con, "YZ-91", "alan"), yazici(con, None, "alan", "Ayşe"), yazici(con, "YZ-93", "alan")]
    assert cs[-1]["toplu"]["cagri_sayisi"] == 3
    k = kid(con, "ETIKET_YAZICI")
    cozen = cs[0]["atanan_kisi_id"]
    once = risk._veri(con)["sayim"][k].get(cozen, 0)
    usta.cagri_kapat(con, cs[0]["id"], cozen_kisi_id=cozen, cozum_notu="Yazıcı hizmeti yeniden başlatıldı")
    d = [usta.cagri_detay(con, c["id"]) for c in cs]
    assert [x["durum"] for x in d] == ["kapali", "kapali", "acik"]
    assert [x["bagli"] for x in con.execute("SELECT bagli FROM cagri WHERE id IN (?,?,?) ORDER BY id", [c["id"] for c in cs])] == [0, 1, 0]
    assert any("YZ-93" in (o["aciklama"] or "") and "deneyin" in o["aciklama"] for o in d[2]["olaylar"])
    assert con.execute("SELECT durum FROM toplu_olay WHERE id=?", (d[0]["olay_id"],)).fetchone()[0] == "acik"
    assert risk._veri(con)["sayim"][k][cozen] == once + 1, "bağlı kapanan, kişinin çözümü sayılmaz"
    usta.cagri_kapat(con, cs[2]["id"], cozen_kisi_id=cozen, cozum_notu="Denendi, basıyor")
    assert con.execute("SELECT durum FROM toplu_olay WHERE id=?", (d[0]["olay_id"],)).fetchone()[0] == "kapali"


def test_eski_veritabaninda_bagli_kapananlar_notundan_taninir(tmp_path):
    db = tmp_path / "e.db"
    c = baglan(db)
    c.execute("PRAGMA foreign_keys = OFF")
    for notu in ("Toplu arıza #4 kapsamında çözüldü\nRibon", "Ribon değişti"):
        c.execute("INSERT INTO cagri(metin,acan_birim,aciliyet,kategori_id,durum,acilis,cozum_notu,olay_id) VALUES('x','y',1,1,'kapali','2026-12-01T10:00',?,4)", (notu,))
    c.commit()
    c.execute("ALTER TABLE cagri DROP COLUMN bagli")
    c.commit(); c.close()
    c = baglan(db)
    assert [r[0] for r in c.execute("SELECT bagli FROM cagri ORDER BY id")] == [1, 0]


def ortam_dosyasi() -> dict:
    return dict(re.findall(r"^([A-Z_]+)=(.*)$", (KOK / "kurulum" / ".env.ornek").read_text(encoding="utf-8"), re.M))


def calistir(kod, **env):
    return subprocess.run([sys.executable, "-c", kod], env={**os.environ, **env}, cwd=KOK, capture_output=True, text=True)


def test_kitin_gercek_ayar_dosyasiyla_sinir_kurum_siniridir():
    """Varsayılanı sınamak yetmedi: kitteki .env satırı kodun kurum varsayılanını eziyordu (38. çalışan giremiyordu)."""
    env = {k: v for k, v in ortam_dosyasi().items() if k.startswith("EMANET_") and k not in ("EMANET_DB",)}
    r = calistir("import emanet.api as a; print(a.YAZMA_SINIRI, a.OKUMA_SINIRI)", **env)
    assert r.stdout.split() == ["400", "3000"], r.stderr
    assert "X-Forwarded-For $remote_addr" in (KOK / "kurulum" / "KURULUM.md").read_text(encoding="utf-8")


def test_vardiya_saatleri_kurumdan_gelir():
    kod = ("from emanet import vardiya as v, olcum; from datetime import datetime as d\n"
           "print([v.bul(d(2026,12,24,s,30)) for s in (6,7,14,15,22,23,2)], list(v.etiketler().values()))\n"
           "print(olcum.parcala(d(2026,12,23,22), d(2026,12,24,8), 'gece'))")
    r = calistir(kod, EMANET_VARDIYA_SAATLERI="07:00,15:00,23:00")
    assert "['gece', 'gunduz', 'gunduz', 'aksam', 'aksam', 'gece', 'gece']" in r.stdout, r.stderr
    assert "Gündüz (07-15)" in r.stdout and "Gece (23-07)" in r.stdout
    assert "'calisma': 480.0, 'bekleme': 120.0" in r.stdout
    assert calistir("import emanet.vardiya", EMANET_VARDIYA_SAATLERI="07:00,15:00").returncode != 0
    for kotu in ("07:00,07:00,23:00", "15:00,07:00,23:00", "25:00,07:00,08:00", "a,b,c"):
        with pytest.raises(RuntimeError):
            vardiya.oku(kotu)
    assert list(vardiya.etiketler().values()) == ["Gündüz (08-16)", "Akşam (16-24)", "Gece (00-08)"]
    assert vardiya.bul(datetime(2026, 12, 24, 0, 0)) == "gece" and vardiya.bul(datetime(2026, 12, 24, 23, 59)) == "aksam"
