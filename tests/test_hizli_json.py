"""Yanıtlar FastAPI'nin genel kodlayıcısı olmadan yazılır, baytlar eskisiyle aynı (ortak gece yük testi, 31 Aralık 2026).

Bulunan sorun: komşu yükünde emanet-kurum p95 1,4 sn (sınır 0,8 sn; dört gece üst üste, demo ve kurum sırayla). Tek kipte
53 ms. Bütün uçlar tek süreçte ve tek kilitte sıralandığı için istek başına işlemci, kuyruğun çöktüğü yükü belirliyor.
Profilde gece karışımının işlemcisinin ~%14'ü FastAPI'nin `jsonable_encoder` dolaşmasındaydı (yanıtlar zaten JSON'a
uygun sözlük ve listeler). Yerel ölçümde (tek çekirdek, aynı çekirdekte %40 komşu yükü) çöküş eşiği erişim günlüğü ve
httptools/uvloop ile ~900 → ~1250, bununla ~1500 istek/sn oldu.
"""
import datetime
import decimal
import enum
import json

import pytest
from fastapi import FastAPI
from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse
from fastapi.routing import APIRoute
from fastapi.testclient import TestClient
from pydantic import BaseModel

from emanet import api
from emanet.hizli_json import HizliJSON, HizliRota


class Renk(enum.Enum):
    KIRMIZI = "kirmizi"


class Model(BaseModel):
    ad: str
    zaman: datetime.datetime


ORNEKLER = [
    {"ad": "Çağrı ışığı ğüşöç İ", "sayi": 3, "oran": 0.1 + 0.2, "yok": None, "evet": True, "liste": [1, "iki", None]},
    [{"id": 1, "metin": "Yazıcı \"etiket\" boş\nçıkıyor"}, {"id": 2, "ic": {"derin": [[], {}]}}],
    {"tarih": datetime.date(2026, 12, 31), "zaman": datetime.datetime(2026, 12, 31, 9, 5, 7), "para": decimal.Decimal("12.50")},
    {"renk": Renk.KIRMIZI, "kume": {7}, "demet": (1, 2), "bayt": b"abc", "model": Model(ad="x", zaman=datetime.datetime(2026, 1, 2))},
    {1: "sayı anahtarı", "dize": "</script>"},
    "düz metin", 42, None, [],
]


@pytest.mark.parametrize("deger", ORNEKLER)
def test_baytlar_eski_yolla_ayni(deger):
    assert HizliJSON(deger).body == JSONResponse(jsonable_encoder(deger)).body


def test_nan_eskisi_gibi_reddedilir():
    with pytest.raises(ValueError):
        HizliJSON({"x": float("nan")})


def test_butun_uclar_sarili():
    rotalar = [r for r in api.api.routes if isinstance(r, APIRoute)]
    assert rotalar and all(getattr(r.endpoint, "hizli_json", False) for r in rotalar), \
        [r.path for r in rotalar if not getattr(r.endpoint, "hizli_json", False)]


def test_yanit_modeli_ve_durum_kodu_olan_uc_sarilmaz():
    uyg = FastAPI()
    uyg.router.route_class = HizliRota

    class Cikti(BaseModel):
        a: int

    @uyg.get("/model", response_model=Cikti)
    def m():
        return {"a": 1, "gizli": "süzülmeli"}

    @uyg.get("/tur")
    def t() -> Cikti:
        return {"a": 2, "gizli": "süzülmeli"}

    @uyg.post("/yeni", status_code=201)
    def y():
        return {"ok": True}

    @uyg.get("/duz")
    def d(n: int = 1):
        return {"n": n, "ç": "ğ"}

    @uyg.get("/zaman-uyumsuz")
    async def z():
        return [datetime.date(2026, 12, 31)]

    c = TestClient(uyg)
    assert c.get("/model").json() == {"a": 1}
    assert c.get("/tur").json() == {"a": 2}
    r = c.post("/yeni")
    assert r.status_code == 201 and r.json() == {"ok": True}
    r = c.get("/duz?n=5")
    assert r.status_code == 200 and r.content == '{"n":5,"ç":"ğ"}'.encode()
    assert r.headers["content-type"] == "application/json"
    assert c.get("/zaman-uyumsuz").json() == ["2026-12-31"]
    assert c.get("/duz?n=x").status_code == 422   # parametre doğrulaması sarılı uçta da çalışır


def test_gercek_uc_ayni_icerik():
    c = TestClient(api.app)
    r = c.get("/api/tanimlar")
    assert r.status_code == 200
    assert r.content == JSONResponse(jsonable_encoder(json.loads(r.content))).body
