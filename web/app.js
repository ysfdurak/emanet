// Anonim kullanım ölçümü ve geri bildirim düğmesi (ortak servis: olcum.ysfdurak.com; kaynak: ysfdurak.com → sunucu/olcum).
// Yalnız resmî demo adresinde yüklenir: kendi sunucusuna kurulan kopyalar dışarıya hiç istek atmaz.
// Gönderilenler: ekran adı, aktif süre, cihaz türü, dil. Çağrı metni, kişi adı, IP gönderilmez; çerez yok; DNT/GPC'ye uyar.
// Dil düğmesi (i18n.js + i18n-en.js, anahtar tabanlı): İngilizcedeyken Türkçeye, Türkçedeyken İngilizceye geçer
const dilDugmesi = document.getElementById('dil');
if (dilDugmesi) {
  dilDugmesi.textContent = window.DIL === 'en' ? 'Türkçe' : 'English';
  dilDugmesi.lang = window.DIL === 'en' ? 'tr' : 'en';
  dilDugmesi.addEventListener('click', () => window.dilDegistir(window.DIL === 'en' ? 'tr' : 'en'));
}

const OLCUM_ACIK = location.hostname === "emanet.ysfdurak.com";
if (OLCUM_ACIK) {
  const s = document.createElement("script");
  s.src = "https://olcum.ysfdurak.com/olcum.js";
  s.defer = true;
  s.dataset.proje = "emanet";
  document.head.appendChild(s);
} else {
  // Resmî demo dışında (kurum kurulumu, yerel kopya) ortak ölçüm yüklenmez; yerine ağ isteği göndermeyen
  // "Geri bildirim ver" düğmesi gelir (ysfdurak.com/sablonlar/geri-bildirim). Ayarı index.html'deki
  // <meta name="geri-bildirim">: kurum data-adres ile kendi adresine yönlendirir, data-kapali ile kapatır.
  const g = document.createElement("script");
  g.src = "/geri-bildirim.js";
  g.defer = true;
  document.head.appendChild(g);
}
function olc(tur, ad) {
  if (!OLCUM_ACIK) return;
  if (window.olcum && window.olcum[tur]) window.olcum[tur](ad);
  else (window.olcumKuyruk ||= []).push([tur, ad]);
}
/* Kaydeden her istek oturumda bir kez işlem olarak sayılır (21 Aralık 2026; önceden yalnız ekran gidiyordu).
   Ad, uç adresinden kimlikler atılarak üretilir: "cagri/57/kapat" → "islem:cagri_kapat". Gövde ve metin gitmez. */
const olcGiden = new Set();
function olcIslem(yol) {
  const ad = "islem:" + String(yol).split("?")[0].split("/").filter(p => p && !/^\d+$/.test(p) && !/%|\s/.test(p)).join("_");
  if (olcGiden.has(ad)) return;
  olcGiden.add(ad);
  olc("olay", ad);
}

"use strict";
const $ = (s, k = document) => k.querySelector(s);
/* kac: ekrana basılan her sunucu değeri buradan geçer. İngilizcede sunucunun Türkçe sakladığı metin (otomasyon günlüğü,
   örnek veri adı) __d() ile katalogdan çevrilir; kullanıcının yazdığı metin katalogda olmadığı için olduğu gibi kalır. */
const kacHam = s => String(s ?? "").replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));   // kullanıcının yazdığı metin: çevrilmez
const kac = s => String(window.__d(s ?? "")).replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const sy = x => Number(x).toLocaleString("tr-TR");
// %100 yalnız gerçekten tamsa yazılır: 0,997 olasılık "%100" görünüyordu (emanet/dil.py → tam ile aynı)
const tamYuzde = x => { const n = Math.round(x * 100); return n === 100 && x < 1 - 1e-9 ? 99 : n; };
const yuzde = x => window.DIL === "en" ? tamYuzde(x) + "%" : "%" + tamYuzde(x);
/* Türkçe sayı eki: ek(67, "ini") → "sini" (altmış yedi → yedi). Bkz. emanet/dil.py */
function ek(n, tur) {
  n = Math.abs(Math.round(n));
  const bir = ["", "bir", "iki", "üç", "dört", "beş", "altı", "yedi", "sekiz", "dokuz"];
  const on = ["", "on", "yirmi", "otuz", "kırk", "elli", "altmış", "yetmiş", "seksen", "doksan"];
  const s = n === 0 ? "sıfır" : n % 10 ? bir[n % 10] : n % 100 ? on[(n % 100) / 10] : n % 1000 ? "yüz" : "bin";
  const u = [...s].reverse().find(c => "aeıioöuü".includes(c));
  const d = {a: "ı", ı: "ı", o: "u", u: "u", e: "i", i: "i", ö: "ü", ü: "ü"}[u], i2 = "aıou".includes(u) ? "a" : "e";
  const v = "aeıioöuü".includes(s.at(-1));
  return {i: (v ? "y" : "") + d, si: (v ? "s" : "") + d, in: (v ? "n" : "") + d + "n", ini: (v ? "s" : "") + d + "n" + d, ine: (v ? "s" : "") + d + "n" + i2,
          inde: (v ? "s" : "") + d + "nd" + i2, inden: (v ? "s" : "") + d + "nd" + i2 + "n", de: ("fstkçşhp".includes(s.at(-1)) ? "t" : "d") + i2, den: ("fstkçşhp".includes(s.at(-1)) ? "t" : "d") + i2 + "n", e: (v ? "y" : "") + i2}[tur];
}
// Sayı + ek; ondalıkta ek virgülden sonraki kısma göre seçilir (25,2 → "yirmi beş virgül iki" → 25,2'den)
const sek = (x, tur) => { const m = sy(x); if (window.DIL === "en") return m; return m + "’" + ek(+(m.split(",")[1] ?? m.replace(/\./g, "")), tur); };
const yek = (x, tur) => window.DIL === "en" ? yuzde(x) : yuzde(x) + "’" + ek(tamYuzde(x), tur);
const SEVIYE = {kirmizi: __('Yüksek'), sari: __('Orta'), yesil: __('Düşük'), seyrek: __('Az veri')};
const VARDIYA = {gunduz: __('Gündüz'), aksam: __('Akşam'), gece: __('Gece')};
const yilEki = d => d.getFullYear() === new Date().getFullYear() ? {} : {year: "numeric"};   // başka yılsa yıl da yazılır
const tarih = s => { if (!s) return ""; const d = new Date(s.length > 10 ? s : s + "T12:00"); return d.toLocaleDateString("tr-TR", {day: "numeric", month: "short", ...yilEki(d)}) + (s.length > 10 ? " " + s.slice(11, 16) : ""); };
const sure = dk => dk >= 120 ? __('{0} saat', [sy(Math.round(dk / 6) / 10)]) : __('{0} dk', [dk]);
const sev = p => p >= 60 ? "kirmizi" : p >= 35 ? "sari" : "yesil";
/* Sunucunun alan adları → ekrandaki karşılığı; doğrulama iletisi kod adı değil alanı ve sınırını söyler */
const GIRDI_AD = {sure_dk: __('Süre (dk)'), butce_saat: __('Eğitim bütçesi (saat)'), gun: __('Kaç gün yok?'), ad: __('Ad'), yeni_ad: __('Yeni konunun adı'),
  tepki_dk: __('İlk tepki (dk)'), cozum_dk: __('Çözüm (saat)'), haftalik_sinir: __('Kişi başı haftada en fazla'), kart_saat: __('Kartı yazmak (saat)'),
  ogrenme_saati: __('Öğretmek (saat)'), dakika_maliyeti: __('Bekleme maliyeti (TL/dk)'), baslangic: __('Başlangıç'), bitis: __('Bitiş'), soru: __('Soru'),
  metin: __('Sorun'), cozum_notu: __('Çözüm notu'), cikis_tarihi: __('Son çalışma günü'), tarih: __('Tarih'), ise_giris: __('İşe giriş günü')};
function girdiHatasi(d) {
  const kod = d.loc.at(-1), ad = GIRDI_AD[kod] || kod, c = d.ctx || {}, olcek = kod === "cozum_dk" ? 60 : 1;   // ekranda saat, sunucuda dakika
  if (c.ge != null) return __('{0}: en az {1} olmalı', [ad, sy(c.ge / olcek)]);
  if (c.le != null) return __('{0}: en fazla {1} olmalı', [ad, sy(c.le / olcek)]);
  if (c.min_length != null) return __('{0}: en az {1} karakter yaz', [ad, c.min_length]);
  if (c.max_length != null) return __('{0}: en fazla {1} karakter', [ad, sy(c.max_length)]);
  if (/^int/.test(d.type || "")) return __('{0}: tam sayı yaz', [ad]);
  return __('Girdi geçersiz: {0}', [ad]);
}
/* Sayı kutusunu okur. Geçersiz değer sessizce varsayılana çevrilmez: kutu işaretlenir, neden söylenir, iş durur.
   ("+x || 21" kalıbı 0'ı ve boş kutuyu başka bir sayıya çeviriyordu: ekranda 0 dururken 21 günlük sonuç çıkıyordu.) */
class GirdiHatasi extends Error {}
function sayiOku(secici, enAz, enCok, {tam = false, bos} = {}) {
  const el = $(secici), ham = el.value.trim(), x = Number(ham);
  el.removeAttribute("aria-invalid");
  if (!ham && !(el.validity && el.validity.badInput) && bos !== undefined) return bos;
  if (ham && x >= enAz && x <= enCok && (!tam || Number.isInteger(x))) return x;
  const et = document.querySelector(`label[for="${el.id}"]`), ad = (et ? et.textContent : el.getAttribute("aria-label") || "").trim();
  el.setAttribute("aria-invalid", "true"); el.focus({preventScroll: true});
  const m = tam ? __('{0}: {1} ile {2} arasında bir tam sayı yaz.', [ad, sy(enAz), sy(enCok)]) : __('{0}: {1} ile {2} arasında bir sayı yaz.', [ad, sy(enAz), sy(enCok)]);
  bildir(m); throw new GirdiHatasi(m);
}
/* Ekran yeniden çizilirken kaydedilmemiş yazılar silinmesin: değişmiş kutular toplanır, çizimden sonra yerine konur */
const yarimlar = kok => [...kok.querySelectorAll("input:not([type=checkbox]):not([type=date]), textarea")].filter(e => e.value !== e.defaultValue && (e.id || e.dataset.sk))
  .map(e => [e.id ? "#" + CSS.escape(e.id) : `#${CSS.escape(e.closest("[id]").id)} [data-sk="${e.dataset.sk}"]`, e.value]);
const yarimKoy = L => L.forEach(([s, v]) => { const e = $(s); if (!e || e.value === v) return; e.value = v; const d = e.closest("details"); if (d) d.open = true; });
let T = null;
const durum = {sayfa: "genel"};

/*
 * Ekran geçiş numarası. Her git() çağrısında artar. Sunucu yanıtı geldiğinde numara değişmişse kullanıcı başka ekrana
 * geçmiştir: eski ekranın kodu devam ederse ya yeni ekranı kendi içeriğiyle ezer ya da artık olmayan bir öğeye yazar
 * ("Cannot set properties of null"). api() bu durumda Eskidi fırlatır; git() ve tarayıcı bunu sessizce yutar.
 * (Kullanıcı gibi deneyen ajan, yük altında, Aralık 2026: yonetici/risk ve acan/cagri_ac ekranlarında yakaladı.)
 */
let gezinti = 0;
class Eskidi extends Error {}
/* api() iletiyi zaten ekranda söyledi (bildir): yakalanmadıysa sayfa hatası sayılmaz (ek tur, hoyrat 19 Aralık 2026:
   bağlantı yokken ya da sunucu reddedince iletiler görünüyor, ardından yakalanmamış hata konsola düşüyordu). */
class Bildirildi extends Error {}
// randomUUID yalnız https'te var; yerel ağda http ile açan kurum için getRandomValues
const gonderimKimligi = () => [...crypto.getRandomValues(new Uint8Array(16))].map(b => b.toString(16).padStart(2, "0")).join("");
let gonderim = null;   // son gönderilen çağrının içeriği ve kimliği
window.addEventListener("unhandledrejection", e => { if (e.reason instanceof Eskidi || e.reason instanceof Bildirildi || e.reason instanceof GirdiHatasi) e.preventDefault(); });
/* fetch ağ hatasında tarayıcının ham iletisiyle düşer ("Failed to fetch", "Load failed"): kullanıcıya Türkçesi gösterilir. */
const BAGLANTI_OKU = __('Sunucuya ulaşılamıyor. İnternet bağlantını kontrol edip sayfayı yenile.');
/* 200 durumuyla JSON yerine sayfa döndüyse (ağın giriş sayfası, araya giren vekil) kayıt yapılmış sayılmaz (1 Ocak 2027). */
const YANIT_OKU = __('Sunucudan beklenmeyen bir yanıt geldi. Ağ girişi gerekiyor olabilir; bağlantını kontrol edip sayfayı yenile.');
const YANIT_YAZ = __('Beklenmeyen bir yanıt geldi, kaydedildiği doğrulanamadı. Ağ girişi gerekiyor olabilir; bağlantını kontrol edip tekrar dene. Yazdıkların silinmedi.');
const BAGLANTI_YAZ = __('Bağlantı yok, işlem kaydedilmedi. Bağlantı gelince tekrar dene; yazdıkların silinmedi.');

/* i18n-yukle.js'in kod inerken başlattığı yanıt; her biri bir kez kullanılır. Düştüyse normal istek yapılır (hata iletisi oradan). */
async function erkenAl(yol) {
  const p = window.ERKEN && window.ERKEN[yol];
  if (!p) return fetch("/api/" + yol);
  delete window.ERKEN[yol];
  return p.catch(() => fetch("/api/" + yol));
}
/* Öteki sekmede hesap değiştiyse bu sekme eski kişiyi gösterir. Uyarı #ana dışındadır: yazılanlar silinmez, sayfa
   yenilenene kadar kalkmaz. Yazma isteğini sunucu zaten yapmaz (409 hesap_degisti). */
function hesapUyarisi(goster) {
  const eski = $("#hesap-uyari");
  if (!goster || eski) { if (!goster && eski) eski.remove(); return; }
  const d = document.createElement("div");
  d.id = "hesap-uyari"; d.setAttribute("role", "alert");
  d.innerHTML = "<span>" + __('Bu tarayıcıda başka bir hesaba geçildi. Bu sekme {0} adına açılmıştı; buradan işlem yapılamaz. Yazdığın bir şey varsa kopyala, sonra sayfayı yenile.', ["<b>" + kac(KIM ? KIM.ad : "-") + "</b>"]) + '</span> <button type="button" class="dugme kucuk">' + __('Sayfayı yenile') + "</button>";
  d.querySelector("button").onclick = () => location.reload();
  $("#ana").before(d);
}
/* okuma: POST ile soru sorulan ama bir şey kaydetmeyen uçlar (öneri, öncelik): bağlantı iletisi "kaydedilmedi" demez. */
/* kaydedildi: kayıt başarılıysa ekran değişmiş ya da çıkış yapılmış olsa da çağrılır (taslak silme); ikinci değer ekranın aynı kalıp kalmadığı. */
async function api(yol, govde, {okuma = false, kaydedildi} = {}) {
  const no = gezinti, oturum = oturumNo;
  const kayit = govde && !okuma, gonderen = KIM?.id;
  let y;
  try {
    y = govde ? await fetch("/api/" + yol, {method: "POST", headers: {"content-type": "application/json", ...(KIM ? {"x-hesap": String(KIM.id)} : {})}, body: JSON.stringify(govde)}) : await erkenAl(yol);
  } catch {
    if (no !== gezinti && !kayit) throw new Eskidi();
    const m = kayit ? BAGLANTI_YAZ : BAGLANTI_OKU;
    bildir(m); throw new Bildirildi(m);
  }
  const oturumdaki = y.headers.get("x-hesap");
  // Yanıt yoldayken bu sekmede hesap değiştiyse yanıt öncekinindir: karşılaştırılmaz
  if (KIM && KIM.id === gonderen && oturumdaki) hesapUyarisi(oturumdaki !== String(KIM.id));
  let bozuk = false;
  const v = await y.json().catch(() => { bozuk = true; return {}; });
  if (y.ok && bozuk) {
    if (no !== gezinti && !kayit) throw new Eskidi();
    const m = kayit ? YANIT_YAZ : YANIT_OKU;
    bildir(m); throw new Bildirildi(m);
  }
  // Yeniden girildiyse eski oturumun 401'i yenisini düşürmez
  if (y.status === 401 && yol !== "oturum") { if (oturum !== oturumNo) throw new Eskidi(); KIM = null; girisEkrani(__('Oturumun kapandı. Yeniden giriş yap.')); throw new Eskidi(); }
  if (!y.ok) {
    const m = typeof v.detail === "string" ? v.detail : Array.isArray(v.detail) ? v.detail.map(girdiHatasi).join(" · ") : __('İstek tamamlanamadı.');
    // Kayıt hatası ekran değişse de söylenir (kullanıcı kaydettiğini sanmasın); okuma hatası eski ekranınsa söylenmez.
    if (kayit || no === gezinti) bildir(m);
    if (no !== gezinti) throw new Eskidi(m);
    throw Object.assign(new Bildirildi(m), {durum: y.status, kod: v.kod});
  }
  if (kayit) olcIslem(yol);
  if (kaydedildi) kaydedildi(v, no === gezinti);
  if (no !== gezinti) throw new Eskidi();
  return v;
}
let _zaman;
function bildir(m) { const d = $("#durum"); d.textContent = window.__d(m); d.classList.remove("gizli"); clearTimeout(_zaman); _zaman = setTimeout(() => d.classList.add("gizli"), 4000); }
const puanKutu = r => ('<span class="puan ' + r.seviye + '" title="' + __a('Risk puanı') + '">' + r.puan + '</span>');
const rozet = (s, m) => `<span class="rozet ${s}">${kac(m)}</span>`;
/* Çağrı durumları: soru, cevap ve onayla kendiliğinden değişir (sunucu: usta.ASAMA_AD) */
const CAGRI_ASAMA = {acik: ["gri", __('Açık')], atandi: ["mavi", __('Atandı')], islemde: ["mor", __('İşlemde')], bilgi_bekleniyor: ["sari", __('Bilgi bekleniyor')],
  cozuldu: ["yesil", __('Çözüldü, onay bekleniyor')], kapali: ["gri", __('Kapalı')]};
// Kurumda özet ve risk ekranları en çok dakikada bir yeniden hesaplanır (api.py ESKIME_SN); yanıt veri_yasi_sn taşır.
const veriYasi = d => d && d.veri_yasi_sn !== undefined ? ('<p class="kucuk veri-yasi">' + (d.veri_yasi_sn < 5 ? __('Sayılar az önce hesaplandı; en çok dakikada bir yenilenir.') : __('Sayılar {0} sn önce hesaplandı; en çok dakikada bir yenilenir.', [d.veri_yasi_sn])) + '</p>') : "";
const asamaRozet = a => rozet(...(CAGRI_ASAMA[a] || ["gri", a || "-"]));
const adimlar = a => `<ol class="adim">${(Array.isArray(a) ? a : a.split("\n")).map(x => `<li>${kac(x)}</li>`).join("")}</ol>`;

// Menü kullanıcının sorusuna göre dört alan + "Daha fazla". Sayfa kimlikleri (#risk, #plan…) değişmedi:
// eski bağlantılar ve MCP/doküman adresleri çalışmaya devam eder.
const TUM_ALANLAR = [
  ["bugun", __('Bugün'), ["genel"]],
  ["cagrilar", __('Çağrılar'), ["cagri", "kuyruk", "olcum", "kartlar", "otomasyon"]],
  ["riskler", __('Riskler'), ["risk", "giderse"]],
  ["egitim", __('Eğitim'), ["plan"]],
  ["fazla", __('Daha fazla'), ["degisim", "ekibim", "nasil", "ogrenme", "kullanicilar"]]];
/* Kim neyi görür (18 Aralık 2026; kural sunucuda: emanet/yetki.py). Menü yalnız kolaylıktır; ekrana adresle gelinse de
   sunucu yetkisiz veriyi vermez. Çağrı açan (BT dışındaki herkes, bölüm şefi dahil) yalnız kendi çağrılarını görür;
   destek uzmanı ekibinin kuyruğunu, ekip lideri kendi ekibini, yönetici her şeyi. */
let KIM = null, ALANLAR = TUM_ALANLAR;
/* Bu sekmede en son girmiş hesap. Başkası girince sayfa yeniden yüklenir: yarım çözüm notu, kuyruk süzgeci, plan ayarı ve
   otomasyon sonucu bellekte durur, sonraki kişiye kalmasın. Aynı kişi yeniden girerse yazdıkları yerindedir. */
let sekmeKimi = null, oturumNo = 0;
function oturumuAc(kim) {
  if (sekmeKimi !== null && sekmeKimi !== kim.id) { location.reload(); return; }
  sekmeKimi = kim.id; KIM = kim; oturumNo++;
  return KIM.sifre_degistir ? sifreEkrani() : basla();
}
const ROL_ALANLARI = {
  talep: [["cagrilar", __('Çağrılarım'), ["kuyruk", "cagri"]]],
  uzman: [["cagrilar", __('Çağrılar'), ["kuyruk", "cagri", "kartlar"]], ["egitim", __('Eğitim'), ["ilerleme"]], ["fazla", __('Daha fazla'), ["nasil"]]],
  lider: TUM_ALANLAR.map(([k, a, ss]) => [k, a, ss.filter(s => !["ekibim", "kullanicilar"].includes(s))]),
  yonetici: TUM_ALANLAR,
};
const ROL_EVI = {talep: "kuyruk", uzman: "kuyruk", lider: "genel", yonetici: "genel"};
/* Kişi seçicilerde görünenler: lider yalnız kendi ekibini seçebilir (sunucu başkasını zaten reddeder) */
const gorunenKisiler = () => KIM && KIM.rol === "lider" ? T.kisiler.filter(p => p.birim_id === KIM.ekip) : T.kisiler;
const kisiGruplari = sec => T.birimler.filter(b => gorunenKisiler().some(p => p.birim_id === b.id)).map(b => `<optgroup label="${kac(b.ad)}">${gorunenKisiler().filter(p => p.birim_id === b.id).map(sec).join("")}</optgroup>`).join("");
const evSayfasi = () => ROL_EVI[KIM && KIM.rol] || "genel";
/* Rolün açabileceği sayfalar: menüdekiler ve onlara bağlı kayıt ekranları */
function sayfaAcik(s) {
  const ss = ALANLAR.flatMap(a => a[2]);
  return ss.includes(s) || ss.includes(ESDEGER[s]) || (s === "cihaz" && KIM && KIM.rol !== "talep");
}
const ALT_AD = {cagri: __('Çağrı aç'), kuyruk: __('Kuyruk'), olcum: __('Ölçüler'), kartlar: __('Çözüm notları'), otomasyon: __('Otomatik çözümler'),
  risk: __('Risk haritası'), giderse: __('Biri yoksa'), degisim: __('Değişimler'), ekibim: __('Kendi verinle dene'),
  kullanicilar: __('Kullanıcılar'), ilerleme: __('Eğitimim'),
  nasil: __('Nasıl çalışır'), ogrenme: __('Model nasıl öğreniyor')};
// Alt sekmesi olmayan sayfalar hangi alt sekmeye sayılır
const ESDEGER = {izin: "giderse", devir: "giderse", detay: "kuyruk", cihaz: "kuyruk"};
const sonSayfa = {};
const alanBul = sayfa => (ALANLAR.find(([, , ss]) => ss.includes(ESDEGER[sayfa] || sayfa)) || ALANLAR[0]);
function navCiz() {
  const [etkinAlan, , sayfalar] = alanBul(durum.sayfa);
  // Tek çağrı ekranı numarasız açılamaz: menüden dönünce listesi (Kuyruk) açılır
  sonSayfa[etkinAlan] = durum.sayfa === "detay" ? "kuyruk" : durum.sayfa;
  const od = document.activeElement, kap = od && od.closest && od.closest("#nav, #altnav"), odak = kap && ["#" + kap.id, od.dataset.alan || od.dataset.sayfa];
  $("#nav").innerHTML = ALANLAR.map(([k, a, ss]) => `<button data-alan="${k}" ${k === etkinAlan ? 'aria-current="page"' : ""}>${a}</button>`).join("");
  const alt = sayfalar.length > 1 ? sayfalar : [];
  const secili = ESDEGER[durum.sayfa] || durum.sayfa;
  $("#altnav").innerHTML = alt.map(sf => `<button data-sayfa="${sf}" ${sf === secili ? 'aria-current="page"' : ""}>${sf === "kuyruk" && KIM && KIM.rol === "talep" ? __('Çağrılarım') : sf === "kuyruk" && KIM && KIM.rol === "uzman" ? __('Ekibimin kuyruğu') : ALT_AD[sf]}</button>`).join("");
  $("#altnav").hidden = !alt.length;
  // Düğmeler yeniden çizilince klavye odağı sayfanın başına düşmesin: aynı düğmeye geri verilir
  if (odak) { const b = [...document.querySelectorAll(odak[0] + " button")].find(x => (x.dataset.alan || x.dataset.sayfa) === odak[1]); if (b) b.focus({preventScroll: true}); }
}
/* Adres: "#sayfa"; tek bir kaydı gösteren ekranlarda "#detay/908". Yenileme, yeni sekme ve paylaşılan bağlantı aynı kaydı açar. */
const KAYIT_SAYFASI = ["detay", "devir"];
const adres = (sayfa, veri) => "#" + sayfa + (KAYIT_SAYFASI.includes(sayfa) && /^\d+$/.test(veri ?? "") ? "/" + veri : "");
function adresOku() {
  const [sayfa, no] = location.hash.slice(1).split("/");
  return CIZ[sayfa] ? {sayfa, veri: KAYIT_SAYFASI.includes(sayfa) && /^\d+$/.test(no || "") ? no : undefined} : null;
}
let _geri = false;
window.addEventListener("popstate", e => { const a = adresOku(), s = (e.state && e.state.sayfa) || (a ? a.sayfa : location.hash.length > 1 ? "" : "genel"); if (!CIZ[s]) return; _geri = true; git(s, e.state && e.state.veri && !SENARYO[e.state.veri] ? e.state.veri : a && a.sayfa === s ? a.veri : undefined).finally(() => { _geri = false; }); });
async function git(sayfa, veri) {
  if (!KIM) { girisEkrani(); return; }
  if (sayfa === "detay" && !/^\d+$/.test(veri ?? "")) { sayfa = "kuyruk"; veri = undefined; }
  // Rolün göremediği sayfa ana sayfaya döner; adres de ona döner (geri/ileri ve adresle gelişte de: 25 Aralık 2026'ya kadar
  // adres çubuğu "#risk" kalıyor, içerik Kuyruk oluyordu; yenileyen ya da bağlantıyı paylaşan başka sayfa sanıyordu).
  let dondu = false;
  if (!sayfaAcik(sayfa)) { sayfa = evSayfasi(); veri = undefined; dondu = true; }
  gezinti++;
  const ayni = durum.sayfa === sayfa && adres(sayfa, veri) === adres(sayfa, durum.veri);
  const ilkAcilis = !history.state;
  durum.sayfa = sayfa; durum.veri = veri; navCiz();
  olc("ekran", sayfa);
  // Telefonda geri tuşu uygulamadan çıkmasın: her sayfa geçmişe eklenir (aynı sayfanın yenilenmesi eklenmez)
  if (!_geri && !ayni) history.pushState({sayfa, veri}, "", adres(sayfa, veri)); else if (!_geri || dondu) history.replaceState({sayfa, veri}, "", adres(sayfa, veri));
  const ana = $("#ana"), icerde = ana.contains(document.activeElement); ana.onclick = ana.onchange = ana.oninput = null;
  // İlk açılışta index.html'deki hazır üst kısım veri gelene kadar kalır (silinip yeniden çizilmesin)
  if (!(sayfa === "genel" && ana.classList.contains("acilis") && ana.firstElementChild)) ana.innerHTML = ('<p class="kucuk">' + __('Yükleniyor…') + '</p>');
  const no = gezinti;
  try { await CIZ[sayfa](veri); if (no === gezinti && (sayfa === "giderse" || sayfa === "izin")) surenDevirler(); } catch (e) {
    if (e instanceof Eskidi || no !== gezinti) return;   // kullanıcı başka ekrana geçti: yeni ekrana dokunma
    ana.innerHTML = ('<div class="kart">' + __('Bu bölüm yüklenemedi: {0}', [kac(e.message)]) + '</div>');
  }
  if (no !== gezinti) return;
  ana.classList.remove("acilis");
  window.scrollTo(0, 0);
  // Ekran okuyucuya bütün sayfa değil yalnız başlık duyurulur; içerikteki bir düğmeyle gelindiyse odak yeni başlığa geçer
  const bas = ana.querySelector("h2"), ad = bas ? bas.textContent.replace(/\s+/g, " ").trim() : "";
  if (ad) document.title = ad + " · Emanet";
  if (!ilkAcilis) $("#duyuru").textContent = ad;
  if (icerde && bas && (document.activeElement === document.body || !document.activeElement)) { bas.tabIndex = -1; bas.focus({preventScroll: true}); }
  const b = $(`#altnav [aria-current=page]`); if (b) b.scrollIntoView({inline: "nearest", block: "nearest"});
}
document.addEventListener("click", e => {
  if ((e.ctrlKey || e.metaKey || e.shiftKey) && e.target.closest("a[href]")) return;   // yeni sekmede aç: tarayıcı halleder
  const al = e.target.closest("[data-alan]");
  if (al) { const [k, , ss] = ALANLAR.find(([x]) => x === al.dataset.alan); git(sonSayfa[k] || ss[0]); return; }
  const s = e.target.closest("[data-sayfa]"); if (s) { git(s.dataset.sayfa, s.dataset.veri); return; }
  const c = e.target.closest("[data-cagri]"); if (c) { e.preventDefault(); git("detay", c.dataset.cagri); return; }
  const m = e.target.closest("[data-mesaj]");
  if (m) {
    const cevap = m.dataset.cevap ?? ($("#serbest-" + m.dataset.mesaj) || {}).value;
    m.disabled = true;
    api(`mesaj/${m.dataset.mesaj}/cevap`, {cevap}).then(() => { bildir(__('Cevap iletildi.')); git(durum.sayfa, durum.sayfa === "otomasyon" ? "yenile" : durum.veri); }).catch(() => { m.disabled = false; });
  }
});

/* ---- otomasyon parçaları */
const OTO_DURUM = {basladi: ["gri", __('Başladı')], bilgi_bekliyor: ["sari", __('Bilgi bekleniyor')], onay_bekliyor: ["sari", __('Onay bekleniyor')],
  basarili: ["yesil", __('Otomatik çözüldü')], insana_devredildi: ["kirmizi", __('İnsana devredildi')], reddedildi: ["gri", __('Reddedildi')],
  tutmadi: ["kirmizi", __('Kullanıcı çözülmedi dedi')], kismi: ["sari", __('Kısmen tamamlandı')]};
const SEVIYE_R = {otomatik: ["yesil", __('Otomatik')], onayli: ["sari", __('Onaylı otomatik')], insan: ["gri", __('Yalnızca insan')]};
const ROL = {talep_eden: __('talep eden'), yonetici: __('yönetici')};
function mesajKart(m) {
  // Onay kartını yalnız çağrıyı açanın bölüm şefi cevaplar (18 Aralık 2026); başkasına kimin onayı beklendiği yazılır
  const sira = m.cevap == null && m.tur !== "bilgi";
  const bekliyor = sira && m.cevaplayabilir !== false;
  if (m.gecersiz) return '<div class="teams"><div>' + kac(m.metin) + '</div><div class="kucuk" style="margin-top:.35rem">' + __('Çağrı kapandı; bu mesaj artık cevap beklemiyor.') + '</div></div>';
  // Sistem yöneticisi yalnız iki durumda onaylar: şefin kendi talebi (sef_kendi) ve şefi olmayan bölüm (sef_yok)
  const od = m.tur === "onay" && m.onaylayan ? m.onaylayan.durum : null;
  const kimde = sira && !bekliyor ? ('<div class="kucuk" style="margin-top:.35rem">' + (m.tur === "onay" && m.onaylayan
    ? (od === "sef_kendi" ? __('Bu talebi {0} bölüm şefi kendisi açtı: onayı sistem yöneticisi verir.', [kac(m.onaylayan.birim || "-")])
      : od === "sef_yok" ? __('{0} bölümünde şef hesabı yok: onayı sistem yöneticisi verir. Bölüm şefi hesabı açılırsa onay ona düşer.', [kac(m.onaylayan.birim || "-")])
      : __('Onayı {0} bölüm şefi {1} verir; başkası adına onay verilmez.', [kac(m.onaylayan.birim), kac(m.onaylayan.ad || "-")]) + (T.mod !== "yerel" ? " " + __('Demoda “Bölüm şefi” rolüyle girip onaylayabilirsin.') : ""))
    : __('Bu mesaja {0} cevap verir.', [kac(m.kime)])) + '</div>') : "";
  const yonOnay = bekliyor && m.cevap == null && (od === "sef_kendi" || od === "sef_yok")
    ? '<div class="kucuk" style="margin-top:.35rem">' + (od === "sef_kendi" ? __('Onayı sen veriyorsun: bölüm şefinin kendi talebi.') : __('Onayı sen veriyorsun: bölümde şef hesabı yok.')) + '</div>' : "";
  return `<div class="teams"><div class="ust-satir">Teams · ${od === "sef_kendi" || od === "sef_yok" ? __('Sistem yöneticisi') : kac(m.kime) + " (" + (m.tur === "onay" ? __('bölüm şefi') : ROL[m.rol] || m.rol) + ")"}${m.tur === "onay" ? (' ' + __('· onay kartı')) : m.tur === "teyit" ? (' ' + __('· kapanış teyidi')) : ""}</div>
    <div>${kac(m.metin)}</div>
    ${bekliyor ? ('<div style="margin-top:.45rem">' + m.secenekler.map(x => `<button class="dugme kucuk ${x === "Reddet" || x.startsWith("Hayır") ? "ikincil" : ""}" style="margin:.15rem .25rem .15rem 0" data-mesaj="${kacHam(m.id)}" data-cevap="${kacHam(x)}">${kac(x)}</button>`).join("") + '\n      ' + (m.serbest ? ('<div class="sira" style="margin-top:.3rem"><input id="serbest-' + kac(m.id) + '" maxlength="200" placeholder="' + __a('ya da kendin yaz') + '" aria-label="' + __a('Cevabını yaz') + '"><div style="flex:0 0 auto"><button class="dugme kucuk ikincil" data-mesaj="' + kacHam(m.id) + '">' + __('Gönder') + '</button></div></div>') : "") + '\n      ' + (KIM && KIM.ad !== m.kime && od !== "sef_kendi" && od !== "sef_yok" ? '<div class="kucuk" style="margin-top:.25rem">' + __('Demoda {0} yerine sen cevaplıyorsun.', [kac(m.kime)]) + '</div>' : "") + '</div>')
      : m.cevap != null ? ('<div class="cevap">' + __('Cevap:') + ' <b>' + kac(m.cevap) + '</b>' + (m.cevap_notu ? ' <span class="kucuk">· ' + kac(m.cevap_notu) + '</span>' : "") + '</div>') : kimde}${yonOnay}</div>`;
}
function otoKart(o, baslik = true) {
  if (!o) return "";
  const kapandi = o.cagri && o.cagri.durum === "kapali" && ["bilgi_bekliyor", "onay_bekliyor"].includes(o.durum);
  const [r, d] = kapandi ? ["gri", __('Çağrı kapandı')] : OTO_DURUM[o.durum] || ["gri", o.durum];
  const ik = {ok: ["ok", "✓"], hata: ["hata", "✕"], bekliyor: ["bekliyor", "…"]};
  return `<div class="kart">${baslik ? `<h3>Otomasyon: ${kac(o.recete)}</h3>` : ""}
    <p>${rozet(r, d)} ${rozet(SEVIYE_R[o.seviye][0], SEVIYE_R[o.seviye][1])} <span class="kucuk">${o.kisi ? kac(o.kisi) : ""}${o.cagri_id ? (' · <a href="#detay/' + kacHam(o.cagri_id) + '" data-cagri="' + kacHam(o.cagri_id) + '">' + __('çağrı #{0}', [o.cagri_id]) + '</a>') : ""}</span></p>
    <ul class="akis">${o.gunluk.map(g => { const [c, i] = ik[g.sonuc] || ["yok", "•"]; return `<li><span class="ik ${c}">${i}</span><div><span class="kucuk">${kac(g.kim)}</span><br>${kac(g.metin)}</div></li>`; }).join("")}</ul>
    ${o.mesajlar.filter(m => m.cevap == null && m.tur !== "bilgi" && !m.gecersiz).map(mesajKart).join("")}</div>`;
}

/* ---- ortak parçalar: atama ve yol gösterme */
function atamaKart(a, baslik = __('Kime gidecek?')) {
  if (!a) return "";
  return ('<div class="kart"><h3>' + baslik + '</h3>\n    <p style="font-size:1.1rem;margin:.3rem 0"><b>' + kac(a.ad || __('Atanacak kimse yok')) + '</b> <span class="kucuk">' + (a.kisi_vardiya && a.kisi_vardiya !== a.vardiya ? __('· {0} · kendi vardiyası {1}, çağrı vardiyası {2}', [kac(a.birim), VARDIYA[a.kisi_vardiya], VARDIYA[a.vardiya]]) : __('· {0} · {1} vardiyası', [kac(a.birim), VARDIYA[a.vardiya]])) + '</span></p>\n    ' + (a.cirak ? `<p>${rozet("mor", __('Yanında öğrenme'))} ${rozet("gri", "Destek: " + kac(a.cirak.usta))}</p>` : "") + '\n    ' + (a.paylastirma ? `<p>${rozet("mavi", a.paylastirma.tur === "yuk" ? __('İş yükü dengelendi') : __('Paylaştırma'))} ${rozet("gri", "Yedekte: " + kac(a.paylastirma.baskin))}</p>` : "") + '\n    <p class="kucuk">' + kac(a.neden) + '</p>\n    ' + (a.uzman_notu ? ('<div class="not uyari">' + __('{0} Aşağıdaki çözüm yolları büyük ölçüde onun çağrılarından çıkarıldı.', [kac(a.uzman_notu)]) + '</div>') : "") + (a.siralama ? '\n    <details><summary class="kucuk">' + __('Modelin kişi sıralaması') + '</summary>\n    <ul class="liste">' + (a.siralama || []).map(s => `<li><span class="rozet ${s.durum === "vardiyada" ? "yesil" : "gri"}" style="min-width:5.5rem;text-align:center">${kac(s.durum)}</span>
      <div class="govde">${kac(s.ad)}<div class="cubuk" style="margin-top:.25rem"><i style="width:${Math.max(1, s.olasilik * 100)}%"></i></div></div><span class="kucuk">${yuzde(s.olasilik)}</span></li>`).join("") + '</ul>\n    <p class="kucuk">' + __('Olasılık: modelin “bu çağrıyı bu kişi çözer” tahmini. İzindekiler ve vardiyada olmayanlar atanmaz.') + '</p></details>' : '') + '</div>');
}
/* Uzman başka ekibin eski çağrısında metin ve çözen yerine yalnız çözüm adımlarını görür (18 Aralık 2026) */
function baskaEkip(not) {
  return '<span class="kucuk">' + __('Başka ekibin çağrısı: yalnız çözüm adımları') + '</span>' + (not ? adimlar(not) : "");
}
function yolKart(y) {
  if (!y) return "";
  const kart = y.kartlar.map(k => ('<div class="kart"><span class="rozet yesil">' + __('Çözüm kartı') + '</span> <b>' + kac(k.baslik) + '</b>' + adimlar(k.adimlar) + '\n    <div class="kucuk">' + (k.kok_neden ? __('Kök neden: {0} · Yazan: {1}', [kac(k.kok_neden), kac(k.yazan || "-")]) : __('Yazan: {0}', [kac(k.yazan || "-")])) + '</div></div>')).join("");
  const yollar = y.yollar.length ? y.yollar.map((g, i) => ('<div class="' + (i ? "" : "") + '" style="border-top:' + (i ? "1px solid var(--cizgi)" : "0") + ';padding-top:' + (i ? ".6rem" : 0) + ';margin-top:' + (i ? ".6rem" : 0) + '">\n      <div><b>' + __('{0} benzer çağrıda', [g.kac_kez]) + '</b> <span class="kucuk">' + (g.ortanca_sure_dk != null ? (__('· genelde {0} içinde kapandı', [sure(g.ortanca_sure_dk)]) + ' ') : "") + (g.kisiler && g.kisiler.length ? '· ' + g.kisiler.map(kac).join(", ") : "") + '</span></div>' + adimlar(g.adimlar) + '</div>')).join("")
    : ('<p class="kucuk">' + __('Benzer çağrılarda çözüm notu yok.') + '</p>');
  return (kart + '<div class="kart"><h3>' + __('Geçmişte nasıl çözüldü?') + '</h3>\n    <p class="kucuk">' + __('En benzer {0} çağrının çözüm notları gruplandı{1}.', [y.bakilan, y.notsuz ? __('; {0} tanesine not düşülmemiş', [y.notsuz]) : ""]) + '</p>' + yollar + '</div>');
}

const CIZ = {};

/* ---------------------------------------------------------------- Genel */
/* Bugün listesi: acillerin hepsi, toplam 4 satır görünür; gerisi "N madde daha" altında (liste 7+ satıra çıkmıştı) */
function dikkatListe(liste) {
  // Yapısal risk (yedeksiz konu) her gün "Acil" görünürse göz alışır; ona "Yüksek risk" denir, "Acil" bugünün işidir.
  const satir = d => `<li>${rozet(d.seviye, {kirmizi: ["giderse", "risk"].includes(d.sayfa) ? __('Yüksek risk') : __('Acil'), sari: __('Dikkat'), mavi: __('Bilgi')}[d.seviye])}<div class="govde">${kac(d.metin)}</div>
    <button class="dugme kucuk${d.seviye === "kirmizi" ? "" : " ikincil"}" data-sayfa="${d.sayfa}" ${d.veri ? `data-veri="${kacHam(d.veri)}"` : ""}>${d.veri === "sureler" ? __('Süreleri gir') : DIKKAT_EYLEM[d.sayfa] || __('Aç')}</button></li>`;
  const n = Math.max(4, liste.filter(d => d.seviye === "kirmizi").length), ilk = liste.slice(0, n), kalan = liste.slice(n);
  return `<ul class="liste">${ilk.map(satir).join("")}</ul>${kalan.length ? ('<details class="devam"><summary>' + __('{0} madde daha', [kalan.length]) + ' <span class="kucuk">· ' + [...new Set(kalan.map(d => ({kirmizi: __('acil'), sari: __('dikkat'), mavi: __('bilgi')}[d.seviye])))].join(", ") + '</span></summary><ul class="liste">' + kalan.map(satir).join("") + '</ul></details>') : ""}`;
}
// İlk açılışta index.html'deki hazır başlık ve giriş cümlesi (İngilizcede i18n-yukle.js çevirir) yerinde kalır, yalnız
// arkası eklenir: aynı metin yeni öğeyle yeniden çizilince tarayıcı onu yeni "en büyük içerik" sayabiliyordu (İngilizcede
// satır ölçüsü birkaç piksel farklı çıkınca LCP hazır metnin 0,7 sn'si yerine 4,4 sn ölçüldü; 21 Aralık 2026).
function hazirKoru(ana, html) {
  const p = ana.classList.contains("acilis") && ana.querySelector(":scope > h2 + p.alt");
  if (p) {
    const t = document.createElement("template"); t.innerHTML = html;
    const [yh, yp] = t.content.children;
    if (yh && yp && yh.matches("h2") && yp.matches("p.alt") && yh.textContent === p.previousElementSibling.textContent && yp.textContent === p.textContent) {
      while (yh.previousSibling) yh.previousSibling.remove();
      yh.remove(); yp.remove();
      while (p.nextSibling) p.nextSibling.remove();
      ana.append(t.content);
      return;
    }
  }
  ana.innerHTML = html;
}
// Örnek verinin sınanan kişisi: İngilizce demoda adı İngilizce gelir (adlar_en.py), iki dilde de aynı kişi seçili açılır
const ORNEK_KISI = ["Elif Kaya", "Sophie Adams"], ornekKisi = p => ORNEK_KISI.includes(p.ad);
CIZ.genel = async () => {
  const [o, tk] = await Promise.all([api("ozet"), api("tek-kisiye-kalanlar?gun_sayisi=7")]);
  const u = o.usta, m = u.model, e = o.emanet;
  hazirKoru($("#ana"), ('\n  <h2>' + __('Bugün') + '</h2>\n  <p class="alt">' + __('Bilen kişi yokken iş durmasın. Aşağıda bugün dikkat isteyen işler var; her satırdaki düğme doğrudan yapılacak işi açar.') + '</p>' + veriYasi(o) + '\n  <div class="hizli">\n    <button class="dugme" data-sayfa="cagri">' + __('Çağrı aç') + '</button>\n    <button class="dugme ikincil" data-sayfa="risk">' + __('Kim neye bağlı?') + '</button>\n    <button class="dugme ikincil" data-sayfa="plan">' + __('Eğitim planı') + '</button>\n  </div>\n  <div class="kart"><h3>' + __('Bugün neye bakmalı?') + '</h3>\n    ' + (o.dikkat.length ? dikkatListe(o.dikkat) : ('<p class="kucuk">' + __('Bugün acil bir iş yok. Riskleri haftada bir gözden geçirmek yeter.') + '</p>')) + '\n  </div>\n  ' + (T.mod === "yerel" ? ('<div class="not">' + __('Bu uygulama kendi verinle çalışıyor (yerel kurulum). Demo senaryoları ve otomasyon örnekleri kapalı; veri bu makineden çıkmaz.') + '</div>') : ('<details class="kart" ' + (sessionStorageAl("tur") ? "" : "open") + ' id="tur">\n    <summary><b>' + __('İlk kez mi geliyorsun? 30 saniyelik tur') + '</b></summary>\n    <ol class="adim">\n      <li>' + __('Gece vardiyasında sipariş dalgası açılmıyor; bu işi bilen tek kişi gündüz çalışıyor.') + ' <button class="dugme kucuk ikincil" data-sayfa="cagri" data-veri="senaryo">' + __('Çağrıyı aç') + '</button></li>\n      <li>' + __('O kişi üç hafta yoksa ne olur?') + ' <button class="dugme kucuk ikincil" data-sayfa="giderse" data-veri="Elif Kaya">' + __('Simülasyonu gör') + '</button></li>\n      <li>' + __('60 saat eğitimle risk ne kadar düşer?') + ' <button class="dugme kucuk ikincil" data-sayfa="plan" data-veri="60">' + __('Planı çıkar') + '</button></li>\n      <li>' + __('Bir kurulum talebi: eksik bilgi Teams’ten sorulur, yönetici onaylar, kurulum kendiliğinden yapılır.') + ' <button class="dugme kucuk ikincil" data-sayfa="otomasyon" data-veri="kurulum_eksik">' + __('Dene') + '</button></li>\n    </ol>\n    <p class="kucuk">' + __('İki parça birlikte çalışır:') + ' <b>Usta</b> ' + __('sistem çağrılarını geçmişten öğrenerek doğru kişiye yollar ve çözümü gösterir;') + ' <b>Emanet</b> ' + __('aynı çağrılardan “kim giderse ne durur” haritasını çıkarır.') + '</p>\n  </details>')) + '\n  <details class="kart"><summary><b>' + __('Sayılarla durum') + '</b> <span class="kucuk">' + __('· model başarısı, risk dağılımı, bu haftanın izinleri') + '</span></summary>\n  <h3 style="margin:.8rem 0 .5rem">' + __('Usta · öğrenen yönlendirme') + '</h3>\n  <div class="izgara">\n    <div class="olcu"><b>' + yuzde(m.konu.model) + '</b><span>' + __('Konu tahmini (eski kural {0})', [yuzde(m.konu.kural)]) + '</span></div>\n    <div class="olcu"><b>' + yuzde(m.kisi.model) + '</b><span>' + __('Doğru kişi ilk sırada (kural {0})', [yuzde(m.kisi.kural)]) + '</span></div>\n    <div class="olcu"><b>' + yuzde(m.kisi.model_ilk3) + '</b><span>' + __('Doğru kişi ilk üçte') + '</span></div>\n    <div class="olcu"><b>' + yuzde(u.cozum_notu_orani) + '</b><span>' + __('Çözüm notu yazılan çağrı') + '</span></div>\n    ' + (T.mod === "yerel" ? "" : ('<div class="olcu"><b>' + yuzde(o.otomasyon.insansiz_oran) + '</b><span>' + __('Otomasyonla insansız kapanabilecek çağrı (ayda ~{0} saat)', [sy(o.otomasyon.kazanc_saat_ay)]) + '</span></div>')) + '\n  </div>\n  <p class="kucuk" style="margin-top:-.4rem">' + __('Başarı, modelin hiç görmediği en yeni {0} çağrıda ölçüldü.', [m.test]) + ' <a href="#ogrenme" data-sayfa="ogrenme">' + __('Ayrıntı') + '</a></p>\n  <h3 style="margin:.8rem 0 .5rem">' + __('Emanet · kişiye bağımlılık') + '</h3>\n  <div class="izgara">\n    <div class="olcu"><b style="color:var(--kirmizi)">' + e.kirmizi + '</b><span>' + __('Yüksek riskli konu') + '</span></div>\n    <div class="olcu"><b style="color:var(--sari)">' + e.sari + '</b><span>' + __('Orta riskli konu') + '</span></div>\n    <div class="olcu"><b style="color:var(--yesil)">' + e.yesil + '</b><span>' + __('Düşük riskli konu') + '</span></div>\n    <div class="olcu"><b>' + sy(e.ortalama) + '</b><span>' + __('Ortalama risk puanı (0-100)') + '</span></div>\n  </div>\n  <div class="iki">\n    <div class="kart"><h3>' + __('En riskli üç konu') + '</h3>\n      <ul class="liste">' + o.en_riskli.map(r => `<li><span class="puan kirmizi">${r.puan}</span><div class="govde">${kac(r.ad)}</div></li>`).join("") + '</ul>\n      <button class="dugme kucuk ikincil" data-sayfa="risk">' + __('Haritanın tamamı') + '</button></div>\n    <div class="kart"><h3>' + __('Önümüzdeki 7 günde izinler yüzünden') + '</h3>\n      ' + (tk.konular.length ? `<ul class="liste">${tk.konular.map(k => ('<li>' + rozet(k.durum === "yedeksiz" ? "kirmizi" : "sari", k.durum === "yedeksiz" ? __('Yedeksiz') : __('Tek kişi')) + '\n        <div class="govde"><b>' + kac(k.ad) + '</b><div class="kucuk">' + __('İzinde: {0}{1}{2}', [k.izindeki_yetkinler.map(kac).join(", "), k.kalan_yetkinler.length ? ' ' + __('· Kalan: {0}', [k.kalan_yetkinler.map(kac).join(", ")]) : "", k.kart_var ? "" : (' ' + __('· yazılı çözüm yok'))]) + '</div></div></li>')).join("")}</ul>`
        : ('<p class="kucuk">' + __('Önümüzdeki 7 günde izin kaynaklı yedeksiz konu yok.') + '</p>')) + '\n    </div>\n  </div></details>'));
  const tur = $("#tur"); if (tur) tur.ontoggle = () => sessionStorageYaz("tur", !tur.open);
};
const DIKKAT_EYLEM = {devir: __('Devre bak'), otomasyon: __('Otomasyona bak'), degisim: __('İncele'), giderse: __('Ne olur, gör'), izin: __('İzinlere bak'), risk: __('Haritada gör'), plan: __('Plana bak'), kuyruk: __('Çağrılara bak'), cihaz: __('Cihaza bak')};
// Tur bir kez kapatılınca o oturumda kapalı kalsın (tarayıcı depolaması yoksa sessizce geç)
function sessionStorageAl(k) { try { return sessionStorage.getItem("emanet_" + k) === "1"; } catch { return false; } }
function sessionStorageYaz(k, v) { try { sessionStorage.setItem("emanet_" + k, v ? "1" : "0"); } catch { /* yok */ } }

/* ---------------------------------------------------------------- Çağrı Aç */
const ORNEKLER = [__('Sipariş dalgası açılmıyor, toplama görevleri düşmedi'), __('Yazıcı çevrimdışı görünüyor, etiket basmıyor'), __('Yazıcı etiketleri boş çıkarıyor, ribon bitmiş olabilir'),
  __('Mezanin katına hiç yerleştirme önerilmiyor'), __('Sistem hata veriyor, devam edemiyorum'), __('Sorter durdu, koliler şutlara gitmiyor')];
/* Kişinin tesisi tarayıcıda hatırlanır (yalnız kolaylık; depolama yoksa ilk tesis) */
function tesisAl() { try { return +localStorage.getItem("emanet_tesis") || (T.lokasyonlar[0] || {}).id; } catch { return (T.lokasyonlar[0] || {}).id; } }
function tesisYaz(id) { try { localStorage.setItem("emanet_tesis", String(id)); } catch { /* yok */ } }
// Taslak hesaba bağlıdır: ortak bilgisayarda çıkıştan sonra giren kişi öncekinin yazdığını görmez, yazan yeniden girince bulur.
// Oturum düşüp giriş ekranı gelene kadar KIM boştur, form durur: o arada yazılan da yazanın adına saklanır.
const yazan = () => KIM?.id ?? sekmeKimi;
const taslakAnahtari = () => "emanet_cagri_taslak_" + yazan();
function taslakAl(anahtar = taslakAnahtari()) { try { return JSON.parse(sessionStorage.getItem(anahtar) || "null"); } catch { return null; } }
function taslakYaz(v, anahtar = taslakAnahtari()) { try { v ? sessionStorage.setItem(anahtar, JSON.stringify(v)) : sessionStorage.removeItem(anahtar); } catch { /* depolama kapalı */ } }
// Yarım çözüm notu da hesaba bağlı saklanır: {çağrı no: {ka, ks, kb, kn, kk}}
const notAnahtari = () => "emanet_cozum_notu_" + yazan();
function notlarAl(anahtar = notAnahtari()) { try { return JSON.parse(sessionStorage.getItem(anahtar) || "{}"); } catch { return {}; } }
function notYaz(id, dt, anahtar = notAnahtari()) {
  const t = notlarAl(anahtar);
  if (dt && Object.values(dt).some(Boolean)) t[id] = dt; else delete t[id];
  try { sessionStorage.setItem(anahtar, JSON.stringify(t)); } catch { /* depolama kapalı: bellekteki kopya durur */ }
}
try { sessionStorage.removeItem("emanet_cagri_taslak"); } catch { /* yok */ }   // kişisiz eski taslak: kimin yazdığı bilinmez
const tesisSec = (id, secili, bos) => `<select id="${id}">${bos ? `<option value="">${kac(bos)}</option>` : ""}${(T.lokasyonlar || []).map(l => `<option value="${kacHam(l.id)}" ${l.id === secili ? "selected" : ""}>${kac(l.ad)}</option>`).join("")}</select>`;
CIZ.cagri = async (veri) => {
  $("#ana").innerHTML = ('\n  <h2>' + __('Çağrı aç') + '</h2>\n  <p class="alt">' + (KIM && KIM.rol === "talep" ? __('Sorunu kendi cümlenle yaz; sonra birkaç kısa soru gelir.') : __('İki adım: önce sorunu kendi cümlenle yaz, Usta konuyu tahmin eder; sonra o konuya özel birkaç soru gelir. Öncelik seçtirilmez, cevaplarından hesaplanır. {0}', [T.mod === "yerel" ? __('Konular ve kişiler içe aktardığın çağrılardan öğrenildi: {0}.', [T.usta_birimleri.map(kac).join(", ")]) : __('Yalnızca sistemsel çağrılar (BT ve depo sistemleri) içindir.')])) + '</p>\n  <div class="iki genis">\n    <div>\n      <div class="kart">\n        <h3>' + __('1. Sorunu yaz') + '</h3>\n        ' + ((T.lokasyonlar || []).length > 1 ? ('<div class="sira"><div><label for="lok">' + __('Tesis') + '</label>' + tesisSec("lok", tesisAl()) + '</div></div>') : "") + '\n        <label for="metin">' + __('Sorun') + '</label>\n        <textarea id="metin" maxlength="600" placeholder="' + __a('Örn. Yazıcı çevrimdışı görünüyor, etiket basmıyor') + '"></textarea>\n        ' + ((T.alanlar || []).length && T.kategoriler.some(k => k.alan) ? ('<div class="grup-sec"><span class="kucuk">' + __('Çağrı alanı') + ' <span class="soluk">' + __('(biliyorsan)') + '</span></span>\n        ' + T.alanlar.map(g => `<button type="button" class="cip" data-calan="${kacHam(g.kod)}" aria-pressed="false" title="${kac(g.aciklama)}">${kac(g.ad)}</button>`).join("") + '</div>') : "") + '\n        <div id="ornekler"><span class="kucuk">' + __('Örnek:') + '</span> ' + (T.mod === "yerel" && T.ornek_metinler.length ? T.ornek_metinler : ORNEKLER).map(o => `<button class="cip" data-ornek="${kacHam(o)}">${kac(o)}</button>`).join("") + '</div>\n        <div class="sira">\n          <div><label for="acan">' + __('Açan birim') + '</label><select id="acan">' + T.acan_birimler.map(b => `<option value="${kacHam(b)}">${kac(b)}</option>`).join("") + '</select></div>\n          <div><label for="vard">' + __('Vardiya') + '</label><select id="vard">' + Object.entries(T.vardiyalar).map(([k, a]) => `<option value="${k}" ${k === T.simdiki_vardiya ? "selected" : ""}>${kac(a)}</option>`).join("") + '</select></div>\n        </div>\n        <div id="oneri" style="margin-top:.8rem"></div>\n      </div>\n      <div class="kart" id="asama2"><h3>' + __('2. Birkaç soru') + '</h3><p class="kucuk">' + __('Sorunu yazınca konusuna göre sorular burada açılır.') + '</p></div>\n      <div id="atama"></div>\n    </div>\n    <div id="yan"><div class="kart kucuk">' + __('Metni yazınca kime gideceği ve geçmişte nasıl çözüldüğü burada görünür.') + '</div></div>\n  </div>');
  let secili = null, sayac = 0, manuel = false;   // manuel: konuyu kullanıcı seçti
  /* Bu ekran hâlâ açık mı? Zamanlayıcılar (öneri 350 ms, yer, cihaz) ve geç gelen yanıtlar ekran değiştikten sonra da
     çalışır; artık olmayan öğeye (#acan, #atama, #oncelik) dokunursa "Cannot … of null" hatası düşer. git() gezinti'yi
     artırır; ekranı git() olmadan değiştiren yollar (çağrı açıldı, kendin çözdün) ekraniKapat() çağırır.
     (Kullanıcı gibi deneyen ajan, yük altında, 4–5 Aralık 2026; tests/test_ekran_yarisi.py.) */
  if (KIM.rol === "talep" && $("#acan")) {
    // Çağrıyı açanın bölümü hesabından gelir; başkası adına açılmaz (sunucu da böyle kaydeder)
    if (KIM.acan_birim && [...$("#acan").options].some(o => o.value === KIM.acan_birim)) $("#acan").value = KIM.acan_birim;
    $("#acan").disabled = true;
  }
  const ekranNo = gezinti;
  const canli = () => gezinti === ekranNo && metin.isConnected;
  const ekraniKapat = () => { gezinti++; clearTimeout(bekle); clearTimeout(yerBekle); clearTimeout(cihazBekle); };
  let F = null;   // ikinci aşama: {form, kategori_id, cevaplar, etki, kapsam, ne_zaman, sevkiyat}
  let calan = null;  // kişinin seçtiği çağrı alanı (isteğe bağlı; belirti cevabı bunun önüne geçer)
  const metin = $("#metin");
  const parametre = () => ({metin: metin.value.trim(), acan_birim: $("#acan").value, vardiya: $("#vard").value,
    lokasyon_id: $("#lok") ? +$("#lok").value : null, alan: calan});
  const formGovde = () => ({cevaplar: F.cevaplar, yer: ($("#yer")?.value || "").trim() || null, etki: F.etki, kapsam: F.kapsam,
    sevkiyat: F.sevkiyat, ne_zaman: F.ne_zaman});
  const eksikZorunlu = () => F.form.sorular.filter(s => s.zorunlu && !(F.cevaplar[s.kod] || "").trim());
  const hazir = () => !!(secili && F && F.kategori_id === secili && (F.form.talep ? F.ne_zaman : F.etki && F.kapsam) && !eksikZorunlu().length);
  const secimGrubu = (ad, veri, secenekler, secili_) => `<div class="secim" role="group" aria-label="${kac(ad)}">${secenekler.map(s =>
    `<button type="button" class="cip" data-${veri}="${kac(s.kod)}" aria-pressed="${s.kod === secili_}">${kac(s.ad)}</button>`).join("")}</div>`;
  // Dar ekranda ikinci aşama ilk ekranın altında kalır: açıldığını söyle
  function soruladaGec() {
    if (!canli() || !F || $("#sorulara") || $("#asama2").getBoundingClientRect().top < innerHeight - 160) return;   // başlık görünse de sorular görünmüyorsa
    const n = F.form.sorular.length + (F.form.talep ? 1 : 3);
    $("#oneri").insertAdjacentHTML("beforeend", ('<p><button type="button" class="dugme kucuk" id="sorulara">' + __('{0} kısa soru açıldı ↓', [n]) + '</button></p>'));
  }
  async function ikinciAsama() {
    if (!canli()) return;
    if (!secili) { F = null; $("#asama2").innerHTML = ('<h3>' + __('2. Birkaç soru') + '</h3><p class="kucuk">' + (metin.value.trim().length < 5 ? __('Sorunu yazınca konusuna göre sorular burada açılır.') : __('Önce konuyu seç; sorular konuya göre açılır.')) + '</p>'); return; }
    if (F && F.kategori_id === secili) return;
    const q = new URLSearchParams({metin: metin.value.trim().slice(0, 2000)}); if ($("#lok")) q.set("lokasyon_id", $("#lok").value);
    let f; try { f = await api(`cagri/form/${secili}?${q}`); } catch (e) { if (!(e instanceof Eskidi) && $("#asama2")) $("#asama2").innerHTML = '<h3>' + __('2. Birkaç soru') + '</h3><div class="not uyari">' + kac(e.message) + '</div>'; throw new Eskidi(); }

    F = {form: f, kategori_id: secili, cevaplar: {}, etki: null, kapsam: null, ne_zaman: null, sevkiyat: false}; sonAlan = null;
    $("#asama2").innerHTML = ('<h3>' + __('2. Birkaç soru') + ' <span class="kucuk">· ' + kac(f.kategori) + '</span></h3>\n      ' + (f.kendin_dene.length ? ('<div class="not"><b>' + __('Açmadan önce bir dakika dene:') + '</b><ol class="gundem" id="kdadim">' + f.kendin_dene.map(a => `<li>${kac(a)}</li>`).join("") + '</ol>\n        <button type="button" class="dugme kucuk ikincil" id="kc">' + __('Bununla çözüldü, çağrı açmıyorum') + '</button>' + (f.kendin_cozdu ? (' <span class="kucuk">' + __('Bu adımlarla {0} kez çağrı açmaya gerek kalmadı.', [f.kendin_cozdu]) + '</span>') : "") + '</div>') : "") + '\n      ' + (f.otomatik_cozum ? ('<p class="kucuk">' + __('Bu konuda otomatik çözüm var ({0}): çağrıyı açınca sistem önce kendisi dener, olmazsa kişiye düşer.', [kac(f.otomatik_cozum)]) + '</p>') : "") + '\n      <div id="benzer"></div>\n      ' + (f.talep ? "" : ('<label for="yer">Nerede?</label><input id="yer" list="yerler" maxlength="60" placeholder="' + __a('örn. paketleme hattı 2') + '" autocomplete="off">\n      <datalist id="yerler">' + f.yerler.map(y => `<option value="${kacHam(y)}">`).join("") + '</datalist>')) + '\n      ' + f.sorular.map(s => s.tur === "secim"
        ? `<div data-soru="${kacHam(s.kod)}"><label>${kac(s.soru)}</label>${secimGrubu(s.soru, "cevap", s.secenekler.map(x => ({kod: s.kod + "|" + x, ad: x})), null)}${s.neden ? `<div class="kucuk">${kac(s.neden)}</div>` : ""}</div>`
        : `<label for="s-${kac(s.kod)}">${kac(s.soru)}${s.zorunlu ? ' <span class="kucuk">(gerekli)</span>' : ""}</label><input id="s-${kac(s.kod)}" data-metin-cevap="${kacHam(s.kod)}" maxlength="${s.kod === "cihaz" ? 30 : 200}" placeholder="${kac(s.ipucu || "")}" ${s.zorunlu ? 'aria-required="true"' : ""}>
           ${s.kod === "cihaz" ? `<div id="cihazbilgi" class="kucuk" aria-live="polite">${kac(s.neden || "")}</div>` : ""}`).join("") + '\n      ' + (f.talep
        ? ('<label>' + __('Ne zamana lazım?') + '</label>' + secimGrubu(__('Ne zamana lazım'), "nezaman", f.ne_zaman, null))
        : ('<label>' + __('İşin durumu') + '</label>' + secimGrubu(__('İşin durumu'), "etki", f.etki, null) + '\n           <label>' + __('Kimi etkiliyor?') + '</label>' + secimGrubu(__('Kimi etkiliyor'), "kapsam", f.kapsam, null) + '\n           <p><label class="satir"><input type="checkbox" id="sevk"> ' + __('Bekleyen araç ya da yakın sevkiyat saati var') + '</label></p>')) + '\n      <div id="ekip" class="not" aria-live="polite"></div>\n      <div id="oncelik" class="kucuk" aria-live="polite">' + (f.talep ? __('Ne zamana lazım olduğunu seç; öncelik buna göre belirlenir.') : __('Öncelik için iş durumu ve kimi etkilediğini seç.')) + '</div>\n      <div id="eksik" class="kucuk"></div>\n      <p style="margin-top:.9rem"><button class="dugme" id="ac" disabled>' + __('Çağrıyı aç') + '</button></p>');
    oneriUygula(f.onerilen || {}); kendinDene();
    benzerCiz(f.benzer); ekipGuncelle();
  }
  /* "Bir dakika dene" adımları belirtiye göre değişir (donuyorsa Wi-Fi adımı değil uygulamayı yeniden aç) */
  function kendinDene() {
    const el = $("#kdadim"); if (!el || !F) return;
    const adim = (F.form.kendin_dene_belirti || {})[F.cevaplar.belirti] || F.form.kendin_dene;
    el.innerHTML = adim.map(a => `<li>${kac(a)}</li>`).join("");
  }
  /* Metinden çıkan cevaplar (cihaz no, belirti) önceden işaretlenir; kişi değiştirebilir. */
  function oneriUygula(o) {
    const yazilan = [];
    for (const [kod, deger] of Object.entries(o)) {
      const cip = [...document.querySelectorAll("#asama2 [data-cevap]")].find(b => b.dataset.cevap === kod + "|" + deger);
      const kutu = $("#s-" + kod);
      if (cip) { cip.parentElement.querySelectorAll(".cip").forEach(b => b.setAttribute("aria-pressed", b === cip)); F.cevaplar[kod] = deger; yazilan.push(deger); }
      else if (kutu && !kutu.value) { kutu.value = deger; F.cevaplar[kod] = deger; yazilan.push(deger); if (kod === "cihaz") cihazBak(deger); }
    }
    if (yazilan.length) $("#ekip").insertAdjacentHTML("beforebegin", ('<p class="kucuk" id="oneri-not">' + __('Yazdığından doldurduk:') + ' <b>' + yazilan.map(kac).join(", ") + '</b>. Yanlışsa değiştir.</p>'));
  }
  /* Çağrının gideceği ekip: belirti cevabı > seçilen alan > konunun alanı (sunucu: cagri_formu.alan_bul) */
  function alanHesapla() {
    for (const [soru, harita] of Object.entries(F.form.alan_haritasi || {})) {
      const a = harita[F.cevaplar[soru]]; if (a) return {alan: a, kaynak: "belirti"};
    }
    return calan ? {alan: calan, kaynak: "secim"} : {alan: F.form.alan, kaynak: "konu"};
  }
  let sonAlan = null;
  async function ekipGuncelle() {
    if (!canli() || !F || !$("#ekip")) return;
    const a = alanHesapla(), ad = (T.alanlar.find(x => x.kod === a.alan) || {}).ad || a.alan;
    $("#ekip").innerHTML = a.alan ? (__('Gideceği ekip:') + ' <b>' + kac(ad) + '</b> <span class="kucuk">· ' + (a.kaynak === "belirti" ? __('cevabına göre{0}', [calan && calan !== a.alan ? (' ' + __('(seçtiğin {0} yerine)', [kac((T.alanlar.find(x => x.kod === calan) || {}).ad)])) : ""]) : a.kaynak === "secim" ? __('seçtiğin alan') : __('konunun alanı')) + '</span>') : "";
    if (a.alan !== sonAlan) {   // ekip değişince atama önizlemesi de değişir
      sonAlan = a.alan;
      // Önizleme arka planda gelir: bağlantı yoksa sessizce düşmez, form yerinde kalır (ek tur, hoyrat 19 Aralık 2026)
      let o; try { o = await api("cagri/onizle", {...parametre(), kategori_id: F.kategori_id, alan: a.alan, cevaplar: F.cevaplar}, {okuma: true}); } catch (e) { sonAlan = null; if (!(e instanceof Eskidi) && $("#atama")) $("#atama").textContent = e.message; return; }
      $("#atama").innerHTML = atamaKart(o.atama);
    }
  }
  function benzerCiz(L) {
    $("#benzer").innerHTML = L.length ? ('<div class="not uyari">' + __('{0}Bu sorun zaten bildirilmiş olabilir.{1} Son bir saatte aynı konuda {2} açık çağrı var:', ['<b>', '</b>', L.length]) + '\n      <ul class="gundem">' + L.map(c => '<li>' + kac(c.ozet) + '</li>').join("") + '</ul>\n      <span class="kucuk">' + __('Aynı sorunsa yine de açabilirsin; aynı yerden üç kişi bildirince tek kayıtta birleşir ve çözülünce sana da haber gelir.') + '</span></div>') : "";
  }
  let yerBekle;
  async function yerDegisti() {
    clearTimeout(yerBekle);
    yerBekle = setTimeout(async () => { if (!canli() || !F) return; const y = ($("#yer").value || "").trim();
      const q = [y && "yer=" + encodeURIComponent(y), $("#lok") && "lokasyon_id=" + $("#lok").value].filter(Boolean).join("&");
      const f = await api("cagri/form/" + F.kategori_id + (q ? "?" + q : "")); benzerCiz(f.benzer); }, 400);
  }
  /* Cihaz numarası: envanterdeki model ve yer kendiliğinden gelir; geçmişi gösterilir (tekrarlayan arıza) */
  let cihazBekle;
  // Envanterden gelen model kalkınca kişinin kendi seçtiği geri gelir. Eskiden envanterde olmayan bir numara yazılınca ekranda
  // seçili duran model çağrıya gitmiyordu (25 Aralık 2026).
  function modelGeri() {
    if (!F?.modelEnvanterden) return;
    if (F.modelSecilen) F.cevaplar.model = F.modelSecilen; else delete F.cevaplar.model;
    F.modelEnvanterden = false;
  }
  function cihazBak(no) {
    clearTimeout(cihazBekle);
    cihazBekle = setTimeout(async () => {
      if (!canli()) return;
      const el = $("#cihazbilgi"), model = document.querySelector('[data-soru="model"]');
      if (!el) return;
      if (!no.trim()) { el.textContent = ""; if (model) { model.hidden = false; modelGeri(); } return; }
      const g = await api("cihaz/" + encodeURIComponent(no.trim()));
      let tesisNotu = "";
      if (g.kayit && g.kayit.lokasyon_id && $("#lok") && +$("#lok").value !== g.kayit.lokasyon_id) {
        $("#lok").value = g.kayit.lokasyon_id; tesisYaz(g.kayit.lokasyon_id); tesisNotu = (' ' + __('· tesis cihaza göre') + ' <b>' + kac(g.kayit.lokasyon) + '</b> ' + __('yapıldı'));
        if (F && F.kategori_id) { yerDegisti(); manuel && secili ? konuSec(secili) : oner(); }
      }
      if (g.kayit) {
        if (model) { model.hidden = true; if (!F.modelEnvanterden) F.modelSecilen = F.cevaplar.model; F.cevaplar.model = g.kayit.model; F.modelEnvanterden = true; }
        if (g.kayit.yer && $("#yer") && !$("#yer").value.trim()) { $("#yer").value = g.kayit.yer; yerDegisti(); }
      } else if (model) { model.hidden = false; modelGeri(); }
      el.innerHTML = `<b>${kac(g.no)}</b>${g.kayit ? ` · ${kac(g.kayit.model)}${g.kayit.yer ? " · " + kac(g.kayit.yer) : ""}${tesisNotu}` : ' ' + __('· envanterde kayıtlı değil{0}', [model ? __('; modeli seç') : ""])}
        ${g.toplam ? (' ' + __('· son {0} günde {1} çağrı', [g.gun, g.toplam])) : (' ' + __('· son 90 günde çağrısı yok'))}
        ${g.tekrarlayan ? ('<div class="not uyari">' + __('Bu cihaz son 30 günde {0} kez arızalandı. Çağrıyı aç; çözen kişi geçmişi görür ve değişim konuşulur.', [g.son_30_gun]) + '</div>') : ""}`;
      oncelikGuncelle();
    }, 450);
  }
  async function oncelikGuncelle() {
    if (!canli() || !$("#ac")) return;
    $("#ac").disabled = !hazir();
    const ek = F ? eksikZorunlu() : [];
    if ($("#eksik")) $("#eksik").textContent = ek.length ? __('Gerekli: {0}', [ek.map(s => s.soru).join(", ")]) : "";
    if (!hazir()) return;
    let o; try { o = await api("cagri/oncelik", {kategori_id: F.kategori_id, etki: F.etki, kapsam: F.kapsam, sevkiyat: F.sevkiyat, ne_zaman: F.ne_zaman}, {okuma: true}); } catch (e) { if (!(e instanceof Eskidi) && $("#oncelik")) $("#oncelik").textContent = e.message; return; }
    $("#oncelik").innerHTML = (__('Öncelik: {0}', [rozet(o.seviye === 3 ? "kirmizi" : o.seviye === 2 ? "sari" : "gri", o.ad)]) + ' <span class="kucuk">' + kac(o.gerekce) + '</span>');
  }
  async function oner() {
    if (!canli()) return;
    const p = parametre(), no = ++sayac;
    if (p.metin.length < 5) { $("#oneri").innerHTML = $("#atama").innerHTML = ""; secili = null; await ikinciAsama(); return; }
    let o;
    try { o = await api("cagri/oneri", p, {okuma: true}); } catch (e) {
      if (no !== sayac || e instanceof Eskidi) return;
      // Bildirim 4 sn'de kaybolur; yazan kişi ne olduğunu ve ne yapacağını öneri alanında kalıcı olarak görsün
      $("#oneri").innerHTML = ('<div class="not uyari"><b>' + __('Konu önerisi alınamadı.') + '</b> ' + kac(e.message) + ' <button type="button" class="dugme kucuk ikincil" id="oneri-tekrar">' + __('Tekrar dene') + '</button></div>');
      $("#oneri-tekrar").onclick = () => oner();
      return;
    }
    if (no !== sayac) return;
    secili = o.soru_gerekli ? null : o.oneriler[0].kategori_id;
    const ilk = o.oneriler[0];
    if (o.kapsam_disi) {
      $("#oneri").innerHTML = ('<div class="not uyari">' + __('{0}Bu bir teknik arıza gibi görünüyor ({1} · {2}).{3} Usta yalnızca sistemsel çağrılara bakar; teknik arızalar bakım sistemine bildirilir ve Emanet’e oradan döküm olarak gelir.', ['<b>', kac(o.kapsam_disi.ad), kac(o.kapsam_disi.birim), '</b>']) + '</div>\n        <p class="kucuk">' + __('Yine de sistemsel bir sorunsa konuyu seç:') + '</p>' + konuSecici(o));
    } else if (o.soru_gerekli) {
      $("#oneri").innerHTML = ('<div class="not uyari"><b>' + __('Emin değilim (en yüksek olasılık {0}).', [yuzde(o.guven)]) + '</b> ' + kac(o.soru) + '</div>' + konuSecici(o));
    } else {
      $("#oneri").innerHTML = ('<div class="not"><b>' + kac(ilk.ad) + '</b> · ' + kac(ilk.birim) + ' ' + rozet("mavi", __('olasılık {0}', [yuzde(o.guven)])) + '\n        <div class="kucuk">' + kac(o.neden) + '</div>\n        <div class="kucuk">' + __('Sonraki adaylar: {0}', [o.oneriler.slice(1).map(a => kac(a.ad) + " " + yuzde(a.puan)).join(", ")]) + '</div>' + isabetSatiri(o.isabet) + '</div>');
    }
    await ikinciAsama(); soruladaGec();
    $("#atama").innerHTML = atamaKart(o.atama);
    if (F && F.kategori_id === secili) { sonAlan = null; ekipGuncelle(); }   // belirtiye göre ekip önizlemesi korunur
    $("#yan").innerHTML = o.yol ? yolKart(o.yol) : ('<div class="kart kucuk">' + __('Konu seçilince kime gideceği ve geçmişte nasıl çözüldüğü burada görünür.') + '</div>');
  }
  function konuSecici(o) {
    return (o.oneriler.filter(a => a.puan > 0.01).map(a => `<button class="secenek" aria-pressed="false" data-kat="${kacHam(a.kategori_id)}"><b>${kac(a.ad)}</b> <span class="kucuk">· ${kac(a.birim)} · ${yuzde(a.puan)}</span><br><span class="kucuk">${kac(a.aciklama)}</span></button>`).join("") + '\n      <label for="diger">' + __('Hiçbiri değilse konuyu seç') + '</label>\n      <select id="diger"><option value="">' + __('Seç…') + '</option>' + T.kategoriler.map(k => `<option value="${kacHam(k.id)}">${kac(k.birim)} · ${kac(k.ad)}</option>`).join("") + '</select>');
  }
  async function konuSec(id) {
    if (!canli()) return;
    secili = id; manuel = true;
    try { await ikinciAsama(); } catch (e) { if (e instanceof Eskidi) return; throw e; }
    soruladaGec();
    let o; try { o = await api("cagri/onizle", {...parametre(), kategori_id: id}, {okuma: true}); } catch (e) { if (!(e instanceof Eskidi) && $("#atama")) $("#atama").textContent = e.message; return; }
    $("#atama").innerHTML = atamaKart(o.atama); $("#yan").innerHTML = yolKart(o.yol);
    if (F && F.kategori_id === secili) { sonAlan = null; ekipGuncelle(); }
  }
  let bekle;
  const tetik = () => { clearTimeout(bekle); bekle = setTimeout(oner, 350); };
  // Gönderim kimliği taslakla durur: yanıtı kaybolan çağrı, araya başkası girip sayfa yenilense de ikinci kez açılmaz
  const taslakSakla = () => taslakYaz(metin.value.trim() ? {metin: metin.value, acan: $("#acan").value, vard: $("#vard").value, ...(gonderim?.metin === metin.value.trim() ? {gonderim} : {})} : null);
  metin.oninput = () => { manuel = false; taslakSakla(); $("#ornekler").hidden = metin.value.trim().length > 0; tetik(); };
  $("#acan").onchange = $("#vard").onchange = () => { taslakSakla(); return manuel && secili ? konuSec(secili) : oner(); };
  $("#ana").onclick = async e => {
    const or = e.target.closest("[data-ornek]"); if (or) { metin.value = or.dataset.ornek; manuel = false; taslakSakla(); oner(); return; }
    const k = e.target.closest("[data-kat]");
    if (k) { document.querySelectorAll("[data-kat]").forEach(b => b.setAttribute("aria-pressed", b === k)); if ($("#diger")) $("#diger").value = ""; konuSec(+k.dataset.kat); return; }
    const gr = e.target.closest("[data-calan]");
    if (gr) {
      calan = calan === gr.dataset.calan ? null : gr.dataset.calan;   // ikinci tık seçimi kaldırır
      document.querySelectorAll("[data-calan]").forEach(b => b.setAttribute("aria-pressed", b.dataset.calan === calan));
      manuel = false; if (metin.value.trim().length >= 5) oner(); return;
    }
    const sec = e.target.closest("[data-cevap],[data-etki],[data-kapsam],[data-nezaman]");
    if (sec) {
      sec.parentElement.querySelectorAll(".cip").forEach(b => b.setAttribute("aria-pressed", b === sec));
      if (sec.dataset.cevap) { const [kod, ...d] = sec.dataset.cevap.split("|"); F.cevaplar[kod] = d.join("|"); ekipGuncelle(); if (kod === "belirti") kendinDene(); }
      if (sec.dataset.etki) F.etki = sec.dataset.etki;
      if (sec.dataset.kapsam) F.kapsam = sec.dataset.kapsam;
      if (sec.dataset.nezaman) F.ne_zaman = sec.dataset.nezaman;
      return oncelikGuncelle();
    }
    if (e.target.id === "sorulara") { $("#asama2").scrollIntoView({behavior: "smooth", block: "start"}); return; }
    if (e.target.id === "kc") {
      e.target.disabled = true;
      await api("cagri/kendin-cozdu/" + F.kategori_id, {});
      ekraniKapat(); taslakYaz(null);
      $("#ana").innerHTML = ('<h2>' + __('Güzel, çağrı açılmadı') + '</h2><p class="alt">' + __('Sorun kendi adımlarınla çözüldü; kimsenin işi bölünmedi. Tekrar ederse çağrı aç: cevapların konusuna göre ilk bakılacak yeri gösterir.') + '</p>\n        <p><button class="dugme" data-sayfa="cagri">' + __('Yeni çağrı') + '</button> <button class="dugme ikincil" data-sayfa="bugun">' + __('Bugün') + '</button></p>');
      return;
    }
    if (e.target.id === "ac") {
      if (!hazir()) return;
      e.target.disabled = true;
      // Yanıt gelmeden ağ koparsa çağrı açılmış olabilir: aynı sorun aynı kimlikle gider, sunucu ikinci çağrı açmaz (EM-05).
      // Kimlik yalnız sorunun metnine bağlıdır: bütün forma bağlıyken geç dönen cihaz ya da öneri yanıtı formu değiştiriyor,
      // tekrar basılınca ikinci çağrı açılıyordu (25 Aralık 2026).
      const govde = {...parametre(), kategori_id: secili, ...formGovde()}, icerik = JSON.stringify(govde);
      if (gonderim?.metin !== govde.metin) gonderim = {metin: govde.metin, icerik, kimlik: gonderimKimligi()};
      const degisti = gonderim.icerik !== icerik, anahtar = taslakAnahtari(), sahibi = KIM.id;
      taslakSakla();
      // Yanıt geç gelirse çıkış yapılmış ya da yeni bir yazıya başlanmış olabilir: yalnız bu gönderimin taslağı silinir
      const kaydedildi = (c, ekranda) => {
        if (ekranda || taslakAl(anahtar)?.metin.trim() === govde.metin) taslakYaz(null, anahtar);
        if (gonderim?.metin === govde.metin) gonderim = null;
        if (ekranda || KIM?.id !== sahibi) return;
        bildir(c.tekrar ? __('Bu çağrı zaten açılmıştı: #{0}', [c.id]) : __('Çağrı #{0} açıldı', [c.id]));
        if (durum.sayfa === "cagri" && $("#metin")?.value.trim() === govde.metin) git("cagri");   // gönderilmiş yazı formda kalmasın
      };
      let c;
      try { c = await api("cagri", {...govde, istemci_id: gonderim.kimlik}, {kaydedildi}); }
      catch (err) { if ($("#ac")) $("#ac").disabled = !hazir(); throw err; }   // "tekrar dene" denirken düğme kapalı kalıyordu
      ekraniKapat();
      if (c.tekrar) { bildir(__('Bu çağrı zaten açılmıştı: #{0}', [c.id]) + (degisti ? " " + __('Sonradan değiştirdiğin alanlar eklenmedi; ayrıntıdan kontrol et.') : "")); return git("detay", c.id); }
      $("#ana").innerHTML = ('\n        <h2>' + __('Çağrı #{0} açıldı', [c.id]) + '</h2>\n        <div class="iki genis"><div>\n          <div class="kart"><p><span translate="no">' + kacHam(c.metin) + '</span></p><p>' + rozet("mavi", c.kategori) + ' ' + rozet("gri", c.birim) + ' ' + oncelikRozet(c) + (c.lokasyon ? " " + rozet("gri", c.lokasyon) : "") + '</p>' + ekBilgi(c) + '\n            <p><button class="dugme" data-cagri="' + kacHam(c.id) + '">' + __('Çağrı detayı') + '</button> <button class="dugme ikincil" data-sayfa="cagri">' + __('Yeni çağrı') + '</button>\n            ' + (c.atama.uzman ? ('<button class="dugme ikincil" data-sayfa="giderse" data-veri="' + kacHam(c.atama.uzman.ad) + '">' + __('{0} giderse?', [kac(c.atama.uzman.ad)]) + '</button>') : "") + '</p></div>\n          ' + atamaKart(c.atama, __('Atanan kişi')) + '</div>\n          <div>' + (c.toplu ? ('<div class="not uyari">' + __('{0}Toplu arıza.{1} Aynı sorun son 60 dakikada {2} kişi tarafından bildirildi{3}; tek olayda (#{4}) birleştirildi.', ['<b>', '</b>', c.toplu.cagri_sayisi, c.toplu.yer ? " (" + kac(c.toplu.yer) + ")" : "", c.toplu.olay_id]) + '</div>') : "") + '\n          ' + otoKart(c.otomasyon) + yolKart(c.yol) + '</div></div>');
    }
  };
  $("#ana").onchange = e => {
    if (e.target.id === "diger" && e.target.value) { document.querySelectorAll("[data-kat]").forEach(b => b.setAttribute("aria-pressed", false)); konuSec(+e.target.value); }
    if (e.target.id === "sevk") { F.sevkiyat = e.target.checked; oncelikGuncelle(); }
    if (e.target.id === "lok") {   // cevaplar korunur; atama ve "zaten bildirildi" yeni tesise göre yenilenir
      tesisYaz(+e.target.value); if (F) yerDegisti();
      if (metin.value.trim().length >= 5) (manuel && secili ? konuSec(secili) : oner());
    }
  };
  $("#ana").oninput = e => {
    if (e.target.dataset.metinCevap && F) {
      F.cevaplar[e.target.dataset.metinCevap] = e.target.value;
      if (e.target.dataset.metinCevap === "cihaz") cihazBak(e.target.value);
      $("#ac").disabled = !hazir();
      if ($("#eksik")) $("#eksik").textContent = eksikZorunlu().length ? __('Gerekli: {0}', [eksikZorunlu().map(s => s.soru).join(", ")]) : "";
    }
    if (e.target.id === "yer") yerDegisti();
  };
  // Yarım kalan yazı başka ekrana geçince ya da dil değişince (sayfa yeniden yüklenir) silinmez; çağrı açılınca temizlenir
  const ts = veri === "senaryo" ? null : taslakAl();
  if (ts && ts.metin) {
    if (ts.gonderim) gonderim = ts.gonderim;
    metin.value = ts.metin; $("#ornekler").hidden = true;
    for (const [id, v] of [["#acan", ts.acan], ["#vard", ts.vard]]) if ([...$(id).options].some(o => o.value === v)) $(id).value = v;
    oner();
  }
  if (veri === "senaryo") { metin.value = ORNEKLER[0]; $("#vard").value = "gece"; $("#acan").value = "Sevkiyat"; oner(); }
};

const oncelikRozet = c => rozet(c.aciliyet === 3 ? "kirmizi" : c.aciliyet === 2 ? "sari" : "gri", __('Öncelik: {0}', [["", __('Düşük'), __('Orta'), __('Yüksek')][c.aciliyet]]));
/* Bir cihazın geçmişi: kaç kez, ne zaman, nasıl çözüldü. Tekrarlıyorsa değişim konuşulur. */
function cihazKart(g, baslik) {
  if (!g) return "";
  return ('<div class="kart"><h3>' + kac(baslik || __('Cihaz {0}', [g.no])) + '</h3>\n    <p>' + __('{0} · son {1} günde', [g.kayit ? `${kac(g.kayit.model)}${g.kayit.lokasyon ? " · " + kac(g.kayit.lokasyon) : ""}${g.kayit.yer ? " · " + kac(g.kayit.yer) : ""}` : __('Envanterde kayıtlı değil'), g.gun]) + ' <b>' + g.toplam + '</b> ' + __('çağrı, son 30 günde') + ' <b>' + g.son_30_gun + '</b></p>\n    ' + (g.tekrarlayan ? ('<div class="not uyari">' + __('{0}Tekrarlayan arıza.{1} Aynı cihaz 30 günde {2} kez bildirildi. Her seferinde onarmak yerine değişim, bakım sözleşmesi ya da kök neden (ör. ribon sensörü, pil) konuşulmalı.', ['<b>', '</b>', g.son_30_gun]) + '</div>') : "") + '\n    ' + (g.cagrilar.length ? `<ul class="liste">${g.cagrilar.map(x => `<li><span class="kucuk" style="min-width:5.5rem">${tarih(x.acilis)}</span><div class="govde">${x.baska_ekip ? ('<span class="kucuk">' + kac(x.kategori) + ' · ' + __('Başka ekibin çağrısı') + '</span>' + (x.cozum_notu ? adimlar(x.cozum_notu) : x.durum === "acik" ? ('<div class="kucuk">' + __('Açık') + '</div>') : "")) : (`<a href="#detay/${kacHam(x.id)}" data-cagri="${kacHam(x.id)}">#${kac(x.id)}</a> <span translate="no">${kacHam(x.metin)}</span>
      ${x.cozum_notu ? ('<div class="kucuk">' + __('Çözüm: {0}{1}', [kac(x.cozum_notu.split("\n")[0]), x.cozen ? " · " + kac(x.cozen) : ""]) + '</div>') : x.durum === "acik" ? ('<div class="kucuk">' + __('Açık') + '</div>') : ""}`)}</div></li>`).join("")}</ul>` : ('<p class="kucuk">' + __('Başka çağrısı yok.') + '</p>')) + '</div>');
}
CIZ.cihaz = async (no) => {
  // Özet, tekrarlayanlar ve envanter yükleme yönetim ekranıdır; uzman yalnız cihazın geçmişine bakar (sunucu kuralı:
  // /api/cihaz/{no} destek ekibine açık). Rol başına deneme, 18 Aralık 2026: uzmana "rolüne açık değil" çıkıyordu.
  const yonetim = KIM.rol !== "uzman";
  const [T2, O] = yonetim ? await Promise.all([api("cihazlar/tekrarlayan"), api("cihazlar/ozet")]) : [[], {cihaz_sayisi: 0, kayitsiz: 0, modeller: []}];
  $("#ana").innerHTML = ('<h2>' + __('Cihaz geçmişi') + '</h2>\n    <p class="alt">' + __('Yazıcı ve el terminali çağrıları etiket numarasıyla açılır. Aynı cihaz sık arızalanıyorsa her seferinde onarmak yerine değişim konuşulur.') + '</p>\n    <div class="kart"><div class="sira"><div><label for="cno">' + __('Cihaz numarası') + '</label><input id="cno" maxlength="30" placeholder="' + __a('örn. YZ-07') + '" value="' + kacHam(no || "") + '"></div>\n      <div style="flex:0 0 auto;align-self:flex-end"><button class="dugme" id="cbak">' + __('Geçmişi göster') + '</button></div></div></div>\n    <div id="cgecmis"></div>\n    <div class="kart"><h3>' + __('Son 30 günde tekrar tekrar arızalananlar') + '</h3>' + (T2.length ? `<ul class="liste">${T2.map(c => ('<li>' + rozet("sari", __('{0} çağrı', [c.cagri])) + '<div class="govde"><b>' + kac(c.no) + '</b> <span class="kucuk">' + kac(c.model || "") + (c.yer ? " · " + kac(c.yer) : "") + '</span></div>\n      <button class="dugme kucuk ikincil" data-cno="' + kacHam(c.no) + '">' + __('Geçmiş') + '</button></li>')).join("")}</ul>` : ('<p class="kucuk">' + __('Son 30 günde 3 ve üzeri çağrısı olan cihaz yok.') + '</p>')) + '</div>\n    <div class="kart"><h3>' + __('Modele göre (son 90 gün)') + '</h3>\n      <p class="kucuk">' + __('Envanterde {0} aktif cihaz. Cihaz çok olunca tek tek değil modele bakılır: cihaz başına çağrı türün ortalamasının iki katıysa sorun cihazda değil modelde olabilir (sürücü, ribon tipi, pil).', [O.cihaz_sayisi]) + '</p>\n      <div class="tablo-sar"><table><thead><tr><th>' + __('Model') + '</th><th class="sayi">' + __('Cihaz') + '</th><th class="sayi">' + __('Çağrı') + '</th><th class="sayi">' + __('Cihaz başı') + '</th></tr></thead><tbody>\n      ' + O.modeller.map(m => `<tr><td>${kac(m.model || __('(model yok)'))} <span class="kucuk">${m.tur === "yazici" ? __('yazıcı') : m.tur === "terminal" ? "terminal" : kac(m.tur)}</span>${m.dikkat ? " " + rozet("sari", __('Model sorunu?')) : ""}</td><td class="sayi">${m.cihaz}</td><td class="sayi">${m.cagri}</td><td class="sayi">${sy(m.cihaz_basi)}</td></tr>`).join("") + '</tbody></table></div></div>\n    ' + (O.kayitsiz.length ? ('<div class="kart"><h3>' + __('Envanterde olmayan numaralar') + '</h3><p class="kucuk">' + __('Çağrıda yazıldı ama envanterde yok: yazım hatası ya da envantere girmemiş yeni cihaz. Envanteri güncelleyin.') + '</p>\n      <ul class="liste">' + O.kayitsiz.map(k => ('<li><div class="govde"><b>' + kac(k.no) + '</b> <span class="kucuk">' + __('{0} çağrı · son {1}', [k.cagri, tarih(k.son)]) + '</span></div><button class="dugme kucuk ikincil" data-cno="' + kacHam(k.no) + '">' + __('Geçmiş') + '</button></li>')).join("") + '</ul></div>') : "") + '\n    <details class="kart"><summary><b>' + __('Envanteri içe aktar') + '</b> <span class="kucuk">' + __('· demirbaş sisteminden CSV') + '</span></summary>\n      <p class="kucuk">' + __('Sütunlar: {0}no{1} (gerekli), {0}tür{1}, {0}model{1}, {0}tesis{1}, {0}yer{1}, {0}seri no{1}, {0}durum{1}. Ayraç virgül, noktalı virgül ya da sekme. Var olan numara güncellenir. Numara tek biçime gelir (yz 7 → YZ-07).', ['<code>', '</code>']) + '</p>\n      <label for="envcsv">' + __('CSV içeriği') + '</label><textarea id="envcsv" rows="5" placeholder="' + __a('no;tür;model;yer&#10;YZ-13;yazıcı;Zebra ZT410;sevkiyat rampası 7') + '"></textarea>\n      <label class="satir"><input type="checkbox" id="envtam"> ' + __('Bu tam liste: listede olmayan cihazları hurdaya ayır') + '</label>\n      <p><button class="dugme kucuk" id="envyukle">' + __('İçe aktar') + '</button> <span id="envsonuc" class="kucuk" aria-live="polite"></span></p></details>');
  if (!yonetim) { let x = $("#cgecmis").nextElementSibling; while (x) { const s = x.nextElementSibling; x.remove(); x = s; } }
  // Adresle gelen numara alanın 30 harf sınırını aşabilir; sunucunun reddi ekranda söylenir (ek tur, hoyrat 19 Aralık 2026)
  const bak = async n => {
    if (!n.trim()) return; $("#cno").value = n;
    let k; try { k = await api("cihaz/" + encodeURIComponent(n.trim())); } catch (e) { if (!(e instanceof Eskidi) && $("#cgecmis")) $("#cgecmis").innerHTML = '<div class="not uyari">' + kac(e.message) + '</div>'; return; }
    if ($("#cgecmis")) $("#cgecmis").innerHTML = cihazKart(k);
  };
  $("#ana").onclick = e => {
    if (e.target.id === "cbak") return bak($("#cno").value);
    if (e.target.id === "envyukle") {
      const g = {csv: $("#envcsv").value, tam: $("#envtam").checked}, b = e.target;
      const hata = err => { if (!(err instanceof Eskidi)) $("#envsonuc").textContent = err.message; };
      if (g.tam && b.dataset.onay !== g.csv) {   // "tam liste" yanlışsa bütün envanter hurdaya ayrılır: önce say, sonra sor
        api("cihazlar/envanter", {...g, deneme: true}, {okuma: true}).then(s => {
          b.dataset.onay = g.csv; b.kapanacak = s.kapanacak;   // onay "evet" değil, görülen numaraların listesidir
          if (!s.kapanacak.length) return b.click();
          $("#envsonuc").textContent = __('Listede olmayan {0} aktif cihaz hurdaya ayrılacak, {1} cihaz kalacak. Doğruysa “İçe aktar”a yeniden bas.', [s.kapanacak.length, s.toplam - s.kapanacak.length]) + " " + s.kapanacak.join(", ");
        }).catch(hata);
        return;
      }
      api("cihazlar/envanter", g.tam ? {...g, onay: b.kapanacak || []} : g)
        .then(async s => { bildir(__('Envanter: {0} eklendi, {1} güncellendi{2}.', [s.eklenen, s.guncellenen, s.hurdaya ? __(', {0} hurdaya ayrıldı', [s.hurdaya]) : ""])); if ($("#cno")) await CIZ.cihaz($("#cno").value);
          if (s.hatalar.length) $("#cgecmis").innerHTML = ('<div class="not uyari">' + s.hatalar.map(kac).join("<br>") + '</div>'); })
        .catch(hata);
      return;
    }
    const b = e.target.closest("[data-cno]"); if (b) return bak(b.dataset.cno);
  };
  $("#cno").onkeydown = e => { if (e.key === "Enter") bak($("#cno").value); };
  if (no) bak(no);
};
function ekBilgi(c) {
  const e = c.ek; if (!e && !c.yer) return "";
  const satir = [c.yer && [__('Yer'), c.yer], ...((e && e.cevaplar) || []).map(x => [x.soru, x.cevap]),
    e && e.etki && [__('İşin durumu'), e.etki], e && e.kapsam && [__('Etkilenen'), e.kapsam], e && e.sevkiyat && [__('Sevkiyat'), __('Bekleyen araç ya da yakın sevkiyat saati var')],
    e && e.ne_zaman && [__('Ne zamana'), e.ne_zaman]].filter(Boolean);
  return `<dl class="ek">${satir.map(([a, b]) => `<dt>${kac(a)}</dt><dd>${kac(b)}</dd>`).join("")}</dl>${e && e.oncelik_gerekce ? ('<p class="kucuk">' + __('Öncelik neden böyle: {0}', [kac(e.oncelik_gerekce)]) + '</p>') : ""}`;
}

/* ---------------------------------------------------------------- Ölçüler */
const dk = m => m == null ? "-" : m < 60 ? __('{0} dk', [m]) : m < 1440 ? __('{0} sa', [sy(Math.round(m / 6) / 10)]) : __('{0} gün', [sy(Math.round(m / 144) / 10)]);
const yukDokum = k => [k.uzerinde - k.islemde - k.bekliyor && __('{0} başlanmadı', [k.uzerinde - k.islemde - k.bekliyor]), k.islemde && __('{0} işlemde', [k.islemde]),
  k.bekliyor && __('{0} bilgi bekliyor', [k.bekliyor]), k.yuksek && __('{0} yüksek öncelik', [k.yuksek])].filter(Boolean).join(" · ");
const saatYas = s => s == null ? "-" : s < 24 ? __('{0} sa', [sy(Math.round(s))]) : __('{0} gün', [sy(Math.round(s / 2.4) / 10)]);
/* Yanlış yönlendirme: ekibe göre aktarım oranı, kayıp süre, BT müdüründe bekleyenler, kural önerileri */
function yonlendirmeKart(y, z) {
  if (!y) return "";
  return ('<details class="kart acilir" ' + (y.mudurde.length || y.kural_onerileri.length ? "open" : "") + '><summary><b>' + __('Yönlendirme') + '</b> <span class="kucuk">' + __('· {0} çağrı başka ekibe aktarıldı{1}{2}', [y.aktarilan, y.mudurde.length ? (' ' + __('· {0} müdür kararında', [y.mudurde.length])) : "", y.kural_onerileri.length ? (' ' + __('· {0} kural önerisi', [y.kural_onerileri.length])) : ""]) + '</span></summary>\n    <p class="kucuk">' + __('Atanan kişi "bu benim işim değil" deyip başka ekibe aktardıysa yönlendirme yanlıştı. Bu dönem {0} çağrı aktarıldı{1}; yanlış ekipte geçen {2} saat kimsenin hızına yazılmadı.', [y.aktarilan, y.oran != null ? ` (${yuzde(y.oran)})` : "", sy(z.yonlendirme_kaybi_saat)]) + '</p>\n    <ul class="liste">' + y.alanlar.map(a => ('<li><div class="govde"><b>' + kac(a.ad) + '</b> <span class="kucuk">' + __('· {0} çağrı · {1} başka ekibe aktarıldı', [a.acilan, a.aktarilan]) + '</span></div>' + (a.oran != null && a.oran >= 0.1 ? rozet("sari", yuzde(a.oran)) : `<span class="kucuk">${a.oran != null ? yuzde(a.oran) : "-"}</span>`) + '</li>')).join("") + '</ul>\n    ' + (y.mudurde.length ? ('<div class="not uyari">' + __('{0} çağrı {1} kararını bekliyor: {2}', [y.mudurde.length, kac(y.koordinator.ad), y.mudurde.map(c => `<a href="#detay/${kacHam(c.id)}" data-cagri="${kacHam(c.id)}">#${kac(c.id)}</a>`).join(", ")]) + '</div>') : "") + '\n    ' + y.kural_onerileri.map(k => ('<div class="not">' + __('{0}Kural önerisi.{1} {2}: “{3}” diyen çağrılar şu an', ['<b>', '</b>', kac(k.konu), kac(k.belirti)]) + ' <b>' + kac(k.su_an_ad) + '</b> ' + __('ekibine gidiyor; son 90 günde {0} kez{1}', [k.aktarilan, k.toplam ? (' ' + __('(aynı belirtili {0} çağrıdan, {1})', [k.toplam, yuzde(k.oran)])) : ""]) + ' <b>' + kac(k.onerilen_ad) + '</b> ' + __('ekibine aktarıldı.') + '\n      <p style="margin:.4rem 0 0"><button class="dugme kucuk" data-kural="1" data-kod="' + kacHam(k.kod) + '" data-belirti="' + kacHam(k.belirti) + '" data-kalan="' + kacHam(k.onerilen) + '">' + __('{0} ekibine çevir', [kac(k.onerilen_ad)]) + '</button>\n      <button class="dugme kucuk ikincil" data-kural="0" data-kod="' + kacHam(k.kod) + '" data-belirti="' + kacHam(k.belirti) + '" data-kalan="' + kacHam(k.onerilen) + '">' + __('Böyle kalsın') + '</button></p></div>')).join("") + '</details>');
}
/* Toplam süre nereye gitti: çalışma, vardiya beklemesi (kapsama boşluğu), bilgi bekleme, depo kapalı */
function sureNereye(z, konular) {
  const t = z.toplam_saat, top = Math.max(1, t.calisma + t.bekleme + t.bilgi + t.kapali);
  const parca = [["calisma", __('Çalışma'), __('çözenin vardiyasında')], ["bekleme", __('Vardiya beklemesi'), __('çözen vardiyada değilken')],
    ["bilgi", __('Bilgi bekleme'), __('top açanda')], ["kapali", __('Depo kapalı'), __('pazar')]];
  const en = [...konular].sort((a, b) => b.bekleme_saat - a.bekleme_saat)[0];
  const calismaPay = Math.round(t.calisma / top * 100), beklemePay = Math.round(t.bekleme / top * 100);
  return ('<details class="kart acilir"><summary><b>' + __('Süre nereye gitti') + '</b> <span class="kucuk">' + __('· %{0} çalışma, %{1} vardiya beklemesi', [calismaPay, beklemePay]) + '</span></summary>\n    <div class="yigin" role="img" aria-label="' + parca.map(([k, a]) => __('{0} {1} saat', [a, t[k]])).join(", ") + '">' + parca.filter(([k]) => t[k]).map(([k]) => `<span class="y-${k}" style="width:${(t[k] / top * 100).toFixed(1)}%"></span>`).join("") + '</div>\n    <ul class="lejant">' + parca.map(([k, a, n]) => ('<li><span class="nokta y-' + k + '"></span><b>' + a + '</b> ' + __('{0} sa', [t[k]]) + ' <span class="kucuk">· ' + n + '</span></li>')).join("") + '</ul>\n    <p class="kucuk">' + __('Vardiya beklemesi kişinin değil kapsamanın süresidir: çağrı, bilen birinin vardiyası gelene kadar bekledi. Kişi ölçüleri yalnız çalışma süresiyle hesaplanır.\n    {0}', [en && en.bekleme_saat >= 8 ? (__('En çok') + ' <b>' + kac(en.ad) + '</b> ' + __('bekledi ({0} saat). Bu, risk haritasındaki tek kişiye bağlılığın saatle ölçülmüş hâli.', [sy(en.bekleme_saat)]) + ' <button class="dugme kucuk ikincil" data-sayfa="plan">' + __('Eğitim planına bak') + '</button>') : ""]) + '</p></details>');
}
/* Öncelik hedefleri kullanıcıdan gelir; girilmeyen öncelikte hedef yoktur */
function hedefKart(z) {
  const h = z.hedefler || {}, a = z.hedef_asimi, var_ = Object.keys(h).length;
  return ('<details class="kart" ' + (var_ ? "open" : "") + '><summary><b>' + __('Öncelik hedefleri') + '</b> <span class="kucuk">· ' + (var_ ? __('bu dönem {0} çağrı çözüm hedefini, {1} çağrı tepki hedefini aştı; şu an {2} açık çağrı hedefi geçti', [a.cozum, a.tepki, a.acik]) : __('girilmedi')) + '</span></summary>\n    <p class="kucuk">' + __('Hedefler açanın gözünden ölçülür (çalışma + vardiya beklemesi; bilgi beklemesi ve pazar hariç). Sayıları sen gir; girilmeyen öncelikte hedef yok.') + '</p>\n    <div class="tablo-sar"><table><thead><tr><th>' + __('Öncelik') + '</th><th>' + __('İlk tepki (dk)') + '</th><th>' + __('Çözüm (saat)') + '</th><th></th></tr></thead><tbody>\n    ' + [3, 2, 1].map(o => ('<tr><td>' + ["", __('Düşük'), __('Orta'), __('Yüksek')][o] + '</td>\n      <td><input type="number" min="5" max="20160" id="ht' + o + '" value="' + (h[o] && h[o].tepki_dk ? h[o].tepki_dk : "") + '" style="max-width:6rem" aria-label="' + __a('İlk tepki hedefi, dakika') + '"></td>\n      <td><input type="number" min="0.5" step="0.5" max="336" id="hc' + o + '" value="' + (h[o] && h[o].cozum_dk ? h[o].cozum_dk / 60 : "") + '" style="max-width:6rem" aria-label="' + __a('Çözüm hedefi, saat') + '"></td>\n      <td><button class="dugme kucuk ikincil" data-hedef="' + o + '">' + __('Kaydet') + '</button></td></tr>')).join("") + '</tbody></table></div></details>');
}
let olcumTesis = "";
/* "Bu ekran ne diyor?" tek cümle: yöneticinin aradığı sonuç sayıların içinde kaybolmasın */
function olcumOzeti(o) {
  const z = o.ozet, t = z.toplam_saat, top = Math.max(1, t.calisma + t.bekleme + t.bilgi + t.kapali);
  const en = [...o.konular].sort((a, b) => b.bekleme_saat - a.bekleme_saat)[0];
  const yuk = o.kisiler.filter(k => k.yuk_fazla).map(k => k.ad.split(" ")[0]);
  const p = [__('Tipik çağrı açanı {0} bekletiyor', [dk(z.hizmet_ortanca_dk)])];
  if (t.bekleme / top >= 0.25) p.push(__('bütün çağrıların toplam süresinin {0} bilen birinin vardiyasını beklemekle geçiyor{1}', [yek(t.bekleme / top, "si"), en && en.bekleme_saat >= 8 ? (' ' + __('(en çok {0})', [en.ad])) : ""]));
  if (yuk.length) p.push(__('{0} üzerinde fazla iş var', [yuk.join(", ")]));
  if (o.yonlendirme && o.yonlendirme.mudurde.length) p.push(__('{0} çağrı müdür kararı bekliyor', [o.yonlendirme.mudurde.length]));
  if (o.yonlendirme && o.yonlendirme.kural_onerileri.length) p.push(__('{0} kural önerisi var', [o.yonlendirme.kural_onerileri.length]));
  return kac(p.join("; ") + ".");
}
CIZ.olcum = async (gun) => {
  gun = +gun || 30;
  const o = await api(`olcumler?gun=${gun}${olcumTesis ? "&lokasyon_id=" + olcumTesis : ""}`), z = o.ozet;
  const enCok = Math.max(1, ...o.haftalar.flatMap(h => [h.acilan, h.kapanan]));
  const cubuk = (n, r) => `<span class="cubuk ${r}" style="width:calc((100% - 5.5rem) * ${(n / enCok).toFixed(3)})"></span>`;
  $("#ana").innerHTML = ('<h2>' + __('Ölçüler') + '</h2>\n    <p class="alt">' + __('Çağrılar ne kadar sürede kapanıyor, kimin üzerinde ne var, ilk seferde çözülüyor mu. Depo 6 gün, 3 vardiya çalışır. Süreler ortanca (tipik çağrı) ve %90\'lık dilimle verilir.') + '</p>\n    <div class="donem">' + [7, 30, 90].map(g => ('<button class="dugme kucuk' + (g === gun ? "" : " ikincil") + '" data-sayfa="olcum" data-veri="' + g + '" aria-pressed="' + (g === gun) + '">' + __('{0} gün', [g]) + '</button>')).join("") + '\n      ' + ((T.lokasyonlar || []).length > 1 ? ('<label class="gizli-etiket" for="ot">' + __('Tesis') + '</label>' + tesisSec("ot", +olcumTesis || null, __('Bütün tesisler'))) : "") + '</div>\n    <p class="ozet-cumle">' + olcumOzeti(o) + '</p>\n    <div class="izgara">\n      <div class="olcu"><b>' + dk(z.hizmet_ortanca_dk) + '</b><span>' + __('Açanın beklediği, ortanca (%90: {0})', [dk(z.hizmet_p90_dk)]) + '</span></div>\n      <div class="olcu"><b>' + z.acik + '</b><span>' + __('Şu an açık · {0} bilgi bekliyor · {1} onay bekliyor', [z.bilgi_bekleniyor, z.onay_bekleyen]) + '</span></div>\n      <div class="olcu"><b>' + (z.ilk_seferde == null ? "-" : yuzde(z.ilk_seferde)) + '</b><span>' + __('İlk seferde çözülen ({0} yeniden açıldı)', [z.yeniden_acilan]) + '</span></div>\n      <div class="olcu"><b>' + z.acilan + ' / ' + z.kapanan + '</b><span>' + __('Açılan / kapanan') + '</span></div>\n    </div>\n    <details class="kart acilir"><summary><b>' + __('Diğer ölçüler') + '</b> <span class="kucuk">' + __('· çalışma süresi, ilk tepki, en eski çağrı, onay') + '</span></summary><div class="izgara">\n      <div class="olcu"><b>' + dk(z.ortanca_dk) + '</b><span>' + __('Çözenin çalıştığı, ortanca (%90: {0})', [dk(z.p90_dk)]) + '</span></div>\n      <div class="olcu"><b>' + dk(z.tepki_ortanca_dk) + '</b><span>' + __('İlk tepki, ortanca ({0} çağrıda ölçüldü)', [z.tepki_olculen]) + '</span></div>\n      <div class="olcu"><b>' + saatYas(z.en_eski_acik_saat) + '</b><span>' + __('En eski açık çağrının yaşı') + '</span></div>\n      <div class="olcu"><b>' + (z.onaylanan_pay == null ? "-" : yuzde(z.onaylanan_pay)) + '</b><span>' + __('Açanın "çözüldü" dediği') + '</span></div>\n    </div></details>\n    <div class="kart"><h3>' + __('Kimin üzerinde ne var') + '</h3>\n      <p class="kucuk">' + __('Ada göre sıralı; bu bir yarış tablosu değil. Amaç iş yükünü dengelemek ve yardıma ihtiyacı olanı görmek. {0}Konuya göre{1}: kişinin süresi o konunun tipik süresine bölünür (1,0 = konunun tipik süresi; 1,5 = %50 daha uzun). Ham süre karşılaştırılmaz, çünkü ERP çağrısı şifre çağrısından doğal olarak uzun sürer.', ['<b>', '</b>']) + '</p>\n      <div class="tablo-sar masaustu"><table><thead><tr><th>' + __('Kişi') + '</th><th class="sayi">' + __('Üzerinde') + '</th><th class="sayi">' + __('En eski') + '</th><th class="sayi">' + __('Kapattığı') + '</th><th class="sayi">' + __('İlk tepki') + '</th><th class="sayi">' + __('Ortanca') + '</th><th class="sayi">' + __('Konuya göre') + '</th><th class="sayi">' + __('Yeniden açılan') + '</th></tr></thead><tbody>\n      ' + o.kisiler.map(k => ('<tr><td>' + kac(k.ad) + ' <span class="kucuk">' + kac(VARDIYA[k.vardiya] || "") + '</span>' + (k.ayrildi ? " " + rozet("gri", __('Ayrıldı')) : "") + (k.yuk_fazla ? " " + rozet("sari", __('Yük fazla')) : "") + '</td>\n        <td class="sayi">' + k.uzerinde + (k.uzerinde ? `<div class="kucuk">${yukDokum(k)}</div>` : "") + '</td>\n        <td class="sayi">' + saatYas(k.en_eski_saat) + '</td><td class="sayi">' + k.kapattigi + '<div class="kucuk">' + __('{0} konu', [k.konu_sayisi]) + '</div></td>\n        <td class="sayi">' + dk(k.tepki_ortanca_dk) + '</td><td class="sayi">' + dk(k.ortanca_dk) + '</td><td class="sayi">' + (k.konuya_gore == null ? "-" : sy(Math.round(k.konuya_gore * 10) / 10) + "×") + '</td><td class="sayi">' + k.yeniden_acilan + '</td></tr>')).join("") + '</tbody></table></div>\n      ' + (z.otomatik ? '<p class="kucuk">' + __('Ayrıca {0} çağrı kişi atanmadan otomatik çözüldü.', [z.otomatik]) + '</p>' : "") + (() => { const kart = k => ('<li><div class="govde"><b>' + kac(k.ad) + '</b> <span class="kucuk">' + kac(VARDIYA[k.vardiya] || "") + '</span>' + (k.ayrildi ? " " + rozet("gri", __('Ayrıldı')) : "") + (k.yuk_fazla ? " " + rozet("sari", __('Yük fazla')) : "") + '\n        <div class="kucuk">' + __('Üzerinde') + ' <b>' + k.uzerinde + '</b>' + (k.uzerinde ? (' ' + __('({0}, en eskisi {1})', [yukDokum(k), saatYas(k.en_eski_saat)])) : "") + '</div>\n        <div class="kucuk">' + __('{0} kapattı · {1} konu · ilk tepki {2} · ortanca {3} · konuya göre {4}{5}', [k.kapattigi, k.konu_sayisi, dk(k.tepki_ortanca_dk), dk(k.ortanca_dk), k.konuya_gore == null ? "-" : sy(Math.round(k.konuya_gore * 10) / 10) + "×", k.yeniden_acilan ? ' ' + __('· {0} yeniden açıldı', [k.yeniden_acilan]) : ""]) + '</div></div></li>'), dolu = o.kisiler.filter(k => k.uzerinde), bos = o.kisiler.filter(k => !k.uzerinde);
        // Telefonda 14 kart oluyordu: önce üzerinde iş olanlar, ötekiler açılır bölümde
        return `<div class="mobil"><ul class="liste">${dolu.map(kart).join("")}</ul>${bos.length ? ('<details class="devam"><summary>' + __('{0} kişinin üzerinde açık iş yok', [bos.length]) + '</summary><ul class="liste">' + bos.map(kart).join("") + '</ul></details>') : ""}</div>`; })() + '\n      <p class="kucuk">' + __('Yük fazla: üzerinde en az 3 açık çağrı var ve ekip ortalamasının iki katı. Çağrıyı detay ekranından başkasına yönlendirebilirsin.') + '</p></div>\n    ' + ((o.tesisler || []).length > 1 ? ('<details class="kart acilir"><summary><b>' + __('Tesisler') + '</b> <span class="kucuk">' + __('· {0} tesiste yerinde tek kişi ya da kimse yok', [o.tesisler.filter(t => t.lokasyon_id && t.yerinde_kisi.length <= 1).length]) + '</span></summary><p class="kucuk">' + __('Cihaz ve ağ arızaları yerinde bakılır: tesiste bu işlere bakan kişi yoksa ya da tek kişiyse, o kişinin vardiyası dışında arıza uzaktan yönlendirilir.') + '</p>\n      <ul class="liste">' + o.tesisler.map(t => ('<li><div class="govde"><b>' + kac(t.ad) + '</b> <span class="kucuk">' + __('· {0} kapandı · açanın beklediği {1} · {2} açık', [t.kapanan, dk(t.ortanca_hizmet_dk), t.acik]) + '</span>\n        ' + (t.lokasyon_id ? '<div class="kucuk">' + __('Yerinde cihaz/ağ işine bakan: {0}', [t.yerinde_kisi.length ? t.yerinde_kisi.map(k => kac(k.ad) + " (" + kac(VARDIYA[k.vardiya] || k.vardiya) + ")").join(", ") : __('kimse yok')]) + '</div>' : "") + '</div>\n        ' + (t.lokasyon_id && t.yerinde_kisi.length <= 1 ? rozet("sari", t.yerinde_kisi.length ? __('Tek kişi') : __('Yerinde kimse yok')) : "") + '</li>')).join("") + '</ul></details>') : "") + '\n    ' + yonlendirmeKart(o.yonlendirme, z) + '\n    ' + sureNereye(z, o.konular) + '\n    ' + hedefKart(z) + '\n    <details class="kart acilir"><summary><b>' + __('Haftalık akış') + '</b> <span class="kucuk">' + __('· açılan ve kapanan, son 8 hafta') + '</span></summary><p class="kucuk">' + __('Açılan kapanandan sürekli fazlaysa iş birikiyor.') + '</p>\n      <div class="akis">' + o.haftalar.map(h => ('<div class="akis-satir"><span class="kucuk">' + kac(tarihKisa(h.bitis)) + '</span><div>' + cubuk(h.acilan, "acilan") + '<span class="kucuk">' + __('{0} açıldı', [h.acilan]) + '</span></div><div>' + cubuk(h.kapanan, "kapanan") + '<span class="kucuk">' + __('{0} kapandı', [h.kapanan]) + '</span></div></div>')).join("") + '</div></details>\n    <details class="kart acilir"><summary><b>' + __('Konulara göre') + '</b> <span class="kucuk">' + __('· süre, vardiya beklemesi, açık') + '</span></summary><div class="tablo-sar"><table><thead><tr><th>' + __('Konu') + '</th><th class="sayi">' + __('Kapanan') + '</th><th class="sayi">' + __('Ortanca') + '</th><th class="sayi">' + yuzde(0.9) + '</th><th class="sayi">' + __('Vardiya beklemesi') + '</th><th class="sayi">' + __('Açık') + '</th></tr></thead><tbody>\n      ' + o.konular.map(k => `<tr><td>${kac(k.ad)}</td><td class="sayi">${k.kapanan}</td><td class="sayi">${dk(k.ortanca_dk)}</td><td class="sayi">${dk(k.p90_dk)}</td><td class="sayi">${k.bekleme_saat ? __('{0} sa', [sy(k.bekleme_saat)]) : "-"}</td><td class="sayi">${k.acik}</td></tr>`).join("") + '</tbody></table></div></details>');
  if ($("#ot")) $("#ot").onchange = e => { olcumTesis = e.target.value; CIZ.olcum(gun); };
  $("#ana").onclick = async e => {
    const kr = e.target.closest("[data-kural]");
    if (kr) {
      await api("kural-onerileri", {kod: kr.dataset.kod, belirti: kr.dataset.belirti, alan: kr.dataset.kalan, onay: kr.dataset.kural === "1"});
      bildir(kr.dataset.kural === "1" ? __('Kural değişti; bundan sonra bu belirti yeni ekibe gider.') : __('Kural aynı kaldı; bu öneri bir daha gösterilmez.'));
      return CIZ.olcum(gun);
    }
    const h = e.target.closest("[data-hedef]"); if (!h) return;
    const o = +h.dataset.hedef;
    try {
      const t = sayiOku("#ht" + o, 5, 20160, {tam: true, bos: null}), c = sayiOku("#hc" + o, 0.1, 336, {bos: null});
      await api("olcumler/hedef", {aciliyet: o, tepki_dk: t, cozum_dk: c ? Math.round(c * 60) : null});
      bildir(t || c ? __('Hedef kaydedildi.') : __('Hedef kaldırıldı.')); CIZ.olcum(gun);
    } catch (err) { if (err instanceof Eskidi) return; bildir(err.message); }
  };
};

/* ---------------------------------------------------------------- Kuyruk */
const kuyrukSuzgec = {};
CIZ.kuyruk = async () => {
  const talep = KIM.rol === "talep";
  $("#ana").innerHTML = ('\n  <h2>' + __('Çağrı kuyruğu') + '</h2>\n  <p class="alt">' + __('Önce yüksek öncelik, aynı öncelikte en eski; açandan cevap bekleyenler sonda. Çözülüp açanın onayını bekleyenler bu listede değildir: Durum süzgecinden “Çözüldü, onay bekleniyor”u seç. Bir çağrıya dokununca kime gittiğini, nedenini ve bu sorunun daha önce nasıl çözüldüğünü görürsün.') + '\n    <button class="dugme kucuk ikincil" data-sayfa="cihaz">' + __('Cihaz geçmişi') + '</button></p>\n  <div class="kart"><div class="sira">\n    <div><label for="fd">' + __('Durum') + '</label><select id="fd"><option value="acik">' + __('Açık (hepsi)') + '</option><option value="atandi">' + __('Atandı, başlanmadı') + '</option><option value="islemde">' + __('İşlemde') + '</option>\n      <option value="bilgi_bekleniyor">' + __('Bilgi bekleniyor') + '</option><option value="cozuldu">' + __('Çözüldü, onay bekleniyor') + '</option><option value="kapali">' + __('Kapalı (son 50)') + '</option></select></div>\n    ' + ((T.lokasyonlar || []).length > 1 ? ('<div><label for="fl">' + __('Tesis') + '</label>' + tesisSec("fl", null, __('Hepsi')) + '</div>') : "") + '\n    <div><label for="fb">' + __('Birim') + '</label><select id="fb"><option value="">' + __('Hepsi') + '</option>' + T.birimler.filter(b => T.usta_birimleri.includes(b.ad)).map(b => `<option value="${kacHam(b.id)}">${kac(b.ad)}</option>`).join("") + '</select></div>\n  </div><div id="kl"></div></div>');
  if (talep) {
    // Çağrı açan yalnız kendi çağrılarını görür: başlık, açıklama ve süzgeç ona göre
    $("#ana h2").textContent = __('Çağrılarım');
    $("#ana .alt").innerHTML = __('Açtığın çağrılar: kimde olduğu ve ne durumda olduğu. Senden cevap bekleyen bir soru varsa çağrıyı aç.') +
      ' <button class="dugme kucuk" data-sayfa="cagri">' + __('Çağrı aç') + '</button>';
    $("#fb").closest("div").remove();
    $("#fd").insertAdjacentHTML("afterbegin", '<option value="hepsi">' + __('Hepsi') + '</option>');
    if (!kuyrukSuzgec.fd) $("#fd").value = "hepsi";
    if (KIM.bolum_sefi) {
      // Bölüm şefi: bölümünün çalışanlarının yazılım ve yetki talepleri onayını burada verir (18 Aralık 2026)
      $("#ana .alt").insertAdjacentHTML("afterend", '<div class="kart" id="onaylar"><h3>' + __('Onayını bekleyen talepler') + '</h3><div id="onayliste"></div></div>');
      const on = await api("onaylarim");
      $("#onayliste").innerHTML = on.length ? on.map(m => '<div class="kucuk" style="margin-top:.5rem">' + __('Çağrı #{0}', [kac(m.cagri_id)]) + '</div>' + mesajKart(m)).join("")
        : '<p class="kucuk">' + __('{0} bölümünden onay bekleyen yazılım ya da yetki talebi yok.', [kac(KIM.acan_birim || "-")]) + '</p>';
    }
  } else if (KIM.rol === "yonetici") {
    // Sistem yöneticisi yalnız iki durumda onay verir (18 Aralık 2026): şefin kendi talebi, şefi olmayan bölüm
    const on = await api("onaylarim");
    if (on.length) {
      $("#ana .alt").insertAdjacentHTML("afterend", '<div class="kart" id="onaylar"><h3>' + __('Yönetici onayı bekleyen talepler') + '</h3><p class="kucuk">' + __('Yazılım ve yetki taleplerini bölüm şefi onaylar. Bu talepler sana düştü: talebi bölüm şefi kendisi açtı ya da bölümde şef hesabı yok.') + '</p><div id="onayliste"></div></div>');
      $("#onayliste").innerHTML = on.map(m => '<div class="kucuk" style="margin-top:.5rem">' + __('Çağrı #{0}', [kac(m.cagri_id)]) + ' · ' + rozet("sari", m.onaylayan.durum === "sef_kendi" ? __('Bölüm şefinin kendi talebi') : __('Bölümde şef hesabı yok')) + '</div>' + mesajKart(m)).join("");
    }
  } else {
    $("#ana h2").textContent = __('Ekibimin kuyruğu');
    $("#fb").closest("div").remove();
  }
  async function yukle() {
    const l = await api(`cagri?durum=${$("#fd").value}${$("#fb") && $("#fb").value ? "&birim_id=" + $("#fb").value : ""}${$("#fl") && $("#fl").value ? "&lokasyon_id=" + $("#fl").value : ""}`);
    $("#kl").innerHTML = l.length ? `<ul class="liste">${l.map(c => `<li>
      ${rozet(c.aciliyet === 3 ? "kirmizi" : c.aciliyet === 2 ? "sari" : "gri", ["", __('Düşük'), __('Orta'), __('Yüksek')][c.aciliyet])}
      <div class="govde"><a href="#detay/${kacHam(c.id)}" data-cagri="${kacHam(c.id)}">#${c.id} <span translate="no">${kacHam(c.metin)}</span></a> ${c.asama !== "kapali" ? asamaRozet(c.asama) : ""}
      <div class="kucuk">${kac(c.kategori)}${c.lokasyon && (T.lokasyonlar || []).length > 1 ? " · " + kac(c.lokasyon.split(" ")[0]) : ""}${c.yer ? " · " + kac(c.yer) : ""} · ${c.durum === "acik" ? __('Atanan: {0}', [kac(c.atanan || "-")]) : __('Çözen: {0} · {1} dk{2}', [kac(c.cozen || "-"), c.sure_dk, c.cozum_notu ? " · " + __("notlu") : ""])} · ${tarih(c.acilis)}</div></div></li>`).join("")}</ul>`
      : ('<p class="kucuk">' + __('Bu süzgeçte çağrı yok.') + '</p>');
  }
  for (const id of ["fd", "fl", "fb"]) {   // süzgeç, çağrıya girip dönünce kaldığı yerden sürer
    const el = $("#" + id); if (!el) continue;
    if (kuyrukSuzgec[id] && [...el.options].some(o => o.value === kuyrukSuzgec[id])) el.value = kuyrukSuzgec[id];
    el.onchange = () => { kuyrukSuzgec[id] = el.value; yukle(); };
  }
  yukle();
};

/* Bugün izinli ya da raporlu mu (lider ve yönetici tanımlarında gelir): elle atamada uyarı ve gerekçe ister (18 Aralık) */
function izinliBugun(id) {
  const t = (T.izinli_bugun || {})[String(id)];
  return t ? (t === "rapor" ? __('bugün raporlu') : __('bugün izinli')) : "";
}
/* "Bu benim işim değil": doğru ekibe ileri; ikinci aktarım ya da "bilmiyorum" BT müdürüne (top oynatma kuralı) */
function aktarKart(c) {
  if (c.mudurde) {
    return ('<div class="kart"><h3>' + __('{0} kararı', [kac(c.koordinator.rol)]) + '</h3>\n      <p class="kucuk">' + __('Bu çağrı {0}; ekipler arasında gidip gelmesin diye kararı {1} verir. Seçtiği kişiye gider; bu karar yeni bir aktarım sayılmaz.', [c.aktarim_sayisi > 1 ? __('{0} kez aktarıldı', [c.aktarim_sayisi]) : __('aktarıldı ve doğru ekip bilinmiyordu'), kac(c.koordinator.ad)]) + '</p>\n      <div class="sira"><div><label for="mudurkisi">' + __('Kime verilsin?') + '</label><select id="mudurkisi">' + T.kisiler.filter(k => T.usta_birimleri.includes(k.birim) && k.rol !== c.koordinator.rol).map(k => `<option value="${kacHam(k.id)}"${izinliBugun(k.id) ? ' data-izinli="1"' : ""}>${kac(k.ad)} · ${kac(k.rol)} · ${kac(VARDIYA[k.vardiya] || "")}${izinliBugun(k.id) ? " · " + izinliBugun(k.id) : ""}</option>`).join("") + '</select></div>\n      <div style="flex:0 0 auto;align-self:flex-end"><button class="dugme" id="mudurbtn">' + __('Ver') + '</button></div></div>\n      <div id="mudurizin" hidden><div class="not uyari">' + __('Seçtiğin kişi bugün izinli. Yine de verebilirsin; neden ona verdiğini yaz, çağrının geçmişine girer.') + '</div><label for="mudurgerekce">' + __('Gerekçe') + '</label><input id="mudurgerekce" maxlength="200" placeholder="' + __a('Örn. bu sistemi yalnız o biliyor, telefonla bakacak') + '"></div></div>');
  }
  const alanAd = a => ((T.alanlar || []).find(x => x.kod === a) || {}).ad || a || "-";
  return ('<div class="kart"><h3>' + __('Bu benim işim değil') + '</h3>\n    <p class="kucuk">' + __('Çağrı şu an') + ' <b>' + kac(alanAd(c.alan)) + '</b> ' + __('ekibinde. Aktarırsan doğru ekipte vardiyadaki en uygun kişiye gider; sana ya da açana dönmez.\n    {0}\n    {1}', [c.aktarim_sayisi ? (' <b>' + __('Bu çağrı daha önce aktarıldı: bir daha aktarılırsa {0} karar verir.', [kac(c.koordinator ? c.koordinator.ad + " (" + c.koordinator.rol + ")" : __('BT müdürü'))]) + '</b>') : "", c.acan_kisi ? __('Bilgi eksikse aktarma; yukarıdan açana soru sor.') : ""]) + '</p>\n    <div class="sira"><div><label for="aktarneden">' + __('Neden?') + '</label><select id="aktarneden"><option value="yanlis_ekip">' + __('Yanlış ekip') + '</option><option value="yanlis_konu">' + __('Yanlış konu') + '</option></select></div>\n      <div id="aktarekip"><label for="aktaralan">' + __('Doğru ekip') + '</label><select id="aktaralan">' + (T.alanlar || []).filter(a => a.kod !== c.alan).map(a => `<option value="${kacHam(a.kod)}">${kac(a.ad)}</option>`).join("") + '<option value="bilmiyorum">' + __('Bilmiyorum (BT müdürüne)') + '</option></select></div>\n      <div id="aktarkonu" hidden><label for="aktarkat">' + __('Doğru konu') + '</label><select id="aktarkat">' + T.kategoriler.filter(k => k.id !== c.kategori_id).map(k => `<option value="${kacHam(k.id)}">${kac(k.ad)}</option>`).join("") + '</select></div></div>\n    <label for="aktaracik">' + __('Not') + ' <span class="kucuk">' + __('(isteğe bağlı; ör. "uygulama sağlam, pil şişmiş")') + '</span></label><input id="aktaracik" maxlength="200">\n    <p class="kucuk">' + __('Düzeltilen konu ve ekip modelin öğrenme verisine girer; aynı belirti sık aktarılıyorsa sistem kural değişikliği önerir.') + '</p>\n    <p><button class="dugme ikincil" id="aktarbtn">' + __('Aktar') + '</button></p></div>');
}
/* Çağrının neresinde olduğumuz ve sıradaki adım: kim ne bekliyor */
function durumKart(c) {
  const sira = ["atandi", "islemde", "cozuldu", "kapali"];
  const i = c.asama === "bilgi_bekleniyor" ? 1 : Math.max(0, sira.indexOf(c.asama));
  const adim = `<ol class="asama">${[__('Atandı'), c.asama === "bilgi_bekleniyor" ? __('Bilgi bekleniyor') : __('İşlemde'), __('Çözüldü'), __('Kapalı')].map((a, j) =>
    `<li class="${j < i ? "gecti" : j === i ? "simdi" : ""}">${a}</li>`).join("")}</ol>`;
  const acan = c.acan_kisi ? kac(c.acan_kisi) : __('açan kişi');
  const metin = {
    acik: __('Henüz kimseye atanmadı.'),
    atandi: __('{0} henüz başlamadı.', [kac(c.atanan || __('Atanan kişi'))]),
    islemde: __('{0} üzerinde çalışıyor.', [kac(c.atanan || __('Atanan kişi'))]),
    bilgi_bekleniyor: __('{0} kişisinden cevap bekleniyor (Teams). Cevap gelince çağrı kendiliğinden İşlemde\'ye döner.', [acan]),
    cozuldu: __('Çözüldü; {0} onaylarsa kapanır, “devam ediyor” derse yeniden açılır. 3 gün cevap gelmezse kendiliğinden kapanır.', [acan]),
    kapali: c.teyit === 1 ? __('Açan kişi çözüldüğünü onayladı.') : __('Kapandı.'),
  }[c.asama] || "";
  const acik = c.durum === "acik";
  return `<div class="kart">${adim}<p class="kucuk" style="margin-top:.4rem">${metin}</p>
    ${c.asama === "atandi" && islemYetkisi(c) ? ('<p><button class="dugme kucuk" id="isleme">' + __('İşleme al') + '</button></p>') : ""}
    ${acik && islemYetkisi(c) && c.acan_kisi && c.asama !== "bilgi_bekleniyor" ? ('<details><summary class="kucuk">' + __('{0}Açana soru sor{1} · durum “Bilgi bekleniyor” olur', ['<b>', '</b>']) + '</summary>\n      <label for="soru">' + __('Soru') + '</label><input id="soru" maxlength="300" placeholder="' + __a('örn. Hata ekranının fotoğrafını gönderebilir misiniz?') + '">\n      <p><button class="dugme kucuk ikincil" id="sorgonder">' + __('Teams\'ten gönder') + '</button></p></details>') : ""}</div>`;
}
const detayTaslak = {};
/* Çağrı açanın kendi çağrısı: durum, kimde, geçmiş ve ona gelen sorular. Yönlendirme ve çözüm ayrıntısı ekibin işi. */
function talepDetay(c) {
  const sira = ["atandi", "islemde", "cozuldu", "kapali"], i = c.asama === "bilgi_bekleniyor" ? 1 : Math.max(0, sira.indexOf(c.asama));
  const adim = `<ol class="asama">${[__('Atandı'), c.asama === "bilgi_bekleniyor" ? __('Senden bilgi bekleniyor') : __('İşlemde'), __('Çözüldü'), __('Kapalı')].map((a, j) =>
    `<li class="${j < i ? "gecti" : j === i ? "simdi" : ""}">${a}</li>`).join("")}</ol>`;
  const bekleyen = (c.mesajlar || []).filter(m => m.cevap == null && m.tur !== "bilgi" && !m.gecersiz);
  $("#ana").innerHTML = '<p><button class="dugme kucuk ikincil" data-sayfa="kuyruk">' + __('← Çağrılarım') + '</button></p>' +
    '<h2>' + __('Çağrı #{0} {1}', [c.id, asamaRozet(c.asama)]) + '</h2>' +
    (bekleyen.length ? '<div class="kart"><h3>' + __('Senden cevap bekleniyor') + '</h3>' + bekleyen.map(mesajKart).join("") + '</div>' : "") +
    '<div class="kart">' + adim + '<p><span translate="no">' + kacHam(c.metin) + '</span></p><p>' + rozet("mavi", c.kategori) + ' ' + rozet("gri", c.birim) +
    '</p><p><b>' + (c.durum === "acik" ? __('Kimde') : __('Çözen')) + ':</b> ' + kac((c.durum === "acik" ? c.atanan : c.cozen) || "-") +
    ' <span class="kucuk">· ' + __('Açıldı: {0}', [tarih(c.acilis)]) + (c.kapanis ? ' · ' + __('Kapandı: {0}', [tarih(c.kapanis)]) : "") + '</span></p>' +
    (c.cozum_notu ? '<h3>' + __('Nasıl çözüldü') + '</h3>' + adimlar(c.cozum_notu) : "") +
    '<h3 style="margin-top:.7rem">' + __('Geçmiş') + '</h3><ul class="liste">' + (c.olaylar || []).map(o => `<li><span class="kucuk" style="min-width:5.5rem">${tarih(o.zaman)}</span><div class="govde">${kac(o.tur === "acildi" ? __('Açıldı') : o.tur === "kapandi" ? __('Kapandı') : o.tur === "atandi" ? __('Atandı') : o.tur)}${o.kisi ? ": " + kac(o.kisi) : ""}</div></li>`).join("") + '</ul></div>';
}
/* Bu çağrıda işlem yapabilir mi? Uzman yalnız kendine atananda, lider ekibinde, yönetici her yerde (sunucu da denetler). */
function islemYetkisi(c) {
  if (KIM.rol === "yonetici") return true;
  if (KIM.rol === "uzman") return !!KIM.kisi_id && c.atanan_kisi_id === KIM.kisi_id;
  return KIM.rol === "lider" && ((T.birimler.find(b => b.id === KIM.ekip) || {}).ad === c.birim || c.atanan_kisi_id === KIM.kisi_id);
}
CIZ.detay = async (id) => {
  const c = await api("cagri/" + id);
  if (KIM.rol === "talep") { talepDetay(c); return; }
  const acik = c.durum === "acik", islem = acik && islemYetkisi(c);
  $("#ana").innerHTML = ('\n  <p><button class="dugme kucuk ikincil" data-sayfa="kuyruk">' + __('← Kuyruk') + '</button></p>\n  <h2>' + __('Çağrı #{0} {1}', [c.id, asamaRozet(c.asama)]) + '</h2>\n  ' + durumKart(c) + '\n  <div class="iki genis">\n    <div>\n      <div class="kart"><p><span translate="no">' + kacHam(c.metin) + '</span></p>\n        <p>' + rozet("mavi", c.kategori) + ' ' + rozet("gri", c.birim) + ' ' + oncelikRozet(c) + (c.lokasyon ? " " + rozet("gri", c.lokasyon) : "") + ' <span class="kucuk">' + __('Açan: {0}{1}{2}', [kac(c.acan_birim), c.vardiya ? ' ' + __('· {0} vardiyası', [VARDIYA[c.vardiya]]) : "", c.guven != null ? ' ' + __('· konu olasılığı {0}', [yuzde(c.guven)]) : ""]) + '</span></p>\n        ' + ekBilgi(c) + (c.cihaz ? ('<p class="kucuk">' + __('Cihaz:') + ' <b>' + kac(c.cihaz) + '</b>' + (c.cihaz_gecmisi && c.cihaz_gecmisi.son_30_gun > 1 ? " · " + rozet(c.cihaz_gecmisi.tekrarlayan ? "sari" : "gri", __('30 günde {0} çağrı', [c.cihaz_gecmisi.son_30_gun])) : "") + '</p>') : "") + '\n        <p><b>' + (acik ? __('Atanan') : __('Çözen')) + ':</b> ' + kac((acik ? c.atanan : c.cozen) || (c.otomatik ? __('Otomasyon') : "-")) + (c.sure_dk ? (' ' + __('· {0} dk', [c.sure_dk])) : "") + (c.acan_kisi ? (' <span class="kucuk">' + __('· Açan: {0}', [kac(c.acan_kisi)]) + '</span>') : "") + (c.teyit === 1 ? " " + rozet("yesil", __('Açan kişi teyit etti')) : c.teyit === 0 ? " " + rozet("kirmizi", __('Açan kişi çözülmedi dedi')) : "") + '</p>\n        ' + (c.cozum_notu ? ('<h3 style="margin-top:.6rem">' + __('Nasıl çözüldü') + '</h3>' + adimlar(c.cozum_notu)) : "") + '\n        <h3 style="margin-top:.7rem">' + __('Geçmiş') + '</h3>\n        <ul class="liste">' + c.olaylar.map(o => `<li><span class="kucuk" style="min-width:5.5rem">${tarih(o.zaman)}</span><div class="govde">${{acildi: __('Açıldı'), atandi: __('Atandı'), yeniden_atandi: __('Yeniden atandı'), kapandi: __('Kapandı'), durum: __('Durum'), yeniden_acildi: __('Yeniden açıldı'), aktarildi: __('Aktarıldı'), sistem: __('Sistem'), mudur_karari: __('Müdür kararı'), onay: __('Onay'), otomasyon: __('Otomasyon')}[o.tur] || o.tur}${o.kisi ? ": " + kac(o.kisi) : ""}${o.aciklama ? `<div class="kucuk">${kac(o.aciklama)}</div>` : ""}</div></li>`).join("") + '</ul>\n      </div>\n      ' + (islem ? aktarKart(c) + '\n      <div class="kart"><h3>' + __('Çağrıyı kapat') + '</h3>\n        <label for="ka">' + __('Nasıl çözdün? (her satıra bir adım)') + '</label><textarea id="ka" maxlength="2000" placeholder="' + __a('Örn. Kilitli dalgayı iptal ettim&#10;Siparişleri yeni dalgada serbest bıraktım') + '"></textarea>\n        <p class="kucuk">' + __('Yazdığın adımlar bir sonraki benzer çağrıda “geçmişte nasıl çözüldü” bölümünde çıkar. Model her kapanan çağrıyla yeniden eğitilir.') + '</p>\n        <div class="sira"><div><label for="ks">' + __('Süre (dk)') + '</label><input id="ks" type="number" min="1" value="' + Math.max(5, Math.round((Date.now() - new Date(c.acilis)) / 60000) % 240 || 20) + '"></div></div>\n        <label style="display:flex;gap:.5rem;align-items:center;color:inherit;font-size:.9rem;margin-top:.7rem"><input type="checkbox" id="kk" style="width:auto"> ' + __('Bunu konunun yazılı çözüm kartı yap') + '</label>\n        <div id="kalan" class="gizli"><label for="kb">' + __('Kart başlığı') + '</label><input id="kb" maxlength="120"><label for="kn">' + __('Kök neden') + '</label><input id="kn" maxlength="300"></div>\n        <p style="margin-top:.7rem"><button class="dugme" id="kp">' + __('Kapat') + '</button></p></div>' : "") + '\n    </div>\n    <div>' + (c.toplu_olay ? ('<div class="kart"><h3>' + __('Toplu arıza #{0}', [c.toplu_olay.olay_id]) + '</h3><p class="kucuk">' + __('Bu çağrı aynı sorunu bildiren diğerleriyle birleşti. Biri kapanınca ötekiler de kapanır; başka cihaz numarası taşıyan çağrı açık kalır, cihazı denenip ayrıca kapatılır.') + '</p>\n        <ul class="liste">' + c.toplu_olay.cagrilar.map(x => `<li>${rozet(x.durum === "acik" ? "sari" : "yesil", x.durum === "acik" ? __('Açık') : __('Kapalı'))}<div class="govde"><a href="#detay/${kacHam(x.id)}" data-cagri="${kacHam(x.id)}">#${x.id}</a> <span translate="no">${kacHam(x.metin)}</span><div class="kucuk">${kac(x.acan_kisi || "")}</div></div></li>`).join("") + '</ul></div>') : "") + '\n      ' + (c.cihaz_gecmisi && c.cihaz_gecmisi.cagrilar.length ? cihazKart(c.cihaz_gecmisi, __('Bu cihazın geçmişi: {0}', [c.cihaz])) : "") + '\n      ' + otoKart(c.otomasyon) + '\n      ' + (c.mesajlar.length ? ('<div class="kart"><h3>' + __('Teams mesajları') + '</h3>' + c.mesajlar.map(mesajKart).join("") + '</div>') : "") + '\n      ' + yolKart(c.yol) + '\n      ' + (c.yol.cagrilar.length ? ('<div class="kart"><h3>' + __('En benzer çağrılar') + '</h3><ul class="liste">' + c.yol.cagrilar.map(b => ('<li><div class="govde">' + (b.baska_ekip ? baskaEkip(b.cozum_notu) : '<span translate="no">' + kacHam(b.metin) + '</span>') + '<div class="kucuk">' + __('{0} · {1} dk · benzerlik {2}{3}', [b.baska_ekip ? __('Başka ekibin çağrısı') : kac(b.cozen || "-"), b.sure_dk, yuzde(b.benzerlik), b.cozum_notu ? "" : (' ' + __('· not yok'))]) + '</div></div></li>')).join("") + '</ul></div>') : "") + '\n    </div>\n  </div>');
  if (!islem) { delete detayTaslak[id]; notYaz(id, null); return; }
  // "İşleme al" ya da "soru sor" ekranı yeniden çizer: yazılmış çözüm notu silinmesin
  const dt = detayTaslak[id] ||= notlarAl()[id] || {};
  for (const k of ["ka", "ks", "kb", "kn"]) if (dt[k] != null) $("#" + k).value = dt[k];
  if (dt.kk) { $("#kk").checked = true; $("#kalan").classList.remove("gizli"); }
  $("#ana").oninput = e => { if (["ka", "ks", "kb", "kn"].includes(e.target.id)) dt[e.target.id] = e.target.value; if (e.target.id === "kk") dt.kk = e.target.checked; notYaz(id, dt); };
  if ($("#kk")) $("#kk").onchange = e => $("#kalan").classList.toggle("gizli", !e.target.checked);
  const an = $("#aktarneden"); if (an) an.onchange = () => { $("#aktarekip").hidden = an.value !== "yanlis_ekip"; $("#aktarkonu").hidden = an.value !== "yanlis_konu"; };
  const ab = $("#aktarbtn"); if (ab) ab.onclick = async () => {
    const n = an.value;
    try {
      const r = await api(`cagri/${id}/aktar`, {neden: n, alan: n === "yanlis_ekip" ? $("#aktaralan").value : null,
        kategori_id: n === "yanlis_konu" ? +$("#aktarkat").value : null, aciklama: $("#aktaracik").value || null});
      bildir(r.mudurde ? __('Çağrı {0} kararına gitti.', [r.koordinator.ad]) : __('Çağrı {0} kişisine aktarıldı.', [r.atanan])); git("detay", id);
    } catch (err) { if (err instanceof Eskidi) return; bildir(err.message); }
  };
  const mk = $("#mudurkisi"), izinGoster = () => { if (mk) $("#mudurizin").hidden = !(mk.selectedOptions[0] || {dataset: {}}).dataset.izinli; };
  if (mk) { mk.onchange = izinGoster; izinGoster(); }
  const mb = $("#mudurbtn"); if (mb) mb.onclick = async () => {
    const izinli = !$("#mudurizin").hidden, gerekce = $("#mudurgerekce").value.trim();
    if (izinli && gerekce.length < 3) { $("#mudurgerekce").setAttribute("aria-invalid", "true"); $("#mudurgerekce").focus(); bildir(__('Kişi bugün izinli: gerekçe yaz.')); return; }
    try { const r = await api(`cagri/${id}/mudur-karari`, {kisi_id: +mk.value, gerekce: izinli ? gerekce : null}); bildir(__('Karar verildi: {0}.', [r.atanan])); git("detay", id); }
    catch (err) { if (err instanceof Eskidi) return; bildir(err.message); }
  };
  const ia = $("#isleme"); if (ia) ia.onclick = async () => { await api(`cagri/${id}/isleme-al`, {}); bildir(__('Çağrı işleme alındı.')); git("detay", id); };
  const ss = $("#sorgonder"); if (ss) ss.onclick = async () => {
    try { await api(`cagri/${id}/soru`, {soru: $("#soru").value}); bildir(__('Soru Teams\'ten gönderildi; cevap gelince çağrı İşlemde\'ye döner.')); git("detay", id); }
    catch (e) { if (e instanceof Eskidi) return; bildir(e.message); }
  };
  $("#kp").onclick = async () => {
    let sureDk;
    try { sureDk = sayiOku("#ks", 1, 10000, {tam: true}); } catch (e) { if (e instanceof GirdiHatasi) return; throw e; }
    const notu = notAnahtari();
    const r = await api(`cagri/${id}/kapat`, {sure_dk: sureDk, cozum_notu: $("#ka").value || null, karta_donustur: $("#kk").checked, baslik: $("#kb").value || null, kok_neden: $("#kn").value || null},
      {kaydedildi: () => { delete detayTaslak[id]; notYaz(id, null, notu); }});
    bildir((r.asama === "cozuldu" ? __('Çağrı çözüldü; açanın onayı bekleniyor.') : __('Çağrı kapandı.')) + " " + ($("#ka").value.trim() ? __('Çözüm yolu öğrenildi.') : __('Not yazılmadığı için çözüm yolu öğrenilmedi.'))); git("detay", id);
  };
};

/* ---------------------------------------------------------------- Otomasyon */
const SENARYO = {
  kurulum_eksik: [__('Kurulum, eksik bilgiyle'), __('BarTender isteniyor ama cihaz yazılmamış. Cihaz Teams’ten sorulur; lisanslı olduğu için yönetici onayı istenir.')],
  kurulum_hizli: [__('Kurulum, onaysız'), __('Power BI ücretsiz ve onay gerektirmiyor: kontroller geçer, kurulum hemen yapılır.')],
  kurulum_lisanssiz: [__('Lisans yok'), __('Acrobat’ın boş lisansı yok: otomasyon durur, çağrıyı insana devreder.')],
  kurulum_katalog_disi: [__('Katalog dışı yazılım'), __('AutoCAD onaylı katalogda yok: satın alma gerekir, insana kalır.')],
  yetki: [__('Yetki talebi'), __('Rol katalogdan bulunur, gerekçe sorulur, yönetici onaylar ya da reddeder.')],
  sifre: [__('Hesap kilidi'), __('Kimlik sicil numarasıyla doğrulanır; yanlış cevapta güvenlik gereği insana kalır.')],
  yazici: [__('Yazıcı: bilinen çözümü dene'), __('Kuyruğu temizle → sürücüyü yükle → yeniden başlat; her adımdan sonra test etiketi.')],
  rapor: [__('Rapor gelmedi'), __('Yükleme işi yeniden başlatılır, küp kontrol edilir, abonelik yeniden gönderilir.')],
  terminal: [__('Terminal ağa bağlanmıyor'), __('Ağ profili yeniden gönderilir, gerekirse cihaz uzaktan yeniden başlatılır.')],
  toplu: [__('Toplu arıza'), __('Üç kişi aynı anda B koridorunda Wi-Fi sorunu bildirir; çağrılar tek olayda birleşir.')],
  bozulma: [__('Otomasyon bozuldu'), __('Yazdırma sunucusu güncellendi, yazıcı otomatik çözümünün adımları artık pek tutmuyor. Sekiz çağrı gelir; başarı düşünce otomatik çözüm kendiliğinden askıya alınır.')],
};
const SAGLIK_R = {eski_sistem: ["gri", __('Eski sisteme bağlı')], iyi: ["yesil", __('Sağlıklı')], dususte: ["sari", __('Başarısı düşüyor')], askida: ["kirmizi", __('Askıda')], yetersiz_veri: ["gri", __('Ölçüm için az deneme')]};
let OTO_SON = null;
function sonKart(s) {
  if (!s) return "";
  if (s.recete_kod) return ('<h3 style="margin:.2rem 0 .5rem">' + __('Son çalışma') + '</h3>' + otoKart(s));
  const c = s;
  return ('<h3 style="margin:.2rem 0 .5rem">' + __('Son çalışma') + '</h3>\n    <div class="kart"><p><a href="#detay/' + kacHam(c.id) + '" data-cagri="' + kacHam(c.id) + '">#' + c.id + '</a> <span translate="no">' + kacHam(c.metin) + '</span></p>\n      <p>' + rozet("mavi", c.kategori) + ' ' + rozet(c.durum === "acik" ? "sari" : "yesil", c.durum === "acik" ? __('Açık') : __('Kapalı')) + ' <span class="kucuk">' + __('Açan: {0} · {1}', [kac(c.acan_kisi || "-"), c.durum === "acik" ? __('Atanan: {0}', [kac(c.atanan || "-")]) : (c.otomatik ? __('Otomasyonla kapandı') : __('Çözen: {0}', [kac(c.cozen || "-")]))]) + '</span></p>\n      ' + (c.otomasyon ? "" : c.toplu_olay ? "" : ('<p class="kucuk">' + __('Bu çağrıya uyan bir otomatik çözüm yok; normal yönlendirmeyle kişiye gitti.') + '</p>')) + '\n      ' + (c.cozum_notu ? ('<div class="kucuk">' + __('Kapanış notu:') + '</div>' + adimlar(c.cozum_notu)) : "") + '</div>\n    ' + (c.toplu_olay ? ('<div class="kart"><h3>' + __('Toplu arıza #{0}', [c.toplu_olay.olay_id]) + '</h3><ul class="liste">' + c.toplu_olay.cagrilar.map(x => `<li>${rozet(x.durum === "acik" ? "sari" : "yesil", x.durum === "acik" ? __('Açık') : __('Kapalı'))}<div class="govde"><a href="#detay/${kacHam(x.id)}" data-cagri="${kacHam(x.id)}">#${x.id}</a> <span translate="no">${kacHam(x.metin)}</span><div class="kucuk">${kac(x.acan_kisi || "")}</div></div></li>`).join("") + '</ul>\n      <p class="kucuk">' + __('Ana çağrıyı kapatınca diğerleri de kapanır ve herkese teyit sorusu gider.') + ' <a href="#detay/' + kacHam(c.toplu_olay.cagrilar[0].id) + '" data-cagri="' + kacHam(c.toplu_olay.cagrilar[0].id) + '">' + __('Ana çağrıya git') + '</a></p></div>') : "") + '\n    ' + otoKart(c.otomasyon) + '\n    ' + (c.mesajlar.length ? ('<div class="kart"><h3>' + __('Diğer Teams mesajları') + '</h3>' + c.mesajlar.map(mesajKart).join("") + '</div>') : ""));
}
CIZ.otomasyon = async (veri) => {
  if (veri && SENARYO[veri]) { const r = await api("otomasyon/senaryo", {ad: veri}); OTO_SON = {cagri_id: r.cagri_id}; }
  const [d, son] = await Promise.all([api("otomasyon"),
    OTO_SON ? (OTO_SON.cagri_id ? api("cagri/" + OTO_SON.cagri_id) : api("otomasyon/" + OTO_SON.oto_id)) : null]);
  const o = d.ozet, p = d.potansiyel;
  const aktif = T.hesaplar.filter(h => h.durum === "aktif");
  $("#ana").innerHTML = ('\n  <h2>' + __('Otomatik çözümler') + '</h2>\n  <p class="alt">' + __('Şifre, yazıcı, kurulum gibi tekrar eden basit çağrılar, kuralların izin verdiği ölçüde insansız çözülür; gerekirse yöneticiden Teams\'te onay istenir. Aşağıdan bir senaryo seçip baştan sona izleyebilirsin.') + '</p>\n  <details class="kart"><summary><b>' + __('Ne kendiliğinden, ne onayla yapılır?') + '</b> <span class="kucuk">' + __('· ne kendiliğinden, ne onayla, ne yalnızca insanla yapılır') + '</span></summary>\n    <ul class="liste">\n      <li>' + rozet("yesil", __('Otomatik')) + '<div class="govde">' + __('Kendi başına yapar: kilit açma, yazıcı/rapor/terminal onarım adımları, İK kaydıyla işe giriş ve çıkış paketi.') + '</div></li>\n      <li>' + rozet("sari", __('Onaylı otomatik')) + '<div class="govde">' + __('Yöneticinin Teams onayından sonra yapar: lisanslı yazılım kurulumu, rol ekleme.') + '</div></li>\n      <li>' + rozet("gri", __('Yalnızca insan')) + '<div class="govde">' + __('Önerir ama yapmaz: katalog dışı yazılım, notlardan türetilmiş taslak otomatik çözümler, parasal ya da geri alınamaz işler.') + '</div></li></ul>\n    <p class="kucuk">' + __('Bu demoda Teams, kimlik sistemi ve kurulum aracı simüle edilir. Gerçek kullanımda her adım ilgili sisteme (Intune, Active Directory, MDM…) bağlanır ve otomasyon, yalnızca kendi işine yetecek kadar yetkili bir servis hesabıyla çalışır; her adım kayda geçer.') + '</p></details>\n  ' + (() => { const kotu = d.receteler.filter(r => r.saglik && ["askida", "dususte"].includes(r.saglik.durum)); return kotu.length ? ('<div class="kart" style="border-color:var(--kirmizi)"><h3>' + __('Otomasyon sağlığı') + '</h3>\n    <p class="kucuk">' + __('Her otomatik çözümün son 30 gündeki gerçek başarısı izlenir. Beklenenin çok altına inerse uyarı verilir; %40’ın altına inerse otomatik çözüm kendiliğinden askıya alınır, çağrılar doğrudan insana gider ve risk haritasındaki otomasyon indirimi geri alınır.') + '</p>\n    <ul class="liste">' + kotu.map(r => `<li>${rozet(...SAGLIK_R[r.saglik.durum])}<div class="govde"><b>${kac(r.ad)}</b><div class="kucuk">${kac(r.saglik.metin)}</div>
      ${r.saglik.durum === "askida" ? ('<button class="dugme kucuk ikincil" style="margin-top:.3rem" data-devreye="' + kacHam(r.kod) + '">' + __('Düzeltildi, yeniden devreye al') + '</button>') : ""}</div></li>`).join("") + '</ul></div>') : ""; })() + '\n  <div class="iki genis">\n    <div>\n      ' + (son ? sonKart(son) : "") + '\n      ' + (T.mod === "yerel" ? ('<div class="kart"><h3>' + __('Yerel veri') + '</h3><p class="kucuk">' + __('Otomatik çözümler demo şirketin sistemlerine (kimlik, kurulum, yazdırma sunucusu) bağlı simülasyonlardır; kendi verinle kurulumda çalıştırılmaz. Sağdaki öneriler ve “notlardan otomatik çözüm adayları” kendi çağrı notlarından çıkar.') + '</p></div>') : ('<div class="kart"><h3>' + __('Senaryo dene') + ' <span class="demo-etiket" title="' + __a('Gösterim içindir; gerçek kullanımda bu düğme yok') + '">' + __('Demo') + '</span></h3><p class="kucuk">' + __('Her düğme, hesabı olan kurgusal bir çalışanın ağzından gerçek bir çağrı açar. Teams sorularını ve onay kartlarını sen cevaplarsın. Onarım senaryolarında hangi adımın tutacağı her denemede değişebilir.') + '</p>\n        <ul class="liste">' + Object.entries(SENARYO).map(([k, [ad, ac]]) => ('<li><div class="govde"><b>' + ad + '</b><div class="kucuk">' + ac + '</div></div><button class="dugme kucuk ikincil" data-senaryo="' + k + '">' + __('Çalıştır') + '</button></li>')).join("") + '</ul></div>')) + '\n    </div>\n    <div>\n      <div class="kart"><h3>' + __('Teams kutusu') + '</h3><p class="kucuk">' + __('Cevap bekleyen sorular, onay kartları ve kapanış teyitleri.') + '</p>\n        ' + (d.bekleyen.length ? d.bekleyen.map(m => `${m.cagri_id ? ('<div class="kucuk" style="margin-top:.5rem"><a href="#detay/' + kacHam(m.cagri_id) + '" data-cagri="' + kacHam(m.cagri_id) + '">' + __('Çağrı #{0}', [m.cagri_id]) + '</a></div>') : ""}${mesajKart(m)}`).join("") : ('<p class="kucuk">' + __('Bekleyen mesaj yok.') + '</p>')) + '</div>\n      ' + (T.mod === "yerel" ? "" : ('<div class="kart"><h3>' + __('İK kaydıyla işe giriş ve çıkış') + '</h3>\n        <div class="sira"><div style="flex:2 1 180px"><label for="gad">' + __('Yeni çalışanın adı soyadı') + '</label><input id="gad" maxlength="60" placeholder="' + __a('Örn. Ece Yalın') + '"></div>\n          <div><label for="gbi">' + __('Birim') + '</label><select id="gbi">' + T.acan_birimler.map(b => `<option value="${kacHam(b)}">${kac(b)}</option>`).join("") + '</select></div>\n          <div><label for="ggo">' + __('Görev') + '</label><select id="ggo">' + T.gorevler.map(g => `<option value="${kacHam(g)}">${kac(g)}</option>`).join("") + '</select></div></div>\n        <p style="margin-top:.6rem"><button class="dugme" id="giris">' + __('İşe giriş paketini çalıştır') + '</button></p>\n        <div class="sira" style="margin-top:.6rem"><div style="flex:2 1 180px"><label for="cad">' + __('Ayrılan çalışan') + '</label><select id="cad">' + '<option value="">' + __('Kişi seç…') + '</option>' + aktif.map(h => `<option value="${kacHam(h.ad)}" data-no="${kacHam(h.no)}"${h.ikiz ? " data-ikiz" : ""}>${kac(h.ad)}${h.ikiz ? " · " + kac(h.birim) + ", " + kac(h.gorev) + __(', hesap no {0}', [kacHam(h.no)]) : ""}</option>`).join("") + '</select></div>\n          <div style="flex:1 1 140px" id="csicildiv" hidden><label for="csicil">' + __('Ayrılan kişinin sicili') + '</label><input id="csicil" inputmode="numeric" maxlength="20" autocomplete="off"></div>\n          <div style="flex:0 1 auto"><button class="dugme ikincil" id="cikis">' + __('İşten çıkış paketini çalıştır') + '</button></div></div></div>')) + '\n    </div>\n  </div>\n  <h3 style="margin:.4rem 0 .5rem">' + __('Sayılarla') + '</h3>\n  <div class="izgara">\n    <div class="olcu"><b>' + o.calisma + '</b><span>' + __('Otomasyon çalışması') + '</span></div>\n    <div class="olcu"><b style="color:var(--yesil)">' + o.basarili + '</b><span>' + __('İnsansız çözüldü') + '</span></div>\n    <div class="olcu"><b style="color:var(--kirmizi)">' + o.insana + '</b><span>' + __('İnsana devredildi') + '</span></div>\n    <div class="olcu"><b style="color:var(--sari)">' + o.bekleyen_mesaj + '</b><span>' + __('Cevap bekleyen Teams mesajı') + '</span></div>\n    <div class="olcu"><b>' + o.toplu_olay + '</b><span>' + __('Açık toplu arıza') + '</span></div>\n  </div>\n  <div class="kart"><h3>' + __('Geçmişe uygulansaydı') + '</h3>\n    <p>' + __('Son {0} günün {1} sistemsel çağrısının', [p.gun, sy(p.toplam_cagri)]) + ' <b>' + yek(p.kapsanan_oran, "si") + '</b> ' + __('bu otomatik çözümlere uyuyor. Beklenen başarı oranlarıyla yaklaşık') + ' <b>' + yek(p.insansiz_oran, "si") + '</b> ' + __('insansız kapanırdı; bu ayda yaklaşık {0}{1} saat{2} iş demek.', ['<b>', sy(p.kazanc_saat_ay), '</b>']) + '</p>\n    <div class="tablo-sar"><table><thead><tr><th>' + __('Otomatik çözüm') + '</th><th>' + __('Seviye') + '</th><th class="sayi">' + __('Ayda çağrı') + '</th><th class="sayi">' + __('Bugünkü kapanma') + '</th><th class="sayi">' + __('Beklenen başarı') + '</th><th class="sayi">' + __('Kazanç (saat/ay)') + '</th></tr></thead><tbody>\n      ' + p.satirlar.map(r => ('<tr><td>' + kac(r.ad) + '</td><td>' + rozet(SEVIYE_R[r.seviye][0], r.seviye_adi) + '</td><td class="sayi">' + sy(r.ayda) + '</td><td class="sayi">' + __('{0} dk', [r.ortanca_kapanma_dk]) + '</td><td class="sayi">' + yuzde(r.basari_beklentisi) + '</td><td class="sayi"><b>' + sy(r.kazanc_saat_ay) + '</b></td></tr>')).join("") + '</tbody></table></div>\n    <p class="kucuk">' + __('Kazanç, tablodaki kapanma süresinden değil, bir çalışanın bu işe harcadığı süreden (konunun temel süresi) hesaplanır; çağrının beklediği süre ayrıca kısalır. Beklenen başarı: onarımlarda adımların geçmiş tutma oranlarından, taleplerde %85 varsayımıyla (lisanssız, katalog dışı ve reddedilen talepler insana kalır).') + '</p></div>\n  <div class="kart"><h3>' + __('Notlardan otomatik çözüm adayları') + '</h3>\n    <p class="kucuk">' + __('Aynı çözüm yolu {0} ve daha fazla kez yazılmışsa burada çıkar. Çevrilen otomatik çözüm {1}taslaktır{2}: çalıştırılmaz, adım adım rehber olarak gösterilir. Adımları gerçek sistemlere bağlamak BT’nin işidir; bağlanınca seviyesi yükseltilir.', [8, '<b>', '</b>']) + '</p>\n    ' + (d.adaylar.length ? `<ul class="liste">${d.adaylar.slice(0, 4).map((a, i) => ('<li><div class="govde"><b>' + kac(a.kategori) + '</b> ' + (a.konuda_recete_var ? rozet("gri", __('Konuda otomatik çözüm var')) : rozet("mor", __('Otomatik çözümü yok'))) + '\n      ' + adimlar(a.adimlar) + '<div class="kucuk">' + __('{0} kez yazılmış (ayda ~{1}) · {2} · tahmini {3} saat/ay', [a.tekrar, sy(a.ayda), a.kisiler.map(kac).join(", "), sy(a.tahmini_saat_ay)]) + '</div></div>\n      <button class="dugme kucuk ikincil" data-aday="' + i + '">' + __('Taslak otomatik çözüme çevir') + '</button></li>')).join("")}</ul>` : ('<p class="kucuk">' + __('Şu an eşiği geçen tekrar yok.') + '</p>')) + '</div>\n  <details class="kart"><summary><b>' + __('Otomatik çözüm kütüphanesi ({0})', [d.receteler.length]) + '</b> <span class="kucuk">' + __('· adımlar, araçlar, sağlık, sayaçlar') + '</span></summary>\n    <ul class="liste" style="margin-top:.5rem">' + d.receteler.map(r => ('<li>' + rozet(SEVIYE_R[r.seviye][0], r.seviye_adi) + '<div class="govde"><b>' + kac(r.ad) + '</b> <span class="kucuk">· ' + {talep: __('Talep karşılama'), onarim: __('Bilinen çözümü dene'), paket: __('İK paketi'), taslak: __('Taslak')}[r.tur] + ' · ' + kac(r.tanim.arac) + '</span>\n      <div class="kucuk">' + __('Sahibi:') + ' ' + (r.sahip ? kac(r.sahip) : ('<b style="color:var(--kirmizi)">' + __('yok{0} (bozulursa düzeltecek kişi belli değil)', ['</b>']))) + '</div>\n      ' + (r.saglik ? `<div>${rozet(...SAGLIK_R[r.saglik.durum])} <span class="kucuk">${kac(r.saglik.metin)}</span>${r.saglik.durum === "askida" ? (' <button class="dugme kucuk ikincil" data-devreye="' + kacHam(r.kod) + '">' + __('Düzeltildi, yeniden devreye al') + '</button>') : ""}</div>` : "") + '\n      <div class="kucuk">' + kac(r.tanim.aciklama) + '</div>\n      <details><summary class="kucuk">' + __('Adımlar ve sayaçlar') + '</summary>\n        ' + (r.tanim.teshis ? ('<p class="kucuk">' + __('Teşhis: {0}', [kac(r.tanim.teshis)]) + '</p>') : "") + '\n        ' + adimlar(r.tanim.denemeler ? r.tanim.denemeler.map(x => __('{0} → kontrol: {1}', [x[0], x[1]])) : r.tanim.adimlar) + '\n        <p class="kucuk">' + __('Geri alma: {0}{1}', [kac(r.tanim.geri_alma), r.tanim.bekleyen_is ? ' ' + __('· Bekleyen iş: {0}', [kac(r.tanim.bekleyen_is)]) : ""]) + '</p>\n        <p class="kucuk">' + __('Çalıştı {0} · başardı {1} · kullanıcı “çözülmedi” dedi {2}', [r.deneme, r.basari, r.teyit_hayir]) + '</p></details></div></li>')).join("") + '</ul></details>\n  <div class="kart"><h3>' + __('Son çalışmalar') + '</h3>\n    ' + (d.calismalar.length ? `<ul class="liste">${d.calismalar.slice(0, 6).map(c => { const [r, t] = OTO_DURUM[c.durum] || ["gri", c.durum]; return `<li>${rozet(r, t)}<div class="govde"><b>${kac(c.recete)}</b> <span class="kucuk">· ${kac(c.kisi || "")}${c.cagri_id ? ` · <a href="#detay/${kacHam(c.cagri_id)}" data-cagri="${kacHam(c.cagri_id)}">#${c.cagri_id}</a>` : ""}</span>
      <details><summary class="kucuk">${kac((c.gunluk.at(-1) || {}).metin || "")}</summary>${otoKart(c, false)}</details></div></li>`; }).join("")}</ul>` : ('<p class="kucuk">' + __('Henüz çalışma yok. Bir senaryo çalıştır.') + '</p>')) + '</div>\n  ' + (d.toplu.length ? ('<div class="kart"><h3>' + __('Toplu arızalar') + '</h3><ul class="liste">' + d.toplu.map(t => ('<li>' + rozet(t.durum === "acik" ? "sari" : "yesil", t.durum === "acik" ? __('Açık') : __('Kapalı')) + '<div class="govde">#' + t.id + ' ' + kac(t.kategori) + (t.yer ? " · " + kac(t.yer) : "") + '<div class="kucuk">' + __('{0} çağrı · başlangıç {1}', [t.cagri, tarih(t.baslangic)]) + '</div></div></li>')).join("") + '</ul></div>') : ""));
  const ana = $("#ana"), cad = $("#cad");
  // Aynı görünen iki etkin hesap varsa hangisinin kapanacağı addan anlaşılmaz: sicil sorulur
  if (cad) cad.onchange = () => { $("#csicildiv").hidden = !cad.selectedOptions[0]?.hasAttribute("data-ikiz"); $("#csicil").value = ""; };
  ana.onclick = async e => {
    const sn = e.target.closest("[data-senaryo]");
    if (sn) { sn.disabled = true; const r = await api("otomasyon/senaryo", {ad: sn.dataset.senaryo}).catch(() => null); if (r) { OTO_SON = {cagri_id: r.cagri_id}; await git("otomasyon", "yenile"); } return; }
    const dv = e.target.closest("[data-devreye]");
    if (dv) { dv.disabled = true; await api(`otomasyon/recete/${dv.dataset.devreye}/devreye-al`, {}); bildir(__('Otomatik çözüm yeniden devrede; başarı ölçümü sıfırdan başladı.')); git("otomasyon", "yenile"); return; }
    const ad = e.target.closest("[data-aday]");
    if (ad) { const a = d.adaylar[+ad.dataset.aday]; await api("otomasyon/recete", {kategori_id: a.kategori_id, not_metni: a.not_metni}); bildir(__('Taslak otomatik çözüm oluşturuldu.')); git("otomasyon", "yenile"); return; }
    if (e.target.id === "giris") { const r = await api("otomasyon/ise-giris", {ad: $("#gad").value, birim: $("#gbi").value, gorev: $("#ggo").value}); OTO_SON = {oto_id: r.id}; T = await api("tanimlar"); git("otomasyon", "yenile"); return; }
    if (e.target.id === "cikis") {
      const ad = $("#cad").value, b = e.target;
      if (!ad) { bildir(__('Önce ayrılan çalışanı seç.')); $("#cad").focus(); return; }
      if (b.dataset.onay !== ad) { b.dataset.onay = ad; b.textContent = __('{0}: hesabı ve e-postası kapanacak. Eminsen yeniden tıkla', [ad]); return; }   // seçim değişirse onay yeniden istenir
      const r = await api("otomasyon/isten-cikis", {ad: $("#cad").value, sicil: $("#csicil").value.trim() || null, hesap_no: +cad.selectedOptions[0].dataset.no || null}); OTO_SON = {oto_id: r.id}; T = await api("tanimlar"); git("otomasyon", "yenile"); }
  };
};

/* ---------------------------------------------------------------- Kartlar */
CIZ.kartlar = async () => {
  $("#ana").innerHTML = ('<h2>' + __('Çözüm kütüphanesi') + '</h2><p class="alt">' + __('Yazılı çözüm kartları. Kartı olmayan konularda Usta, çağrılara düşülen notlardan yol gösterir; not da yoksa bilgi yalnızca kişilerde durur.') + '</p>\n    <div class="kart"><label for="q">' + __('Kartlarda ara') + '</label><input id="q" maxlength="100" placeholder="' + __a('Örn. ribon, adres, şifre') + '">\n      <div class="cipler" role="group" aria-label="' + __a('Ekip') + '" style="margin-top:.5rem">' + T.alanlar.map(a => `<button type="button" class="cip" data-ksuz="${kacHam(a.kod)}" aria-pressed="false">${kac(a.ad)}</button>`).join("") + '</div></div><div id="kk"></div>');
  const ekranNo = gezinti;
  let kalan = null;   // ekip süzgeci (data-alan menüye, data-kalan kural düğmelerine ayrılmış)
  $("#ana").onclick = e => {
    const b = e.target.closest("[data-ksuz]"); if (!b) return;
    kalan = kalan === b.dataset.ksuz ? null : b.dataset.ksuz;
    document.querySelectorAll("[data-ksuz]").forEach(x => x.setAttribute("aria-pressed", x.dataset.ksuz === kalan)); yukle();
  };
  async function yukle() {
    // Arama 300 ms bekler; bu sürede başka ekrana geçildiyse #q artık yoktur (hoyrat testi, tohum 20261226)
    if (gezinti !== ekranNo || !$("#q")) return;
    const q = new URLSearchParams(); if ($("#q").value) q.set("q", $("#q").value); if (kalan) q.set("alan", kalan);
    let k; try { k = await api(`kartlar?${q}`); } catch (e) { if (!(e instanceof Eskidi) && $("#kk")) $("#kk").innerHTML = '<div class="not uyari">' + kac(e.message) + '</div>'; return; }
    $("#kk").innerHTML = ('<div class="iki genis"><div>' + (k.kartlar.map(c => ('<div class="kart"><b>' + kac(c.baslik) + '</b> ' + rozet("mavi", c.kategori) + adimlar(c.adimlar) + '\n      <div class="kucuk">' + (c.kok_neden ? __('Kök neden: {0} · Yazan: {1} · {2} çağrıda kullanıldı', [kac(c.kok_neden), kac(c.yazan || "-"), c.kullanim]) : __('Yazan: {0} · {1} çağrıda kullanıldı', [kac(c.yazan || "-"), c.kullanim])) + '</div></div>')).join("") || ('<div class="kart kucuk">' + __('Eşleşen kart yok.') + '</div>')) + '</div>\n      <div class="kart"><h3>' + __('Kartı olmayan konular') + '</h3><ul class="liste">' + k.kartsiz_kategoriler.map(c => ('<li>' + rozet(c.kritiklik === 3 ? "kirmizi" : c.kritiklik === 2 ? "sari" : "gri", __('Kritiklik {0}', [c.kritiklik])) + '<div class="govde">' + kac(c.ad) + '<div class="kucuk">' + __('{0} · {1} çağrının {2} tanesinde çözüm notu var', [kac(c.birim), c.toplam, c.notlu]) + '</div></div></li>')).join("") + '</ul></div></div>');
  }
  let b; $("#q").oninput = () => { clearTimeout(b); b = setTimeout(yukle, 300); }; yukle();
};

/* ---------------------------------------------------------------- Öğrenme */
CIZ.ogrenme = async () => {
  const m = await api("model"), d = m.degerlendirme, b = m.bilgi;
  const satir = (ad, model, kural, not) => `<tr><td>${ad}<div class="kucuk">${not}</div></td><td class="sayi"><b>${yuzde(model)}</b></td><td class="sayi">${yuzde(kural)}</td></tr>`;
  $("#ana").innerHTML = ('\n  <h2>' + __('Usta nasıl öğreniyor?') + '</h2>\n  <p class="alt">' + __('Usta’nın kuralları elle yazılmadı. Model, kapanan her çağrıdan konuyu, kimin çözdüğünü ve nasıl çözüldüğünü öğreniyor. Aşağıdaki başarı, modelin eğitimde hiç görmediği en yeni çağrılarda ölçüldü.') + '</p>\n  <div class="izgara">\n    <div class="olcu"><b>' + sy(b.ornek) + '</b><span>' + __('Öğrenilen kapalı çağrı') + '</span></div>\n    <div class="olcu"><b>' + sy(b.cozum_notlu) + '</b><span>' + __('Çözüm notu olan çağrı') + '</span></div>\n    <div class="olcu"><b>' + b.konu_sayisi + ' / ' + b.kisi_sayisi + '</b><span>' + __('Konu / kişi') + '</span></div>\n    <div class="olcu"><b>' + __('{0} sn', [sy(b.egitim_suresi_sn)]) + '</b><span>' + __('Son eğitim · {0}', [tarih(b.egitim_zamani)]) + '</span></div>\n  </div>\n  <div class="kart"><h3>' + __('Test sonucu: model ve eski kural') + '</h3>\n    <p class="kucuk">' + __('Eğitim: en eski {0} çağrı. Test: en yeni {1} çağrı ({2}). Zamana göre ayırmak, modelin geleceği tahmin etme gücünü ölçer.', [sy(d.egitim), sy(d.test), kac(d.test_araligi)]) + '</p>\n    <div class="tablo-sar"><table><thead><tr><th>' + __('Soru') + '</th><th class="sayi">' + __('Model') + '</th><th class="sayi">' + __('Eski kural') + '</th></tr></thead><tbody>\n      ' + satir(__('Konu doğru tahmin edildi mi?'), d.konu.model, d.konu.kural, __('Kural: konunun anahtar kelimelerinden biri metinde geçiyor mu?')) + '\n      ' + satir(__('Çözen kişi ilk sırada mı?'), d.kisi.model, d.kisi.kural, __('Kural: o vardiyada konuyu en çok çözmüş kişi')) + '\n      ' + satir(__('Çözen kişi ilk üçte mi?'), d.kisi.model_ilk3, d.kisi.kural_ilk3, __('Kural: konuyu en çok çözen üç kişi')) + '\n    </tbody></table></div>\n    <p class="kucuk">' + __('Model test çağrılarının {0} emin olamayıp soru sordu; emin olduğu çağrılarda konu doğruluğu {1}.', [yek(d.konu.soru_orani, "inde"), yuzde(d.konu.emin_oldugunda)]) + '</p>\n    <div class="not uyari">' + __('Dürüst not: veri sentetik olduğu için çağrı cümleleri sınırlı kalıplardan üretildi. Gerçek çağrılarda konu doğruluğu daha düşük çıkar. Kişi tahmininde %100 beklenmez; aynı türdeki çağrıyı o gün kim boştaysa o çözer.') + '</div></div>\n  ' + (() => { const p = d.politika; if (!p) return ""; const r = (ad, x, not) => ('<tr><td>' + ad + '<div class="kucuk">' + not + '</div></td><td class="sayi">' + yuzde(x.yetkin_oran) + '</td><td class="sayi">' + yuzde(x.yogunlasma) + '</td><td class="sayi">' + __('{0} dk', [sy(x.tahmini_sure)]) + '</td></tr>');
    return ('<div class="kart"><h3>' + __('Kime verilmeli? Model ve paylaştırma') + '</h3>\n    <p class="kucuk">' + __('Kişi modeli geçmişte kimin çözdüğünden öğrenir; geçmişte işi hep aynı kişi aldıysa model de onu önerir ve tek kişiye bağımlılığı besler. Bu yüzden model yalnızca {0}kim biliyor{1} sorusuna cevap verir; {2}kime verilsin{3} sorusuna kural karar verir:', ['<b>', '</b>', '<b>', '</b>']) + '</p>\n    <ul class="kucuk" style="margin:.2rem 0 .5rem 1rem;padding:0"><li>' + __('{0}İş yükü:{1} seçilen kişinin üzerinde {2} ya da daha fazla açık çağrı varsa, konuyu bilen ve daha boş biri seçilir.', ['<b>', '</b>', m.esikler.yuk]) + '</li>\n      <li>' + __('{0}Paylaştırma:{1} bir kişi vardiyada konunun {2} fazlasını tek başına çözüyorsa çağrı, konuyu bilen (son 90 günde en az 3 çözümü olan) başka birine verilir; uzman yedekte kalır. Acil ve kritik çağrıda bu yapılmaz.', ['<b>', '</b>', yek(m.esikler.pay, "inden")]) + '</li></ul>\n    <div class="tablo-sar"><table><thead><tr><th>' + __('Test çağrıları kime giderdi?') + '</th><th class="sayi">' + __('Bilene') + '</th><th class="sayi">' + __('Toplanma') + '</th><th class="sayi">' + __('Süre') + '</th></tr></thead><tbody>\n      ' + r(__('Gerçekte'), p.gercek, __('o dönem kim çözdüyse')) + '\n      ' + r(__('Model, kalite ağırlığı olmadan'), p.model_agirliksiz, __('isabet {0}', [yuzde(p.model_agirliksiz.isabet)])) + '\n      ' + r(__('Model, kalite ağırlığıyla'), p.model, __('isabet {0}', [yuzde(p.model.isabet)])) + '\n      ' + r(__('Model + paylaştırma'), p.politika, __('çağrıların {0} başka birine verildi', [yek(p.paylastirilan, "i")])) + '</tbody></table></div>\n    <p class="kucuk">' + __('Bilene: konuyu son 90 günde en az 3 kez çözmüş birine gitme oranı. Toplanma: her konuda en çok çağrı alan kişinin payı (ortalama). Süre: seçilen kişinin o konudaki geçmiş ortanca süresi; konuda deneyimi yoksa 1,5 katı.') + '</p>\n    <div class="not">' + __('Dürüst not: bu demo verisinde fark küçük. Asıl bağımlılık, vardiyada hiç yedeği olmayan konulardan geliyor (sipariş dalgası, ERP entegrasyonu); oraya paylaştırma değil eğitim planı ve yanında öğrenme çare. Kalite ağırlığının etkisi de küçük, çünkü sentetik veride hızlı çözen zaten en çok çözen kişi. Gerçek veride ikisinin ayrıştığı durumlar (işi alan ama yavaş ya da yeniden açılan çözümler) daha çok olur.') + '</div>\n    <p style="display:flex;align-items:center;gap:.5rem;margin:.4rem 0 0"><input type="checkbox" id="pmod" ' + (m.paylastirma ? "checked" : "") + ' style="width:auto;margin:0"><label for="pmod" style="margin:0">' + __('Canlı yönlendirmede paylaştırma açık') + '</label></p></div>'); })() + '\n  <div class="iki">\n    <div class="kart"><h3>' + __('Üç öğrenme') + '</h3>\n      <ol class="adim">\n        <li>' + __('{0}Konu:{1} metin 3-5 harflik parçalara bölünür (“yazıcı” → “yaz”, “azı”, “zıc”…). Böylece “terminali”, “terminalde”, “termnal” gibi ekli ya da yanlış yazılmış sözcükler birbirine benzer. Her parçaya ağırlık verilir, lojistik regresyon her konuya bir olasılık atar.', ['<b>', '</b>']) + '</li>\n        <li>' + __('{0}Kişi:{1} aynı metin, konu, vardiya ve açan birimle birlikte ikinci bir modele girer. Model, yazıcının {2}ağ{3} sorunlarını Tolga ile Onur’un, {4}ribon{5} sorunlarını Burak ile Selin’in çözdüğünü metinden öğrenir. Her geçmiş çağrı çözüm kalitesine göre ağırlık alır: olağandan hızlı çözülen ve “çözüldü” teyidi alan çağrılar daha çok sayılır.', ['<b>', '</b>', '<i>', '</i>', '<i>', '</i>']) + '</li>\n        <li>' + __('{0}Nasıl çözüldü:{1} aynı konudaki en benzer {2} geçmiş çağrının çözüm notları aynı adımlara göre gruplanır; en benzer ve en sık yol önce gösterilir.', ['<b>', '</b>', m.esikler.komsu * 2]) + '</li></ol></div>\n    <div class="kart"><h3>' + __('Ne zaman soruyor, nasıl düzeliyor?') + '</h3>\n      <ul><li>' + __('En yüksek konu olasılığı {0} altındaysa ya da ikinci aday {1} puandan yakınsa sistem tahmin etmez, sorar.', [yek(m.esikler.soru, "in"), Math.round(m.esikler.fark * 100)]) + '</li>\n      <li>' + __('Teknik bir arıza yazılırsa (sorter, forklift…) Usta bunu kendi konusu saymaz, bakım sistemine yönlendirir.') + '</li>\n      <li>' + __('Yanlış yönlenen çağrı düzeltilip kapatılınca model düzeltilmiş hâlini öğrenir. Model her kapanan çağrıdan sonra yeniden eğitilir; bu demo verisinde bir saniyeden kısa sürer.') + '</li>\n      <li>' + __('Hiçbir veri dışarıdaki bir yapay zekâ servisine gitmez; model bu sunucuda çalışır.') + '</li></ul>\n      <p><button class="dugme ikincil" id="egit">' + __('Şimdi yeniden eğit') + '</button></p></div>\n  </div>');
  if ($("#pmod")) $("#pmod").onchange = async e => { await api("paylastirma", {acik: e.target.checked}); bildir(e.target.checked ? __('Paylaştırma açıldı.') : __('Paylaştırma kapatıldı; çağrılar modelin ilk seçtiği kişiye gider.')); };
  $("#egit").onclick = async () => { const r = await api("model/egit", {}); bildir(__('Model {0} çağrıyla {1} saniyede yeniden eğitildi.', [sy(r.ornek), sy(r.egitim_suresi_sn)])); git("ogrenme"); };
};

/* ---------------------------------------------------------------- Risk */
function formulKutu(f) {
  return ('<details class="kart"><summary><b>' + __('Puan nasıl hesaplanıyor?') + '</b></summary>\n  <p>' + __('Puan = 100 × (({0} × yoğunlaşma + {1} × yedek riski) × (1 − otomasyon payı) + {2} × yazısızlık) × kritiklik çarpanı', [sy(f.yogunlasma), sy(f.yedek), sy(f.kart)]) + '</p>\n  <ul><li>' + __('{0}Yoğunlaşma:{1} son {2} günde konuyu en çok çözen kişinin payı.', ['<b>', '</b>', f.pencere_gun]) + '</li>\n  <li>' + __('{0}Yedek riski:{1} konuyu en az {2} kez çözmüş kişi sayısına göre. 0-1 kişi → 1 · 2 kişi → 0,5 · 3 kişi → 0,2 · 4 ve üzeri → 0.', ['<b>', '</b>', f.yetkin_esigi]) + '</li>\n  <li>' + __('{0}Yazısızlık:{1} çözüm kartı, otomatik çözüm (taslak dahil) ya da dökümde yazılı talimat yoksa 1.', ['<b>', '</b>']) + '</li>\n  <li>' + __('{0}Otomasyon payı:{1} konunun çağrılarından otomasyonla insansız kapanması beklenen pay. Bu pay kişiye bağlı olmadığı için yoğunlaşma ve yedek bileşenleri (1 − pay) ile çarpılır.', ['<b>', '</b>']) + '</li>\n  <li>' + __('{0}Pratiği kalmamış yedek:{1} 91-365 gün önce konuyu en az 3 kez çözmüş, son 60 günde hiç çözmemiş kişi. Puana girmez ama nedenlerde yazar; eğitim planı bu kişileri üçte bir süreyle “tazeler”.', ['<b>', '</b>']) + '</li>\n  <li><b>' + __('Kritiklik çarpanı:') + '</b> 1 → ' + sy(f.kritiklik[1]) + ' · 2 → ' + sy(f.kritiklik[2]) + ' · 3 → ' + sy(f.kritiklik[3]) + '.</li></ul>\n  <p class="kucuk">' + __('{0} ve üzeri yüksek, {1}-{2} orta, altı düşük. Ağırlıklar bir tercihtir; kod içinde tek satırda değiştirilebilir.', [f.kirmizi, f.sari, f.kirmizi - 1]) + '</p></details>');
}
function isiTablo(b) {
  return ('<div class="kart"><h3>' + kac(b.birim) + '</h3><p class="kucuk">' + __('Hücre: kişinin son 90 günde o konuda çözdüğü çağrı sayısı. Koyuluk payı gösterir.') + ' <b>○</b> ' + __('kâğıtta biliyor görünüyor ama fiilen çözmüyor.') + ' <b>↺</b> ' + __('eskiden çözüyordu, pratiği kalmamış.') + ' <b>–</b> ' + __('kâğıt kaydı girilmemiş.') + '</p>\n  <div class="tablo-sar"><table class="isi"><thead><tr><th>' + __('Konu') + '</th><th class="sayi">' + __('Risk') + '</th>' + b.kisiler.map(p => `<th class="kisi">${kac(p.ad)} <span style="opacity:.6">(${VARDIYA[p.vardiya].slice(0, window.DIL === "en" ? 1 : 2)})</span></th>`).join("") + '<th>' + __('Kâğıtta / fiilen') + '</th></tr></thead>\n  <tbody>' + b.satirlar.map(s => `<tr><td class="ad">${kac(s.ad)}</td><td class="sayi">${puanKutu(s)}</td>
    ${s.hucreler.map(h => `<td class="h" style="background:rgba(20,80,107,${(h.pay > .65 ? .65 + h.pay * .25 : h.pay * .85).toFixed(2)});color:${h.pay > .65 ? "#fff" : "inherit"}" ${h.eski ? 'title="' + __a('Pratiği kalmamış: eskiden çözüyordu') + '"' : ""}>${h.n || (h.eski ? "↺" : h.beyan ? "○" : "")}</td>`).join("")}
    <td class="kucuk" style="white-space:nowrap">${s.beyan_sayisi || ('<span title="' + __a('Bu konu için kâğıtta yetkinlik kaydı girilmemiş') + '">–</span>')} / <b>${s.gercek_sayisi}</b></td></tr>`).join("") + '</tbody></table></div></div>');
}
function riskListe(konular, dugmeler = true) {
  return `<ul class="liste">${konular.map(k => ('<li>' + puanKutu(k) + '<div class="govde"><b>' + kac(k.ad) + '</b> <span class="kucuk">' + __('· {0} · {1} risk · 90 günde {2} çözüm', [kac(k.birim), SEVIYE[k.seviye], k.toplam_cozum]) + '</span> ' + rozet(k.kaynak === "Usta" ? "mavi" : "gri", k.kaynak) + '\n    ' + (k.yeni_konu ? (k.yeni_konu.erken_uyari ? rozet("kirmizi", __('Yeni sistem · erken uyarı')) : rozet("mor", __('Yeni konu · geçici puan'))) : "") + '\n    <div class="kucuk">' + (k.nedenler.length ? k.nedenler.map(kac).join(" · ") : __('Belirgin bir bağımlılık yok')) + '</div>\n    ' + (k.azaltanlar && k.azaltanlar.length ? `<div class="kucuk" style="color:var(--yesil)">Azaltan: ${k.azaltanlar.map(kac).join(" · ")}</div>` : "") + '\n    ' + (k.beyan_sayisi > k.gercek_sayisi ? ('<div class="kucuk">' + __('Kâğıtta {0} kişi yapabilir görünüyor, fiilen {1} kişi yapıyor.', [k.beyan_sayisi, k.gercek_sayisi]) + '</div>') : "") + '\n    ' + (dugmeler && k.gecis ? ('<button class="dugme kucuk ikincil" style="margin-top:.35rem" data-sayfa="degisim">' + __('Geçiş durumu') + '</button> ') : "") + '\n    ' + (dugmeler && k.en_cok_cozen && k.seviye === "kirmizi" ? ('<button class="dugme kucuk ikincil" style="margin-top:.35rem" data-sayfa="giderse" data-veri="' + kacHam(k.en_cok_cozen.ad) + '">' + __('{0} giderse?', [kac(k.en_cok_cozen.ad)]) + '</button>') : "") + '</div></li>')).join("")}</ul>`;
}
/* Tesislere göre yerinde kapsama: kişiye bağımlılığın tesis boyutu */
function kapsamaKart(k) {
  if (!k || k.tesisler.length < 2) return "";
  const V = [["gunduz", __('Gündüz')], ["aksam", __('Akşam')], ["gece", __('Gece')]];
  const hucre = ad => ad.length ? ad.map(kac).join(", ") + (ad.length === 1 ? " " + rozet("sari", __('tek')) : "") : rozet("kirmizi", __('yok'));
  const bos = k.tesisler.reduce((a, t) => a + t.bos, 0), tek = k.tesisler.reduce((a, t) => a + t.tek, 0);
  const hucreSayisi = k.tesisler.length * V.length * k.alanlar.length;   // tesis × vardiya × iş türü (ağ, donanım): "vardiya" değil
  return ('<details class="kart acilir"><summary><b>' + __('Tesislere göre yerinde kapsama') + '</b> <span class="kucuk">· ' + (bos || tek ? __('{0} vardiya ve iş türünden (ağ, donanım) {1} tanesinde yerinde kimse yok, {2} tanesinde tek kişi var', [hucreSayisi, bos, tek]) : __('boşluk yok')) + '</span></summary>\n    <p class="kucuk">' + __('Program işleri (WMS, ERP, BT genel) uzaktan çözülür, tesisten bağımsızdır. Cihaz ve ağ işleri yerinde bakılır: bir vardiyada {0}yok{1} yazıyorsa o saatlerde arıza uzaktan yönlendirilir; {2}tek{3} yazıyorsa o kişi izindeyken aynı durum olur.', ['<b>', '</b>', '<b>', '</b>']) + '</p>\n    ' + k.tesisler.map(t => ('<h4 style="margin:.7rem 0 .2rem">' + kac(t.ad) + ' <span class="kucuk">' + __('· 90 günde {0} yerinde çağrı', [t.yerinde_cagri_90]) + '</span></h4>\n      <div class="tablo-sar"><table><thead><tr><th>' + __('Vardiya') + '</th>' + k.alanlar.map(a => `<th>${kac(a.ad)}</th>`).join("") + '</tr></thead><tbody>\n      ' + V.map(([v, ad]) => `<tr><td>${ad}</td>${k.alanlar.map(a => `<td>${hucre(t.hucreler[v + ":" + a.kod])}</td>`).join("")}</tr>`).join("") + '</tbody></table></div>')).join("") + '</details>');
}
CIZ.risk = async () => {
  const [r, kap] = await Promise.all([api("risk"), api("tesis-kapsama").catch(() => null)]);
  $("#ana").innerHTML = ('\n  <h2>' + __('Risk haritası') + '</h2>\n  <p class="alt">' + __('Hangi iş tek kişiye bağlı? Harita, son 90 günde işi gerçekte kimin çözdüğüne bakar; kâğıttaki yetkinliğe değil. En riskli işler en üstte; her satırdan doğrudan “o kişi yoksa ne olur” ya da eğitim planına geçebilirsin.') + '</p>' + veriYasi(r) + '\n  <div class="izgara"><div class="olcu"><b style="color:var(--kirmizi)">' + r.ozet.kirmizi + '</b><span>' + __('Yüksek') + '</span></div><div class="olcu"><b style="color:var(--sari)">' + r.ozet.sari + '</b><span>' + __('Orta') + '</span></div><div class="olcu"><b style="color:var(--yesil)">' + r.ozet.yesil + '</b><span>' + __('Düşük') + '</span></div><div class="olcu"><b>' + sy(r.ozet.ortalama) + '</b><span>' + __('Ortalama puan') + '</span></div></div>\n  ' + (r.ozet.seyrek ? ('<p class="kucuk">' + __('{0} konu son 90 günde 5\'ten az çözüldüğü için puana ve sayılara girmedi (“Az veri”). Kritikse kritikliğini 3 yapın.', [r.ozet.seyrek]) + '</p>') : "") + '\n  ' + r.kaynaklar.filter(k => k.eski).map(k => ('<div class="not uyari">' + __('{0} {1} gündür güncellenmedi. Bu kaynağın konuları eksik veriyle hesaplanıyor; son haftaların çözümleri sayılmadığı için risk yapay olarak yüksek görünebilir. Dökümün güncelini içe aktarın.', [kac(k.kaynak), k.gun]) + '</div>')).join("") + '\n  <div class="kart"><h3>' + __('En riskli işler') + '</h3>\n    <div id="rliste">' + riskListe(r.konular.slice(0, 5)) + '</div>\n    <p style="margin:.6rem 0 0"><button class="dugme kucuk ikincil" id="rhepsi">' + __('Bütün işler ({0}) ve süzgeçler', [r.konular.length]) + '</button>\n      <button class="dugme kucuk ikincil" data-sayfa="plan">' + __('Bu riskleri düşürecek planı çıkar') + '</button></p>\n    <div id="rsuzgec" hidden>\n    <div class="sira" style="margin:.8rem 0 .4rem"><div><label for="rsev">' + __('Seviye') + '</label><select id="rsev"><option value="">' + __('Hepsi') + '</option><option value="kirmizi">' + __('Yüksek') + '</option><option value="sari">' + __('Orta') + '</option><option value="yesil">' + __('Düşük') + '</option><option value="seyrek">' + __('Az veri') + '</option></select></div>\n      <div><label for="rbir">' + __('Birim') + '</label><select id="rbir"><option value="">' + __('Hepsi') + '</option>' + [...new Set(r.konular.map(k => k.birim))].map(b => `<option value="${kacHam(b)}">${kac(b)}</option>`).join("") + '</select></div>\n      <div style="flex:0 0 auto;align-self:flex-end"><a class="dugme ikincil" style="text-decoration:none;display:inline-block" href="' + indir("risk.csv") + '">' + __('Excel için indir (CSV)') + '</a></div></div>\n    <p class="kucuk" style="margin:.2rem 0 0">Kaynaklar: ' + r.kaynaklar.map(k => __('{0} (son kayıt {1}, son 90 günde {2})', [kac(k.kaynak), tarih(k.son_kayit), k.pencerede])).join(" · ") + '</p>\n    ' + (r.veri ? `<p class="kucuk" style="margin:.2rem 0 0">${kac(r.veri.not)}</p>` : "") + '\n    </div></div>\n  ' + kapsamaKart(kap) + '\n  <details class="kart acilir"><summary><b>' + __('Kim hangi işi biliyor?') + '</b> <span class="kucuk">' + __('· iş × kişi tablosu') + '</span></summary>' + r.matris.map(isiTablo).join("") + '</details>\n  <details class="kart acilir"><summary><b>' + __('Risk zaman içinde nasıl değişti?') + '</b></summary><div id="seyir"><p class="kucuk">' + __('Hesaplanıyor…') + '</p></div></details>\n  <details class="kart acilir"><summary><b>' + __('Otomatikleştirilebilecek riskli işler') + '</b></summary><div id="firsat"><p class="kucuk">' + __('Hesaplanıyor…') + '</p></div></details>\n  ' + formulKutu(r.formul));
  const suz = () => { const sv = $("#rsev").value, bi = $("#rbir").value; $("#rliste").innerHTML = riskListe(r.konular.filter(k => (!sv || k.seviye === sv) && (!bi || k.birim === bi))) || ('<p class="kucuk">' + __('Bu süzgeçle konu yok.') + '</p>'); };
  $("#rsev").onchange = $("#rbir").onchange = suz;
  $("#rhepsi").onclick = () => { $("#rsuzgec").hidden = false; $("#rhepsi").hidden = true; suz(); };
  riskEkleri();
};

/* ---------------------------------------------------------------- Emanet: seyir, fırsat, izin, devir, plan takibi */
function seyirKart(r) {
  const n = r.noktalar;
  if (n.length < 2) return ('<div class="kart kucuk">' + __('Seyir için yeterli geçmiş yok.') + '</div>');
  const W = 520, H = 170, sol = 34, alt = 26, ust = 12, sag = 10, gw = W - sol - sag, gh = H - ust - alt;
  const ic = 18;   // çubukların eksene ve kenara taşmaması için iç boşluk
  const x = i => sol + ic + (n.length === 1 ? (gw - 2 * ic) / 2 : i * (gw - 2 * ic) / (n.length - 1));
  const ay = t => { const d = new Date(t); return d.getDate() + " " + [__('Oca'), __('Şub'), __('Mar'), __('Nis'), __('May'), __('Haz'), __('Tem'), __('Ağu'), __('Eyl'), __('Eki'), __('Kas'), __('Ara')][d.getMonth()]; };
  const ymax1 = Math.max(40, Math.ceil(Math.max(...n.map(p => p.ortalama)) / 10) * 10);
  const y1 = v => ust + gh - v / ymax1 * gh;
  const ymax2 = Math.max(4, Math.max(...n.map(p => p.kirmizi)));
  const y2 = v => ust + gh - v / ymax2 * gh;
  const t0 = new Date(n[0].tarih).getTime(), t1 = new Date(n.at(-1).tarih).getTime();
  const xt = t => sol + ic + (new Date(t).getTime() - t0) / Math.max(1, t1 - t0) * (gw - 2 * ic);
  const olay = r.olaylar.filter(o => !o.metin.startsWith("Çözüm kartı"));
  const izgara = (ymax, y, adim) => { let s = ""; for (let v = 0; v <= ymax; v += adim) s += `<line x1="${sol}" x2="${W - sag}" y1="${y(v)}" y2="${y(v)}" stroke="#e7e4dc"/><text x="${sol - 6}" y="${y(v) + 4}" text-anchor="end" font-size="11" fill="#5d6875">${v}</text>`; return s; };
  const eksen = n.map((p, i) => i % 2 === 0 || i === n.length - 1 ? `<text x="${x(i)}" y="${H - 8}" text-anchor="${i === n.length - 1 ? "end" : i === 0 ? "start" : "middle"}" font-size="11" fill="#5d6875">${ay(p.tarih)}</text>` : "").join("");
  const olayCiz = olay.map((o, i) => `<g><title>${kac(o.tarih)}: ${kac(o.metin)}</title><line x1="${xt(o.tarih)}" x2="${xt(o.tarih)}" y1="${ust}" y2="${ust + gh}" stroke="#8a5a00" stroke-dasharray="3 3"/><circle cx="${xt(o.tarih)}" cy="${ust + 6}" r="7" fill="#fdf1d3" stroke="#8a5a00"/><text x="${xt(o.tarih)}" y="${ust + 10}" text-anchor="middle" font-size="10" fill="#8a5a00" font-weight="600">${i + 1}</text></g>`).join("");
  const cizgi = ('<svg viewBox="0 0 ' + W + ' ' + H + '" width="100%" role="img" aria-label="' + __a('Ortalama risk puanının seyri') + '">' + izgara(ymax1, y1, ymax1 / 4) + olayCiz + '\n    <polyline fill="none" stroke="#14506b" stroke-width="2" points="' + n.map((p, i) => `${x(i)},${y1(p.ortalama)}`).join(" ") + '"/>\n    ' + n.map((p, i) => ('<g><title>' + __('{0}: ortalama {1}', [ay(p.tarih), sy(p.ortalama)]) + '</title><circle cx="' + x(i) + '" cy="' + y1(p.ortalama) + '" r="9" fill="transparent"/><circle cx="' + x(i) + '" cy="' + y1(p.ortalama) + '" r="4" fill="#14506b" stroke="#fff" stroke-width="2"/></g>')).join("") + eksen + '\n    <text x="' + x(n.length - 1) + '" y="' + (y1(n.at(-1).ortalama) - 10) + '" text-anchor="end" font-size="12" font-weight="600" fill="#1c2430">' + sy(n.at(-1).ortalama) + '</text></svg>');
  const bw = Math.min(26, (gw - 2 * ic) / n.length - 8);
  const bar = ('<svg viewBox="0 0 ' + W + ' ' + H + '" width="100%" role="img" aria-label="' + __a('Yüksek riskli konu sayısının seyri') + '">' + izgara(ymax2, y2, Math.max(1, Math.ceil(ymax2 / 4))) + olayCiz + '\n    ' + n.map((p, i) => ('<g><title>' + __('{0}: {1} yüksek riskli konu', [ay(p.tarih), p.kirmizi]) + '</title><rect x="' + (x(i) - bw / 2) + '" y="' + y2(p.kirmizi) + '" width="' + bw + '" height="' + Math.max(0, ust + gh - y2(p.kirmizi)) + '" rx="3" fill="#b3261e" fill-opacity=".8"/>' + (p.kirmizi ? `<text x="${x(i)}" y="${y2(p.kirmizi) - 4}" text-anchor="middle" font-size="11" fill="#1c2430">${p.kirmizi}</text>` : "") + '</g>')).join("") + eksen + '</svg>');
  // Konu o tarihte yoksa (yeni sistem) o noktalar çizilmez
  const spark = s => { const w = 130, h = 28; return `<svg viewBox="0 0 ${w} ${h}" width="${w}" height="${h}" aria-hidden="true"><line x1="0" x2="${w}" y1="${h - 2 - 60 / 100 * (h - 4)}" y2="${h - 2 - 60 / 100 * (h - 4)}" stroke="#fbe9e7"/><polyline fill="none" stroke="#14506b" stroke-width="2" points="${s.map((z, i) => z == null ? "" : `${i * w / (s.length - 1)},${h - 2 - z / 100 * (h - 4)}`).join(" ")}"/>${s.filter(z => z != null).length === 1 ? s.map((z, i) => z == null ? "" : `<circle cx="${i * w / (s.length - 1)}" cy="${h - 2 - z / 100 * (h - 4)}" r="3" fill="#14506b"/>`).join("") : ""}</svg>`; };
  return ('<div class="kart"><h3>' + __('Risk zaman içinde') + '</h3>\n    <p class="kucuk">' + __('Her nokta o tarihten geriye 90 günün çağrılarıyla hesaplandı (iki haftada bir). Numaralı çizgiler alınan kararlardır.') + '</p>\n    <div class="iki"><div><div class="kucuk"><b>' + __('Ortalama risk puanı') + '</b></div>' + cizgi + '</div><div><div class="kucuk"><b>' + __('Yüksek riskli konu sayısı') + '</b></div>' + bar + '</div></div>\n    ' + (olay.length ? `<ol class="kucuk" style="margin:.4rem 0 .6rem 1.1rem;padding:0">${olay.map(o => `<li>${tarih(o.tarih)} · ${kac(o.metin)}</li>`).join("")}</ol>` : "") + '\n    <div class="tablo-sar"><table><thead><tr><th>' + __('Konu') + '</th><th>' + __('Seyir') + '</th><th class="sayi">' + __('İlk') + '</th><th class="sayi">' + __('Bugün') + '</th></tr></thead><tbody>\n    ' + r.izlenen.map(z => `<tr><td>${kac(z.ad)}</td><td>${spark(z.seri)}</td><td class="sayi">${z.seri.find(v => v != null) ?? "-"}</td><td class="sayi"><span class="puan ${sev(z.seri.at(-1) ?? 0)}" style="height:1.7rem;min-width:2.2rem">${z.seri.at(-1) ?? "-"}</span></td></tr>`).join("") + '</tbody></table></div>\n    <details><summary class="kucuk">' + __('Tablo olarak') + '</summary><div class="tablo-sar"><table><thead><tr><th>' + __('Tarih') + '</th><th class="sayi">' + __('Ortalama') + '</th><th class="sayi">' + __('Yüksek') + '</th><th class="sayi">' + __('Orta') + '</th><th class="sayi">' + __('Düşük') + '</th></tr></thead><tbody>\n      ' + n.map(p => `<tr><td>${kac(p.tarih)}</td><td class="sayi">${sy(p.ortalama)}</td><td class="sayi">${p.kirmizi}</td><td class="sayi">${p.sari}</td><td class="sayi">${p.yesil}</td></tr>`).join("") + '</tbody></table></div></details></div>');
}
function firsatKart(f) {
  if (!f.length) return "";
  return ('<div class="kart"><h3>' + __('Riskli işlerde otomatik çözüm fırsatı') + '</h3>\n    <p class="kucuk">' + __('Bu konuların yazılı çözümü yok ama uzmanın çağrılara düştüğü notlarda aynı çözüm yolu tekrar ediyor. Not taslak otomatik çözüme çevrilirse “yazılı çözüm yok” bileşeni kalkar.') + '</p>\n    <ul class="liste">' + f.map((x, i) => ('<li><span style="white-space:nowrap"><span class="puan ' + x.seviye_once + '">' + x.puan_once + '</span><span class="ok">→</span><span class="puan ' + x.seviye_sonra + '">' + x.puan_sonra + '</span></span>\n      <div class="govde"><b>' + kac(x.kategori) + '</b> <span class="kucuk">' + __('· uzman {0} · bu yol {1} kez yazılmış', [kac(x.uzman || "-"), x.tekrar]) + '</span>' + adimlar(x.adimlar) + '\n      <button class="dugme kucuk ikincil" data-firsat="' + i + '">' + __('Taslak otomatik çözüme çevir') + '</button></div></li>')).join("") + '</ul></div>');
}
async function riskEkleri() {
  const [s, f] = await Promise.all([api("risk/seyri"), api("risk/firsatlar")]);
  if (durum.sayfa !== "risk") return;
  $("#seyir").innerHTML = seyirKart(s);
  $("#firsat").innerHTML = firsatKart(f) || ('<p class="kucuk">' + __('Şu an otomatikleştirilebilecek riskli iş yok.') + '</p>');
  $("#firsat").onclick = async e => {
    const b = e.target.closest("[data-firsat]"); if (!b) return;
    const x = f[+b.dataset.firsat]; b.disabled = true;
    await api("otomasyon/recete", {kategori_id: x.kategori_id, not_metni: x.not_metni});
    bildir(__('{0}: taslak otomatik çözüm oluşturuldu, risk yeniden hesaplandı.', [x.kategori])); git("risk");
  };
}

function devirKart(d) {
  const o = d.ozet;
  return ('<div class="kart"><h3>' + __('Devir dosyası: {0}', [kac(d.kisi.ad)]) + '</h3>\n    <p class="kucuk">' + __('{0} · {1} · {2} vardiyası', [kac(d.kisi.birim), kac(d.kisi.rol), VARDIYA[d.kisi.vardiya]]) + '</p>\n    <div class="izgara"><div class="olcu"><b>' + o.konu + '</b><span>' + __('Çözdüğü konu') + '</span></div><div class="olcu"><b style="color:var(--kirmizi)">' + o.kritik + '</b><span>' + __('Kritik devir') + '</span></div>\n      <div class="olcu"><b>' + o.acik_is + '</b><span>' + __('Açık iş') + '</span></div><div class="olcu"><b>' + __('{0} sa', [o.tahmini_devir_saati]) + '</b><span>' + __('Kritik devirlerin süresi') + '</span></div></div>\n    <ul class="liste">' + d.konular.map(k => ('<li>' + rozet(k.kritik ? "kirmizi" : "gri", k.kritik ? __('Kritik') : __('Normal')) + '<div class="govde"><b>' + kac(k.ad) + '</b>\n      <div class="kucuk">' + __('Çağrıların {0} çözüyor · geride {1} · yazılı çözüm {2} · notlu çözüm {3}', [yek(k.pay, "ini"), k.kalan_yetkinler.length ? k.kalan_yetkinler.map(kac).join(", ") : __('bilen yok'), k.kart_var ? "var" : "yok", yuzde(k.not_orani)]) + '</div>\n      <div class="kucuk">' + __('Önerilen devralan:') + ' <b>' + kac(k.devralan || "-") + '</b> (' + kac(k.devralan_neden) + ')</div>\n      ' + (k.adimlar.length ? `<ul class="kucuk" style="margin:.2rem 0 0 1rem;padding:0">${k.adimlar.map(a => `<li>${kac(a)}</li>`).join("")}</ul>` : "") + '\n      ' + (k.cozum_yollari.length ? ('<details><summary class="kucuk">' + __('Bildiği çözüm yolları ({0})', [k.cozum_yollari.length]) + '</summary>' + k.cozum_yollari.map(y => ('<div class="kucuk" style="margin-top:.3rem">' + __('{0} kez:', [y.kez]) + '</div>' + adimlar(y.adimlar))).join("") + '</details>') : "") + '</div></li>')).join("") + '</ul>\n    ' + (d.otomasyonlar.length ? ('<h3 style="margin-top:.6rem">' + __('Bakımını yaptığı otomasyonlar') + '</h3><p class="kucuk">' + __('Bunlar bozulursa düzeltecek kişi o. Betikler, servis hesabı ve doğrulama adımları yeni sahibine devredilmeli.') + '</p><ul class="liste">' + d.otomasyonlar.map(a => `<li>${rozet("mor", {talep: __('Talep'), onarim: __('Onarım'), paket: __('İK paketi'), taslak: __('Taslak')}[a.tur])}<div class="govde">${kac(a.ad)}</div></li>`).join("") + '</ul>') : "") + '\n    ' + (d.acik_isler.length ? ('<h3 style="margin-top:.6rem">' + __('Açık işleri') + '</h3><ul class="liste">' + d.acik_isler.map(a => `<li><div class="govde"><a href="#detay/${kacHam(a.id)}" data-cagri="${kacHam(a.id)}">#${a.id}</a> <span translate="no">${kacHam(a.metin)}</span><div class="kucuk">${kac(a.kategori)}</div></div></li>`).join("") + '</ul>') : "") + '\n    <p><a class="dugme ikincil" style="text-decoration:none;display:inline-block" href="' + indir("devir/" + d.kisi.id + "/indir") + '">' + __('Markdown olarak indir') + '</a></p></div>');
}

// "Biri yoksa": aynı soru iki durumda. Üstteki seçim iki ekran arasında geçirir.
function yoksaBasligi(etkin) {
  return ('<h2>' + __('Biri yoksa') + '</h2><div id="surenDevir"></div>\n  <div class="secim" role="group" aria-label="' + __a('Durum') + '">\n    <button class="dugme kucuk' + (etkin === "izin" ? "" : " ikincil") + '" data-sayfa="izin" aria-pressed="' + (etkin === "izin") + '">' + __('Tarihli izin') + '</button>\n    <button class="dugme kucuk' + (etkin === "giderse" ? "" : " ikincil") + '" data-sayfa="giderse" aria-pressed="' + (etkin === "giderse") + '">' + __('Ayrılık ya da uzun süre yok') + '</button>\n  </div>');
}
const gunSonra = n => OrtakZaman.gunEkle(OrtakSaat.kurulumGunu(), n);
async function surenDevirler() {
  const L = await api("devir-sureci"); const el = $("#surenDevir");
  if (el && L.length) el.innerHTML = ('<div class="not">' + __('Süren devir: {0}', [L.map(x => ('<a href="#devir/' + kacHam(x.id) + '" data-sayfa="devir" data-veri="' + kacHam(x.id) + '">' + __('{0} (son gün {1})', [kac(x.ad), kac(tarihKisa(x.cikis_tarihi))]) + '</a>')).join(" · ")]) + '</div>');
}
const tarihKisa = iso => kisaTarih(iso);

/* ---------------------------------------------------------------- Devir süreci */
/* Görüşme cevapları iki sekmede ya da iki kişiyle birlikte doldurulabilir: ekran her alanın sunucudan gördüğü değeri tutar,
   yalnız değişen soruyu gönderir. Aynı cevabı başkası da değiştirdiyse sunucu 409 döner; öteki metin sorunun altında çıkar. */
const GR_ALAN = {cevap: "gorusme", kosul: "gkosul", dogrulayan: "gdogrulayan"};
function gorusmeDefteri() {
  const temel = {}, catisan = new Set();   // temel["0.cevap"] = {v: sunucudaki, g: kutuya yazıldığı hâli}
  const kutu = (no, a) => $(`[data-${GR_ALAN[a]}="${no}"]`);
  const hepsi = d => d.gorusme.flatMap(g => Object.keys(GR_ALAN).map(a => [g, a, g.no + "." + a]));
  const elde = (no, a) => { const e = kutu(no, a), t = temel[no + "." + a]; return !!e && !!t && e.value !== t.g; };
  return {
    yarim: d => hepsi(d).filter(([g, a]) => elde(g.no, a)).map(([g, a, k]) => [k, kutu(g.no, a).value]),
    cizildi(d, yarim) {   // dokunulmamış alan yeni değeri gösterir ve temeli yenilenir; yazılmış olan kutuda kalır, temeli eskir
      const yazilan = new Map(yarim);
      for (const [g, a, k] of hepsi(d)) {
        const e = kutu(g.no, a);
        if (yazilan.has(k)) { e.value = yazilan.get(k); if (catisan.has(g.no)) temel[k] = {v: g[a], g: g[a]}; }   // öteki metin aşağıda gösterilir
        else { e.value = e.defaultValue; temel[k] = {v: g[a], g: e.value}; }
      }
      for (const no of catisan) {
        if (!Object.keys(GR_ALAN).some(a => elde(no, a))) { catisan.delete(no); continue; }
        const g = d.gorusme[no], fark = Object.keys(GR_ALAN).filter(a => elde(no, a) && g[a]);
        const el = document.createElement("div"); el.className = "not uyari"; el.dataset.gcakisma = no;
        el.innerHTML = '<b>' + __('Bu soruyu başka biri de değiştirdi; senin yazdığın kaydedilmedi.') + '</b>' +
          (fark.length ? ' ' + __('Kayıtlı olan:') + fark.map(a => `<div translate="no">${kac(g[a])}</div>`).join("") : "") +
          '<div>' + __('Kutuda senin yazdığın duruyor. İkisini birleştirip yeniden kaydet.') + '</div>';
        const s = kutu(no, "cevap").closest(".gorusme-soru"); s.append(el); s.closest("details").open = true;
      }
    },
    degisen: d => d.gorusme.filter(g => Object.keys(GR_ALAN).some(a => elde(g.no, a))).map(g => g.no),
    govde(no) {
      const al = f => Object.fromEntries(Object.keys(GR_ALAN).map(a => [a, f(a)]));
      return {...al(a => kutu(no, a).value), onceki: al(a => temel[no + "." + a].v)};
    },
    kaydedildi(d, no, gonderilen) { catisan.delete(no); for (const a in GR_ALAN) temel[no + "." + a] = {v: d.gorusme[no][a], g: gonderilen[a]}; },
    cakisti: no => catisan.add(no),
  };
}
const ASAMA = [__('Başlamadı'), __('İzledi'), __('Birlikte'), __('Tek başına')];
CIZ.devir = async (id) => {
  if (!id) { const L = await api("devir-sureci"); if (!L.length) return git("giderse"); id = L[0].id; }
  let d = await api("devir-sureci/" + id), cizildi = false;
  const defter = gorusmeDefteri();
  const ciz = () => {
    const cevapYarim = defter.yarim(d);
    const yarim = cizildi ? yarimlar($("#ana")) : [];   // kaydedilmemiş görüşme cevapları
    cizildi = true;
    const yuzdeI = tamYuzde(d.ilerleme);
    $("#ana").innerHTML = ('\n    <p class="kucuk"><a href="#giderse" data-sayfa="giderse">' + __('← Biri yoksa') + '</a></p>\n    <h2>' + __('Devir: {0}', [kac(d.kisi.ad)]) + '</h2>\n    <p class="alt">' + __('{0} · son çalışma günü', [kac(d.kisi.birim)]) + ' <b>' + kac(tarihKisa(d.cikis_tarihi)) + '</b> · <b>' + __('{0} gün kaldı', [d.gun_kaldi]) + '</b>' + (d.durum !== "acik" ? " · " + rozet("yesil", __('Tamamlandı')) : "") + '</p>\n    <div class="ilerleme" role="progressbar" aria-valuenow="' + yuzdeI + '" aria-valuemin="0" aria-valuemax="100"><span style="width:' + yuzdeI + '%"></span></div>\n    <p class="kucuk">' + __('{0}/{1} konu devredildi{2} · {3}/{4} madde tamam', [d.ozet.tamam - d.ozet.zaten, d.ozet.konu - d.ozet.zaten, d.ozet.zaten ? (' ' + __('({0} konuda devralan işi zaten biliyor)', [d.ozet.zaten])) : "", d.ozet.madde_tamam, d.ozet.madde]) + '</p>\n    ' + (d.durum === "acik" ? buHafta(d) : "") + '\n    ' + d.uyarilar.map(u => `<div class="not ${u.seviye === "kirmizi" ? "uyari" : ""}">${kac(u.metin)}${u.seviye === "kirmizi" && (d.onerilen_sinir || d.onerilen_devralan_sinir) && d.durum === "acik" ? (' <button class="dugme kucuk" data-dsinir-ata="' + (d.onerilen_sinir || "") + '" data-dvsinir-ata="' + (d.onerilen_devralan_sinir || "") + '">' + __('Önerilen saati uygula') + '</button>') : ""}</div>`).join("") + '\n    <div class="kart"><h3>' + __('Konular') + '</h3>\n      <p class="kucuk">' + __('Her konu dört durumdan geçer. “İzledi”yi sen işaretlersin (sistem göremez); sonrası kapanan çağrılarla kendiliğinden ilerler: devralanın ilk çağrısı “birlikte”, üçüncüsü “tek başına”.') + '</p>\n      <ul class="liste">' + d.konular.filter(k => !k.zaten_biliyor).map(k => ('<li><div class="govde">\n        <b>' + kac(k.ad) + '</b> ' + (k.kritiklik >= 3 ? rozet("kirmizi", __('Kritik')) : "") + ' ' + (k.tazeleme ? rozet("mor", __('Tazeleme')) : "") + '\n        <ol class="asama">' + ASAMA.map((a, i) => `<li class="${i < k.asama ? "gecti" : i === k.asama ? "simdi" : ""}">${a}</li>`).join("") + '</ol>\n        <div class="kucuk">' + kac(k.aciklama) + (k.kalan_saat ? (' ' + __('· kalan yaklaşık {0} saat', [sy(k.kalan_saat)])) : "") + '</div>\n        <div class="sira" style="margin-top:.35rem"><div><label for="dv' + k.kategori_id + '">' + __('Devralan') + '</label><select id="dv' + k.kategori_id + '" data-devralan="' + k.kategori_id + '">\n          ' + d.adaylar.map(a => `<option value="${kacHam(a.id)}" ${a.id === k.devralan_id ? "selected" : ""}>${kac(a.ad)} · ${VARDIYA[a.vardiya]}</option>`).join("") + '</select></div>\n          ' + (k.asama === 0 && k.devralan_id ? ('<div style="flex:0 0 auto;align-self:flex-end"><button class="dugme kucuk ikincil" data-izledi="' + k.kategori_id + '">' + __('İzledi olarak işaretle') + '</button></div>') : "") + '</div>\n      </div></li>')).join("") + '</ul>\n      ' + (d.konular.some(k => k.zaten_biliyor) ? ('<details><summary class="kucuk">' + __('{0}{1} konuda devralan işi zaten biliyor{2} · yalnız kart ve özel durumlar aktarılır', ['<b>', d.konular.filter(k => k.zaten_biliyor).length, '</b>']) + '</summary>\n        <ul class="liste">' + d.konular.filter(k => k.zaten_biliyor).map(k => ('<li><div class="govde">' + kac(k.ad) + ' → <b>' + kac(k.devralan || "-") + '</b> <span class="kucuk">' + __('(devirden önceki 90 günde {0} çağrı)', [k.devirden_once]) + '</span>\n          <div class="sira" style="margin-top:.3rem"><div><label for="dv' + k.kategori_id + '">' + __('Devralan') + '</label><select id="dv' + k.kategori_id + '" data-devralan="' + k.kategori_id + '">' + d.adaylar.map(a => `<option value="${kacHam(a.id)}" ${a.id === k.devralan_id ? "selected" : ""}>${kac(a.ad)} · ${VARDIYA[a.vardiya]}</option>`).join("") + '</select></div></div></div></li>')).join("") + '</ul></details>') : "") + '</div>\n    <div class="kart"><h3>' + __('Kontrol listesi') + '</h3><ul class="kontrol">' + d.maddeler.map(m => `<li class="${m.yapildi ? "tamam" : ""}">
      ${m.otomatik ? `<span class="isaret" aria-hidden="true">${m.yapildi ? "✓" : "○"}</span>` : `<input type="checkbox" id="m-${kac(m.kod)}" data-madde="${kacHam(m.kod)}" ${m.yapildi ? "checked" : ""}>`}
      <label ${m.otomatik ? "" : `for="m-${kac(m.kod)}"`}>${kac(m.metin)}</label>
      ${m.recete && !m.yapildi ? ('<span class="sahip"><select data-sahip-sec="' + kacHam(m.recete) + '" aria-label="' + __a('Yeni sahip') + '">' + d.adaylar.map(a => `<option value="${kacHam(a.id)}">${kac(a.ad)}</option>`).join("") + '</select> <button class="dugme kucuk ikincil" data-sahip="' + kacHam(m.recete) + '">' + __('Ver') + '</button></span>') : ""}
      ${m.kod.startsWith("kart:") && !m.yapildi ? ('<button class="dugme kucuk ikincil" data-sayfa="kartlar">' + __('Kart yaz') + '</button>') : ""}
    </li>`).join("") + '</ul>\n    <p class="kucuk">' + __('Yuvarlak işaretliler kendiliğinden ölçülür (açık çağrı kalmadı mı, kart yazıldı mı); kutulu olanları sen işaretlersin.') + '</p></div>\n    <div class="kart"><details ' + (d.gorusme.some(g => g.cevap) ? "open" : "") + '><summary><h3 style="display:inline">' + __('Bilgi aktarım görüşmesi') + '</h3> <span class="kucuk">' + __('· {0}/{1} soru cevaplandı', [d.gorusme.filter(g => g.cevap.trim()).length, d.gorusme.length]) + '</span></summary>\n      <p class="kucuk">' + __('Sistemin çağrılardan çıkaramayacağı bilgi: dışarıdan kimler aranır, yazılmamış püf noktaları, dönemsel işler. Ayrılan kişiyle 30-45 dakikalık bir görüşmede doldurun.') + '</p>\n      ' + d.gorusme.map(g => `<div class="gorusme-soru"><label for="gr${g.no}">${g.no + 1}. ${kac(g.soru)} <span class="rozet gri">${kac(g.tur)}</span></label><textarea id="gr${g.no}" data-gorusme="${g.no}" rows="2" maxlength="2000">${kac(g.cevap)}</textarea>` + '<div class="sira gorusme-ek"><div><label for="grk' + g.no + '" class="kucuk">' + __('Hangi koşulda geçerli?') + '</label><input id="grk' + g.no + '" data-gkosul="' + g.no + '" maxlength="300" value="' + kac(g.kosul) + '"></div><div><label for="grd' + g.no + '" class="kucuk">' + __('Kim doğruladı?') + '</label><input id="grd' + g.no + '" data-gdogrulayan="' + g.no + '" maxlength="300" value="' + kac(g.dogrulayan) + '"></div></div></div>').join("") + (d.kapanis.dogrulanmamis ? '<p class="kucuk">' + __('{0} cevap doğrulanmadı: tutanakta "yalnız ayrılanın beyanı" diye görünür.', [d.kapanis.dogrulanmamis]) + '</p>' : "") + '\n      <p><button class="dugme kucuk ikincil" id="grkaydet">' + __('Cevapları kaydet') + '</button></p></details></div>\n    <div class="kart"><h3>' + __('Devir takvimi') + '</h3>\n      ' + (d.takvim && d.takvim.oturumlar.length ? ('<p class="kucuk">' + __('Kalan kart yazma ve öğretme oturumları. Haftada en fazla:') + '</p>\n        <p class="kucuk">' + __('{0} (ayrılan) {1}{2} saat{3}', [kac(d.kisi.ad), '<b>', sy(d.haftalik_sinir), '</b>']) + '\n        <button class="dugme kucuk ikincil" data-dsinir="-1" aria-label="' + __a('Ayrılanın haftalık devir saatini azalt') + '">−</button> <button class="dugme kucuk ikincil" data-dsinir="1" aria-label="' + __a('Ayrılanın haftalık devir saatini artır') + '">+</button>\n        · devralanlar <b>' + __('{0} saat', [sy(d.devralan_sinir)]) + '</b>\n        <button class="dugme kucuk ikincil" data-dvsinir="-1" aria-label="' + __a('Devralanın haftalık devir saatini azalt') + '">−</button> <button class="dugme kucuk ikincil" data-dvsinir="1" aria-label="' + __a('Devralanın haftalık devir saatini artır') + '">+</button></p>\n        ' + devirDarbogaz(d) + '\n        ' + devirTakvimi(d)) : ('<p class="kucuk">' + __('Kalan oturum yok: konular devredildi ya da devralan seçilmedi.') + '</p>')) + '</div>\n    <p><a class="dugme" href="' + indir("devir-sureci/" + kac(d.id) + "/tutanak.md") + '" download>' + __('Devir tutanağını indir') + '</a>\n      ' + (d.durum === "acik" ? ('<button class="dugme ikincil" id="dkapat">' + __('Devri tamamla, ayrıldı olarak kaydet') + '</button>') : "") + '\n      ' + (d.durum === "acik" && T.mod !== "yerel" ? ('<span class="demo-etiket" title="' + __a('Gösterim içindir; gerçek kullanımda bu düğme yok') + '">' + __('Demo') + '</span> <button class="dugme ikincil" id="dilerlet">' + __('2 hafta ilerlet') + '</button>') : "") + '</p>');
    yarimKoy(yarim); defter.cizildi(d, cevapYarim);
  };
  ciz(); surenDevirler();
  const yenile = async (yol, govde, ileti) => {
    try { d = await api(yol, govde); const y = scrollY; ciz(); scrollTo(0, y); if (ileti) bildir(ileti); }
    catch (err) { if (err instanceof Eskidi) return; bildir(err.message); }
  };
  $("#ana").onchange = e => {
    const dv = e.target.closest("[data-devralan]"); if (dv) return yenile(`devir-sureci/${d.id}/konu/${dv.dataset.devralan}`, {devralan_id: +dv.value}, __('Devralan değişti; aşama sıfırdan başlar.'));
    const m = e.target.closest("[data-madde]"); if (m) return yenile(`devir-sureci/${d.id}/madde/${encodeURIComponent(m.dataset.madde)}`, {yapildi: m.checked});
  };
  $("#ana").onclick = async e => {
    const iz = e.target.closest("[data-izledi]"); if (iz) return yenile(`devir-sureci/${d.id}/konu/${iz.dataset.izledi}`, {izledi: true}, __('İzledi olarak işaretlendi.'));
    const sh = e.target.closest("[data-sahip]"); if (sh) { const sel = $(`[data-sahip-sec="${CSS.escape(sh.dataset.sahip)}"]`); return yenile(`devir-sureci/${d.id}/sahip`, {recete_kod: sh.dataset.sahip, yeni_sahip_id: +sel.value}, __('Otomatik çözümün bakımı devredildi.')); }
    const sa = e.target.closest("[data-dsinir-ata]"); if (sa) return yenile(`devir-sureci/${d.id}/sinir`, {saat: +sa.dataset.dsinirAta || null, devralan_saat: +sa.dataset.dvsinirAta || null}, __('Haftalık devir saati güncellendi; takvim çıkış gününe yetişiyor.'));
    const sn = e.target.closest("[data-dsinir]"); if (sn) return yenile(`devir-sureci/${d.id}/sinir`, {saat: Math.max(1, Math.min(40, d.haftalik_sinir + +sn.dataset.dsinir))}, __('Ayrılanın haftalık devir saati değişti.'));
    const sv = e.target.closest("[data-dvsinir]"); if (sv) return yenile(`devir-sureci/${d.id}/sinir`, {devralan_saat: Math.max(1, Math.min(40, d.devralan_sinir + +sv.dataset.dvsinir))}, __('Devralanın haftalık devir saati değişti.'));
    if (e.target.id === "grkaydet") {
      const catisan = [];
      for (const no of defter.degisen(d)) {
        const govde = defter.govde(no);
        try { defter.kaydedildi(await api(`devir-sureci/${d.id}/gorusme/${no}`, govde), no, govde); }
        catch (err) { if (err.durum !== 409 || err.kod) throw err; defter.cakisti(no); catisan.push(no + 1); }
      }
      return yenile("devir-sureci/" + d.id, undefined, catisan.length
        ? __('{0}. soruyu başka biri de değiştirmiş: senin yazdığın kaydedilmedi, kutuda duruyor. Kayıtlı olan sorunun altında.', [catisan.join(", ")])
        : __('Görüşme cevapları kaydedildi.'));
    }
    if (e.target.id === "dkapat") {
      if (e.target.dataset.onay !== "1") {
        e.target.dataset.onay = "1";
        e.target.textContent = d.kapanis.hazir ? __('Kişi pasif olacak; emin misin? Yeniden tıkla')
          : __('{0} konuda devralan henüz {1} çağrıyı kapatmadı ({2}). Kişi pasif olacak, eksik konular tutanağa yazılır. Yeniden tıkla', [d.kapanis.eksik.length, d.kapanis.eksik[0].gerekli, d.kapanis.eksik.map(x => __v(x.ad) + " " + x.tek_basina + "/" + x.gerekli).join(", ")]);
        return;
      }
      const r = await api(`devir-sureci/${d.id}/kapat`, {}); T = await api("tanimlar");
      return yenile("devir-sureci/" + d.id, undefined, __('Devir tamamlandı; {0} ayrıldı olarak kaydedildi{1}.', [r.kisi.ad, r.yeniden_atanan.length ? __(', {0} açık çağrısı yeniden yönlendirildi', [r.yeniden_atanan.length]) : ""]));
    }
    if (e.target.id === "dilerlet") { e.target.disabled = true; try { const r = await api(`devir-sureci/${d.id}/ilerlet`, {}); d = r.devir; ciz(); bildir(__('Son iki haftanın ilerlemesi eklendi: devralanlar {0} çağrı çözdü. Kalan gün ve takvim bugüne göre kalır.', [r.uretilen_cagri])); } catch (err) { if (err instanceof Eskidi) return; bildir(err.message); } }
  };
};
/* Süreyi kim belirliyor: toplam saati kendi haftalık sınırına en çok yük olan kişi */
function devirDarbogaz(d) {
  const L = (d.takvim.kisiler || []).map(k => ({...k, hafta: k.toplam / (k.kisi_id === d.kisi.id ? d.haftalik_sinir : d.devralan_sinir)}));
  if (!L.length) return "";
  const en = L.reduce((a, b) => (b.hafta > a.hafta ? b : a));
  return ('<p class="kucuk">' + __('Süreyi') + ' <b>' + kac(en.ad) + '</b> ' + __('belirliyor: {0} saat, haftada {1} saatle en az {2} hafta.', [sy(en.toplam), sy(en.kisi_id === d.kisi.id ? d.haftalik_sinir : d.devralan_sinir), Math.ceil(en.hafta - 1e-9)]) + '</p>');
}
function devirTakvimi(d) {
  const haftalar = new Map();
  for (const o of d.takvim.oturumlar) { if (!haftalar.has(o.hafta)) haftalar.set(o.hafta, []); haftalar.get(o.hafta).push(o); }
  const hafta = ([h, os]) => {
    let onceki = "";
    return ('<div class="hafta-kisa"><b>' + __('{0}. hafta', [h]) + '</b> <span class="kucuk">' + __('· {0} oturum', [os.length]) + '</span>\n    <ul class="oturumlar">' + os.map(o => {
      const is = o.kategori + "|" + o.tur, ayni = is === onceki; onceki = is;
      return `<li><span class="kucuk">${gunAy(o.tarih)}${o.tarih > d.cikis_tarihi ? " · " + rozet("kirmizi", __('çıkıştan sonra')) : ""}</span> ${ayni ? ('<span class="kucuk">' + __('devam') + '</span>') : `<b>${kac(o.kategori)}</b> · ${planCumlesi(o)}`}${(o.gundem || []).length ? `<ul class="gundem">${o.gundem.map(m => `<li>${kac(m)}</li>`).join("")}</ul>` : ""}</li>`;
    }).join("") + '</ul></div>');
  };
  const L = [...haftalar], ilk = L.slice(0, 2), kalan = L.slice(2);
  return ilk.map(hafta).join("") + (kalan.length ? ('<details><summary class="kucuk">' + __('{0}Sonraki {1} hafta{2} · {3} oturum, son oturum {4}', ['<b>', kalan.length, '</b>', kalan.reduce((t, [, os]) => t + os.length, 0), gunAy(kalan.at(-1)[1].at(-1).tarih)]) + '</summary>' + kalan.map(hafta).join("") + '</details>') : "");
}
/* Güven ayarı (Ö-025): bu konudaki son önerilerin isabeti; kullanıcı ne zaman kontrol edeceğini buna göre ayarlar */
function isabetSatiri(i) {
  if (!i) return "";
  if (i.son.oran == null) return '<div class="kucuk">' + __('Bu konuda henüz yeterli öneri geçmişi yok ({0} kapanmış öneri).', [i.son.n]) + '</div>';
  const ok = i.yon === "dustu" ? " ↓" : i.yon === "duzeldi" ? " ↑" : "";
  return '<div class="kucuk isabet">' + __('Usta bu konuyu önerdiği son {0} çağrının {1} tanesinde haklı çıktı ({2}{3}).', [i.son.n, i.son.dogru, yuzde(i.son.oran), i.onceki.oran != null ? __('; önceki {0}: {1}', [i.onceki.n, yuzde(i.onceki.oran)]) : ""]) + ok
    + (i.neden ? ' ' + kac(i.neden) : "") + '</div>';
}
/* Devir sayfasının üstü: yönetici "bu hafta ne yapılacak?" sorusunun cevabını aramasın */
function buHafta(d) {
  const os = d.takvim ? d.takvim.oturumlar.filter(o => o.hafta === 1) : [];
  const isler = [...new Set(os.map(o => `${__v(o.kategori)}: ${o.tur === "kart" ? __('{0} kartı yazar', [o.ogreten]) : o.tur === "kart_taslak" ? __('{0} kart taslağını yazar', [o.ogreten]) : o.tur === "kart_duzelt" ? __('{0} taslağı düzeltir', [o.ogreten]) : o.ogreten + " → " + o.ogrenen}`))];
  const bekleyen = [
    ...d.konular.filter(k => k.asama === 0 && k.devralan_id).map(k => __('{0} ustayı izlesin ({1})', [k.devralan, __v(k.ad)])),
    ...d.maddeler.filter(m => !m.yapildi && m.kod === "acik").map(m => m.metin),
    ...d.maddeler.filter(m => !m.yapildi && m.kod === "gorusme").map(() => __('Bilgi aktarım görüşmesini yapın')),
  ];
  if (!isler.length && !bekleyen.length) return "";
  return ('<div class="kart"><h3>' + __('Bu hafta') + '</h3>\n    ' + (isler.length ? ('<p>' + __('{0} oturum ({1} – {2}): {3}.', [os.length, gunAy(os[0].tarih), gunAy(os.at(-1).tarih), isler.map(kac).join("; ")]) + '</p>') : "") + '\n    ' + (bekleyen.length ? `<ul class="gundem">${bekleyen.map(b => `<li>${kac(b)}</li>`).join("")}</ul>` : "") + '</div>');
}

CIZ.izin = async () => {
  const [izl] = await Promise.all([api("izinler")]);
  const g = d => OrtakZaman.gunEkle(OrtakSaat.kurulumGunu(), d);
  const gruplar = kisiGruplari(p => `<option value="${kacHam(p.id)}" ${ornekKisi(p) ? "selected" : ""}>${kac(p.ad)} · ${VARDIYA[p.vardiya]}</option>`);
  $("#ana").innerHTML = ('\n  ' + yoksaBasligi("izin") + '\n  <p class="alt">' + __('İzni onaylamadan önce bak: bu kişi o tarihlerde yokken hangi işler sahipsiz kalır? Karar senin; araç etkiyi ve varsa daha uygun bir tarihi gösterir.') + '</p>\n  <div class="kart"><div class="sira">\n    <div style="flex:2 1 220px"><label for="ik">' + __('Kişi') + '</label><select id="ik">' + gruplar + '</select></div>\n    <div><label for="ib">' + __('Başlangıç') + '</label><input id="ib" type="date" value="' + g(5) + '"></div>\n    <div><label for="ie">' + __('Bitiş') + '</label><input id="ie" type="date" value="' + g(14) + '"></div>\n    <div style="flex:0 0 auto"><button class="dugme" id="ih">' + __('Kontrol et') + '</button></div></div></div>\n  <div id="is"></div>\n  <div class="kart"><h3>' + __('Kayıtlı izinler') + '</h3>' + (izl.length ? `<ul class="liste">${izl.map(i => `<li>${rozet(i.tur === "rapor" ? "sari" : "gri", i.tur === "rapor" ? __('Rapor') : __('İzin'))}<div class="govde">${kac(i.ad)}<div class="kucuk">${tarih(i.baslangic)} – ${tarih(i.bitis)}</div></div><button type="button" class="dugme kucuk ikincil" data-izin-sil="${kacHam(i.id)}" aria-label="${__a('{0} iznini sil', [kac(i.ad)])}">${__('Sil')}</button></li>`).join("")}</ul>` : ('<p class="kucuk">' + __('Önümüzde kayıtlı izin yok.') + '</p>')) + '</div>');
  async function kontrol() {
    $("#is").innerHTML = "";   // reddedilirse önceki kişinin sonucu ve "İzni kaydet" ekranda kalmasın
    const k = await api("izin/kontrol", {kisi_id: +$("#ik").value, baslangic: $("#ib").value, bitis: $("#ie").value}, {okuma: true});
    const renk = {dikkat: "kirmizi", uyari: "sari", uygun: "yesil"}[k.karar];
    $("#is").innerHTML = ('<div class="not ' + (k.karar === "uygun" ? "" : "uyari") + '">' + rozet(renk, {dikkat: __('Dikkat'), uyari: __('Uyarı'), uygun: __('Uygun')}[k.karar]) + ' <b>' + __('{0}, {1} – {2} ({3} gün).', [kac(k.kisi.ad), tarih(k.baslangic), tarih(k.bitis), k.gun]) + '</b> ' + kac(k.mesaj) + '</div>\n      ' + (k.alternatif ? ('<div class="kart"><b>' + __('Daha uygun tarih:') + '</b> ' + tarih(k.alternatif.baslangic) + ' – ' + tarih(k.alternatif.bitis) + ' <span class="kucuk">' + __('({0}; sorun puanı {1} → {2})', [k.alternatif.fark_gun > 0 ? __('{0} gün sonra', [k.alternatif.fark_gun]) : __('{0} gün önce', [-k.alternatif.fark_gun]), k.sorun_puani, k.alternatif.sorun_puani]) + '</span>\n        <p><button class="dugme kucuk ikincil" id="ia">' + __('Bu tarihleri dene') + '</button></p></div>') : "") + '\n      <div class="kart"><h3>' + __('Bildiği konular') + '</h3>' + (k.konular.length ? `<ul class="liste">${k.konular.map(x => ('<li>' + rozet(x.durum === "yedeksiz" ? "kirmizi" : x.durum === "tek kişi" ? "sari" : "yesil", x.durum === "güvenli" ? __('Yedekli') : x.durum === "yedeksiz" ? __('Yedeksiz') : __('Tek kişi')) + '\n        <div class="govde"><b>' + kac(x.ad) + '</b> <span class="kucuk">' + __('· kritiklik {0} · günde {1} çağrı', [x.kritiklik, sy(x.gunluk_cagri)]) + '</span>\n        <div class="kucuk">' + __('Geride: {0}', [x.kalan.length ? x.kalan.map(kac).join(", ") : __('kimse')]) + (x.izindeki_yedekler.length ? ' ' + __('· aynı dönemde izinde: {0}', [x.izindeki_yedekler.map(kac).join(", ")]) : "") + (x.vardiya_bosalir ? (' ' + __('· kendi vardiyasında bilen kalmıyor')) : "") + (x.kart_var ? (' ' + __('· yazılı çözüm var')) : "") + '</div></div></li>')).join("")}</ul>` : ('<p class="kucuk">' + __('Bu kişi son 90 günde düzenli çağrı çözmemiş; izni haritayı etkilemiyor.') + '</p>')) + '\n        ' + (k.cakisan_izinler.length ? ('<p class="kucuk">' + __('Aynı dönemde izinde olanlar: {0}', [k.cakisan_izinler.map(i => kac(i.ad) + " (" + tarih(i.baslangic) + " – " + tarih(i.bitis) + ")").join(", ")]) + '</p>') : "") + '\n        <p><button class="dugme ' + (k.karar === "uygun" ? "" : "ikincil") + '" id="ikay">' + __('İzni kaydet') + '</button> <span class="kucuk">' + __('Kaydedilen izin atamaları, risk haritasını ve diğer kontrolleri etkiler.') + '</span></p></div>');
    if ($("#ia")) $("#ia").onclick = () => { $("#ib").value = k.alternatif.baslangic; $("#ie").value = k.alternatif.bitis; kontrol(); };
    $("#ikay").onclick = async () => { await api("izin/kaydet", {kisi_id: +$("#ik").value, baslangic: $("#ib").value, bitis: $("#ie").value}); bildir($("#ie").value < gunSonra(0) ? __('İzin kaydedildi. Bitiş günü geçtiği için listede görünmez.') : __('İzin kaydedildi.')); T = await api("tanimlar"); git("izin"); };
  }
  $("#ana").onclick = async e => {
    const b = e.target.closest("[data-izin-sil]"); if (!b) return;
    if (b.dataset.onay !== "1") { b.dataset.onay = "1"; b.textContent = __('Silinsin mi? Yeniden tıkla'); return; }
    b.disabled = true;
    await api(`izin/${b.dataset.izinSil}/sil`, {}); bildir(__('İzin silindi.')); T = await api("tanimlar"); git("izin");
  };
  $("#ih").onclick = kontrol; kontrol();
};

function takipKart(t) {
  if (!t.var) return ('<div class="kart"><h3>' + __('Kayıtlı plan') + '</h3><p class="kucuk">' + __('Henüz kaydedilmiş bir plan yok. Planı çıkarıp “Bu planı kaydet” dersen, uygulanıp uygulanmadığını buradan takip edebilirsin.') + '</p></div>');
  const etiket = {[__('yetkin oldu')]: "yesil", [__('başladı')]: "sari", [__('yazıldı')]: "yesil", "yetkin oldu": "yesil", "başladı": "sari", "henüz çözmedi": "kirmizi", "yazıldı": "yesil", "yazılmadı": "kirmizi"};
  return ('<div class="kart"><h3>' + __('Kayıtlı planın takibi') + '</h3>\n    <p class="kucuk">' + __('Plan tarihi {0}. Eğitimde ölçü: öğrenen kişi plan tarihinden sonra o konuda en az 3 çağrı çözdü mü? Kartta: konu için kart ya da otomatik çözüm yazıldı mı?', [tarih(t.plan_tarihi)]) + '</p>\n    <div class="izgara"><div class="olcu"><b>' + yuzde(t.tutma_orani) + '</b><span>' + __('Planın tutma oranı ({0}/{1})', [t.tamamlanan, t.toplam]) + '</span></div>\n      <div class="olcu"><b>' + t.konular.filter(k => k.hedefe_ulasti).length + '/' + t.konular.length + '</b><span>' + __('Hedef puana inen konu') + '</span></div></div>\n    <ul class="liste">' + t.satirlar.map(s => ('<li>' + rozet(etiket[s.sonuc], s.sonuc) + '<div class="govde"><b>' + kac(s.kategori) + '</b> <span class="kucuk">· ' + (s.tur === "kart" ? __('kart: {0}', [kac(s.ogreten || "-")]) : (s.tur === "tazeleme" ? "tazeleme: " : s.tur === "gecis" ? (__('geçiş eğitimi:') + ' ') : (__('eğitim:') + ' ')) + kac(s.ogreten || "-") + " → " + kac(s.ogrenen)) + '</span>\n      ' + (s.tur !== "kart" ? ('<div class="kucuk">' + __('Plandan sonra {0} çağrı çözdü{1}', [s.cozulen, s.ortanca_sure ? __(', genelde {0} dk', [s.ortanca_sure]) : ""]) + '</div>') : "") + '</div>\n      <span style="white-space:nowrap" title="' + __a('Plan anı → hedef → bugün') + '"><span class="puan ' + sev(s.puan_once) + '">' + s.puan_once + '</span><span class="ok">→</span><span class="puan ' + sev(s.puan_simdi) + '">' + s.puan_simdi + '</span></span></li>')).join("") + '</ul>\n    <p class="kucuk">' + __('Sağdaki sayılar: plan anındaki puan → bugünkü puan. Hedefe inemeyen konularda hangi satırın tutmadığına bak.') + '</p>\n    ' + (t.simule ? "" : ('<div class="not uyari">' + __('Plan yeni kaydedildi; henüz sonucu yok. Demo için planın 30 gün önce kaydedildiğini ve uygulandığını varsayarak o dönemin çağrılarını üretebilirsin. Bazı satırlar tutmayabilir.') + '</div><p><span class="demo-etiket" title="' + __a('Gösterim içindir; gerçek kullanımda bu düğme yok') + '">' + __('Demo') + '</span> <button class="dugme ikincil" id="psim">' + __('30 gün sonrasını simüle et') + '</button></p>')) + '</div>');
}

/* Hesap düğmesi geri bildirimi: sonuç aynı çıksa bile basıldığı belli olsun */
async function dugmeyleHesapla(dugme, is, ileti, hedef) {
  const eski = dugme.textContent;
  dugme.disabled = true; dugme.textContent = __('Hesaplanıyor…');
  try {
    try { await is(); } catch (e) {
      // Girdi geçersizse eski sonuç ekranda kalmaz: kutudaki değerle sonuç birbirini tutmalı
      if (e instanceof Eskidi || !hedef) throw e;
      $(hedef).innerHTML = ('<div class="not uyari">' + kac(e.message) + '</div>'); return;
    }
    bildir(ileti());
    if (hedef) { const h = $(hedef); h.classList.remove("yenilendi"); void h.offsetWidth; h.classList.add("yenilendi"); h.scrollIntoView({behavior: "smooth", block: "start"}); }
  }
  finally { dugme.disabled = false; dugme.textContent = eski; }
}

/* ---------------------------------------------------------------- Ya giderse */
CIZ.giderse = async (ad) => {
  // Doğrudan sekmeden gelinirse boş sayfa yerine en riskli konunun ustasıyla başla
  let varsayilan = false;
  if (!ad) {
    try { ad = (await api("risk")).konular.find(k => k.en_cok_cozen)?.en_cok_cozen.ad; varsayilan = !!ad; }
    catch (e) { if (e instanceof Eskidi) throw e; /* kullanıcı başka ekrana geçti: bu sayfayı yazma. Başka hatada boş kalır */ }
  }
  const gruplar = kisiGruplari(p => `<option value="${kacHam(p.id)}" ${p.ad === ad || (ad === ORNEK_KISI[0] && ornekKisi(p)) ? "selected" : ""}>${kac(p.ad)} · ${kac(p.rol)}</option>`);
  $("#ana").innerHTML = ('\n  ' + yoksaBasligi("giderse") + '\n  <p class="alt">' + __('Bu kişi bir süre hiç olmazsa (ayrılık, uzun rapor) hangi işler sahipsiz kalır, çağrılar ne kadar fazla bekler?') + '</p>\n  <div class="kart"><div class="sira">\n    <div style="flex:2 1 220px"><label for="gk">' + __('Kişi') + '</label><select id="gk">' + gruplar + '</select></div>\n    <div><label for="gg">' + __('Kaç gün yok?') + '</label><input id="gg" type="number" min="1" max="365" value="21"></div>\n    <div><label for="gm">' + __('Bekleme maliyeti (TL/dk)') + '</label><input id="gm" type="number" min="0" value="0"></div>\n    <div style="flex:0 0 auto"><button class="dugme" id="gh">' + __('Hesapla') + '</button></div></div>\n    <p class="kucuk">' + __('Maliyet isteğe bağlıdır; bir çağrının beklediği her dakikanın işe maliyetini sen girersin.') + '</p>\n    ' + (varsayilan ? ('<p class="kucuk">' + __('Örnek olarak en riskli konunun ustası seçildi; başka birini seçip {0}Hesapla{1}\'ya bas.', ['<b>', '</b>']) + '</p>') : "") + '</div>\n  <div id="gs"></div>');
  async function hesapla() {
    const y = await api("ya-giderse", {kisi_id: +$("#gk").value, gun: sayiOku("#gg", 1, 365, {tam: true}), dakika_maliyeti: sayiOku("#gm", 0, 100000, {bos: 0})}, {okuma: true});
    $("#gs").innerHTML = ('\n    <div class="not ' + (y.yedeksiz_kalan.length ? "uyari" : "") + '"><b>' + kac(y.ozet) + '</b>' + (y.ayrilacaklar.length ? ('<br><span class="kucuk">' + __('Devri süren {0} bu süre bitmeden ayrılacağı için yedek sayılmadı.', [y.ayrilacaklar.map(a => kac(a.ad) + " (" + kisaTarih(a.cikis_tarihi) + ")").join(", ")]) + '</span>') : "") + '</div>\n    <div class="izgara">\n      <div class="olcu"><b style="color:var(--kirmizi)">' + y.yedeksiz_kalan.length + '</b><span>' + __('Yedeksiz kalan konu') + '</span></div>\n      <div class="olcu"><b>' + sy(y.beklenen_cagri) + '</b><span>' + __('Bu sürede ona düşecek çağrı') + '</span></div>\n      <div class="olcu"><b>' + __('{0} sa', [sy(y.ek_saat)]) + '</b><span>' + __('Beklenen ek bekleme') + '</span></div>\n      ' + (y.dakika_maliyeti ? ('<div class="olcu"><b>' + y.tl_etkisi.toLocaleString("tr-TR") + ' ₺</b><span>' + __('Ek beklemenin maliyeti') + '</span></div>') : "") + '\n      <div class="olcu"><b>' + y.ozet_once.kirmizi + '<span class="ok">→</span>' + y.ozet_sonra.kirmizi + '</b><span>' + __('Yüksek riskli konu sayısı') + '</span></div>\n    </div>\n    <div class="kart"><h3>' + __('Etkilenen konular') + '</h3>\n      ' + (y.etkilenen.length ? `<ul class="liste">${y.etkilenen.map(e => ('<li>\n        <span style="white-space:nowrap"><span class="puan ' + e.seviye_once + '">' + e.puan_once + '</span><span class="ok">→</span><span class="puan ' + e.seviye_sonra + '">' + e.puan_sonra + '</span></span>\n        <div class="govde"><b>' + kac(e.ad) + '</b> ' + (e.yedeksiz ? rozet("kirmizi", __('Yedeksiz')) : "") + ' ' + (e.kart_var ? "" : rozet("gri", __('Yazılı çözüm yok'))) + '\n        <div class="kucuk">' + __('Bu konunun {0} çözüyor · geride {1} · {2} çağrı, süre ×{3} → +{4} dk', [yek(e.pay, "ini"), e.kalan_yetkin ? e.kalan_yetkinler.map(kac).join(", ") : __('bilen yok'), sy(e.beklenen_cagri), sy(e.sure_carpani), e.ek_dakika]) + (e.ayrilan_cozum ? ' · ' + __('ayrılan kişilerin son 90 günde çözdüğü {0} çağrının benzerleri kalanlara dağıtıldı', [e.ayrilan_cozum]) : '') + '</div></div></li>')).join("")}</ul>`
        : ('<p class="kucuk">' + __('Bu kişi son 90 günde çağrı çözmemiş; gidişi haritayı değiştirmiyor.') + '</p>')) + '\n    </div>\n    ' + (y.otomasyonlar.length ? ('<div class="kart"><h3>' + __('Bakımını yaptığı otomasyonlar') + '</h3><p class="kucuk">' + __('Çağrı çözmek dışında da ona bağlı işler var: bu otomatik çözümler bozulursa (sistem güncellemesi, şifre değişikliği…) düzeltecek kişi o. Yokken bozulan otomatik çözüm askıya düşer ve çağrılar insana döner.') + '</p>\n      <ul class="liste">' + y.otomasyonlar.map(a => `<li>${rozet("mor", {talep: __('Talep'), onarim: __('Onarım'), paket: __('İK paketi'), taslak: __('Taslak')}[a.tur])}<div class="govde">${kac(a.ad)}</div></li>`).join("") + '</ul></div>') : "") + '\n    <details class="kart"><summary><b>' + __('Hesabın varsayımları') + '</b></summary>\n      <ul><li>' + __('Beklenen çağrı = konunun günlük çağrı sayısı × gün × kişinin o konudaki payı.') + '</li>\n      <li>' + __('Çözüm süresi çarpanı: geride bilen biri varsa 1,1 · yoksa ama yazılı çözüm varsa 1,5 · ikisi de yoksa 2,5.') + '</li>\n      <li>' + __('Ek bekleme = beklenen çağrı × konunun temel çözüm süresi × (çarpan − 1).') + '</li></ul></details>\n    <div class="kart"><h3>' + __('Ayrılıyorsa: devri başlat') + '</h3>\n      <p class="kucuk">' + __('Devir bir rapor değil, son çalışma gününe kadar süren bir süreç: her konu için bir devralan seçilir; devralan önce izler, sonra usta yanındayken çözer, sonra tek başına. İlerleme gerçek çağrılarla ölçülür.') + '</p>\n      <div class="sira"><div><label for="gct">' + __('Son çalışma günü') + '</label><input id="gct" type="date" value="' + gunSonra(21) + '" min="' + gunSonra(1) + '"></div>\n        <div style="flex:0 0 auto"><button class="dugme" id="gdv">' + __('Devri başlat') + '</button></div></div></div>\n    <p><button class="dugme ikincil" data-sayfa="plan" data-veri="60">' + __('Bu riski düşürecek eğitim planını çıkar') + '</button></p>');
    $("#gdv").onclick = async () => {
      try { const d = await api("devir-sureci", {kisi_id: +$("#gk").value, cikis_tarihi: $("#gct").value}); git("devir", String(d.id)); }
      catch (err) { if (err instanceof Eskidi) return; bildir(err.message); }
    };
  }
  $("#gh").onclick = () => dugmeyleHesapla($("#gh"), hesapla,
    () => __('{0} için yeniden hesaplandı.', [$("#gk").selectedOptions[0].textContent.split(" · ")[0]]), "#gs");
  if (ad) hesapla();
};

/* ---------------------------------------------------------------- Plan */
function sonrakiPazartesi() {
  const d = new Date(); d.setDate(d.getDate() + ((8 - d.getDay()) % 7 || 7));
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
}
// Takvimde elle yapılan değişiklikler: haftaya özel sınır (0 = ötelendi) ve o hafta olmayan kişiler.
// Sayfa yenilenince sıfırlanır; kalıcı hali Excel çıktısıdır.
const planDeg = {hafta_sinir: {}, kisi_yok: []};
let planGor = "takvim", sonTakvim = null;
function planIstegi() {
  return {butce_saat: sayiOku("#pb", 0, 500, {tam: true}), yontem: $("#py").value, haftalik_sinir: sayiOku("#tsin", 0.5, 40),
          oturum_saat: +$("#tot").value, gunluk_oturum: +$("#tgo").value, calisma_gunu: +$("#tcg").value,
          baslangic: $("#tbas").value || null, hafta_sinir: planDeg.hafta_sinir, kisi_yok: planDeg.kisi_yok};
}
/* Bağlantıyla indirilen dosyaya X-Dil başlığı eklenemez: dil adreste gider */
const indir = yol => "/api/" + yol + (window.DIL === "en" ? (yol.includes("?") ? "&" : "?") + "lang=en" : "");
function csvAdresi() {
  const {hafta_sinir, kisi_yok, ...r} = planIstegi();
  const q = new URLSearchParams(Object.entries(r).filter(([, v]) => v !== null));
  if (Object.keys(hafta_sinir).length || kisi_yok.length) q.set("degisiklik", JSON.stringify({hafta_sinir, kisi_yok}));
  return indir("egitim-plani/takvim.csv?" + q.toString());
}
function degisiklikSeridi(t) {
  const adi = id => (t.kisiler.find(k => k.kisi_id === id) || T.kisiler.find(k => k.id === id) || {ad: "#" + id}).ad;
  const bitisGunu = h => { const d = new Date(haftaTarihi(t, h) + "T12:00:00"); d.setDate(d.getDate() + t.ayarlar.calisma_gunu - 1); return d.toISOString().slice(0, 10); };
  const metin = ([a, b]) => (a === b ? __('{0}. hafta', [a]) : __('{0}.–{1}. hafta', [a, b])) + ` (${kisaTarih(haftaTarihi(t, a))} – ${kisaTarih(bitisGunu(b))})`;
  const durdu = araliklar(Object.entries(planDeg.hafta_sinir).filter(([, v]) => +v === 0).map(([h]) => +h));
  const saatler = Object.entries(planDeg.hafta_sinir).filter(([, v]) => +v > 0);
  const kisiler = [...new Set(planDeg.kisi_yok.map(([k]) => k))];
  const p = [
    ...durdu.map(r => ('<button class="cip" data-dsil="hr:' + r[0] + ':' + r[1] + '" title="' + __a('Geri al') + '">' + __('Eğitim durdu: {0} ✕', [metin(r)]) + '</button>')),
    ...saatler.map(([h, v]) => ('<button class="cip" data-dsil="h:' + kac(h) + '" title="' + __a('Geri al') + '">' + __('{0}. hafta kişi başı {1} sa ✕', [kac(h), sy(+v)]) + '</button>')),
    ...kisiler.flatMap(k => araliklar(planDeg.kisi_yok.filter(([kk]) => kk === k).map(([, h]) => h))
      .map(r => ('<button class="cip" data-dsil="kr:' + kac(k) + ':' + r[0] + ':' + r[1] + '" title="' + __a('Geri al') + '">' + __('{0} yok: {1} ✕', [kac(adi(k)), metin(r)]) + '</button>')))];
  return p.length ? ('<div class="not degisiklik"><b>' + __('Elle değişiklikler:') + '</b> ' + p.join(" ") + ' <button class="dugme kucuk ikincil" data-dsil="hepsi">' + __('Hepsini geri al') + '</button></div>') : "";
}
const kisaTarih = iso => { const d = new Date(iso + "T12:00:00"); return d.toLocaleDateString("tr-TR", {day: "numeric", month: "long", ...yilEki(d)}); };
const gunAy = iso => new Date(iso + "T12:00:00").toLocaleDateString("tr-TR", {weekday: "short", day: "numeric", month: "short"});
function takvimOzeti(t) {
  if (!t.oturumlar.length) return "";
  const d = t.darbogaz;
  return __('Takvim {0} hafta sürer, {1} tarihinde biter. Süreyi', [t.hafta_sayisi, kisaTarih(t.bitis)]) + ' <b>' + kac(d.ad) + '</b> ' + __('belirliyor: toplam {0} saat eğitimde ({1}{2}{3}). Haftalık sınırı artırmak ya da onun öğreteceği konuyu başka biriyle paylaştırmak takvimi kısaltır.', [sy(d.toplam), d.verdigi ? __('{0} saat veriyor', [sy(d.verdigi)]) : "", d.verdigi && d.aldigi ? ", " : "", d.aldigi ? __('{0} saat alıyor', [sy(d.aldigi)]) : ""]);
}
function haftaKontrolleri(t, h, os) {
  const sinir = planDeg.hafta_sinir[h] ?? t.ayarlar.haftalik_sinir;
  return ('<div class="hafta-ayar">\n    <span class="saat-ayar"><span class="kucuk">' + __('Bu hafta kişi başı') + '</span>\n      <button class="dugme kucuk ikincil" data-hsaat="' + h + '" data-fark="-' + t.ayarlar.oturum_saat + '" aria-label="' + __a('{0}. hafta saati azalt', [h]) + '" ' + (sinir <= t.ayarlar.oturum_saat ? "disabled" : "") + '>−</button>\n      <b>' + __('{0} sa', [sy(sinir)]) + '</b>\n      <button class="dugme kucuk ikincil" data-hsaat="' + h + '" data-fark="' + t.ayarlar.oturum_saat + '" aria-label="' + __a('{0}. hafta saati artır', [h]) + '" ' + (sinir >= 40 ? "disabled" : "") + '>+</button></span>\n    <details class="degistir"><summary>' + __('Durdur ya da izin ekle…') + '</summary>\n      <div class="sira">\n        <div><label for="dk' + h + '">' + __('Kim') + '</label><select id="dk' + h + '" data-dk="kim"><option value="">' + __('Herkes: eğitimi durdur') + '</option>' + t.kisiler.map(k => ('<option value="' + kacHam(k.kisi_id) + '">' + __('{0} izinde / yok', [kac(k.ad)]) + '</option>')).join("") + '</select></div>\n        <div><label for="ds' + h + '">' + __('Ne kadar') + '</label><select id="ds' + h + '" data-dk="sure"><option value="1">' + __('Yalnız bu hafta') + '</option>' + [2, 3, 4].map(n => `<option value="${n}">${__('{0} hafta', [n])}</option>`).join("") + '<option value="tarih">' + __('Şu tarihte yeniden başla…') + '</option></select></div>\n        <div data-dk-tarih hidden><label for="dt' + h + '">' + __('Yeniden başlama tarihi') + '</label><input id="dt' + h + '" type="date" data-dk="tarih" min="' + haftaTarihi(t, h + 1) + '"></div>\n        <div style="flex:0 0 auto"><button class="dugme kucuk" data-uygula="' + h + '">' + __('Uygula') + '</button></div>\n      </div>\n      <p class="kucuk">' + __('{0}. haftadan başlar. Takvim hafta hafta çalışır: seçilen tarihin düştüğü hafta yeniden başlama haftasıdır.', [h]) + '</p></details>\n  </div>');
}
// Takvimin h. haftasının pazartesisi (ISO) ve bir tarihin düştüğü hafta numarası
function haftaTarihi(t, h) { const d = new Date(t.ayarlar.baslangic + "T12:00:00"); d.setDate(d.getDate() + (h - 1) * 7); return d.toISOString().slice(0, 10); }
function tarihHaftasi(t, iso) { return Math.floor((new Date(iso + "T12:00:00") - new Date(t.ayarlar.baslangic + "T12:00:00")) / 864e5 / 7) + 1; }
// Ardışık haftaları aralığa topla: [2,3,4,7] → [[2,4],[7,7]]
function araliklar(haftalar) {
  const a = [...new Set(haftalar)].sort((x, y) => x - y), r = [];
  for (const h of a) { const son = r.at(-1); if (son && son[1] === h - 1) son[1] = h; else r.push([h, h]); }
  return r;
}
function takvimGorunumu(t) {
  const haftalar = new Map();
  const son = Math.max(t.hafta_sayisi, ...Object.keys(planDeg.hafta_sinir).map(Number).filter(h => h <= t.hafta_sayisi + 1), ...planDeg.kisi_yok.map(([, h]) => h).filter(h => h <= t.hafta_sayisi));
  for (let h = 1; h <= son; h++) haftalar.set(h, []);
  for (const o of t.oturumlar) haftalar.get(o.hafta).push(o);
  const biten = h => t.konular.filter(k => k.bitis_haftasi === h);
  return [...haftalar].map(([h, os]) => {
    if (!os.length) {
      const otelendi = +planDeg.hafta_sinir[h] === 0;
      return ('<div class="kart hafta bos"><h3>' + __('{0}. hafta', [h]) + ' <span class="kucuk">· ' + (otelendi ? __('ötelendi, eğitim yok') : __('oturum yok')) + '</span></h3>\n        ' + (otelendi ? ('<button class="dugme kucuk ikincil" data-dsil="h:' + h + '">' + __('Geri al') + '</button>') : ('<p class="kucuk">' + __('Bu haftaya sığan oturum kalmadı (sınır ya da izin).') + '</p>')) + '</div>');
    }
    const gunler = new Map();
    for (const o of os) { if (!gunler.has(o.tarih)) gunler.set(o.tarih, []); gunler.get(o.tarih).push(o); }
    const pzt = new Date(t.ayarlar.baslangic + "T12:00:00"); pzt.setDate(pzt.getDate() + (h - 1) * 7);
    const son = new Date(pzt); son.setDate(son.getDate() + t.ayarlar.calisma_gunu - 1);
    const iso = d => d.toISOString().slice(0, 10);
    // İlk iki hafta açık; sonrakiler başlığıyla kapalı durur (telefonda plan 12 bin px'ti).
    const bas = (__('{0}. hafta', [h]) + ' <span class="kucuk">' + __('· {0} – {1} · {2} oturum, {3} saat', [kisaTarih(iso(pzt)), kisaTarih(iso(son)), os.length, sy(os.reduce((a, o) => a + o.saat, 0))]) + '</span>');
    const acik = h <= 2, kap = acik ? "</div>" : "</details>";
    return `${acik ? `<div class="kart hafta"><h3>${bas}</h3>` : `<details class="kart hafta acilir"><summary><b>${bas}</b></summary>`}
      ${[...gunler].map(([g, gos]) => `<div class="gun"><div class="gun-ad">${gunAy(g)}</div><ul class="oturumlar">${gos.map(o => `<li>
        <b>${kac(o.kategori)}</b> <span class="kucuk">${__('{0} sa', [sy(o.saat)])}${o.parca_sayisi > 1 ? ` · ${o.parca}/${o.parca_sayisi}` : ""}</span><br>
        ${planCumlesi(o)}${(o.gundem || []).length ? `<ul class="gundem">${o.gundem.map(m => `<li>${kac(m)}</li>`).join("")}</ul>` : ""}</li>`).join("")}</ul></div>`).join("")}
      ${haftaKontrolleri(t, h, os)}
      ${biten(h).length ? ('<p class="kucuk tamam">' + __('Bu hafta tamamlanır: {0}', [biten(h).map(k => `<b>${kac(k.kategori)}</b> (${k.puan_once} → ${k.puan_sonra})`).join(", ")]) + '</p>') : ""}
    ${kap}`;
  }).join("");
}
function kisiGorunumu(t) {
  return ('<div class="kart"><h3>' + __('Kimin ne kadar saati gidiyor?') + '</h3>\n    <p class="kucuk">' + __('Eğitim veren de alan da o saatte işinin başında değildir. Üst sıradakiler takvimi uzatan kişilerdir.') + '</p>\n    <div class="tablo-sar"><table><thead><tr><th>' + __('Kişi') + '</th><th class="sayi">' + __('Veriyor') + '</th><th class="sayi">' + __('Alıyor') + '</th><th class="sayi">' + __('Toplam') + '</th><th class="sayi">' + __('Hafta') + '</th></tr></thead><tbody>\n    ' + t.kisiler.map(k => `<tr><td>${kac(k.ad)}</td><td class="sayi">${k.verdigi ? sy(k.verdigi) : "-"}</td><td class="sayi">${k.aldigi ? sy(k.aldigi) : "-"}</td><td class="sayi"><b>${sy(k.toplam)}</b></td><td class="sayi">${k.hafta_sayisi}</td></tr>`).join("") + '\n    </tbody></table></div></div>');
}

// Plan satırları adım adımdır; aynı konu birkaç satırda geçer. Ekranda konu konu toplanır.
function planKonulari(satirlar) {
  const m = new Map();
  for (const s of satirlar) {
    if (!m.has(s.kategori_id)) m.set(s.kategori_id, {kategori_id: s.kategori_id, kategori: s.kategori, once: s.puan_once, sonra: s.puan_sonra, saat: 0, adimlar: []});
    const g = m.get(s.kategori_id); g.saat += s.saat; g.adimlar.push(s);
  }
  return [...m.values()];
}
function planCumlesi(s) {
  const o = `<b>${kac(s.ogreten || "-")}</b>`, l = `<b>${kac(s.ogrenen || "-")}</b>`;
  return {kart: __('{0} çözümü adım adım karta yazar; herkes okuyabilir.', [o]),
          kart_taslak: __('{0} eski vakalara bakarak çözüm yollarını karta taslak olarak yazar; yazarken öğrenir.', [o]),
          kart_duzelt: __('{0} ile {1} taslağı birlikte okur, {2} eksikleri düzeltir; kart yayımlanır.', [o, l, o]),
          egitim: __('{0} öğretir, {1} öğrenir.', [o, l]),
          tazeleme: __('{0} ile {1} eski bilgiyi tazeler ({2} bu işi eskiden yapıyordu).', [o, l, l]),
          gecis: __('{0} yeni sistemi {1} ile birlikte uygular.', [o, l])}[s.tur] || kac(s.neden);
}
function planOzeti(p) {
  if (!p.satirlar.length) return __('Bu bütçeyle yapılabilecek bir adım yok; bütçeyi artırın.');
  const say = t => p.satirlar.filter(s => s.tur === t).length, konu = planKonulari(p.satirlar).length;
  const parca = [say("kart") && __('{0} konunun çözümü karta yazılır', [say("kart")]), say("egitim") && __('{0} kişiye toplam {1} yeni konu öğretilir', [new Set(p.satirlar.filter(s => s.tur === "egitim").map(s => s.ogrenen_id)).size, say("egitim")]),
    say("tazeleme") && __('{0} kişinin eski bilgisi tazelenir', [say("tazeleme")]), say("gecis") && __('{0} kişi yeni sisteme geçirilir', [say("gecis")])].filter(Boolean);
  return __('{0} saatlik eğitimle {1} konuda iş yapılır: {2}. Sonuçta yüksek riskli (kırmızı) konu sayısı {3} {4}, ortalama risk {5} {6} iner. Önce en riskli konular ele alınır; en ucuz adım genelde çözümü karta yazmaktır (2 saat).', [sy(p.kullanilan_saat), konu, parca.join(", "), sek(p.ozet_once.kirmizi, "den"), sek(p.ozet_sonra.kirmizi, "e"), sek(p.ozet_once.ortalama, "den"), sek(p.ozet_sonra.ortalama, "e")]);
}
CIZ.plan = async (butce) => {
  $("#ana").innerHTML = ('\n  <h2>' + __('Eğitim planı') + '</h2>\n  <p class="alt">' + __('Elindeki eğitim saatiyle, tek kişiye bağlı işleri en çok azaltacak adımları seçer: kim, neyi, kime öğretecek ve sonunda ne değişecek.') + '</p>\n  <details class="kart"><summary><b>' + __('Plan hangi adımları kullanır?') + '</b></summary>\n    <ul><li>' + __('{0}Karta yaz{1}: işi bilen kişi, eski çağrılardaki çözüm yollarını adım adım yazıya döker (kart = konunun yazılı çözüm talimatı). Süresini sen girersin.', ['<b>', '</b>']) + '</li>\n    <li>' + __('{0}Öğret{1}: usta ile öğrenen önce kartı okur, sonra konunun eski çağrılarının üzerinden geçer (belirti → teşhis → çözüm), sonra sıradaki gerçek çağrıyı öğrenen usta yanındayken çözer. Öğrenen 3 çağrıyı tek başına kapatınca konuyu “biliyor” sayılır. Süresini sen girersin.', ['<b>', '</b>']) + '</li>\n    <li>' + __('{0}Tazele{1} (öğretmenin üçte biri): eskiden bu işi yapan ama uzun süredir yapmayan birinin bilgisi tazelenir.', ['<b>', '</b>']) + '</li>\n    <li>' + __('{0}Yeni sisteme geçir{1} (öğretmenin yarısı): sistem değiştiyse, eski sistemde bu işi yapan yenisine alıştırılır.', ['<b>', '</b>']) + '</li></ul></details>\n  <div class="kart"><div class="sira">\n    <div><label for="pb">' + __('Eğitim bütçesi (saat)') + '</label><input id="pb" type="number" min="0" max="500" value="' + (+butce || 60) + '"></div>\n    <div><label for="py">' + __('Yöntem') + '</label><select id="py"><option value="optimum">' + __('Optimizasyon') + '</option><option value="kural">' + __('Basit kural') + '</option></select></div>\n    <div style="flex:0 0 auto"><button class="dugme" id="ph">' + __('Planı çıkar') + '</button></div></div>\n    <details class="ayarlar" open><summary>' + __('Takvim ayarları') + ' <span class="kucuk" id="pozet"></span></summary>\n      <p class="kucuk">' + __('Depoda personel iş varken uzun süre eğitime çekilemez. Takvim adımları kısa oturumlara böler ve kişi başı sınırı aşmadan haftalara yayar. Sınır, eğitim veren ve alan için ayrı ayrı geçerlidir.') + '</p>\n      <div class="sira">\n        <div><label for="tsin">' + __('Kişi başı haftada en fazla (saat)') + '</label><input id="tsin" type="number" min="0.5" max="40" step="0.5" value="2"></div>\n        <div><label for="tot">' + __('Oturum süresi') + '</label><select id="tot">' + [0.5, 1, 1.5, 2, 3, 4].map(h => `<option value="${h}"${h === 1 ? " selected" : ""}>${h < 1 ? __('{0} dk', [h * 60]) : __('{0} saat', [sy(h)])}</option>`).join("") + '</select></div>\n        <div><label for="tgo">' + __('Kişi başı günde en fazla') + '</label><select id="tgo">' + [1, 2, 3, 4].map(n => `<option value="${n}"${n === 1 ? " selected" : ""}>${__('{0} oturum', [n])}</option>`).join("") + '</select></div>\n        <div><label for="tcg">' + __('Çalışma günleri') + '</label><select id="tcg"><option value="5" selected>' + __('Pazartesi–Cuma') + '</option><option value="6">' + __('Pazartesi–Cumartesi') + '</option></select></div>\n        <div><label for="tbas">' + __('Başlangıç haftası') + '</label><input id="tbas" type="date" value="' + sonrakiPazartesi() + '"></div>\n      </div></details></div>\n  <details class="kart" id="psure" ' + (butce === "sureler" ? "open" : "") + '><summary><b>' + __('Konu süreleri') + '</b> <span class="kucuk" id="psozet">' + __('· kart yazma ve öğretme saatleri; sen girersin') + '</span></summary>\n    <p class="kucuk">' + __('Plan bu süreleri kullanır. Girmediğin konularda tahmini süre kullanılır ve planda “tahmini süre” diye işaretlenir; yeni açılan bir konunun süresi de girilene kadar tahminidir. Tazeleme öğretmenin üçte biri, yeni sisteme geçiş yarısı sayılır.') + '</p>\n    <div id="pstablo"><p class="kucuk">' + __('Yükleniyor…') + '</p></div></details>\n  <div id="ps"></div><div id="ptk"></div>');
  async function hesapla() {
    const p = await api("egitim-plani", planIstegi());
    const t = p.takvim; sonTakvim = t;
    $("#pozet").textContent = __('· kişi başı haftada {0} sa, {1} saatlik oturum, {2}', [sy(t.ayarlar.haftalik_sinir), sy(t.ayarlar.oturum_saat), t.ayarlar.calisma_gunu === 6 ? __('Pzt–Cmt') : __('Pzt–Cum')]);
    const k = p.karsilastirma, once = p.ozet_once, sonra = p.ozet_sonra;
    $("#ps").innerHTML = ('\n    <div class="izgara">\n      <div class="olcu"><b>' + once.kirmizi + '<span class="ok">→</span><span style="color:var(--yesil)">' + sonra.kirmizi + '</span></b><span>' + __('Yüksek riskli konu') + '</span></div>\n      <div class="olcu"><b>' + sy(once.ortalama) + '<span class="ok">→</span>' + sy(sonra.ortalama) + '</b><span>' + __('Ortalama risk puanı') + '</span></div>\n      <div class="olcu"><b>' + (t.hafta_sayisi ? __('{0} hafta', [t.hafta_sayisi]) : "-") + '</b><span>' + (t.bitis ? __('{0} biter', [kisaTarih(t.bitis)]) : __('Takvim')) + '</span></div>\n      <div class="olcu"><b>' + sy(p.kullanilan_saat) + ' / ' + p.butce_saat + '</b><span>' + __('Kullanılan eğitim saati · öğreten ve öğrenenle birlikte {0} kişi-saat', [sy(t.kisiler.reduce((a, k) => a + k.toplam, 0))]) + '</span></div>\n    </div>\n    <div class="not"><b>' + __('Bu plan ne diyor?') + '</b> ' + planOzeti(p) + (t.oturumlar.length ? ('<p style="margin:.5rem 0 0"><b>' + __('Ne zaman?') + '</b> ' + takvimOzeti(t) + ' ' + __('Kayıtlı izin ve rapor günlerine oturum konmaz.') + '</p>') : "") + (p.devirdekiler || []).map(v => '<p style="margin:.5rem 0 0">' + __('{0} {1} günü ayrılıyor: plana öğretmen ya da öğrenen olarak girmez.', [kac(v.ad), kisaTarih(v.cikis_tarihi)]) + (v.konular.length ? ' ' + __('Yalnız onun bildiği konular devir takviminde öğretilir: {0}.', [v.konular.map(kac).join(", ")]) : "") + '</p>').join("") + ' <span class="kucuk">' + __('Hesaplandı: {0}', [new Date().toLocaleTimeString("tr-TR")]) + '</span></div>\n    ' + (t.oturumlar.length ? ('<div class="gorunum" role="group" aria-label="' + __a('Görünüm') + '">\n      ' + [["takvim", __('Takvim')], ["kisi", __('Kişi kişi')], ["konu", __('Konu konu')]].map(([g, a]) => `<button class="dugme kucuk${planGor === g ? "" : " ikincil"}" data-gor="${g}" aria-pressed="${planGor === g}">${a}</button>`).join("") + '\n      <a class="dugme kucuk ikincil" href="' + kac(csvAdresi()) + '" download>' + __('Excel\'e indir') + '</a></div>\n    <div data-gorunum="takvim" ' + (planGor === "takvim" ? "" : "hidden") + '>' + degisiklikSeridi(t) + takvimGorunumu(t) + '</div>\n    <div data-gorunum="kisi" ' + (planGor === "kisi" ? "" : "hidden") + '>' + kisiGorunumu(t) + '</div>\n    <div data-gorunum="konu" ' + (planGor === "konu" ? "" : "hidden") + '>') : `<div>`) + '\n    <div class="kart"><h3>' + __('Konu konu ne yapılacak?') + '</h3>\n      <p class="kucuk">' + __('Her konuda soldaki puan bugünkü risk, sağdaki bu konunun bütün adımları bitince beklenen risk. Altındaki adımlar o düşüşü birlikte sağlar.') + '</p>\n      ' + (p.satirlar.length ? `<ul class="liste">${planKonulari(p.satirlar).map(g => `<li>
        <span style="white-space:nowrap"><span class="puan ${sev(g.once)}">${g.once}</span><span class="ok">→</span><span class="puan ${sev(g.sonra)}">${g.sonra}</span></span>
        <div class="govde"><b>${kac(g.kategori)}</b> ${rozet("gri", __('{0} saat', [g.saat]))} ${(t.konular.find(k => k.kategori_id === g.kategori_id) || {}).bitis_haftasi ? rozet("mavi", __('{0}. haftada biter', [t.konular.find(k => k.kategori_id === g.kategori_id).bitis_haftasi])) : ""}
          <ol class="adim">${g.adimlar.map(s => ('<li>' + planCumlesi(s) + ' <span class="kucuk">' + __('({0} sa · {1})', [sy(s.saat), kac(s.neden)]) + '</span>\n            ' + (s.sure_tahmini ? ('<button class="cip uyari-cip" data-sure-ac="' + kacHam(s.kategori_id) + '" title="' + __a('Bu konunun süresini sen gir') + '">' + __('tahmini süre · düzelt') + '</button>') : "") + '\n            <details class="icerik"><summary>' + __('Ne yapılacak?') + '</summary>\n              <ul class="gundem">' + (s.gundem || []).map(m => `<li>${kac(m)}</li>`).join("") + '</ul>\n              ' + (s.tur !== "kart" && (s.vakalar || []).length ? ('<p class="kucuk">' + __('Üzerinden geçilecek eski çağrılar:') + '</p><ul class="vakalar">' + s.vakalar.map(v => ('<li><a href="#detay/' + kacHam(v.cagri_id) + '" data-cagri="' + kacHam(v.cagri_id) + '">#' + kac(v.cagri_id) + '</a> <span translate="no">' + kacHam(v.belirti) + '</span><div class="kucuk">' + __('{0} · {1} · bu yol {2} çağrıda kullanıldı', [kac(v.cozen || ""), kac(v.tarih), v.adet]) + '</div><ol class="adim">' + v.adimlar.map(a => `<li>${kac(a)}</li>`).join("") + '</ol></li>')).join("") + '</ul>') : "") + '\n              <p class="kucuk"><b>' + __('Tamamlanınca:') + '</b> ' + kac(s.olcut || "") + '</p></details></li>')).join("")}</ol></div></li>`).join("")}</ul>`
      : ('<p class="kucuk">' + __('Bu bütçeyle yapılabilecek bir adım yok.') + '</p>')) + '\n    </div>\n    </div>\n    <details class="kart"><summary><b>' + __('Nasıl hesaplandı?') + '</b> <span class="kucuk">' + __('(teknik ayrıntı)') + '</span></summary>\n      <p class="kucuk">' + __('Bütçeye sığan adımlar arasından riski en çok düşüren birleşim seçilir. Aynı soru iki yolla çözülür ve karşılaştırılır:') + '</p>\n      <ul class="liste">' + [[__('Basit kural'), __('saat başına en iyi adımı sırayla seçer'), k.kural], [__('Optimizasyon'), __('tüm birleşimleri tarar (sırt çantası)'), k.optimum]].map(([ad, ac, v]) => ('<li><div class="govde"><b>' + ad + '</b> <span class="kucuk">· ' + ac + '</span>\n        <div>' + __('Risk düşüşü') + ' <b>' + sy(v.risk_dususu) + '</b> ' + __('· amaç puanı {0} · {1} saat', [sy(v.amac_puani), v.saat]) + '</div></div></li>')).join("") + '</ul>\n      <p class="kucuk">' + __('Amaç puanı, önce yeşil sınırının (35) üzerindeki riski düşürmeyi ödüllendirir; plan bu yüzden önce kırmızı konulara gider. Optimizasyon {0}amaç puanında{1} hiçbir zaman basit kuraldan kötü çıkmaz; fark bütçe dar olduğunda büyür. Toplam risk düşüşü kuralda daha yüksek görünebilir: kural zaten yeşil olan konuları da düşürür, bu da toplamı şişirir ama riski azaltmaz.', ['<b>', '</b>']) + '</p></details>\n    <p><button class="dugme" id="pkay">' + __('Bu planı kaydet') + '</button> <span class="kucuk">' + __('Kaydedilen plan aşağıda takip edilir: kim öğrenmeye başladı, hangi kart yazıldı, risk hedefe indi mi?') + '</span></p>\n    <div class="kart"><h3>' + __('Plan sonrası harita') + '</h3><ul class="liste">' + p.harita_sonra.slice(0, 10).map(r => `<li>${puanKutu(r)}<div class="govde">${kac(r.ad)} <span class="kucuk">· ${kac(r.birim)}</span></div></li>`).join("") + '</ul>\n      <p class="kucuk">' + __('Varsayım: eğitilen kişi konuyu işi bilen diğer kişilerle eşit paylaşır. İlk 10 konu gösteriliyor.') + '</p></div>');
  }
  async function takipYukle() {
    const t = await api("plan/takip");
    $("#ptk").innerHTML = takipKart(t);
    if ($("#psim")) $("#psim").onclick = async () => { $("#psim").disabled = true; const r = await api("plan/simule", {}); bildir(__('30 gün simüle edildi: {0} çağrı, {1} kart.', [r.uretilen_cagri, r.yazilan_kart])); takipYukle(); };
  }
  $("#ana").onclick = async e => {
    const sa = e.target.closest("[data-sure-ac]");
    if (sa) { $("#psure").open = true; const tr = $("#sure-" + sa.dataset.sureAc); if (tr) { tr.scrollIntoView({behavior: "smooth", block: "center"}); tr.classList.add("yenilendi"); tr.querySelector("input").focus({preventScroll: true}); } return; }
    const gor = e.target.closest("[data-gor]");
    if (gor) {
      planGor = gor.dataset.gor;
      document.querySelectorAll("[data-gor]").forEach(b => { const on = b === gor; b.setAttribute("aria-pressed", on); b.classList.toggle("ikincil", !on); });
      document.querySelectorAll("[data-gorunum]").forEach(d => { d.hidden = d.dataset.gorunum !== gor.dataset.gor; });
      return;
    }
    const ot = e.target.closest("[data-hotele]"), hs = e.target.closest("[data-hsaat]"), ds = e.target.closest("[data-dsil]");
    if (ot) { planDeg.hafta_sinir[ot.dataset.hotele] = 0; return degistir(__('{0}. hafta ötelendi; oturumlar sonraki haftalara kaydı.', [ot.dataset.hotele])); }
    const uy = e.target.closest("[data-uygula]");
    if (uy) {
      const kutu = uy.closest("details"), h = +uy.dataset.uygula, t = sonTakvim;
      const kim = kutu.querySelector('[data-dk="kim"]').value, sure = kutu.querySelector('[data-dk="sure"]').value;
      let n = +sure;
      if (sure === "tarih") {
        const tr = kutu.querySelector('[data-dk="tarih"]').value;
        if (!tr) return bildir(__('Yeniden başlama tarihini seçin.'));
        n = tarihHaftasi(t, tr) - h;
        if (n < 1) return bildir(__('Tarih {0}. haftadan sonra olmalı (en erken {1}).', [h, kisaTarih(haftaTarihi(t, h + 1))]));
        if (n > 52) return bildir(__('En fazla 52 hafta ötelenebilir.'));
      }
      for (let w = h; w < h + n; w++) {
        if (kim) { if (!planDeg.kisi_yok.some(([k, hh]) => k === +kim && hh === w)) planDeg.kisi_yok.push([+kim, w]); }
        else planDeg.hafta_sinir[w] = 0;
      }
      const ad = kim ? kutu.querySelector('[data-dk="kim"]').selectedOptions[0].textContent.replace(/ (?:izinde \/ yok|on leave \/ absent)$/, "") : __('Eğitim');
      return degistir(__('{0} {1} dışarıda; {2} haftası yeniden başlar.', [ad, n === 1 ? __('{0}. hafta', [h]) : __('{0}.–{1}. haftalar', [h, h + n - 1]), kisaTarih(haftaTarihi(t, h + n))]));
    }
    if (hs) {
      const h = hs.dataset.hsaat, v = Math.max(0, Math.min(40, (planDeg.hafta_sinir[h] ?? +$("#tsin").value) + +hs.dataset.fark));
      if (v === +$("#tsin").value) delete planDeg.hafta_sinir[h]; else planDeg.hafta_sinir[h] = v;
      return degistir(__('{0}. hafta kişi başı {1} saat.', [h, sy(v)]));
    }
    if (ds) {
      const [tur, a, b] = ds.dataset.dsil.split(":");
      if (tur === "hepsi") { planDeg.hafta_sinir = {}; planDeg.kisi_yok = []; }
      else if (tur === "h") delete planDeg.hafta_sinir[a];
      else if (tur === "hr") { for (let h = +a; h <= +b; h++) delete planDeg.hafta_sinir[h]; }
      else if (tur === "kr") { const [, k, h1, h2] = ds.dataset.dsil.split(":").map(Number); planDeg.kisi_yok = planDeg.kisi_yok.filter(([kk, h]) => !(kk === k && h >= h1 && h <= h2)); }
      else planDeg.kisi_yok = planDeg.kisi_yok.filter(([k, h]) => !(k === +a && h === +b));
      return degistir(__('Değişiklik geri alındı.'));
    }
    if (e.target.id === "pkay") { await api("egitim-plani", {...planIstegi(), kaydet: true}); bildir(__('Plan kaydedildi.')); takipYukle(); $("#ptk").scrollIntoView({behavior: "smooth"}); }
  };
  $("#ph").onclick = () => dugmeyleHesapla($("#ph"), hesapla,
    () => __('Plan hesaplandı: {0} saat, {1}.', [$("#pb").value || 0, $("#py").selectedOptions[0].textContent.toLowerCase()]), "#ps");
  // Elle değişiklik: yeniden hesapla, kaydırma yerini koru, kısa bildirim
  async function degistir(ileti) {
    const y = scrollY; await hesapla(); scrollTo(0, y); bildir(ileti);
  }
  $("#ana").onchange = e => {
    if (e.target.dataset.dk === "sure") { e.target.closest(".sira").querySelector("[data-dk-tarih]").hidden = e.target.value !== "tarih"; return; }
    const s = e.target.closest("select.kisi-yok");
    if (!s || !s.value) return;
    planDeg.kisi_yok.push([+s.value, +s.dataset.hafta]);
    degistir(__('{0} {1}. hafta eğitimden çıkarıldı.', [s.selectedOptions[0].textContent, s.dataset.hafta]));
  };
  // Takvim ayarı değişince plan yeniden hesaplanır (aynı plan, yeni takvim)
  ["#tsin", "#tot", "#tgo", "#tcg", "#tbas"].forEach(id => { $(id).onchange = () => $("#ph").click(); });
  async function sureYukle(kaydedilen) {
    const L = await api("konu-sureleri");
    const girilen = L.filter(k => k.sure_onay).length;
    $("#psozet").textContent = __('· {0} konudan {1} tanesinin süresi girilmiş', [L.length, girilen]);
    const yarim = yarimlar($("#pstablo")).filter(([s]) => !s.startsWith(`#sure-${kaydedilen} `));
    $("#pstablo").innerHTML = ('<div class="tablo-sar"><table><thead><tr><th>' + __('Konu') + '</th><th class="sayi">' + __('Kartı yazmak (saat)') + '</th><th class="sayi">' + __('Öğretmek (saat)') + '</th><th></th></tr></thead><tbody>\n      ' + L.map(k => ('<tr id="sure-' + k.kategori_id + '"><td>' + kac(k.ad) + '<div class="kucuk">' + kac(k.birim) + (k.acilis ? (' ' + __('· yeni konu')) : "") + '</div></td>\n        <td class="sayi"><input type="number" min="0.5" max="200" step="0.5" value="' + k.kart_saat_etkin + '" data-sk="kart"' + (k.degistirebilir === false ? " disabled" : "") + ' aria-label="' + __a('{0} kart yazma saati', [kac(k.ad)]) + '"></td>\n        <td class="sayi"><input type="number" min="0.5" max="200" step="0.5" value="' + k.ogrenme_saati + '" data-sk="ogr"' + (k.degistirebilir === false ? " disabled" : "") + ' aria-label="' + __a('{0} öğretme saati', [kac(k.ad)]) + '"></td>\n        <td>' + (k.sure_onay ? rozet("yesil", __('Girildi')) : rozet("sari", __('Tahmini'))) + (k.degistirebilir === false ? ' <span class="kucuk">' + __('Başka ekibin konusu: süresini o ekibin lideri değiştirir') + '</span>' : ' <button class="dugme kucuk ikincil" data-sure-kaydet="' + kacHam(k.kategori_id) + '">' + __('Kaydet') + '</button>') + '</td></tr>')).join("") + '\n      </tbody></table></div>');
    yarimKoy(yarim);
  }
  $("#psure").addEventListener("click", async e => {
    const b = e.target.closest("[data-sure-kaydet]"); if (!b) return;
    const tr = b.closest("tr"), kart = +tr.querySelector('[data-sk="kart"]').value, ogr = +tr.querySelector('[data-sk="ogr"]').value;
    try { await api("konu-sureleri/" + b.dataset.sureKaydet, {kart_saat: kart, ogrenme_saati: ogr}); }
    catch (err) { bildir(err.message); return; }
    await sureYukle(b.dataset.sureKaydet); bildir(__('Süre kaydedildi; plan yeniden hesaplanıyor.')); await hesapla();
  });
  hesapla(); takipYukle(); sureYukle().then(() => { if (butce === "sureler") $("#psure").scrollIntoView({behavior: "smooth"}); });
};

/* ---------------------------------------------------------------- Değişimler */
const DURUM_R = {yetkin: ["yesil", __('Biliyor')], ogreniyor: ["sari", __('Öğreniyor')], baslamadi: ["gri", __('Başlamadı')]};
function gecisKart(g) {
  const yk = g.yeni_konu;
  return ('<div class="kart"><h3>' + (g.eski_ad ? kac(g.eski_ad) + ' <span class="ok">→</span> ' : "") + kac(g.yeni_ad) + '</h3>\n    <p class="kucuk">' + __('{0} · geçiş {1} ({2}){3}{4}', [kac(g.birim), kac(g.tarih), g.gun >= 0 ? __('{0} gün önce', [g.gun]) : __('{0} gün sonra', [-g.gun]), g.aciklama ? " · " + kac(g.aciklama) : "", g.anahtar.length ? ' ' + __('· anahtar kullanıcı: {0}', [g.anahtar.map(kac).join(", ")]) : ""]) + '</p>\n    ' + (g.puan != null ? ('<p>' + puanKutu(g) + ' ' + (yk ? (yk.erken_uyari ? rozet("kirmizi", __('Erken uyarı: bilgi tek kişide')) : rozet("mor", __('Geçici puan (veri az)'))) : rozet("gri", __('İzleme dönemi bitti'))) + '\n      <span class="kucuk">' + __('{0} çağrı kapandı · {1} açık', [g.cagri, g.acik_cagri]) + '</span></p>') : "") + '\n    ' + (g.cozenler.length ? ('<div class="kucuk"><b>' + __('Yeni sistemde kim çözüyor?') + '</b></div><ul class="liste">' + g.cozenler.map(c => `<li><div class="govde">${kac(c.ad)}<div class="cubuk" style="margin-top:.25rem"><i style="width:${Math.max(2, c.pay * 100)}%;${c.pay >= .6 ? "background:var(--kirmizi)" : ""}"></i></div></div><span class="kucuk">${c.adet} · ${yuzde(c.pay)}</span></li>`).join("") + '</ul>') : ('<p class="kucuk">' + __('Yeni sistemde henüz kapanan çağrı yok.') + '</p>')) + '\n    ' + (g.nedenler.length ? `<div class="kucuk" style="margin-top:.4rem">${g.nedenler.map(kac).join(" · ")}</div>` : "") + '\n    ' + (g.yapilacak.length ? ('<div class="not"><b>' + __('Yapılacaklar') + '</b><ul style="margin:.3rem 0 0 1rem;padding:0">' + g.yapilacak.map(y => `<li>${kac(y)}</li>`).join("") + '</ul></div>') : "") + '\n    <p><button class="dugme kucuk ikincil" data-sayfa="plan" data-veri="40">' + __('Geçişi içeren eğitim planı') + '</button></p></div>');
}
function alismaKart(a) {
  const k = a.kisi;
  return ('<div class="kart"><h3>' + kac(k.ad) + ' <span class="kucuk">' + __('· {0} · {1} vardiyası{2}', [kac(k.birim), VARDIYA[k.vardiya], k.ise_giris ? ' ' + __('· işe giriş {0}', [kac(k.ise_giris)]) : ""]) + '</span></h3>\n    <div class="izgara"><div class="olcu"><b>' + a.yetkin + ' / ' + a.toplam_konu + '</b><span>' + __('Bildiği konu') + '</span></div><div class="olcu"><b>' + a.toplam_cozum + '</b><span>' + __('Çözdüğü çağrı') + '</span></div>\n      <div class="olcu"><b>' + a.konular.filter(x => x.durum === "ogreniyor").length + '</b><span>' + __('Öğrendiği konu') + '</span></div></div>\n    <ul class="liste">' + a.konular.map(x => ('<li>' + rozet(...DURUM_R[x.durum]) + '<div class="govde"><b>' + kac(x.ad) + '</b> ' + (x.planli ? rozet("mavi", __('Eğitim planında')) : "") + ' ' + (x.beyan ? rozet("gri", __('Kâğıtta biliyor')) : "") + '\n      <div class="cubuk" style="margin:.3rem 0"><i style="width:' + Math.min(100, x.cozum / x.esik * 100) + '%"></i></div>\n      <div class="kucuk">' + __('{0} çözüm{1}{2}{3}', [x.cozum, x.kalan ? (' ' + __('· bilen sayılmasına {0} çağrı kaldı', [x.kalan])) : "", x.ustalar.length ? ' ' + __('· usta: {0}', [x.ustalar.map(kac).join(", ")]) : (' ' + __('· bu konuyu bilen başka kimse yok')), x.durum !== "yetkin" ? (x.cirak_uygun ? (' ' + __('· yanında öğrenerek çağrı alabilir')) : x.kritiklik >= 3 ? (' ' + __('· kritik iş: yanında öğrenmeye uygun değil, eğitimle öğrenmeli')) : "") : ""]) + '</div></div></li>')).join("") + '</ul></div>');
}
CIZ.degisim = async () => {
  const [d, devirler] = await Promise.all([api("degisim"), api("devir-sureci")]);
  const kat = T.kategoriler, bugun = OrtakSaat.kurulumGunu();
  const kisiSec = (id, coklu) => `<select id="${kac(id)}" ${coklu ? 'multiple size="5"' : ""}>${T.birimler.filter(b => gorunenKisiler().some(p => p.birim_id === b.id)).map(b => `<optgroup label="${kac(b.ad)}">${gorunenKisiler().filter(p => p.birim_id === b.id).map(p => `<option value="${kacHam(p.id)}">${kac(p.ad)}</option>`).join("")}</optgroup>`).join("")}</select>`;
  const kotu = d.receteler.filter(r => ["askida", "dususte"].includes(r.saglik.durum));
  $("#ana").innerHTML = ('\n  <h2>' + __('Değişimler') + '</h2>\n  <p class="alt">' + __('Yeni bir sisteme geçtiysen, ekibe biri katıldıysa ya da ayrıldıysa burada kaydet. Harita geçmişten beslendiği için bu değişimleri kendisi bilemez; kaydedince risk, plan ve çağrı yönlendirmesi buna göre düzelir.') + '</p>\n\n  <h3 style="margin:1rem 0 .5rem">' + __('1. Sistem geçişi') + '</h3>\n  <div class="kart"><p class="kucuk">' + __('Eski konu geçiş günü haritadan çıkar, yeni konu o gün başlar. İlk 60 gün (ya da 10 çağrıya kadar) yeni konunun puanı {0}geçicidir{1}: kâğıtta biliyor görünenler ve anahtar kullanıcılar bilen sayılır. Ama çağrıların %60’ından fazlasını tek kişi çözüyorsa {2}erken uyarı{3} verilir: bilgi daha ilk haftalarda bir kişide toplanıyordur. Eski sistemde bu işi yapanlar geçiş adayıdır; yeni sistemi öğrenme süreleri yarıya iner. Usta’nın modeli eski çağrılardan yeni konuyu tanımayı öğrenir.', ['<b>', '</b>', '<b>', '</b>']) + '</p>\n    ' + (d.simule.gecis || T.mod === "yerel" ? "" : ('<p><span class="demo-etiket" title="' + __a('Gösterim içindir; gerçek kullanımda bu düğme yok') + '">' + __('Demo') + '</span> <button class="dugme ikincil" id="gsim">' + __('Örnek: 40 gün önce rapor küpünden Power BI’a geçildi') + '</button></p>')) + '</div>\n  ' + d.gecisler.map(gecisKart).join("") + '\n  <details class="kart"><summary><b>' + __('Yeni geçiş kaydet') + '</b></summary>\n    <div class="sira" style="margin-top:.5rem">\n      <div style="flex:2 1 200px"><label for="geski">' + __('Kapanan eski konu') + '</label><select id="geski"><option value="">' + __('Yok (yepyeni bir sistem)') + '</option>' + kat.map(k => `<option value="${kacHam(k.id)}">${kac(k.ad)} · ${kac(k.birim)}</option>`).join("") + '</select></div>\n      <div style="flex:2 1 200px"><label for="gyeni">' + __('Yeni konunun adı') + '</label><input id="gyeni" maxlength="80" placeholder="' + __a('Örn. Yeni WMS dalga hatası') + '"></div>\n      <div><label for="gtar">' + __('Geçiş günü') + '</label><input id="gtar" type="date" value="' + bugun + '"></div>\n      <div id="gbirimk" class="gizli"><label for="gbirim">' + __('Birim') + '</label><select id="gbirim">' + T.birimler.filter(b => T.usta_birimleri.includes(b.ad)).map(b => `<option value="${kacHam(b.id)}">${kac(b.ad)}</option>`).join("") + '</select></div></div>\n    <div class="sira" style="margin-top:.5rem"><div style="flex:2 1 200px"><label for="ganah">' + __('Anahtar kullanıcılar') + ' <span class="kucuk">' + __('(kurulumu yapan / eğitimi alan; birden fazla seçilebilir)') + '</span></label>' + kisiSec("ganah", true) + '</div>\n      <div style="flex:2 1 200px"><label for="gkel">' + __('Yeni sistemin anahtar kelimeleri') + ' <span class="kucuk">' + __('(virgülle)') + '</span></label><input id="gkel" maxlength="300" placeholder="' + __a('örn. yeni wms, dalga, görev') + '"></div></div>\n    <p style="margin-top:.6rem"><button class="dugme" id="gkay">' + __('Geçişi kaydet') + '</button> <span class="kucuk">' + __('Açık çağrılar yeni konuya taşınır. Eski konuya bağlı otomasyonlar yeni sisteme uyarlanana kadar çalışmaz.') + '</span></p></details>\n\n  <h3 style="margin:1rem 0 .5rem">' + __('2. Yeni personel') + '</h3>\n  <div class="kart"><p class="kucuk">' + __('Yeni gelen kimse yedek sayılmaz; bir konuda son 90 günde 3 çağrı çözünce bilen sayılır. Ama Usta çağrıları geçmişte kimin çözdüğüne bakarak yönlendirdiği için yeni kişiye hiç çağrı gitmez. {0}Yanında öğrenme{1} bu döngüyü kırar: kritik ve acil olmayan çağrılar, aynı vardiyada konuyu bilen bir usta varken yeni kişiye ya da eğitim planında o konuyu öğrenene verilir; usta takılırsa destek olur.', ['<b>', '</b>']) + '</p>\n    <p style="display:flex;align-items:center;gap:.5rem;margin:.4rem 0 0"><input type="checkbox" id="cmod" ' + (d.cirak_modu ? "checked" : "") + ' style="width:auto;margin:0"><label for="cmod" style="margin:0">' + __('Yanında öğrenme açık') + '</label></p>\n    ' + (d.simule.personel || T.mod === "yerel" ? "" : ('<p><span class="demo-etiket" title="' + __a('Gösterim içindir; gerçek kullanımda bu düğme yok') + '">' + __('Demo') + '</span> <button class="dugme ikincil" id="psim2">' + __('Örnek: 35 gün önce Depo Sistemleri’ne giren Can Arslan') + '</button></p>')) + '</div>\n  ' + (d.yeni_personel.length ? d.yeni_personel.map(alismaKart).join("") : ('<div class="kart kucuk">' + __('Son 90 günde işe giren kimse yok.') + '</div>')) + '\n  <details class="kart"><summary><b>' + __('Yeni personel ekle') + '</b></summary>\n    <div class="sira" style="margin-top:.5rem">\n      <div style="flex:2 1 180px"><label for="yad">' + __('Adı soyadı') + '</label><input id="yad" maxlength="60"></div>\n      <div><label for="ybi">' + __('Birim') + '</label><select id="ybi">' + T.birimler.map(b => `<option value="${kacHam(b.id)}">${kac(b.ad)}</option>`).join("") + '</select></div>\n      <div><label for="yva">' + __('Vardiya') + '</label><select id="yva"><option value="gunduz">' + __('Gündüz') + '</option><option value="aksam">' + __('Akşam') + '</option><option value="gece">' + __('Gece') + '</option></select></div>\n      <div><label for="ytar">' + __('İşe giriş') + '</label><input id="ytar" type="date" value="' + bugun + '"></div></div>\n    <p style="margin-top:.6rem"><button class="dugme" id="ykay">' + __('Ekle') + '</button></p></details>\n\n  <h3 style="margin:1rem 0 .5rem">' + __('3. Otomasyon sağlığı') + '</h3>\n  <div class="kart"><p class="kucuk">' + __('Otomatik çözümlerin son 30 gündeki gerçek başarısı. Risk hesabı, yeterli deneme varsa beklenen değil gerçek başarıyı kullanır. Başarı %40’ın altına inerse otomatik çözüm kendiliğinden askıya alınır.') + '</p>\n    <ul class="liste">' + d.receteler.filter(r => r.saglik.durum !== "yetersiz_veri").map(r => `<li>${rozet(...SAGLIK_R[r.saglik.durum])}<div class="govde"><b>${kac(r.ad)}</b><div class="kucuk">${kac(r.saglik.metin)}</div>
      ${r.saglik.durum === "askida" ? ('<button class="dugme kucuk ikincil" style="margin-top:.3rem" data-devreye="' + kacHam(r.kod) + '">' + __('Düzeltildi, yeniden devreye al') + '</button>') : ""}</div></li>`).join("") + '</ul>\n    ' + (() => { const az = d.receteler.filter(r => r.saglik.durum === "yetersiz_veri"); return az.length ? ('<p class="kucuk">' + __('{0} otomatik çözümde son 30 günde ölçüm için yeterli deneme yok (en az 5 gerekir); bunlarda risk hesabı beklenen başarıyı kullanır: {1}.', [az.length, az.map(r => kac(r.ad)).join(", ")]) + '</p>') : ""; })() + '\n    ' + (kotu.length || T.mod === "yerel" ? "" : ('<p><button class="dugme ikincil" data-sayfa="otomasyon" data-veri="bozulma">' + __('Örnek: yazdırma sunucusu güncellendi, yazıcı otomasyonu bozuldu') + '</button></p>')) + '</div>\n\n  <h3 style="margin:1rem 0 .5rem">' + __('4. Ayrılan personel') + '</h3>\n  <div class="kart"><p class="kucuk">' + __('Ayrılık tek akıştır: {0}Biri yoksa → Devri başlat{1} ile son güne kadar her konu bir devralana geçer; devir tamamlanınca kişi ayrıldı olarak kaydedilir (pasif olur, risk haritası onsuz hesaplanır, açık çağrıları yeniden yönlendirilir, eğitim planındaki görevleri düşer).', ['<b>', '</b>']) + '</p>\n    ' + (devirler.length ? `<ul class="liste">${devirler.map(v => ('<li>' + rozet("sari", __('Devirde')) + '<div class="govde">' + kac(v.ad) + ' <span class="kucuk">' + __('· son gün {0}', [kac(tarihKisa(v.cikis_tarihi))]) + '</span></div><button class="dugme kucuk ikincil" data-sayfa="devir" data-veri="' + kacHam(v.id) + '">' + __('Devre git') + '</button></li>')).join("")}</ul>` : "") + '\n    <p><button class="dugme" data-sayfa="giderse">' + __('Devri başlat') + '</button></p>\n    <details class="acilir"><summary><b>' + __('Devir yapılamadan ayrıldıysa') + '</b> <span class="kucuk">' + __('· ani ayrılık, yalnız kayıt') + '</span></summary>\n    <div class="sira"><div style="flex:2 1 200px"><label for="aki">' + __('Ayrılan kişi') + '</label>' + kisiSec("aki", false) + '</div>\n      <div><label for="atar">' + __('Son gün') + '</label><input id="atar" type="date" value="' + bugun + '"></div>\n      <div style="flex:0 1 auto;display:flex;flex-wrap:wrap;gap:.4rem"><button class="dugme ikincil" id="adv">' + __('Ne olur, gör') + '</button> <button class="dugme" id="akay">' + __('Ayrıldı olarak kaydet') + '</button></div></div>\n    <div id="asonuc"></div></details>\n    ' + (d.ayrilanlar.length ? `<ul class="liste" style="margin-top:.5rem">${d.ayrilanlar.map(a => `<li>${rozet("gri", __('Ayrıldı'))}<div class="govde">${kac(a.ad)} <span class="kucuk">· ${kac(a.birim)} · ${kac(a.cikis || "")}</span></div></li>`).join("")}</ul>` : "") + '</div>');
  if (KIM.rol !== "yonetici") {
    // Geçiş, yeni personel, ani ayrılık, yanında öğrenme ve otomasyonu yeniden devreye alma kaydını sistem yöneticisi yapar
    // (sunucu kuralı: emanet/yetki.py); lider ekranı görür, düğmeler ona kapalı (rol başına ekran testi, 18 Aralık 2026)
    for (const id of ["gkay", "gsim", "ykay", "akay", "cmod"]) { const el = $("#" + id); if (el) { el.disabled = true; el.title = __a('Bu kaydı sistem yöneticisi yapar'); } }
    document.querySelectorAll("[data-devreye], #psim2").forEach(el => { el.disabled = true; el.title = __a('Bu kaydı sistem yöneticisi yapar'); });
    $("#ana .alt").insertAdjacentHTML("afterend", '<div class="not">' + __('Bu ekrandaki kayıtları (geçiş, yeni personel, ayrılık) sistem yöneticisi yapar; sen ekibinin durumunu görürsün ve “Ne olur, gör” ile etkisini inceleyebilirsin.') + '</div>');
  }
  $("#geski").onchange = () => $("#gbirimk").classList.toggle("gizli", !!$("#geski").value);
  const ana = $("#ana");
  ana.onclick = async e => {
    const b = e.target;
    if (b.id === "gsim") { b.disabled = true; const r = await api("gecis/simule", {}); bildir(__('Geçiş kaydedildi: {0} çağrı yeni konuya taşındı.', [r.tasinan_cagri])); T = await api("tanimlar"); git("degisim"); return; }
    if (b.id === "psim2") { b.disabled = true; const r = await api("personel/simule", {}); bildir(__('{0} eklendi; yanında öğrenme ona {1} çağrı vermiş.', [r.kisi.ad, r.cagri])); T = await api("tanimlar"); git("degisim"); return; }
    if (b.id === "gkay") {
      const anah = [...$("#ganah").selectedOptions].map(o => +o.value);
      const r = await api("gecis", {yeni_ad: $("#gyeni").value, tarih: $("#gtar").value, eski_kategori_id: +$("#geski").value || null,
        birim_id: +$("#gbirim").value || null, anahtar_kisiler: anah, anahtar_kelimeler: $("#gkel").value});
      bildir(__('Geçiş kaydedildi{0}.', [r.tasinan_cagri ? __('; {0} çağrı taşındı', [r.tasinan_cagri]) : ""])); T = await api("tanimlar"); git("degisim"); return;
    }
    if (b.id === "ykay") { await api("personel", {ad: $("#yad").value, birim_id: +$("#ybi").value, vardiya: $("#yva").value, ise_giris: $("#ytar").value}); bildir(__('Yeni personel eklendi.')); T = await api("tanimlar"); git("degisim"); return; }
    if (b.id === "adv") { git("giderse", $("#aki").selectedOptions[0].textContent); return; }
    if (b.id === "akay") {
      if (b.dataset.onay !== "1") { b.dataset.onay = "1"; b.textContent = __('Emin misiniz? Yeniden tıklayın'); return; }
      b.disabled = true;
      const r = await api(`personel/${$("#aki").value}/ayrildi`, {tarih: $("#atar").value}).catch(err => { b.disabled = false; throw err; });
      T = await api("tanimlar");
      $("#asonuc").innerHTML = ('<div class="not">' + __('{0} ayrıldı olarak kaydedildi. Yüksek riskli konu {1} →', [kac(r.kisi.ad), r.ozet_once.kirmizi]) + ' <b>' + r.ozet_sonra.kirmizi + '</b>' + __(', ortalama puan {0} →', [sy(r.ozet_once.ortalama)]) + ' <b>' + sy(r.ozet_sonra.ortalama) + '</b>.' + (r.yeniden_atanan.length ? (' ' + __('{0} açık çağrısı yeniden yönlendirildi.', [r.yeniden_atanan.length])) : "") + '</div>' + (r.acik_kalan_hesaplar.length ? '<div class="not uyari" role="alert">' + __('Aynı adla açık kalan giriş hesabı var: {0}. Ayrılan kişininse Kullanıcılar ekranından kapat.', [kac(r.acik_kalan_hesaplar.join(", "))]) + '</div>' : ""));
      b.textContent = __('Kaydedildi'); return;
    }
    const dv = b.closest("[data-devreye]");
    if (dv) { dv.disabled = true; await api(`otomasyon/recete/${dv.dataset.devreye}/devreye-al`, {}); bildir(__('Otomatik çözüm yeniden devrede.')); git("degisim"); }
  };
  $("#cmod").onchange = async e => { await api("cirak-modu", {acik: e.target.checked}); bildir(e.target.checked ? __('Yanında öğrenme açıldı.') : __('Yanında öğrenme kapatıldı.')); };
};

/* ---------------------------------------------------------------- Kendi verinle dene */
const EKIP = {kisiler: window.DIL === "en" ? ["Claire", "Matt", "Rachel", "Daniel", "Sophie"] : ["Ayşe", "Mehmet", "Zeynep", "Can", "Elif"], isler: [__('Sevkiyat planı'), __('İade kabul'), __('Sayım'), __('Vardiya raporu'), __('Etiket basımı')], m: {}};
CIZ.ekibim = async () => {
  if (!Object.keys(EKIP.m).length) [[0, 0], [0, 3], [1, 0], [1, 1], [2, 2], [2, 4], [3, 4], [4, 1], [4, 4], [0, 4]].forEach(([p, i]) => EKIP.m[p + ":" + i] = true);
  $("#ana").innerHTML = ('\n    <h2>' + __('Kendi verinle dene') + '</h2>\n    <p class="alt">' + __('İki yol var: ekibini elle işaretle ya da elindeki çağrı/arıza dökümünü yükle. İkisinde de verin kaydedilmez; elle işaretleme tarayıcında, döküm analizi sunucuda geçici bellekte yapılır ve sonuç dönünce silinir.') + '</p>\n    <div id="ekipalan"></div>\n    <div class="kart"><h3>' + __('Gerçek çağrılarınla Usta’yı denemek') + '</h3>\n      <p class="kucuk">' + __('Usta’nın öğrenmesi için çağrı metinleri gerekir; metinlerde kişi, cihaz ve bazen hesap bilgileri olur. Bu yüzden çağrı metni bu siteye yüklenmez. Uygulamayı kendi bilgisayarında ya da sunucunda kurup verini orada içe aktarırsın; veri makineden çıkmaz.') + '</p>\n      <ol class="adim"><li>' + __('Çağrı sisteminden bir CSV al. Gerekenler: {0}tarih, metin, konu, birim, çözen{1}. Varsa süre, çözüm notu, öncelik, kritiklik de alınır. Sütun adları esnek: “Açıklama”, “Kategori”, “Destek grubu”, “Çözen kişi”, “Çözüm” tanınır.', ['<b>', '</b>']) + '</li>\n        <li>' + __('{0}python -m emanet.yerel cagrilar.csv --takma-ad{1} komutunu çalıştır. Kişi adları “Kişi 01”… olarak saklanır; eşleşme listesi yalnızca senin makinende kalır.', ['<code>', '</code>']) + '</li>\n        <li>' + __('Komut, modelin {0}senin verindeki{1} başarısını (eğitimde görülmemiş en yeni çağrılarda) ve risk haritasını bir rapora yazar.', ['<b>', '</b>']) + '</li>\n        <li>' + __('{0}EMANET_DB=veri/yerel.db python -m emanet{1} ile aç; bu uygulamanın aynısı kendi verinle çalışır.', ['<code>', '</code>']) + '</li></ol>\n      <p class="kucuk"><a href="/api/dokum/usta-ornek.csv">' + __('Örnek çağrı dosyasını indir') + '</a> ' + __('(biçimi görmek için, kurgusal veri) · Kurulum ayrıntısı: README, “Kendi verinle”.') + '</p></div>\n    <div class="kart" id="dokumalan"><h3>' + __('Çağrı dökümünü yükle') + '</h3>\n      <p class="kucuk">' + __('Rapor düzeyinde bir döküm yeter (Excel’den CSV olarak kaydet). Zorunlu sütunlar: {0}tarih, birim, konu, cozen{1} ve süre (', ['<b>', '</b>']) + '<b>sure_dk</b> ' + __('ya da {0}kapanis{1} tarihi). İsteğe bağlı: vardiya, kritiklik, ogrenme_saati, talimat_var. ServiceNow (opened_at, resolved_at, assignment_group, category, resolved_by) ve Jira (Created, Resolved, Assignee, Component/s) dışa aktarımları ve Arıza Defteri\'nin kayıt dökümü olduğu gibi okunur; en çok 6 MB.', ['<b>', '</b>']) + ' <a href="/api/dokum/ornek.csv">' + __('Örnek dökümü indir') + '</a></p>\n      <input type="file" id="df" accept=".csv,.txt,text/csv" aria-label="' + __a('CSV dosyası seç') + '">\n      <label for="dt">' + __('ya da buraya yapıştır') + '</label><textarea id="dt" style="min-height:4rem" placeholder="' + __a('tarih;birim;konu;cozen;sure_dk&#10;2026-11-02 09:15;Bakım;Konveyör durması;Ali;35') + '"></textarea>\n      <p style="margin-top:.6rem"><button class="dugme" id="da">' + __('Analiz et') + '</button> <button class="dugme ikincil" id="do">' + __('Örnek dökümle dene') + '</button></p>\n      <div id="ds"></div></div>');
  const ciz = () => {
    const P = EKIP.kisiler, I = EKIP.isler, yapan = i => P.map((_, p) => p).filter(p => EKIP.m[p + ":" + i]);
    const sevi = n => n <= 1 ? "kirmizi" : n === 2 ? "sari" : "yesil";
    const tek = P.map((_, p) => I.filter((_, i) => { const y = yapan(i); return y.length === 1 && y[0] === p; }));
    const kimse = I.filter((_, i) => !yapan(i).length);
    const yuk = P.map((_, p) => I.filter((_, i) => EKIP.m[p + ":" + i]).length);
    const oneri = I.map((is, i) => ({is, i, y: yapan(i)})).filter(x => x.y.length <= 1).map(x => {
      const aday = P.map((_, p) => p).filter(p => !x.y.includes(p)).sort((a, b) => yuk[a] - yuk[b])[0];
      if (aday == null) return ""; yuk[aday]++;
      return ('<li><div class="govde"><b>' + kac(x.is) + '</b>: ' + (x.y.length ? kac(P[x.y[0]]) + " → " : "") + '<b>' + kac(P[aday]) + '</b> ' + __('öğrensin') + ' <span class="kucuk">' + __('(şu an en az iş bilen kişi)') + '</span></div></li>'); }).join("");
    $("#ekipalan").innerHTML = ('\n    <div class="kart"><h3>' + __('Ekibini elle işaretle') + '</h3><div class="iki">\n      <div><label for="ek">' + __('Kişiler (virgülle ayır)') + '</label><input id="ek" value="' + P.map(kac).join(", ") + '"></div>\n      <div><label for="ei">' + __('İşler (virgülle ayır)') + '</label><input id="ei" value="' + I.map(kac).join(", ") + '"></div></div>\n      <div class="tablo-sar" style="margin-top:.8rem"><table class="mat"><thead><tr><th>' + __('İş') + '</th>' + P.map(p => `<th>${kac(p)}</th>`).join("") + '<th>' + __('Durum') + '</th></tr></thead><tbody>\n      ' + I.map((is, i) => { const n = yapan(i).length; return `<tr><td>${kac(is)}</td>${P.map((_, p) => ('<td><input type="checkbox" aria-label="' + __a('{0} {1} yapabilir', [kac(P[p]), kac(is)]) + '" data-h="' + p + ':' + i + '" ' + (EKIP.m[p + ":" + i] ? "checked" : "") + '></td>')).join("")}<td>${rozet(sevi(n), n === 0 ? __('Yapan yok') : n === 1 ? __('Tek kişi') : n === 2 ? __('Bir yedek') : __('{0} kişi', [n]))}</td></tr>`; }).join("") + '</tbody></table></div>\n      <div class="iki" style="margin-top:.8rem">\n        <div><h3>' + __('Kim giderse ne durur?') + '</h3><ul class="liste">' + P.map((p, pi) => `<li>${rozet(tek[pi].length ? "kirmizi" : "yesil", __('{0} iş', [tek[pi].length]))}<div class="govde"><b>${kac(p)}</b><div class="kucuk">${tek[pi].length ? __('Yalnızca o yapıyor: {0}', [tek[pi].map(kac).join(", ")]) : __('Yaptığı her işin yedeği var')}</div></div></li>`).join("") + '</ul>\n          ' + (kimse.length ? ('<p class="kucuk">' + __('Kimsenin yapamadığı işler: {0}', [kimse.map(kac).join(", ")]) + '</p>') : "") + '</div>\n        <div><h3>' + __('İlk adım önerisi') + '</h3>' + (oneri ? `<ul class="liste">${oneri}</ul>` : ('<p class="kucuk">' + __('Her işin en az bir yedeği var.') + '</p>')) + '</div></div></div>');
    const oku = (id, hedef) => $("#" + id).onchange = e => { const y = e.target.value.split(",").map(s => s.trim()).filter(Boolean).slice(0, 12); if (y.length) { EKIP[hedef] = y; ciz(); } };
    oku("ek", "kisiler"); oku("ei", "isler");
    $("#ekipalan").querySelectorAll("[data-h]").forEach(c => c.onchange = () => { EKIP.m[c.dataset.h] = c.checked; ciz(); });
  };
  ciz();
  async function analiz(csv) {
    $("#ds").innerHTML = ('<p class="kucuk">' + __('Hesaplanıyor…') + '</p>');   // önceki dosyanın sonucu yeni dosyanınmış gibi kalmasın
    let r;
    try { r = await api("dokum/analiz", {csv}, {okuma: true}); }
    catch (e) { if (e instanceof Eskidi) return; $("#ds").innerHTML = ('<div class="not uyari">' + __('Döküm analiz edilemedi: {0}', [kac(e.message)]) + '</div>'); return; }
    const y = r.yukleme;
    $("#ds").innerHTML = ('\n      <div class="not">' + __('{0} kayıt okundu{1} · {2} konu, {3} kişi · analiz aralığı {4}', [y.satir.toLocaleString("tr-TR"), y.hatali ? __(', {0} satır atlandı', [y.hatali.toLocaleString("tr-TR")]) : "", y.yeni_konu, y.yeni_kisi, kac(r.pencere)]) + '</div>\n      ' + (Object.keys(y.atlanan || {}).length ? ('<p class="kucuk">' + __('Atlanan satırlar: {0}', [Object.entries(y.atlanan).map(([n, a]) => `${kac(n)} (${a.toLocaleString("tr-TR")})`).join(" · ")]) + '</p>') : "") + '\n      ' + (y.notlar || []).map(n => `<p class="kucuk">${kac(n)}</p>`).join("") + '\n      <div class="izgara"><div class="olcu"><b style="color:var(--kirmizi)">' + r.ozet.kirmizi + '</b><span>' + __('Yüksek') + '</span></div><div class="olcu"><b style="color:var(--sari)">' + r.ozet.sari + '</b><span>' + __('Orta') + '</span></div><div class="olcu"><b style="color:var(--yesil)">' + r.ozet.yesil + '</b><span>' + __('Düşük') + '</span></div><div class="olcu"><b>' + r.ozet.seyrek + '</b><span>' + __('Az veri') + '</span></div></div>\n      ' + (r.ozet.seyrek ? ('<p class="kucuk">' + __('{0} konu bu dönemde 5\'ten az çözüldüğü için puana girmedi (çoğu bir gruba yanlışlıkla düşüp orada kapanan çağrılardır).', [r.ozet.seyrek]) + '</p>') : "") + '\n      ' + riskListe(r.konular.slice(0, 12), false));
  }
  /* Kodlama ortak içe aktarma paketiyle (web/ice-aktarma.mjs, kaynak ysfdurak.com/sablonlar/ice-aktarma; kopya elle değişmez):
     UTF-8/UTF-16 BOM, katı UTF-8, olmazsa Türkçe Excel'in Windows-1254 kaydı (ek tur, 19 Aralık 2026: "Bakım" "Bak�m" oluyordu).
     Excel çalışma kitabı, zip, resim ya da NUL baytlı dosya metin değildir: alana yazılmaz. Paket ES modülüdür; app.js klasik betik
     olduğu için yalnız dosya seçilince import() ile yüklenir (CSP script-src 'self'). */
  $("#df").onchange = async e => {
    const f = e.target.files[0]; if (!f) return;
    if (f.size > 6e6) { bildir(__('Dosya 6 MB’tan büyük. Son 6 ayı ya da gereken sütunları (tarih, birim, konu, çözen, süre) dışa aktarın.')); return; }
    let t; try { const {metinCoz} = await import("/ice-aktarma.mjs"); t = metinCoz(new Uint8Array(await f.arrayBuffer())).metin; }
    catch (h) {
      e.target.value = "";
      bildir(h.kod === "bos" ? __('Dosya boş: okunacak satır yok.') : h.kod === "kodlama" ? __('Dosyanın karakter kodlaması bozuk.') : !h.kod ? __('Dosya okunamadı. Bağlantını denetleyip yeniden dene.') : __('Bu dosya CSV metni değil (Excel, zip ya da resim olabilir). Excel’de “Farklı kaydet → CSV” ile kaydedip yeniden seç.'));
      return;
    }
    $("#dt").value = t.slice(0, 6e6);
  };
  $("#da").onclick = () => { const v = $("#dt").value.trim(); if (v.length < 10) { bildir(__('Önce bir döküm seç ya da yapıştır.')); return; } analiz(v); };
  $("#do").onclick = async () => {
    let t;
    try { t = await (await fetch("/api/dokum/ornek.csv")).text(); } catch { bildir(BAGLANTI_OKU); return; }
    $("#dt").value = t.replace(/^﻿/, ""); analiz($("#dt").value);
  };
};

/* ---------------------------------------------------------------- Nasıl çalışır */
CIZ.nasil = async () => {
  $("#ana").innerHTML = ('\n  <h2>' + __('Nasıl çalışır') + '</h2>\n  <div class="kart"><h3>' + __('İki modül, iki kaynak') + '</h3>\n    <p><b>Usta</b> ' + __('yalnızca sistemsel çağrılara bakar: BT Destek ve Depo Sistemleri (el terminali, yazıcı, WMS, ERP, rapor…). Her kapanan çağrı “ne yazıldı, kim çözdü, nasıl çözdü” kaydını bırakır ve model bunlardan öğrenir.') + '</p>\n    <p><b>Emanet</b> ' + __('bu kayıtlarla, bakım sisteminden içe aktarılan teknik arıza dökümünü (sorter, konveyör, forklift, İSG…) birlikte okur. Hangi konunun kimin elinde kaldığını puanlar; o kişi giderse ne olacağını ve eğitim saatini nereye harcamak gerektiğini hesaplar.') + '</p></div>\n  <div class="iki">\n    <div class="kart"><h3>' + __('Usta’nın öğrenmesi') + '</h3>\n      <ol class="adim"><li>' + __('Konu modeli metinden konuyu tahmin eder; emin değilse sorar.') + '</li>\n      <li>' + __('Kişi modeli metin, konu ve vardiyadan “bunu kim çözer” olasılığını verir. İzindekiler ve vardiyada olmayanlar elenir.') + '</li>\n      <li>' + __('En benzer geçmiş çağrıların çözüm notları gruplanıp yol olarak gösterilir.') + '</li>\n      <li>' + __('Çağrı kapanınca model yeniden eğitilir.') + '</li></ol>\n      <p><button class="dugme kucuk ikincil" data-sayfa="ogrenme">' + __('Test sonuçları') + '</button></p></div>\n    <div class="kart"><h3>' + __('Emanet’in hesabı') + '</h3>\n      <ol class="adim"><li>' + __('Son 90 günde her konuyu kim kaç kez çözmüş?') + '</li><li>' + __('Yoğunlaşma, yedek sayısı, yazılı çözüm, otomasyon payı ve kritiklikten risk puanı.') + '</li><li>' + __('Bir kişi çıkarılınca harita yeniden hesaplanır; ayrılırken devir dosyası çıkar.') + '</li><li>' + __('İzin onaylanmadan önce o tarihlerde yedeksiz kalan konular gösterilir.') + '</li><li>' + __('Eğitim planı sırt çantası problemi olarak çözülür; pratiği kalmamış yedekler daha ucuza tazelenir.') + '</li><li>' + __('Kaydedilen plan takip edilir: öğrenen çağrı çözmeye başladı mı, risk hedefe indi mi? Seyir grafiği kararların etkisini gösterir.') + '</li><li>' + __('Değişimler: sistem geçişinde yeni konunun puanı ilk haftalarda geçicidir, bilgi tek kişide toplanırsa erken uyarı verilir; yeni personele yanında öğrenme kolay çağrılar verir; başarısı düşen otomasyon kendiliğinden askıya alınır.') + '</li></ol></div>\n  </div>\n  <div class="kart"><h3>' + __('Bir çağrının yolu') + '</h3>\n    <ol class="adim">\n      <li>' + __('{0}Açılış, iki adım:{1} önce sorun kendi cümlesiyle yazılır, model konuyu tahmin eder; sonra konuya özel birkaç soru (cihaz numarası, belirti, işin durumu). Metinde yazılanlar (EL-014, "donuyor") cevaplara önceden işlenir. Öncelik seçtirilmez, cevaplardan hesaplanır.', ['<b>', '</b>']) + '</li>\n      <li>' + __('{0}Hangi ekip:{1} Donanım, Ağ, WMS, ERP ve raporlama, BT genel. Belirti konudan önce gelir: terminal donuyorsa WMS, hiç açılmıyorsa donanım. Cihaz ve ağ işine o tesiste yerinde bakılır (Gebze, Tuzla, İzmir).', ['<b>', '</b>']) + '</li>\n      <li>' + __('{0}Durum:{1} Açık → Atandı → İşlemde → (Bilgi bekleniyor) → Çözüldü → Kapalı. Açan "çözüldü"yü onaylar; 72 saat cevap gelmezse kendiliğinden kapanır.', ['<b>', '</b>']) + '</li>\n      <li>' + __('{0}Yanlış ekip:{1} çözen "bu benim işim değil" der ve ileri aktarır; ikinci aktarımda çağrı BT müdürüne gider, o karar verir. Aynı belirti sık aktarılıyorsa kural önerisi çıkar, insan onaylar.', ['<b>', '</b>']) + '</li>\n      <li>' + __('{0}Ölçüler:{1} süre çalışma, vardiya beklemesi, bilgi bekleme ve Pazar olarak ayrılır. Depo 6 gün, 3 vardiya çalışır; kişinin hızı yalnız çalışma süresiyle ve konunun tipik süresine göre ölçülür.', ['<b>', '</b>']) + '</li>\n    </ol>\n    <p><button class="dugme kucuk ikincil" data-sayfa="cagri">' + __('Çağrı aç') + '</button> <button class="dugme kucuk ikincil" data-sayfa="olcum">' + __('Ölçüler') + '</button></p></div>\n  <div class="kart"><h3>' + __('Otomasyon') + '</h3>\n    <p>' + __('Bazı çağrılar belirli yetkiler dahilinde insansız çözülür: kurulum ve yetki talepleri (eksik bilgi Teams’ten sorulur, gerekiyorsa yönetici onaylar), kilit açma, bilinen onarım adımları (yazıcı, rapor işi, terminal ağı), toplu arıza birleştirme, kapanış teyidi ve İK kaydıyla işe giriş/çıkış. Karar her zaman yazılı kurallardadır; makine öğrenmesi yalnızca konuyu tanır. Sık tekrar eden çözüm notları “otomatik çözüm adayı” olarak önerilir.') + '</p>\n    <p><button class="dugme kucuk ikincil" data-sayfa="otomasyon">' + __('Otomasyon ekranı') + '</button></p></div>\n  <div class="kart"><h3>' + __('Claude ile konuşma (MCP)') + '</h3>\n    <p>' + __('Aynı çekirdek bir MCP sunucusu olarak da açıktır: {0}{2}/mcp{1}. Araçların bir kısmı veri değiştirdiği için erişim anahtar ister (Claude\'da bağlayıcı adresi {0}…/mcp{1}, anahtar {0}Authorization: Bearer{1} başlığında); anahtar sunucuda {0}EMANET_MCP_ANAHTARLARI{1} ile tanımlanır. Demo sitesinde herkese açık değildir.', ['<code>', '</code>', kac(location.origin)]) + '</p>\n    <p class="kucuk">' + __('Örnek sorular: “Sipariş dalgası açılmıyor; bu daha önce nasıl çözüldü?” · “Bu hafta izinde olanlar yüzünden hangi konular tek kişiye kaldı?” · “40 saatlik eğitimle riski en çok nerede düşürürüm?”') + '</p></div>\n  ' + (T.mod === "yerel" ? ('<div class="kart"><h3>' + __('Veri') + '</h3><p>' + __('Bu kurulum kendi çağrı dökümünle yapıldı (python -m emanet.yerel). Veri bu makinede durur; yenilemek için içe aktarmayı yeniden çalıştır.') + '</p></div>') : ('<div class="kart"><h3>' + __('Veri') + '</h3>\n    <p>' + __('Yıldız Ev &amp; Yaşam kurgusal bir şirkettir. 3 tesis (Gebze, Tuzla, İzmir), 28 kişi ve bir BT müdürü, 5 birim, 14 sistemsel ve 14 teknik konu, 42 cihaz; altı aylık yaklaşık 900 Usta çağrısı ve 650 kayıtlık bir bakım dökümü üretilir. İçine bilerek birkaç bağımlılık örüntüsü gömülmüştür. Veri her gece ve aşağıdaki düğmeyle başlangıç hâline döner.') + '</p>\n    <p>' + __('Demoyu deneyen her ziyaretçinin kendi alanı vardır: açtığın çağrılar, kaydettiğin planlar yalnız sana görünür. Alan 24 saat ya da gece sıfırlamasına kadar durur.') + '</p>\n    <p><button class="dugme ikincil" id="sf">' + __('Kendi demo alanımı sıfırla') + '</button></p></div>')));
  if ($("#sf")) $("#sf").onclick = async () => { await api("sifirla", {}); T = await api("tanimlar"); bildir(__('Kendi demo alanın başlangıç hâline döndü.')); };
};

/* ---------------------------------------------------------------- Giriş ve kullanıcılar */
const ROL_ACIKLAMA = {
  talep: __('Çağrı açar, yalnız kendi çağrılarını ve durumunu görür. BT dışındaki herkes böyledir.'),
  sef: __('Çağrı açan gibi kendi çağrılarını görür; ayrıca bölümünün yazılım ve yetki taleplerini onaylar (birim yöneticisi onayı).'),
  uzman: __('Ekibinin kuyruğunu görür, kendine atanan çağrıyı çözer, kendi eğitim ilerlemesini izler.'),
  lider: __('Kendi ekibinin çağrılarını, risk haritasını, ölçülerini ve devirlerini yönetir.'),
  yonetici: __('Her şeyi görür; kullanıcıları ve otomatik çözümleri yönetir.'),
};
/* Demodan kurum kurulumuna tek tık (18 Aralık 2026): kurulum kiti GitHub'da; kurum kurulumunun girişinde gösterilmez */
const KURULUM_KITI = "https://github.com/ysfdurak/emanet/blob/main/kurulum/KURULUM.md";
async function girisEkrani(ileti) {
  gezinti++;   // yoldaki yanıt giriş ekranının yerine kendi ekranını çizmesin
  KIM = null; kimGoster();
  let o;
  try { o = await (await erkenAl("oturum")).json(); } catch { $("#nav").innerHTML = ""; $("#altnav").hidden = true; $("#ana").innerHTML = '<div class="kart">' + BAGLANTI_OKU + '</div>'; return; }
  if (o.kim) return oturumuAc(o.kim);
  // Menü oturum yoksa boşaltılır: oturum açıkken hazır menü (index.html) silinip yeniden çizilince sayfa iki kez kayıyordu
  // (telefonda CLS 0,04 + 0,04; 20 Aralık 2026 ekran testi kayma)
  $("#nav").innerHTML = ""; $("#altnav").hidden = true;
  const ana = $("#ana"); ana.classList.remove("acilis"); ana.onclick = ana.onchange = ana.oninput = null;
  ana.innerHTML = '<h2>' + __('Giriş') + '</h2>' + (ileti ? '<div class="not uyari">' + kac(ileti) + '</div>' : "") +
    (o.kip === "demo" ? '<p class="alt">' + __('Bir rol seç ve şifresiz gir. Her rol yalnız kendi işini görür; aynı çağrıya farklı rollerle bakıp farkı deneyebilirsin.') + '</p>' +
      '<ul class="liste rol-sec">' + o.roller.map(r => '<li><div class="govde"><b>' + kac(r.rol_ad) + '</b> <span class="kucuk">· ' + kac(r.ad) + (r.acan_birim ? ' · ' + kac(r.acan_birim) : "") + '</span><div class="kucuk">' + ROL_ACIKLAMA[r.rol] + '</div></div><button class="dugme kucuk" data-rol="' + kacHam(r.rol) + '">' + __('Bu rolle gir') + '</button></li>').join("") + '</ul>'
    : '<div class="kart" style="max-width:26rem">' + (o.uyari ? '<div class="not uyari">' + kac(o.uyari) + '</div>' : "") +
      '<form id="girisform"><label for="gk">' + __('Kullanıcı adı') + '</label><input id="gk" autocomplete="username" required maxlength="60">' +
      '<label for="gs">' + __('Şifre') + '</label><input id="gs" type="password" autocomplete="current-password" required maxlength="200">' +
      '<p><button class="dugme" type="submit">' + __('Giriş yap') + '</button></p></form></div>') +
    (o.kip === "demo" ? '<p class="kucuk" style="margin-top:1rem"><a id="kurulum-kiti" href="' + KURULUM_KITI + '" target="_blank" rel="noopener">' + __('Kurumumda kurmak istiyorum') + '</a> · ' + __('kurulum kiti: kendi sunucunda Docker, veri kurum ağında kalır') + '</p>' : "");
  const gir = async govde => {
    try { const r = await api("oturum", govde); oturumuAc(r.kim); } catch (e) { if (!(e instanceof Eskidi)) bildir(e.message); }
  };
  ana.onclick = e => { const b = e.target.closest("[data-rol]"); if (b) gir({islem: "demo", rol: b.dataset.rol}); };
  const f = $("#girisform"); if (f) { f.onsubmit = e => { e.preventDefault(); gir({islem: "giris", kullanici_adi: $("#gk").value.trim().toLowerCase(), sifre: $("#gs").value}); }; $("#gk").focus(); }
  document.title = __('Giriş') + " · Emanet";
}
/** Kendi şifresini değiştirme (EM-03). Şifreyi yönetici verdiyse (KIM.sifre_degistir) başka ekran açılmaz; sunucu da izin vermez. */
function sifreEkrani() {
  const zorunlu = !!KIM.sifre_degistir, ana = $("#ana");
  if (zorunlu) { $("#nav").innerHTML = ""; $("#altnav").hidden = true; }
  kimGoster(); ana.classList.remove("acilis"); ana.onclick = ana.onchange = ana.oninput = null;
  ana.innerHTML = '<h2>' + __('Şifremi değiştir') + '</h2>' + (zorunlu ? '<div class="not uyari">' + __('Şu anki şifreyi yönetici verdi. Devam etmek için yalnız senin bildiğin bir şifre belirle.') + '</div>' : "") +
    '<div class="kart" style="max-width:26rem"><form id="sifreform"><label for="se">' + __('Şu anki şifre') + '</label><input id="se" type="password" autocomplete="current-password" required maxlength="200">' +
    '<label for="s1">' + __('Yeni şifre (en az 10 karakter)') + '</label><input id="s1" type="password" autocomplete="new-password" required minlength="10" maxlength="200">' +
    '<label for="s2">' + __('Yeni şifre, yeniden') + '</label><input id="s2" type="password" autocomplete="new-password" required minlength="10" maxlength="200">' +
    '<p><button class="dugme" type="submit">' + __('Şifreyi değiştir') + '</button></p></form><p class="kucuk">' + __('Öteki cihazlardaki oturumların kapanır.') + '</p></div>';
  $("#sifreform").onsubmit = async e => {
    e.preventDefault();
    if ($("#s1").value !== $("#s2").value) return bildir(__('Yeni şifreler aynı değil.'));
    try { const r = await api("sifrem", {eski: $("#se").value, yeni: $("#s1").value}); KIM = r.kim; bildir(__('Şifren değişti.')); basla(); }
    catch (err) { if (!(err instanceof Eskidi)) bildir(err.message); }
  };
  $("#se").focus();
}
document.addEventListener("click", e => { if (e.target.closest("#oturum-sifre") && KIM) sifreEkrani(); });
/* Telefonda demo etiketi, dil, ad ve çıkış tek menüdedir: üst bölüm ekranın üçte birini kaplıyordu (EM-06, 24 Aralık 2026).
   Geniş ekranda düğme görünmez, öğeler çubuktadır (stil.css). Dışarı dokununca, Esc'te ve ekran değişince kapanır. */
function ustMenu(acik) {
  $("#ust-menu").classList.toggle("acik", acik);
  $("#menu-dugme").setAttribute("aria-expanded", String(acik));
}
document.addEventListener("click", e => ustMenu(!!e.target.closest("#menu-dugme") && !$("#ust-menu").classList.contains("acik")));
document.addEventListener("keydown", e => { if (e.key === "Escape" && $("#ust-menu").classList.contains("acik")) { ustMenu(false); $("#menu-dugme").focus(); } });
function kimGoster() {
  const k = $("#oturum-kim"), c = $("#oturum-cikis");
  if (!k) return;
  k.hidden = c.hidden = !KIM;
  const s = $("#oturum-sifre"); if (s) s.hidden = !KIM?.sifreli || !!KIM.sifre_degistir;
  k.textContent = KIM ? __(KIM.ad) + " · " + __(KIM.rol_ad) : "";
}
document.addEventListener("click", async e => {
  if (!e.target.closest("#oturum-cikis")) return;
  try { await api("oturum", {islem: "cikis"}); } catch { /* çerez yine silinir */ }
  KIM = null; history.replaceState(null, "", location.pathname); girisEkrani();
});
async function basla() {
  ALANLAR = ROL_ALANLARI[KIM.rol] || TUM_ALANLAR;
  hesapUyarisi(false); kimGoster();
  try { T = await api("tanimlar"); } catch (e) {   // hazır "Yükleniyor…" sonsuza dek kalmasın
    if (e instanceof Eskidi) return;
    $("#ana").innerHTML = ('<div class="kart">' + __('Bu bölüm yüklenemedi: {0}', [kac(e.message)]) + '</div>'); return;
  }
  if (T.mod === "yerel") $(".demo").textContent = __('Yerel veri · bu makinede');
  const a = adresOku();
  git(a && sayfaAcik(a.sayfa) ? a.sayfa : evSayfasi(), a ? a.veri : undefined);
}

CIZ.ilerleme = async () => {
  if (!KIM.kisi_id) { $("#ana").innerHTML = '<h2>' + __('Eğitimim') + '</h2><p class="kucuk">' + __('Hesabın bir destek kişisine bağlı değil.') + '</p>'; return; }
  const a = await api(`personel/${KIM.kisi_id}/alisma`);
  $("#ana").innerHTML = '<h2>' + __('Eğitimim') + '</h2><p class="alt">' + __('Hangi konularda yetkin sayıldığın ve yetkinliğe ne kaldığı. Bu ilerleme kapattığın çağrılardan kendiliğinden ölçülür.') + '</p>' + alismaKart(a);
};

const YETKI_ISLEM = {eklendi: __('eklendi'), degisti: __('değişti'), kapatildi: __('kapatıldı'), acildi: __('açıldı'), sifre: __('şifre'),
  ayrildi: __('işten ayrıldı'), ilk_yonetici: __('ilk yönetici'), kurtarma: __('şifre kurtarma'),
  eslestirme: __('eski çağrılar bağlandı'), ad_eslesmesi_kapandi: __('ad eşleşmesi kapandı')};
// Eski çağrıları hesaplara bağlama (19 Aralık 2026 kullanıcı kararı): hesaptan önce açılmış (döküm, eski) çağrılar ad ve
// bölüm eşleşmesiyle sahibine görünüyordu; aynı adlı iki çalışan birbirininkini görüyordu. Yönetici grupları bir kez
// hesaba bağlar, sonra ad eşleşmesini kapatır; sahiplik yalnız hesap kimliğine dayanır.
const eslestirmeKarti = E => {
  const hesapSec = g => '<select data-grup-sec aria-label="' + kacHam(__('Bağlanacak hesap: {0}', [g.ad])) + '"><option value="">' + __('Bağlama') + '</option>' +
    E.hesaplar.map(h => `<option translate="no" value="${kacHam(h.id)}"${h.id === g.oneri_id ? " selected" : ""}>${kac(h.ad)} · ${kacHam(h.kullanici_adi)}${h.acan_birim ? " · " + kac(h.acan_birim) : ""}</option>`).join("") + '</select>';
  return '<div class="kart" id="eslestir"><h3>' + __('Eski çağrıları hesaplara bağla') + '</h3><p class="kucuk">' +
    (E.ad_eslesmesi
      ? __('Hesap açılmadan önceki (döküm ya da eski) çağrılar şu an adı ve bölümü tutan çalışana görünüyor; aynı adlı iki çalışan birbirininkini görür. Grupları bir kez hesaba bağlayın, sonra ad eşleşmesini kapatın.')
      : __('Ad eşleşmesi kapalı: eski çağrılar yalnız bağlandığı hesaba görünür. Bağlanmamış çağrıları ekip ve yönetici görür.')) + '</p>' +
    (E.gruplar.length
      ? '<ul class="liste">' + E.gruplar.map((g, i) => `<li data-grup="${i}"><div class="govde"><b>${kac(g.ad)}</b> <span class="kucuk">· ${kac(g.birim || "-")} · ${__('{0} çağrı', [g.sayi])}${g.aday_sayisi > 1 ? " · " + __('aynı adlı {0} hesap: seçin', [g.aday_sayisi]) : ""}</span></div>${hesapSec(g)}</li>`).join("") + '</ul>' +
        '<p><button class="dugme" id="esbagla">' + __('Seçilenleri bağla') + '</button></p>'
      : '<p class="kucuk">' + __('Hesaba bağlanmamış eski çağrı yok.') + '</p>') +
    (E.ad_eslesmesi ? '<p><button class="dugme ikincil" id="eskapat">' + __('Ad eşleşmesini kapat') + '</button></p>' : '') + '</div>';
};
CIZ.kullanicilar = async () => {
  const [L, G, E] = await Promise.all([api("kullanicilar"), api("kullanicilar/gecmis?limit=50"), api("eslestir")]);
  const birimSec = '<select id="ub"><option value="">-</option>' + T.birimler.map(b => `<option value="${kacHam(b.id)}">${kac(b.ad)}</option>`).join("") + '</select>';
  const kisiSec = '<select id="up"><option value="">-</option>' + T.kisiler.map(p => `<option value="${kacHam(p.id)}">${kac(p.ad)} · ${kac(p.birim)}</option>`).join("") + '</select>';
  const depoSec = '<select id="ul"><option value="">' + __('Bütün depolar') + '</option>' + (T.lokasyonlar || []).map(l => `<option value="${kacHam(l.id)}">${kac(l.ad)}</option>`).join("") + '</select>';
  const acanSec = '<select id="ua"><option value="">-</option>' + T.acan_birimler.map(b => `<option>${kac(b)}</option>`).join("") + '</select>';
  $("#ana").innerHTML = '<h2>' + __('Kullanıcılar') + '</h2><p class="alt">' + __('Kim neyi görür: çağrı açan yalnız kendi çağrılarını; destek uzmanı ekibinin kuyruğunu, yalnız kendine atananı çözer; ekip lideri kendi ekibini; yönetici her şeyi. Uzman ve lidere depo verilirse yalnız o depoyu görür. İşten ayrılan kişinin hesabı kendiliğinden kapanır. Kural sunucuda ve Claude bağlantısında (MCP) da uygulanır.') + '</p>' +
    '<div class="kart"><ul class="liste">' + L.map(u => `<li><div class="govde"><b>${kac(u.ad)}</b> <span class="kucuk">· <span translate="no">${kacHam(u.kullanici_adi)}</span> · ${kac(ROL_AD_TR[u.rol])}${u.birim ? " · " + kac(u.birim) : ""}${u.lokasyon ? " · " + kac(u.lokasyon) : ""}${u.acan_birim ? " · " + kac(u.acan_birim) : ""}${u.bolum_sefi ? " · " + __('bölüm şefi') : ""}${u.demo ? " · " + __('demo') : ""}${u.aktif ? "" : " · " + __('kapalı')}</span></div>${u.demo ? "" : `<button class="dugme kucuk ikincil" data-duzenle="${kacHam(u.kullanici_adi)}">${__('Düzenle')}</button>`}</li>`).join("") + '</ul></div>' +
    '<div class="kart"><h3 id="ubaslik">' + __('Kullanıcı ekle') + '</h3><div class="iki">' +
    '<div><label for="uk">' + __('Kullanıcı adı') + '</label><input id="uk" maxlength="60" placeholder="ad.soyad"></div>' +
    '<div><label for="uad">' + __('Ad soyad') + '</label><input id="uad" maxlength="80"></div>' +
    '<div><label for="ur">' + __('Rol') + '</label><select id="ur">' + Object.entries(ROL_AD_TR).map(([k, v]) => `<option value="${k}">${kac(v)}</option>`).join("") + '</select></div>' +
    '<div id="u-acan"><label for="ua">' + __('Bölümü (çağrı açan)') + '</label>' + acanSec +
      '<label style="display:flex;gap:.5rem;align-items:center;margin-top:.5rem"><input type="checkbox" id="usef" style="width:auto"> ' + __('Bölüm şefi: bölümünün yazılım ve yetki taleplerini onaylar') + '</label></div>' +
    '<div id="u-kisi"><label for="up">' + __('Destek kişisi kaydı') + '</label>' + kisiSec + '</div>' +
    '<div id="u-birim"><label for="ub">' + __('Ekip') + '</label>' + birimSec + '</div>' +
    '<div id="u-depo"><label for="ul">' + __('Depo') + '</label>' + depoSec + '</div>' +
    '<div><label for="us">' + __('Geçici şifre (en az 10 karakter; boş bırakılırsa değişmez; kişi ilk girişte değiştirir)') + '</label><input id="us" type="password" autocomplete="new-password" maxlength="200"></div>' +
    '<div><label style="display:flex;gap:.5rem;align-items:center;margin-top:1.6rem"><input type="checkbox" id="uak" checked style="width:auto"> ' + __('Hesap açık') + '</label></div>' +
    '</div><p><button class="dugme" id="ukaydet">' + __('Kaydet') + '</button></p></div>' +
    '<div class="kart"><h3>' + __('Listeden hesap aç (çağrı açanlar)') + '</h3><p class="kucuk">' + __('Excel\'den kopyalayıp yapıştır ya da CSV seç. İlk satır başlık: Kullanıcı adı, Ad soyad, Bölüm. Her hesaba geçici şifre verilir; kişi ilk girişte kendi şifresini koyar. Var olan hesaplara dokunulmaz.') + '</p>' +
    '<label for="tmetin">' + __('Liste') + '</label><textarea id="tmetin" rows="5" placeholder="' + kacHam(__('Kullanıcı adı; Ad soyad; Bölüm')) + '"></textarea>' +
    '<label for="tdosya">' + __('CSV dosyası') + '</label><input id="tdosya" type="file" accept=".csv,.txt">' +
    '<p><button class="dugme" id="tac">' + __('Hesapları aç') + '</button></p><div id="tsonuc"></div></div>' +
    eslestirmeKarti(E) +
    '<div class="kart"><h3>' + __('Yetki geçmişi') + '</h3><p class="kucuk">' + __('Kim kime hangi rolü verdi, hangi hesabı kapattı. Kayıt silinmez ve düzenlenmez; şifrenin kendisi yazılmaz.') + '</p>' +
    (G.length ? '<ul class="liste">' + G.map(g => `<li><span class="kucuk" style="min-width:6.5rem">${tarih(g.zaman)}</span><div class="govde"><b translate="no">${kacHam(g.hedef)}</b> · ${kac(YETKI_ISLEM[g.islem] || g.islem)}${g.ayrinti ? ` <span class="kucuk">· <span translate="no">${kac(g.ayrinti)}</span></span>` : ""}<div class="kucuk">${__('Yapan')}: <span translate="no">${kacHam(g.yapan)}</span></div></div></li>`).join("") + '</ul>'
      : '<p class="kucuk">' + __('Henüz kayıt yok.') + '</p>') + '</div>';
  // Düzenlemede ekranın gördüğü hesap ve formun o andaki hâli: yalnız değiştirilen alan uygulanır. Yoksa eski sekmedeki ad
  // düzeltmesi, arada kapatılan hesabı yeniden açıyor, rolü ve ekibi geri alıyordu (sunucu: _yalniz_degisen).
  let duzenlenen = null;
  const formdan = () => {
    const r = $("#ur").value, ekip = ["uzman", "lider"].includes(r);
    return {ad: $("#uad").value.trim(), rol: r, acan_birim: r === "talep" ? $("#ua").value || null : null,
      kisi_id: ekip ? +$("#up").value || null : null, birim_id: ekip ? +$("#ub").value || null : null,
      lokasyon_id: ekip ? +$("#ul").value || null : null, aktif: $("#uak").checked, bolum_sefi: r === "talep" && $("#usef").checked};
  };
  const alanlar = () => { const r = $("#ur").value; $("#u-acan").hidden = r !== "talep"; $("#u-kisi").hidden = $("#u-birim").hidden = $("#u-depo").hidden = !["uzman", "lider"].includes(r); };
  $("#ur").onchange = alanlar; alanlar();
  $("#ana").onclick = e => {
    const d = e.target.closest("[data-duzenle]"); if (!d) return;
    const u = L.find(x => x.kullanici_adi === d.dataset.duzenle);
    $("#uk").value = u.kullanici_adi; $("#uad").value = u.ad; $("#ur").value = u.rol; $("#ua").value = u.acan_birim || "";
    $("#up").value = u.kisi_id || ""; $("#ub").value = u.birim_id || ""; $("#ul").value = u.lokasyon_id || ""; $("#uak").checked = !!u.aktif; $("#usef").checked = !!u.bolum_sefi; $("#us").value = "";
    $("#ubaslik").textContent = __('Düzenle: {0}', [u.kullanici_adi]); alanlar(); $("#uad").focus();
    const ilk = formdan();
    duzenlenen = {ad: u.kullanici_adi, ilk, gorulen: Object.fromEntries(Object.keys(ilk).map(a => [a, typeof ilk[a] === "boolean" ? !!u[a] : u[a]]))};
  };
  const esbagla = $("#esbagla");
  if (esbagla) esbagla.onclick = async () => {
    const secim = [...document.querySelectorAll("#eslestir [data-grup]")].map(li => [E.gruplar[+li.dataset.grup], li.querySelector("select").value])
      .filter(([, v]) => v).map(([g, v]) => ({ad: g.ad, birim: g.birim, kullanici_id: +v}));
    if (!secim.length) return bildir(__('Bağlanacak grup seçilmedi.'));
    try {
      const r = await api("eslestir", {eslesmeler: secim});
      bildir(__('{0} eski çağrı hesaba bağlandı.', [r.baglanan])); git("kullanicilar", "yenile");
    } catch (err) { if (!(err instanceof Eskidi)) bildir(err.message); }
  };
  const eskapat = $("#eskapat");
  if (eskapat) eskapat.onclick = async () => {
    const kalan = E.gruplar.reduce((t, g) => t + g.sayi, 0);
    if (!confirm(__('Ad eşleşmesi kapansın mı? Bağlanmamış {0} eski çağrı artık çalışanlara görünmez (ekip ve yönetici görür). Bu adım geri alınmaz.', [kalan]))) return;
    try {
      await api("eslestir/kapat", {});
      bildir(__('Ad eşleşmesi kapatıldı.')); git("kullanicilar", "yenile");
    } catch (err) { if (!(err instanceof Eskidi)) bildir(err.message); }
  };
  $("#tdosya").onchange = async e => {
    const f = e.target.files[0]; if (!f) return;
    const b = await f.arrayBuffer();
    let m; try { m = new TextDecoder("utf-8", {fatal: true}).decode(b); } catch { m = new TextDecoder("windows-1254").decode(b); }
    $("#tmetin").value = m;
  };
  $("#tac").onclick = async e => {
    const dugme = e.currentTarget, metin = $("#tmetin").value;
    if (!metin.trim()) return bildir(__('Liste boş.'));
    dugme.disabled = true;
    try {
      const d = await api("kullanicilar/toplu", {metin, deneme: true});
      if (!d.acilacak) return bildir(__('Açılacak yeni hesap yok: listedekilerin hepsi zaten var.'));
      if (!confirm(__('{0} hesap açılacak, {1} hesap zaten var. Devam edilsin mi?', [d.acilacak, d.var.length]))) return;
      const r = await api("kullanicilar/toplu", {metin});
      const hucre = v => /^[=+@-]/.test(v) ? "'" + v : v;
      const csv = "\ufeff" + [[__('Kullanıcı adı'), __('Ad soyad'), __('Bölüm'), __('Geçici şifre')], ...r.hesaplar.map(h => [h.kullanici_adi, hucre(h.ad), h.bolum, h.sifre])].map(x => x.map(v => '"' + String(v).replaceAll('"', '""') + '"').join(";")).join("\r\n");
      const url = URL.createObjectURL(new Blob([csv], {type: "text/csv"}));
      $("#tmetin").value = "";
      $("#tsonuc").innerHTML = '<div class="not uyari">' + __('{0} hesap açıldı. Geçici şifreler yalnız şimdi görünür: dosyayı indir, kişilere dağıt, sonra sil.', [r.hesaplar.length]) + '</div><p><a class="dugme" id="tindir" download="emanet-gecici-sifreler.csv">' + __('Geçici şifreleri indir (CSV)') + '</a></p>';
      $("#tindir").href = url;
    } catch (err) { if (!(err instanceof Eskidi)) bildir(err.message); } finally { dugme.disabled = false; }
  };
  $("#ukaydet").onclick = async () => {
    const kullanici_adi = $("#uk").value.trim().toLowerCase(), form = formdan();
    const d = duzenlenen && duzenlenen.ad === kullanici_adi ? duzenlenen : null;
    if (d) for (const a in form) if (form[a] === d.ilk[a]) form[a] = d.gorulen[a];
    try {
      await api("kullanicilar", {kullanici_adi, ...form, sifre: $("#us").value || null, ...(d ? {onceki: d.gorulen} : {yeni: true})});
      bildir(__('Kullanıcı kaydedildi.')); git("kullanicilar", "yenile");
    } catch (err) { if (!(err instanceof Eskidi)) bildir(err.message); }
  };
};
const ROL_AD_TR = {talep: __('Çağrı açan'), uzman: __('Destek uzmanı'), lider: __('Ekip lideri'), yonetici: __('Sistem yöneticisi')};

girisEkrani();

// Gizlilik bağlantısı (Aralık 2026): yalnız canlı demoda (*.ysfdurak.com) görünür; ölçüm de yalnız orada yapılır.
// Kurum kurulumunda görünmez: kurumun çalışanı ölçülmez, aydınlatmayı kurum kendisi yapar.
(() => { const g = document.getElementById('gizlilik-baglanti'); if (g && /(^|\.)ysfdurak\.com$/.test(location.hostname)) g.hidden = false; })();

// Sayı alanı odaktayken sayfa kaydırılırsa tarayıcı değeri değiştirir; kullanıcı fark etmeden başka sayı kaydedilirdi.
OrtakArayuz.sayiAlaniKoru();
