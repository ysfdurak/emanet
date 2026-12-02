"""Gerçek veriyle kıyas: Emanet bir kurumun gerçek ServiceNow dökümünü olduğu gibi okuyabiliyor mu, haritası doğru mu?

Veri: UCI 498 ServiceNow olay kaydı, 24.905 çözülmüş olay (tests/veri/KAYNAK.md, CC BY 4.0).
Doğruluk bağımsız bir hesapla sınanır: aynı CSV, Emanet'in kodu kullanılmadan (veritabanı, ice_aktar, risk yok)
yalnız csv + Counter ile okunur; her konu için en çok çözenin payı, yetkin kişi sayısı ve puan elle hesaplanır.

Bu test yazılmadan önce aynı döküm şu sonuçları veriyordu (docs/KIYAS.md, "Emanet"):
  - Sütunlar tanınmıyordu ("Eksik sütun: tarih, birim, konu, cozen, sure_dk").
  - Türkçe sütunlarla elle çevrilince: 20.000 satır sınırı, "?" adlı kişi ve konu, sıfır dakikalık çözümler atlanıyor,
    pencere son geç kayda (Şubat 2017) kaydığı için 673 konunun 666'sı kırmızı.
"""
from __future__ import annotations

import csv
import gzip
import io
import time
from collections import Counter, defaultdict
from datetime import datetime, timedelta
from pathlib import Path

import pytest

from emanet import ice_aktar, risk

VERI = Path(__file__).parent / "veri" / "servicenow_olaylar.csv.gz"
BICIM = "%d-%m-%Y %H:%M"


@pytest.fixture(scope="module")
def metin() -> str:
    return gzip.decompress(VERI.read_bytes()).decode("utf-8")


@pytest.fixture(scope="module")
def sonuc(metin):
    t = time.perf_counter()
    r = ice_aktar.analiz_et(metin)
    r["_sure"] = time.perf_counter() - t
    return r


@pytest.fixture(scope="module")
def bagimsiz(metin, sonuc):
    """Emanet'in kodunu kullanmadan: konu (destek grubu × kategori) başına pencere içindeki çözüm sayıları."""
    satirlar = list(csv.DictReader(io.StringIO(metin)))
    gecerli = [r for r in satirlar if "?" not in (r["resolved_by"], r["category"])]
    # Birimi "?" olan satırda çözenin en sık görüldüğü birim kullanılır (Emanet'in kuralı; burada ayrıca yazıldı)
    kisi_birim: dict[str, Counter] = defaultdict(Counter)
    for r in gecerli:
        if r["assignment_group"] != "?":
            kisi_birim[r["resolved_by"]][r["assignment_group"]] += 1
    for r in gecerli:
        if r["assignment_group"] == "?" and kisi_birim[r["resolved_by"]]:
            r["assignment_group"] = kisi_birim[r["resolved_by"]].most_common(1)[0][0]
    gecerli = [r for r in gecerli if r["assignment_group"] != "?"]
    bas, son = sonuc["pencere"].split(" – ")
    simdi = datetime.fromisoformat(son) + timedelta(days=1)
    esik = simdi - timedelta(days=risk.PENCERE_GUN)
    sayim: dict[tuple, Counter] = defaultdict(Counter)
    konular = set()
    for r in gecerli:
        acilis = datetime.strptime(r["opened_at"], BICIM)
        dk = max(1, round((datetime.strptime(r["resolved_at"], BICIM) - acilis).total_seconds() / 60))
        kapanis = acilis + timedelta(minutes=dk)
        k = (r["category"], r["assignment_group"])
        konular.add(k)
        if esik <= kapanis <= simdi:
            sayim[k][r["resolved_by"]] += 1
    return dict(satir=len(satirlar), gecerli=len(gecerli), sayim=sayim, konular=konular, bas=bas, son=son,
                bos_cozen=sum(1 for r in satirlar if r["resolved_by"] == "?"))


def test_ham_servicenow_dokumu_olduğu_gibi_okunur(sonuc, bagimsiz):
    y = sonuc["yukleme"]
    assert y["satir"] == bagimsiz["gecerli"]
    assert y["satir"] + y["hatali"] == bagimsiz["satir"] == 24_905
    # "?" bir kişi adı değildir: satır atlanır ve nedeniyle sayılır
    assert sum(n for neden, n in y["atlanan"].items() if "çözen" in neden) == bagimsiz["bos_cozen"] == 714
    assert any("birim boştu" in n for n in y["notlar"])
    assert y["yeni_konu"] == len(bagimsiz["konular"])
    adlar = {k["ad"] for k in sonuc["konular"]} | {k["ad"] for k in sonuc["seyrek"]}
    assert "?" not in adlar


def test_pencere_en_yogun_doneme_oturur(sonuc, bagimsiz):
    """Geç gelen 263 kayıt (Haziran 2016 - Şubat 2017) pencereyi kaydırmaz; dışarıda kalan sayı söylenir."""
    assert bagimsiz["son"].startswith("2016-0")          # son kayıt 2017'de, ama pencere 2016 baharında
    assert sonuc["disarida"] > 0
    assert any("dışında kalan" in n for n in sonuc["yukleme"]["notlar"])


def test_puan_bagimsiz_hesapla_ayni(sonuc, bagimsiz):
    """Pencerede 5 ve üzeri çözümü olan her konu için pay, yetkin sayısı ve puan elle hesaplananla aynı."""
    emanet = {(k["ad"], k["birim"]): k for k in sonuc["konular"]}
    karsilastirilan = 0
    for k, s in bagimsiz["sayim"].items():
        toplam = sum(s.values())
        if toplam < risk.SEYREK_ESIK:
            continue
        e = emanet[k]
        esik = 3 if toplam >= 9 else 2
        yetkin = sum(1 for n in s.values() if n >= esik)
        yog = max(s.values()) / toplam if yetkin else 1.0
        yedek = {0: 1.0, 1: 1.0, 2: 0.5, 3: 0.2}.get(yetkin, 0.0)
        puan = round(100 * ((0.45 * yog + 0.35 * yedek) + 0.20 * 1) * 0.8)   # kritiklik 2, yazılı çözüm yok
        assert (e["toplam_cozum"], e["yetkin_sayisi"], e["yogunlasma"], e["puan"]) == (toplam, yetkin, round(yog, 3), puan), k
        karsilastirilan += 1
    assert karsilastirilan == len(sonuc["konular"]) > 50


def test_seyrek_konular_kirmiziyi_gommez(sonuc, bagimsiz):
    seyrek_bagimsiz = sum(1 for k in bagimsiz["konular"] if sum(bagimsiz["sayim"].get(k, Counter()).values()) < risk.SEYREK_ESIK)
    assert sonuc["ozet"]["seyrek"] == len(sonuc["seyrek"]) == seyrek_bagimsiz
    o = sonuc["ozet"]
    assert o["kirmizi"] + o["sari"] + o["yesil"] == len(sonuc["konular"])
    # Gerçek bir yoğunlaşma bulunur: tek kişinin %90'dan fazlasını çözdüğü, en az 100 çağrılı konular.
    # Yedeksizse (yetkin ≤ 1) kırmızı; yedeği varsa en az orta (yük tek kişide, bilgi değil).
    tek = [k for k in sonuc["konular"] if k["toplam_cozum"] >= 100 and k["yogunlasma"] > 0.9]
    assert len(tek) >= 4
    assert all(k["seviye"] == "kirmizi" for k in tek if k["yetkin_sayisi"] <= 1)
    assert all(k["puan"] >= risk.SARI for k in tek)


def test_yonetici_once_buyugu_gorur(sonuc):
    """Eşit puanlı konular çağrı sayısına göre sıralanır: ilk sıradaki, aynı puanlıların en çok çağrılısıdır."""
    k = sonuc["konular"]
    ayni = [x for x in k if x["puan"] == k[0]["puan"]]
    assert k[0]["toplam_cozum"] == max(x["toplam_cozum"] for x in ayni)
    assert [x["toplam_cozum"] for x in ayni] == sorted((x["toplam_cozum"] for x in ayni), reverse=True)


def test_sure_butcesi(sonuc):
    """24.905 satırlık dökümün okunup haritalanması, en yavaş CI makinesinde bile 20 saniyeyi geçmemeli."""
    assert sonuc["_sure"] < 20


def test_jira_disa_aktarimi_ve_atanan_cozen_sayilir():
    jira = ("Issue key,Created,Resolved,Assignee,Component/s,Team\n"
            "IT-1,02/Mar/16 4:15 PM,02/Mar/16 5:00 PM,Ayşe Kaya,VPN,Ağ\n"
            "IT-2,03/Mar/16 9:00 AM,03/Mar/16 9:00 AM,Ayşe Kaya,VPN,Ağ\n"
            "IT-3,04/Mar/16 10:00 AM,,Ayşe Kaya,VPN,Ağ\n")
    satirlar, hatalar, bilgi = ice_aktar.oku(jira)
    assert [s["sure_dk"] for s in satirlar] == [45, 1]       # aynı dakikada kapanan 1 dk sayılır
    assert bilgi["atlanan"] == {"süre boş": 1}
    assert any("atanan kişi" in n for n in bilgi["notlar"])
    assert satirlar[0]["birim"] == "Ağ" and satirlar[0]["konu"] == "VPN"


def test_eksik_sutun_mesaji_bulunanlari_gosterir():
    with pytest.raises(ValueError, match="Bulunan sütunlar: .*numara"):
        ice_aktar.oku("numara;aciklama\n1;yazıcı\n")
