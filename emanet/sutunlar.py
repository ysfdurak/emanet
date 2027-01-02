"""Dışarıdan gelen CSV'lerin ortak okuma kuralları: sütun adları, tarih biçimleri, boş değer işaretleri.

İki okuyucu bu modülü kullanır: ice_aktar.py (rapor düzeyinde döküm: kim, hangi konu, ne zaman) ve yerel.py
(çağrı metniyle birlikte kurum verisi). Önceden ikisinin ayrı eşanlamlı listesi vardı; biri "category" ya da
"resolved_by" sütununu tanıyıp öbürü tanımıyordu. Kural tek yerde durursun diye bu dosyaya alındı.

Kaynak: Kasım 2026 kıyas çalışması (docs/KIYAS.md). Gerçek bir ServiceNow olay kaydı (UCI 498, 24.905 çözülmüş
olay) olduğu gibi içe aktarılmaya çalışıldı; tanınmayan İngilizce sütunlar, "29-02-2016 01:16" tarih biçimi,
"?" ile yazılmış boş değerler ve sıfır dakikalık çözümler bu dosyadaki kuralları doğurdu.

Kodlama, ayraç, CSV ayrıştırma, başlık anahtarı ve sayı okuma ortak paketten gelir (ice_aktarma.py, kaynak
ysfdurak.com/sablonlar/ice-aktarma; kopya elle değişmez). Burada yalnız Emanet'e özgü olan kalır: hangi başlık hangi
alana gider, tarih biçimleri, boş işaretleri ve satırın iş kuralı.
"""
from __future__ import annotations
from .dil import gorunen
from .i18n import __, etkin_dil

import math
import re
from datetime import datetime

from contextvars import ContextVar
from .ice_aktarma import IceAktarmaHatasi, baslik_anahtari, kod_metni, sutunu_coz, tablo_oku, uyari_metni

# Sıra önemlidir: aynı hedefe birden çok sütun uyuyorsa listede önce gelen alınır, ötekiler yok sayılır.
# Örnek: ServiceNow dökümünde hem "resolved_by" hem "assigned_to" vardır; çözen "resolved_by"dır.
ESANLAMLI: dict[str, list[str]] = {
    "metin": ["metin", "aciklama", "açıklama", "sorun", "problem", "baslik", "başlık", "ozet", "özet", "talep",
              "cagri_metni", "çağrı_metni", "konu_detayi", "detay", "short_description", "description", "summary"],
    "konu": ["konu", "kategori", "alt_kategori", "sorun_turu", "sorun_türü", "category", "subcategory",
             "component_s", "component", "issue_type"],
    "birim": ["birim", "grup", "ekip", "destek_grubu", "çözüm_grubu", "cozum_grubu", "assignment_group", "team",
              "group", "support_group", "department"],
    "cozen": ["cozen", "çözen", "cozen_kisi", "çözen_kişi", "kapatan", "cozumleyen", "çözümleyen", "resolved_by",
              "closed_by", "resolver"],
    "atanan": ["atanan", "ilk_atanan", "assigned_to", "assignee"],
    "tarih": ["tarih", "tarih_saat", "acilis", "açılış", "acilis_tarihi", "açılış_tarihi", "olusturma", "oluşturma",
              "opened_at", "opened", "sys_created_on", "created_at", "created"],
    "kapanis": ["kapanis", "kapanış", "kapanis_tarihi", "kapanış_tarihi", "cozum_tarihi", "çözüm_tarihi",
                "resolved_at", "resolved", "closed_at", "closed"],
    "sure_dk": ["sure_dk", "süre_dk", "sure", "süre", "cozum_suresi", "çözüm_süresi"],
    "cozum_notu": ["cozum_notu", "çözüm_notu", "cozum", "çözüm", "cozum_aciklamasi", "çözüm_açıklaması", "not",
                   "close_notes", "resolution"],
    "vardiya": ["vardiya"],
    "aciliyet": ["aciliyet", "öncelik", "oncelik", "priority"],
    "kritiklik": ["kritiklik"],
    "acan_birim": ["acan_birim", "açan_birim", "talep_eden_birim", "departman"],
    "ogrenme_saati": ["ogrenme_saati", "öğrenme_saati"],
    "talimat_var": ["talimat_var", "talimat"],
}

EN_BUYUK_DOKUM = 50 * 1024 * 1024

# Dışa aktarımlarda boş hücre yerine yazılan işaretler. Bunlar ad sayılmaz: "?" adlı bir kişi ya da konu oluşmaz.
BOS_DEGERLER = {"", "?", "-", "--", "n/a", "na", "null", "none", "nil", "(boş)", "(bos)", "(empty)", "#n/a", "tanımsız"}

TARIH_BICIMLERI = (
    "%Y-%m-%d %H:%M", "%Y-%m-%dT%H:%M", "%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d",
    "%d.%m.%Y %H:%M", "%d.%m.%Y %H:%M:%S", "%d.%m.%Y",
    "%d/%m/%Y %H:%M", "%d/%m/%Y %H:%M:%S", "%d/%m/%Y",
    "%d-%m-%Y %H:%M", "%d-%m-%Y %H:%M:%S", "%d-%m-%Y",          # ServiceNow (gün-ay-yıl tercihli kurulumlar)
    "%d/%b/%y %I:%M %p", "%d/%b/%Y %I:%M %p",                    # Jira: 02/Mar/16 4:15 PM
)


# İsteğin arayüz dili. Yazma isteği Türkçe çalışır (api.py) ama ortak paketin uyarısı saklanmaz, yalnız yanıtta görünür:
# cümlesi paketin kendi İngilizcesiyle gider, katalogda desenini tutmak gerekmez.
ISTEK_DILI: ContextVar[str | None] = ContextVar("emanet_istek_dili", default=None)


def uyari_dili() -> str:
    return ISTEK_DILI.get() or etkin_dil()


def okuma_uyarilari(t: dict, en_cok: int | None = None) -> list[str]:
    """tablo_oku'nun uyarıları, kullanıcının dilinde: okuyucunun gördüğü sorun hiçbir ekranda sessiz kalmaz (kural K4)."""
    return [uyari_metni(u, uyari_dili()) for u in t["uyarilar"]][:en_cok]


def sutun_adi(ad: str) -> str:
    """Başlığın karşılaştırma anahtarı: ortak paketin baslik_anahtari'dir ("Süre (dk)" → "sure_dk", "EMAIL" → "email").
    Önceden ogrenme.kucult kullanılıyordu (I → ı): "DESCRIPTION" "descrıptıon" oluyor, büyük harfli İngilizce başlıklar
    tanınmıyordu (22 Aralık 2026). Başlık katlama yalnız buradadır; metin normalleştirmesi (kucult) ayrı iştir."""
    return baslik_anahtari(ad)


def bulunan_ozeti(basliklar: list[str]) -> str:
    """Eksik sütun iletisindeki "Bulunan sütunlar": en çok 20 ad, her biri en çok 40 harf. CSV olmayan dosyada "sütun adı"
    yüzlerce bozuk harftir; kısaltılmazsa ileti ekranı taşırır (ek tur, 19 Aralık 2026)."""
    return ", ".join([a if len(a) <= 40 else a[:39] + "…" for a in basliklar[:20]] + (["…"] if len(basliklar) > 20 else []))


def hata_metni(e: IceAktarmaHatasi) -> str:
    """Paketin hata kodunu kullanıcı iletisine çevirir (paket metin üretmez; iletiler projenin i18n'indedir)."""
    a = e.ayrinti
    return {
        "bos": __('Döküm boş'),
        "xlsx": __('Bu bir Excel çalışma kitabı (.xlsx); Excel’de “Farklı kaydet → CSV” ile kaydedip yükleyin.'),
        "xls": __('Eski Excel (.xls) ya da parola korumalı dosya; Excel’de “Farklı kaydet → CSV” ile kaydedip yükleyin.'),
        "metin-degil": __('Dosya CSV metni değil (program, resim ya da bozuk dosya).'),
        "kodlama": __('Dosyanın karakter kodlaması bozuk.'),
        "bayt-siniri": __('Dosya çok büyük: en çok {0} MB.', [round(a.get("sinir", 0) / 1e6)]),
        "satir-siniri": __('Dökümde {0} satır var; en çok {1} satır alınır. Hiçbiri alınmadı, dökümü bölün.',
                           [a.get("bulunan"), a.get("sinir")]),
        "baslik-yok": __('Başlık satırı bulunamadı.'),
        "kapanmayan-tirnak": __('Satır {0}: açılan tırnak dosyanın sonuna kadar kapanmıyor; dosya okunmadı.', [a.get("dosyaSatiri") or a.get("satir")]),
    }.get(e.kod) or kod_metni(e.kod, uyari_dili())


def atlama_nedeni(neden: str) -> str:
    """tablo_oku'nun atladığı satırın nedeni, kullanıcı diliyle."""
    return {"bos-satir": __('boş satır'), "ornek": __('şablondaki örnek satır'),
            "uzun-hucre": __('hücre çok uzun'), "suren": __('arıza sürüyor')}.get(neden) or kod_metni(neden, uyari_dili())


def tablo(girdi: str | bytes, en_cok_satir: int, ornek_denetimi: bool = True) -> dict:
    """CSV'yi ortak paketle okur ve başlıkları ESANLAMLI'ya eşler: kodlama, ayraç (bütün tablodan bir kez), RFC 4180,
    başlık satırı, sınır. Satır sınırı aşılırsa kesip almaz, hata verir. Dönüş tablo_oku'nunki; her satırda "kayit"
    {iç ad: hücre}. Paketin hatası ValueError (kullanıcı iletisi) olur."""
    try:
        return tablo_oku(girdi, alanlar=ESANLAMLI, en_cok_satir=en_cok_satir, ornek_denetimi=ornek_denetimi)
    except IceAktarmaHatasi as e:
        raise ValueError(hata_metni(e)) from None


def sayilar(degerler: list[str | None]) -> list[dict]:
    """Bir sütunun sayıları (süre, öğrenme saati). Dökümün dili bilinmez (arayüz dili dosyanın dili değildir): tek okunuşlu
    yazım okunur ("1.500,25", "2,5"); "1.500" gibi iki türlü okunabilen hücre, aynı sütundaki öteki hücreler ayracın
    rolünü göstermiyorsa "belirsiz" kalır ve satır nedeniyle atlanır, tahmin edilmez. Boş işaretleri ("?", "-") boştur."""
    return sutunu_coz([None if bos_mu(v) else v for v in degerler], None)


def sayi_degeri(r: dict, ad: str, ham: str | None) -> float | None:
    """sayilar()'ın tek hücresi: sayı, boşsa None; okunamıyorsa satırın atlanma nedeniyle ValueError."""
    if r["durum"] == "sayi":
        return r["deger"]
    if r["durum"] == "bos":
        return None
    if r["durum"] == "belirsiz":
        a, b = r["adaylar"]
        raise ValueError(__('{0} belirsiz: \'{1}\' {2} mi {3} mü?', [ad, ham, _yaz(a), _yaz(b)]))
    raise ValueError(__('{0} sayı değil', [ad]))


def _yaz(x: float) -> str:
    return f"{x:g}" if etkin_dil() == "en" else f"{x:g}".replace(".", ",")


def sure_dk(sure: float | None, kapanis: str | None, tarih: datetime, sira: str = "gun") -> float | None:
    """Satırın süresi (dakika): süre hücresi, yoksa kapanış − açılış; ikisi de yoksa None. Hoyrat değer satır olarak
    atlanır (ValueError), bütün dökümü düşürmez: bir yıldan uzun, eksi ya da kapanışı açılıştan önce."""
    if sure is not None:
        dk = sure
    elif not bos_mu(kapanis):
        dk = (tarih_oku(kapanis, sira) - tarih).total_seconds() / 60
    else:
        return None
    if not math.isfinite(dk):
        raise ValueError(__('süre sayı değil'))
    if dk > 525_600:
        raise ValueError(__('süre bir yıldan uzun'))
    if dk < 0:
        raise ValueError(__('kapanış açılıştan önce') if sure is None else __('süre eksi'))
    return dk


def bos_mu(deger: str | None) -> bool:
    return gorunen(deger).lower() in BOS_DEGERLER


def deger(deger: str | None) -> str:
    """Hücre metni; boş işareti ise boş metin."""
    return "" if bos_mu(deger) else (deger or "").strip()


_GUN_AY = re.compile(r"^(\d{1,2})([./-])(\d{1,2})[./-]\d{2,4}(?:\s+(.*))?$")
AY_BASTA = tuple(f"%m/%d/{y}{s}" for y in ("%Y", "%y") for s in (" %I:%M %p", " %I:%M:%S %p", " %H:%M", " %H:%M:%S", ""))


def tarih_sirasi(*sutunlar: list[str | None]) -> str:
    """Dökümün gün-ay sırası: "gun" ya da "ay" (ABD: ServiceNow, Jira, Excel). Karar bütün döküm için bir kez verilir;
    değer değer okununca "1/25/2024" okunamıyor, "1/2/2024" 1 Şubat oluyordu (22 Aralık 2026). 12'den büyük parça gündür;
    yoksa AM/PM ABD yazımıdır; o da yoksa gün başta."""
    gun = ay = ampm = 0
    for v in (v for s in sutunlar for v in s):
        m = _GUN_AY.match((v or "").strip())
        if not m or m[2] != "/":
            continue
        a, b = int(m[1]), int(m[3])
        gun, ay = gun + (a > 12), ay + (b > 12)
        ampm += bool(m[4] and re.search(r"\b[ap]m\b", m[4], re.I))
    return "ay" if ay > gun or (ay == gun == 0 and ampm) else "gun"


def tarih_oku(s: str, sira: str = "gun") -> datetime:
    s = (s or "").strip()
    for bicim in (AY_BASTA + TARIH_BICIMLERI if sira == "ay" and "/" in s else TARIH_BICIMLERI):
        try:
            return datetime.strptime(s, bicim)
        except ValueError:
            pass
    raise ValueError(__('tarih okunamadı: \'{0}\'', [s]))
