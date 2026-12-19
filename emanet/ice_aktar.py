"""Döküm içe aktarma: başka bir sistemin (ör. bakım yazılımı) çağrı dökümünü Emanet'e alır.

Emanet çağrı metnine ihtiyaç duymaz; "kim, hangi konuyu, ne zaman, kaç dakikada çözdü" yeter.
Bu yüzden rapor düzeyinde bir Excel/CSV dökümü yeterlidir.

Zorunlu sütunlar : tarih, birim, konu, cozen ve süre (sure_dk ya da kapanis)
İsteğe bağlı     : vardiya (gunduz|aksam|gece), kritiklik (1-3), ogrenme_saati, talimat_var (0/1)

Ayraç noktalı virgül, virgül veya sekme olabilir. Sütun adları ve tarih biçimleri sutunlar.py'dedir: Türkçe adların
yanında ServiceNow ("opened_at", "resolved_at", "assignment_group", "category", "resolved_by") ve Jira ("Created",
"Resolved", "Assignee", "Component/s") dışa aktarımları da olduğu gibi okunur. Çözen sütunu yoksa atanan kişi çözen
sayılır ve bu, sonuçta not olarak söylenir.
"""
from __future__ import annotations
from .i18n import __

import bisect
import csv
import math
import io
import re
import sqlite3
import statistics
from collections import Counter
from datetime import datetime, timedelta

from .sutunlar import bos_mu, deger, eslestir, tarih_oku

ZORUNLU = ["tarih", "birim", "konu", "cozen"]
EN_FAZLA_SATIR = 60_000          # ~6 aylık orta boy BT masası (UCI 498: 3 ayda 24.905 olay)
OGRENME_VARSAYILAN = {1: 3, 2: 5, 3: 8}

_tarih = tarih_oku              # yerel.py ve eski çağrılar için


def _vardiya(saat: int) -> str:
    return "gece" if saat < 8 else ("gunduz" if saat < 16 else "aksam")


def oku(metin: str) -> tuple[list[dict], list[str], dict]:
    """CSV metnini satırlara çevirir. Hatalı satırlar atlanır; ilk 10'u satır numarasıyla, hepsi nedenine göre
    sayılarak listelenir ("çözen boş: 718 satır")."""
    metin = metin.lstrip("\ufeff").strip()
    if not metin:
        raise ValueError(__('Döküm boş'))
    ilk = metin.splitlines()[0]
    ayrac = max([";", ",", "\t"], key=ilk.count)
    okuyucu = csv.DictReader(io.StringIO(metin), delimiter=ayrac)
    okuyucu.fieldnames, kaynak_adlar = eslestir(okuyucu.fieldnames or [])
    notlar = []
    if "cozen" not in okuyucu.fieldnames and "atanan" in okuyucu.fieldnames:
        okuyucu.fieldnames = ["cozen" if a == "atanan" else a for a in okuyucu.fieldnames]
        notlar.append(__('Çözen sütunu yok; \'{0}\' (atanan kişi) çözen sayıldı.', [kaynak_adlar['atanan']]))
    eksik = [z for z in ZORUNLU if z not in okuyucu.fieldnames]
    if not ({"sure_dk", "kapanis"} & set(okuyucu.fieldnames)):
        eksik.append(__('sure_dk ya da kapanis'))
    if eksik:
        # Bulunan sütunlar kısaltılır: CSV olmayan dosyada "sütun adı" yüzlerce bozuk harftir (ek tur, 19 Aralık 2026)
        bulunan = [a if len(a) <= 40 else a[:39] + "…" for a in okuyucu.fieldnames[:20]] + (["…"] if len(okuyucu.fieldnames) > 20 else [])
        raise ValueError(__('Eksik sütun: {0}. Gerekenler: tarih, birim, konu, cozen ve sure_dk ya da kapanis. Bulunan sütunlar: {1}', [", ".join(eksik), ", ".join(bulunan)]))
    satirlar, hatalar, nedenler = [], [], Counter()
    for i, r in enumerate(okuyucu, start=2):
        if i - 1 > EN_FAZLA_SATIR:
            hatalar.append(__('{0} satırdan sonrası alınmadı', [EN_FAZLA_SATIR]))
            nedenler[f"{EN_FAZLA_SATIR} satır sınırı"] += 1
            break
        try:
            s = dict(birim=deger(r.get("birim")), konu=deger(r.get("konu")), cozen=deger(r.get("cozen")))
            bos = [ad for ad, k in (("konu", "konu"), (__('çözen'), "cozen")) if not s[k]]
            if not s["birim"] and bos:
                bos.insert(0, "birim")
            if bos:
                raise ValueError(__('{0} boş', [", ".join(bos)]))
            s["tarih"] = tarih_oku(r.get("tarih") or "")
            if s["tarih"] > datetime.now() + timedelta(days=1):   # 1 gün pay: saat dilimi farkı
                raise ValueError(__('tarih gelecekte'))
            if not bos_mu(r.get("sure_dk")):
                dk = float(str(r["sure_dk"]).replace(",", "."))
            elif not bos_mu(r.get("kapanis")):
                dk = (tarih_oku(r["kapanis"]) - s["tarih"]).total_seconds() / 60
            else:
                raise ValueError(__('süre boş'))
            # Tek hoyrat hücre bütün dökümü düşürmesin (ek tur, 19 Aralık 2026): sayı olmayan, bir yıldan uzun süre ve
            # 1970'ten eski tarih satır olarak atlanır
            if not math.isfinite(dk):
                raise ValueError(__('süre sayı değil'))
            if dk > 525_600:
                raise ValueError(__('süre bir yıldan uzun'))
            if s["tarih"].year < 1970:
                raise ValueError(__('tarih 1970’ten eski'))
            if dk < 0:
                raise ValueError(__('kapanış açılıştan önce') if bos_mu(r.get("sure_dk")) else __('süre eksi'))
            s["sure_dk"] = max(1, round(dk))     # aynı dakikada çözülen (ör. otomatik kapanan) çağrı 1 dk sayılır
            v = (r.get("vardiya") or "").strip().lower().replace("ü", "u").replace("ş", "s")
            s["vardiya"] = v if v in ("gunduz", "aksam", "gece") else None
            k = (r.get("kritiklik") or "").strip()
            s["kritiklik"] = int(k) if k in ("1", "2", "3") else None
            o = deger(r.get("ogrenme_saati"))
            s["ogrenme_saati"] = int(float(o)) if o else None
            s["talimat_var"] = (r.get("talimat_var") or "").strip().lower() in ("1", "evet", "var", "true")
            satirlar.append(s)
        except (ValueError, TypeError, KeyError, OverflowError) as e:
            nedenler[re.sub(r"'.*'", "'…'", str(e))] += 1
            if len(hatalar) < 10:
                hatalar.append(__('Satır {0}: {1}', [i, e]))
    # Birimi boş satır: çözenin dökümde en sık geçtiği birim kullanılır (ServiceNow'da grupsuz çözülen olay; UCI 498'de
    # 2.077 satır). Çözen hiçbir satırda birimle geçmiyorsa satır atlanır.
    kisi_birim: dict[str, Counter] = {}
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
    """Dökümü veritabanına yazar. Var olan birim, kişi ve konuları adıyla eşleştirir."""
    satirlar, hatalar, bilgi = oku(metin)
    cur = con.cursor()
    birim = {r["ad"]: r["id"] for r in con.execute("SELECT id, ad FROM birim")}
    kisi = {r["ad"]: r["id"] for r in con.execute("SELECT id, ad FROM kisi")}
    kategori = {(r["ad"], r["birim_id"]): r["id"] for r in con.execute("SELECT id, ad, birim_id FROM kategori")}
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
        kisi_vardiya.setdefault(s["cozen"], Counter())[s["vardiya"] or _vardiya(s["tarih"].hour)] += 1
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
        gruplar.setdefault((s["konu"], birim[s["birim"]]), []).append(s)
    for (ad, bid), ss in gruplar.items():
        krit = Counter(x["kritiklik"] for x in ss if x["kritiklik"]).most_common(1)
        krit = krit[0][0] if krit else 2
        ogr = next((x["ogrenme_saati"] for x in ss if x["ogrenme_saati"]), OGRENME_VARSAYILAN[krit])
        talimat = int(any(x["talimat_var"] for x in ss))
        temel = max(1, round(statistics.median(x["sure_dk"] for x in ss)))
        if (ad, bid) in kategori:
            con.execute("UPDATE kategori SET talimat_var=MAX(talimat_var,?) WHERE id=?", (talimat, kategori[(ad, bid)]))
            continue
        kod = f"D{len(kategori) + 1:03d}"
        cur.execute("INSERT INTO kategori(kod,ad,birim_id,kritiklik,anahtar_kelimeler,aciklama,ogrenme_saati,"
                    "temel_sure_dk,kaynak,talimat_var) VALUES(?,?,?,?,?,?,?,?,?,?)",
                    (kod, ad, bid, krit, "", __('{0} kaynağından içe aktarıldı', [kaynak]), ogr, temel, kaynak, talimat))
        kategori[(ad, bid)] = cur.lastrowid
        yeni["konu"] += 1

    veri = []
    for s in satirlar:
        bas = s["tarih"]
        veri.append((s["konu"], __('Döküm'), 2, kategori[(s["konu"], birim[s["birim"]])], kisi[s["cozen"]],
                     kisi[s["cozen"]], bas.isoformat(timespec="minutes"),
                     (bas + timedelta(minutes=s["sure_dk"])).isoformat(timespec="minutes"), s["sure_dk"],
                     s["vardiya"] or _vardiya(bas.hour), kaynak))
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
