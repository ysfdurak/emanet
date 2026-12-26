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

import pytest  # noqa: E402

# ATLAMA_YASAK=1 olan CI işinde atlanan test kırmızıdır (25 Aralık 2026, sessiz yeşil). TARAYICI_TESTI_ZORUNLU yalnız
# "Chromium açılmadı"yı düşürüyordu; Playwright modülü yoksa (importorskip), sunucu açılmadıysa ("emanet sunucusu açılmadı")
# ya da veride sınanacak kayıt yoksa test yine "skipped" ile yeşil geçiyordu. Artık hepsi başarısız yazılır.
def _atlama_yasak():
    return os.environ.get("ATLAMA_YASAK") == "1"


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item, call):
    sonuc = yield
    r = sonuc.get_result()
    if _atlama_yasak() and r.skipped and not hasattr(r, "wasxfail"):
        r.outcome = "failed"
        r.longrepr = f"ATLAMA_YASAK=1: bu işte test atlanamaz ({r.longrepr})"


@pytest.hookimpl(hookwrapper=True)
def pytest_make_collect_report(collector):
    sonuc = yield
    r = sonuc.get_result()
    if _atlama_yasak() and r.outcome == "skipped":   # modül düzeyinde importorskip
        r.outcome = "failed"
        r.longrepr = f"ATLAMA_YASAK=1: modül atlanamaz ({r.longrepr})"
