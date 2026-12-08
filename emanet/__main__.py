"""Sunucuyu başlatır: python -m emanet  (Docker'daki komut da budur).

uvicorn'un vekil başlıklarını yorumlaması kapalıdır (proxy_headers=False): istemcinin gerçek IP'sini
yalnız güvenilen vekilden (Caddy/Cloudflare) gelen başlıkla gercek_ip.py belirler.

İşçi sayısı (EMANET_ISCI, varsayılan 1): tek süreç 200'ün üstünde eşzamanlı etkin kullanıcıda sıraya girer (yük testi,
deploy/KURULUM.md). Kurumda 2 işçi bu sınırı yaklaşık ikiye katlar; model önbelleği süreç başınadır (mem_limit 1g).
MCP açıkken (EMANET_MCP=1) işçi sayısı 1'e sabitlenir: MCP oturum yöneticisi süreç içinde tutulur, ikinci süreç başka
işçide açılan oturumu tanımaz. Hız sınırı sayaçları da süreç başınadır (2 işçide sınır pratikte ikiye katlanır).

Eşzamanlı bağlantı sınırı (EMANET_ESZAMANLI, varsayılan 200): yük testinde (Aralık 2026) tek süreç doyunca bekleyen
yüzlerce isteğin tamponları belleği doldurup kabı öldürüyordu. Sınırın üstündeki istek bellek harcamadan 503 alır;
kap ayakta kalır, yoğunluk geçince herkes yeniden hizmet alır.
"""
import os

import uvicorn


def isci_sayisi(ortam=os.environ) -> int:
    """EMANET_ISCI'yi okur (1-8). MCP açıksa 1 döner; geçersiz değerde 1."""
    try:
        n = int(ortam.get("EMANET_ISCI", "1"))
    except ValueError:
        n = 1
    n = min(max(n, 1), 8)
    if n > 1 and ortam.get("EMANET_MCP", "0") == "1":
        print("EMANET_ISCI > 1 ama MCP açık: MCP oturumları süreç içinde tutulduğu için tek işçiyle başlatılıyor.", flush=True)
        return 1
    return n


def main() -> None:
    uvicorn.run("emanet.api:app", host=os.environ.get("HOST", "0.0.0.0"), port=int(os.environ.get("PORT", "8000")),
                workers=isci_sayisi(), limit_concurrency=int(os.environ.get("EMANET_ESZAMANLI", "200")), proxy_headers=False, server_header=False, date_header=False, log_level="info")


if __name__ == "__main__":
    main()
