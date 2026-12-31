"""API yanıtını FastAPI'nin genel kodlayıcısından geçirmeden JSON'a çevirir (ortak gece yük testi, 31 Aralık 2026).

Neden: uç bir sözlük ya da liste döndürünce FastAPI önce `jsonable_encoder` ile bütün yapıyı Python'da tek tek dolaşır
(her değer için tür, veri sınıfı, pydantic denetimi), sonra `json.dumps` yazar. Emanet'in yanıtları zaten JSON'a uygun
sözlük ve listelerdir (veritabanı satırları). Profilde bu dolaşma, gece testinin uç karışımında sürecin işlemcisinin
~%14'ünü tutuyordu; bütün uçlar tek süreçte ve tek kilitte sıralandığı için bu pay, komşu yükünde kuyruğun eşiğini
doğrudan öne çekiyordu.

Ne yapar: `HizliRota` her ucu sarar; uç bir Response döndürmüyorsa sonuç `HizliJSON` olur. `HizliJSON` çıktıyı
Starlette'in JSONResponse'uyla AYNI biçimde yazar (ensure_ascii=False, allow_nan=False, ayırıcı ",", ":"); JSON'un
doğrudan yazamadığı değer (tarih, küme, Decimal, pydantic modeli…) çıkarsa yalnız o değer için `jsonable_encoder`
çağrılır. Yani sonuç baytları eskisiyle birebir aynıdır, yalnız ortak durumda dolaşma yapılmaz.
Sarılmayan uçlar: yanıt modeli, kendi yanıt sınıfı ya da 200 dışı durum kodu verilenler (FastAPI'nin yolu korunur).
Test: tests/test_hizli_json.py (bayt eşitliği ve bütün uçların sarıldığı).
"""
import functools
import inspect
import json

from fastapi.datastructures import DefaultPlaceholder
from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse
from fastapi.routing import APIRoute
from starlette.responses import Response


def _yedek(deger):
    # JSON'un doğrudan yazamadığı tek değer: FastAPI'nin eski yolundaki dönüşümün aynısı
    return jsonable_encoder(deger)


class HizliJSON(JSONResponse):
    def render(self, content) -> bytes:
        return json.dumps(content, ensure_ascii=False, allow_nan=False, indent=None, separators=(",", ":"),
                          default=_yedek).encode("utf-8")


def _sarilabilir(endpoint, kw: dict) -> bool:
    model = kw.get("response_model")
    if model is not None and not (isinstance(model, DefaultPlaceholder) and model.value is None):
        return False
    # Dönüş türü yazılmış uçta FastAPI yanıt modelini ondan çıkarır (doğrulama, süzme): o yol korunur
    if inspect.signature(endpoint).return_annotation is not inspect.Signature.empty:
        return False
    if kw.get("status_code") not in (None, 200):
        return False
    sinif = kw.get("response_class")
    return sinif is None or isinstance(sinif, DefaultPlaceholder)


class HizliRota(APIRoute):
    def __init__(self, path: str, endpoint, **kw):
        if _sarilabilir(endpoint, kw) and not (inspect.isgeneratorfunction(endpoint) or inspect.isasyncgenfunction(endpoint)):
            ozgun = endpoint
            if inspect.iscoroutinefunction(ozgun):
                @functools.wraps(ozgun)
                async def sarili(*a, **k):
                    sonuc = await ozgun(*a, **k)
                    return sonuc if isinstance(sonuc, Response) else HizliJSON(sonuc)
            else:
                @functools.wraps(ozgun)
                def sarili(*a, **k):
                    sonuc = ozgun(*a, **k)
                    return sonuc if isinstance(sonuc, Response) else HizliJSON(sonuc)
            sarili.hizli_json = True
            endpoint = sarili
        super().__init__(path, endpoint, **kw)
