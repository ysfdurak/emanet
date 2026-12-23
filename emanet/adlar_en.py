"""İngilizce demoda kişi adları (kullanıcı kararı, 23 Aralık 2026): "Kaan Aydemir" → "Owen Carter".
Kaynak: ysfdurak.com/sablonlar/evren/adlar_en.py. Kopya elle değişmez (tara.py → kopya-sapma). JS eşi: adlar-en.mjs.

Kayıt Türkçe adla durur; ad yalnız yanıt giderken İngilizceye, istek gelirken Türkçeye çevrilir. YALNIZ demoda açılır:
kurumda "Ayşe Karaca" gerçek bir çalışandır."""
from __future__ import annotations

import re
from urllib.parse import parse_qsl, urlencode


class AdCevirici:
    def __init__(self, kisiler):
        c = {k["ad"]: k["ad_en"] for k in kisiler if k.get("ad") and k.get("ad_en") and k["ad"] != k["ad_en"]}
        self._en, self._tr = c, {b: a for a, b in c.items()}
        self._den, self._dtr = self._desen(self._en), self._desen(self._tr)

    @staticmethod
    def _desen(s):
        return re.compile(r"(?<![^\W\d_])(?:" + "|".join(map(re.escape, sorted(s, key=len, reverse=True))) + r")(?![^\W\d_])")

    def en(self, metin):
        return self._den.sub(lambda m: self._en[m[0]], metin)

    def tr(self, metin):
        return self._dtr.sub(lambda m: self._tr[m[0]], metin)


def sar(scope, receive, send, cevirici):
    """ASGI isteğini sarar: JSON/CSV yanıtındaki adlar İngilizce gider, sorgu ve JSON gövdesindekiler Türkçeye döner."""
    q = scope.get("query_string", b"").decode("latin-1")
    if q:
        eski = parse_qsl(q, keep_blank_values=True)
        yeni = [(a, cevirici.tr(d)) for a, d in eski]
        if yeni != eski:
            scope = {**scope, "query_string": urlencode(yeni).encode("latin-1")}
    basliklar = dict(scope.get("headers", []))
    if b"json" in basliklar.get(b"content-type", b""):
        asil, bitti = receive, False

        async def receive():
            nonlocal bitti
            if bitti:
                return await asil()
            parca, m = b"", None
            while True:
                m = await asil()
                if m["type"] != "http.request":
                    return m
                parca += m.get("body", b"")
                if not m.get("more_body"):
                    break
            bitti = True
            try:
                parca = cevirici.tr(parca.decode("utf-8")).encode("utf-8")
            except UnicodeDecodeError:
                pass
            return {"type": "http.request", "body": parca, "more_body": False}
    bas, govde = None, bytearray()

    async def gonder(m):
        nonlocal bas
        if m["type"] == "http.response.start":
            tur = {k.lower(): v for k, v in m.get("headers", [])}.get(b"content-type", b"")
            if b"json" in tur or b"csv" in tur:
                bas = m
                return
        elif m["type"] == "http.response.body" and bas is not None:
            govde.extend(m.get("body", b""))
            if m.get("more_body"):
                return
            yeni = cevirici.en(govde.decode("utf-8")).encode("utf-8")
            bas["headers"] = [(k, str(len(yeni)).encode() if k.lower() == b"content-length" else v) for k, v in bas.get("headers", [])]
            await send(bas)
            bas = None
            m = {**m, "body": yeni}
        await send(m)
    return scope, receive, gonder
