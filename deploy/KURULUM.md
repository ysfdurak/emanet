# Sunucuya kurulum (ysfdurak.com ortak altyapısı)

Emanet kalıcı veri (ziyaretçi kopyaları, gece sıfırlanan demo) tutar ve MCP sunucusu sürekli açık
durur; bu yüzden VPS'te, diğer projelerle aynı ortak altyapıda (Caddy + `web` ağı) çalışır.
Uygulama portu dışarı açılmaz; dışarıya yalnız Caddy açar.

## 1. Cloudflare
`emanet` için sunucunun IP'sine **A kaydı**, proxy açık (turuncu bulut). 80/443 yalnız Cloudflare'den
kabul edildiği için (`sunucu/cloudflare-kaynak.sh`) gri bulutta site açılmaz.

## 2. Kurulum betiği
```bash
ssh yusuf@SUNUCU
cd ~/ysfdurak.com && git pull
bash sunucu/kurulum-emanet.sh
```
Betik: kodu `~/emanet` klasörüne alır, `.env`'i (`umask 077`) oluşturur ve bir MCP anahtarı üretir,
`deploy/docker-compose.ortak.yml` ile derleyip başlatır, sağlık denetimini bekler ve Caddy'yi
yeniden yükler. Tekrar çalıştırmak güvenlidir (güncelleme de budur).

## 3. Kontrol
- https://emanet.ysfdurak.com açılıyor; tarayıcı konsolunda CSP uyarısı yok.
- `curl -sI https://emanet.ysfdurak.com | grep -i content-security` başlığı gösteriyor.
- İki ayrı tarayıcıda çağrı aç: biri ötekinin çağrısını görmemeli (ziyaretçi demosu).
- Claude'da özel bağlayıcı (Ayarlar → Bağdaştırıcılar → Ekle → Özel bağdaştırıcı ekle):
  - URL: `https://emanet.ysfdurak.com/mcp` (sonuna anahtar **ekleme**)
  - Kimlik doğrulama: "Oturum açma yok"
  - İstek başlıkları → Başlık ekle: ad `Authorization`, değer `Bearer <anahtar>`
  Anahtar: `grep EMANET_MCP ~/emanet/.env`. Ekran görüntüsünü alma; görünürse yenile:
  `sed -i "s|^EMANET_MCP_ANAHTARLARI=.*|EMANET_MCP_ANAHTARLARI=$(openssl rand -hex 32)|" ~/emanet/.env`
  ve kurulum betiğini yeniden çalıştır. Anahtarsız `/mcp` 401 döner.
  (`/mcp/<anahtar>` biçimi de çalışır ama anahtar adreste, yani ekranda ve kayıtlarda görünür.)

## Notlar
- Veri SQLite'tır (`emanet_veri` birimi: `/veri/emanet.db` ve `/veri/ziyaretci/`). Demo her gece
  yeniden üretildiği için yedeğe alınmaz. Kendi verinle kurulumda (`EMANET_DB=/veri/yerel.db`) yedek
  betiğine eklenmelidir.
- Tek işçi (`python -m emanet`): kilit, model önbelleği ve MCP oturumları süreç içindedir.
- Bellek sınırı 768 MB: scikit-learn ve en çok 6 eğitilmiş model.
- Tek başına (ortak altyapı olmadan) kurulum: kök klasördeki `docker-compose.yml`, önüne kendi ters
  vekilini koyarak.

## Kuruma hazır paket (Aralık 2026)

Ortak parçalar `ysfdurak.com/sablonlar/kurum-paketi`'nden; nasıl çalıştıkları oradaki README'de. Emanet'e özgü olanlar:

**Excel'e aktarma** önceden vardı (risk haritası, eğitim takvimi; `_csv_hucre` formül önlemli, şablonun kuralı bununla aynı).

**Kurum girişi (OIDC)** yok: Emanet tek kişinin (süreç/BT yöneticisi) kendi verisiyle çalıştırdığı analiz aracıdır, çok
kullanıcılı oturumu yoktur. Çağrı açma ekranı kurumda açılacaksa önce bir giriş katmanı (ters vekilde OIDC, ör. oauth2-proxy) konur.

**Yedek ve geri yükleme** (yerel veriyle kullanılıyorsa; demo verisi her gece yeniden üretilir):

```bash
docker exec emanet python -m emanet.yedek al /veri/yedek        # çalışırken; en yeni 14 yedek kalır
docker exec emanet python -m emanet.yedek dogrula /veri/yedek/<dosya>
cd deploy && docker compose -f docker-compose.ortak.yml stop emanet
docker compose -f docker-compose.ortak.yml run --rm emanet python -m emanet.yedek geri-yukle /veri/yedek/<dosya>
docker compose -f docker-compose.ortak.yml start emanet
```

**Sürüm yükseltme:** `tests/test_surum_gecisi.py` canlıdaki 1.0.0'ın kendi koduyla ürettiği veritabanını açar; satır kaybı ve
yedek → geri yükleme döngüsü her commit'te denetlenir.

**İzleme:** `/healthz` → `{"ok":true,"surum":"1.2.1","calisma_sn":…}`.

**Kapasite (yük testi, Aralık 2026)**, tek uvicorn süreci, 768 MB sınır, rol senaryosu `tests/yuk/senaryo.py`
(çağrı açan 6 : çözen 2 : yönetici 1; çağrı açan her 5-10 saniyede bir çağrı açar):

| Eşzamanlı etkin kullanıcı | p50 | p95 | p99 | Hata | En çok bellek |
|---|---|---|---|---|---|
| 100 | 12 ms | 53 ms | 101 ms | 0 | 410 MB |
| 200 | 93 ms | 517 ms | 1,0 sn | 0 | 422 MB |
| 500 | 2,3 sn | 4,1 sn | 7,0 sn | 0 | 613 MB |

Darboğaz tek çekirdek (Python): istek tek başına hızlı (öneri 38 ms, çağrı açma 14-23 ms), 200'ün üstünde sıra oluşur.
500 kişinin aynı anda bu hızla çağrı açması 2,5 dakikada 3.700 çağrı demek; gerçek bir depoda günde birkaç yüz çağrı açılır.
Yoğunlukta istekler hata yerine sırada bekler (23 Aralık 2026, `emanet/kapi.py`): aynı anda en çok 32 API isteği (`EMANET_API_ESZAMANLI`) ve 6 giriş (`EMANET_GIRIS_ESZAMANLI`) işlenir, fazlası bekler; statik dosyalar ve sağlık denetimi beklemez. 20 sn (girişte 45 sn; `EMANET_API_BEKLEME_SN`, `EMANET_GIRIS_BEKLEME_SN`) sırada kalan istek 503 alır. Eski `EMANET_ESZAMANLI=200` açık bağlantı sınırıydı; boştaki bağlantıları da saydığı için yoğunlukta her isteği geri çeviriyordu. Şimdi `EMANET_BAGLANTI` (varsayılan 4000) yalnız emniyettir.

Uygulama tek süreç çalışır. 31 Aralık 2026'ya kadar burada 200+ kullanıcı için `EMANET_ISCI=2` öneriliyordu; o ayar boş veritabanında sunucunun açılmamasına yol açıyordu (iki süreç örnek veriyi aynı anda üretiyordu) ve hesap kilidi ile hız sınırını süreç başına sayıyordu. Artık okunmaz; `.env`'de kaldıysa açılışta uyarı yazılır, sunucu tek süreçle başlar, satırı silebilirsiniz. Tek süreç aynı sürümde hızlı HTTP katmanı ve hafif yanıt yazımıyla yaklaşık %65 daha çok istek karşılar.

Saat dilimi: Emanet vardiyayı ve gün sınırını yerel saatten okur. `TZ` verilmezse Türkiye saati (UTC+3) kullanılır; kurum başka saat dilimindeyse `.env` içine `TZ=Europe/Berlin` gibi bir değer yazın (imajda zoneinfo yoksa POSIX biçimi kullanın, ör. `TZ=<+01>-1`).

Yük testi bir hata da buldu: ziyaretçi kopyası bağlantı sınırı (40) aşılınca, iş parçacığında o kopyayı kullanan isteğin
bağlantısı kapanabiliyordu. Artık sayaçla tutulur; kullanımdaki kopya kapatılmaz ve silinmez (`tests/test_api.py`).

Çalıştırma (yerelde): `EMANET_YUK_TESTI_ANAHTARI=$(openssl rand -hex 32) EMANET_GUVENLI_CEREZ=0 PORT=8097 python -m emanet`,
sonra kurum paketi README → "Yük testi" komutları (`--adres http://127.0.0.1:8097/`).

## Yapay zekâ bağlantısı (MCP) ve dışarıya giden veri

MCP için ayrı bir "MCP'siz sürüm" yoktur: tek paket, bağlantı bir ayarla açılır. Kurum kurulumunda varsayılan **kapalıdır**;
açma kararı kurumun BT'sinindir (yapay zekâ kullanım politikasına bakın).

| Durum | Nasıl | Dışarıya ne gider |
|---|---|---|
| Kapalı (varsayılan) | Ayar yazılmaz | Hiçbir şey. `/mcp` 404 döner; yapay zekâ aracı sunucuya bağlanamaz. |
| Açık | `EMANET_MCP=1` ve `EMANET_MCP_ANAHTARLARI` (en az 24 karakter) | Yalnız kurumun bağladığı yapay zekâ istemcisi (ör. Claude) bir araç çağırdığında, o aracın döndürdüğü kayıtlar o istemciye gider. Sunucu kendiliğinden hiçbir yere veri göndermez. Araç listesi: README → MCP. |

Kapalı kipin testi CI'da koşar (`/mcp` → 404). Portföy demosu (ysfdurak.com) bağlantıyı açık çalıştırır.
