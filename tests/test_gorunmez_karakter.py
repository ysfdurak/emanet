"""Yapıştırılan sıfır genişlikli boşluk (U+200B) strip() ile silinmez: zorunlu alan görünmez karakterle geçiyordu
(Zimmet ve Destek'teki bulgunun türdeşi, 1 Ocak 2027). Eski kayıtlar düzenlenebilir ve kapatılabilir kalır."""
import json
from datetime import date, timedelta

import pytest

from emanet import api, degisim, devir, otomasyon as A, sutunlar, usta
from emanet import cagri_formu as F
from emanet.dil import gorunen

from test_emanet import con  # noqa: F401
from test_hesap_ve_yanit import roller  # noqa: F401
from test_kalan_ocak import _cagri

GORUNMEZ = ["\u200b" * 12, " \u2060\ufeff\u200d \u00ad\u202e\u200e\u200f\u3164 ", "a" + "\u200b" * 12]


@pytest.mark.parametrize("g", GORUNMEZ)
def test_zorunlu_metin_gorunmez_karakterle_gecmez(con, g):  # noqa: F811
    once = con.total_changes
    with pytest.raises(ValueError, match="çok kısa"):
        usta.cagri_ac(con, g)
    birim = con.execute("SELECT id FROM birim LIMIT 1").fetchone()[0]
    with pytest.raises(ValueError, match="Ad gerekli"):
        degisim.kisi_ekle(con, g, birim, "gunduz")
    with pytest.raises(ValueError, match="adı gerekli"):
        degisim.gecis_kaydet(con, g, birim_id=birim)
    for ad in (g, "Ali " + "\u200b" * 5):
        with pytest.raises(ValueError, match="Ad ve soyad"):
            A.ise_giris(con, ad, "Depolama", "Vardiya sorumlusu")
    assert con.total_changes == once, "hiçbir şey yazılmadı"

    i = _cagri(con)
    kisi = con.execute("SELECT atanan_kisi_id FROM cagri WHERE id=?", (i,)).fetchone()[0]
    con.execute("INSERT INTO musaitlik(kisi_id,baslangic,bitis,tur) VALUES(?,date('now','localtime'),date('now','localtime'),'izin')", (kisi,))
    with pytest.raises(ValueError, match="gerekçe yaz"):
        usta.izin_gerekcesi(con, kisi, g)
    with pytest.raises(ValueError, match="Soru çok kısa"):
        usta.soru_sor(con, i, g)


def test_cozum_karti_ve_notu_bos_gorunmez(con):  # noqa: F811
    i, k = _cagri(con), con.execute("SELECT COUNT(*) FROM cozum_karti").fetchone()[0]
    kat = con.execute("SELECT kategori_id FROM cagri WHERE id=?", (i,)).fetchone()[0]
    for g in GORUNMEZ[:2]:
        with pytest.raises(ValueError, match="boş olamaz"):
            usta.cozum_karti_ekle(con, kat, "Başlık", g)
        with pytest.raises(ValueError, match="çözüm adımlarını yazın"):
            usta.cagri_kapat(con, i, cozum_notu=g + "\n" + g, karta_donustur=True)
    assert con.execute("SELECT COUNT(*) FROM cozum_karti").fetchone()[0] == k
    # Görünen metnin içindeki birleştirici (emoji) saklanır, görünmez başlık yerine olağan başlık yazılır
    usta.cagri_kapat(con, i, cozum_notu="Kablo takıldı 👩‍🔧\n\u200b", karta_donustur=True, baslik="\u200b")
    kart = con.execute("SELECT baslik, adimlar FROM cozum_karti ORDER BY id DESC LIMIT 1").fetchone()
    assert kart["adimlar"] == "Kablo takıldı 👩‍🔧" and "Kablo" in kart["baslik"]


def test_form_cevabi_envanter_ve_dokum_hucresi(con):  # noqa: F811
    kod = next(k for (k,) in con.execute("SELECT kod FROM kategori") if any(s.get("zorunlu") for s in F.sorular(k)))
    zorunlu = [s for s in F.sorular(kod) if s.get("zorunlu")]
    for g in [*GORUNMEZ[:2], "   "]:   # yalnız boşluk da "None" numaralı cihaz olarak geçiyordu
        with pytest.raises(ValueError, match="gerekli"):
            F.cevaplari_dogrula(kod, {s["kod"]: g for s in zorunlu})
        assert F.cihaz_no(g) is None and sutunlar.deger(g) == ""
    assert F.cihaz_no("yz 7") == "YZ-07" and sutunlar.deger(" WMS ") == "WMS"


def test_serbest_cevap(con):  # noqa: F811
    i = _cagri(con)
    usta.soru_sor(con, i, "Hangi ekranda oluyor?")
    m = con.execute("SELECT id FROM mesaj WHERE cagri_id=? AND tur='soru' AND cevap IS NULL", (i,)).fetchone()[0]
    for g in GORUNMEZ:
        with pytest.raises(ValueError, match="en az 3 harf"):
            A.cevapla(con, m, g)
    A.cevapla(con, m, "Giriş ekranı")


def test_gorusme_cevabi_eskiden_gorunmez_yazilmissa_cevaplanmamis_sayilir_ve_duzeltilir(con):  # noqa: F811
    kisi = con.execute("SELECT id FROM kisi WHERE aktif=1 LIMIT 1").fetchone()[0]
    d = devir.baslat(con, kisi, (date.today() + timedelta(days=30)).isoformat())["id"]
    con.execute("UPDATE devir SET gorusme=? WHERE id=?", (json.dumps({str(n): {"cevap": "\u200b", "kosul": "", "dogrulayan": ""} for n in range(len(devir.GORUSME_SORULARI))}), d))
    gorusme = lambda: next(m for m in devir.durum(con, d)["maddeler"] if m["kod"] == "gorusme")
    assert gorusme()["yapildi"] is False and "0/" in gorusme()["metin"]
    assert devir.tutanak(con, d).count("cevaplanmadı") == len(devir.GORUSME_SORULARI)
    for n in range(len(devir.GORUSME_SORULARI)):
        devir.gorusme_kaydet(con, d, n, "Anlatıldı", onceki=devir.durum(con, d)["gorusme"][n])
    assert gorusme()["yapildi"] is True


def test_kullanici_adi_gorunur_olmali_eski_hesap_kilitlenmez(roller):  # noqa: F811
    y = roller["yonetici"]
    hesap = lambda **k: {"kullanici_adi": "gorunmez.deneme", "ad": "Deneme Kişi", "rol": "talep", "acan_birim": "Depolama",
                         "sifre": "Gecici-Parola-1", **k}
    for g in [*GORUNMEZ, "   "]:
        r = y.post("/api/kullanicilar", json=hesap(ad=g))
        assert (r.status_code, r.json()["detail"]) == (400, "Ad gerekli")
        t = y.post("/api/kullanicilar/toplu", json={"metin": f"Kullanıcı adı;Ad soyad;Bölüm\nyeni.kisi;{g};Depolama\n"})
        assert t.status_code == 400 and not any(u["kullanici_adi"] == "yeni.kisi" for u in y.get("/api/kullanicilar").json())
    assert y.post("/api/kullanicilar/toplu", json={"metin": "\u200b"}).json()["detail"] == "Liste boş."

    assert y.post("/api/kullanicilar", json=hesap()).status_code == 200
    eski = "\u200b\u200b"   # eski sürümde böyle kaydedilmiş
    z = y.cookies.get("emanet_z")
    db = api.ziyaretciler.baglanti(z)
    db.execute("UPDATE kullanici SET ad=? WHERE kullanici_adi='gorunmez.deneme'", (eski,))
    db.commit()
    api.ziyaretciler.birak(z)
    assert y.post("/api/kullanicilar", json=hesap(ad=eski, aktif=False)).status_code == 200, "adına dokunulmadan kapatılır"
    assert y.post("/api/kullanicilar", json=hesap(ad="\u200b\u200b\u200b")).status_code == 400
    assert y.post("/api/kullanicilar", json=hesap(ad="Deneme Kişi")).status_code == 200


def test_kume_ve_metin():
    assert gorunen(None) == "" and gorunen(" a\u200bb ") == "ab" and gorunen("Şık İş 1") == "Şık İş 1"
