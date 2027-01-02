"""Ortak anahtar tabanlı çeviri, Python sunucuları için (i18n.js ile aynı kurallar).

Kaynak: ysfdurak.com/araclar/i18n/i18n.py; projedeki kopyayı elle değiştirme, esitle.sh ile kopyala.

    from .i18n import __, veri, dil_ayarla, katalog_yukle   # veri = __v (sınıf içinde de güvenli)
    katalog_yukle('web/i18n-en.js')          # tarayıcıyla aynı katalog
    dil_ayarla('en')                          # istek başında (X-Dil başlığı ya da ?lang=en); contextvar, istek başına
    __('Kayıt bulunamadı.')                   # → "Record not found."
    __('{0} kayıt', [n])                      # → ICU çoğul: "{0, plural, one {# record} other {# records}}"
    veri(satir['konu'])                       # veri değeri: katalogda varsa çevrilir, yoksa olduğu gibi

Dil ayarlanmazsa Türkçe: metin yalnız biçimlendirilir.
"""
import contextvars
import json
import re

_DIL = contextvars.ContextVar('i18n_dil', default='tr')
_KATALOG = {}
_EKSIK = set()
_DESENLER = []
_COK_SATIRLAR = []   # içinde satır sonu olan iletilerin sabit sözleri
_KUME = {}   # (ilk harf, son harf) → o metne uyabilecek kalıplar, aynı sırayla
_ONBELLEK = {}
_HARF = 'A-Za-zÇĞİÖŞÜçğıöşü'


def katalog_yukle(yol):
    """i18n-en.js (window.I18N_EN = {...};) ya da düz JSON dosyasını yükler."""
    metin = open(yol, encoding='utf-8').read()
    _KATALOG.clear()
    _KATALOG.update(json.loads(metin[metin.index('{'):metin.rindex('}') + 1]))
    _DESENLER.clear()
    _ONBELLEK.clear()
    return _KATALOG


def dil_ayarla(dil):
    """İstek dilini ayarlar; dönen jeton dil_geri_al'a verilebilir."""
    return _DIL.set('en' if str(dil or '').lower().startswith('en') else 'tr')


def dil_geri_al(jeton):
    _DIL.reset(jeton)


def etkin_dil():
    return _DIL.get()


def i18n_eksik():
    return sorted(_EKSIK)


def _deger(v):
    if v is None:
        return ''
    if isinstance(v, float) and v.is_integer():
        v = int(v)
    s = str(v)
    if _DIL.get() != 'en':
        return s
    if re.fullmatch(r'-?\d+,\d{1,2}', s):
        return s.replace(',', '.')
    # Değer katalogda anahtar olarak varsa (örnek veri: konu adı, rol) çevrilir; Türkçe saklanmış metin desenle
    return desen_cevir(s) if isinstance(v, str) and not isinstance(v, _Cevrildi) else s


def _desen_kur():
    yerel = []
    for k in _KATALOG:
        if not re.search(r'\{\d+\}', k) or re.search(r'\{\d+,', k) or '|' in k:
            continue
        if not re.search(f'[{_HARF}]{{3,}}', re.sub(r'\{\d+\}', ' ', k)) or re.search(f'[{_HARF}]\\{{\\d+\\}}|\\{{\\d+\\}}[{_HARF}]', k):
            continue
        parcalar = re.split(r'(\{\d+\})', k)
        sira = [int(p[1:-1]) for p in parcalar if re.fullmatch(r'\{\d+\}', p)]
        duz = [p for p in parcalar if not re.fullmatch(r'\{\d+\}', p)]
        yerel.append((len(''.join(duz)), max(duz, key=len), sira, k, duz))
    yerel.sort(key=lambda d: -d[0])
    _KUME.clear()
    _COK_SATIRLAR[:] = ([(d[1], [p for p in d[4] if '\n' in p]) for d in yerel if '\n' in d[3]]
                        + [(k, [k]) for k in _KATALOG if '\n' in k and '{' not in k])
    _DESENLER[:] = yerel   # tek seferde: başka iş parçacığı yarım liste görmesin


def _adaylar(m):
    ks = (m[0], m[-1])
    k = _KUME.get(ks)
    if k is None:
        k = [d for d in _DESENLER if d[4][0][:1] in ('', ks[0]) and d[4][-1][-1:] in ('', ks[1])]
        if len(_KUME) < 2000:
            _KUME[ks] = k
    return k


_CUMLE_SONU = r'[.!?]\s+(?=[A-ZÇĞİÖŞÜ0-9“"\'(])'


def _ek_sil(v):
    m = re.fullmatch(r'(%?)(-?\d+(?:[.,]\d+)?)([\'’][a-zçğıöşü]+)?', v)
    return (m.group(2) + '%' if m.group(1) else m.group(2)) if m else v


# 2.000 harften uzun satırda kalıp aranmaz; bir satırın iç içe parçalarında en çok _EN_COK_IS arama yapılır, aşılırsa o satır
# çevrilmeden döner. Bütün metinde toplam _EN_COK_TOPLAM arama ve _EN_COK_SATIR satır: aşılınca kalan satırlar özgün kalır.
# Önbellek (çeviri, iş) tutar: sonuç önbelleğin doluluğuna bağlı olmaz; en çok 5.000 metin, 500.000 harf.
_EN_UZUN, _EN_COK_IS, _EN_COK, _EN_HARF = 2000, 50, 5000, 500_000
_EN_COK_TOPLAM, _EN_COK_SATIR = 1000, 200
_HARF_SAYISI = [0]


class _CokIs(Exception):
    pass


class _Cevrildi(str):
    """Çevrilmiş iç değer: _deger yeniden çevirmez."""


def _isle(is_, n):
    is_[0] += n
    if is_[0] > _EN_COK_IS:
        raise _CokIs


def _sakla(m, out, is_):
    _HARF_SAYISI[0] += len(m) + len(out)
    if len(_ONBELLEK) >= _EN_COK or _HARF_SAYISI[0] > _EN_HARF:
        _ONBELLEK.clear()
        _HARF_SAYISI[0] = len(m) + len(out)
    _ONBELLEK[m] = (out, is_)
    return out


def _otur(sabit, m):
    """Kalıbın metne ilk oturuşu (her değer en kısa) ya da None. Her sabit söz soldan bir kez aranır, geri izleme yoktur."""
    ust, bas, deg = len(m) - len(sabit[-1]), len(sabit[0]), []
    if ust <= bas or not m.startswith(sabit[0]) or not m.endswith(sabit[-1]):
        return None
    for s in sabit[1:-1]:
        j = m.find(s, bas + 1)
        if j < 0 or j + len(s) >= ust:
            return None
        deg.append(m[bas:j])
        bas = j + len(s)
    return deg + [m[bas:ust]]


def desen_cevir(metin):
    """Türkçe saklanmış metin (veritabanındaki otomasyon günlüğü, plan maddesi): katalogda aynısı ya da {0}'lı bir
    deseni varsa İngilizcesi; yoksa olduğu gibi (kullanıcının yazdığı metin). Tarayıcıdaki __d() ile aynı kurallar."""
    m, is_ = '' if metin is None else str(metin), [0]
    if _DIL.get() != 'en' or '\n' not in m:
        return _tek(m, is_)
    satirlar, toplam = _satirlar(m), 0
    for i, s in enumerate(satirlar[:_EN_COK_SATIR]):
        if toplam >= _EN_COK_TOPLAM:
            break
        govde = s if s in _KATALOG else s.strip()   # girinti ve satır başı imi çevrilmez, korunur
        is_[0], yer = 0, s.find(govde)
        satirlar[i] = s[:yer] + _tek(govde, is_) + s[yer + len(govde):]
        toplam += is_[0]
    return '\n'.join(satirlar)


def _tek(m, is_):
    try:
        return _cevir(m, is_)
    except _CokIs:
        return _sakla(m, m, _EN_COK_IS + 1)


def _satirlar(m):
    """Metni satırlara ayırır. Satır sonu katalogdaki bir iletinin içindeyse (iki satırlı ileti) orada bölünmez. En çok
    _EN_COK_SATIR satır ayrılır, kalanı tek parça durur."""
    if not _DESENLER:
        _desen_kur()
    bagli, out, bas = set(), [], 0
    for uzun, sozler in _COK_SATIRLAR:
        if uzun not in m:
            continue
        for soz in sozler:
            p = m.find(soz)
            while p >= 0 and len(bagli) < 1000:
                bagli.update(p + k for k, h in enumerate(soz) if h == '\n')
                p = m.find(soz, p + 1)
    n = m.find('\n')
    while n >= 0 and len(out) < _EN_COK_SATIR:
        if n not in bagli:
            out.append(m[bas:n])
            bas = n + 1
        n = m.find('\n', n + 1)
    return [*out, m[bas:]]


def _cevir(m, is_):
    if _DIL.get() != 'en' or not m:
        return m
    if m in _KATALOG:
        return _KATALOG[m]
    if len(m) > _EN_UZUN or not re.search(f'[{_HARF}]{{3,}}', m):
        return m
    onceki = _ONBELLEK.get(m)   # tek okuma: başka iş parçacığı o arada boşaltabilir
    if onceki is not None:
        _isle(is_, onceki[1])
        return onceki[0]
    once = is_[0]
    _isle(is_, 1)
    if not _DESENLER:
        _desen_kur()
    out = m
    for _, uzun, sira, k, sabit in _adaylar(m):
        if uzun not in m:
            continue
        r = _otur(sabit, m)
        if not r:
            continue
        args = [None] * (max(sira) + 1)
        for j, no in enumerate(sira):
            args[no] = _Cevrildi(_cevir(_ek_sil(r[j]), is_))
        out = bicimle(_KATALOG[k], args)
        break
    if out == m:   # sona eklenmiş sayısal ek ("… (3/8)") ya da baştaki ayırıcı ("· …"): gövde ayrıca denenir
        on = re.match(r'·\s+', m)
        on, ac = on.group() if on else '', m.rfind('(') if m.endswith(')') else -1
        sayisal = ac > len(on) and re.fullmatch(r'[\d/., %]+', m[ac + 1:-1]) and m[len(on):ac].strip()
        govde = m[len(on):ac].rstrip() if sayisal else m[len(on):]
        if govde != m and not govde[-1:].isspace():
            g = _cevir(govde, is_)
            if g != govde:
                out = on + g + m[len(on) + len(govde):]
    if out == m and re.search(r'\s(→|·)\s', m):   # ayırıcıyla birleşmiş parçalar: "Atandı → Kapalı"
        parca = re.split(r'(\s(?:→|·)\s)', m)
        yeni = ''.join(p if i % 2 else _cevir(p, is_) for i, p in enumerate(parca))
        if yeni != m:
            out = yeni
    if out == m and re.search(_CUMLE_SONU, m):   # art arda eklenmiş cümleler: her cümle ayrı (tarayıcıdaki __d ile aynı)
        cumle = re.split('(' + _CUMLE_SONU + ')', m)
        yeni = ''.join(_cevir(cumle[c] + (cumle[c + 1].strip() if c + 1 < len(cumle) else ''), is_)
                       + (' ' if c + 1 < len(cumle) else '') for c in range(0, len(cumle), 2))
        if yeni != m:
            out = yeni
    return _sakla(m, out, is_[0] - once)


def _sayi(v):
    try:
        return float(str(v).replace(',', '.'))
    except (TypeError, ValueError):
        return None


def _kapanis(m, i):
    d, j = 1, i + 1
    while j < len(m) and d:
        if m[j] == '{':
            d += 1
        elif m[j] == '}':
            d -= 1
        j += 1
    return j


def bicimle(m, a=None):
    """ICU alt kümesi: {0}, {ad}, {0, plural, one {# x} other {# xs}}, {0, select, a {…} other {…}}; '#' = sayı."""
    a = a if a is not None else []
    al = (lambda k: a.get(k)) if isinstance(a, dict) else (lambda k: a[int(k)] if k.isdigit() and int(k) < len(a) else None)
    var = (lambda k: k in a) if isinstance(a, dict) else (lambda k: k.isdigit() and int(k) < len(a))
    out, i = [], 0
    while i < len(m):
        c = m[i]
        if c != '{':
            out.append(c)
            i += 1
            continue
        j = _kapanis(m, i)
        ic = m[i + 1:j - 1]
        if ',' not in ic:
            ad = ic.strip()
            out.append(_deger(al(ad)) if var(ad) else '{' + ic + '}')
        else:
            ad, geri = ic.split(',', 1)
            tur, secenekler = (geri.split(',', 1) + [''])[:2]
            tur, v, secim, k = tur.strip(), al(ad.strip()), {}, 0
            while k < len(secenekler):
                bas = secenekler.find('{', k)
                if bas < 0:
                    break
                e = _kapanis(secenekler, bas)
                secim[secenekler[k:bas].strip()] = secenekler[bas + 1:e - 1]
                k = e
            if tur == 'plural':
                n = _sayi(v)
                kat = 'one' if n is not None and n == 1 and _DIL.get() == 'en' and '.' not in _deger(v) else ('one' if n == 1 and _DIL.get() != 'en' else 'other')
                anahtar = '=' + _deger(v)
                parca = secim.get(anahtar, secim.get(kat, secim.get('other', '')))
                out.append(bicimle(parca, a).replace('#', _deger(v)))
            else:
                out.append(bicimle(secim.get(str(v), secim.get('other', '')), a))
        i = j
    return ''.join(out)


def __(metin, a=None):
    """Metni çevirir; Türkçede yalnız biçimlendirir. Katalogda olmayan metin Türkçe kalır ve eksik listesine düşer."""
    if metin is None:
        return ''
    m = str(metin)
    if _DIL.get() == 'en':
        if m in _KATALOG:
            m = _KATALOG[m]
        elif re.search(r'[A-Za-zÇĞİÖŞÜçğıöşü]', m):
            if len(m) <= _EN_UZUN and len(_EKSIK) < _EN_COK:
                _EKSIK.add(m)
    return bicimle(m, a) if a is not None else m


def __c(baglam, metin, a=None):
    """Bağlamlı metin: katalog anahtarı "bağlam|Metin"."""
    if _DIL.get() == 'en' and baglam + '|' + metin in _KATALOG:
        return bicimle(_KATALOG[baglam + '|' + metin], a)
    return __(metin, a)


def __v(deger):
    """Veri değeri: katalogda varsa çevrilir, yoksa olduğu gibi (eksik sayılmaz)."""
    if deger is None:
        return ''
    m = str(deger)
    return _KATALOG.get(m, m) if _DIL.get() == 'en' else m


# Sınıf gövdesinde "__v"/"__c" adları Python'da ad karıştırmaya (name mangling: _Sinif__v) uğrar.
# Python kodunda bu yüzden veri() ve baglamli() kullanılır; "__" karışmaz (iki yanı da çift alt çizgi).
veri = __v
baglamli = __c
