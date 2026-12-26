"""Testlerin ortak ayarı.

Yetki (18 Aralık 2026) her /api isteğinde oturum ister. Var olan testler işlevi sınar, yetkiyi değil: demo kipinde
çerezsiz isteğe yönetici verilir (EMANET_DEMO_VARSAYILAN_ROL; kurum ve kendi veri kurulumunda yok sayılır).
Yetkinin kendisi tests/test_yetki.py'de, çerezle ve bu ayar kapalıyken sınanır. Alt süreçle açılan sunucular
(tarayıcı testleri) ortamı devraldığı için onlar da yönetici olarak açılır.
"""
import os

os.environ.setdefault("EMANET_DEMO_VARSAYILAN_ROL", "yonetici")
# Kip açıkça yazılır (26 Aralık 2026): sunucu EMANET_ZIYARETCI olmadan başlamaz. Testler demo kipinde koşar; alt süreçle
# açılan sunucular ortamı devralır. Kurum kipini deneyen testler kendi ortamında 0 yazar.
os.environ.setdefault("EMANET_ZIYARETCI", "1")
