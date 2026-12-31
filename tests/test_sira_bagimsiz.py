"""Test dosyaları birbirinin sırasına bağlı değildir (31 Aralık 2026). İki pay: modül başında yazılan ortam ve süreç içi hız sayaçları.

Bulunan hata: tests/test_api.py ortamı (EMANET_DB, EMANET_MCP, EMANET_GUVENLI_CEREZ) dosyanın başında yazıyordu. Uygulama
bu ayarları ilk içe aktarılışında okuduğu için takım, emanet.api'yi ilk içe aktaranın test_api.py olmasına bağlıydı.
`pytest tests/test_tek_gecis.py tests/test_api.py` 9 testte kırmızıydı; adı test_api'den önce gelen yeni bir dosya CI'da
ilgisiz testleri düşürürdü. Ortam artık tests/conftest.py'de.
"""
import ast
import os
import subprocess
import sys
from pathlib import Path

TESTLER = Path(__file__).resolve().parent


def _modul_duzeyi_env_atamalari(yol: Path) -> list[str]:
    agac = ast.parse(yol.read_text(encoding="utf-8"))
    bulunan = []
    for dugum in agac.body:   # yalnız modül düzeyi: işlev içindeki (monkeypatch gibi) atama serbest
        hedefler = dugum.targets if isinstance(dugum, ast.Assign) else []
        for h in hedefler:
            if (isinstance(h, ast.Subscript) and ast.unparse(h.value) == "os.environ"
                    and isinstance(h.slice, ast.Constant) and str(h.slice.value).startswith("EMANET_")):
                bulunan.append(f"{yol.name}:{dugum.lineno} {h.slice.value}")
    return bulunan


def test_uygulama_ayari_yalniz_conftestte_yazilir():
    bulunan = [b for y in sorted(TESTLER.glob("test_*.py")) for b in _modul_duzeyi_env_atamalari(y)]
    assert not bulunan, ("Uygulamanın ilk içe aktarılışta okuduğu ayar bir test dosyasının başında yazılmış; takım dosya "
                         "sırasına bağlanır. tests/conftest.py'ye taşı: " + ", ".join(bulunan))


def test_ters_sirada_da_gecer():
    # test_api.py'den önce emanet.api'yi içe aktaran bir dosya: eskiden 9 test düşüyordu
    ortam = {a: d for a, d in os.environ.items() if not a.startswith("EMANET_")}
    r = subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider",
                        str(TESTLER / "test_tek_gecis.py"), str(TESTLER / "test_api.py")],
                       cwd=TESTLER.parent, env=ortam, capture_output=True, text=True, timeout=600)
    assert r.returncode == 0, r.stdout[-3000:] + r.stderr[-2000:]


def test_hiz_sayaclari_dosya_basinda_temiz():
    # Ters sırada test_api.py, önceki dosyaların aynı pencerede biriken istekleri yüzünden 429 alıyordu (2 test).
    # conftest.py dosya başında sayaçları sıfırlar; bu dosya takımın ortasında koşarken sayaçlar boş olmalı.
    from emanet import api
    assert not api._pencere and not api._hesaplar, "önceki test dosyasının hız sayaçları bu dosyaya taşındı"
