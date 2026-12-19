"""Hoyrat kullanıcı (ek tur, 19 Aralık 2026): arka planda gelen önizleme ve arama istekleri hata verince sayfada yakalanmamış
hata kalıyordu, kullanıcı hiçbir şey görmüyordu. Ortak hoyrat aracı (tohum 1912) "sayfa hatası" olarak buldu:
  - Çağrı aç: bağlantı yokken konu seçilince atama önizlemesi (cagri/onizle) düşüyordu.
  - Çözüm kütüphanesi: 100 harften uzun arama sunucuda 422 alıyor, ekranda hiçbir şey olmuyordu.
"""
from test_ekran_yarisi import adres, sayfa  # noqa: F401  (Chromium yoksa orada atlanır)


def test_baglanti_yokken_konu_secimi_sessiz_hata_birakmaz(sayfa, adres):  # noqa: F811
    hatalar = []
    sayfa.on("pageerror", lambda e: hatalar.append(str(e)))
    sayfa.goto(adres + "#cagri")
    sayfa.wait_for_selector("#metin")
    sayfa.fill("#metin", "sistem çalışmıyor")
    sayfa.wait_for_selector("[data-kat]", timeout=15000)
    sayfa.context.set_offline(True)
    sayfa.locator("[data-kat]").first.click()
    sayfa.wait_for_timeout(1500)
    sayfa.context.set_offline(False)
    assert not hatalar, hatalar


def test_uzun_kart_aramasi_sessiz_hata_birakmaz(sayfa, adres):  # noqa: F811
    hatalar = []
    sayfa.on("pageerror", lambda e: hatalar.append(str(e)))
    sayfa.goto(adres + "#kartlar")
    sayfa.wait_for_selector("#q")
    assert sayfa.get_attribute("#q", "maxlength") == "100"
    sayfa.evaluate("() => { const q = document.querySelector('#q'); q.value = 'ş'.repeat(300); q.dispatchEvent(new Event('input')); }")
    sayfa.wait_for_timeout(1500)
    assert not hatalar, hatalar
    assert "100" in sayfa.locator("#kk").inner_text()


def test_uzun_cihaz_numarasi_soylenir_tasmaz(sayfa, adres):  # noqa: F811
    """Alanın 30 harf sınırını aşan numara (yapıştırma, betik): "Geçmişi göster" 400 alıp yakalanmamış hata bırakıyordu."""
    hatalar = []
    sayfa.on("pageerror", lambda e: hatalar.append(str(e)))
    sayfa.set_viewport_size({"width": 390, "height": 844})
    sayfa.goto(adres + "#cihaz")
    sayfa.wait_for_selector("#cbak")
    sayfa.evaluate("() => { document.querySelector('#cno').value = 'W'.repeat(600); }")
    sayfa.click("#cbak")
    sayfa.wait_for_timeout(1200)
    assert not hatalar, hatalar
    assert "çok uzun" in sayfa.locator("#cgecmis").inner_text()
    assert sayfa.evaluate("document.documentElement.scrollWidth - innerWidth") <= 1


def test_api_hatasi_ekranda_soylenir_sayfa_hatasi_birakmaz(sayfa, adres):  # noqa: F811
    """Hoyrat lider koşusu: #degisim'de bağlantı kesikken, #genel'de uzun cihaz numarasıyla api() iletiyi gösteriyor ama
    yakalanmayan hata konsola düşüyordu (yakalamayı unutan her ekran için ortak koruma)."""
    hatalar = []
    sayfa.on("pageerror", lambda e: hatalar.append(str(e)))
    sayfa.goto(adres + "#genel")
    sayfa.wait_for_selector("#durum", state="attached")
    sayfa.evaluate("() => { api('cihaz/' + 'W'.repeat(40)); }")
    sayfa.wait_for_timeout(1000)
    assert "çok uzun" in sayfa.locator("#durum").inner_text()
    sayfa.context.set_offline(True)
    sayfa.evaluate("() => { api('degisim'); }")
    sayfa.wait_for_timeout(1000)
    sayfa.context.set_offline(False)
    assert not hatalar, hatalar
