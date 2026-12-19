"""Çok tesisli kurulum ve çağrı alanları: yerinde atama, alanla daraltma, belirtiye göre ekip, tesis bazında toplu arıza."""
from datetime import date, datetime, time, timedelta

import pytest

from emanet import cagri_formu as F
from emanet import olcum, takip, usta
from emanet.db import baglan
from emanet.veri_uret import uret

# Demo verisi bugüne göre üretilir (izinler bugün ± gün): sabit tarih bir hafta boyunca izin aralığına düşüyordu
# (Onur Yıldız bugün-30…bugün-24 izinde; 25 Kasım, 19-25 Aralık'ta bu aralıktaydı ve test kırmızıydı). Deneme günü
# bugünden 10 gün önce: veri_uret'teki hiçbir iznin içinde değil (Murat -1…12, Onur -30…-24, Elif -75…-66).
BUGUN = date.today()
_GUN = BUGUN - timedelta(days=10)
GUNDUZ, AKSAM = datetime.combine(_GUN, time(10)), datetime.combine(_GUN, time(18))


@pytest.fixture(scope="module")
def con():
    c = baglan(":memory:")
    uret(c, bugun=BUGUN)
    return c


def lok(con, bas):
    return next(r["id"] for r in con.execute("SELECT id, ad FROM lokasyon") if r["ad"].startswith(bas))


def kid(con, kod):
    return con.execute("SELECT id FROM kategori WHERE kod=?", (kod,)).fetchone()[0]


def test_cihaz_arizasi_once_tesisteki_kisiye(con):
    k, tuzla = kid(con, "ETIKET_YAZICI"), lok(con, "Tuzla")
    a = usta.yonlendir(con, k, AKSAM, "aksam", "Yazıcı basmıyor", "", 2, tuzla)
    assert a["ad"] == "Onur Yıldız" and a["yerinde"] is True
    g = usta.yonlendir(con, k, GUNDUZ, "gunduz", "Yazıcı basmıyor", "", 2, tuzla)   # Onur akşamcı
    assert g["ad"] != "Onur Yıldız" and g["yerinde"] is False and "yerinde bakabilecek kimse yok" in g["neden"]
    # Program işi uzaktan çözülür: tesis atamayı değiştirmez
    d = kid(con, "DALGA")
    assert usta.yonlendir(con, d, GUNDUZ, "gunduz", "Dalga açılmıyor", "", 2, tuzla)["yerinde"] is None


def test_alan_daraltir_ama_kesinlik_uydurmaz(con):
    o = usta.kategori_oner(con, "Sistem hata veriyor, devam edemiyorum", alan="donanim")
    assert o["soru_gerekli"] and all(x["ad"] in {"El terminali bağlanmıyor", "Etiket yazıcısı yazdırmıyor", "Barkod okunmuyor",
                                                  "Bilgisayar ve ekran arızası"} for x in o["oneriler"])
    # Ağ alanı: Wi-Fi ve "ağa bağlanmıyor" belirtili terminal
    assert {x["ad"] for x in usta.kategori_oner(con, "Bağlantı kopuyor", alan="ag")["oneriler"]} <= {
        "Kablosuz ağ kopması", "El terminali bağlanmıyor"}


def test_belirti_ekibi_belirler(con):
    """Terminal açılmıyorsa donanım, donuyorsa WMS ekibi; belirti kişinin seçtiği alanın önüne geçer."""
    k = kid(con, "EL_TERMINALI")
    a = F.alan_bul("EL_TERMINALI", {"belirti": "Açılmıyor"})
    assert a["alan"] == "donanim" and a["kaynak"] == "belirti"
    b = F.alan_bul("EL_TERMINALI", {"belirti": "Ekran donuyor ya da uygulama kapanıyor"}, "donanim")
    assert b["alan"] == "wms" and b["secilenle_farkli"]
    assert F.alan_bul("DALGA", {}, "erp")["alan"] == "erp" and F.alan_bul("DALGA", {})["alan"] == "wms"
    wms = {r[0] for r in con.execute("SELECT p.id FROM kisi p JOIN kisi_alan a ON a.kisi_id=p.id WHERE a.alan='wms'")}
    y = usta.yonlendir(con, k, GUNDUZ, "gunduz", "Terminal ekranı donuyor", "", 2, None, "wms")
    assert y["kisi_id"] in wms and y["birim"] == "WMS ekibi"
    c = usta.cagri_ac(con, "Terminal ekranı donuyor", kategori_id=k, aciliyet=2, alan="wms")
    assert usta.cagri_detay(con, c["id"])["alan"] == "wms"


def test_toplu_ariza_tesis_bazinda(con):
    k = kid(con, "WIFI")
    for i, t in enumerate(["Gebze", "Gebze", "İzmir"]):
        son = usta.cagri_ac(con, "Wi-Fi koptu", kategori_id=k, aciliyet=2, acan_kisi=f"Kişi {i}", lokasyon_id=lok(con, t))
    assert not son["toplu"]                                   # İzmir'deki üçüncü, Gebze'deki ikiyle birleşmez
    assert all(b["id"] != son["id"] for b in F.benzer_acik(con, k, None, lokasyon_id=lok(con, "Gebze")))


def test_olcum_ve_bugun_tesis(con):
    o = olcum.cagri_olculeri(con, 30)
    # Yukarıdaki testlerden biri tesissiz çağrı açar: o da kendi satırında görünür, toplam tutar
    assert {t["ad"] for t in o["tesisler"]} - {"Tesisi yazılmamış"} == {"Gebze Ana Dağıtım Merkezi", "Tuzla Aktarma Deposu", "İzmir Bölge Deposu"}
    assert sum(t["acik"] for t in o["tesisler"]) == o["ozet"]["acik"]
    assert sum(t["kapanan"] for t in o["tesisler"]) == o["ozet"]["kapanan"]
    tuzla = olcum.cagri_olculeri(con, 30, lokasyon_id=lok(con, "Tuzla"))
    assert 0 < tuzla["ozet"]["kapanan"] < o["ozet"]["kapanan"] and len(tuzla["tesisler"]) == 1
    assert any(d["metin"].startswith("Yerinde donanım ekibi olmayan vardiyalar") for d in takip.dikkat(con))


def test_envanter_tesis_sutunu(con):
    s = F.envanter_ice_aktar(con, "no;tesis;model\nYZ-21;Ankara Deposu;Zebra ZT410\nyz 11;tuzla aktarma deposu;Honeywell PM43")
    assert s["eklenen"] == 1 and F.cihaz_kaydi(con, "YZ-21")["lokasyon"] == "Ankara Deposu"   # yeni tesis eklendi
    assert F.cihaz_kaydi(con, "YZ-11")["lokasyon"] == "Tuzla Aktarma Deposu"                   # büyük/küçük harf farkı


def test_tesis_kapsama(con):
    k = olcum.tesis_kapsama(con)
    tuzla = next(t for t in k["tesisler"] if t["ad"].startswith("Tuzla"))
    assert tuzla["hucreler"]["aksam:donanim"] == ["Onur Yıldız"] and tuzla["hucreler"]["gunduz:donanim"] == []
    assert tuzla["bos"] > 0 and tuzla["tek"] >= 1
