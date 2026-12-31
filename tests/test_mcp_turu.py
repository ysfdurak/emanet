"""MCP turu (ön test 4c, 19 Aralık 2026): seçenekli parametre Türkçe harfle de çalışır, geçersiz değer
sessizce varsayılana dönmez ("kırmızı" bütün konuları döndürüyordu)."""
import asyncio

import pytest

from emanet.mcp_sunucu import _secim, acik_sunucu, sunucu


@pytest.mark.parametrize("s", [sunucu, acik_sunucu])
def test_taninmayan_alan_her_aracta_reddedilir(s):
    """Yanlış yazılan süzgeç sessizce yok sayılmaz (24 Aralık 2026)."""
    async def dene():
        for a in await s.list_tools():
            with pytest.raises(Exception, match="boyle_bir_alan_yok"):
                await s.call_tool(a.name, {"boyle_bir_alan_yok": 1})
    asyncio.run(dene())


def test_turkce_harf_ve_buyuk_harf_kabul_edilir():
    assert _secim("kırmızı", ("hepsi", "kirmizi", "sari", "seyrek"), "sadece") == "kirmizi"
    assert _secim("SARI", ("hepsi", "kirmizi", "sari", "seyrek"), "sadece") == "sari"
    assert _secim("bilgi bekleniyor", ("acik", "bilgi_bekleniyor"), "durum") == "bilgi_bekleniyor"
    assert _secim("açık", ("acik", "kapali"), "durum") == "acik"


def test_gecersiz_deger_seceneklerle_hata_verir():
    with pytest.raises(ValueError, match="Seçenekler: hepsi, kirmizi"):
        _secim("turuncu", ("hepsi", "kirmizi", "sari", "seyrek"), "sadece")


@pytest.fixture
def mcp_con():
    """MCP araçları kendi demo veritabanında; bitince eski bağlantı geri konur."""
    from emanet import mcp_sunucu
    from emanet.db import baglan
    from emanet.veri_uret import uret
    eski, con = mcp_sunucu._con, baglan(":memory:")
    uret(con)
    mcp_sunucu.baglanti_ayarla(con)
    yield con
    mcp_sunucu.baglanti_ayarla(eski)


@pytest.mark.parametrize("ek, beklenen", [
    ({"aciliyet": 3}, 3),                                   # verilen "yüksek", metinde cihaz geçse de kalır
    ({"aciliyet": 1}, 1),
    ({}, 2),                                                # verilmediyse aracın varsayılanı: orta
    ({"aciliyet": 3, "yer": "paketleme hattı 2"}, 3),
    ({"aciliyet": 1, "etki": "durdu", "kapsam": "alan"}, 3),  # etki ve kapsam verilince hesap geçerli
    ({"aciliyet": 1, "sevkiyat": True}, 3),
])
def test_verilen_aciliyet_metinde_cihaz_gecince_dusmez(mcp_con, ek, beklenen):
    """Beş koşu turu (31 Aralık 2026): YZ-07 geçen çağrı aciliyet=3 ile açıldı, kayda 1 yazıldı."""
    from emanet.mcp_sunucu import cagri_ac
    c = cagri_ac("Etiket yazıcısı YZ-07 boş etiket basıyor", **ek)["cagri"]
    assert mcp_con.execute("SELECT aciliyet FROM cagri WHERE id=?", (c["id"],)).fetchone()[0] == beklenen
