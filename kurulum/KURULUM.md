# Emanet: kurumda kurulum (Docker)

Emanet kurumun kendi sunucusunda Docker ile çalışır; veri kurum ağında, `/veri` biriminde kalır. Kişiye bağımlılık riski haritası ve destek çağrısı yönlendirme (Usta).

> **Kısaca:** [Sürümler](https://github.com/ysfdurak/emanet/releases) sayfasından `emanet-<sürüm>-kurulum-kiti.zip`
> indirin → `.env.ornek`'i `.env` olarak kopyalayıp doldurun → `docker compose up -d` → önüne HTTPS veren ters vekil koyun.

## 1. Gerekenler

| Gereken | Not |
|---|---|
| Linux sunucu (ya da Windows Server + Docker) | 2 çekirdek, 1 GB bellek (model eğitimi) |
| Docker Engine 24+ ve Compose | `docker compose version` |
| HTTPS veren ters vekil | Caddy, nginx ya da IIS (ARR). Uygulama yalnız `127.0.0.1:8000` dinler. |
| İnternet | **Gerekmez.** İnternetsiz sunucuda imaj arşivi kullanılır (aşağıda). |

## 2. Paketi indirip doğrulayın

```bash
sha256sum -c SHA256SUMS.txt --ignore-missing
unzip emanet-<sürüm>-kurulum-kiti.zip && cd emanet-<sürüm>-kurulum-kiti
```

**İnternetsiz sunucu:** imajı arşivden yükleyin; compose aynı adı bulur ve dışarıdan çekmez.

```bash
gunzip -c emanet-<sürüm>-docker-imaji.tar.gz | docker load
```

## 3. Ayarlar ve çalıştırma

```bash
cp .env.ornek .env
nano .env        # aşağıdaki tablodaki zorunlu alanlar
docker compose up -d
docker compose ps            # "healthy" görünmeli
curl -s http://127.0.0.1:8000/healthz
```

| Ayar | Ne yazılır |
|---|---|
| `EMANET_ZIYARETCI` | `0` (ziyaretçi kopyası yok, tek kurum verisi) |
| `EMANET_DB` | `/veri/kurum.db` (kendi verinizle) |
| `EMANET_GUVENLI_CEREZ` | `1` (HTTPS arkasında) |
| `EMANET_MCP` | `0` (Claude bağlantısı kapalı) |

**Giriş ekranı yoktur:** adrese ulaşan herkes kişi adlarını ve bağımlılık riskini görür, çağrı ve kayıt değiştirir. Erişimi ters vekilde sınırlayın (4. bölüm): yalnız süreç/BT yöneticisi ya da kurum hesabıyla giriş (ör. oauth2-proxy). Sınırlamadan kurum ağına açmayın.

**Veri:** kendi çağrı ve bakım dökümünüzü içe aktarın: depodaki `deploy/KURULUM.md` → "Kendi verinle kurulum".

## 4. HTTPS (ters vekil)

```caddy
# Caddyfile örneği
emanet.kurum.local {
    # Emanet'in kendi girişi yok: parola zorunlu. Özet: docker run --rm caddy caddy hash-password --plaintext 'uzun-bir-parola'
    basic_auth {
        yonetici $2a$14$BURAYA-OZET
    }
    reverse_proxy 127.0.0.1:8000
}
```

nginx'te `proxy_pass http://127.0.0.1:8000;` ile `proxy_set_header Host $host; proxy_set_header X-Forwarded-Proto https;`
satırları yeter. `APP_URL` bu adresle aynı olmalı (çerezler buna göre `Secure` olur).

## 5. BT için: veri nerede, dışarıya ne gider?

| Soru | Cevap |
|---|---|
| Veri nerede? | `/veri` Docker biriminde (emanet veritabanı). |
| Yedek | Birimi yedekleyin: `docker run --rm -v emanet_emanet_veri:/v -v $PWD:/y alpine tar czf /y/emanet-yedek.tgz -C /v .` |
| Dışarıya ne gider? | Hiçbir şey. Çağrı yönlendirme modeli sunucuda eğitilir ve çalışır. |
| Kap güvenliği | Kök dosya sistemi salt okunur, Linux yetkileri kapalı, yetki yükseltme yok, bellek ve süreç sınırlı (`compose.yml`). |
| Güncelleme | `.env`'de `SURUM`'u yeni sürüme yazın → `docker compose pull && docker compose up -d` (internetsiz: yeni imaj arşivini `docker load`). Veri birimi korunur. |
| Claude bağlantısı (MCP) | Varsayılan **kapalı** (`MCP_ENABLED=false`). Açılırsa erişim anahtarla; ayrıntı depodaki `docs/MCP.md`. |

Ayrıntılı sunucu notları: depodaki [deploy/KURULUM.md](https://github.com/ysfdurak/emanet/blob/main/deploy/KURULUM.md).

## 6. Kullanıyorsanız haber verin (isteğe bağlı)

Uygulama kendiliğinden bildirim göndermez. Kurumunuzda kullanıyorsanız [bir e-posta](mailto:iletisim@ysfdurak.com?subject=Emanet%20kurumda%20kullan%C4%B1l%C4%B1yor)
bizi sevindirir ve güvenlik güncellemelerinden haberdar olmanızı sağlar.

## 7. Lisans

PolyForm Shield 1.0.0: kişisel, okul ve kurum içi kullanım ücretsizdir ve izin gerektirmez; satış ve rakip ürün yazılı
izne bağlıdır (`LICENSE.md`).

---

## English summary

Emanet runs on your own server with Docker; data stays in the `/veri` volume on your network. Download the install kit
from [Releases](https://github.com/ysfdurak/emanet/releases), copy `.env.ornek` to `.env` and fill in the required
settings, then `docker compose up -d` and put an HTTPS reverse proxy in front (the app listens on `127.0.0.1:8000`).
**Emanet has no login screen:** anyone who can reach the address sees names and risk data and can change records, so
require a password or single sign-on at the reverse proxy (see the Caddy example in section 4).
No internet needed: load the image archive with `docker load`. Each release is smoke-tested in CI in a container with
no network, a read-only root and no Linux capabilities. MCP (Claude connection) is off by default. Nothing is sent out
unless you configure it. Licence: PolyForm Shield 1.0.0 (free for personal, school and internal use).
