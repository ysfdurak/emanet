"""Yarım kalan yazı yazan hesaba aittir (2 Ocak 2027): çıkıştan sonra aynı sekmede giren kişi, öncekinin çağrı taslağını
formda görüyordu. Yazan kişi yeniden girince taslağı yerindedir; bellekteki not ve süzgeçler başka hesaba geçince kalmaz."""
import os

import pytest

pytest.importorskip("playwright.sync_api")
from test_ekran_yarisi import adres  # noqa: F401,E402  (aynı sunucu düzeneği)

YAZI = "El terminali açılmıyor, rampa 3"


@pytest.fixture(scope="module")
def giris_adresi(request):
    """Varsayılan rol kapalı sunucu: çıkışta giriş ekranı gelsin (conftest çerezsiz isteği yönetici sayar)."""
    eski = os.environ.pop("EMANET_DEMO_VARSAYILAN_ROL", None)
    try:
        yield request.getfixturevalue("adres")
    finally:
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


def test_saklama_anahtarlari_ele_alinmis():
    """Yeni bir tarayıcı kaydı eklenince karar verilsin: kişinin yazdığıysa anahtarı hesaba bağlı olmalı."""
    import re
    from pathlib import Path
    kod = (Path(__file__).parents[1] / "web" / "app.js").read_text(encoding="utf-8")
    anahtar = set(re.findall(r'(?:session|local)Storage\.(?:getItem|setItem)\(("[^"]*"(?: \+ k)?|\w+\(?\)?)', kod))
    # tur: tanıtım kutusu açık/kapalı; emanet_tesis: bu bilgisayarın deposu. İkisi de kişinin yazdığı metin değildir.
    assert anahtar == {'"emanet_" + k', '"emanet_tesis"', "taslakAnahtari()"}
    assert set(re.findall(r'sessionStorageYaz\("(\w+)"', kod)) == {"tur"}
