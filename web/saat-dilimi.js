// Ortak çatı: kurulumun saat dilimi. Kaynak: ysfdurak.com/sablonlar/ortak-cati/saat-dilimi.klasik.cjs
// ÜRETİLMİŞ DOSYA: klasik-uret.mjs, saat-dilimi.mjs'ten üretir; tek fark "export" yerine sondaki OrtakSaat nesnesi.
(function (kok) {
'use strict';
// Kopya `esitle.sh` ile gelir, elle değişmez (tara.py → kopya-sapma).
//
// Çok kullanıcılı üründe gün, gecikme ve rapor bütün ekiplerde aynı saate göre kesilir. O saat kurulumun ayarıdır
// (ör. IVME_SAAT_DILIMI=Europe/London); verilmezse Türkiye'dir. Kişinin cihaz saati ya da arayüz dili belirlemez.
// Sunucu açılışta saatDilimiKur() çağırır ve sayfaya <html data-saat-dilimi="…"> yazar; tarayıcı kendisi okur.
// Bütün hesaplar buradan geçer: "+3 saat" eklemek yaz saati uygulayan ülkede yılın yarısında yanlıştır.

const SURUM = '1.0.0';
const VARSAYILAN = 'Europe/Istanbul';
const UC_SAAT = 3 * 3_600_000, DILIM_MS = 15 * 60_000;

// Durum globalThis'te: aynı uygulama modülü iki kopya yükleyebiliyor (sayfa ve API ayrı paket); ikisi aynı ayarı görmeli.
const ANAHTAR = Symbol.for('ysf.saatDilimi');
const durum = globalThis[ANAHTAR] ??= { ad: VARSAYILAN, bicim: null, fark: new Map(), gun: new Map() };

/** Dilimi kurar. Boş değer Türkiye'dir. Tanınmayan ad ayarı değiştirmez ve false döner (çağıran açılışta durur ya da uyarır). */
function saatDilimiKur(ad) {
  const s = String(ad ?? '').trim() || VARSAYILAN;
  if (s === durum.ad) return true;
  if (s === durum.red) return false;   // her istekte çağrılır; tanınmayan ad her seferinde yeniden denenmez
  let bicim = null;
  try {
    bicim = new Intl.DateTimeFormat('en-US', { timeZone: s, hourCycle: 'h23', year: 'numeric', month: 'numeric', day: 'numeric', hour: 'numeric', minute: 'numeric', second: 'numeric' });
  } catch { durum.red = s; return false; }
  Object.assign(durum, { ad: s, bicim: s === VARSAYILAN ? null : bicim, fark: new Map(), gun: new Map() });
  return true;
}
const saatDilimi = () => durum.ad;

/** O andaki UTC farkı (ms). Türkiye sabit +3 (Intl çağrılmaz). Ötekilerde tek biçimleyici ve sınırlı önbellek: her çağrıda
 *  biçimleyici açmak yük testinde geri verilmeyen bellek biriktiriyordu. Fark yalnız çeyrek saat başlarında değişir. */
function saatFarki(zaman = Date.now()) {
  if (!durum.bicim) return UC_SAAT;
  const bas = Math.floor(Number(zaman) / DILIM_MS) * DILIM_MS;
  let f = durum.fark.get(bas);
  if (f === undefined) {
    const p = {};
    for (const x of durum.bicim.formatToParts(bas)) p[x.type] = Number(x.value);
    f = Date.UTC(p.year, p.month - 1, p.day, p.hour, p.minute, p.second) - bas;
    if (durum.fark.size >= 20_000) durum.fark.clear();
    durum.fark.set(bas, f);
  }
  return f;
}
const duvar = zaman => new Date(Number(zaman) + saatFarki(zaman)).toISOString();

/** An → kurulumun takvim günü "YYYY-AA-GG". */
const kurulumGunu = (zaman = Date.now()) => duvar(zaman).slice(0, 10);
/** An → kurulumun saati (0-23). */
const kurulumSaati = (zaman = Date.now()) => Number(duvar(zaman).slice(11, 13));
/** An → "2026-11-24T14:05" (datetime-local alanının değeri). */
const kurulumYerel = (zaman = Date.now()) => duvar(zaman).slice(0, 16);
/** "2026-11-24" ya da "2026-11-24T14:05[:59[.999]]" (kurulum saatiyle) → an; okunamazsa NaN. Saat ileri alınırken atlanan
 *  saat bir saat sonrasına, geri alınırken iki kez yaşanan saat ilkine yazılır. */
function kurulumAni(yerel) {
  const s = String(yerel ?? ''), w = Date.parse((s.length === 10 ? `${s}T00:00:00` : s) + 'Z');
  if (Number.isNaN(w)) return NaN;
  const once = saatFarki(w - 86_400_000), sonra = saatFarki(w + 86_400_000);
  if (saatFarki(w - once) === once) return w - once;
  return saatFarki(w - sonra) === sonra ? w - sonra : w - once;
}
/** Günün ilk anı ve ertesi günün ilk anı (bas ≤ t < bit). Saatin değiştiği gün 23 ya da 25 saattir. */
function gunAraligi(gun) {
  let a = durum.gun.get(gun);   // liste sıralarken aynı gün binlerce kez sorulur (Pusula gündemi 1.500 işte 6 kat yavaşlamıştı)
  if (!a) {
    const ogle = Date.parse(`${gun}T12:00:00Z`);
    if (Number.isNaN(ogle)) return [NaN, NaN];
    a = Object.freeze([kurulumAni(gun), kurulumAni(new Date(ogle + 86_400_000).toISOString().slice(0, 10))]);
    if (durum.gun.size >= 5_000) durum.gun.clear();
    durum.gun.set(gun, a);
  }
  return a;
}
/** Günün son anı (ms): "gün sonuna kadar" terminleri. */
const gunSonu = gun => gunAraligi(gun)[1] - 1;

if (typeof document !== 'undefined') saatDilimiKur(document.documentElement?.dataset?.saatDilimi);

const api = { SURUM, VARSAYILAN, saatDilimiKur, saatDilimi, saatFarki, kurulumGunu, kurulumSaati, kurulumYerel, kurulumAni, gunAraligi, gunSonu };
kok.OrtakSaat = api;
if (typeof module === 'object' && module.exports) module.exports = api;
})(globalThis);
