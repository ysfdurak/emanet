#!/usr/bin/env python3
"""Tek seferlik geçiş aracı (Aralık 2026): Python sunucu kodundaki arayüz metinlerini __() çağrısına dönüştürür.

    python3 araclar/i18n/donustur_py.py <proje> [--dene]

Proje ayarı <proje>/i18n.json:
    "py_kaynaklar": ["emanet/*.py"]        işlevlerin içindeki metin __() ile sarılır
    "py_ice_aktar": "from .i18n import __"  sarılan dosyaya eklenecek satır
    "veri_kaynaklar": ["emanet/katalog.py"] örnek veri: sarılmaz; arayüz metni gibi duran değerleri .i18n-veri.json'a yazar
                                             (katalogda karşılığı olur, ekrana basılırken __v()/veri() ile çevrilir)

Ne yapar:
  f"Son {n} günde {k} çözüm"        → __('Son {0} günde {1} çözüm', [n, k])
  'Toplam ' + str(n) + ' kayıt'     → __('Toplam {0} kayıt', [str(n)])
  'Kayıt bulunamadı.'               → __('Kayıt bulunamadı.')
  '{} kayıt'.format(n)              → __('{0} kayıt', [n])
Dokunmaz: belge dizesi, sözlük anahtarı, karşılaştırma, köşeli parantez içi, SQL, günlük (logging), dize yöntemlerinin
argümanı (startswith, split, get…). Modül ve sınıf düzeyindeki sabit metin içe aktarılırken bir kez hesaplanır (o an
istek dili yok): sarılmaz, veri değeri olarak .i18n-veri.json'a yazılır; ekrana basılırken __v()/veri() çevirir.
Sonra: node araclar/i18n/donustur.mjs <proje> (katalog, .i18n-veri.json dahil).
"""
import ast
import glob
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import i18n_kontrol as K  # noqa: E402  (arayüz metni sezgisi tek yerde)

HARIC_YONTEM = {'get', 'setdefault', 'pop', 'startswith', 'endswith', 'split', 'rsplit', 'replace', 'strip', 'lstrip', 'rstrip',
                'join', 'execute', 'executemany', 'executescript', 'encode', 'decode', 'compile', 'match', 'search', 'sub', 'fullmatch',
                'findall', 'finditer', 'getenv', 'info', 'debug', 'warning', 'error', 'exception', 'critical', 'log', 'index', 'count',
                'find', 'rfind', 'removeprefix', 'removesuffix', 'add_argument', 'strftime', 'strptime', 'fromisoformat', 'lower', 'upper',
                'getattr', 'setattr', 'hasattr', 'isinstance', 'open', 'Path', 'print', 'meta_al', 'meta_yaz', 'environ', 'add',
                'remove', 'discard', 'translate', 'maketrans', 'ljust', 'rjust', 'zfill', 'center', 'partition', 'rpartition'}
CAGRILAR = {'__', '__c', '__v', 'veri', 'baglamli', '__a'}


def tirnakla(s):
    return "'" + s.replace('\\', '\\\\').replace("'", "\\'").replace('\n', '\\n').replace('\r', '\\r').replace('\t', '\\t') + "'"


class Kaynak:
    def __init__(self, metin):
        self.metin = metin
        self.satirlar = metin.splitlines(keepends=True)
        self.bas = [0]
        for s in self.satirlar:
            self.bas.append(self.bas[-1] + len(s))

    def ofs(self, satir, sutun_bayt):
        s = self.satirlar[satir - 1].encode('utf-8')
        return self.bas[satir - 1] + len(s[:sutun_bayt].decode('utf-8', errors='ignore'))

    def aralik(self, n):
        return self.ofs(n.lineno, n.col_offset), self.ofs(n.end_lineno, n.end_col_offset)

    def kaynak(self, n):
        a, b = self.aralik(n)
        return self.metin[a:b]


def ad(f):
    return f.id if isinstance(f, ast.Name) else f.attr if isinstance(f, ast.Attribute) else ''


def str_mi(n):
    return isinstance(n, ast.Constant) and isinstance(n.value, str)


def zincir(n):
    """'a' + x + f'…' toplamını düzleştirir; dize yoksa None."""
    if isinstance(n, ast.BinOp) and isinstance(n.op, ast.Add):
        sol, sag = zincir(n.left), zincir(n.right)
        return (sol or [n.left]) + (sag or [n.right]) if (sol or sag or str_mi(n.left) or str_mi(n.right)
                                                          or isinstance(n.left, ast.JoinedStr) or isinstance(n.right, ast.JoinedStr)) else None
    return None


def uygun(ileti, ayar):
    t = ileti.strip()
    if not t or K.KOD_PARCASI.search(t) or '{{' in t:
        return False
    if re.search(r'\{[A-Za-z_]\w*\}', t):   # '{y} yazıcısı…'.format(y=…): şablon veridir (örnek çağrı metni), çevrilmez
        return False
    if K.SQL.search(t) or (not K.TR.search(t) and ' ' not in t and re.search(r'[/?=&]', t)):
        return False
    yalin = re.sub(r'\s+', ' ', re.sub(r'\{\d+\}', ' ', t)).strip()
    return bool(K.arayuz_metni(t, ayar) or K.arayuz_metni(yalin, ayar) or (K.BIRIM.search(t) and re.search(r'\d|\{\d+\}', t)))


def ileti_kur(parcalar, kay):
    """Parçalardan (Constant / JoinedStr / ifade) ileti ve argüman kaynakları."""
    m, args = '', []

    def ifade_ekle(src):
        m_ = '{%d}' % len(args)
        args.append(src)
        return m_
    for p in parcalar:
        if str_mi(p):
            if '{' in p.value or '}' in p.value:
                return None
            m += p.value
        elif isinstance(p, ast.JoinedStr):
            for q in p.values:
                if str_mi(q):
                    if '{' in q.value or '}' in q.value:
                        return None
                    m += q.value
                else:
                    src = kay.kaynak(q.value)
                    if q.conversion == ord('r'):
                        src = f'repr({src})'
                    elif q.conversion == ord('s'):
                        src = f'str({src})'
                    if q.format_spec is not None:
                        spec = ''.join(x.value if str_mi(x) else '{' + kay.kaynak(x.value) + '}' for x in q.format_spec.values)
                        src = f'format({src}, {"f" if "{" in spec else ""}{tirnakla(spec)})'
                    m += ifade_ekle(src)
        else:
            src = kay.kaynak(p)
            m += ifade_ekle(src if not isinstance(p, (ast.BinOp, ast.IfExp, ast.Lambda, ast.NamedExpr)) else '(' + src + ')')
    return m, args


def format_cagrisi(n, kay):
    """'… {} …'.format(a, b) / '{0}' / '{ad}' (anahtar sözcük) → ileti + argüman."""
    sablon = n.func.value.value
    sirali, adlar, out, k = list(n.args), {kw.arg: kw.value for kw in n.keywords if kw.arg}, '', 0
    args = []
    for parca in re.split(r'(\{[^{}]*\})', sablon):
        if not (parca.startswith('{') and parca.endswith('}')):
            if '{' in parca or '}' in parca:
                return None
            out += parca
            continue
        ic = parca[1:-1]
        alan, _, spec = ic.partition(':')
        if alan == '':
            if k >= len(sirali):
                return None
            hedef = sirali[k]; k += 1
        elif alan.isdigit():
            if int(alan) >= len(sirali):
                return None
            hedef = sirali[int(alan)]
        elif alan in adlar:
            hedef = adlar[alan]
        else:
            return None
        src = kay.kaynak(hedef)
        if spec:
            src = f'format({src}, {tirnakla(spec)})'
        out += '{%d}' % len(args)
        args.append(src)
    return out, args


def kimlik_dizeleri(kok, ayar):
    """Kimlik gibi kullanılan dizeler: sözlük anahtarı, karşılaştırma ve köşeli parantez içinde geçenler (Python) ile
    istemcide karşılaştırılanlar (JS: === 'güvenli', case 'x':). Bunlar başka yerde değer olarak dursa da çevrilmez:
    durum='güvenli' İngilizcede 'safe' olursa sira['safe'] KeyError verir (Emanet, Aralık 2026)."""
    out = set()
    for d in ayar.get('py_kaynaklar', []) + ayar.get('veri_kaynaklar', []):
        for f in glob.glob(os.path.join(kok, d)):
            for n in ast.walk(ast.parse(open(f, encoding='utf-8').read())):
                hedef = []
                if isinstance(n, ast.Dict):
                    hedef = [k for k in n.keys if k is not None]
                elif isinstance(n, ast.Compare):
                    hedef = [n.left, *n.comparators]
                elif isinstance(n, ast.Subscript):
                    hedef = [n.slice]
                for h in hedef:
                    out |= {y.value for y in ast.walk(h) if str_mi(y)}
    for d in ayar.get('kaynaklar', []):
        for f in glob.glob(os.path.join(kok, d)):
            js = open(f, encoding='utf-8').read()
            for m in re.finditer(r"""(?:===|!==|==|!=)\s*(["'])((?:(?!\1).)+)\1|(["'])((?:(?!\3).)+)\3\s*(?:===|!==|==|!=)|case\s+(["'])((?:(?!\5).)+)\5""", js):
                out.add(m.group(2) or m.group(4) or m.group(6))
    return out


def sarilmamis(yol, ayar):
    """Denetim için: işlev içinde kalmış, __() ile sarılmamış arayüz metinleri (dosya değiştirilmez)."""
    rapor = {'modul': [], 'veri': {}, 'kok': os.path.dirname(yol), 'liste': []}
    cevir(yol, ayar, '', True, rapor)
    return rapor['liste'], rapor['veri']


def cevir(yol, ayar, ice_aktar, dene, rapor):
    metin = open(yol, encoding='utf-8').read()
    agac = ast.parse(metin)
    kay = Kaynak(metin)
    ebeveyn = {}
    for n in ast.walk(agac):
        for c in ast.iter_child_nodes(n):
            ebeveyn[c] = n

    def islevde(n):
        while n in ebeveyn:
            n = ebeveyn[n]
            if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda)):
                return True
        return False

    def haric(n):
        p = ebeveyn.get(n)
        if p is None:
            return True
        if isinstance(p, ast.Expr):                                   # belge dizesi / yalnız ifade
            return True
        if isinstance(p, ast.Dict) and n in p.keys:
            return True
        if isinstance(p, ast.Compare):
            return True
        if isinstance(p, ast.Subscript) and n is p.slice:
            return True
        if isinstance(p, (ast.FunctionDef, ast.AsyncFunctionDef)) or isinstance(p, ast.arguments):
            return True
        if isinstance(p, ast.Call):
            a = ad(p.func)
            if a in CAGRILAR:
                return True
            if a in HARIC_YONTEM and n in p.args:
                return True
            if isinstance(p.func, ast.Attribute) and n is p.func.value:
                return True
        if isinstance(p, ast.keyword) and p.arg in ('media_type', 'key', 'sep', 'end', 'encoding', 'errors', 'mode', 'filename'):
            return True
        if isinstance(p, ast.Attribute):
            return True
        # üst zincirde bir __() çağrısının ileti argümanındaysa (değer listesindeki metin ayrıca sarılır)
        cocuk, q = n, p
        while q is not None:
            if isinstance(q, ast.Call) and ad(q.func) in CAGRILAR:
                ileti_arg = q.args[:2] if ad(q.func) in ('__c', 'baglamli') else q.args[:1]
                if cocuk in ileti_arg or ad(q.func) in ('__v', 'veri'):
                    return True
            cocuk, q = q, ebeveyn.get(q)
        return False

    adaylar = []
    for n in ast.walk(agac):
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr == 'format' and str_mi(n.func.value):
            adaylar.append(('format', n))
        elif isinstance(n, ast.BinOp) and isinstance(n.op, ast.Add) and zincir(n) and not (
                isinstance(ebeveyn.get(n), ast.BinOp) and isinstance(ebeveyn[n].op, ast.Add) and zincir(ebeveyn[n])):
            adaylar.append(('zincir', n))
        elif isinstance(n, ast.JoinedStr) and not isinstance(ebeveyn.get(n), ast.FormattedValue):
            adaylar.append(('f', n))
        elif str_mi(n) and not isinstance(ebeveyn.get(n), (ast.JoinedStr, ast.FormattedValue)):
            adaylar.append(('dize', n))
    # dıştan içe: büyük aralık önce, içi kapsananlar atlanır
    adaylar.sort(key=lambda t: (kay.aralik(t[1])[0], -kay.aralik(t[1])[1]))
    degisim, kapsanan = [], []
    for tur, n in adaylar:
        a, b = kay.aralik(n)
        if any(x <= a and b <= y for x, y in kapsanan):
            continue
        if haric(n):
            continue
        if tur == 'format':
            r = format_cagrisi(n, kay)
        elif tur == 'zincir':
            r = ileti_kur(zincir(n), kay)
        elif tur == 'f':
            r = ileti_kur([n], kay)
        else:
            r = (n.value, [])
        if not r:
            continue
        ileti, args = r
        if not uygun(ileti, ayar):
            continue
        if not args and ileti in ayar.get('_kimlik', ()):
            # kimlik olarak da kullanılıyor: sarılmaz; ekranda __d()/__v() ile çevrilsin diye veri değeri sayılır
            rapor['veri'][ileti.strip()] = os.path.relpath(yol, rapor['kok'])
            continue
        if not islevde(n):
            # İçe aktarılırken bir kez hesaplanır (o an dil yok): veri sayılır, ekrana basılırken __v()/veri() çevirir
            if not args:
                rapor['veri'][ileti.strip()] = os.path.relpath(yol, rapor['kok'])
            else:
                rapor['modul'].append(f'{os.path.relpath(yol, rapor["kok"])}:{n.lineno}: {ileti[:70]}')
            continue
        if 'liste' in rapor:
            rapor['liste'].append((ileti.strip(), n.lineno))
        t = ileti.strip()
        bas, son = ileti[:len(ileti) - len(ileti.lstrip())], ileti[len(ileti.rstrip()):]
        yeni = '__(' + tirnakla(t) + (', [' + ', '.join(args) + ']' if args else '') + ')'
        if bas:
            yeni = tirnakla(bas) + ' + ' + yeni
        if son:
            yeni = yeni + ' + ' + tirnakla(son)
        if (bas or son) and tur == 'dize':
            yeni = '(' + yeni + ')'
        degisim.append((a, b, yeni))
        kapsanan.append((a, b))
    if not degisim:
        return 0
    yeni_metin = metin
    for a, b, y in sorted(degisim, reverse=True):
        yeni_metin = yeni_metin[:a] + y + yeni_metin[b:]
    if not re.search(r'^\s*from [.\w]*i18n import [^\n]*\b__\b', yeni_metin, re.M):
        # belge dizesi ve __future__ içe aktarımından sonra
        agac2 = ast.parse(yeni_metin)
        satir = 0
        for st in agac2.body:
            if (isinstance(st, ast.Expr) and str_mi(st.value)) or (isinstance(st, ast.ImportFrom) and st.module == '__future__'):
                satir = st.end_lineno
            else:
                break
        sat = yeni_metin.splitlines(keepends=True)
        sat.insert(satir, ice_aktar + '\n')
        yeni_metin = ''.join(sat)
    ast.parse(yeni_metin)  # bozuk çıktı yazılmaz
    if not dene:
        open(yol, 'w', encoding='utf-8').write(yeni_metin)
    return len(degisim)


def veri_topla(yol, ayar, kok):
    # Veride "Ad Soyad" deseni (dokunma_desen) kişi adını dışarıda tutmak içindir ama "Bakım Teknisyeni", "İdari İşler"
    # gibi rol ve birim adları da aynı biçimdedir: veri toplanırken desen uygulanmaz; katalogda karşılığı olmayan ve
    # desene uyan değer (kişi adı) denetimde zorunlu sayılmaz.
    ayar = {**ayar, 'dokunma_desen': []}
    """Veri dosyasındaki arayüz metni gibi duran dizeler (belge dizesi ve sözlük anahtarı hariç)."""
    agac = ast.parse(open(yol, encoding='utf-8').read())
    ebeveyn = {c: n for n in ast.walk(agac) for c in ast.iter_child_nodes(n)}
    out = {}
    for n in ast.walk(agac):
        # Veri dosyasında sözlük anahtarı da veridir ("Toplayıcı": {...} rol adı ekranda görünür); çok satırlı metin
        # (çözüm kartı adımları) satır satır ekrana basılır
        if str_mi(n) and not isinstance(ebeveyn.get(n), ast.Expr):
            for t in n.value.split('\n'):
                t = t.strip()
                if t and uygun(t, ayar):
                    out[t] = os.path.relpath(yol, kok)
    return out


def main():
    kok = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 and not sys.argv[1].startswith('--') else '.')
    dene = '--dene' in sys.argv
    ayar = json.load(open(os.path.join(kok, 'i18n.json'), encoding='utf-8'))
    ayar.setdefault('dokunma', []); ayar.setdefault('dokunma_desen', []); ayar['_siniflar'] = set()
    ayar['_kimlik'] = kimlik_dizeleri(kok, ayar)
    veri_dosyalari = {os.path.abspath(f) for d in ayar.get('veri_kaynaklar', []) for f in glob.glob(os.path.join(kok, d))}
    rapor, toplam = {'modul': [], 'veri': {}, 'kok': kok}, 0
    for d in ayar.get('py_kaynaklar', []):
        for f in sorted(glob.glob(os.path.join(kok, d))):
            if os.path.abspath(f) in veri_dosyalari or f.endswith('/i18n.py'):
                continue
            s = cevir(f, ayar, ayar.get('py_ice_aktar', 'from .i18n import __'), dene, rapor)
            if s:
                print(f'  {os.path.relpath(f, kok)}: {s}')
            toplam += s
    veri = dict(rapor['veri'])
    for f in sorted(veri_dosyalari):
        veri.update(veri_topla(f, ayar, kok))
    if not dene:
        json.dump(veri, open(os.path.join(kok, '.i18n-veri.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print(f'sarılan ifade {toplam} · veri değeri {len(veri)} (.i18n-veri.json)' + (' · DENEME' if dene else ''))
    if rapor['modul']:
        print(f'Modül/sınıf düzeyinde değişkenli metin ({len(rapor["modul"])}): içe aktarılırken hesaplanır, elle ele alın:')
        for x in rapor['modul'][:60]:
            print('  ' + x)


if __name__ == '__main__':
    main()
