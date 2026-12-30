// İngilizce katalog (i18n-en.js, sıkıştırılmış ~80 KB) yalnız İngilizce açılışta yüklenir; Türkçede kullanılmadığı hâlde her
// ziyarette iniyor ve ilk boyamayı geciktiriyordu (gece istemci ölçümü, 14 Aralık 2026: LCP 4025 ms, bütçe 4000 ms).
// Dil kuralı i18n.js ile aynı: ?lang → localStorage "dil" → Türkçe. Dil düğmesi sayfayı yeniden yüklediği için sonradan
// yükleme gerekmez.
//
// İngilizce açılış (21 Aralık 2026): önceden hazır Türkçe açılış metni boşaltılıyor, katalog engelleyici betik olarak
// iniyordu; ekran ~256 KB katalog + ~274 KB app.js ve API yanıtlarından sonra çiziliyordu (telefon, yavaş ağ: LCP 4,4–4,6
// sn). Artık index.html'deki hazır metinler aşağıdaki küçük sözlükle hemen İngilizceye çevrilir ve katalog `defer` ile
// iner: app.js'ten önce, sırayla çalışır (i18n.js kataloğu ilk çeviride okur; statik çeviri DOMContentLoaded'da, defer
// betiklerden sonra). Sözlük katalogla aynı olmalı ve index.html'deki her hazır metni kapsamalı (tests/test_acilis.py).
(function () {
  'use strict';
  /* ACILIS_EN başı */
  var ACILIS_EN = {
    "Bilgi kişide kalmasın": "Keep knowledge from staying with one person",
    "Demo · Yıldız Ev & Yaşam (kurgusal veri)": "Demo · Yıldız Ev & Yaşam (fictional data)",
    "Çıkış": "Sign out", "Menü": "Menu", "Şifrem": "Password",
    "Bölümler": "Sections",
    "Alt bölümler": "Subsections",
    "Bugün": "Today",
    "Çağrılar": "Calls",
    "Riskler": "Risks",
    "Eğitim": "Training",
    "Daha fazla": "More",
    "Bilen kişi yokken iş durmasın. Aşağıda bugün dikkat isteyen işler var; her satırdaki düğme doğrudan yapılacak işi açar.": "Work should not stop when the person who knows it is away. Below is today's work that needs attention; the button on each row opens the task directly.",
    "Yükleniyor…": "Loading…",
    "Emanet + Usta · Bütün kişi adları ve rakamlar kurgudur. Yaptığın değişiklikler yalnız sana görünür ve en geç ertesi gün silinir.": "Emanet + Usta · All names and figures are fictional. Your changes are visible only to you and deleted by the next day at the latest.",
    "Gizlilik": "Privacy"
  };
  /* ACILIS_EN sonu */
  var dil = null;
  var q = /[?&]lang=(en|tr)(?:&|$)/.exec(location.search);
  if (q) dil = q[1];
  else try { dil = localStorage.getItem('dil'); } catch (e) { /* depolama kapalı: Türkçe */ }
  // index.html'deki hazır açılış metni "Bugün" ekranınındır; başka ekrana bağlantıda bir an yanlış metin görünmesin
  if (!/^(#genel)?$/.test(location.hash)) {
    ['nav', 'ana'].forEach(function (k) { document.getElementById(k).textContent = ''; });
  }
  if (dil !== 'en') return;
  // Hazır metinler İngilizce: i18n.js'in statik çevirisi bunları zaten çevrilmiş sayar (katalogdaki İngilizce metinle aynı).
  // Sayfa başlığı (<title>) ekranda görünmez; onu i18n.js çevirir.
  var cevir = function (v) { return Object.prototype.hasOwnProperty.call(ACILIS_EN, v) ? ACILIS_EN[v] : v; };
  document.querySelectorAll('[data-i18n],[data-i18n-attr]').forEach(function (e) {
    if (e.hasAttribute('data-i18n')) e.textContent = cevir(e.textContent.trim());
    (e.getAttribute('data-i18n-attr') || '').split(/\s+/).forEach(function (n) {
      var v = n && e.getAttribute(n); if (v) e.setAttribute(n, cevir(v));
    });
  });
  document.documentElement.lang = 'en';
  var d = document.getElementById('dil');   // app.js aynısını yapar; çubuk o gelince kıpırdamasın
  if (d) { d.textContent = 'Türkçe'; d.lang = 'tr'; }
  document.write('<script src="/i18n-en.js" defer><\/script>');
})();

// Açılışın okuma istekleri kod inerken başlar (30 Aralık 2026). Önce app.js iniyor, sonra oturum → tanımlar → özet sırayla
// isteniyordu; ekran testinde İngilizce açılış sınırın üstünde geziyordu (2528 ms, sınır 2500). İstekler ve sayıları aynı, yalnız
// daha erken. app.js her yanıtı bir kez alır (erkenAl); almadıysa ya da istek düştüyse kendisi ister.
window.ERKEN = {};
(function (E) {
  'use strict';
  // i18n.js henüz yok: İngilizcede X-Dil başlığını burası ekler, yoksa sunucu metinleri Türkçe gelir. Dil kuralı onunla aynı.
  var q = /[?&]lang=(en|tr)(?:&|$)/.exec(location.search), dil = q && q[1];
  if (!dil) try { dil = localStorage.getItem('dil'); } catch (e) { /* depolama kapalı: Türkçe */ }
  var getir = function (yol) { return fetch('/api/' + yol, dil === 'en' ? { headers: { 'X-Dil': 'en' } } : undefined); };
  var iste = function (yol) { E[yol] = getir(yol); E[yol].catch(function () { /* app.js yeniden ister */ }); };
  E.oturum = getir('oturum').then(function (y) {
    return y.json().then(function (o) {
      if (y.ok && o.kim && !o.kim.sifre_degistir) {
        iste('tanimlar');
        if ((o.kim.rol === 'yonetici' || o.kim.rol === 'lider') && /^(#genel)?$/.test(location.hash)) { iste('ozet'); iste('tek-kisiye-kalanlar?gun_sayisi=7'); }
      }
      return { ok: y.ok, status: y.status, json: function () { return Promise.resolve(o); } };
    });
  });
  E.oturum.catch(function () { /* app.js yeniden ister */ });
})(window.ERKEN);
