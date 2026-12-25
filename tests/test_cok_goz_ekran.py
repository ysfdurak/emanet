"""Çok gözlü taramada (17 Aralık 2026) doğrulanan ekran hataları, tarayıcıda: menüden dönüş ve adres, silinen yazılar,
geçersiz sayıda eski sonuç, onaysız işler, klavye odağı. M numarası tarama kaydıdır.

Çalıştırma: python -m pytest -q tests/test_cok_goz_ekran.py (Playwright + Chromium)."""
import re

import pytest

pytest.importorskip("playwright.sync_api")
from test_ekran_yarisi import adres, sayfa  # noqa: F401,E402  (aynı sunucu düzeneği)


def git(s, ekran, veri=None):
    s.evaluate("([e, v]) => git(e, v ?? undefined)", [ekran, veri])


def bekle(s, secici, durum="visible"):
    return s.wait_for_selector(secici, timeout=15000, state=durum)


def kuyruk(s):
    git(s, "kuyruk")
    bekle(s, "#kl [data-cagri]")


def devir_ac(s, ad="Elif Kaya"):
    return s.evaluate("""async ad => {
      const t = await (await fetch('/api/tanimlar')).json(), d = new Date(); d.setDate(d.getDate() + 21);
      const r = await fetch('/api/devir-sureci', {method: 'POST', headers: {'content-type': 'application/json'},
        body: JSON.stringify({kisi_id: t.kisiler.find(k => k.ad === ad).id, cikis_tarihi: d.toISOString().slice(0, 10)})});
      return (await r.json()).id; }""", ad)


def test_m27_detaydan_menuyle_kuyruga_donulur(sayfa):  # noqa: F811
    kuyruk(sayfa)
    sayfa.click("#kl [data-cagri]")
    bekle(sayfa, "#kp")
    sayfa.click("#nav [data-alan=cagrilar]")
    bekle(sayfa, "#kl [data-cagri]")
    assert "yüklenemedi" not in sayfa.inner_text("#ana") and not sayfa.hatalar


def test_m28_cagrinin_kendi_adresi_var(adres, sayfa):  # noqa: F811
    kuyruk(sayfa)
    bag = sayfa.query_selector("#kl [data-cagri]")
    no, hedef = bag.get_attribute("data-cagri"), bag.get_attribute("href")
    assert hedef == f"#detay/{no}"
    bag.click()
    bekle(sayfa, "#kp")
    assert sayfa.url.endswith(hedef)
    sayfa.reload()
    bekle(sayfa, "#kp")
    assert f"#{no}" in sayfa.inner_text("#ana h2")
    yeni = sayfa.context.browser.new_page(viewport={"width": 390, "height": 844})   # yeni sekme
    yeni.goto(adres + hedef)
    bekle(yeni, "#kp")
    assert f"#{no}" in yeni.inner_text("#ana h2")
    sayfa.click("#altnav [data-sayfa=kuyruk]")
    bekle(sayfa, "#kl")
    sayfa.go_back()
    bekle(sayfa, "#kp")
    assert f"#{no}" in sayfa.inner_text("#ana h2")
    yeni.goto(adres + "#detay")     # numarasız eski bağlantı: hata değil liste
    yeni.reload()
    bekle(yeni, "#kl")


def test_m29_sure_sifir_kabul_edilmez(sayfa):  # noqa: F811
    kuyruk(sayfa)
    sayfa.click("#kl [data-cagri]")
    bekle(sayfa, "#kp")
    istek = []
    sayfa.on("request", lambda r: istek.append(r.url) if r.url.endswith("/kapat") else None)
    sayfa.fill("#ka", "Kuyruğu temizledim")
    sayfa.fill("#ks", "0")
    sayfa.click("#kp")
    sayfa.wait_for_function("() => /1 ile/.test(document.querySelector('#durum').textContent)")
    assert not istek and sayfa.get_attribute("#ks", "aria-invalid") == "true"
    sayfa.fill("#ks", "")   # boş bırakınca açılıştan beri geçen süre uyarısız yazılıyordu (yeniden denetim N2)
    sayfa.click("#kp")
    sayfa.wait_for_timeout(300)
    assert not istek
    sayfa.fill("#ks", "7")
    with sayfa.expect_response(re.compile("/kapat$")) as y:
        sayfa.click("#kp")
    assert y.value.json()["sure_dk"] == 7


def test_m29_isleme_al_yazilan_notu_silmez(sayfa):  # noqa: F811
    kuyruk(sayfa)
    sayfa.select_option("#fd", "atandi")
    sayfa.wait_for_timeout(500)
    sayfa.click("#kl [data-cagri]")
    bekle(sayfa, "#isleme")
    sayfa.fill("#ka", "Yarım not")
    sayfa.click("#isleme")
    sayfa.wait_for_selector("#isleme", state="detached")
    bekle(sayfa, "#kp")
    assert sayfa.input_value("#ka") == "Yarım not"


def test_m33_aciklama_onay_bekleyenlerin_yerini_soyler(sayfa):  # noqa: F811
    kuyruk(sayfa)
    m = sayfa.inner_text("#ana .alt")
    assert "onay bekleyenler sonda" not in m and "Durum süzgecinden" in m


def test_m64_suzgec_cagridan_donunce_korunur(sayfa):  # noqa: F811
    kuyruk(sayfa)
    deger = sayfa.evaluate("() => [...document.querySelector('#fl').options].at(-1).value")
    sayfa.select_option("#fl", deger)
    sayfa.select_option("#fd", "kapali")
    sayfa.wait_for_timeout(600)
    n = sayfa.locator("#kl li").count()
    sayfa.click("#kl [data-cagri]")
    sayfa.wait_for_selector("#kl", state="detached")
    bekle(sayfa, "#ana [data-sayfa=kuyruk]")
    sayfa.click("#ana [data-sayfa=kuyruk]")
    bekle(sayfa, "#kl li")
    assert sayfa.input_value("#fl") == deger and sayfa.input_value("#fd") == "kapali" and sayfa.locator("#kl li").count() == n


def test_m19_kaydedilmemis_gorusme_cevabi_silinmez(sayfa):  # noqa: F811
    git(sayfa, "devir", str(devir_ac(sayfa)))
    bekle(sayfa, "#m-ekipman")
    sayfa.evaluate("() => { document.querySelector('#gr0').closest('details').open = true; }")
    sayfa.fill("#gr0", "Önce dalga kilidine bakarım")
    sayfa.fill("#grk0", "Gece vardiyasında")
    with sayfa.expect_response(re.compile("/madde/")):
        sayfa.check("#m-ekipman")
    sayfa.wait_for_timeout(300)
    assert sayfa.is_checked("#m-ekipman")
    assert sayfa.input_value("#gr0") == "Önce dalga kilidine bakarım" and sayfa.input_value("#grk0") == "Gece vardiyasında"
    assert sayfa.is_visible("#gr0")


def test_m40_gecersiz_gun_eski_sonucu_birakmaz(sayfa):  # noqa: F811
    git(sayfa, "giderse")
    bekle(sayfa, "#gs .izgara")
    istek = []
    sayfa.on("request", lambda r: istek.append(r.url) if r.url.endswith("ya-giderse") else None)
    for v in ("0", "", "-3", "100000", "2.5"):
        sayfa.fill("#gg", v)
        sayfa.click("#gh")
        sayfa.wait_for_function("() => document.querySelector('#gs .uyari') && !document.querySelector('#gs .izgara')")
        assert "1 ile 365" in sayfa.inner_text("#gs")
    assert not istek
    sayfa.fill("#gg", "10")
    sayfa.click("#gh")
    bekle(sayfa, "#gs .izgara")
    assert "10 gün yoksa" in sayfa.inner_text("#gs")


def test_m41_m42_gecersiz_takvim_ayari_eski_takvimi_birakmaz(sayfa):  # noqa: F811
    git(sayfa, "plan")
    bekle(sayfa, "#ps .hafta")
    sayfa.evaluate("() => document.querySelectorAll('#ana details').forEach(d => d.open = true)")
    sayfa.select_option("#tot", "3")       # haftalık sınır 2: sunucu reddeder
    sayfa.wait_for_function("() => /Oturum süresi/.test(document.querySelector('#ps').textContent) && !document.querySelector('#ps .hafta')")
    sayfa.select_option("#tot", "1")
    bekle(sayfa, "#ps .hafta")
    sayfa.fill("#tsin", "0")
    sayfa.press("#tsin", "Tab")
    sayfa.wait_for_function("() => /0,5 ile 40/.test(document.querySelector('#ps').textContent) && !document.querySelector('#ps .hafta')")


def test_m45_gecersiz_dokum_eski_analizi_birakmaz(sayfa):  # noqa: F811
    git(sayfa, "ekibim")
    bekle(sayfa, "#do")
    sayfa.click("#do")
    bekle(sayfa, "#ds .izgara")
    sayfa.fill("#dt", "merhaba dünya")
    sayfa.click("#da")
    bekle(sayfa, "#ds .uyari")
    assert "Eksik sütun" in sayfa.inner_text("#ds") and not sayfa.query_selector("#ds .izgara") and not sayfa.hatalar


def test_m49_tam_liste_once_sorar(sayfa):  # noqa: F811
    git(sayfa, "cihaz")
    bekle(sayfa, "#envyukle", "attached")
    sayfa.evaluate("() => document.querySelector('#envcsv').closest('details').open = true")
    sayfa.fill("#envcsv", "no;tür;model;tesis\nEL-014;terminal;Zebra TC52;Gebze Ana Dağıtım Merkezi")
    sayfa.check("#envtam")
    sayfa.click("#envyukle")
    sayfa.wait_for_function("() => /hurdaya ayrılacak/.test(document.querySelector('#envsonuc').textContent)")
    sayi = "async () => (await (await fetch('/api/cihazlar/ozet')).json()).cihaz_sayisi"
    assert sayfa.evaluate(sayi) > 30
    sayfa.click("#envyukle")
    sayfa.wait_for_function("() => /hurdaya ayrıldı/.test(document.querySelector('#durum').textContent)")
    assert sayfa.evaluate(sayi) == 1


def test_m58_isten_cikis_kisi_ve_onay_ister(sayfa):  # noqa: F811
    git(sayfa, "otomasyon")
    bekle(sayfa, "#cikis")
    istek = []
    sayfa.on("request", lambda r: istek.append(r.url) if r.url.endswith("isten-cikis") else None)
    assert sayfa.input_value("#cad") == ""
    sayfa.click("#cikis")
    sayfa.wait_for_timeout(200)
    assert not istek
    adlar = sayfa.evaluate("() => [...document.querySelector('#cad').options].slice(1, 3).map(o => o.value)")
    sayfa.select_option("#cad", adlar[0])
    sayfa.click("#cikis")
    sayfa.select_option("#cad", adlar[1])   # seçim değişti: onay yeniden istenir
    sayfa.click("#cikis")
    sayfa.wait_for_timeout(200)
    assert not istek and adlar[1] in sayfa.inner_text("#cikis")
    with sayfa.expect_response(re.compile("isten-cikis")) as y:
        sayfa.click("#cikis")
    assert y.value.ok


def test_m53_yarim_cagri_silinmez(sayfa):  # noqa: F811
    git(sayfa, "cagri")
    bekle(sayfa, "#metin")
    sayfa.fill("#metin", "Yazıcı etiketleri boş çıkarıyor")
    git(sayfa, "risk")
    bekle(sayfa, "#rliste")
    git(sayfa, "cagri")
    bekle(sayfa, "#metin")
    assert sayfa.input_value("#metin") == "Yazıcı etiketleri boş çıkarıyor"
    sayfa.click("#menu-dugme")   # telefonda dil menüdedir (EM-06)
    sayfa.click("#dil")
    sayfa.wait_for_selector("html[lang=en] #metin")
    assert sayfa.input_value("#metin") == "Yazıcı etiketleri boş çıkarıyor"


def test_m23_kayitli_izin_silinir(sayfa):  # noqa: F811
    git(sayfa, "izin")
    bekle(sayfa, "[data-izin-sil]")
    n = sayfa.locator("[data-izin-sil]").count()
    sayfa.locator("[data-izin-sil]").first.click()
    assert sayfa.locator("[data-izin-sil]").count() == n
    with sayfa.expect_response(re.compile(r"/izin/\d+/sil")):
        sayfa.locator("[data-izin-sil]").first.click()
    sayfa.wait_for_function("n => document.querySelectorAll('[data-izin-sil]').length === n", arg=n - 1)


def test_m6_kapsama_sayisi_vardiya_degil_hucre(sayfa):  # noqa: F811
    git(sayfa, "risk")
    bekle(sayfa, "#rliste")
    o = sayfa.locator("summary", has_text="yerinde kapsama").inner_text()
    assert re.search(r"18 vardiya ve iş türünden .* 12 tanesinde yerinde kimse yok, 4 tanesinde tek", o), o


def test_m93_m94_odak_ve_duyuru(sayfa):  # noqa: F811
    assert sayfa.get_attribute("#ana", "aria-live") is None
    assert sayfa.locator("h1").count() == 1
    sayfa.focus("#nav [data-alan=riskler]")
    sayfa.keyboard.press("Enter")
    bekle(sayfa, "#rliste")
    sayfa.wait_for_function("() => document.querySelector('#duyuru').textContent === 'Risk haritası'")
    assert sayfa.evaluate("() => document.activeElement.dataset.alan") == "riskler"
    assert sayfa.title() == "Risk haritası · Emanet"
    sayfa.focus("#ana [data-sayfa]")          # içerikteki düğme: odak yeni ekranın başlığına geçer
    sayfa.keyboard.press("Enter")
    sayfa.wait_for_function("() => document.activeElement.matches('#ana h2')")


def test_m52_ingilizce_indirme_baglantisi(adres, sayfa):  # noqa: F811
    sayfa.goto(adres + "?lang=en#plan")
    bekle(sayfa, "#ps a[download]")
    assert "lang=en" in sayfa.get_attribute("#ps a[download]", "href")
    sayfa.goto(adres + "?lang=en#risk")
    bekle(sayfa, "a[href*='risk.csv']", "attached")
    assert "lang=en" in sayfa.get_attribute("a[href*='risk.csv']", "href")


def test_rolun_goremedigi_sayfanin_adresi_ana_sayfaya_doner(adres, sayfa):  # noqa: F811
    """Çağrı açan #risk adresiyle gelince Kuyruk açılır; adres de #kuyruk olur (25 Aralık 2026: adres #risk kalıyordu,
    rol × ekran okuma testi de içerik başka sayfa olduğu için bunu göremiyordu)."""
    sayfa.evaluate("fetch('/api/oturum', {method: 'POST', headers: {'content-type': 'application/json'}, body: JSON.stringify({islem: 'demo', rol: 'talep'})})")
    sayfa.goto(adres + "#kuyruk")
    sayfa.reload()
    bekle(sayfa, "#kl")
    for hedef in ("#risk", "#kullanicilar"):
        sayfa.goto(adres + hedef)            # aynı belgede adres değişimi: popstate yolu
        sayfa.wait_for_function("() => location.hash === '#kuyruk'", timeout=15000)
        sayfa.goto("about:blank")
        sayfa.goto(adres + hedef)            # yeni açılış: ilk yükleme yolu
        sayfa.wait_for_function("() => location.hash === '#kuyruk'", timeout=15000)
    assert not sayfa.hatalar
