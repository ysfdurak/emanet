"""EMANET_ISCI artık okunmaz, her zaman tek süreç (31 Aralık 2026).

Bulunan hata: 2 işçiyle boş veritabanında iki süreç örnek veriyi aynı anda üretti; ikincisi "UNIQUE constraint failed:
birim.ad" aldı ve uvicorn bütün sunucuyu durdurdu (ortak yük testinde kurum tohumu adımı düştü, yerelde aynen). Kurulum
kılavuzu 200+ kullanıcılı kuruma 2 işçi öneriyordu. Hesap kilidi ve hız sınırı da süreç başınaydı (2 işçide iki kat).
"""
from emanet.__main__ import isci_sayisi


def test_varsayilan_tek():
    assert isci_sayisi({}) == 1


def test_eski_ayar_tek_surece_duser(capsys):
    assert isci_sayisi({"EMANET_ISCI": "2"}) == 1
    assert "EMANET_ISCI artık kullanılmıyor" in capsys.readouterr().out


def test_gecersiz_ve_mcp():
    assert isci_sayisi({"EMANET_ISCI": "iki"}) == 1
    assert isci_sayisi({"EMANET_ISCI": "0"}) == 1
    assert isci_sayisi({"EMANET_ISCI": "2", "EMANET_MCP": "1"}) == 1
