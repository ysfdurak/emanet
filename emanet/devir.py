"""Devir süreci: bir kişi ayrılırken (ya da uzun süre olmayacakken) bilgisinin el değiştirmesi.

Eskiden "devir dosyası" tek seferlik bir rapordu. Gerçekte devir, ayrılış tarihine kadar süren bir
süreçtir; her konu için bir devralan seçilir ve üç aşamadan geçer:

  1. İzle       usta çözer, devralan yanında izler          (elle işaretlenir: bunu sistem göremez)
  2. Birlikte   devralan çözer, usta yanında                (devralanın ilk kapattığı çağrı)
  3. Tek başına devralan kendisi çözer                      (devralan BILEN_ESIK çağrı kapatınca)

2. ve 3. aşama beyanla değil kapanan gerçek çağrılarla ölçülür. Devir sürerken yanında öğrenme
kuralı devralana kritik konularda da çağrı verir (usta.py); yoksa kritik bir konunun devralanı
ayrılış gününe kadar hiç pratik yapamazdı.

Konu dışı devirler kontrol listesidir: açık çağrılar, ustanın bakımını yaptığı otomatik çözümlerin
yeni sahibi, yazılı çözümü olmayan konuların kartı, bilgi aktarım görüşmesi, hesapların kapatılması.
Görüşme soruları sistemin tek başına çıkaramayacağı bilgiyi (dış iletişim, yazılmamış pratikler,
dönemsel işler) yakalar. Çıktı, ayrılan, devralanlar ve yöneticinin onaylayacağı devir tutanağıdır.
"""
from __future__ import annotations
from .dil import gorunen, yuvarla
from .i18n import __, desen_cevir, veri

import json
import math
import random
import sqlite3
from datetime import date, datetime, timedelta

from . import egitim, olcum, risk, takip, takvim
from .egitim import BILEN_ESIK

GORUSME_SORULARI = [
    "En sık karşılaştığın üç sorun ne, ilk nereye bakıyorsun?",
    "Hiçbir yerde yazmayan ama senin bildiğin püf noktaları neler?",
    "İş için kimleri arıyorsun (tedarikçi, üretici, BT, başka depo)? Ne için, nasıl ulaşılır?",
    "Dönemsel yaptığın, kimsenin fark etmediği işler var mı (haftalık kontrol, ay sonu, sezon öncesi)?",
    "Yarım kalan ya da yakında beklenen bir iş, değişiklik var mı?",
]
# Bilgi türü (Teichmann ve ark. 2026, "AI tabanlı bilgi sistemleri neyi yakalamalı?"): aynı cevap kutusu yöntem,
# koşula bağlı püf noktası ve ilişki bilgisini karıştırırsa devralan hangisinin ne zaman geçerli olduğunu bilemez.
# Her soru bir türe aittir; cevabın yanına "hangi koşulda geçerli" ve "kim doğruladı" yazılır. Doğrulanmamış bilgi
# tutanakta öyle görünür: devralan ona ustanın sözü kadar güvenebilir.
GORUSME_TURLERI = ["Yöntem", "Koşula bağlı püf noktası", "İlişki: kim, ne için", "Dönemsel iş", "Bekleyen değişiklik"]
GORUSME_EK_SINIR = 300

ELLE_MADDELER = {
    "hesap": "Hesaplar ve yetkiler çıkış günü kapatılsın (İK kaydıyla işten çıkış paketi)",
    "ekipman": "Cihazlar, anahtarlar ve kartlar teslim alınsın",
}


AYLAR = ["Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran", "Temmuz", "Ağustos", "Eylül", "Ekim", "Kasım", "Aralık"]


def _cevap(deger) -> dict:
    """Görüşme cevabı: eski kayıtta düz metin, yenide {cevap, kosul, dogrulayan}. Yalnız görünmez karakterden oluşan değer
    cevaplanmamış sayılır (sayaç, tutanak ve ekran aynı görür)."""
    d = deger if isinstance(deger, dict) else dict(cevap=deger)
    return {a: d[a] if gorunen(d.get(a)) else "" for a in ("cevap", "kosul", "dogrulayan")}


def tarih_tr(iso: str) -> str:
    g = date.fromisoformat(iso[:10])
    return f"{g.day} {veri(AYLAR[g.month - 1])}"


def _simdi(simdi: datetime | None) -> datetime:
    return simdi or datetime.now()


def baslat(con: sqlite3.Connection, kisi_id: int, cikis_tarihi: str, haftalik_sinir: float = 4,
           simdi: datetime | None = None) -> dict:
    """Devri başlatır: kişinin çözdüğü konular için devralan önerileriyle devir kaydı açar.
    Kişinin açık bir devri varsa onu döner (aynı kişi için iki devir olmaz)."""
    simdi = _simdi(simdi)
    try:
        cikis = date.fromisoformat(cikis_tarihi)
    except ValueError as e:
        raise ValueError(__('Çıkış tarihi YYYY-AA-GG biçiminde olmalı')) from e
    if cikis <= simdi.date():
        raise ValueError(__('Çıkış tarihi bugünden sonra olmalı'))
    if not 0.5 <= haftalik_sinir <= 40:
        raise ValueError(__('Haftalık sınır 0,5 ile 40 saat arasında olmalı'))
    var = con.execute("SELECT id FROM devir WHERE kisi_id=? AND durum='acik'", (kisi_id,)).fetchone()
    if var:
        return durum(con, var[0], simdi)
    dosya = takip.devir_dosyasi(con, kisi_id, simdi)        # devralan önerileri buradan
    ad_id = {r["ad"]: r["id"] for r in con.execute("SELECT id, ad FROM kisi")}
    cur = con.execute("INSERT INTO devir(kisi_id,cikis_tarihi,baslangic,haftalik_sinir) VALUES(?,?,?,?)",
                      (kisi_id, cikis.isoformat(), simdi.isoformat(timespec="minutes"), haftalik_sinir))
    did = cur.lastrowid
    for k in dosya["konular"]:
        con.execute("INSERT INTO devir_konu(devir_id,kategori_id,devralan_id) VALUES(?,?,?)",
                    (did, k["kategori_id"], ad_id.get(k["devralan"])))
    con.commit()
    return durum(con, did, simdi)


def _konu_durumu(con, d: dict, k: dict, v: dict) -> dict:
    """Bir konunun devir aşaması; devralanın devirden önceki ve sonraki çözümleriyle."""
    kid, dv = k["kategori_id"], k["devralan_id"]
    kat = next(x for x in v["kategoriler"] if x["id"] == kid) if any(x["id"] == kid for x in v["kategoriler"]) else None
    sayim = v["sayim"].get(kid, {})
    toplam = sum(sayim.values())
    esik = risk.yetkin_esigi(toplam) if toplam else BILEN_ESIK
    # Devirden önceki 90 gün (devir sırasında kapananlar "sonra"ya sayılır, ikisi karışmasın)
    bas = datetime.fromisoformat(d["baslangic"])
    once = con.execute("SELECT COUNT(*) FROM cagri WHERE kategori_id=? AND cozen_kisi_id=? AND durum='kapali' AND bagli=0 "
                       "AND kapanis>=? AND kapanis<?", (kid, dv, (bas - timedelta(days=risk.PENCERE_GUN)).isoformat(timespec="minutes"),
                                                       d["baslangic"])).fetchone()[0] if dv else 0
    sonra = con.execute("SELECT COUNT(*) FROM cagri WHERE kategori_id=? AND cozen_kisi_id=? AND durum='kapali' AND bagli=0 "
                        "AND kapanis>=?", (kid, dv, d["baslangic"])).fetchone()[0] if dv else 0
    zaten = dv is not None and once >= esik
    if zaten:
        asama, adim = 3, __('Zaten biliyor: yalnız kartı ve özel durumları aktarın')
    elif sonra >= BILEN_ESIK:
        asama, adim = 3, __('Tek başına {0} çağrı kapattı', [sonra])
    elif sonra >= 1:
        asama, adim = 2, __('{0} çağrıyı usta yanındayken çözdü; {1} çağrı daha', [sonra, BILEN_ESIK - sonra])
    elif k["izledi"]:
        asama, adim = 1, __('İzledi; sıradaki çağrıyı kendisi çözmeli')
    else:
        asama, adim = 0, __('Henüz başlamadı: ustanın bir çözümünü izlesin')
    # Kalan temas saati: aşamaya göre öğretmenin kalan kısmı (+ kart yoksa kart)
    ogr = kat["ogrenme_saati"] if kat else 8
    eski = {e["kisi_id"] for e in risk.pratigi_kalmayanlar(v, kid)} if kat else set()
    tam = 0 if zaten else (math.ceil(ogr / 3 * 2) / 2 if dv in eski else ogr)
    kalan_saat = round(tam * (3 - asama) / 3 * 2) / 2
    ayrilan_pay = yuvarla(sayim.get(d["kisi_id"], 0) / toplam, 2) if toplam else 0.0
    if d["kisi_id"] not in v["kisiler"]:
        # Devir kapanınca kişi pasif olur ve sayımdan çıkar; payı çıkış günündeki pencereden okunur ki ona bağlı
        # kontrol maddeleri (yazılmamış kart) listeden sessizce düşmesin.
        son = min(v["simdi"].isoformat(timespec="minutes"), d["cikis_tarihi"] + "T23:59")
        ilk = (datetime.fromisoformat(son) - timedelta(days=risk.PENCERE_GUN)).isoformat(timespec="minutes")
        n, hepsi = con.execute("SELECT COALESCE(SUM(cozen_kisi_id=?),0), COUNT(*) FROM cagri WHERE kategori_id=? AND durum='kapali' AND bagli=0 "
                               "AND cozen_kisi_id IS NOT NULL AND kapanis BETWEEN ? AND ?", (d["kisi_id"], kid, ilk, son)).fetchone()
        ayrilan_pay = yuvarla(n / hepsi, 2) if hepsi else 0.0
    return dict(kategori_id=kid, ad=k["ad"], kritiklik=k["kritiklik"], devralan_id=dv, devralan=k["devralan"], ayrilan_pay=ayrilan_pay,
                devralan_vardiya=k["devralan_vardiya"], izledi=bool(k["izledi"]), asama=asama, aciklama=adim,
                devirden_once=once, devirden_sonra=sonra, zaten_biliyor=zaten,
                kart_var=bool(kat["kart_var"]) if kat else False, kalan_saat=kalan_saat,
                ogretme_saati=tam, tazeleme=dv in eski)


def durum(con: sqlite3.Connection, devir_id: int, simdi: datetime | None = None) -> dict:
    simdi = _simdi(simdi)
    r = con.execute("SELECT d.*, k.ad, k.vardiya, k.birim_id, b.ad AS birim FROM devir d JOIN kisi k ON k.id=d.kisi_id "
                    "JOIN birim b ON b.id=k.birim_id WHERE d.id=?", (devir_id,)).fetchone()
    if not r:
        raise ValueError(__('Devir bulunamadı'))
    d = dict(r)
    v = risk._veri(con, simdi)
    konular_ham = [dict(x) for x in con.execute(
        "SELECT dk.*, c.ad, c.kritiklik, p.ad AS devralan, p.vardiya AS devralan_vardiya FROM devir_konu dk "
        "JOIN kategori c ON c.id=dk.kategori_id LEFT JOIN kisi p ON p.id=dk.devralan_id "
        "WHERE dk.devir_id=? ORDER BY c.kritiklik DESC, c.ad", (devir_id,))]
    konular = [_konu_durumu(con, d, k, v) for k in konular_ham]
    gun_kaldi = (date.fromisoformat(d["cikis_tarihi"]) - simdi.date()).days

    # Kontrol listesi: kendiliğinden ölçülenler + elle işaretlenenler
    elle = {x["kod"]: bool(x["yapildi"]) for x in con.execute("SELECT kod, yapildi FROM devir_madde WHERE devir_id=?", (devir_id,))}
    acik = con.execute("SELECT COUNT(*) FROM cagri WHERE atanan_kisi_id=? AND durum='acik'", (d["kisi_id"],)).fetchone()[0]
    receteler = [dict(x) for x in con.execute("SELECT kod, ad, sahip FROM recete WHERE sahip=? AND tur!='taslak'", (d["ad"],))]
    gorusme = json.loads(d["gorusme"] or "{}")
    maddeler = [dict(kod="acik", metin=__('Açık çağrılar başkasına atansın ({0} açık)', [acik]) if acik else __('Açık çağrısı kalmadı'),
                     yapildi=acik == 0, otomatik=True)]
    maddeler += [dict(kod=f"sahip:{x['kod']}", metin=__('“{0}” otomatik çözümünün bakımı başka birine verilsin', [x['ad']]),
                      yapildi=False, otomatik=True, recete=x["kod"]) for x in receteler]
    # Sahipliği bu devirde devredilenler listede "yapıldı" olarak kalır
    for x in con.execute("SELECT m.kod, r.ad, r.sahip FROM devir_madde m JOIN recete r ON 'sahip:' || r.kod = m.kod "
                         "WHERE m.devir_id=? AND m.yapildi=1", (devir_id,)):
        maddeler.append(dict(kod=x["kod"], metin=__('“{0}” otomatik çözümünün bakımı devredildi (yeni sahibi {1})', [x['ad'], x['sahip']]),
                             yapildi=True, otomatik=True))
    # Kişi ayrılırken sahipsiz kalanlar (degisim.kisi_ayrildi yazar): yeni sahibi bulununca yapıldı sayılır
    for x in con.execute("SELECT m.kod, r.kod AS rkod, r.ad, r.sahip FROM devir_madde m JOIN recete r ON 'sahip:' || r.kod = m.kod "
                         "WHERE m.devir_id=? AND m.yapildi=0", (devir_id,)):
        maddeler.append(dict(kod=x["kod"], metin=__('“{0}” otomatik çözümünün bakımı başka birine verilsin', [x['ad']]),
                             yapildi=bool(x["sahip"]), otomatik=True))
    # Kart: yazılı çözümü olmayan konular ve devir sırasında kartı yazılanlar
    yazilan = {r[0] for r in con.execute("SELECT DISTINCT kategori_id FROM cozum_karti WHERE olusturma>=?", (d["baslangic"],))}
    # Kartı ayrılan kişi yazar, ama yalnız asıl ustası olduğu (çözümlerin en az %40'ı onda) konularda
    maddeler += [dict(kod=f"kart:{k['kategori_id']}", metin=__('{0}: çözüm yolları karta yazılsın ({1}', [k['ad'], (__('{0} taslağı yazar, {1} düzeltir)', [k['devralan'], d['ad']]) if _ortak_kart(k) else __('ayrılmadan önce, {0} yazar)', [d['ad']]))]),
                      yapildi=False, otomatik=True) for k in konular if not k["kart_var"] and k["ayrilan_pay"] >= 0.4]
    maddeler += [dict(kod=f"kart:{k['kategori_id']}", metin=__('{0}: kart yazıldı', [k['ad']]), yapildi=True, otomatik=True)
                 for k in konular if k["kart_var"] and k["kategori_id"] in yazilan]
    cevaplar = [_cevap(gorusme.get(str(i))) for i in range(len(GORUSME_SORULARI))]
    maddeler.append(dict(kod="gorusme", metin=__('Bilgi aktarım görüşmesi ({0}/{1} soru)', [sum(1 for c in cevaplar if c["cevap"].strip()), len(GORUSME_SORULARI)]),
                         yapildi=all(c["cevap"].strip() for c in cevaplar), otomatik=True))
    maddeler += [dict(kod=k, metin=m, yapildi=elle.get(k, False), otomatik=False) for k, m in ELLE_MADDELER.items()]

    # Takvim: kalan devir oturumları (kart + kalan öğretme), çıkış tarihine yetişiyor mu?
    satirlar = []
    for k in konular:
        if k["devralan_id"] is None or k["asama"] >= 3:
            continue
        ogreten_id = d["kisi_id"]
        if _ortak_kart(k):
            # Kartı devralan yazar, ayrılan düzeltir: devralan vakaları tek tek geçerken öğrenir, ayrılanın
            # saati düşer, devir ilk hafta başlar. Vakalar kartta geçildiği için öğretmeden kart saati düşülür
            # (en fazla yarısı; "birlikte uygulama" kısmı gerçek çağrı ister, kısalmaz).
            ks = risk.kart_saati(next(x for x in v["kategoriler"] if x["id"] == k["kategori_id"]))
            satirlar.append(dict(kategori_id=k["kategori_id"], kategori=k["ad"], tur="kart_taslak", saat=ks,
                                 ogreten_id=k["devralan_id"], ogreten=k["devralan"], ogrenen_id=None, ogrenen=None,
                                 puan_once=0, puan_sonra=0))
            taslak = len(satirlar)
            satirlar.append(dict(kategori_id=k["kategori_id"], kategori=k["ad"], tur="kart_duzelt",
                                 saat=max(0.5, math.ceil(ks / 2 * 2) / 2), onceki=taslak,
                                 ogreten_id=ogreten_id, ogreten=d["ad"], ogrenen_id=k["devralan_id"], ogrenen=k["devralan"],
                                 puan_once=0, puan_sonra=0))
            if k["kalan_saat"] > 0:
                k["kalan_saat"] = max(math.ceil(k["kalan_saat"] / 2 * 2) / 2, k["kalan_saat"] - ks)
                satirlar.append(dict(kategori_id=k["kategori_id"], kategori=k["ad"],
                                     tur="tazeleme" if k["tazeleme"] else "egitim", saat=k["kalan_saat"], onceki=taslak,
                                     vakasiz=True, ogreten_id=ogreten_id, ogreten=d["ad"],
                                     ogrenen_id=k["devralan_id"], ogrenen=k["devralan"], puan_once=0, puan_sonra=0))
            continue
        if not k["kart_var"] and k["ayrilan_pay"] >= 0.4:
            satirlar.append(dict(kategori_id=k["kategori_id"], kategori=k["ad"], tur="kart",
                                 saat=risk.kart_saati(next(x for x in v["kategoriler"] if x["id"] == k["kategori_id"])),
                                 ogreten_id=ogreten_id, ogreten=d["ad"], ogrenen_id=None, ogrenen=None,
                                 puan_once=0, puan_sonra=0))
        if k["kalan_saat"] > 0:
            satirlar.append(dict(kategori_id=k["kategori_id"], kategori=k["ad"], tur="tazeleme" if k["tazeleme"] else "egitim",
                                 saat=k["kalan_saat"], ogreten_id=ogreten_id, ogreten=d["ad"],
                                 ogrenen_id=k["devralan_id"], ogrenen=k["devralan"], puan_once=0, puan_sonra=0))
    kartli = {s["kategori_id"] for s in satirlar if s["tur"] in ("kart", "kart_taslak")}
    for s in satirlar:
        s.update(egitim.icerik(con, s, kart_planda=s["kategori_id"] in kartli))
    devralan_idleri = {k["devralan_id"] for k in konular if k["devralan_id"]}

    izinler = olcum.izin_gunleri(con)

    def tk_kur(ayrilan_saat: float, devralan_saat: float) -> dict:
        # Ayrılan ve devralanın sınırı ayrı: devralanın da günlük işi var, ama devraldığı iş onun gelecekteki işi
        return takvim.takvim_olustur(satirlar, simdi.date(), ayrilan_saat, 1.0, 1, 5, ilk_gun=simdi.date(),
                                     kisi_sinir={i: devralan_saat for i in devralan_idleri}, izin_gunleri=izinler)
    a0, v0 = d["haftalik_sinir"], d["devralan_sinir"]
    t = tk_kur(a0, v0) if satirlar else None
    def gec_kalanlar(tk) -> list[dict]:
        out = []
        for k in konular:
            son = max((o["tarih"] for o in tk["oturumlar"] if o["kategori_id"] == k["kategori_id"]), default=None)
            if son and son > d["cikis_tarihi"]:
                out.append(dict(ad=k["ad"], bitis=son))
        return out
    yetismeyen = gec_kalanlar(t) if t else []
    onerilen_sinir = onerilen_devralan_sinir = None
    if yetismeyen:   # hangi haftalık saatle yetişir? Önce ayrılanınki, olmazsa devralanınki, olmazsa ikisi (en fazla 20)
        def ara(kur) -> float | None:
            saat = 1.0
            while saat <= 20:
                if not gec_kalanlar(kur(saat)):
                    return saat
                saat += 0.5
            return None
        s = ara(lambda x: tk_kur(x, v0)) if a0 < 20 else None
        if s and s > a0:
            onerilen_sinir = s
        else:
            s = ara(lambda x: tk_kur(a0, x)) if v0 < 20 else None
            if s and s > v0:
                onerilen_devralan_sinir = s
            else:
                s = ara(lambda x: tk_kur(max(a0, x), max(v0, x)))
                if s:
                    onerilen_sinir, onerilen_devralan_sinir = max(a0, s), max(v0, s)
    farkli_vardiya = [k["ad"] for k in konular if k["devralan_vardiya"] and k["devralan_vardiya"] != d["vardiya"] and k["asama"] < 3]
    uyarilar = []
    if yetismeyen:
        def sy(x: float) -> str:
            return f"{x:g}".replace(".", ",")
        if onerilen_sinir and onerilen_devralan_sinir:
            cozum = __('İkisini de haftada {0} saate çıkarırsanız yetişir', [sy(onerilen_devralan_sinir)])
        elif onerilen_sinir:
            cozum = __('Ayrılanın ({0}) haftalık devir saatini {1} saate çıkarırsanız yetişir', [d['ad'], sy(onerilen_sinir)])
        elif onerilen_devralan_sinir:
            cozum = __('Darboğaz devralan: devralanın haftalık saatini {0} saate çıkarırsanız yetişir', [sy(onerilen_devralan_sinir)])
        else:
            cozum = __('Haftada 20 saat bile yetmiyor: konuyu birden çok devralana bölün ya da çıkışı erteleyin')
        uyarilar.append(dict(seviye="kirmizi", metin=__('{0} konu çıkış gününe yetişmiyor: {1}. {2}; ya da konuyu başka biriyle paylaştırın.', [len(yetismeyen), ", ".join(__('{0} (devir {1} biter)', [y['ad'], tarih_tr(y['bitis'])]) for y in yetismeyen), cozum])))
    izinli = [(ad, sum(simdi.date() <= g <= date.fromisoformat(d["cikis_tarihi"]) for g in izinler.get(i, ())))
              for i, ad in {d["kisi_id"]: d["ad"], **{k["devralan_id"]: k["devralan"] for k in konular if k["devralan_id"]}}.items()]
    if satirlar and any(n for _, n in izinli):
        uyarilar.append(dict(seviye="sari", metin=__('Son güne kadar izinli olanlar: {0}. O günlere oturum konmadı.', [", ".join(__('{0} ({1} gün)', [ad, n]) for ad, n in izinli if n)])))
    if farkli_vardiya:
        uyarilar.append(dict(seviye="sari", metin=__('Devralan farklı vardiyada: {0}. Yanında öğrenme için usta ile devralanın vardiyalarını birkaç gün çakıştırın.', [", ".join(farkli_vardiya)])))
    if not [k for k in konular if k["devralan_id"]]:
        uyarilar.append(dict(seviye="kirmizi", metin=__('Hiçbir konuya devralan seçilmedi.')))
    # Kapanış kontrolü (Ö-007): devir "tamam" sayılmadan önce her konuda devralanın tek başına kapattığı çağrı sayısı
    # görünür. Ayrılık beklemez (kişi çıkış günü gider), o yüzden kapatma engellenmez; eksik konu tutanağa yazılır.
    eksik = [dict(ad=k["ad"], devralan=k["devralan"], tek_basina=k["devirden_sonra"], gerekli=BILEN_ESIK)
             for k in konular if k["asama"] < 3]
    kapanis = dict(hazir=not eksik, eksik=eksik,
                   dogrulanmamis=sum(1 for c in cevaplar if c["cevap"].strip() and not c["dogrulayan"].strip()))
    tamam_konu = sum(1 for k in konular if k["asama"] >= 3)
    ilerleme = round((sum(k["asama"] for k in konular) / (3 * len(konular)) if konular else 1) * 0.7
                     + (sum(m["yapildi"] for m in maddeler) / len(maddeler)) * 0.3, 2)
    adaylar = [dict(id=x["id"], ad=x["ad"], vardiya=x["vardiya"]) for x in con.execute(
        "SELECT id, ad, vardiya FROM kisi WHERE birim_id=? AND id!=? AND cikis IS NULL ORDER BY ad", (d["birim_id"], d["kisi_id"]))]
    return dict(id=devir_id, durum=d["durum"], kisi=dict(id=d["kisi_id"], ad=d["ad"], birim=d["birim"], vardiya=d["vardiya"]),
                cikis_tarihi=d["cikis_tarihi"], baslangic=d["baslangic"][:10], gun_kaldi=gun_kaldi,
                haftalik_sinir=d["haftalik_sinir"], konular=konular, maddeler=maddeler, adaylar=adaylar,
                gorusme=[dict(no=i, soru=veri(q), tur=veri(GORUSME_TURLERI[i]), **cevaplar[i]) for i, q in enumerate(GORUSME_SORULARI)],
                kapanis=kapanis,
                takvim=t, uyarilar=uyarilar, ilerleme=ilerleme, onerilen_sinir=onerilen_sinir,
                devralan_sinir=d["devralan_sinir"], onerilen_devralan_sinir=onerilen_devralan_sinir,
                ozet=dict(konu=len(konular), tamam=tamam_konu, zaten=sum(1 for k in konular if k["zaten_biliyor"]), madde=len(maddeler), madde_tamam=sum(m["yapildi"] for m in maddeler)))


def _ortak_kart(k: dict) -> bool:
    """Kart henüz yok, ayrılan konunun asıl ustası ve devralan seçilmiş: kartı devralan yazar, ayrılan düzeltir."""
    return not k["kart_var"] and k["ayrilan_pay"] >= 0.4 and k["devralan_id"] is not None and k["asama"] < 3


def acik_devirler(con: sqlite3.Connection) -> list[dict]:
    return [dict(r) for r in con.execute(
        "SELECT d.id, d.kisi_id, k.ad, d.cikis_tarihi FROM devir d JOIN kisi k ON k.id=d.kisi_id "
        "WHERE d.durum='acik' ORDER BY d.cikis_tarihi")]


def devralanlar(con: sqlite3.Connection, kategori_id: int) -> set[int]:
    """Açık devirlerde bu konunun devralanları: yanında öğrenme onlara kritik konuda da çağrı verir."""
    return {r[0] for r in con.execute(
        "SELECT dk.devralan_id FROM devir_konu dk JOIN devir d ON d.id=dk.devir_id "
        "WHERE d.durum='acik' AND dk.kategori_id=? AND dk.devralan_id IS NOT NULL", (kategori_id,))}


def _acik_devir(con, devir_id: int) -> None:
    r = con.execute("SELECT durum FROM devir WHERE id=?", (devir_id,)).fetchone()
    if not r:
        raise ValueError(__('Devir bulunamadı'))
    if r[0] != "acik":
        raise ValueError(__('Bu devir kapanmış'))


def konu_guncelle(con: sqlite3.Connection, devir_id: int, kategori_id: int, devralan_id: int | None = None,
                  izledi: bool | None = None) -> None:
    _acik_devir(con, devir_id)
    if not con.execute("SELECT 1 FROM devir_konu WHERE devir_id=? AND kategori_id=?", (devir_id, kategori_id)).fetchone():
        raise ValueError(__('Bu konu devirde yok'))
    if devralan_id is not None:
        ayni = con.execute("SELECT 1 FROM kisi k JOIN devir d ON d.id=? JOIN kisi a ON a.id=d.kisi_id "
                           "WHERE k.id=? AND k.birim_id=a.birim_id AND k.id!=a.id AND k.cikis IS NULL",
                           (devir_id, devralan_id)).fetchone()
        if not ayni:
            raise ValueError(__('Devralan aynı birimden, ayrılan kişi dışında biri olmalı'))
        con.execute("UPDATE devir_konu SET devralan_id=?, izledi=0 WHERE devir_id=? AND kategori_id=?",
                    (devralan_id, devir_id, kategori_id))
    if izledi is not None:
        con.execute("UPDATE devir_konu SET izledi=? WHERE devir_id=? AND kategori_id=?", (int(izledi), devir_id, kategori_id))
    con.commit()


def madde_isaretle(con: sqlite3.Connection, devir_id: int, kod: str, yapildi: bool) -> None:
    _acik_devir(con, devir_id)
    if kod not in ELLE_MADDELER:
        raise ValueError(__('Bu madde kendiliğinden ölçülüyor ya da yok'))
    con.execute("INSERT INTO devir_madde(devir_id,kod,yapildi) VALUES(?,?,?) "
                "ON CONFLICT(devir_id,kod) DO UPDATE SET yapildi=excluded.yapildi", (devir_id, kod, int(yapildi)))
    con.commit()


class Cakisma(ValueError):
    """Kaydı bu ekran açıkken başkası değiştirdi: üzerine yazılmaz (sunucu 409 döner)."""


def gorusme_kaydet(con: sqlite3.Connection, devir_id: int, soru_no: int, cevap: str, kosul: str | None = None,
                   dogrulayan: str | None = None, onceki: dict | None = None) -> None:
    """Cevabı ve (verildiyse) geçerli olduğu koşulu ve doğrulayanı kaydeder; verilmeyen alan eski değerini korur.
    onceki: ekranın gördüğü değerler. Ekranda değişmemiş alana dokunulmaz; değişen alanı bu arada başkası da
    değiştirdiyse Cakisma (iki sekme ya da lider ile yönetici aynı görüşmeyi doldururken cevaplar siliniyordu)."""
    _acik_devir(con, devir_id)
    if not 0 <= soru_no < len(GORUSME_SORULARI):
        raise ValueError(__('Soru bulunamadı'))
    if len(cevap) > 2000:
        raise ValueError(__('Cevap en fazla 2000 karakter olabilir'))
    if any(x is not None and len(x) > GORUSME_EK_SINIR for x in (kosul, dogrulayan)):
        raise ValueError(__('Koşul ve doğrulayan en fazla {0} karakter olabilir', [GORUSME_EK_SINIR]))
    g = json.loads(con.execute("SELECT gorusme FROM devir WHERE id=?", (devir_id,)).fetchone()[0] or "{}")
    eski = _cevap(g.get(str(soru_no)))
    yeni = {a: (v if v is not None else eski[a]).strip() for a, v in (("cevap", cevap), ("kosul", kosul), ("dogrulayan", dogrulayan))}
    if onceki is not None:
        gorulen = {a: (onceki.get(a) or "").strip() for a in yeni}
        yeni = {a: eski[a] if v == gorulen[a] else v for a, v in yeni.items()}
        if any(yeni[a] != eski[a] and eski[a].strip() != gorulen[a] for a in yeni):
            raise Cakisma(__('Bu soruyu ekranın açıkken başka biri değiştirdi; yazdığın kaydedilmedi.'))
    g[str(soru_no)] = yeni
    con.execute("UPDATE devir SET gorusme=? WHERE id=?", (json.dumps(g, ensure_ascii=False), devir_id))
    con.commit()


def sahip_degistir(con: sqlite3.Connection, devir_id: int, recete_kod: str, yeni_sahip_id: int) -> None:
    """Ayrılan kişinin bakımını yaptığı otomatik çözümü başka birine verir."""
    _acik_devir(con, devir_id)
    ad = con.execute("SELECT k.ad FROM devir d JOIN kisi k ON k.id=d.kisi_id WHERE d.id=?", (devir_id,)).fetchone()[0]
    yeni = con.execute("SELECT ad FROM kisi WHERE id=? AND cikis IS NULL", (yeni_sahip_id,)).fetchone()
    if not yeni:
        raise ValueError(__('Yeni sahip bulunamadı'))
    n = con.execute("UPDATE recete SET sahip=? WHERE kod=? AND sahip=?", (yeni[0], recete_kod, ad)).rowcount
    if not n:
        raise ValueError(__('Bu otomatik çözüm ayrılan kişiye ait değil'))
    con.execute("INSERT OR REPLACE INTO devir_madde(devir_id,kod,yapildi) VALUES(?,?,1)", (devir_id, f"sahip:{recete_kod}"))
    con.commit()


def haftalik_sinir_ayarla(con: sqlite3.Connection, devir_id: int, saat: float | None = None,
                          devralan_saat: float | None = None) -> None:
    """saat: ayrılanın haftalık devir saati; devralan_saat: devralanlarınki. Oturum 1 saat: en az 1."""
    _acik_devir(con, devir_id)
    for x in (saat, devralan_saat):
        if x is not None and not 1 <= x <= 40:
            raise ValueError(__('Haftalık sınır 1 ile 40 saat arasında olmalı'))
    if saat is not None:
        con.execute("UPDATE devir SET haftalik_sinir=? WHERE id=?", (saat, devir_id))
    if devralan_saat is not None:
        con.execute("UPDATE devir SET devralan_sinir=? WHERE id=?", (devralan_saat, devir_id))
    con.commit()


def kapat(con: sqlite3.Connection, devir_id: int) -> None:
    _acik_devir(con, devir_id)
    con.execute("UPDATE devir SET durum='tamam' WHERE id=?", (devir_id,))
    con.commit()


ASAMA_ADI = ["Başlamadı", "İzledi", "Birlikte çözüyor", "Tek başına"]


def tutanak(con: sqlite3.Connection, devir_id: int, simdi: datetime | None = None) -> str:
    """Onaylanacak devir tutanağı (Markdown)."""
    d = durum(con, devir_id, simdi)
    s = [__('# Devir tutanağı: {0}', [d['kisi']['ad']]), "",
         __('- Birim: {0}', [veri(d['kisi']['birim'])]) + '  ', __('- Devir başlangıcı: {0}', [d['baslangic']]) + '  ',
         __('- Son çalışma günü: {0} ({1} gün kaldı)', [d['cikis_tarihi'], d['gun_kaldi']]) + '  ',
         __('- Durum: {0}/{1} konu devredildi ({2} konuda devralan işi zaten biliyordu), {3}/{4} madde tamam', [d['ozet']['tamam'] - d['ozet']['zaten'], d['ozet']['konu'] - d['ozet']['zaten'], d['ozet']['zaten'], d['ozet']['madde_tamam'], d['ozet']['madde']]), "", __('## Konular'), "",
         __('| Konu | Devralan | Aşama | Kanıt |'), "| --- | --- | --- | --- |"]
    for k in d["konular"]:
        s.append(f"| {veri(k['ad'])} | {k['devralan'] or '—'} | {veri(ASAMA_ADI[k['asama']])} | {desen_cevir(k['aciklama'])} |")
    s += ["", __('## Kontrol listesi'), ""] + [f"- [{'x' if m['yapildi'] else ' '}] {desen_cevir(m['metin'])}" for m in d["maddeler"]]
    s += ["", __('## Bilgi aktarım görüşmesi'), ""]
    for g in d["gorusme"]:
        s += [f"**{g['soru']}**", "", __('_Bilgi türü: {0}_', [g['tur']]), "", (g["cevap"] or __('_(cevaplanmadı)_')), ""]
        if g["cevap"]:
            s += [__('- Geçerli olduğu koşul: {0}', [g['kosul'] or __('belirtilmedi')]),
                  __('- Doğrulayan: {0}', [g['dogrulayan'] or __('doğrulanmadı (yalnız ayrılanın beyanı)')]), ""]
    s += ["", __('## Kapanış kontrolü'), ""]
    if d["kapanis"]["hazir"]:
        s += [__('Her konuda devralan en az {0} çağrıyı tek başına kapattı ya da işi zaten biliyordu.', [BILEN_ESIK]), ""]
    else:
        s += [__('Devralanın tek başına yetişmediği konular (çıkıştan sonra ilk haftalarda yakından izleyin):'), ""]
        s += [__('- {0}: {1}, devralanın kapattığı çağrı {2}/{3}', [veri(e['ad']), e['devralan'] or __('devralan yok'), e['tek_basina'], e['gerekli']]) for e in d["kapanis"]["eksik"]]
        s += [""]
    if d["uyarilar"]:
        s += [__('## Açık riskler'), ""] + [f"- {desen_cevir(u['metin'])}" for u in d["uyarilar"]] + [""]
    s += [__('## Onay'), "", __('| Rol | Ad | İmza / tarih |'), "| --- | --- | --- |", __('| Ayrılan | {0} | |', [d['kisi']['ad']])]
    s += [__('| Devralan | {0} | |', [ad]) for ad in dict.fromkeys(k["devralan"] for k in d["konular"] if k["devralan"])]
    s += [__('| Yönetici | | |'), ""]
    return "\n".join(s)


def ilerlet_demo(con: sqlite3.Connection, devir_id: int, gun: int = 14, tohum: int = 11,
                 simdi: datetime | None = None) -> dict:
    """DEMO: devir 'gun' gün önce başlamış gibi davranır; devralanların bir kısmı izlemiş, birkaç çağrı
    çözmüş olur. Bazı konular bilerek geride kalır: ekran gerçek hayattaki gibi karışık görünmeli."""
    _acik_devir(con, devir_id)
    simdi = _simdi(simdi)
    rnd = random.Random(tohum)
    bas = simdi - timedelta(days=gun)
    con.execute("UPDATE devir SET baslangic=? WHERE id=?", (bas.isoformat(timespec="minutes"), devir_id))
    saat = {"gunduz": (8, 16), "aksam": (16, 24), "gece": (0, 8)}
    uretilen = 0
    for k in con.execute("SELECT dk.kategori_id, dk.devralan_id, p.vardiya, p.lokasyon_id, c.temel_sure_dk, c.kaynak, c.ad "
                         "FROM devir_konu dk JOIN kategori c ON c.id=dk.kategori_id JOIN kisi p ON p.id=dk.devralan_id "
                         "WHERE dk.devir_id=?", (devir_id,)).fetchall():
        r = rnd.random()
        if r < 0.15:
            continue                                   # hiç başlamamış
        con.execute("UPDATE devir_konu SET izledi=1 WHERE devir_id=? AND kategori_id=?", (devir_id, k["kategori_id"]))
        adet = 0 if r < 0.35 else rnd.randint(1, 2)   # iki haftada "birlikte" aşaması gerçekçi; tek başına değil
        for _ in range(adet):
            g = rnd.uniform(1, gun - 1)
            acilis = (simdi - timedelta(days=g)).replace(hour=rnd.randrange(*saat[k["vardiya"]]), minute=rnd.randrange(60))
            sure = max(5, round(k["temel_sure_dk"] * rnd.uniform(1.1, 1.5)))
            con.execute(
                "INSERT INTO cagri(metin,acan_birim,aciliyet,kategori_id,onerilen_kategori_id,durum,atanan_kisi_id,"
                "cozen_kisi_id,acilis,kapanis,sure_dk,vardiya,kaynak,lokasyon_id) VALUES(?,?,?,?,?,'kapali',?,?,?,?,?,?,?,?)",
                (__('{0} (devir sürecinde)', [k['ad']]), 'Depolama', 2, k["kategori_id"], k["kategori_id"], k["devralan_id"],
                 k["devralan_id"], acilis.isoformat(timespec="minutes"),
                 (acilis + timedelta(minutes=sure)).isoformat(timespec="minutes"), sure, k["vardiya"], k["kaynak"],
                 k["lokasyon_id"] if k["kaynak"] == "usta" else None))
            uretilen += 1
    con.commit()
    return dict(uretilen_cagri=uretilen, gun=gun)
