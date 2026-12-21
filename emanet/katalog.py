"""Yıldız Ev & Yaşam deposunun sabit tanımları: birimler, kişiler, konular.

Buradaki her şey kurgudur. Kişi adları ve rakamlar gerçek bir şirkete ait değildir.

Kategori alanları:
  kod, ad, birim, kritiklik (1-3), anahtar (karşılaştırma için kural tabanlı yöntemin kelimeleri),
  aciklama (netleştirme sorusunda görünür), ogrenme (saat), sure (dk),
  hacim (göreli çağrı sıklığı), alt / sablonlar (çağrı metni kalıpları),
  agirlik (kim ne oranda çözer; "*" = birimdeki diğer herkes),
  kart (yazılı çözüm kartı; None ise konu yazısızdır), beyan (kâğıtta yetkin görünenler)
"""
import json
from pathlib import Path


BIRIMLER = ["BT Destek", "Depo Sistemleri", "Bakım", "İdari İşler", "İSG ve Kalite"]

ACAN_BIRIMLER = ["Mal Kabul", "Depolama", "Toplama", "Paketleme", "Sevkiyat", "İade"]

VARDIYALAR = {"gunduz": "Gündüz (08-16)", "aksam": "Akşam (16-24)", "gece": "Gece (00-08)"}

# Kişiler ortak Yıldız Ev & Yaşam evreninden gelir (emanet/evren.json, kaynak ysfdurak.com/sablonlar/evren): BT destek,
# depo sistemleri, Gebze bakım teknisyenleri, idari işler, İSG ve kalite. Ad, unvan, vardiya ve depo bütün projelerde
# aynıdır (Arıza Defteri'ndeki Murat Kaya burada da sorter'ı bilen teknisyendir). (ad, birim, rol, vardiya)
EVREN = json.loads((Path(__file__).with_name("evren.json")).read_text(encoding="utf-8"))
_AD = {k["kod"]: k["ad"] for k in EVREN["kisiler"]}
_VARDIYA = {1: "gunduz", 2: "aksam", 3: "gece", None: "gunduz"}
_BIRIM = {"BT Destek": "BT Destek", "Depo Sistemleri": "Depo Sistemleri", "Teknik İşler ve Bakım": "Bakım",
          "İdari İşler": "İdari İşler", "İSG ve Kalite": "İSG ve Kalite"}
# Sıra sabittir (kişi numarası ve örnek veri bu sıraya bağlı): BT destek, depo sistemleri, bakım, idari işler, İSG ve kalite.
_SIRA = ["K-DAKSOY", "K-KAYDEMIR", "K-TDEMIR", "K-SKOC", "K-OYILDIZ", "K-GARSLAN",
         "K-EKAYA", "K-MOZKAN", "K-DGUNES", "K-ZAYDIN", "K-ETUNCER", "K-HPOLAT",
         "K-MKAYA", "K-SAYDIN", "K-BSAHIN", "K-ECELIK", "K-HYILDIZ", "K-UTEKIN", "K-ODEMIR", "K-FERDEM",
         "K-AKARACA", "K-MBULUT", "K-SYAVUZ", "K-NTAN",
         "K-ESAHIN", "K-EKESKIN", "K-VSEZER", "K-IACAR"]
_KOD = {k["kod"]: k for k in EVREN["kisiler"]}
_EVREN_KISI = [_KOD[k] for k in _SIRA]
assert all(k["birim"] in _BIRIM for k in _EVREN_KISI)
KISILER = [(k["ad"], _BIRIM[k["birim"]], k["unvan"], _VARDIYA[k["vardiya"]]) for k in _EVREN_KISI]

YERLER = ["A koridoru", "B koridoru", "C koridoru", "mezanin katı", "paketleme hattı 2",
          "paketleme hattı 4", "mal kabul rampası 3", "sevkiyat rampası 7", "iade alanı",
          "toplama istasyonu 5", "yüksek raf bölgesi", "ofis katı"]

# Tesisler (lokasyon) evrenin depolarıdır; ilki merkez. Bir tesisin içindeki alanlar YERLER'dir (koridor, rampa…).
# Demo, BT ve bakım ekibinin yerinde çalıştığı üç tesisi gösterir (Ankara'nın BT desteği uzaktan verilir).
LOKASYONLAR = [d["ad"] for d in EVREN["depolar"] if d["kod"] in ("GBZ", "TZL", "IZM")]
# Merkez dışındaki tesislerde yerinde çalışan personel; diğer herkes merkezde
_DEPO = {d["kod"]: d["ad"] for d in EVREN["depolar"]}
KISI_LOKASYON = {k["ad"]: _DEPO[k["depo"]] for k in _EVREN_KISI if k["depo"] in _DEPO and k["depo"] != EVREN["depolar"][0]["kod"]}

# Çağrı alanları: işe hangi ekip bakar. Alan konudan değil belirtiden belirlenir: terminal donuyorsa WMS ekibi,
# açılmıyorsa donanım ekibi. Kişi formda alanı seçebilir; belirti cevabı seçimin önüne geçer (daha güvenilir).
ALANLAR = {"donanim": ("Donanım", "cihaz açılmıyor, kırık, şarj, kâğıt ve ribon"),
           "ag": ("Ağ", "Wi-Fi, bağlantı kopması"),
           "wms": ("WMS", "dalga, adres, stok; terminal ekranı donuyor, oturum"),
           "erp": ("ERP ve raporlama", "aktarım, entegrasyon, rapor"),
           "bt": ("BT genel", "hesap, şifre, e-posta, kurulum, yetki")}
KONU_ALANI = {"EL_TERMINALI": "donanim", "ETIKET_YAZICI": "donanim", "BILGISAYAR": "donanim", "BARKOD": "donanim",
              "WIFI": "ag", "ADRES_HATASI": "wms", "STOK_FARKI": "wms", "DALGA": "wms",
              "ENTEGRASYON": "erp", "RAPOR": "erp",
              "EPOSTA": "bt", "SIFRE_HESAP": "bt", "YETKI_TALEBI": "bt", "YAZILIM_KURULUM": "bt"}
# Belirti → alan (formdaki "Ne oluyor?" cevabı). Konunun varsayılan alanını değiştirir.
BELIRTI_ALANI = {
    "EL_TERMINALI": {"belirti": {"Açılmıyor": "donanim", "Şarj olmuyor": "donanim",
                                 "Ekran kırık ya da dokunmatik çalışmıyor": "donanim",
                                 "Ekran donuyor ya da uygulama kapanıyor": "wms", "Oturum açılmıyor": "wms",
                                 "Ağa bağlanmıyor": "ag"}},
    "BARKOD": {"belirti": {"Tek üründe": "wms", "Bütün ürünlerde": "donanim", "Yalnız bir cihazda": "donanim"}},
    "BILGISAYAR": {"belirti": {"Çok yavaş": "bt"}},
}
# Hangi ekip hangi alana bakar (demo). Bir kişi birden çok alanda olabilir.
ALAN_UYELERI = {"donanim": ["Deniz Aksoy", "Kaan Aydemir", "Selin Koç", "Onur Yıldız", "Gizem Arslan"],
                "ag": ["Tolga Demir", "Kaan Aydemir", "Selin Koç"],
                "wms": ["Elif Kaya", "Derya Güneş", "Zeynep Aydın", "Hakan Polat"],
                "erp": ["Murat Özkan", "Emre Tuncer"],
                "bt": ["Deniz Aksoy", "Kaan Aydemir", "Tolga Demir", "Selin Koç", "Onur Yıldız", "Gizem Arslan"]}
# BT müdürü: çağrı atanmaz; ikinci kez aktarılan ya da ekibi bilinmeyen çağrıda karar verir (demo)
KOORDINATOR = (_AD["K-ACELIK"], "BT Destek", "BT Müdürü", "gunduz")

# Yerinde müdahale isteyen alanlar: atama önce o tesisteki kişiye bakar
YERINDE_ALANLAR = {"donanim", "ag"}

# Cihaz envanteri (demo). Gerçekte demirbaş/envanter sisteminden gelir; yerel kurulumda boştur ve
# formda model sorulur. Numara cihazın üstündeki etikettir; tekrarlayan arıza bu numarayla izlenir.
YAZICI_MODELLERI = ["Zebra ZT410", "Zebra ZD621", "Honeywell PM43"]
TERMINAL_MODELLERI = ["Zebra TC52", "Honeywell CT40"]
CIHAZLAR: dict[str, dict] = {
    **{f"YZ-{i:02d}": dict(tur="yazici", model=YAZICI_MODELLERI[0 if i <= 6 else 1 if i <= 10 else 2],
                           yer=YERLER[[4, 5, 6, 7, 8, 9, 4, 3, 5, 6, 7, 8][i - 1]]) for i in range(1, 13)},
    **{f"EL-{i:03d}": dict(tur="terminal", model=TERMINAL_MODELLERI[0 if i <= 20 else 1], yer=None) for i in range(1, 31)},
}
# Merkez dışındaki cihazlar (gerisi Gebze Ana Dağıtım Merkezi)
for _n, _l in {"YZ-11": "Tuzla Aktarma Deposu", "YZ-12": "İzmir Bölge Deposu", "EL-026": "Tuzla Aktarma Deposu",
               "EL-027": "Tuzla Aktarma Deposu", "EL-028": "Tuzla Aktarma Deposu", "EL-029": "İzmir Bölge Deposu",
               "EL-030": "İzmir Bölge Deposu"}.items():
    CIHAZLAR[_n]["lokasyon"] = _l
for _d in CIHAZLAR.values():
    _d.setdefault("lokasyon", LOKASYONLAR[0])

# Demo verisinde son ayda sık arızalanan cihazlar (Bugün sayfasındaki "tekrarlayan arıza" uyarısı için)
SORUNLU_CIHAZLAR = {"YZ-07": 6, "EL-014": 25}
# Barkod sorununun sahadaki söylenişi (veri_uret._terminal_barkod)
TERMINAL_BARKOD_SABLONLARI = [
    "Terminal barkod okumuyor.", "El terminali barkodu okumuyor, toplama durdu.",
    "Terminal ürünün barkodunu görmüyor.", "El terminaliyle okutuyorum, barkodu okumuyor.",
    "Terminal koli barkodunu okumadı, elle giriyoruz.", "Okuyucu barkodu okumuyor, diğer ürünlerde de aynı.",
]
CIHAZ_KONULARI = {"ETIKET_YAZICI": "YZ", "EL_TERMINALI": "EL"}

# Ayrıntı vermeyen çağrılar: gerçek hayatta da bir kısmı böyle yazılır. Model bunlarda emin olamaz ve sorar.
GENEL_SABLONLAR = ["Sistem hata veriyor, devam edemiyorum.", "Ekranda hata çıktı, bakılması lazım.",
                   "Çalışmıyor, acil bakar mısınız?", "Program açılmıyor.", "Bir sorun var, iş durdu.",
                   "Yine aynı hata çıktı."]

ON_EKLER = ["", "", "", "Merhaba, ", "Acil! ", "Arkadaşlar ", "İyi çalışmalar, "]
SON_EKLER = ["", "", "", " Yardım rica ederim.", " Vardiya başından beri devam ediyor.",
             " İş bekliyor.", " Bakabilir misiniz?", " Dün de olmuştu."]

# Usta'nın konuları (sistemsel çağrılar). Her konu birkaç "alt sorun"dan oluşur.
# Alt sorunun kendi cümle kalıpları, kendi çözüm yolu ve çoğu zaman kendi uzmanı vardır.
# Makine öğrenmesi modeli konuyu, kişiyi ve çözüm yolunu bu farklardan öğrenir.
#   alt.cozum   : olası çözüm yolları (ilki en sık kullanılan)
#   alt.agirlik : kim ne oranda çözer; yoksa konunun ağırlığı kullanılır
#   not_orani   : çözülen çağrıların yüzde kaçına çözüm notu yazılır
USTA_KATEGORILERI = [
    dict(kod="EL_TERMINALI", ad="El terminali bağlanmıyor", birim="BT Destek", kritiklik=3,
         anahtar="el terminali,terminal,rf,oturum", ogrenme=4, sure=20, hacim=9,
         aciklama="El terminali açılıyor ama sisteme veya ağa bağlanmıyor, oturum düşüyor.",
         alt=[
             dict(sablonlar=["{yer} tarafında {no} numaralı el terminali ağa bağlanmıyor.",
                             "{no} no'lu RF terminal ağa bağlanamadı uyarısı veriyor.",
                             "Terminal şarjda ama açılınca bağlantı yok diyor, {yer}.",
                             "El terminalinde Wi-Fi simgesi çarpı gösteriyor."],
                  cozum=["Ayarlar > Ağ bölümünden depo ağını unut\nŞifreyi yeniden girip bağlan\nUygulamaya yeniden giriş yaptır",
                         "Terminali yeniden başlat\nAğ profilini BT yönetim panelinden yeniden gönder"]),
             dict(sablonlar=["El terminali sürekli oturumdan atıyor, okutma yapamıyoruz.",
                             "El terminalinde uygulama açılmıyor, beyaz ekranda bekliyor.",
                             "Terminal oturum açarken giriş ekranında takılıyor.",
                             "Terminaldeki depo uygulaması okuttuğum anda kapanıyor."],
                  cozum=["Uygulamayı kapat, önbelleğini temizle\nUygulamanın güncel sürümünü yükle\nKullanıcıya yeniden giriş yaptır",
                         "Cihazdaki eski kullanıcı oturumunu yönetim panelinden sonlandır\nYeniden giriş yaptır"],
                  agirlik={"Selin Koç": 30, "Deniz Aksoy": 30, "*": 6}),
             dict(sablonlar=["El terminali şarj tutmuyor, bir saatte bitiyor.",
                             "Terminalin tetik tuşu basmıyor, okutamıyoruz.",
                             "{no} numaralı terminalin ekranı çatlamış, dokunmatik çalışmıyor.",
                             "Terminalin bataryası şişmiş görünüyor."],
                  cozum=["Yedek terminal teslim et\nArızalı cihazı servis formuyla kayda al\nBatarya veya tuş takımı değişimi için servise gönder"],
                  agirlik={"Kaan Aydemir": 40, "Gizem Arslan": 20, "*": 5}),
         ],
         kart=dict(baslik="El terminali bağlantı sıfırlama",
                   adimlar="Terminali kapatıp aç, Wi-Fi simgesini kontrol et\nAyarlar > Ağ bölümünden depo ağını unut ve yeniden bağlan\nUygulamayı kapat, önbelleği temizle, yeniden oturum aç\nDüzelmezse yedek terminal ver ve cihazı BT'ye teslim et",
                   kok_neden="Ağ profili bozulması veya uygulama önbelleği")),
    dict(kod="ETIKET_YAZICI", ad="Etiket yazıcısı yazdırmıyor", birim="BT Destek", kritiklik=3,
         anahtar="yazıcı,etiket yazıcı,ribon,kağıt sıkış,printer", ogrenme=3, sure=25, hacim=8,
         aciklama="Etiket veya irsaliye yazıcısı çıktı vermiyor, kağıt ya da ribon sorunu var.",
         agirlik={"Kaan Aydemir": 40, "Selin Koç": 35, "*": 4},
         alt=[
             dict(sablonlar=["Yazıcı etiketleri boş çıkarıyor, ribon bitmiş olabilir.",
                             "Koli etiketi yazıcısında kağıt sıkıştı, çıktı alamıyoruz.",
                             "{yer} etiket yazıcısı kırmızı ışık yakıyor, kapak uyarısı var.",
                             "Etiket rulosu takıldı ama yazıcı kağıt yok diyor."],
                  cozum=["Ribon ve etiket rulosunu kontrol et, gerekiyorsa değiştir\nKapağı kapatıp kalibrasyon tuşuna 3 saniye bas\nTest etiketi bas",
                         "Sıkışan etiketi çıkar\nBaskı kafasını alkollü bezle sil\nTest etiketi bas"]),
             dict(sablonlar=["Yazıcı çevrimdışı görünüyor, {yer}.",
                             "Etiket yazıcısı kuyruğa alıyor ama basmıyor.",
                             "Yazıcıya ağdan ulaşılamıyor, IP değişmiş olabilir.",
                             "Yeni etiket yazıcısı sisteme tanımlı değil."],
                  cozum=["Yazıcının ağ kablosunu ve IP adresini kontrol et\nYazdırma sunucusunda kuyruğu temizle\nSürücüyü yeniden yükle, test etiketi bas"],
                  agirlik={"Tolga Demir": 40, "Onur Yıldız": 35, "*": 3}),
             dict(sablonlar=["Etiketlerdeki barkod soluk çıkıyor, okunmuyor.",
                             "Etiket kayık basılıyor, yazılar kenardan taşıyor.",
                             "İrsaliye yazıcısı yarım basıp duruyor."],
                  cozum=["Baskı yoğunluğunu artır\nEtiket boyutu ayarını kontrol et ve yeniden kalibre et\nBaskı kafası aşınmışsa değişim talebi aç"]),
         ],
         kart=dict(baslik="Etiket yazıcısı temel kontrol",
                   adimlar="Kapak açılıp ribon ve etiket rulosu kontrol edilir\nBaskı kafası alkollü bezle silinir\nYazıcı kuyruğu temizlenir, test etiketi basılır\nKalibrasyon tuşuna 3 saniye basılır",
                   kok_neden="Ribon bitmesi veya sensör kalibrasyonu")),
    dict(kod="SIFRE_HESAP", ad="Şifre ve hesap kilidi", birim="BT Destek", kritiklik=1,
         anahtar="şifre,parola,hesap kilit,kullanıcı adı,giriş yapamıyorum", ogrenme=1, sure=10, hacim=10,
         aciklama="Kullanıcı şifresini unutmuş, hesabı kilitlenmiş ya da yeni kullanıcı açılacak.",
         alt=[
             dict(sablonlar=["Şifremi unuttum, sisteme giriş yapamıyorum.",
                             "Hesabım kilitlendi, üç kez yanlış girmişim.",
                             "Parola süresi dolmuş, değiştiremiyorum.",
                             "Kullanıcı hesabı kilitli uyarısı alıyorum."],
                  cozum=["Kimliği sicil numarasıyla doğrula\nYönetim panelinden hesap kilidini aç\nGeçici şifre ver, ilk girişte değiştirmesini iste"]),
             dict(sablonlar=["Yeni başlayan arkadaş için kullanıcı adı ve şifre gerekiyor.",
                             "Yeni personelin depo uygulamasında yetkisi yok.",
                             "Bölüm değiştiren arkadaşın yetkileri güncellenmeli."],
                  cozum=["İK'dan gelen işe giriş kaydını kontrol et\nKullanıcıyı aç, görevine uygun yetki rolünü ata\nİlk giriş bilgisini amirine ilet"],
                  agirlik={"Deniz Aksoy": 45, "Selin Koç": 20, "*": 4}),
         ],
         kart=dict(baslik="Şifre sıfırlama",
                   adimlar="Kullanıcının kimliği sicil numarasıyla doğrulanır\nYönetim panelinden hesap kilidi açılır\nGeçici şifre verilir, ilk girişte değiştirmesi istenir",
                   kok_neden="Unutulan veya süresi dolan şifre")),
    dict(kod="WIFI", ad="Kablosuz ağ kopması", birim="BT Destek", kritiklik=2,
         anahtar="wifi,wi-fi,kablosuz,ağ kop,internet,çekmiyor", ogrenme=6, sure=40, hacim=5,
         aciklama="Belirli bir bölgede kablosuz ağ çekmiyor veya sık kopuyor.",
         agirlik={"Tolga Demir": 70, "Onur Yıldız": 15, "*": 3}, not_orani=0.3,
         alt=[
             dict(sablonlar=["{yer} bölgesinde kablosuz ağ sürekli kopuyor.",
                             "Wi-Fi çekmiyor, tüm cihazlar aynı anda düştü, {yer}.",
                             "Kablosuz ağ {yer} tarafında hiç görünmüyor.",
                             "Erişim noktasının ışığı yanmıyor, {yer}."],
                  cozum=["Bölgedeki erişim noktasını yönetim konsolundan bul\nErişim noktasını uzaktan yeniden başlat\nDüzelmezse PoE switch portunu kapatıp aç"]),
             dict(sablonlar=["İnternet çok yavaş, sayfalar açılmıyor.",
                             "Ağ bağlantısı gidip geliyor, bütün depoda yavaşlık var.",
                             "Sistem ekranları geç açılıyor, ağ yavaş olabilir."],
                  cozum=["Ana switch üzerindeki trafiği kontrol et\nBant genişliğini aşan cihazı bul ve sınırla\nOmurga bağlantısında hata varsa servis sağlayıcıya kayıt aç"]),
         ]),
    dict(kod="BILGISAYAR", ad="Bilgisayar ve ekran arızası", birim="BT Destek", kritiklik=1,
         anahtar="bilgisayar,ekran,monitör,klavye,fare,açılmıyor,donuyor", ogrenme=3, sure=30, hacim=6,
         aciklama="Masaüstü bilgisayar, ekran, klavye veya fare çalışmıyor.",
         alt=[
             dict(sablonlar=["{yer} bilgisayarı açılmıyor, güç ışığı yanmıyor.",
                             "Ekran görüntü vermiyor, bilgisayar çalışıyor gibi.",
                             "Klavye bazı tuşlara basmıyor, değişmesi lazım.",
                             "Monitörde çizgiler çıktı, {yer}."],
                  cozum=["Güç ve ekran kablolarını kontrol et\nFarklı prizde dene\nArızalı parçayı yedekle değiştir"]),
             dict(sablonlar=["Bilgisayar çok donuyor, her işlemde bekliyoruz.",
                             "Bilgisayar açılıyor ama masaüstü gelmesi on dakika sürüyor.",
                             "Bilgisayar sürekli güncelleme yapıp yeniden başlıyor."],
                  cozum=["Disk doluluğunu ve açılışta çalışan programları kontrol et\nBekleyen güncellemeleri tamamla\nGerekirse cihazı yeniden kurulum listesine al"],
                  agirlik={"Onur Yıldız": 40, "Deniz Aksoy": 20, "*": 5}),
         ],
         kart=dict(baslik="Bilgisayar açılmıyor kontrol listesi",
                   adimlar="Güç kablosu ve priz kontrol edilir\nEkran kablosu çıkarılıp takılır\nFarklı bir prizde denenir\nAçılmıyorsa yedek cihaz verilir",
                   kok_neden="Gevşek kablo veya güç kaynağı")),
    dict(kod="EPOSTA", ad="E-posta ve takvim sorunu", birim="BT Destek", kritiklik=1,
         anahtar="e-posta,eposta,mail,outlook,takvim,posta kutusu", ogrenme=2, sure=15, hacim=4,
         aciklama="E-posta gönderilemiyor, alınamıyor ya da posta kutusu dolmuş.",
         alt=[
             dict(sablonlar=["Outlook açılmıyor, profil yüklenemedi diyor.",
                             "E-posta gönderemiyorum, giden kutusunda bekliyor.",
                             "Takvim davetleri görünmüyor."],
                  cozum=["Outlook'u güvenli modda aç\nYeni posta profili oluştur\nTakvim ve klasörlerin eşitlendiğini kontrol et"],
                  agirlik={"Deniz Aksoy": 40, "*": 8}),
             dict(sablonlar=["Posta kutum dolmuş, yeni mail alamıyorum.",
                             "Mail ekleri açılmıyor.",
                             "Kutu dolu uyarısı geliyor, eski mailleri ne yapayım?"],
                  cozum=["Eski e-postaları arşiv klasörüne taşı\nBüyük ekli e-postaları sil\nKota artışı gerekiyorsa talep aç"]),
         ]),
    dict(kod="ADRES_HATASI", ad="WMS adres ve yerleştirme hatası", birim="Depo Sistemleri", kritiklik=2,
         anahtar="adres,yerleştirme,lokasyon,göz,raf adresi", ogrenme=5, sure=30, hacim=8,
         aciklama="Sistem ürünü yanlış adrese yönlendiriyor veya adres dolu, kapalı ya da tanımsız görünüyor.",
         alt=[
             dict(sablonlar=["Sistem koliyi dolu olan adrese yönlendiriyor, {yer}.",
                             "Raf adresi kapalı görünüyor ama göz boş.",
                             "Ürün yanlış lokasyona yerleştirilmiş görünüyor, düzeltemiyorum."],
                  cozum=["Adresi WMS'te sorgula, durum ve doluluğu kontrol et\nGözü fiziksel olarak kontrol ettir\nAdres durumunu 'açık' yap, yerleştirme görevini yeniden tetikle",
                         "Adreste sayım görevi aç\nSayım sonucuna göre adres stoğunu düzelt"]),
             dict(sablonlar=["Okuttuğum adres sistemde tanımsız çıkıyor.",
                             "Yeni kurulan raflar sistemde yok, adres okutunca hata veriyor.",
                             "Adres etiketi ile sistemdeki adres uyuşmuyor."],
                  cozum=["Adres ana verisinde rafı ve gözleri tanımla\nAdres etiketlerini yeniden bas\nYeni adresleri yerleştirme stratejisine ekle"],
                  agirlik={"Derya Güneş": 45, "Hakan Polat": 20, "*": 4}),
             dict(sablonlar=["Yerleştirme önerisi çıkmıyor, uygun adres bulunamadı diyor.",
                             "Mezanin katına hiç yerleştirme önerilmiyor.",
                             "Yüksek raf gözlerine sistem koli göndermiyor, hep zemin dolduruluyor."],
                  cozum=["Bölgenin hacim ve ağırlık kapasite parametrelerini kontrol et\nÜrün kartındaki koli ölçülerini doğrula\nYerleştirme stratejisinde bölge önceliğini düzelt"],
                  agirlik={"Elif Kaya": 55, "Derya Güneş": 20, "*": 3}),
         ],
         kart=dict(baslik="Adres durumu düzeltme",
                   adimlar="WMS'te adres sorgulanır, durum ve doluluk kontrol edilir\nFiziksel göz kontrol ettirilir\nAdres durumu 'açık' yapılır, gerekiyorsa sayım görevi açılır\nYerleştirme görevi yeniden tetiklenir",
                   kok_neden="Adres durumu ile fiziksel durum uyuşmazlığı")),
    dict(kod="STOK_FARKI", ad="Stok uyuşmazlığı", birim="Depo Sistemleri", kritiklik=2,
         anahtar="stok,sayım,fark,eksik,fazla,envanter,bakiye", ogrenme=6, sure=45, hacim=7,
         aciklama="Sistemdeki stok ile raftaki ürün sayısı tutmuyor.",
         alt=[
             dict(sablonlar=["Sistemde 12 koli görünüyor, rafta 9 var.",
                             "Toplama sırasında ürün gözde yok, stok var görünüyor.",
                             "Sayım farkı çıktı, düzeltme yapılması lazım.",
                             "Envanterde fazla çıkan ürün için hareket bulamıyorum."],
                  cozum=["Ürünün son 10 hareketini listele\nKomşu gözleri ve bekleme alanını kontrol ettir\nSayım görevi aç, sonucu onayla"]),
             dict(sablonlar=["Stok eksi bakiyeye düşmüş, sevk edemiyoruz.",
                             "Aynı koli iki kez çıkış görmüş, stok eksiye geçti.",
                             "Mal kabul iptali stoğu eksiye düşürdü."],
                  cozum=["Hatalı hareketi bul\nHareketi ters kayıtla iptal et\nEksi bakiye kalmadığını kontrol et, sevki serbest bırak"],
                  agirlik={"Zeynep Aydın": 40, "Elif Kaya": 25, "*": 4}),
         ],
         kart=dict(baslik="Stok farkı inceleme",
                   adimlar="Ürünün son 10 hareketi listelenir\nKomşu gözler ve bekleme alanı kontrol ettirilir\nSayım görevi açılır, sonuç onaylanır\nFark devam ediyorsa stok düzeltme kaydı girilir",
                   kok_neden="Yanlış göze yerleştirme veya okutulmadan alma")),
    dict(kod="DALGA", ad="Sipariş dalgası açılmıyor", birim="Depo Sistemleri", kritiklik=3,
         anahtar="dalga,wave,sipariş serbest,toplama listesi,görev oluşmuyor,tahsis", ogrenme=10, sure=35, hacim=6,
         aciklama="Siparişler toplamaya serbest bırakılamıyor, dalga oluşmuyor ya da görev düşmüyor.",
         agirlik={"Elif Kaya": 97, "*": 0.3}, not_orani=0.3,
         beyan=["Elif Kaya", "Derya Güneş", "Zeynep Aydın", "Hakan Polat"],
         alt=[
             dict(sablonlar=["Sipariş dalgası açılmıyor, toplama görevleri düşmedi.",
                             "Dalga oluşturuyorum ama görev oluşmuyor, siparişler bekliyor.",
                             "Wave planlama ekranı hata veriyor, toplama durdu.",
                             "Toplama listesi boş geliyor, siparişler serbest bırakılamıyor."],
                  cozum=["Dalga planlama işinin kilitli kalıp kalmadığını kontrol et\nKilitli dalgayı iptal et\nSiparişleri yeni dalgada yeniden serbest bırak",
                         "Dalga şablonundaki kesim saatini kontrol et\nGeçmiş saatte kalan şablonu güncelle\nDalgayı yeniden oluştur"]),
             dict(sablonlar=["Siparişler tahsis edilemedi uyarısı veriyor, dalga kapanmıyor.",
                             "Yeni dalgada siparişlerin yarısı görev almadı.",
                             "Stok var ama sipariş tahsis edilemiyor, rezerve görünüyor."],
                  cozum=["Tahsis edilemeyen siparişlerin listesini çıkar\nEski dalgalarda asılı kalan rezervleri serbest bırak\nSiparişleri yeniden tahsis et"]),
         ]),
    dict(kod="BARKOD", ad="Barkod okunmuyor", birim="Depo Sistemleri", kritiklik=2,
         anahtar="barkod,okumuyor,okutma,karekod,tanımsız barkod", ogrenme=3, sure=20, hacim=7,
         aciklama="Ürün veya koli barkodu okunmuyor ya da sistemde tanımsız çıkıyor.",
         alt=[
             dict(sablonlar=["Ürün barkodu okunmuyor, tanımsız barkod diyor.",
                             "Tedarikçi kolisindeki barkod sistemde yok.",
                             "Karekod okutuluyor ama sistem kabul etmiyor."],
                  cozum=["Barkodu elle girerek ürün kartını ara\nÜrün kartında alternatif barkodları kontrol et\nEksik barkodu ürün kartına ekle"]),
             dict(sablonlar=["Aynı barkod iki farklı üründe tanımlı görünüyor.",
                             "Koli etiketi okutunca başka ürün çıkıyor.",
                             "Barkod okutunca ürünün eski versiyonu geliyor."],
                  cozum=["Barkodun bağlı olduğu ürün kartlarını listele\nYanlış karttaki barkodu kaldır\nAna veri ekibine düzeltme kaydı gönder"],
                  agirlik={"Derya Güneş": 40, "Hakan Polat": 30, "*": 4}),
         ],
         kart=dict(baslik="Tanımsız barkod",
                   adimlar="Barkod elle girilerek ürün kartı aranır\nÜrün kartında alternatif barkodlar kontrol edilir\nEksikse barkod ürün kartına eklenir\nTedarikçi kaynaklıysa mal kabul sorumlusuna bildirilir",
                   kok_neden="Ürün kartında eksik alternatif barkod")),
    dict(kod="ENTEGRASYON", ad="ERP entegrasyon hatası", birim="Depo Sistemleri", kritiklik=3,
         anahtar="entegrasyon,erp,aktarım,irsaliye düşmedi,arayüz,kuyruk", ogrenme=12, sure=60, hacim=4,
         aciklama="Sipariş, irsaliye veya stok hareketi sistemler arasında aktarılmıyor.",
         agirlik={"Murat Özkan": 92, "Emre Tuncer": 2, "*": 0.3}, not_orani=0.25,
         agirlik_eski={"Murat Özkan": 58, "Emre Tuncer": 40, "*": 0.3},
         beyan=["Murat Özkan", "Emre Tuncer", "Elif Kaya"],
         alt=[
             dict(sablonlar=["Siparişler ERP'den depoya düşmüyor, aktarım durmuş.",
                             "Aktarım hatası alıyoruz, siparişler iki saattir gelmiyor.",
                             "Entegrasyon kuyruğunda hatalı kayıtlar birikmiş."],
                  cozum=["Entegrasyon servisinin durumunu kontrol et\nKuyruktaki ilk hatalı mesajı bul ve ayır\nServisi yeniden başlat, birikenlerin aktığını izle"]),
             dict(sablonlar=["Sevk irsaliyesi ERP tarafına aktarılmadı.",
                             "Mal kabul kaydı ERP'ye gitmedi, fatura eşleşmiyor.",
                             "Stok düzeltmesi ERP'de görünmüyor."],
                  cozum=["Aktarılmayan belgeyi entegrasyon günlüğünde bul\nHata nedenini (eksik alan, kapalı dönem) düzelt\nBelgeyi yeniden gönder ve ERP'de kontrol et"]),
         ]),
    dict(kod="RAPOR", ad="Rapor ve küp yenilenmiyor", birim="Depo Sistemleri", kritiklik=1,
         anahtar="rapor,küp,dashboard,veri güncel değil,yenilenmiyor,excel", ogrenme=4, sure=30, hacim=5,
         aciklama="Günlük rapor gelmedi, küp güncel değil ya da rakamlar tutmuyor.",
         agirlik={"Emre Tuncer": 45, "Zeynep Aydın": 15, "*": 4},
         alt=[
             dict(sablonlar=["Günlük verimlilik raporu bu sabah gelmedi.",
                             "Küp dünkü veriyi göstermiyor, yenilenmemiş.",
                             "Dashboard açılmıyor, veri kaynağı hatası veriyor."],
                  cozum=["Gece veri yükleme işinin durumuna bak\nBaşarısız işi elle yeniden başlat\nKüp işlendikten sonra rapor aboneliğini yeniden gönder"]),
             dict(sablonlar=["Rapordaki sevkiyat adedi sistemle tutmuyor.",
                             "Vardiya raporunda toplama satırları boş çıkıyor.",
                             "Raporda iki gün aynı rakam görünüyor."],
                  cozum=["Raporun tarih kesim saatini ve filtrelerini kontrol et\nKaynak tabloyla aynı gün için karşılaştır\nFiltre hatasını düzelt, raporu yeniden yayınla"]),
         ],
         kart=dict(baslik="Rapor yenileme",
                   adimlar="Gece işinin durumu kontrol edilir\nBaşarısızsa iş elle yeniden başlatılır\nKüp işlendikten sonra rapor aboneliği yeniden gönderilir",
                   kok_neden="Gece veri yükleme işinin yarıda kalması")),
]


# Teknik konular (Bakım, İdari İşler, İSG). Usta bunlara bakmaz; ayrı bir bakım sisteminde
# tutulurlar ve Emanet'e döküm olarak (CSV) içe aktarılırlar.
TEKNIK_KATEGORILER = [
    # ---------------- Bakım ----------------
    dict(kod="SORTER", ad="Sorter arızası", birim="Bakım", kritiklik=3,
         anahtar="sorter,ayrıştırıcı,şut,chute,tarayıcı tünel", ogrenme=16, sure=50, hacim=7,
         aciklama="Sorter hattı durdu, koliler yanlış şuta gidiyor ya da okuma tüneli hata veriyor.",
         sablonlar=[
             "Sorter durdu, panelde motor hatası yazıyor.",
             "Koliler yanlış şuta düşüyor, sorter ayrıştırmıyor.",
             "Sorter okuma tüneli barkodları kaçırıyor, koliler ret hattına gidiyor.",
             "Sorterde koli sıkıştı, hat kendini kilitledi.",
             "Sorter 4 numaralı şut dolu sinyali veriyor ama boş.",
             "Sorter hattı acil stop sonrası kalkmıyor.",
         ],
         agirlik={"Murat Kaya": 90, "Serkan Aydın": 5, "*": 0.4},
         beyan=["Murat Kaya", "Serkan Aydın", "Burak Şahin", "Emre Çelik", "Uğur Tekin"],
         kart=None),
    dict(kod="KONVEYOR", ad="Konveyör durması", birim="Bakım", kritiklik=3,
         anahtar="konveyör,bant,rulo,kayış,hat durdu", ogrenme=8, sure=35, hacim=8,
         aciklama="Konveyör bandı durdu, kayış koptu ya da rulolar dönmüyor.",
         sablonlar=[
             "{yer} konveyörü durdu, bant dönmüyor.",
             "Konveyör kayışı kopmuş, koliler birikti.",
             "Bant üzerinde koli sıkıştı, sensör sürekli dolu görüyor.",
             "Konveyör ruloları ses yapıyor ve yavaşladı.",
             "Hat durdu, konveyör motoru ısınmış.",
             "Konveyör kendi kendine durup kalkıyor, {yer}.",
         ],
         agirlik={"Serkan Aydın": 22, "Burak Şahin": 20, "Murat Kaya": 8, "Emre Çelik": 18,
                  "Hakan Yıldız": 16, "Uğur Tekin": 4, "Oğuz Demir": 12, "Fatih Erdem": 0},
         kart=dict(baslik="Konveyör yeniden başlatma",
                   adimlar="Acil stop butonları kontrol edilir, basılı olan çevrilerek bırakılır\nSıkışan koli alınır, fotosel önü temizlenir\nPanodan arıza resetlenir\nKayış kopuksa hat kilitlenip yedek kayış takılır",
                   kok_neden="Sıkışan koli veya basılı kalan acil stop")),
    dict(kod="FORKLIFT", ad="Forklift ve akü arızası", birim="Bakım", kritiklik=2,
         anahtar="forklift,reach truck,transpalet,akü,şarj,istif", ogrenme=6, sure=40, hacim=7,
         aciklama="Forklift, reach truck veya transpalet çalışmıyor, aküsü şarj tutmuyor.",
         sablonlar=[
             "{no} numaralı forklift çalışmıyor, kontak almıyor.",
             "Reach truck'ın çatalları yukarı kalkmıyor.",
             "Akülü transpalet şarj tutmuyor, yarım saatte bitiyor.",
             "Forklift aküsü şarj istasyonunda hata veriyor.",
             "İstif makinesinden yağ sızıyor, {yer}.",
         ],
         kart=dict(baslik="Akü ve şarj kontrolü",
                   adimlar="Akü soketi ve kablo kontrol edilir\nAkü su seviyesi ölçülür\nYedek akü takılır, arızalı akü şarj testine alınır",
                   kok_neden="Düşük su seviyesi veya gevşek soket")),
    dict(kod="RAF_HASARI", ad="Raf hasarı", birim="Bakım", kritiklik=3,
         anahtar="raf,dikme,travers,eğilmiş,çarpma,hasarlı raf", ogrenme=5, sure=90, hacim=2,
         aciklama="Raf dikmesi veya traversi çarpma sonucu eğilmiş, göz kullanılamıyor.",
         sablonlar=[
             "{yer} raf dikmesine forklift çarptı, eğilmiş görünüyor.",
             "Travers yerinden çıkmış, palet tehlikeli duruyor.",
             "Raf koruyucusu kırıldı, dikmede ezik var.",
             "Hasarlı raf gözü kapatılmalı, {yer}.",
         ],
         kart=dict(baslik="Raf hasarı ilk müdahale",
                   adimlar="Hasarlı göz ve altındaki gözler boşaltılır\nBölge şeritle kapatılır, WMS'te adresler bloke ettirilir\nHasar fotoğraflanır, raf firmasına kayıt açılır",
                   kok_neden="İstif aracı çarpması")),
    dict(kod="RAMPA_KAPI", ad="Rampa ve kapı arızası", birim="Bakım", kritiklik=2,
         anahtar="rampa,seksiyonel kapı,körük,hidrolik rampa,kapı açılmıyor", ogrenme=5, sure=45, hacim=4,
         aciklama="Yükleme rampası inmiyor ya da seksiyonel kapı açılıp kapanmıyor.",
         sablonlar=[
             "{no} numaralı rampa kapısı açılmıyor, araç bekliyor.",
             "Hidrolik rampa inmiyor, yükleme yapamıyoruz.",
             "Seksiyonel kapı yarıda kaldı, kapanmıyor.",
             "Rampa körüğü yırtılmış, içeri yağmur giriyor.",
         ],
         kart=None),
    dict(kod="STREC", ad="Streç ve paketleme makinesi", birim="Bakım", kritiklik=2,
         anahtar="streç,bantlama,çember,paketleme makinesi,koli bant", ogrenme=4, sure=30, hacim=5,
         aciklama="Streç sarma, bantlama veya çember makinesi çalışmıyor.",
         sablonlar=[
             "Streç makinesi filmi koparıyor, palet saramıyoruz.",
             "Koli bantlama makinesi bandı kesmiyor.",
             "Çember makinesi sıkmıyor, çember boşta kalıyor.",
             "Paketleme makinesi hata verip duruyor, {yer}.",
             "Streç makinesinin döner tablası dönmüyor.",
         ],
         kart=dict(baslik="Streç makinesi film ayarı",
                   adimlar="Film rulosu yönü ve gerginlik ayarı kontrol edilir\nKesici bıçak temizlenir\nFotosel önü silinir, deneme sarımı yapılır",
                   kok_neden="Yanlış takılan film veya kirli fotosel")),
    # ---------------- İdari İşler ----------------
    dict(kod="SERVIS_YEMEK", ad="Servis ve yemek", birim="İdari İşler", kritiklik=1,
         anahtar="servis,yemek,yemekhane,güzergah,servis gelmedi", ogrenme=1, sure=20, hacim=5,
         aciklama="Personel servisi gelmedi, güzergah talebi var ya da yemekle ilgili şikayet.",
         sablonlar=[
             "Akşam servisi 20 dakika geç geldi.",
             "Yeni başlayan arkadaş için servis güzergahı tanımlanmalı.",
             "Gece vardiyası yemeği soğuk geldi.",
             "Servis bu sabah durağa uğramadı.",
             "Yemekhanede vejetaryen seçenek kalmamıştı.",
         ],
         kart=dict(baslik="Servis şikayeti",
                   adimlar="Servis firması sorumlusu aranır\nGüzergah ve saat kaydı alınır\nPersonele bilgi verilir, tekrar ederse tutanak tutulur",
                   kok_neden="Servis firması planlama hatası")),
    dict(kod="VARDIYA_TALEP", ad="Vardiya ve izin talebi", birim="İdari İşler", kritiklik=1,
         anahtar="vardiya değişimi,izin talebi,puantaj,fazla mesai,yıllık izin", ogrenme=2, sure=15, hacim=5,
         aciklama="Vardiya değişimi, izin girişi veya puantaj düzeltmesi isteniyor.",
         sablonlar=[
             "Haftaya vardiya değişimi talep ediyorum.",
             "Puantajda geçen cumartesi mesaim görünmüyor.",
             "Yıllık izin talebim sistemde onaya düşmemiş.",
             "Fazla mesai kaydım eksik girilmiş.",
             "İki arkadaş vardiya değiştirmek istiyor, onay gerekli.",
         ],
         kart=None),
    dict(kod="KKD", ad="İş kıyafeti ve koruyucu ekipman", birim="İdari İşler", kritiklik=1,
         anahtar="kıyafet,ayakkabı,eldiven,yelek,baret,kkd,koruyucu", ogrenme=1, sure=15, hacim=4,
         aciklama="İş ayakkabısı, eldiven, yelek gibi ekipman talebi veya değişimi.",
         sablonlar=[
             "İş ayakkabım yırtıldı, yenisi lazım.",
             "Yeni başlayan 3 kişi için yelek ve eldiven gerekiyor.",
             "Soğuk hava bölgesi için mont talebi.",
             "Eldiven stoğu bitti, {yer}.",
         ],
         kart=dict(baslik="Ekipman teslimi",
                   adimlar="Talep eden kişinin bedeni ve son teslim tarihi kontrol edilir\nDepodan ekipman çıkılır, zimmet formu imzalatılır",
                   kok_neden="Rutin yenileme")),
    dict(kod="KART_TURNIKE", ad="Giriş kartı ve turnike", birim="İdari İşler", kritiklik=2,
         anahtar="giriş kartı,turnike,kart okumuyor,geçiş,yaka kartı", ogrenme=2, sure=15, hacim=4,
         aciklama="Personel kartı okunmuyor, turnike geçiş vermiyor.",
         sablonlar=[
             "Giriş kartım turnikede okunmuyor.",
             "Kartımı kaybettim, yenisi çıkarılabilir mi?",
             "Turnike geçiş vermiyor, içeri giremiyoruz.",
             "Yeni personel kartı tanımlanmamış.",
         ],
         kart=None),
    # ---------------- İSG ve Kalite ----------------
    dict(kod="RAMAK_KALA", ad="İş kazası ve ramak kala", birim="İSG ve Kalite", kritiklik=3,
         anahtar="kaza,ramak kala,yaralanma,düştü,ilk yardım,tehlikeli durum", ogrenme=6, sure=60, hacim=3,
         aciklama="Yaralanma, ramak kala olay ya da tehlikeli durum bildirimi.",
         sablonlar=[
             "{yer} tarafında ramak kala olay oldu, palet devrildi.",
             "Arkadaşın eline koli bıçağı kesti, ilk yardım yapıldı.",
             "Forklift ile yaya az kalsın çarpışıyordu.",
             "Zemindeki çukur yüzünden transpalet devrilecekti.",
             "Yüksekten koli düştü, kimseye bir şey olmadı.",
         ],
         agirlik={"Elif Şahin": 55, "Volkan Sezer": 35, "*": 3},
         kart=dict(baslik="Olay bildirimi",
                   adimlar="Bölge güvene alınır, gerekirse ilk yardım çağrılır\nOlay yeri fotoğraflanır, tanık bilgisi alınır\nOlay formu 24 saat içinde doldurulur\nKök neden toplantısı planlanır",
                   kok_neden="Olaya göre değişir")),
    dict(kod="HASARLI_URUN", ad="Hasarlı ürün", birim="İSG ve Kalite", kritiklik=2,
         anahtar="hasarlı,kırık,ezik,ıslak koli,kalite,uygunsuz ürün", ogrenme=3, sure=25, hacim=7,
         aciklama="Mal kabulde veya toplamada hasarlı, ezik ya da ıslak ürün çıktı.",
         sablonlar=[
             "Mal kabulde 6 koli ezik geldi, ne yapalım?",
             "Toplama sırasında kırık ürün çıktı, {yer}.",
             "Palet ıslanmış, koliler dağılmış.",
             "İadeden gelen ürün kullanılmış görünüyor.",
             "Tedarikçi paletinde hasarlı ürün var, tutanak gerekiyor.",
         ],
         kart=dict(baslik="Hasarlı ürün işlemi",
                   adimlar="Ürün fotoğraflanır, hasar türü seçilir\nHasarlı stok adresine transfer edilir\nTedarikçi kaynaklıysa tutanak ve iade kaydı açılır",
                   kok_neden="Taşıma hasarı")),
    dict(kod="ALARM", ad="Yangın ve sıcaklık alarmı", birim="İSG ve Kalite", kritiklik=3,
         anahtar="alarm,yangın,duman,sıcaklık,sprinkler,dedektör", ogrenme=5, sure=30, hacim=2,
         aciklama="Yangın paneli, duman dedektörü veya sıcaklık alarmı uyarı veriyor.",
         sablonlar=[
             "Yangın panelinde {yer} için arıza uyarısı var.",
             "Duman dedektörü sebepsiz ötüyor.",
             "Soğuk oda sıcaklık alarmı veriyor.",
             "Sprinkler vanasında sızıntı fark ettik.",
         ],
         agirlik={"Elif Şahin": 60, "İsmail Acar": 25, "*": 4},
         kart=None),
    dict(kod="DOKULME", ad="Dökülme ve temizlik", birim="İSG ve Kalite", kritiklik=2,
         anahtar="dökülme,döküldü,kimyasal,sıvı,kaygan,temizlik", ogrenme=2, sure=20, hacim=3,
         aciklama="Zemine sıvı veya kimyasal döküldü, kayma riski var.",
         sablonlar=[
             "{yer} zeminine deterjan döküldü, kaygan.",
             "Kolideki sıvı ürün sızdırmış, palet ıslak.",
             "Yağ dökülmüş, forklift yolu kayıyor.",
             "Kimyasal ürün kolisi delinmiş, koku var.",
         ],
         kart=dict(baslik="Dökülme müdahalesi",
                   adimlar="Bölge koni ile kapatılır\nÜrünün güvenlik bilgi formuna bakılır\nEmici malzeme ile toplanır, atık kabına alınır",
                   kok_neden="Hasarlı ambalaj")),
]

KATEGORILER = USTA_KATEGORILERI + TEKNIK_KATEGORILER
USTA_BIRIMLERI = ["BT Destek", "Depo Sistemleri"]


# =============================================================================================
# Otomasyon için sabitler. Hepsi kurgudur.
# =============================================================================================

# Çağrıyı açan operasyon personeli ve birim yöneticileri (Teams mesajlarının alıcıları)
ACAN_KISILER = {   # evrendeki Gebze alan personeli
    "Mal Kabul": [_AD[k] for k in ("K-P01", "K-P02", "K-P03")],
    "Depolama": [_AD[k] for k in ("K-P04", "K-P05", "K-P06")],
    "Toplama": [_AD[k] for k in ("K-P07", "K-P08", "K-P09")],
    "Paketleme": [_AD[k] for k in ("K-P10", "K-P11", "K-P12")],
    "Sevkiyat": [_AD[k] for k in ("K-P13", "K-P14", "K-P15")],
    "İade": [_AD[k] for k in ("K-P16", "K-P17", "K-P18")],
}
BIRIM_YONETICI = {b: _AD[k] for b, k in {"Mal Kabul": "K-ETUNC", "Depolama": "K-SKARA", "Toplama": "K-KATES",
                                         "Paketleme": "K-STEKIN", "Sevkiyat": "K-HEKINCI", "İade": "K-MCINAR"}.items()}

# Onaylı yazılım kataloğu. lisans=None → lisans gerekmez. onay=True → yönetici onayı gerekir.
YAZILIM_KATALOGU = [
    dict(ad="Power BI Desktop", anahtar=["power bi", "powerbi", "pbi"], lisans=None, onay=False),
    dict(ad="7-Zip", anahtar=["7-zip", "7zip", "zip programı", "rar"], lisans=None, onay=False),
    dict(ad="BarTender Designer", anahtar=["bartender", "etiket tasarım"], lisans=8, onay=True),
    dict(ad="Adobe Acrobat Pro", anahtar=["acrobat", "pdf düzenle", "adobe"], lisans=4, onay=True),
]
KATALOG_DISI_YAZILIMLAR = ["AutoCAD", "SketchUp", "Photoshop"]   # talep edilir ama katalogda yok

# Rol kataloğu: hangi sistemde, hangi grup. Hepsi yönetici onayı ister.
ROL_KATALOGU = [
    dict(ad="Sayım onaylayıcı", anahtar=["sayım onay"], sistem="WMS"),
    dict(ad="Sevkiyat planlayıcı", anahtar=["sevkiyat plan"], sistem="WMS"),
    dict(ad="İade kabul kullanıcısı", anahtar=["iade kabul"], sistem="WMS"),
    dict(ad="Rapor klasörü okuyucu", anahtar=["rapor klasör", "paylaşım klasör", "ortak klasör"], sistem="Dosya sunucusu"),
]

# İşe girişte göreve göre açılacak paket
GOREV_PAKETLERI = {
    "Toplayıcı": dict(roller=["Toplama kullanıcısı"], terminal=True, eposta=False, yazilimlar=[]),
    "Mal kabul personeli": dict(roller=["Mal kabul kullanıcısı"], terminal=True, eposta=False, yazilimlar=[]),
    "Vardiya sorumlusu": dict(roller=["Toplama kullanıcısı", "Rapor klasörü okuyucu"], terminal=True, eposta=True,
                              yazilimlar=["Power BI Desktop"]),
    "Planlama uzmanı": dict(roller=["Sevkiyat planlayıcı", "Rapor klasörü okuyucu"], terminal=False, eposta=True,
                            yazilimlar=["Power BI Desktop", "7-Zip"]),
}

# Otomasyona açık yeni sistemsel konular (eğitim verisinde de yer alırlar)
_YAZILIM_ADLARI = ["Power BI", "7-Zip", "BarTender", "Acrobat", "AutoCAD"]
USTA_KATEGORILERI += [
    dict(kod="YAZILIM_KURULUM", ad="Yazılım kurulum talebi", birim="BT Destek", kritiklik=1,
         anahtar="kurulum,kurulsun,yüklensin,yükleme,program kur,yazılım", ogrenme=2, sure=35, hacim=6,
         aciklama="Bilgisayara bir programın kurulması isteniyor.",
         agirlik={"Kaan Aydemir": 30, "Deniz Aksoy": 25, "*": 8},
         alt=[dict(sablonlar=["{yazilim} kurulumu gerekiyor, bilgisayarım {pc}.",
                              "Bilgisayarıma {yazilim} kurulabilir mi?",
                              "{yazilim} programına ihtiyacım var, kurulum rica ediyorum.",
                              "{pc} numaralı bilgisayara {yazilim} yüklenmesi lazım.",
                              "Yeni işim için {yazilim} kurulsun lütfen."],
                   cozum=["Lisans ve cihaz sahipliği kontrol edildi\nYazılım merkezinden kurulum paketi gönderildi\nKurulum kullanıcıyla doğrulandı",
                          "Yönetici onayı alındı\nKurulum paketi gönderildi\nKurulum doğrulandı"])]),
    dict(kod="YETKI_TALEBI", ad="Yetki ve erişim talebi", birim="BT Destek", kritiklik=1,
         anahtar="yetki,erişim,rol,izin verilsin,klasöre giremiyorum", ogrenme=2, sure=20, hacim=4,
         aciklama="Bir sistemde rol, yetki ya da klasör erişimi isteniyor.",
         agirlik={"Deniz Aksoy": 45, "Selin Koç": 20, "*": 4},
         alt=[dict(sablonlar=["WMS'te {rol} yetkim yok, tanımlanabilir mi?",
                              "{rol} rolünün bana eklenmesi gerekiyor.",
                              "Yeni görevim için {rol} yetkisi lazım.",
                              "Rapor klasörüne giremiyorum, erişim verilsin."],
                   cozum=["Yönetici onayı alındı\nKullanıcı ilgili gruba eklendi\nErişim kullanıcıyla doğrulandı"])]),
]
KATEGORILER = USTA_KATEGORILERI + TEKNIK_KATEGORILER


# ---------------------------------------------------------------- eğitim süreleri (alan uzmanı gözüyle)
# Konu adı → (kartı yazma saati, sıfırdan öğretme saati, gerekçe). Süreler "temas saati"dir: usta ile
# öğrenenin birlikte geçirdiği ya da ustanın yazıya ayırdığı süre; takvim bunu haftalara yayar.
# Öğrenen aynı birimden, temel işi bilen biri varsayılır (destek uzmanı cihazı tanır, teknisyen elektriği bilir).
# Kart: her çözüm yolu için ekran görüntülü ya da fotoğraflı adımlar + bir okuma/düzeltme turu.
# Öğretme: vakaların üzerinden geçmek + gözetimli uygulama, öğrenen 3 işi tek başına yapana kadar.
UZMAN_SURELERI: dict[str, tuple[float, float, str]] = {
    # BT Destek
    "El terminali bağlanmıyor": (1.5, 3, "Üç-dört yol (Wi-Fi profili, uygulama önbelleği, yedek cihaz); cihazı tanıyan biri MDM ekranını yarım günde öğrenir"),
    "Etiket yazıcısı yazdırmıyor": (2, 4, "Ribon/etiket ayarı, kalibrasyon, kuyruk; fotoğraf gerekir. Kalibrasyon ve şablon elle denenerek öğrenilir"),
    "Şifre ve hesap kilidi": (0.5, 1, "Tek ekran, tek akış; kimlik doğrulama kuralı en önemli kısmı"),
    "Kablosuz ağ kopması": (2, 12, "Kontrolör ekranı, erişim noktası ve dolaşım (roaming) sorunları ağ bilgisi ister; iki saha turu dahil"),
    "Bilgisayar ve ekran arızası": (1, 2, "Destek uzmanının temel işi; yalnız depo cihazlarına özgü noktalar"),
    "E-posta ve takvim sorunu": (1, 1.5, "Standart ofis sorunları"),
    "Yazılım kurulum talebi": (1, 2, "Kurulumdan çok lisans ve onay akışı öğrenilir"),
    "Yetki ve erişim talebi": (1.5, 3, "Rol matrisi ve onay kuralları; yanlış yetki riski yüzünden gözetim süresi uzun"),
    # Depo Sistemleri
    "WMS adres ve yerleştirme hatası": (2, 8, "Lokasyon ana verisi ve yerleştirme kuralları; WMS'i kullanan biri için bir iş günü"),
    "Stok uyuşmazlığı": (3, 16, "Hareket izleme, sayım düzeltme, ERP mutabakatı; finansal etkisi var, düzeltme onaylı yapılır"),
    "Sipariş dalgası açılmıyor": (3, 20, "Üç yol (tahsis/rezerv, kilitli dalga işi, şablon kesim saati); dalga ve tahsis mantığı vardiya baskısı altında öğrenilir"),
    "Barkod okunmuyor": (1, 3, "Okuyucu ayarı ve etiket kalitesi; çoğu sahada görülerek öğrenilir"),
    "ERP entegrasyon hatası": (4, 32, "Mesaj kuyruğu, entegrasyon günlüğü, belge yeniden gönderme; yanlış yeniden gönderme mükerrer kayıt yaratır. ERP-WMS veri modeli nadir bilgi"),
    "Rapor ve küp yenilenmiyor": (1.5, 6, "Zamanlanmış yenileme, kaynak bağlantısı, kapasite; raporlama bilen biri için"),
    # Bakım
    "Sorter arızası": (6, 40, "Sensör/fotosel hizalama, sıkışma, PLC hata kodları ve kilitleme-etiketleme (LOTO) adımları fotoğraflı; elektromekanik + PLC okuma, gözetimli 3 arıza"),
    "Raf hasarı": (2, 4, "Hasar sınıfı (yeşil/sarı/kırmızı) ve bölge kapatma kuralı; karar vermeyi öğrenmek önemli"),
    "Forklift ve akü arızası": (1.5, 6, "Akü değişimi ve şarj güvenliği uygulamalı öğrenilir"),
    "Konveyör durması": (3, 16, "Motor, kayış, sensör ve hat kontrolü; durma nedenini ayırt etmek tecrübe ister"),
    "Streç ve paketleme makinesi": (1.5, 4, "Film takma, gerdirme ayarı, sık arızalar"),
    "Rampa ve kapı arızası": (2, 6, "Hidrolik rampa ve seksiyonel kapı; güvenlik kilitleri"),
    # İdari İşler
    "İş kıyafeti ve koruyucu ekipman": (0.5, 0.5, "Stok ve dağıtım listesi"),
    "Servis ve yemek": (0.5, 0.5, "İletişim listesi ve değişiklik akışı"),
    "Vardiya ve izin talebi": (1, 1.5, "İK sistemi ekranı ve onay kuralları"),
    "Giriş kartı ve turnike": (1, 1.5, "Kart tanımlama ekranı ve kayıp kart akışı"),
    # İSG ve Kalite
    "İş kazası ve ramak kala": (2, 6, "Bildirim akışı ve yasal süreler, kayıt, kök neden; yanlış bildirim yasal risk"),
    "Yangın ve sıcaklık alarmı": (3, 10, "Alarm paneli, bölge tespiti, yanlış alarm ayrımı, soğuk oda sapma prosedürü, kime haber verilir; yangın eğitimi ayrıca gerekir"),
    "Dökülme ve temizlik": (1, 1, "Malzemeye göre temizlik ve atık kuralı"),
    "Hasarlı ürün": (1, 2, "Ayırma, kayıt, iade/imha kararı"),
}
