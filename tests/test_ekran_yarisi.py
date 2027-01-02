"""Çağrı aç ekranında ekran geçiş yarışı: tarayıcıda yakalanmamış JavaScript hatası olmamalı.

Neden: kullanıcı gibi deneyen ajan (ortak gece yük testi, 4–5 Aralık 2026, iki gece üst üste) acan/cagri_ac'ta
"Cannot set properties of null (setting 'innerHTML')" ve "Cannot read properties of null (reading 'value')" buldu.
Kök neden: ekranın geç gelen yanıtları ve zamanlayıcıları (öneri 350 ms, yer, cihaz) ekran değiştikten sonra artık
olmayan öğelere (#atama, #oncelik, #acan) dokunuyordu. İki yol:
  1. "Çağrıyı aç" başarılı olunca #ana git() olmadan değişir; bekleyen önizleme/öncelik yanıtı #atama'ya yazar.
  2. Metin yazıldıktan sonra 350 ms dolmadan başka ekrana geçilir; zamanlayıcı #acan.value okur.
Yük altında yanıtlar yavaşladığı için bu yarışlar yalnız gece testinde görünüyordu; burada yanıt yapay olarak geciktirilir.

Çalıştırma: python -m pytest -q tests/test_ekran_yarisi.py (Playwright ve Chromium gerekir; yoksa test atlanır).
"""
import os
import socket
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

import pytest

sync_api = pytest.importorskip("playwright.sync_api")

KOK = Path(__file__).resolve().parent.parent
METIN = "Yazıcı etiketleri boş çıkarıyor, ribon bitmiş olabilir"


def _bos_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@pytest.fixture(scope="module")
def adres():
    port = _bos_port()
    # Bütün testler tek adresten bir dakikada ~50 yazma yapar; demo sınırı 40 (429 "Çok fazla istek"). Kurum sınırıyla koşar.
    env = {**os.environ, "PORT": str(port), "HOST": "127.0.0.1", "EMANET_ISTEK_SINIRI": "400"}
    p = subprocess.Popen([sys.executable, "-m", "emanet"], cwd=KOK, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    url = f"http://127.0.0.1:{port}/"
    try:
        for _ in range(120):
            try:
                if urllib.request.urlopen(url + "healthz", timeout=2).status == 200:
                    break
            except OSError:
                time.sleep(0.5)
        else:
            pytest.skip("emanet sunucusu açılmadı")
        yield url
    finally:
        p.terminate()
        p.wait(10)


@pytest.fixture()
def sayfa(adres):
    with sync_api.sync_playwright() as pw:
        try:
            tarayici = pw.chromium.launch()
        except Exception as e:  # Chromium kurulu değil: yerelde atlanır, CI'da (TARAYICI_TESTI_ZORUNLU=1) düşer
            if os.environ.get("TARAYICI_TESTI_ZORUNLU") == "1":
                raise
            pytest.skip(f"Chromium yok: {e}")
        s = tarayici.new_page(viewport={"width": 390, "height": 844})
        s.hatalar = []
        s.on("pageerror", lambda e: s.hatalar.append(str(e)))
        s.goto(adres)
        s.wait_for_selector("#nav button[data-alan]")
        yield s
        tarayici.close()


def _cagri_ekrani(s):
    s.click("#nav button[data-alan=cagrilar]")
    s.click("#altnav button[data-sayfa=cagri]")
    s.wait_for_selector("#metin")


def _geciktir(s, desen, sn):
    def isle(route):
        time.sleep(sn)
        route.continue_()
    s.route(desen, isle)


def test_acildiktan_sonra_gec_gelen_onizleme_yeni_ekrana_dokunmaz(sayfa):
    _cagri_ekrani(sayfa)
    sayfa.fill("#metin", METIN)
    sayfa.wait_for_selector("#oneri [data-kat], #asama2 #ac", timeout=15000)
    if not sayfa.query_selector("#asama2 #ac"):
        sayfa.click("#oneri [data-kat]")
    sayfa.wait_for_selector("#asama2 #ac")
    for grup in sayfa.query_selector_all("#asama2 .secim"):
        dugme = grup.query_selector("button")
        if dugme:
            dugme.click()
    for kutu in sayfa.query_selector_all("#asama2 input[data-metin-cevap]"):
        if not kutu.input_value():
            kutu.fill("Paketleme hattı 2")
    if sayfa.query_selector("#yer"):
        sayfa.fill("#yer", "sevkiyat rampası 4")
    sayfa.wait_for_function("() => !document.querySelector('#ac').disabled")
    # Önizleme ve öncelik yanıtları geç gelsin (yük altındaki gibi), sonra ekip seçimi değişip hemen çağrı açılsın
    _geciktir(sayfa, "**/api/cagri/onizle", 1.5)
    _geciktir(sayfa, "**/api/cagri/oncelik", 1.5)
    cip = sayfa.query_selector("#asama2 [data-cevap]:not([aria-pressed=true])")
    if cip:
        cip.click()
    sayfa.click("#ac")
    sayfa.wait_for_selector("h2:has-text('açıldı')")
    sayfa.wait_for_timeout(2500)
    assert sayfa.hatalar == []


def test_yazip_hemen_baska_ekrana_gecince_hata_yok(sayfa):
    _cagri_ekrani(sayfa)
    sayfa.fill("#metin", METIN)   # öneri 350 ms sonra istenir
    sayfa.click("#nav button[data-alan=riskler]")
    sayfa.wait_for_timeout(1200)
    assert sayfa.hatalar == []


def test_oneri_beklerken_baska_ekrana_gecince_hata_yok(sayfa):
    _cagri_ekrani(sayfa)
    _geciktir(sayfa, "**/api/cagri/oneri", 1.5)
    sayfa.fill("#metin", METIN)
    sayfa.wait_for_timeout(500)   # öneri isteği yolda
    sayfa.click("#nav button[data-alan=bugun]")
    sayfa.wait_for_timeout(2500)
    assert sayfa.hatalar == []



def test_ya_giderse_risk_beklerken_plana_gecince_plan_ezilmez(sayfa):
    """İngilizce testinde CI'da ara sıra: "plan: Cannot set properties of null" (hesapla, takipYukle; 9-10 Aralık 2026).
    "Ya giderse" kişi verilmeden açılınca önce /api/risk'i bekler. Kullanıcı o sırada başka ekrana geçerse api()
    Eskidi fırlatıyordu ama CIZ.giderse içindeki try/catch onu yutup sayfayı yine de #ana'ya yazıyordu: yeni ekran
    (plan) siliniyor, planın bekleyen yanıtları artık olmayan #pozet / #ptk'ye yazıyordu."""
    # Gecikme sayfanın içinde (sync route.continue_ bekletmesi Playwright'ı da durdurur); git() beklenmez
    sayfa.evaluate("""() => { const o = window.fetch; window.fetch = (u, a) => String(u).includes('/api/risk')
      ? new Promise((r) => setTimeout(r, 1500)).then(() => o(u, a)) : o(u, a); }""")
    sayfa.evaluate("() => { git('giderse'); }")
    sayfa.wait_for_timeout(300)            # /api/risk yolda
    sayfa.evaluate("() => { git('plan'); }")
    sayfa.wait_for_timeout(4000)
    assert sayfa.hatalar == []
    assert sayfa.query_selector("#pozet") is not None, "plan ekranı başka ekranın geç yanıtıyla ezildi"

# Telefon (360 px, %125 yazı): yatay kaydırma olmamalı. Ajanın telefon personası çağrı açıldı ekranında 66–101 px,
# eğitim ekranında 5 px taşma buldu (uzun cihaz no ve soru adı, ölçü kutusundaki uzun değer).
def _tasma(s):
    s.add_style_tag(content="html{font-size:125%!important}")
    return s.evaluate("() => document.documentElement.scrollWidth - document.documentElement.clientWidth")


def test_telefonda_cagri_acildi_ekrani_tasmaz(sayfa):
    sayfa.set_viewport_size({"width": 360, "height": 740})
    _cagri_ekrani(sayfa)
    sayfa.fill("#metin", "El terminali ağa bağlanmıyor, wifi simgesi gri")
    sayfa.wait_for_selector("#oneri [data-kat], #asama2 #ac", timeout=15000)
    if not sayfa.query_selector("#asama2 #ac"):
        sayfa.click("#oneri [data-kat]")
    sayfa.wait_for_selector("#asama2 #ac")
    for grup in sayfa.query_selector_all("#asama2 .secim"):
        dugme = grup.query_selector("button")
        if dugme:
            dugme.click()
    for kutu in sayfa.query_selector_all("#asama2 input[data-metin-cevap]"):
        if not kutu.input_value():
            kutu.fill("PAKETLEME-HATTI-2-UZUN-CIHAZ-NO")
    if sayfa.query_selector("#yer"):
        sayfa.fill("#yer", "sevkiyat rampası 4")
    sayfa.wait_for_function("() => !document.querySelector('#ac').disabled")
    sayfa.click("#ac")
    sayfa.wait_for_selector("h2:has-text('açıldı')")
    assert _tasma(sayfa) <= 4


def test_telefonda_egitim_ekrani_tasmaz(sayfa):
    sayfa.set_viewport_size({"width": 360, "height": 740})
    sayfa.click("#nav button[data-alan=egitim]")
    sayfa.wait_for_selector("main h2, main h3")
    sayfa.wait_for_load_state("networkidle")
    assert _tasma(sayfa) <= 4


def test_api_hatasini_yutan_catch_eskidi_yi_geri_firlatir():
    """Kaynak denetimi: `try { … await api(…) … } catch { … }` api'nin Eskidi'sini (kullanıcı başka ekrana geçti)
    yutarsa kod eski ekranı yeni ekranın üstüne yazar. Böyle bir catch ya Eskidi'yi geri fırlatır ya da hemen döner."""
    import re
    kaynak = (KOK / "web" / "app.js").read_text(encoding="utf-8")
    sorunlu = []
    for m in re.finditer(r"try \{([^{}]*await api\([^{}]*)\}\s*catch(?: \((\w+)\))? \{([^{}]*)\}", kaynak):
        govde = m.group(3)
        if "Eskidi" not in govde and "return" not in govde:
            sorunlu.append(kaynak.count("\n", 0, m.start()) + 1)
    assert not sorunlu, f"Eskidi'yi yutan catch (satır): {sorunlu}"


def _rolle_gir(s, rol):
    s.evaluate("async rol => (await fetch('/api/oturum', {method: 'POST', headers: {'Content-Type': 'application/json'},"
               " body: JSON.stringify({islem: 'demo', rol})})).status", rol)
    s.reload()
    s.wait_for_selector("#nav button[data-alan]")


def test_cagri_acan_konuyu_kendi_secince_hata_yok(sayfa):
    """Ön test (18 Aralık 2026): çağrı açana giden önizlemede kişi sıralaması ve çözen adları yok (iç bilgi); atama ve
    "geçmişte nasıl çözüldü" kartı bu alanları okuyup "Cannot read properties of undefined (reading 'map')" veriyordu.
    Kime gideceği ve çözüm adımları boş kalıyordu."""
    _rolle_gir(sayfa, "talep")
    sayfa.goto(sayfa.url.split("#")[0] + "#cagri")
    sayfa.wait_for_selector("#metin")
    sayfa.fill("#metin", "bir sorun var bakar mısınız")
    sayfa.wait_for_selector("#oneri [data-kat]", timeout=15000)
    sayfa.click("#oneri [data-kat]")
    sayfa.wait_for_function("() => document.querySelector('#atama') && document.querySelector('#atama').innerText.trim()")
    sayfa.wait_for_timeout(800)
    assert sayfa.hatalar == []
    assert "sıralaması" not in sayfa.inner_text("#atama"), "çağrı açana modelin kişi sıralaması gösterilmez"


def test_lider_izin_ekraninda_yalniz_kendi_ekibi(sayfa):
    """Ön test (18 Aralık 2026): İzin ekranı bütün çalışanları listeliyor, varsayılan kişi başka ekipten geliyordu:
    açılır açılmaz 403 ve yakalanmamış hata."""
    _rolle_gir(sayfa, "lider")
    sayfa.goto(sayfa.url.split("#")[0] + "#izin")
    sayfa.wait_for_selector("#ik")
    sayfa.wait_for_timeout(1500)
    assert sayfa.hatalar == []
    gruplar = sayfa.eval_on_selector_all("#ik optgroup", "g => g.map(x => x.label)")
    assert gruplar == ["BT Destek"], gruplar


def test_bosluksuz_uzun_cagri_metni_ekrani_tasirmaz(sayfa):
    """Hoyrat test (18 Aralık 2026): bir kişinin yazdığı 590 harflik tek sözcük, herkesin kuyruğunu ve çağrı ekranını
    390 px telefonda 5900 px genişletiyordu (aynı hata Kalkan'da: hata defteri "Bir kişinin uzun yazısı")."""
    cid = sayfa.evaluate("async () => (await (await fetch('/api/cagri', {method: 'POST', headers: {'Content-Type': "
                         "'application/json'}, body: JSON.stringify({metin: 'B'.repeat(590), aciliyet: 3, kategori_id: 1})})).json()).id")
    for yol in ("#kuyruk", f"#detay/{cid}"):
        sayfa.goto(sayfa.url.split("#")[0] + yol)
        sayfa.wait_for_function("() => document.body.innerText.includes('BBBBBBBBBB')", timeout=15000)
        genislik = sayfa.evaluate("() => document.documentElement.scrollWidth")
        assert genislik <= 392, (yol, genislik)
    assert sayfa.hatalar == []


# ---------------------------------------------------------------- ön test kararları (kullanıcı, 18 Aralık 2026)

def _istek(s, yol, govde=None):
    return s.evaluate("async ([y, b]) => { const r = await fetch(y, b ? {method: 'POST', headers: {'Content-Type': "
                      "'application/json'}, body: JSON.stringify(b)} : {}); return {durum: r.status, veri: await r.json()}; }",
                      [yol, govde])


def test_bolum_sefi_onayi_ekranda_yalniz_sefe_dugme(sayfa):
    """Karar 2: yazılım/yetki onayı çağrıyı açanın bölüm şefinde. Yönetici ekranında onay kartı düğmesiz, kimin onaylayacağı
    yazılı; bölüm şefi "Çağrılarım"da onayını bekleyen talebi görür ve onaylar."""
    _rolle_gir(sayfa, "yonetici")
    d = _istek(sayfa, "/api/otomasyon/senaryo", {"ad": "yetki"})["veri"]
    soru = next(m for m in d["cagri"]["otomasyon"]["mesajlar"] if m["cevap"] is None)
    assert _istek(sayfa, f"/api/mesaj/{soru['id']}/cevap", {"cevap": "Görevim değişti"})["durum"] == 200
    sayfa.goto(sayfa.url.split("#")[0] + f"#detay/{d['cagri_id']}")
    sayfa.wait_for_function("() => document.body.innerText.includes('bölüm şefi')", timeout=15000)
    metin = sayfa.inner_text("#ana")
    assert "Onayı Depolama bölüm şefi" in metin and "Bölüm şefi” rolüyle" in metin, metin[-600:]
    assert sayfa.locator("[data-cevap=Onayla]").count() == 0, "yöneticiye onay düğmesi görünmez"
    _rolle_gir(sayfa, "sef")
    sayfa.goto(sayfa.url.split("#")[0] + "#kuyruk")
    sayfa.wait_for_selector("#onayliste [data-cevap=Onayla]", timeout=15000)
    sayfa.click("#onayliste [data-cevap=Onayla]")
    sayfa.wait_for_function("() => document.querySelector('#durum') && document.querySelector('#durum').textContent.includes('Cevap iletildi')")
    sayfa.wait_for_selector("#onayliste p.kucuk", timeout=15000)
    assert sayfa.hatalar == []


def test_mudur_karari_izinli_kisiye_gerekce_ister(sayfa):
    """Karar 1: bugün izinli kişi seçicide işaretli; seçilince gerekçe alanı açılır, gerekçesiz gönderilmez."""
    _rolle_gir(sayfa, "yonetici")
    t = _istek(sayfa, "/api/tanimlar")["veri"]
    izinli = [k for k in t["kisiler"] if str(k["id"]) in t["izinli_bugun"] and k["birim"] in t["usta_birimleri"]]
    assert izinli, "demo verisinde bugün izinli destek kişisi olmalı"
    c = next(x for x in _istek(sayfa, "/api/cagri?durum=acik&limit=50")["veri"])
    assert _istek(sayfa, f"/api/cagri/{c['id']}/aktar", {"neden": "yanlis_ekip", "alan": "bilmiyorum"})["durum"] == 200
    sayfa.goto(sayfa.url.split("#")[0] + f"#detay/{c['id']}")
    sayfa.wait_for_selector("#mudurkisi", timeout=15000)
    sayfa.select_option("#mudurkisi", str(izinli[0]["id"]))
    assert sayfa.is_visible("#mudurgerekce")
    sayfa.click("#mudurbtn")
    sayfa.wait_for_timeout(500)
    assert sayfa.get_attribute("#mudurgerekce", "aria-invalid") == "true"
    sayfa.fill("#mudurgerekce", "Bu sistemi yalnız o biliyor")
    sayfa.click("#mudurbtn")
    sayfa.wait_for_function("() => document.body.innerText.includes('Bu sistemi yalnız o biliyor')", timeout=15000)
    assert sayfa.hatalar == []


def test_giris_ekraninda_kurulum_kiti_baglantisi(sayfa):
    """Karar 7: demo giriş ekranında "Kurumumda kurmak istiyorum" (kurulum kiti), TR ve EN; bölüm şefi rolü listede."""
    roller = [dict(rol=r, ad="Ad", rol_ad=a, acan_birim=None) for r, a in
              (("talep", "Çağrı açan"), ("sef", "Bölüm şefi"), ("uzman", "Destek uzmanı"), ("lider", "Ekip lideri"), ("yonetici", "Sistem yöneticisi"))]
    import json as _json
    sayfa.route("**/api/oturum", lambda r: r.fulfill(status=200, content_type="application/json",
                                                       body=_json.dumps(dict(kim=None, kip="demo", roller=roller))) if r.request.method == "GET" else r.continue_())
    for dil, yazi in (("tr", "Kurumumda kurmak istiyorum"), ("en", "I want to install it in my organisation")):
        sayfa.goto(sayfa.url.split("?")[0].split("#")[0] + f"?lang={dil}")
        sayfa.wait_for_selector("#kurulum-kiti", timeout=15000)
        assert sayfa.inner_text("#kurulum-kiti") == yazi
        assert sayfa.get_attribute("#kurulum-kiti", "href").endswith("/emanet/blob/main/kurulum/KURULUM.md")
        assert sayfa.locator("[data-rol=sef]").count() == 1
    assert sayfa.hatalar == []


@pytest.mark.parametrize("form_degisti", [False, True], ids=["ayni_form", "gec_gelen_bilgi"])
def test_ag_koparsa_ayni_cagri_iki_kez_acilmaz(sayfa, form_degisti):
    """EM-05: istek sunucuya ulaşır, yanıtı kaybolur; kullanıcı düğmeye yeniden basar. Tek çağrı açılır ve ekran bunu söyler.
    gec_gelen_bilgi (25 Aralık 2026): iki basış arasında geç dönen cihaz yanıtı formu değiştirince ikinci çağrı açılıyordu;
    yavaş makinede 8 denemenin 3'ünde. Burada değişiklik elle yapılır, sonuç makinenin hızına bağlı kalmaz."""
    from tests.yuk.senaryo import cagri_ac
    kayip = []

    def kes(yol):
        if yol.request.method != "POST" or yol.request.url.rstrip("/").split("/api/")[1] != "cagri":
            return yol.continue_()
        if not kayip:   # ilkinde sunucu çağrıyı açar ama yanıt tarayıcıya ulaşmaz
            kayip.append(yol.fetch().json()["id"])
            return yol.abort()
        return yol.continue_()

    sayfa.route("**/api/cagri", kes)
    try:
        sayfa.set_default_timeout(8000)
        cagri_ac(sayfa)   # "açıldı" başlığını bekler, yanıt kaybolduğu için gelmez
    except sync_api.TimeoutError:
        pass
    assert kayip, "çağrı isteği gönderilmedi"
    assert sayfa.is_enabled("#ac"), "bağlantı hatasından sonra düğme yeniden açılmalı"
    if form_degisti:
        sayfa.fill("#yer", "sevkiyat rampası 5")
    sayfa.click("#ac")
    sayfa.wait_for_selector(f"text=Bu çağrı zaten açılmıştı: #{kayip[0]}")
    if form_degisti:
        assert sayfa.locator("text=Sonradan değiştirdiğin alanlar eklenmedi").count(), "değişikliğin eklenmediği söylenmeli"
    sonraki = sayfa.evaluate("async (n) => (await fetch('api/cagri/' + n)).status", kayip[0] + 1)
    assert sonraki == 404, "ikinci çağrı açılmamalı"
    assert not sayfa.hatalar, sayfa.hatalar


def test_envanterde_olmayan_cihaz_secilen_modeli_silmez(sayfa):
    """Kişi modeli seçip envanterde olmayan bir numara yazınca seçimi ekranda duruyor ama çağrıya gitmiyordu (25 Aralık 2026)."""
    gonderilen = []
    sayfa.on("request", lambda r: r.method == "POST" and r.url.endswith("/api/cagri") and gonderilen.append(r.post_data_json))
    from tests.yuk.senaryo import menu
    menu(sayfa, "cagrilar", "cagri", "#metin")
    sayfa.fill("#metin", "Yazıcı etiketleri boş çıkarıyor, ribon bitmiş olabilir")
    sayfa.wait_for_selector("#asama2 [data-soru=model] button", timeout=20000)
    for grup in sayfa.query_selector_all("#asama2 .secim"):
        dugme = grup.query_selector("button")
        if dugme:
            dugme.click()
    secilen = sayfa.locator("#asama2 [data-soru=model] button[aria-pressed=true]").first.inner_text()
    with sayfa.expect_response(lambda r: "/api/cihaz/" in r.url):
        sayfa.fill("#asama2 input[data-metin-cevap=cihaz]", "YOK-999")
    sayfa.wait_for_selector("#cihazbilgi:has-text('YOK-999')")
    if sayfa.locator("#yer").count():
        sayfa.fill("#yer", "sevkiyat rampası 4")
    sayfa.click("#ac")
    try:
        sayfa.wait_for_selector("#ana h2:has-text('açıldı')", timeout=20000)
    except sync_api.TimeoutError:
        pytest.fail(f"çağrı açılmadı; gönderilen: {gonderilen}; ekran: {sayfa.inner_text('#ana')[:1500]}")
    assert gonderilen[0]["cevaplar"].get("model") == secilen


def test_arama_beklerken_ekran_degisince_hata_dusmez(sayfa):
    """Çözüm notlarında arama yazıp 300 ms dolmadan başka ekrana geçince gecikmeli arama olmayan kutuyu okuyordu
    (hoyrat testi, 26 Aralık 2026: "Cannot read properties of null (reading 'value')")."""
    from tests.yuk.senaryo import menu
    menu(sayfa, "cagrilar", "kartlar", "#q")
    sayfa.fill("#q", "ribon")
    sayfa.evaluate("document.querySelector('#altnav button[data-sayfa=kuyruk]').click()")
    sayfa.wait_for_timeout(700)
    assert sayfa.url.endswith("#kuyruk")
    assert not sayfa.hatalar, sayfa.hatalar


def test_yuzde_yuz_ekranda_yalniz_tamsa_yazilir(sayfa):
    """0,997 olasılık "%100" görünüyordu (Ocak turu, türdeş tarama)."""
    sayfa.wait_for_function("typeof yuzde === 'function'")
    assert sayfa.evaluate("[0.994, 0.997, 1, 0].map(yuzde)") == ["%99", "%99", "%100", "%0"]
    assert sayfa.evaluate("[yek(0.997, 'ini'), yek(1, 'ini')]") == ["%99’unu", "%100’ünü"]
