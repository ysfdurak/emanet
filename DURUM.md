# Durum

Bu tablo projenin şu anki gerçek durumudur; ayrıntı `docs/` altındaki proje rehberindedir.
Her sürümde ya da doğrulamada güncellenir; `tools/durum-kontrol.mjs` CI'da tutarlılığını denetler (şablon: ysfdurak.com/sablonlar/durum).

| Alan | Değer |
|---|---|
| **Sürüm** | sürüm numarası yok, yayın tarihleri sürüm notlarında / commit geçmişinde |
| **Son doğrulama** | 2026-12-18 · kör test ön testi: lider başka ekibin otomasyon mesajını, "Bugün" uyarılarını ve değişimlerini görmüyor (web ve MCP); çağrı açana öneri ve açma yanıtında başkasının çağrı metni gitmiyor; demo düğmeleri kendi verisinde sunucuda da kapalı; ayrılan ya da destek ekibi dışındaki kişiye atama yok; kurum kurulumunda sıfırlama oturum ister; uzun sözcük ekranı taşırmıyor (tests/test_on_test.py, tests/test_ekran_yarisi.py); 290 test · önceki: 2026-12-18 · giriş ve yetki: dört rol (çağrı açan yalnız kendi çağrıları, uzman ekibinin kuyruğu ve yalnız kendine atanana işlem, lider kendi ekibi, yönetici hepsi), kural sunucuda, kuralsız uç yalnız yöneticiye (tests/test_yetki.py); dört rol 390 px telefonda denendi, taşma ve konsol hatası yok; 275 test · önceki: 2026-12-16 · menü, başlık ve giriş cümlesi HTML'de hazır gelir: 130 ms gecikmeli yerel telefon ölçümünde ilk açılış (LCP) 2,43 → 1,19 sn (tests/test_acilis.py); 225 test · önceki: 2026-12-15 · İngilizce katalog yalnız İngilizce açılışta iner: yavaş 4G + telefon işlemcisi benzetiminde ilk açılış (LCP) 3,78 → 2,63 sn, aktarım 518 → 290 KB (yerel, sıkıştırmasız; tests/test_ingilizce.py) · önceki: 2026-12-14 · devir görüşmesinde bilgi türü, koşul ve doğrulayan; kapanışta eksik konular sayısıyla uyarılıyor ve tutanağa giriyor; öneri kartı konunun son 30 öneri isabetini ve anlamlı değişimin nedenini gösteriyor (TR/EN, tarayıcıda 1350/390 px konsol hatasız); 211 test · önceki: 2026-12-08 · konteyner UTC iken vardiya 3 saat kayıyordu; TZ verilmezse Türkiye saati (UTC+3) kuruluyor (tests/test_saat_dilimi.py); 182 test · önceki: 2026-12-08 · EMANET_ISCI ayarı (1-8, varsayılan 1; MCP açıkken 1'e sabit): 2 işçiyle başlatıldı, healthz 200; KURULUM.md güncel; 180 test. Canlı demoda açmak kullanıcı kararı (9 Aralık pilot ölçütünden sonra) · önceki: 2026-12-04 · kullanıcı gibi deneyen ajan (1000 kişi yük altında) bulguları düzelt |
| **Test** | `pytest -q` (risk, API, MCP) |
| **Demo** | yok: VPS kurulumu bekliyor; depodaki örnek veriyle yerelde çalışır |
| **Yayın** | VPS, Docker Compose + Caddy (ters vekil); elle `docker compose up -d` |
| **Bilinen sınır** | Örnek veriyle çalışır; veri kaynağı her ekranda etiketlidir. Usta'nın konu ve kişi modeli gerçek veriyle sınanmadı (metinli açık veri seti yok). Tek uvicorn süreci 200+ eşzamanlı etkin kullanıcıda yavaşlar (workers=2 önerisi). |
| **Sonraki adım** | Pilot bitiş ölçütleri 1 ve 4 (docs/PROJE.md, 9 Aralık): 14 gün kararlılık, demo ve 10 soru (kullanıcı). |

Commit bilgisi bilerek bu tabloda yok: belge kendi commit'ini yazamaz; doğrulanan commit, CI çalıştırmasının özetinde görünür.
