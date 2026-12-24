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
| `EMANET_ILK_SIFRE` | İlk yöneticinin (`admin`) şifresi, en az 10 karakter. Yönetici hiç yoksa açılışta bu şifreyle kurulur; girdikten sonra Daha fazla → Kullanıcılar'dan kişileri ekleyin. |
| `EMANET_OTURUM_ANAHTARI` | İsteğe bağlı, uzun rastgele bir değer (`openssl rand -hex 32`). Verilmezse veritabanında üretilir. |

**Giriş ve yetki (18 Aralık 2026):** Herkes kullanıcı adı ve şifreyle girer. Kural sunucuda uygulanır; adresle ya da istekle aşılamaz.

| Rol | Görür | Yapar |
|---|---|---|
| Çağrı açan (BT dışındaki herkes) | Yalnız kendi açtığı çağrılar: durumu, kimde olduğu, ona gelen sorular | Çağrı açar; kendisine sorulan soruya ve "çözüldü mü?" teyidine cevap verir. Başkası adına açamaz: ad ve bölüm hesabından gelir. |
| Bölüm şefi (çağrı açan hesabında "Bölüm şefi" işareti) | Çağrı açan gibi kendi çağrıları; ayrıca "Çağrılarım"da bölümünün onay bekleyen yazılım ve yetki talepleri | Bölümünün çalışanlarının lisanslı yazılım ve yetki taleplerini onaylar ya da reddeder (birim yöneticisi onayı). Kendi talebini onaylayamaz. |
| Destek uzmanı | Ekibinin kuyruğu, çözüm notları, cihaz geçmişi, kendi eğitim ilerlemesi. Başka ekiplerin eski çağrılarında (eğitim içeriği, cihaz geçmişi, nasıl çözüldü) çağrı metni ve çözen yerine yalnız çözüm adımları | Yalnız kendine atanan çağrıyı işleme alır, sorar, aktarır, kapatır |
| Ekip lideri | Kendi ekibinin çağrıları, risk haritası, ölçüleri, devir ve eğitim satırları | Ekibinde yeniden atama ve aktarım kararı, izin ve devir kaydı, yalnız kendi ekibinin konularında eğitim süresi |
| Sistem yöneticisi | Her şey | Kullanıcılar, otomatik çözümler, sistem geçişi, eğitim planının kaydı |

Kişiyi değerlendiren ekranlar (risk haritası, kişi bazlı ölçüler) yalnız ekip liderine (kendi ekibi) ve yöneticiye açıktır.

- **Birim yöneticisi onayı (18 Aralık 2026):** Lisanslı yazılım kurulumu ve rol/yetki talebi, çağrıyı açanın bölümünün
  şefine gider. Her bölüm için şefin hesabını açın: Daha fazla → Kullanıcılar → rol "Çağrı açan", bölümü seçin,
  "Bölüm şefi" kutusunu işaretleyin. BT lideri hiçbir durumda onay vermez. Sistem yöneticisi yalnız iki durumda onaylar:
  talebi bölüm şefinin kendisi açtıysa ve bölümün şef hesabı yoksa. Bu talepler yöneticinin Çağrı kuyruğu ekranının
  başında "Yönetici onayı bekleyen talepler" kartında (MCP: `otomasyon_durumu` → `yonetici_onayi_bekleyen`) nedeniyle
  listelenir; onay, çağrının geçmişine ve onay kartına "Yönetici onayladı: bölüm şefinin kendi talebi" ya da
  "Yönetici onayladı: bölümde şef hesabı yok" diye yazılır. Öteki durumlarda yönetici onaylayamaz. Şef hesabı sonradan
  açılırsa bekleyen onay ona düşer, yöneticinin onay yetkisi kalkar. Bir bölümün tek şefi kendi talebini açtığında
  onay yöneticiye gider; iki şef hesabı olan bölümde de şefin kendi talebini öteki şef değil yönetici onaylar.
  **Geçiş notu:** bu sürümden önce onayı yönetici ya da lider veriyordu; güncelledikten sonra bekleyen onaylar için
  önce bölüm şeflerinin hesaplarını açın.
- **İzinli kişiye elle atama:** Lider ya da yönetici bugün izinli/raporlu birine çağrı verirse engel yoktur; gerekçe
  istenir ve çağrının geçmişine yazılır.

- **Birden çok depo:** Daha fazla → Kullanıcılar'da uzman ve lidere depo seçilirse yalnız o deponun çağrılarını ve kişilerini görür. Seçilmezse bütün depoları görür.
- **İşten ayrılan:** Biri ayrıldı diye kaydedilince ona bağlı hesap kapanır ve açık oturumu düşer. Açtığı çağrılar ve kayıtları kalır.
- **Eski çağrılar (döküm ya da hesaptan önce açılmış):** Kurulumdan sonra Daha fazla → Kullanıcılar → "Eski çağrıları
  hesaplara bağla" ile her ad + bölüm grubunu bir kez doğru hesaba bağlayın, sonra "Ad eşleşmesini kapat"a basın. O ana
  kadar eski çağrı adı ve bölümü tutan çalışana görünür (aynı adlı iki çalışan birbirininkini görür); kapandıktan sonra
  yalnız bağlandığı hesaba. Bağlanmadan kalan çağrıları ekip ve yönetici görmeye devam eder. Adım geri alınmaz, yetki
  geçmişine yazılır.
- **Çıkış** yalnız o cihazın oturumunu kapatır; kişinin öteki cihazları açık kalır. Şifre değişince, hesap kapatılınca ya
  da rol değişince bütün oturumları düşer.
- **Son yönetici** kapatılamaz ve rolü değiştirilemez.
- **Yetki geçmişi:** Kullanıcılar ekranının altında kim kime hangi rolü verdi, hangi hesabı kapattı listelenir. Kayıt silinmez, şifre yazılmaz.
- **Şifreler:** yöneticinin verdiği şifre geçicidir; kişi ilk girişte kendi şifresini koyar, sonra sağ üstteki **Şifrem** ile değiştirir. Çalışan hesaplarını toplu açmak için Kullanıcılar → **Listeden hesap aç** (Kullanıcı adı; Ad soyad; Bölüm; en çok 300 satır). Geçici şifreler yalnız o anda indirilir.
- **Kilit:** aynı hesaba 15 dakikada 10 yanlış şifre girilirse hesap 15 dakika kilitlenir; aynı ağdaki öteki kişiler girmeye devam eder.
- **Yönetici şifresini unutursa:** `docker compose exec emanet python -m emanet.yetki sifre admin` (sunucuda; yeni şifreyi iki kez sorar, hesabı da açar).
- **Claude bağlantısı (MCP) açılacaksa** her anahtarı bir kullanıcıya bağlayın: `EMANET_MCP_ANAHTARLARI=ayse.bt:ANAHTAR`. Claude o kişinin rolüyle çalışır ve araç listesinde yalnız o rolün açabildiği araçları görür; çağrı kapatma, aktarma ve mesaja cevap her seferinde onay ister. Ters vekilde ek bir parola zorunlu değildir; kurum isterse yine konabilir (4. bölüm).

**Veri (ilk açılıştan önce yapın):** eski çağrı dökümünüzü (CSV: tarih, metin, konu, birim, çözen; en az 50, önerilen 300 satır)
bulunduğunuz klasöre koyup veritabanını onunla kurun, sonra uygulamayı başlatın:

```bash
docker compose run --rm -v "$PWD:/girdi:ro" emanet python -m emanet.yerel /girdi/cagrilar.csv --db /veri/kurum.db
docker compose up -d
```

Teknik arıza dökümü de varsa `--dokum /girdi/bakim.csv` ekleyin. **Arıza Defteri** kuruluysa dosya gerekmez: `--dokum https://ariza.kurum.local`
yazın ve komuta `-e EMANET_ARIZA_OKUMA_ANAHTARI=<Arıza Defteri'nin okuma anahtarı>` ekleyin (son 180 gün; Arıza Defteri 0.8.0 ile kişi ve tür adlarıyla). Bu adım atlanırsa Emanet **kurgusal örnek veriyle** açılır;
denemek için uygundur, gerçek kullanımda kayıtlarınız örnek çağrılarla karışır. Örnek veriyle açtıysanız kendi verinize geçmek
için `.env`'de `EMANET_DB`'ye yeni bir ad (ör. `/veri/kurum2.db`) yazıp yukarıdaki komutu o adla çalıştırın.

**2026.12.17 ve öncesinden geçiyorsanız:** örnek veriyle açılmış kurulumda o sürümler veritabanını her gece sıfırlıyordu.
Güncellemeden önce yedek alın: `docker compose exec emanet python -m emanet.yedek al /veri/yedek`.

## 4. HTTPS (ters vekil)

```caddy
# Caddyfile örneği
emanet.kurum.local {
    # Emanet kendi girişini yapar (kullanıcı adı ve şifre). İsterseniz ağ düzeyinde ek bir katman ekleyin:
    # basic_auth { yonetici $2a$14$BURAYA-OZET }   (özet: docker run --rm caddy caddy hash-password --plaintext '...')
    reverse_proxy 127.0.0.1:8000
}
```

nginx'te `proxy_pass http://127.0.0.1:8000;` ile `proxy_set_header Host $host; proxy_set_header X-Forwarded-Proto https;
proxy_set_header X-Forwarded-For $remote_addr;` satırları yeter. Son satır olmazsa bütün çalışanlar tek adres görünür ve istek sınırına birlikte takılır. Ters vekil HTTPS veriyorsa `EMANET_GUVENLI_CEREZ=1` kalsın; yalnız http ile denerken 0 yapın.

**Var olan kurulumda:** `.env` dosyanızda `EMANET_ISTEK_SINIRI=40` ve `EMANET_OKUMA_SINIRI=300` yazıyorsa `400` ve `3000` yapın. Vardiyanız
08-16-24 değilse `EMANET_VARDIYA_SAATLERI=07:00,15:00,23:00` (gündüz, akşam, gece başlangıcı) ekleyin.

## 5. BT için: veri nerede, dışarıya ne gider?

| Soru | Cevap |
|---|---|
| Veri nerede? | `/veri` Docker biriminde (emanet veritabanı). |
| Yedek | `docker compose exec emanet python -m emanet.yedek al /veri/yedek` (çalışırken alınır), sonra `docker compose cp emanet:/veri/yedek ./yedek`. Çalışan veritabanının dosyasını doğrudan kopyalamayın, kopya bozuk çıkabilir. |
| Dışarıya ne gider? | Hiçbir şey. Çağrı yönlendirme modeli sunucuda eğitilir ve çalışır. |
| Kap güvenliği | Kök dosya sistemi salt okunur, Linux yetkileri kapalı, yetki yükseltme yok, bellek ve süreç sınırlı (`compose.yml`). |
| Güncelleme | `.env`'de `SURUM`'u yeni sürüme yazın → `docker compose pull && docker compose up -d` (internetsiz: yeni imaj arşivini `docker load`). Veri birimi korunur. |
| Claude bağlantısı (MCP) | Varsayılan **kapalı** (`EMANET_MCP=0`). Açılırsa erişim anahtarla; ayrıntı depodaki `docs/BAGLAYICI_DIZINI.md` ve README › MCP. |

### Çalışan yazışmaları ve kişi ölçüleri: KVKK ilke kararı 2026/2035

KVKK Kurulu'nun 16.09.2026 tarihli ve 2026/2035 sayılı ilke kararı ([Resmî Gazete, 8 Ekim 2026, sayı 33394](https://www.resmigazete.gov.tr/eskiler/2026/10/20261008-6.pdf))
kurumsal e-postanın yanında kurum içi mesajlaşmayı ve talep yönetim sistemlerini de denetime konu olabilecek iletişim
kanalları arasında sayar. Emanet bunların ikisini de taşır: çağrı metinleri ve çağrıya bağlı Teams benzeri mesajlar
(soru, onay, teyit). Kararın kurulumla ilgili özü:

- **Kademeli:** önce meta veri (kim, hangi konu, ne zaman, kaç kez), içerik en son. İçeriğe ancak meta veri yetmediğinde,
  somut bir şüpheyle ve o iddiayla sınırlı bakılır; kötüye kullanım teknik yolla (filtre, engel) önlenebiliyorsa genel
  denetim hakkı doğmaz (madde 10–11). Emanet'in risk haritası ve kişi ölçüleri yalnız meta veriden türetilir; çağrı
  metni ve mesaj içeriği puana girmez. Emanet çalışanın başka Teams yazışmalarını okumaz; yalnız kendi gönderdiği,
  çağrıya bağlı mesajları tutar (bu sürümde gerçek Teams bağlantısı yok).
- **İçerik okunacaksa gerekçe ve kayıt:** bir kişiyi incelemek için çağrı metnine ya da mesaja bakılacaksa gerekçeyi,
  kimin baktığını ve tarihini kurumun kendi kaydına yazın. Erişim görev tanımıyla sınırlı kişilerde olmalı ve erişim
  kayıtları tutulmalıdır (madde 14). Emanet rol değişikliklerini kaydeder (Kullanıcılar → yetki geçmişi) ama kimin
  hangi çağrının metnini açtığını kaydetmez.
- **Önceden aydınlatma:** çalışanlara verilen aydınlatma metni Emanet'in hangi verileri işlediğini, kişi bazlı
  ölçülerin amacını, kimin gördüğünü (yukarıdaki rol tablosu), içeriğe hangi hallerde bakılacağını ve saklama süresini
  somut olarak yazmalıdır; "sistemler denetlenebilir" gibi genel bir bildirim yetmez (madde 6–7).
- **Açık rıza:** iş ilişkisindeki güç dengesizliği nedeniyle kural olarak öncelikli hukuki dayanak sayılmaz (madde 8).

Bu not hukuki görüş değildir; kurumun hukuk birimiyle değerlendirilmelidir.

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
unless you configure it. Türkiye's KVKK Board principle decision 2026/2035 (Official Gazette 8 October 2026, no. 33394)
covers internal messaging and ticket systems: monitoring is step by step, metadata first, content last and only with a
concrete suspicion; record why and who read content (Emanet does not log content views), and tell employees beforehand.
Emanet's risk scores use metadata only. Not legal advice. Licence: PolyForm Shield 1.0.0 (free for personal, school and internal use).
