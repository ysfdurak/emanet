"""Testlerin ortak ayarı.

Yetki (18 Aralık 2026) her /api isteğinde oturum ister. Var olan testler işlevi sınar, yetkiyi değil: demo kipinde
çerezsiz isteğe yönetici verilir (EMANET_DEMO_VARSAYILAN_ROL; kurum ve kendi veri kurulumunda yok sayılır).
Yetkinin kendisi tests/test_yetki.py'de, çerezle ve bu ayar kapalıyken sınanır. Alt süreçle açılan sunucular
(tarayıcı testleri) ortamı devraldığı için onlar da yönetici olarak açılır.
"""
import os
import tempfile

os.environ.setdefault("EMANET_DEMO_VARSAYILAN_ROL", "yonetici")
# Kip açıkça yazılır (26 Aralık 2026): sunucu EMANET_ZIYARETCI olmadan başlamaz. Testler demo kipinde koşar; alt süreçle
# açılan sunucular ortamı devralır. Kurum kipini deneyen testler kendi ortamında 0 yazar.
os.environ.setdefault("EMANET_ZIYARETCI", "1")
# Uygulama bu ayarları yalnız ilk içe aktarılışında okur (emanet.api, emanet.db modül düzeyi). Eskiden tests/test_api.py
# dosyasının başında yazılıyordu: takım, emanet.api'yi ilk içe aktaranın o dosya olmasına bağlıydı. Başka bir dosya önce
# gelince (ör. test_tek_gecis.py, test_api.py sırası) uygulama MCP'siz ve başka veritabanıyla açıldı, 9 test düştü
# (31 Aralık 2026). Burada her test dosyasından önce yazılır. Koruma: tests/test_sira_bagimsiz.py.
os.environ["EMANET_DB"] = os.path.join(tempfile.mkdtemp(), "test.db")
os.environ["EMANET_GUVENLI_CEREZ"] = "0"          # TestClient http kullanır; Secure çerez geri gönderilmez
os.environ["EMANET_MCP"] = "1"
os.environ["EMANET_MCP_ANAHTARLARI"] = "test-anahtari-0123456789abcdef"

import pytest  # noqa: E402

# ATLAMA_YASAK=1 olan CI işinde atlanan test kırmızıdır (25 Aralık 2026, sessiz yeşil). TARAYICI_TESTI_ZORUNLU yalnız
# "Chromium açılmadı"yı düşürüyordu; Playwright modülü yoksa (importorskip), sunucu açılmadıysa ("emanet sunucusu açılmadı")
# ya da veride sınanacak kayıt yoksa test yine "skipped" ile yeşil geçiyordu. Artık hepsi başarısız yazılır.
# Bozma testinde de (BOZMA_TESTI=1, aracın kendisi verir) atlanan test kırmızıdır: kuralı sınayan test atlanınca "geçti" sayılıyordu.
def _atlama_yasak():
    return os.environ.get("ATLAMA_YASAK") == "1" or os.environ.get("BOZMA_TESTI") == "1"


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


# Hız sınırı ve hesap kilidi sayaçları süreç içindedir (emanet.api: _pencere, _hesaplar). Testler aynı süreçte koştuğu için
# önceki dosyaların "testclient" adresinden attığı istekler aynı 60 sn penceresinde birikiyordu: ters sırada test_api.py
# en sona kalınca istekleri 429 aldı (31 Aralık 2026). Her test dosyası temiz sayaçla başlar; dosya içindeki hız sınırı
# testleri etkilenmez. Koruma: tests/test_sira_bagimsiz.py.
@pytest.fixture(autouse=True, scope="module")
def _sayaclari_sifirla():
    import sys
    api = sys.modules.get("emanet.api")
    if api is not None:
        api._pencere.clear()
        api._hesaplar.clear()
    yield
