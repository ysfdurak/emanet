"""İngilizce arayüz (Aralık 2026): her ekranda çevrilmemiş metin kalmamalı.

Kaynak denetimi (CI): python3 tools/ceviri/ceviri_kontrol.py — koddaki her arayüz metninin İngilizcesi var mı.
Bu test ekranda birleşerek oluşan metni yakalar (sunucu cümleleri, ek alan sayılar, listeler): ?lang=en ile bütün
ekranlar açılır, ortak çevirmenin ceviriEksik() listesi boş olmalı. Çağrı metinleri kullanıcının yazdığıdır,
translate="no" ile çevrilmez. Çalıştırma: python -m pytest -q tests/test_ingilizce.py (Playwright + Chromium).
"""
import os
import re
from pathlib import Path

import pytest

sync_api = pytest.importorskip("playwright.sync_api")
from test_ekran_yarisi import adres  # noqa: F401,E402  (aynı sunucu düzeneği)

KOK = Path(__file__).resolve().parent.parent
EKRANLAR = re.findall(r"^CIZ\.([a-z_]+)", (KOK / "web" / "app.js").read_text(encoding="utf-8"), re.M)


def test_ingilizce_ekranlarda_cevrilmemis_metin_yok(adres):  # noqa: F811
    assert len(EKRANLAR) >= 15
    with sync_api.sync_playwright() as pw:
        try:
            tarayici = pw.chromium.launch()
        except Exception as e:
            if os.environ.get("TARAYICI_TESTI_ZORUNLU") == "1":
                raise
            pytest.skip(f"Chromium yok: {e}")
        s = tarayici.new_page(viewport={"width": 1350, "height": 900})
        hatalar = []
        s.on("pageerror", lambda e: hatalar.append(str(e)))
        s.goto(adres + "?lang=en")
        s.wait_for_selector("#nav button[data-alan]")
        eksik = set(s.evaluate("ceviriEksik()"))
        for ekran in EKRANLAR:
            s.goto(adres + "?lang=en#" + ekran)
            s.wait_for_timeout(1200)
            eksik |= set(s.evaluate("ceviriEksik()"))
            if ekran == "risk":
                (KOK / "docs" / "ekranlar").mkdir(parents=True, exist_ok=True)
                s.screenshot(path=str(KOK / "docs" / "ekranlar" / "risk-en.png"), full_page=True)
        assert s.inner_text("#dil") == "Türkçe"
        tarayici.close()
    assert not hatalar, hatalar
    assert not eksik, f"İngilizce ekranda çevrilmemiş metin: {sorted(eksik)[:20]}"
