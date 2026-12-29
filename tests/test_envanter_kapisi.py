"""Tam liste kapısı (29 Aralık 2026). Ortak CSV paketi 1.1.0'da kalmıştı: tırnağı bozuk bir "tam liste" dosyasında yutulan
satırların cihazları "listede yok" sayılıp uyarısız hurdaya ayrılıyordu. Testler eski kodda kırmızıdır."""
from __future__ import annotations

import pytest

from emanet import cagri_formu as F
from emanet import ice_aktar, yerel
from emanet.db import baglan


@pytest.fixture
def con():
    c = baglan(":memory:")
    F.envanter_ice_aktar(c, "no;tür;model;yer\n" + "".join(f"EL-{i:03d};terminal;Zebra TC52;Rampa {i}\n" for i in range(1, 13)))
    yield c
    c.close()


def aktif(con):
    return {n for (n,) in con.execute("SELECT no FROM cihaz WHERE durum='aktif'")}


def tam_liste(con, sirala=lambda s: s):
    nolar = sorted(aktif(con))
    return nolar, "no;tür;model;yer\n" + "".join(sirala([f"{n};terminal;Zebra TC52;Rampa {i}\n" for i, n in enumerate(nolar)]))


@pytest.mark.parametrize("bozuk", [
    lambda s: [s[0].replace("Zebra", '"Zebra'), *s[1:]],                       # tırnak dosya sonuna kadar kapanmıyor
    lambda s: [s[0].replace("Zebra", '"Zebra'), s[1], s[2].replace("Rampa", 'Rampa"'), *s[3:]],   # iki satır arası yutuluyor
    lambda s: [s[0].replace("TC52", "TC;52"), *s[1:]],                         # fazla ayraç: sütun kayıyor
    lambda s: [";" + s[0].split(";", 1)[1], *s[1:]],                           # numarası boş satır
])
def test_bozuk_tam_liste_hicbir_cihazi_degistirmez(con, bozuk):
    once = aktif(con)
    _, metin = tam_liste(con, bozuk)
    with pytest.raises(ValueError):
        F.envanter_ice_aktar(con, metin, tam=True, onay=sorted(once))
    assert aktif(con) == once


def test_listede_olmayan_cihaz_yalniz_gorulup_onaylaninca_ayrilir(con):
    nolar, metin = tam_liste(con, lambda s: s[2:])
    s = F.envanter_ice_aktar(con, metin, tam=True)
    assert s["hurdaya"] == 0 and s["kapanacak"] == nolar[:2] and s["kapanacak_metin"]
    assert aktif(con) == set(nolar)
    s = F.envanter_ice_aktar(con, metin, tam=True, onay=[nolar[0], nolar[5]])   # listede olan cihaz onaylansa da ayrılmaz
    assert s["hurdaya"] == 1 and aktif(con) == set(nolar) - {nolar[0]}


def test_tam_ve_saglam_listede_soru_yok(con):
    nolar, metin = tam_liste(con)
    s = F.envanter_ice_aktar(con, metin, tam=True)
    assert s["kapanacak"] == [] and s["kapanacak_metin"] == "" and aktif(con) == set(nolar)


def test_kismi_listede_atlanan_satir_soylenir(con):
    s = F.envanter_ice_aktar(con, "no;tür;model\nYZ-91;yazıcı;Zebra\nYZ-92;yazıcı;Zebra;fazla\nYZ-93;yazıcı;Zebra")
    assert s["eklenen"] == 2 and any("YZ" not in h and "3. satır" in h for h in s["hatalar"])


def test_dokumde_okuyucunun_uyarisi_sonuca_yazilir():
    satir = "2026-11-02 09:00;2026-11-02 09:45;BT;Yazıcı;Ali\n"
    metin = "tarih;kapanis;birim;konu;cozen\n" + satir * 6 + "2026-11-02 09:00;2026-11-02 09:45;BT;Yazıcı;Ali;fazla\n"
    satirlar, hatalar, ek = ice_aktar.oku(metin)
    assert len(satirlar) == 6 and "alan" in str(ek) + str(hatalar)
