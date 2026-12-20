/*! Geri bildirim ver · ağ isteği göndermeyen ortak geri bildirim düğmesi
 * Kaynak: ysfdurak.com/sablonlar/geri-bildirim
 * Bu dosyayı projede değiştirme: önce şablonda değiştir, sonra kopyala (tara.py → kopya-sapma).
 *
 * Ne yapar: üst çubuğa (sığmazsa sayfa sonuna) "Geri bildirim ver" düğmesi koyar; açılan pencere uzmana üç soru sorar ve iki yol verir:
 * "E-postayla gönder" (kullanıcının kendi e-posta programı) ve "GitHub'da konu aç". Uygulama hiçbir istek göndermez,
 * kayıt ya da dosya eklemez; yalnız kullanıcının yazdığı mesaj kendi programından gider. "Veri cihazdan çıkmaz"
 * sözü olan projelerde ortak ölçüm düğmesinin (olcum.ysfdurak.com) yerine budur.
 *
 * Kullanım:
 *   <script src="geri-bildirim.js" defer data-proje="Kıyas" data-depo="ysfdurak/kiyas" data-surum="1.2.0"></script>
 * Ayarlar (script etiketinde):
 *   data-proje   Görünen ad (e-posta konusu ve GitHub başlığı)          zorunlu
 *   data-depo    GitHub deposu (sahip/ad); boşsa GitHub düğmesi çıkmaz
 *   data-surum   Uygulama sürümü (e-posta gövdesine yazılır)
 *   data-adres   Kurum kurulumunda kendi adresiniz. Boşsa geliştiriciye (iletisim@ / contact@ysfdurak.com) gider.
 *                Kurum adresi yazılınca GitHub düğmesi gizlenir (kurum içi geri bildirim dışarı gitmesin).
 *   data-kapali  Varsa hiçbir şey görünmez (kurum geri bildirimi kapatmak isterse).
 *   data-dugme   "yok": köşe düğmesi çıkmaz, uygulama kendi düğmesinden window.geriBildirim.ac() çağırır.
 *   data-dil     "tr" | "en"; yoksa <html lang> izlenir (uygulama dili sonradan değişirse düğme de değişir).
 *   data-konum   "sol" ise sol altta durur.
 *   data-renk    Düğme rengi (varsayılan #17364a).
 * Yer tutucu (önerilen): üst çubukta <span data-geri-bildirim-yer></span> varsa düğme ölçüm yapmadan, simge olarak oraya girer.
 *   Yer tutucuya projenin CSS'i 40×40 yer ayırır; açılışta hiçbir öğe kaymaz. Yoksa düğme sayfa açıldıktan sonra yer arar ve
 *   üst çubuğa girerken yanındakileri kaydırabilir (20 Aralık 2026: Zimmet, Emanet, Termin). Ortak ekran testi bunu denetler.
 * Masaüstü sarmalayıcı kurum ayarını dosyadan okuyup window.geriBildirim.ayarla({ adres }) ya da ({ kapali: true }) çağırır.
 * Betik derlemede sayfaya gömülüyorsa aynı ayarlar <meta name="geri-bildirim" data-proje="…"> etiketine yazılır.
 */
(function () {
  'use strict';
  if (window.geriBildirim) return;
  var betik = document.currentScript || document.querySelector('script[src*="geri-bildirim"]');
  // Ayar script etiketinden okunur; betik derlemede sayfaya gömülüyorsa (tek dosya) <meta name="geri-bildirim" data-…> kullanılır.
  var meta = document.querySelector('meta[name="geri-bildirim"]');
  var veri = function (k) {
    var v = betik ? betik.getAttribute('data-' + k) : null;
    return v !== null ? v : (meta ? meta.getAttribute('data-' + k) : null);
  };
  if (veri('kapali') !== null) { window.geriBildirim = { ac: function () {}, kapali: true }; return; }

  var VARSAYILAN = { tr: 'iletisim@ysfdurak.com', en: 'contact@ysfdurak.com' };
  var KURUM = (veri('adres') || '').trim();
  var KAPALI = false;
  var PROJE = veri('proje') || document.title || 'Uygulama';
  var DEPO = (veri('depo') || '').trim();
  var SURUM = veri('surum') || '';
  var KONUM = veri('konum') === 'sol' ? 'sol' : 'sag';
  var RENK = veri('renk') || '#17364a';

  var METIN = {
    tr: {
      dugme: 'Geri bildirim ver',
      baslik: 'Geri bildirim ver',
      giris: PROJE + ' açık beta aşamasında. Bir hata, eksik bir adım ya da sahadaki pratiğinle uyuşmayan bir tercih görürsen bilmek isterim; alan uzmanlarının görüşü özellikle değerli.',
      gizlilik: 'Kayıtların gönderilmez.',
      gizlilik2: 'Uygulama hiçbir veriyi dışarı yollamaz; yalnız senin yazdığın mesaj, kendi e-posta programından ya da GitHub hesabından gider.',
      kurumGiris: 'Görüşünü ve karşılaştığın sorunu kurumundaki sorumluya ilet.',
      sorular: ['Bir hesapta, kuralda ya da metinde hata gördün mü? Hangi ekranda, hangi değerlerle?',
        'Eksik bulduğun ya da sahadaki pratiğinle uyuşmayan bir adım var mı?',
        'İşinde ya da eğitimde kullanır mıydın, kullanmazsan neden?'],
      eposta: 'E-postayla gönder', github: 'GitHub’da konu aç', kopyala: 'Adresi kopyala', kopyalandi: 'Adres kopyalandı',
      adresNot: 'E-posta programın açılmazsa adres:', kapat: 'Kapat',
      konu: ' geri bildirimi', govdeBas: 'Yanıtlarını soruların altına yazabilirsin.', surum: 'Sürüm', sayfa: 'Sayfa'
    },
    en: {
      dugme: 'Give feedback',
      baslik: 'Give feedback',
      giris: PROJE + ' is in open beta. If you see an error, a missing step or a choice that does not match your practice in the field, I would like to know; the views of domain specialists are especially valuable.',
      gizlilik: 'Your records are not sent.',
      gizlilik2: 'The app sends no data anywhere; only the message you write leaves, from your own email program or GitHub account.',
      kurumGiris: 'Send your view or the problem you ran into to the person responsible in your organisation.',
      sorular: ['Did you see an error in a calculation, a rule or a text? On which screen, with which values?',
        'Is there a step you found missing or that does not match your practice in the field?',
        'Would you use it in your work or in training? If not, why not?'],
      eposta: 'Send by email', github: 'Open an issue on GitHub', kopyala: 'Copy address', kopyalandi: 'Address copied',
      adresNot: 'If your email program does not open, the address is:', kapat: 'Close',
      konu: ' feedback', govdeBas: 'You can write your answers under the questions.', surum: 'Version', sayfa: 'Page'
    }
  };

  function dil() {
    var d = (veri('dil') || document.documentElement.getAttribute('lang') || 'tr').slice(0, 2).toLowerCase();
    return d === 'en' ? 'en' : 'tr';
  }
  function adres() { return KURUM || VARSAYILAN[dil()]; }

  function govde(m) {
    var satir = [m.govdeBas, ''];
    m.sorular.forEach(function (s, i) { satir.push((i + 1) + '. ' + s, '', ''); });
    satir.push('—', PROJE + (SURUM ? ' · ' + m.surum + ' ' + SURUM : '') + ' · ' + m.sayfa + ': ' + location.pathname + location.hash);
    return satir.join('\n');
  }
  function mailto(m) {
    return 'mailto:' + adres() + '?subject=' + encodeURIComponent(PROJE + m.konu) + '&body=' + encodeURIComponent(govde(m));
  }
  function ghUrl(m) {
    return 'https://github.com/' + DEPO + '/issues/new?title=' + encodeURIComponent(PROJE + m.konu) + '&body=' + encodeURIComponent(govde(m));
  }

  var CSS =
    ':host{all:initial}' +
    '*{box-sizing:border-box;font-family:system-ui,-apple-system,"Segoe UI",Roboto,sans-serif}' +
    '.dugme{display:inline-flex;align-items:center;justify-content:center;gap:6px;min-height:40px;border-radius:999px;font-size:14px;font-weight:600;cursor:pointer;white-space:nowrap}' +
    '.cubuk,.simge{background:transparent;color:inherit;border:1px solid currentColor;padding:4px 13px;min-height:34px}.simge{width:40px;height:40px;padding:0}' +
    '.baglanti{background:none;color:inherit;border:0;padding:0;min-height:24px;font-weight:400;text-decoration:underline}.baglanti .ikon{display:none}' +
    '.son{background:transparent;color:inherit;border:1px solid currentColor;padding:8px 16px;margin:12px 16px calc(16px + var(--altbosluk,0px))}' +
    '.kose{position:fixed;bottom:calc(16px + var(--altbosluk,0px));z-index:2147483000;border:0;background:var(--renk);color:#fff;padding:10px 16px;box-shadow:0 4px 14px rgba(0,0,0,.18)}' +
    '@media(max-width:599px){.kose{width:48px;height:48px;padding:0}.kose .yazi{position:absolute;width:1px;height:1px;overflow:hidden;clip:rect(0 0 0 0)}}' +
    '.sag{right:16px}.sol{left:16px}.ikon{width:20px;height:20px;flex:none}' +
    '.simge .yazi{position:absolute;width:1px;height:1px;overflow:hidden;clip:rect(0 0 0 0);white-space:nowrap}' +
    '@media print{.dugme,.perde{display:none!important}}' +
    '.perde{position:fixed;inset:0;z-index:2147483001;background:rgba(15,23,42,.45);display:flex;align-items:center;justify-content:center;padding:16px}' +
    '.perde[hidden]{display:none}' +
    '.kutu{background:#fff;color:#1f2933;border-radius:12px;max-width:520px;width:100%;max-height:calc(100vh - 32px);overflow:auto;padding:20px 22px;box-shadow:0 12px 40px rgba(0,0,0,.25);font-size:15px;line-height:1.5}' +
    'h2{margin:0 0 10px;font-size:18px}p{margin:0 0 10px}ol{margin:0 0 12px;padding-left:20px}li{margin:0 0 4px}' +
    '.yol{display:flex;flex-wrap:wrap;gap:8px;margin:14px 0 10px}' +
    '.btn{display:inline-flex;align-items:center;min-height:42px;padding:8px 14px;border-radius:8px;border:1px solid var(--renk);background:#fff;color:var(--renk);font-size:14px;font-weight:600;text-decoration:none;cursor:pointer}' +
    '.btn.ana{background:var(--renk);color:#fff}.not{font-size:13px;color:#52606d}.alt{display:flex;justify-content:flex-end;margin-top:6px}' +
    '.dugme:focus-visible,.btn:focus-visible{outline:3px solid #7cc39b;outline-offset:2px}' +
    '@media(prefers-color-scheme:dark){.kutu{background:#1f2933;color:#e4e7eb}.btn{background:#1f2933}.btn.ana{background:var(--renk)}.not{color:#9aa5b1}}';

  var kok, golge, perde, sonOdak, dugme, dkok;
  function stilVer(g, css) {
    try { var s = new CSSStyleSheet(); s.replaceSync(css); g.adoptedStyleSheets = [s]; }
    catch (e) { var st = document.createElement('style'); st.textContent = css; g.appendChild(st); }
  }
  function kur() {
    if (kok) return;
    kok = document.createElement('div');
    kok.setAttribute('data-geri-bildirim', '');
    golge = kok.attachShadow({ mode: 'open' });
    stilVer(golge, CSS);
    kok.style.setProperty('--renk', RENK);
    if (veri('dugme') !== 'yok') {
      dkok = document.createElement('span');
      dkok.setAttribute('data-geri-bildirim-dugme', '');
      var dgolge = dkok.attachShadow({ mode: 'open' });
      stilVer(dgolge, CSS.replace(':host{all:initial}', ':host([hidden]){display:none!important}:host{all:initial;display:inline-flex;flex:none;color:inherit;position:relative;margin-inline-start:6px;vertical-align:middle}:host([data-yer=son]){display:flex;justify-content:center;margin:0}:host([data-yer=yuva]){margin:0}'));
      dkok.style.setProperty('--renk', RENK);
      dugme = document.createElement('button');
      dugme.type = 'button';
      dugme.className = 'dugme';
      dugme.innerHTML = '<svg class="ikon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"/></svg><span class="yazi"></span>';
      dugme.addEventListener('click', ac);
      dgolge.appendChild(dugme);
    }
    perde = document.createElement('div');
    perde.className = 'perde';
    perde.hidden = true;
    perde.addEventListener('click', function (e) { if (e.target === perde) kapat(); });
    perde.addEventListener('keydown', function (e) { if (e.key === 'Escape') { e.preventDefault(); kapat(); } });
    golge.appendChild(perde);
    document.body.appendChild(kok);
    yazilari();
  }

  function el(etiket, ozellik, metin) {
    var e = document.createElement(etiket);
    Object.keys(ozellik || {}).forEach(function (k) { e.setAttribute(k, ozellik[k]); });
    if (metin != null) e.textContent = metin;
    return e;
  }

  function yazilari() {
    if (!dugme) return;
    var m = METIN[dil()];
    dugme.querySelector('.yazi').textContent = m.dugme;
    dugme.setAttribute('aria-label', m.dugme);
  }

  function icerik() {
    var m = METIN[dil()];
    perde.textContent = '';
    var kutu = el('div', { class: 'kutu', role: 'dialog', 'aria-modal': 'true', 'aria-labelledby': 'gb-baslik' });
    kutu.appendChild(el('h2', { id: 'gb-baslik' }, m.baslik));
    if (KURUM) {
      kutu.appendChild(el('p', null, m.kurumGiris));
    } else {
      kutu.appendChild(el('p', null, m.giris));
      var g = el('p'); g.appendChild(el('b', null, m.gizlilik)); g.appendChild(document.createTextNode(' ' + m.gizlilik2)); kutu.appendChild(g);
      var ol = el('ol'); m.sorular.forEach(function (s) { ol.appendChild(el('li', null, s)); }); kutu.appendChild(ol);
    }
    var yol = el('div', { class: 'yol' });
    yol.appendChild(el('a', { class: 'btn ana', href: mailto(m), 'data-yol': 'eposta' }, m.eposta));
    if (DEPO && !KURUM) yol.appendChild(el('a', { class: 'btn', href: ghUrl(m), target: '_blank', rel: 'noopener', 'data-yol': 'github' }, m.github));
    var kop = el('button', { class: 'btn', type: 'button', 'data-yol': 'kopyala' }, m.kopyala);
    kop.addEventListener('click', function () {
      var bitti = function () { kop.textContent = m.kopyalandi; };
      try { navigator.clipboard.writeText(adres()).then(bitti, function () {}); } catch (e) { /* pano yoksa adres zaten yazılı */ }
    });
    yol.appendChild(kop);
    kutu.appendChild(yol);
    var not = el('p', { class: 'not' }, m.adresNot + ' '); not.appendChild(el('b', null, adres())); kutu.appendChild(not);
    var alt = el('div', { class: 'alt' });
    var kapatB = el('button', { class: 'btn', type: 'button', 'data-yol': 'kapat' }, m.kapat);
    kapatB.addEventListener('click', kapat);
    alt.appendChild(kapatB); kutu.appendChild(alt);
    perde.appendChild(kutu);
    return kutu;
  }

  // Odaktaki asıl öğe: gölge DOM'daki düğme odaktayken document.activeElement yalnız dış kutuyu (host) verir; kutu
  // odak alamadığı için kapanınca odak geri dönmüyordu (14 Aralık 2026, aralıklı kırmızı test). İçe doğru inilir;
  // odak sayfada değilse (tıklamada odak almayan tarayıcılar, ac() çağrısı) düğmeye dönülür.
  function derinOdak() {
    var a = document.activeElement;
    while (a && a.shadowRoot && a.shadowRoot.activeElement) a = a.shadowRoot.activeElement;
    return (!a || a === document.body || a === kok || a === dkok) ? dugme || null : a;
  }

  function ac() {
    kur();
    sonOdak = derinOdak();
    var kutu = icerik();
    perde.hidden = false;
    var ilk = kutu.querySelector('a,button');
    if (ilk) ilk.focus();
  }
  function kapat() {
    if (!perde || perde.hidden) return;
    perde.hidden = true;
    if (sonOdak && sonOdak.focus) sonOdak.focus();
  }

  // Yer (Aralık 2026): düğme içeriğin üstünde yüzmez. Önce üst çubukta son düğmenin yanına girer; çubuğu taşırıyor ya da
  // ikinci satıra itiyorsa yalnız simge olur, yine sığmazsa sayfanın sonuna (altbilgi) iner. Hiçbiri olmazsa (kaydırılmayan tam
  // ekran uygulama) eski köşe yerine döner. Pencere ayrı kutudadır: çubuğun içinde kalıp kırpılmaz.
  function yerBul(kutu, dugme) {
    var bekleyen = 0, oncekiEn = 0, oncekiImza = '';
    // Çubuktaki düğme sayısı değişince (giriş yapıldı, dil düğmesi sonradan geldi) yer yeniden aranır.
    function imza() { return cubuklar().map(function (h) { return h.querySelectorAll('a,button,select').length; }).join(); }
    function gorunur(e) { var r = e.getBoundingClientRect(); return r.width > 0 && r.height > 0 && getComputedStyle(e).visibility !== 'hidden'; }
    function bicim(b) { kutu.setAttribute('data-yer', b); dugme.className = 'dugme ' + (b === 'yuva' ? 'simge' : b) + (b === 'kose' ? ' ' + KONUM : ''); }
    function tasiyor() { return document.documentElement.scrollWidth - window.innerWidth; }
    function cubuklar() {
      return Array.prototype.filter.call(document.querySelectorAll('header,[role="banner"],nav'), function (h) {
        if (!gorunur(h) || (h.tagName === 'NAV' && (h.closest('header') || anaMenude(h.querySelector('a,button') || h))) || h.closest('dialog,[role="dialog"],main article,section')) return false;
        var r = h.getBoundingClientRect(), ust = getComputedStyle(h).position === 'fixed' || getComputedStyle(h).position === 'sticky' ? r.top : r.top + window.scrollY;
        return ust < 60 && r.height < 130 && r.width > window.innerWidth * 0.5;
      });
    }
    // Ana gezinme menüsünün içine girilmez; üç dört bağlantılık köşe grubu (dil, kaynak kod) menü sayılmaz.
    function anaMenude(e) { var n = e.closest('nav'); return !!n && n.querySelectorAll('a,button').length > 4; }
    // Yana kayan menüde ekran dışında kalan sekme de ölçü verir; gerçekten görünene bakılır.
    function ortulu(e, h) {
      var r = e.getBoundingClientRect(), u = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2);
      return r.top >= 0 && r.bottom <= window.innerHeight && h.contains(u) && u !== e && !e.contains(u) && !u.contains(e);
    }
    function sagi(e) { var n = e.closest('nav'), s = e.getBoundingClientRect().right; return n ? Math.min(s, n.getBoundingClientRect().right) : s; }
    function dene(h) {
      var boy = h.getBoundingClientRect().height, tasma = tasiyor(), hr = h.getBoundingClientRect();
      var ogeler = Array.prototype.filter.call(h.querySelectorAll('a,button,select'), function (e) { return gorunur(e) && !kutu.contains(e) && !ortulu(e, h); });
      if (!ogeler.length) return false;
      // En üst satırdaki en sağ öğe
      var ilk = Math.min.apply(null, ogeler.map(function (e) { return e.getBoundingClientRect().top; }));
      var son = ogeler.filter(function (e) { return e.getBoundingClientRect().top < ilk + 24; })
        .sort(function (a, b) { return sagi(b) - sagi(a); })[0];
      // Önce son öğenin yanı; orası bölünmez bir grupsa (TR | EN) ya da yer yoksa bir üst kutunun yanı denenir.
      var menu = son.closest('[role="tablist"],ul') || (anaMenude(son) ? son.closest('nav') : null);
      if (menu && menu !== h && h.contains(menu)) son = menu;
      for (var kat = 0, cipa = son; kat < 4 && cipa !== h && cipa.parentElement; kat++, cipa = cipa.parentElement) {
        if (kutu.parentNode) kutu.parentNode.removeChild(kutu);   // kendi genişliğimiz ölçüye karışmasın
        var ust = cipa.parentElement, dr = cipa.getBoundingClientRect();
        if (ust.tagName === 'LABEL' || dr.width > window.innerWidth * 0.8) continue;
        ust.insertBefore(kutu, cipa.nextSibling);
        var bicimler = cipa.tagName === 'A' && getComputedStyle(cipa).borderTopWidth === '0px' ? ['baglanti'] : window.innerWidth >= 900 ? ['cubuk', 'simge'] : ['simge'];
        for (var i = 0; i < bicimler.length; i++) {
          bicim(bicimler[i]);
          var r = dugme.getBoundingClientRect(), s = cipa.getBoundingClientRect();
          if (h.getBoundingClientRect().height <= boy + 8 && tasiyor() <= tasma && r.width > 0 && r.right <= Math.min(window.innerWidth, hr.right) + 1 &&
            r.left >= s.right - 1 && Math.abs(r.top + r.height / 2 - (s.top + s.height / 2)) < 6 && Math.abs(s.width - dr.width) < 3 && Math.abs(s.height - dr.height) < 3) return true;
        }
      }
      return false;
    }
    function yerlestir() {
      bekleyen = 0;
      // Yer tutucu sonradan da gelebilir ya da yeniden çizilebilir (giriş sonrası çizilen çubuk, kabuğu baştan yazan
      // uygulama: Destek Merkezi, Aday, 20 Aralık 2026): her seferinde önce ona bakılır.
      var yuva = document.querySelector('[data-geri-bildirim-yer]');
      if (yuva) {
        if (kutu.parentNode !== yuva) yuva.appendChild(kutu);
        if (kutu.getAttribute('data-yer') !== 'yuva') bicim('yuva');
        return;
      }
      var b = kutu.getAttribute('data-yer');
      if (kutu.isConnected && b && b !== 'kose' && window.innerWidth === oncekiEn && imza() === oncekiImza && gorunur(dugme) && (b !== 'son' || !cubuklar().some(function (h) { return !h.hasAttribute('data-gb-denendi'); }))) return;
      if (window.innerWidth !== oncekiEn || imza() !== oncekiImza) Array.prototype.forEach.call(document.querySelectorAll('[data-gb-denendi]'), function (h) { h.removeAttribute('data-gb-denendi'); });
      oncekiEn = window.innerWidth;
      oncekiImza = imza();
      var h = cubuklar();
      for (var i = 0; i < h.length; i++) {
        if (dene(h[i])) return;
        h[i].setAttribute('data-gb-denendi', '');
      }
      if (kutu.parentNode) kutu.parentNode.removeChild(kutu);
      var kayar = document.documentElement.scrollHeight > window.innerHeight + 2;
      document.body.appendChild(kutu);
      var alt = Array.prototype.filter.call(document.querySelectorAll('footer'), function (f) { return gorunur(f) && !f.closest('dialog,[role="dialog"],article,aside'); }).pop();
      var tasma = tasiyor();
      bicim('son');
      if (alt) { alt.appendChild(kutu); if (tasiyor() > tasma) document.body.appendChild(kutu); }
      // Alta sabitlenmiş menü varsa düğme onun altında kalmasın: kutunun altına menü boyu kadar boşluk eklenir.
      var boy = window.innerHeight, bosluk = 0;
      document.elementsFromPoint(window.innerWidth / 2, boy - 4).forEach(function (e) {
        for (; e && e !== document.body && e !== document.documentElement; e = e.parentElement)
          if (getComputedStyle(e).position === 'fixed') { var r = e.getBoundingClientRect(); if (r.height <= boy / 3) bosluk = Math.max(bosluk, boy - r.top); return; }
      });
      kutu.style.setProperty('--altbosluk', Math.round(bosluk) + 'px');
      var g = getComputedStyle(document.body), k = getComputedStyle(document.documentElement);
      if (!gorunur(dugme) || ((g.overflowY === 'hidden' || k.overflowY === 'hidden' || !kayar) && dugme.getBoundingClientRect().bottom > boy)) { document.body.appendChild(kutu); bicim('kose'); }
    }
    function iste() { if (!bekleyen) bekleyen = setTimeout(yerlestir, 500); }
    // Sunucuda çizilen sayfalarda çatı (React) sayfayı devralmadan araya öğe girmemeli: açılış bitene kadar beklenir.
    function basla() {
      setTimeout(function () {
        yerlestir();
        window.addEventListener('resize', iste);
        try { new MutationObserver(iste).observe(document.body, { childList: true, subtree: true, attributes: true, attributeFilter: ['class', 'hidden', 'style'] }); } catch (e) { /* eski tarayıcı */ }
      }, 600);
    }
    if (document.readyState === 'complete') basla(); else window.addEventListener('load', basla);
  }

  // Yer tutucu varsa düğme ölçüm beklemeden oraya girer: proje yerini HTML'de ayırdığı için açılışta hiçbir şey kaymaz.
  function yuvaya() {
    var y = document.querySelector('[data-geri-bildirim-yer]');
    if (!y) return false;
    y.appendChild(dkok);
    dkok.setAttribute('data-yer', 'yuva');
    dugme.className = 'dugme simge';
    return true;
  }

  function baslat() {
    kur();
    // Yer tutucu açılışta varsa düğme hemen oraya girer; yer arayıcı yine kurulur, yer tutucu sonradan çizilirse ya da
    // yeniden çizilirse düğmeyi oraya taşır.
    if (dugme) { yuvaya(); yerBul(dkok, dugme); }
    if (veri('dil') === null) {
      try { new MutationObserver(yazilari).observe(document.documentElement, { attributes: true, attributeFilter: ['lang'] }); }
      catch (e) { /* eski tarayıcı: dil açılışta okunur */ }
    }
  }
  // Masaüstü sarmalayıcılar (Electron vb.) kurum ayarını dosyadan okuyup buradan verir: { adres: '…' } ya da { kapali: true }
  function ayarla(o) {
    o = o || {};
    if (typeof o.adres === 'string') KURUM = o.adres.trim();
    KAPALI = !!o.kapali;
    if (kok) kok.style.display = KAPALI ? 'none' : '';
    if (dkok) dkok.hidden = KAPALI;
  }
  window.geriBildirim = { ac: function () { if (!KAPALI) ac(); }, kapat: kapat, adres: adres, ayarla: ayarla, surum: 5 };
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', baslat);
  else baslat();
})();
