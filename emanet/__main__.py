"""Sunucuyu başlatır: python -m emanet  (Docker'daki komut da budur).

uvicorn'un vekil başlıklarını yorumlaması kapalıdır (proxy_headers=False): istemcinin gerçek IP'sini
yalnız güvenilen vekilden (Caddy/Cloudflare) gelen başlıkla gercek_ip.py belirler.

Tek süreç çalışır; EMANET_ISCI artık okunmaz (31 Aralık 2026). 1'den büyük verilirse uyarı yazılır, tek süreçle başlar.
Neden: (1) boş veritabanında iki süreç örnek veriyi aynı anda üretiyor, ikincisi "UNIQUE constraint failed: birim.ad"
alıyor ve uvicorn bütün sunucuyu durduruyordu (ortak yük testi 2 işçi denemesi; yerelde aynen). Kurulum kılavuzu 200+
kullanıcılı kuruma tam bunu öneriyordu. (2) Hesap başına yanlış şifre kilidi ve IP hız sınırı süreç içinde sayılıyor:
2 işçide sınırlar fiilen ikiye katlanıyordu. (3) MCP oturumları süreç içinde tutulur. Kapasite tek süreci hafifleterek
karşılandı: hızlı HTTP katmanı (httptools, uvloop), istek başına erişim günlüğü yok, yanıtlar doğrudan json.dumps
(hizli_json.py). Yerel ölçümde (tek çekirdek, aynı çekirdekte %40 komşu yükü) çöküş eşiği ~900 → ~1500 istek/sn.

Yoğunluk sınırı iki katmandır (23 Aralık 2026):
- Asıl sınır API kapısıdır (kapi.py; EMANET_API_ESZAMANLI, varsayılan 24): aynı anda işlenen /api isteği sınırlıdır,
  fazlası olay döngüsünde bekler. Bellek tavanı buradan gelir (aynı anda yalnız sınır kadar yanıt üretilir).
- Bağlantı sınırı (EMANET_BAGLANTI, varsayılan 4000) yalnız emniyettir. Eskiden EMANET_ESZAMANLI=200 bağlantı
  sayılıyordu; uvicorn boşta bekleyen keep-alive bağlantısını da saydığı için yanıtlar biraz yavaşlayınca sunucu
  statik dosyalar dahil her isteğe 503 veriyordu (gece yük testi, 19-22 Aralık 2026, %5,8-11,1 hata). Eski ayar adı
  geriye dönük okunur ama 1000'in altındaki değer yükseltilir: o düzeyde sınır yine bağlantı sayısına takılır.
"""
import os
import sys

import uvicorn


def isci_sayisi(ortam=os.environ) -> int:
    """Her zaman 1. Eski kurulumlarda kalmış EMANET_ISCI > 1 için neden yazılır (modül belgesi)."""
    try:
        n = int(ortam.get("EMANET_ISCI", "1"))
    except ValueError:
        n = 1
    if n > 1:
        print("EMANET_ISCI artık kullanılmıyor, tek süreçle başlatılıyor: çok süreçte ilk açılışta veri üretimi çakışıyor ve "
              "hesap kilidi ile hız sınırı süreç başına sayılıyordu. Tek süreç bu sürümde yaklaşık %65 daha çok istek karşılar. "
              ".env'den EMANET_ISCI satırını silebilirsiniz.", flush=True)
    return 1


def baglanti_siniri(ortam=os.environ) -> int:
    """EMANET_BAGLANTI (eski adı EMANET_ESZAMANLI). En az 1000: daha düşüğü boşta bekleyen bağlantılarla dolar."""
    try:
        n = int(ortam.get("EMANET_BAGLANTI") or ortam.get("EMANET_ESZAMANLI") or "4000")
    except ValueError:
        n = 4000
    return min(max(n, 1000), _tanitici_tavani() - 200)


def _tanitici_tavani() -> int:
    """Açık dosya sınırı (bağlantı başına bir tanıtıcı). Yumuşak sınır sert sınıra kadar yükseltilir (Docker'da
    çoğu zaman 1024'e karşı 1048576); Windows gibi resource modülü olmayan yerde sınır uygulanmaz."""
    try:
        import resource
    except ImportError:
        return 10 ** 6
    yumusak, sert = resource.getrlimit(resource.RLIMIT_NOFILE)
    hedef = 65536 if sert == resource.RLIM_INFINITY else min(sert, 65536)
    if yumusak != resource.RLIM_INFINITY and yumusak < hedef:
        try:
            resource.setrlimit(resource.RLIMIT_NOFILE, (hedef, sert))
            yumusak = hedef
        except (ValueError, OSError):
            pass
    return 10 ** 6 if yumusak == resource.RLIM_INFINITY else yumusak


KIP_HATASI = ("EMANET_ZIYARETCI yazılmamış. Örnek veriyle denemek için: python -m emanet --demo (ya da EMANET_ZIYARETCI=1). "
              "Kurum kurulumu için: EMANET_ZIYARETCI=0. Ayar unutulunca uygulama şifresiz açılmasın diye varsayılan yok.")


def kip_denetimi(argv: list[str], ortam) -> str | None:
    """Kip açıkça yazılır (26 Aralık 2026). Eskiden EMANET_ZIYARETCI yoksa demo açılırdı: elle kurulumda unutulan ayar
    uygulamayı şifresiz (ziyaretçi rol seçer) açardı. Artık ayarsız başlamaz. `--demo` yalnız ayar hiç yazılmamışsa 1 sayar,
    yazılı değeri ezmez. Denetim burada (sunucu girişinde) durur; api.py içe aktarılırken ortam hazırdır."""
    if "--demo" in argv:
        ortam.setdefault("EMANET_ZIYARETCI", "1")
    return None if ortam.get("EMANET_ZIYARETCI") in ("0", "1") else KIP_HATASI


def main() -> None:
    hata = kip_denetimi(sys.argv[1:], os.environ)
    if hata:
        print("Emanet başlatılamadı, ayarları kontrol et:\n - " + hata, file=sys.stderr)
        sys.exit(1)
    uvicorn.run("emanet.api:app", host=os.environ.get("HOST", "0.0.0.0"), port=int(os.environ.get("PORT", "8000")),
                workers=isci_sayisi(), limit_concurrency=baglanti_siniri(), proxy_headers=False, server_header=False, date_header=False, log_level="info",
                access_log=False)


if __name__ == "__main__":
    main()
