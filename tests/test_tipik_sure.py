"""Tipik süre ortancadır: günlerce bekleyen tek çağrı "benzer çağrılar şu kadar sürdü" bilgisini bozmamalı.

Neden: gerçek servis masası kaydında (tests/veri/KAYNAK.md) süreler çok çarpık; ortalama hiçbir çağrının yaşamadığı bir süre söylüyor.
"""
import csv
import gzip
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from statistics import mean, median

from emanet import ogrenme, otomasyon, usta, veri_uret
from emanet.db import baglan


def test_gercek_kayitta_ortalama_yaniltir():
    z = lambda s: datetime.strptime(s, "%d-%m-%Y %H:%M")
    konu = defaultdict(list)
    with gzip.open(Path(__file__).parent / "veri" / "servicenow_olaylar.csv.gz", "rt") as f:
        for r in csv.DictReader(f):
            konu[r["category"]].append((z(r["resolved_at"]) - z(r["opened_at"])).total_seconds() / 60)
    buyuk = [v for v in konu.values() if len(v) >= 30]
    assert sum(mean(v) >= 2 * max(1, median(v)) for v in buyuk) >= 0.8 * len(buyuk)


def test_ortanca_dk():
    assert ogrenme.ortanca_dk([10, 12, 14, 9000]) == 13
    assert ogrenme.ortanca_dk([None, 0, 8]) == 8
    assert ogrenme.ortanca_dk([None, 0]) is None


def test_uzun_bekleyen_cagri_ekrandaki_sureleri_bozmaz(tmp_path):
    con = baglan(tmp_path / "e.db")
    veri_uret.uret(con, tohum=42)
    aday = max(otomasyon.recete_adaylari(con, 3), key=lambda a: a["tekrar"])
    once = usta.olculer(con)
    con.execute("UPDATE cagri SET sure_dk=60*24*30 WHERE id=(SELECT id FROM cagri WHERE kategori_id=? AND cozum_notu=? LIMIT 1)",
                (aday["kategori_id"], aday["not_metni"]))
    con.commit()
    sonra = next(a for a in otomasyon.recete_adaylari(con, 3) if a["not_metni"] == aday["not_metni"] and a["kategori_id"] == aday["kategori_id"])
    assert sonra["ortanca_kapanma_dk"] < 3 * aday["ortanca_kapanma_dk"]
    yeni = usta.olculer(con)
    for k in ("ortanca_sure_kartli_dk", "ortanca_sure_kartsiz_dk"):
        assert abs(yeni[k] - once[k]) <= 2
