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

export const SURUM = '1.1.0';
export const SINIRLAR = { bayt: 50 * 1024 * 1024, satir: 100000, hucre: 32767 };   // hücre: Excel'in hücre sınırı

export const HATA_METINLERI = {
  'bos': 'Dosya boş: okunacak satır yok.',
  'xlsx': 'Bu bir Excel çalışma kitabı (.xlsx); CSV olarak kaydedip yükleyin.',
  'xls': 'Eski Excel (.xls) ya da parola korumalı dosya; .xlsx ya da CSV olarak kaydedip yükleyin.',
  'metin-degil': 'Dosya metin değil (program, resim ya da bozuk dosya).',
  'kodlama': 'Dosyanın karakter kodlaması bozuk.',
  'bayt-siniri': 'Dosya çok büyük.',
  'satir-siniri': 'Dosyada sınırdan fazla satır var; hiçbiri alınmadı, dosyayı bölün.',
  'baslik-yok': 'Başlık satırı bulunamadı.',
  // atlanan satır nedenleri
  'bos-satir': 'Boş satır.',
  'ornek': 'Şablondaki örnek satır; silin ya da kendi verinizle değiştirin.',
  'uzun-hucre': 'Hücre çok uzun; kısaltılmadan alınmadı.'
};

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
  catch { return { metin: new TextDecoder('windows-1254').decode(b), kodlama: 'windows-1254' }; }
}

/* ------------------------------------------------------------------ CSV ayrıştırma ve ayraç */

/**
 * RFC 4180: tırnak yalnız hücre başında açılır ('12" boru' düz metindir), "" kaçıştır, tırnak içinde satır sonu olur.
 * Satır sonu \r\n, \n ya da \r. Boş satır [''] döner (Excel satır numarası kaymasın). enCok: en çok kayıt (ayraç seçimi).
 */
export function csvAyristir(metin, ayrac, enCok = Infinity) {
  const satirlar = []; let satir = [], hucre = '', tirnak = false, i = 0, basla = 0;
  const n = metin.length;
  while (i < n && satirlar.length < enCok) {
    const c = metin[i];
    if (tirnak) {
      if (c === '"') { if (metin[i + 1] === '"') { hucre += '"'; i += 2; continue; } tirnak = false; i++; continue; }
      hucre += c; i++; continue;
    }
    if (c === '"' && i === basla) { tirnak = true; i++; continue; }
    if (c === ayrac) { satir.push(hucre); hucre = ''; i++; basla = i; continue; }
    if (c === '\r' || c === '\n') {
      satir.push(hucre); satirlar.push(satir); satir = []; hucre = '';
      i += c === '\r' && metin[i + 1] === '\n' ? 2 : 1; basla = i; continue;
    }
    hucre += c; i++;
  }
  if (satirlar.length < enCok && (satir.length || basla < n)) { satir.push(hucre); satirlar.push(satir); }
  return satirlar;
}

const ADAYLAR = [';', '\t', ',', '|'];   // eşitlikte öncelik: Türkçe Excel ';', Excel'den yapıştırma sekme

/**
 * Ayracı bütün tablodan bir kez seçer (satır satır değil): ilk 100 kayıtta sütun sayısı en tutarlı aday; uyan yoksa ';'.
 * - İlk satır "sep=;" ise (Excel'in ayraç bildirimi) o ayraç kullanılır.
 * - Bölünen satırların hepsi bölünmeden tek sayı olarak okunuyorsa aday elenir: tek sütunda "1,5" ondalıktır. "2024,2025"
 *   (iki yıl) ve "1,2,3" sayı değil, sütundur.
 * - ';' ya da sekme bütün satırları aynı sayıda sütuna bölüyorsa virgüle bakılmaz: "1,5<sekme>2,5" iki sütundur.
 */
const SEP = /^\uFEFF?sep=([^\r\n"])(?=\r|\n|$)/i;
const YIL_CIFTI = /^(19|20)\d\d,(19|20)\d\d$/;
export function ayracBul(metin) {
  const bildirim = SEP.exec(metin); if (bildirim) return bildirim[1];
  let enIyi = null, puan = -1, tam = false;
  for (const a of ADAYLAR) {
    if (!metin.includes(a) || (tam && a === ',')) continue;
    const dolu = csvAyristir(metin, a, 100).filter(r => r.some(h => !bosMu(h)));
    if (!dolu.length) continue;
    const gen = dolu.map(r => { let k = r.length; while (k > 0 && bosMu(r[k - 1])) k--; return k; });
    const say = new Map(); gen.forEach(g => say.set(g, (say.get(g) || 0) + 1));
    let mod = 0, modSay = 0;
    for (const [g, s] of say) if (s > modSay || (s === modSay && g > mod)) { mod = g; modSay = s; }
    if (mod < 2) continue;
    const bolunen = dolu.filter(r => r.length > 1).map(r => r.join(a));
    if (!YIL_CIFTI.test(kirp(bolunen[0])) && bolunen.every(s => sayiCoz(s).durum !== 'gecersiz')) continue;
    const p = modSay / dolu.length * 10 + Math.min(mod, 50) / 50;
    if (p > puan) { puan = p; enIyi = a; tam = modSay === dolu.length; }
  }
  return enIyi ?? ';';
}

/**
 * Metin → {satirlar, ayrac}: başlık seçmeden bütün satırlar, hücreler olduğu gibi (kendi başlık kuralı olan projeler için).
 * "sep=;" bildirim satırı boş satır [''] olur; Excel satır numarası kaymaz.
 * Bazı veritabanı dökümleri ayracı ters bölüyle kaçırır ("Tanzania\\, United Republic of"); yalnız satır genişliklerini
 * düzeltiyorsa öyle okunur ("C:\\Rapor\\" ile biten hücre bozulmasın).
 */
const KACIS = '\uE000';   // özel kullanım alanı: metinde geçmez, geçiyorsa kaçış denenmez
export function satirlaraAyir(metin, ayrac = null) {
  metin = metin.replace(/^\uFEFF/, '');
  const a = ayrac || ayracBul(metin);
  let satirlar = csvAyristir(metin, a);
  if (metin.includes('\\' + a) && !metin.includes(KACIS)) {
    const cesit = R => new Set(R.filter(r => r.length > 1).map(r => r.length)).size;
    const diger = csvAyristir(metin.split('\\' + a).join(KACIS), a);
    if (cesit(diger) < cesit(satirlar)) satirlar = diger.map(r => r.map(h => h.split(KACIS).join(a)));
  }
  if (SEP.test(metin)) satirlar[0] = [''];
  return { satirlar, ayrac: a };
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
    if (d.length && d.length * 5 >= enGenis * 3 && d.some(h => sayiCoz(h).durum === 'gecersiz')) return i;
  }
  return bak.findIndex(r => dolu(r).length > 0);
}

/* ------------------------------------------------------------------ (c) Sayılar */

const PARA = /^(₺|TL|TRY|\$|€|USD|EUR)|(₺|TL|TRY|\$|€|USD|EUR)$/gi;
const sayiDegeri = (t, eksi) => { const n = Number(t); if (!Number.isFinite(n)) return null; const d = eksi ? -n : n; return d === 0 ? 0 : d; };

/**
 * Metinden sayı, nasıl okunduğuyla: {deger, durum, adaylar?, yuzde?}. durum: 'sayi' | 'bos' | 'gecersiz' | 'belirsiz'.
 * dil: 'tr' (1.234,5), 'en' (1,234.5) ya da null (bilinmiyor). Kural: yazım tek okumaya izin veriyorsa okunur
 * ("1.234.567", "1.234,5", "1,5", "0,500"); tek ayraç ve ardından tam 3 rakam iki türlü okunabilir ("1.500", "1,500"):
 * ayraç dilin binlik ayracıysa binlik okunur (tr "1.500" = 1500, en "1,500" = 1500), değilse ya da dil bilinmiyorsa
 * 'belirsiz' döner, adaylar: [ondalık okuma, binlik okuma]. Tahmin edilmez; proje kullanıcıya sorar ya da satırı reddeder.
 * ₺/TL/$/€ atılır; "%15" ve "15%" 15 döner, yuzde: true. "(1.234)" eksidir. inf, NaN, 1e400 geçersizdir.
 */
export function sayiCoz(v, dil = null) {
  if (typeof v === 'boolean') return { deger: null, durum: 'gecersiz' };
  if (typeof v === 'number') return Number.isFinite(v) ? { deger: v === 0 ? 0 : v, durum: 'sayi' } : { deger: null, durum: 'gecersiz' };
  if (v == null) return { deger: null, durum: 'bos' };
  let s = kirp(String(v));
  if (!s) return { deger: null, durum: 'bos' };
  const gecersiz = { deger: null, durum: 'gecersiz' };
  let eksi = false, yuzde = false;
  if (s.length > 2 && s[0] === '(' && s[s.length - 1] === ')') { eksi = true; s = s.slice(1, -1); }
  s = s.replace(/[ \u00a0\u2009\u202f]/g, '').replace(PARA, '');
  if (s.startsWith('%')) { yuzde = true; s = s.slice(1); } else if (s.endsWith('%')) { yuzde = true; s = s.slice(0, -1); }
  if (s[0] === '-' || s[0] === '+') { if (s[0] === '-') { if (eksi) return gecersiz; eksi = true; } s = s.slice(1); }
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

/**
 * Dosya baytlarını (Uint8Array/ArrayBuffer) ya da yapıştırılan metni tabloya çevirir. Hücreler metin kalır.
 * secenekler: ayrac, alanlar ({alan: [eş ad]}), baslikSatiri (Excel satır no), enCokSatir, enCokBayt, enUzunHucre,
 *   ornekDenetimi (true), bosBaslik ('Sütun {harf}').
 * → {basliklar, anahtarlar, satirlar: [{satir, hucreler, kayit?}], atlananlar: [{satir, neden, sutun?}], kodlama, ayrac,
 *    baslikSatiri, eslesme?, eksik?, eslenmeyenler?}. satir: Excel'deki satır numarası (1 tabanlı).
 */
export function tabloOku(girdi, secenekler = {}) {
  const { alanlar = null, enCokSatir = SINIRLAR.satir, enCokBayt = SINIRLAR.bayt, enUzunHucre = SINIRLAR.hucre,
    ornekDenetimi = true, bosBaslik = 'Sütun {harf}' } = secenekler;
  let metin, kodlama;
  if (typeof girdi === 'string') {
    if (girdi.length > enCokBayt) throw new IceAktarmaHatasi('bayt-siniri', { sinir: enCokBayt, bulunan: girdi.length });
    if (girdi.includes('\0')) throw new IceAktarmaHatasi('metin-degil');
    metin = girdi.replace(/^\uFEFF/, ''); kodlama = 'metin';
  } else {
    const uzunluk = girdi.byteLength ?? girdi.length;
    if (uzunluk > enCokBayt) throw new IceAktarmaHatasi('bayt-siniri', { sinir: enCokBayt, bulunan: uzunluk });
    ({ metin, kodlama } = metinCoz(girdi));
  }
  if (bosMu(metin)) throw new IceAktarmaHatasi('bos');
  const { satirlar: ham, ayrac } = satirlaraAyir(metin, secenekler.ayrac);
  let bi;
  if (secenekler.baslikSatiri) { bi = secenekler.baslikSatiri - 1; if (bi >= ham.length) throw new IceAktarmaHatasi('baslik-yok'); }
  else bi = baslikSatiriBul(ham, alanlar);
  if (bi < 0) throw new IceAktarmaHatasi('bos');
  // Hücre: korumayı al (korumalıysa olduğu gibi), değilse kenar boşluğunu kırp
  const temiz = r => r.map(h => korumaAl(h) ?? kirp(h));
  const govde = ham.slice(bi + 1).map(temiz);
  while (govde.length && govde[govde.length - 1].every(h => h === '')) govde.pop();   // dosya sonundaki boş satırlar
  if (govde.length > enCokSatir) throw new IceAktarmaHatasi('satir-siniri', { sinir: enCokSatir, bulunan: govde.length });
  const bas = temiz(ham[bi]);
  const sonDolu = r => { let k = r.length; while (k > 0 && r[k - 1] === '') k--; return k; };
  const genislik = Math.max(sonDolu(bas), ...govde.map(sonDolu));
  const goruldu = new Map();
  const basliklar = Array.from({ length: genislik }, (_, i) => {
    const t = bas[i] || bosBaslik.replace('{harf}', sutunHarfi(i)), n = (goruldu.get(t) || 0) + 1;
    goruldu.set(t, n); return n > 1 ? `${t} (${n})` : t;
  });
  const sonuc = { basliklar, anahtarlar: basliklar.map(baslikAnahtari), satirlar: [], atlananlar: [], kodlama, ayrac, baslikSatiri: bi + 1 };
  let esle = null;
  if (alanlar) { esle = basliklariEsle(basliklar, alanlar); Object.assign(sonuc, esle); }
  govde.forEach((r, j) => {
    const satir = bi + 2 + j, hucreler = Array.from({ length: genislik }, (_, i) => r[i] ?? '');
    if (hucreler.every(h => h === '')) return sonuc.atlananlar.push({ satir, neden: 'bos-satir' });
    const uzun = hucreler.findIndex(h => h.length > enUzunHucre && kodNoktasi(h) > enUzunHucre);
    if (uzun >= 0) return sonuc.atlananlar.push({ satir, neden: 'uzun-hucre', sutun: basliklar[uzun] });
    if (ornekDenetimi && ornekSatirMi(hucreler)) return sonuc.atlananlar.push({ satir, neden: 'ornek' });
    const kayit = esle ? Object.fromEntries(Object.entries(esle.eslesme).map(([a, i]) => [a, hucreler[i]])) : null;
    sonuc.satirlar.push(kayit ? { satir, hucreler, kayit } : { satir, hucreler });
  });
  return sonuc;
}
