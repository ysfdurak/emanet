"""İngilizce arayüz (Aralık 2026): her ekranda çevrilmemiş metin kalmamalı.

Kaynak denetimi (CI): python3 tools/i18n/i18n_kontrol.py — koddaki her __() iletisinin İngilizcesi katalogda mı.
Bu test çalışırken oluşanı yakalar: ?lang=en ile bütün ekranlar açılır; i18nEksik() (katalogda olmayan ileti) boş,
ekranda görünen metinde Türkçe harf ve Türkçe harfsiz Türkçe kelime ("gece", "yok", "biliyorsan": katalogdaki Türkçe metinde geçip İngilizcede geçmeyen) yok (kullanıcının yazdığı çağrı metni translate="no" içinde ya da “…” alıntısında, örnek kişi adları ve
izinli özel adlar hariç). Sunucu iletileri: tarayıcı X-Dil: en gönderir, sunucu __() ile İngilizce üretir; yazma
isteğinde Türkçe saklanan metin __d() ile katalog deseninden çevrilir. Çalıştırma: python -m pytest -q tests/test_ingilizce.py (Playwright + Chromium).
"""
import json
import os
import re
from pathlib import Path

import pytest

sync_api = pytest.importorskip("playwright.sync_api")
from test_ekran_yarisi import adres  # noqa: F401,E402  (aynı sunucu düzeneği)

KOK = Path(__file__).resolve().parent.parent
# Görünen metinde Türkçe harf: translate="no" içi (kullanıcı metni), kişi adları ve izinli özel adlar sayılmaz
IZINLI = json.loads((KOK / "i18n.json").read_text(encoding="utf-8")).get("turkce_izin", [])
# Örnek veri kişi adları (katalog ve veri üreticisindeki "Ad Soyad" dizeleri, tek başına ad da)
_AD = r'[A-ZÇĞİÖŞÜ][a-zçğıöşü]+'
# Yalnız kişi kayıtlarındaki adlar (tuple'ın ilk öğesi): rol adları ("Bakım Teknisyeni") çevrilmeli, izin dışı
_KAT = (KOK / "web" / "i18n-en.js").read_text(encoding="utf-8")
_KAT = json.loads(_KAT[_KAT.index("{"):_KAT.rindex("}") + 1])
# "Ad Soyad" biçimindeki örnek veri değerlerinden katalogda karşılığı olmayanlar kişi adıdır (rol ve birim adları katalogda)
KISILER = sorted({x for f in ("katalog.py", "veri_uret.py")
                  for tam in re.findall(rf'"({_AD} {_AD})"', (KOK / "emanet" / f).read_text(encoding="utf-8")) if tam not in _KAT
                  for x in (tam, tam.split()[0], tam.split()[1])}
                 # Örnek kişiler ortak evrenden gelir (sablonlar/evren): adları ve ad parçaları özel addır
                 | {x for k in json.loads((KOK / "emanet" / "evren.json").read_text(encoding="utf-8"))["kisiler"]
                    for x in (k["ad"], *k["ad"].split())}, key=len, reverse=True)
# Görünen Türkçe metin: ortak yardımcı (ysfdurak.com/araclar/i18n/gorunen_turkce.js): Türkçe harf ya da katalogdaki Türkçe
# iletilerde geçip İngilizce karşılıklarda geçmeyen kelime ("gece", "oturum"). translate="no" ve “…” alıntısı sayılmaz.
GORUNEN_JS = (KOK / "tools" / "i18n" / "gorunen_turkce.js").read_text(encoding="utf-8")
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
        nerede = ["açılış"]
        # Yığın ve ekran adı: CI'da ara sıra düşen yarış hatası ("Cannot set properties of null") hangi satırda, belli olsun
        s.on("pageerror", lambda e: hatalar.append(f"{nerede[0]}: {e} | {(e.stack or '').splitlines()[1:3]}"))
        s.goto(adres + "?lang=en")
        s.wait_for_selector("#nav button[data-alan]")
        eksik = set(s.evaluate("i18nEksik()"))
        for ekran in EKRANLAR:
            nerede[0] = ekran
            s.goto(adres + "?lang=en#" + ekran)
            s.wait_for_timeout(1200)
            eksik |= set(s.evaluate("i18nEksik()"))
            eksik |= set(s.evaluate(GORUNEN_JS, {"izin": IZINLI + KISILER, "kok": "#ana"}))
            if ekran == "risk":
                (KOK / "docs" / "ekranlar").mkdir(parents=True, exist_ok=True)
                s.screenshot(path=str(KOK / "docs" / "ekranlar" / "risk-en.png"), full_page=True)
        # Yazma akışı: İngilizce kipte çağrı aç ve otomasyon senaryosu çalıştır. Sunucu bunları Türkçe saklar
        # (her dilde aynı kayıt); ekranda __d() katalog deseninden İngilizceye çevirir.
        s.goto(adres + "?lang=en#genel")
        s.wait_for_selector("#nav button[data-alan]")
        yaz = s.evaluate("""async () => {
          const p = (yol, g) => fetch('/api/' + yol, {method: 'POST', headers: {'content-type': 'application/json'}, body: JSON.stringify(g)}).then(r => r.json());
          const c = await p('cagri', {metin: 'El terminali ağa bağlanmıyor, A koridoru', acan_birim: 'Depolama'});
          const o = await p('otomasyon/senaryo', {ad: 'sifre'});
          return [c.id, o.cagri_id, c.acan_birim || ''];
        }""")
        for cagri in yaz[:2]:
            nerede[0] = f"detay {cagri}"
            s.evaluate("id => git('detay', id)", cagri)
            s.wait_for_timeout(1200)
            eksik |= set(s.evaluate("i18nEksik()"))
            eksik |= set(s.evaluate(GORUNEN_JS, {"izin": IZINLI + KISILER, "kok": "#ana"}))
        s.goto(adres + "?lang=en#otomasyon")
        s.wait_for_timeout(1200)
        eksik |= set(s.evaluate(GORUNEN_JS, {"izin": IZINLI + KISILER, "kok": "#ana"}))
        assert s.inner_text("#dil") == "Türkçe"
        tarayici.close()
    assert not hatalar, hatalar
    if eksik:
        (Path("/tmp") / "emanet-en-eksik.json").write_text(json.dumps(sorted(eksik), ensure_ascii=False, indent=1), encoding="utf-8")
    assert not eksik, f"İngilizce ekranda çevrilmemiş metin: {sorted(eksik)[:20]}"


def test_ingilizce_katalog_yalniz_ingilizcede_iner(adres):  # noqa: F811
    """Katalog sıkıştırılmış ~80 KB ve ilk boyamadan önce çalışır: Türkçe ziyaretçi onu indirmemeli (14 Aralık 2026, LCP)."""
    with sync_api.sync_playwright() as pw:
        try:
            tarayici = pw.chromium.launch()
        except Exception as e:
            if os.environ.get("TARAYICI_TESTI_ZORUNLU") == "1":
                raise
            pytest.skip(f"Chromium yok: {e}")
        s = tarayici.new_page()
        istek, hatalar = [], []
        s.on("request", lambda r: istek.append(r.url))
        s.on("pageerror", lambda e: hatalar.append(str(e)))

        def katalog():
            return [u for u in istek if u.endswith("/i18n-en.js")]

        s.goto(adres)
        s.wait_for_selector("#nav button[data-alan]")
        assert not katalog() and s.evaluate("DIL") == "tr"
        s.click("#dil")  # kullanıcının yolu: düğme sayfayı İngilizce yeniden açar
        s.wait_for_selector("html[lang=en] #nav button[data-alan]")
        assert len(katalog()) == 1 and s.inner_text("#dil") == "Türkçe"
        s.goto(adres)  # seçim hatırlanır (localStorage)
        s.wait_for_selector("#nav button[data-alan]")
        assert len(katalog()) == 2 and s.evaluate("Object.keys(I18N_EN).length") > 1000
        assert not hatalar, hatalar
        tarayici.close()
