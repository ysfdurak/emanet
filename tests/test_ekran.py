"""Ortak ekran testleri (ysfdurak.com/sablonlar/ekran-testleri): ekranlar arasında aynı sayı, TR = EN sayıları, geçersiz
değerde uyarı, kaybolmayan taslak ve rastgele kullanımda hep doğru kalması gereken kurallar. Beklentiler tests/ekran/ekran.json'da
(yönetici); çağrı açan, uzman ve lider ekranları ekran-<rol>.json'da (18 Aralık 2026: her rol kendi menüsüyle).

Aralık 2026 taramasındaki ciddi hatalar bu ayarla eski sürümde yakalandı (9 bulgu)."""
import os
import subprocess
import sys
import time
import urllib.request

import pytest

from test_ekran_yarisi import KOK, _bos_port, adres, sayfa  # noqa: F401  (Chromium yoksa orada atlanır)


def test_ekran_testleri(tmp_path, sayfa):  # noqa: F811
    url = f"http://127.0.0.1:{_bos_port()}/"
    # Rastgele bölüm dakikada yüzlerce istek atar: burada hız sınırı değil sayılar denenir (sınırın testi test_api.py'de)
    env = {**os.environ, "PORT": url.rsplit(":", 1)[1].strip("/"), "HOST": "127.0.0.1", "EMANET_DB": str(tmp_path / "e.db"),
           "EMANET_GUVENLI_CEREZ": "0", "EMANET_ISTEK_SINIRI": "100000", "EMANET_OKUMA_SINIRI": "100000"}
    p = subprocess.Popen([sys.executable, "-m", "emanet"], cwd=KOK, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        for _ in range(120):
            try:
                urllib.request.urlopen(url + "healthz", timeout=2)
                break
            except OSError:
                time.sleep(0.5)
        else:
            pytest.fail("emanet sunucusu açılmadı")
        # Yönetici (varsayılan rol) bütün denetimlerle; çağrı açan, uzman ve lider kendi menülerinin ekranlarıyla
        # (kullanıcının kararı, 18 Aralık 2026: ekran testi her rolde koşsun). Rol girişi her ayarın hazirla adımında.
        hatalar = []
        for ayar in ("ekran.json", "ekran-talep.json", "ekran-uzman.json", "ekran-lider.json"):
            s = subprocess.run([sys.executable, "tests/ekran/ekran_testleri.py", "--adres", url, "--ayar", f"tests/ekran/{ayar}"],
                               cwd=KOK, capture_output=True, text=True, timeout=900)
            if s.returncode != 0:
                hatalar.append(f"--- {ayar}\n" + s.stdout + s.stderr)
        assert not hatalar, "\n".join(hatalar)
    finally:
        p.terminate()
        p.wait(10)
