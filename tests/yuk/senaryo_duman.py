"""Yük senaryosu duman testi: projenin tests/yuk/senaryo.py dosyasındaki her rolün her adımı kısa zaman aşımıyla denenir.

Kaynak: ysfdurak.com/sablonlar/kurum-paketi/yuk/senaryo_duman.py (sürüm 4: olasılıklı dallar zorla denenir). İlk biçimi Arıza Defteri'ndeydi
(tests/yuk/senaryo_duman.py, 18 Aralık 2026); "diğer projelere taşınması açık iş" olarak kaldı.

Neden? Gece yük testi ve kullanıcı gibi deneyen ajan bu senaryoyla girer. Uygulama değişip senaryo eski kalınca adımlar
her gece 30 sn bekleyip düşer ve hata ertesi sabah "persona yarıda kaldı" diye gelir. 19 Aralık 2026'da iki projede
aynı kırılma görüldü: Nabız'da kırmızı etikete zorunlu soru eklenmişti (adım %30 olasılıkla düşüyordu), Emanet'te
kurum kipine şifreli giriş gelmişti (kayıt yalnız statik dosyalardan oluştu). Bu test aynı kırılmayı PR'da yakalar.

Rastgele dallar: senaryo adımları olasılıkla dallanır (kırmızı etiket %30, sorunlu madde %20). Her adım --tekrar kez
(varsayılan 6) farklı tohumla denenir. Tohum yazdırılır, düşen deneme aynı tohumla yinelenebilir (--tohum).
Sürüm 4 (30 Aralık 2026): ayrıca iki zorlamalı tur koşar; `random.random() < p` biçimli bütün dallara bir turda girilir,
ötekinde hiçbirine girilmez. Tohum her PR'da aynı olduğu için denenmeyen dal hiç denenmiyordu: Nabız'da "kırmızı etiket +
ekipman duruyor" (%30 × %10) zorunlu arıza türünü seçmiyordu, PR yeşil kaldı, gece kaydı her gece 30 sn takıldı.

Kullanım (projenin CI'ında, uygulama ayaktayken):
    python3 ../ysfdurak.com/sablonlar/kurum-paketi/yuk/senaryo_duman.py --adres http://localhost:8080/ \
        --senaryo tests/yuk/senaryo.py [--tekrar 6] [--tohum 1]
Kurum kipinin giriş bilgisi senaryonun okuduğu ortam değişkeniyle verilir (ör. YUK_EMANET_SIFRE, YUK_SITE_SIFRESI).

Yanıt denetimi: adımlar sırasında uygulamanın kendi adresine giden bir istek 403 ya da 5xx alırsa adım geçse de hata
sayılır. Ekran, kullanıcının rolüne kapalı bir ucu çağırıyorsa kullanıcı her seferinde hata görür (Emanet, 19 Aralık 2026:
çağrı açan çalışan cihaz numarası yazınca 403 alıyordu; adım geçtiği için yalnız ajanın konsol notunda görünüyordu).
Okuma isteği (GET) 401 alırsa da hata: oturumsuz ya da yetkisiz durum 2xx ve durum bilgisiyle söylenir (hata defteri,
14 Aralık 2026). Sürüm 3 (25 Aralık 2026): basla()'nın (giriş, kişi seçimi, PIN) yanıtları da aynı kuralla denetlenir.
Eskiden liste girişten sonra siliniyordu: Nabız kurumda PIN'siz şefin girişte açtığı Özet her seferinde 403 alıyordu, PR'da
görünmedi, gece ajanı ilk ekrana ("sef/kayip") yazdı.
Öteki 4xx'ler (409 iş kuralı, 422 doğrulama) senaryonun bilerek ürettiği durumlar olabilir: yalnız yazdırılır.

Yalın ölçüm (--yalin, 20 Aralık 2026 kararı): her rolün her işi için kaç dokunuş (tıklama ya da alanda Enter: okutma), kaç alan (yazılan ya da
seçilen ayrı alan), kaç ekran geçişi (adres ya da # değişimi) ve ne kadar süre gerektiği sayılır; tekrarların ortancası
yazılır. Kâğıtla karşılaştırılmaz (elle form doldurmak ile sistemde görüp atamak aynı iş değil); iki karşılaştırma yapılır:
aynı işin önceki ölçümü (--yalin-taban: dokunuş ya da ekran arttıysa bulgu) ve projeler arası aynı tür iş
(tools/yalin-karsilastir.py). Arayüz olayı üretmeyen adım (senaryo API kısayolu kullanıyor) "ölçülemedi", ekranı menüden değil adresle açan adım
"adres_kisayolu" diye işaretlenir.
Sınır: senaryonun izlediği yol ölçülür; senaryo arayüzde kısa yolu atlıyorsa ölçüm de atlar.
"""
from __future__ import annotations

import argparse
import contextlib
import importlib.util
import json
import random
import statistics
import sys
import time

from playwright.sync_api import sync_playwright


def senaryo_yukle(yol: str):
    spec = importlib.util.spec_from_file_location("senaryo", yol)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


# Sayaçlar sessionStorage'da durur: adım sayfayı yeniden yüklese de sayım sürer. Dokunuşta yalnız gerçek (isTrusted)
# tıklama sayılır (sayfa içi el.click() kısayolu dokunuş değildir); alanda Playwright'ın select_option'ı gerçek olay
# üretmediği için her değişiklik sayılır.
YALIN_JS = """(() => {
  const al = () => JSON.parse(sessionStorage.getItem('__yalin') || '{"d":0,"a":[],"e":0,"u":""}');
  const koy = (v) => sessionStorage.setItem('__yalin', JSON.stringify(v));
  const ekran = () => { const v = al(); const u = location.pathname + location.hash.split('?')[0]; if (u !== v.u) { if (v.u) v.e++; v.u = u; koy(v); } };
  ekran();
  addEventListener('hashchange', ekran); addEventListener('popstate', ekran);
  for (const f of ['pushState', 'replaceState']) { const o = history[f]; history[f] = function (...x) { const r = o.apply(this, x); ekran(); return r; }; }
  addEventListener('click', (e) => { if (!e.isTrusted) return; const v = al(); v.d++; koy(v); }, true);
  // Alandaki Enter bir eylemdir: okuyucu her okutmada kodu yazıp Enter'a basar (kör sayımda her ekipman bir okutma)
  addEventListener('keydown', (e) => { if (!e.isTrusted || e.key !== 'Enter' || !e.target?.matches?.('input')) return; const v = al(); v.d++; koy(v); }, true);
  const alan = (e) => { if (!e.target || !e.target.matches?.('input,select,textarea,[contenteditable]')) return;
    const t = e.target, k = t.name || t.id || t.getAttribute('aria-label') || t.placeholder || t.tagName; const v = al(); if (!v.a.includes(k)) v.a.push(k); koy(v); };
  addEventListener('change', alan, true); addEventListener('input', alan, true);
})()"""


def yalin_oku(sayfa) -> dict:
    try:
        v = sayfa.evaluate("() => JSON.parse(sessionStorage.getItem('__yalin') || 'null')")
    except Exception:  # noqa: BLE001 — sayfa kapanmış ya da başka kökene geçmiş
        return {}
    return v or {}


ZORLAMALI = (("bütün olasılıklı dallar", 0.0), ("hiçbir olasılıklı dal", 0.999999))


@contextlib.contextmanager
def dal_zorla(deger: float | None):
    """random.random() sabit değer verir; choice/randrange etkilenmez. None: gerçek rastgele."""
    if deger is None:
        yield
        return
    asil, random.random = random.random, lambda: deger
    try:
        yield
    finally:
        random.random = asil


def kisa(e: Exception) -> str:
    return f"{type(e).__name__}: {(str(e).splitlines() or [''])[0][:160]}"


def reddedilen_mi(y: str) -> bool:
    """'403 GET /v1/x' biçimli yanıt satırı: 403 (her yöntem), okumada 401 ya da 5xx hata sayılır."""
    return y.startswith("403 ") or y.startswith("401 GET ") or y[0] == "5"


def yanit_denetle(yanitlar: list[str], yer: str, hatalar: list[str], yazdir: bool) -> None:
    for y in sorted(set(yanitlar)):
        if reddedilen_mi(y):
            hatalar.append(f"{yer}: ekran rolüne kapalı ya da bozuk uca gitti: {y}")
        elif yazdir:
            print(f"bilgi  {yer.split(' (')[0]}: {y}")
    yanitlar.clear()


def main() -> int:
    a = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    a.add_argument("--adres", required=True)
    a.add_argument("--senaryo", required=True)
    a.add_argument("--tekrar", type=int, default=6, help="her adım kaç kez (rastgele dallar için)")
    a.add_argument("--tohum", type=int, default=1)
    a.add_argument("--zaman-asimi", type=int, default=10000, help="ms; gece testinde 30 sn bekleyen adım burada erken düşer")
    a.add_argument("--anahtar", default="", help="X-Yuk-Testi başlığı (varsa)")
    a.add_argument("--yalin", default="", help="yalın ölçümü bu JSON dosyasına yaz (ör. tests/yuk/yalin.json)")
    a.add_argument("--yalin-taban", default="", help="önceki ölçüm; dokunuş ya da ekran arttıysa bulgu")
    g = a.parse_args()
    olcum: dict[str, list[dict]] = {}
    sen = senaryo_yukle(g.senaryo)
    hatalar: list[str] = []
    deneme = 0
    with sync_playwright() as p:
        tarayici = p.chromium.launch()
        for rol in sen.ROLLER:
            genislik = getattr(sen, "ROL_EKRAN", {}).get(rol, 1280)
            adimlar = dict(sen.ADIMLAR[rol])   # tekrar yazılan adım (sıklık) bir kez sayılır
            for n in range(g.tekrar + len(ZORLAMALI)):
                zor_ad, zor = ZORLAMALI[n - g.tekrar] if n >= g.tekrar else ("", None)
                tohum = f"{g.tohum * 1000 + n}, {zor_ad}" if zor_ad else g.tohum * 1000 + n
                random.seed(g.tohum * 1000 + n)
                baglam = tarayici.new_context(viewport={"width": genislik, "height": 900}, accept_downloads=True,
                                              extra_http_headers={"X-Yuk-Testi": g.anahtar} if g.anahtar else None)
                baglam.set_default_timeout(g.zaman_asimi)
                if g.yalin:
                    baglam.add_init_script(YALIN_JS)
                sayfa = baglam.new_page()
                yanitlar: list[str] = []
                kok = g.adres.rstrip("/")
                sayfa.on("response", lambda r: yanitlar.append(f"{r.status} {r.request.method} {r.url[len(kok):] or '/'}")
                         if r.url.startswith(kok) and r.status >= 400 else None)
                try:
                    sen.basla(sayfa, g.adres, rol)
                except Exception as e:  # noqa: BLE001 — hangi adımın düştüğünü yazmak için
                    hatalar.append(f"{rol}/basla (tohum {tohum}): {kisa(e)}")
                    baglam.close()
                    break   # giriş düşüyorsa bu rolün öteki denemeleri aynı yerde düşer
                yanit_denetle(yanitlar, f"{rol}/basla (tohum {tohum})", hatalar, n == 0)
                for ad, adim in adimlar.items():
                    deneme += 1
                    yanitlar.clear()
                    once, t0 = yalin_oku(sayfa), time.monotonic()
                    try:
                        with dal_zorla(zor):
                            adim(sayfa)
                        if g.yalin and zor is None:   # zorlamalı tur sıradan işi temsil etmez, ortancaya girmez
                            son = yalin_oku(sayfa)
                            if once and son:
                                olcum.setdefault(f"{rol}/{ad}", []).append({
                                    "dokunus": son["d"] - once["d"], "alan": len(set(son["a"]) - set(once["a"])),
                                    "ekran": son["e"] - once["e"], "sure_ms": round((time.monotonic() - t0) * 1000)})
                        if n == 0:
                            print(f"tamam  {rol}/{ad}")
                    except Exception as e:  # noqa: BLE001
                        hatalar.append(f"{rol}/{ad} (tohum {tohum}): {kisa(e)} · son adres {sayfa.url}")
                    yanit_denetle(yanitlar, f"{rol}/{ad} (tohum {tohum})", hatalar, n == 0)
                baglam.close()
        tarayici.close()
    if g.yalin:
        hatalar += yalin_yaz(olcum, g.yalin, g.yalin_taban)
    for h in hatalar:
        print(f"HATA   {h}")
    print(f"{len(hatalar)} adım düştü ({deneme} deneme)" if hatalar else f"Senaryonun bütün adımları geçti ({deneme} deneme).")
    return 1 if hatalar else 0


def yalin_yaz(olcum: dict, yol: str, taban_yolu: str) -> list[str]:
    """Her iş için tekrarların ortancası; arayüz olayı olmayan iş "ölçülemedi". Tabana göre artış bulgudur."""
    sonuc = {}
    for is_, liste in sorted(olcum.items()):
        orta = {k: round(statistics.median(x[k] for x in liste)) for k in ("dokunus", "alan", "ekran", "sure_ms")}
        orta["olculemedi"] = all(x["dokunus"] == 0 and x["alan"] == 0 and x["ekran"] == 0 for x in liste)
        # Ekran açıldı ama dokunuş yok: senaryo menüyü değil adresi kullanıyor; gerçek kullanıcı en az bir dokunuş yapar
        orta["adres_kisayolu"] = not orta["olculemedi"] and orta["dokunus"] == 0
        sonuc[is_] = orta
    with open(yol, "w", encoding="utf-8") as f:
        json.dump(sonuc, f, ensure_ascii=False, indent=1)
        f.write("\n")
    print(f"yalın ölçüm: {len(sonuc)} iş, {sum(v['olculemedi'] for v in sonuc.values())} ölçülemedi → {yol}")
    for is_, v in sonuc.items():
        print(f"yalın  {is_}: " + ("ölçülemedi (senaryo arayüz olayı üretmiyor)" if v["olculemedi"]
                                   else f"{v['dokunus']} dokunuş, {v['alan']} alan, {v['ekran']} ekran, {v['sure_ms']} ms"
                                   + (" (senaryo adresle açtı; menü dokunuşu sayılmadı)" if v["adres_kisayolu"] else "")))
    bulgu = []
    if taban_yolu:
        try:
            with open(taban_yolu, encoding="utf-8") as f:
                taban = json.load(f)
        except FileNotFoundError:
            taban = {}
        for is_, v in sonuc.items():
            t = taban.get(is_)
            if t and not v["olculemedi"] and not t.get("olculemedi"):
                for k in ("dokunus", "ekran"):
                    if v[k] > t[k]:
                        bulgu.append(f"{is_}: yalın ölçüm kötüleşti, {k} {t[k]} → {v[k]} (bilerek ise tabanı güncelle: --yalin {taban_yolu})")
    return bulgu


if __name__ == "__main__":
    sys.exit(main())
