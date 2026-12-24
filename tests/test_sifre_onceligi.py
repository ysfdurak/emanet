"""Şifre özeti düşük öncelikle hesaplanır (gece yük testi, 23-24 Aralık 2026).

Bulunan hata: kurum kurulumu komşu yükünde (ortak makinede bütün projeler yüklüyken) bütün uçlarda p95 4-5 sn oldu, tek
kipte 0,5-0,7 sn. scrypt Python'un küresel kilidini bıraktığı için aynı anda 4 giriş, öteki bütün istekleri işleyen tek
Python iş parçacığıyla işlemciyi eşit paylaşıyordu: işlemci darken her okuma isteğine işlemcinin beşte biri kalıyordu.
Yerelde tek çekirdekte örneklerin %40'ı scrypt'teydi. Düzeltme: özetler kendi iş parçacıklarında, nice SIFRE_NICE ile.
Bu testler eski kodda kırmızı görüldü (özet istek iş parçacığında, normal öncelikte hesaplanıyordu).
"""
import hashlib
import os
import sys
import threading

import pytest

from emanet import yetki

linux = pytest.mark.skipif(not sys.platform.startswith("linux"), reason="iş parçacığı başına öncelik Linux'a özgü")


def _izle(monkeypatch):
    """hashlib.scrypt'i sarar: her çağrının hangi iş parçacığında ve hangi öncelikte koştuğunu kaydeder."""
    gercek = hashlib.scrypt
    goruldu = []

    def say(*a, **k):
        tid = threading.get_native_id()
        goruldu.append((threading.current_thread().name, os.getpriority(os.PRIO_PROCESS, tid)))
        return gercek(*a, **k)
    monkeypatch.setattr(hashlib, "scrypt", say)
    return goruldu


@linux
def test_ozet_dusuk_oncelikle_ve_ayri_is_parcaciginda(monkeypatch):
    goruldu = _izle(monkeypatch)
    ozet = yetki.sifre_ozeti("dogru-sifre-12345")
    assert yetki.sifre_dogru("dogru-sifre-12345", ozet)
    assert not yetki.sifre_dogru("yanlis-sifre-12345", ozet)
    assert len(goruldu) == 3
    istek = os.getpriority(os.PRIO_PROCESS, threading.get_native_id())
    for ad, oncelik in goruldu:
        assert ad.startswith("sifre"), f"özet istek iş parçacığında hesaplandı ({ad})"
        assert oncelik >= istek + min(yetki.SIFRE_NICE, 19 - istek), f"özet düşük öncelikte değil (nice {oncelik})"


@linux
def test_istek_is_parcaciginin_onceligi_degismez(monkeypatch):
    """Öncelik yalnız özet havuzunun iş parçacıklarında düşer: düşürülen öncelik geri yükseltilemez (yetki ister), istek
    havuzundaki iş parçacığı düşük kalırsa sonraki bütün istekleri yavaşlatırdı."""
    _izle(monkeypatch)
    once = os.getpriority(os.PRIO_PROCESS, threading.get_native_id())
    yetki.sifre_dogru("x" * 12, yetki.sifre_ozeti("x" * 12))
    assert os.getpriority(os.PRIO_PROCESS, threading.get_native_id()) == once


def test_ozet_sonucu_degismedi():
    """Güvenlik ayarı aynı (n=2^14, r=8): eski özetler yeni kodla doğrulanır."""
    tuz = bytes(range(16))
    beklenen = hashlib.scrypt(b"eski-sifre-2026", salt=tuz, n=2 ** 14, r=8, p=1, dklen=32).hex()
    assert yetki.sifre_dogru("eski-sifre-2026", "scrypt$" + tuz.hex() + "$" + beklenen)
