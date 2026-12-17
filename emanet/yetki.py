"""Kim neyi görür, ne yapar (18 Aralık 2026, kullanıcının kararı).

Dört rol:
  talep    Çağrı açan çalışan (BT dışındaki herkes, bölüm şefi dahil). Yalnız kendi açtığı çağrıları görür.
  uzman    Destek uzmanı. Ekibinin (biriminin) kuyruğunu görür, yalnız kendine atanan çağrıda işlem yapar;
           kişiyi değerlendiren ekranları (risk, ölçüler) görmez, yalnız kendi eğitim ilerlemesini görür.
  lider    Ekip lideri (ör. BT müdürü). Kendi ekibinin çağrılarını, risk haritasını, ölçülerini, devir ve
           eğitim planlarını görür ve yönetir.
  yonetici Sistem yöneticisi. Her şeyi görür; kullanıcıları, otomatik çözümleri ve kurulumu değiştirir.

Kural sunucuda uygulanır (menüden gizlemek yetmez: adres ya da istekle yine açılırdı). Listede olmayan /api ucu
yalnız yöneticiye açıktır: yeni bir uç kuralı yazılmadan eklenirse herkese açılmaz, yalnız yöneticiye açılır.
"""
from __future__ import annotations

import contextvars
import functools
import hashlib
import hmac
import os
import re
import secrets
import sqlite3
import time

ROLLER = {"talep": "Çağrı açan", "uzman": "Destek uzmanı", "lider": "Ekip lideri", "yonetici": "Sistem yöneticisi"}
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
    ("POST", r"/api/cagri/\d+/(isleme-al|soru|aktar|kapat)", DESTEK),
    ("POST", r"/api/cagri/\d+/(yeniden-ata|mudur-karari)", YONETIM),
    ("GET", r"/api/kartlar", DESTEK),
    ("GET", r"/api/cihaz/[^/]+", DESTEK),
    ("GET", r"/api/egitim-icerigi/\d+", DESTEK),
    ("GET", r"/api/personel/\d+/alisma", DESTEK),         # uzman yalnız kendisi: kisi_denetle()
    ("GET", r"/api/(ozet|olcumler|risk|risk\.csv|risk/seyri|risk/firsatlar|tek-kisiye-kalanlar|izinler|plan/takip"
            r"|degisim|devir-sureci|devir-sureci/\d+|devir-sureci/\d+/tutanak\.md|devir/\d+|devir/\d+/indir"
            r"|konu-sureleri|egitim-plani/takvim\.csv|kural-onerileri|model|otomasyon|otomasyon/\d+"
            r"|cihazlar/(ozet|tekrarlayan)|tesis-kapsama)", YONETIM),
    ("POST", r"/api/(ya-giderse|egitim-plani|plan/simule|izin/kontrol|izin/kaydet|izin/\d+/sil|kural-onerileri"
             r"|konu-sureleri/\d+|devir-sureci|devir-sureci/\d+(/.*)?)", YONETIM),
    ("GET", r"/api/kullanicilar", {Y}),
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

def sifre_ozeti(sifre: str) -> str:
    tuz = secrets.token_bytes(16)
    h = hashlib.scrypt(sifre.encode(), salt=tuz, n=2 ** 14, r=8, p=1, dklen=32)
    return "scrypt$" + tuz.hex() + "$" + h.hex()


def sifre_dogru(sifre: str, ozet: str | None) -> bool:
    try:
        _, tuz, h = (ozet or "").split("$")
        yeni = hashlib.scrypt(sifre.encode(), salt=bytes.fromhex(tuz), n=2 ** 14, r=8, p=1, dklen=32)
        return hmac.compare_digest(yeni.hex(), h)
    except (ValueError, TypeError):
        return False


def _anahtar(ana: sqlite3.Connection) -> bytes:
    v = os.environ.get("EMANET_OTURUM_ANAHTARI")
    if v:
        return v.encode()
    from .db import meta_al, meta_yaz
    a = meta_al(ana, "oturum_anahtari")
    if not a:
        a = secrets.token_hex(32)
        meta_yaz(ana, "oturum_anahtari", a)
    return a.encode()


def jeton_uret(ana: sqlite3.Connection, k: dict) -> str:
    bitis = int(time.time()) + OMUR_SN
    govde = f"{k['id']}.{bitis}.{k['oturum_surumu']}"
    return govde + "." + hmac.new(_anahtar(ana), govde.encode(), "sha256").hexdigest()


def jeton_coz(ana: sqlite3.Connection, con: sqlite3.Connection, jeton: str) -> dict | None:
    try:
        uid, bitis, surum, imza = jeton.split(".")
        govde = f"{uid}.{bitis}.{surum}"
        if not hmac.compare_digest(imza, hmac.new(_anahtar(ana), govde.encode(), "sha256").hexdigest()):
            return None
        if int(bitis) < time.time():
            return None
        k = kullanici(con, int(uid))
    except (ValueError, sqlite3.Error):
        return None
    # Şifre değişince ya da kullanıcı kapatılınca eski oturumlar geçersiz olur.
    return k if k and k["aktif"] and str(k["oturum_surumu"]) == surum else None


def kullanici(con: sqlite3.Connection, uid: int) -> dict | None:
    r = con.execute(
        "SELECT u.*, p.birim_id AS kisi_birim_id, p.ad AS kisi_ad FROM kullanici u "
        "LEFT JOIN kisi p ON p.id=u.kisi_id WHERE u.id=?", (uid,)).fetchone()
    if not r:
        return None
    k = dict(r)
    k.pop("sifre", None)
    # Ekip: uzmanın ve liderin birimi (lider için birim_id verilmemişse kişi kaydının birimi)
    k["ekip"] = k.get("birim_id") or k.get("kisi_birim_id")
    return k


def disariya(k: dict) -> dict:
    """Tarayıcıya giden kullanıcı bilgisi."""
    return dict(id=k["id"], ad=k["ad"], rol=k["rol"], rol_ad=ROLLER[k["rol"]], kullanici_adi=k["kullanici_adi"],
                kisi_id=k.get("kisi_id"), ekip=k.get("ekip"), acan_birim=k.get("acan_birim"))


# ------------------------------------------------------------------ satır denetimleri

def _sahibi_mi(k: dict, c) -> bool:
    if c["acan_kullanici_id"] is not None:
        return c["acan_kullanici_id"] == k["id"]
    # Kullanıcı hesabından önce (döküm, eski kayıt) açılmış çağrı: adı ve bölümü tutan çalışanındır.
    return bool(c["acan_kisi"]) and c["acan_kisi"] == k["ad"] and (not k.get("acan_birim") or c["acan_birim"] == k["acan_birim"])


def cagri_kosulu(k: dict) -> tuple[str, list]:
    """Çağrı listesine eklenecek SQL koşulu (c = cagri, k = kategori)."""
    if k["rol"] == T:
        return ("(c.acan_kullanici_id=? OR (c.acan_kullanici_id IS NULL AND c.acan_kisi=?" +
                (" AND c.acan_birim=?" if k.get("acan_birim") else "") + "))",
                [k["id"], k["ad"]] + ([k["acan_birim"]] if k.get("acan_birim") else []))
    if k["rol"] in (U, L):
        return "(k.birim_id=? OR c.atanan_kisi_id=?)", [k.get("ekip") or -1, k.get("kisi_id") or -1]
    return "1=1", []


def cagri_denetle(con: sqlite3.Connection, k: dict, cagri_id: int, islem: str | None = None) -> None:
    """Görme (islem=None) ya da işlem yetkisi yoksa PermissionError. Çağrı yoksa sessiz geçer (uç 404 verir)."""
    c = con.execute("SELECT c.acan_kullanici_id, c.acan_kisi, c.acan_birim, c.atanan_kisi_id, k.birim_id "
                    "FROM cagri c JOIN kategori k ON k.id=c.kategori_id WHERE c.id=?", (cagri_id,)).fetchone()
    if not c or k["rol"] == Y:
        return
    ekipte = c["birim_id"] == k.get("ekip") or (k.get("kisi_id") and c["atanan_kisi_id"] == k["kisi_id"])
    if islem is None:
        ok = _sahibi_mi(k, c) if k["rol"] == T else ekipte
    elif k["rol"] == U:
        ok = bool(k.get("kisi_id")) and c["atanan_kisi_id"] == k["kisi_id"]
    else:
        ok = k["rol"] == L and ekipte
    if not ok:
        raise PermissionError("Bu çağrıyı görme yetkin yok." if islem is None else "Bu çağrıda işlem yetkin yok.")


def mesaj_denetle(con: sqlite3.Connection, k: dict, mesaj_id: int) -> None:
    m = con.execute("SELECT m.kime, m.rol, m.cagri_id FROM mesaj m WHERE m.id=?", (mesaj_id,)).fetchone()
    if not m or k["rol"] == Y:
        return
    if m["rol"] == "talep_eden":
        # Talep edene giden soru ya da "çözüldü mü?" teyidi: yalnız çağrıyı açan cevaplar.
        if m["cagri_id"] and k["rol"] == T:
            cagri_denetle(con, k, m["cagri_id"])
            return
        if k["rol"] == T and m["kime"] == k["ad"]:
            return
    elif m["rol"] == "yonetici" and k["rol"] == L:
        return
    raise PermissionError("Bu mesaja cevap verme yetkin yok.")


def kisi_denetle(con: sqlite3.Connection, k: dict, kisi_id: int) -> None:
    if k["rol"] == Y:
        return
    if k["rol"] == U and k.get("kisi_id") == kisi_id:
        return
    if k["rol"] == L:
        r = con.execute("SELECT birim_id FROM kisi WHERE id=?", (kisi_id,)).fetchone()
        if not r or r["birim_id"] == k.get("ekip"):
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


def _baska_ekip(x, ekip: int, kisiler: set[int]) -> bool:
    if not isinstance(x, dict):
        return False
    if isinstance(x.get("birim_id"), int):
        return x["birim_id"] != ekip
    if isinstance(x.get("kisi_id"), int):
        return x["kisi_id"] not in kisiler
    return False


def lidere_suz(con_al):
    """Uç dönüşünü liderin ekibine süzen sarmalayıcı. con_al: o anki bağlantıyı veren işlev."""
    def sar(f):
        @functools.wraps(f)
        def ic(*a, **kw):
            sonuc = f(*a, **kw)
            k = kim()
            if not k or k["rol"] != L:
                return sonuc
            con = con_al()
            kisiler = {r[0] for r in con.execute("SELECT id FROM kisi WHERE birim_id=?", (k.get("ekip") or -1,))}
            return ekibe_suz(sonuc, k.get("ekip") or -1, kisiler)
        return ic
    return sar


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
    for ka, ad, rol, kisi_id, birim_id, acan_birim in satirlar:
        con.execute("INSERT INTO kullanici(kullanici_adi, ad, rol, kisi_id, birim_id, acan_birim, demo) "
                    "VALUES(?,?,?,?,?,?,1) ON CONFLICT(kullanici_adi) DO UPDATE SET ad=excluded.ad, rol=excluded.rol, "
                    "kisi_id=excluded.kisi_id, birim_id=excluded.birim_id, acan_birim=excluded.acan_birim, demo=1",
                    (ka, ad, rol, kisi_id, birim_id, acan_birim))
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
    con.commit()
    return None
