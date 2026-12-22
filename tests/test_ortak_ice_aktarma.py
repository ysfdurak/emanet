"""İçe aktarma ortak pakete (ysfdurak.com/sablonlar/ice-aktarma, "ortak çatı paket 1") taşındı (22 Aralık 2026).

Bu testler taşımadan önce eski kodda kırmızıydı:
  1. Başlık katlama ogrenme.kucult ile yapılıyordu (I → ı): "DESCRIPTION" "descrıptıon", "PRIORITY" "prıorıty",
     "ASSIGNMENT_GROUP" "assıgnment_group" oluyor, büyük harfli ServiceNow/Jira başlıkları tanınmıyordu.
  2. yerel.py komutu dosyayı errors="replace" ile UTF-8 okuyordu: Türkçe Excel'in Windows-1254 CSV'si "�" ile bozuluyor,
     "Açılış tarihi" başlığı tanınmadığı için kurulum "Eksik sütun" ile duruyordu.
  3. yerel.oku "inf" ya da "1e400" sürede OverflowError ile bütün içe aktarmayı düşürüyordu; "Bulunan sütunlar"
     iletisi kısaltılmıyordu.
  4. Süre float(x.replace(",", ".")) ile okunuyordu: "1.500" sessizce 1,5 dakika, "1.500,25" satırı atılıyordu.
"""
from __future__ import annotations

import sqlite3

import pytest

from emanet import cagri_formu, ice_aktar, sutunlar, yerel
from emanet.db import baglan


def _yerel_satirlar(n=60, sure=lambda i: str(20 + i)):
    kisiler = ["Şükrü Çağlayan", "Gülşen Öztürk", "İsmail Işık"]
    konular = [("Yazıcı", "yazıcı etiket basmıyor ribon bitti"), ("Terminal", "el terminali ağa bağlanmıyor")]
    return "".join(f"2026-11-{1 + i % 28:02d} 09:15;{konular[i % 2][1]} {i};{konular[i % 2][0]};BT;"
                   f"{kisiler[i % 3]};{sure(i)};3\n" for i in range(n))


# ---- 1. Büyük harfli İngilizce başlıklar
def test_buyuk_harfli_ingilizce_basliklar_taninir():
    for ad, anahtar in [("EMAIL", "email"), ("DESCRIPTION", "description"), ("PRIORITY", "priority"),
                        ("ASSIGNMENT_GROUP", "assignment_group"), ("İl", "il"), ("Süre (dk)", "sure_dk")]:
        assert sutunlar.sutun_adi(ad) == anahtar
    metin = "OPENED_AT;DESCRIPTION;CATEGORY;ASSIGNMENT_GROUP;RESOLVED_BY;PRIORITY\n" + "".join(
        f"2026-11-{1 + i:02d} 09:15;printer not printing {i};Printer;IT;Ali;3\n" for i in range(5))
    satirlar, hatalar = yerel.oku(metin)
    assert not hatalar and len(satirlar) == 5
    assert satirlar[0]["metin"] == "printer not printing 0" and satirlar[0]["birim"] == "IT"
    assert satirlar[0]["aciliyet"] == 3, "PRIORITY sütunu öncelik olarak okunmalı"
    satirlar, _, _ = ice_aktar.oku("OPENED_AT;RESOLVED_AT;ASSIGNMENT_GROUP;CATEGORY;RESOLVED_BY\n"
                                   "2026-11-02 09:00;2026-11-02 09:45;IT;Printer;Ali\n")
    assert satirlar[0]["birim"] == "IT" and satirlar[0]["sure_dk"] == 45


def test_envanter_basligi_de_ayni_anahtarla_eslenir(con):
    s = cagri_formu.envanter_ice_aktar(con, "CIHAZ NO;TIP;MODEL;SERI NO\nYZ-41;yazıcı;Zebra ZT410;S-1")
    assert s["eklenen"] == 1
    assert cagri_formu.cihaz_kaydi(con, "YZ-41")["model"] == "Zebra ZT410"


@pytest.fixture
def con():
    c = baglan(":memory:")
    yield c
    c.close()


# ---- 2. Windows-1254 dosya, yerel komutla
def test_yerel_komut_windows_1254_dosyayi_bozmadan_okur(tmp_path):
    yol = tmp_path / "cagrilar.csv"
    baslik = "Açılış tarihi;Açıklama;Kategori;Destek grubu;Çözen kişi;Süre (dk);Öncelik\n"
    yol.write_bytes((baslik + _yerel_satirlar()).encode("cp1254"))
    db = tmp_path / "yerel.db"
    assert yerel.main([str(yol), "--db", str(db), "--bugune-kaydir"]) == 0
    c = sqlite3.connect(db)
    adlar = {r[0] for r in c.execute("SELECT ad FROM kisi")}
    c.close()
    assert {"Şükrü Çağlayan", "Gülşen Öztürk", "İsmail Işık"} <= adlar, adlar


def test_yerel_komut_metin_olmayan_dosyayi_nedeniyle_reddeder(tmp_path, capsys):
    yol = tmp_path / "cagrilar.csv"
    yol.write_bytes(b"PK\x03\x04" + bytes(range(256)) * 4)
    assert yerel.main([str(yol), "--db", str(tmp_path / "y.db")]) == 1
    assert "xlsx" in capsys.readouterr().err


# ---- 3. Taşan sayı ve uzun sütun listesi
def test_yerel_inf_ve_1e400_sure_satir_olarak_bildirilir():
    hoyrat = {3: "inf", 7: "1e400", 11: "1e308", 15: "NaN"}
    metin = "tarih;metin;konu;birim;cozen;sure_dk;aciliyet\n" + _yerel_satirlar(20, lambda i: hoyrat.get(i, "30"))
    satirlar, hatalar = yerel.oku(metin)
    assert len(satirlar) == 16 and len(hatalar) == 4, hatalar
    assert all("süre" in h for h in hatalar), hatalar
    assert not any("float" in h or "Overflow" in h for h in hatalar)


def test_eksik_sutun_iletisi_iki_okuyucuda_da_kisaltilir():
    basliklar = ";".join(f"sutun_{i}_" + "x" * 80 for i in range(30))
    for oku in (yerel.oku, ice_aktar.oku):
        with pytest.raises(ValueError, match="Bulunan sütunlar") as e:
            oku(basliklar + "\n" + ";".join("1" for _ in range(30)) + "\n")
        assert len(str(e.value)) < 1200 and "…" in str(e.value)


# ---- 4. Süre: "1.500" ve "1.500,25"
def test_belirsiz_sure_tahmin_edilmez_nedeniyle_atlanir():
    satirlar, hatalar, bilgi = ice_aktar.oku("tarih;birim;konu;cozen;sure_dk\n"
                                             "2026-11-02 09:00;Bakım;Konveyör;Ali;1.500\n"
                                             "2026-11-03 09:00;Bakım;Konveyör;Ali;45\n")
    assert [s["sure_dk"] for s in satirlar] == [45]
    assert any("belirsiz" in n for n in bilgi["atlanan"]), bilgi
    assert "1.500" in hatalar[0]


def test_sutundaki_kanit_binligi_gosterir():
    satirlar, hatalar, _ = ice_aktar.oku("tarih;birim;konu;cozen;sure_dk\n"
                                         "2026-11-02 09:00;Bakım;Konveyör;Ali;1.500\n"
                                         "2026-11-03 09:00;Bakım;Konveyör;Ali;1.500,25\n"
                                         "2026-11-04 09:00;Bakım;Konveyör;Ali;2,5\n")
    assert not hatalar and [s["sure_dk"] for s in satirlar] == [1500, 1500, 2]


def test_yerel_sure_ayni_kuralla_okunur():
    sure = {0: "1.500", 1: "1.500,25"}
    satirlar, hatalar = yerel.oku("tarih;metin;konu;birim;cozen;sure_dk;aciliyet\n" + _yerel_satirlar(4, lambda i: sure.get(i, "2,5")))
    assert not hatalar and [s["sure_dk"] for s in satirlar][:2] == [1500, 1500]
    with pytest.raises(ValueError, match="belirsiz"):    # kanıt yok: iki satır da 1,5 mi 1500 mü bilinmez
        yerel.oku("tarih;metin;konu;birim;cozen;sure_dk;aciliyet\n" + _yerel_satirlar(2, lambda i: "1.500"))


def test_satir_siniri_kesmez_hata_verir(monkeypatch):
    monkeypatch.setattr(ice_aktar, "EN_FAZLA_SATIR", 3)
    with pytest.raises(ValueError, match="satır"):
        ice_aktar.oku("tarih;birim;konu;cozen;sure_dk\n" + "2026-11-02 09:00;Bakım;Konveyör;Ali;5\n" * 4)
