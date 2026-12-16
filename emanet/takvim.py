"""Eğitim planını takvime çevirir.

Plan (risk.egitim_plani) "hangi adımlar" sorusunu cevaplar; takvim "ne zaman ve kimin saatinden"
sorusunu. Depoda personel iş varken uzun süre eğitime çekilemez, bu yüzden:
  - her adım kısa oturumlara bölünür (oturum_saat),
  - bir kişi haftada en fazla `haftalik_sinir` saat eğitimde olur (veren de alan da sayılır),
  - bir kişi günde en fazla `gunluk_oturum` oturuma girer,
  - oturumlar yalnız çalışma günlerine konur.

Yerleştirme açgözlüdür (greedy): adımlar plan sırasıyla (en riskli konu önce) ele alınır ve her
oturum, iki katılımcının da hem o hafta hem o gün yeri olan en erken güne konur. Bu en kısa
takvimi garanti etmez ama anlaşılır ve öngörülebilirdir: "önce en tehlikeli iş" kuralı korunur.
Saf işlevdir (veritabanına dokunmaz); test ve MCP aynı kodu kullanır.
"""
from __future__ import annotations
from .i18n import __

import math
from collections import defaultdict
from datetime import date, timedelta

GUN_ADLARI = ["Pazartesi", "Salı", "Çarşamba", "Perşembe", "Cuma", "Cumartesi", "Pazar"]
TUR_ADI = {"kart": "Çözümü yazar", "kart_taslak": "Kart taslağını yazar", "kart_duzelt": "Taslağı düzeltir", "egitim": "Öğretir", "tazeleme": "Tazeler", "gecis": "Yeni sisteme geçirir"}
EN_FAZLA_HAFTA = 104   # iki yıldan uzun takvim üretme; ayarlar imkânsızsa uyar

VARSAYILAN = dict(haftalik_sinir=2.0, oturum_saat=1.0, gunluk_oturum=1, calisma_gunu=5)


def sonraki_pazartesi(gun: date) -> date:
    return gun + timedelta(days=(7 - gun.weekday()) % 7 or 7)


def ayar_dogrula(haftalik_sinir: float, oturum_saat: float, gunluk_oturum: int, calisma_gunu: int) -> None:
    if not 0.5 <= haftalik_sinir <= 40:
        raise ValueError(__('Haftalık sınır 0,5 ile 40 saat arasında olmalı'))
    if oturum_saat not in (0.5, 1.0, 1.5, 2.0, 3.0, 4.0):
        raise ValueError(__('Oturum süresi 0,5, 1, 1,5, 2, 3 ya da 4 saat olmalı'))
    if oturum_saat > haftalik_sinir:
        raise ValueError(__('Oturum süresi haftalık sınırdan uzun olamaz'))
    if not 1 <= gunluk_oturum <= 4:
        raise ValueError(__('Günlük oturum sayısı 1 ile 4 arasında olmalı'))
    if calisma_gunu not in (5, 6):
        raise ValueError(__('Çalışma günü 5 (Pzt–Cum) ya da 6 (Pzt–Cmt) olmalı'))


def oturum_gundemi(gundem: list[str], parca: int, parca_sayisi: int) -> list[str]:
    """Adımın gündem maddelerini oturumlara sırayla dağıtır.

    Madde oturumdan fazlaysa eşit bölünür; azsa her oturuma bir madde düşer ve son madde (genelde
    "yanında öğrenme") kalan oturumlara yayılır: "Yanında öğrenme … (2/4)".
    """
    if not gundem:
        return []
    L, P, i = len(gundem), parca_sayisi, parca - 1
    if L >= P:
        return gundem[i * L // P:(i + 1) * L // P]
    if i < L - 1:
        return [gundem[i]]
    kalan = P - (L - 1)
    sira = i - (L - 1) + 1
    return [__('{0} ({1}/{2})', [gundem[-1], sira, kalan]) if kalan > 1 else gundem[-1]]


def takvim_olustur(satirlar: list[dict], baslangic: date, haftalik_sinir: float = 2.0,
                   oturum_saat: float = 1.0, gunluk_oturum: int = 1, calisma_gunu: int = 5,
                   hafta_sinir: dict[int, float] | None = None,
                   kisi_yok: set[tuple[int, int]] | None = None, ilk_gun: date | None = None,
                   kisi_sinir: dict[int, float] | None = None,
                   izin_gunleri: dict[int, set[date]] | None = None) -> dict:
    """Plan satırlarını haftalara ve günlere yerleştirir.

    satirlar: risk.egitim_plani()["satirlar"] (sırası korunur: en riskli konu önce).
    baslangic: takvimin ilk haftasının pazartesisi (başka bir gün verilirse o haftanın pazartesisine çekilir).
    Elle değişiklikler (hafta numaraları 1'den başlar, başlangıca göre sabittir):
      hafta_sinir: {hafta: saat} o hafta için kişi başı sınır; 0 = o hafta eğitim yok (ötelendi).
      kisi_yok: {(kişi, hafta)} o kişi o hafta eğitime giremez (izin, yoğunluk).
      kisi_sinir: {kişi: saat} bu kişinin haftalık sınırı genel sınırdan farklıysa (devirde devralanlar).
      izin_gunleri: {kişi: günler} kayıtlı izin ve raporlar (olcum.izin_gunleri); o güne oturum konmaz.
    Hafta numarası takvim kayınca değişmez: "3. hafta" hep başlangıçtan sonraki üçüncü haftadır.
    """
    ayar_dogrula(haftalik_sinir, oturum_saat, gunluk_oturum, calisma_gunu)
    hafta_sinir = {int(h): float(v) for h, v in (hafta_sinir or {}).items()}
    for h, v in hafta_sinir.items():
        if not 1 <= h <= EN_FAZLA_HAFTA or not 0 <= v <= 40:
            raise ValueError(__('Haftaya özel sınır: hafta 1-104, saat 0-40 olmalı'))
    kisi_yok = {(int(k), int(h)) for k, h in (kisi_yok or set())}
    # ilk_gun verilirse (devir: bugün) oturumlar o günden önceye konmaz; hafta sayımı yine pazartesiden
    ilk = ilk_gun or baslangic
    baslangic = baslangic - timedelta(days=baslangic.weekday())
    bas_sira = ((ilk - baslangic).days // 7) * calisma_gunu + min(ilk.weekday(), calisma_gunu) if ilk >= baslangic else 0

    kisi_sinir = kisi_sinir or {}
    izin_gunleri = izin_gunleri or {}

    def sinir(hafta0: int, kisi: int | None = None) -> float:
        h = hafta_sinir.get(hafta0 + 1)
        if h is not None:          # ötelenen ya da elle değiştirilen hafta herkes için geçerli
            return h
        return kisi_sinir.get(kisi, haftalik_sinir)

    haftalik: dict[tuple[int, int], float] = defaultdict(float)   # (kişi, hafta) → saat
    gunluk: dict[tuple[int, int], int] = defaultdict(int)          # (kişi, gün sırası) → oturum
    oturumlar: list[dict] = []
    konu_bitis: dict[int, int] = {}
    adim_son: dict[int, int] = {}   # adım no → son oturumunun gün sırası ("onceki": o adım bitmeden başlanmaz)

    for adim_no, s in enumerate(satirlar, 1):
        kisiler = [k for k in (s.get("ogreten_id"), s.get("ogrenen_id")) if k is not None]
        parca_sayisi = max(1, math.ceil(s["saat"] / oturum_saat - 1e-9))
        kalan = float(s["saat"])
        gun_sira = bas_sira   # adımın oturumları sırayla ilerler: bir sonraki oturum öncekinden önce olamaz
        if s.get("onceki") in adim_son:   # ör. taslak bitmeden düzeltme olmaz
            gun_sira = max(gun_sira, adim_son[s["onceki"]] + 1)
        for parca in range(1, parca_sayisi + 1):
            sure = min(oturum_saat, kalan)
            kalan = round(kalan - sure, 2)
            while True:
                hafta, gun_ici = divmod(gun_sira, calisma_gunu)
                if hafta >= EN_FAZLA_HAFTA:
                    raise ValueError(__('Bu ayarlarla takvim iki yıldan uzun sürüyor; haftalık sınırı artırın'))
                gun = baslangic + timedelta(weeks=hafta, days=gun_ici)
                if all(gun not in izin_gunleri.get(k, ()) and haftalik[(k, hafta)] + sure <= sinir(hafta, k) + 1e-9 and gunluk[(k, gun_sira)] < gunluk_oturum
                       and (k, hafta + 1) not in kisi_yok for k in kisiler):
                    break
                gun_sira += 1
            for k in kisiler:
                haftalik[(k, hafta)] += sure
                gunluk[(k, gun_sira)] += 1
            tarih = baslangic + timedelta(weeks=hafta, days=gun_ici)
            gundem = oturum_gundemi(s.get("gundem") or [], parca, parca_sayisi)
            oturumlar.append(dict(gundem=gundem,
                hafta=hafta + 1, tarih=tarih.isoformat(), gun=GUN_ADLARI[tarih.weekday()],
                adim=adim_no, parca=parca, parca_sayisi=parca_sayisi, saat=sure,
                kategori_id=s["kategori_id"], kategori=s["kategori"], tur=s["tur"], tur_adi=TUR_ADI.get(s["tur"], s["tur"]),
                ogreten_id=s.get("ogreten_id"), ogreten=s.get("ogreten"),
                ogrenen_id=s.get("ogrenen_id"), ogrenen=s.get("ogrenen")))
            konu_bitis[s["kategori_id"]] = max(konu_bitis.get(s["kategori_id"], 0), hafta + 1)
            adim_son[adim_no] = gun_sira
            if parca < parca_sayisi:
                gun_sira += 1   # aynı adımın sonraki parçası en erken ertesi gün

    oturumlar.sort(key=lambda o: (o["tarih"], o["adim"], o["parca"]))

    kisi: dict[int, dict] = {}
    for o in oturumlar:
        for rol, kid, ad in (("verdigi", o["ogreten_id"], o["ogreten"]), ("aldigi", o["ogrenen_id"], o["ogrenen"])):
            if kid is None:
                continue
            r = kisi.setdefault(kid, dict(kisi_id=kid, ad=ad, verdigi=0.0, aldigi=0.0, oturum=0, haftalar=set()))
            r[rol] += o["saat"]
            r["oturum"] += 1
            r["haftalar"].add(o["hafta"])
    kisi_ozet = sorted(
        (dict(r, toplam=r["verdigi"] + r["aldigi"], hafta_sayisi=len(r["haftalar"]), haftalar=None) for r in kisi.values()),
        key=lambda r: (-r["toplam"], r["ad"]))
    for r in kisi_ozet:
        r.pop("haftalar")

    hafta_sayisi = max((o["hafta"] for o in oturumlar), default=0)
    bitis = max((o["tarih"] for o in oturumlar), default=None)
    konular = []
    for s in satirlar:
        if s["kategori_id"] in konu_bitis and all(k["kategori_id"] != s["kategori_id"] for k in konular):
            konular.append(dict(kategori_id=s["kategori_id"], kategori=s["kategori"],
                                puan_once=s["puan_once"], puan_sonra=s["puan_sonra"], bitis_haftasi=konu_bitis[s["kategori_id"]]))
    return dict(
        ayarlar=dict(baslangic=baslangic.isoformat(), haftalik_sinir=haftalik_sinir, oturum_saat=oturum_saat,
                     gunluk_oturum=gunluk_oturum, calisma_gunu=calisma_gunu),
        degisiklikler=dict(hafta_sinir={str(h): v for h, v in sorted(hafta_sinir.items())},
                           kisi_yok=sorted([k, h] for k, h in kisi_yok)),
        oturumlar=oturumlar, kisiler=kisi_ozet, konular=konular,
        hafta_sayisi=hafta_sayisi, bitis=bitis, toplam_saat=round(sum(s["saat"] for s in satirlar), 1),
        darbogaz=kisi_ozet[0] if kisi_ozet else None)
