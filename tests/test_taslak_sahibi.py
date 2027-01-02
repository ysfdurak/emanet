"""Yarım kalan yazı yazan hesaba aittir (2 Ocak 2027): çıkıştan sonra aynı sekmede giren kişi, öncekinin çağrı taslağını
formda görüyordu. Yazan kişi yeniden girince taslağı yerindedir; bellekteki not ve süzgeçler başka hesaba geçince kalmaz."""
import os
import random

import pytest

pytest.importorskip("playwright.sync_api")
from test_ekran_yarisi import adres  # noqa: F401,E402  (aynı sunucu düzeneği)

YAZI = "El terminali açılmıyor, rampa 3"


@pytest.fixture(scope="module")
def giris_adresi(request):
    """Varsayılan rol kapalı sunucu: çıkışta giriş ekranı gelsin (conftest çerezsiz isteği yönetici sayar)."""
    eski = os.environ.pop("EMANET_DEMO_VARSAYILAN_ROL", None)
    os.environ["EMANET_OKUMA_SINIRI"] = "20000"   # tek adresten çok giriş çıkış
    try:
        yield request.getfixturevalue("adres")
    finally:
        del os.environ["EMANET_OKUMA_SINIRI"]
        if eski is not None:
            os.environ["EMANET_DEMO_VARSAYILAN_ROL"] = eski


@pytest.fixture()
def s(giris_adresi):
    sync_api = pytest.importorskip("playwright.sync_api")
    with sync_api.sync_playwright() as pw:
        try:
            t = pw.chromium.launch()
        except Exception as e:
            if os.environ.get("TARAYICI_TESTI_ZORUNLU") == "1":
                raise
            pytest.skip(f"Chromium yok: {e}")
        s = t.new_context(locale="tr-TR").new_page()
        s.hatalar = []
        s.on("pageerror", lambda e: s.hatalar.append(str(e)))
        s.set_default_timeout(15000)
        s.goto(giris_adresi)
        s.wait_for_selector("[data-rol]")
        yield s
        assert not s.hatalar
        t.close()


def cik(s):
    s.click("#oturum-cikis")
    s.wait_for_selector("[data-rol]")


def gir(s, rol):
    s.click(f"[data-rol={rol}]")
    s.wait_for_selector("#nav button[data-alan]")
    s.wait_for_function("r => KIM && KIM.rol === r && T", arg=rol)


def yaz(s):
    s.evaluate("() => git('cagri')")
    s.wait_for_selector("#metin")
    return s.input_value("#metin")


@pytest.mark.parametrize("dusme", ["cikis", "oturum_dustu"])
def test_taslak_yazana_aittir(s, dusme):
    gir(s, "talep")
    assert yaz(s) == ""
    s.fill("#metin", YAZI)
    if dusme == "cikis":
        cik(s)
    else:   # oturum sunucuda kapanır, sonraki istek 401 alır
        s.evaluate("""() => fetch('/api/oturum', {method: 'POST', headers: {'content-type': 'application/json'}, body: '{"islem":"cikis"}'})""")
        s.evaluate("() => { git('kuyruk'); }")
        s.wait_for_selector("[data-rol]")
    gir(s, "yonetici")
    assert yaz(s) == ""
    s.fill("#metin", "Yöneticinin yazısı")
    cik(s); gir(s, "talep")
    assert yaz(s) == YAZI
    s.reload(); s.wait_for_function("() => KIM && T")
    assert yaz(s) == YAZI


def test_bellekteki_not_ve_suzgec_baska_hesaba_gecmez(s):
    bellek = "() => [Object.keys(detayTaslak).length, Object.keys(kuyrukSuzgec).length, planDeg.kisi_yok.length, OTO_SON, olcumTesis, gonderim]"
    doldur = "() => { detayTaslak[1] = {ka: 'yarım not'}; kuyrukSuzgec.fd = 'hepsi'; planDeg.kisi_yok.push([1, 2]); OTO_SON = {cagri_id: 1}; olcumTesis = '1'; gonderim = {metin: 'x'}; }"
    gir(s, "yonetici")
    s.evaluate(doldur)
    cik(s); gir(s, "yonetici")
    assert s.evaluate(bellek)[0] == 1, "aynı kişi yeniden girince notu durur"
    cik(s); gir(s, "uzman")
    assert s.evaluate(bellek) == [0, 0, 0, None, "", None]


def _doldur(s, m):
    """Çağrı formunu gönderilebilir hâle getirir."""
    if yaz(s) != m:
        s.fill("#metin", m)
    s.wait_for_selector("#oneri [data-kat], #asama2 #ac")
    if not s.query_selector("#asama2 #ac"):
        s.click("#oneri [data-kat]")
        s.wait_for_selector("#asama2 #ac")
    for g in s.query_selector_all("#asama2 .secim"):
        if d := g.query_selector("button"):
            d.click()
    for k in s.query_selector_all("#asama2 input[data-metin-cevap]"):
        if not k.input_value():
            k.fill("PK-2")
    if s.query_selector("#yer"):
        s.fill("#yer", "rampa 4")
    s.wait_for_function("() => !document.querySelector('#ac').disabled")


class Ag:
    """Çağrı açma isteğini sunucuya iletir, yanıtını istenen anda verir ya da düşürür."""
    def __init__(self, s):
        self.s, self.bekleyen, self.acilan, self.kip, self.sayi = s, [], {}, "hemen", 0
        s.route("**/api/cagri", self.tut)

    def tut(self, y):
        if y.request.method != "POST":
            return y.continue_()
        yanit = y.fetch()
        assert yanit.ok, yanit.text()
        self.acilan.setdefault(y.request.post_data_json["metin"], set()).add(yanit.json()["id"])
        if self.kip == "kaybolur":
            y.abort()
        elif self.kip == "gec":
            self.bekleyen.append((y, yanit))
        else:
            y.fulfill(response=yanit)
        self.sayi += 1

    def gonder(self, kip):
        """Gönderir; istek sunucuda işlenip yanıtı verilene, tutulana ya da düşürülene kadar bekler."""
        self.kip, once = kip, self.sayi
        self.s.click("#ac")
        for _ in range(150):
            if self.sayi > once:
                break
            self.s.wait_for_timeout(100)
        assert self.sayi > once, "istek gitmedi"
        self.s.wait_for_timeout(250)

    def birak(self):
        for y, yanit in self.bekleyen:
            try:
                y.fulfill(response=yanit)
            except Exception:
                pass   # sayfa yenilendi: yanıtı bekleyen yok
        self.bekleyen.clear()
        self.s.wait_for_timeout(250)


M = "El terminali ağa bağlanmıyor, wifi simgesi gri"


@pytest.mark.parametrize("ara", [False, True], ids=["ayni_kisi", "araya_baskasi"])
def test_yanit_gelmeden_cikis(s, ara):
    ag = Ag(s); gir(s, "talep"); _doldur(s, M)
    ag.gonder("gec"); cik(s); ag.birak()
    assert s.locator("[data-rol]").count() and "açıldı" not in s.inner_text("#ana")
    if ara:
        gir(s, "yonetici"); assert yaz(s) == ""; cik(s)
    gir(s, "talep"); assert yaz(s) == ""
    assert len(ag.acilan[M]) == 1


@pytest.mark.parametrize("ara", [False, True], ids=["ayni_kisi", "araya_baskasi"])
def test_yaniti_kaybolan_cagri_ikinci_kez_acilmaz(s, ara):
    ag = Ag(s); gir(s, "talep"); _doldur(s, M)
    ag.gonder("kaybolur"); cik(s)
    if ara:
        gir(s, "yonetici"); cik(s)
    gir(s, "talep"); assert yaz(s) == M; _doldur(s, M)
    ag.gonder("hemen"); s.wait_for_function("() => durum.sayfa === 'detay'")
    assert len(ag.acilan[M]) == 1 and yaz(s) == ""


def test_yarim_cozum_notu_araya_baskasi_girse_de_durur(s):
    gir(s, "uzman")
    no = s.evaluate("""async () => { const r = await (await fetch('/api/cagri?limit=200')).json(); const l = Array.isArray(r) ? r : Object.values(r).find(Array.isArray);
      return l.filter(c => c.durum === 'acik' && islemYetkisi(c)).map(c => c.id)[0] ?? null; }""")
    assert no, "uzmanın açık çağrısı yok"
    ac = lambda: (s.evaluate("i => git('detay', String(i))", no), s.wait_for_selector("#ka"))
    ac(); s.fill("#ka", "yarım çözüm notu"); cik(s)
    gir(s, "yonetici"); ac(); assert s.input_value("#ka") == ""; cik(s)
    gir(s, "uzman"); ac(); assert s.input_value("#ka") == "yarım çözüm notu"


def _dus(s):
    s.evaluate("""() => fetch('/api/oturum', {method: 'POST', headers: {'content-type': 'application/json'}, body: '{"islem":"cikis"}'})""")


def test_oturum_dusup_giris_ekrani_gecikirken_yazilan_da_saklanir(s):
    gir(s, "talep"); yaz(s); s.fill("#metin", YAZI)
    bekleyen = []
    s.route("**/api/oturum", lambda y: bekleyen.append(y) if y.request.method == "GET" else y.continue_())
    _dus(s)
    s.evaluate("() => { api('tanimlar').catch(() => {}); }")   # 401: giriş ekranı istenir, yanıtı gecikir
    s.wait_for_function("() => !KIM")
    s.locator("#metin").press_sequentially(" çok acil")
    son = s.input_value("#metin")
    assert son != YAZI and not s.hatalar
    for _ in range(50):
        if bekleyen:
            break
        s.wait_for_timeout(100)
    for y in bekleyen:
        y.continue_()
    s.unroute("**/api/oturum"); s.wait_for_selector("[data-rol]")
    gir(s, "yonetici"); assert yaz(s) == ""; cik(s)
    gir(s, "talep"); assert yaz(s) == son


def test_eski_oturumun_gec_401_yaniti_yeniden_girenin_ekranini_bozmaz(s):
    gir(s, "talep")
    bekleyen = []
    s.route("**/api/tanimlar", lambda y: y.continue_() if bekleyen else bekleyen.append(y))
    s.evaluate("() => { api('tanimlar').catch(() => {}); }")
    for _ in range(50):
        if bekleyen:
            break
        s.wait_for_timeout(100)
    assert bekleyen, "istek tutulamadı"
    cik(s); gir(s, "talep")
    yaz(s); s.evaluate("() => { document.querySelector('#metin').dataset.iz = 'ayni'; }")
    bekleyen[0].fulfill(status=401, content_type="application/json", body='{"detail": "Oturum yok"}')
    s.wait_for_timeout(1000)
    assert s.evaluate("() => !!KIM") and not s.locator("[data-rol]").count()
    assert s.get_attribute("#metin", "data-iz") == "ayni", "açık form yeniden çizildi, doldurulan cevaplar gider"


def rastgele(s, tohum, adim=14):
    """Gönder (yanıt hemen, geç, kayıp), çık, oturum düşsün, başkası girsin, dön, yenile, başka ekran: her sırada aynı yazı bir kez çağrı olur."""
    R, ag, kim, n, iz = random.Random(tohum), Ag(s), None, 0, []
    yazi = {"talep": "", "yonetici": ""}   # formda görünmesi beklenen; None: gönderildi, yanıtı belirsiz (durabilir de silinebilir de)
    son = {"talep": "", "yonetici": ""}
    sayfada = None   # bu sayfa yüklemesinde girmiş hesap; başkası girince ya da yenilenince yoldaki yanıtı bekleyen kalmaz

    def birak():
        gelen = {y.request.post_data_json["metin"] for y, _ in ag.bekleyen}
        ag.birak()
        if sayfada and son[sayfada] in gelen:
            yazi[sayfada] = ""   # yanıt bu sayfaya ulaştı: gönderilmiş yazı silinmiş olmalı
    for _ in range(adim):
        if kim is None:
            kim = R.choice(["talep", "talep", "yonetici"]); gir(s, kim); iz.append("gir " + kim)
            if sayfada not in (None, kim):
                ag.bekleyen.clear()
            sayfada = kim
        else:
            is_ = R.choice(["yaz", "gonder", "gonder", "cik", "cik", "dus", "yenile", "gez", "birak"]); iz.append(is_)
            if is_ == "yaz":
                n += 1; yaz(s); son[kim] = yazi[kim] = f"{M} {tohum}-{n} {kim}"; s.fill("#metin", yazi[kim])
            elif is_ == "gonder":
                if not yaz(s):
                    n += 1; son[kim] = f"{M} {tohum}-{n} {kim}"
                _doldur(s, son[kim]); kip = R.choice(["hemen", "gec", "kaybolur"]); iz[-1] += " " + kip
                ag.gonder(kip)
                yazi[kim] = {"hemen": "", "gec": None, "kaybolur": son[kim]}[kip]
            elif is_ == "cik":
                cik(s); kim = None
            elif is_ == "dus":
                s.evaluate("""() => fetch('/api/oturum', {method: 'POST', headers: {'content-type': 'application/json'}, body: '{"islem":"cikis"}'})""")
                s.evaluate("() => { git('kuyruk'); }"); s.wait_for_selector("[data-rol]"); kim = None
            elif is_ == "yenile":
                s.reload(); s.wait_for_function("() => KIM && T"); ag.bekleyen.clear()
            elif is_ == "gez":
                s.evaluate("() => git('kuyruk')")
            else:
                birak()
        if R.random() < .3:
            birak(); iz.append("(yanıt)")
        ne = f"tohum {tohum}: {' > '.join(iz)}"
        for m, no in ag.acilan.items():
            assert len(no) == 1, f"{m}: {no}; {ne}"
        if kim is None:
            assert s.locator("[data-rol]").count(), "giriş ekranı yok; " + ne
        else:
            oteki = "yonetici" if kim == "talep" else "talep"
            if R.random() < .5:
                f = yaz(s)
                assert not f.endswith(oteki), ne
                assert f == yazi[kim] if yazi[kim] is not None else f in ("", son[kim]), f"{f!r} beklenen {yazi[kim]!r}; {ne}"
    ag.birak()
    s.unroute("**/api/cagri")


@pytest.mark.parametrize("tohum", range(4))
def test_rastgele_siralama(s, tohum):
    rastgele(s, tohum)


def test_otomatik_kurulum_notu_ingilizce():
    from emanet import i18n
    from emanet.katalog import YAZILIM_KATALOGU
    i18n.katalog_yukle(str(__import__("pathlib").Path(__file__).parents[1] / "web" / "i18n-en.js"))
    j = i18n.dil_ayarla("en")
    try:
        for y in YAZILIM_KATALOGU:   # ekran notu satır satır çevirir
            assert i18n.desen_cevir(f"{y['ad']} PC-014 cihazına otomatik kuruldu") == f"Installed automatically: {y['ad']} PC-014"
            assert i18n.desen_cevir(f"{y['ad']} PC-014 cihazına otomatik kuruldu (yönetici onaylı)") == f"Installed automatically (manager approved): {y['ad']} PC-014"
    finally:
        i18n.dil_geri_al(j)


def test_saklama_anahtarlari_ele_alinmis():
    """Yeni bir tarayıcı kaydı eklenince karar verilsin: kişinin yazdığıysa anahtarı hesaba bağlı olmalı."""
    import re
    from pathlib import Path
    kod = (Path(__file__).parents[1] / "web" / "app.js").read_text(encoding="utf-8")
    anahtar = set(re.findall(r'(?:session|local)Storage\.(?:getItem|setItem)\(("[^"]*"(?: \+ k)?|\w+(?:\(\))?)', kod))
    # tur: tanıtım kutusu açık/kapalı; emanet_tesis: bu bilgisayarın deposu. İkisi de kişinin yazdığı metin değildir.
    assert anahtar == {'"emanet_" + k', '"emanet_tesis"', "anahtar"}
    assert set(re.findall(r'sessionStorageYaz\("(\w+)"', kod)) == {"tur"}
