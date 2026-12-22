"""Kurum kurulumunda (EMANET_ZIYARETCI=0) gün değişince ya da veri sürümü artınca kayıtlar silinmez.

Gece sıfırlaması yalnız EMANET_DB "yerel" komutuyla kurulmuşsa atlanıyordu; kılavuzu izleyip uygulamayı doğrudan
açan kurumun o gün açtığı bütün çağrılar gece siliniyordu (Aralık 2026 kurulum denemesi)."""
import os
import subprocess
import sys

KOD = """
import sys
from emanet import api
from emanet.db import meta_yaz
api.gunluk_kontrol()
api.ana_con.execute("INSERT INTO cagri(metin,acan_birim,aciliyet,kategori_id,durum,acilis,kaynak) "
                    "VALUES('KURUM CAGRISI','Depolama',2,1,'acik','2026-12-22T09:00','usta')")
api.ana_con.commit()
meta_yaz(api.ana_con, "uretim_tarihi", "2000-01-01")
meta_yaz(api.ana_con, "veri_surumu", "1")
api.gunluk_kontrol()
print("KALAN", api.ana_con.execute("SELECT COUNT(*) FROM cagri WHERE metin='KURUM CAGRISI'").fetchone()[0])
"""


def _calistir(tmp_path, ziyaretci):
    env = {**os.environ, "EMANET_ZIYARETCI": ziyaretci, "EMANET_DB": str(tmp_path / "kurum.db"), "EMANET_MCP": "0"}
    r = subprocess.run([sys.executable, "-c", KOD], env=env, capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stderr[-1500:]
    return r.stdout.strip().splitlines()[-1]


def test_kurumda_kayit_gece_silinmez(tmp_path):
    assert _calistir(tmp_path, "0") == "KALAN 1"


def test_ziyaretci_demosu_gece_sifirlanir(tmp_path):
    assert _calistir(tmp_path, "1") == "KALAN 0"
