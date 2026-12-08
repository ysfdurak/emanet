# Durum

Bu tablo projenin şu anki gerçek durumudur; ayrıntı `docs/` altındaki proje rehberindedir.
Her sürümde ya da doğrulamada güncellenir; `tools/durum-kontrol.mjs` CI'da tutarlılığını denetler (şablon: ysfdurak.com/sablonlar/durum).

| Alan | Değer |
|---|---|
| **Sürüm** | sürüm numarası yok, yayın tarihleri sürüm notlarında / commit geçmişinde |
| **Son doğrulama** | 2026-12-08 · EMANET_ISCI ayarı (1-8, varsayılan 1; MCP açıkken 1'e sabit): 2 işçiyle başlatıldı, healthz 200; KURULUM.md güncel; 180 test. Canlı demoda açmak kullanıcı kararı (9 Aralık pilot ölçütünden sonra) · önceki: 2026-12-04 · kullanıcı gibi deneyen ajan (1000 kişi yük altında) bulguları düzeltildi: ekran geçiş yarışı, Türkçe bağlantı iletisi; 169 test · önceki: kurum paketi: yedek aracı, 1.0.0 → 1.1.0 geçiş testi, /healthz sürüm; yük testi 100 etkin kullanıcı p95 53 ms, 200'de 517 ms, 500'de 4,1 sn (tek süre |
| **Test** | `pytest -q` (risk, API, MCP) |
| **Demo** | yok: VPS kurulumu bekliyor; depodaki örnek veriyle yerelde çalışır |
| **Yayın** | VPS, Docker Compose + Caddy (ters vekil); elle `docker compose up -d` |
| **Bilinen sınır** | Örnek veriyle çalışır; veri kaynağı her ekranda etiketlidir. Usta'nın konu ve kişi modeli gerçek veriyle sınanmadı (metinli açık veri seti yok). Tek uvicorn süreci 200+ eşzamanlı etkin kullanıcıda yavaşlar (workers=2 önerisi). |
| **Sonraki adım** | Pilot bitiş ölçütleri 1 ve 4 (docs/PROJE.md, 9 Aralık): 14 gün kararlılık, demo ve 10 soru (kullanıcı). |

Commit bilgisi bilerek bu tabloda yok: belge kendi commit'ini yazamaz; doğrulanan commit, CI çalıştırmasının özetinde görünür.
