// İngilizce katalog (i18n-en.js, sıkıştırılmış ~80 KB) yalnız İngilizce açılışta yüklenir; Türkçede kullanılmadığı hâlde her
// ziyarette iniyor ve ilk boyamayı geciktiriyordu (gece istemci ölçümü, 14 Aralık 2026: LCP 4025 ms, bütçe 4000 ms).
// Dil kuralı i18n.js ile aynı: ?lang → localStorage "dil" → Türkçe. document.write: katalog i18n.js ve app.js'ten önce,
// sırayla çalışmalı; dil düğmesi sayfayı yeniden yüklediği için sonradan yükleme gerekmez.
(function () {
  'use strict';
  var dil = null;
  var q = /[?&]lang=(en|tr)(?:&|$)/.exec(location.search);
  if (q) dil = q[1];
  else try { dil = localStorage.getItem('dil'); } catch (e) { /* depolama kapalı: Türkçe */ }
  if (dil === 'en') document.write('<script src="/i18n-en.js"><\/script>');
})();
