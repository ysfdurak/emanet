"""Dışarıdan gelen CSV'lerin ortak okuma kuralları: sütun adları, tarih biçimleri, boş değer işaretleri.

İki okuyucu bu modülü kullanır: ice_aktar.py (rapor düzeyinde döküm: kim, hangi konu, ne zaman) ve yerel.py
(çağrı metniyle birlikte kurum verisi). Önceden ikisinin ayrı eşanlamlı listesi vardı; biri "category" ya da
"resolved_by" sütununu tanıyıp öbürü tanımıyordu. Kural tek yerde durursun diye bu dosyaya alındı.

Kaynak: Kasım 2026 kıyas çalışması (docs/KIYAS.md). Gerçek bir ServiceNow olay kaydı (UCI 498, 24.905 çözülmüş
olay) olduğu gibi içe aktarılmaya çalışıldı; tanınmayan İngilizce sütunlar, "29-02-2016 01:16" tarih biçimi,
"?" ile yazılmış boş değerler ve sıfır dakikalık çözümler bu dosyadaki kuralları doğurdu.
"""
from __future__ import annotations
from .i18n import __

import re
from datetime import datetime

from .ogrenme import kucult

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

# Dışa aktarımlarda boş hücre yerine yazılan işaretler. Bunlar ad sayılmaz: "?" adlı bir kişi ya da konu oluşmaz.
BOS_DEGERLER = {"", "?", "-", "--", "n/a", "na", "null", "none", "nil", "(boş)", "(bos)", "(empty)", "#n/a", "tanımsız"}

TARIH_BICIMLERI = (
    "%Y-%m-%d %H:%M", "%Y-%m-%dT%H:%M", "%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d",
    "%d.%m.%Y %H:%M", "%d.%m.%Y %H:%M:%S", "%d.%m.%Y",
    "%d/%m/%Y %H:%M", "%d/%m/%Y %H:%M:%S", "%d/%m/%Y",
    "%d-%m-%Y %H:%M", "%d-%m-%Y %H:%M:%S", "%d-%m-%Y",          # ServiceNow (gün-ay-yıl tercihli kurulumlar)
    "%d/%b/%y %I:%M %p", "%d/%b/%Y %I:%M %p",                    # Jira: 02/Mar/16 4:15 PM
)


def sutun_adi(ad: str) -> str:
    """'Süre (dk)' → 'süre_dk', 'Assignment group' → 'assignment_group', 'Component/s' → 'component_s'."""
    return re.sub(r"[^\w]+", "_", kucult(ad.strip())).strip("_")


def eslestir(basliklar: list[str]) -> tuple[list[str], dict[str, str]]:
    """Başlıkları iç adlara çevirir. Aynı iç ada birden çok sütun uyarsa ESANLAMLI'daki sıra kazanır; kaybeden sütun
    kendi adıyla kalır (okunmaz). Dönüş: (yeni başlıklar, {iç ad: dosyadaki başlık})."""
    normal = [sutun_adi(b) for b in basliklar]
    hedef_of: dict[int, str] = {}
    for hedef, adlar in ESANLAMLI.items():
        for ad in adlar:
            ad = sutun_adi(ad)
            i = next((j for j, n in enumerate(normal) if n == ad and j not in hedef_of), None)
            if i is not None:
                hedef_of[i] = hedef
                break
    yeni = [hedef_of.get(i, n) for i, n in enumerate(normal)]
    return yeni, {hedef_of[i]: basliklar[i] for i in hedef_of}


def bos_mu(deger: str | None) -> bool:
    return (deger or "").strip().lower() in BOS_DEGERLER


def deger(deger: str | None) -> str:
    """Hücre metni; boş işareti ise boş metin."""
    return "" if bos_mu(deger) else (deger or "").strip()


def tarih_oku(s: str) -> datetime:
    s = (s or "").strip()
    for bicim in TARIH_BICIMLERI:
        try:
            return datetime.strptime(s, bicim)
        except ValueError:
            pass
    raise ValueError(__('tarih okunamadı: \'{0}\'', [s]))
