"""Yazılı kuralların sınırları (31 Aralık 2026).

Neden: koda her seferinde tek bir yanlış yazılıp ("kırmızı sınırı 60 yerine 65", "izin son günü sayılmaz") bütün takım
koşturuldu. Aşağıdaki kurallar bozulduğunda takım yeşil kalıyordu: çoğu, tipik durumu deniyor ama kuralın tam sınırını
ya da kuralı devre dışı bırakan veriyi denemiyordu. Buradaki her test, adındaki kural bozulunca kırmızı olur.
"""
from datetime import date, datetime, timedelta

import pytest

from emanet import risk, takip, takvim, usta, veri_uret, yetki
from emanet import yonlendirme as Y
from emanet.db import baglan

BUGUN = date.today()
GUNDUZ = datetime.now().replace(hour=10, minute=0, second=0, microsecond=0)


@pytest.fixture()
def con(tmp_path):
    c = baglan(tmp_path / "t.db")
    veri_uret.uret(c, BUGUN)
    return c


def kid(con, kod):
    return con.execute("SELECT id FROM kategori WHERE kod=?", (kod,)).fetchone()[0]


def pid(con, ad):
    return con.execute("SELECT id FROM kisi WHERE ad=?", (ad,)).fetchone()[0]


# ---------------------------------------------------------------- risk

@pytest.mark.parametrize("puan,seviye", [(60, "kirmizi"), (59, "sari"), (35, "sari"), (34, "yesil")])
def test_seviye_siniri_tam_degerde(puan, seviye):
    assert risk.seviye(puan) == seviye


@pytest.mark.parametrize("gun,listede", [(59, False), (60, True)])
def test_pratigi_kalmamis_60_gunden_once_denmez(gun, listede):
    simdi = datetime(2026, 12, 1, 10)
    son = (simdi - timedelta(days=gun)).isoformat(timespec="minutes")
    v = dict(simdi=simdi, sayim={1: {7: 1, 8: 9}}, eski={1: {7: 5}}, son_cozum={1: {7: son}}, kisiler={7: {"ad": "Ada"}})
    assert bool(risk.pratigi_kalmayanlar(v, 1)) is listede


def test_ya_giderse_yazili_cozum_beklemeyi_kisaltir(con):
    """Geride bilen kalmıyorsa: yazılı çözüm varsa süre 1,5 katı, yoksa 2,5 katı."""
    def satir():
        return next(e for e in risk.ya_giderse(con, elif_, simdi=GUNDUZ)["etkilenen"] if e["kategori_id"] == dalga)
    elif_, dalga = pid(con, "Elif Kaya"), kid(con, "DALGA")
    con.execute("DELETE FROM cozum_karti WHERE kategori_id=?", (dalga,))
    con.execute("DELETE FROM recete WHERE kategori_kod='DALGA'")
    con.execute("UPDATE kategori SET talimat_var=0 WHERE id=?", (dalga,))
    yazisiz = satir()
    con.execute("UPDATE kategori SET talimat_var=1 WHERE id=?", (dalga,))
    yazili = satir()
    assert yazisiz["yedeksiz"] and yazili["yedeksiz"]
    assert (yazisiz["sure_carpani"], yazili["sure_carpani"]) == (2.5, 1.5)
    assert yazili["ek_dakika"] < yazisiz["ek_dakika"]


def test_kirmiziya_donen_zaten_kirmizi_olani_saymaz(con):
    gorulen = False
    for (p,) in con.execute("SELECT id FROM kisi WHERE aktif=1").fetchall():
        y = risk.ya_giderse(con, p, simdi=GUNDUZ)
        zaten = {e["ad"] for e in y["etkilenen"] if e["seviye_once"] == "kirmizi"}
        gorulen = gorulen or bool(zaten)
        assert not zaten & set(y["kirmiziya_donen"])
    assert gorulen, "örnek veride zaten kırmızı konusu olan kişi yok: test bir şey sınamıyor"


def test_ayrilacak_kisiye_egitim_yazilmaz(con):
    """Plandaki her öğrenen sırayla ayrılacak yapılır; hiçbirinde planda kalmaz."""
    ogrenenler = {s["ogrenen_id"] for s in risk.egitim_plani(con, 150, simdi=GUNDUZ)["satirlar"] if s["ogrenen_id"]}
    assert len(ogrenenler) >= 3
    for p in ogrenenler:
        con.execute("DELETE FROM devir")
        con.execute("INSERT INTO devir(kisi_id,cikis_tarihi,baslangic) VALUES(?,?,?)",
                    (p, (BUGUN + timedelta(days=20)).isoformat(), GUNDUZ.isoformat(timespec="minutes")))
        plan = risk.egitim_plani(con, 150, simdi=GUNDUZ)["satirlar"]
        assert plan and p not in {k for s in plan for k in (s["ogrenen_id"], s["ogreten_id"])}


def test_takvimde_taslak_bitmeden_duzeltme_baslamaz():
    def adim(tur, saat, kisi, onceki=None):
        return dict(kategori_id=1, kategori="ERP", tur=tur, saat=saat, ogreten_id=kisi, ogreten=str(kisi), ogrenen_id=None,
                    ogrenen=None, puan_once=90, puan_sonra=40, onceki=onceki)
    # Düzeltecek kişi boş: kural olmasa ilk gün başlardı
    t = takvim.takvim_olustur([adim("kart_taslak", 3, 1), adim("kart_duzelt", 1, 2, onceki=1)], date(2026, 11, 30))
    taslak = max(o["tarih"] for o in t["oturumlar"] if o["tur"] == "kart_taslak")
    duzeltme = min(o["tarih"] for o in t["oturumlar"] if o["tur"] == "kart_duzelt")
    assert duzeltme > taslak


# ---------------------------------------------------------------- atama

def test_iznin_son_gunu_de_izinlidir(con):
    p = pid(con, "Elif Kaya")
    con.execute("DELETE FROM musaitlik WHERE kisi_id=?", (p,))
    con.execute("INSERT INTO musaitlik(kisi_id,baslangic,bitis,tur) VALUES(?,?,?,'izin')", (p, "2026-12-07", "2026-12-11"))
    gunler = {g: p in usta.izinliler(con, g) for g in ("2026-12-06", "2026-12-07", "2026-12-11", "2026-12-12")}
    assert gunler == {"2026-12-06": False, "2026-12-07": True, "2026-12-11": True, "2026-12-12": False}


def _cirak(con):
    from emanet import degisim
    b = con.execute("SELECT id FROM birim WHERE ad='Depo Sistemleri'").fetchone()[0]
    return degisim.kisi_ekle(con, "Deneme Kişi", b, "gunduz")["kisi"]["id"]


def _barkod_atamasi(con):
    return usta.yonlendir(con, kid(con, "BARKOD"), GUNDUZ, "gunduz", "Barkod okunmuyor", "Depolama", aciliyet=2)


def test_ciraga_yaninda_bilen_yoksa_cagri_verilmez(con):
    yeni = _cirak(con)
    assert _barkod_atamasi(con)["cirak"]
    # Konuyu bilenler izinde: vardiyada yalnız bilmeyenler kalır
    k = kid(con, "BARKOD")
    bilen = [r[0] for r in con.execute("SELECT cozen_kisi_id FROM cagri WHERE kategori_id=? AND cozen_kisi_id IS NOT NULL "
                                       "GROUP BY 1 HAVING COUNT(*)>=2", (k,))]
    for p in bilen:
        con.execute("INSERT INTO musaitlik(kisi_id,baslangic,bitis,tur) VALUES(?,?,?,'izin')", (p, BUGUN.isoformat(), BUGUN.isoformat()))
    a = _barkod_atamasi(con)
    assert yeni not in bilen and not a.get("cirak")


def test_ciragin_uzerinde_iki_acik_cagri_varken_ucuncusu_verilmez(con):
    yeni = _cirak(con)
    for beklenen in (True, True, False):
        a = _barkod_atamasi(con)
        assert (a["kisi_id"] == yeni) is beklenen
        con.execute("INSERT INTO cagri(metin,acan_birim,aciliyet,kategori_id,durum,atanan_kisi_id,acilis,vardiya,kaynak) "
                    "VALUES('Barkod okunmuyor','Depolama',2,?,'acik',?,?,'gunduz','usta')",
                    (kid(con, "BARKOD"), yeni, GUNDUZ.isoformat(timespec="minutes")))


def test_yerinde_is_uzman_baska_tesisteyken_tesistekine_gider(con):
    """Tesisteki kişi modelin ilk sırası değilken denenir; ilk sıradaysa tesis kuralı olmadan da o seçilirdi."""
    k = kid(con, "ETIKET_YAZICI")
    con.execute("INSERT OR REPLACE INTO meta(anahtar,deger) VALUES('cirak_modu','0'),('paylastirma','0')")
    serbest = usta.yonlendir(con, k, GUNDUZ, "gunduz", "Yazıcı basmıyor")
    ikinci = next(s for s in serbest["siralama"] if s["kisi_id"] != serbest["kisi_id"] and s["durum"] == "vardiyada"
                  and s["olasilik"] > 0.01)
    con.execute("INSERT INTO lokasyon(ad) VALUES('Deneme Deposu')")
    yer = con.execute("SELECT id FROM lokasyon WHERE ad='Deneme Deposu'").fetchone()[0]
    con.execute("UPDATE kisi SET lokasyon_id=? WHERE id=?", (yer, ikinci["kisi_id"]))
    a = usta.yonlendir(con, k, GUNDUZ, "gunduz", "Yazıcı basmıyor", lokasyon_id=yer)
    assert a["kisi_id"] == ikinci["kisi_id"] and a["yerinde"] is True


def test_ekipte_kimse_kalmasa_da_mudure_kendiliginden_atanmaz(con):
    m = Y.koordinator(con)["id"]
    k = kid(con, "SIFRE_HESAP")
    birim = con.execute("SELECT birim_id FROM kategori WHERE id=?", (k,)).fetchone()[0]
    con.execute("UPDATE kisi SET birim_id=? WHERE id=?", (birim, m))
    con.execute("UPDATE kisi SET aktif=0 WHERE birim_id=? AND id<>?", (birim, m))
    assert usta.yonlendir(con, k, GUNDUZ, "gunduz", "Şifremi unuttum")["kisi_id"] is None


# ---------------------------------------------------------------- aktarma

def test_aktarilan_cagri_iki_ekipte_de_olan_gonderene_donmez(con):
    """Gönderen, çağrının gittiği ekibin de üyesiyse (ve en uygunuysa) çağrı yine ona dönmez."""
    c = usta.cagri_ac(con, "Terminal ekranı donuyor", kategori_id=kid(con, "EL_TERMINALI"), aciliyet=3, alan="wms", simdi=GUNDUZ)
    en_uygun = usta.yonlendir(con, kid(con, "EL_TERMINALI"), GUNDUZ, None, c["metin"], c["acan_birim"], 3, None, "donanim")["kisi_id"]
    con.execute("UPDATE cagri SET atanan_kisi_id=? WHERE id=?", (en_uygun, c["id"]))
    d = Y.aktar(con, c["id"], "yanlis_ekip", "donanim", simdi=GUNDUZ)
    assert d["atanan_kisi_id"] and d["atanan_kisi_id"] != en_uygun


def test_mudur_ayrilmis_kisiye_cagri_veremez(con):
    c = usta.cagri_ac(con, "Terminal ekranı donuyor", kategori_id=kid(con, "EL_TERMINALI"), alan="wms", simdi=GUNDUZ)
    p = c["atanan_kisi_id"]
    con.execute("UPDATE kisi SET aktif=0 WHERE id=?", (p,))
    with pytest.raises(ValueError, match="Kişi bulunamadı"):
        Y.mudur_karari(con, c["id"], p)


def test_reddedilen_kural_onerisi_yeniden_cikmaz(con):
    o = Y.kural_onerileri(con)[0]
    Y.kural_karari(con, o["kod"], o["belirti"], o["onerilen"], False)
    assert (o["kod"], o["belirti"], o["onerilen"]) not in {(x["kod"], x["belirti"], x["onerilen"]) for x in Y.kural_onerileri(con)}


def test_belirtinin_kucuk_payi_aktarildiysa_kural_onerilmez(con):
    """Aynı belirtiyle açılan çağrıların %30'undan azı aktarıldıysa kural doğrudur; öneri çıkmaz."""
    o = Y.kural_onerileri(con)[0]
    ek = con.execute("SELECT ek_bilgi FROM cagri WHERE ek_bilgi LIKE ? LIMIT 1", (f'%"{o["belirti"]}"%',)).fetchone()[0]
    for _ in range(o["aktarilan"] * 4):   # payı %25'in altına indirir
        con.execute("INSERT INTO cagri(metin,acan_birim,aciliyet,kategori_id,durum,acilis,vardiya,kaynak,ek_bilgi) "
                    "VALUES('Ekran donuyor','Depolama',2,?,'kapali',?,'gunduz','usta',?)",
                    (kid(con, o["kod"]), GUNDUZ.isoformat(timespec="minutes"), ek))
    assert (o["kod"], o["belirti"]) not in {(x["kod"], x["belirti"]) for x in Y.kural_onerileri(con)}


# ---------------------------------------------------------------- yetki ve oturum

def _talep_hesabi(con, kullanici_adi, bolum):
    con.execute("INSERT INTO kullanici(kullanici_adi,ad,rol,acan_birim) VALUES(?,?,'talep',?)", (kullanici_adi, "Ali Deneme", bolum))
    return yetki.kullanici(con, con.execute("SELECT id FROM kullanici WHERE kullanici_adi=?", (kullanici_adi,)).fetchone()[0])


def test_ayni_adli_baska_bolumdeki_calisan_eski_cagriyi_goremez(con):
    c = usta.cagri_ac(con, "Yazıcı etiket basmıyor", "Sevkiyat", kategori_id=kid(con, "ETIKET_YAZICI"), acan_kisi="Ali Deneme", simdi=GUNDUZ)
    yetki.cagri_denetle(con, _talep_hesabi(con, "ali.sevkiyat", "Sevkiyat"), c["id"])
    with pytest.raises(PermissionError):
        yetki.cagri_denetle(con, _talep_hesabi(con, "ali.depolama", "Depolama"), c["id"])


def test_suresi_dolan_ve_kapatilan_hesabin_oturumu_duser(con, monkeypatch):
    k = _talep_hesabi(con, "ali.oturum", "Sevkiyat")
    jeton = yetki.jeton_uret(con, k)
    assert yetki.jeton_coz(con, con, jeton)["id"] == k["id"]
    simdi = yetki.time.time()
    monkeypatch.setattr(yetki.time, "time", lambda: simdi + yetki.OMUR_SN + 5)
    assert yetki.jeton_coz(con, con, jeton) is None
    monkeypatch.undo()
    assert yetki.jeton_coz(con, con, jeton)
    con.execute("UPDATE kullanici SET aktif=0 WHERE id=?", (k["id"],))
    assert yetki.jeton_coz(con, con, jeton) is None


# ---------------------------------------------------------------- dikkat listesi

@pytest.mark.parametrize("degisen,uyarir", [
    ({}, True),                                  # kırmızı, tek bilen, çağrıların tam %60'ı bir kişide
    ({"en_cok_cozen": {"ad": "Ada", "pay": 0.59}}, False),
    ({"en_cok_cozen": None}, False),             # çözen yoksa kimsenin adı yazılmaz
    ({"yetkin_sayisi": 2}, False),               # yedeği var
    ({"seviye": "sari"}, False),
    ({"yeni_konu": True}, False),                # yeni sistemin kendi erken uyarısı var
])
def test_yedegi_yok_uyarisi_yalniz_sartlari_tasiyan_konuya(con, monkeypatch, degisen, uyarir):
    ornek = next(dict(r) for r in risk.risk_haritasi(con))
    satir = {**ornek, "ad": "Deneme konusu", "seviye": "kirmizi", "yetkin_sayisi": 1, "yeni_konu": None,
             "en_cok_cozen": {"ad": "Ada", "pay": 0.6}, **degisen}
    monkeypatch.setattr(risk, "risk_haritasi", lambda *a, **k: [satir])
    metinler = [d["metin"] for d in takip.dikkat(con) if d["sayfa"] == "giderse"]
    assert any("Deneme konusu" in m for m in metinler) is uyarir
