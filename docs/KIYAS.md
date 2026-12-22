# Kıyas: gerçek bir servis masası kaydıyla sınama (Aralık 2026)

Sorgu Haritası'nda işe yarayan yöntem burada da uygulandı: uygulamayı kendi ürettiğimiz veriyle değil, başkasının
gerçek verisiyle çalıştır; sonucu, aynı soruyu ayrı yoldan cevaplayan bağımsız bir hesapla karşılaştır; farkı bulunca
kimin haklı olduğuna veriye bakarak karar ver.

## 1. Neyle sınandı

| Kaynak | Ne | Neden bu |
|---|---|---|
| UCI 498, *Incident management process enriched event log* (Amaral ve ark., 2018; CC BY 4.0) | Bir BT şirketinin ServiceNow olay günlüğü: 24.905 çözülmüş olay, 217 çözen, 71 destek grubu, 53 kategori | Emanet'in risk hesabı "kim, hangi konuyu, ne zaman çözdü" ister. Bu veri tam olarak bunu, gerçek bir kurumun dağınıklığıyla veriyor. |
| Bağımsız hesap (`tests/test_kiyas_gercek.py`) | Aynı CSV, Emanet'in kodu kullanılmadan (veritabanı yok, `ice_aktar` yok, `risk` yok) yalnız `csv` ve `Counter` ile okunur; her konu için pay, yetkin sayısı ve puan elle hesaplanır | Emanet'in sonucu doğru mu, yoksa yalnız kendi kendisiyle mi tutarlı? |
| Jira dışa aktarım biçimi | `Created, Resolved, Assignee, Component/s, Team`, tarih `02/Mar/16 4:15 PM` | Kurumların en sık kullandığı ikinci araç |

Veri `tests/veri/servicenow_olaylar.csv.gz` dosyasında (278 KB). Türetme ve atıf: `tests/veri/KAYNAK.md`.

## 2. Önce ne oldu? (gerçek veri ilk kez verildiğinde)

Döküm, kurumun ServiceNow'dan alacağı sütun adlarıyla (`number, opened_at, resolved_at, assignment_group, category,
resolved_by`) yüklendi:

| Sorun | Belirti | Kök neden |
|---|---|---|
| Hiç okunmadı | "Eksik sütun: tarih, birim, konu, cozen, sure_dk" | Döküm okuyucusu yalnız Türkçe sütun adı tanıyordu. Kurum verisi okuyucusu (`yerel.py`) `category` ve `resolved_by`'ı tanıyordu: iki okuyucu, iki ayrı eşanlamlı listesi. |
| Elle Türkçeye çevrilince 666/673 konu kırmızı | "Konuyu düzenli çözen kimse yok" her konuda | Analiz anı dökümün **son kaydına** göre seçiliyordu. Gerçek veride çağrıların %97'si Mart-Mayıs 2016'da, 263'ü Haziran 2016-Şubat 2017'ye dağınık. 90 günlük pencere Şubat 2017'ye kaydı, içi neredeyse boş kaldı. |
| 20.000 satırdan sonrası alınmadı | 24.905 satırın 4.905'i yok | Satır sınırı bir orta boy BT masasının 3 ayından küçüktü. |
| "?" adlı kişi ve konu | Haritada "?" diye bir çözen | ServiceNow dışa aktarımı boş hücreye "?" yazıyor. |
| Sıfır dakikalık çözüm atlandı | "süre sıfırdan büyük olmalı" | Otomatik kapanan olay aynı dakikada çözülür. |
| 2.077 satır atlandı | "birim boş" | Grupsuz çözülmüş olay; çözen kişi belli. |
| Düzeltmeden sonra bile 434 konu kırmızı | Kırmızıların 434/483'ü 90 günde 10'dan az çağrılı konu | Konu = kategori × destek grubu. Yanlış gruba düşüp orada kapanan 1-2 olay ayrı bir "konu" oluşturuyor ve hepsi "kimse düzenli çözmüyor" diye kırmızı. Asıl 49 kırmızıyı gömüyordu. |
| Eşit puanda küçük konu önde | İlk sıradaki 80 puanlı konu 6 çağrılı, 401 çağrılı olan aşağıda | Eşitlikte ada göre sıralanıyordu. |
| Her konuda "akşam, gece vardiyasında bilen yok" | Gündüz çalışan bir BT masasında anlamsız uyarı | Uyarı, birimin hiç çalışmadığı vardiyaları da sayıyordu. |

## 3. Ne değişti

| Değişiklik | Nerede | Kanıt (test) |
|---|---|---|
| Sütun adları, tarih biçimleri ve boş değer işaretleri **tek yerde**: Türkçe, ServiceNow ve Jira adları; `29-02-2016 01:16` ve `02/Mar/16 4:15 PM` biçimleri; `?`, `-`, `N/A`, `NULL` boş sayılır. Aynı hedefe iki sütun uyarsa sıra kazanır (`resolved_by` > `assigned_to`). | `emanet/sutunlar.py` (ice_aktar ve yerel ikisi de kullanır) | `test_ham_servicenow_dokumu_olduğu_gibi_okunur`, `test_jira_disa_aktarimi_ve_atanan_cozen_sayilir` |
| Süre yoksa açılış ve kapanıştan hesaplanır; 0 dakika 1 dk sayılır; çözen sütunu yoksa atanan kişi çözen sayılır ve bu söylenir. | `ice_aktar.oku` | aynı |
| Birimi boş satırda çözenin dökümde en sık geçtiği birim kullanılır (2.072 satır kurtuldu). | `ice_aktar.oku` | bağımsız hesap aynı kuralı ayrıca uygular |
| Atlanan satırlar nedenine göre sayılır ("çözen boş: 633"). | `ice_aktar.oku`, arayüz | aynı |
| Analiz anı: çağrıların en yoğun olduğu 90 günlük dönemin sonu (en yoğunun %95'ine ulaşan en geç pencere); dışarıda kalan çağrı sayısı söylenir. | `ice_aktar.analiz_ani` | `test_pencere_en_yogun_doneme_oturur` |
| **Seyrek konu:** 90 günde 5'ten az çözülmüş, kritikliği 3 olmayan konu "Az veri" seviyesindedir; kırmızı/sarı/yeşil sayımına, ortalamaya ve eğitim planına girmez. Kritiklik 3 olan nadir konu (yılda birkaç kez gelen ama durduran iş) kurala girmez. | `risk.SEYREK_ESIK`, `risk.seyrek_mi` | `test_seyrek_konular_kirmiziyi_gommez` |
| Eşit puanda çok çağrılı konu önce; listede "90 günde N çözüm" yazılır. | `risk.risk_haritasi`, arayüz | `test_yonetici_once_buyugu_gorur` |
| Vardiya uyarısı yalnız birimin çalıştığı vardiyalar için. | `risk.risk_haritasi` | demo testleri değişmedi |
| Satır sınırı 20.000 → 60.000; döküm isteği 6 MB'a kadar (öteki istekler 2,2 MB'ta kalır). | `ice_aktar.EN_FAZLA_SATIR`, `api.DOKUM_GOVDE_SINIRI` | `test_kaynak_denetimi_govde_ve_mcp_anahtari`, `test_sure_butcesi` (24.905 satır < 20 sn; yerelde ~4 sn) |

## 4. Sonuç: bağımsız hesapla karşılaştırma

Düzeltmeden sonra aynı döküm, hiçbir elle çevirme yapılmadan yüklendi:

- 24.905 satırın 24.185'i okundu; 720'si nedeniyle atlandı (çözen boş 633, birim ve çözen boş 75, …).
- Pencere 2016-03-07 – 2016-06-04; dışında kalan 1.710 çağrı puana girmedi ve bu ekranda yazılı.
- 674 konudan 388'i "Az veri"; puanlanan 286 konu: **95 yüksek, 128 orta, 63 düşük**.
- Puanlanan 286 konunun **hepsinde** çözüm sayısı, yetkin kişi sayısı, en çok çözenin payı ve puan, Emanet'in kodunu
  kullanmayan hesapla birebir aynı.
- Gerçek bir yoğunlaşma bulundu: 401 olayın %99,5'ini tek kişinin çözdüğü konu (Category 51 · Group 64) listenin başında.

### Tartışılan bir sonuç (değiştirilmedi)

122 çağrılı bir konuda (Category 42 · Group 23) bir kişi %91'ini çözüyor ama 3 kişi daha en az 3'er çözüm yapmış.
Emanet bunu **orta** (54) puanlıyor: bilgi tek kişide değil, yük tek kişide. "Ya giderse" ekranı bu durumda yedeklerin
yükü taşıyıp taşıyamayacağını gösterir. Puan formülü değiştirilmedi; ama bu, mülakatta "neden kırmızı değil?" sorusunun
cevabıdır: Emanet bilgi bağımlılığını ölçer, kapasiteyi değil.

## 5. Bilerek yapılmayanlar

- **Usta'nın konu ve kişi modeli gerçek veriyle sınanmadı.** UCI 498'de çağrı metni yok (yalnız kategori ve belirti
  kodu). Türkçe metinli, çözeni belli, açık lisanslı bir çağrı veri seti bulunamadı. README'deki model başarısı
  (konu %91) sentetik veri üzerindedir ve orada böyle yazılıdır.
- Veri seti depoya tam kondu (lisans izin veriyor, 278 KB). Ham olay günlüğü (UCI'deki 141.712 satır) konmadı.

## 6. Tekrarlamak için

```bash
.venv/bin/python -m pytest -q tests/test_kiyas_gercek.py
# Kendi ServiceNow dökümünle: Emanet → Ekibim → "Çağrı dökümünü yükle" (sütun adlarını değiştirmeden)
```

## 7. Ders

Kendi üreticimizin verisi, kendi varsayımlarımızı taşır: tarihler hep yoğun, adlar hep dolu, her konu her gün çağrı alıyor.
Gerçek veride bunların hiçbiri yok. İlk denemede ekranın %99'u kırmızıydı ve hiçbir test bunu yakalamamıştı; çünkü
testler de aynı üreticinin verisini kullanıyordu. **Bağımsız referans iki şey sağlar: gerçek veri varsayımı kırar,
ayrı yazılmış hesap da düzeltmenin doğru olduğunu gösterir.**


## Tipik süre: ortalama değil ortanca (22 Aralık 2026)

Aynı ServiceNow kaydında en az 30 çağrısı olan 30 konunun 27'sinde ortalama çözüm süresi ortancanın en az iki katı; bir
konuda ortanca 0,3 saat, ortalama 87 saat. Emanet "benzer çağrılar", reçete adayları, plan takibi ve kartlı/kartsız
karşılaştırmasında ortalama yazıyordu; işletme ölçüleri (`olcum.py`) zaten ortancaydı. Hepsi ortancaya geçti
(`ogrenme.ortanca_dk`, test `tests/test_tipik_sure.py`). MCP ve API alanlarının adı `ort_…` yerine `ortanca_…` oldu.

Demo verisi gerçekten daha düzenlidir: demoda çağrıların %90'ı 2,3 saat içinde kapanır (ortanca 0,5 saat), gerçek
kayıtta ortanca 16 saat, %90'lık dilim 361 saattir. Demo tek bir depoda sahayı durduran acil sorunları anlatır, kayıt
ise bir BT şirketinin bütün taleplerini; bu yüzden süreler eşitlenmedi. Demodaki süreler hedef ya da ölçüt değildir.
