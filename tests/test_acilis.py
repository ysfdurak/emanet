"""Açılış ekranının hazır üst kısmı (web/index.html): app.js ve API gelmeden okunur, uygulamanın çizdiğiyle aynıdır.

Neden: telefonda yavaş 4G ölçümünde en büyük metin app.js → /api/tanimlar → /api/ozet zinciri bitince çiziliyordu
(gece istemci ölçümü, 15 Aralık 2026: LCP 4539 ms, bütçe 4000 ms). Menü, başlık ve giriş cümlesi artık HTML'de gelir.
21 Aralık 2026: İngilizcede de; i18n-yukle.js hazır metni küçük bir sözlükle çevirir, katalog defer ile iner (önce hazır
metin boşaltılıyor, ekran katalog + app.js + API'den sonra çiziliyordu: ekran testinde LCP 4,4–4,6 sn).
Çalıştırma: python -m pytest -q tests/test_acilis.py (Playwright + Chromium).
"""
import json
import re
from pathlib import Path

import pytest

WEB = Path(__file__).resolve().parent.parent / "web"


def _katalog():
    m = (WEB / "i18n-en.js").read_text(encoding="utf-8")
    return json.loads(m[m.index("{"):m.rindex("}") + 1])


def _acilis_sozlugu():
    m = re.search(r"/\* ACILIS_EN başı \*/\s*var ACILIS_EN = (\{.*?\});\s*/\* ACILIS_EN sonu \*/",
                  (WEB / "i18n-yukle.js").read_text(encoding="utf-8"), re.S)
    return json.loads(m.group(1))


def test_ingilizce_acilis_sozlugu_katalogla_ayni_ve_hazir_metni_kapsar():
    """i18n-yukle.js'teki küçük sözlük katalogdan ayrılmasın ve index.html'deki her hazır metni çevirsin."""
    html = (WEB / "index.html").read_text(encoding="utf-8")
    govde = html[html.index("<body>"):html.index("<script")]
    metinler = {re.sub(r"<[^>]+>", "", m.group(3)).strip().replace("&amp;", "&")
                for m in re.finditer(r"<(\w+)\b([^>]*\bdata-i18n\b(?!-)[^>]*)>(.*?)</\1>", govde, re.S)}
    for m in re.finditer(r"<\w+\b[^>]*\bdata-i18n-attr=\"([^\"]+)\"[^>]*>", govde):
        for ad in m.group(1).split():
            metinler.add(re.search(ad + r'="([^"]*)"', m.group(0)).group(1))
    sozluk, katalog = _acilis_sozlugu(), _katalog()
    assert metinler and not metinler - sozluk.keys(), f"sözlükte yok: {metinler - sozluk.keys()}"
    farkli = {k: (v, katalog.get(k)) for k, v in sozluk.items() if katalog.get(k) != v}
    assert not farkli, f"sözlük katalogdan ayrılmış: {farkli}"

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


def test_ingilizce_ust_kisim_katalog_ve_betik_gelmeden_ingilizce_ve_uygulamayla_ayni(adres, sayfa):  # noqa: F811
    u = _yeni(sayfa)
    u.goto(adres + "?lang=en")
    u.wait_for_selector("#ana .hizli")
    uygulama = u.evaluate(UST)
    assert u.evaluate("window.i18nEksik()") == []
    s = _yeni(sayfa)
    s.route(re.compile(r"/(app|i18n-en)\.js$"), lambda r: r.abort())
    s.goto(adres + "?lang=en")
    hazir = s.evaluate(UST)
    assert hazir["giris"] and len(hazir["menu"]) == 5
    assert hazir == uygulama, "İngilizce hazır metin app.js'in çizdiğinden ayrılmış"
    assert s.inner_text("#dil") == "Türkçe" and s.evaluate("document.documentElement.lang") == "en"


@pytest.mark.parametrize("dil", ["tr", "en"])
def test_hazir_baslik_ve_giris_cumlesi_yeniden_cizilmez(adres, sayfa, dil):  # noqa: F811
    """Aynı metin yeni öğeyle çizilince tarayıcı onu yeni en büyük içerik (LCP) sayabiliyordu (İngilizcede 4,4 sn)."""
    s = _yeni(sayfa)
    bekleyen = []
    s.route(re.compile(r"/api/ozet$"), lambda r: bekleyen.append(r))
    s.goto(adres + "?lang=" + dil)
    s.wait_for_selector("#nav button[data-alan]")
    s.evaluate("document.querySelector('#ana .alt').__hazir = 1")
    bekleyen[0].continue_()
    s.wait_for_selector("#ana .hizli")
    assert s.evaluate("document.querySelector('#ana .alt').__hazir") == 1
    assert s.locator("#ana .alt").count() == 1 and s.locator("#ana > h2").count() == 1


@pytest.mark.parametrize("ek", ["#risk", "?lang=en#risk"])
def test_baska_ekranda_hazir_acilis_metni_gorunmez(adres, sayfa, ek):  # noqa: F811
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


@pytest.mark.parametrize("dil", ["tr", "en"])
def test_erken_istekler_ayni_dilde_bir_kez_ve_koddan_once(adres, sayfa, dil):  # noqa: F811
    """Açılışın okuma istekleri kod inerken başlar (30 Aralık 2026). İlk denemede İngilizce açılışta X-Dil başlığı yoktu,
    sunucu metinleri Türkçe geliyordu; ayrıca aynı istek iki kez gitmemeli."""
    s = _yeni(sayfa)
    istek = []
    s.on("request", lambda r: istek.append((re.sub(r"^.*?/(api/)?", "", re.sub(r"^https?://[^/]+", "", r.url)), r.headers.get("x-dil"))))
    s.goto(adres + "?lang=" + dil)
    s.wait_for_selector("#ana .hizli")
    s.wait_for_timeout(500)
    for yol in ("oturum", "tanimlar", "ozet", "tek-kisiye-kalanlar?gun_sayisi=7"):
        assert [d for y, d in istek if y == yol] == ["en" if dil == "en" else None], (yol, istek)
    assert s.evaluate("Object.keys(window.ERKEN).length") == 0, "kullanılmayan erken istek: i18n-yukle.js ile app.js ayrışmış"
    metin = s.inner_text("#ana")
    assert ("failed" in metin or "times" in metin) if dil == "en" else "kez" in metin
    assert not sayfa.hatalar


@pytest.mark.parametrize("dusen", ["oturum", "tanimlar", "ozet"])
def test_erken_istek_duserse_uygulama_kendisi_ister(adres, sayfa, dusen):  # noqa: F811
    s = _yeni(sayfa)
    sayac = {}

    def dusur(r):
        y = r.request.url.split("/api/")[1]
        sayac[y] = sayac.get(y, 0) + 1
        r.abort() if sayac[y] == 1 else r.continue_()
    s.route(re.compile(rf"/api/{dusen}$"), dusur)
    s.goto(adres)
    s.wait_for_selector("#ana .hizli")
    assert sayac[dusen] == 2


def test_kucuk_betikler_sirayla_beklemez():
    """defer'siz betikler telefonda birbiri ardına iniyordu (dört gidiş dönüş, ~0,6 sn)."""
    html = (WEB / "index.html").read_text(encoding="utf-8")
    bekleyen = [m for m in re.findall(r"<script[^>]*src=[^>]*>", html) if "defer" not in m]
    assert bekleyen == ['<script src="/i18n-yukle.js">'], bekleyen
