"""Döküm dosyası yükleme (Kendi verinle dene): Türkçe Excel'in CSV'si ve CSV olmayan dosya (ek tur, 19 Aralık 2026).

Neden: Türkçe Excel "CSV (virgülle ayrılmış)" kaydı Windows-1254'tür. Ekran dosyayı UTF-8 sanıyordu: "Bakım" "Bak�m",
"Şükrü" "�ükrü" olarak analiz ediliyor, uyarı çıkmıyordu (ayrı kişiler aynı ada düşebilir). CSV olmayan dosyada (zip, resim)
hata iletisi sütun adı diye yüzlerce bozuk harf basıyor, telefonda ekranı yana taşırıyordu.
"""
import pytest

from test_ekran_yarisi import adres, sayfa  # noqa: F401  (Chromium yoksa orada atlanır)

BASLIK = "tarih;birim;konu;cozen;sure_dk\n"
SATIRLAR = "".join(f"2026-11-{1 + i % 28:02d} 09:15;Bakım;Sorter arızası;{['Şükrü Çağlayan', 'Gülşen Öztürk', 'İsmail Işık'][i % 3]};{20 + i}\n"
                   for i in range(60))


def _yukle(sayfa, adres, yol):  # noqa: F811
    sayfa.set_viewport_size({"width": 390, "height": 844})
    sayfa.goto(adres + "#ekibim")
    sayfa.wait_for_selector("#df")
    sayfa.set_input_files("#df", str(yol))
    sayfa.wait_for_timeout(500)
    return sayfa.locator("#dt").input_value()


def test_turkce_excel_csv_si_bozulmadan_okunur(tmp_path, sayfa, adres):  # noqa: F811
    yol = tmp_path / "dokum.csv"
    yol.write_bytes((BASLIK + SATIRLAR).encode("cp1254"))
    metin = _yukle(sayfa, adres, yol)
    assert "\ufffd" not in metin and "Bakım" in metin and "Şükrü Çağlayan" in metin, metin[:200]
    sayfa.click("#da")
    sayfa.wait_for_function("() => /kayıt okundu/.test(document.querySelector('#ds').innerText)", timeout=30000)
    assert "Sorter arızası" in sayfa.locator("#ds").inner_text()


def test_csv_olmayan_dosya_nedeniyle_reddedilir_ekran_tasmaz(tmp_path, sayfa, adres):  # noqa: F811
    yol = tmp_path / "rapor.csv"
    yol.write_bytes(b"PK\x03\x04" + bytes(range(256)) * 12)
    metin = _yukle(sayfa, adres, yol)
    assert metin == "", "ikili dosya metin alanına yazılmamalı"
    assert "CSV" in sayfa.locator("body").inner_text()
    # Sunucunun hata iletisi uzun ve boşluksuz olsa da ekran yana taşmaz
    sayfa.fill("#dt", "a;" + "W" * 600 + "\n1;2\n")
    sayfa.click("#da")
    sayfa.wait_for_function("() => /analiz edilemedi/.test(document.querySelector('#ds').innerText)", timeout=30000)
    assert sayfa.evaluate("document.documentElement.scrollWidth - innerWidth") <= 1


def test_excel_unicode_metin_utf16_okunur(tmp_path, sayfa, adres):  # noqa: F811
    """Excel'in "Unicode metin" kaydı BOM'lu UTF-16 ve sekmelidir. Ortak paketten önce boş bayt yüzünden "CSV değil" diye
    reddediliyordu (22 Aralık 2026, ortak çatı paket 1)."""
    yol = tmp_path / "dokum.txt"
    yol.write_bytes(b"\xff\xfe" + (BASLIK + SATIRLAR).replace(";", "\t").encode("utf-16-le"))
    metin = _yukle(sayfa, adres, yol)
    assert "Şükrü Çağlayan" in metin and "\ufffd" not in metin, metin[:200]
    sayfa.click("#da")
    sayfa.wait_for_function("() => /kayıt okundu/.test(document.querySelector('#ds').innerText)", timeout=30000)
    assert "Sorter arızası" in sayfa.locator("#ds").inner_text()


# --- ABD'den gelen dökümler (22 Aralık 2026) ---

def _abd(*tarihler):
    bas = "Opened,Assignment group,Category,Resolved by,Resolved\n"
    return bas + "\n".join(f"{a},Network,VPN,Person {i},{k}" for i, (a, k) in enumerate(tarihler))


def test_abd_tarihi_butun_dokumde_ayni_sirayla_okunur():
    from emanet.ice_aktar import oku
    satirlar, hatalar, bilgi = oku(_abd(("1/25/2024 14:30", "1/25/2024 15:00"), ("1/2/2024 09:00", "1/2/2024 09:20")))
    assert [s["tarih"].strftime("%Y-%m-%d") for s in satirlar] == ["2024-01-25", "2024-01-02"] and not hatalar
    assert [s["sure_dk"] for s in satirlar] == [30, 20]
    assert any("ay/gün/yıl" in n for n in bilgi["notlar"])


def test_abd_ampm_yazimi():
    from emanet.ice_aktar import oku
    satirlar, *_ = oku(_abd(("3/4/24 1:05 PM", "3/4/24 2:05 PM"),))
    assert satirlar[0]["tarih"].strftime("%Y-%m-%d %H:%M") == "2024-03-04 13:05" and satirlar[0]["sure_dk"] == 60


def test_turkce_tarih_sirasi_degismedi():
    from emanet.sutunlar import tarih_oku, tarih_sirasi
    assert tarih_sirasi(["25/01/2024 10:00", "02/01/2024"]) == "gun" == tarih_sirasi(["02.01.2024"]) == tarih_sirasi(["2/1/2024"])
    assert tarih_oku("02/01/2024").month == 1
