"""Usta: sistemsel çağrıları (BT Destek, Depo Sistemleri) öğrenerek yönlendirir ve yol gösterir.

Kararlar ogrenme.py'deki modellerden gelir; burası onları iş kurallarıyla birleştirir:
  - Teknik bir arıza yazılmışsa (sorter, forklift...) Usta bunu kendi konusu saymaz, bakım sistemine yönlendirir.
  - Kişi seçiminde izindekiler ve vardiyada olmayanlar elenir.
  - Her önerinin yanında nedeni döner.
"""
from __future__ import annotations
from .i18n import __, veri

import json
import sqlite3
from collections import Counter
from datetime import datetime, timedelta

from . import katalog as K
from . import ogrenme as O
from . import otomasyon
from .dil import gorunen, kisalt, tam, yuvarla, yuzde
from .ogrenme import kucult, vardiya_bul

TEKNIK_ESIK = 0.60      # konu olasılığı bunun altındaysa ve metinde teknik bir anahtar kelime geçiyorsa kapsam dışı
CIRAK_GUN = 90          # işe girişinden bu kadar gün geçmemiş kişi "yeni personel" sayılır
CIRAK_ACIK_SINIR = 2    # çırağın üzerinde bundan az açık çağrı varsa ona yeni çağrı verilir


VARDIYA_AD = {"gunduz": "gündüz", "aksam": "akşam", "gece": "gece"}


def _usta_kategorileri(con, yalniz_gecerli: bool = False):
    """Usta'nın konuları. yalniz_gecerli: bugün açık olanlar (geçişle kapananlar ve henüz başlamayanlar hariç)."""
    bugun = datetime.now().date().isoformat()
    sart = " AND (k.emeklilik IS NULL OR k.emeklilik>?) AND (k.acilis IS NULL OR k.acilis<=?)" if yalniz_gecerli else ""
    return {r["id"]: dict(r) for r in con.execute(
        "SELECT k.*, b.ad AS birim FROM kategori k JOIN birim b ON b.id=k.birim_id WHERE k.kaynak='usta'" + sart
        + " ORDER BY k.id", (bugun, bugun) if yalniz_gecerli else ())}


def _teknik_konu(metin: str) -> dict | None:
    k = kucult(metin)
    for kat in K.TEKNIK_KATEGORILER:
        if any(a.strip() and kucult(a.strip()) in k for a in kat["anahtar"].split(",")):
            return dict(ad=kat["ad"], birim=kat["birim"])
    return None


# ---------------------------------------------------------------- konu

def alan_konulari(con: sqlite3.Connection, alan: str) -> set[int]:
    """Bu alana düşebilecek konular: varsayılan alanı bu olanlar ve bir belirtisi bu alana gidenler
    (ör. WMS: dalga, adres, stok + terminal donması)."""
    kodlar = {k for k, a in K.KONU_ALANI.items() if a == alan} | {
        k for k, sorular in K.BELIRTI_ALANI.items() for harita in sorular.values() if alan in harita.values()}
    out = {r["id"] for r in con.execute("SELECT id, kod FROM kategori WHERE kaynak='usta' AND alan=?", (alan,))}
    return out | {r["id"] for r in con.execute("SELECT id, kod FROM kategori WHERE kaynak='usta'") if r["kod"] in kodlar}


def kategori_oner(con: sqlite3.Connection, metin: str, n: int = 3, alan: str | None = None) -> dict:
    """Metnin konusunu model olasılıklarıyla tahmin eder; emin değilse soru sorulmasını ister.
    alan verilirse (kişi "WMS", "Donanım"… seçtiyse) yalnız o alana düşebilecek konular arasında tahmin edilir."""
    m = O.model(con)
    kat = _usta_kategorileri(con, yalniz_gecerli=True)
    # Geçişle kapanan konular önerilmez; olasılıklar kalanlar arasında yeniden ölçeklenir.
    olas = [(k, p) for k, p in m.konu_olasiliklari(metin) if k in kat]
    toplam = sum(p for _, p in olas) or 1.0
    olas = [(k, p / toplam) for k, p in olas]
    # Alan seçildiyse yalnız o alana düşebilecek konular kalır ama olasılıklar YENİDEN ölçeklenmez:
    # "Sistem hata veriyor" + "Donanım" hâlâ belirsizdir; alanın içinde %77'ye şişirilirse model sahte emin görünür.
    alan_kat = alan_konulari(con, alan) if alan else set()
    if alan_kat & set(kat):
        kat = {k: d for k, d in kat.items() if k in alan_kat}
        olas = [(k, p) for k, p in olas if k in kat]
    # Modelin henüz hiç örnek görmediği yeni konu (öncülsüz yeni sistem): anahtar kelime tutarsa öne alınır
    # ve kullanıcıya sorulur.
    bilinen = {k for k, _ in olas}
    kk = kucult(metin)
    yeni = [k for k, d in kat.items() if k not in bilinen
            and any(a.strip() and kucult(a.strip()) in kk for a in d["anahtar_kelimeler"].split(","))]
    olas = [(k, 0.5) for k in yeni] + olas + [(k, 0.0) for k in kat if k not in bilinen and k not in yeni]
    ilk, ikinci = olas[0], (olas[1] if len(olas) > 1 else (None, 0.0))   # tek konulu grup (ör. ağ)
    soru = ilk[1] < O.SORU_ESIGI or ilk[1] - ikinci[1] < O.FARK_ESIGI or bool(yeni)
    if alan and len(kat) == 1 and not yeni:   # kişi "Ağ" dedi ve alanda tek konu var: sorulacak seçenek yok
        soru = False
    # Teknik arıza ayrımı demo şirketin bakım konularına göredir; kendi verinle kurulumda konular senindir.
    yerel = con.execute("SELECT deger FROM meta WHERE anahtar='mod'").fetchone()
    teknik = _teknik_konu(metin) if ilk[1] < TEKNIK_ESIK and not (yerel and yerel[0] == "yerel") else None
    oneriler = [dict(kategori_id=k, kod=kat[k]["kod"], ad=kat[k]["ad"], birim=kat[k]["birim"],
                     aciklama=kat[k]["aciklama"], puan=yuvarla(p, 3)) for k, p in olas[:n]]
    sozcukler = m.belirleyici_sozcukler(metin, ilk[0]) if not soru and ilk[0] in m.konu.classes_ else []
    neden = (__('\'{0}\' yeni bir konu; model henüz örnek görmedi, anahtar kelime tuttu. Doğru mu?', [kat[ilk[0]]['ad']])
             if yeni else
             __('Model bu metni %{0} olasılıkla \'{1}\' konusuna koydu{2}', [min(int(round(ilk[1], 3) * 100 + 0.5), 99 if tam(ilk[1]) < 100 else 100), kat[ilk[0]]['ad'], (__('; belirleyici sözcükler: {0}.', [', '.join(sozcukler)]) if sozcukler else ".")]))
    if alan and len(kat) == 1 and not yeni:
        neden = __('Seçtiğin “{0}” alanında tek konu var: {1}.', [K.ALANLAR.get(alan, (alan,))[0], kat[ilk[0]]['ad']])
    return dict(oneriler=oneriler, guven=yuvarla(ilk[1], 3), soru_gerekli=soru or bool(teknik),
                soru=(__('Sorun aşağıdakilerden hangisine daha yakın?') if soru else None),
                neden=neden, belirleyici=sozcukler, kapsam_disi=teknik,
                isabet=konu_isabet_egilimi(con, ilk[0]) if not yeni else None)


# ---------------------------------------------------------------- güven ayarı (Ö-025)
ISABET_PENCERE = 30          # son kaç öneriye bakılır
ISABET_EN_AZ = 10            # bundan az öneride oran gösterilmez (iki doğru bir yanlışla %67 yanıltır)
ISABET_DEGISIM = 0.10        # iki pencere arasında bu kadar fark "değişti" sayılır


def _anlamli(a: dict, b: dict) -> bool:
    """İki oran farkı rastlantıdan büyük mü (iki oran z testi, %95). 30 öneride 3-4 puanlık oynama olağandır;
    her oynamaya "düştü" demek kullanıcıyı gereksiz kuşkuya, her düzelmeye "düzeldi" demek gereksiz güvene iter."""
    p = (a["dogru"] + b["dogru"]) / (a["n"] + b["n"])
    se = (p * (1 - p) * (1 / a["n"] + 1 / b["n"])) ** 0.5
    return se > 0 and abs(a["dogru"] / a["n"] - b["dogru"] / b["n"]) / se >= 1.96


def konu_isabet_egilimi(con: sqlite3.Connection, kategori_id: int, n: int = ISABET_PENCERE) -> dict:
    """Usta bu konuyu önerdiğinde ne sıklıkla doğru çıktı: son n kapanmış öneri ve ondan önceki n.

    Ku ve ark. 2026 (bilişsel yetenek ve güven ayarı): kullanıcı modelin genel başarısını değil, şu an önüne
    gelen öneri türündeki geçmişini görünce ne zaman güvenip ne zaman kontrol edeceğini daha iyi ayarlıyor.
    Ölçü kesinliktir (öneri doğru muydu); konu çağrı kapanınca kesinleştiği için yalnız kapalı çağrılar sayılır.
    İsabet belirgin değiştiyse veriden çıkan tek satırlık neden yazılır (geçiş, yeni konu ya da en çok karışan konu)."""
    satir = [dict(r) for r in con.execute(
        "SELECT c.kategori_id, c.acilis, k.ad FROM cagri c JOIN kategori k ON k.id=c.kategori_id "
        "WHERE c.onerilen_kategori_id=? AND c.kaynak='usta' AND c.durum='kapali' "
        "ORDER BY c.acilis DESC, c.id DESC LIMIT ?", (kategori_id, 2 * n))]
    son, onceki = satir[:n], satir[n:]

    def olc(liste):
        dogru = sum(1 for r in liste if r["kategori_id"] == kategori_id)
        return dict(n=len(liste), dogru=dogru, oran=yuvarla(dogru / len(liste), 3) if len(liste) >= ISABET_EN_AZ else None)

    def karisan(liste):
        c = Counter(r["ad"] for r in liste if r["kategori_id"] != kategori_id)
        return c.most_common(1)[0] if c else (None, 0)

    a, b = olc(son), olc(onceki)
    yon, neden = None, None
    if a["oran"] is not None and b["oran"] is not None and abs(a["oran"] - b["oran"]) >= ISABET_DEGISIM \
            and _anlamli(a, b):
        yon = "dustu" if a["oran"] < b["oran"] else "duzeldi"
        bas, bit = son[-1]["acilis"][:10], son[0]["acilis"][:10]
        gecis = con.execute(
            "SELECT g.tarih, y.ad FROM gecis g JOIN kategori y ON y.id=g.yeni_kategori_id "
            "WHERE (g.eski_kategori_id=? OR g.yeni_kategori_id=?) AND g.tarih BETWEEN ? AND ? ORDER BY g.tarih DESC LIMIT 1",
            (kategori_id, kategori_id, bas, bit)).fetchone()
        yeni_konu = con.execute(
            "SELECT ad, substr(acilis,1,10) FROM kategori WHERE id!=? AND acilis IS NOT NULL AND substr(acilis,1,10) BETWEEN ? AND ? "
            "AND birim_id=(SELECT birim_id FROM kategori WHERE id=?) ORDER BY acilis DESC LIMIT 1",
            (kategori_id, bas, bit, kategori_id)).fetchone()
        if yon == "dustu":
            ad, adet = karisan(son)
            if gecis:
                neden = __('{0} tarihindeki {1} geçişinden sonra çağrıların dili değişti; model yeni çağrılarla öğreniyor.', [gecis[0], veri(gecis[1])])
            elif yeni_konu:
                neden = __('{0} konusu {1} tarihinde açıldı; ikisine benzeyen çağrılar karışıyor.', [veri(yeni_konu[0]), yeni_konu[1]])
            elif ad:
                neden = __('Son yanlış önerilerin {0} tanesi aslında {1} konusuydu.', [adet, veri(ad)])
        else:
            ad, adet = karisan(onceki)
            if ad:
                neden = __('Önceki dönemde {0} çağrı {1} ile karışmıştı; düzeltilen konular eğitime girdi, son dönemde {2}.',
                           [adet, veri(ad), sum(1 for r in son if r["ad"] == ad)])
    return dict(son=a, onceki=b, yon=yon, neden=neden, pencere=n)


# ---------------------------------------------------------------- yönlendirme

def izinliler(con: sqlite3.Connection, gun: str) -> dict[int, str]:
    return {r["kisi_id"]: r["tur"] for r in con.execute(
        "SELECT kisi_id, tur FROM musaitlik WHERE baslangic<=? AND bitis>=?", (gun, gun))}


def cirak_modu_acik(con: sqlite3.Connection) -> bool:
    r = con.execute("SELECT deger FROM meta WHERE anahtar='cirak_modu'").fetchone()
    return not r or r[0] != "0"


def paylastirma_acik(con: sqlite3.Connection) -> bool:
    r = con.execute("SELECT deger FROM meta WHERE anahtar='paylastirma'").fetchone()
    return not r or r[0] != "0"


def _cirak_sec(con, kat: dict, adaylar: list[dict], olas: dict, aciliyet: int, simdi: datetime) -> dict | None:
    """Çırak modu: model geçmişe bakarak hep aynı uzmanı seçer; yeni personel ve eğitim planındaki
    öğrenen hiç çağrı almaz, pratik kazanamaz. Bu kısır döngüyü kırmak için kritik ve acil olmayan
    çağrılar, aynı vardiyada konuyu bilen bir usta varken öğrenene verilir. Usta takılırsa destek olur."""
    from .risk import yetkin_esigi
    from .devir import devralanlar
    if not cirak_modu_acik(con) or aciliyet >= 3:
        return None
    devralan = devralanlar(con, kat["id"])
    # Kritik konuda yanında öğrenme yalnız devir sürerken: usta ayrılıyorsa devralanın pratiğe başka yolu yok
    if kat["kritiklik"] >= 3 and not devralan:
        return None
    bas = (simdi - timedelta(days=90)).isoformat(timespec="minutes")
    say = {r[0]: r[1] for r in con.execute(
        "SELECT cozen_kisi_id, COUNT(*) FROM cagri WHERE kategori_id=? AND durum='kapali' AND bagli=0 AND kapanis>=? "
        "AND cozen_kisi_id IS NOT NULL GROUP BY 1", (kat["id"], bas))}
    esik = yetkin_esigi(sum(say.values()))
    ustalar = [u for u in adaylar if say.get(u["id"], 0) >= esik]
    if not ustalar:
        return None     # yanında bilen yoksa çırağa verilmez
    planli = {r[0] for r in con.execute(
        "SELECT ogrenen_id FROM egitim_plani WHERE kategori_id=? AND durum='planlandi' AND ogrenen_id IS NOT NULL",
        (kat["id"],))}
    yeni_sinir = (simdi.date() - timedelta(days=CIRAK_GUN)).isoformat()
    acik = {r[0]: r[1] for r in con.execute(
        "SELECT atanan_kisi_id, COUNT(*) FROM cagri WHERE durum='acik' AND atanan_kisi_id IS NOT NULL GROUP BY 1")}
    ciraklar = [u for u in adaylar if say.get(u["id"], 0) < esik
                and (u["id"] in planli or u["id"] in devralan or (u.get("ise_giris") or "") >= yeni_sinir)
                and (kat["kritiklik"] < 3 or u["id"] in devralan)
                and acik.get(u["id"], 0) < CIRAK_ACIK_SINIR]
    if not ciraklar:
        return None
    c = min(ciraklar, key=lambda u: (say.get(u["id"], 0), u["id"]))
    usta = max(ustalar, key=lambda u: olas.get(u["id"], 0.0))
    return dict(kisi=c, usta=usta, cozum=say.get(c["id"], 0), kalan=esik - say.get(c["id"], 0),
                neden=(__('devir sürecinde bu konuyu devralıyor') if c["id"] in devralan
                       else __('eğitim planında bu konuyu öğreniyor') if c["id"] in planli else "yeni personel"))


def yonlendir(con: sqlite3.Connection, kategori_id: int, simdi: datetime | None = None, vardiya: str | None = None,
              metin: str = "", acan_birim: str = "", aciliyet: int = 2, lokasyon_id: int | None = None,
              alan: str | None = None, haric: set[int] | None = None) -> dict:
    """Kişi modelinin olasılıklarına göre atar. haric: aday olmayacak kişiler (ör. çağrıyı aktaran).

    1. Konunun birimindeki kişiler alınır, izindekiler elenir.
    2. O vardiyada çalışan varsa yalnızca onlar kalır.
    3. Kalanlar arasından modelin en yüksek olasılık verdiği kişi seçilir.
    4. Çırak modu: çağrı kritik ve acil değilse, vardiyada bir usta varken öğrenen kişiye verilir.
    0. Alan verilirse (donanım, WMS…) adaylar o alanın ekibidir; verilmezse konunun birimi.
    5. Tesis: cihaz ve ağ işleri yerinde bakılır; tesiste vardiyada konuyu bilen biri varsa ona gider. Yoksa
       uzaktan en uygun kişiye gider ve "yerinde kimse yok" notu düşülür (uzaktan yönlendirir ya da sahaya haber verir).
    Model "bu tür çağrıyı en iyi X çözer" diyor ama X müsait değilse bu not olarak döner.
    """
    simdi = simdi or datetime.now()
    vardiya = vardiya or vardiya_bul(simdi)
    kat = _usta_kategorileri(con).get(kategori_id)
    if not kat:
        raise ValueError(__('Bu konu Usta\'nın kapsamında değil'))
    if kat.get("emeklilik") and kat["emeklilik"] <= simdi.date().isoformat():
        yeni = con.execute("SELECT k.ad FROM gecis g JOIN kategori k ON k.id=g.yeni_kategori_id "
                           "WHERE g.eski_kategori_id=?", (kategori_id,)).fetchone()
        raise ValueError(__('\'{0}\' konusu {1} tarihinde sistem geçişiyle kapandı{2}', [kat['ad'], kat['emeklilik'], (__('; yerine \'{0}\' konusunu seçin.', [yeni[0]]) if yeni else ".")]))
    m = O.model(con)
    olas = m.kisi_olasiliklari(metin or kat["ad"], kategori_id, vardiya, acan_birim)
    izinli = izinliler(con, simdi.date().isoformat())
    ekip = [dict(r) for r in con.execute("SELECT p.* FROM kisi p JOIN kisi_alan a ON a.kisi_id=p.id "
                                         "WHERE a.alan=? AND p.aktif=1", (alan,))] if alan else []
    uyeler = ekip or [dict(r) for r in con.execute("SELECT * FROM kisi WHERE birim_id=? AND aktif=1", (kat["birim_id"],))]
    # BT müdürüne çağrı atanmaz (yalnız aktarımlarda karar verir); aktaran kişi yeniden aday olmaz
    uyeler = [u for u in uyeler if not u.get("koordinator") and u["id"] not in (haric or set())]
    yerinde_alan = alan or kat.get("alan")
    birim_ad = __('{0} ekibi', [K.ALANLAR[alan][0]]) if ekip else kat["birim"]
    for u in uyeler:
        u["p"] = olas.get(u["id"], 0.0)
        u["durum"] = {"izin": "izinde", "rapor": "raporlu"}.get(izinli[u["id"]], izinli[u["id"]]) if u["id"] in izinli else (
            "vardiyada" if u["vardiya"] == vardiya else __('vardiyada değil'))
    uyeler.sort(key=lambda u: -u["p"])
    musait = [u for u in uyeler if u["id"] not in izinli]
    adaylar = [u for u in musait if u["vardiya"] == vardiya] or musait
    yerinde_notu = None
    if lokasyon_id and yerinde_alan in K.YERINDE_ALANLAR:
        lok_ad = (con.execute("SELECT ad FROM lokasyon WHERE id=?", (lokasyon_id,)).fetchone() or [None])[0]
        tesiste = [u for u in adaylar if u.get("lokasyon_id") == lokasyon_id and u["p"] > 0.01]
        if tesiste:
            adaylar = tesiste
        else:
            baska = [u for u in musait if u.get("lokasyon_id") == lokasyon_id]
            burada = [u["ad"] for u in baska if u["vardiya"] == vardiya]
            yerinde_notu = __('{0} tesisinde vardiyada {1} var ama bu konuda çözdüğü çağrı yok; konuyu bilen kişiye uzaktan yönlendirildi.', [lok_ad, ", ".join(burada)]) if burada else (__('{0} tesisinde şu an yerinde bakabilecek kimse yok{1}; uzaktan yönlendirildi. Cihaz başında biri gerekirse tesis sorumlusuna haber verin.', [lok_ad, (' ' + __('({0} vardiyasında)', [', '.join(u['ad'] + ' ' + VARDIYA_AD.get(u['vardiya'], u['vardiya']) for u in baska)])
                               if baska else "")]))
    if not adaylar:
        return dict(kisi_id=None, ad=None, birim=birim_ad, vardiya=vardiya, olasilik=0,
                    neden=__('Birimde atanabilecek kimse yok.'), uzman_notu=None, siralama=[])
    secilen = adaylar[0]
    toplam = sum(u["p"] for u in adaylar) or 1.0
    cirak = _cirak_sec(con, kat, adaylar, olas, aciliyet, simdi)
    if cirak:
        c, u = cirak["kisi"], cirak["usta"]
        return dict(kisi_id=c["id"], ad=c["ad"], birim=birim_ad, vardiya=vardiya, kisi_vardiya=c["vardiya"], olasilik=None,
                    neden=(__('Yanında öğrenme: {0} {1}; bilen sayılmasına {2} çözüm kaldı. Takılırsa {3} destek verecek. Benzer çözümler aşağıda.', [c['ad'], cirak['neden'], cirak['kalan'], u['ad']])),
                    uzman_notu=None, uzman=None,
                    cirak=dict(usta_id=u["id"], usta=u["ad"], cozum=cirak["cozum"], kalan=cirak["kalan"]),
                    siralama=[dict(kisi_id=x["id"], ad=x["ad"], olasilik=yuvarla(x["p"], 3), durum=x["durum"])
                              for x in uyeler[:5]])

    # Paylaştırma: model yetkinliği söyler, kime verileceğine iş yükü ve bilginin dağılması da karar verir
    pay_karar = None
    if paylastirma_acik(con):
        from .risk import yetkin_esigi
        bas = (simdi - timedelta(days=90)).isoformat(timespec="minutes")
        say = {r[0]: r[1] for r in con.execute(
            "SELECT cozen_kisi_id, COUNT(*) FROM cagri WHERE kategori_id=? AND durum='kapali' AND bagli=0 AND kapanis>=? "
            "AND cozen_kisi_id IS NOT NULL GROUP BY 1", (kategori_id, bas))}
        acik = {r[0]: r[1] for r in con.execute(
            "SELECT atanan_kisi_id, COUNT(*) FROM cagri WHERE durum='acik' AND atanan_kisi_id IS NOT NULL GROUP BY 1")}
        k = O.paylastirma_secimi([(u["id"], u["p"]) for u in adaylar], say, yetkin_esigi(sum(say.values())),
                                 acil_kritik=(kat["kritiklik"] == 3 and aciliyet == 3), acik=acik)
        if k["tur"]:
            ad = {u["id"]: u for u in adaylar}
            secilen = ad[k["kisi_id"]]
            ilk = ad[k["model_ilk"]]
            if k["tur"] == "paylastirma":
                b = ad[k["baskin"]]
                pay_karar = dict(tur="paylastirma", baskin=b["ad"], pay=k["pay"],
                                 neden=(__('Paylaştırma: bu vardiyada konunun {0} {1} çözüyor. Bilgi tek kişide toplanmasın ve yedeğin pratiği körelmesin diye konuyu bilen {2} seçildi; gerekirse {3} destek olur.', [yuzde(k['pay'], 'ini'), b['ad'], secilen['ad'], b['ad']])))
            else:
                pay_karar = dict(tur="yuk", baskin=ilk["ad"], acik=acik.get(ilk["id"], 0),
                                 neden=(__('İş yükü: {0} üzerinde {1} açık çağrı var; sıra beklemesin diye {2} seçildi.', [ilk['ad'], acik.get(ilk['id'], 0), secilen['ad']])))

    # Açıklama: en benzer geçmiş çağrıları kim çözmüş?
    komsu = m.komsular(metin, kategori_id) if metin else []
    cozenler = Counter(s["cozen_kisi_id"] for s, _ in komsu)
    n = cozenler.get(secilen["id"], 0)
    if komsu and n:
        neden = __('En benzer {0} geçmiş çağrının {1} tanesini o çözmüş.', [len(komsu), n])
    elif komsu:
        neden = __('Vardiyadakiler arasında modelin en uygun bulduğu kişi; benzer çağrıları daha önce çözmemiş, yol gösterici aşağıda.')
    else:
        neden = __('Vardiyadakiler arasında modelin en uygun bulduğu kişi.')
    if secilen["vardiya"] != vardiya:
        if not (komsu and n):
            neden = (__('Konuyu çözmeye en yakın kişi o; benzer çağrıları daha önce çözmemiş, yol gösterici aşağıda.') if komsu else
                     __('Modelin en uygun bulduğu kişi o.'))
        neden = (__('Bu vardiyada {0} kimse yok (izinde, raporlu ya da başka vardiyada); müsait olan en uygun kişiye atandı. {1}', ['ekipten' if ekip else 'birimden', neden]))
    if pay_karar:
        neden = pay_karar["neden"] + " " + neden
    if yerinde_notu:
        neden = yerinde_notu + " " + neden
    uzman = uyeler[0]
    uzman_notu = None
    if uzman["id"] != secilen["id"] and uzman["p"] >= 0.35 and not (pay_karar and pay_karar["baskin"] == uzman["ad"]):
        if uzman["durum"] == "vardiyada" and lokasyon_id and uzman.get("lokasyon_id") != lokasyon_id:
            yer = (con.execute("SELECT ad FROM lokasyon WHERE id=?", (uzman.get("lokasyon_id"),)).fetchone() or [__('başka tesis')])[0]
            uzman_notu = (__('Bu tür çağrıları en çok {0} çözüyor (model olasılığı %{1}) ama {2} tesisinde; yerinde {3} bakıyor, gerekirse {4} uzaktan destek olur.', [uzman['ad'], tam(uzman['p']), yer, secilen['ad'], uzman['ad']]))
        else:
            uzman_notu = (__('Bu tür çağrıları en çok {0} çözüyor (model olasılığı %{1}) ama şu an {2}.', [uzman['ad'], tam(uzman['p']), uzman['durum']]))
    return dict(kisi_id=secilen["id"], ad=secilen["ad"], birim=birim_ad, vardiya=vardiya, kisi_vardiya=secilen["vardiya"],
                olasilik=yuvarla(secilen["p"] / toplam, 3), neden=neden, uzman_notu=uzman_notu, paylastirma=pay_karar,
                yerinde=yerinde_notu is None if lokasyon_id and yerinde_alan in K.YERINDE_ALANLAR else None, alan=alan,
                uzman=dict(ad=uzman["ad"], durum=uzman["durum"]) if uzman_notu else None,
                siralama=[dict(kisi_id=u["id"], ad=u["ad"], olasilik=yuvarla(u["p"], 3), durum=u["durum"])
                          for u in uyeler[:5]])


# ---------------------------------------------------------------- yol gösterme

def yol_goster(con: sqlite3.Connection, metin: str, kategori_id: int | None = None) -> dict:
    """Yazılı çözüm kartları + benzer geçmiş çağrıların nasıl çözüldüğü."""
    nc = O.nasil_cozuldu(con, metin, kategori_id)
    kat = kategori_id
    if kat is None and nc["cagrilar"]:
        kat = con.execute("SELECT kategori_id FROM cagri WHERE id=?", (nc["cagrilar"][0]["id"],)).fetchone()[0]
    kartlar = [dict(r) for r in con.execute(
        "SELECT ck.*, p.ad AS yazan, k.ad AS kategori FROM cozum_karti ck JOIN kategori k ON k.id=ck.kategori_id "
        "LEFT JOIN kisi p ON p.id=ck.yazan_kisi_id WHERE ck.kategori_id=? ORDER BY ck.id DESC", (kat,))] if kat else []
    return dict(nc, kartlar=kartlar)


# ---------------------------------------------------------------- çağrı yaşam döngüsü

def _olay(con, cagri_id, zaman, tur, kisi=None, aciklama=None):
    con.execute("INSERT INTO cagri_olay(cagri_id,zaman,tur,kisi_id,aciklama) VALUES(?,?,?,?,?)",
                (cagri_id, zaman.isoformat(timespec="minutes"), tur, kisi, aciklama))


def cagri_ac(con: sqlite3.Connection, metin: str, acan_birim: str = "Depolama", aciliyet: int = 2,
             kategori_id: int | None = None, vardiya: str | None = None, simdi: datetime | None = None,
             acan_kisi: str | None = None, yer: str | None = None, ek_bilgi: str | None = None,
             cihaz: str | None = None, lokasyon_id: int | None = None, alan: str | None = None,
             alan_notu: str | None = None) -> dict:
    metin = metin.strip()
    if len(gorunen(metin)) < 5:
        raise ValueError(__('Çağrı metni çok kısa'))
    if aciliyet not in (1, 2, 3):
        raise ValueError(__('Aciliyet 1, 2 veya 3 olmalı'))
    simdi = simdi or datetime.now()
    vardiya = vardiya or vardiya_bul(simdi)
    oneri = kategori_oner(con, metin)
    onerilen = oneri["oneriler"][0]["kategori_id"]
    if kategori_id is None and oneri["soru_gerekli"]:
        raise ValueError(__('Konu belirsiz; önce önerilen konulardan birini seçin'))
    kategori_id = kategori_id or onerilen
    if alan not in K.ALANLAR:   # alan verilmediyse konunun varsayılan alanı (kayıt için; atama birime göre)
        alan_kayit = con.execute("SELECT alan FROM kategori WHERE id=?", (kategori_id,)).fetchone()[0]
    else:
        alan_kayit = alan
    atama = yonlendir(con, kategori_id, simdi, vardiya, metin, acan_birim, aciliyet, lokasyon_id,
                      alan if alan in K.ALANLAR else None)
    cur = con.execute(
        "INSERT INTO cagri(metin,acan_birim,aciliyet,kategori_id,onerilen_kategori_id,guven,durum,atanan_kisi_id,"
        "acilis,vardiya,kaynak,acan_kisi,yer,ek_bilgi,cihaz,lokasyon_id,alan) VALUES(?,?,?,?,?,?,'acik',?,?,?,'usta',?,?,?,?,?,?)",
        (metin, acan_birim, aciliyet, kategori_id, onerilen, oneri["guven"], atama["kisi_id"],
         simdi.isoformat(timespec="minutes"), vardiya, acan_kisi, (yer or "").strip()[:60] or None, ek_bilgi, cihaz, lokasyon_id,
         alan_kayit))
    cid = cur.lastrowid
    _olay(con, cid, simdi, "acildi")
    _olay(con, cid, simdi, "atandi", atama["kisi_id"], atama["neden"])
    if alan_notu:   # sistemin kendi yaptığı değişiklik de geçmişe yazılır (sonradan "kim değiştirdi" bellidir)
        _olay(con, cid, simdi, "sistem", None, alan_notu)
    con.commit()
    toplu = otomasyon.toplu_kontrol(con, cid, simdi)        # aynı konuda çok çağrı → tek olay
    oto = None if toplu else otomasyon.baslat(con, cid)     # uyan reçete varsa otomasyon
    return dict(cagri_detay(con, cid), atama=atama, oneri=oneri, toplu=toplu, otomasyon=oto)


def izin_gerekcesi(con: sqlite3.Connection, kisi_id: int, gerekce: str | None) -> str | None:
    """Elle atamada kişi bugün izinliyse (izin, rapor) engel yok ama gerekçe istenir; gerekçe çağrı geçmişine yazılır
    (kullanıcının kararı, 18 Aralık 2026). İzinli değilse None."""
    tur = izinliler(con, datetime.now().date().isoformat()).get(kisi_id)
    if not tur:
        return None
    ad = (con.execute("SELECT ad FROM kisi WHERE id=?", (kisi_id,)).fetchone() or ["-"])[0]
    durum = {"izin": __('izinli'), "rapor": __('raporlu')}.get(tur, tur)
    g = (gerekce or "").strip()
    if len(gorunen(g)) < 3:
        raise ValueError(__('{0} bugün {1}. Yine de vermek için gerekçe yaz (çağrının geçmişine girer).', [ad, durum]))
    return __('{0} bugün {1}; gerekçe: {2}', [ad, durum, g[:200]])


def yeniden_ata(con: sqlite3.Connection, cagri_id: int, kategori_id: int | None = None,
                kisi_id: int | None = None, vardiya: str | None = None, aciklama: str | None = None,
                gerekce: str | None = None) -> dict:
    """Yanlış yönlendirme düzeltmesi. Çağrı kapanınca düzeltilmiş hâliyle modelin öğrenme verisine girer."""
    c = con.execute("SELECT * FROM cagri WHERE id=? AND kaynak='usta'", (cagri_id,)).fetchone()
    if not c:
        raise ValueError(__('Çağrı bulunamadı'))
    if c["durum"] != "acik":
        raise ValueError(__('Kapalı çağrı yeniden atanamaz'))
    kategori_id = kategori_id or c["kategori_id"]
    if kategori_id not in _usta_kategorileri(con):
        raise ValueError(__('Bu konu Usta\'nın kapsamında değil'))
    if kisi_id and not con.execute("SELECT 1 FROM kisi WHERE id=? AND aktif=1 AND birim_id IN "
                                   "(SELECT birim_id FROM kategori WHERE kaynak='usta')", (kisi_id,)).fetchone():
        # Ayrılan, olmayan ya da destek ekibinde olmayan kişiye iş verilmez (ön test, 18 Aralık 2026: ayrılan kişiye ve
        # bakım teknisyenine atama kabul ediliyordu)
        raise ValueError(__('Kişi bulunamadı ya da ayrılmış'))
    izin_notu = izin_gerekcesi(con, kisi_id, gerekce) if kisi_id else None
    if not kisi_id:
        # Yeniden atama şimdi yapılır: açılış vardiyası değil şu anki vardiya (gece açılan çağrı akşam gececiye gitmesin)
        kisi_id = yonlendir(con, kategori_id, datetime.now(), vardiya, c["metin"], c["acan_birim"],
                            c["aciliyet"])["kisi_id"]
    con.execute("UPDATE cagri SET kategori_id=?, atanan_kisi_id=?, yeniden_atama=yeniden_atama+1 WHERE id=?",
                (kategori_id, kisi_id, cagri_id))
    _olay(con, cagri_id, datetime.now(), "yeniden_atandi", kisi_id,
          (aciklama or __('Yönlendirme düzeltildi')) + (f" · {izin_notu}" if izin_notu else ""))
    if c["asama"] == "islemde":
        _asama(con, cagri_id, "atandi", kisi_id, __('yeni kişiye gitti'))
    con.commit()
    return cagri_detay(con, cagri_id)


def cagri_kapat(con: sqlite3.Connection, cagri_id: int, cozen_kisi_id: int | None = None, sure_dk: int | None = None,
                cozum_notu: str | None = None, karta_donustur: bool = False, baslik: str | None = None,
                kok_neden: str | None = None, kart_id: int | None = None) -> dict:
    """Çağrıyı kapatır. Çözüm notu modelin "nasıl çözüldü" hafızasına girer.
    karta_donustur=True ise not ayrıca konunun yazılı çözüm kartı olarak kaydedilir."""
    c = con.execute("SELECT * FROM cagri WHERE id=? AND kaynak='usta'", (cagri_id,)).fetchone()
    if not c:
        raise ValueError(__('Çağrı bulunamadı'))
    if c["durum"] != "acik":
        raise ValueError(__('Çağrı zaten kapalı'))
    simdi = datetime.now()
    cozen = cozen_kisi_id or c["atanan_kisi_id"]
    if sure_dk is None:
        sure_dk = max(1, round((simdi - datetime.fromisoformat(c["acilis"])).total_seconds() / 60))
    notu = "\n".join(s.strip() for s in (cozum_notu or "").splitlines() if gorunen(s)) or None
    if karta_donustur:
        if not notu:
            raise ValueError(__('Karta dönüştürmek için çözüm adımlarını yazın'))
        kart_id = cozum_karti_ekle(con, c["kategori_id"], baslik if gorunen(baslik) else _kart_basligi(con, c["kategori_id"], notu), notu, kok_neden, cozen,
                                   kaydet=False)["id"]
    con.execute("UPDATE cagri SET durum='kapali', cozen_kisi_id=?, kapanis=?, sure_dk=?, kart_id=?, cozum_notu=?, "
                "teyit=NULL, bagli=0 WHERE id=?", (cozen, simdi.isoformat(timespec="minutes"), sure_dk, kart_id, notu, cagri_id))
    _olay(con, cagri_id, simdi, "kapandi", cozen)
    otomasyon.kapanis_sonrasi(con, cagri_id, notu, cozen)   # teyit sorusu, toplu arızanın diğer çağrıları
    con.commit()
    return cagri_detay(con, cagri_id)


def _kart_basligi(con: sqlite3.Connection, kategori_id: int, notu: str) -> str:
    """Başlık yazılmadıysa: konu + ilk çözüm adımı. (Açanın şikâyet cümlesi kartın ne çözdüğünü söylemez.)"""
    ad = con.execute("SELECT ad FROM kategori WHERE id=?", (kategori_id,)).fetchone()[0]
    return f"{ad}: {kisalt(notu.splitlines()[0], 60)}"


def cozum_karti_ekle(con: sqlite3.Connection, kategori_id: int, baslik: str, adimlar: str,
                     kok_neden: str | None = None, yazan_kisi_id: int | None = None, kaydet: bool = True) -> dict:
    if not gorunen(adimlar):
        raise ValueError(__('Çözüm adımları boş olamaz'))
    cur = con.execute(
        "INSERT INTO cozum_karti(kategori_id,baslik,adimlar,kok_neden,yazan_kisi_id,olusturma) VALUES(?,?,?,?,?,?)",
        (kategori_id, baslik.strip()[:120], adimlar.strip(), kok_neden, yazan_kisi_id,
         datetime.now().isoformat(timespec="minutes")))
    if kaydet:
        con.commit()
    return dict(con.execute("SELECT * FROM cozum_karti WHERE id=?", (cur.lastrowid,)).fetchone())


# ---------------------------------------------------------------- okuma

_CAGRI_SQL = (
    "SELECT c.*, k.ad AS kategori, k.kod AS kategori_kod, b.ad AS birim, a.ad AS atanan, z.ad AS cozen, "
    "lo.ad AS lokasyon FROM cagri c JOIN kategori k ON k.id=c.kategori_id JOIN birim b ON b.id=k.birim_id "
    "LEFT JOIN lokasyon lo ON lo.id=c.lokasyon_id "
    "LEFT JOIN kisi a ON a.id=c.atanan_kisi_id LEFT JOIN kisi z ON z.id=c.cozen_kisi_id ")


# ---------------------------------------------------------------- çağrı durumları
# Kaba durum (durum: acik | kapali) öğrenme ve risk hesabının kullandığıdır; "çözüldü" de kapalı sayılır,
# çünkü çözen ve not bellidir. İnce durum (asama) iş akışıdır ve soru, cevap ve onayla kendiliğinden değişir.
ASAMA_AD = {"acik": "Açık", "atandi": "Atandı", "islemde": "İşlemde", "bilgi_bekleniyor": "Bilgi bekleniyor",
            "cozuldu": "Çözüldü, onay bekleniyor", "kapali": "Kapalı"}
ONAY_BEKLEME_SAAT = 72   # açan kişi 3 gün "çözüldü mü?" sorusuna cevap vermezse çağrı kapanır


def _asama(con, cagri_id: int, yeni: str, kisi_id=None, aciklama: str | None = None, simdi: datetime | None = None) -> None:
    eski = con.execute("SELECT asama FROM cagri WHERE id=?", (cagri_id,)).fetchone()[0]
    if eski == yeni:
        return
    con.execute("UPDATE cagri SET asama=? WHERE id=?", (yeni, cagri_id))
    _olay(con, cagri_id, simdi or datetime.now(), "durum", kisi_id,
          f"{ASAMA_AD.get(eski, eski)} → {ASAMA_AD[yeni]}" + (f": {aciklama}" if aciklama else ""))


def isleme_al(con: sqlite3.Connection, cagri_id: int, kisi_id: int | None = None) -> dict:
    """Atanan kişi işe başladı: Atandı → İşlemde."""
    c = con.execute("SELECT * FROM cagri WHERE id=? AND kaynak='usta'", (cagri_id,)).fetchone()
    if not c:
        raise ValueError(__('Çağrı bulunamadı'))
    if c["asama"] not in ("acik", "atandi"):
        raise ValueError(__('Çağrı şu an \'{0}\'; işleme alınamaz', [ASAMA_AD.get(c['asama'], c['asama'])]))
    _asama(con, cagri_id, "islemde", kisi_id or c["atanan_kisi_id"])
    con.commit()
    return cagri_detay(con, cagri_id)


def soru_sor(con: sqlite3.Connection, cagri_id: int, soru: str, kisi_id: int | None = None) -> dict:
    """Çözen kişi açana soru sorar (Teams): durum Bilgi bekleniyor olur; cevap gelince İşlemde'ye döner."""
    c = con.execute("SELECT * FROM cagri WHERE id=? AND kaynak='usta'", (cagri_id,)).fetchone()
    if not c:
        raise ValueError(__('Çağrı bulunamadı'))
    if c["durum"] != "acik":
        raise ValueError(__('Kapalı çağrıya soru sorulmaz'))
    if not c["acan_kisi"]:
        raise ValueError(__('Çağrıyı açan kişi bilinmiyor; soru gönderilemez'))
    soru = (soru or "").strip()
    if len(gorunen(soru)) < 5:
        raise ValueError(__('Soru çok kısa'))
    otomasyon._mesaj(con, None, cagri_id, c["acan_kisi"], "talep_eden", "soru",
                     __('#{0} numaralı çağrınız için: {1}', [cagri_id, soru[:300]]), serbest=True)
    _asama(con, cagri_id, "bilgi_bekleniyor", kisi_id or c["atanan_kisi_id"], soru[:120])
    con.commit()
    return cagri_detay(con, cagri_id)


def onaysizlari_kapat(con: sqlite3.Connection, simdi: datetime | None = None) -> int:
    """Çözüldü deyip açanın cevabını 3 gün bekleyen çağrılar kapanır (sessizlik kabul sayılır)."""
    simdi = simdi or datetime.now()
    esik = (simdi - timedelta(hours=ONAY_BEKLEME_SAAT)).isoformat(timespec="minutes")
    # islemde: kapanmış çağrının sorusu cevaplanınca "İşlemde"de kalan eski kayıtlar da kapanır (1 Ocak 2027 öncesi hata);
    # açan cevap vermiş ya da onaylamış olabilir, geçmişe "cevap vermedi" yazılmaz
    satir = con.execute("SELECT id, asama FROM cagri WHERE asama IN ('cozuldu','islemde') AND durum='kapali' AND kapanis<?", (esik,)).fetchall()
    for r in satir:
        _asama(con, r["id"], "kapali", None, __('açan kişi 3 gün içinde cevap vermedi') if r["asama"] == "cozuldu"
               else __('çağrı zaten kapanmıştı; aşaması düzeltildi'), simdi)
    if satir:
        con.commit()
    return len(satir)


def cagrilari_listele(con: sqlite3.Connection, durum: str | None = "acik", birim_id: int | None = None,
                      kisi_id: int | None = None, kategori_id: int | None = None, limit: int = 50,
                      lokasyon_id: int | None = None, yetki_kosulu: tuple[str, list] | None = None) -> list[dict]:
    """durum: acik | kapali | hepsi ya da ince durumlardan biri (bilgi_bekleniyor, cozuldu…).
    yetki_kosulu: kullanıcının görebileceği çağrılar (yetki.cagri_kosulu); süzgeç LIMIT'ten önce uygulanır."""
    onaysizlari_kapat(con)
    kosul, arg = ["c.kaynak='usta'"], []
    if yetki_kosulu:
        kosul.append(yetki_kosulu[0]); arg += yetki_kosulu[1]
    if durum in ("acik", "kapali"):
        kosul.append("c.durum=?"); arg.append(durum)
    elif durum in ASAMA_AD:
        kosul.append("c.asama=?"); arg.append(durum)
    if birim_id:
        kosul.append("k.birim_id=?"); arg.append(birim_id)
    if kisi_id:
        kosul.append("(c.atanan_kisi_id=? OR c.cozen_kisi_id=?)"); arg += [kisi_id, kisi_id]
    if kategori_id:
        kosul.append("c.kategori_id=?"); arg.append(kategori_id)
    if lokasyon_id:
        kosul.append("c.lokasyon_id=?"); arg.append(lokasyon_id)
    arg.append(max(1, min(int(limit), 200)))
    return [dict(r) for r in con.execute(
        # Kuyruk sırası (alan uzmanı): açıklar önce; top açandaysa (bilgi/onay bekleniyor) sona; sonra öncelik,
        # aynı öncelikte en eski önce (ilk gelen ilk çıkar). Kapalılar en yeni kapanan önce.
        _CAGRI_SQL + "WHERE " + " AND ".join(kosul) + " ORDER BY c.durum='kapali', "
        "c.asama IN ('bilgi_bekleniyor','cozuldu'), CASE WHEN c.durum='acik' THEN -c.aciliyet END, "
        "CASE WHEN c.durum='acik' THEN c.acilis END, c.kapanis DESC, c.id DESC LIMIT ?", arg)]


def cagri_detay(con: sqlite3.Connection, cagri_id: int) -> dict:
    onaysizlari_kapat(con)
    c = con.execute(_CAGRI_SQL + "WHERE c.id=? AND c.kaynak='usta'", (cagri_id,)).fetchone()
    if not c:
        raise ValueError(__('Çağrı bulunamadı'))
    olaylar = [dict(r) for r in con.execute(
        "SELECT o.*, p.ad AS kisi FROM cagri_olay o LEFT JOIN kisi p ON p.id=o.kisi_id "
        "WHERE o.cagri_id=? ORDER BY o.zaman, o.id", (cagri_id,))]
    yol = yol_goster(con, c["metin"], c["kategori_id"])
    yol["cagrilar"] = [x for x in yol["cagrilar"] if x["id"] != cagri_id]
    o = con.execute("SELECT id FROM oto WHERE cagri_id=? ORDER BY id DESC", (cagri_id,)).fetchone()
    toplu = None
    if c["olay_id"]:
        toplu = dict(olay_id=c["olay_id"], cagrilar=[dict(r) for r in con.execute(
            "SELECT id, metin, acan_kisi, durum FROM cagri WHERE olay_id=? ORDER BY id", (c["olay_id"],))])
    from .cagri_formu import cihaz_gecmisi
    cg = cihaz_gecmisi(con, c["cihaz"]) if c["cihaz"] else None
    if cg:
        cg["cagrilar"] = [x for x in cg["cagrilar"] if x["id"] != cagri_id]
    kr = con.execute("SELECT id, ad, rol FROM kisi WHERE koordinator=1 AND aktif=1 LIMIT 1").fetchone()
    akt = con.execute("SELECT COUNT(*) FROM aktarim WHERE cagri_id=?", (cagri_id,)).fetchone()[0]
    return dict(c, aktarim_sayisi=akt, mudurde=bool(kr and c["atanan_kisi_id"] == kr["id"]),
                koordinator=dict(kr) if kr else None, asama_ad=ASAMA_AD.get(c["asama"], c["asama"]), ek=json.loads(c["ek_bilgi"]) if c["ek_bilgi"] else None, cihaz_gecmisi=cg, olaylar=olaylar, yol=yol, otomasyon=otomasyon.oto_detay(con, o["id"]) if o else None,
                mesajlar=[m for m in otomasyon.mesajlar(con, cagri_id=cagri_id) if m["oto_id"] is None],
                toplu_olay=toplu)


def kartlar(con: sqlite3.Connection, q: str | None = None, alan: str | None = None) -> dict:
    """Çözüm kartları; alan (donanim, ag, wms, erp, bt) verilirse yalnız o ekibin konuları."""
    satirlar = [dict(r) for r in con.execute(
        "SELECT ck.*, k.ad AS kategori, k.alan, b.ad AS birim, p.ad AS yazan, "
        "(SELECT COUNT(*) FROM cagri c WHERE c.kart_id=ck.id) AS kullanim "
        "FROM cozum_karti ck JOIN kategori k ON k.id=ck.kategori_id JOIN birim b ON b.id=k.birim_id "
        "LEFT JOIN kisi p ON p.id=ck.yazan_kisi_id WHERE k.kaynak='usta' ORDER BY k.birim_id, k.ad, ck.id")]
    if q and q.strip():
        aranan = kucult(q.strip())
        satirlar = [s for s in satirlar
                    if aranan in kucult(" ".join([s["baslik"], s["adimlar"], s["kategori"], s["kok_neden"] or ""]))]
    if alan:
        satirlar = [s for s in satirlar if s["alan"] == alan]
    kartsiz = [dict(r) for r in con.execute(
        "SELECT k.id, k.ad, k.alan, b.ad AS birim, k.kritiklik, "
        "(SELECT COUNT(*) FROM cagri c WHERE c.kategori_id=k.id AND c.cozum_notu IS NOT NULL) AS notlu, "
        "(SELECT COUNT(*) FROM cagri c WHERE c.kategori_id=k.id AND c.durum='kapali') AS toplam "
        "FROM kategori k JOIN birim b ON b.id=k.birim_id WHERE k.kaynak='usta' "
        "AND NOT EXISTS (SELECT 1 FROM cozum_karti ck WHERE ck.kategori_id=k.id) ORDER BY k.kritiklik DESC, k.ad")]
    if alan:
        kartsiz = [k for k in kartsiz if k["alan"] == alan]
    return dict(kartlar=satirlar, kartsiz_kategoriler=kartsiz)


def olculer(con: sqlite3.Connection) -> dict:
    """Usta'nın işletme ölçüleri (geçmiş çağrılardan) ve modelin test başarısı."""
    r = con.execute(
        "SELECT COUNT(*) n, SUM(yeniden_atama>0) yeniden, SUM(cozum_notu IS NOT NULL) notlu "
        "FROM cagri WHERE durum='kapali' AND kaynak='usta'").fetchone()
    kartli, kartsiz = [], []
    for kart, sure in con.execute(
            "SELECT kart_id, sure_dk FROM cagri WHERE durum='kapali' AND kaynak='usta' AND (kart_id IS NOT NULL "
            "OR EXISTS(SELECT 1 FROM cozum_karti ck WHERE ck.kategori_id=cagri.kategori_id))"):
        (kartsiz if kart is None else kartli).append(sure)
    kat = con.execute(
        "SELECT COUNT(*) n, SUM(EXISTS(SELECT 1 FROM cozum_karti ck WHERE ck.kategori_id=k.id)) kartli "
        "FROM kategori k WHERE k.kaynak='usta'").fetchone()
    acik = con.execute("SELECT COUNT(*) FROM cagri WHERE durum='acik' AND kaynak='usta'").fetchone()[0]
    n = r["n"] or 1
    oto_kapanan = con.execute("SELECT COUNT(*) FROM cagri WHERE otomatik=1 AND durum='kapali'").fetchone()[0]
    return dict(kapali_cagri=r["n"], acik_cagri=acik, otomatik_kapanan=oto_kapanan,
                yeniden_atama_orani=round((r["yeniden"] or 0) / n, 3),
                cozum_notu_orani=round((r["notlu"] or 0) / n, 3),
                ortanca_sure_kartli_dk=O.ortanca_dk(kartli) or 0, ortanca_sure_kartsiz_dk=O.ortanca_dk(kartsiz) or 0,
                kart_kapsami=round((kat["kartli"] or 0) / (kat["n"] or 1), 3),
                model=O.degerlendir(con))
