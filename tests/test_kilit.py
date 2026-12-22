"""Ortak veritabanı bağlantısı yalnız KILIT altında okunur (hoyrat testi, 22 Aralık 2026).

Bulunan hata: ekip liderinin süzgeci (yetki.lidere_suz) uç kendi kilidini bıraktıktan SONRA aynı bağlantıyı okuyordu. Lider aynı
anda birkaç istek gönderince (ekran değiştirirken hep öyle olur) sorgular karışıyor, risk ve özet uçları ara sıra 500 veriyordu
(sqlite3.InterfaceError, IndexError). Yarış ender olduğu için burada zamanlama değil kuralın kendisi sınanır: her rolde parametresiz
bütün okuma uçları çağrılır, bağlantıya kilitsiz dokunan yer adıyla yazılır. Eski kodda kırmızı görüldü.
"""
import traceback

import pytest
from fastapi.testclient import TestClient

from emanet import api as uygulama


@pytest.mark.parametrize("rol", ["yonetici", "lider", "uzman", "talep"])
def test_baglanti_kilitsiz_okunmaz(rol, monkeypatch):
    monkeypatch.delenv("EMANET_DEMO_VARSAYILAN_ROL", raising=False)
    kilitsiz = set()

    def oku(self, ad):
        if not uygulama.KILIT._is_owned():
            kilitsiz.add(" < ".join(f"{x.name}:{x.lineno}" for x in traceback.extract_stack()[-2:-5:-1]))
        return getattr(uygulama._etkin.get(uygulama.ana_con), ad)

    yollar = sorted({r.path for r in uygulama.api.routes if "GET" in (getattr(r, "methods", None) or ())
                     and r.path.startswith("/api/") and "{" not in r.path})
    assert len(yollar) > 20
    with TestClient(uygulama.app, base_url="https://testserver") as c:
        assert c.post("/api/oturum", json={"islem": "demo", "rol": rol}).status_code == 200
        assert c.get("/api/oturum").json()["kim"]["rol"] == rol
        monkeypatch.setattr(uygulama._EtkinBaglanti, "__getattr__", oku)
        durum = {y: c.get(y).status_code for y in yollar}
    assert sum(d == 200 for d in durum.values()) >= 3, durum
    assert not [y for y, d in durum.items() if d >= 500], durum
    assert not kilitsiz, sorted(kilitsiz)
