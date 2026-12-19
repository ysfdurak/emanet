"""Emanet + Usta yük senaryosu: depoda destek çağrısı açanlar ve çağrıyı çözenler, risk ekranına bakan yönetici.

Ağırlıklar (alan uzmanı gözüyle): depo çalışanları ve şefler gün boyu çağrı açar (en ağır uç: metinden konu ve uzman
önerisi, ML modeli); BT/sistem uzmanları kuyruğa ve çözüm notlarına bakar; yönetici risk haritasına ve "biri yoksa"
ekranına arada bir bakar. Menü düğmeleriyle gezilir (kullanıcı gibi).
Çalıştırma: python ../ysfdurak.com/sablonlar/kurum-paketi/yuk/tarayici.py --senaryo tests/yuk/senaryo.py ...
"""
import os
import random

ROLLER = {"acan": 6, "cozen": 2, "yonetici": 1}
ROL_EKRAN = {"acan": 390}
METINLER = [
    "Yazıcı etiketleri boş çıkarıyor, ribon bitmiş olabilir",
    "El terminali ağa bağlanmıyor, wifi simgesi gri",
    "Sipariş dalgası açılmıyor, toplama görevleri düşmedi",
    "WMS ekranında stok sayımı kaydedilmiyor, hata veriyor",
    "Rampa 4'teki barkod okuyucu okumuyor",
]


# Senaryo rolü → uygulama rolü (yetki, 18 Aralık 2026): çağrı açan yalnız kendi çağrılarını, çözen ekibinin kuyruğunu görür.
UYGULAMA_ROLU = {"acan": "talep", "cozen": "uzman", "yonetici": "yonetici"}


def basla(sayfa, adres, rol):
    sayfa.goto(adres)
    sayfa.wait_for_selector("[data-rol], #nav button[data-alan], #girisform")
    if sayfa.query_selector("[data-rol]"):
        sayfa.click(f"[data-rol={UYGULAMA_ROLU[rol]}]")
    elif sayfa.query_selector("#girisform"):
        # Kurum kipi (EMANET_ZIYARETCI=0): kullanıcı adı ve şifreyle giriş. Hesapları yük testi kabında
        # tools/yuk_kurum_tohum.py açar (yuk-<rol>); şifre YUK_EMANET_SIFRE (19 Aralık 2026: senaryo bu ekranı
        # bilmediği için kurum kaydı yalnız statik dosyalardan oluşuyordu).
        sifre = os.environ.get("YUK_EMANET_SIFRE")
        if not sifre:
            raise RuntimeError("Kurum kipinde giriş ekranı: YUK_EMANET_SIFRE verilmeli (tools/yuk_kurum_tohum.py)")
        sayfa.fill("#gk", "yuk-" + UYGULAMA_ROLU[rol])
        sayfa.fill("#gs", sifre)
        sayfa.click("#girisform button[type=submit]")
    sayfa.wait_for_selector("#nav button[data-alan]")


def menu(sayfa, alan, alt=None, bekle="main h2, main h3"):
    sayfa.click(f"#nav button[data-alan={alan}]")
    if alt:
        sayfa.click(f"#altnav button[data-sayfa={alt}]")
    sayfa.wait_for_selector(bekle)


def cagri_ac(sayfa):
    menu(sayfa, "cagrilar", "cagri", "#metin")
    sayfa.fill("#metin", random.choice(METINLER))
    # Konu ve uzman önerisi (ML) gelir. Güven yüksekse konu kendiliğinden seçilir ve sorular açılır; düşükse kullanıcı
    # önerilerden birini seçer. (#sorulara düğmesi yalnız dar ekranda, sorular görünmüyorsa çıkar.)
    sayfa.wait_for_selector("#oneri [data-kat], #asama2 #ac, #oneri .uyari", timeout=15000)
    # Teknik arıza: Usta'nın kapsamı dışında, bakıma yönlendirilir. Yalnız bu uyarıda dönülür: "Konu önerisi alınamadı"
    # da .uyari'dır; onda dönülürse ajanın bağlantı personası adımı "tamamlandı" sanıyordu (Aralık 2026).
    if sayfa.query_selector("#oneri .uyari:has-text('teknik arıza')"):
        return
    if sayfa.query_selector("#oneri .uyari:has-text('alınamadı')"):
        raise RuntimeError("konu önerisi alınamadı")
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
    yer = sayfa.query_selector("#yer")
    if yer and not yer.input_value():
        yer.fill("sevkiyat rampası 4")
    if sayfa.is_enabled("#ac"):
        sayfa.click("#ac")
        sayfa.wait_for_selector("h2:has-text('açıldı')")


def kuyruk(sayfa):
    menu(sayfa, "cagrilar", "kuyruk")


def cozum_notlari(sayfa):
    menu(sayfa, "cagrilar", "kartlar")


def olculer(sayfa):
    menu(sayfa, "cagrilar", "olcum")


def risk(sayfa):
    menu(sayfa, "riskler", "risk")


def biri_yoksa(sayfa):
    menu(sayfa, "riskler", "giderse")


def bugun(sayfa):
    menu(sayfa, "bugun")


def egitim(sayfa):
    menu(sayfa, "egitim")


# Çağrı açan "Bugün"ü değil kendi çağrılarını izler; çözen ölçüleri değil kuyruğu (yetki, 18 Aralık 2026).
# Sahadaki oran (Aralık 2026, alan uzmanı gözüyle): depo çalışanı vardiyada bir-iki çağrı açar, arada açtığının durumuna
# bakar; eski senaryoda her 3-12 sn'de bir çağrı açılıyordu (1000 kişide dakikada binlerce çağrı, gerçek bir depoda
# günde birkaç yüz). Çözen masadadır, sık bakar; yönetici günde birkaç kez.
ADIMLAR = {
    "acan": [("cagri_ac", cagri_ac), ("kuyruk", kuyruk), ("kuyruk", kuyruk), ("kuyruk", kuyruk)],
    "cozen": [("kuyruk", kuyruk), ("cozum_notlari", cozum_notlari), ("kuyruk", kuyruk)],
    "yonetici": [("risk", risk), ("biri_yoksa", biri_yoksa), ("egitim", egitim), ("bugun", bugun)],
}


DUSUNME = {"acan": (30, 90), "cozen": (5, 20), "yonetici": (20, 60)}
