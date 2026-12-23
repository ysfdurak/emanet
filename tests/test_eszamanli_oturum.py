"""Eşzamanlı isteklerde oturumlar düşmez (gece yük testi, 19 Aralık 2026).

Bulunan hata: giriş sınırı düzelince yük testinde Emanet'in hatası %62'den %37'ye indi ama hepsi 401 oldu; ajan çalışırken
"Oturumun kapandı" ekranına düşüyordu. Ara katman ziyaretçi kipini anlamak için ana veritabanı bağlantısını (yerel_mi)
kilitsiz okuyordu; aynı anda başka bir iş parçacığı aynı bağlantıda oturum anahtarını okurken sorgular birbirine karıştı.
Anahtar okunamayınca yenisi üretilip ESKİSİNİN ÜSTÜNE yazıldı ve o ana kadar verilen bütün oturumlar geçersiz oldu
(400 sanal kullanıcıda 18 kez yeni anahtar, 1.588 adet 401 ve birkaç 500). Bu test aynı yarışı gerçek sunucuda kurar.
Eski kodda kırmızı görüldü.
"""
import json
import os
import socket
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request
from collections import Counter
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest

ISTANBUL = ZoneInfo("Europe/Istanbul")
KOK = Path(__file__).resolve().parent.parent
ANAHTAR = "e" * 40   # yük testi anahtarı: hız sınırları ölçüme karışmasın


def _bos_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@pytest.fixture(scope="module")
def adres():
    port = _bos_port()
    d = tempfile.mkdtemp()
    env = {**os.environ, "PORT": str(port), "HOST": "127.0.0.1", "EMANET_DB": os.path.join(d, "emanet.db"),
           "EMANET_YUK_TESTI_ANAHTARI": ANAHTAR, "EMANET_ZIYARETCI_EN_FAZLA": "5000"}
    env.pop("EMANET_DEMO_VARSAYILAN_ROL", None)   # çerezsiz isteğe yönetici verilmesin: oturum gerçekten denensin
    p = subprocess.Popen([sys.executable, "-m", "emanet"], cwd=KOK, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    url = f"http://127.0.0.1:{port}"
    try:
        for _ in range(240):
            try:
                if urllib.request.urlopen(url + "/healthz", timeout=2).status == 200:
                    break
            except OSError:
                time.sleep(0.5)
        else:
            pytest.skip("emanet sunucusu açılmadı")
        urllib.request.urlopen(url + "/api/oturum", timeout=30)   # demo verisi üretilsin
        yield url
    finally:
        p.terminate()
        p.wait(10)


def _iste(adres, yontem, yol, govde=None, cerez=""):
    r = urllib.request.Request(adres + yol, method=yontem, data=json.dumps(govde).encode() if govde else None,
                               headers={"x-yuk-testi": ANAHTAR, "content-type": "application/json", "cookie": cerez})
    try:
        with urllib.request.urlopen(r, timeout=30) as y:
            return y.status, y.headers.get_all("set-cookie") or []
    except urllib.error.HTTPError as e:
        return e.code, []


def test_eszamanli_giris_ve_okumada_oturum_dusmez(adres):
    sonuc = Counter()

    def kullanici(i):
        rol = ["talep", "uzman", "lider", "yonetici"][i % 4]
        for _ in range(3):   # yeniden giriş: her turda yeni oturum, öncekiler de geçerli kalmalı
            durum, cerezler = _iste(adres, "GET", "/api/oturum")
            sonuc[f"GET /api/oturum {durum}"] += 1
            durum, cerezler = _iste(adres, "POST", "/api/oturum", {"islem": "demo", "rol": rol})
            sonuc[f"POST /api/oturum {durum}"] += 1
            cerez = "; ".join(c.split(";")[0] for c in cerezler)
            for _ in range(6):
                for yol in ("/api/oturum", "/api/cagri?durum=hepsi"):   # ikisi de oturum anahtarını okur
                    durum, _c = _iste(adres, "GET", yol, cerez=cerez)
                    sonuc[f"GET {yol.split('?')[0]} {durum}"] += 1

    for _ in range(2):
        gun = datetime.now(ISTANBUL).date()
        ts = [threading.Thread(target=kullanici, args=(i,)) for i in range(160)]
        for t in ts:
            t.start()
        for t in ts:
            t.join()
        if datetime.now(ISTANBUL).date() == gun:
            break
        sonuc.clear()   # gece yarısı sıfırlaması bütün oturumları kapatır (beklenen davranış): yeni günde bir kez daha ölçülür
    bozuk = {k: n for k, n in sonuc.items() if not k.endswith(" 200")}
    assert not bozuk, f"eşzamanlı isteklerde oturum düştü ya da sunucu hata verdi: {bozuk} (toplam {sum(sonuc.values())})"


def test_anahtar_okunamazsa_var_olanin_ustune_yazilmaz(tmp_path, monkeypatch):
    """Okuma bir kez boş dönse de (yarış, kilitli veritabanı) var olan oturum anahtarı korunur."""
    from emanet import db, yetki
    monkeypatch.delenv("EMANET_OTURUM_ANAHTARI", raising=False)
    con = db.baglan(tmp_path / "a.db")
    ilk = yetki._anahtar(con)
    asil = db.meta_al
    sayac = {"n": 0}

    def bir_kez_bos(c, anahtar, varsayilan=None):
        if anahtar == "oturum_anahtari" and sayac["n"] == 0:
            sayac["n"] += 1
            return None
        return asil(c, anahtar, varsayilan)
    monkeypatch.setattr(db, "meta_al", bir_kez_bos)
    assert yetki._anahtar(con) == ilk
    assert asil(con, "oturum_anahtari") == ilk.decode()
