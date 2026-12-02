# Durum

Bu tablo projenin şu anki gerçek durumudur; ayrıntı `docs/` altındaki proje rehberindedir.
Her sürümde ya da doğrulamada güncellenir; `tools/durum-kontrol.mjs` CI'da tutarlılığını denetler (şablon: ysfdurak.com/sablonlar/durum).

| Alan | Değer |
|---|---|
| **Sürüm** | sürüm numarası yok, yayın tarihleri sürüm notlarında / commit geçmişinde |
| **Son doğrulama** | 2026-12-02 · gerçek veriyle kıyas: UCI 498 ServiceNow kaydı (24.905 olay) olduğu gibi okunuyor; 286 konuda bağımsız hesapla aynı puan; 162 test (docs/KIYAS.md) |
| **Test** | `pytest -q` (risk, API, MCP) |
| **Demo** | yok: VPS kurulumu bekliyor; depodaki örnek veriyle yerelde çalışır |
| **Yayın** | VPS, Docker Compose + Caddy (ters vekil); elle `docker compose up -d` |
| **Bilinen sınır** | Örnek veriyle çalışır; veri kaynağı her ekranda etiketlidir. Usta'nın konu ve kişi modeli gerçek veriyle sınanmadı (metinli açık veri seti yok). |
| **Sonraki adım** | Pilot bitiş ölçütleri 1 ve 4 (docs/PROJE.md, 9 Aralık): 14 gün kararlılık, demo ve 10 soru (kullanıcı). |

Commit bilgisi bilerek bu tabloda yok: belge kendi commit'ini yazamaz; doğrulanan commit, CI çalıştırmasının özetinde görünür.
