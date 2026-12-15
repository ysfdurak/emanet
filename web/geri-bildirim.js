/*! Geri bildirim ver · ağ isteği göndermeyen ortak geri bildirim düğmesi
 * Kaynak: ysfdurak.com/sablonlar/geri-bildirim
 * Bu dosyayı projede değiştirme: önce şablonda değiştir, sonra kopyala (tara.py → kopya-sapma).
 *
 * Ne yapar: köşeye "Geri bildirim ver" düğmesi koyar; açılan pencere uzmana üç soru sorar ve iki yol verir:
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
    '.dugme{position:fixed;bottom:calc(16px + var(--yukari,0px));z-index:2147483000;display:inline-flex;align-items:center;gap:6px;border:0;border-radius:999px;padding:10px 16px;background:var(--renk);color:#fff;font-size:14px;font-weight:600;cursor:pointer;box-shadow:0 4px 14px rgba(0,0,0,.18)}' +
    '.sag{right:16px}.sol{left:16px}.ikon{display:none;width:22px;height:22px}' +
    '@media(max-width:599px){.dugme{width:48px;height:48px;padding:0;justify-content:center}.ikon{display:block}.yazi{position:absolute;width:1px;height:1px;overflow:hidden;clip:rect(0 0 0 0)}}' +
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

  var kok, golge, perde, sonOdak, dugme;
  function kur() {
    if (kok) return;
    kok = document.createElement('div');
    kok.setAttribute('data-geri-bildirim', '');
    golge = kok.attachShadow({ mode: 'open' });
    try { var s = new CSSStyleSheet(); s.replaceSync(CSS); golge.adoptedStyleSheets = [s]; }
    catch (e) { var st = document.createElement('style'); st.textContent = CSS; golge.appendChild(st); }
    kok.style.setProperty('--renk', RENK);
    if (veri('dugme') !== 'yok') {
      dugme = document.createElement('button');
      dugme.type = 'button';
      dugme.className = 'dugme ' + KONUM;
      dugme.innerHTML = '<svg class="ikon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"/></svg><span class="yazi"></span>';
      dugme.addEventListener('click', ac);
      golge.appendChild(dugme);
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
    return (!a || a === document.body || a === kok) ? dugme || null : a;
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

  // Alt gezinme çubuğu: telefonda ekranın altına sabitlenmiş menü varsa köşe düğmesi onun üstüne çıkar. Yoksa menünün son
  // sekmesini örtüyordu (İngilizce Atölyesi'nde "Profil" sekmesine basılamıyordu, 15 Aralık 2026). Düğmenin normal yerinin
  // altında ne olduğuna bakılır; yalnız alt kenara yapışık, düğme ya da bağlantı içeren, ekranın üçte birinden alçak
  // sabit kutu çubuk sayılır (tam ekran pencere ve düz bildirim sayılmaz).
  function altCubuk() {
    var y = dugme.getBoundingClientRect(), en = window.innerWidth, boy = window.innerHeight, ust = boy;
    if (!y.width || !document.elementsFromPoint) return 0;
    [y.left + 2, y.left + y.width / 2, y.right - 2].forEach(function (x) {
      [boy - 4, boy - 16 - y.height / 2, boy - 16 - y.height + 2].forEach(function (d) {
        document.elementsFromPoint(Math.min(en - 1, Math.max(0, x)), d).forEach(function (e) {
          for (; e && e !== document.body && e !== document.documentElement; e = e.parentElement) {
            if (e === kok) return;
            var k = getComputedStyle(e).position;
            if (k !== 'fixed' && k !== 'sticky') continue;
            var r = e.getBoundingClientRect();
            if (r.bottom >= boy - 24 && r.height <= boy / 3 && e.querySelector('a,button,[role="tab"]')) ust = Math.min(ust, r.top);
            return;
          }
        });
      });
    });
    return Math.max(0, Math.round(boy - ust));
  }
  var yukari = 0, bekleyen = 0;
  function yerlestir() {
    bekleyen = 0;
    if (!dugme || !dugme.isConnected) return;
    var yeni = altCubuk();
    if (yeni !== yukari) { yukari = yeni; kok.style.setProperty('--yukari', yeni + 'px'); }
  }
  // Menü sonradan çizilebilir ya da ekranla birlikte gizlenebilir: değişiklikler toplanıp en çok 400 ms'de bir bakılır.
  function yerlesimIste() { if (!bekleyen) bekleyen = setTimeout(yerlestir, 400); }

  function baslat() {
    kur();
    if (dugme) {
      yerlestir();
      window.addEventListener('resize', yerlesimIste);
      window.addEventListener('load', yerlesimIste);
      try {
        new MutationObserver(yerlesimIste).observe(document.body, { childList: true, subtree: true, attributes: true, attributeFilter: ['class', 'hidden', 'style'] });
      } catch (e) { /* eski tarayıcı: açılışta ve boyut değişince bakılır */ }
    }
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
  }
  window.geriBildirim = { ac: function () { if (!KAPALI) ac(); }, kapat: kapat, adres: adres, ayarla: ayarla, surum: 2 };
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', baslat);
  else baslat();
})();
