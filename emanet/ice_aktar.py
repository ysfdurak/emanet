"""Döküm içe aktarma: başka bir sistemin (ör. bakım yazılımı) çağrı dökümünü Emanet'e alır.

Emanet çağrı metnine ihtiyaç duymaz; "kim, hangi konuyu, ne zaman, kaç dakikada çözdü" yeter.
Bu yüzden rapor düzeyinde bir Excel/CSV dökümü yeterlidir.

Zorunlu sütunlar : tarih, birim, konu, cozen ve süre (sure_dk ya da kapanis)
İsteğe bağlı     : vardiya (gunduz|aksam|gece), kritiklik (1-3), ogrenme_saati, talimat_var (0/1)

Arıza Defteri'nin kayıt dökümü (/v1/disa/arizalar.csv) olduğu gibi tanınır (ariza_defteri()).

Okuma ortak içe aktarma paketiyledir (ice_aktarma.py): Windows-1254/UTF-8/UTF-16, ayraç bütün tablodan bir kez (; , sekme |),
başlık ilk satırda olmayabilir. Süre "1.500" gibi iki türlü okunabiliyorsa tahmin edilmez, satır nedeniyle atlanır. Sütun adları ve tarih biçimleri sutunlar.py'dedir: Türkçe adların
yanında ServiceNow ("opened_at", "resolved_at", "assignment_group", "category", "resolved_by") ve Jira ("Created",
"Resolved", "Assignee", "Component/s") dışa aktarımları da olduğu gibi okunur. Çözen sütunu yoksa atanan kişi çözen
sayılır ve bu, sonuçta not olarak söylenir.
"""
from __future__ import annotations
from .i18n import __, veri
from . import vardiya as vardiya_saati

import bisect
import re
import sqlite3
import statistics
from collections import Counter
from datetime import datetime, timedelta

from .dil import adla, eslesme_anahtari
from .sutunlar import atlama_nedeni, bulunan_ozeti, deger, okuma_uyarilari, sayi_degeri, sayilar, sure_dk, tablo, tarih_oku, tarih_sirasi

ZORUNLU = ["tarih", "birim", "konu", "cozen"]
EN_FAZLA_SATIR = 60_000          # ~6 aylık orta boy BT masası (UCI 498: 3 ayda 24.905 olay)
OGRENME_VARSAYILAN = {1: 3, 2: 5, 3: 8}

_tarih = tarih_oku              # yerel.py ve eski çağrılar için


_vardiya = vardiya_saati.bul


def ariza_defteri(t: dict) -> tuple[dict, list[str]] | None:
    """Arıza Defteri'nin kayıt dökümü mü (GET /v1/disa/arizalar.csv, Türkçe ya da İngilizce)? Öyleyse Emanet'in sütunlarına
    çevirir ve (eşleşme, notlar) döner; değilse None (EM-04, 24 Aralık 2026). Bu dökümde birim sütunu yoktur: işi yapan ekip
    bakımdır. Konu "RT-HID Hidrolik kaçak"tır (aynı ad iki ekipman tipinde olabilir). Süren arıza ve çözeni yazılmamış kayıt
    nedeniyle atlanır; vardiya numarası kurumdan kuruma değiştiği için kullanılmaz, saatten bulunur."""
    yer = {k: i for i, k in enumerate(t["anahtarlar"])}

    def sutun(*adlar):
        return next((yer[a] for a in adlar if a in yer), None)
    no, tur = sutun("kayit_no", "record_no"), sutun("ariza_turu", "failure_type")
    bas, bit, cozen = sutun("baslangic", "start"), sutun("bitis", "end"), sutun("cozen", "fixed_by")
    if None in (no, tur, bas, bit, cozen, sutun("ekipman", "equipment")):
        return None
    tur_adi, cozen_adi = sutun("ariza_turu_adi", "failure_type_name"), sutun("cozen_adi", "fixed_by_name")
    if t["satirlar"] and not any(r["hucreler"][cozen] for r in t["satirlar"]):
        raise ValueError(__('Bu Arıza Defteri dökümünde çözen kişi yok: dosya anahtarsız indirilmiş. Okuma ya da yönetici anahtarıyla yeniden indir; kişi olmadan bağımlılık hesaplanmaz.'))
    # Aynı adlı iki kişi tek kişi sayılmasın: adı birden çok kodda geçen kişi koduyla yazılır
    # Kod ve ad aynı görünüyorsa aynıdır: araya giren görünmez karakter kişiyi ikiye bölmesin
    for r in t["satirlar"]:
        for i in {cozen, cozen_adi} - {None}:
            r["hucreler"][i] = eslesme_anahtari(r["hucreler"][i])
    kodlar: dict[str, set] = {}
    if cozen_adi is not None:
        for r in t["satirlar"]:
            kodlar.setdefault(r["hucreler"][cozen_adi], set()).add(r["hucreler"][cozen])
    satirlar = []
    for r in t["satirlar"]:
        h = r["hucreler"]
        if not h[bit]:
            t["atlananlar"].append(dict(satir=r["satir"], neden="suren"))
            continue
        ad = h[cozen_adi] if cozen_adi is not None and h[cozen_adi] else h[cozen]
        kisi = f"{ad} ({h[cozen]})" if h[cozen] and len(kodlar.get(ad, ())) > 1 else ad
        konu = f"{h[tur]} {h[tur_adi]}".strip() if tur_adi is not None else h[tur]
        satirlar.append(dict(r, hucreler=[*h, veri("Bakım"), konu, kisi]))
    n = len(t["basliklar"])
    t["satirlar"] = satirlar
    es = dict(tarih=bas, kapanis=bit, birim=n, konu=n + 1, cozen=n + 2)
    return es, [__('Arıza Defteri dökümü tanındı: birim "Bakım", konu arıza türü, süre bitişten hesaplandı.')]


def oku(metin: str | bytes) -> tuple[list[dict], list[str], dict]:
    """CSV metnini (ya da dosya baytlarını) satırlara çevirir. Okuma ortak paketle yapılır (sutunlar.tablo). Hatalı
    satırlar atlanır; ilk 10'u satır numarasıyla, hepsi nedenine göre sayılarak listelenir ("çözen boş: 718 satır").
    EN_FAZLA_SATIR aşılırsa döküm kesilmez, hata verilir."""
    t = tablo(metin, EN_FAZLA_SATIR)
    if {"kayit_no", "record_no"} & set(t["anahtarlar"]):   # Arıza Defteri'nin "Kaynak" sütunundaki "örnek" şablon satırı değildir
        t = tablo(metin, EN_FAZLA_SATIR, ornek_denetimi=False)
    es, notlar = ariza_defteri(t) or (dict(t["eslesme"]), [])
    if "cozen" not in es and "atanan" in es:
        es["cozen"] = es.pop("atanan")
        notlar.append(__('Çözen sütunu yok; \'{0}\' (atanan kişi) çözen sayıldı.', [t["basliklar"][es["cozen"]]]))
    eksik = [z for z in ZORUNLU if z not in es]
    if not ({"sure_dk", "kapanis"} & set(es)):
        eksik.append(__('sure_dk ya da kapanis'))
    if eksik:
        raise ValueError(__('Eksik sütun: {0}. Gerekenler: tarih, birim, konu, cozen ve sure_dk ya da kapanis. Bulunan sütunlar: {1}', [", ".join(eksik), bulunan_ozeti(t["basliklar"])]))

    def sutun(alan):
        return [r["hucreler"][es[alan]] if alan in es else None for r in t["satirlar"]]
    sureler, ogrenme = sayilar(sutun("sure_dk")), sayilar(sutun("ogrenme_saati"))
    sira = tarih_sirasi(sutun("tarih"), sutun("kapanis"))
    if sira == "ay":
        notlar.append(__('Tarihler ay/gün/yıl sırasıyla okundu.'))
    satirlar, hatalar, nedenler = [], [], Counter()
    notlar += okuma_uyarilari(t)   # okuyucunun gördüğü sorun sessiz kalmaz
    for a in t["atlananlar"]:
        nedenler[atlama_nedeni(a["neden"])] += 1
        if len(hatalar) < 10:
            hatalar.append(__('Satır {0}: {1}', [a["satir"], atlama_nedeni(a["neden"])]))
    for j, x in enumerate(t["satirlar"]):
        r = {alan: x["hucreler"][i] for alan, i in es.items()}
        try:
            s = dict(birim=deger(r.get("birim")), konu=deger(r.get("konu")), cozen=deger(r.get("cozen")))
            bos = [ad for ad, k in (("konu", "konu"), (__('çözen'), "cozen")) if not s[k]]
            if not s["birim"] and bos:
                bos.insert(0, "birim")
            if bos:
                raise ValueError(__('{0} boş', [", ".join(bos)]))
            s["tarih"] = tarih_oku(r.get("tarih") or "", sira)
            if s["tarih"] > datetime.now() + timedelta(days=1):   # 1 gün pay: saat dilimi farkı
                raise ValueError(__('tarih gelecekte'))
            # Tek hoyrat hücre bütün dökümü düşürmesin (ek tur, 19 Aralık 2026): sayı olmayan, belirsiz ("1.500": 1,5 mi
            # 1500 mü), bir yıldan uzun süre ve 1970'ten eski tarih satır olarak atlanır
            dk = sure_dk(sayi_degeri(sureler[j], __('süre'), r.get("sure_dk")), r.get("kapanis"), s["tarih"], sira)
            if dk is None:
                raise ValueError(__('süre boş'))
            if s["tarih"].year < 1970:
                raise ValueError(__('tarih 1970’ten eski'))
            s["sure_dk"] = max(1, round(dk))     # aynı dakikada çözülen (ör. otomatik kapanan) çağrı 1 dk sayılır
            v = (r.get("vardiya") or "").strip().lower().replace("ü", "u").replace("ş", "s")
            s["vardiya"] = v if v in ("gunduz", "aksam", "gece") else None
            k = (r.get("kritiklik") or "").strip()
            s["kritiklik"] = int(k) if k in ("1", "2", "3") else None
            o = sayi_degeri(ogrenme[j], __('öğrenme saati'), r.get("ogrenme_saati"))
            if o is not None and not 0 <= o <= 10_000:   # 1e308 saat veritabanına yazılamaz; satır nedeniyle atlanır
                raise ValueError(__('öğrenme saati 0 ile 10.000 arasında olmalı'))
            s["ogrenme_saati"] = int(o) if o else None
            s["talimat_var"] = (r.get("talimat_var") or "").strip().lower() in ("1", "evet", "var", "true")
            satirlar.append(s)
        except (ValueError, TypeError, KeyError, OverflowError) as e:
            nedenler[re.sub(r"'.*'", "'…'", str(e))] += 1
            if len(hatalar) < 10:
                hatalar.append(__('Satır {0}: {1}', [x["satir"], e]))
    # Birimi boş satır: çözenin dökümde en sık geçtiği birim kullanılır (ServiceNow'da grupsuz çözülen olay; UCI 498'de
    # 2.077 satır). Çözen hiçbir satırda birimle geçmiyorsa satır atlanır.
    kisi_birim: dict[str, Counter] = {}
    anahtar = {a: eslesme_anahtari(a) for a in {x[alan] for x in satirlar for alan in ("birim", "konu", "cozen")}}
    for x in satirlar:
        for alan in ("birim", "konu", "cozen"):
            x[alan] = anahtar[x[alan]]
    for x in satirlar:
        if x["birim"]:
            kisi_birim.setdefault(x["cozen"], Counter())[x["birim"]] += 1
    dolan = 0
    for x in satirlar:
        if not x["birim"] and x["cozen"] in kisi_birim:
            x["birim"] = kisi_birim[x["cozen"]].most_common(1)[0][0]
            dolan += 1
    kalan = [x for x in satirlar if x["birim"]]
    if len(kalan) < len(satirlar):
        nedenler["birim boş, kişinin birimi dökümde yok"] += len(satirlar) - len(kalan)
    satirlar = kalan
    if dolan:
        notlar.append(__('{0} satırda birim boştu; çözenin dökümde en sık geçtiği birim kullanıldı.', [dolan]))
    if not satirlar:
        raise ValueError(__('Okunabilen satır yok. {0}', [" ".join(hatalar[:3])]))
    return satirlar, hatalar, dict(atlanan=dict(nedenler.most_common()), notlar=notlar)


def yukle(con: sqlite3.Connection, metin: str, kaynak: str = "Döküm") -> dict:
    """Dökümü veritabanına yazar. Var olan birim, kişi ve konuları adıyla eşleştirir
    (dil.eslesme_anahtari: aynı görünen ad aynıdır)."""
    satirlar, hatalar, bilgi = oku(metin)
    cur = con.cursor()
    birim = {a: r["id"] for (a,), r in adla(con.execute("SELECT id, ad FROM birim ORDER BY id"), "ad").items()}
    kisi = {a: r["id"] for (a,), r in adla(con.execute("SELECT id, ad, aktif FROM kisi ORDER BY id"), "ad",
                                                  etkin=lambda r: r["aktif"]).items()}
    # Konu, birimin adıyla aranır: birimi eskiden ikiye bölünmüşse konusu iki satırdan hangisine bağlıysa orada bulunur
    konular = con.execute("SELECT k.id, k.ad, b.ad AS birim, k.emeklilik IS NULL OR k.emeklilik>date('now','localtime') AS acik "
                          "FROM kategori k JOIN birim b ON b.id=k.birim_id ORDER BY k.id").fetchall()
    kategori = {a: r["id"] for a, r in adla(konular, "ad", "birim", etkin=lambda r: r["acik"]).items()}
    konu_sayisi = len(konular)
    yeni = Counter()

    for s in satirlar:
        if s["birim"] not in birim:
            cur.execute("INSERT INTO birim(ad) VALUES(?)", (s["birim"],))
            birim[s["birim"]] = cur.lastrowid
            yeni["birim"] += 1

    # Kişi: vardiya sütunu yoksa kişinin kayıtlarının en sık saat aralığından bulunur
    kisi_vardiya: dict[str, Counter] = {}
    kisi_birim: dict[str, Counter] = {}
    for s in satirlar:
        kisi_vardiya.setdefault(s["cozen"], Counter())[s["vardiya"] or _vardiya(s["tarih"])] += 1
        kisi_birim.setdefault(s["cozen"], Counter())[s["birim"]] += 1
    for ad, vs in kisi_vardiya.items():
        if ad not in kisi:
            b = kisi_birim[ad].most_common(1)[0][0]
            cur.execute("INSERT INTO kisi(ad,birim_id,rol,vardiya) VALUES(?,?,?,?)",
                        (ad, birim[b], __('Döküm'), vs.most_common(1)[0][0]))
            kisi[ad] = cur.lastrowid
            yeni["kisi"] += 1

    # Konu: kritiklik ve öğrenme saati sütunda yoksa varsayılan; temel süre kayıtların ortancası
    gruplar: dict[tuple, list[dict]] = {}
    for s in satirlar:
        gruplar.setdefault((s["konu"], s["birim"]), []).append(s)
    for (ad, b), ss in gruplar.items():
        krit = Counter(x["kritiklik"] for x in ss if x["kritiklik"]).most_common(1)
        krit = krit[0][0] if krit else 2
        ogr = next((x["ogrenme_saati"] for x in ss if x["ogrenme_saati"]), OGRENME_VARSAYILAN[krit])
        talimat = int(any(x["talimat_var"] for x in ss))
        temel = max(1, round(statistics.median(x["sure_dk"] for x in ss)))
        if (ad, b) in kategori:
            con.execute("UPDATE kategori SET talimat_var=MAX(talimat_var,?) WHERE id=?", (talimat, kategori[(ad, b)]))
            continue
        konu_sayisi += 1
        kod = f"D{konu_sayisi:03d}"
        cur.execute("INSERT INTO kategori(kod,ad,birim_id,kritiklik,anahtar_kelimeler,aciklama,ogrenme_saati,"
                    "temel_sure_dk,kaynak,talimat_var) VALUES(?,?,?,?,?,?,?,?,?,?)",
                    (kod, ad, birim[b], krit, "", __('{0} kaynağından içe aktarıldı', [kaynak]), ogr, temel, kaynak, talimat))
        kategori[(ad, b)] = cur.lastrowid
        yeni["konu"] += 1

    veri = []
    for s in satirlar:
        bas = s["tarih"]
        veri.append((s["konu"], __('Döküm'), 2, kategori[(s["konu"], s["birim"])], kisi[s["cozen"]],
                     kisi[s["cozen"]], bas.isoformat(timespec="minutes"),
                     (bas + timedelta(minutes=s["sure_dk"])).isoformat(timespec="minutes"), s["sure_dk"],
                     s["vardiya"] or _vardiya(bas), kaynak))
    cur.executemany(
        "INSERT INTO cagri(metin,acan_birim,aciliyet,kategori_id,atanan_kisi_id,cozen_kisi_id,acilis,kapanis,"
        "sure_dk,vardiya,kaynak,durum) VALUES(?,?,?,?,?,?,?,?,?,?,?,'kapali')", veri)
    con.commit()
    tarihler = [s["tarih"] for s in satirlar]
    return dict(kaynak=kaynak, satir=len(satirlar), hatali=sum(bilgi["atlanan"].values()), hatalar=hatalar,
                atlanan=bilgi["atlanan"], notlar=bilgi["notlar"],
                yeni_birim=yeni["birim"], yeni_kisi=yeni["kisi"], yeni_konu=yeni["konu"],
                ilk_tarih=min(tarihler).date().isoformat(), son_tarih=max(tarihler).date().isoformat())


def analiz_ani(acilislar: list[datetime], pencere_gun: int) -> tuple[datetime, int]:
    """Dökümün analiz anı: çağrıların en yoğun olduğu pencere_gun'lük dönemin sonu (+1 gün).

    Son kaydın tarihi kullanılmaz: gerçek dökümlerde birkaç geç kayıt (ör. aylar sonra açılıp kapanan olay) olur ve
    pencere onlara kayarsa neredeyse boş kalır; o zaman her konu "kimse çözmüyor" diye kırmızı görünür. UCI 498
    ServiceNow kaydında çağrıların %97'si Mart-Mayıs 2016'da, 263'ü Haziran 2016-Şubat 2017'ye dağınık; son tarihe
    göre bakınca 673 konunun 666'sı kırmızı çıkıyordu. Yoğunluğu en yükseğin %95'ine ulaşan en geç pencere seçilir.
    Dönüş: (analiz anı, pencerenin dışında kalan çağrı sayısı)."""
    gunler = sorted(a.date() for a in acilislar)
    sayi = []
    g = gunler[0]
    while g <= gunler[-1]:
        n = bisect.bisect_right(gunler, g) - bisect.bisect_right(gunler, g - timedelta(days=pencere_gun))
        sayi.append((g, n))
        g += timedelta(days=1)
    en_cok = max(n for _, n in sayi)
    son, icinde = max(((g, n) for g, n in sayi if n >= 0.95 * en_cok), key=lambda x: x[0])
    return datetime.combine(son, datetime.min.time()) + timedelta(days=1), len(gunler) - icinde


def analiz_et(metin: str) -> dict:
    """Ziyaretçinin dökümünü kaydetmeden analiz eder: bellekte geçici bir veritabanı kurulur,
    risk haritası çıkarılır, bağlantı kapanınca her şey silinir."""
    from . import risk
    from .db import baglan
    con = baglan(":memory:")
    try:
        sonuc = yukle(con, metin, __('Yüklenen döküm'))
        acilis = [datetime.fromisoformat(r[0]) for r in con.execute("SELECT acilis FROM cagri")]
        simdi, disarida = analiz_ani(acilis, risk.PENCERE_GUN)
        h = risk.risk_haritasi(con, simdi)
        bas = (simdi - timedelta(days=risk.PENCERE_GUN)).date().isoformat()
        son = (simdi - timedelta(days=1)).date().isoformat()
        if disarida:
            sonuc["notlar"].append(__('Analiz, çağrıların en yoğun olduğu {0} güne ({1} – {2}) göre yapıldı; bu pencerenin dışında kalan {3} çağrı puana girmedi.', [risk.PENCERE_GUN, bas, son, disarida]))
        return dict(yukleme=sonuc, ozet=risk.ozet(h), konular=[k for k in h if k["seviye"] != "seyrek"],
                    seyrek=[dict(ad=k["ad"], birim=k["birim"], toplam_cozum=k["toplam_cozum"]) for k in h
                            if k["seviye"] == "seyrek"],
                    matris=[dict(b, satirlar=[x for x in b["satirlar"] if x["seviye"] != "seyrek"])
                            for b in risk.matris(con, simdi) if any(x["seviye"] != "seyrek" for x in b["satirlar"])],
                    pencere=f"{bas} – {son}", disarida=disarida)
    finally:
        con.close()
