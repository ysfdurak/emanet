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
