#!/usr/bin/env python3
"""Anahtar tabanlı çeviri denetimi (Aralık 2026). Kaynak: ysfdurak.com/araclar/i18n — projelerdeki kopyayı elle değiştirme.

Denetler:
  1. Koddaki her __('…') / __a('…') / __c('bağlam', '…') iletisinin İngilizce katalogda karşılığı var.
  2. Yer tutucular aynı: Türkçe iletideki {0}, {1} İngilizce iletide de var (ICU çoğul içinde de olabilir); süslüler dengeli.
  3. İngilizce iletide Türkçe harf kalmamış (çevrilmeden kopyalanmış).
  4. __() dışında kalmış arayüz metni yok (JS dizesi ve statik HTML; HTML'de data-i18n / data-i18n-attr gerekir).
  5. Katalogda kullanılmayan ileti (yalnız uyarı).
Ayar: i18n.json {"kaynaklar": [...], "html": [...], "css": [...], "katalog": "...", "dokunma": [...], "dokunma_desen": [...]}
Kullanım: python3 tools/i18n/i18n_kontrol.py [--iskelet | --temizle]
  --iskelet: eksikleri {"ileti": ""} JSON olarak yazar; --temizle: kullanılmayan iletileri katalogdan siler
"""
import glob
import html as _html
import json
import os
import re
import sys

TR = re.compile(r'[çğıöşüÇĞİÖŞÜ]')
HARF = re.compile(r'[A-Za-zÇĞİÖŞÜçğıöşü]')
KOD = re.compile(r'=>|;(?! |$)|[{}]|^[.#\[]|^/|://|^\w+\(|\$\{|^--|^[a-z]+[A-Z]\w*$|\.(js|css|json|html|png|svg|py|csv)$|^[\w-]+:\{\d+\}|\w/\{\d+\}|\$\{\d+\}\$')

# CSS sınıf listesi ('cip cip-acik', 'rozet risk-{0}') ve SQL
SINIF = re.compile(r'[a-z0-9{}_]+(?:-[a-z0-9{}_-]+)?(?: [a-z0-9{}_]+(?:-[a-z0-9{}_-]+)?)*')
SQL = re.compile(r'\b(CREATE|SELECT|INSERT|UPDATE|DELETE FROM|NOT NULL|INTEGER|PRIMARY KEY|PRAGMA|ORDER BY|GROUP BY|LEFT JOIN)\b|^\s*(AND|OR|WHERE) [\w.]+ ?(=|<|>|IN\b|IS\b|LIKE\b)')


def yorumsuz_js(t):
    """Yorumları atar, dizeleri dokunmadan bırakır. Dönüş: [(tür, içerik)] tür: ' " ` """
    cikti, i, n = [], 0, len(t)
    while i < n:
        c = t[i]
        if c == '/' and t[i + 1:i + 2] == '/':
            i = t.find('\n', i)
            i = n if i < 0 else i
        elif c == '/' and t[i + 1:i + 2] == '*':
            j = t.find('*/', i + 2)
            i = n if j < 0 else j + 2
        elif c in '\'"`':
            j, parca, derinlik, ic = i + 1, [], 0, []
            while j < n:
                d = t[j]
                if d == '\\':
                    parca.append(t[j:j + 2]); j += 2; continue
                if c == '`' and d == '$' and t[j + 1:j + 2] == '{':
                    # ${ ... } iç ifadesini {n} yer tutucuya çevir
                    k, derinlik = j + 2, 1
                    while k < n and derinlik:
                        derinlik += {'{': 1, '}': -1}.get(t[k], 0); k += 1
                    ic.extend(yorumsuz_js(t[j + 2:k - 1]))  # iç içe şablondaki dizeler de arayüz metni olabilir
                    parca.append('\x00'); j = k; continue
                if d == c or (d == '\n' and c != '`'):
                    break
                parca.append(d); j += 1
            cikti.append((c, ''.join(parca)))
            cikti.extend(ic)
            i = j + 1
        elif c == '/' and re.search(r'[(,=:!&|?{};\[]\s*$', t[max(0, i - 20):i]):
            # düzenli ifade değişmezi: atla
            j = i + 1
            while j < n and t[j] != '/' and t[j] != '\n':
                j += 2 if t[j] == '\\' else 1
            i = j + 1
        else:
            i += 1
    return cikti


def coz(s):
    return (s.replace("\\'", "'").replace('\\"', '"').replace('\\n', '\n').replace('\\`', '`')
            .replace('\\u00a0', ' '))


ETIKET = re.compile(r'<[a-zA-Z/!]')
NITELIK_JS = re.compile(r'\b(?:title|placeholder|aria-label|alt|data-ipucu)="([^"]+)"')


def html_parcalari(s):
    """JS dizesindeki görünen metin parçaları. '+' ile kurulan HTML'de etiket iki dizeye bölünür
    ('<input title="X" value="' + v + '">Metin'): tam etiketler, sondaki yarım etiket başı ve baştaki yarım
    etiket kuyruğu atılır; title/placeholder/aria-label değerleri ayrıca döner. Etiket izi olmayan dize olduğu gibi kalır."""
    bas = re.match(r'^([^<>]*)>', s)
    kuyruk = bool(bas) and ('"' in bas.group(1) or '=' in bas.group(1) or not bas.group(1).strip())
    if not ETIKET.search(s) and not kuyruk or SQL.search(s):
        return [s]  # SQL'deki < ve > karşılaştırmadır, etiket değil
    parcalar = NITELIK_JS.findall(s)
    if kuyruk:
        s = s[bas.end():]
    s = re.sub(r'<[a-zA-Z/!][^<>]*$', '', re.sub(r'<[a-zA-Z/!][^<>]*>', '\n', s))
    return parcalar + [s]


def metinler_js(t):
    for tur, ham in yorumsuz_js(t):
        s = coz(ham)
        n = [0]

        def yer(_):
            n[0] += 1
            return '{%d}' % (n[0] - 1)
        s = re.sub('\x00', yer, s)
        for parca in html_parcalari(s):
            for satir in parca.split('\n'):
                # ekranda " · " ve ", " ile birleşen parça: çevirmen ayırıcıyı kendisi böler
                yield re.sub(r'^(?:·\s*|,\s+)', '', satir.strip()).strip()


def arayuz_metni(s, ayar):
    # Bütün kelimeleri projenin CSS'inde sınıf olan dize sınıf listesidir ('dugme kucuk ikincil')
    def sinif_mi(k):
        return k in ayar['_siniflar'] or (re.fullmatch(r'[\w-]+-\{\d+\}', k) and any(c.startswith(k[:k.rindex('{')]) for c in ayar['_siniflar']))
    if ayar.get('_siniflar') and all(sinif_mi(k) for k in s.split() if not re.fullmatch(r'\{\d+\}', k)):
        return False
    if not s or not HARF.search(s) or len(s) < 2:
        return False
    if re.match(r'[MmLlHhVvCcQqAaZz]\s?(\{\d+\}|-?\d)', s) and not re.search(r'[a-z]{3,}', s):   # SVG yolu: 'M{0} {1} V{2}'
        return False
    # Boşluksuz, Türkçe harfsiz ve /, ?, =, & içeren: adres ya da sorgu; yer tutucu dışında 3 harfli kelime yoksa ek/kod parçası
    if not TR.search(s) and ' ' not in s and re.search(r'[/?=&]', re.sub(r'\{\d+\}', '', s)):
        return False
    if re.search(r'\{\d+\}', s) and not TR.search(s) and not re.search(r'[A-Za-z]{3,}', re.sub(r'\{\d+\}', ' ', s)):
        return False
    if s in ayar.get('dokunma', []) or any(re.search(d, s) for d in ayar.get('dokunma_desen', [])):
        return False
    if SQL.search(s):
        return False
    # Türkçe harfli ve en az üç kelimelik metin koddan gelmez (";" ya da "." ile başlasa da arayüz metnidir)
    if TR.search(s) and len(re.findall(r'[A-Za-zÇĞİÖŞÜçğıöşü]{2,}', s)) >= 3:
        return True
    if ' ' not in s and ('/' in s or ':' in s or '$' in s) and not TR.search(s):
        return False  # yol, anahtar ya da biçim dizesi: api/{0}, pin:{0} ("Başlangıç/bitiş", "Amaç:" metindir)
    if KOD.search(re.sub(r'\{\d+\}', '0', s)):
        return False
    if re.fullmatch(r'(?:Türkçe|English)(?: \(beta\))?', s):
        return False  # dil düğmesinin etiketleri bilerek iki dilde
    if SINIF.fullmatch(s) and not TR.search(s) and ' ' not in s.strip('{}0123456789') or SINIF.fullmatch(s) and '-' in s or SQL.search(s) or s in ('use strict', 'use client'):
        return False
    if TR.search(s):
        return True
    if re.search(r'\{\d+\}', s) and re.search(r'(?:^|[\s·])[a-z]{3,}\b', s):
        return True  # yer tutuculu kısa parça: " · sonraki {0}"
    kelime = re.findall(r'[A-Za-z]+', s)
    if len(kelime) >= 2 and re.search(r'[A-Za-z] [A-Za-z]', s):
        return True
    # Noktalama ile ayrılmış iki kelime: "Aktif / pasif", "Kontrol (dk/palet)", "Etiket — koridorlar"
    # (MIME türü, "; Secure" gibi çerez eki ve iki yanı büyük harf kısaltma olan ürün adı sayılmaz)
    if (re.search(r'[A-Za-z]*[a-z]{2,}[ ]?[/—–(][ ]?[A-Za-z]*[a-z]{2,}', s) and ' ' in s
            and not re.match(r'[a-z]+/[\w.+-]+;', s) and not s.startswith(';')):
        return True
    # Sonu "…" ya da ":" olan tek kelime: "Kaydediliyor…"
    if re.fullmatch(r'[^\w\s;]?\s?[A-Z][a-z]{2,}(?:…|:)?', s):
        return True
    # Türkçe harfsiz tek kelime: büyük harfle başlayan, yalnız harf ("Kaydet", "Sil")
    return bool(re.fullmatch(r'[A-Z][a-z]{2,}', s))


def numarasiz(s):
    """Yer tutucular {0}'dan yeniden numaralanır: '{5} kart yazma saati' ile '{0} kart yazma saati' aynı anahtardır
    (şablon dizesinden kesilen parçanın numarası şablondaki sırasıdır, çalışma zamanı desen eşleştirmesi numaraya bakmaz)."""
    sira = {}
    return re.sub(r'\{(\d+)\}', lambda m: '{%d}' % sira.setdefault(m.group(1), len(sira)), s)



CAGRI = re.compile(r"""\b(__[an]?|__c)\(\s*(?:('(?:[^'\\\n]|\\.)*'|"(?:[^"\\\n]|\\.)*")\s*,\s*)?('(?:[^'\\\n]|\\.)*'|"(?:[^"\\\n]|\\.)*")""")
KOD_PARCASI = re.compile(r'[\w-]+="|="|\{\d+\}px|\dpx\b|^bold |^italic ')
BIRIM = re.compile(r'(?:^|[\s\d}/(])(?:sn|dk|sa|adet|gün)(?:$|[\s/).,·])')


DIZE = r"""('(?:[^'\\\n]|\\.)*'|"(?:[^"\\\n]|\\.)*")"""
METIN_DEGIL = [
    re.compile(r'([{,]\s*)' + DIZE + r'(\s*:)'),                                   # nesne anahtarı: { 'içe aktarım': 'imported' }
    re.compile(r'(===?|!==?)(\s*)' + DIZE),                                         # karşılaştırma: x === 'Taslak'
    re.compile(DIZE + r'(\s*)(===?|!==?)'),
    re.compile(r'(\bcase\s+)' + DIZE),
    re.compile(r'(\.value\s*=\s*)' + DIZE),
    re.compile(r"(\b(?:log|console\.\w+|\.gonder)\((?:\s*'[\w-]*',)?\s*)(`(?:[^`\\]|\\.)*`)"),
    re.compile(r"(\b(?:log|console\.\w+|\.gonder)\((?:\s*'[\w-]*',)?\s*)" + DIZE),   # günlük ve yönetici bildirimi: log('…'), bildirim.gonder('tür', '…')
    re.compile(r'''(\b(?:class|className|id|href|src|type|role|for|name|style|rel|target|lang|value)['"]?\s*:\s*)''' + DIZE),   # { class: 'rozet' }
    re.compile(r'(\.(?:indexOf|includes|startsWith|endsWith|split|replace|replaceAll|getAttribute|setItem|getItem|querySelector(?:All)?|closest|matches|getElementById|toggle|contains|add|remove)\(\s*)' + DIZE),
]


def metin_disi_sil(t):
    """Kod dönüştürücünün bilerek dokunmadığı bağlamlardaki dizeler (anahtar, karşılaştırma, console) denetime girmez"""
    t = re.sub(r'\bconsole\.\w+\((?:[^()]|\([^()]*\))*\)', 'null', t)
    for r in METIN_DEGIL:
        t = r.sub(lambda m: ''.join("''" if g and g[:1] in '\'"`' and g[-1:] == g[:1] and len(g) >= 2 else (g or '') for g in m.groups()), t)
    return t


def iletiler_js(t):
    """(ileti, bağlam) listesi ve __ argümanları silinmiş kaynak"""
    out = []
    def degis(m):
        ad, bag, msg = m.group(1), m.group(2), m.group(3)
        if ad == '__c':
            if not bag:
                return m.group(0)
            out.append((coz(msg[1:-1]), coz(bag[1:-1])))
        elif bag is None:
            out.append((coz(msg[1:-1]), None))
        else:
            return m.group(0)
        return m.group(0)[:m.start(3) - m.start(0)] + "''"
    kalan = CAGRI.sub(degis, t)
    return out, kalan


def yer_tutucular(s):
    """Üst düzey ICU yer tutucu adları: {0}, {ad}, {0, plural, …}"""
    adlar, i = set(), 0
    while i < len(s):
        if s[i] == '{':
            d, j = 1, i + 1
            while j < len(s) and d:
                d += {'{': 1, '}': -1}.get(s[j], 0); j += 1
            if d:
                return None   # dengesiz
            adlar.add(s[i + 1:j - 1].split(',')[0].strip())
            i = j
        elif s[i] == '}':
            return None
        else:
            i += 1
    return adlar


def katalog_oku(yol):
    if not os.path.exists(yol):
        return {}
    t = open(yol, encoding='utf-8').read()
    return json.loads(t[t.index('{'):t.rindex('}') + 1])


HARF_TR = 'A-Za-zÇĞİÖŞÜçğıöşü'
BOLUNMUS = re.compile(r"__\((?:'[^']*'|\"[^\"]*\")[^)]*\)\s*\+\s*'\s*(?:</?(?:b|i|strong|em|code|kbd|u|mark|small)>\s*)+'\s*\+\s*__\(")


def hucre_metni(t, ayar):
    """İki etiket arasındaki kısa metin ('<th>Ad</th>', '<b>Kat:</b>'): kısaltma ve birim değilse arayüz metnidir (donustur.mjs hucreMetni ile aynı)."""
    if not re.fullmatch(f'[{HARF_TR}][{HARF_TR} .,:*()/-]*', t) or not re.search(f'[{HARF_TR}]{{2,}}', t):
        return False
    if t in ayar.get('dokunma', []) or any(re.search(d, t) for d in ayar['dokunma_desen']):
        return False
    if re.fullmatch(r'[A-Z0-9 .:*()/-]+', t) or (re.fullmatch(r'[\w.-]+', t) and re.search(r'[.-]\w', t)):
        return False
    if re.fullmatch(r'(?:kg|g|m|cm|mm|km|L|ml|px|sn|dk|sa|m²|m³)\b[ .:*]*', t):
        return False
    return True


def sarili_ileti(msg, ayar):
    """__() ile sarılmış ileti çevrilmek için işaretlenmiştir: kısa ya da tek kelime olsa da ("Yok.") katalogda olmalı.
    Yalnız harfsiz (yer tutucu, sayı, simge) ve dokunulmaz (özel ad) iletiler muaf. Hata defteri: "Sarılmış tek kelime
    katalogda yoktu, denetim 'tam' dedi"."""
    yalin = re.sub(r'\{[^{}]*\}', ' ', msg).strip()
    return bool(re.search(rf'[{HARF_TR}]{{2,}}', yalin)) and yalin not in ayar.get('dokunma', [])


def tara(kok='.'):
    ayar = json.load(open(os.path.join(kok, 'i18n.json'), encoding='utf-8'))
    ayar['dokunma_desen'] = ayar.get('dokunma_desen', [])
    ayar['_siniflar'] = set()
    for desen in ayar.get('css', []):
        for css in glob.glob(os.path.join(kok, desen)):
            ayar['_siniflar'] |= set(re.findall(r'\.([a-zA-Z][\w-]*)', open(css, encoding='utf-8').read()))
    kat = katalog_oku(os.path.join(kok, ayar['katalog']))
    kullanilan, sorun = set(), {'eksik': {}, 'yer_tutucu': [], 'turkce': [], 'kalan': {}, 'html': {}, 'bolunmus': {}, 'veri': {}}
    for desen in ayar['kaynaklar']:
        for yol in sorted(glob.glob(os.path.join(kok, desen))):
            ad = os.path.relpath(yol, kok)
            kaynak = open(yol, encoding='utf-8').read()
            for m in BOLUNMUS.finditer(kaynak):
                sorun['bolunmus'].setdefault(m.group(0), f'{ad}:{kaynak.count(chr(10), 0, m.start()) + 1}')
            ilet, kalan = iletiler_js(kaynak)
            kalan = metin_disi_sil(kalan)
            for msg, bag in ilet:
                anahtar = bag + '|' + msg if bag else msg
                kullanilan.add(anahtar)
                if anahtar not in kat and not (bag and msg in kat):
                    if sarili_ileti(msg, ayar) or arayuz_metni(msg, ayar) or BIRIM.search(msg):
                        sorun['eksik'].setdefault(anahtar, ad)
            for s in metinler_js(kalan):
                adres = s and not TR.search(s) and ' ' not in s and re.search(r'[/?=&]', s)
                adres = adres or (s and re.match(r'[MmLlHhVvCcQqAaZz]\s?(\{\d+\}|-?\d)', s) and not re.search(r'[a-z]{3,}', s))   # SVG yolu
                if s and not adres and not SQL.search(s) and not KOD_PARCASI.search(s) and (arayuz_metni(s, ayar) or arayuz_metni(re.sub(r'\s+', ' ', re.sub(r'\{\d+\}', ' ', s)).strip(), ayar)
                                                       or (BIRIM.search(s) and re.search(r'\d|\{\d+\}', s))):
                    sorun['kalan'].setdefault(s, ad)
            # '</th><th>Ad</th><th>': etiketler arasındaki tek kelime de arayüz metnidir
            for _tur, ham in yorumsuz_js(kalan):
                for h in re.findall(r'>([^<>\x00]+)<', coz(ham)):
                    if hucre_metni(h.strip(), ayar):
                        sorun['kalan'].setdefault(h.strip(), ad)
    # Python sunucu kaynakları: ileti listesi aynı düzenli ifadeyle; sarılmamış metin donustur_py ile (AST)
    py = [y for d in ayar.get('py_kaynaklar', []) for y in sorted(glob.glob(os.path.join(kok, d)))]
    if py:
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import donustur_py
        ayar['_kimlik'] = donustur_py.kimlik_dizeleri(kok, ayar)
        for yol in py:
            ad = os.path.relpath(yol, kok)
            kaynak = open(yol, encoding='utf-8').read()
            for m in CAGRI.finditer(kaynak):
                bag, msg = (coz(m.group(2)[1:-1]) if m.group(2) else ''), coz(m.group(3)[1:-1])
                if m.group(1) == '__c' and not m.group(2):
                    continue
                anahtar = bag + '|' + msg if bag else msg
                kullanilan.add(anahtar)
                if anahtar not in kat and (sarili_ileti(msg, ayar) or arayuz_metni(msg, ayar) or BIRIM.search(msg)):
                    sorun['eksik'].setdefault(anahtar, ad)
            liste, veri = donustur_py.sarilmamis(yol, ayar)
            for msg, satir in liste:
                sorun['kalan'].setdefault(msg, f'{ad}:{satir}')
            for msg in veri:   # modül düzeyi sabit: veri değeri gibi
                kullanilan.add(msg)
                if msg not in kat:
                    sorun['veri'].setdefault(msg, ad)
    # Veri değerleri (örnek veri, modül düzeyi sabit): katalogda karşılığı olmalı; kullanılmış sayılır (--temizle silmez)
    for d in ayar.get('veri_kaynaklar', []):
        for yol in glob.glob(os.path.join(kok, d)):
            sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
            import donustur_py
            for msg in donustur_py.veri_topla(yol, ayar, kok):
                if '{' in msg:
                    continue
                kullanilan.add(msg)
                if msg not in kat and not any(re.search(d, msg) for d in ayar['dokunma_desen']):
                    sorun['veri'].setdefault(msg, os.path.relpath(yol, kok))
    # Başka servisten gelen veri (i18n.json "harici_json": ör. Arıza Defteri ana verisinin gömülü kopyası) ve başka
    # servisin ürettiği sabit cümleler ("harici_metin"): ekranda __d() ile çevrilir; katalogda karşılığı olmalı
    alanlar = set(ayar.get('harici_json_alanlar', []))   # verilirse yalnız bu anahtarların değerleri (ör. senaryonun alan, sektör adı)

    def json_dizeleri(x, anahtar=None):
        if isinstance(x, str):
            if not alanlar or anahtar in alanlar:
                yield x
        elif isinstance(x, dict):
            for k, v in x.items():
                yield from json_dizeleri(v, k)
        elif isinstance(x, list):
            for v in x:
                yield from json_dizeleri(v, anahtar)
    harici = list(ayar.get('harici_metin', []))
    for desen in ayar.get('harici_json', []):
        for yol in glob.glob(os.path.join(kok, desen)):
            harici += [x.strip() for x in json_dizeleri(json.load(open(yol, encoding='utf-8'))) if arayuz_metni(x.strip(), ayar)]
    for msg in harici:
        kullanilan.add(msg)
        if msg not in kat and not any(re.search(d, msg) for d in ayar['dokunma_desen']):
            sorun['veri'].setdefault(msg, 'harici')
    for desen in ayar.get('html', []):
        for yol in sorted(glob.glob(os.path.join(kok, desen))):
            ad = os.path.relpath(yol, kok)
            h = open(yol, encoding='utf-8').read()
            h = re.sub(r'<!--.*?-->|<script\b.*?</script>|<style\b.*?</style>', '', h, flags=re.S | re.I)
            for m in re.finditer(r'<title>(.*?)</title>', h, re.S):
                t = m.group(1).strip(); kullanilan.add(t)
                if t not in kat and arayuz_metni(t, ayar): sorun['eksik'].setdefault(t, ad)
            h = re.sub(r'<title>.*?</title>', '', h, flags=re.S)
            jeton = re.findall(r'<[^>]+>|[^<]+', h)
            for k, j in enumerate(jeton):
                if j.startswith('<'):
                    isaretli = (re.search(r'data-i18n-attr="([^"]*)"', j) or [None, ''])[1].split()
                    for m in re.finditer(r'\s(title|placeholder|aria-label|alt)="([^"]+)"', j):
                        v = _html.unescape(m.group(2).strip())   # tarayıcı getAttribute çözülmüş değeri verir
                        if arayuz_metni(v, ayar):
                            if m.group(1) not in isaretli: sorun['html'].setdefault(v, ad)
                            else:
                                kullanilan.add(v)
                                if v not in kat: sorun['eksik'].setdefault(v, ad)
                    continue
                t = _html.unescape(re.sub(r'\s+', ' ', j).strip())   # textContent: &amp; → &
                if not t or not arayuz_metni(t, ayar):
                    continue
                if k and re.search(r'\sdata-i18n[\s>]', jeton[k - 1]):
                    kullanilan.add(t)
                    if t not in kat: sorun['eksik'].setdefault(t, ad)
                else:
                    sorun['html'].setdefault(t, ad)
    for anahtar in kullanilan:
        if anahtar in kat:
            tr, en = anahtar.split('|', 1)[-1], kat[anahtar]
            a, b = yer_tutucular(tr.replace("'{'", '').replace("'}'", '')), yer_tutucular(en)
            if b is None or (a is not None and a != b):
                sorun['yer_tutucu'].append((anahtar, en))
            # turkce_izin: İngilizcede de Türkçe kalan özel adlar ("İzmir", "Yıldız Ev & Yaşam", içe aktarılan sütun adı)
            temiz = re.sub(r'\{[^{}]*\}', '', en)
            for kelime in sorted(ayar.get('turkce_izin', []), key=len, reverse=True):
                temiz = temiz.replace(kelime, '')
            if TR.search(temiz):
                sorun['turkce'].append((anahtar, en))
    sorun['kullanilmayan'] = sorted(set(kat) - kullanilan)
    return sorun


def main():
    s = tara()
    if '--temizle' in sys.argv:
        yol = os.path.join('.', json.load(open('i18n.json', encoding='utf-8'))['katalog'])
        metin = open(yol, encoding='utf-8').read()
        kat = json.loads(metin[metin.index('{'):metin.rindex('}') + 1])
        for k in s['kullanilmayan']:
            kat.pop(k, None)
        open(yol, 'w', encoding='utf-8').write(metin[:metin.index('{')] + json.dumps(dict(sorted(kat.items())), ensure_ascii=False, indent=1) + ';\n')
        print(f'Silinen kullanılmayan ileti: {len(s["kullanilmayan"])}')
        return
    if '--iskelet' in sys.argv:
        print(json.dumps({k: '' for k in s['eksik']}, ensure_ascii=False, indent=1))
        return
    hata = 0
    for baslik, anahtar in [('Katalogda karşılığı olmayan ileti', 'eksik'), ('__() dışında kalmış arayüz metni', 'kalan'),
                            ('Statik HTML: data-i18n / data-i18n-attr eksik', 'html'),
                            ('Vurgu etiketiyle bölünmüş cümle (tek iletide birleştirin: araclar/i18n/birlestir.mjs)', 'bolunmus'),
                            ('Veri değerinin (örnek veri, modül sabiti) katalogda karşılığı yok', 'veri')]:
        if s[anahtar]:
            hata += 1
            print(f'{baslik}: {len(s[anahtar])}')
            for m, d in list(s[anahtar].items())[:40]:
                print(f'  {d}: {m[:110]}')
    if s['yer_tutucu']:
        hata += 1
        print(f'Yer tutucu uyuşmuyor ya da süslüler dengesiz: {len(s["yer_tutucu"])}')
        for a, b in s['yer_tutucu'][:20]:
            print(f'  {a[:60]} → {b[:60]}')
    if s['turkce']:
        hata += 1
        print(f'İngilizce iletide Türkçe harf: {len(s["turkce"])}')
        for a, b in s['turkce'][:20]:
            print(f'  {a[:60]} → {b[:60]}')
    if s['kullanilmayan']:
        print(f'Uyarı: katalogda kullanılmayan ileti {len(s["kullanilmayan"])} (silinebilir)')
    if hata:
        sys.exit(1)
    print('Çeviri tam: koddaki her ileti katalogda, yer tutucular uyumlu, __() dışında arayüz metni yok.')


if __name__ == '__main__':
    main()
