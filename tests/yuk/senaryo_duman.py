"""Yük senaryosu duman testi: projenin tests/yuk/senaryo.py dosyasındaki her rolün her adımı kısa zaman aşımıyla denenir.

Kaynak: ysfdurak.com/sablonlar/kurum-paketi/yuk/senaryo_duman.py (sürüm 1). İlk biçimi Arıza Defteri'ndeydi
(tests/yuk/senaryo_duman.py, 18 Aralık 2026); "diğer projelere taşınması açık iş" olarak kaldı.

Neden? Gece yük testi ve kullanıcı gibi deneyen ajan bu senaryoyla girer. Uygulama değişip senaryo eski kalınca adımlar
her gece 30 sn bekleyip düşer ve hata ertesi sabah "persona yarıda kaldı" diye gelir. 19 Aralık 2026'da iki projede
aynı kırılma görüldü: Nabız'da kırmızı etikete zorunlu soru eklenmişti (adım %30 olasılıkla düşüyordu), Emanet'te
kurum kipine şifreli giriş gelmişti (kayıt yalnız statik dosyalardan oluştu). Bu test aynı kırılmayı PR'da yakalar.

Rastgele dallar: senaryo adımları olasılıkla dallanır (kırmızı etiket %30, sorunlu madde %20). Her adım --tekrar kez
(varsayılan 6) farklı tohumla denenir; %30'luk bir dalın hiç denenmeme olasılığı 6 denemede %12'dir, ama dal
her PR'da yeniden denendiği için kalıcı bir kırılma birkaç PR içinde mutlaka görünür. Tohum yazdırılır, düşen deneme
aynı tohumla yinelenebilir (--tohum).

Kullanım (projenin CI'ında, uygulama ayaktayken):
    python3 ../ysfdurak.com/sablonlar/kurum-paketi/yuk/senaryo_duman.py --adres http://localhost:8080/ \
        --senaryo tests/yuk/senaryo.py [--tekrar 6] [--tohum 1]
Kurum kipinin giriş bilgisi senaryonun okuduğu ortam değişkeniyle verilir (ör. YUK_EMANET_SIFRE, YUK_SITE_SIFRESI).

Yanıt denetimi: adımlar sırasında uygulamanın kendi adresine giden bir istek 403 ya da 5xx alırsa adım geçse de hata
sayılır. Ekran, kullanıcının rolüne kapalı bir ucu çağırıyorsa kullanıcı her seferinde hata görür (Emanet, 19 Aralık 2026:
çağrı açan çalışan cihaz numarası yazınca 403 alıyordu; adım geçtiği için yalnız ajanın konsol notunda görünüyordu).
Öteki 4xx'ler (409 iş kuralı, 422 doğrulama) senaryonun bilerek ürettiği durumlar olabilir: yalnız yazdırılır.
"""
from __future__ import annotations

import argparse
import importlib.util
import random
import sys

from playwright.sync_api import sync_playwright


def senaryo_yukle(yol: str):
    spec = importlib.util.spec_from_file_location("senaryo", yol)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def kisa(e: Exception) -> str:
    return f"{type(e).__name__}: {(str(e).splitlines() or [''])[0][:160]}"


def main() -> int:
    a = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    a.add_argument("--adres", required=True)
    a.add_argument("--senaryo", required=True)
    a.add_argument("--tekrar", type=int, default=6, help="her adım kaç kez (rastgele dallar için)")
    a.add_argument("--tohum", type=int, default=1)
    a.add_argument("--zaman-asimi", type=int, default=10000, help="ms; gece testinde 30 sn bekleyen adım burada erken düşer")
    a.add_argument("--anahtar", default="", help="X-Yuk-Testi başlığı (varsa)")
    g = a.parse_args()
    sen = senaryo_yukle(g.senaryo)
    hatalar: list[str] = []
    deneme = 0
    with sync_playwright() as p:
        tarayici = p.chromium.launch()
        for rol in sen.ROLLER:
            genislik = getattr(sen, "ROL_EKRAN", {}).get(rol, 1280)
            adimlar = dict(sen.ADIMLAR[rol])   # tekrar yazılan adım (sıklık) bir kez sayılır
            for n in range(g.tekrar):
                tohum = g.tohum * 1000 + n
                random.seed(tohum)
                baglam = tarayici.new_context(viewport={"width": genislik, "height": 900}, accept_downloads=True,
                                              extra_http_headers={"X-Yuk-Testi": g.anahtar} if g.anahtar else None)
                baglam.set_default_timeout(g.zaman_asimi)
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
                for ad, adim in adimlar.items():
                    deneme += 1
                    yanitlar.clear()
                    try:
                        adim(sayfa)
                        if n == 0:
                            print(f"tamam  {rol}/{ad}")
                    except Exception as e:  # noqa: BLE001
                        hatalar.append(f"{rol}/{ad} (tohum {tohum}): {kisa(e)} · son adres {sayfa.url}")
                    for y in sorted(set(yanitlar)):
                        if y.startswith("403 ") or y[0] == "5":
                            hatalar.append(f"{rol}/{ad} (tohum {tohum}): ekran rolüne kapalı ya da bozuk uca gitti: {y}")
                        elif n == 0:
                            print(f"bilgi  {rol}/{ad}: {y}")
                baglam.close()
        tarayici.close()
    for h in hatalar:
        print(f"HATA   {h}")
    print(f"{len(hatalar)} adım düştü ({deneme} deneme)" if hatalar else f"Senaryonun bütün adımları geçti ({deneme} deneme).")
    return 1 if hatalar else 0


if __name__ == "__main__":
    sys.exit(main())
