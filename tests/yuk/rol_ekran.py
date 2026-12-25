"""Rol × ekran okuma yetkisi testi: her rol, uygulamanın her ekranını açar; ekranın açılışta yaptığı okuma istekleri
401/403/404/5xx almamalı.

Kaynak: ysfdurak.com/sablonlar/kurum-paketi/yuk/rol_ekran.py (sürüm 2, 25 Aralık 2026: rol başına ekran listesi).

Neden? Nabız kurumda şef PIN'ini girmeden Özet'i açınca ekran /v1/ozet ve /v1/sabah-ozeti'ni isteyip 403 alıyor, sonra
kırılımsız yeniden istiyordu (18 Aralık'tan beri). Kullanıcı bir şey görmüyordu ama her açılış konsola hata yazdı; gece yük
testinin ajanı 24 Aralık'ta buldu. Senaryo duman testi yalnız senaryonun gezdiği ekranlara bakar; bu test bütün ekranlara.
Ekran yalnız rolünün görebildiği veriyi ister; göremeyeceği bölüm için sunucu 2xx ve durum bilgisi döner (ör. sefPin:true).

Girdi:
  --senaryo tests/yuk/senaryo.py   ROLLER (rol listesi), ROL_EKRAN (genişlik) ve basla(sayfa, adres, rol) buradan alınır:
                                   giriş yük senaryosuyla aynı yoldan yapılır, ayrı bir giriş kodu yazılmaz.
  --ekranlar tests/yuk/ekranlar.json
      {"api": "/v1/",                                   okuma istekleri bu önekle tanınır
       "yonlendirici": {"dosya": "web/app.js", "desen": "p\\\\[0\\\\] === '([a-z0-9-]+)'"},
                                                        yönlendiricideki her ekran anahtarı ekranlar'da olmalı (yeni ekran
                                                        eklenip teste girmezse test kırmızı)
       "ekranlar": {"ozet": "#/ozet",                   doğrudan adres
                    "etiket": {"kaynak": "#/etiketler", "baglanti": "a[href^='#/etiket/']"},   ilk bağlantının adresi
                    "raporlar": {"menu": ["Raporlar"]},  adresi olmayan (durumla gezilen) uygulamada senaryonun
                                                         menu(sayfa, *adlar) yardımcısıyla menüden açılır
                    "giris": "atla: giriş ekranı, oturum açıkken açılmaz"},                    gerekçeli atlama
       "roller": {"calisan": ["bildir", "takip"]}}      isteğe bağlı: rolün menüsünden açılan ekranlar. Yazılmayan rol
                                                        bütün ekranları dener. Rolün menüsünde olmayan ekranın 403'ü
                                                        doğru davranıştır (ör. çalışanın Pano'su); denenmez.
       "menu_ogeleri": {"secici": "nav a[href^='#/']", "oznitelik": "href"}}
                                                        isteğe bağlı: girişten sonra rolün menüsündeki öğeler okunur;
                                                        değeri (ekran adı ya da adresi) rolün listesinde olmayan öğe
                                                        kırmızıdır (menüye giren ekran testten sessizce kaçmasın).
Kurum kipinin giriş bilgisi senaryonun okuduğu ortam değişkeniyle verilir. Rol kısıtlı durumlar (ör. PIN'siz şef) için o
değişken verilmez: en dar yetkili hâliyle her ekran denenir.

Kullanım:
    python3 tests/yuk/rol_ekran.py --adres http://localhost:8080/ --senaryo tests/yuk/senaryo.py --ekranlar tests/yuk/ekranlar.json
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import re
import sys
import time
from pathlib import Path

from playwright.sync_api import sync_playwright


def senaryo_yukle(yol: str):
    spec = importlib.util.spec_from_file_location("yuk_senaryo", yol)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def eksik_ekranlar(ayar: dict, kok: Path) -> list[str]:
    """Yönlendiricide olup ekranlar'da olmayan anahtarlar."""
    y = ayar.get("yonlendirici")
    if not y:
        return []
    metin = (kok / y["dosya"]).read_text(encoding="utf-8")
    return sorted(set(re.findall(y["desen"], metin)) - set(ayar["ekranlar"]))


def rol_listesi_hatalari(ayar: dict, roller) -> list[str]:
    """'roller' içindeki rol ve ekran adları gerçek mi (yazım hatası bir ekranı sessizce testten düşürmesin)."""
    h = []
    for rol, adlar in (ayar.get("roller") or {}).items():
        if rol not in roller:
            h.append(f"'roller' içinde senaryoda olmayan rol: {rol}")
        for ad in adlar:
            if ad not in ayar["ekranlar"]:
                h.append(f"'roller.{rol}' içinde ekranlar'da olmayan ekran: {ad}")
    return h


def rolun_ekranlari(ayar: dict, rol: str) -> list[str]:
    """Rolün deneyeceği ekranlar ('atla:' olanlar hariç)."""
    adlar = (ayar.get("roller") or {}).get(rol) or list(ayar["ekranlar"])
    return [a for a in adlar if a in ayar["ekranlar"] and not (isinstance(ayar["ekranlar"][a], str) and ayar["ekranlar"][a].startswith("atla:"))]


def yonlendirildi(hedef: str, son: str) -> bool:
    """Ekran başka adrese döndü mü (yetkisiz ekranı ana sayfaya çeviren uygulamada test sessizce yeşil kalmasın).
    Sorgu kısmı (?…) karşılaştırılmaz: uygulama süzgeç ekleyebilir."""
    return son.split("?")[0].rstrip("/") != hedef.split("?")[0].rstrip("/")


def menude_olup_denenmeyen(ayar: dict, rol: str, degerler: list[str]) -> list[str]:
    """Rolün menüsünde görünen ama rolün listesinde olmayan öğeler (değer ekran adı ya da ekranın adresi olabilir)."""
    liste = rolun_ekranlari(ayar, rol)
    adresler = {ayar["ekranlar"][a] for a in liste if isinstance(ayar["ekranlar"][a], str)}
    return sorted({d for d in degerler if d and d not in liste and d not in adresler})


def reddedilen(durum: int, yontem: str, yol: str, api: str) -> bool:
    """Okuma isteği reddi: API önekli GET'te 4xx ya da herhangi bir istekte 5xx."""
    return durum >= 500 or (yontem == "GET" and yol.startswith(api) and 400 <= durum < 500)


def sakin_bekle(sayfa, bekleyen: set, en_cok_ms: int = 10000, sakin_ms: int = 400) -> None:
    """Ekranın açılış istekleri bitene kadar bekler (hash geçişi 'load' olayı üretmez)."""
    son_hareket = time.monotonic()
    sinir = son_hareket + en_cok_ms / 1000
    while time.monotonic() < sinir:
        sayfa.wait_for_timeout(100)
        if bekleyen:
            son_hareket = time.monotonic()
        elif time.monotonic() - son_hareket >= sakin_ms / 1000:
            return


def main() -> int:
    a = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    a.add_argument("--adres", required=True)
    a.add_argument("--senaryo", required=True)
    a.add_argument("--ekranlar", required=True)
    a.add_argument("--anahtar", default="", help="X-Yuk-Testi başlığı (varsa)")
    g = a.parse_args()
    sen = senaryo_yukle(g.senaryo)
    ayar = json.loads(Path(g.ekranlar).read_text(encoding="utf-8"))
    api = ayar.get("api", "/api/")
    kok = g.adres.rstrip("/")
    hatalar: list[str] = []
    for e in eksik_ekranlar(ayar, Path.cwd()):
        hatalar.append(f"yönlendiricide '{e}' ekranı var, {g.ekranlar} içinde yok: örnek adresini ya da 'atla: <gerekçe>' ekle")
    hatalar += rol_listesi_hatalari(ayar, sen.ROLLER)
    deneme = 0
    with sync_playwright() as p:
        tarayici = p.chromium.launch()
        for rol in sen.ROLLER:
            genislik = getattr(sen, "ROL_EKRAN", {}).get(rol, 1280)
            baglam = tarayici.new_context(viewport={"width": genislik, "height": 900},
                                          extra_http_headers={"X-Yuk-Testi": g.anahtar} if g.anahtar else None)
            baglam.set_default_timeout(15000)
            sayfa = baglam.new_page()
            reddler: list[str] = []
            bekleyen: set = set()
            sayfa.on("request", lambda r: bekleyen.add(r) if r.url.startswith(kok) else None)
            sayfa.on("requestfinished", lambda r: bekleyen.discard(r))
            sayfa.on("requestfailed", lambda r: bekleyen.discard(r))

            def yanit(r):
                yol = r.url[len(kok):] or "/"
                if r.url.startswith(kok) and reddedilen(r.status, r.request.method, yol, api):
                    reddler.append(f"{r.status} {r.request.method} {yol}")
            sayfa.on("response", yanit)
            sayfa.on("pageerror", lambda e: reddler.append(f"JavaScript hatası: {str(e)[:160]}"))
            try:
                sen.basla(sayfa, g.adres, rol)
                sakin_bekle(sayfa, bekleyen)
            except Exception as e:  # noqa: BLE001
                hatalar.append(f"{rol}/basla: giriş tamamlanamadı: {str(e).splitlines()[0][:160]}")
                baglam.close()
                continue
            for y in sorted(set(reddler)):
                hatalar.append(f"{rol}/basla: okuma isteği reddedildi: {y}")
            reddler.clear()
            mo = ayar.get("menu_ogeleri")
            if mo:
                degerler = sayfa.eval_on_selector_all(mo["secici"], "(es, a) => es.map(e => e.getAttribute(a))", mo["oznitelik"])
                for d in menude_olup_denenmeyen(ayar, rol, degerler):
                    hatalar.append(f"{rol}: menüde '{d}' var, 'roller.{rol}' listesinde yok (ekran denenmiyor)")
            for ad in rolun_ekranlari(ayar, rol):
                hedef = ayar["ekranlar"][ad]
                deneme += 1
                try:
                    if isinstance(hedef, dict) and "menu" in hedef:
                        if not hasattr(sen, "menu"):
                            raise RuntimeError("'menu' türü ekran için senaryoda menu(sayfa, *adlar) yok")
                        sen.menu(sayfa, *hedef["menu"])
                        sakin_bekle(sayfa, bekleyen)
                        for y in sorted(set(reddler)):
                            hatalar.append(f"{rol}/{ad}: okuma isteği reddedildi: {y}")
                        if not reddler:
                            print(f"tamam  {rol}/{ad}")
                        reddler.clear()
                        continue
                    if isinstance(hedef, dict):
                        sayfa.goto(kok + "/" + hedef["kaynak"])
                        sakin_bekle(sayfa, bekleyen)
                        bag = sayfa.locator(hedef["baglanti"]).first
                        bag.wait_for(timeout=10000)
                        hedef = bag.get_attribute("href")
                        reddler.clear()   # kaynak ekranın istekleri kendi satırında denetlenir
                    adres = kok + "/" + hedef
                    if sayfa.url == adres:
                        sayfa.reload()
                    else:
                        sayfa.goto(adres)
                    sakin_bekle(sayfa, bekleyen)
                    if yonlendirildi(adres, sayfa.url):
                        reddler.append(f"ekran açılmadı, {sayfa.url[len(kok):]} adresine döndü (rol bu ekranı göremiyorsa 'roller' listesinden çıkar)")
                except Exception as e:  # noqa: BLE001
                    hatalar.append(f"{rol}/{ad}: ekran açılamadı: {str(e).splitlines()[0][:160]}")
                for y in sorted(set(reddler)):
                    hatalar.append(f"{rol}/{ad}: {y if y.startswith('ekran açılmadı') else 'okuma isteği reddedildi: ' + y}")
                if not reddler:
                    print(f"tamam  {rol}/{ad}")
                reddler.clear()
            baglam.close()
        tarayici.close()
    for h in hatalar:
        print(f"HATA   {h}")
    print(f"{len(hatalar)} sorun ({deneme} rol × ekran)" if hatalar else f"Her rol her ekranı reddedilmeden açtı ({deneme} rol × ekran).")
    return 1 if hatalar else 0


if __name__ == "__main__":
    sys.exit(main())
