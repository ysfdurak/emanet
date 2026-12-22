// Ortak çatı paket 2: arayüz parçaları. Kaynak: ysfdurak.com/sablonlar/ortak-cati/arayuz.klasik.cjs
// ÜRETİLMİŞ DOSYA: klasik-uret.mjs, arayuz.mjs'ten üretir; tek fark "export" yerine sondaki OrtakArayuz nesnesi.
(function (kok) {
'use strict';
// Kopya `esitle.sh` ile gelir, elle değişmez (tara.py → kopya-sapma). Bağımlılık yok, stil yazmaz.
// Geri bildirim düğmesi (sablonlar/geri-bildirim) ve alt bilgi sırası (docs/ORTAK_ARAYUZ.md) ayrı durur.

const SURUM = '1.0.0';
const kurulu = new WeakSet();

/**
 * Odaktaki sayı alanında fare tekerleği değeri değiştirmesin (hata defterinde 7 projede tekrarlanan hata).
 * Alan odaktan çıkar, sayfa kaymaya devam eder. Bir kez çağrılır; ikinci çağrı ikinci dinleyici eklemez.
 * Kendi içinde kaydırma yutan bölümler (harita, tuval) etkilenmesin diye yakalama aşamasında dinler.
 */
function sayiAlaniKoru(belge = document) {
  if (kurulu.has(belge)) return;
  kurulu.add(belge);
  belge.addEventListener('wheel', olay => {
    const a = belge.activeElement;
    if (a && a.tagName === 'INPUT' && a.type === 'number' && (olay.target === a)) a.blur();
  }, { passive: true, capture: true });
}

/**
 * Boş durum kutusu: ne yok, neden yok, ne yapılır. Metin kullanıcının dilinde verilir; HTML olarak yorumlanmaz.
 * bosDurum({ baslik: 'Kayıt yok', aciklama: 'Süzgece uyan kayıt bulunamadı.', dugme: 'Süzgeci temizle', tikla })
 * Stil projede: .bos-durum, .bos-durum h3, .bos-durum p, .bos-durum button.
 */
function bosDurum({ baslik, aciklama = '', dugme = '', tikla = null, belge = document }) {
  if (!baslik) throw new Error('bosDurum: baslik gerekli (boş kutu "yüklenemedi" sanılır)');
  const kutu = belge.createElement('div');
  kutu.className = 'bos-durum'; kutu.setAttribute('role', 'status');
  const ekle = (etiket, metin) => { const e = belge.createElement(etiket); e.textContent = metin; kutu.append(e); return e; };
  ekle('h3', baslik);
  if (aciklama) ekle('p', aciklama);
  if (dugme && tikla) { const d = ekle('button', dugme); d.type = 'button'; d.addEventListener('click', tikla); }
  return kutu;
}

const api = { SURUM, sayiAlaniKoru, bosDurum };
kok.OrtakArayuz = api;
if (typeof module === 'object' && module.exports) module.exports = api;
})(globalThis);
