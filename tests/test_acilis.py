"""Açılış ekranının hazır üst kısmı (web/index.html): app.js ve API gelmeden okunur, uygulamanın çizdiğiyle aynıdır.

Neden: telefonda yavaş 4G ölçümünde en büyük metin app.js → /api/tanimlar → /api/ozet zinciri bitince çiziliyordu
(gece istemci ölçümü, 15 Aralık 2026: LCP 4539 ms, bütçe 4000 ms). Menü, başlık ve giriş cümlesi artık HTML'de gelir.
Çalıştırma: python -m pytest -q tests/test_acilis.py (Playwright + Chromium).
"""
import re

import pytest

sync_api = pytest.importorskip("playwright.sync_api")
from test_ekran_yarisi import adres, sayfa  # noqa: F401,E402  (aynı sunucu düzeneği)

UST = """() => ({menu: [...document.querySelectorAll('#nav button')].map(b => b.textContent),
  baslik: document.querySelector('#ana h2')?.textContent, giris: document.querySelector('#ana .alt')?.textContent})"""


def _yeni(sayfa):  # noqa: F811
    return sayfa.context.browser.new_page(viewport={"width": 390, "height": 844})


def test_ust_kisim_betik_gelmeden_gorunur_ve_uygulamayla_ayni(adres, sayfa):  # noqa: F811
    sayfa.wait_for_selector("#ana .hizli")
    uygulama = sayfa.evaluate(UST)
    s = _yeni(sayfa)
    s.route(re.compile(r"/app\.js$"), lambda r: r.abort())
    s.goto(adres)
    hazir = s.evaluate(UST)
    assert hazir["giris"] and len(hazir["menu"]) == 5
    assert hazir == uygulama, "index.html'deki hazır metin app.js'in çizdiğinden ayrılmış"
    assert not sayfa.hatalar


def test_hazir_metin_veri_beklerken_silinmez(adres, sayfa):  # noqa: F811
    s = _yeni(sayfa)
    bekleyen = []
    s.route(re.compile(r"/api/ozet$"), lambda r: bekleyen.append(r))
    s.goto(adres)
    s.wait_for_selector("#nav button[data-alan]")
    s.wait_for_timeout(300)
    assert bekleyen and s.locator("#ana .alt").count() == 1
    bekleyen[0].continue_()
    s.wait_for_selector("#ana .hizli")
    assert not s.evaluate("document.getElementById('ana').classList.contains('acilis')")


@pytest.mark.parametrize("ek", ["?lang=en", "#risk"])
def test_baska_dil_ya_da_ekranda_hazir_turkce_metin_gorunmez(adres, sayfa, ek):  # noqa: F811
    s = _yeni(sayfa)
    s.route(re.compile(r"/app\.js$"), lambda r: r.abort())
    s.goto(adres + ek)
    assert s.inner_text("#ana") == "" and s.locator("#nav button").count() == 0


def test_sunucu_yanit_vermezse_yukleniyor_yazisi_kalmaz(adres, sayfa):  # noqa: F811
    s = _yeni(sayfa)
    s.route(re.compile(r"/api/tanimlar$"), lambda r: r.abort())
    s.goto(adres)
    s.wait_for_selector("#ana .kart")
    assert "Yükleniyor" not in s.inner_text("#ana")
