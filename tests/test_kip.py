"""Kip açıkça yazılır (26 Aralık 2026).

Eskiden EMANET_ZIYARETCI yoksa demo açılırdı: elle kurulumda unutulan ayar uygulamayı şifresiz açardı (aynı sınıf: hata
defteri "Nabız kurum kiti kurumu demo kipinde açıyordu", 15 Aralık 2026). Sunucu artık ayarsız başlamaz.
"""
import json
import os
import pathlib
import re
import subprocess
import sys

from emanet.__main__ import KIP_HATASI, kip_denetimi

KOK = pathlib.Path(__file__).resolve().parent.parent


def test_kip_yazilmadiysa_ya_da_taninmiyorsa_hata():
    for ortam in ({}, {"EMANET_ZIYARETCI": ""}, {"EMANET_ZIYARETCI": "true"}, {"EMANET_ZIYARETCI": "evet"}, {"EMANET_ZIYARETCI": "2"}):
        assert kip_denetimi([], dict(ortam)) == KIP_HATASI, ortam
    assert "--demo" in KIP_HATASI, "hata ne yazılacağını söyler"
    assert kip_denetimi([], {"EMANET_ZIYARETCI": "1"}) is None
    assert kip_denetimi([], {"EMANET_ZIYARETCI": "0"}) is None


def test_demo_bayragi_yalniz_ayar_yokken_bir_sayar():
    ortam = {}
    assert kip_denetimi(["--demo"], ortam) is None and ortam["EMANET_ZIYARETCI"] == "1"
    kurum = {"EMANET_ZIYARETCI": "0"}
    assert kip_denetimi(["--demo"], kurum) is None and kurum["EMANET_ZIYARETCI"] == "0", "yazılı değer ezilmez"


def test_sunucu_kipsiz_baslamaz(tmp_path):
    ortam = {k: v for k, v in os.environ.items() if k != "EMANET_ZIYARETCI"}
    ortam.update(EMANET_DB=str(tmp_path / "e.db"), PORT="8417", HOST="127.0.0.1")
    r = subprocess.run([sys.executable, "-m", "emanet"], cwd=KOK, env=ortam, capture_output=True, text=True, timeout=60)
    assert r.returncode == 1, r.stderr or "sunucu kipsiz açıldı"
    assert "EMANET_ZIYARETCI yazılmamış" in r.stderr


def test_portfoy_sunucusu_ve_is_akislari_kipi_yazar():
    dagitim = (KOK / "deploy/docker-compose.ortak.yml").read_text(encoding="utf-8")
    assert re.search(r'^\s+EMANET_ZIYARETCI: "1"$', dagitim, re.M), "dağıtım dosyasında kip yok: güncelleme sonrası sunucu başlamaz"
    assert re.search(r"^EMANET_ZIYARETCI=1$", (KOK / ".env.example").read_text(encoding="utf-8"), re.M)
    for dosya in sorted((KOK / ".github/workflows").glob("*.yml")):
        for satir in dosya.read_text(encoding="utf-8").replace("\\\n", " ").split("\n"):
            if re.search(r"python -m emanet(\s|$)", satir) and not satir.lstrip().startswith("#"):
                assert re.search(r"EMANET_ZIYARETCI=[01]\b|--demo", satir), f"{dosya.name}: kipsiz başlatma: {satir.strip()[:90]}"
