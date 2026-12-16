"""Ortak ekran testleri (ysfdurak.com/sablonlar/ekran-testleri): ekranlar arasında aynı sayı, TR = EN sayıları, geçersiz
değerde uyarı, kaybolmayan taslak ve rastgele kullanımda hep doğru kalması gereken kurallar. Beklentiler tests/ekran/ekran.json'da.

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
        s = subprocess.run([sys.executable, "tests/ekran/ekran_testleri.py", "--adres", url, "--ayar", "tests/ekran/ekran.json"],
                           cwd=KOK, capture_output=True, text=True, timeout=900)
        assert s.returncode == 0, s.stdout + s.stderr
    finally:
        p.terminate()
        p.wait(10)
