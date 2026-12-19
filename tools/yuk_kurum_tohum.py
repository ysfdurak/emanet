"""Gece yük testinin kurum kipi tohumu: her demo rolü için şifreli bir giriş hesabı açar (yalnız test kabında).

Neden (19 Aralık 2026): kurum kipinde (EMANET_ZIYARETCI=0) giriş kullanıcı adı ve şifreyle yapılır (yetki, #53). Yük
senaryosu rol düğmesi beklediği için girişi geçemedi; tarayıcı kaydı yalnız statik dosyaları içerdi ve gece testi
21.000 statik istekle "p95 5 ms, hata 0" gösterdi (önceki gece 57.120 istek, p95 78 ms). Ölçüm sessizce boşalmıştı.

Hesaplar demo kullanıcılarının (talep, uzman, lider, yonetici, sef) rolü, ekibi ve bölümüyle `yuk-<ad>` adıyla açılır;
demo=0 olduğu için gece sıfırlaması onları silmez. Şifre YUK_EMANET_SIFRE'den gelir (ysfdurak.com projeler.json →
emanet-kurum.kayit_env); senaryo aynı değişkenle girer (tests/yuk/senaryo.py → basla).

Çalıştırma (ortak yük testi, calistir.sh → kurum_tohum): docker exec -e YUK_KURUM_TOHUM=1 -e YUK_EMANET_SIFRE=... emanet-kurum \
    python tools/yuk_kurum_tohum.py
Üretim imajında tools/ yoktur; bu araç yalnız test kabına kopyalanır.
"""
import os
import sys

sys.path.insert(0, os.getcwd())

if os.environ.get("YUK_KURUM_TOHUM") != "1":
    raise SystemExit("Bu araç yalnız yük testi kabında çalışır (YUK_KURUM_TOHUM=1).")
SIFRE = os.environ.get("YUK_EMANET_SIFRE", "")
if len(SIFRE) < 10:
    raise SystemExit("YUK_EMANET_SIFRE en az 10 karakter olmalı.")

from emanet import api  # noqa: E402  (veri yoksa üretir: gece sıfırlamasıyla aynı yol)
from emanet.yetki import sifre_ozeti  # noqa: E402

api.gunluk_kontrol()
con = api.ana_con
ozet = sifre_ozeti(SIFRE)   # scrypt yavaş: hepsine aynı özet
satirlar = con.execute("SELECT kullanici_adi, ad, rol, kisi_id, birim_id, acan_birim, bolum_sefi, lokasyon_id FROM kullanici "
                       "WHERE demo=1").fetchall()
for r in satirlar:
    con.execute("INSERT INTO kullanici(kullanici_adi, ad, rol, kisi_id, birim_id, acan_birim, bolum_sefi, lokasyon_id, sifre, demo) "
                "VALUES(?,?,?,?,?,?,?,?,?,0) ON CONFLICT(kullanici_adi) DO UPDATE SET sifre=excluded.sifre, aktif=1, "
                "rol=excluded.rol, kisi_id=excluded.kisi_id, birim_id=excluded.birim_id, acan_birim=excluded.acan_birim, "
                "bolum_sefi=excluded.bolum_sefi, lokasyon_id=excluded.lokasyon_id",
                ("yuk-" + r["kullanici_adi"], r["ad"], r["rol"], r["kisi_id"], r["birim_id"], r["acan_birim"],
                 r["bolum_sefi"], r["lokasyon_id"], ozet))
con.commit()
adlar = sorted("yuk-" + r["kullanici_adi"] for r in satirlar)
if not {"yuk-talep", "yuk-uzman", "yuk-yonetici"} <= set(adlar):
    raise SystemExit(f"Beklenen demo rolleri yok: {adlar}")
print("Yük testi hesapları hazır:", ", ".join(adlar))
