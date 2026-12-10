// Ortak anahtar tabanlı çeviri (Aralık 2026). Kaynak: ysfdurak.com/araclar/i18n/i18n.js — projelerdeki kopyayı elle
// değiştirme; esitle.sh ile kopyala. Eğitim notu: docs/ogrenme (i18n bölümü) ve projelerin "İngilizce sürüm" belgesi.
//
// Yöntem (gettext / ICU MessageFormat): metin kodda açıkça işaretlenir, anahtar Türkçe kaynak metnin kendisidir.
//   __('Toplama Simülasyonu')                    → "Picking Simulation"
//   __('{0} adres', [n])                         → "{0, plural, one {# location} other {# locations}}" → "1 location"
//   __a('Seçim modu (V)')                        → HTML nitelik değeri için kaçışlı (title="…")
//   __c('raf', 'Kat')                            → bağlam: aynı Türkçe metnin bağlama göre farklı çevirisi ("raf|Kat" → "Level")
// Katalog: window.I18N_EN = { "Türkçe metin": "English message" } (i18n-en.js). Türkçe kipte katalog kullanılmaz.
// Statik HTML: <x data-i18n>Metin</x>, nitelik için data-i18n-attr="title placeholder".
// Dil: ?lang=en|tr → localStorage "dil" → Türkçe. İngilizce kipte tarayıcı aynı kökenli fetch isteklerine "X-Dil: en" ekler.
// Sunucuda (Node): katalog globalThis.I18N_EN'e konur, istek dili globalThis.I18N_DIL = () => 'en'|'tr' ile verilir
// (ör. AsyncLocalStorage). Ayarlanmazsa dil Türkçedir. __v(deger): veri değeri (örnek veri adı) katalogda varsa çevrilir.
// __d(metin): sunucunun Türkçe sakladığı metin; katalogdaki {0}'lı iletiler desen olarak denenir ("Roller atandı: Ali").
(function (G) {
  'use strict';
  var W = typeof window !== 'undefined' ? window : null;
  var dil = 'tr';
  if (W && W.location) {
    try {
      var q = new URLSearchParams(W.location.search).get('lang');
      if (q === 'en' || q === 'tr') W.localStorage.setItem('dil', q);
      dil = q || W.localStorage.getItem('dil') || 'tr';
    } catch (e) {
      var q2 = /[?&]lang=(en|tr)/.exec(W.location.search || '');
      if (q2) dil = q2[1];
    }
  }
  dil = dil === 'en' ? 'en' : 'tr';
  G.DIL = dil;
  if (W && W.document && W.document.documentElement) W.document.documentElement.lang = dil;

  var eksik = new Set();
  function kat() { return G.I18N_EN || {}; }
  /** Etkin dil: sunucuda istek başına (I18N_DIL), tarayıcıda sayfa başına */
  function etkin() { return typeof G.I18N_DIL === 'function' ? (G.I18N_DIL() === 'en' ? 'en' : 'tr') : dil; }
  var KURALLAR = {};
  function kural() {
    var d = etkin();
    if (!KURALLAR[d] && typeof Intl !== 'undefined' && Intl.PluralRules) KURALLAR[d] = new Intl.PluralRules(d);
    return KURALLAR[d] || null;
  }

  /** Türkçe ondalık virgül ("6,5") İngilizcede noktaya; binlik (3 basamak) dokunulmaz */
  function deger(v) {
    if (v === undefined || v === null) return '';
    var s = String(v);
    if (etkin() !== 'en') return s;
    if (/^-?\d+,\d{1,2}$/.test(s)) return s.replace(',', '.');
    // Değer katalogda anahtar olarak varsa (örnek veri: konu adı, rol) çevrilir: __('{0} çözüyor', [konu])
    var EN = kat();
    return typeof v === 'string' && Object.prototype.hasOwnProperty.call(EN, s) ? EN[s] : s;
  }
  function sayi(v) { var n = Number(String(v).replace(',', '.')); return isFinite(n) ? n : NaN; }

  /** ICU alt kümesi: {0}, {ad}, {0, plural, one {# x} other {# xs}}, {0, select, a {…} other {…}}; '#' = sayı */
  function bicimle(m, a) {
    a = a || [];
    var out = '', i = 0;
    while (i < m.length) {
      var c = m[i];
      if (c !== '{') { out += c; i++; continue; }
      // eşleşen kapanış süslüsünü bul (iç içe)
      var d = 1, j = i + 1;
      while (j < m.length && d) { if (m[j] === '{') d++; else if (m[j] === '}') d--; j++; }
      var ic = m.slice(i + 1, j - 1), virgul = ic.indexOf(',');
      if (virgul < 0) {
        var ad = ic.trim();
        out += Object.prototype.hasOwnProperty.call(a, ad) ? deger(a[ad]) : '{' + ic + '}';
      } else {
        var ad2 = ic.slice(0, virgul).trim(), geri = ic.slice(virgul + 1), virgul2 = geri.indexOf(','),
          tur = geri.slice(0, virgul2).trim(), secenekler = geri.slice(virgul2 + 1), v = a[ad2], secim = {}, k = 0;
        // "one {…} other {…}" ayrıştır
        while (k < secenekler.length) {
          var bas = secenekler.indexOf('{', k); if (bas < 0) break;
          var anahtar = secenekler.slice(k, bas).trim(), dd = 1, e = bas + 1;
          while (e < secenekler.length && dd) { if (secenekler[e] === '{') dd++; else if (secenekler[e] === '}') dd--; e++; }
          secim[anahtar] = secenekler.slice(bas + 1, e - 1); k = e;
        }
        var parca;
        if (tur === 'plural') {
          var n = sayi(v), K = kural(), tur2 = isFinite(n) && K ? K.select(n) : 'other';
          parca = secim['=' + n] !== undefined ? secim['=' + n] : secim[tur2] !== undefined ? secim[tur2] : secim.other || '';
          parca = bicimle(parca, a).replace(/#/g, deger(v));
        } else {
          parca = bicimle(secim[String(v)] !== undefined ? secim[String(v)] : secim.other || '', a);
        }
        out += parca;
      }
      i = j;
    }
    return out;
  }

  /** Metni çevirir; Türkçe kipte yalnız biçimlendirir. Katalogda olmayan metin Türkçe kalır ve eksik listesine düşer. */
  function __(metin, a) {
    if (metin === undefined || metin === null) return '';
    var m = String(metin), EN = kat();
    if (etkin() === 'en') {
      if (Object.prototype.hasOwnProperty.call(EN, m)) m = EN[m];
      else if (/[A-Za-zÇĞİÖŞÜçğıöşü]/.test(m)) eksik.add(m);
    }
    return a ? bicimle(m, a) : m;
  }
  /** Bağlamlı metin: katalog anahtarı "bağlam|Metin"; Türkçede bağlam görünmez */
  function __c(baglam, metin, a) {
    var EN = kat();
    if (etkin() === 'en' && Object.prototype.hasOwnProperty.call(EN, baglam + '|' + metin)) return bicimle(EN[baglam + '|' + metin], a);
    return __(metin, a);
  }
  /** Veri değeri (örnek veri adı, sunucudan gelen sabit etiket): katalogda varsa çevrilir, yoksa olduğu gibi kalır (eksik sayılmaz) */
  function __v(deger) {
    if (deger === undefined || deger === null) return '';
    var m = String(deger), EN = kat();
    return etkin() === 'en' && Object.prototype.hasOwnProperty.call(EN, m) ? EN[m] : m;
  }
  /** HTML nitelik değeri için kaçışlı çeviri */
  function __a(metin, a) {
    return __(metin, a).replace(/[&<>"]/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]; });
  }
  // Sunucunun Türkçe sakladığı ya da yazma isteğinde Türkçe ürettiği metin ("Roller atandı: Ali"): katalog anahtarları
  // ({0} içeren) desen olarak denenir; parçalar da aynı yolla çevrilir. Tahmin yoktur: yalnız katalogdaki iletiler.
  var desenler = null, dCache = new Map(), sunucuEksik = new Set();
  function desenKur() {
    var EN = kat();
    desenler = Object.keys(EN).filter(function (k) { return /\{\d+\}/.test(k) && !/\{\d+,/.test(k) && !/\|/.test(k)
      && /[A-Za-zÇĞİÖŞÜçğıöşü]{3,}/.test(k.replace(/\{\d+\}/g, ' '))
      // kelimeye yapışık yer tutucu ("çözüm{1}") kelimenin ortasını yakalar ("çözümü" → "resolutionsü"): desen olmaz
      && !/[A-Za-zÇĞİÖŞÜçğıöşü]\{\d+\}|\{\d+\}[A-Za-zÇĞİÖŞÜçğıöşü]/.test(k); }).map(function (k) {
      var parcalar = k.split(/(\{\d+\})/), sira = [], re = '';
      parcalar.forEach(function (p) {
        var m = /^\{(\d+)\}$/.exec(p);
        if (m) { sira.push(+m[1]); re += '([\\s\\S]+?)'; } else re += p.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
      });
      var uzun = parcalar.filter(function (p) { return !/^\{\d+\}$/.test(p); }).sort(function (x, y) { return y.length - x.length; })[0] || '';
      return { k: k, re: new RegExp('^' + re + '$'), sira: sira, uzun: uzun, harf: k.replace(/\{\d+\}/g, '').length };
    }).sort(function (x, y) { return y.harf - x.harf; });
  }
  // Türkçe sayı eki ve yüzde: "%67'sini" → "67%", "8'i" → "8"
  function ekSil(v) {
    var m = /^(%?)(-?\d+(?:[.,]\d+)?)(['’][a-zçğıöşü]+)?$/.exec(v);
    return m ? (m[1] ? m[2] + '%' : m[2]) : v;
  }
  function __d(metin) {
    if (metin === undefined || metin === null) return '';
    var m = String(metin);
    if (etkin() !== 'en' || !m) return m;
    var EN = kat();
    if (Object.prototype.hasOwnProperty.call(EN, m)) return EN[m];
    if (!/[A-Za-zÇĞİÖŞÜçğıöşü]{3,}/.test(m) || m.length > 2000) return m;
    // Baştaki/sondaki boşluk korunur: ' ' + ad
    var bosluk = /^(\s*)([\s\S]*?)(\s*)$/.exec(m);
    if (bosluk[1] || bosluk[3]) return bosluk[1] + __d(bosluk[2]) + bosluk[3];
    if (dCache.has(m)) return dCache.get(m);
    if (!desenler) desenKur();
    var out = m;
    for (var i = 0; i < desenler.length; i++) {
      var d = desenler[i];
      if (d.uzun && m.indexOf(d.uzun) < 0) continue;
      var r = d.re.exec(m);
      if (!r) continue;
      var a = [];
      d.sira.forEach(function (no, j) { a[no] = __d(ekSil(r[j + 1])); });
      out = bicimle(EN[d.k], a);
      break;
    }
    // Sona eklenmiş sayısal ek ("… (3/8)", "… (%40)") ya da baştaki ayırıcı ("· …"): gövde ayrıca denenir
    if (out === m) {
      var ek = /^(·\s+)?([\s\S]*?[^\s])(\s*\([\d\/., %]+\))?$/.exec(m);
      if (ek && (ek[1] || ek[3]) && ek[2] !== m) { var g = __d(ek[2]); if (g !== ek[2]) out = (ek[1] || '') + g + (ek[3] || ''); }
    }
    // Sıra numarası ("1. Ekipman uygun değil") ve sondaki parantez ("Ali Yılmaz (Çalışan)"): parçalar ayrı denenir
    if (out === m) {
      var sn = /^(\d+\.\s+)([\s\S]+)$/.exec(m);
      if (sn) { var g1 = __d(sn[2]); if (g1 !== sn[2]) out = sn[1] + g1; }
    }
    if (out === m) {
      var pr = /^([\s\S]*?\S)\s\(([^()]+)\)$/.exec(m);
      if (pr) { var h = __d(pr[1]), ic = __d(pr[2]); if (h !== pr[1] || ic !== pr[2]) out = h + ' (' + ic + ')'; }
    }
    // Veri adı + sayı ("Küçük duruşlar 37%", "Forklift 3"): baştaki katalog anahtarı çevrilir, kalan yalnız sayı/simge
    if (out === m) {
      var ks = m.split(' ');
      for (var i = ks.length - 1; i > 0; i--) {
        var bas = ks.slice(0, i).join(' '), kalan = ks.slice(i).join(' ');
        if (!/[A-Za-zÇĞİÖŞÜçğıöşü]{2,}/.test(kalan) && Object.prototype.hasOwnProperty.call(EN, bas)) { out = EN[bas] + ' ' + kalan; break; }
      }
    }
    // Ayırıcıyla birleşmiş kısa parçalar ("Atandı → Kapalı", "Bakım · Gece"): her parça ayrı denenir
    if (out === m && /\s(→|·)\s/.test(m)) {
      var parca = m.split(/(\s(?:→|·)\s)/), yeni = parca.map(function (p, i) { return i % 2 ? p : __d(p); }).join('');
      if (yeni !== m) out = yeni;
    }
    // Art arda eklenmiş cümleler ("İş yükü: … seçildi. En benzer 15 … çözmüş."): bütünü desen tutmazsa her cümle ayrı
    // denenir. Sunucu nedenleri " " ile birleştirince bütün metin hiçbir desene uymuyordu (Emanet, 10 Aralık 2026).
    if (out === m && /[.!?]\s+(?=[A-ZÇĞİÖŞÜ0-9“"'(])/.test(m)) {
      var cumle = m.split(/([.!?]\s+)(?=[A-ZÇĞİÖŞÜ0-9“"'(])/), birlesik = '';
      for (var c = 0; c < cumle.length; c += 2) birlesik += __d(cumle[c] + (cumle[c + 1] ? cumle[c + 1].trim() : '')) + (cumle[c + 1] ? ' ' : '');
      if (birlesik !== m) out = birlesik;
    }
    if (out === m && /[çğıöşüÇĞİÖŞÜ]/.test(m)) sunucuEksik.add(m);
    if (dCache.size > 5000) dCache.clear();
    dCache.set(m, out);
    return out;
  }
  /** İşaret (gettext N_): metni değiştirmez; katalog ve denetim için iletidir. Sunucuda modül düzeyi sabitlerde
   * (başlangıçta bir kez hesaplanır, istek dili yok): gösterimde __d() ya da __() argümanı olarak çevrilir. */
  function __n(metin) { return metin === undefined || metin === null ? '' : String(metin); }
  G.__ = __; G.__c = __c; G.__a = __a; G.__v = __v; G.__d = __d; G.__n = __n;
  G.i18nSunucuEksik = function () { return Array.from(sunucuEksik); };
  G.i18nEksik = function () { return Array.from(eksik); };
  G.i18nBicimle = bicimle;   // testler için

  if (!W || !W.document) return;

  /** Dili değiştirip sayfayı yeniden yükler (adres korunur) */
  W.dilDegistir = function (yeni) {
    try { W.localStorage.setItem('dil', yeni); } catch (e) { /* yok say */ }
    var u = new URL(W.location.href);
    u.searchParams.set('lang', yeni);
    W.location.replace(u.toString());
  };

  if (dil !== 'en') return;

  // Sunucu metinleri de İngilizce gelsin: aynı kökenli isteklere dil başlığı
  if (W.fetch) {
    var fetchO = W.fetch;
    W.fetch = function (girdi, ayar) {
      try {
        var adres = typeof girdi === 'string' ? girdi : girdi && girdi.url;
        if (adres && new URL(adres, W.location.href).origin === W.location.origin) {
          ayar = Object.assign({}, ayar);
          var h = new Headers(ayar.headers || (typeof girdi !== 'string' && girdi.headers) || {});
          if (!h.has('X-Dil')) h.set('X-Dil', 'en');
          ayar.headers = h;
        }
      } catch (e) { /* adres çözülemedi: başlıksız gönder */ }
      return fetchO.call(this, girdi, ayar);
    };
  }

  // Kodda 'tr-TR' yazılı tarih ve sayı biçimi İngilizcede en-GB olur
  function yerel(l) { return l === undefined || /^tr\b/i.test(String(l)) ? 'en-GB' : l; }
  ['toLocaleDateString', 'toLocaleTimeString', 'toLocaleString'].forEach(function (y) {
    var o = Date.prototype[y];
    Date.prototype[y] = function (l, s) { return o.call(this, yerel(l), s); };
  });
  var sayiO = Number.prototype.toLocaleString;
  Number.prototype.toLocaleString = function (l, s) { return sayiO.call(this, yerel(l), s); };
  ['DateTimeFormat', 'NumberFormat', 'RelativeTimeFormat', 'PluralRules', 'ListFormat'].forEach(function (y) {
    var O = Intl[y];
    if (!O) return;
    var Y = function (l, s) { return new O(yerel(l), s); };
    Y.prototype = O.prototype;
    Y.supportedLocalesOf = O.supportedLocalesOf;
    Intl[y] = Y;
  });

  // Statik HTML: data-i18n (içerik) ve data-i18n-attr (nitelikler)
  // Betik, sayfa yüklenmeden bir öğeye __() ile yazdıysa metin zaten çevrilmiştir: ikinci kez çevrilmez.
  var cevrilmis = null;
  function zatenCevrilmis(v) {
    if (!cevrilmis) { cevrilmis = new Set(); var EN = kat(); Object.keys(EN).forEach(function (k) { cevrilmis.add(String(EN[k])); }); }
    return cevrilmis.has(v);
  }
  function statik(kok) {
    var en = G.DIL === 'en';
    (kok.querySelectorAll ? kok : W.document).querySelectorAll('[data-i18n],[data-i18n-attr]').forEach(function (e) {
      if (e.__i18n) return; e.__i18n = 1;
      if (e.hasAttribute('data-i18n')) { var t = e.textContent.trim(); if (!(en && zatenCevrilmis(t))) e.textContent = __(t); }
      (e.getAttribute('data-i18n-attr') || '').split(/\s+/).forEach(function (n) {
        var v = n && e.getAttribute(n); if (v && !(en && zatenCevrilmis(v))) e.setAttribute(n, __(v));
      });
    });
    if (W.document.title) W.document.title = __(W.document.title);
  }
  // Sonradan eklenen HTML parçası için: i18nStatik(kapsayici)
  G.i18nStatik = statik;
  if (W.document.readyState === 'loading') W.document.addEventListener('DOMContentLoaded', function () { statik(W.document); });
  else statik(W.document);
})(typeof globalThis !== 'undefined' ? globalThis : this);
