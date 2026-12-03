"""Sunucuyu başlatır: python -m emanet  (Docker'daki komut da budur).

uvicorn'un vekil başlıklarını yorumlaması kapalıdır (proxy_headers=False): istemcinin gerçek IP'sini
yalnız güvenilen vekilden (Caddy/Cloudflare) gelen başlıkla gercek_ip.py belirler. Tek işçi: veritabanı
kilidi, model önbelleği ve MCP oturum yöneticisi süreç içinde tutulur.

Eşzamanlı bağlantı sınırı (EMANET_ESZAMANLI, varsayılan 200): yük testinde (Aralık 2026) tek süreç doyunca bekleyen
yüzlerce isteğin tamponları belleği doldurup kabı öldürüyordu. Sınırın üstündeki istek bellek harcamadan 503 alır;
kap ayakta kalır, yoğunluk geçince herkes yeniden hizmet alır.
"""
import os

import uvicorn


def main() -> None:
    uvicorn.run("emanet.api:app", host=os.environ.get("HOST", "0.0.0.0"), port=int(os.environ.get("PORT", "8000")),
                workers=1, limit_concurrency=int(os.environ.get("EMANET_ESZAMANLI", "200")), proxy_headers=False, server_header=False, date_header=False, log_level="info")


if __name__ == "__main__":
    main()
