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
    return desen_cevir(s) if isinstance(v, str) else s


def _desen_kur():
    for k in _KATALOG:
        if not re.search(r'\{\d+\}', k) or re.search(r'\{\d+,', k) or '|' in k:
            continue
        if not re.search(f'[{_HARF}]{{3,}}', re.sub(r'\{\d+\}', ' ', k)) or re.search(f'[{_HARF}]\\{{\\d+\\}}|\\{{\\d+\\}}[{_HARF}]', k):
            continue
        parcalar = re.split(r'(\{\d+\})', k)
        sira = [int(p[1:-1]) for p in parcalar if re.fullmatch(r'\{\d+\}', p)]
        desen = ''.join('([\\s\\S]+?)' if re.fullmatch(r'\{\d+\}', p) else re.escape(p) for p in parcalar)
        duz = [p for p in parcalar if not re.fullmatch(r'\{\d+\}', p)]
        _DESENLER.append((len(''.join(duz)), max(duz, key=len), re.compile('^' + desen + '$'), sira, k))
    _DESENLER.sort(key=lambda d: -d[0])


_CUMLE_SONU = r'[.!?]\s+(?=[A-ZÇĞİÖŞÜ0-9“"\'(])'


def _ek_sil(v):
    m = re.fullmatch(r'(%?)(-?\d+(?:[.,]\d+)?)([\'’][a-zçğıöşü]+)?', v)
    return (m.group(2) + '%' if m.group(1) else m.group(2)) if m else v


def desen_cevir(metin):
    """Türkçe saklanmış metin (veritabanındaki otomasyon günlüğü, plan maddesi): katalogda aynısı ya da {0}'lı bir
    deseni varsa İngilizcesi; yoksa olduğu gibi (kullanıcının yazdığı metin). Tarayıcıdaki __d() ile aynı kurallar."""
    if metin is None:
        return ''
    m = str(metin)
    if _DIL.get() != 'en' or not m:
        return m
    if m in _KATALOG:
        return _KATALOG[m]
    if not re.search(f'[{_HARF}]{{3,}}', m) or len(m) > 2000:
        return m
    if m in _ONBELLEK:
        return _ONBELLEK[m]
    if not _DESENLER:
        _desen_kur()
    out = m
    for _, uzun, desen, sira, k in _DESENLER:
        if uzun and uzun not in m:
            continue
        r = desen.match(m)
        if not r:
            continue
        args = [None] * (max(sira) + 1)
        for j, no in enumerate(sira):
            args[no] = desen_cevir(_ek_sil(r.group(j + 1)))
        out = bicimle(_KATALOG[k], args)
        break
    if out == m:   # sona eklenmiş sayısal ek ("… (3/8)") ya da baştaki ayırıcı ("· …"): gövde ayrıca denenir
        ek = re.fullmatch(r'(·\s+)?([\s\S]*?\S)(\s*\([\d/., %]+\))?', m)
        if ek and (ek.group(1) or ek.group(3)) and ek.group(2) != m:
            g = desen_cevir(ek.group(2))
            if g != ek.group(2):
                out = (ek.group(1) or '') + g + (ek.group(3) or '')
    if out == m and re.search(r'\s(→|·)\s', m):   # ayırıcıyla birleşmiş parçalar: "Atandı → Kapalı"
        parca = re.split(r'(\s(?:→|·)\s)', m)
        yeni = ''.join(p if i % 2 else desen_cevir(p) for i, p in enumerate(parca))
        if yeni != m:
            out = yeni
    if out == m and re.search(_CUMLE_SONU, m):   # art arda eklenmiş cümleler: her cümle ayrı (tarayıcıdaki __d ile aynı)
        cumle = re.split('(' + _CUMLE_SONU + ')', m)
        yeni = ''.join(desen_cevir(cumle[c] + (cumle[c + 1].strip() if c + 1 < len(cumle) else ''))
                       + (' ' if c + 1 < len(cumle) else '') for c in range(0, len(cumle), 2))
        if yeni != m:
            out = yeni
    if len(_ONBELLEK) > 5000:
        _ONBELLEK.clear()
    _ONBELLEK[m] = out
    return out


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
