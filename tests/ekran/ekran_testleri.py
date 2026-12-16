#!/usr/bin/env python3
"""Ekran testleri: birim testlerinin göremediği, parçalar arasındaki beş hata türü.
Kaynak: ysfdurak.com/sablonlar/ekran-testleri/ekran_testleri.py

  esit      aynı sayı bütün ekranlarda aynı mı
  dil       aynı ekranın Türkçe ve İngilizce sayıları eşit mi (çeviriye bağlı hesap, dile göre değişen varsayılan)
  gecersiz  0, eksi, boş, gelecek tarih sessizce başka değere çevrilmiyor, kullanıcıya söyleniyor mu
  taslak    yazılan metin yenileyince, dil ya da ekran değişince duruyor mu
  rastgele  rastgele sırayla iş yapılırken "hep doğru olması gereken" kurallar her adımdan sonra tutuyor mu

Kullanım: python3 ekran_testleri.py --adres http://127.0.0.1:8000/ --ayar tests/ekran.json [--yalniz dil]
Ayar dosyasının biçimi README.md'de. Bulgu varsa çıkış kodu 1, ayar hatasında 2.
"""
import argparse
import collections
import json
import random
import re
import sys

try:
    from playwright.sync_api import Error, sync_playwright
except ImportError:   # sayı okuma testleri Playwright olmadan da koşar
    Error = sync_playwright = None

UYARI = r"geçersiz|olmalı|olamaz|arası|en az|en çok|en fazla|seç|gir(in|iniz)?\b|yazın\b|artır|invalid|must|between|at least|at most|enter|cannot"
SAYI = re.compile(r"(?<![\w.,:/-])[-−+]?\d[\d.,]*")
SAAT_TARIH = re.compile(r"\b\d{1,2}:\d{2}(:\d{2})?\b|\b\d{4}-\d{2}-\d{2}\b|\b\d{1,2}[./]\d{1,2}[./]\d{2,4}\b")
TURLER = ("esit", "dil", "gecersiz", "taslak", "rastgele")
METIN = "() => document.body.innerText"


def sayi(yazi, dil):
    """'1.234,5' (tr) ve '1,234.5' (en) aynı sayıdır."""
    t = yazi.strip(".,").replace("−", "-").lstrip("+")
    t = t.replace(",", "") if dil == "en" else t.replace(".", "").replace(",", ".")
    try:
        return round(float(t), 4)
    except ValueError:
        return None


def sayilar(metin, dil, yoksay=()):
    for d in yoksay:
        metin = re.sub(d, " ", metin)
    metin = SAAT_TARIH.sub(" ", metin)
    metin = re.sub(r"(?<!\w)([-−+])\s?%\s?(?=\d)", r"\1", metin)   # Türkçe "-%7" ile İngilizce "-7%" aynı sayıdır
    return collections.Counter(s for m in SAYI.finditer(metin) if (s := sayi(m[0], dil)) is not None)


class Kosu:
    def __init__(self, tarayici, adres, ayar, tohum=None, adet=None):
        self.tohum, self.adet = tohum, adet
        self.t, self.adres, self.ayar, self.bulgu, self.denenen = tarayici, adres.rstrip("/") + "/", ayar, [], 0
        self.dil_ek = ayar.get("diller", {"tr": "?lang=tr", "en": "?lang=en"})
        self.bekle = ayar.get("bekle_ms", 700)

    def ac(self, sayfa="", dil="tr"):
        """Her deneme temiz tarayıcı bağlamında başlar."""
        g = self.ayar.get("gorunum", [1280, 900])
        b = self.t.new_context(viewport={"width": g[0], "height": g[1]}, locale="tr-TR" if dil == "tr" else "en-US")
        s = b.new_page()
        s.set_default_timeout(self.ayar.get("sure_asimi_ms", 8000))
        s.goto(self.adres + self.ayar.get("yol", "") + self.dil_ek.get(dil, "") + sayfa)
        s.wait_for_timeout(self.bekle)
        self.adimlar(s, self.ayar.get("hazirla", []))
        return s

    def adimlar(self, s, liste):
        for a in liste:
            (tur, d), = a.items()
            if tur == "tikla":
                s.locator(d).first.click()
            elif tur == "yaz":
                s.locator(d[0]).first.fill(d[1])
            elif tur == "sec":
                s.locator(d[0]).first.select_option(d[1])
            elif tur == "isaretle":
                s.locator(d).first.check()
            elif tur == "git":
                s.evaluate("h => { location.hash = h }", d)
            elif tur == "js":
                s.evaluate(d)
            elif tur == "ac_hepsi":
                s.evaluate("() => document.querySelectorAll('details').forEach(d => d.open = true)")
            elif tur == "bekle":
                s.wait_for_timeout(d)
                continue
            else:
                raise ValueError(f"bilinmeyen adım: {tur}")
            s.wait_for_timeout(self.ayar.get("adim_ms", 250))

    def ekle(self, tur, ad, ileti):
        self.bulgu.append(f"[{tur}] {ad}: {ileti}")

    def esit(self, k):
        degerler = {}
        for y in k["kaynaklar"]:
            s = self.ac(y.get("sayfa", ""))
            self.adimlar(s, y.get("adimlar", []))
            ad = y.get("ad") or y.get("sayfa") or "açılış"
            if "js" in y:
                v = s.evaluate(y["js"])
            else:
                m = re.search(y["desen"], s.evaluate(METIN))
                v = sayi(m[1], "tr") if m else None
            s.context.close()
            if v is None:
                return self.ekle("esit", k["ad"], f"{ad}: değer ekranda bulunamadı")
            degerler[ad] = float(v)
        if max(degerler.values()) - min(degerler.values()) > k.get("tolerans", 0):
            self.ekle("esit", k["ad"], " ≠ ".join(f"{a} {v:g}" for a, v in degerler.items()))

    def dil(self, k):
        k = {"sayfa": k} if isinstance(k, str) else k
        sonuc = {}
        for d in ("tr", "en"):
            s = self.ac(k.get("sayfa", ""), d)
            self.adimlar(s, k.get("adimlar", []))
            s.wait_for_timeout(k.get("bekle", 0))
            sonuc[d] = sayilar(s.evaluate(METIN), d, self.ayar.get("dil_yoksay", []) + k.get("yoksay", []))
            s.context.close()
        if not sonuc["tr"]:
            return self.ekle("dil", k.get("sayfa", ""), "Türkçe ekranda hiç sayı yok; sayfa açılmamış olabilir")
        tr, en = sonuc["tr"] - sonuc["en"], sonuc["en"] - sonuc["tr"]
        if sum(tr.values()) + sum(en.values()) > k.get("izin", 0):
            yaz = lambda c: ", ".join(f"{v:g}" + (f"×{n}" if n > 1 else "") for v, n in sorted(c.items())[:12]) or "yok"
            self.ekle("dil", k.get("ad") or k.get("sayfa") or "açılış", f"yalnız Türkçede: {yaz(tr)} · yalnız İngilizcede: {yaz(en)}")

    def gecersiz(self, k):
        for deger in k["degerler"]:
            s = self.ac(k.get("sayfa", ""))
            self.adimlar(s, k.get("adimlar", []))
            onceki = set(s.evaluate(METIN).splitlines())
            alan = s.locator(k["alan"]).first
            # :invalid yetmez: min="1" olan alana 0 yazılınca alan geçersizdir ama form gönderilmezse kimseye söylenmez.
            # Tarayıcının balonu yalnız "invalid" olayı doğunca görünür.
            s.evaluate("() => { window.__balon = 0; document.addEventListener('invalid', () => window.__balon++, true) }")
            alan.fill(deger)
            if "gonder" in k:
                s.locator(k["gonder"]).first.click()
            else:
                alan.press("Tab")
            s.wait_for_timeout(k.get("bekle", self.bekle))
            tarayici = s.evaluate("() => window.__balon > 0") or (
                alan.count() and alan.get_attribute("aria-invalid") == "true")
            yeni = [x for x in s.evaluate(METIN).splitlines() if x.strip() and x not in onceki]
            if not tarayici and not any(re.search(k.get("uyari", UYARI), x, re.I) for x in yeni):
                self.ekle("gecersiz", k["ad"], f"{deger!r} uyarısız kabul edildi; ekranda değişen: {(' | '.join(yeni) or 'hiçbir şey')[:160]}")
            s.context.close()

    def taslak(self, k):
        for olay in k.get("olaylar", ["yenile", "dil"]):
            s = self.ac(k.get("sayfa", ""))
            s.on("dialog", lambda d: d.accept())
            self.adimlar(s, k.get("adimlar", []))
            uyardi = []
            s.on("dialog", lambda d: uyardi.append(d.type))
            alan = s.locator(k["alan"]).first
            alan.click()
            s.keyboard.type(k["deger"])
            s.wait_for_timeout(k.get("bekle", self.bekle))
            if olay == "yenile":
                s.reload()
            elif olay == "dil":
                s.locator(self.ayar["dil_dugmesi"]).first.click()
            else:
                self.adimlar(s, k["olay_adimlari"][olay])
            s.wait_for_timeout(self.bekle)
            self.adimlar(s, k.get("geri_don", []))
            alan = s.locator(k["alan"]).first
            v = alan.evaluate("e => e.value ?? e.innerText") if alan.count() else None
            if v != k["deger"] and not uyardi:   # sormak da kabul: kullanıcı kaybı bilerek seçer
                self.ekle("taslak", k["ad"], f"'{olay}' sonrası yazılan kayboldu (alan: {v!r})")
            s.context.close()

    def rastgele(self, k):
        """Eylemler tohumlu sırayla; js eylemleri window.__r() ile aynı tohumdan sayı alır, bulgu aynen tekrarlanır."""
        tohum = self.tohum or k.get("tohum", 7)
        r = random.Random(tohum)
        s = self.ac(k.get("sayfa", ""))
        s.on("dialog", lambda d: d.accept())
        yapilan, bozulan, basarisiz = [], set(), collections.Counter()
        agirlik = [e.get("agirlik", 1) for e in k["eylemler"]]
        for adim in range((self.adet or k.get("adet", 25)) + 1):
            if adim:   # 0. adım: kurallar hiç iş yapılmadan önce de tutmalı
                e = r.choices(k["eylemler"], agirlik)[0]
                s.evaluate("t => { let x = t; window.__r = n => { x = (x * 48271) % 2147483647; return x % n } }", r.randrange(1, 2 ** 31 - 1))
                try:
                    sonuc = s.evaluate(e["js"]) if "js" in e else self.adimlar(s, e["adimlar"])
                    yapilan.append(e["ad"] + (f" ({sonuc})" if sonuc else ""))
                except Error:   # o an yapılamayan iş olağandır; hiç yapılamıyorsa aşağıda bulgu olur
                    basarisiz[e["ad"]] += 1
                    continue
            for kural in k["kurallar"]:
                v = s.evaluate(kural["js"])
                if v is not True and kural["ad"] not in bozulan:
                    bozulan.add(kural["ad"])
                    self.ekle("rastgele", kural["ad"], f"{v} · tohum {tohum}, adım {adim}: " + (" → ".join(yapilan[-6:]) or "daha iş yapılmadan"))
        tam = {a for a, n in basarisiz.items() if not any(y.startswith(a) for y in yapilan)}
        if tam:
            self.ekle("rastgele", "eylem hiç yapılamadı", ", ".join(sorted(tam)))
        s.context.close()

    def kos(self, yalniz=None):
        for tur in TURLER:
            if yalniz and tur != yalniz:
                continue
            for k in self.ayar.get(tur, []):
                self.denenen += 1
                try:
                    getattr(self, tur)(k)
                except Error as e:   # adım tamamlanamadı: ekran değişmiş ya da bozulmuş, sessiz geçilmez
                    self.ekle(tur, k if isinstance(k, str) else k.get("ad", k.get("sayfa", "?")), "adım tamamlanamadı: " + str(e).splitlines()[0])


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--adres", required=True)
    a.add_argument("--ayar", required=True)
    a.add_argument("--yalniz", choices=TURLER)
    a.add_argument("--tohum", type=int, help="rastgele bölümünün tohumu (gecede tarih verilir)")
    a.add_argument("--adet", type=int, help="rastgele bölümünün adım sayısı")
    a = a.parse_args()
    with open(a.ayar, encoding="utf-8") as f:
        ayar = json.load(f)
    eksik = [t for t in TURLER if not ayar.get(t) and t not in ayar.get("yok", {})]
    if eksik:
        print(f"Ayar eksik: {', '.join(eksik)}. Denetim yazın ya da \"yok\" altında nedenini belirtin.")
        return 2
    with sync_playwright() as p:
        t = p.chromium.launch()
        k = Kosu(t, a.adres, ayar, a.tohum, a.adet)
        k.kos(a.yalniz)
        t.close()
    for b in k.bulgu:
        print("BULGU", b)
    print(f"ÖZET {k.denenen} denetim · {len(k.bulgu)} bulgu")
    return 1 if k.bulgu else 0


if __name__ == "__main__":
    sys.exit(main())
