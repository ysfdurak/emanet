"""Kim neyi görür, ne yapar (18 Aralık 2026, kullanıcının kararı).

Dört rol:
  talep    Çağrı açan çalışan (BT dışındaki herkes, bölüm şefi dahil). Yalnız kendi açtığı çağrıları görür.
  uzman    Destek uzmanı. Ekibinin (biriminin) kuyruğunu görür, yalnız kendine atanan çağrıda işlem yapar;
           kişiyi değerlendiren ekranları (risk, ölçüler) görmez, yalnız kendi eğitim ilerlemesini görür.
  lider    Ekip lideri (ör. BT müdürü). Kendi ekibinin çağrılarını, risk haritasını, ölçülerini, devir ve
           eğitim planlarını görür ve yönetir.
  yonetici Sistem yöneticisi. Her şeyi görür; kullanıcıları, otomatik çözümleri ve kurulumu değiştirir.

Depo ayrımı: uzman ve liderin hesabına bir depo (lokasyon) verilirse yalnız o deponun çağrılarını ve kişilerini görür;
depo verilmezse bütün depoları. Deposu belirtilmemiş çağrılar (tek depolu kurulum, eski kayıt) herkese görünür.
Herkes açtığı çağrıyı rolü değişse de görmeye devam eder. Ayrılan kişinin hesabı kapanır (degisim.kisi_ayrildi).

Kural sunucuda uygulanır (menüden gizlemek yetmez: adres ya da istekle yine açılırdı). Listede olmayan /api ucu
yalnız yöneticiye açıktır: yeni bir uç kuralı yazılmadan eklenirse herkese açılmaz, yalnız yöneticiye açılır.
"""
from __future__ import annotations

import contextvars
import functools
import hashlib
import hmac
import json
import os
import re
import secrets
import sqlite3
import threading
from concurrent.futures import ThreadPoolExecutor
import time

from .i18n import __

ROLLER = {"talep": "Çağrı açan", "uzman": "Destek uzmanı", "lider": "Ekip lideri", "yonetici": "Sistem yöneticisi"}
# Bölüm şefi ayrı bir rol değildir: çağrı açan (talep) hesabında bir işarettir. Kendi bölümünün çalışanlarının yazılım ve
# yetki taleplerini (birim yöneticisi onayı) o verir. Sistem yöneticisi yalnız şefin kendi talebini ve şefi olmayan
# bölümün talebini onaylar; BT lideri hiçbir durumda onay vermez (18 Aralık 2026, YONETICI_ONAYI).
SEF_AD = "Bölüm şefi"
T, U, L, Y = "talep", "uzman", "lider", "yonetici"
HEPSI, DESTEK, YONETIM = {T, U, L, Y}, {U, L, Y}, {L, Y}

# (yöntem, yol deseni, izinli roller). İlk eşleşen geçerlidir.
KURALLAR: list[tuple[str, re.Pattern, set]] = [(y, re.compile(d + r"$"), r) for y, d, r in [
    ("GET", r"/api/tanimlar", HEPSI),
    ("POST", r"/api/cagri/(oneri|onizle|oncelik)", HEPSI),
    ("POST", r"/api/cagri/kendin-cozdu/\d+", HEPSI),
    ("GET", r"/api/cagri/form/\d+", HEPSI),
    ("POST", r"/api/cagri", HEPSI),
    ("GET", r"/api/cagri", HEPSI),                        # satır süzgeci: cagri_kosulu()
    ("GET", r"/api/cagri/\d+", HEPSI),                    # satır denetimi: cagri_denetle()
    ("POST", r"/api/mesaj/\d+/cevap", HEPSI),             # mesaj denetimi: mesaj_denetle()
    ("GET", r"/api/onaylarim", HEPSI),                    # bölüm şefine ve (iki durumda) yöneticiye dolu gelir
    ("POST", r"/api/cagri/\d+/(isleme-al|soru|aktar|kapat)", DESTEK),
    ("POST", r"/api/cagri/\d+/(yeniden-ata|mudur-karari)", YONETIM),
    ("GET", r"/api/kartlar", DESTEK),
    ("GET", r"/api/cihaz/[^/]+", HEPSI),                  # çağrı formu: talep yalnız kayıt ve sayıları alır (api.cihaz)
    ("GET", r"/api/egitim-icerigi/\d+", DESTEK),
    ("GET", r"/api/personel/\d+/alisma", DESTEK),         # uzman yalnız kendisi: kisi_denetle()
    ("GET", r"/api/(ozet|olcumler|risk|risk\.csv|risk/seyri|risk/firsatlar|tek-kisiye-kalanlar|izinler|plan/takip"
            r"|degisim|devir-sureci|devir-sureci/\d+|devir-sureci/\d+/tutanak\.md|devir/\d+|devir/\d+/indir"
            r"|konu-sureleri|egitim-plani/takvim\.csv|kural-onerileri|model|otomasyon|otomasyon/\d+"
            r"|cihazlar/(ozet|tekrarlayan)|tesis-kapsama)", YONETIM),
    ("POST", r"/api/(ya-giderse|egitim-plani|plan/simule|izin/kontrol|izin/kaydet|izin/\d+/sil|kural-onerileri"
             r"|konu-sureleri/\d+|devir-sureci|devir-sureci/\d+(/.*)?)", YONETIM),
    ("GET", r"/api/kullanicilar", {Y}),
    ("POST", r"/api/sifrem", HEPSI),                      # herkes yalnız kendi şifresini değiştirir (EM-03)
]]
# Oturum gerektirmeyen uçlar: giriş ekranının kendisi ve ziyaretçinin kendi demo alanını sıfırlaması.
ACIK = {"/api/oturum", "/api/sifirla"}

_kim: contextvars.ContextVar[dict | None] = contextvars.ContextVar("kim", default=None)
CEREZ = "emanet_o"
OMUR_SN = 12 * 3600


def kim() -> dict | None:
    return _kim.get()


def ayarla(k: dict | None):
    return _kim.set(k)


def geri_al(jeton) -> None:
    _kim.reset(jeton)


def izinli(yontem: str, yol: str, rol: str) -> bool:
    for y, d, roller in KURALLAR:
        if y == yontem and d.match(yol):
            return rol in roller
    return rol == Y


# ------------------------------------------------------------------ şifre ve oturum

# Aynı anda en çok bu kadar şifre özeti hesaplanır. scrypt (n=2^14, r=8) her hesapta 16 MB bellek alır ve Python'un küresel
# kilidini bırakır: vardiya başında iş parçacığı havuzundaki 40 girişin hepsi aynı anda hesaplarsa 640 MB eder (kap sınırı
# 768 MB). Ara katman olay döngüsünü bırakınca (20 Aralık 2026) girişler gerçekten eşzamanlı oldu; yerel ön simülasyonda
# bellek 587 MB'tan 709 MB'a çıktı. Sınırla bellek tavanı 4 × 16 MB, beklenen giriş sırası dakikalar değil milisaniyeler.
# Test: tests/test_olay_dongusu.py::test_sifre_ozeti_esazamanli_sinirli.
SIFRE_ESZAMANLI = max(1, int(os.environ.get("EMANET_SIFRE_ESZAMANLI", "4")))
#
# Öncelik (24 Aralık 2026): scrypt küresel kilidi bıraktığı için 4 eşzamanlı özet, öteki bütün istekleri işleyen tek
# Python iş parçacığıyla işlemciyi eşit paylaşıyordu: işlemci darken (ortak sunucuda komşular yüklüyken) her okuma
# isteğine işlemcinin beşte biri kalıyordu. Gece yük testinde kurum kurulumu komşu yükünde bütün uçlarda p95 4-5 sn
# oldu (tek kipte 0,5-0,7 sn); yerelde tek çekirdekte örneklerin %40'ı scrypt'teydi. Özetler artık kendi iş
# parçacıklarında, düşük öncelikle (nice SIFRE_NICE) hesaplanır: işlemci boşsa hızı aynıdır, darsa önce okumalar yanıtlanır,
# giriş biraz bekler. Güvenlik ayarı (n, r) değişmedi. Test: tests/test_sifre_onceligi.py.
SIFRE_NICE = min(19, max(0, int(os.environ.get("EMANET_SIFRE_NICE", "10"))))


def _dusuk_oncelik() -> None:
    """Havuz iş parçacığını düşük önceliğe alır (Linux'ta öncelik iş parçacığı başınadır; yükseltmek yetki ister,
    düşürmek istemez). Desteklenmeyen sistemde sessizce geçer: özet yine doğru, yalnız öncelik normal."""
    try:
        os.setpriority(os.PRIO_PROCESS, threading.get_native_id(), SIFRE_NICE)
    except (AttributeError, OSError):
        pass


_sifre_havuzu = ThreadPoolExecutor(max_workers=SIFRE_ESZAMANLI, thread_name_prefix="sifre", initializer=_dusuk_oncelik)


def _scrypt_hesapla(sifre: bytes, tuz: bytes) -> bytes:
    return hashlib.scrypt(sifre, salt=tuz, n=2 ** 14, r=8, p=1, dklen=32)


def _scrypt(sifre: str, tuz: bytes) -> bytes:
    # Havuz en çok SIFRE_ESZAMANLI özeti aynı anda hesaplar (bellek tavanı); fazlası havuzun sırasında bekler.
    return _sifre_havuzu.submit(_scrypt_hesapla, sifre.encode(), tuz).result()


def sifre_ozeti(sifre: str) -> str:
    tuz = secrets.token_bytes(16)
    return "scrypt$" + tuz.hex() + "$" + _scrypt(sifre, tuz).hex()


def sifre_dogru(sifre: str, ozet: str | None) -> bool:
    try:
        _, tuz, h = (ozet or "").split("$")
        yeni = _scrypt(sifre, bytes.fromhex(tuz))
        return hmac.compare_digest(yeni.hex(), h)
    except (ValueError, TypeError):
        return False


def _anahtar(ana: sqlite3.Connection) -> bytes:
    v = os.environ.get("EMANET_OTURUM_ANAHTARI")
    if v:
        return v.encode()
    from . import db
    a = db.meta_al(ana, "oturum_anahtari")
    if not a:
        # Var olan anahtarın üstüne asla yazılmaz: okuma bir kez boş dönerse (eşzamanlı kullanım, kilitli dosya) yenisi
        # yazılınca o ana kadar verilen bütün oturumlar geçersiz oluyordu (19 Aralık 2026). Yoksa eklenir, sonra okunur.
        ana.execute("INSERT OR IGNORE INTO meta(anahtar, deger) VALUES('oturum_anahtari', ?)", (secrets.token_hex(32),))
        ana.commit()
        a = ana.execute("SELECT deger FROM meta WHERE anahtar='oturum_anahtari'").fetchone()[0]
    return a.encode()


def _oturum_ozeti(sid: str) -> str:
    return hashlib.sha256(sid.encode()).hexdigest()


def jeton_uret(ana: sqlite3.Connection, k: dict) -> str:
    """Yeni oturum: sunucuda tek satır (oturum tablosu) ve imzalı jeton. Her giriş ayrı oturumdur (her cihaz)."""
    simdi = int(time.time())
    bitis = simdi + OMUR_SN
    sid = secrets.token_hex(16)
    # Silme ve ekleme tek işlemde, tek commit (sqlite3 örtük işlemi; arada commit eklenirse iki diske eşitleme olur).
    # Silme oturum_bitis dizininden. Test: tests/test_oturum_dizin.py.
    ana.execute("DELETE FROM oturum WHERE bitis<?", (simdi,))
    ana.execute("INSERT INTO oturum (ozet, kullanici_id, bitis) VALUES (?,?,?)", (_oturum_ozeti(sid), k["id"], bitis))
    ana.commit()
    govde = f"{k['id']}.{bitis}.{k['oturum_surumu']}.{sid}"
    return govde + "." + hmac.new(_anahtar(ana), govde.encode(), "sha256").hexdigest()


def _jeton_parcalari(ana: sqlite3.Connection, jeton: str) -> tuple[int, int, str, str] | None:
    try:
        uid, bitis, surum, sid, imza = jeton.split(".")
        govde = f"{uid}.{bitis}.{surum}.{sid}"
        if not hmac.compare_digest(imza, hmac.new(_anahtar(ana), govde.encode(), "sha256").hexdigest()):
            return None
        return int(uid), int(bitis), surum, sid
    except (ValueError, TypeError):
        return None


def jeton_coz(ana: sqlite3.Connection, con: sqlite3.Connection, jeton: str) -> dict | None:
    p = _jeton_parcalari(ana, jeton)
    if not p or p[1] < time.time():
        return None
    uid, _, surum, sid = p
    try:
        # Oturum sunucuda açık mı (çıkışla silinir)? Eski biçim (oturum kimliksiz) jeton yeniden giriş ister.
        if not ana.execute("SELECT 1 FROM oturum WHERE ozet=? AND kullanici_id=?", (_oturum_ozeti(sid), uid)).fetchone():
            return None
        k = kullanici(con, uid)
    except sqlite3.Error:
        return None
    # Şifre değişince ya da kullanıcı kapatılınca eski oturumlar geçersiz olur.
    return k if k and k["aktif"] and str(k["oturum_surumu"]) == surum else None


def oturumu_kapat(ana: sqlite3.Connection, jeton: str) -> bool:
    """Çıkış: yalnız bu jetonun oturumunu siler (kişinin öteki cihazları açık kalır). İmzasız jeton yok sayılır."""
    p = _jeton_parcalari(ana, jeton)
    if not p:
        return False
    n = ana.execute("DELETE FROM oturum WHERE ozet=? AND kullanici_id=?", (_oturum_ozeti(p[3]), p[0])).rowcount
    ana.commit()
    return bool(n)


def kullanici(con: sqlite3.Connection, uid: int) -> dict | None:
    r = con.execute(
        "SELECT u.*, p.birim_id AS kisi_birim_id, p.ad AS kisi_ad, l.ad AS lokasyon FROM kullanici u "
        "LEFT JOIN kisi p ON p.id=u.kisi_id LEFT JOIN lokasyon l ON l.id=u.lokasyon_id WHERE u.id=?", (uid,)).fetchone()
    if not r:
        return None
    k = dict(r)
    k["sifreli"] = bool(k.pop("sifre", None))
    # Ekip: uzmanın ve liderin birimi (lider için birim_id verilmemişse kişi kaydının birimi)
    k["ekip"] = k.get("birim_id") or k.get("kisi_birim_id")
    return k


def disariya(k: dict) -> dict:
    """Tarayıcıya giden kullanıcı bilgisi."""
    sef = bool(k.get("bolum_sefi")) and k["rol"] == T
    return dict(id=k["id"], ad=k["ad"], rol=k["rol"], rol_ad=SEF_AD if sef else ROLLER[k["rol"]], bolum_sefi=sef,
                kullanici_adi=k["kullanici_adi"], sifreli=bool(k.get("sifreli")), sifre_degistir=bool(k.get("sifre_degistir")),
                kisi_id=k.get("kisi_id"), ekip=k.get("ekip"), acan_birim=k.get("acan_birim"),
                lokasyon_id=k.get("lokasyon_id"), lokasyon=k.get("lokasyon"))


# ------------------------------------------------------------------ satır denetimleri

def ad_eslesmesi_acik(con: sqlite3.Connection) -> bool:
    """Hesaptan önce açılmış (döküm, eski) çağrı adı ve bölümü tutan çalışana mı görünür? Yönetici eski çağrıları
    "Eski çağrıları hesaplara bağla" ekranıyla bir kez bağlayıp ad eşleşmesini kapatır (19 Aralık 2026 kullanıcı
    kararı B): aynı bölümde aynı adlı iki çalışan birbirinin eski çağrılarını görüyordu. Kapanınca sahiplik yalnız
    hesap kimliğine dayanır."""
    from .db import meta_al
    return meta_al(con, "ad_eslesmesi") != "kapali"


def _sahibi_mi(k: dict, c, ad_ile: bool = True) -> bool:
    if c["acan_kullanici_id"] is not None:
        return c["acan_kullanici_id"] == k["id"]
    # Kullanıcı hesabından önce (döküm, eski kayıt) açılmış çağrı: ad eşleşmesi açıksa adı ve bölümü tutan çalışanındır.
    return ad_ile and bool(c["acan_kisi"]) and c["acan_kisi"] == k["ad"] and (
        not k.get("acan_birim") or c["acan_birim"] == k["acan_birim"])


def cagri_kosulu(k: dict, ad_ile: bool = True) -> tuple[str, list]:
    """Çağrı listesine eklenecek SQL koşulu (c = cagri, k = kategori). ad_ile: ad_eslesmesi_acik(con)."""
    if k["rol"] == T:
        if not ad_ile:
            return "(c.acan_kullanici_id=?)", [k["id"]]
        return ("(c.acan_kullanici_id=? OR (c.acan_kullanici_id IS NULL AND c.acan_kisi=?" +
                (" AND c.acan_birim=?" if k.get("acan_birim") else "") + "))",
                [k["id"], k["ad"]] + ([k["acan_birim"]] if k.get("acan_birim") else []))
    if k["rol"] in (U, L):
        depo = " AND (c.lokasyon_id IS NULL OR c.lokasyon_id=?)" if k.get("lokasyon_id") else ""
        return (f"((k.birim_id=?{depo}) OR c.atanan_kisi_id=? OR c.acan_kullanici_id=?)",
                [k.get("ekip") or -1] + ([k["lokasyon_id"]] if depo else []) + [k.get("kisi_id") or -1, k["id"]])
    return "1=1", []


def cagri_denetle(con: sqlite3.Connection, k: dict, cagri_id: int, islem: str | None = None) -> None:
    """Görme (islem=None) ya da işlem yetkisi yoksa PermissionError. Çağrı yoksa sessiz geçer (uç 404 verir)."""
    c = con.execute("SELECT c.acan_kullanici_id, c.acan_kisi, c.acan_birim, c.atanan_kisi_id, c.lokasyon_id, k.birim_id "
                    "FROM cagri c JOIN kategori k ON k.id=c.kategori_id WHERE c.id=?", (cagri_id,)).fetchone()
    if not c or k["rol"] == Y:
        return
    depoda = not k.get("lokasyon_id") or c["lokasyon_id"] in (None, k["lokasyon_id"])
    ekipte = (c["birim_id"] == k.get("ekip") and depoda) or bool(k.get("kisi_id") and c["atanan_kisi_id"] == k["kisi_id"])
    if islem is None:
        ok = _sahibi_mi(k, c, ad_eslesmesi_acik(con)) or (k["rol"] != T and ekipte)
    elif k["rol"] == U:
        ok = bool(k.get("kisi_id")) and c["atanan_kisi_id"] == k["kisi_id"]
    else:
        ok = k["rol"] == L and ekipte
    if not ok:
        raise PermissionError("Bu çağrıyı görme yetkin yok." if islem is None else "Bu çağrıda işlem yetkin yok.")


def cagri_gorur(con: sqlite3.Connection, k: dict | None, cagri_id: int | None) -> bool:
    """Kullanıcı bu çağrıyı görebilir mi (cagri_denetle'nin evet/hayır hâli; çağrısız kayıt için None verilir)."""
    if not k or k["rol"] == Y:
        return True
    if not cagri_id:
        return False
    try:
        cagri_denetle(con, k, cagri_id)
        return True
    except PermissionError:
        return False


def otomasyona_suz(con: sqlite3.Connection, k: dict | None, satirlar: list[dict]) -> list[dict]:
    """Otomasyon çalışması, Teams mesajı ya da toplu arıza satırları: lider ve uzman yalnız görebildiği çağrıya bağlı
    olanları alır (18 Aralık kuralı: lider kendi ekibi). Çağrısız satır (işe giriş/çıkış paketi) yöneticinindir.
    Ön test (18 Aralık 2026): /api/otomasyon ve MCP otomasyon_durumu süzülmüyordu; lider başka ekibin talep edenine
    giden mesajı adı ve metniyle okuyordu."""
    if not k or k["rol"] == Y:
        return satirlar
    return [s for s in satirlar if cagri_gorur(con, k, s.get("cagri_id"))]


def bolum_sefi(con: sqlite3.Connection, birim: str | None) -> dict | None:
    """Bölümün şefi: o bölüm için açılmış, bölüm şefi işaretli, açık çağrı açan hesabı (kurumda demo dışı olan önce)."""
    if not birim:
        return None
    r = con.execute("SELECT id, ad, kullanici_adi FROM kullanici WHERE rol='talep' AND bolum_sefi=1 AND aktif=1 "
                    "AND acan_birim=? ORDER BY demo, id LIMIT 1", (birim,)).fetchone()
    return dict(r) if r else None


# Sistem yöneticisinin onayı verdiği iki durum (kullanıcının kararı, 18 Aralık 2026). Öteki durumlarda onayı yalnız
# çağrıyı açanın bölüm şefi verir; BT lideri hiçbir durumda onay vermez.
YONETICI_ONAYI = {"sef_kendi": "bölüm şefinin kendi talebi", "sef_yok": "bölümde şef hesabı yok"}


def onay_durumu(con: sqlite3.Connection, cagri_id: int | None) -> str | None:
    """Onayı kim verir: "sef" (bölüm şefi), "sef_kendi" (talebi şef açtı: sistem yöneticisi), "sef_yok" (bölümde açık
    şef hesabı yok: sistem yöneticisi). Her seferinde hesaplanır: şef hesabı sonradan açılınca bekleyen onay ona düşer."""
    c = con.execute("SELECT acan_birim, acan_kullanici_id, acan_kisi FROM cagri WHERE id=?", (cagri_id or -1,)).fetchone()
    if not c:
        return None
    sefler = [dict(r) for r in con.execute(
        "SELECT id, ad, acan_birim FROM kullanici WHERE rol='talep' AND bolum_sefi=1 AND aktif=1 AND acan_birim=?",
        (c["acan_birim"] or "",))]
    if any(_sahibi_mi(s, c, ad_eslesmesi_acik(con)) for s in sefler):
        return "sef_kendi"
    return "sef" if sefler else "sef_yok"


def onay_notu(durum: str | None, cevap: str) -> str | None:
    """Yönetici onayının geçmişe ve onay kartına yazılan notu ("Yönetici onayladı: bölüm şefinin kendi talebi")."""
    evet = cevap == "Onayla"
    if durum == "sef_kendi":
        return __('Yönetici onayladı: bölüm şefinin kendi talebi') if evet else __('Yönetici reddetti: bölüm şefinin kendi talebi')
    if durum == "sef_yok":
        return __('Yönetici onayladı: bölümde şef hesabı yok') if evet else __('Yönetici reddetti: bölümde şef hesabı yok')
    return None


def _onay_denetle(con: sqlite3.Connection, k: dict, cagri_id: int | None) -> str:
    """Birim yöneticisi onayı (yazılım ve yetki talebi) çağrıyı açanın bölüm şefi hesabından verilir. Yalnız iki durumda
    sistem yöneticisi verir: şefin kendi talebi ve bölümde şef hesabı olmaması (kullanıcının kararı, 18 Aralık 2026).
    BT lideri hiçbir durumda onay vermez; kimse kendi talebini onaylamaz. Onay durumunu döndürür."""
    c = con.execute("SELECT acan_birim, acan_kullanici_id, acan_kisi FROM cagri WHERE id=?", (cagri_id or -1,)).fetchone()
    if not c:
        raise PermissionError(__('Bu mesaja cevap verme yetkin yok.'))
    durum = onay_durumu(con, cagri_id)
    if _sahibi_mi(k, c, ad_eslesmesi_acik(con)):
        raise PermissionError(__('Kendi talebini onaylayamazsın; onayı sistem yöneticisi verir.') if durum == "sef_kendi"
                              else __('Kendi talebini onaylayamazsın.'))
    if durum in YONETICI_ONAYI:
        if k["rol"] == Y:
            return durum
        raise PermissionError(__('Bu talebi {0} bölüm şefi kendisi açtı; onayı sistem yöneticisi verir.', [c["acan_birim"]])
                              if durum == "sef_kendi" else
                              __('Bu onayı {0} bölüm şefi verir; bölümde şef hesabı yok, onayı sistem yöneticisi verir.',
                                 [c["acan_birim"]]))
    if k.get("bolum_sefi") and k["rol"] == T and k.get("acan_birim") == c["acan_birim"]:
        return durum
    sef = bolum_sefi(con, c["acan_birim"])
    raise PermissionError(__('Bu onayı {0} bölüm şefi verir ({1}).', [c["acan_birim"], sef["ad"] if sef else "-"]))


def yonetici_onay_notu(con: sqlite3.Connection, k: dict | None, mesaj_id: int, cevap: str) -> str | None:
    """Sistem yöneticisi bir onay kartını cevaplıyorsa hangi durumda (geçmişe yazılacak not); değilse None."""
    if not k or k["rol"] != Y:
        return None
    m = con.execute("SELECT tur, cagri_id FROM mesaj WHERE id=?", (mesaj_id,)).fetchone()
    if not m or m["tur"] != "onay":
        return None
    return onay_notu(onay_durumu(con, m["cagri_id"]), (cevap or "").strip())


def onay_bekleyenler(con: sqlite3.Connection, k: dict | None, limit: int = 50) -> list[dict]:
    """Cevap bekleyen onay kartlarından bu kişinin verebilecekleri. Bölüm şefi: bölümünün "sef" durumundakiler.
    Sistem yöneticisi: "sef_kendi" ve "sef_yok" durumundakiler. Her satırda onaylayan.durum ve neden vardır."""
    if not k:
        return []
    if k["rol"] == T and k.get("bolum_sefi"):
        satir = con.execute("SELECT m.* FROM mesaj m JOIN cagri c ON c.id=m.cagri_id WHERE m.tur='onay' AND m.cevap IS NULL "
                            "AND c.acan_birim=? ORDER BY m.id DESC LIMIT 200", (k.get("acan_birim") or "",))
        istenen = {"sef"}
    elif k["rol"] == Y:
        satir = con.execute("SELECT m.* FROM mesaj m WHERE m.tur='onay' AND m.cevap IS NULL AND m.cagri_id IS NOT NULL "
                            "ORDER BY m.id DESC LIMIT 500")
        istenen = set(YONETICI_ONAYI)
    else:
        return []
    sonuc = []
    for r in satir:
        m = dict(r)
        if onay_durumu(con, m["cagri_id"]) not in istenen or not mesaj_cevaplayabilir(con, k, m["id"]):
            continue
        m["secenekler"] = json.loads(m["secenekler"])
        sonuc.append(m)
        if len(sonuc) >= limit:
            break
    mesajlari_isaretle(con, k, sonuc)
    for m in sonuc:
        d = m["onaylayan"]["durum"]
        m["neden"] = (__('bölüm şefinin kendi talebi') if d == "sef_kendi" else
                      __('bölümde şef hesabı yok') if d == "sef_yok" else None)
    return sonuc


def mesaj_denetle(con: sqlite3.Connection, k: dict, mesaj_id: int) -> None:
    m = con.execute("SELECT m.kime, m.rol, m.tur, m.cagri_id FROM mesaj m WHERE m.id=?", (mesaj_id,)).fetchone()
    if not m:
        return
    if m["tur"] == "onay":
        _onay_denetle(con, k, m["cagri_id"])
        return
    if k["rol"] == Y:
        return
    if m["rol"] == "talep_eden":
        # Talep edene giden soru ya da "çözüldü mü?" teyidi: yalnız çağrıyı açan cevaplar.
        # Ada göre eşleşme yok (ön test, 18 Aralık 2026): aynı adlı iki çalışan birbirinin mesajını cevaplayabilirdi.
        # Talep edene giden her mesaj bir çağrıya bağlıdır (otomasyon, soru, teyit); çağrısız olanı yalnız yönetici cevaplar.
        if m["cagri_id"] and k["rol"] == T:
            cagri_denetle(con, k, m["cagri_id"])
            return
    elif m["rol"] == "yonetici" and k["rol"] == L:
        # Onay dışındaki yönetici mesajı bir çağrıya bağlıdır: lider yalnız kendi ekibinin çağrısında cevap verir.
        if m["cagri_id"]:
            cagri_denetle(con, k, m["cagri_id"], "islem")
        return
    raise PermissionError("Bu mesaja cevap verme yetkin yok.")


def mesaj_cevaplayabilir(con: sqlite3.Connection, k: dict | None, mesaj_id: int) -> bool:
    if not k:
        return True
    try:
        mesaj_denetle(con, k, mesaj_id)
        return True
    except PermissionError:
        return False


def mesajlari_isaretle(con: sqlite3.Connection, k: dict | None, mesajlar: list[dict]) -> list[dict]:
    """Ekran cevap düğmesini yalnız cevap verebilecek kişiye gösterir; onay kartına onayı kimin vereceği yazılır."""
    for m in mesajlar:
        if m.get("cevap") is None and m.get("tur") != "bilgi":
            m["cevaplayabilir"] = mesaj_cevaplayabilir(con, k, m["id"])
            if m.get("tur") == "onay" and m.get("cagri_id"):
                c = con.execute("SELECT acan_birim FROM cagri WHERE id=?", (m["cagri_id"],)).fetchone()
                sef = bolum_sefi(con, c["acan_birim"]) if c else None
                m["onaylayan"] = dict(birim=c["acan_birim"] if c else None, ad=sef["ad"] if sef else None,
                                      durum=onay_durumu(con, m["cagri_id"]))
    return mesajlar


def konu_denetle(con: sqlite3.Connection, k: dict, kategori_id: int) -> None:
    """Lider yalnız kendi ekibinin konularında eğitim süresini değiştirir (kullanıcının kararı, 18 Aralık 2026)."""
    if k["rol"] == Y:
        return
    r = con.execute("SELECT birim_id FROM kategori WHERE id=?", (kategori_id,)).fetchone()
    if not r:
        return   # uç "Konu bulunamadı" der
    if not (k["rol"] == L and r["birim_id"] == k.get("ekip")):
        raise PermissionError(__('Bu konu senin ekibinin değil; süresini konunun ekip lideri değiştirir.'))


# ------------------------------------------------------------------ uzman: başka ekiplerin eski çağrıları
# Uzman başka ekiplerin eski çağrılarında (eğitim içeriği, cihaz geçmişi, nasıl çözüldü) çağrı metni ve çözen yerine
# yalnız çözüm adımlarını görür; kendi ekibinde değişmez (kullanıcının kararı, 18 Aralık 2026).

def ekip_disi_cagrilar(con: sqlite3.Connection, k: dict | None, idler) -> set[int]:
    idler = [i for i in idler if isinstance(i, int)]
    if not k or k["rol"] != U or not idler:
        return set()
    soru = ",".join("?" * len(idler))
    return {r[0] for r in con.execute(
        f"SELECT c.id FROM cagri c JOIN kategori k ON k.id=c.kategori_id WHERE c.id IN ({soru}) "
        "AND (k.birim_id IS NOT ? OR ?=-1)", [*idler, k.get("ekip") or -1, k.get("ekip") or -1])}


def _ekip_adlari(con: sqlite3.Connection, k: dict) -> set[str]:
    return {r[0] for r in con.execute("SELECT ad FROM kisi WHERE birim_id=?", (k.get("ekip") or -1,))}


def eski_cagrilari_suz(con: sqlite3.Connection, k: dict | None, satirlar: list[dict], id_alani: str = "id",
                       metin_alanlari=("metin", "belirti"), kisi_alanlari=("cozen", "acan_kisi")) -> list[dict]:
    disarida = ekip_disi_cagrilar(con, k, [s.get(id_alani) for s in satirlar])
    if not disarida:
        return satirlar
    sonuc = []
    for s in satirlar:
        if s.get(id_alani) in disarida:
            s = {a: v for a, v in s.items() if a not in (*metin_alanlari, *kisi_alanlari, id_alani)}
            s["baska_ekip"] = True
        sonuc.append(s)
    return sonuc


def yolu_suz(con: sqlite3.Connection, k: dict | None, yol: dict | None) -> dict | None:
    """usta.yol_goster sonucu: benzer çağrılar ve çözüm yolları (yolun örnek metni ve çözenleri)."""
    if not yol or not k or k["rol"] != U:
        return yol
    yol = dict(yol, cagrilar=eski_cagrilari_suz(con, k, list(yol.get("cagrilar") or [])))
    disarida = ekip_disi_cagrilar(con, k, [g.get("ornek_id") for g in yol.get("yollar") or []])
    adlar = _ekip_adlari(con, k)
    yol["yollar"] = [dict({a: v for a, v in g.items() if not (a == "ornek" and g.get("ornek_id") in disarida)},
                          kisiler=[x for x in g.get("kisiler") or [] if x in adlar])
                     for g in yol.get("yollar") or []]
    return yol


def kisi_denetle(con: sqlite3.Connection, k: dict, kisi_id: int) -> None:
    if k["rol"] == Y:
        return
    if k["rol"] == U and k.get("kisi_id") == kisi_id:
        return
    if k["rol"] == L:
        r = con.execute("SELECT birim_id, lokasyon_id FROM kisi WHERE id=?", (kisi_id,)).fetchone()
        if not r or (r["birim_id"] == k.get("ekip") and
                     (not k.get("lokasyon_id") or r["lokasyon_id"] in (None, k["lokasyon_id"]))):
            return
    raise PermissionError("Bu kişinin kaydını görme yetkin yok.")


def ekibe_suz(veri, ekip: int, kisiler: set[int]):
    """Lider yalnız kendi ekibini görür: birim_id ya da kisi_id taşıyan satırlardan başka ekibe ait olanlar çıkar.
    Toplamlar (ör. şirket geneli çağrı sayısı) yerinde kalır; kişi ve konu satırları süzülür."""
    if isinstance(veri, list):
        return [ekibe_suz(x, ekip, kisiler) for x in veri if not _baska_ekip(x, ekip, kisiler)]
    if isinstance(veri, dict):
        return {a: ekibe_suz(v, ekip, kisiler) for a, v in veri.items()}
    return veri


# Bir satırın kişiye bağlı olduğunu gösteren alanlar (kişi, eğitimde öğreten ve öğrenen, atanan)
KISI_ALANLARI = ("kisi_id", "ogreten_id", "ogrenen_id", "atanan_kisi_id")


def _baska_ekip(x, ekip: int, kisiler: set[int]) -> bool:
    if not isinstance(x, dict):
        return False
    kimler = [x[a] for a in KISI_ALANLARI if isinstance(x.get(a), int)]
    if kimler:
        return not any(i in kisiler for i in kimler)
    if isinstance(x.get("birim_id"), int):
        return x["birim_id"] != ekip
    return False


def ekip_kisileri(con: sqlite3.Connection, k: dict) -> set[int]:
    """Liderin ekibi: biriminin (ve deposu verildiyse o deponun) kişileri."""
    if k.get("lokasyon_id"):
        q = con.execute("SELECT id FROM kisi WHERE birim_id=? AND (lokasyon_id IS NULL OR lokasyon_id=?)",
                        (k.get("ekip") or -1, k["lokasyon_id"]))
    else:
        q = con.execute("SELECT id FROM kisi WHERE birim_id=?", (k.get("ekip") or -1,))
    return {r[0] for r in q}


def lider_suz(con: sqlite3.Connection, k: dict | None, sonuc):
    if not k or k["rol"] != L:
        return sonuc
    return ekibe_suz(sonuc, k.get("ekip") or -1, ekip_kisileri(con, k))


def lidere_suz(con_al, kilit):
    """Uç dönüşünü liderin ekibine süzen sarmalayıcı. con_al: o anki bağlantıyı veren işlev. kilit: süzgeç de bağlantıyı
    okur; uç kendi kilidini bırakınca kilitsiz okuyordu ve eş zamanlı isteklerde lider ekranı ara sıra 500 veriyordu
    (hoyrat testi, 22 Aralık 2026)."""
    def sar(f):
        @functools.wraps(f)
        def ic(*a, **kw):
            sonuc = f(*a, **kw)
            with kilit:
                return lider_suz(con_al(), kim(), sonuc)
        return ic
    return sar


# ------------------------------------------------------------------ eski çağrıları hesaplara bağlama

def eslestirme_listesi(con: sqlite3.Connection) -> dict:
    """Hesaba bağlanmamış eski çağrılar (ad + bölüm grupları) ve bağlanabilecek çağrı açan hesapları. Öneri: aynı adlı
    ve aynı bölümlü (ya da bölümsüz) tek hesap varsa o; birden çok ya da hiç yoksa yönetici seçer."""
    hesaplar = [dict(r) for r in con.execute(
        "SELECT id, ad, kullanici_adi, acan_birim FROM kullanici WHERE rol='talep' AND aktif=1 ORDER BY ad, id")]
    gruplar = []
    for r in con.execute("SELECT acan_kisi AS ad, acan_birim AS birim, COUNT(*) AS sayi, MAX(acilis) AS son FROM cagri "
                         "WHERE acan_kullanici_id IS NULL AND COALESCE(acan_kisi,'')<>'' GROUP BY 1, 2 "
                         "ORDER BY 3 DESC, 1 LIMIT 500"):
        aday = [h for h in hesaplar if h["ad"] == r["ad"] and (not h["acan_birim"] or h["acan_birim"] == r["birim"])]
        gruplar.append(dict(r, oneri_id=aday[0]["id"] if len(aday) == 1 else None, aday_sayisi=len(aday)))
    return dict(ad_eslesmesi=ad_eslesmesi_acik(con), gruplar=gruplar, hesaplar=hesaplar)


def eslestir(con: sqlite3.Connection, yapan: str, eslesmeler: list[dict]) -> int:
    """Seçilen grupları hesaba bağlar (yalnız henüz bağlanmamış çağrılar); her bağlama yetki geçmişine yazılır."""
    toplam = 0
    for e in eslesmeler:
        h = con.execute("SELECT id, kullanici_adi FROM kullanici WHERE id=? AND rol='talep' AND aktif=1",
                        (e["kullanici_id"],)).fetchone()
        if not h:
            raise ValueError(__('Eski çağrılar yalnız açık bir çağrı açan hesabına bağlanır.'))
        n = con.execute("UPDATE cagri SET acan_kullanici_id=? WHERE acan_kullanici_id IS NULL AND acan_kisi=? "
                        "AND COALESCE(acan_birim,'')=COALESCE(?,'')", (h["id"], e["ad"], e.get("birim"))).rowcount
        if n:
            kayit(con, yapan, h["kullanici_adi"], "eslestirme", f"{n} eski çağrı: {e['ad']} · {e.get('birim') or '-'}")
            toplam += n
    con.commit()
    return toplam


def ad_eslesmesini_kapat(con: sqlite3.Connection, yapan: str) -> int:
    """Ad eşleşmesini kapatır; bağlanmadan kalan eski çağrı sayısını döner (onlar yalnız ekip ve yöneticiye görünür)."""
    from .db import meta_yaz
    kalan = con.execute("SELECT COUNT(*) FROM cagri WHERE acan_kullanici_id IS NULL AND COALESCE(acan_kisi,'')<>''"
                        ).fetchone()[0]
    meta_yaz(con, "ad_eslesmesi", "kapali")
    kayit(con, yapan, "-", "ad_eslesmesi_kapandi", f"bağlanmadan kalan eski çağrı: {kalan}")
    con.commit()
    return kalan


def kayit(con: sqlite3.Connection, yapan: str, hedef: str, islem: str, ayrinti: str = "") -> None:
    """Yetki değişikliğini kayda yazar (yalnız ekler; düzenleme ve silme yok)."""
    from datetime import datetime
    con.execute("INSERT INTO yetki_kaydi(zaman, yapan, hedef, islem, ayrinti) VALUES(?,?,?,?,?)",
                (datetime.now().isoformat(timespec="seconds"), yapan or "sistem", hedef, islem, ayrinti[:500]))


ALAN_ADLARI = {"ad": "ad", "rol": "rol", "kisi_id": "kişi", "birim_id": "ekip", "acan_birim": "bölüm", "lokasyon_id": "depo",
               "bolum_sefi": "bölüm şefi"}


def fark(con: sqlite3.Connection, once: dict | None, sonra: dict) -> str:
    """İki hesap hâli arasındaki farkı insan diliyle yazar (adlar numara yerine)."""
    def ad(alan, v):
        if v in (None, ""):
            return "-"
        if alan == "bolum_sefi":
            return "evet" if v else "hayır"
        tablo = {"kisi_id": "kisi", "birim_id": "birim", "lokasyon_id": "lokasyon"}.get(alan)
        if tablo:
            r = con.execute(f"SELECT ad FROM {tablo} WHERE id=?", (v,)).fetchone()
            return r[0] if r else str(v)
        return ROLLER.get(v, str(v)) if alan == "rol" else str(v)
    parca = []
    for alan, etiket in ALAN_ADLARI.items():
        a, b = (once or {}).get(alan), sonra.get(alan)
        if once is None and b in (None, "", 0):
            continue
        if once is None or a != b:
            parca.append(f"{etiket}: {ad(alan, a) + ' → ' if once is not None else ''}{ad(alan, b)}")
    return "; ".join(parca)


def son_yonetici_mi(con: sqlite3.Connection, kullanici_adi: str) -> bool:
    """Bu hesap kurumun son açık (demo olmayan) yöneticisi mi? Kapatılırsa kimse kullanıcı yönetemez."""
    r = con.execute("SELECT COUNT(*) FROM kullanici WHERE rol='yonetici' AND aktif=1 AND demo=0 AND kullanici_adi<>?",
                    (kullanici_adi,)).fetchone()[0]
    ben = con.execute("SELECT 1 FROM kullanici WHERE kullanici_adi=? AND rol='yonetici' AND aktif=1 AND demo=0",
                      (kullanici_adi,)).fetchone()
    return bool(ben) and r == 0


def ayrilan_hesaplari_kapat(con: sqlite3.Connection, kisi_id: int) -> int:
    """Kişi işten ayrılınca ona bağlı hesap kapanır ve açık oturumları düşer. Açtığı çağrılar ve kayıtları kalır."""
    adlar = [r[0] for r in con.execute("SELECT kullanici_adi FROM kullanici WHERE kisi_id=? AND aktif=1", (kisi_id,))]
    for a in adlar:
        kayit(con, "sistem", a, "ayrildi", "kişi işten ayrıldı olarak kaydedildi; hesap kapandı")
    return con.execute("UPDATE kullanici SET aktif=0, oturum_surumu=oturum_surumu+1 WHERE kisi_id=? AND aktif=1",
                       (kisi_id,)).rowcount


# ------------------------------------------------------------------ MCP (Claude bağlantısı)
# Anahtarlı MCP de rol kuralına uyar: her anahtar bir kullanıcıya bağlanır (EMANET_MCP_ANAHTARLARI="ad:anahtar,…"),
# Claude o kişinin göreceği kadarını görür. Araç → web ucunun karşılığı olan roller.
ARAC_ROLLERI: dict[str, set] = {
    "cagri_ac": HEPSI, "cagrilari_listele": HEPSI, "mesaja_cevap_ver": HEPSI,
    "nasil_cozuldu": DESTEK, "cagri_aktar": DESTEK, "cagri_islem": DESTEK, "cagriyi_kapat": DESTEK,
    "cihaz_gecmisi": DESTEK, "egitim_icerigi": DESTEK, "ise_alisma": DESTEK,
    "cagri_olculeri": YONETIM, "model_basarimi": YONETIM, "otomasyon_durumu": YONETIM, "otomasyon_potansiyeli": YONETIM,
    "izin_kontrolu": YONETIM, "devir_dosyasi": YONETIM, "plan_takibi": YONETIM, "risk_seyri": YONETIM,
    "risk_haritasi": YONETIM, "tek_kisiye_kalanlar": YONETIM, "ya_giderse": YONETIM, "egitim_plani_oner": YONETIM,
    "devir_baslat": YONETIM, "devir_durumu": YONETIM, "konu_sureleri": YONETIM, "konu_suresi_ayarla": YONETIM,
    "degisimler": YONETIM, "gecis_kaydet": {Y},
}
MCP_BASLIK = "x-emanet-kim"   # dış kat anahtarı doğrulayınca kullanıcı adını yazar; istemcinin gönderdiği silinir


def mcp_kullanicisi(con: sqlite3.Connection, ad: str) -> dict | None:
    r = con.execute("SELECT id FROM kullanici WHERE kullanici_adi=? AND aktif=1", (ad,)).fetchone()
    return kullanici(con, r["id"]) if r else None


# ------------------------------------------------------------------ demo kullanıcıları

def demo_kullanicilari(con: sqlite3.Connection) -> None:
    """Demo verisine dört rolün kullanıcısını ekler (şifresiz; demo girişinde rol seçilerek girilir).
    Kişiler üretilen veriden seçilir: en çok çağrı açan çalışan, BT Destek'in bir uzmanı ve BT müdürü."""
    con.execute("DELETE FROM kullanici WHERE demo=1")
    acan = con.execute("SELECT acan_kisi, acan_birim FROM cagri WHERE kaynak='usta' AND acan_kisi IS NOT NULL "
                       "GROUP BY 1, 2 ORDER BY COUNT(*) DESC, 1 LIMIT 1").fetchone()
    bt = con.execute("SELECT id FROM birim WHERE ad='BT Destek'").fetchone()
    bt = bt[0] if bt else con.execute("SELECT MIN(id) FROM birim").fetchone()[0]
    uzman = con.execute("SELECT p.id, p.ad FROM kisi p WHERE p.birim_id=? AND p.aktif=1 AND p.koordinator=0 "
                        "ORDER BY (SELECT COUNT(*) FROM cagri c WHERE c.atanan_kisi_id=p.id AND c.durum='acik') DESC, p.id "
                        "LIMIT 1", (bt,)).fetchone()
    lider = con.execute("SELECT id, ad FROM kisi WHERE birim_id=? AND aktif=1 ORDER BY koordinator DESC, id LIMIT 1",
                        (bt,)).fetchone()
    satirlar = [
        ("talep", acan["acan_kisi"] if acan else "Çağrı açan", T, None, None, acan["acan_birim"] if acan else "Depolama"),
        ("uzman", uzman["ad"] if uzman else "Destek uzmanı", U, uzman["id"] if uzman else None, bt, None),
        ("lider", lider["ad"] if lider else "Ekip lideri", L, lider["id"] if lider else None, bt, None),
        ("yonetici", "Sistem yöneticisi", Y, None, None, None),
    ]
    # Bölüm şefi: çağrı açanın bölümünün şefi. Yazılım ve yetki taleplerinin onayı ona gider (kurumdaki akışla aynı).
    from .katalog import BIRIM_YONETICI
    sef_birim = satirlar[0][5]
    satirlar.append(("sef", BIRIM_YONETICI.get(sef_birim, SEF_AD), T, None, None, sef_birim))
    for ka, ad, rol, kisi_id, birim_id, acan_birim in satirlar:
        con.execute("INSERT INTO kullanici(kullanici_adi, ad, rol, kisi_id, birim_id, acan_birim, bolum_sefi, demo) "
                    "VALUES(?,?,?,?,?,?,?,1) ON CONFLICT(kullanici_adi) DO UPDATE SET ad=excluded.ad, rol=excluded.rol, "
                    "kisi_id=excluded.kisi_id, birim_id=excluded.birim_id, acan_birim=excluded.acan_birim, "
                    "bolum_sefi=excluded.bolum_sefi, demo=1",
                    (ka, ad, rol, kisi_id, birim_id, acan_birim, int(ka == "sef")))
    con.commit()


def ilk_yonetici(con: sqlite3.Connection) -> str | None:
    """Kurum kurulumunda hiç yönetici yoksa EMANET_ILK_SIFRE ile 'admin' kullanıcısı açılır."""
    if con.execute("SELECT 1 FROM kullanici WHERE rol='yonetici' AND aktif=1 AND demo=0").fetchone():
        return None
    sifre = os.environ.get("EMANET_ILK_SIFRE", "")
    if len(sifre) < 10:
        return "İlk yönetici yok: .env dosyasında EMANET_ILK_SIFRE (en az 10 karakter) verip yeniden başlatın."
    con.execute("INSERT INTO kullanici(kullanici_adi, ad, rol, sifre, demo) VALUES('admin','Sistem yöneticisi','yonetici',?,0) "
                "ON CONFLICT(kullanici_adi) DO UPDATE SET rol='yonetici', aktif=1, sifre=excluded.sifre, demo=0, "
                "oturum_surumu=oturum_surumu+1", (sifre_ozeti(sifre),))
    kayit(con, "sistem", "admin", "ilk_yonetici", "EMANET_ILK_SIFRE ile açıldı")
    con.commit()
    return None


def _komut() -> None:
    """Sunucuda kurtarma: yönetici şifresini unutursa ya da hesabı kapanırsa.
    python -m emanet.yetki sifre <kullanici_adi>   (Docker: docker compose exec emanet python -m emanet.yetki sifre admin)"""
    import getpass
    import sys
    from .db import baglan
    if len(sys.argv) != 3 or sys.argv[1] != "sifre":
        raise SystemExit("Kullanım: python -m emanet.yetki sifre <kullanici_adi>")
    ad = sys.argv[2].strip().lower()
    s1 = getpass.getpass("Yeni şifre (en az 10 karakter): ")
    if len(s1) < 10 or s1 != getpass.getpass("Yeniden: "):
        raise SystemExit("Şifreler aynı değil ya da 10 karakterden kısa.")
    con = baglan()
    n = con.execute("UPDATE kullanici SET sifre=?, aktif=1, oturum_surumu=oturum_surumu+1 WHERE kullanici_adi=?",
                    (sifre_ozeti(s1), ad)).rowcount
    if n:
        kayit(con, "sistem", ad, "kurtarma", "sunucuda şifre kurtarma komutu; hesap açıldı")
    con.commit()
    raise SystemExit(f"{ad}: şifre değişti, hesap açık." if n else f"{ad} adlı kullanıcı yok.")


if __name__ == "__main__":
    _komut()
