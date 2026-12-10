// Kaynak: ysfdurak.com/araclar/i18n/gorunen_turkce.js — projelerdeki kopyayı elle değiştirme (esitle.sh kopyalar).
// İngilizce ekranda görünen ama çevrilmemiş Türkçe metni bulan tarayıcı testi yardımcısı (Aralık 2026).
//
// Neden: yalnız Türkçe harf (ç, ğ, ı, ö, ş, ü) aramak yetmez. Emanet'te "gece", "oturum", "Atanan:", "Geride: kimse",
// "1 saat", "Pazartesi–Cuma" gibi 20 ham metin İngilizce ekranda kaldı, test yeşildi (hata defteri, 10 Aralık 2026).
// Sabit kelime listesi de yetmez. Bu yardımcı kaynak metin kümesiyle karşılaştırır: katalogdaki (window.I18N_EN)
// Türkçe iletilerde geçip hiçbir İngilizce karşılıkta geçmeyen kelimeler "Türkçe kelime"dir; katalog büyüdükçe liste
// kendiliğinden büyür.
//
// Kullanım (Playwright, Python):
//   JS = (KOK / 'tools/i18n/gorunen_turkce.js').read_text(encoding='utf-8')
//   kalan = sayfa.evaluate(JS, {'izin': ['Diyalog Atölyesi', 'Türkçe'], 'kok': '#ana'})
//   assert not kalan, kalan
// izin: ekranda kalabilecek özel adlar (ürün, kişi, birim adı); kok: taranacak bölüm (yoksa body).
// Sayılmayanlar: rakam ya da alt çizgi içeren kelimeler (kimlik: plan_x1y2, SKU-0042), translate="no" içi (kullanıcının yazdığı metin), script/style/textarea/noscript, [hidden] ve
// “…” içindeki alıntılar. Kapalı açılır listelerin seçenekleri SAYILIR (ekranda seçilince görünür).
({ izin = [], kok = null } = {}) => {
  const EN = window.I18N_EN || {};
  const kelime = (m) => m.toLowerCase().split(/[^a-zçğıöşüâîû]+/).filter((k) => /^[a-z]{2,}$/.test(k));
  const ing = new Set();
  for (const v of Object.values(EN)) for (const k of kelime(String(v))) ing.add(k);
  const tr = new Set();
  for (const a of Object.keys(EN)) for (const k of kelime(a)) if (!ing.has(k)) tr.add(k);
  const izinler = [...izin].sort((a, b) => b.length - a.length);
  const bas = (kok && document.querySelector(kok)) || document.body;
  const w = document.createTreeWalker(bas, NodeFilter.SHOW_TEXT);
  const out = new Set();
  for (let n = w.nextNode(); n; n = w.nextNode()) {
    const e = n.parentElement;
    if (!e || e.closest('[translate="no"], script, style, textarea, noscript, [hidden], option[value=""]')) continue;
    let t = n.nodeValue.replace(/“[^”]*”/g, '');
    for (const k of izinler) t = t.split(k).join('');
    if (!t.trim()) continue;
    // Rakam ya da alt çizgi içeren kelime kimliktir (plan_mxhj1bmo1, SKU-0042, A-01-02): içindeki rastgele harf öbekleri
    // Türkçe kelimeye denk gelebilir ve test rastgele kırmızı olur (WDL, 10 Aralık 2026). Kimlik çevrilmez, sayılmaz.
    const sozcukler = t.split(/\s+/).filter((s) => s && !/[\d_]/.test(s)).join(' ');
    if (/[çğıöşüÇĞİÖŞÜ]/.test(t) || (sozcukler.toLowerCase().match(/[a-z]+/g) || []).some((k) => tr.has(k))) out.add(n.nodeValue.trim().slice(0, 120));
  }
  return [...out];
}
