// Ortak çatı paket 1: içe aktarma (CSV, Excel'den kopyalanan metin). Kaynak: ysfdurak.com/sablonlar/ice-aktarma/ice-aktarma.mjs
// Projeye `bash sablonlar/ice-aktarma/esitle.sh <proje> <hedef>` ile kopyalanır; kopya elle değiştirilmez (haftalık
// taramadaki "kopya-sapma" kuralı kaynaktan ayrılan kopyayı bildirir). Python eşi: ice_aktarma.py (aynı davranış, aynı
// vakalar: vakalar.json). Bağımlılık yok; tarayıcıda ve Node'da aynı dosya çalışır. Metin üretmez, kod döndürür:
// hata `IceAktarmaHatasi.kod`, atlanan satır `neden`; proje bunları kendi i18n'iyle yazar (HATA_METINLERI Türkçe varsayılan).
//
// Hata defterinden gelen kurallar (her birinin testi vakalar.json'da):
//   (a) Kodlama: UTF-8 BOM, UTF-16 LE/BE BOM, katı UTF-8, olmazsa Windows-1254 (Türkçe Excel). NUL bayt: metin değil.
//   (b) Başlık anahtarı: İ/I önce i olur, sonra küçültülür ("ID" → "id", "ıd" değil); BOM ve U+0307 atılır.
//   (c) Sayı arayüz dilinin yazımıyla okunur; iki türlü okunabilen ("1.500" dil bilinmezken) tahmin edilmez: "belirsiz".
//   (d) Sessiz atma yok: satır/bayt sınırı hata verir, atlanan her satır Excel satır numarası ve nedeniyle döner.
//   (e) Şablonun örnek satırı (ÖRNEK-1, sample-2) kayıt olmaz.  (f) Ayraç bir kez, bütün tablodan seçilir.
//   (g) Metin metin kalır (baştaki sıfır korunur; tür dönüştürme yok).  (h) Başlık ilk satırda olmak zorunda değil.
//   (i) Dışa aktarma geri okunur: csvHucre formül korumasını (') koyar, tabloOku geri alır.
// 1.2.0 (27 Aralık 2026 zor veri turu, ortak kural K4): bozuk dosya sessizce okunmaz.
//   (j) Ayraç: üstteki rapor adı ve alttaki dip satırı oylamaya katılmaz; ondalık virgül ayraç sayılmaz; iki aday yakınsa
//       seçim `uyarilar`da döner (ayracSec).  (k) Alan sayısı başlıkla tutmayan satır kaydırılmaz: atlanır, sayılır, hücreleriyle
//       döner; satırların çoğu fazla alanlıysa `baslik-uyusmuyor` hatası.  (l) Dosya sonuna kadar kapanmayan tırnak hatadır
//       (`kapanmayan-tirnak`); tırnak içindeki satır sonu ve ayraç geçerlidir.  (m) Bütün hücreleri sayı ya da tarih olan ilk
//       satır başlık yapılmaz (`baslik-yok-gibi`).  (n) Yarım kalmış UTF-8 Windows-1254 diye okunmaz (`kodlama`); başka kod
//       sayfası izi `kodlama-supheli` uyarısıdır.
// 2.0.0 (27 Aralık 2026, denetim sonrası):
//   (o) Sonunda alanı eksik satır atılmaz, boş hücreyle doldurulur ve sayılır (`doldurulanlar`). Hücreleri sütunların türüne
//       uymuyorsa alan ortadan düşmüştür: atlanır. Satırların çoğu kısaysa dosya okunur ama `onayGerekir` true döner.
//   (p) Tam liste yazan (listede olmayanı pasife alan, hurdaya ayıran, silen) çağıran `yazmaEngeli(t)` null değilse YAZMAZ.
//   (q) Başlık yapılan satırın içeriği döner (`baslikHucreleri`); `baslikVar: false` ile ilk satır veri sayılır.
// 2.1.0 (27 Aralık 2026, ikinci denetim sonrası):
//   (r) Dosyanın sağlam olduğunu okuyucu kesin bilemez (tırnak içinde yutulan satır geçerli CSV'dir; sağlam dosyanın kendisi eksik
//       olabilir). Listede olmayanı kapatan, silen, hurdaya ayıran akışın güvenliği okuyucuya bağlanmaz: `kapanacaklar` önce hesaplanır,
//       gösterilir, kullanıcı onaylamadan hiçbiri kapanmaz. (p) ilk kapıdır, (r) her zaman çalışan ikincisi.
//   (s) Tırnağın yuttuğu satır tablonun satırına benziyorsa (dar ve kısa satırda da) söylenir; fazla ayracı boş hücreye denk gelen satır da.
// 2.2.0 (27 Aralık 2026, yarış sonrası):
//   (t) Tırnağın yuttuğu dosya satırları sayılır (`yutulan`): "1 satır atlandı" derken 12 satır eksik olmasın.  (u) `…;"` ile biten satırdan sonra
//       yutulan satır kırpılmamış hücreden anlaşılır.  (v) Seçilen tablonun tam başlığında hiç geçmeyen ayraç rakip sayılmaz.
//   (y) Dar tablonun üstündeki bilgi satırı ("Şirket;1000") başlık yapılmaz.
// 2.3.0 (27 Aralık 2026, rövanş sonrası): başlık en geniş tutarlı bloktan seçilir (bilgi satırı tablodan çok olsa da); 12 haneden uzun
//   sıfırla başlayan kod sayı kanıtı değildir; tutar sütunundaki virgül, açıklamalar virgüllü olsa da ayraç yapılmaz; bellek azaldı.
// 2.4.0 (27 Aralık 2026, kapanış yarışı sonrası): türü karışık sütun (düz sayı ve harfli kod) kısa satırı atlatmaz, satır doldurulur ve
//   sayılır; iki katlı metin başlıkta ("Sevk;;Tutar;" altında "Durum;Birim;…") adlar alt satırdandır ve söylenir (`baslikBul`).

export const SURUM = '2.4.0';
export const SINIRLAR = { bayt: 50 * 1024 * 1024, satir: 100000, hucre: 32767 };   // hücre: Excel'in hücre sınırı

// Metinler kipsizdir (okuyana seslenmez): her projede aynen gösterilebilir, kopyada elle değişiklik gerekmez.
export const HATA_METINLERI = {
  'bos': 'Dosya boş: okunacak satır yok.',
  'xlsx': 'Bu bir Excel çalışma kitabı (.xlsx); CSV olarak kaydedilip yüklenmeli.',
  'xls': 'Eski Excel (.xls) ya da parola korumalı dosya; .xlsx ya da CSV olarak kaydedilip yüklenmeli.',
  'metin-degil': 'Dosya metin değil (program, resim ya da bozuk dosya).',
  'kodlama': 'Dosyanın karakter kodlaması bozuk.',
  'bayt-siniri': 'Dosya çok büyük.',
  'satir-siniri': 'Dosyada sınırdan fazla satır var; hiçbiri alınmadı, dosya bölünmeli.',
  'baslik-yok': 'Başlık satırı bulunamadı.',
  'kapanmayan-tirnak': 'Açılan tırnak dosyanın sonuna kadar kapanmıyor; dosya okunmadı.',
  'baslik-uyusmuyor': 'Başlık satırı veriyle uyuşmuyor: satırların çoğunda başlıktakinden fazla alan var (başlık satırı ya da ayraç yanlış olabilir).',
  // atlanan satır nedenleri
  'bos-satir': 'Boş satır.',
  'ornek': 'Şablondaki örnek satır; silinmeli ya da gerçek veriyle değiştirilmeli.',
  'uzun-hucre': 'Hücre çok uzun; kısaltılmadan alınmadı.',
  'alan-fazla': 'Satırda başlıktakinden fazla alan var; sütunlar kaymasın diye alınmadı.',
  'alan-eksik': 'Satırda ortadan bir alan eksik görünüyor (hücreler sütunların türüne uymuyor); sütunlar kaymasın diye alınmadı.',
  // yalnız yazmaEngeli
  'dolduruldu': 'Satırın sonunda alan eksikti; boş hücreyle dolduruldu.',
  'satir-yutmus': 'Hücre birden çok satıra yayılıyor; yanlış yerdeki bir tırnak sonraki satırları yutmuş olabilir.',
  'kayma-supheli': 'Satırda fazladan bir alan olabilir (fazla ayraç ya da sütunun türüne uymayan hücre); sütunlar kaymış olabilir.'
};
export const HATA_METINLERI_EN = {
  'bos': 'The file is empty: there are no rows to read.',
  'xlsx': 'This is an Excel workbook (.xlsx); save it as CSV and upload that.',
  'xls': 'This is an old Excel (.xls) or password-protected file; save it as .xlsx or CSV and upload that.',
  'metin-degil': 'The file is not text (a program, an image or a damaged file).',
  'kodlama': 'The character encoding of the file is damaged.',
  'bayt-siniri': 'The file is too large.',
  'satir-siniri': 'The file has more rows than the limit; none were imported. Split the file.',
  'baslik-yok': 'The header row was not found.',
  'kapanmayan-tirnak': 'A quotation mark is opened and never closed before the end of the file; the file was not read.',
  'baslik-uyusmuyor': 'The header row does not match the data: most rows have more fields than the header (the header row or the delimiter may be wrong).',
  'bos-satir': 'Empty row.',
  'ornek': 'Sample row from the template; delete it or replace it with real data.',
  'uzun-hucre': 'A cell is too long; the row was not imported because it would have been cut.',
  'alan-fazla': 'The row has more fields than the header; it was not imported so that columns do not shift.',
  'alan-eksik': 'A field seems to be missing from the middle of the row (cells do not fit the column types); it was not imported so that columns do not shift.',
  'dolduruldu': 'Fields were missing at the end of the row; they were filled with empty cells.',
  'satir-yutmus': 'A cell spans several lines; a misplaced quotation mark may have swallowed the following rows.',
  'kayma-supheli': 'The row may contain an extra field (an extra delimiter, or a cell that does not fit the column type); the columns may have shifted.'
};
/** Hata kodunun ya da satır nedeninin cümlesi (kullanıcıya kod değil bu gösterilir). dil: 'tr' | 'en'. */
export function kodMetni(kod, dil = 'tr') { return (dil === 'en' ? HATA_METINLERI_EN : HATA_METINLERI)[kod] || kod; }

/** Kodlu hata: `kod` (yukarıdaki anahtarlar) ve `ayrinti` (ör. {sinir, bulunan}). */
export class IceAktarmaHatasi extends Error {
  constructor(kod, ayrinti = {}) { super(HATA_METINLERI[kod] || kod); this.name = 'IceAktarmaHatasi'; this.kod = kod; this.ayrinti = ayrinti; }
}

// Python'un str.strip ile aynı karakterler (JS trim'i daha çok karakter siler; iki uygulama aynı kalsın diye açık küme)
const BOSLUK = ' \t\r\n\u00a0';
const kirp = s => { let a = 0, b = s.length; while (a < b && BOSLUK.includes(s[a])) a++; while (b > a && BOSLUK.includes(s[b - 1])) b--; return s.slice(a, b); };
const bosMu = s => kirp(s) === '';

/* ------------------------------------------------------------------ (a) Baytlardan metne */

/** Baytları metne çevirir: {metin, kodlama}. kodlama: utf-8-bom | utf-16le | utf-16be | utf-8 | windows-1254. */
export function metinCoz(baytlar) {
  const b = baytlar instanceof Uint8Array ? baytlar : new Uint8Array(baytlar);
  if (!b.length) throw new IceAktarmaHatasi('bos');
  const coz = (kod, parca) => { try { return new TextDecoder(kod, { fatal: true }).decode(parca); } catch { throw new IceAktarmaHatasi('kodlama'); } };
  if (b[0] === 0xEF && b[1] === 0xBB && b[2] === 0xBF) return { metin: coz('utf-8', b.subarray(3)), kodlama: 'utf-8-bom' };
  if (b[0] === 0xFF && b[1] === 0xFE) return { metin: coz('utf-16le', b.subarray(2)), kodlama: 'utf-16le' };
  if (b[0] === 0xFE && b[1] === 0xFF) return { metin: coz('utf-16be', b.subarray(2)), kodlama: 'utf-16be' };
  if (b[0] === 0x50 && b[1] === 0x4B) throw new IceAktarmaHatasi('xlsx');
  if (b[0] === 0xD0 && b[1] === 0xCF && b[2] === 0x11 && b[3] === 0xE0) throw new IceAktarmaHatasi('xls');
  // NUL bayt ya da ilk 4 KB'ta %5'ten çok denetim karakteri: metin değil (BOM'suz UTF-16 da buraya düşer; Excel BOM yazar)
  if (b.includes(0)) throw new IceAktarmaHatasi('metin-degil');
  const n = Math.min(b.length, 4096); let denetim = 0;
  for (let i = 0; i < n; i++) if (b[i] < 9 || (b[i] > 13 && b[i] < 32)) denetim++;
  if (denetim * 20 > n) throw new IceAktarmaHatasi('metin-degil');
  try { return { metin: new TextDecoder('utf-8', { fatal: true }).decode(b), kodlama: 'utf-8' }; }
  catch {
    // Yüksek baytların çoğu geçerli UTF-8 dizisiyse dosya yarım kalmış UTF-8'dir: 1254 diye okumak her Türkçe harfi bozar ("Ã¼")
    if (yuksekBaytlar(b).utf8) throw new IceAktarmaHatasi('kodlama', { neden: 'utf8-bozuk' });
    return { metin: new TextDecoder('windows-1254').decode(b), kodlama: 'windows-1254' };
  }
}

// İlk 256 KB'taki 0x80 üstü baytların dökümü (iki eş aynı sayar): utf8 = geçerli çok baytlı UTF-8 dizisi en az 2 ve yüksek
// baytların en az dörtte üçü bu dizilerde; tanimsiz = Windows-1254'te karşılığı olmayan bayt; dizi = art arda 5 harf baytı.
const TANIMSIZ_1254 = new Set([0x81, 0x8D, 0x8E, 0x8F, 0x90, 0x9D, 0x9E]);
function yuksekBaytlar(b) {
  const n = Math.min(b.length, 262144); let yuksek = 0, dizide = 0, diziSay = 0, tanimsiz = false, ardisik = 0, uzun = false;
  for (let i = 0; i < n; i++) {
    const c = b[i];
    if (c < 0x80) { ardisik = 0; continue; }
    yuksek++;
    if (TANIMSIZ_1254.has(c)) tanimsiz = true;
    if (c >= 0xC0) { if (++ardisik >= 5) uzun = true; } else ardisik = 0;
  }
  for (let i = 0; i < n; i++) {
    const c = b[i], k = c >= 0xC2 && c <= 0xDF ? 1 : c >= 0xE0 && c <= 0xEF ? 2 : c >= 0xF0 && c <= 0xF4 ? 3 : 0;
    if (!k || i + k >= n) continue;
    let tamam = true;
    for (let j = 1; j <= k; j++) if (b[i + j] < 0x80 || b[i + j] > 0xBF) { tamam = false; break; }
    if (tamam) { diziSay++; dizide += k + 1; i += k; }
  }
  return { utf8: diziSay >= 2 && dizide * 4 >= yuksek * 3, tanimsiz, uzun };
}

/**
 * Windows-1254 diye okunan dosyada başka kod sayfası izi: 'tanimsiz-bayt' (1254'te karşılığı olmayan bayt: DOS Türkçe 857,
 * Japonca), 'baska-kod-sayfasi' (art arda 5 harf baytı: Kiril, Yunan, Arap) ya da null. UTF-8 ve UTF-16 dosyada null.
 * metinCoz bunu söylemez (dönüşü değişmedi); tabloOku `kodlama-supheli` uyarısı olarak verir.
 */
export function kodlamaSuphesi(baytlar) {
  const b = baytlar instanceof Uint8Array ? baytlar : new Uint8Array(baytlar);
  let kodlama; try { kodlama = metinCoz(b).kodlama; } catch { return null; }
  if (kodlama !== 'windows-1254') return null;
  const y = yuksekBaytlar(b);
  return y.tanimsiz ? 'tanimsiz-bayt' : y.uzun ? 'baska-kod-sayfasi' : null;
}

/* ------------------------------------------------------------------ CSV ayrıştırma ve ayraç */

/**
 * RFC 4180: tırnak yalnız hücre başında açılır ('12" boru' düz metindir), "" kaçıştır, tırnak içinde satır sonu olur.
 * Satır sonu \r\n, \n ya da \r. Boş satır [''] döner (Excel satır numarası kaymasın). enCok: en çok kayıt (ayraç seçimi).
 */
export function csvAyristir(metin, ayrac, enCok = Infinity) { return csvCoz(metin, ayrac, enCok).satirlar; }

// csvAyristir'ın çekirdeği: {satirlar, acik}. acik: dosya sonuna kadar kapanmayan tırnak varsa {satir, dosyaSatiri}
// (satir: kayıt numarası = Excel satırı; dosyaSatiri: tırnağın açıldığı fiziksel satır, metin düzenleyicideki numara).
function csvCoz(metin, ayrac, enCok = Infinity) {
  const satirlar = []; let satir = [], hucre = '', tirnak = false, i = 0, basla = 0, no = 1, acildi = 0;
  const n = metin.length;
  while (i < n && satirlar.length < enCok) {
    const c = metin[i];
    if (tirnak) {
      if (c === '"') { if (metin[i + 1] === '"') { hucre += '"'; i += 2; continue; } tirnak = false; i++; continue; }
      if (c === '\r' || (c === '\n' && metin[i - 1] !== '\r')) no++;
      hucre += c; i++; continue;
    }
    if (c === '"' && i === basla) { tirnak = true; acildi = no; i++; continue; }
    if (c === ayrac) { satir.push(hucre); hucre = ''; i++; basla = i; continue; }
    if (c === '\r' || c === '\n') {
      satir.push(hucre); satirlar.push(satir); satir = []; hucre = ''; no++;
      i += c === '\r' && metin[i + 1] === '\n' ? 2 : 1; basla = i; continue;
    }
    let j = i + 1; while (j < n) { const d = metin[j]; if (d === ayrac || d === '\r' || d === '\n') break; j++; }
    hucre += metin.slice(i, j); i = j;   // tırnaksız hücre tek parça alınır (harf harf eklemek bellek çöpü üretiyordu)
  }
  let acik = null;
  if (satirlar.length < enCok && (satir.length || basla < n)) {
    satir.push(hucre); satirlar.push(satir);
    if (tirnak) acik = { satir: satirlar.length, dosyaSatiri: acildi };
  }
  return { satirlar, acik };
}

const ADAYLAR = [';', '\t', ',', '|'];   // eşitlikte öncelik: Türkçe Excel ';', Excel'den yapıştırma sekme

/**
 * Ayracı bütün tablodan bir kez seçer (satır satır değil) ve nasıl seçtiğini söyler:
 * {ayrac, kesin, diger?, ust, alt, adaylar: [{ayrac, genislik, uyan, govde, ust, alt}]}. Aday ayraçlar tırnak dışında sayılır.
 * - İlk satır "sep=;" ise (Excel'in ayraç bildirimi) o ayraç kullanılır.
 * - Her aday için ilk 100 kayıtta en sık sütun sayısı (genislik, en az 2) bulunur. Bu genişliğe uyan ilk satırdan önceki en çok
 *   10 satır (rapor adı, tarih, boş satır) ve dosya 100 kayıttan kısaysa uyan son satırdan sonraki en çok 5 satır (dip not)
 *   oylamaya katılmaz: ust, alt (ikisi birlikte gövdenin yarısını geçerse hiçbiri dışlanmaz). Kalan gövdede genişliğe
 *   uyan satır sayısı uyan, gövde govde.
 * - Bölünen satırların hepsi bölünmeden tek sayı olarak okunuyorsa aday elenir: tek sütunda "1,5" ondalıktır. "2024,2025"
 *   (iki yıl) ve "1,2,3" sayı değil, sütundur.
 * - Virgül elenir: ';' ya da sekme bütün satırları aynı sayıda sütuna bölüyorsa ("1,5<sekme>2,5" iki sütundur) ya da başka bir
 *   aday gövdesinin yarısından çoğunu aynı genişliğe bölüyor ve o okumada virgül taşıyan hücrelerin hepsi sayıysa ("14.122,03":
 *   virgül ondalıktır; başlık satırına bakılmaz).
 * - Puan: uyan x (genislik - 1) x uyan / govde (uyan satırlardaki ayraç sayısı, tutarlılıkla çarpılı). Eşitlikte dışlanan
 *   satırı az olan, sonra ; sekme , | önceliği. Uyan aday yoksa ';'.
 * - Uyan aday yoksa ve dosya tek sütunluysa tekSutun: true (ayrac yine ';' döner; okuyan işlevler satırı bölmez).
 * - kesin false: başka bir adayın puanı seçilenin en az yarısı (diger). Çağıran seçimi kullanıcıya gösterir.
 */
// Boş son hücrelerin ayracı yazılmamış tablo: satırlar değişik genişliktedir ama hiçbiri başlıktan geniş değildir. İlk 11 dolu
// satırın en genişi (en az 3 hücre, hepsi dolu, hiçbiri sayı değil; üstündeki satırlar bölünmüyor) başlıksa, ondan sonraki bölünen satırlar ona uyuyor sayılır.
// Virgül metinde de çok geçer: başlık ilk dolu satır olmalı ve en az bir veri satırı onun kadar geniş olmalıdır.
function baslikGenisligi(dolu, gen, a) {
  const en = gen.reduce((x, y) => Math.max(x, y), 0), i = gen.indexOf(en);
  if (en < 3 || i > UST_SINIR || gen.slice(0, i).some(g => g > 1) || gen.every(g => g === en)) return gen;
  if (dolu[i].slice(0, en).some(h => bosMu(h) || sayiCoz(h).durum !== 'gecersiz') || (a === ',' && (i > 0 || gen.lastIndexOf(en) === i))) return gen;
  return gen.map((g, j) => (j > i && g > 1 ? en : g));
}
const sonDolu = r => { let k = r.length; while (k > 0 && bosMu(r[k - 1])) k--; return k; };
const SEP = /^\uFEFF?sep=([^\r\n"])(?=\r|\n|$)/i;
const YIL_CIFTI = /^(19|20)\d\d,(19|20)\d\d$/;
const ORNEK_KAYIT = 100, UST_SINIR = 10, ALT_SINIR = 5;
function ayracOlc(metin, a) {
  if (!metin.includes(a)) return null;
  let { satirlar: kayit, acik } = csvCoz(metin, a, ORNEK_KAYIT);
  // Bu ayraçla açılan tırnak hiç kapanmıyorsa dosyanın kalanı tek hücreye girer ve aday haksız yere oy yitirir (başka ayraç
  // kazanır, bozukluk gizlenirdi): oylamada o satırdan sonrası tırnaksız sayılır. Aday seçilirse okuma kapanmayan-tirnak verir.
  if (acik) kayit = kayit.slice(0, acik.satir - 1).concat(metin.split(/\r\n|\r|\n/).slice(acik.dosyaSatiri - 1).slice(0, ORNEK_KAYIT - acik.satir + 1).map(s => s.split(a)));
  const dolu = kayit.filter(r => r.some(h => !bosMu(h)));
  if (!dolu.length) return null;
  let gen = dolu.map(sonDolu);
  // Seyrek tablo ("İptal,,"): sondaki boş hücreler sayılmayınca genişlik dağılır; ayraç sayısı her satırda aynıysa o esastır
  // (tek tük bozuk satır bunu değiştirmez: en çok beşte biri, küçük tabloda bir satır ayrılabilir)
  const boy0 = dolu[0].length, ayri = dolu.filter(r => r.length !== boy0).length;
  if (boy0 > 1 && gen.some(g => g !== gen[0]) && (!ayri || (dolu.length > 3 && ayri <= Math.max(1, Math.floor(dolu.length / 5))))) gen = dolu.map(r => r.length);
  else gen = baslikGenisligi(dolu, gen, a);
  const say = new Map(); gen.forEach(g => say.set(g, (say.get(g) || 0) + 1));
  let mod = 0, modSay = 0;
  for (const [g, s] of say) if (s > modSay || (s === modSay && g > mod)) { mod = g; modSay = s; }
  if (mod < 2) return null;
  const bolunen = dolu.filter(r => r.length > 1).map(r => r.join(a));
  if (!YIL_CIFTI.test(kirp(bolunen[0])) && bolunen.every(s => sayiCoz(s).durum !== 'gecersiz')) return null;
  const ilk = gen.indexOf(mod), kalan = gen.length - 1 - gen.lastIndexOf(mod);
  let ust = ilk <= UST_SINIR ? ilk : 0, alt = kayit.length < ORNEK_KAYIT && kalan <= ALT_SINIR ? kalan : 0;
  if ((ust + alt) * 2 > gen.length - ust - alt) ust = alt = 0;   // "birkaç satır": gövdenin yarısından çoğu dışlanmaz
  return { ayrac: a, genislik: mod, uyan: modSay, govde: gen.length - ust - alt, ust, alt, tam: modSay === gen.length, dolu };
}
// Adayın puanı: uyan satırlardaki ayraç sayısı x tutarlılık = uyan x (genislik - 1) x uyan / govde. Geniş ve tutarlı tablo
// rastlantı olamaz; her satırında bir virgül bulunan metin sütunu (2 sütun) 5 sütunlu tabloyu geçemez. Tam sayılarla
// karşılaştırılır (iki eş aynı sonucu versin): x, y'den iyi mi; eşitlikte dışlanan satırı az olan, sonra ADAYLAR sırası.
const ayracPuan = (x, y) => x.uyan * x.uyan * (Math.min(x.genislik, 50) - 1) * y.govde - y.uyan * y.uyan * (Math.min(y.genislik, 50) - 1) * x.govde;
const ayracIyi = (x, y) => { const p = ayracPuan(x, y); return p ? p > 0 : x.ust + x.alt < y.ust + y.alt; };
// o, en'e yakın mı: puanı en az yarısı (en bütün satırlarda tutarlıyken o değilse yakın sayılmaz)
// Öteki ayraç seçilen tablonun başlığında hiç geçmiyor ve o başlık tam (en az üç sütun, hepsi dolu metin, satırların %80'i uyuyor)
// ise ayraç veri hücrelerinin içindedir ("No: 5, Kat 2, Kadıköy"); rakip sayılıp gereksiz uyarı çıkarmaz.
const basliktaYok = (o, en) => { const b = en.dolu[en.ust]; return en.genislik >= 3 && en.uyan * 5 >= en.govde * 4 && sonDolu(b) === en.genislik &&
  b.slice(0, en.genislik).every(h => !bosMu(h) && !h.includes(o.ayrac) && sayiCoz(h).durum === 'gecersiz'); };
const ayracYakin = (o, en) => !(en.tam && !o.tam) && !basliktaYok(o, en) &&
  2 * o.uyan * o.uyan * (Math.min(o.genislik, 50) - 1) * en.govde >= en.uyan * en.uyan * (Math.min(en.genislik, 50) - 1) * o.govde;
// Virgülsüz tam başlığın altında, dolu hücrelerinin hepsi sayı ve en az yarısı virgüllü bir sütun varsa virgül ondalıktır; açıklama
// sütunundaki "gecikti, bilgi verildi" bunu değiştirmez.
function tutarSutunu(o) {
  const b = o.dolu[o.ust], G = o.genislik; if (sonDolu(b) !== G || b.some(h => h.includes(','))) return false;
  const govde = o.dolu.slice(o.ust + 1, o.dolu.length - o.alt);
  for (let c = 0; c < G; c++) {
    const h = govde.filter(r => r.length > c && !bosMu(r[c])).map(r => kirp(r[c]));
    if (h.length > 1 && h.filter(x => x.includes(',')).length * 2 >= h.length && h.every(x => sayiCoz(x).durum !== 'gecersiz')) return true;
  }
  return false;
}
export function ayracSec(metin) {
  metin = metin.replace(/^\uFEFF/, '');
  const bildirim = SEP.exec(metin); if (bildirim) return { ayrac: bildirim[1], kesin: true, ust: 0, alt: 0, adaylar: [] };
  let olcum = ADAYLAR.map(a => ayracOlc(metin, a)).filter(Boolean);
  const virgul = olcum.find(o => o.ayrac === ',');
  if (virgul) {
    let once = null; for (const o of olcum) if ((o.ayrac === ';' || o.ayrac === '\t') && (!once || ayracIyi(o, once))) once = o;
    const ondalik = o => {
      if (o.uyan * 2 <= o.govde) return false;
      // Tırnağın yuttuğu satır ("34.545,81\n2") parçalarıyla sayılır: tek hatalı tırnak virgülü ayraç yapmasın
      const h = o.dolu.slice(o.ust + 1, o.dolu.length - o.alt).flat()
        .flatMap(x => (COK_SATIR.test(x) ? x.split(SATIR_SONU).flatMap(p => p.split(o.ayrac)) : x)).filter(x => x.includes(','));
      return (h.length > 0 && h.every(x => sayiCoz(x).durum !== 'gecersiz')) || tutarSutunu(o);
    };
    if ((once && once.tam) || olcum.some(o => o !== virgul && ondalik(o))) olcum = olcum.filter(o => o !== virgul);
  }
  let en = null; for (const o of olcum) if (!en || ayracIyi(o, en)) en = o;
  if (!en) {
    const sonuc = { ayrac: ';', kesin: true, ust: 0, alt: 0, adaylar: [] };
    if (tekSutunMu(metin)) sonuc.tekSutun = true;
    return sonuc;
  }
  let diger = null;
  for (const o of olcum) {
    if (o === en || !ayracYakin(o, en)) continue;
    if (!diger || ayracIyi(o, diger)) diger = o;
  }
  const yalin = ({ ayrac, genislik, uyan, govde, ust, alt }) => ({ ayrac, genislik, uyan, govde, ust, alt });
  const sonuc = { ayrac: en.ayrac, kesin: !diger, ust: en.ust, alt: en.alt, adaylar: [en, ...olcum.filter(o => o !== en)].map(yalin) };
  if (diger) sonuc.diger = diger.ayrac;
  return sonuc;
}
// Hiçbir ayraç tabloyu bölmüyorsa: ilk dolu satırda aday ayraç yok ve ';' hiçbir satırı üç alana bölmüyorsa dosya tek
// sütunludur; hücre içindeki tek tük ';' ("Somun; paslanmaz") ayraç sayılmaz.
const TEK_SUTUN = '\uE002';
function tekSutunMu(metin) {
  const kayit = csvAyristir(metin, ';', ORNEK_KAYIT).filter(r => r.some(h => !bosMu(h)));
  return kayit.length > 0 && kayit.every(r => sonDolu(r) <= 2) && !ADAYLAR.some(a => kayit[0].join(';').includes(a));
}
export function ayracBul(metin) { return ayracSec(metin).ayrac; }

/**
 * Metin → {satirlar, ayrac}: başlık seçmeden bütün satırlar, hücreler olduğu gibi (kendi başlık kuralı olan projeler için).
 * "sep=;" bildirim satırı boş satır [''] olur; Excel satır numarası kaymaz.
 * Bazı veritabanı dökümleri ayracı ters bölüyle kaçırır ("Tanzania\\, United Republic of"); yalnız satır genişliklerini
 * düzeltiyorsa öyle okunur ("C:\\Rapor\\" ile biten hücre bozulmasın).
 */
const KACIS = '\uE000';   // özel kullanım alanı: metinde geçmez, geçiyorsa kaçış denenmez
function ayir(metin, a) {
  let { satirlar, acik } = csvCoz(metin, a), kacis = 0;
  if (metin.includes('\\' + a) && !metin.includes(KACIS)) {
    const cesit = R => new Set(R.filter(r => r.length > 1).map(r => r.length)).size;
    const parca = metin.split('\\' + a), diger = csvCoz(parca.join(KACIS), a);
    if (cesit(diger.satirlar) < cesit(satirlar)) { satirlar = diger.satirlar.map(r => r.map(h => h.split(KACIS).join(a))); acik = diger.acik; kacis = parca.length - 1; }
  }
  if (SEP.test(metin)) satirlar[0] = [''];
  return { satirlar, acik, kacis };
}
export function satirlaraAyir(metin, ayrac = null) {
  metin = metin.replace(/^\uFEFF/, '');
  const s = ayrac ? { ayrac } : ayracSec(metin);
  return { satirlar: ayir(metin, s.tekSutun ? TEK_SUTUN : s.ayrac).satirlar, ayrac: s.ayrac };
}

/**
 * satirlaraAyir'ın sessiz kalmayan hali: {satirlar, ayrac, uyarilar}. Dosya sonuna kadar kapanmayan tırnakta
 * IceAktarmaHatasi('kapanmayan-tirnak', {satir, dosyaSatiri}) verir (tırnak içindeki satır sonu ve ayraç geçerlidir).
 * uyarilar: {kod: 'ayrac-belirsiz', ayrac, diger, adaylar} (ayracSec kesin değil), {kod: 'ters-bolu-kacis', sayi} (ters bölüyle
 * kaçırılmış ayraç hücre içi sayıldı). Başlığı kendi kuralıyla bulan proje bunu, ardından alanSayisiDenetle'yi kullanır.
 */
export function satirlariOku(metin, secenekler = {}) {
  metin = metin.replace(/^\uFEFF/, '');
  const uyarilar = []; let a = secenekler.ayrac, tek = false;
  if (!a) { const s = ayracSec(metin); a = s.ayrac; tek = !!s.tekSutun; if (!s.kesin) uyarilar.push({ kod: 'ayrac-belirsiz', ayrac: a, diger: s.diger, adaylar: s.adaylar }); }
  const { satirlar, acik, kacis } = ayir(metin, tek ? TEK_SUTUN : a);
  if (acik) throw new IceAktarmaHatasi('kapanmayan-tirnak', acik);
  if (kacis) uyarilar.push({ kod: 'ters-bolu-kacis', sayi: kacis });
  return { satirlar, ayrac: a, uyarilar };
}

/**
 * Alan sayısı denetimi (ortak kural K4). satirlar: ham satırlar; baslikIndeksi: başlığın 0 tabanlı indeksi (üstündeki
 * satırlara bakılmaz); -1: başlık yok, bütün satırlar veri (genişlik en sık alan sayısıdır).
 * → {genislik, atlananlar: [{satir, neden: 'alan-fazla' | 'alan-eksik', alan, beklenen, hucreler}], doldurulanlar: [satir],
 *    onayGerekir, uyarilar}; satir 1 tabanlı. uyarilar: 'alan-sayisi' (atlanan), 'alan-dolduruldu', 'onay-gerekir',
 *    'kayma-supheli', 'cok-satirli-hucre' (yalnız ayrac verilirse; son ikisi `satirlar` listesiyle).
 * - Beklenen genişlik başlığın son dolu hücresine kadardır. Başlığın sonunda boş hücre varsa ("Ad;Soyad;"), veri satırlarının
 *   yarısından çoğunda da o alan varsa ve en az birinde doluysa adsız sütun sayılır (tabloOku "Sütun C" der).
 * - Fazla: son dolu hücresi beklenenin ötesinde → atlanır. Sondaki boş hücreler ("Ali;Kaya;;") sayılmaz. Veri satırlarının
 *   yarısından çoğu fazla alanlıysa IceAktarmaHatasi('baslik-uyusmuyor', {beklenen, bulunan, sayi, veri, yon: 'fazla'}).
 * - Kısa (alan sayısı beklenenden az): boş son sütunun ayracı yazılmamıştır, satır sağlamdır → doldurulanlar'a girer, çağıran
 *   sonuna boş hücre koyar. Hücreleri sütunların türüne uymuyorsa (kaymisMi) alan ortadan düşmüştür → 'alan-eksik' ile atlanır.
 *   ayrac verilirse, eksik alanları içindeki ayraçlar kadar olan çok satırlı hücre de (tırnak sonraki satırı yutmuş) atlanma nedenidir.
 *   Metin sütunları arasındaki kayma türden anlaşılamaz: doldurulan satır her zaman sayılır ve söylenir.
 * - Fazla ayraç boş hücreye denk geldiyse (son dolu hücre sınırın içinde ama satır ötekilerden uzun) ya da son sütunu yer yer boş
 *   tabloda tam genişlikteki satırın hücreleri bir alan sağa kaymış görünüyorsa satır alınır ama 'kayma-supheli' ile söylenir.
 * - Çok satırlı hücrenin içindeki satır tablonun satırına benziyorsa (satirYuttuMu) 'cok-satirli-hucre' ile söylenir.
 * - Kısa satırlar yarıdan çoksa onayGerekir: aynı alan bütün satırlarda ortadan düşmüş de olabilir, dosyadan anlaşılamaz.
 *   Çağıran önizleme gösterip kullanıcının onayını almadan kaydetmez.
 */
export function alanSayisiDenetle(satirlar, baslikIndeksi = 0, ayrac = null, ham = satirlar) {
  const bas = satirlar[baslikIndeksi] || [], B = sonDolu(bas), H = bas.length, veri = [];
  for (let i = baslikIndeksi + 1; i < satirlar.length; i++) { const w = sonDolu(satirlar[i]); if (w) veri.push([i, w, satirlar[i].length]); }
  let G = B;
  if (baslikIndeksi < 0) G = Math.min(enSik(veri.map(v => v[2])), veri.reduce((m, v) => Math.max(m, v[1]), 0));
  else for (let g = H; g > B; g--) if (veri.filter(v => v[2] >= g).length * 2 > veri.length && veri.some(v => v[1] >= g && v[1] <= H)) { G = g; break; }
  const atlananlar = [], doldurulanlar = [], kayma = [], yutan = [], yutulanlar = []; let fazla = 0, eksik = 0, turler = null, ilkSutun = null;
  const tur = () => (turler ??= sutunTurleri(satirlar, veri, G));
  // Satır "olağan" uzunluğu: başlık kadar; satırların çoğu daha uzunsa (her satırın sonunda ayraç) o uzunluk
  const uzun = veri.filter(v => v[2] > Math.max(G, H)), olagan = uzun.length * 2 > veri.length ? enSik(uzun.map(v => v[2])) : Math.max(G, H);
  // Son sütun yer yer boş ve bazı satırlar kısa yazılmışsa fazla alanlı satır tam genişlikte görünebilir (boş son hücre kırpılmış)
  const sonBos = veri.some(v => v[1] < G), kisaVar = veri.some(v => v[2] < G);
  for (const [i, w, n] of veri) {
    if (w > G) { fazla++; atlananlar.push({ satir: i + 1, neden: 'alan-fazla', alan: w, beklenen: G, hucreler: satirlar[i] }); }
    else if (n < G) {
      if (satirYutmus(satirlar[i], G, ayrac) || kaymisMi(satirlar[i], tur(), G)) { eksik++; atlananlar.push({ satir: i + 1, neden: 'alan-eksik', alan: n, beklenen: G, hucreler: satirlar[i] }); }
      else doldurulanlar.push(i + 1);
    } else if (n > olagan || (sonBos && w === G && sagaKaymis(satirlar[i], tur(), kisaVar))) kayma.push(i + 1);
  }
  if (ayrac !== null) {
    for (const a of atlananlar) { const n = yutulanSay(ham[a.satir - 1], G, ayrac); if (n) a.yutulan = n; }
    const atla = new Set(atlananlar.map(a => a.satir - 1));
    for (const [i] of veri) {
      if (atla.has(i) || !ham[i].some(h => COK_SATIR.test(h))) continue;
      const n = satirYuttuMu(ham[i], G, ayrac, tur(), ilkSutun ??= ilkSutunBilgi(satirlar, veri));
      if (n) { yutan.push(i + 1); yutulanlar.push(n); }
    }
  }
  const yutulan = topla(atlananlar.map(a => a.yutulan || 0));
  const uyarilar = [], kisa = eksik + doldurulanlar.length, onayGerekir = kisa * 2 > veri.length;
  if (fazla * 2 > veri.length) throw new IceAktarmaHatasi('baslik-uyusmuyor', { beklenen: G, bulunan: enSik(atlananlar.filter(x => x.neden === 'alan-fazla').map(x => x.alan)), sayi: fazla, veri: veri.length, yon: 'fazla' });
  if (atlananlar.length) uyarilar.push({ kod: 'alan-sayisi', sayi: atlananlar.length, fazla, eksik, ilk: atlananlar[0].satir, beklenen: G, veri: veri.length, ...(yutulan ? { yutulan } : {}) });
  if (doldurulanlar.length) uyarilar.push({ kod: 'alan-dolduruldu', sayi: doldurulanlar.length, ilk: doldurulanlar[0], beklenen: G, veri: veri.length });
  if (onayGerekir) uyarilar.push({ kod: 'onay-gerekir', sayi: kisa, beklenen: G, veri: veri.length });
  if (kayma.length) uyarilar.push({ kod: 'kayma-supheli', sayi: kayma.length, ilk: kayma[0], beklenen: G, veri: veri.length, satirlar: kayma });
  if (yutan.length) uyarilar.push({ kod: 'cok-satirli-hucre', sayi: yutan.length, ilk: yutan[0], satirlar: yutan, yutulan: topla(yutulanlar), yutulanlar });
  return { genislik: G, atlananlar, doldurulanlar, onayGerekir, uyarilar };
}
// Tam genişlikteki satıra araya bir alan girmiş mi: baskın türü metin olmayan sütuna başka tür düşmüşse ve bir hücre çıkarılıp sonrası sola
// kaydırılınca bütün aykırılıklar gidiyor, en az biri de sayı, tarih ya da saat hücresiyle doluyorsa. Tek aykırılık ("İPTAL" yazan
// tutar) yalnız dosyada kısa satır da varsa yeter: boş son hücreler kırpılıyor demektir. İlk elemede yalnız ilk harfe bakılır (hız).
const RAKAMSIZ = /^[^0-9+\-.,%(₺$€]/;
function sagaKaymis(r, turler, kisaVar) {
  let supheli = false;
  for (let j = 0; j < turler.length; j++) if (turler[j] && turler[j].tur !== 'metin' && RAKAMSIZ.test(kirp(r[j]))) { supheli = true; break; }
  if (!supheli) return false;
  const G = turler.length, t = r.slice(0, G).map(hucreTuru), aykiri = [];
  for (let j = 0; j < G; j++) if (t[j] && turler[j] && turler[j].tur !== t[j]) aykiri.push(j);
  if (!aykiri.length || (aykiri.length < 2 && !kisaVar)) return false;
  for (let k = 0; k < G; k++) {
    const y = t.slice(0, k).concat(t.slice(k + 1));
    if (y.every((x, j) => !x || !turler[j] || turler[j].tur === x) && aykiri.some(j => y[j] && y[j] !== 'metin')) return true;
  }
  return false;
}
const COK_SATIR = /[\r\n]/, SATIR_SONU = /\r\n|\r|\n/;
// Hücrenin yazım kalıbı: harf dizileri A, rakam dizileri 9 ("ZZ-14" → "A-9")
const kalip = s => s.replace(/[0-9]+/g, '9').replace(/[^\x00-@\[-\x60{-\x7f\u00a0]+/g, 'A');
// İlk sütunun değerleri ve (rakam taşıyan, en çok 1.000 satırlık örneğin en az %80'inde aynıysa) yazım kalıbı
function ilkSutunBilgi(satirlar, veri) {
  const degerler = new Set(), say = new Map(); let n = 0, en = null, enCok = 0;
  for (const [i] of veri) degerler.add(kirp(satirlar[i][0]));
  for (const [i] of ornekle(veri)) { const h = kirp(satirlar[i][0]); if (h !== '' && !COK_SATIR.test(h)) { n++; const k = kalip(h); say.set(k, (say.get(k) || 0) + 1); } }
  for (const [k, s] of say) if (s > enCok) { en = k; enCok = s; }
  return { degerler, kalip: n >= 2 && enCok * 5 >= n * 4 && en.includes('9') ? en : null };
}
/**
 * Çok satırlı hücre sonraki tablo satırını yutmuş mu. Hücre tırnaksız yazılmış gibi yeniden satırlara bölünür; ikinci ve sonraki
 * satırlardan biri tablonun satırına benziyorsa evet. Benzemek: hücreleri sütun türlerine uyar ve şu kanıtlardan biri vardır:
 * - ilk hücresi ilk sütunun kalıbındadır ("ZZ-3"; satır kısa da olabilir) ve ya tırnağın açıldığı satır tam genişliktedir ya da bu
 *   satırın kendi ayracı vardır ("bkz.\nZZ-3" notu yutulmuş satır değildir),
 * - tırnağın açıldığı satır da bu satır da tam genişliktedir (ortadaki sütunun gerçek çok satırlı notunda ilk satır hep kısadır) ve bu
 *   satır ya kendi ayraçlarıyla tamdır (en az üç sütun) ya da ilk hücresi ilk sütunda geçen bir değerdir ("forklift") ya da hücre son
 *   sütunda değildir (iki sütunlu tabloda ayrıca sayı, tarih ya da saat sütunu tutmalı).
 * Metin sütunlarında kanıt yoksa söylenmez ("Ali;Şoför" listesinde "Veli;Depocu"): bu yüzden kapanacaklar ayrıca onaylanır.
 */
function satirYuttuMu(r, G, ayrac, turler, iz) {
  let say = 0;   // yutulan tablo satırı sayısı
  r.forEach((h, j) => {
    if (!COK_SATIR.test(h)) return;
    const parca = h.split(SATIR_SONU), tamIlk = j + parca[0].split(ayrac).length >= G;   // tırnağın açıldığı satır kendi başına tam mı
    say += parca.filter((p, n) => {
      if (!n || bosMu(p)) return false;
      const oz = p.split(ayrac), hucre = n === parca.length - 1 ? oz.concat(r.slice(j + 1)) : oz;
      if (G > 1 && hucre.length < 2) return false;
      const ilk = kirp(hucre[0]);
      const uyan = tamIlk && hucre.length === G, sayili = () => hucre.some((x, k) => turler[k] && turler[k].tur !== 'metin' && hucreTuru(x) === turler[k].tur);
      const kanit = (tamIlk && G >= 3 && oz.length === G) || (uyan && j < G - 1 && (G >= 3 || sayili())) || (ilk !== '' && ((uyan && iz.degerler.has(ilk)) || ((tamIlk || oz.length > 1) && kalip(ilk) === iz.kalip)));
      return kanit && !hucre.slice(0, G).some((x, k) => { const t = hucreTuru(x); return t && turler[k] && turler[k].tur !== t; });
    }).length;
  });
  return say;
}
// Alınmayan satırın çok satırlı hücrelerinde kalan dosya satırı sayısı: tırnağın açıldığı satır kendi başına tamsa ayraçla bölünen (ya da
// arkasından hücre gelen) her satır, tam değilse tablonun en az yarısı kadar alanı olan satır sayılır. Gerçek çok satırlı not sayılmaz.
function yutulanSay(r, G, ayrac) {
  let say = 0;
  if (ayrac !== null) r.forEach((h, j) => {
    if (!COK_SATIR.test(h)) return;
    const parca = h.split(SATIR_SONU), tamIlk = j + parca[0].split(ayrac).length >= G;
    parca.forEach((p, n) => {
      if (!n) return;
      const oz = p.split(ayrac), hucre = n === parca.length - 1 ? oz.concat(r.slice(j + 1)) : oz;
      if (hucre.some(x => !bosMu(x)) && ((tamIlk && (hucre.length > 1 || G === 1)) || (oz.length > 1 && oz.length * 2 >= G))) say++;
    });
  });
  return say;
}
const satirYutmus = (r, G, ayrac) => ayrac !== null && r.some(h => COK_SATIR.test(h) && r.length + h.split(ayrac).length - 1 >= G);
const topla = v => v.reduce((x, y) => x + y, 0);
// En sık sayı (eşitlikte büyük olan; boş listede 0)
function enSik(sayilar) {
  const say = new Map(); let en = 0, enCok = 0;
  for (const x of sayilar) say.set(x, (say.get(x) || 0) + 1);
  for (const [x, s] of say) if (s > enCok || (s === enCok && x > en)) { en = x; enCok = s; }
  return en;
}
// Hücrenin türü: 'tarih' | 'saat' | 'sayi' | 'metin'; boş hücre ve "değer yok" yazımları ("-", NULL, N/A, yok) null (kanıt sayılmaz)
const UZUN_KOD = /^0[0-9]{11,}$/;
const SAAT = /^[0-9]{1,2}:[0-9]{2}(:[0-9]{2})?$/, YOK = /^([-\u2013\u2014]+|#?n\/a|null|none|nan|yok|\?)$/i;
const KOD = /^\S*[0-9]\S*$/;   // MAT151, QA.68: boşluksuz ve rakamlı
function hucreTuru(h) {
  const s = kirp(String(h ?? ''));
  if (s === '' || YOK.test(s) || UZUN_KOD.test(s)) return null;   // 000000000000024456: SAP kodu, sayı kanıtı değil
  return TARIH.test(s) ? 'tarih' : SAAT.test(s) ? 'saat' : sayiCoz(s).durum !== 'gecersiz' ? 'sayi' : 'metin';
}
/**
 * Sütunların baskın türü: [{tur, saf, tek, kodsuz}] ya da null (karışık, az örnek). En çok 1.000 satırdan (eşit aralıkla) bakılır. Önce tam
 * genişlikli satırlar (en az 5 dolu hücre ya da hepsi aynı türde 3), yetmezse bütün satırlar (en az 3). Baskın: %80; saf: %95.
 */
const ornekle = v => (v.length <= 1000 ? v : Array.from({ length: 1000 }, (_, k) => v[Math.floor(k * v.length / 1000)]));
function sutunTurleri(satirlar, veri, G) {
  const say = v => {
    const T = Array.from({ length: G }, () => ({ n: 0 }));
    for (const [i] of ornekle(v)) for (let j = 0; j < G && j < satirlar[i].length; j++) { const t = hucreTuru(satirlar[i][j]); if (t) { T[j].n++; T[j][t] = (T[j][t] || 0) + 1; if (t === 'metin' && KOD.test(kirp(satirlar[i][j]))) T[j].r = 1; } }
    return T;
  };
  const baskin = (s, tamMi) => { if (s.n >= 3) for (const t of ['sayi', 'tarih', 'saat', 'metin']) if ((s[t] || 0) * 5 >= s.n * 4 && (!tamMi || s.n >= 5 || s[t] === s.n)) return { tur: t, saf: s[t] * 20 >= s.n * 19 }; return null; };
  // tek: türün payı, bakılan aykırı hücre düşülünce en az %80; değilse sütun karışıktır ve aykırı hücre alanın kaydığını göstermez (kaymisMi)
  const tam = say(veri.filter(v => v[2] >= G)), hepsi = say(veri);
  return hepsi.map((s, j) => {
    const a = baskin(tam[j], true), b = baskin(s, false);
    const x = a && b && a.tur !== b.tur ? null : a || b;
    // Yalnız iki dolu hücresi olan ve ikisi de aynı türde sütun tür kanıtı değildir; yalnız kayan hücre oraya oturur mu diye bakılır
    const iki = !x && s.n === 2 && ['sayi', 'tarih', 'saat', 'metin'].find(t => s[t] === 2);
    if (iki) return { tur: iki, saf: false, tek: false, iki: true, kodsuz: iki === 'metin' && !s.r };
    return x && { ...x, tek: (s[x.tur] || 0) * 10 >= (s.n - 1) * 8, kodsuz: x.tur === 'metin' && !s.r };
  });
}
/**
 * Kısa satırın alanı ortadan mı düşmüş? Türü saf sayı, tarih ya da saat olan sütunda başka tür varsa hücreler araya boşluk
 * konarak türü uyan sütunlara sırayla yerleştirilebiliyorsa evet (kod taşımayan metin sütununa "MAT151" oturmaz); yerleşemiyorsa satır
 * kaymamıştır, içinde beklenmeyen bir değer vardır: doldurulur ve sayılır. Öteki aykırılıkta
 * (metin sütununda sayı, karışık sütun) yalnız araya bir boş hücre koymak bütün aykırılıkları gideriyorsa evet: sağlam satırdaki
 * tek tük değer ("Adres" sütununda "12") satırı düşürmesin. Bütün satır tek hücredeyse ve başka bir ayraçla bölününce sütun
 * türlerine (en az bir sayı, tarih ya da saat sütunuyla) tam oturuyorsa satır o ayraçla yazılmıştır: o da evet.
 */
function kaymisMi(r, turler, G) {
  const iki = turler.map(s => (s && s.iki ? s : null)); turler = turler.map(s => (s && s.tek ? s : null));
  if (sonDolu(r) === 1 && ADAYLAR.some(a => {
    const p = r[0].split(a).map(hucreTuru); let kanit = false;
    return p.length === G && p.every((x, j) => { const s = turler[j]; if (x && s && s.tur === x && x !== 'metin') kanit = true; return !x || !s || s.tur === x; }) && kanit;
  })) return true;
  const t = r.map(hucreTuru); let aykiri = false, safAykiri = false;
  for (let j = 0; j < t.length; j++) {
    const s = turler[j]; if (!t[j] || !s || s.tur === t[j]) continue;
    if (s.saf && s.tur !== 'metin') safAykiri = true;
    aykiri = true;
  }
  if (!aykiri) return false;
  const sigar = (j, i) => { const s = turler[j] || iki[j], x = t[i]; return !x || !s || (s.tur === x && !(x === 'metin' && s.kodsuz && KOD.test(kirp(r[i])))); };
  if (safAykiri) {
    if (sonDolu(r) === 1) return true;   // "Rapor sonu, …": tek yazılık satır kayıt değildir
    for (let i = 0, j = 0; i < sonDolu(r); i++, j++) { while (j < G && !sigar(j, i)) j++; if (j === G) return false; }
    return true;
  }
  for (let k = 0; k < t.length; k++) if (t.every((_, i) => sigar(i < k ? i : i + 1, i))) return true;
  return false;
}

/* ------------------------------------------------------------------ (b) Başlıklar */

/** "Sipariş No." → "siparis_no", "EMAIL" → "email", "ID" → "id", "İl" → "il", BOM'lu "Ad" → "ad". */
export function baslikAnahtari(b) {
  return String(b ?? '').replace(/\uFEFF/g, '').replace(/[İI]/g, 'i').replace(/ı/g, 'i').toLowerCase()
    .replace(/ğ/g, 'g').replace(/ü/g, 'u').replace(/ş/g, 's').replace(/ö/g, 'o').replace(/ç/g, 'c')
    .normalize('NFKD').replace(/[\u0300-\u036f]/g, '').replace(/[^a-z0-9]+/g, '_').replace(/^_+|_+$/g, '');
}

/**
 * Başlıkları alanlara eşler. alanlar: {alan: [eş ad, …]} (alanın kendi adı da eş sayılır). Önce tam eşleşme, sonra
 * "eş_" ile başlayan ("Tutar (TL)" → tutar). Her sütun bir alana gider. → {eslesme: {alan: sütun indeksi}, eksik, eslenmeyenler}
 */
export function basliklariEsle(basliklar, alanlar) {
  const anahtar = basliklar.map(baslikAnahtari), eslesme = {}, kullanildi = new Set();
  for (const onek of [false, true]) {
    for (const [alan, esler] of Object.entries(alanlar)) {
      if (alan in eslesme) continue;
      for (const es of [alan, ...esler].map(baslikAnahtari).filter(Boolean)) {
        const i = anahtar.findIndex((k, j) => !kullanildi.has(j) && (k === es || (onek && k.startsWith(es + '_'))));
        if (i >= 0) { eslesme[alan] = i; kullanildi.add(i); break; }
      }
    }
  }
  const sirali = {}; for (const alan of Object.keys(alanlar)) if (alan in eslesme) sirali[alan] = eslesme[alan];
  return { eslesme: sirali, eksik: Object.keys(alanlar).filter(a => !(a in eslesme)), eslenmeyenler: basliklar.filter((_, j) => !kullanildi.has(j)) };
}

/**
 * Başlık satırının indeksi (0 tabanlı; yoksa -1). alanlar verilirse ilk 20 satırda en çok alan eşleyen satır. Yoksa dolu
 * hücre sayısı en genişin en az %60'ı olan ve hücrelerinin hepsi sayı olmayan ilk satır (üstteki rapor adı atlanır).
 */
export function baslikSatiriBul(satirlar, alanlar = null) {
  const bak = satirlar.slice(0, 20), dolu = r => r.filter(h => !bosMu(h));
  if (alanlar) {
    let enIyi = -1, enCok = 0;
    bak.forEach((r, i) => { const k = Object.keys(basliklariEsle(r.map(kirp), alanlar).eslesme).length; if (k > enCok) { enCok = k; enIyi = i; } });
    if (enIyi >= 0) return enIyi;
  }
  const enGenis = Math.max(0, ...bak.map(r => dolu(r).length));
  if (!enGenis) return -1;
  for (let i = 0; i < bak.length; i++) {
    const d = dolu(bak[i]);
    if (d.length && d.length * 5 >= enGenis * 3 && d.some(h => sayiCoz(h).durum === 'gecersiz')) {
      const u = ustteBaslik(bak, i), k = alttaBaslik(bak, u);
      const b = k !== u ? k : darBaslik(bak, u);
      // Boşluklu üst satır yeterince doluysa da ("Sevk;;Tutar;Ürün") adlar altındaki tam satırdadır
      return b === u && grupSatiri(bak, b, b + 1) ? b + 1 : b;
    }
  }
  return bak.findIndex(r => dolu(r).length > 0);
}

// Dar tabloda üstteki bilgi satırı ("Şirket;1000", "Dönem;01.12.2026;31.12.2026") %60 eşiğini geçer. Seçilen satır dar ya da içinde sayı,
// tarih varsa altındaki ilk tam genişlikte ve hep metin satır başlık olabilir. Kanıt: onun altında hep aynı türde (sayı, tarih, saat; en
// az iki hücre) bir sütun var ve aradaki hiçbir satır o sütunda bu türü taşımıyor (taşısa veri satırıdır: "Ürün;2024" başlıktır).
function alttaBaslik(bak, i) {
  const dolu = bak.map(sonDolu), w = dolu.filter(x => x), en = Math.max(0, ...w.slice(1).map((x, j) => Math.min(x, w[j])));   // en geniş tutarlı blok: art arda en az iki satır
  if (en < 2) return i;
  const tur = bak.map(r => r.slice(0, en).map(hucreTuru)), metin = j => dolu[j] >= en && tur[j].every(t => t === 'metin');
  const k = metin(i) ? i : tur.findIndex((_, j) => j > i && metin(j));
  // Seçilen satır sayı ya da tarih taşıyorsa (yıl değilse) adları olan bir başlık değildir: aradaki satırların türü engel sayılmaz; kanıt,
  // altındaki bütün hücrelerinde rakam olan ve kendi hücresinde rakam olmayan sütundur (telefon, kod, tutar).
  const bilgi = tur[i].some((t, c) => t && t !== 'metin' && !/^(19|20)[0-9][0-9]$/.test(kirp(bak[i][c])));
  for (let c = 0; k > i && c < en; c++) {
    if (bilgi) {
      const alt = bak.slice(k + 1).filter(r => r.length > c && !bosMu(r[c])).map(r => r[c]);
      if (alt.length > 1 && !/[0-9]/.test(bak[k][c]) && alt.every(h => /[0-9]/.test(h))) return k;
      continue;
    }
    const t = sutunKaniti(tur, k, c);
    if (t && !KOD.test(kirp(bak[k][c])) && !tur.slice(i, k).some(r => r[c] === t)) return k;   // "P/80298" altında sayı: ad değil, karışık kod sütunu
  }
  return i;
}
// c sütunu i. satırda metin, altında hep aynı türde (sayı, tarih, saat) en az iki hücreyse o tür; değilse null
function sutunKaniti(tur, i, c) {
  const t = tur.slice(i + 1).map(r => r[c]).filter(Boolean);
  return tur[i][c] === 'metin' && t.length > 1 && t[0] !== 'metin' && t.every(x => x === t[0]) ? t[0] : null;
}
// Adsız sütunları olan başlık ("Kod;" altında "C;1") rapor adı sanılıp ilk veri satırı başlık yapılmasın: üstte tablo kadar ayraçlı satır
// varsa ve arada boş satır yoksa, seçilen satırın altında türü belli bir sütun aranır; yoksa ilk dolu satır başlıktır.
function darBaslik(bak, i) {
  const ust = []; for (let k = 0; k < i; k++) if (sonDolu(bak[k])) ust.push(k);
  if (!ust.length || ust.every(k => bak[k].length < bak[i].length) || ust.length < i - ust[0]) return i;
  const tur = bak.map(r => r.map(hucreTuru));
  return bak[i].some((_, c) => sutunKaniti(tur, i, c)) || grupSatiri(bak, ust[ust.length - 1], i) ? i : ust[0];
}
// Üst satır birleştirilmiş grup adları ("Sevk;;Tutar;") ya da ayraçla doldurulmuş rapor adı ("Rapor;;;"), alttaki satır tam dolu,
// yinelenmeyen ve kod gibi durmayan adlarsa başlık alttadır. Adı altındaki satırlarda aynı sütunda yineleniyorsa ("Bursa", "gri") o satır veridir. Yalnız son sütunu adsız üst satır (bos = 1) başlık olarak kalır, söylenir (baslikBul).
const bosluklu = r => r.slice(0, sonDolu(r)).some(bosMu);
function grupSatiri(bak, u, i, bos = 2) {
  const adlar = (bak[i] || []).map(kirp);
  return adlar.length >= 3 && !adlar.includes('') && new Set(adlar).size === adlar.length && (bosluklu(bak[u]) || sonDolu(bak[u]) === 1 || adlar.length - sonDolu(bak[u]) >= bos) &&
    !adlar.some(a => /^\S*[0-9]/.test(a)) && !bak.slice(i + 1).some(r => adlar.some((a, c) => r.length > c && kirp(r[c]) === a));
}

/**
 * Başlığın yeri ve emin olunmayan seçimin uyarısı → {indeks, uyarilar}. indeks 0 tabanlı (boş dosyada -1), `alanSayisiDenetle`'ye olduğu
 * gibi verilir. İki katlı metin başlıkta 'baslik-iki-katli' ({satir, ust}, seçilen üst satırsa {satir, alt}: Excel satırları) döner: hiçbir sütunun türü seçimi doğrulamıyor.
 */
export function baslikBul(satirlar, alanlar = null) {
  const i = baslikSatiriBul(satirlar, alanlar), yalniz = { indeks: i, uyarilar: [] };
  if (i < 0 || (alanlar && Object.keys(basliklariEsle(satirlar[i].map(kirp), alanlar).eslesme).length)) return yalniz;
  const bak = satirlar.slice(0, 20), tur = bak.map(r => r.map(hucreTuru)); let ust = i - 1; while (ust >= 0 && !sonDolu(bak[ust])) ust--;
  // Son sütunu yer yer boş tabloda adsız sütun "not" sütunudur, söylenmez
  if (grupSatiri(bak, i, i + 1, 1) && bak.slice(i + 2).every(r => !sonDolu(r) || sonDolu(r) === bak[i + 1].length)) return { indeks: i, uyarilar: [{ kod: 'baslik-iki-katli', satir: i + 1, alt: i + 2 }] };
  if (ust < 0 || ust < i - 1 || bak[ust].length < bak[i].length || !grupSatiri(bak, ust, i) || bak[i].some((_, c) => sutunKaniti(tur, i, c))) return yalniz;
  return { indeks: i, uyarilar: [{ kod: 'baslik-iki-katli', satir: i + 1, ust: ust + 1 }] };
}

// Seçilen satır tablonun olağan genişliğinden genişse (birleşmiş iki satır, fazla alan) ve üstünde olağan genişlikte, bütün
// hücreleri dolu, içinde metin olan bir satır varsa başlık odur. Olağan genişlik: satırların en az yarısının alan sayısı.
function ustteBaslik(bak, i) {
  const boy = bak.filter(r => r.some(h => !bosMu(h))).map(r => r.length), L = enSik(boy);
  if (L < 2 || bak[i].length <= L || boy.filter(x => x === L).length * 2 < boy.length) return i;
  const alt = bak.slice(i + 1).find(r => sonDolu(r)); if (alt && alt.length > L) return i;   // altı da geniş: birleşmiş satır değil, tablonun kendisi
  const j = bak.findIndex((r, k) => k < i && r.length === L && !r.some(bosMu) && r.some(h => sayiCoz(h).durum === 'gecersiz'));
  return j < 0 ? i : j;
}

/** Satır veri gibi mi görünüyor: dolu hücrelerinin hepsi sayı ya da tarih (başlık olamaz). Boş satırda false. */
const TARIH = /^[0-9]{1,4}[./-][0-9]{1,2}[./-][0-9]{1,4}([ T][0-9]{1,2}:[0-9]{2}(:[0-9]{2})?)?$/;
export function veriSatiriMi(hucreler) {
  const dolu = hucreler.map(h => kirp(String(h ?? ''))).filter(h => h !== '');
  return dolu.length > 0 && dolu.every(h => TARIH.test(h) || sayiCoz(h).durum !== 'gecersiz');
}

/* ------------------------------------------------------------------ (c) Sayılar */

const PARA = /^(₺|TL|TRY|\$|€|USD|EUR)|(₺|TL|TRY|\$|€|USD|EUR)$/gi;
// Eksi yazımları (K3 eki): −250 (U+2212) ve bitişik –250 düz eksi olur; tire yalnız başta ya da sondaysa eksidir ("10-20" değil).
// Boş yerine tek başına yazılan tire ("-", "₺ -"; muhasebe biçiminde sıfır ya da boş) boş sayılır.
const TEK_TIRE = /^(?:₺|TL|TRY|\$|€|USD|EUR)?\s*[-\u2010-\u2015\u2212]\s*(?:₺|TL|TRY|\$|€|USD|EUR)?$/i;
const eksiDuzle = s => s.replace(/^(\(?\s*(?:₺|TL|TRY|\$|€|USD|EUR)?\s*)(?:[\u2010\u2011\u2212\ufe63\uff0d]|[\u2012\u2013](?=\S))/i, '$1-').replace(/(\S)(\s*)(?:[\u2010\u2011\u2212\ufe63\uff0d]|(?<!\s)[\u2012\u2013])$/, '$1$2-');
const sayiDegeri = (t, eksi) => { const n = Number(t); if (!Number.isFinite(n)) return null; const d = eksi ? -n : n; return d === 0 ? 0 : d; };

/**
 * Metinden sayı, nasıl okunduğuyla: {deger, durum, adaylar?, yuzde?}. durum: 'sayi' | 'bos' | 'gecersiz' | 'belirsiz'.
 * dil: 'tr' (1.234,5), 'en' (1,234.5) ya da null (bilinmiyor). Kural: yazım tek okumaya izin veriyorsa okunur
 * ("1.234.567", "1.234,5", "1,5", "0,500"); tek ayraç ve ardından tam 3 rakam iki türlü okunabilir ("1.500", "1,500"):
 * ayraç dilin binlik ayracıysa binlik okunur (tr "1.500" = 1500, en "1,500" = 1500), değilse ya da dil bilinmiyorsa
 * 'belirsiz' döner, adaylar: [ondalık okuma, binlik okuma]. Tahmin edilmez; proje kullanıcıya sorar ya da satırı reddeder.
 * ₺/TL/$/€ atılır; "%15" ve "15%" 15 döner, yuzde: true. "(1.234)", "(-1.234)", "1.234-" ve
 * "−1.234" (U+2212) eksidir; "10-20", "250-A" ve "-5-" sayı değildir. inf, NaN, 1e400 geçersizdir.
 */
export function sayiCoz(v, dil = null) {
  if (typeof v === 'boolean') return { deger: null, durum: 'gecersiz' };
  if (typeof v === 'number') return Number.isFinite(v) ? { deger: v === 0 ? 0 : v, durum: 'sayi' } : { deger: null, durum: 'gecersiz' };
  if (v == null) return { deger: null, durum: 'bos' };
  let s = kirp(String(v));
  if (!s) return { deger: null, durum: 'bos' };
  if (TEK_TIRE.test(s)) return { deger: null, durum: 'bos' };
  const gecersiz = { deger: null, durum: 'gecersiz' };
  let eksi = false, yuzde = false;
  if (s.length > 2 && s[0] === '(' && s[s.length - 1] === ')') { eksi = true; s = s.slice(1, -1); }
  s = eksiDuzle(s).replace(/[ \u00a0\u2009\u202f]/g, '').replace(PARA, '');
  if (s.startsWith('%')) { yuzde = true; s = s.slice(1); } else if (s.endsWith('%')) { yuzde = true; s = s.slice(0, -1); }
  if (s[0] === '-' || s[0] === '+') { if (s[0] === '-') eksi = true; s = s.slice(1); }
  else if (!eksi && s.endsWith('-')) { eksi = true; s = s.slice(0, -1); }
  s = s.replace(PARA, '');
  const ek = yuzde ? { yuzde: true } : {};
  const sonuc = t => { const d = sayiDegeri(t, eksi); return d === null ? gecersiz : { deger: d, durum: 'sayi', ...ek }; };
  if (/^\d+(\.\d+)?[eE][-+]?\d+$/.test(s)) return sonuc(s);
  if (!/^(\d[\d.,]*\d|\d|[.,]\d+)$/.test(s)) return gecersiz;
  const nokta = s.split('.').length - 1, virgul = s.split(',').length - 1;
  if (!nokta && !virgul) return sonuc(s);
  if (nokta && virgul) {
    const ond = s.lastIndexOf('.') > s.lastIndexOf(',') ? '.' : ',', bin = ond === '.' ? ',' : '.';
    if ((ond === '.' ? nokta : virgul) !== 1) return gecersiz;
    const [tam, kesir] = s.split(ond);
    if (!new RegExp(`^\\d{1,3}(\\${bin}\\d{3})+$`).test(tam)) return gecersiz;
    return sonuc(tam.split(bin).join('') + '.' + kesir);
  }
  const c = nokta ? '.' : ',', k = nokta || virgul;
  if (k > 1) return new RegExp(`^\\d{1,3}(\\${c}\\d{3})+$`).test(s) ? sonuc(s.split(c).join('')) : gecersiz;
  const [a, b] = s.split(c);
  if (!(b.length === 3 && a.length >= 1 && a.length <= 3 && a[0] !== '0')) return sonuc((a || '0') + '.' + b);
  if (dil && c === (dil === 'tr' ? '.' : dil === 'en' ? ',' : null)) return sonuc(a + b);
  const ondalik = sayiDegeri(a + '.' + b, eksi), binlik = sayiDegeri(a + b, eksi);
  return { deger: null, durum: 'belirsiz', adaylar: [ondalik, binlik], ...ek };
}

/** Kısa yol: sayı ya da null (boş, geçersiz ve belirsiz null). Belirsizi kullanıcıya göstermek için sayiCoz kullan. */
export function sayiOku(v, dil = null) { const r = sayiCoz(v, dil); return r.durum === 'sayi' ? r.deger : null; }

/**
 * Bir sütunun bütün değerleri: sayiCoz sonuçları; belirsiz hücre aynı sütundaki tek okunuşlu hücrelerin kanıtıyla çözülür
 * (Türkçe Excel CSV'sinde "1,125" yanında "2,5" varsa virgül ondalıktır → 1.125). Çözülen sonuçta sutundan: true olur
 * (nasıl okunduğu söylenir). Kanıt yoksa ya da çelişiyorsa (virgül hem ondalık hem binlik) belirsiz kalır.
 */
export function sutunuCoz(degerler, dil = null) {
  const sonuclar = degerler.map(v => sayiCoz(v, dil)), rol = { '.': new Set(), ',': new Set() };
  degerler.forEach((v, i) => {
    if (sonuclar[i].durum !== 'sayi' || typeof v !== 'string') return;
    const t = v.replace(/[^\d.,]/g, ''), n = (t.match(/\./g) || []).length, v2 = (t.match(/,/g) || []).length;
    if (n && v2) { const o = t.lastIndexOf('.') > t.lastIndexOf(',') ? '.' : ','; rol[o].add('ondalik'); rol[o === '.' ? ',' : '.'].add('binlik'); }
    else if (n + v2 > 1) rol[n ? '.' : ','].add('binlik');
    else if (n + v2 === 1) { const c = n ? '.' : ',', [a, b] = t.split(c); if (!(b.length === 3 && a.length >= 1 && a.length <= 3 && a[0] !== '0')) rol[c].add('ondalik'); }
  });
  return sonuclar.map((r, i) => {
    if (r.durum !== 'belirsiz') return r;
    const k = rol[String(degerler[i]).includes(',') ? ',' : '.'];
    if (k.size !== 1) return r;
    const { adaylar, durum, ...ek } = r;
    return { ...ek, deger: adaylar[k.has('ondalik') ? 0 : 1], durum: 'sayi', sutundan: true };
  });
}

/* ------------------------------------------------------------------ (e) Örnek satır */

/** Şablonun örnek satırı mı: bir hücre tam "ÖRNEK", "ÖRNEK-1", "sample_2" ya da ilk dolu hücre "Örnek …" ile başlıyor. */
export function ornekSatirMi(hucreler) {
  const anahtar = hucreler.map(h => baslikAnahtari(h));
  if (anahtar.some(k => /^(ornek|sample)(_?\d+)?$/.test(k))) return true;
  const ilk = anahtar.find(k => k !== '');
  return ilk !== undefined && /^(ornek|sample)(_?\d+)?_/.test(ilk);
}

/* ------------------------------------------------------------------ (i) Dışa aktarma */

const TEHLIKELI = /^[=+\-@\t\r]/;
const SAYI_METNI = /^[-+]?\d[\d.,]*$/;
const korunurMu = s => TEHLIKELI.test(s) && !SAYI_METNI.test(s);

/**
 * Tek CSV hücresi. Formül sayılacak metin (= + - @ sekme, CR ile başlayan; "-5" gibi sayı metni hariç) önüne ' alır
 * (OWASP CSV injection). Sayı dilin ondalık ayracıyla yazılır (tr: 1,5). Ayraç, tırnak ya da satır sonu varsa tırnaklanır.
 */
export function csvHucre(v, { ayrac = ';', dil = 'tr' } = {}) {
  let s;
  if (v == null) s = '';
  else if (typeof v === 'boolean') s = dil === 'tr' ? (v ? 'evet' : 'hayır') : (v ? 'yes' : 'no');
  else if (typeof v === 'number') s = !Number.isFinite(v) ? '' : dil === 'tr' ? String(v).replace('.', ',') : String(v);
  else { s = String(v); if (korunurMu(s)) s = "'" + s; }
  return s.includes(ayrac) || /["\r\n]/.test(s) ? '"' + s.replace(/"/g, '""') + '"' : s;
}

/** Satırlar (ilk satır başlık) → BOM'lu, CRLF'li CSV metni (Excel Türkçe harfleri doğru açar). */
export function csvYaz(satirlar, { ayrac = ';', dil = 'tr', bom = true } = {}) {
  return (bom ? '\uFEFF' : '') + satirlar.map(r => r.map(h => csvHucre(h, { ayrac, dil })).join(ayrac)).join('\r\n') + '\r\n';
}

/** Okurken csvHucre'nin koyduğu korumayı geri alır: "'=A1" → "=A1"; "'abc" ve "'-5" olduğu gibi kalır. */
const korumaAl = s => (s[0] === "'" && korunurMu(s.slice(1)) ? s.slice(1) : null);

/* ------------------------------------------------------------------ Bütün tablo */

const sutunHarfi = i => (i >= 26 ? sutunHarfi(Math.floor(i / 26) - 1) : '') + String.fromCharCode(65 + (i % 26));
const kodNoktasi = s => [...s].length;

/** Uyarının cümlesi: dil 'tr' (varsayılan) ya da 'en'. Arayüz bunu gösterir; kod ve sayılar uyarının içindedir. */
export function uyariMetni(u, dil = 'tr') {
  const y = u.yutulan || 0, en = dil === 'en', ad = a => (a === '\t' ? (en ? 'tab' : 'sekme') : `"${a}"`);
  switch (u.kod) {
    case 'ayrac-belirsiz': return en ? `The delimiter ${ad(u.ayrac)} was chosen, but ${ad(u.diger)} also splits the file consistently; if the columns look wrong, the delimiter must be chosen by hand.`
      : `Ayraç ${ad(u.ayrac)} seçildi, ama dosya ${ad(u.diger)} ile de tutarlı bölünüyor; sütunlar yanlışsa ayraç elle seçilmeli.`;
    case 'alan-sayisi': return en ? `${u.sayi} row(s) were not imported because their number of fields does not match the header (header: ${u.beklenen} fields; too many in ${u.fazla}, missing in ${u.eksik}); first one: row ${u.ilk}. ${y ? `A misplaced quotation mark left ${y} more row(s) inside these cells; ${u.sayi + y} rows are missing in total. ` : ''}Totals may be incomplete.`
      : `${u.sayi} satırın alan sayısı başlıkla tutmuyor (başlıkta ${u.beklenen} alan; ${u.fazla} satırda fazla, ${u.eksik} satırda eksik); ilk örnek: satır ${u.ilk}. ${y ? `Yanlış yerdeki tırnak yüzünden ${y} satır daha bu hücrelerin içinde kaldı; alınmayan toplam ${u.sayi + y} satır. ` : ''}Bu satırlar alınmadı: toplamlar eksik olabilir.`;
    case 'alan-dolduruldu': return en ? `Fields were missing at the end of ${u.sayi} row(s); they were read as empty cells (header: ${u.beklenen} fields; first one: row ${u.ilk}). These rows must be checked in the preview.`
      : `${u.sayi} satırın sonunda alan eksikti, boş hücre sayıldı (başlıkta ${u.beklenen} alan; ilk örnek: satır ${u.ilk}). Bu satırlar önizlemede kontrol edilmeli.`;
    case 'onay-gerekir': return en ? `Most rows (${u.sayi} of ${u.veri}) have fewer fields than the header. Either the empty last columns were not written, or a column is missing from the middle; the file alone cannot tell. Nothing should be saved until the columns are checked in the preview and confirmed.`
      : `Satırların çoğunda (${u.veri} satırın ${u.sayi} tanesi) başlıktakinden az alan var. Boş son sütunlar yazılmamış ya da ortadan bir sütun düşmüş olabilir; dosyadan anlaşılmıyor. Sütunlar önizlemede kontrol edilip onaylanmadan kaydedilmemeli.`;
    case 'baslik-yok-gibi': return en ? `There seems to be no header: every cell in row ${u.satir} is a number or a date. The columns were numbered and this row was read as data.`
      : `Başlık yok gibi görünüyor: ${u.satir}. satırın bütün hücreleri sayı ya da tarih. Sütunlar numaralandı, bu satır veri olarak alındı.`;
    case 'baslik-iki-katli': if (u.alt) return en ? `The column names were taken from row ${u.satir}, but row ${u.alt} below it also looks like a header. If row ${u.alt} is the header, it must be chosen by hand.`
      : `Sütun adları ${u.satir}. satırdan alındı, ama altındaki ${u.alt}. satır da başlığa benziyor. Başlık ${u.alt}. satırsa elle seçilmeli.`;
      return en ? `The column names were taken from row ${u.satir}; row ${u.ust} above it was treated as group names. If row ${u.ust} is the header, it must be chosen by hand.`
      : `Sütun adları ${u.satir}. satırdan alındı; üstündeki ${u.ust}. satır grup adı sayıldı. Başlık ${u.ust}. satırsa elle seçilmeli.`;
    case 'kodlama-supheli': return en ? 'The character encoding of the file was not recognised (it does not look like UTF-8, UTF-16 or Windows-1254); letters may be garbled. If so, the file must be saved as UTF-8 and uploaded again.'
      : 'Dosyanın karakter kodlaması tanınmadı (UTF-8, UTF-16 ya da Windows-1254 gibi durmuyor); harfler bozuk görünebilir. Bozuksa dosya UTF-8 olarak kaydedilip yeniden yüklenmeli.';
    case 'ters-bolu-kacis': return en ? `A delimiter written with a backslash was read as part of the cell in ${u.sayi} place(s).`
      : `${u.sayi} yerde ters bölüyle yazılmış ayraç hücrenin içinde sayıldı.`;
    case 'cok-satirli-hucre': return en ? `In ${u.sayi} row(s) a cell spans several lines that look like table rows (first one: row ${u.ilk}); a misplaced quotation mark may have swallowed ${y} row(s). The number of rows must be compared with the source.`
      : `${u.sayi} satırda bir hücre birden çok satıra yayılıyor ve içindekiler tablo satırına benziyor (ilk örnek: satır ${u.ilk}); yanlış yerdeki bir tırnak ${y} satırı yutmuş olabilir, satır sayısı kaynakla karşılaştırılmalı.`;
    case 'kayma-supheli': return en ? `${u.sayi} row(s) may contain an extra field, so their columns may have shifted (header: ${u.beklenen} fields; first one: row ${u.ilk}). These rows must be checked in the preview.`
      : `${u.sayi} satırda fazladan bir alan olabilir, sütunları kaymış olabilir (başlıkta ${u.beklenen} alan; ilk örnek: satır ${u.ilk}). Bu satırlar önizlemede kontrol edilmeli.`;
    default: return u.kod;
  }
}

/**
 * Tam liste yazan akış (listede olmayanı pasife alan, hurdaya ayıran, silen ya da listeyi tümüyle değiştiren) yazmadan ÖNCE çağırır.
 * null: yazılabilir. Değilse yazma durur ve kullanıcıya gösterilir: {onayGerekir, satirlar: [{satir, neden}]}, satır sırasıyla.
 * neden: atlanan satırın nedeni (boş satır hariç), 'dolduruldu', 'satir-yutmus' ya da 'kayma-supheli'; cümlesi kodMetni(neden, dil).
 * null dönmesi dosyanın TAM olduğunu göstermez: listede olmayanı kapatmadan önce ayrıca kapanacaklar() ve kullanıcı onayı gerekir.
 * t: tabloOku sonucu ya da {atlananlar, doldurulanlar, onayGerekir, uyarilar} (alanSayisiDenetle ile okuyan proje).
 */
export function yazmaEngeli(t) {
  const satirlar = [
    ...(t.atlananlar || []).filter(a => a.neden !== 'bos-satir').map(a => ({ satir: a.satir, neden: a.neden })),
    ...(t.doldurulanlar || []).map(satir => ({ satir, neden: 'dolduruldu' })),
    ...(t.uyarilar || []).filter(u => u.kod === 'cok-satirli-hucre').flatMap(u => u.satirlar.map(satir => ({ satir, neden: 'satir-yutmus' }))),
    ...(t.uyarilar || []).filter(u => u.kod === 'kayma-supheli').flatMap(u => u.satirlar.map(satir => ({ satir, neden: 'kayma-supheli' })))
  ].sort((a, b) => a.satir - b.satir);
  return satirlar.length || t.onayGerekir ? { onayGerekir: !!t.onayGerekir, satirlar } : null;
}

/**
 * Listede olmadığı için kapanacak (silinecek, pasife alınacak, hurdaya ayrılacak) kayıtlar: yazmadan ÖNCE hesaplanır ve gösterilir.
 * Okuyucudan bağımsızdır: dosya sağlam olsa da liste eksik gelmiş olabilir. Yalnız dönüşteki `kapat` kapatılır; eklenen ve değişen
 * kayıtların yazılması bunu beklemez.
 * mevcutAnahtarlar: şu an açık (aktif) kayıtların anahtarları. gelenAnahtarlar: dosyadaki HER veri satırının anahtarı, uygulamanın
 * reddettikleri (geçersiz miktar, çelişki) dahil: reddedilen satırın kaydı "listede yok" sayılmaz. İkisi de uygulamanın biçimine
 * getirilmiş olmalı (yz 7 → YZ-07); burada yalnız kenar boşluğu kırpılır.
 * secenekler: satirlar (gelenAnahtarlar'la aynı sırada Excel satır numaraları; verilmezse 1'den sayılır), onaylanan (kullanıcının
 *   gördüğü ve onayladığı anahtarlar; onay gösterilen listeye verilir, "hepsi" diye verilmez: arada değişen kayıt onaysız kapanmaz).
 * → {kapanacak: [anahtar], sayi, mevcut, oran (sayi / mevcut), bosAnahtarlar: [satir], onayGerekir, kapat: [anahtar]}.
 *   Kapanacak yoksa onayGerekir false: soru sorulmaz. Anahtarı boş satır varsa hangi kayda ait olduğu bilinmez: kapat hep boştur,
 *   onay da yetmez, satır gösterilir ve dosya düzeltilir.
 */
export function kapanacaklar(mevcutAnahtarlar, gelenAnahtarlar, secenekler = {}) {
  const { satirlar = null, onaylanan = null } = secenekler, yaz = a => kirp(String(a ?? ''));
  const gelen = new Set(), bosAnahtarlar = [];
  [...gelenAnahtarlar].forEach((a, i) => { const k = yaz(a); if (k === '') bosAnahtarlar.push(satirlar ? satirlar[i] : i + 1); else gelen.add(k); });
  const mevcut = [...new Set([...mevcutAnahtarlar].map(yaz).filter(a => a !== ''))], kapanacak = mevcut.filter(a => !gelen.has(a));
  const onay = new Set([...(onaylanan || [])].map(yaz)), kapat = bosAnahtarlar.length ? [] : kapanacak.filter(a => onay.has(a));
  return { kapanacak, sayi: kapanacak.length, mevcut: mevcut.length, oran: mevcut.length ? kapanacak.length / mevcut.length : 0,
    bosAnahtarlar, onayGerekir: kapat.length < kapanacak.length, kapat };
}

/** kapanacaklar sonucunun cümlesi ('' : söylenecek bir şey yok). Anahtar listesini çağıran, sayının yanında tam gösterir. */
export function kapanacakMetni(k, dil = 'tr') {
  if (!k.sayi) return '';
  const en = dil === 'en', y = k.oran * 100 < 1 ? '<1' : String(Math.floor(k.oran * 100)), b = k.bosAnahtarlar;
  if (b.length) return en ? `${k.sayi} current record(s) are not in the list, but ${b.length} row(s) in the file have no key (first one: row ${b[0]}), so it is not known which record they belong to. Nothing was closed; the file must be corrected.`
    : `Mevcut ${k.sayi} kayıt listede yok, ama dosyada ${b.length} satırın anahtarı boş (ilk örnek: satır ${b[0]}); hangi kayda ait oldukları bilinmiyor. Hiçbir kayıt kapatılmadı; dosya düzeltilmeli.`;
  if (!k.onayGerekir) return '';
  return en ? `${k.sayi} of ${k.mevcut} current record(s) (${y}%) are not in the list and will be closed. None of them is closed until the list is checked and confirmed.`
    : `Mevcut ${k.mevcut} kaydın ${k.sayi} tanesi (%${y}) listede yok ve kapanacak. Liste kontrol edilip onaylanmadan hiçbiri kapatılmaz.`;
}

/**
 * Dosya baytlarını (Uint8Array/ArrayBuffer) ya da yapıştırılan metni tabloya çevirir. Hücreler metin kalır.
 * secenekler: ayrac, alanlar ({alan: [eş ad]}), baslikSatiri (Excel satır no), enCokSatir, enCokBayt, enUzunHucre,
 *   ornekDenetimi (true), bosBaslik ('Sütun {harf}'), baslikVar (false: ilk dolu satırdan başlayarak her satır veridir, sütunlar
 *   numaralanır ve baslikSatiri'na bakılmaz; true: sayı satırı da başlık olur; verilmezse kendisi karar verir).
 * → {basliklar, anahtarlar, satirlar: [{satir, hucreler, kayit?}], atlananlar: [{satir, neden, sutun?, alan?, beklenen?, hucreler?}],
 *    doldurulanlar: [satir], onayGerekir, uyarilar: [{kod, …}], ozet: {veri, okunan, atlanan, doldurulan}, kodlama, ayrac,
 *    baslikSatiri, baslikHucreleri, eslesme?, eksik?, eslenmeyenler?}.
 *    satir: Excel'deki satır numarası (1 tabanlı). okunan + atlanan = veri (her zaman); doldurulan, okunanın içindedir.
 *    baslikSatiri 0: başlık yok. baslikHucreleri: başlık yapılan satırın içeriği (başlık yoksa []); metinli başlıksız dosya
 *    tanınamaz, bu yüzden arayüz bu satırı gösterir ve "ilk satır başlık" kutusunu sunar (kapatılınca baslikVar: false).
 * Fazla alanlı ve ortadan alanı düşmüş satır kaydırılmaz: atlananlar'a hücreleriyle girer ('alan-fazla', 'alan-eksik'). Sonda
 * eksik alan boş hücredir (doldurulanlar). onayGerekir: kullanıcı önizlemeyi onaylamadan kaydetme. Hatalar: kapanmayan-tirnak {satir, dosyaSatiri}, baslik-uyusmuyor {beklenen, bulunan, sayi, veri, yon}.
 */
export function tabloOku(girdi, secenekler = {}) {
  const { alanlar = null, enCokSatir = SINIRLAR.satir, enCokBayt = SINIRLAR.bayt, enUzunHucre = SINIRLAR.hucre,
    ornekDenetimi = true, bosBaslik = 'Sütun {harf}' } = secenekler;
  let metin, kodlama; const uyarilar = [];
  if (typeof girdi === 'string') {
    if (girdi.length > enCokBayt) throw new IceAktarmaHatasi('bayt-siniri', { sinir: enCokBayt, bulunan: girdi.length });
    if (girdi.includes('\0')) throw new IceAktarmaHatasi('metin-degil');
    metin = girdi.replace(/^\uFEFF/, ''); kodlama = 'metin';
  } else {
    const uzunluk = girdi.byteLength ?? girdi.length;
    if (uzunluk > enCokBayt) throw new IceAktarmaHatasi('bayt-siniri', { sinir: enCokBayt, bulunan: uzunluk });
    ({ metin, kodlama } = metinCoz(girdi));
    const suphe = kodlama === 'windows-1254' ? kodlamaSuphesi(girdi) : null;
    if (suphe) uyarilar.push({ kod: 'kodlama-supheli', neden: suphe });
  }
  if (bosMu(metin)) throw new IceAktarmaHatasi('bos');
  const oku = satirlariOku(metin, { ayrac: secenekler.ayrac }), ham = oku.satirlar, ayrac = oku.ayrac;
  uyarilar.push(...oku.uyarilar);
  let bi, basliksiz = false;
  if (secenekler.baslikVar === false) { bi = ham.findIndex(r => r.some(h => !bosMu(h))); basliksiz = true; if (bi < 0) throw new IceAktarmaHatasi('bos'); }
  else if (secenekler.baslikSatiri) { bi = secenekler.baslikSatiri - 1; if (bi >= ham.length) throw new IceAktarmaHatasi('baslik-yok'); }
  else {
    const yer = baslikBul(ham, alanlar); bi = yer.indeks; uyarilar.push(...yer.uyarilar);
    if (bi < 0) throw new IceAktarmaHatasi('bos');
    // Bütün hücreleri sayı ya da tarih olan satır başlık yapılmaz (alan eşleyen satır başlıktır)
    basliksiz = secenekler.baslikVar !== true && veriSatiriMi(ham[bi]) && !(alanlar && Object.keys(basliklariEsle(ham[bi].map(kirp), alanlar).eslesme).length);
  }
  // Hücre: korumayı al (korumalıysa olduğu gibi), değilse kenar boşluğunu kırp
  const temizle = h => korumaAl(h) ?? kirp(h);
  const temiz = r => (r.some(h => temizle(h) !== h) ? r.map(temizle) : r);   // değişmeyen satır kopyalanmaz (bellek)
  const bas = basliksiz ? [] : temiz(ham[bi]), ilkVeri = basliksiz ? bi : bi + 1;
  const govde = ham.slice(ilkVeri).map(temiz);
  while (govde.length && govde[govde.length - 1].every(h => h === '')) govde.pop();   // dosya sonundaki boş satırlar
  if (govde.length > enCokSatir) throw new IceAktarmaHatasi('satir-siniri', { sinir: enCokSatir, bulunan: govde.length });
  const denetim = alanSayisiDenetle(basliksiz ? govde : [bas, ...govde], basliksiz ? -1 : 0, ayrac, ham.slice(basliksiz ? ilkVeri : bi)), genislik = denetim.genislik;
  const kaydir = ilkVeri + (basliksiz ? 0 : -1);   // denetimin satır numarası + kaydir = Excel satırı
  const tutmayan = new Map(denetim.atlananlar.map(a => [a.satir + kaydir, a])), kisa = new Set(denetim.doldurulanlar.map(n => n + kaydir));
  const goruldu = new Map();
  const basliklar = Array.from({ length: genislik }, (_, i) => {
    const t = bas[i] || bosBaslik.replace('{harf}', sutunHarfi(i)), n = (goruldu.get(t) || 0) + 1;
    goruldu.set(t, n); return n > 1 ? `${t} (${n})` : t;
  });
  const sonuc = { basliklar, anahtarlar: basliklar.map(baslikAnahtari), satirlar: [], atlananlar: [], doldurulanlar: [], onayGerekir: denetim.onayGerekir,
    kodlama, ayrac, baslikSatiri: basliksiz ? 0 : bi + 1, baslikHucreleri: bas };
  let esle = null;
  if (alanlar) { esle = basliklariEsle(basliklar, alanlar); Object.assign(sonuc, esle); }
  if (basliksiz && secenekler.baslikVar !== false) uyarilar.push({ kod: 'baslik-yok-gibi', satir: bi + 1 });
  for (const u of denetim.uyarilar) uyarilar.push('ilk' in u ? { ...u, ilk: u.ilk + kaydir, ...(u.satirlar ? { satirlar: u.satirlar.map(n => n + kaydir) } : {}) } : u);
  govde.forEach((r, j) => {
    const satir = ilkVeri + 1 + j, hucreler = r.length === genislik ? r : Array.from({ length: genislik }, (_, i) => r[i] ?? '');
    if (r.every(h => h === '')) return sonuc.atlananlar.push({ satir, neden: 'bos-satir' });
    const t = tutmayan.get(satir);
    if (t) return sonuc.atlananlar.push({ satir, neden: t.neden, alan: t.alan, beklenen: t.beklenen, hucreler: r, ...(t.yutulan ? { yutulan: t.yutulan } : {}) });
    const uzun = hucreler.findIndex(h => h.length > enUzunHucre && kodNoktasi(h) > enUzunHucre);
    if (uzun >= 0) return sonuc.atlananlar.push({ satir, neden: 'uzun-hucre', sutun: basliklar[uzun] });
    if (ornekDenetimi && ornekSatirMi(hucreler)) return sonuc.atlananlar.push({ satir, neden: 'ornek' });
    if (kisa.has(satir)) sonuc.doldurulanlar.push(satir);
    const kayit = esle ? Object.fromEntries(Object.entries(esle.eslesme).map(([a, i]) => [a, hucreler[i]])) : null;
    sonuc.satirlar.push(kayit ? { satir, hucreler, kayit } : { satir, hucreler });
  });
  // Doldurulan ya da kuşkulu satır başka nedenle atlandıysa (örnek satır, uzun hücre) yalnız o nedenle sayılır
  if (uyarilar.some(u => u.satirlar)) {
    const atlanan = new Set(sonuc.atlananlar.map(a => a.satir));
    for (let i = uyarilar.length - 1; i >= 0; i--) {
      if (!uyarilar[i].satirlar) continue;
      const u = uyarilar[i], kal = n => !atlanan.has(n), k = u.satirlar.filter(kal), y = u.yutulanlar?.filter((_, j) => kal(u.satirlar[j]));
      if (k.length) uyarilar[i] = { ...u, sayi: k.length, ilk: k[0], satirlar: k, ...(y ? { yutulan: topla(y), yutulanlar: y } : {}) }; else uyarilar.splice(i, 1);
    }
  }
  sonuc.uyarilar = uyarilar.filter(u => u.kod !== 'alan-dolduruldu' || sonuc.doldurulanlar.length)
    .map(u => (u.kod === 'alan-dolduruldu' ? { ...u, sayi: sonuc.doldurulanlar.length, ilk: sonuc.doldurulanlar[0] } : u));
  sonuc.ozet = { veri: govde.length, okunan: sonuc.satirlar.length, atlanan: sonuc.atlananlar.length, doldurulan: sonuc.doldurulanlar.length };
  const y = topla(sonuc.uyarilar.map(u => u.yutulan || 0)); if (y) sonuc.ozet.yutulan = y;   // hücrelerin içinde kalan dosya satırı: `veri` bunları içermez
  return sonuc;
}
