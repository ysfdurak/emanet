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
                  for x in (tam, tam.split()[0], tam.split()[1])}, key=len, reverse=True)
GORUNEN_JS = """([izin, trk]) => { const out = []; const trSet = new Set(trk); const w = document.createTreeWalker(document.querySelector('#ana') || document.body, NodeFilter.SHOW_TEXT);
  for (let n; (n = w.nextNode());) { if (n.parentElement.closest('[translate=no], script, style, textarea, option[value=""]')) continue;
    let t = n.textContent.replace(/“[^”]*”/g, ''); for (const k of [...izin].sort((a, b) => b.length - a.length)) t = t.split(k).join(''); if (/[çğıöşüÇĞİÖŞÜ]/.test(t) || (t.toLowerCase().match(/[a-z]+/g) || []).some(k => trSet.has(k))) out.push(n.textContent.trim().slice(0, 120)); }
  return out; }"""
# Türkçe harfsiz Türkçe kelimeler ("gece", "yok", "biliyorsan"): katalog anahtarlarında (Türkçe kaynak metin) geçip
# hiçbir İngilizce karşılıkta geçmeyen kelimeler. Sabit bir kelime listesi yerine kaynak metin kümesiyle karşılaştırılır.
_KELIME = re.compile(r"[a-z]{2,}")
_EN = {k for v in _KAT.values() for k in _KELIME.findall(str(v).lower())}
TR_KELIMELER = sorted({k for a in _KAT for k in re.findall(r"(?<![\wçğıöşü])[a-z]{2,}(?![\wçğıöşü])", a.lower())} - _EN)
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
            eksik |= set(s.evaluate(GORUNEN_JS, [IZINLI + KISILER, TR_KELIMELER]))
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
            eksik |= set(s.evaluate(GORUNEN_JS, [IZINLI + KISILER, TR_KELIMELER]))
        s.goto(adres + "?lang=en#otomasyon")
        s.wait_for_timeout(1200)
        eksik |= set(s.evaluate(GORUNEN_JS, [IZINLI + KISILER, TR_KELIMELER]))
        assert s.inner_text("#dil") == "Türkçe"
        tarayici.close()
    assert not hatalar, hatalar
    if eksik:
        (Path("/tmp") / "emanet-en-eksik.json").write_text(json.dumps(sorted(eksik), ensure_ascii=False, indent=1), encoding="utf-8")
    assert not eksik, f"İngilizce ekranda çevrilmemiş metin: {sorted(eksik)[:20]}"
