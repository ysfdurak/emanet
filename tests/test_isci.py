"""EMANET_ISCI: işçi sayısı ayarı (Aralık 2026). MCP açıkken tek işçiye düşer."""
from emanet.__main__ import isci_sayisi


def test_varsayilan_tek():
    assert isci_sayisi({}) == 1


def test_iki_isci():
    assert isci_sayisi({"EMANET_ISCI": "2"}) == 2


def test_sinirlar_ve_gecersiz():
    assert isci_sayisi({"EMANET_ISCI": "0"}) == 1
    assert isci_sayisi({"EMANET_ISCI": "99"}) == 8
    assert isci_sayisi({"EMANET_ISCI": "iki"}) == 1


def test_mcp_acikken_tek():
    assert isci_sayisi({"EMANET_ISCI": "2", "EMANET_MCP": "1"}) == 1
