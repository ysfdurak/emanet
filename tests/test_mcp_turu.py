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
