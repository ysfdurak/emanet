"""Web API. Çekirdek fonksiyonları (usta.py, risk.py) HTTP üzerinden açar.

Çalıştırma:  python -m emanet   (bkz. __main__.py; vekil başlıklarını uvicorn değil gercek_ip.py yorumlar)
"""
from __future__ import annotations
from . import adlar_en
from .katalog import EVREN
from .i18n import __, desen_cevir, dil_ayarla, dil_geri_al, etkin_dil, katalog_yukle

import gzip
import contextlib
import contextvars
import hashlib
import hmac
import json
import logging
import os
import re
import secrets
import sqlite3
import time
from collections import Counter
from collections import OrderedDict, defaultdict, deque
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from http.cookies import SimpleCookie
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, PlainTextResponse, Response
from starlette.concurrency import run_in_threadpool
from pydantic import BaseModel, Field

from . import __version__, degisim, egitim, ice_aktar, katalog, ogrenme, otomasyon, risk, takip, takvim, usta, veri_uret
from . import hizli_json, mcp_sunucu
from .db import DB_YOLU, baglan, meta_al
from .dil import eslesme_anahtari, gorunen
from .gercek_ip import gercek_ip, sinir_anahtari
from .ice_aktarma import IceAktarmaHatasi, tablo_oku, yazma_engeli
from .otomasyon import kucult
from .sutunlar import ISTEK_DILI, atlama_nedeni, hata_metni, okuma_uyarilari
from .vardiya import etiketler as vardiya_etiketleri
from . import devir as devir_surec
from . import cagri_formu, kapi, olcum, yetki, yonlendirme

WEB = Path(__file__).resolve().parent.parent / "web"
if (WEB / "i18n-en.js").exists():
    katalog_yukle(WEB / "i18n-en.js")   # tarayıcıyla aynı İngilizce katalog (sunucu iletileri de __() ile çevrilir)
log = logging.getLogger("emanet")
# Uygulama günlüğü kap çıktısına (docker logs) INFO düzeyinde düşer; uvicorn yalnız kendi günlüklerini ayarlar.
if not log.handlers:
    _h = logging.StreamHandler()
    _h.setFormatter(logging.Formatter("%(asctime)s %(levelname)s emanet: %(message)s"))
    log.addHandler(_h)
    log.setLevel(logging.INFO)
    log.propagate = False

# --- Sınırlar ve ayarlar (ortam değişkenleri) -----------------------------------------------------------
# IP başına dakikada istek. Kurumda (EMANET_ZIYARETCI=0) bütün çalışanlar tek dış IP'den (NAT) gelebilir; demo
# değerleri (40/300) tüm şirket için paylaşılınca çağrı açılışları 429 alırdı. Kurumda 10 katı (4 Aralık 2026).
_KURUM = os.environ.get("EMANET_ZIYARETCI", "1") != "1"
YAZMA_SINIRI = int(os.environ.get("EMANET_ISTEK_SINIRI", "400" if _KURUM else "40"))     # yazma (POST)
OKUMA_SINIRI = int(os.environ.get("EMANET_OKUMA_SINIRI", "3000" if _KURUM else "300"))   # tüm /api istekleri
MCP_SINIRI = 60                                                       # IP başına dakikada MCP isteği
GOVDE_SINIRI = 2_200_000                                              # bayt (genel sınır)
DOKUM_GOVDE_SINIRI = 6_600_000                                        # bayt (yalnız döküm analizi: 6 MB CSV, ~60.000 satır)
# Biçim: "kullanici_adi:anahtar" (Claude o kişinin rolüyle görür) ya da yalnız "anahtar" (eski biçim: yönetici yetkisi).
MCP_ANAHTAR_KIM = [(a.strip().rpartition(":")[2], a.strip().rpartition(":")[0].strip().lower())
                   for a in os.environ.get("EMANET_MCP_ANAHTARLARI", "").split(",")
                   if len(a.strip().rpartition(":")[2]) >= 24]
MCP_ANAHTARLARI = [a for a, _ in MCP_ANAHTAR_KIM]
MCP_ACIK = os.environ.get("EMANET_MCP", "0") == "1"   # varsayılan KAPALI: kurum kurulumu yapay zekâ bağlantısını kendisi açar
# Herkese açık salt okunur MCP (Claude bağlayıcı dizini için demo sunucusunda açılır; kurumda varsayılan KAPALI).
# Açıkken anahtarsız /mcp isteği yalnız okuma araçlarını görür; anahtarlı istek bütün araçları görür.
MCP_HERKESE = MCP_ACIK and os.environ.get("EMANET_MCP_HERKESE", "0") == "1"
ZIYARETCI_ACIK = os.environ.get("EMANET_ZIYARETCI", "1") == "1"
GUVENLI_CEREZ = os.environ.get("EMANET_GUVENLI_CEREZ", "1") == "1"   # yalnız yerel http testinde 0

# Her yanıtta tarayıcı korumaları. HTML sayfası kendi dosyalarından betik ve stil yükler (satır içi betik yok);
# satır içi style="" öznitelikleri için style-src 'unsafe-inline' gerekir (betik çalıştırmaz).
# Ortak ölçüm servisi (olcum.ysfdurak.com): yalnız betik ve olay gönderimi; betik yalnız resmî adreste yüklenir (web/app.js).
CSP_SAYFA = ("default-src 'self'; script-src 'self' https://olcum.ysfdurak.com; style-src 'self' 'unsafe-inline'; img-src 'self' data:; "
             "connect-src 'self' https://olcum.ysfdurak.com; font-src 'self'; object-src 'none'; base-uri 'self'; form-action 'self'; "
             "frame-ancestors 'none'")
BASLIKLAR = [
    (b"x-content-type-options", b"nosniff"),
    (b"strict-transport-security", b"max-age=31536000"),
    (b"referrer-policy", b"strict-origin-when-cross-origin"),
    (b"x-frame-options", b"DENY"),
    (b"cross-origin-opener-policy", b"same-origin"),
    (b"permissions-policy", b"camera=(), microphone=(), geolocation=(), payment=(), usb=()"),
]

ana_con = baglan()
KILIT = mcp_sunucu.KILIT
mcp_sunucu.baglanti_ayarla(ana_con)     # MCP (anahtarla) ortak demo verisiyle çalışır

# --- Etkin bağlantı: istek sırasında ziyaretçinin kendi kopyası, yoksa ortak demo ------------------------
_etkin: contextvars.ContextVar = contextvars.ContextVar("emanet_baglanti")


class _EtkinBaglanti:
    """Uç fonksiyonları `con` adını kullanır; bu nesne her istekte o isteğin veritabanına yönlenir."""
    def __getattr__(self, ad):
        return getattr(_etkin.get(ana_con), ad)


con = _EtkinBaglanti()


# --- Okuma önbelleği (yük testi, Aralık 2026) ---------------------------------------------------------------------
# Özet ve risk ekranları her istekte tüm risk haritasını yeniden hesaplıyordu (özet ~37 ms işlemci). Tüm uçlar tek
# kilitte sıralandığı için 1000 ziyaretçide süreç doyuyordu. Veri değişmedikçe sonuç aynıdır: veritabanı dosyalarının
# (ana + -wal) değişim zamanı ve boyutu, bağlantının kendi yazma sayacı ve günün tarihi aynıysa en çok ONBELLEK_SN
# saniye önceki sonuç döner. Ziyaretçi kopyası yazınca anahtar değişir; kendi değişikliğini hemen görür.
ONBELLEK_SN = 30
_sonuclar: OrderedDict = OrderedDict()


#
# Oturum yazması (giriş, çıkış) önbelleği bozmaz: hiçbir ekran oturum tablosunu okumaz. Ortak gece yük testi, 23-24 Aralık
# 2026: kurum kipinde (herkes tek veritabanına yazar) 1000 kişinin vardiya başı girişi saniyede birkaç kez yazıyordu ve her
# giriş bütün önbelleği boşaltıyordu (özet 4 → 40 ms, risk seyri 3 → 33 ms işlemci). Kurum kaydı demodan iki kat işlemci
# harcadı (%36'ya %18), komşu kipinde ortak makinenin işlemci baskısıyla tek kilitte sıra p95 4 sn'ye çıktı.
# Test: tests/test_onbellek_oturum.py.
_oturum_izi: dict = {}   # yol → (oturum yazmasından önceki dosya imi, sonraki dosya imi, oturum yazmalarının toplam satırı)


def _dosya_imi(yol: str) -> tuple:
    im = []
    for ek in ("", "-wal"):
        try:
            st = os.stat(yol + ek)
            im += [st.st_mtime_ns, st.st_size]
        except OSError:
            im += [0, 0]
    return tuple(im)


def _yol(ham) -> str:
    return ham.execute("PRAGMA database_list").fetchone()[2] or ":memory:"


@contextlib.contextmanager
def _oturum_yazmasi(ham):
    """Yalnız oturum tablosuna (ve oturum anahtarına) yazan işlem: önbellek anahtarı değişmesin diye izi tutulur.
    Arada başka bir yazma olduysa (dosya imi son izle tutmuyor) taban o andaki imdir: o yazma yine önbelleği bozar."""
    yol = _yol(ham)
    once, tc = _dosya_imi(yol), ham.total_changes
    yield
    iz = _oturum_izi.get(yol)
    taban = iz[0] if iz and iz[1] == once else once
    _oturum_izi[yol] = (taban, _dosya_imi(yol), (iz[2] if iz else 0) + ham.total_changes - tc)


def _veri_imi() -> tuple:
    ham = _etkin.get(ana_con)
    yol = _yol(ham)
    dosya = _dosya_imi(yol)
    iz = _oturum_izi.get(yol)
    if iz and dosya == iz[1]:
        dosya = iz[0]   # son yazma yalnız oturumdu: veri, ondan önceki haliyle aynı
    return (yol, id(ham), ham.total_changes - (iz[2] if iz else 0), date.today().isoformat()) + dosya


# Ağır özet ekranları kurumda en çok dakikada bir yeniden hesaplanır (karar: 25 Aralık 2026, C1). Kurumda herkes tek
# veritabanına yazar; vardiya başında saniyede birkaç çağrı açılınca her yazma özeti ve risk haritasını baştan
# hesaplatıyordu (özet ~40 ms işlemci, tek kilitte sıra). Bu ekranlar eğilim gösterir, anlık sayı değil: veri değişse de
# ESKIME_SN saniyeden genç sonuç döner ve yanıt `veri_yasi_sn` taşır ("x sn önce hesaplandı"). Çağrı listesi, çağrı
# detayı ve kişinin kendi işleri bu yoldan geçmez, yazınca hemen görünür. Demo (ziyaretçi kopyası) 0: eskisi gibi.
# Test: tests/test_onbellek_eskime.py.
ESKIME_SN = int(os.environ.get("EMANET_OZET_ESKIME_SN", "60" if _KURUM else "0"))
ESKIYEBILIR = frozenset({"ozet", "risk", "risk_seyri", "firsatlar", "tek_kisi"})
_eski: OrderedDict = OrderedDict()


def _eskimis(ad: str, hesapla, *arg):
    ham = _etkin.get(ana_con)
    anahtar = (ad, arg, _yol(ham), id(ham), date.today().isoformat(), etkin_dil())
    simdi = time.monotonic()
    kayit = _eski.get(anahtar)
    if kayit and simdi - kayit[0] < ESKIME_SN:
        _eski.move_to_end(anahtar)
        sonuc = kayit[1]
        if isinstance(sonuc, dict):
            sonuc = dict(sonuc, veri_yasi_sn=int(simdi - kayit[0]))
        return sonuc
    sonuc = hesapla(*arg)
    _eski[anahtar] = (simdi, sonuc)
    while len(_eski) > 256:
        _eski.popitem(last=False)
    return dict(sonuc, veri_yasi_sn=0) if isinstance(sonuc, dict) else sonuc


def _onbellekli(ad: str, hesapla, *arg):
    if ESKIME_SN > 0 and ad in ESKIYEBILIR:
        return _eskimis(ad, hesapla, *arg)
    anahtar = (ad, arg, _veri_imi(), etkin_dil())   # sonuç metin içerir: dil de anahtarda
    simdi = time.monotonic()
    kayit = _sonuclar.get(anahtar)
    if kayit and simdi - kayit[0] < ONBELLEK_SN:
        _sonuclar.move_to_end(anahtar)
        return kayit[1]
    sonuc = hesapla(*arg)
    _sonuclar[anahtar] = (simdi, sonuc)
    while len(_sonuclar) > 256:
        _sonuclar.popitem(last=False)
    return sonuc


def giris_kipi() -> str:
    """demo: ziyaretçi rol seçerek şifresiz girer (örnek veri). sifre: kurum ya da kendi verisi; kullanıcı adı ve şifre."""
    return "demo" if ZIYARETCI_ACIK and not _KURUM and not yerel_mi() else "sifre"


def yerel_mi() -> bool:
    """Kendi verisiyle kurulmuş (python -m emanet.yerel) veritabanı mı? O zaman demo verisi üretilmez.
    Ana bağlantı yalnız KILIT altında kullanılır: ara katman bunu kilitsiz çağırıyordu, aynı anda başka bir iş parçacığı
    aynı bağlantıda oturum anahtarını okurken sorgular karıştı ve oturumlar düştü (gece yük testi, 19 Aralık 2026)."""
    with KILIT:
        return meta_al(ana_con, "mod") == "yerel"


class Ziyaretciler:
    """Ziyaretçi demosu: her ziyaretçi ilk yazma isteğinde ortak demonun kendine ait bir kopyasını alır
    (çerezle tanınır). Ziyaretçiler birbirinin çağrılarını, notlarını görmez. Okuma istekleri kopya yoksa
    ortak demoya gider (yalnız okunur). Kopyalar 24 saat yaşar, gece sıfırlamasında hepsi silinir;
    en çok EN_FAZLA kopya, IP başına günde GUNLUK_IP yeni kopya."""
    EN_FAZLA = int(os.environ.get("EMANET_ZIYARETCI_EN_FAZLA", "300"))   # yük testinde 2000
    GUNLUK_IP = int(os.environ.get("EMANET_ZIYARETCI_GUNLUK_IP", "20"))   # hoyrat testinde her ekran yeni ziyaretçidir
    OMUR_SN = 24 * 3600
    ACIK_BAGLANTI = 40
    # Sınır doluyken kopya ancak bu kadar süre kullanılmadıysa yer açmak için silinir. Önceden en eski kopya hemen
    # siliniyordu: demoda çalışan ziyaretçinin değişiklikleri, başkası yeni alan açınca sessizce kayboluyordu
    # (Diyalog'daki aynı hata, 24 Aralık 2026). Yer açılamıyorsa yeni ziyaretçi "yoğun" yanıtı alır.
    BOS_BEKLEME_SN = 15 * 60

    def __init__(self, dizin: Path):
        self.dizin = dizin
        self.baglantilar: OrderedDict = OrderedDict()
        # Kullanımdaki bağlantı kapatılmaz (yük testi, Aralık 2026): fazla bağlantı kapatılırken o kopyayı az önce almış,
        # iş parçacığında çalışan isteğin bağlantısı kapanıyordu. baglanti() sayar, birak() bırakır; fazlası boştakilerden kapanır.
        self.kullanan: dict[str, int] = defaultdict(int)
        self.ip_sayac: dict[str, int] = defaultdict(int)
        self.ip_gun = date.today()
        self.son_kullanim: dict[str, float] = {}   # okuma dosyanın değişme zamanını değiştirmez; son istek burada tutulur

    def _yol(self, zid: str) -> Path:
        return self.dizin / f"{zid}.db"

    def var(self, zid: str) -> bool:
        return self._yol(zid).exists()

    def baglanti(self, zid: str):
        """Kopyanın bağlantısı; birak(zid) çağrılana kadar kullanımda sayılır."""
        if zid in self.baglantilar:
            self.baglantilar.move_to_end(zid)
        else:
            self.baglantilar[zid] = baglan(self._yol(zid))
        self.kullanan[zid] += 1
        self.son_kullanim[zid] = time.time()
        self._fazlayi_kapat()
        return self.baglantilar[zid]

    def birak(self, zid: str) -> None:
        if self.kullanan.get(zid, 0) > 1:
            self.kullanan[zid] -= 1
        else:
            self.kullanan.pop(zid, None)
        self._fazlayi_kapat()

    def _fazlayi_kapat(self) -> None:
        for zid in [z for z in self.baglantilar if not self.kullanan.get(z)]:  # en eskiden yeniye
            if len(self.baglantilar) <= self.ACIK_BAGLANTI:
                break
            self.baglantilar.pop(zid).close()

    def olustur(self, zid: str, ip: str) -> str:
        """Döner: "tamam" | "sinir" (bu IP bugün çok kopya açtı) | "dolu" (sınırda ve boşta bekleyen kopya yok)."""
        if date.today() != self.ip_gun:
            self.ip_sayac.clear()
            self.ip_gun = date.today()
        if self.ip_sayac[ip] >= self.GUNLUK_IP:
            return "sinir"
        self.dizin.mkdir(parents=True, exist_ok=True)
        if self._budama() >= self.EN_FAZLA:
            return "dolu"
        self.ip_sayac[ip] += 1
        hedef = sqlite3.connect(self._yol(zid))
        ana_con.backup(hedef)
        hedef.close()
        self.son_kullanim[zid] = time.time()
        return "tamam"

    def sil(self, zid: str) -> bool:
        """Kopyayı siler; kullanımdaysa dokunmaz (False)."""
        if self.kullanan.get(zid):
            return False
        c = self.baglantilar.pop(zid, None)
        if c:
            c.close()
        self._yol(zid).unlink(missing_ok=True)
        self.son_kullanim.pop(zid, None)
        return True

    def _budama(self) -> int:
        """Süresi dolan kopyaları, sınır doluysa en uzun süredir kullanılmayanları (BOS_BEKLEME_SN'den eski) siler.
        Döner: kalan kopya sayısı."""
        simdi = time.time()
        son = lambda p: max(p.stat().st_mtime, self.son_kullanim.get(p.stem, 0))
        dosyalar = sorted(self.dizin.glob("*.db"), key=son)
        kalan = len(dosyalar)
        for p in dosyalar:
            yas = simdi - son(p)
            if yas > self.OMUR_SN or (kalan >= self.EN_FAZLA and yas > self.BOS_BEKLEME_SN):
                if self.sil(p.stem):
                    kalan -= 1
        return kalan

    def temizle(self) -> None:
        for zid in list(self.baglantilar):
            self.sil(zid)
        if self.dizin.exists():
            for p in self.dizin.glob("*.db"):
                if not self.kullanan.get(p.stem):  # süren isteğin kopyası bir sonraki temizlikte gider
                    p.unlink(missing_ok=True)


ziyaretciler = Ziyaretciler(DB_YOLU.parent / "ziyaretci")


def gunluk_kontrol() -> None:
    """Veri yoksa ya da dünden kalmaysa yeniden üretir (gece sıfırlama). Yerel veride hiçbir şey yapmaz.
    Kurum kurulumunda (EMANET_ZIYARETCI=0) dolu veritabanı hiçbir zaman yeniden üretilmez: gece sıfırlaması yalnız
    ziyaretçi demosu içindir, kurumda gün içinde açılan gerçek çağrıları silerdi (Aralık 2026)."""
    with KILIT:
        if _KURUM and meta_al(ana_con, "uretim_tarihi"):
            return
        if not yerel_mi() and (meta_al(ana_con, "uretim_tarihi") != date.today().isoformat()
                               or meta_al(ana_con, "veri_surumu") != str(veri_uret.VERI_SURUMU)):
            onceki = meta_al(ana_con, "uretim_tarihi") or "yok"
            ozet = veri_uret.uret(ana_con)
            kopya = len(list(ziyaretciler.dizin.glob("*.db"))) if ziyaretciler.dizin.exists() else 0
            ziyaretciler.temizle()
            # Pilot ölçütü "gece sıfırlaması her gün çalıştı" bu satırla günlükten doğrulanır:
            #   docker logs emanet 2>&1 | grep "Gece sıfırlaması"
            log.info("Gece sıfırlaması: demo verisi yeniden üretildi (önceki %s → %s, veri sürümü %s, %s çağrı, "
                     "%s ziyaretçi kopyası silindi)", onceki, date.today().isoformat(), veri_uret.VERI_SURUMU,
                     (ozet or {}).get("usta_cagri", "?"), kopya)


mcp_app = None
acik_mcp_app = None
if MCP_ACIK and (MCP_ANAHTARLARI or MCP_HERKESE):
    from mcp.server.transport_security import TransportSecuritySettings
    _guvenlik = TransportSecuritySettings(enable_dns_rebinding_protection=False)   # alan adı denetimini Caddy yapar
    if MCP_ANAHTARLARI:
        mcp_app = mcp_sunucu.sunucu.streamable_http_app(
            streamable_http_path="/mcp", stateless_http=True, json_response=True, max_request_body_size=256 * 1024,
            transport_security=_guvenlik)
    if MCP_HERKESE:
        # İç yol: dış katman anahtarsız /mcp isteğini buraya çevirir; dışarıdan doğrudan çağrılamaz (aşağıda).
        acik_mcp_app = mcp_sunucu.acik_sunucu.streamable_http_app(
            streamable_http_path="/_mcp_acik", stateless_http=True, json_response=True, max_request_body_size=64 * 1024,
            transport_security=_guvenlik)


@contextlib.asynccontextmanager
async def yasam(_: FastAPI):   # olay-dongusu-izinli: açılış, sunucu henüz istek kabul etmiyor
    gunluk_kontrol()
    if giris_kipi() == "sifre":
        with KILIT:
            uyari = yetki.ilk_yonetici(ana_con)
        if uyari:
            log.warning(uyari)
    # Modeli açılışta ısıt: ısıtılmazsa sunucu yeniden başladıktan sonraki ilk ziyaretçi ~3 sn "Yükleniyor…" görür.
    with KILIT:
        try:
            usta.olculer(ana_con)
        except Exception:      # ısıtma başarısızsa ilk istek eskisi gibi kendisi eğitir
            log.exception("Model ısıtılamadı")
    async with contextlib.AsyncExitStack() as yigin:
        if mcp_app is not None:
            await yigin.enter_async_context(mcp_sunucu.sunucu.session_manager.run())
        if acik_mcp_app is not None:
            await yigin.enter_async_context(mcp_sunucu.acik_sunucu.session_manager.run())
        yield


# Belge sayfaları kapalı: Swagger dış CDN'den betik yükler ve şema saldırgana harita olur.
api = FastAPI(title="Emanet + Usta", version=__version__, lifespan=yasam, docs_url=None, redoc_url=None, openapi_url=None)
# Uçlar FastAPI'nin genel kodlayıcısı yerine doğrudan json.dumps ile yanıtlanır (aynı baytlar; işlemci, 31 Aralık 2026)
api.router.route_class = hizli_json.HizliRota
if mcp_app is not None:
    api.router.routes.extend(mcp_app.routes)
if acik_mcp_app is not None:
    api.router.routes.extend(acik_mcp_app.routes)


@api.exception_handler(ValueError)
async def deger_hatasi(_: Request, hata: ValueError):
    # Çekirdekteki kural hataları kullanıcıya yöneliktir ("Bu konu kapandı…"); ayrıntı içermez.
    return JSONResponse({"detail": str(hata)}, status_code=400)


@api.exception_handler(devir_surec.Cakisma)
async def cakisma_hatasi(_: Request, hata: devir_surec.Cakisma):
    return JSONResponse({"detail": str(hata)}, status_code=409)


@api.exception_handler(OverflowError)
async def tasma_hatasi(_: Request, hata: OverflowError):
    # 2^63 ve üstü numara SQLite'a sığmaz (hoyrat test, 18 Aralık 2026: 500 dönüyordu)
    return JSONResponse({"detail": __('Sayı çok büyük.')}, status_code=400)


@api.exception_handler(Exception)
async def beklenmeyen(_: Request, hata: Exception):
    log.exception("Beklenmeyen hata")
    return JSONResponse({"detail": __('İstek işlenemedi.')}, status_code=500)


# --- Dış kat: başlıklar, gövde ve hız sınırı, kaynak denetimi, MCP anahtarı, ziyaretçi seçimi ------------
_pencere: dict[tuple, deque] = defaultdict(deque)
# Hesap yapan ama veri değiştirmeyen POST uçları: ziyaretçi kopyası açtırmaz
SALT_OKUMA_POST = {"/api/oturum", "/api/cagri/oneri", "/api/cagri/onizle", "/api/cagri/oncelik", "/api/ya-giderse", "/api/izin/kontrol", "/api/dokum/analiz"}
_ZID = re.compile(r"^[0-9a-f]{32}$")


def _sinir_asildi(tur: str, ip: str, sinir: int) -> bool:
    k, an = _pencere[(tur, ip)], time.monotonic()
    while k and an - k[0] > 60:
        k.popleft()
    if len(k) >= sinir:
        return True
    k.append(an)
    if len(_pencere) > 50_000:
        _pencere.clear()
    return False


def _pencere_dolu(tur: str, ip: str, sinir: int) -> bool:
    """Saymadan bakar: son 60 sn'de bu IP'den `sinir` kadar kayıt var mı? (Kaydı _say yazar.)"""
    k, an = _pencere[(tur, ip)], time.monotonic()
    while k and an - k[0] > 60:
        k.popleft()
    return len(k) >= sinir


def _say(tur: str, ip: str) -> None:
    _pencere[(tur, ip)].append(time.monotonic())
    if len(_pencere) > 50_000:
        _pencere.clear()


# Hesap başına yanlış şifre: ad → (ilk yanlışın anı, sayı). Süreç içi; yeniden başlatınca sıfırlanır.
HESAP_SINIRI, HESAP_PENCERE_SN = 10, 15 * 60
_hesaplar: dict[str, tuple[float, int]] = {}


def _hesap_kilitli(ad: str) -> bool:
    bas, n = _hesaplar.get(ad, (0.0, 0))
    return n >= HESAP_SINIRI and time.monotonic() - bas <= HESAP_PENCERE_SN


def _hesap_yanlis(ad: str) -> None:
    an = time.monotonic()
    bas, n = _hesaplar.get(ad, (an, 0))
    _hesaplar[ad] = (an, 1) if an - bas > HESAP_PENCERE_SN else (bas, n + 1)
    if len(_hesaplar) > 50_000:
        _hesaplar.clear()


def _ozet(v: str) -> bytes:
    return hashlib.sha256(v.encode()).digest()


_MCP_OZETLERI = [(_ozet(a), kim) for a, kim in MCP_ANAHTAR_KIM]

# Geçici yük testi anahtarı (EMANET_YUK_TESTI_ANAHTARI): yalnız tanımlıyken ve X-Yuk-Testi başlığı tutuyorsa istek hız ve
# günlük kopya sınırlarına girmez (tek IP'den çok kullanıcıyı taklit eden test korumayı değil kapasiteyi ölçsün). Test bitince silinmeli.
_yuk_anahtari = os.environ.get("EMANET_YUK_TESTI_ANAHTARI", "").strip()
if _yuk_anahtari and not re.fullmatch(r"[A-Za-z0-9_-]{32,128}", _yuk_anahtari):
    raise SystemExit("EMANET_YUK_TESTI_ANAHTARI: en az 32 harf/rakam/tire olmalı (üretmek için: openssl rand -hex 32).")
_YUK_OZETI = _ozet(_yuk_anahtari) if _yuk_anahtari else None
if _YUK_OZETI:
    log.warning("UYARI: yük testi anahtarı AÇIK (test bitince .env'den EMANET_YUK_TESTI_ANAHTARI satırını sil)")


def _yuk_testi_mi(basliklar: dict) -> bool:
    v = basliklar.get("x-yuk-testi", "")
    return _YUK_OZETI is not None and bool(v) and hmac.compare_digest(_ozet(v), _YUK_OZETI)


def _mcp_yetkili(basliklar: dict, yol: str) -> str | None:
    """Anahtar doğruysa bağlı kullanıcı adını ("" = eski biçim, yönetici) döner; yanlışsa None."""
    yetki_basligi = basliklar.get("authorization", "")
    sunulan = yetki_basligi[7:].strip() if yetki_basligi.lower().startswith("bearer ") else yol[len("/mcp/"):]
    if not sunulan or not _MCP_OZETLERI:
        return None
    h = _ozet(sunulan)
    bulunan = None
    for a, kim in _MCP_OZETLERI:   # hepsi karşılaştırılır: süre hangi anahtarın tuttuğunu ele vermez
        if hmac.compare_digest(a, h):
            bulunan = kim
    return bulunan


def _oturum(basliklar: dict) -> dict | None:
    """İsteğin kullanıcısı (imzalı oturum çerezinden). Demo testlerinde EMANET_DEMO_VARSAYILAN_ROL çerezsiz isteğe
    o rolün demo kullanıcısını verir; yalnız demo kipinde geçerlidir, kurum ve kendi veri kurulumunda yok sayılır."""
    cerez = SimpleCookie(basliklar.get("cookie", ""))
    if yetki.CEREZ in cerez:
        k = yetki.jeton_coz(ana_con, con, cerez[yetki.CEREZ].value)
        if k:
            return k
    rol = os.environ.get("EMANET_DEMO_VARSAYILAN_ROL", "")
    if rol and giris_kipi() == "demo":
        r = con.execute("SELECT id FROM kullanici WHERE kullanici_adi=? AND demo=1", (rol,)).fetchone()
        return yetki.kullanici(con, r["id"]) if r else None
    return None


def _istek_kimligi(basliklar: dict, sifirlama_denetimi: bool) -> dict | None:
    """İsteğin kullanıcısı; gerekiyorsa önce gece sıfırlaması denetimi. Tek kilit alımı (iş parçacığında çağrılır)."""
    with KILIT:
        if sifirlama_denetimi:
            gunluk_kontrol()
        return _oturum(basliklar)


def _gunluk_ve_yerel() -> bool:
    """Ziyaretçi demosu: gece sıfırlaması denetimi ve yerel veri mi (tek kilit alımı)."""
    with KILIT:
        gunluk_kontrol()
        return yerel_mi()


def _birak(zid: str) -> None:
    with KILIT:
        ziyaretciler.birak(zid)


def _ziyaretci_hazirla(yol: str, zid: str | None, yazma: bool, yuk: bool, ip: str):
    """Ziyaretçi demosunda isteğin kopyasını seçer ya da açar (kilit altında, iş parçacığında).
    Döner: (sonuç, zid, bağlantı, yeni çerez mi). sonuç: "silindi" | "sinir" | "dolu" | "tamam"."""
    with KILIT:
        if yol == "/api/sifirla" and zid:
            ziyaretciler.sil(zid)
            return "silindi", zid, None, False
        if zid and ziyaretciler.var(zid):
            return "tamam", zid, ziyaretciler.baglanti(zid), False
        if yazma:
            zid = zid or secrets.token_hex(16)
            # Yük testinde her kopya ayrı sayılır (IP başına günlük sınır ölçümü bozmasın); toplam sınır yine geçerli.
            durum = ziyaretciler.olustur(zid, f"yuk:{zid}" if yuk else ip)
            if durum != "tamam":
                return durum, zid, None, False
            return "tamam", zid, ziyaretciler.baglanti(zid), True
        return "tamam", zid, None, False


def _oturum_gerekli(yol: str) -> bool:
    # /api/sifirla oturumsuz yalnız ziyaretçi demosunda açıktır (ziyaretçi kendi kopyasını siler). Kurum kurulumunda ziyaretçi
    # kopyası yok: istek ortak veriyi yeniden üretirdi (ön test, 18 Aralık 2026); orada kuralsız uç gibi yalnız yöneticiye açık.
    return yol.startswith("/api/") and (yol not in yetki.ACIK or (yol == "/api/sifirla" and not ZIYARETCI_ACIK))


def _demo_hazirla(basliklar: dict, yol: str, zid: str | None, yazma: bool, yuk: bool, ip: str, oturum_gerekli: bool):
    """Ziyaretçi demosunda isteğin bütün kilitli hazırlığı TEK iş parçacığı geçişinde ve tek kilit alımında: gece
    sıfırlaması denetimi, ziyaretçi kopyasının seçimi ve oturumun çözümü (24 Aralık 2026).

    Eskiden bunlar üç ayrı run_in_threadpool geçişiydi. Her geçiş olay döngüsü ile havuz arasında bir uyandırma ve bir
    kilit alımı demek; işlemci darken (ortak sunucuda komşular yüklüyken) istek başına işlemcinin önemli bir kısmı
    yalnız bu geçişlere gidiyordu. Oturum, isteğin kopyasındaki kullanıcı tablosundan çözülür (eskisi gibi).
    Döner: (yerel veri mi, sonuç, zid, bağlantı, yeni çerez mi, kullanıcı). Test: tests/test_tek_gecis.py."""
    with KILIT:   # RLock: içteki işlevlerin kendi alımı aynı iş parçacığında serbesttir
        if _gunluk_ve_yerel():
            return True, "tamam", zid, None, False, (_oturum(basliklar) if oturum_gerekli else None)
        sonuc, zid, baglanti, yeni = _ziyaretci_hazirla(yol, zid, yazma, yuk, ip)
        kim = None
        if oturum_gerekli and sonuc == "tamam":
            t = _etkin.set(baglanti) if baglanti is not None else None
            try:
                kim = _oturum(basliklar)
            finally:
                if t is not None:
                    _etkin.reset(t)
        return False, sonuc, zid, baglanti, yeni, kim


async def _yanit(send, durum: int, ileti: str, ek=(), **alan):
    govde = json.dumps({"detail": ileti, **alan}, ensure_ascii=False).encode()
    await send({"type": "http.response.start", "status": durum,
                "headers": [(b"content-type", b"application/json; charset=utf-8"), (b"cache-control", b"no-store"),
                            *BASLIKLAR, *ek]})
    await send({"type": "http.response.body", "body": govde})


_ADLAR = adlar_en.AdCevirici(EVREN["kisiler"])


async def app(scope, receive, send):
    """İstek dili (X-Dil başlığı ya da ?lang=en; tarayıcıdaki i18n.js İngilizce kipte başlığı kendisi ekler) bu isteğin
    bütün __() çağrılarında geçerli olur (contextvar: eşzamanlı isteklerin dili karışmaz)."""
    dil = ""
    istek_dili = ""
    if scope["type"] == "http":
        dil = next((v.decode("latin-1") for k, v in scope.get("headers", []) if k.lower() == b"x-dil"), "") or \
            parse_qs(scope.get("query_string", b"").decode("latin-1")).get("lang", [""])[0]
        istek_dili = dil
        # İngilizce demoda kişi adları da İngilizcedir (adlar_en.py); kurumda adlar gerçek kişidir, dokunulmaz.
        if dil.lower().startswith("en") and scope["path"].startswith("/api/") and giris_kipi() == "demo":
            scope, receive, send = adlar_en.sar(scope, receive, send, _ADLAR)
        # Yazma isteği Türkçe çalışır: üretilen metin veritabanına (otomasyon günlüğü, mesaj, kart) Türkçe girer ve
        # her dilde aynı kalır; tarayıcı bu metni __d() ile katalog deseninden çevirir.
        if scope["method"] == "POST" and scope["path"].startswith("/api/") and scope["path"] not in SALT_OKUMA_POST \
                and not scope["path"].endswith("/simule"):
            dil = ""

    istek_jetonu = ISTEK_DILI.set("en" if istek_dili.lower().startswith("en") else None)
    jeton = dil_ayarla(dil)
    try:
        # API kapısı (kapi.py): aynı anda işlenen /api isteği sınırlı, fazlası iş parçacığı tutmadan burada bekler.
        k = kapi.kapi_sec(scope["method"], scope["path"]) if scope["type"] == "http" else None
        if k is None:
            return await _app(scope, receive, send)
        global _havuz_kuruldu
        if not _havuz_kuruldu:
            kapi.havuz_kur()
            _havuz_kuruldu = True
        if not await k.gir():
            log.warning("API kapısı: %s sn sırada bekleyen istek 503 aldı (%s %s, sırada %s)", k.bekleme,
                        scope["method"], scope["path"], k.bekleyen)
            return await _yanit(send, 503, __('Sistem şu an çok yoğun. Birkaç saniye sonra yeniden deneyin.'),
                                [(b"retry-after", b"5")])
        try:
            return await _app(scope, receive, send)
        finally:
            k.cik()
    finally:
        dil_geri_al(jeton)
        ISTEK_DILI.reset(istek_jetonu)


_havuz_kuruldu = False


async def _app(scope, receive, send):
    if scope["type"] != "http":
        return await api(scope, receive, send)
    yol = scope["path"]
    yontem = scope["method"]
    basliklar = {k.decode("latin-1").lower(): v.decode("latin-1") for k, v in scope.get("headers", [])}
    ip = sinir_anahtari(gercek_ip((scope.get("client") or ("", 0))[0], basliklar))   # yalnız sayaçta kullanılır

    # Gövde sınırı (Content-Length'e göre; parçalı gövde kabul edilmez)
    if yontem in ("POST", "PUT", "PATCH"):
        try:
            uzunluk = int(basliklar.get("content-length", "-1"))
        except ValueError:
            uzunluk = -1
        if uzunluk < 0 and "chunked" in basliklar.get("transfer-encoding", ""):
            return await _yanit(send, 411, __('İstek gövdesinin uzunluğu belirtilmeli.'))
        if uzunluk > (DOKUM_GOVDE_SINIRI if yol == "/api/dokum/analiz" else GOVDE_SINIRI):
            return await _yanit(send, 413, __('İstek çok büyük.'))

    ek_baslik: list = []
    token = None
    kullanilan = None  # bu isteğin tuttuğu ziyaretçi kopyası (yanıt bitince bırakılır)
    kimlik_hazir, hazir_kim = False, None
    yuk = _yuk_testi_mi(basliklar)
    if yol == "/mcp" or yol.startswith("/mcp/"):
        if _sinir_asildi("mcp", ip, MCP_SINIRI):
            return await _yanit(send, 429, __('Çok hızlı istek. Bir dakika sonra yeniden deneyin.'), [(b"retry-after", b"60")])
        if mcp_app is None and acik_mcp_app is None:
            return await _yanit(send, 404, __('MCP bu kurulumda kapalı (EMANET_MCP=1 ve EMANET_MCP_ANAHTARLARI gerekli).'))
        # İstemcinin gönderdiği kimlik başlığı hep silinir; yalnız doğrulanmış anahtarın kullanıcısı yazılır
        temiz = [(a, d) for a, d in scope["headers"] if a.lower() != yetki.MCP_BASLIK.encode()]
        kim_adi = _mcp_yetkili(basliklar, yol) if mcp_app is not None else None
        if kim_adi is not None:
            scope = {**scope, "path": "/mcp", "raw_path": b"/mcp",
                     "headers": temiz + [(yetki.MCP_BASLIK.encode(), (kim_adi or "*").encode())]}
        elif acik_mcp_app is not None and yol == "/mcp" and not basliklar.get("authorization") and giris_kipi() == "demo":
            # Herkese açık salt okunur bağlantı yalnız örnek veriyle (demo) çalışır; kurum ya da kendi verisinde kapalıdır.
            scope = {**scope, "headers": temiz}
            # Anahtarsız istek: salt okunur açık sunucu. Yanlış anahtar (başlıkta ya da yolda) 401 alır;
            # anahtarını yanlış yazan kullanıcı sessizce kısıtlı bağlantıya düşmez.
            scope = {**scope, "path": "/_mcp_acik", "raw_path": b"/_mcp_acik", "headers": temiz}
        else:
            return await _yanit(send, 401, __('Geçerli bir MCP erişim anahtarı gerekli.'))
    elif yol == "/_mcp_acik" or yol.startswith("/_mcp_acik/"):
        return await _yanit(send, 404, __('Bulunamadı.'))
    elif yol.startswith("/api/"):
        if not yuk and _sinir_asildi("okuma", ip, OKUMA_SINIRI):
            return await _yanit(send, 429, __('Çok fazla istek. Bir dakika sonra yeniden deneyin.'), [(b"retry-after", b"60")])
        if yontem == "POST":
            # CSRF: tarayıcıdan gelen yazma isteği yalnız bu sitenin sayfasından
            kaynak = basliklar.get("origin")
            if kaynak and urlsplit(kaynak).netloc != basliklar.get("host", ""):
                return await _yanit(send, 403, __('Bu istek başka bir siteden geldi.'))
            if not kaynak and basliklar.get("sec-fetch-site") == "cross-site":
                return await _yanit(send, 403, __('Bu istek başka bir siteden geldi.'))
            # Giriş kendi sınırını taşır (dakikada 20 deneme): yazma sınırını tüketmez
            if not yuk and yol != "/api/oturum" and _sinir_asildi("yazma", ip, YAZMA_SINIRI):
                return await _yanit(send, 429, __('Çok fazla istek. Bir dakika sonra yeniden deneyin.'), [(b"retry-after", b"60")])
        # Ziyaretçi demosu: yazma isteği ziyaretçinin kendi kopyasına gider. Gece sıfırlaması denetimi, kopya seçimi ve
        # oturum tek geçişte (_demo_hazirla).
        yerel = True
        if ZIYARETCI_ACIK:
            cerez = SimpleCookie(basliklar.get("cookie", ""))
            zid = cerez["emanet_z"].value if "emanet_z" in cerez and _ZID.match(cerez["emanet_z"].value) else None
            yazma = yontem == "POST" and yol not in SALT_OKUMA_POST
            yerel, sonuc, zid, baglanti, yeni, hazir_kim = await run_in_threadpool(
                _demo_hazirla, basliklar, yol, zid, yazma, yuk, ip, _oturum_gerekli(yol))
            kimlik_hazir = True
        if not yerel:
            if sonuc == "silindi":
                return await _yanit(send, 200, __('Kendi demo alanın başlangıç hâline döndü.'))
            if sonuc == "sinir":
                return await _yanit(send, 429, __('Bugün bu adresten çok sayıda demo alanı açıldı. Yarın yeniden deneyin.'))
            if sonuc == "dolu":
                return await _yanit(send, 503, __('Demo şu an çok yoğun. Birkaç dakika sonra yeniden deneyin.'))
            if baglanti is not None:
                token = _etkin.set(baglanti)   # bağlam değişkeni olay döngüsünde kurulur (iş parçacığında kurulan buraya dönmez)
                kullanilan = zid
                if yeni:
                    ek_baslik.append((b"set-cookie", (f"emanet_z={zid}; Path=/; Max-Age={Ziyaretciler.OMUR_SN}; HttpOnly; "
                                                      f"SameSite=Lax{'; Secure' if GUVENLI_CEREZ else ''}").encode()))

    # Bu ara katman olay döngüsünde çalışır: burada KILIT beklenmez (gece yük testi, 20 Aralık 2026). Ağır bir uç kilidi
    # tutarken burada beklemek bütün sunucuyu, statik dosyalar dahil, durduruyordu; bağlantılar birikip 503 dönüyordu.
    # Kilit isteyen her iş iş parçacığı havuzunda yapılır; gece sıfırlaması denetimi ve oturum çözümü tek kilit alımında.
    # Test: tests/test_olay_dongusu.py. Tarama kuralı: ysfdurak.com araclar/guvenlik/tara.py → async-kilit.
    kim_jetonu = None
    oturum_gerekli = _oturum_gerekli(yol)
    if yol.startswith("/api/") and not ZIYARETCI_ACIK and not oturum_gerekli:
        await run_in_threadpool(gunluk_kontrol)   # oturumsuz uç (giriş, sağlık): sıfırlama denetimi yine yapılır
    if oturum_gerekli:
        # Demoda oturum, kopya seçimiyle aynı geçişte çözüldü (_demo_hazirla); kurumda burada tek geçişte çözülür
        k = hazir_kim if kimlik_hazir else await run_in_threadpool(_istek_kimligi, basliklar, not ZIYARETCI_ACIK)

        async def reddet(durum: int, ileti: str, **alan):
            if token is not None:
                _etkin.reset(token)
            if kullanilan is not None:
                await run_in_threadpool(_birak, kullanilan)
            return await _yanit(send, durum, ileti, ek_baslik, **alan)

        if k is None:
            return await reddet(401, __('Oturumun kapandı. Yeniden giriş yap.'))
        # Yazma isteği sayfanın açıldığı hesabı X-Hesap ile taşır (1 Ocak 2027): öteki sekmede çıkılıp başka hesapla girilince
        # bu sekme eski adı gösterirken işlemi yeni kişinin adına yazıyordu. Başlıksız istek (eski ekran, betik) eskisi gibi.
        # Her yanıt da oturumdaki hesabı söyler: ekran yalnız gezinirken de uyarır (web/app.js hesapUyarisi).
        ek_baslik.append((b"x-hesap", str(k["id"]).encode()))
        if yontem == "POST" and basliklar.get("x-hesap", str(k["id"])) != str(k["id"]):
            return await reddet(409, __('Bu tarayıcıda başka bir hesaba geçildi; işlem yapılmadı. Sayfayı yenile.'), kod="hesap_degisti")
        if not yetki.izinli(yontem, yol, k["rol"]):
            return await reddet(403, __('Bu ekran ya da işlem senin rolüne açık değil.'))
        # Şifreyi yönetici verdiyse hesap önce kendi şifresini koyar (EM-03): yoksa yönetici herkesin şifresini bilir ve
        # "bunu kim yaptı" kaydı tartışmalı olur. Ekran da sorar ama kural burada uygulanır.
        if k.get("sifre_degistir") and yol != "/api/sifrem":
            return await reddet(403, __('Önce yeni şifreni belirle: şu anki şifreyi yönetici verdi.'))
        kim_jetonu = yetki.ayarla(k)

    async def basliklarla(mesaj):
        if mesaj["type"] == "http.response.start":
            var = {k.lower() for k, _ in mesaj.get("headers", [])}
            ek = [(k, v) for k, v in BASLIKLAR if k not in var]
            tur = dict(mesaj.get("headers", [])).get(b"content-type", b"")
            if tur.startswith(b"text/html") and b"content-security-policy" not in var:
                ek.append((b"content-security-policy", CSP_SAYFA.encode()))
            elif not tur.startswith(b"text/html"):
                ek.append((b"content-security-policy", b"default-src 'none'; frame-ancestors 'none'"))
            if yol.startswith(("/api/", "/mcp")) and b"cache-control" not in var:
                ek.append((b"cache-control", b"no-store"))
            mesaj["headers"] = [*mesaj.get("headers", []), *ek, *ek_baslik]
        await send(mesaj)

    try:
        return await api(scope, receive, basliklarla)
    finally:
        if kim_jetonu is not None:
            yetki.geri_al(kim_jetonu)
        if token is not None:
            _etkin.reset(token)
        if kullanilan is not None:
            await run_in_threadpool(_birak, kullanilan)


# ------------------------------------------------------------------ modeller

class OneriIstek(BaseModel):
    metin: str = Field(min_length=3, max_length=600)
    vardiya: str | None = Field(None, pattern="^(gunduz|aksam|gece)$")
    acan_birim: str = "Depolama"
    alan: str | None = Field(None, pattern="^(donanim|ag|wms|erp|bt)$")
    lokasyon_id: int | None = None


class CagriIstek(BaseModel):
    metin: str = Field(min_length=5, max_length=600)
    acan_birim: str = "Depolama"
    acan_kisi: str | None = Field(None, max_length=80)
    aciliyet: int = Field(2, ge=1, le=3)
    kategori_id: int | None = None
    vardiya: str | None = Field(None, pattern="^(gunduz|aksam|gece)$")
    lokasyon_id: int | None = None
    alan: str | None = Field(None, pattern="^(donanim|ag|wms|erp|bt)$")   # kişinin seçtiği alan (isteğe bağlı)
    # İki aşamalı form: verilirse öncelik bunlardan hesaplanır, 'aciliyet' yok sayılır
    yer: str | None = Field(None, max_length=60)
    cevaplar: dict[str, str] | None = Field(None, max_length=6)
    etki: str | None = Field(None, pattern="^(durdu|yavas|yok)$")
    kapsam: str | None = Field(None, pattern="^(ben|ekip|alan)$")
    sevkiyat: bool = False
    ne_zaman: str | None = Field(None, pattern="^(bugun|hafta|acele_yok)$")
    # Gönderim kimliği (isteğe bağlı): ağ kopup aynı istek yeniden gelirse ikinci çağrı açılmaz, ilki döner (EM-05)
    istemci_id: str | None = Field(None, pattern="^[A-Za-z0-9-]{8,64}$")


class OncelikIstek(BaseModel):
    kategori_id: int
    etki: str | None = Field(None, pattern="^(durdu|yavas|yok)$")
    kapsam: str | None = Field(None, pattern="^(ben|ekip|alan)$")
    sevkiyat: bool = False
    ne_zaman: str | None = Field(None, pattern="^(bugun|hafta|acele_yok)$")


class YenidenAtaIstek(BaseModel):
    kategori_id: int | None = None
    kisi_id: int | None = None
    vardiya: str | None = Field(None, pattern="^(gunduz|aksam|gece)$")
    aciklama: str | None = Field(None, max_length=200)
    gerekce: str | None = Field(None, max_length=200)   # kişi bugün izinliyse zorunlu (olay kaydına girer)


class KapatIstek(BaseModel):
    sure_dk: int | None = Field(None, ge=1, le=10000)
    cozum_notu: str | None = Field(None, max_length=2000)
    karta_donustur: bool = False
    baslik: str | None = Field(None, max_length=120)
    kok_neden: str | None = Field(None, max_length=300)


class IzinIstek(BaseModel):
    kisi_id: int
    baslangic: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}$")
    bitis: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}$")


class CevapIstek(BaseModel):
    cevap: str = Field(min_length=1, max_length=200)


class SenaryoIstek(BaseModel):
    ad: str = Field(max_length=40)


class ReceteIstek(BaseModel):
    kategori_id: int
    not_metni: str = Field(min_length=3, max_length=2000)


class GirisIstek(BaseModel):
    ad: str = Field(min_length=5, max_length=60)
    birim: str
    gorev: str


class CikisIstek(BaseModel):
    ad: str = Field(min_length=3, max_length=60)
    sicil: str | None = Field(None, max_length=20)   # aynı görünen iki etkin hesap varsa hangisi
    hesap_no: int | None = Field(None, ge=1, le=2 ** 62)   # ikisinin sicili de aynıysa hangisi (tanimlar: no)


class DokumIstek(BaseModel):
    csv: str = Field(min_length=10, max_length=6_000_000)


class YaGiderseIstek(BaseModel):
    kisi_id: int
    gun: int = Field(21, ge=1, le=365)
    dakika_maliyeti: float = Field(0, ge=0, le=100000)


class GecisIstek(BaseModel):
    yeni_ad: str = Field(min_length=3, max_length=80)
    tarih: str | None = Field(None, pattern=r"^\d{4}-\d{2}-\d{2}$")
    eski_kategori_id: int | None = None
    birim_id: int | None = None
    anahtar_kisiler: list[int] = Field(default_factory=list, max_length=10)
    aciklama: str = Field("", max_length=300)
    kritiklik: int | None = Field(None, ge=1, le=3)
    anahtar_kelimeler: str = Field("", max_length=300)


class KisiIstek(BaseModel):
    ad: str = Field(min_length=3, max_length=60)
    birim_id: int
    vardiya: str = Field(pattern="^(gunduz|aksam|gece)$")
    rol: str = Field("Destek Uzmanı", max_length=60)
    ise_giris: str | None = Field(None, pattern=r"^\d{4}-\d{2}-\d{2}$")
    beyan_kategoriler: list[int] = Field(default_factory=list, max_length=30)


class AyrilisIstek(BaseModel):
    tarih: str | None = Field(None, pattern=r"^\d{4}-\d{2}-\d{2}$")


class AcikIstek(BaseModel):
    acik: bool


class PlanIstek(BaseModel):
    butce_saat: int = Field(60, ge=0, le=500)
    yontem: str = Field("optimum", pattern="^(optimum|kural)$")
    kaydet: bool = False
    # Takvim ayarları (takvim.py): kişi başı haftalık saat, oturum süresi, günlük oturum, çalışma günü, başlangıç
    haftalik_sinir: float = Field(2.0, ge=0.5, le=40)
    oturum_saat: float = Field(1.0, ge=0.5, le=4)
    gunluk_oturum: int = Field(1, ge=1, le=4)
    calisma_gunu: int = Field(5, ge=5, le=6)
    baslangic: date | None = None
    # Elle değişiklikler: haftaya özel sınır (0 = ötelendi) ve o hafta olmayan kişiler
    hafta_sinir: dict[int, float] = Field(default_factory=dict, max_length=104)
    kisi_yok: list[tuple[int, int]] = Field(default_factory=list, max_length=500)


# ------------------------------------------------------------------ oturum ve kullanıcılar

class OturumIstek(BaseModel):
    islem: str = Field(pattern="^(demo|giris|cikis)$")
    rol: str | None = Field(None, pattern="^(talep|sef|uzman|lider|yonetici)$")   # sef: demoda bölüm şefi
    kullanici_adi: str | None = Field(None, max_length=60)
    sifre: str | None = Field(None, max_length=200)


def _cerezli(govde: dict, jeton: str | None) -> JSONResponse:
    y = JSONResponse(govde)
    if jeton:
        y.set_cookie(yetki.CEREZ, jeton, max_age=yetki.OMUR_SN, httponly=True, samesite="lax", secure=GUVENLI_CEREZ, path="/")
    else:
        y.delete_cookie(yetki.CEREZ, path="/")
    return y


@api.get("/api/oturum")
def oturum_bilgi(request: Request):
    with KILIT:
        k = _oturum({k.lower(): v for k, v in request.headers.items()})
        kip = giris_kipi()
        uyari = yetki.ilk_yonetici(ana_con) if kip == "sifre" else None
        roller = [dict(rol="sef" if r["bolum_sefi"] else r["rol"], ad=r["ad"], acan_birim=r["acan_birim"],
                       rol_ad=yetki.SEF_AD if r["bolum_sefi"] else yetki.ROLLER[r["rol"]]) for r in con.execute(
            "SELECT rol, ad, acan_birim, bolum_sefi FROM kullanici WHERE demo=1 ORDER BY CASE rol WHEN 'talep' THEN 1 "
            "WHEN 'uzman' THEN 3 WHEN 'lider' THEN 4 ELSE 5 END + bolum_sefi")] if kip == "demo" else []
        return dict(kim=yetki.disariya(k) if k else None, kip=kip, roller=roller, uyari=uyari)


@api.post("/api/oturum")
def oturum(i: OturumIstek, request: Request):
    if i.islem == "cikis":
        # Çıkış yalnız bu cihazın oturumunu kapatır (19 Aralık 2026 kullanıcı kararı B): oturum sunucuda tek tek tutulur,
        # çıkış o satırı siler. Kopyalanmış jeton çıkıştan sonra çalışmaz; kişinin öteki cihazları ve aynı demo rolündeki
        # başka ziyaretçiler etkilenmez. (Tur 2'de çıkış oturum sürümünü artırıp bütün cihazları kapatıyordu.)
        cerez = SimpleCookie({a.lower(): d for a, d in request.headers.items()}.get("cookie", ""))
        if yetki.CEREZ in cerez:
            with KILIT:
                with _oturum_yazmasi(ana_con):
                    yetki.oturumu_kapat(ana_con, cerez[yetki.CEREZ].value)
        return _cerezli(dict(kim=None), None)
    ip = sinir_anahtari(gercek_ip(request.client.host if request.client else "", {k.lower(): v for k, v in request.headers.items()}))
    # Kaba kuvvet sınırı yalnız YANLIŞ denemeyi sayar: hesap başına 15 dakikada 10, ağ (IP) başına dakikada 20. Kurumda bütün
    # vardiya aynı dış IP'den (NAT) girer: ağ sınırı dolunca DOĞRU şifre yine girer, yalnız yanlış 429 alır (24 Aralık 2026;
    # Kalkan ve Zimmet'teki 19 Aralık kararıyla aynı, ZIM-05 türdeşi). Ağ kilidindeki yanlışlar da hesap sayacına yazılır,
    # yoksa "429 = yanlış, 200 = doğru" farkı sınırsız tahmin olurdu. Testler: tests/test_giris_siniri.py.
    hesap = (i.kullanici_adi or "").strip().lower() if i.islem == "giris" else None
    if hesap and _hesap_kilitli(hesap):
        raise HTTPException(429, __('Bu hesap için çok fazla yanlış şifre denendi; 15 dakika sonra yeniden dene. Sen denemediysen yöneticiye haber ver.'))
    with KILIT:
        if i.islem == "demo":
            if giris_kipi() != "demo":
                raise HTTPException(400, __('Bu kurulumda kullanıcı adı ve şifreyle girilir.'))
            sef = i.rol == "sef"
            r = con.execute("SELECT id FROM kullanici WHERE demo=1 AND rol=? AND bolum_sefi=?",
                            ("talep" if sef else i.rol or "", int(sef))).fetchone()
        else:
            r = con.execute("SELECT id, sifre FROM kullanici WHERE kullanici_adi=? AND aktif=1 AND sifre IS NOT NULL",
                            ((i.kullanici_adi or "").strip().lower(),)).fetchone()
            r = dict(r) if r else None
    # Şifre özeti (scrypt, ~50-100 ms işlemci) kilit DIŞINDA denetlenir. Kilit altındayken vardiya başında art arda gelen
    # girişler bütün istekleri (ara katman da kilidi bekler) sıraya sokuyordu: kurum yük testinde statik dosyalar bile
    # p95 2 sn oldu (19 Aralık 2026). Test: tests/test_giris_siniri.py.
    if r and i.islem != "demo" and not yetki.sifre_dogru(i.sifre or "", r["sifre"]):
        r = None
    # Özet hesaplanırken eşzamanlı yanlışlar yazılmış olabilir: kilit doğru şifrede de yeniden sorulur
    if hesap and _hesap_kilitli(hesap):
        raise HTTPException(429, __('Bu hesap için çok fazla yanlış şifre denendi; 15 dakika sonra yeniden dene. Sen denemediysen yöneticiye haber ver.'))
    if not r:
        ag_dolu = _pencere_dolu("giris", ip, 20)
        _say("giris", ip)
        if hesap:
            _hesap_yanlis(hesap)
        if ag_dolu:
            raise HTTPException(429, __('Bu ağdan çok fazla yanlış deneme yapıldı. Doğru şifreyle girebilirsin.'))
        raise HTTPException(401, __('Kullanıcı adı ya da şifre yanlış.'))
    with KILIT:
        k = yetki.kullanici(con, r["id"])
        if not k or not k["aktif"]:   # denetim sırasında hesap kapandıysa
            raise HTTPException(401, __('Kullanıcı adı ya da şifre yanlış.'))
        with _oturum_yazmasi(ana_con):
            jeton = yetki.jeton_uret(ana_con, k)
        return _cerezli(dict(kim=yetki.disariya(k)), jeton)


class KullaniciOnceki(BaseModel):
    """Düzenleme ekranının açıldığında gördüğü hesap."""
    ad: str | None = None
    rol: str | None = None
    kisi_id: int | None = None
    birim_id: int | None = None
    acan_birim: str | None = None
    lokasyon_id: int | None = None
    aktif: bool = True
    bolum_sefi: bool = False


# Birlikte değişen alanlar: rolü bir ekranda, ekibi ötekinde değiştiren iki kayıt karışıp kimsenin istemediği yetkiyi vermesin
KULLANICI_ALAN_GRUPLARI = (("ad",), ("aktif",), ("rol", "kisi_id", "birim_id", "acan_birim", "lokasyon_id", "bolum_sefi"))


class KullaniciIstek(BaseModel):
    kullanici_adi: str = Field(min_length=2, max_length=60, pattern=r"^[a-z0-9._-]+$")
    ad: str = Field(min_length=2, max_length=80)
    rol: str = Field(pattern="^(talep|uzman|lider|yonetici)$")
    kisi_id: int | None = None
    birim_id: int | None = None
    acan_birim: str | None = Field(None, max_length=60)
    lokasyon_id: int | None = None
    sifre: str | None = Field(None, min_length=10, max_length=200)
    aktif: bool = True
    bolum_sefi: bool = False   # çağrı açan hesabında: bölümünün yazılım ve yetki taleplerini onaylar
    onceki: KullaniciOnceki | None = None   # düzenlemede: ekranın gördüğü değerler
    yeni: bool = False   # "Kullanıcı ekle" formundan: var olan hesabın üzerine yazılmaz


def _yalniz_degisen(i: KullaniciIstek, simdiki: dict) -> KullaniciIstek:
    """Ekranda dokunulmamış alan hesabın şimdiki değerinde kalır; ikisi de değiştirdiyse 409. Eski sekmeden yapılan ad
    düzeltmesi, arada kapatılan hesabı yeniden açıyor ve rolü geri alıyordu (1 Ocak 2027)."""
    al = {}
    for grup in KULLANICI_ALAN_GRUPLARI:
        ist, gor = [getattr(i, a) for a in grup], [getattr(i.onceki, a) for a in grup]
        var = [bool(simdiki[a]) if a in ("aktif", "bolum_sefi") else simdiki[a] for a in grup]
        if ist == gor:
            al.update(zip(grup, var))
        elif var not in (gor, ist):
            raise HTTPException(409, __('Bu hesabı ekranın açıkken başka biri değiştirdi. Kaydedilmedi; sayfayı yenileyip son hâline bakarak yeniden dene.'))
    return i.model_copy(update=al)


@api.get("/api/kullanicilar")
def kullanicilar():
    with KILIT:
        return [dict(r) for r in con.execute(
            "SELECT u.id, u.kullanici_adi, u.ad, u.rol, u.kisi_id, u.birim_id, u.acan_birim, u.lokasyon_id, u.aktif, u.demo, "
            "u.bolum_sefi, "
            "b.ad AS birim, l.ad AS lokasyon FROM kullanici u LEFT JOIN birim b ON b.id=u.birim_id "
            "LEFT JOIN lokasyon l ON l.id=u.lokasyon_id ORDER BY u.rol, u.ad")]


@api.post("/api/kullanicilar")
def kullanici_kaydet(i: KullaniciIstek):
    """Kullanıcı ekler ya da (aynı kullanıcı adıyla) günceller. Şifre verilmezse eskisi kalır; yenisi eski oturumları kapatır.
    onceki verilirse yalnız ekranda değiştirilen alanlar uygulanır."""
    with KILIT:
        simdiki = con.execute("SELECT * FROM kullanici WHERE kullanici_adi=?", (i.kullanici_adi,)).fetchone()
        if simdiki and i.yeni and not simdiki["demo"]:
            raise HTTPException(409, __('Bu kullanıcı adıyla bir hesap zaten var. Listede Düzenle ile değiştirin.'))
        if simdiki and i.onceki:
            i = _yalniz_degisen(i, dict(simdiki))
        # Adı eskiden görünmez karakterle kaydedilmiş hesap, adına dokunulmadıkça düzenlenir ve kapatılır
        if (not simdiki or i.ad != simdiki["ad"]) and len(gorunen(i.ad)) < 2:
            raise HTTPException(400, __('Ad gerekli'))
        if i.rol in ("uzman", "lider") and not (i.kisi_id or i.birim_id):
            raise HTTPException(400, __('Destek uzmanı ve ekip lideri için kişi kaydı ya da ekip seçin.'))
        if i.rol == "talep" and not i.acan_birim:
            raise HTTPException(400, __('Çağrı açan için bölüm seçin.'))
        if i.kisi_id and not con.execute("SELECT 1 FROM kisi WHERE id=?", (i.kisi_id,)).fetchone():
            raise HTTPException(400, __('Kişi bulunamadı'))
        if i.bolum_sefi and i.rol != "talep":
            raise HTTPException(400, __('Bölüm şefi işareti yalnız çağrı açan hesabında olur (bölümü seçilmiş).'))
        k = yetki.kim()
        var = con.execute("SELECT id, sifre FROM kullanici WHERE kullanici_adi=?", (i.kullanici_adi,)).fetchone()
        if not var and not i.sifre:
            raise HTTPException(400, __('Yeni kullanıcı için en az 10 karakterlik bir şifre verin.'))
        if var and k and var["id"] == k["id"] and (i.rol != "yonetici" or not i.aktif):
            raise HTTPException(400, __('Kendi yöneticiliğini kaldıramazsın; başka bir yönetici yapmalı.'))
        if var and (i.rol != "yonetici" or not i.aktif) and yetki.son_yonetici_mi(con, i.kullanici_adi):
            raise HTTPException(400, __('Son yönetici kapatılamaz; önce başka bir yönetici ekleyin.'))
        if i.lokasyon_id and not con.execute("SELECT 1 FROM lokasyon WHERE id=?", (i.lokasyon_id,)).fetchone():
            raise HTTPException(400, __('Depo bulunamadı'))
        sifre = yetki.sifre_ozeti(i.sifre) if i.sifre else (var["sifre"] if var else None)
        once = dict(con.execute("SELECT * FROM kullanici WHERE kullanici_adi=?", (i.kullanici_adi,)).fetchone() or {}) or None
        con.execute(
            "INSERT INTO kullanici(kullanici_adi, ad, rol, kisi_id, birim_id, acan_birim, lokasyon_id, sifre, aktif, demo, "
            "bolum_sefi) VALUES(?,?,?,?,?,?,?,?,?,0,?) ON CONFLICT(kullanici_adi) DO UPDATE SET ad=excluded.ad, rol=excluded.rol, "
            "kisi_id=excluded.kisi_id, birim_id=excluded.birim_id, acan_birim=excluded.acan_birim, "
            "lokasyon_id=excluded.lokasyon_id, sifre=excluded.sifre, bolum_sefi=excluded.bolum_sefi, "
            "aktif=excluded.aktif, demo=0, oturum_surumu=oturum_surumu + (excluded.sifre IS NOT kullanici.sifre "
            "OR excluded.aktif != kullanici.aktif OR excluded.rol != kullanici.rol)",
            (i.kullanici_adi, i.ad.strip(), i.rol, i.kisi_id, i.birim_id, i.acan_birim,
             i.lokasyon_id if i.rol in ("uzman", "lider") else None, sifre, int(i.aktif), int(i.bolum_sefi)))
        if i.sifre and not (var and k and var["id"] == k["id"]):
            con.execute("UPDATE kullanici SET sifre_degistir=1 WHERE kullanici_adi=?", (i.kullanici_adi,))
        sonra = dict(con.execute("SELECT * FROM kullanici WHERE kullanici_adi=?", (i.kullanici_adi,)).fetchone())
        yapan = (k or {}).get("kullanici_adi") or "sistem"
        if once is None:
            yetki.kayit(con, yapan, i.kullanici_adi, "eklendi", yetki.fark(con, None, sonra))
        else:
            f_ = yetki.fark(con, once, sonra)
            if f_:
                yetki.kayit(con, yapan, i.kullanici_adi, "degisti", f_)
            if once["aktif"] != sonra["aktif"]:
                yetki.kayit(con, yapan, i.kullanici_adi, "acildi" if sonra["aktif"] else "kapatildi")
            if i.sifre:
                yetki.kayit(con, yapan, i.kullanici_adi, "sifre")   # şifrenin kendisi yazılmaz
        con.commit()
        return kullanicilar()


class SifremIstek(BaseModel):
    eski: str = Field(max_length=200)
    yeni: str = Field(min_length=10, max_length=200)


@api.post("/api/sifrem")
def sifrem(i: SifremIstek):
    """Kişi kendi şifresini değiştirir (EM-03, 24 Aralık 2026). Öteki cihazlardaki oturumları kapanır, bu cihaz açık kalır."""
    k = yetki.kim()
    with KILIT:
        r = con.execute("SELECT kullanici_adi, sifre FROM kullanici WHERE id=? AND aktif=1", (k["id"],)).fetchone()
    if not r or not r["sifre"]:
        raise HTTPException(400, __('Bu hesabın şifresi yok (demo).'))
    if _hesap_kilitli(r["kullanici_adi"]):
        raise HTTPException(429, __('Bu hesap için çok fazla yanlış şifre denendi; 15 dakika sonra yeniden dene. Sen denemediysen yöneticiye haber ver.'))
    if not yetki.sifre_dogru(i.eski, r["sifre"]):   # scrypt kilit dışında
        _hesap_yanlis(r["kullanici_adi"])
        raise HTTPException(400, __('Şu anki şifre yanlış.'))
    if i.yeni == i.eski:
        raise HTTPException(400, __('Yeni şifre eskisinden farklı olmalı.'))
    if r["kullanici_adi"] in i.yeni.lower():
        raise HTTPException(400, __('Şifrede kullanıcı adın geçmesin.'))
    ozet = yetki.sifre_ozeti(i.yeni)
    with KILIT:
        con.execute("UPDATE kullanici SET sifre=?, sifre_degistir=0, oturum_surumu=oturum_surumu+1 WHERE id=?", (ozet, k["id"]))
        yetki.kayit(con, r["kullanici_adi"], r["kullanici_adi"], "sifre")
        con.commit()
        yeni = yetki.kullanici(con, k["id"])
        return _cerezli(dict(kim=yetki.disariya(yeni)), yetki.jeton_uret(ana_con, yeni))


TOPLU_EN_COK = 300
_TOPLU_AD = {"kullanici_adi": "kullanici_adi", "kullanici": "kullanici_adi", "username": "kullanici_adi", "user_name": "kullanici_adi",
             "ad_soyad": "ad", "adi_soyadi": "ad", "ad": "ad", "isim": "ad", "name": "ad", "full_name": "ad",
             "bolum": "bolum", "birim": "bolum", "departman": "bolum", "department": "bolum"}


class TopluIstek(BaseModel):
    metin: str = Field(max_length=200_000)
    deneme: bool = False   # yazmadan denetle: kaç hesap açılacak


@api.post("/api/kullanicilar/toplu")
def kullanici_toplu(i: TopluIstek):
    """Çağrı açan hesaplarını listeden açar (EM-03): Kullanıcı adı, Ad soyad, Bölüm. Her hesaba rastgele geçici şifre verilir ve
    yalnız bu yanıtta bir kez döner; kişi ilk girişte kendi şifresini koyar. Hatalı satır varsa hiçbiri açılmaz. Var olan hesaba
    dokunulmaz. Destek uzmanı, lider ve yönetici tek tek açılır: rolü listeyle dağıtmak yanlış yetkiyi topluca verirdi."""
    if not gorunen(i.metin):
        raise HTTPException(400, __('Liste boş.'))
    try:
        t = tablo_oku(i.metin, en_cok_satir=TOPLU_EN_COK + 1)
    except IceAktarmaHatasi as e:
        raise HTTPException(400, hata_metni(e)) from None
    alan: dict[str, int] = {}
    for n, anahtar in enumerate(t["anahtarlar"]):
        if anahtar in _TOPLU_AD:
            alan.setdefault(_TOPLU_AD[anahtar], n)
    if set(alan) != {"kullanici_adi", "ad", "bolum"}:
        raise HTTPException(400, __('İlk satır başlık olmalı: Kullanıcı adı; Ad soyad; Bölüm'))
    if yazma_engeli(t):   # "hatalı satır varsa hiçbiri açılmaz": okuyucunun atladığı ya da şüpheli bulduğu satır da hatadır
        raise HTTPException(400, __('Liste okunurken sorunlu satır bulundu; hiçbir hesap açılmadı. {0}', [" ".join(
            okuma_uyarilari(t, 3) + [__('{0}. satır: {1}', [x["satir"], atlama_nedeni(x["neden"])]) for x in yazma_engeli(t)["satirlar"][:5]])]))
    if len(t["satirlar"]) > TOPLU_EN_COK:
        raise HTTPException(400, __('Bir seferde en çok {0} hesap açılır; listeyi böl.', [TOPLU_EN_COK]))
    bolumler = {kucult(b): b for b in katalog.ACAN_BIRIMLER}
    hatalar, yeni, var, gorulen = [], [], [], set()
    with KILIT:
        kayitli = {r[0] for r in con.execute("SELECT kullanici_adi FROM kullanici")}
    for s in t["satirlar"]:
        h = {a: str(s["hucreler"][n] or "").strip() for a, n in alan.items()}
        ka = h["kullanici_adi"].lower()
        if not re.fullmatch(r"[a-z0-9._-]{2,60}", ka):
            hatalar.append(__("{0}. satır: kullanıcı adı '{1}' geçersiz (küçük harf, rakam, nokta, - ve _; Türkçe harf olmadan)", [s["satir"], h["kullanici_adi"][:40]]))
        elif ka in gorulen:
            hatalar.append(__("{0}. satır: '{1}' listede iki kez var", [s["satir"], ka]))
        elif len(gorunen(h["ad"])) < 2 or len(h["ad"]) > 80:
            hatalar.append(__('{0}. satır: ad soyad 2-80 karakter olmalı', [s["satir"]]))
        elif kucult(h["bolum"]) not in bolumler:
            hatalar.append(__("{0}. satır: '{1}' bölümü yok. Bölümler: {2}", [s["satir"], h["bolum"][:40], ", ".join(katalog.ACAN_BIRIMLER)]))
        elif ka in kayitli:
            var.append(ka)
        else:
            yeni.append((ka, h["ad"], bolumler[kucult(h["bolum"])]))
        gorulen.add(ka)
    if hatalar:
        raise HTTPException(400, __('{0} satır hatalı; hiçbir hesap açılmadı.', [len(hatalar)]) + " " + " · ".join(hatalar[:5]))
    if i.deneme:
        return dict(acilacak=len(yeni), var=var, hesaplar=[])
    sifreler = ["".join(secrets.choice("abcdefghjkmnpqrstuvwxyz23456789") for _ in range(12)) for _ in yeni]
    with ThreadPoolExecutor(max_workers=4) as havuz:   # scrypt kilit dışında; 300 hesap yaklaşık 10 sn
        ozetler = list(havuz.map(yetki.sifre_ozeti, sifreler))
    yapan = (yetki.kim() or {}).get("kullanici_adi") or "sistem"
    acilan = []
    with KILIT:
        for (ka, ad, bolum), sifre, ozet in zip(yeni, sifreler, ozetler):
            if con.execute("INSERT INTO kullanici(kullanici_adi, ad, rol, acan_birim, sifre, sifre_degistir, aktif, demo) "
                           "VALUES(?,?,'talep',?,?,1,1,0) ON CONFLICT(kullanici_adi) DO NOTHING", (ka, ad, bolum, ozet)).rowcount:
                acilan.append(dict(kullanici_adi=ka, ad=ad, bolum=bolum, sifre=sifre))
                yetki.kayit(con, yapan, ka, "eklendi", yetki.fark(con, None, dict(con.execute(
                    "SELECT * FROM kullanici WHERE kullanici_adi=?", (ka,)).fetchone())))
        con.commit()
    return dict(acilacak=len(acilan), var=var, hesaplar=acilan)


@api.get("/api/kullanicilar/gecmis")
def yetki_gecmisi(limit: int = Query(100, ge=1, le=1000)):
    """Yetki değişikliklerinin kaydı (yalnız yönetici; kural yazılmamış uç olduğu için yetki.izinli varsayılanı)."""
    with KILIT:
        return [dict(r) for r in con.execute("SELECT zaman, yapan, hedef, islem, ayrinti FROM yetki_kaydi "
                                             "ORDER BY id DESC LIMIT ?", (limit,))]


class EslesmeIstek(BaseModel):
    ad: str = Field(min_length=1, max_length=200)
    birim: str | None = Field(None, max_length=200)
    kullanici_id: int = Field(ge=1, le=2 ** 62)


class EslestirIstek(BaseModel):
    eslesmeler: list[EslesmeIstek] = Field(min_length=1, max_length=500)


@api.get("/api/eslestir")
def eslestir_listesi():
    """Eski çağrıları hesaplara bağlama ekranı (yalnız yönetici; kural yazılmamış uç: yetki.izinli varsayılanı)."""
    with KILIT:
        return yetki.eslestirme_listesi(con)


@api.post("/api/eslestir")
def eslestir(i: EslestirIstek):
    with KILIT:
        try:
            n = yetki.eslestir(con, (yetki.kim() or {}).get("kullanici_adi") or "sistem",
                               [e.model_dump() for e in i.eslesmeler])
        except ValueError as e:
            raise HTTPException(400, str(e))
        return dict(baglanan=n, **yetki.eslestirme_listesi(con))


@api.post("/api/eslestir/kapat")
def ad_eslesmesini_kapat():
    with KILIT:
        kalan = yetki.ad_eslesmesini_kapat(con, (yetki.kim() or {}).get("kullanici_adi") or "sistem")
        return dict(kalan=kalan, **yetki.eslestirme_listesi(con))


def _kim() -> dict:
    return yetki.kim() or {"rol": "yonetici", "id": 0, "ad": ""}


def _cagri_yetki(cagri_id: int, islem: str | None = None) -> None:
    try:
        yetki.cagri_denetle(con, _kim(), cagri_id, islem)
    except PermissionError as e:
        raise HTTPException(403, __(str(e)))


def _kisi_yetki(kisi_id: int) -> None:
    try:
        yetki.kisi_denetle(con, _kim(), kisi_id)
    except PermissionError as e:
        raise HTTPException(403, __(str(e)))


lidere_suz = yetki.lidere_suz(lambda: con, KILIT)


def _devir_yetki(devir_id: int) -> None:
    r = con.execute("SELECT kisi_id FROM devir WHERE id=?", (devir_id,)).fetchone()
    if r:
        _kisi_yetki(r["kisi_id"])


# ------------------------------------------------------------------ ortak

@api.get("/api/ozet")
@lidere_suz
def ozet():
    k = _kim()
    # Lider "Bugün" ekranında yalnız kendi ekibinin konularını ve kişilerini görür; şirket toplamları (sayılar) kalır.
    # Ön test (18 Aralık 2026): en riskli konular ve dikkat listesi başka ekibin kişisini adıyla değerlendiriyordu.
    ekip = (k.get("ekip") or -1) if k["rol"] == "lider" else None
    with KILIT:
        return _onbellekli("ozet", _ozet_hesapla, ekip, tuple(sorted(yetki.ekip_kisileri(con, k))) if ekip else ())


def _ozet_hesapla(ekip=None, kisiler=()):
    h = risk.risk_haritasi(con)
    hk = [r for r in h if ekip is None or r["birim_id"] == ekip]
    pot = otomasyon.potansiyel(con)
    return dict(surum=__version__, veri_tarihi=meta_al(con, "uretim_tarihi"), usta=usta.olculer(con),
                otomasyon=dict(insansiz_oran=pot["insansiz_oran"], kazanc_saat_ay=pot["kazanc_saat_ay"],
                               recete=len(pot["satirlar"]), **otomasyon.ozet(con)),
                emanet=risk.ozet(h), en_riskli=[dict(ad=r["ad"], puan=r["puan"]) for r in hk[:3]],
                dikkat=takip.dikkat(con, ekip=ekip, kisiler=set(kisiler) if ekip else None))


@api.get("/api/tanimlar")
def tanimlar():
    k = _kim()
    with KILIT:
        # Kullanıcıdan bağımsız kısım önbellekten (her ekran açılışında istenir; yerel ölçümde işlemcinin %10'u buradaydı,
        # 24 Aralık 2026). Kopya üzerinde çalışılır: aşağıdaki kişiye özel alanlar önbelleği bozmasın. Vardiya saniyesinde doğru kalsın diye
        # şimdiki vardiya önbelleğe girmez.
        d = dict(_onbellekli("tanimlar", _tanimlar), simdiki_vardiya=ogrenme.vardiya_bul(__import__("datetime").datetime.now()))
        if d["ornek_metinler"] and k["rol"] != "yonetici":
            # Kendi verisiyle kurulumda örnekler gerçek çağrılardır: herkes yalnız görebildiği çağrılardan örnek alır
            # (ön test, 18 Aralık 2026: çağrı açan herkesin en yeni çağrı metnini görüyordu).
            kosul, arg = yetki.cagri_kosulu(k, yetki.ad_eslesmesi_acik(con))
            d["ornek_metinler"] = [r[0][:90] for r in con.execute(
                "SELECT c.metin FROM cagri c JOIN kategori k ON k.id=c.kategori_id WHERE c.kaynak='usta' AND " + kosul +
                " ORDER BY c.id DESC LIMIT 6", arg)]
    if k["rol"] in ("talep", "uzman"):
        # Kimin izinde olduğu ve kullanıcı hesap listesi yönetim bilgisidir
        d.update(izinliler=[], hesaplar=[], izinli_bugun={})
    else:
        # Müdür kararı seçicisinde "bugün izinli" yazar; seçilirse gerekçe istenir (18 Aralık)
        with KILIT:
            d["izinli_bugun"] = {str(a): b for a, b in usta.izinliler(con, date.today().isoformat()).items()}
            if k["rol"] == yetki.L:
                # Lider yalnız kendi ekibinin izin ve raporunu görür (ek tur, 19 Aralık 2026)
                ekip = yetki.ekip_kisileri(con, k)
                d["izinliler"] = yetki.lider_suz(con, k, d["izinliler"])
                d["izinli_bugun"] = {a: b for a, b in d["izinli_bugun"].items() if int(a) in ekip}
    return d


def _hesap_listesi() -> list[dict]:
    """ikiz: aynı görünen adla birden çok etkin hesap var (çıkışta sicil sorulur). Sicil bu yanıta girmez: herkes okur,
    parola sıfırlamada kimlik sicille doğrulanır."""
    h = [dict(r) for r in con.execute("SELECT rowid AS no, ad, birim, gorev, durum FROM hesap ORDER BY birim, ad")]
    say = Counter(eslesme_anahtari(x["ad"]) for x in h if x["durum"] == "aktif")
    ikiz = lambda x: x["durum"] == "aktif" and say[eslesme_anahtari(x["ad"])] > 1
    return [dict(x, ikiz=True) if ikiz(x) else {a: v for a, v in x.items() if a != "no"} for x in h]


def _tanimlar():
        return dict(
            birimler=[dict(r) for r in con.execute("SELECT * FROM birim ORDER BY id")],
            kisiler=[dict(r) for r in con.execute(
                "SELECT p.id, p.ad, p.rol, p.vardiya, p.birim_id, p.ise_giris, b.ad AS birim FROM kisi p "
                "JOIN birim b ON b.id=p.birim_id WHERE p.aktif=1 ORDER BY b.id, p.ad")],
            kategoriler=[dict(r) for r in con.execute(
                "SELECT k.id, k.kod, k.ad, k.kritiklik, k.aciklama, k.birim_id, k.kaynak, k.acilis, k.alan, b.ad AS birim "
                "FROM kategori k JOIN birim b ON b.id=k.birim_id WHERE k.kaynak='usta' "
                "AND (k.emeklilik IS NULL OR k.emeklilik>?) AND (k.acilis IS NULL OR k.acilis<=?) ORDER BY b.id, k.ad",
                (date.today().isoformat(), date.today().isoformat()))],
            usta_birimleri=[r[0] for r in con.execute(
                "SELECT DISTINCT b.ad FROM birim b JOIN kategori k ON k.birim_id=b.id WHERE k.kaynak='usta'")],
            mod="yerel" if yerel_mi() else "demo",
            # Yerel veride çağrı ekranındaki örnekler kendi çağrılarından gelir (her konudan en yeni biri)
            ornek_metinler=[r[0][:90] for r in con.execute(
                "SELECT c.metin FROM cagri c WHERE c.kaynak='usta' AND c.id IN (SELECT MAX(id) FROM cagri "
                "WHERE kaynak='usta' GROUP BY kategori_id) ORDER BY c.id DESC LIMIT 6")] if yerel_mi() else [],
            hesaplar=_hesap_listesi(),
            gorevler=list(katalog.GOREV_PAKETLERI),
            acan_birimler=katalog.ACAN_BIRIMLER, vardiyalar=vardiya_etiketleri(),
            lokasyonlar=[dict(r) for r in con.execute("SELECT id, ad FROM lokasyon ORDER BY id")],
            alanlar=[dict(kod=k, ad=v[0], aciklama=v[1]) for k, v in katalog.ALANLAR.items()],
            izinliler=risk.tek_kisiye_kalanlar(con, 1)["izinliler"])


# ------------------------------------------------------------------ Usta

@api.post("/api/cagri/oneri")
def cagri_oneri(i: OneriIstek):
    """Çağrı açılmadan önce: konu tahmini, kime gideceği ve geçmişte nasıl çözüldüğü."""
    with KILIT:
        o = usta.kategori_oner(con, i.metin, alan=i.alan)
        if o["soru_gerekli"]:
            return dict(o, atama=None, yol=None)
        ilk = o["oneriler"][0]["kategori_id"]
        a = cagri_formu.alan_bul(o["oneriler"][0]["kod"], None, i.alan)["alan"]
        return _talebe_suz(dict(o, atama=usta.yonlendir(con, ilk, vardiya=i.vardiya, metin=i.metin, acan_birim=i.acan_birim,
                                                        lokasyon_id=i.lokasyon_id, alan=a),
                                yol=usta.yol_goster(con, i.metin, ilk)))


@api.post("/api/cagri/onizle")
def cagri_onizle(i: CagriIstek):
    """Kullanıcı konuyu kendisi seçtiyse: o konuya göre atama ve yol gösterme."""
    if not i.kategori_id:
        raise HTTPException(400, __('Konu seçilmedi'))
    with KILIT:
        kod = (con.execute("SELECT kod FROM kategori WHERE id=?", (i.kategori_id,)).fetchone() or [None])[0]
        a = cagri_formu.alan_bul(kod, i.cevaplar, i.alan, kurallar=yonlendirme.belirti_kurallari(con))
        d = dict(atama=usta.yonlendir(con, i.kategori_id, vardiya=i.vardiya, metin=i.metin, acan_birim=i.acan_birim,
                                         lokasyon_id=i.lokasyon_id, alan=a["alan"]), alan=a,
                    yol=usta.yol_goster(con, i.metin, i.kategori_id))
        return _talebe_suz(d)


def _talebe_suz(d: dict) -> dict:
    """Çağrı açan "kendin dene" adımlarını, onaylı kartları ve kime gideceğini görür; başkalarının çağrı metni, çözen
    kişiler ve modelin kişi sıralaması destek ekibinin iç bilgisidir. Öneri, önizleme ve çağrı açma aynı süzgeçten geçer
    (ön test, 18 Aralık 2026: yalnız önizleme süzülüyordu, öneri ve açma yanıtı başkalarının çağrı metnini veriyordu)."""
    if _kim()["rol"] == "uzman":   # başka ekiplerin eski çağrılarında metin ve çözen yerine çözüm adımları (18 Aralık)
        return dict(d, yol=yetki.yolu_suz(con, _kim(), d.get("yol"))) if d.get("yol") else d
    if _kim()["rol"] != "talep":
        return d
    d = dict(d)
    if d.get("yol"):
        y = d["yol"]
        d["yol"] = dict(yollar=[dict(adimlar=x.get("adimlar"), kac_kez=x.get("kac_kez"))
                                for x in y.get("yollar") or []],
                        kartlar=y.get("kartlar") or [], bakilan=y.get("bakilan"), notsuz=y.get("notsuz"))
    if d.get("atama"):
        d["atama"] = {a: v for a, v in d["atama"].items() if a in ("ad", "birim", "vardiya", "alan")}
    return d


def _oncelik(kategori_id: int, etki, kapsam, sevkiyat, ne_zaman) -> dict:
    k = con.execute("SELECT kod, kritiklik FROM kategori WHERE id=?", (kategori_id,)).fetchone()
    if not k:
        raise HTTPException(404, __('Konu bulunamadı'))
    return cagri_formu.aciliyet_hesapla(etki, kapsam, sevkiyat, k["kritiklik"], k["kod"] in cagri_formu.TALEP_KONULARI,
                                        ne_zaman)


@api.post("/api/cagri")
def cagri_ac(i: CagriIstek):
    with KILIT:
        # Hesap kimliğe girer: başkasının gönderim kimliği onun çağrısını göstermez. KILIT aynı anda gelen kopyaları sıraya koyar.
        gonderim = f"{_kim().get('id') or '-'}:{i.istemci_id}" if i.istemci_id else None
        onceki = con.execute("SELECT id FROM cagri WHERE istemci_id=?", (gonderim,)).fetchone() if gonderim else None
        if onceki:
            return dict(cagri_detay(onceki[0]), tekrar=True)
        aciliyet, ek, iki_asama = i.aciliyet, None, bool(i.etki or i.ne_zaman or i.cevaplar or i.yer)
        alan_notu = None
        if iki_asama:
            if not i.kategori_id:
                raise HTTPException(400, __('Konu seçilmedi'))
            kod = con.execute("SELECT kod FROM kategori WHERE id=?", (i.kategori_id,)).fetchone()
            if not kod:
                raise HTTPException(404, __('Konu bulunamadı'))
            try:
                cevap = cagri_formu.cevaplari_dogrula(kod["kod"], i.cevaplar, con=con)
            except ValueError as e:
                raise HTTPException(400, str(e))
            onc = _oncelik(i.kategori_id, i.etki, i.kapsam, i.sevkiyat, i.ne_zaman)
            aciliyet = onc["seviye"]
            ek = cagri_formu.ek_bilgi_json(kod["kod"], cevap, i.etki, i.kapsam, i.sevkiyat, i.ne_zaman, onc)
            cihaz = cevap.get("cihaz")
            ab = cagri_formu.alan_bul(kod["kod"], cevap, i.alan, kurallar=yonlendirme.belirti_kurallari(con))
            alan = ab["alan"]
            if ab["secilenle_farkli"]:
                alan_notu = (__('Sistem alanı cevaba göre {0} yerine {1} yaptı (belirti: {2})', [katalog.ALANLAR[i.alan][0], katalog.ALANLAR[alan][0], cevap.get('belirti', '-')]))
            yer = i.yer or ((cagri_formu.cihaz_kaydi(con, cihaz) or {}).get("yer"))   # envanterdeki yer
        else:
            cihaz, yer, alan = None, i.yer, i.alan
        if i.lokasyon_id and not con.execute("SELECT 1 FROM lokasyon WHERE id=?", (i.lokasyon_id,)).fetchone():
            raise HTTPException(400, __('Tesis bulunamadı'))
        k = _kim()
        acan_birim, acan_kisi = i.acan_birim, i.acan_kisi
        if k["rol"] == "talep":   # çağrı açan başkası adına açamaz: ad ve bölüm hesabından gelir
            acan_birim, acan_kisi = k.get("acan_birim") or acan_birim, k["ad"]
        c = usta.cagri_ac(con, i.metin, acan_birim, aciliyet, i.kategori_id, i.vardiya, acan_kisi=acan_kisi,
                          yer=yer, ek_bilgi=ek, cihaz=cihaz, lokasyon_id=i.lokasyon_id, alan=alan, alan_notu=alan_notu)
        if k.get("id") and isinstance(c, dict) and c.get("id"):
            con.execute("UPDATE cagri SET acan_kullanici_id=? WHERE id=?", (k["id"], c["id"]))
        if gonderim:
            con.execute("UPDATE cagri SET istemci_id=? WHERE id=?", (gonderim, c["id"]))
        con.commit()
        if k["rol"] == "talep":   # çağrı ayrıntısıyla aynı kural (TALEP_DETAY) + kime gittiği, kendin dene ve toplu arıza
            c = _talebe_suz({a: v for a, v in c.items() if a in TALEP_DETAY | {"atama", "yol", "toplu", "otomasyon"}})
        elif k["rol"] == "uzman":
            c = _uzmana_suz(_talebe_suz(c))
        return _mesaj_isaretle(c)


@api.get("/api/cihaz/{no}")
def cihaz(no: str):
    """Formda numara yazılınca: envanter kaydı (model, yer) ve son 90 günün çağrıları."""
    if len(no) > 30:
        raise HTTPException(400, __('Cihaz numarası çok uzun'))
    with KILIT:
        g = cagri_formu.cihaz_gecmisi(con, no)
        k = _kim()
        # Çağrıyı açan çalışan (talep) formda envanter kaydını (model, yer, tesis) ve sayıları görür; başkalarının çağrı
        # metinlerini görmez. Uç yalnız destek rollerine açıkken talep her numarada 403 alıyordu (gece yük testi, 19 Aralık 2026).
        if k and k.get("rol") == yetki.T:
            return dict(g, cagrilar=[])
        return dict(g, cagrilar=yetki.eski_cagrilari_suz(con, k, g["cagrilar"]))


class EnvanterIstek(BaseModel):
    csv: str = Field(min_length=3, max_length=2_000_000)
    tam: bool = False
    deneme: bool = False   # yazmadan say: kaç cihaz eklenir, güncellenir, hurdaya ayrılacak cihazlar hangileri
    onay: list[str] = Field(default_factory=list, max_length=20_000)   # kullanıcının görüp onayladığı, hurdaya ayrılacak numaralar


@api.post("/api/cihazlar/envanter")
def cihaz_envanter(i: EnvanterIstek):
    """Demirbaş sisteminden alınan cihaz listesini (CSV) içe aktarır."""
    with KILIT:
        try:
            return cagri_formu.envanter_ice_aktar(con, i.csv, i.tam, i.deneme, i.onay)
        except ValueError as e:
            raise HTTPException(400, str(e))


@api.get("/api/cihazlar/ozet")
def cihazlar_ozet():
    with KILIT:
        return cagri_formu.envanter_ozeti(con)


@api.get("/api/olcumler")
@lidere_suz
def olcumler(gun: int = Query(30, ge=7, le=180), lokasyon_id: int | None = None):
    """Kapanma süreleri, kişi başı iş yükü, ilk seferde çözme, haftalık akış (istenirse tek tesis)."""
    with KILIT:
        usta.onaysizlari_kapat(con)
        return olcum.cagri_olculeri(con, gun, lokasyon_id=lokasyon_id)


class HedefIstek(BaseModel):
    aciliyet: int = Field(ge=1, le=3)
    tepki_dk: int | None = Field(None, ge=5, le=20160)
    cozum_dk: int | None = Field(None, ge=5, le=20160)


@api.post("/api/olcumler/hedef")
def olcum_hedef(i: HedefIstek):
    """Öncelik hedefi (ilk tepki ve çözüm, hizmet süresiyle). İkisi de boşsa o önceliğin hedefi kalkar."""
    with KILIT:
        try:
            return olcum.hedef_kaydet(con, i.aciliyet, i.tepki_dk, i.cozum_dk)
        except ValueError as e:
            raise HTTPException(400, str(e))


@api.get("/api/tesis-kapsama")
def tesis_kapsamasi():
    """Her tesiste her vardiyada yerinde (donanım, ağ) bakan kişiler."""
    with KILIT:
        return olcum.tesis_kapsama(con)


@api.get("/api/cihazlar/tekrarlayan")
def cihazlar_tekrarlayan():
    with KILIT:
        return cagri_formu.tekrarlayan_cihazlar(con)


@api.get("/api/cagri/form/{kategori_id}")
def cagri_form(kategori_id: int, yer: str | None = Query(None, max_length=60), lokasyon_id: int | None = None,
               metin: str | None = Query(None, max_length=2000)):
    """İkinci aşama: konuya özel sorular, kendin dene adımları, aynı sorunun açık bir çağrısı var mı;
    metin verilirse cevap önerisi (cihaz numarası, belirti)."""
    with KILIT:
        try:
            return cagri_formu.form(con, kategori_id, yer, lokasyon_id, metin)
        except ValueError as e:
            raise HTTPException(404, str(e))


@api.post("/api/cagri/oncelik")
def cagri_oncelik(i: OncelikIstek):
    with KILIT:
        return _oncelik(i.kategori_id, i.etki, i.kapsam, i.sevkiyat, i.ne_zaman)


@api.post("/api/cagri/kendin-cozdu/{kategori_id}")
def cagri_kendin_cozdu(kategori_id: int):
    """Kişi 'önce bunu dene' adımlarıyla çözdü, çağrı açmadı."""
    with KILIT:
        try:
            return dict(sayi=cagri_formu.kendin_cozdu(con, kategori_id))
        except ValueError as e:
            raise HTTPException(404, str(e))


@api.get("/api/cagri")
def cagri_liste(durum: str = "acik", birim_id: int | None = None, kisi_id: int | None = None,
                kategori_id: int | None = None, limit: int = 50, lokasyon_id: int | None = None):
    with KILIT:
        return usta.cagrilari_listele(con, durum, birim_id, kisi_id, kategori_id, limit, lokasyon_id,
                                      yetki_kosulu=yetki.cagri_kosulu(_kim(), yetki.ad_eslesmesi_acik(con)))


@api.get("/api/cagri/{cagri_id}")
def cagri_detay(cagri_id: int):
    with KILIT:
        _cagri_yetki(cagri_id)
        try:
            d = usta.cagri_detay(con, cagri_id)
            if _kim()["rol"] == "talep":
                d = {a: v for a, v in d.items() if a in TALEP_DETAY}
            return _mesaj_isaretle(_uzmana_suz(d))
        except ValueError as e:
            raise HTTPException(404, str(e))


def _uzmana_suz(d: dict) -> dict:
    """Uzman başka ekiplerin eski çağrılarında (benzer çağrılar, cihaz geçmişi) metin ve çözen yerine çözüm adımlarını görür."""
    k = _kim()
    if k["rol"] != "uzman":
        return d
    d = dict(d)
    if d.get("yol"):
        d["yol"] = yetki.yolu_suz(con, k, d["yol"])
    if d.get("cihaz_gecmisi") and d["cihaz_gecmisi"].get("cagrilar"):
        d["cihaz_gecmisi"] = dict(d["cihaz_gecmisi"], cagrilar=yetki.eski_cagrilari_suz(con, k, d["cihaz_gecmisi"]["cagrilar"]))
    return d


def _mesaj_isaretle(d: dict) -> dict:
    """Teams mesajlarına "cevaplayabilir" işareti: onay kartını yalnız bölüm şefi cevaplar (ekranda düğme ona görünür)."""
    k = yetki.kim()
    if isinstance(d.get("mesajlar"), list):
        yetki.mesajlari_isaretle(con, k, d["mesajlar"])
    o = d.get("otomasyon")
    if isinstance(o, dict) and isinstance(o.get("mesajlar"), list):
        yetki.mesajlari_isaretle(con, k, o["mesajlar"])
    return d


# Çağrı açanın kendi çağrısında gördükleri: durum, kimde, ne zaman ve ona gelen mesajlar. Yönlendirme gerekçesi,
# benzer çağrılar, aktarım ve model ayrıntısı destek ekibinin iç bilgisidir.
TALEP_DETAY = {"id", "metin", "acan_birim", "acan_kisi", "aciliyet", "durum", "asama", "acilis", "kapanis", "kategori",
               "kategori_kod", "birim", "atanan", "cozen", "yer", "cihaz", "lokasyon", "teyit", "mesajlar", "olaylar",
               "cozum_notu", "sure_dk", "ek_bilgi", "alan"}


class SoruIstek(BaseModel):
    soru: str = Field(min_length=5, max_length=300)


@api.post("/api/cagri/{cagri_id}/isleme-al")
def cagri_isleme_al(cagri_id: int):
    with KILIT:
        _cagri_yetki(cagri_id, "islem")
        try:
            return usta.isleme_al(con, cagri_id)
        except ValueError as e:
            raise HTTPException(400, str(e))


@api.post("/api/cagri/{cagri_id}/soru")
def cagri_soru(cagri_id: int, i: SoruIstek):
    """Çözen kişi açana soru sorar; durum Bilgi bekleniyor olur, cevapla İşlemde'ye döner."""
    with KILIT:
        _cagri_yetki(cagri_id, "islem")
        try:
            return usta.soru_sor(con, cagri_id, i.soru)
        except ValueError as e:
            raise HTTPException(400, str(e))


class AktarIstek(BaseModel):
    neden: str = Field(pattern="^(yanlis_ekip|yanlis_konu)$")
    alan: str | None = Field(None, pattern="^(donanim|ag|wms|erp|bt|bilmiyorum)$")
    kategori_id: int | None = None
    aciklama: str | None = Field(None, max_length=200)


class MudurIstek(BaseModel):
    kisi_id: int
    alan: str | None = Field(None, pattern="^(donanim|ag|wms|erp|bt)$")
    gerekce: str | None = Field(None, max_length=200)   # kişi bugün izinliyse zorunlu (olay kaydına girer)


class KuralIstek(BaseModel):
    kod: str = Field(max_length=40)
    belirti: str = Field(max_length=120)
    alan: str = Field(pattern="^(donanim|ag|wms|erp|bt)$")
    onay: bool


@api.post("/api/cagri/{cagri_id}/aktar")
def cagri_aktar(cagri_id: int, i: AktarIstek):
    """'Bu benim işim değil': doğru ekibe ileri; ikinci aktarım ya da 'bilmiyorum' BT müdürüne."""
    with KILIT:
        _cagri_yetki(cagri_id, "islem")
        try:
            return yonlendirme.aktar(con, cagri_id, i.neden, None if i.alan == "bilmiyorum" else i.alan,
                                     i.kategori_id, i.aciklama)
        except ValueError as e:
            raise HTTPException(400, str(e))


@api.post("/api/cagri/{cagri_id}/mudur-karari")
def cagri_mudur_karari(cagri_id: int, i: MudurIstek):
    with KILIT:
        _cagri_yetki(cagri_id, "islem")
        try:
            return yonlendirme.mudur_karari(con, cagri_id, i.kisi_id, i.alan, i.gerekce)
        except ValueError as e:
            raise HTTPException(400, str(e))


@api.get("/api/kural-onerileri")
def kural_onerileri():
    with KILIT:
        return yonlendirme.kural_onerileri(con)


@api.post("/api/kural-onerileri")
def kural_karari(i: KuralIstek):
    """Belirti kuralı önerisini onayla ya da reddet (insan kararı)."""
    with KILIT:
        return yonlendirme.kural_karari(con, i.kod, i.belirti, i.alan, i.onay)


@api.post("/api/cagri/{cagri_id}/yeniden-ata")
def cagri_yeniden_ata(cagri_id: int, i: YenidenAtaIstek):
    with KILIT:
        _cagri_yetki(cagri_id, "islem")
        return usta.yeniden_ata(con, cagri_id, i.kategori_id, i.kisi_id, i.vardiya, i.aciklama, i.gerekce)


@api.post("/api/cagri/{cagri_id}/kapat")
def cagri_kapat(cagri_id: int, i: KapatIstek):
    with KILIT:
        _cagri_yetki(cagri_id, "islem")
        return usta.cagri_kapat(con, cagri_id, None, i.sure_dk, i.cozum_notu, i.karta_donustur, i.baslik, i.kok_neden)


@api.get("/api/kartlar")
def kart_liste(q: str | None = Query(None, max_length=100), alan: str | None = Query(None, max_length=20)):
    with KILIT:
        return usta.kartlar(con, q, alan)


@api.get("/api/model")
def model_durumu():
    with KILIT:
        o = usta.olculer(con)
        return dict(bilgi=ogrenme.bilgi(con), degerlendirme=o.pop("model"), olculer=o,
                    esikler=dict(soru=ogrenme.SORU_ESIGI, fark=ogrenme.FARK_ESIGI, komsu=ogrenme.KOMSU,
                                 pay=ogrenme.PAY_ESIGI, yuk=ogrenme.YUK_SINIR),
                    paylastirma=usta.paylastirma_acik(con))


@api.post("/api/model/egit")
def model_egit():
    with KILIT:
        ogrenme.model(con, zorla=True)
        return ogrenme.bilgi(con)


# ------------------------------------------------------------------ Otomasyon

@api.get("/api/otomasyon")
def otomasyon_ozet():
    k = _kim()
    suz = lambda satirlar: yetki.otomasyona_suz(con, k, satirlar)   # lider: yalnız ekibinin çağrılarına bağlı olanlar
    with KILIT:
        return dict(ozet=otomasyon.ozet(con), calismalar=suz(otomasyon.son_calismalar(con, 12)),
                    bekleyen=yetki.mesajlari_isaretle(con, yetki.kim(), suz(otomasyon.mesajlar(con, bekleyen=True, limit=20))),
                    receteler=otomasyon.receteler(con),
                    adaylar=otomasyon.recete_adaylari(con), potansiyel=otomasyon.potansiyel(con),
                    toplu=[dict(r) for r in con.execute(
                        "SELECT t.*, k.ad AS kategori, k.birim_id, (SELECT MIN(c.id) FROM cagri c WHERE c.olay_id=t.id) AS cagri_id, "
                        "(SELECT COUNT(*) FROM cagri c WHERE c.olay_id=t.id) AS cagri "
                        "FROM toplu_olay t JOIN kategori k ON k.id=t.kategori_id ORDER BY t.id DESC LIMIT 5")
                          if yetki.cagri_gorur(con, k, r["cagri_id"])])


@api.get("/api/otomasyon/{oto_id}")
def otomasyon_detay(oto_id: int):
    with KILIT:
        try:
            o = otomasyon.oto_detay(con, oto_id)
        except ValueError as e:
            raise HTTPException(404, str(e))
        if not yetki.otomasyona_suz(con, _kim(), [o]):
            raise HTTPException(403, __('Bu otomasyon kaydını görme yetkin yok.'))
        yetki.mesajlari_isaretle(con, yetki.kim(), o["mesajlar"])
        return o


@api.post("/api/otomasyon/senaryo")
def otomasyon_senaryo(i: SenaryoIstek):
    with KILIT:
        _yalniz_demo()
        r = otomasyon.senaryo(con, i.ad)
        return _mesaj_isaretle(dict(r, cagri=_mesaj_isaretle(usta.cagri_detay(con, r["cagri_id"]))))


@api.post("/api/mesaj/{mesaj_id}/cevap")
def mesaj_cevap(mesaj_id: int, i: CevapIstek):
    with KILIT:
        try:
            yetki.mesaj_denetle(con, _kim(), mesaj_id)
        except PermissionError as e:
            raise HTTPException(403, __(str(e)))
        return otomasyon.cevapla(con, mesaj_id, i.cevap, yetki.yonetici_onay_notu(con, _kim(), mesaj_id, i.cevap))


@api.get("/api/onaylarim")
def onaylarim():
    """Onayını bekleyen yazılım ve yetki talepleri. Bölüm şefine: kendi bölümünün çalışanlarınınki (kendi talebi hariç).
    Sistem yöneticisine: yalnız onu bekleyen iki durum (şefin kendi talebi, şefi olmayan bölüm), nedeniyle. Başkasına boş."""
    k = _kim()
    with KILIT:
        return yetki.onay_bekleyenler(con, k)


@api.post("/api/otomasyon/recete")
def recete_olustur(i: ReceteIstek):
    with KILIT:
        return otomasyon.recete_olustur(con, i.kategori_id, i.not_metni)


@api.post("/api/otomasyon/ise-giris")
def ise_giris(i: GirisIstek):
    with KILIT:
        return otomasyon.ise_giris(con, i.ad, i.birim, i.gorev)


@api.post("/api/otomasyon/isten-cikis")
def isten_cikis(i: CikisIstek):
    with KILIT:
        return otomasyon.isten_cikis(con, i.ad, i.sicil, i.hesap_no)


# ------------------------------------------------------------------ Emanet

@api.get("/api/risk")
@lidere_suz
def risk_listesi():
    with KILIT:
        return _onbellekli("risk", _risk_hesapla)


def _risk_hesapla():
    h = risk.risk_haritasi(con)
    return dict(ozet=risk.ozet(h), konular=h, matris=risk.matris(con), kaynaklar=risk.veri_tazeligi(con),
                veri=risk.veri_bilgisi(con),
                formul=dict(yogunlasma=risk.A_YOGUNLASMA, yedek=risk.A_YEDEK, kart=risk.A_KART,
                            kritiklik=risk.KRITIKLIK_CARPANI, kirmizi=risk.KIRMIZI, sari=risk.SARI,
                            pencere_gun=risk.PENCERE_GUN, yetkin_esigi=risk.YETKIN_ESIGI))


_SAYI = re.compile(r"^-?[\d.]+(,\d+)?$")


def _csv_hucre(x):
    return _csv_guvenli(desen_cevir(x) if isinstance(x, str) else x)   # ?lang=en ile indirilen dosya İngilizce


def _csv_guvenli(x):
    """Excel formül enjeksiyonu: =, +, -, @, sekme, satır başıyla başlayan metne ' eklenir; sayılar olduğu gibi kalır.
    (Konu ve kişi adları içe aktarılan dökümden gelebilir.)"""
    if isinstance(x, (int, float)) or x is None:
        return x
    x = str(x)
    if x and x[0] in "=+-@\t\r" and not _SAYI.match(x):
        return "'" + x
    return x


def _csv_ondalik(x) -> str:
    return str(x) if etkin_dil() == "en" else str(x).replace(".", ",")


def _csv_ayrac() -> str:
    """İngilizce Excel noktalı virgüllü dosyayı tek sütunda açar."""
    return "," if etkin_dil() == "en" else ";"


@api.get("/api/risk.csv")
def risk_csv():
    """Risk haritası, Excel'de açılacak biçimde (UTF-8 BOM; Türkçe noktalı virgül ve ondalık virgül, İngilizce virgül ve nokta)."""
    import csv
    import io
    with KILIT:
        h = risk.risk_haritasi(con)
        k = _kim()
        if k["rol"] == "lider":
            h = [r for r in h if r["birim_id"] == k.get("ekip")]
    b = io.StringIO()
    w = csv.writer(b, delimiter=_csv_ayrac())
    w.writerow([__('Konu'), __('Birim'), __('Kaynak'), __('Kritiklik'), __('Puan'), __('Seviye'), __('En çok çözen'), __('Payı'), __('Bilen sayısı'),
                __('Kâğıtta bilen'), __('Yazılı çözüm'), __('Otomasyon payı'), __('Nedenler')])
    for r in h:
        w.writerow([_csv_hucre(x) for x in [r["ad"], r["birim"], r["kaynak"], r["kritiklik"], r["puan"],
                    {"kirmizi": __('Yüksek'), "sari": __('Orta'), "yesil": __('Düşük'), "seyrek": __('Az veri')}[r["seviye"]] + ((' ' + __('(geçici)')) if r["gecici"] else ""),
                    r["en_cok_cozen"]["ad"] if r["en_cok_cozen"] else "", _csv_ondalik(r["en_cok_cozen"]["pay"] if r["en_cok_cozen"] else ""),
                    r["yetkin_sayisi"], r["beyan_sayisi"], __('yok') if r["kartsiz"] else __('var'),
                    _csv_ondalik(r["otomasyon_payi"]), " · ".join(r["nedenler"])]])
    return PlainTextResponse("\ufeff" + b.getvalue(), media_type="text/csv; charset=utf-8",
                             headers={"Content-Disposition": 'attachment; filename="' + ("emanet-risk-map" if etkin_dil() == "en" else "emanet-risk-haritasi") + '.csv"'})


@api.get("/api/risk/seyri")
@lidere_suz
def risk_seyri():
    with KILIT:
        return _onbellekli("risk_seyri", lambda: takip.risk_seyri(con))


@api.get("/api/risk/firsatlar")
@lidere_suz
def risk_firsatlar():
    with KILIT:
        return _onbellekli("firsatlar", lambda: takip.otomasyon_firsatlari(con))


@api.post("/api/izin/kontrol")
def izin_kontrol(i: IzinIstek):
    with KILIT:
        _kisi_yetki(i.kisi_id)
        return takip.izin_kontrol(con, i.kisi_id, i.baslangic, i.bitis)


@api.post("/api/izin/kaydet")
def izin_kaydet(i: IzinIstek):
    with KILIT:
        _kisi_yetki(i.kisi_id)
        return takip.izin_kaydet(con, i.kisi_id, i.baslangic, i.bitis)


@api.post("/api/izin/{izin_id}/sil")
def izin_sil(izin_id: int):
    with KILIT:
        r = con.execute("SELECT kisi_id FROM musaitlik WHERE id=?", (izin_id,)).fetchone()
        if r:
            _kisi_yetki(r["kisi_id"])
        return takip.izin_sil(con, izin_id)


@api.get("/api/izinler")
@lidere_suz
def izinler():
    with KILIT:
        return [dict(r) for r in con.execute(
            "SELECT m.*, p.ad FROM musaitlik m JOIN kisi p ON p.id=m.kisi_id WHERE m.bitis>=? ORDER BY m.baslangic",
            (date.today().isoformat(),))]


@api.get("/api/plan/takip")
@lidere_suz
def plan_takip():
    with KILIT:
        return takip.plan_takibi(con)


@api.post("/api/plan/simule")
def plan_simule():
    with KILIT:
        _yalniz_demo()
        return takip.plan_simule_et(con)


@api.get("/api/devir/{kisi_id}")
def devir(kisi_id: int):
    with KILIT:
        _kisi_yetki(kisi_id)
        return takip.devir_dosyasi(con, kisi_id)


@api.get("/api/devir/{kisi_id}/indir")
def devir_md(kisi_id: int):
    with KILIT:
        _kisi_yetki(kisi_id)
        d = takip.devir_dosyasi(con, kisi_id)
    ad = d["kisi"]["ad"].lower().replace(" ", "-")
    return PlainTextResponse(d["markdown"], media_type="text/markdown; charset=utf-8",
                             headers={"Content-Disposition": f'attachment; filename="devir-{kisi_id}.md"'})


@api.post("/api/ya-giderse")
def ya_giderse(i: YaGiderseIstek):
    with KILIT:
        _kisi_yetki(i.kisi_id)
        return risk.ya_giderse(con, i.kisi_id, i.gun, i.dakika_maliyeti)


def _yalniz_demo() -> None:
    """Gösterim düğmeleri (simüle et, devri ilerlet, hazır senaryo) sahte çağrı üretir: kendi verisiyle kurulumda
    arayüzde gizlidir, sunucu da reddeder (ön test, 18 Aralık 2026: adresle çağrılınca gerçek veriye yazıyordu)."""
    if yerel_mi():
        raise HTTPException(400, __('Demo işlemi: kendi verinizle kurulumda kapalı (gerçek veriye örnek çağrı yazılmaz).'))


def _plan_ve_takvim(i: PlanIstek) -> dict:
    # Ayarlar plan kaydedilmeden önce denetlenir: geçersiz ayar yarım kalmış kayıt bırakmasın
    takvim.ayar_dogrula(i.haftalik_sinir, i.oturum_saat, i.gunluk_oturum, i.calisma_gunu)
    with KILIT:
        p = egitim.plani_zenginlestir(con, risk.egitim_plani(con, i.butce_saat, i.yontem, i.kaydet))
        izin = olcum.izin_gunleri(con)
    p["takvim"] = takvim.takvim_olustur(
        p["satirlar"], i.baslangic or takvim.sonraki_pazartesi(date.today()), i.haftalik_sinir,
        i.oturum_saat, i.gunluk_oturum, i.calisma_gunu, i.hafta_sinir, set(i.kisi_yok), izin_gunleri=izin)
    return p


@api.post("/api/egitim-plani")
@lidere_suz
def egitim_plani(i: PlanIstek):
    if i.kaydet and _kim()["rol"] != "yonetici":
        # Eğitim bütçesi bütün ekipler arasında paylaştırılır: planı kaydetmek yöneticinin kararıdır
        raise HTTPException(403, __('Planı kaydetmek yöneticiye açık; ekibinin satırlarını görebilirsin.'))
    return _plan_ve_takvim(i)


class DevirIstek(BaseModel):
    kisi_id: int
    cikis_tarihi: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}$")
    haftalik_sinir: float = Field(4, ge=0.5, le=40)


class DevirKonuIstek(BaseModel):
    devralan_id: int | None = None
    izledi: bool | None = None


class DevirMaddeIstek(BaseModel):
    yapildi: bool


class DevirGorusmeOnceki(BaseModel):
    cevap: str = Field(default="", max_length=4000)
    kosul: str = Field(default="", max_length=4000)
    dogrulayan: str = Field(default="", max_length=4000)


class DevirGorusmeIstek(BaseModel):
    cevap: str = Field(max_length=2000)
    kosul: str | None = Field(default=None, max_length=300)        # bilgi hangi koşulda geçerli
    dogrulayan: str | None = Field(default=None, max_length=300)   # bilgiyi kim doğruladı
    onceki: DevirGorusmeOnceki | None = None   # ekranın gördüğü değerler; yoksa (eski ekran) denetimsiz yazılır


class DevirSahipIstek(BaseModel):
    recete_kod: str = Field(max_length=40)
    yeni_sahip_id: int


class DevirSinirIstek(BaseModel):
    saat: float | None = Field(None, ge=1, le=40)            # ayrılan
    devralan_saat: float | None = Field(None, ge=1, le=40)   # devralanlar


@api.get("/api/devir-sureci")
@lidere_suz
def devir_listesi():
    with KILIT:
        return devir_surec.acik_devirler(con)


@api.post("/api/devir-sureci")
def devir_baslat(i: DevirIstek):
    with KILIT:
        _kisi_yetki(i.kisi_id)
        return devir_surec.baslat(con, i.kisi_id, i.cikis_tarihi, i.haftalik_sinir)


@api.get("/api/devir-sureci/{devir_id}")
def devir_durum(devir_id: int):
    with KILIT:
        _devir_yetki(devir_id)
        return devir_surec.durum(con, devir_id)


@api.post("/api/devir-sureci/{devir_id}/konu/{kategori_id}")
def devir_konu(devir_id: int, kategori_id: int, i: DevirKonuIstek):
    with KILIT:
        _devir_yetki(devir_id)
        devir_surec.konu_guncelle(con, devir_id, kategori_id, i.devralan_id, i.izledi)
        return devir_surec.durum(con, devir_id)


@api.post("/api/devir-sureci/{devir_id}/madde/{kod}")
def devir_madde(devir_id: int, kod: str, i: DevirMaddeIstek):
    with KILIT:
        _devir_yetki(devir_id)
        devir_surec.madde_isaretle(con, devir_id, kod, i.yapildi)
        return devir_surec.durum(con, devir_id)


@api.post("/api/devir-sureci/{devir_id}/gorusme/{soru_no}")
def devir_gorusme(devir_id: int, soru_no: int, i: DevirGorusmeIstek):
    with KILIT:
        _devir_yetki(devir_id)
        devir_surec.gorusme_kaydet(con, devir_id, soru_no, i.cevap, i.kosul, i.dogrulayan,
                                   i.onceki.model_dump() if i.onceki else None)
        return devir_surec.durum(con, devir_id)


@api.post("/api/devir-sureci/{devir_id}/sahip")
def devir_sahip(devir_id: int, i: DevirSahipIstek):
    with KILIT:
        _devir_yetki(devir_id)
        devir_surec.sahip_degistir(con, devir_id, i.recete_kod, i.yeni_sahip_id)
        return devir_surec.durum(con, devir_id)


@api.post("/api/devir-sureci/{devir_id}/sinir")
def devir_sinir(devir_id: int, i: DevirSinirIstek):
    with KILIT:
        _devir_yetki(devir_id)
        devir_surec.haftalik_sinir_ayarla(con, devir_id, i.saat, i.devralan_saat)
        return devir_surec.durum(con, devir_id)


@api.post("/api/devir-sureci/{devir_id}/kapat")
def devir_kapat(devir_id: int):
    """Devri tamamla = kişi ayrıldı: tek akış. Kişi pasif olur, açık çağrıları yeniden yönlendirilir."""
    with KILIT:
        _devir_yetki(devir_id)
        d = con.execute("SELECT kisi_id, cikis_tarihi FROM devir WHERE id=? AND durum='acik'", (devir_id,)).fetchone()
        if not d:
            raise HTTPException(404, __('Açık devir bulunamadı'))
        return degisim.kisi_ayrildi(con, d["kisi_id"], d["cikis_tarihi"], devir_tamam=True)


@api.post("/api/devir-sureci/{devir_id}/ilerlet")
def devir_ilerlet(devir_id: int):
    """DEMO: devri iki hafta ilerletir."""
    with KILIT:
        _yalniz_demo()
        _devir_yetki(devir_id)
        r = devir_surec.ilerlet_demo(con, devir_id)
        return {**r, "devir": devir_surec.durum(con, devir_id)}


@api.get("/api/devir-sureci/{devir_id}/tutanak.md")
def devir_tutanak(devir_id: int):
    with KILIT:
        _devir_yetki(devir_id)
        md = devir_surec.tutanak(con, devir_id)
    return PlainTextResponse(md, media_type="text/markdown; charset=utf-8",
                             headers={"Content-Disposition": f'attachment; filename="devir-tutanagi-{devir_id}.md"'})


class SureIstek(BaseModel):
    kart_saat: float = Field(ge=0.5, le=200)
    ogrenme_saati: float = Field(ge=0.5, le=200)


@api.get("/api/konu-sureleri")
def konu_sureleri():
    k = _kim()
    with KILIT:
        # Lider yalnız kendi ekibinin konularında süreyi değiştirir (18 Aralık): ekran düzenlemeyi buna göre açar
        ekip = {r[0] for r in con.execute("SELECT id FROM kategori WHERE birim_id=?", (k.get("ekip") or -1,))}
        return [dict(s, degistirebilir=k["rol"] == "yonetici" or s["kategori_id"] in ekip) for s in egitim.sureler(con)]


@api.post("/api/konu-sureleri/{kategori_id}")
def konu_suresi_kaydet(kategori_id: int, i: SureIstek):
    with KILIT:
        try:
            yetki.konu_denetle(con, _kim(), kategori_id)
        except PermissionError as e:
            raise HTTPException(403, __(str(e)))
        return egitim.sure_kaydet(con, kategori_id, i.kart_saat, i.ogrenme_saati)


@api.get("/api/egitim-icerigi/{kategori_id}")
def egitim_icerigi(kategori_id: int):
    """Konunun çözüm yolları ve temsilci vakaları: eğitimde üzerinden geçilecek eski çağrılar. Uzman başka ekibin
    konusunda vakanın metnini ve çözenini değil, çözüm adımlarını görür (18 Aralık)."""
    with KILIT:
        return dict(yollar=yetki.eski_cagrilari_suz(con, _kim(), egitim.cozum_yollari(con, kategori_id), "cagri_id"))


@api.get("/api/egitim-plani/takvim.csv")
def egitim_takvimi_csv(butce_saat: int = 60, yontem: str = "optimum", haftalik_sinir: float = 2.0,
                       oturum_saat: float = 1.0, gunluk_oturum: int = 1, calisma_gunu: int = 5,
                       baslangic: date | None = None, degisiklik: str = ""):
    """Eğitim takvimi, Excel'de açılacak biçimde: İK'ya ya da vardiya amirine verilecek liste.

    degisiklik: ekrandaki elle değişiklikler, JSON: {"hafta_sinir": {"3": 0}, "kisi_yok": [[13, 2]]}.
    """
    import csv
    import io
    import json
    if len(degisiklik) > 20000:
        raise ValueError(__('Değişiklik listesi çok uzun'))
    d = json.loads(degisiklik) if degisiklik else {}
    if not isinstance(d, dict):
        raise ValueError(__('Değişiklik biçimi geçersiz'))
    i = PlanIstek(butce_saat=butce_saat, yontem=yontem, haftalik_sinir=haftalik_sinir, oturum_saat=oturum_saat,
                  gunluk_oturum=gunluk_oturum, calisma_gunu=calisma_gunu, baslangic=baslangic,
                  hafta_sinir=d.get("hafta_sinir", {}), kisi_yok=d.get("kisi_yok", []))
    t = _plan_ve_takvim(i)["takvim"]
    with KILIT:
        t = yetki.lider_suz(con, yetki.kim(), t)   # lider yalnız ekibinin oturumlarını alır
    b = io.StringIO()
    w = csv.writer(b, delimiter=_csv_ayrac())
    w.writerow([__('Hafta'), __('Tarih'), __('Gün'), __('Konu'), __('Ne yapılacak'), __('Veren'), __('Alan'), __('Süre (saat)'), __('Oturum'), __('Oturumun gündemi')])
    for o in t["oturumlar"]:
        g = date.fromisoformat(o["tarih"])
        w.writerow([_csv_hucre(x) for x in [o["hafta"], g.isoformat() if etkin_dil() == "en" else g.strftime("%d.%m.%Y"), o["gun"], o["kategori"], o["tur_adi"],
                    o["ogreten"] or "", o["ogrenen"] or "", f"{o['saat']:g}" if etkin_dil() == "en" else f"{o['saat']:g}".replace(".", ","),
                    __('{0}. oturum (toplam {1})', [o['parca'], o['parca_sayisi']]), " | ".join(o.get("gundem") or [])]])
    return PlainTextResponse("\ufeff" + b.getvalue(), media_type="text/csv; charset=utf-8",
                             headers={"Content-Disposition": 'attachment; filename="' + ("emanet-training-calendar" if etkin_dil() == "en" else "emanet-egitim-takvimi") + '.csv"'})


@api.get("/api/tek-kisiye-kalanlar")
@lidere_suz
def tek_kisi(gun_sayisi: int = Query(7, ge=1, le=60)):
    with KILIT:
        return _onbellekli("tek_kisi", lambda g: risk.tek_kisiye_kalanlar(con, g), gun_sayisi)


@api.get("/api/dokum/usta-ornek.csv")
def usta_ornek():
    """Yerel kurulum için örnek çağrı dosyası (kurgusal). Biçim: python -m emanet.yerel ile aynı."""
    import tempfile
    from . import yerel
    with tempfile.TemporaryDirectory() as d:
        yol = Path(d) / "ornek.csv"
        yerel.ornek_uret(yol)
        metin = yol.read_text(encoding="utf-8-sig")
    return PlainTextResponse("\ufeff" + metin, media_type="text/csv; charset=utf-8",
                             headers={"Content-Disposition": 'attachment; filename="ornek-usta-cagrilari.csv"'})


@api.get("/api/dokum/ornek.csv")
def ornek_dokum():
    """Bakım sistemi dökümü örneği (demo verisinin kaynağı)."""
    metin = veri_uret.bakim_dokumu_csv(date.today())
    return PlainTextResponse("\ufeff" + metin, media_type="text/csv; charset=utf-8",
                             headers={"Content-Disposition": 'attachment; filename="ornek-bakim-dokumu.csv"'})


@api.post("/api/dokum/analiz")
def dokum_analiz(i: DokumIstek):
    """Ziyaretçinin dökümünü kaydetmeden analiz eder (bellekte geçici veritabanı)."""
    return ice_aktar.analiz_et(i.csv)


# ------------------------------------------------------------------ Değişimler

@api.get("/api/degisim")
@lidere_suz
def degisim_ozet():
    with KILIT:
        return dict(gecisler=degisim.gecisler(con), yeni_personel=degisim.yeni_personel(con),
                    cirak_modu=usta.cirak_modu_acik(con),
                    receteler=[dict(kod=r["kod"], ad=r["ad"], kategori_kod=r["kategori_kod"], saglik=r["saglik"])
                               for r in otomasyon.receteler(con) if r["saglik"]],
                    ayrilanlar=[dict(r) for r in con.execute(
                        "SELECT p.id, p.id AS kisi_id, p.ad, p.cikis, b.ad AS birim FROM kisi p JOIN birim b ON b.id=p.birim_id "
                        "WHERE p.aktif=0 ORDER BY p.cikis DESC LIMIT 10")],
                    simule=dict(gecis=bool(meta_al(con, "gecis_simule")), personel=bool(meta_al(con, "personel_simule"))))


@api.post("/api/gecis")
def gecis_kaydet(i: GecisIstek):
    with KILIT:
        return degisim.gecis_kaydet(con, i.yeni_ad, i.tarih, i.eski_kategori_id, i.anahtar_kisiler, i.aciklama,
                                    i.kritiklik, i.anahtar_kelimeler, i.birim_id)


@api.post("/api/gecis/simule")
def gecis_simule():
    with KILIT:
        _yalniz_demo()
        return degisim.gecis_simule_et(con)


@api.post("/api/personel")
def personel_ekle(i: KisiIstek):
    with KILIT:
        return degisim.kisi_ekle(con, i.ad, i.birim_id, i.vardiya, i.rol, i.ise_giris, i.beyan_kategoriler)


@api.post("/api/personel/simule")
def personel_simule():
    with KILIT:
        _yalniz_demo()
        return degisim.yeni_personel_simule_et(con)


@api.get("/api/personel/{kisi_id}/alisma")
def personel_alisma(kisi_id: int):
    with KILIT:
        _kisi_yetki(kisi_id)
        return degisim.ise_alisma(con, kisi_id)


@api.post("/api/personel/{kisi_id}/ayrildi")
def personel_ayrildi(kisi_id: int, i: AyrilisIstek):
    with KILIT:
        return degisim.kisi_ayrildi(con, kisi_id, i.tarih)


@api.post("/api/paylastirma")
def paylastirma(i: AcikIstek):
    with KILIT:
        from .db import meta_yaz
        meta_yaz(con, "paylastirma", "1" if i.acik else "0")
        return dict(paylastirma=i.acik)


@api.post("/api/cirak-modu")
def cirak_modu(i: AcikIstek):
    with KILIT:
        from .db import meta_yaz
        meta_yaz(con, "cirak_modu", "1" if i.acik else "0")
        return dict(cirak_modu=i.acik)


@api.post("/api/otomasyon/recete/{kod}/devreye-al")
def recete_devreye_al(kod: str):
    with KILIT:
        if not con.execute("SELECT 1 FROM recete WHERE kod=?", (kod,)).fetchone():
            raise HTTPException(404, __('Otomatik çözüm bulunamadı'))
        return otomasyon.yeniden_devreye_al(con, kod)


# ------------------------------------------------------------------ yönetim

@api.post("/api/sifirla")
def sifirla():
    """Demo verisini başlangıç hâline döndürür."""
    with KILIT:
        if yerel_mi():
            raise HTTPException(400, __('Yerel veride sıfırlama kapalı; veriyi yenilemek için içe aktarmayı yeniden çalıştırın.'))
        return veri_uret.uret(con)


@api.get("/saglik")
def saglik():
    return {"durum": "iyi", "surum": __version__}


_BASLANGIC = time.monotonic()


@api.get("/healthz")
def healthz():
    # İzleme (Uptime Kuma vb.): sürüm ve çalışma süresi; süre küçülürse sunucu yeniden başlamıştır.
    return {"ok": True, "surum": __version__, "calisma_sn": round(time.monotonic() - _BASLANGIC)}


_SIKISIK: dict[str, tuple[int, bytes]] = {}


def _duz_dosya(request: Request, ad: str, tur: str):
    """Betik ve stil. Tarayıcı gzip kabul ediyorsa sıkıştırılmış gider (app.js 283 → 84 KB; 24 Aralık 2026): vekilinde sıkıştırma
    açmamış kurumda telefon, yavaş ağda ilk ekranı bir saniyeden çok bekliyordu. Bir kez sıkıştırılır, dosya değişince yenilenir.
    Yalnız herkese açık düz dosyalar içindir: API yanıtı burada sıkıştırılmaz."""
    basliklar = {"Cache-Control": "no-cache", "Vary": "Accept-Encoding"}
    if "gzip" not in request.headers.get("accept-encoding", ""):
        return FileResponse(WEB / ad, media_type=tur, headers=basliklar)
    zaman = (WEB / ad).stat().st_mtime_ns
    if _SIKISIK.get(ad, (0,))[0] != zaman:
        _SIKISIK[ad] = (zaman, gzip.compress((WEB / ad).read_bytes(), 6, mtime=0))
    return Response(_SIKISIK[ad][1], media_type=tur, headers={**basliklar, "Content-Encoding": "gzip"})


@api.get("/")
def anasayfa():
    # Kurum TZ ile başka saat dilimi verdiyse sayfadaki "bugün" de o dilimdedir (web/saat-dilimi.js). POSIX biçimi (<+01>-1)
    # tarayıcıda karşılığı olmadığından yazılmaz.
    dilim = os.environ.get("TZ", "")
    if re.fullmatch(r"[A-Za-z]+(/[A-Za-z0-9_+-]+)+", dilim) and dilim != "Europe/Istanbul":
        sayfa = (WEB / "index.html").read_text(encoding="utf-8").replace("<html ", f'<html data-saat-dilimi="{dilim}" ', 1)
        return HTMLResponse(sayfa, headers={"Cache-Control": "no-cache"})
    return FileResponse(WEB / "index.html", media_type="text/html; charset=utf-8", headers={"Cache-Control": "no-cache"})


# Sayfanın kendi dosyaları (satır içi betik yok; CSP script-src 'self'). Yol kullanıcıdan alınmaz.
@api.get("/app.js")
def betik(request: Request):
    return _duz_dosya(request, "app.js", "text/javascript; charset=utf-8")


# Ortak içe aktarma paketi (ES modülü; kaynak ysfdurak.com/sablonlar/ice-aktarma): döküm dosyasının kodlamasını çözer
@api.get("/ice-aktarma.mjs")
def ice_aktarma_betigi(request: Request):
    return _duz_dosya(request, "ice-aktarma.mjs", "text/javascript; charset=utf-8")


# Ortak çatı parçaları (kaynak ysfdurak.com/sablonlar/ortak-cati): sayı alanı koruması, Türkiye günü
@api.get("/ortak-arayuz.js")
def ortak_arayuz_betigi(request: Request):
    return _duz_dosya(request, "ortak-arayuz.js", "text/javascript; charset=utf-8")


@api.get("/ortak-zaman.js")
def ortak_zaman_betigi(request: Request):
    return _duz_dosya(request, "ortak-zaman.js", "text/javascript; charset=utf-8")


@api.get("/saat-dilimi.js")
def saat_dilimi_betigi(request: Request):
    return _duz_dosya(request, "saat-dilimi.js", "text/javascript; charset=utf-8")


# Arayüz çevirisi (anahtar tabanlı: __() + İngilizce katalog; kaynak ysfdurak.com/araclar/i18n)
@api.get("/i18n.js")
def ceviri_betigi(request: Request):
    return _duz_dosya(request, "i18n.js", "text/javascript; charset=utf-8")


# Resmî demo dışında (kurum kurulumu) ortak ölçüm yerine ağ isteği göndermeyen geri bildirim düğmesi
# (kaynak: ysfdurak.com/sablonlar/geri-bildirim; ayarı index.html'deki <meta name="geri-bildirim">)
@api.get("/geri-bildirim.js")
def geri_bildirim_betigi(request: Request):
    return _duz_dosya(request, "geri-bildirim.js", "text/javascript; charset=utf-8")


@api.get("/i18n-yukle.js")
def ceviri_yukleyici(request: Request):
    """İngilizce kataloğu yalnız İngilizce açılışta yükleyen küçük betik."""
    return _duz_dosya(request, "i18n-yukle.js", "text/javascript; charset=utf-8")


@api.get("/i18n-en.js")
def ceviri_sozlugu(request: Request):
    return _duz_dosya(request, "i18n-en.js", "text/javascript; charset=utf-8")


@api.get("/stil.css")
def stil(request: Request):
    return _duz_dosya(request, "stil.css", "text/css; charset=utf-8")
