// Ortak arayüz çevirmeni (Aralık 2026). Kaynak: ysfdurak.com/araclar/ceviri/ceviri.js — projelerdeki kopyayı elle
// değiştirme; buradan kopyala (araclar/ceviri/esitle.sh). Derleme adımı olmayan arayüzler için: metinler kaynakta Türkçe
// durur, dil "en" ise ekrana giren her metin sözlükten (ceviri-en.js → window.CEVIRI_EN) çevrilir.
//
// Sıra: index.html'de <script src="ceviri-en.js"> ve <script src="ceviri.js"> app.js'ten ÖNCE gelir.
// Dil seçimi: adresteki ?lang=en|tr → localStorage "dil" → Türkçe. Sunucu iletileri de ekrana yazıldığında çevrilir.
// Kullanıcının yazdığı metin çevrilmesin diye öğeye translate="no" konur (input, textarea, contenteditable zaten atlanır).
//
// Sözlük biçimi:
//   "Kaydet": "Save"                        tam eşleşme
//   "{0} kayıt bulundu": "{0} records found" desen; {n} yerine gelen parça da sözlükte varsa o da çevrilir
//   "@parca:Toplam ": "Total "               birleştirme parçası; tam ya da desen eşleşmezse metnin içinde değiştirilir
(function () {
  'use strict';
  var dil = 'tr';
  try {
    var q = new URLSearchParams(location.search).get('lang');
    if (q === 'en' || q === 'tr') localStorage.setItem('dil', q);
    dil = q || localStorage.getItem('dil') || 'tr';
  } catch (e) {
    var q2 = /[?&]lang=(en|tr)/.exec(location.search);
    if (q2) dil = q2[1];
  }
  dil = dil === 'en' ? 'en' : 'tr';
  window.DIL = dil;
  document.documentElement.lang = dil;

  var sozluk = dil === 'en' ? window.CEVIRI_EN || {} : {};
  var tam = Object.create(null), desenler = [], parcalar = [];
  Object.keys(sozluk).forEach(function (k) {
    var v = sozluk[k];
    if (k === '@dokunma') return;
    if (k.indexOf('@parca:') === 0) parcalar.push([k.slice(7), v]);
    else if (/\{\d+\}/.test(k)) {
      var sira = [];
      var kalip = k.replace(/[.*+?^$()|[\]\\]/g, '\\$&').replace(/\\?\{(\d+)\\?\}/g, function (_, n) {
        sira.push(+n);
        return '([\\s\\S]+?)';
      });
      // Tembel ve açgözlü iki biçim: "{0} {1}. adımda" hem "Forklift 3" hem "Konveyör hattı 2" için doğru bölünsün
      desenler.push({ re: new RegExp('^' + kalip + '$'), re2: new RegExp('^' + kalip.split('([\\s\\S]+?)').join('([\\s\\S]+)') + '$'), sira: sira, re3: new RegExp('^' + kalip.split('([\\s\\S]+?)([\\s\\S]+?)').join('(\\S+)([\\s\\S]+?)') + '$'), son: (/\{(\d+)\}[.!?]?$/.exec(k) || [])[1], alinti: (k.match(/“\{\d+\}”/g) || []).map(function (x) { return x.replace(/\D/g, ''); }), hedef: v, uzunluk: k.length });
    } else { tam[k] = v; if (k.indexOf('&amp;') !== -1) tam[k.replace(/&amp;/g, '&')] = v.replace(/&amp;/g, '&'); }
  });
  desenler.sort(function (a, b) { return b.uzunluk - a.uzunluk; });
  parcalar.sort(function (a, b) { return b[0].length - a[0].length; });

  var uretilen = new Set(), eksik = new Set();
  function doldur(hedef, degerler) {
    return hedef.replace(/\{(\d+)\}/g, function (m, n) { return degerler[n] === undefined ? m : degerler[n]; });
  }
  function cevirMetin(s) {
    if (Object.prototype.hasOwnProperty.call(tam, s)) return tam[s];
    for (var i = 0; i < desenler.length; i++) {
      // üçüncü biçim: yan yana iki yer tutucuda ("{1}{2}") ilki boşluksuz sayıdır ("4.3" + " (%37 az)")
      for (var ri = 0; ri < 3; ri++) {
      var m = [desenler[i].re, desenler[i].re2, desenler[i].re3][ri].exec(s);
      if (m) {
        // Yer tutucuya gelen parça çevrilir; Türkçe harfli ama çevrilemeyen parça varsa bu desen sayılmaz
        // (yoksa "{0}. {1}" gibi geniş desen eksik çeviriyi gizlerdi)
        var d = {}, uygun = true;
        desenler[i].sira.forEach(function (n, j) {
          var p = m[j + 1], y = cevirParcali(p.trim()), pb = birimler(p);
          // Türkçe harfli ya da kelime içeren çevrilemeyen parça, ya da cümle sınırı taşıyan parça deseni geçersiz kılar
          // “{1}” tırnak içindeki yer tutucu kullanıcının yazdığı metindir: çevrilmeden kalabilir
          if (y == null && desenler[i].alinti.indexOf(String(n)) === -1 && (/[çğıöşüÇĞİÖŞÜ]/.test(pb) || /[a-z]{2,}/.test(pb.replace(/\b(?:min|h|s)\b/g, ''))) && !dokunma(p.trim())) uygun = false;
          // Cümle sınırı yalnız anahtarın sonundaki yer tutucuda olabilir ("... döngüsü). {4}"); başta ya da ortada ise yanlış bölünmedir
          if (/[.!?]\s+[A-ZÇĞİÖŞÜ]/.test(p) && String(n) !== desenler[i].son && desenler[i].alinti.indexOf(String(n)) === -1) uygun = false;
          d[n] = y == null ? pb : p.replace(p.trim(), y);
        });
        if (uygun) return doldur(desenler[i].hedef, d);
      }
      }
    }
    var r = s, degisti = false;
    parcalar.forEach(function (p) {
      if (r.indexOf(p[0]) !== -1) { r = r.split(p[0]).join(p[1]); degisti = true; }
    });
    return degisti ? r : null;
  }
  // Çevrilmeyecekler: kodlar (FL-01), kısaltmalar (MTTR), adres/yol, sayı; proje ekleri sözlükteki "@dokunma" desenleri
  var DOKUNMA = [/^[A-Z0-9]+(?:[-_.][A-Z0-9]+)+$/, /^[A-Z]{2,6}:?$/, /^(?:https?:\/\/|\/|[\w-]+\.(?:com|org|net|io)\b)/,
    /^[\d\s.,:%+\-–×/()]+$/, /^[a-z]+(?:_[a-z]+)+$/,
    /^(?:(?:Mon|Tue|Wed|Thu|Fri|Sat|Sun|Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|June?|July?|Aug(?:ust)?|Sep(?:tember)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)\b|[\d\s.,:–-])+$/].concat((sozluk['@dokunma'] || []).map(function (d) { return new RegExp(d); }));
  function dokunma(s) { return DOKUNMA.some(function (r) { return r.test(s); }); }
  // Sayıya bağlı Türkçe birimler: 45 dk → 45 min, 2.4 sa → 2.4 h, 3 kez → 3×, %67 → 67%
  function birimler(s) {
    // Türkçe sayı eki: %23’ü, %42'i, 3'ünde → ekler atılır (İngilizcede yüzde işareti sonra gelir)
    s = s.replace(/(%\s?\d+(?:[.,]\d+)?|\d+)[’'][a-zçğıöşü]+/g, '$1');
    return s.replace(/(\d)\s?dk\b/g, '$1 min').replace(/(\d)\s?sa\b/g, '$1 h').replace(/(\d)\s?sn\b/g, '$1 s')
      .replace(/(\d+) kez\b/g, '$1×').replace(/%\s?(\d+(?:[.,]\d+)?)/g, '$1%');
  }
  /** Tam, desen, " · " ile bölünmüş parçalar, sondaki (n)/%n eki, birimler; çevrilemeyen parça varsa null */
  var bellek = new Map();
  /** Sonuç önbellekli: cümle öbekleri ve iç içe bölme aynı parçayı defalarca dener (önbelleksiz üstel büyür) */
  function cevirParcali(s) {
    if (bellek.has(s)) return bellek.get(s);
    var r = cevirParcali0(s);
    if (bellek.size > 5000) bellek.clear();
    bellek.set(s, r);
    return r;
  }
  function cevirParcali0(s) {
    // Tam eşleşme önce; " · " ile bölünmüş metin desenden önce parça parça çevrilir
    // (yoksa "{0}. vardiya" deseni "Ayşe Koç · 10101 · 1. vardiya"nın tamamını yutar)
    if (Object.prototype.hasOwnProperty.call(tam, s)) return tam[s];
    if (dokunma(s)) return birimler(s);
    if (s.indexOf(' ·') === -1 && s.indexOf('· ') !== 0) {
      var r = cevirMetin(s);
      if (r != null) return r;
    }
    // Küçük harfle başlayan ya da büyütülmüş biçim: "belge ya da eğitim eksik" ↔ "Belge ya da eğitim eksik"
    var ilk = s.charAt(0), diger = ilk === ilk.toLocaleUpperCase('tr') ? ilk.toLocaleLowerCase('tr') : ilk.toLocaleUpperCase('tr');
    if (diger !== ilk && s.indexOf(' · ') === -1) {
      var v = cevirMetin(diger + s.slice(1));
      if (v != null) return (ilk === diger.toLocaleUpperCase('tr') ? v.charAt(0).toUpperCase() : v.charAt(0).toLowerCase()) + v.slice(1);
    }
    // Sondaki nokta ve "; " ile birleşmiş liste cümlesi
    if (/[^.]\.$/.test(s) && s.indexOf('; ') !== -1) {
      var liste = s.slice(0, -1).split('; ').map(function (x) { return cevirParcali(x); });
      if (liste.every(function (x) { return x != null; })) return liste.join('; ') + '.';
    }
    if (s.indexOf(' ·') !== -1 || s.indexOf('· ') === 0) {
      var tamam = true;
      var p = s.split(/(\s?·(?:\s|$))/).map(function (x) {
        if (!x.trim() || /^\s?·\s?$/.test(x)) return x;
        var y = cevirParcali(x.trim());
        if (y == null) { tamam = false; return x; }
        return x.replace(x.trim(), y);
      }).join('');
      if (tamam) return p;
      return cevirMetin(s);
    }
    var ek = /^(.+?)(\s(?:\(\d+\)|%\s?\d+(?:[.,]\d+)?|\d+(?:[.,]\d+)?(?:\s?(?:dk|sa|sn))?))$/.exec(s);
    if (ek) {
      var bas = cevirParcali(ek[1]);
      if (bas != null) return bas + birimler(ek[2]);
    }
    // Virgülle sıralanmış liste ("Serkan Aydın 3, Emre Çelik 1"): her öğe çevrilebiliyorsa
    if (s.indexOf('; ') !== -1) {
      var nv = s.replace(/[.]$/, '').split('; ').map(function (x) { return cevirParcali(x); });
      if (nv.every(function (x) { return x != null; })) return nv.join('; ') + (/[.]$/.test(s) ? '.' : '');
    }
    if (s.indexOf(', ') !== -1) {
      var yv = s.split(', ').map(function (x) { return cevirParcali(x); });
      if (yv.every(function (x) { return x != null; })) return yv.join(', ');
    }
    if (s.indexOf(', ') !== -1 || s.indexOf(' ve ') !== -1) {
      var ayr = s.split(/(, | ve )/);
      var oge = ayr.map(function (x, k) { return k % 2 ? (x === ' ve ' ? ' and ' : x) : cevirParcali(x); });
      if (oge.every(function (x) { return x != null; })) return oge.join('');
    }
    // Sondaki nokta: "Sipariş dalgası açılmıyor." → anahtar noktasız
    if (/[^.]\.$/.test(s)) {
      var nok = cevirParcali(s.slice(0, -1));
      if (nok != null) return nok + '.';
    }
    // Başta ayırıcı (", 2 türde ...", "; emniyet ..."): ayırıcı korunur, kalanı çevrilir
    var bas2 = /^([,;]\s)(.+)$/.exec(s);
    if (bas2) {
      var kal = cevirParcali(bas2[2]);
      if (kal != null) return bas2[1] + kal;
    }
    // Birden çok cümle: en uzun çevrilebilen cümle öbekleri soldan sağa (bir sözlük anahtarı iki cümle olabilir)
    var cumle = s.split(/(?<=[.!?])\s+(?=[A-ZÇĞİÖŞÜ0-9"(])/);
    if (cumle.length > 1) {
      var sonuc = [], i = 0;
      while (i < cumle.length) {
        var bulundu = null, j;
        for (j = cumle.length; j > i; j--) {
          if (j - i === cumle.length) continue;  // bütünü zaten denendi
          bulundu = cevirParcali(cumle.slice(i, j).join(' '));
          if (bulundu != null) break;
        }
        if (bulundu == null) { sonuc = null; break; }
        sonuc.push(bulundu); i = j;
      }
      if (sonuc) return sonuc.join(' ');
    }
    // "Etiket: değer" (grafik ipucu, özet satırı): iki yan ayrı çevrilir
    var iki = /^([^:]{1,80}):\s(.+)$/.exec(s);
    if (iki) {
      var sol = cevirParcali(iki[1]), sag = cevirParcali(iki[2]);
      if (sol == null) { var sol2 = cevirParcali(iki[1] + ':'); if (sol2 != null) sol = sol2.replace(/:$/, ''); }
      if (sol != null && sag != null) return sol + ': ' + sag;
    }
    // "Ad Soyad (Rol)": parantezin içi ve dışı ayrı çevrilir
    var par = /^(.+?)\s\(([^()]+)\)$/.exec(s);
    if (par) {
      var dis = cevirParcali(par[1]), ici = cevirParcali(par[2]);
      if (dis != null && ici != null) return dis + ' (' + ici + ')';
    }
    // Son çare: kısa metin sözcük sözcük ("11 Kas" → "11 Nov"); her sözcük tam eşleşmeli ya da sayı/kod olmalı
    var soz = s.split(' ');
    if (soz.length > 1 && soz.length <= 4) {
      var ceviri = soz.map(function (w) { return Object.prototype.hasOwnProperty.call(tam, w) ? tam[w] : dokunma(w) ? birimler(w) : null; });
      if (ceviri.every(function (w) { return w != null; })) return ceviri.join(' ');
    }
    var b = birimler(s);
    if (b !== s && (dokunma(b) || /^[\d\s.,:%+\-–×/()]*(?:min|h|s|×)?[\d\s.,:%+\-–×/()]*(?:min|h|s|×)?$/.test(b))) return b;
    return null;
  }
  /** Metni çevirir; baştaki/sondaki boşluk korunur. Çeviri yoksa aynı metin döner ve eksik listesine girer. */
  function T(metin) {
    if (dil !== 'en' || metin == null) return metin;
    var s = String(metin), kirp = s.trim();
    if (!kirp || uretilen.has(kirp)) return s;
    if (!/[A-Za-zÇĞİÖŞÜçğıöşü]/.test(kirp)) return /%\s?\d/.test(kirp) ? s.replace(kirp, birimler(kirp)) : s;
    var r = cevirParcali(kirp);
    if (r == null) { eksik.add(kirp); return s; }
    uretilen.add(r.trim());
    return s.replace(kirp, r);
  }
  window.T = T;
  window.ceviriEksik = function () { return Array.from(eksik); };

  /** Dili değiştirip sayfayı yeniden yükler (adres korunur) */
  window.dilDegistir = function (yeni) {
    try { localStorage.setItem('dil', yeni); } catch (e) { /* yok say */ }
    var u = new URL(location.href);
    u.searchParams.set('lang', yeni);
    location.replace(u.toString());
  };

  if (dil !== 'en') return;

  // Tarih ve sayı biçimi: kodda 'tr-TR' yazılı olsa da İngilizcede en-GB biçimi
  function yerel(l) { return l === undefined || /^tr\b/i.test(String(l)) ? 'en-GB' : l; }
  ['toLocaleDateString', 'toLocaleTimeString', 'toLocaleString'].forEach(function (a) {
    var o = Date.prototype[a];
    Date.prototype[a] = function (l, s) { return o.call(this, yerel(l), s); };
  });
  var sayiO = Number.prototype.toLocaleString;
  Number.prototype.toLocaleString = function (l, s) { return sayiO.call(this, yerel(l), s); };
  ['DateTimeFormat', 'NumberFormat', 'RelativeTimeFormat', 'PluralRules', 'ListFormat'].forEach(function (a) {
    var O = Intl[a];
    if (!O) return;
    var Y = function (l, s) { return new O(yerel(l), s); };
    Y.prototype = O.prototype;
    Y.supportedLocalesOf = O.supportedLocalesOf;
    Intl[a] = Y;
  });
  // Onay/uyarı kutuları da çevrilsin
  ['alert', 'confirm', 'prompt'].forEach(function (a) {
    var o = window[a];
    if (o) window[a] = function (m, d) { return o.call(window, T(m), d); };
  });

  var NITELIK = ['placeholder', 'title', 'aria-label', 'alt', 'data-ipucu'];
  function atla(e) {
    for (var x = e; x && x.nodeType === 1; x = x.parentNode) {
      var t = x.tagName;
      if (t === 'SCRIPT' || t === 'STYLE' || t === 'TEXTAREA' || t === 'CODE' || t === 'PRE') return true;
      if (x.getAttribute('translate') === 'no' || x.isContentEditable) return true;
    }
    return false;
  }
  function metinDugumu(d) {
    if (d.parentNode && !atla(d.parentNode)) {
      var y = T(d.nodeValue);
      if (y !== d.nodeValue) d.nodeValue = y;
    }
  }
  function oge(e) {
    if (atla(e)) return;
    NITELIK.forEach(function (n) {
      var v = e.getAttribute(n);
      if (v) { var y = T(v); if (y !== v) e.setAttribute(n, y); }
    });
    if (e.tagName === 'INPUT' && /^(button|submit|reset)$/i.test(e.type) && e.value) e.value = T(e.value);
    if (e.tagName === 'META' && e.name === 'description') e.content = T(e.content);
  }
  function agac(k) {
    if (k.nodeType === 3) return metinDugumu(k);
    if (k.nodeType !== 1 && k.nodeType !== 11) return;
    if (k.nodeType === 1) oge(k);
    var w = document.createTreeWalker(k, 5 /* öğe + metin */);
    for (var d = w.nextNode(); d; d = w.nextNode()) d.nodeType === 3 ? metinDugumu(d) : oge(d);
  }
  var baslik = document.title;
  function sayfaBasligi() {
    if (document.title !== baslik) { baslik = T(document.title); document.title = baslik; }
  }
  function basla() {
    document.title = baslik = T(document.title);
    agac(document.documentElement);
    new MutationObserver(function (kayitlar) {
      kayitlar.forEach(function (k) {
        if (k.type === 'childList') k.addedNodes.forEach(agac);
        else if (k.type === 'characterData') metinDugumu(k.target);
        else if (k.type === 'attributes') oge(k.target);
      });
      sayfaBasligi();
    }).observe(document.documentElement, {
      childList: true, subtree: true, characterData: true, attributes: true, attributeFilter: NITELIK,
    });
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', basla);
  else basla();
  // Gövde ayrıştırılırken eklenen içerik de DOMContentLoaded'dan önce çevrilsin diye gözlemci erken başlar
  if (document.readyState === 'loading') {
    new MutationObserver(function (kayitlar, g) {
      kayitlar.forEach(function (k) { k.addedNodes.forEach(agac); });
      if (document.readyState !== 'loading') g.disconnect();
    }).observe(document.documentElement, { childList: true, subtree: true });
  }
})();
