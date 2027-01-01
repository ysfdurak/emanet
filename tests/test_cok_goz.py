"""Çok gözlü taramada (17 Aralık 2026) doğrulanan hatalar: sayılar ekranlar arasında tutmalı, kayıtlı izin ve süren
devir plana yansımalı, geçersiz ya da geri alınması zor iş sessizce yapılmamalı. Test adındaki M numarası tarama kaydıdır."""
import json
from datetime import date, datetime, timedelta

import pytest
from fastapi.testclient import TestClient

from emanet import cagri_formu, degisim, devir, ice_aktar, olcum, otomasyon, risk, takip, takvim, usta, yonlendirme
from emanet.api import WEB, app
from emanet.db import baglan
from emanet.i18n import dil_ayarla, dil_geri_al, katalog_yukle
from emanet.veri_uret import uret

BUGUN = date.today()


def gun(n):
    return (BUGUN + timedelta(days=n)).isoformat()


@pytest.fixture()
def con():
    c = baglan(":memory:")
    uret(c)
    return c


def kid(con, ad):
    return con.execute("SELECT id FROM kisi WHERE ad=?", (ad,)).fetchone()[0]


def konu(con, kod):
    return con.execute("SELECT id FROM kategori WHERE kod=?", (kod,)).fetchone()[0]


def risk_satiri(con, kod, **k):
    return next(r for r in risk.risk_haritasi(con, **k) if r["kod"] == kod)


@pytest.fixture()
def ingilizce():
    katalog_yukle(WEB / "i18n-en.js")
    j = dil_ayarla("en")
    yield
    dil_geri_al(j)


# ---------------------------------------------------------------- sayılar tutmalı

def test_m1_ilk_tepki_dilden_bagimsiz(con):
    tr = olcum.cagri_olculeri(con, 30)
    j = dil_ayarla("en")
    try:
        en = olcum.cagri_olculeri(con, 30)
    finally:
        dil_geri_al(j)
    assert tr["ozet"]["tepki_olculen"] > 50
    for a in ("tepki_olculen", "tepki_ortanca_dk"):
        assert en["ozet"][a] == tr["ozet"][a]
    assert [k["tepki_ortanca_dk"] for k in en["kisiler"]] == [k["tepki_ortanca_dk"] for k in tr["kisiler"]]


def test_m2_yuzde_kisinin_gercek_payi(con):
    k = konu(con, "DALGA")
    con.execute("DELETE FROM cozum_karti WHERE kategori_id=?", (k,))
    con.execute("UPDATE cagri SET kategori_id=? WHERE kategori_id=? AND durum='kapali'", (konu(con, "RAPOR"), k))
    an = (datetime.now() - timedelta(days=3)).isoformat(timespec="minutes")
    for ad in ("Murat Özkan", "Derya Güneş"):
        con.execute("INSERT INTO cagri(metin,acan_birim,aciliyet,kategori_id,durum,cozen_kisi_id,acilis,kapanis,sure_dk,vardiya,kaynak) "
                    "VALUES('x','Depolama',2,?,'kapali',?,?,?,10,'gunduz','usta')", (k, kid(con, ad), an, an))
    r = risk_satiri(con, "DALGA")
    assert r["toplam_cozum"] == 2 and r["en_cok_cozen"]["pay"] == 0.5 and r["yogunlasma"] == 1   # puan hâlâ en kötü durum
    assert not any("%100" in n for n in r["nedenler"])
    assert not any("%100" in d["metin"] and r["ad"] in d["metin"] for d in takip.dikkat(con))
    d = ice_aktar.analiz_et("tarih;birim;konu;cozen;sure_dk;kritiklik\n01.12.2026;BT;Yazıcı;Ali;30;3\n02.12.2026;BT;Yazıcı;Veli;20;3")
    assert not any("%100" in n for n in d["konular"][0]["nedenler"])


def test_m3_ayrilan_kisi_kisi_toplamini_bozmaz(con):
    degisim.kisi_ayrildi(con, kid(con, "Elif Kaya"))
    o = olcum.cagri_olculeri(con, 30)
    assert sum(k["kapattigi"] for k in o["kisiler"]) + sum(
        1 for _ in con.execute("SELECT 1 FROM cagri WHERE kaynak='usta' AND durum='kapali' AND cozen_kisi_id IS NULL AND kapanis>=?", (gun(-30),))
    ) == o["ozet"]["kapanan"]
    elif_ = next(k for k in o["kisiler"] if k["ad"] == "Elif Kaya")
    assert elif_["ayrildi"] and elif_["kapattigi"] > 0 and not elif_["yuk_fazla"]


def test_m4_senaryo_ve_simulasyon_cagrilarinin_tesisi_var(con):
    son = con.execute("SELECT MAX(id) FROM cagri").fetchone()[0]
    for s in ("kurulum_eksik", "toplu", "bozulma"):
        otomasyon.senaryo(con, s)
    devir.ilerlet_demo(con, devir.baslat(con, kid(con, "Elif Kaya"), gun(21))["id"])
    risk.egitim_plani(con, 60, kaydet=True)
    takip.plan_simule_et(con)
    assert con.execute("SELECT COUNT(*) FROM cagri WHERE id>? AND kaynak='usta'", (son,)).fetchone()[0] > 12
    assert not con.execute("SELECT COUNT(*) FROM cagri WHERE id>? AND kaynak='usta' AND lokasyon_id IS NULL", (son,)).fetchone()[0]
    assert con.execute("SELECT COUNT(*) FROM toplu_olay").fetchone()[0]   # üç Wi-Fi çağrısı yine tek olay
    o = olcum.cagri_olculeri(con, 30)
    assert sum(t["acik"] for t in o["tesisler"]) == o["ozet"]["acik"] and sum(t["kapanan"] for t in o["tesisler"]) == o["ozet"]["kapanan"]


def test_m5_karar_gecmis_risk_noktalarini_degistirmez(con):
    once = takip.risk_seyri(con)["noktalar"]
    risk.egitim_plani(con, 60, kaydet=True)
    takip.plan_simule_et(con)                      # plan 32 gün önce başlamış sayılır
    degisim.kisi_ayrildi(con, kid(con, "Elif Kaya"))   # bugün ayrıldı: dün hâlâ çalışıyordu
    sonra = takip.risk_seyri(con)["noktalar"]
    eski = [n for n in once if n["tarih"] < gun(-32)]
    assert len(eski) >= 3 and eski == sonra[:len(eski)]
    assert sonra[-1]["ortalama"] != once[-1]["ortalama"]   # bugünkü nokta kararları gösterir


# ---------------------------------------------------------------- izin ve devir plana yansır

def oturumu(takvim_, kisi):
    return [o for o in takvim_["oturumlar"] if kisi in (o["ogreten_id"], o["ogrenen_id"])]


def test_m14_plan_takvimi_izin_gunune_oturum_koymaz():
    c = TestClient(app, base_url="https://testserver")   # ziyaretçi çerezi Secure: kendi kopyası korunsun
    b = {"origin": "https://testserver"}
    plan = lambda: c.post("/api/egitim-plani", json={"butce_saat": 60}, headers=b).json()["takvim"]
    c.post("/api/izin/kaydet", json={"kisi_id": 1, "baslangic": gun(300), "bitis": gun(300)}, headers=b)   # kendi kopyası
    kisi = plan()["oturumlar"][0]["ogreten_id"]
    ilk = min(o["tarih"] for o in oturumu(plan(), kisi))
    son = (date.fromisoformat(ilk) + timedelta(days=9)).isoformat()
    assert c.post("/api/izin/kaydet", json={"kisi_id": kisi, "baslangic": ilk, "bitis": son}, headers=b).status_code == 200
    os = oturumu(plan(), kisi)
    assert os and not [o for o in os if ilk <= o["tarih"] <= son]
    csv = c.get("/api/egitim-plani/takvim.csv?butce_saat=60").text
    ad = os[0]["ogreten"] if os[0]["ogreten_id"] == kisi else os[0]["ogrenen"]
    yasak = {(date.fromisoformat(ilk) + timedelta(days=i)).strftime("%d.%m.%Y") for i in range(10)}
    assert not [s for s in csv.splitlines() if ad in s and s.split(";")[1] in yasak]


def test_m15_devir_takvimi_izni_atlar_ve_soyler(con):
    e = kid(con, "Elif Kaya")
    takip.izin_kaydet(con, e, gun(3), gun(12))
    d = devir.baslat(con, e, gun(21))
    os = oturumu(d["takvim"], e)
    assert os and not [o for o in os if gun(3) <= o["tarih"] <= gun(12)]
    assert any("izinli" in u["metin"] and "Elif Kaya (10 gün)" in u["metin"] for u in d["uyarilar"])


def test_m16_devri_suren_kisi_planda_yok(con):
    e = kid(con, "Elif Kaya")
    assert any(s["ogreten_id"] == e for s in risk.egitim_plani(con, 60)["satirlar"])
    devir.baslat(con, e, gun(21))
    p = risk.egitim_plani(con, 60)
    assert p["satirlar"] and not [s for s in p["satirlar"] if e in (s["ogreten_id"], s["ogrenen_id"])]
    assert p["devirdekiler"][0]["ad"] == "Elif Kaya" and "Sipariş dalgası açılmıyor" in p["devirdekiler"][0]["konular"]


def test_m18_devir_kapaninca_kontrol_maddeleri_kaybolmaz(con):
    e = kid(con, "Elif Kaya")
    con.execute("UPDATE recete SET sahip='Elif Kaya' WHERE kod=(SELECT kod FROM recete WHERE tur='onarim' LIMIT 1)")
    d = devir.baslat(con, e, gun(21))
    once = {m["kod"] for m in d["maddeler"]}
    assert any(k.startswith("kart:") for k in once) and any(k.startswith("sahip:") for k in once)
    degisim.kisi_ayrildi(con, e, gun(21), devir_tamam=True)   # "Devri tamamla" yolu
    sonra = {m["kod"]: m["yapildi"] for m in devir.durum(con, d["id"])["maddeler"]}
    assert set(sonra) == once
    assert not any(v for k, v in sonra.items() if k.startswith(("kart:", "sahip:")))


def test_m23_m24_izin_silinir_ve_iki_kez_kaydedilmez(con):
    e = kid(con, "Elif Kaya")
    takip.izin_kaydet(con, e, gun(5), gun(14))
    with pytest.raises(ValueError, match="zaten kayıtlı"):
        takip.izin_kaydet(con, e, gun(5), gun(14))
    say = lambda: [r[0] for r in con.execute("SELECT id FROM musaitlik WHERE kisi_id=? AND baslangic=? AND bitis=?", (e, gun(5), gun(14)))]
    assert len(say()) == 1
    i = say()[0]
    assert takip.izin_sil(con, i)["silindi"] and not say()
    with pytest.raises(ValueError):
        takip.izin_sil(con, i)


def test_m69_gelecek_hafta_bu_hafta_diye_duyurulmaz(con):
    takip.izin_kaydet(con, kid(con, "Murat Özkan"), gun(5), gun(8))
    metin = [d["metin"] for d in takip.dikkat(con) if "izinler yüzünden" in d["metin"]]
    assert metin and not any("Bu hafta" in m for m in metin)


def test_m70_acil_yuksek_riskten_once(con):
    takip.izin_kaydet(con, kid(con, "Murat Özkan"), gun(1), gun(4))
    k = [d["sayfa"] for d in takip.dikkat(con) if d["seviye"] == "kirmizi"]
    assert "izin" in k and "giderse" in k and k.index("izin") < k.index("giderse")


def test_m71_ayrilacak_kisi_yedek_sayilmaz(con):
    e, m = kid(con, "Elif Kaya"), kid(con, "Murat Özkan")
    once = risk.ya_giderse(con, m, 21)
    assert any("Elif Kaya" in x["kalan_yetkinler"] for x in once["etkilenen"])
    devir.baslat(con, e, gun(9))
    sonra = risk.ya_giderse(con, m, 21)
    assert not any("Elif Kaya" in x["kalan_yetkinler"] for x in sonra["etkilenen"])
    assert [a["ad"] for a in sonra["ayrilacaklar"]] == ["Elif Kaya"]
    assert any("Elif Kaya" in x["kalan_yetkinler"] for x in risk.ya_giderse(con, m, 5)["etkilenen"])   # 5 gün sonra hâlâ burada


# ---------------------------------------------------------------- çağrı

def test_m34_aktarma_su_anki_vardiyaya_gider(con):
    aksam = datetime.combine(BUGUN, datetime.min.time()).replace(hour=21)
    c = con.execute("SELECT id FROM cagri WHERE durum='acik' AND kaynak='usta' AND alan!='wms' LIMIT 1").fetchone()[0]
    con.execute("UPDATE cagri SET vardiya='gece', asama='atandi' WHERE id=?", (c,))
    con.execute("DELETE FROM aktarim WHERE cagri_id=?", (c,))
    con.execute("DELETE FROM musaitlik")
    r = yonlendirme.aktar(con, c, "yanlis_ekip", "wms", simdi=aksam)
    assert con.execute("SELECT vardiya FROM kisi WHERE id=?", (r["atanan_kisi_id"],)).fetchone()[0] == "aksam"


def test_m32_kart_basligi_sikayet_cumlesi_degil(con):
    c = con.execute("SELECT id, metin FROM cagri WHERE durum='acik' AND kaynak='usta' LIMIT 1").fetchone()
    usta.cagri_kapat(con, c["id"], cozum_notu="Servisi yeniden başlattım\nKuyruğu temizledim", karta_donustur=True, sure_dk=5)
    b = con.execute("SELECT baslik FROM cozum_karti ORDER BY id DESC").fetchone()[0]
    assert "Servisi yeniden başlattım" in b and c["metin"][:20] not in b


# ---------------------------------------------------------------- döküm ve envanter

def test_m47_gelecek_tarihli_satir_atlanir_ve_soylenir():
    s = (datetime.now() - timedelta(days=15)).strftime("%d.%m.%Y")
    r = ice_aktar.analiz_et(f"tarih;birim;konu;cozen;sure_dk;kritiklik\n{s};BT;Yazıcı;Ali;30;3\n{s};BT;Yazıcı;Ayşe;20;3\n03.12.2090;BT;Yazıcı;Veli;10;2")
    assert r["yukleme"]["satir"] == 2 and r["yukleme"]["atlanan"] == {"tarih gelecekte": 1}
    assert r["pencere"].split(" – ")[1] <= BUGUN.isoformat()


TEK_CIHAZ = "no;tür;model;tesis\nEL-014;terminal;Zebra TC52;Gebze Ana Dağıtım Merkezi"


def test_m49_deneme_yazmadan_sayar(con):
    once = con.execute("SELECT COUNT(*) FROM cihaz WHERE durum='aktif'").fetchone()[0]
    s = cagri_formu.envanter_ice_aktar(con, TEK_CIHAZ, tam=True, deneme=True)
    assert s["hurdaya"] == 0 and len(s["kapanacak"]) == once - 1 and s["toplam"] == once   # onaysız hiçbiri ayrılmaz
    assert con.execute("SELECT COUNT(*) FROM cihaz WHERE durum='aktif'").fetchone()[0] == once


def test_m48_m50_hurda_cihaz_modelde_ve_uyarida_yok(con):
    onay = cagri_formu.envanter_ice_aktar(con, TEK_CIHAZ, tam=True, deneme=True)["kapanacak"]
    cagri_formu.envanter_ice_aktar(con, TEK_CIHAZ, tam=True, onay=onay)
    o = cagri_formu.envanter_ozeti(con)
    assert len(o["modeller"]) == 1 and o["modeller"][0]["cihaz"] == 1
    assert o["modeller"][0]["cagri"] == cagri_formu.cihaz_gecmisi(con, "EL-014")["toplam"]
    assert {t["no"] for t in cagri_formu.tekrarlayan_cihazlar(con)} <= {"EL-014"}


# ---------------------------------------------------------------- indirilen dosyalar

def test_m52_m76_dosyalar_ingilizce_ve_oturum_tarihe_benzemez():
    c = TestClient(app, base_url="https://testserver")   # ziyaretçi çerezi Secure: kendi kopyası korunsun
    b = {"origin": "https://testserver"}
    tr = c.get("/api/egitim-plani/takvim.csv?butce_saat=60").text
    assert "1. oturum (toplam " in tr and not __import__("re").search(r";\d+/\d+;", tr)
    en = c.get("/api/egitim-plani/takvim.csv?butce_saat=60&lang=en").text
    assert "Week,Date,Day" in en and ";" not in en.split("\r\n")[0]   # İngilizce Excel virgül bekler
    risk = c.get("/api/risk.csv?lang=en")
    assert risk.text.split("\r\n")[0].count(",") == 12 and "risk-map" in risk.headers["content-disposition"]
    assert en.startswith("﻿Week,Date,Day,Topic")
    satir = en.splitlines()[1].split(",")
    assert satir[2] == "Monday" and "Session " in en and "Çözümü yazar" not in en and "Sipariş dalgası" not in en
    d = c.post("/api/devir-sureci", json={"kisi_id": next(k["id"] for k in c.get("/api/tanimlar").json()["kisiler"] if k["ad"] == "Murat Özkan"),
                                          "cikis_tarihi": gun(21)}, headers=b).json()
    for yol in (f"/api/devir-sureci/{d['id']}/tutanak.md", f"/api/devir/{d['kisi']['id']}/indir"):
        tr, en = c.get(yol).text, c.get(yol + "?lang=en").text
        assert tr.startswith("# Devir ") and "## Konular" in tr
        assert en.startswith("# Handover") and "## Topics" in en
        for s in ("Konular", "Kontrol listesi", "Devir", "ERP entegrasyon", "Açık", "vardiyası", "Başlamadı", "kimse"):
            assert s not in en, (yol, s, [x for x in en.splitlines() if s in x][:2])


def test_m43_m44_sinirlar(con):
    with pytest.raises(ValueError, match="uzun olamaz"):
        olcum.hedef_kaydet(con, 3, 600, 6)
    assert olcum.hedef_kaydet(con, 3, 30, 240)


# --- Yeniden denetim (düzeltmeyi yapmamış ajan) ---

def test_n1_ayrilan_kisinin_cagrilari_talepten_silinmez(con):
    once = {r["kod"]: r for r in risk.risk_haritasi(con)}
    degisim.kisi_ayrildi(con, kid(con, "Elif Kaya"))
    sonra = {r["kod"]: r for r in risk.risk_haritasi(con)}
    for kod, r in sonra.items():
        assert r["toplam_cozum"] == once[kod]["toplam_cozum"], kod
    d = max((r for r in sonra.values() if r["en_cok_cozen"]), key=lambda r: once[r["kod"]]["toplam_cozum"] - r["en_cok_cozen"]["adet"])
    assert d["en_cok_cozen"]["pay"] == pytest.approx(d["en_cok_cozen"]["adet"] / d["toplam_cozum"], abs=0.001)
    y = [e for e in risk.ya_giderse(con, kid(con, "Murat Özkan"), 21)["etkilenen"] if e["ayrilan_cozum"]]
    assert y and all(e["beklenen_cagri"] > 0.5 for e in y)


def test_n3_vardiyada_olan_kisiye_yerinde_yok_denmez(con):
    selin = con.execute("SELECT * FROM kisi WHERE ad='Selin Koç'").fetchone()
    con.execute("DELETE FROM musaitlik")
    gorulen = 0
    for (kat, ad) in con.execute("SELECT id, ad FROM kategori WHERE kaynak='usta'").fetchall():
        for alan in ("donanim", "ag"):
            s = json.dumps(usta.yonlendir(con, kat, vardiya="aksam", alan=alan, metin=ad, lokasyon_id=selin["lokasyon_id"]), ensure_ascii=False)
            assert "Selin Koç akşam" not in s, (ad, alan)
            gorulen += "vardiyada Selin Koç var" in s
    assert gorulen   # durum örnek veride gerçekten oluşuyor; yoksa test bir şey denetlemez


def test_n6_ingilizce_cihaz_turu_ayni_modele_girer(con):
    cagri_formu.envanter_ice_aktar(con, "no;tür;model;tesis\nYZ-13;printer;Zebra ZT410;Gebze")
    assert con.execute("SELECT tur FROM cihaz WHERE no='YZ-13'").fetchone()[0] == "yazici"


def test_n7_denetlenemeyen_uzun_izin_kaydedilmez(con):
    with pytest.raises(ValueError, match="60 gün"):
        takip.izin_kaydet(con, kid(con, "Murat Özkan"), gun(5), gun(100))


def test_ingilizce_demoda_kisi_adlari_ingilizcedir_kurumda_degismez(monkeypatch):
    import emanet.api as api
    c = TestClient(app, base_url="https://testserver")
    tr, en = c.get("/api/risk.csv").text, c.get("/api/risk.csv?lang=en").text
    assert "Murat Kaya" in tr and "Daniel Hughes" not in tr
    assert "Daniel Hughes" in en and "Murat Kaya" not in en
    monkeypatch.setattr(api, "giris_kipi", lambda: "sifre")   # kurumda ad gerçek kişidir
    assert "Daniel Hughes" not in c.get("/api/risk.csv?lang=en").text
