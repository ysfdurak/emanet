# Test verisi kaynağı

## servicenow_olaylar.csv.gz

Gerçek bir BT servis masasının ServiceNow olay kaydından türetilmiş, çözülmüş 24.905 olay (Şubat 2016 – Şubat 2017,
çoğu Mart-Mayıs 2016). Kişi, grup ve kategori adları kaynakta anonimdir ("Resolver 94", "Group 70", "Category 42").

- **Kaynak:** Amaral, C., Fantinato, M., Reijers, H., Peres, S. (2018). *Incident management process enriched event
  log.* UCI Machine Learning Repository, veri seti 498. https://doi.org/10.24432/C57S4H
- **Lisans:** CC BY 4.0 (atıfla yeniden dağıtılabilir).
- **Türetme:** Olay günlüğünde her olayın "Resolved" durumuna geçtiği son satır alındı. Sütunlar ServiceNow dışa
  aktarım adlarıyla yazıldı: `number, opened_at, resolved_at, assignment_group, category, resolved_by`.
  `resolved_by`, olay çözüldü durumuna geçtiği andaki atanan kişidir (kaynağın kullanılan kopyasında ayrı bir
  "resolved_by" sütunu yoktu). 714 olayda bu alan kaynakta "?" (boş) yazılıdır ve bilerek öyle bırakıldı.
- **Kullanım:** `tests/test_kiyas_gercek.py`. Ayrıntı ve sonuçlar: `docs/KIYAS.md`.

- `ariza_defteri_tr.csv`, `ariza_defteri_en.csv`: Arıza Defteri 0.8.0'ın örnek veriyle verdiği kayıt dökümü (`/v1/disa/arizalar.csv?gun=180`, sabit saat 2026-12-12 00:30). Kişiler kurgusaldır.
