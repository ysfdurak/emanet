"""Ayrılan ve yeniden giren kişi (1 Ocak 2027).

1. Çözen kişi işten ayrıldıktan sonra açan "Hayır, devam ediyor" deyince çağrı ayrılmış kişiye açılıyordu.
2. Çıkıp yeniden giren kişiden sonraki yeni çalışana aynı sicil ve aynı bilgisayar numarası veriliyordu.
3. İleri tarihli ayrılış girilen kişi o gün değil hemen pasif oluyor, hesabı kapanıyordu.
4. Eski sürümde kapalı hâlde "İşlemde" kalmış çağrılar kendiliğinden kapanmıyordu."""
from datetime import date, datetime, timedelta

import pytest

from emanet import degisim, devir, otomasyon as A, usta

from test_emanet import con  # noqa: F401  (sıfırdan üretilmiş bellek veritabanı)


def _cagri(con):
    k = con.execute("SELECT k.id FROM kategori k JOIN kisi p ON p.birim_id=k.birim_id WHERE k.kod='DONANIM' OR k.ad LIKE '%ilgisayar%' LIMIT 1").fetchone()[0]
    acan = con.execute("SELECT ad, birim FROM hesap LIMIT 1").fetchone()
    return usta.cagri_ac(con, "Bilgisayar ekranı kararıyor, monitör açılmıyor", acan_birim=acan["birim"], kategori_id=k, acan_kisi=acan["ad"])["id"]


def _oku(con, i):
    return con.execute("SELECT c.durum, c.asama, c.atanan_kisi_id, p.aktif FROM cagri c LEFT JOIN kisi p ON p.id=c.atanan_kisi_id WHERE c.id=?", (i,)).fetchone()


def _hayir(con, i):
    m = con.execute("SELECT id FROM mesaj WHERE cagri_id=? AND tur='teyit' AND cevap IS NULL", (i,)).fetchone()[0]
    A.cevapla(con, m, "Hayır, devam ediyor")


def test_ayrilan_kisiye_cagri_yeniden_acilmaz(con):  # noqa: F811
    i, j = _cagri(con), _cagri(con)
    cozen = _oku(con, i)["atanan_kisi_id"]
    con.execute("UPDATE cagri SET atanan_kisi_id=? WHERE id=?", (cozen, j))
    for c in (i, j):
        usta.cagri_kapat(con, c, cozum_notu="Kablo")
    _hayir(con, j)   # çözen çalışıyor: ona döner, işlemdedir
    assert (_oku(con, j)["atanan_kisi_id"], _oku(con, j)["asama"]) == (cozen, "islemde")
    usta.cagri_kapat(con, j, cozum_notu="Kablo")
    degisim.kisi_ayrildi(con, cozen)
    _hayir(con, i)
    d = _oku(con, i)
    assert d["durum"] == "acik" and d["atanan_kisi_id"] != cozen and d["aktif"] == 1 and d["asama"] == "atandi"
    assert any("ayrıldı; yeniden yönlendirildi" in (o["aciklama"] or "") for o in usta.cagri_detay(con, i)["olaylar"])


def test_yeniden_giren_ve_sonraki_calisan_ayri_numara_alir(con):  # noqa: F811
    con.execute("UPDATE hesap SET sicil='S-42', cihaz=NULL WHERE ad=(SELECT ad FROM hesap LIMIT 1)")   # sayı olmayan eski değer
    gir = lambda ad: A.ise_giris(con, ad, "Depolama", "Vardiya sorumlusu")
    gir("Ali Deneme"); A.isten_cikis(con, "Ali Deneme"); gir("Ali Deneme"); gir("Veli Deneme"); gir("Can Deneme")
    for s in ("sicil", "cihaz"):
        no = [r[0] for r in con.execute(f"SELECT {s} FROM hesap WHERE {s} IS NOT NULL")]
        assert len(no) == len(set(no)), (s, sorted(no))
    assert con.execute("SELECT COUNT(*) FROM hesap WHERE ad='Ali Deneme'").fetchone()[0] == 1


def test_ileri_tarihli_ayrilis_kaydedilmez(con):  # noqa: F811
    k = con.execute("SELECT id FROM kisi WHERE ad='Elif Kaya'").fetchone()[0]
    aktif = lambda: con.execute("SELECT aktif FROM kisi WHERE id=?", (k,)).fetchone()[0]
    gun = lambda n: (date.today() + timedelta(days=n)).isoformat()
    for n in (1, 60):
        with pytest.raises(ValueError, match="Devri başlat"):
            degisim.kisi_ayrildi(con, k, gun(n))
        assert aktif() == 1
    # "Devri tamamla" son günden önce de kapatır (bilinçli tek akış); bugün ve geçmiş gün kaydedilir
    d = devir.baslat(con, k, gun(30))
    degisim.kisi_ayrildi(con, k, d["cikis_tarihi"], devir_tamam=True)
    assert aktif() == 0
    l = [r[0] for r in con.execute("SELECT id FROM kisi WHERE aktif=1 AND koordinator=0 LIMIT 2")]
    assert [degisim.kisi_ayrildi(con, l[0])["kisi"]["cikis"], degisim.kisi_ayrildi(con, l[1], gun(-3))["kisi"]["cikis"]] == [gun(0), gun(-3)]


def test_kapali_ama_islemde_kalmis_eski_cagri_kapanir(con):  # noqa: F811
    i, acik, sessiz = _cagri(con), _cagri(con), _cagri(con)
    for c in (i, sessiz):
        usta.cagri_kapat(con, c, cozum_notu="Kablo")
    con.execute("UPDATE cagri SET asama='islemde' WHERE id IN (?,?)", (i, acik))
    usta.onaysizlari_kapat(con, datetime.now() + timedelta(hours=usta.ONAY_BEKLEME_SAAT + 1))
    assert _oku(con, i)["asama"] == "kapali" and _oku(con, acik)["asama"] == "islemde"
    son = lambda c: con.execute("SELECT aciklama FROM cagri_olay WHERE cagri_id=? ORDER BY id DESC", (c,)).fetchone()[0]
    assert "aşaması düzeltildi" in son(i) and "cevap vermedi" not in son(i)
    assert "3 gün içinde cevap vermedi" in son(sessiz)
