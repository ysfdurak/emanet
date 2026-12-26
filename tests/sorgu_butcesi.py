"""Sorgu bütçesi: sık çağrılan uçların SQL sayısı veriden bağımsız kalır ve bir bütçeyi aşmaz.

Kaynak: ysfdurak.com/sablonlar/sorgu-butcesi/sorgu_butcesi.py
Kopya esitle.sh ile gelir, elle değişmez (tara.py → kopya-sapma). Node eşi: sorgu-butcesi.mjs. Ayrıntı: README.md.

Neden (25 Aralık 2026): Zimmet'te satır başına sorgu (N+1) PR testlerinden geçti, gece 1000 kullanıcıda p95 11 → 433 ms
oldu. Sorgu sayısı gürültüsüzdür ve PR'da sayılabilir. Her uç iki veri büyüklüğünde çağrılır: sayı veriyle büyürse ya da
tests/sorgu-butcesi.json'daki sınırı aşarsa kırmızı.

Kullanım (unittest):
    sayac = SorguSayaci()
    with sayac.sqlite_connect_yamasi():          # bundan sonra açılan her sqlite3 bağlantısı sayılır
        sonuc = butce_denetle(sayac, kur=lambda buyuk, s: alan(buyuk), uclar={"GET /api/pano": lambda o: o.get("/api/pano")},
                              butce=butce_oku("tests/sorgu-butcesi.json"))
    self.assertEqual(sonuc["hatalar"], [])
SQLAlchemy: sayac.sqlalchemy_bagla(engine). Var olan sqlite3 bağlantısı: sayac.sqlite_bagla(con).
"""
from __future__ import annotations

import collections
import contextlib
import json
import math
import os
import re
import sqlite3

SURUM = "1.0.0"

# İşlem denetimi (BEGIN/COMMIT…) veri sorgusu değildir: sürücüler bunları farklı yollardan gönderir, sayıya katılmaz.
ISLEM = re.compile(r"^\s*(BEGIN|COMMIT|END|ROLLBACK|SAVEPOINT|RELEASE)\b", re.I)


def _kisa(sql) -> str:
    """Gruplama anahtarı. sqlite3 izi bağlanmış değeri metne açar (kisi = 7): sayı ve metin değerleri ? olur ki aynı
    sorgunun satır başına yinelenişi tek satırda toplansın."""
    t = re.sub(r"'(?:[^']|'')*'", "?", str(sql if sql is not None else "?"))
    t = re.sub(r"(?<![\w.])-?\d+(?:\.\d+)?\b", "?", t)
    return re.sub(r"\s+", " ", t).strip()[:160]


class SorguSayaci:
    def __init__(self):
        self.n = 0
        self._sqller = collections.Counter()
        self._geri_al = []

    def yaz(self, sql) -> None:
        if ISLEM.match(str(sql or "")):
            return
        self.n += 1
        self._sqller[_kisa(sql)] += 1

    def olc(self, fn) -> int:
        """fn sırasında atılan sorgu sayısı."""
        once = self.n
        self._sqller = collections.Counter()
        fn()
        return self.n - once

    def en_cok(self, adet: int = 3):
        """Son olc() içinde en çok yinelenen sorgular: [(sql, adet), …]."""
        return self._sqller.most_common(adet)

    def sqlite_bagla(self, con: sqlite3.Connection) -> sqlite3.Connection:
        """Var olan bağlantıda her deyim sayılır (set_trace_callback; executescript'in her deyimi ayrı)."""
        con.set_trace_callback(self.yaz)
        return con

    @contextlib.contextmanager
    def sqlite_connect_yamasi(self):
        """Blok içinde sqlite3.connect ile açılan her bağlantı sayılır (uygulama bağlantıyı kendi açıyorsa)."""
        asil = sqlite3.connect

        def connect(*a, **k):
            return self.sqlite_bagla(asil(*a, **k))

        sqlite3.connect = connect
        try:
            yield self
        finally:
            sqlite3.connect = asil

    def sqlalchemy_bagla(self, engine):
        """SQLAlchemy motoru: her cursor yürütmesi sayılır. kaldir() dinleyiciyi çıkarır."""
        from sqlalchemy import event  # projenin bağımlılığı

        def dinle(conn, cursor, statement, parameters, context, executemany):
            self.yaz(statement)

        event.listen(engine, "before_cursor_execute", dinle)
        self._geri_al.append(lambda: event.remove(engine, "before_cursor_execute", dinle))
        return engine

    def kaldir(self) -> None:
        while self._geri_al:
            self._geri_al.pop()()


def butce_oku(yol) -> dict:
    """{"uclar": {"<uç>": <en çok sorgu> | {"en_cok": n, "pay": k, "neden": "…"}}}"""
    with open(yol, encoding="utf-8") as f:
        d = json.load(f)
    if not isinstance(d.get("uclar"), dict):
        raise ValueError(f'{yol}: "uclar" nesnesi yok')
    return d["uclar"]


def _sinir(g) -> dict:
    return {"en_cok": g, "pay": 0} if isinstance(g, (int, float)) else {"pay": 0, **g}


def _gevsek(n: int) -> int:
    return n + max(3, math.ceil(n / 2))


def butce_denetle(sayac: SorguSayaci, kur, uclar, butce: dict, gevsek=_gevsek) -> dict:
    """Her ucu küçük ve büyük veride bir kez (soğuk) çağırır. Kurallar Node eşiyle aynı (README.md).

    kur(buyuk: bool, sayac) → ortam; uclar: {ad: fn(ortam)} ya da [(ad, fn), …]; butce: butce_oku() sonucu.
    Dönüş: {"olcum": [{ad, kucuk, buyuk, butce}], "hatalar": [metin, …]}.
    """
    liste = list(uclar.items()) if isinstance(uclar, dict) else list(uclar)
    kucuk, buyuk = kur(False, sayac), kur(True, sayac)
    olcum, hatalar = [], []
    for ad, fn in liste:
        a = sayac.olc(lambda: fn(kucuk))
        b = sayac.olc(lambda: fn(buyuk))
        en_cok = sayac.en_cok()
        g = None if butce.get(ad) is None else _sinir(butce[ad])
        olcum.append({"ad": ad, "kucuk": a, "buyuk": b, "butce": g["en_cok"] if g else None})
        ipucu = (" En çok yinelenen: " + " | ".join(f"{n}× {q}" for q, n in en_cok)) if en_cok else ""
        if not g:
            hatalar.append(f"{ad}: bütçe dosyasında yok (küçük veride {a} sorgu)")
            continue
        if b > a + g["pay"]:
            hatalar.append(f"{ad}: küçük veride {a}, büyük veride {b} sorgu: sayı veriyle büyüyor (satır başına sorgu).{ipucu}")
        if a > g["en_cok"]:
            hatalar.append(f"{ad}: {a} sorgu, bütçe {g['en_cok']}.{ipucu}")
        elif g["en_cok"] > gevsek(a):
            hatalar.append(f"{ad}: bütçe gevşek ({a} sorgu, bütçe {g['en_cok']}); bütçeyi {a + max(1, math.ceil(a / 5))} yap")
        if g["pay"] and not g.get("neden"):
            hatalar.append(f'{ad}: pay {g["pay"]} gerekçesiz ("neden" yaz)')
    olculen = {ad for ad, _ in liste}
    for ad in butce:
        if ad not in olculen:
            hatalar.append(f"{ad}: bütçe dosyasında var ama ölçülmüyor (uç silindiyse bütçeden de sil)")
    if os.environ.get("SORGU_BUTCESI_YAZ"):
        print(json.dumps({"uclar": {o["ad"]: o["kucuk"] + max(1, math.ceil(o["kucuk"] / 5)) for o in olcum}}, ensure_ascii=False, indent=2))
        for o in olcum:
            print(f'{o["ad"]}: küçük {o["kucuk"]}, büyük {o["buyuk"]}, bütçe {o["butce"]}')
    return {"olcum": olcum, "hatalar": hatalar}
