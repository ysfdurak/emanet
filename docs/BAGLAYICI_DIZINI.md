# Claude bağlayıcı dizini (Connectors Directory) başvurusu

Başvuru claude.ai'deki geliştirici portalından yapılır: https://claude.ai/directory/manage → **Submit new** → **MCP connector**.
Portal araçları canlı sunucudan çeker. Başvurudan önce sunucuda 1.2.1 çalışmalı ve anahtarsız bağlantı açık olmalı
(aşağıdaki "Sunucu hazırlığı").

Aşağıdaki metinler forma olduğu gibi yapıştırılmak için İngilizce yazıldı.

## Sunucu hazırlığı (bir kez)

```bash
cd ~/ysfdurak.com && git pull && bash sunucu/kurulum-emanet.sh     # kodu çeker, derler, sağlık denetimini bekler
curl -s https://emanet.ysfdurak.com/healthz        # beklenen: "surum":"1.2.1"
curl -s -X POST https://emanet.ysfdurak.com/mcp -H 'accept: application/json, text/event-stream' \
  -H 'content-type: application/json' -d '{"jsonrpc":"2.0","id":1,"method":"tools/list"}' | grep -o '"name":"[a-z_]*"' | wc -l
# beklenen: 20 (anahtarsız: yalnız okuma araçları). 401 dönerse EMANET_MCP_HERKESE açılmamıştır.
```

`EMANET_MCP_HERKESE=1` demo compose dosyasında (`deploy/docker-compose.ortak.yml`) yazılıdır; `.env`'e ayrıca yazmak gerekmez.
Kendi Claude bağlayıcın anahtarla (başlıkta `Authorization: Bearer …`) çalışmaya devam eder ve 28 aracı görür.

## Ön koşul listesi

| Şart | Durum |
| --- | --- |
| Uzak sunucu, HTTPS | `https://emanet.ysfdurak.com/mcp` (Streamable HTTP, durumsuz) |
| Kimlik doğrulama | Yok: anahtarsız bağlantı salt okunur ve yalnız sentetik demo verisini görür; yazan araçlar listede yoktur |
| Her araçta `title` ve `readOnlyHint` / `destructiveHint` | Var (İngilizce başlık); `tests/test_mcp_dizin.py` hem işaretleri hem okuma araçlarının veritabanına gerçekten yazmadığını dener. Çağrı kapatma, aktarma ve mesaja cevap `destructiveHint: true` (anahtarlı bağlantıda; açık bağlantıda bu araçlar yok) |
| Gizlilik politikası | https://ysfdurak.com/en/privacy/ (Emanet'in Claude bağlantısı paragrafı) |
| Belgeler | https://github.com/ysfdurak/emanet#mcp |
| Destek iletişimi | contact@ysfdurak.com |
| Simge | `docs/img/emanet-ikon-512.png` (512×512 PNG) |
| Test hesabı | Gerekmez; demo verisi hazır, her gece sıfırlanır |
| MCP App | Yok (yalnız metin/JSON yanıtı); ekran görüntüsü gerekmez |

## 3. Listing

- **Server name (≤100):** Emanet – Key-Person Risk and Support Call Routing
- **One-liner (≤200):** See which work depends on a single person, what happens if they are away, how support calls are routed and solved, and which cross-training cuts the risk most.
- **Description (≤2000):**

  Emanet answers "if this person leaves or goes on leave, what stops?" for a warehouse support team. It combines a support-call router (Usta) that learns from past calls with a key-person risk map built from who actually solves what.

  What you can ask:
  - Which topics depend on one person, with a 0–100 risk score and the reasons behind it.
  - What happens if a named person is away for N days: affected topics and the extra waiting time.
  - Whether a leave request leaves a topic without cover, and a better date.
  - How similar calls were solved in the past (steps, how often, by whom) and how a new problem would be routed.
  - A cross-training plan that reduces risk most for a given number of training hours, and how an existing plan is going.
  - Call metrics (time to close, first-time fix, workload), automation potential, handover files for a leaver, device history and new-hire progress.

  This public connection is read-only and works on synthetic data from a fictional warehouse company; the data resets every night. No sign-in. Tool output is in Turkish with English titles; Claude answers in your language.

- **Categories:** Productivity; Business operations (HR / IT service management)
- **Documentation URL:** https://github.com/ysfdurak/emanet#mcp
- **Privacy policy URL:** https://ysfdurak.com/en/privacy/
- **Support contact:** contact@ysfdurak.com
- **Slug (kalıcı):** `emanet-key-person-risk`

## 4. Use cases

- **Primary use cases:** Finding single points of failure in a support team; checking the impact of leave or a resignation; planning cross-training; learning how recurring problems are solved.
- **What users need before connecting:** Nothing; no account.
- **Reads, writes or both:** Reads only on the public connection (synthetic demo data). Write tools exist only for key-authenticated self-hosted installs and are not exposed here.

## 5. Company

- **Company name:** Yusuf Durak (independent developer)
- **Website:** https://ysfdurak.com/en/
- **Primary contact:** contact@ysfdurak.com

## 6. Authentication

- **Authentication requirement:** None.

## 7. Data handling

- **API:** Our own service (emanet.ysfdurak.com). **Personal data:** No real people; all names and calls are synthetic. **Personal health data:** No. **Sponsored content:** No.

## 8. Test & launch (inceleyici için)

> Add a custom connector in Claude with URL `https://emanet.ysfdurak.com/mcp` (no sign-in). Try: "Which topics in Emanet depend on a single person?", "What happens if Elif is away for two weeks?", "Can Elif take leave from 5 to 16 January?", "How were 'printer shows offline' calls solved before?", "Suggest a 40-hour cross-training plan", "Show the support call metrics for the last 30 days". All calls read synthetic demo data; no credentials are needed.

## Sonra

Otomatik taramadan geçince "Community" olarak listelenir; durum portalda görünür. Takılırsa: `mcp-review@anthropic.com`.
Resmî MCP Registry kaydı: Actions → **MCP Registry kaydı** → Run workflow (`server.json`; sürüm değişince `version` artırılır).
