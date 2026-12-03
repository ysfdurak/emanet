"""Sürüm geçişi ve yedek: canlıdaki sürümün (origin/main, 1.0.0) kendi koduyla ürettiği veritabanını (tests/veri/surum-1.0.0.db)
bu sürüm açar; göçler uygulanır, hiçbir tablodan satır kaybolmaz. Aynı dosyayla yedek al → geri yükle de denenir."""
import shutil
import sqlite3
from pathlib import Path

from emanet.db import baglan
from emanet.yedek import al, dogrula, geri_yukle

FIKSTUR = Path(__file__).parent / "veri" / "surum-1.0.0.db"


def test_eski_surum_acilir_veri_kaybolmaz_yedek_geri_yuklenir(tmp_path):
    db = tmp_path / "emanet.db"
    shutil.copyfile(FIKSTUR, db)
    once = dogrula(db)["tablolar"]
    assert sum(once.values()) > 1000
    baglan(db).close()                                   # yeni kod: şema ve göçler
    sonra = dogrula(db)
    assert sonra["butunluk"] == "ok"
    for tablo, n in once.items():
        assert sonra["tablolar"][tablo] == n, tablo
    yedek = al(db, tmp_path / "yedek")
    con = sqlite3.connect(db)
    con.execute("PRAGMA foreign_keys = OFF")
    ilk = next(t for t, n in sonra["tablolar"].items() if n > 0)
    con.execute(f'DELETE FROM "{ilk}"')                  # yanlışlıkla silinen veri
    con.commit()
    con.close()
    assert geri_yukle(yedek, db) is not None
    assert dogrula(db)["tablolar"] == sonra["tablolar"]


def test_saglik_surum_ve_calisma_suresi():
    from fastapi.testclient import TestClient
    from emanet.api import app
    from emanet import __version__
    v = TestClient(app).get("/healthz").json()
    assert v["ok"] is True and v["surum"] == __version__ and isinstance(v["calisma_sn"], int)
