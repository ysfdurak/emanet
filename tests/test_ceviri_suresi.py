"""Ortak çeviricinin süresi, Emanet kataloğuyla: her kalıbın sabit sözünü yineleyen 2.000 harflik metin de beklemez."""
import os
import re
import time

from emanet import i18n

KATALOG = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'web', 'i18n-en.js')


def _sure(is_):
    t = time.perf_counter()
    is_()
    return time.perf_counter() - t


def test_katalogdaki_her_kalipta_sure():
    i18n.katalog_yukle(KATALOG)
    jeton = i18n.dil_ayarla('en')
    try:
        i18n.desen_cevir('ısınma metni')
        denenen, en_uzun = 0, {}
        for k in list(i18n._KATALOG):
            if not re.search(r'\{\d+\}', k) or re.search(r'\{\d+,', k) or '|' in k:
                continue
            p = re.split(r'\{\d+\}', k)
            metinler = []
            for soz in {x for x in p if x.strip()}:
                r = soz * (1900 // len(soz) or 1)
                metinler += [r + '7', p[0] + '7' + r + p[-1], r[:950] + '7' + r[:950], '7' + r]
            ic = '7'
            while len(ic) < 1800:
                ic = p[0] + ic + '7'.join(p[1:])
            for m in (x[:1990] for x in [*metinler, ic]):
                denenen += 1
                s = _sure(lambda m=m: i18n.desen_cevir(m))
                if s > 0.1:   # makine yükü tek ölçümü uzatabilir: önbellekte olmayan eşiyle yeniden
                    s = min(_sure(lambda m=m, e=e: i18n.desen_cevir(m + e)) for e in '89')
                en_uzun[k] = max(s, en_uzun.get(k, 0))
        assert denenen > 1000
        assert max(en_uzun.values()) < 0.1, max(en_uzun, key=en_uzun.get)
        # bir istekte 60 uzun değer
        degerler = [f'a{i}' + ' boş' * 450 for i in range(60)]
        assert _sure(lambda: [i18n.__('{0} kayıt', [x]) for x in degerler]) < 1
    finally:
        i18n.dil_geri_al(jeton)


def test_cok_satirli_iletinin_her_satiri_cevrilir():
    i18n.katalog_yukle(KATALOG)
    jeton = i18n.dil_ayarla('en')
    try:
        deger = ['55', 'Ali Yılmaz', '2026-11-02', '7', '12', '3', '4', '5']
        iletiler = [re.sub(r'\{(\d+)\}', lambda m: deger[int(m.group(1))], k) for k in i18n._KATALOG if re.search(r'\{\d\}', k) and not re.search(r'\{\d+,|[|\n]', k)]
        iletiler = [x for x in iletiler if x == x.strip() and i18n.desen_cevir(x) != x]
        assert len(iletiler) > 100
        for n in (20, 50):
            for bas in range(0, len(iletiler), n):
                satirlar = iletiler[bas:bas + n]
                assert i18n.desen_cevir('\n'.join(satirlar)).split('\n') == [i18n.desen_cevir(x) for x in satirlar]
    finally:
        i18n.dil_geri_al(jeton)
