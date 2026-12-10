#!/usr/bin/env python3
"""Çevrilmemiş arayüz metnini yakalar (Aralık 2026). Kaynak: ysfdurak.com/araclar/ceviri — projelerdeki kopyayı
elle değiştirme.

Yalnız Türkçe harf aramak yetmez ("Kaydet", "Sil" Türkçe harfsiz). Bu araç kaynak koddaki metin kümesini çıkarır
(JS dize/şablon dizeleri, HTML metni ve nitelikleri) ve her birinin sözlükte (ceviri-en.js) ya da proje ayarındaki
"dokunma" listesinde olmasını ister. Ekranda birleştirilerek kurulan metni ise tarayıcı testi yakalar
(window.ceviriEksik()).

Proje ayarı: ceviri.json
  {"sozluk": "web/ceviri-en.js", "kaynaklar": ["web/app.js", "web/index.html", "server/**/*.js"],
   "dokunma": ["GET", "Enter"], "dokunma_desen": ["^[a-z0-9_-]+$"]}

Kullanım:
  python3 tools/ceviri/ceviri_kontrol.py            # eksik varsa listeler, çıkış 1
  python3 tools/ceviri/ceviri_kontrol.py --iskelet  # eksikleri {"metin": ""} JSON olarak yazar (çeviri için)
"""
import glob
import json
import os
import re
import sys

TR = re.compile(r'[çğıöşüÇĞİÖŞÜ]')
HARF = re.compile(r'[A-Za-zÇĞİÖŞÜçğıöşü]')
KOD = re.compile(r'=>|;(?! )|[{}]|^[.#\[]|^/|://|^\w+\(|\$\{|^--|^[a-z]+[A-Z]\w*$|\.(js|css|json|html|png|svg|py|csv)$|^[\w-]+:\{\d+\}|\w/\{\d+\}|\$\{\d+\}\$')

# CSS sınıf listesi ('cip cip-acik', 'rozet risk-{0}') ve SQL
SINIF = re.compile(r'[a-z0-9{}_]+(?:-[a-z0-9{}_-]+)?(?: [a-z0-9{}_]+(?:-[a-z0-9{}_-]+)?)*')
SQL = re.compile(r'\b(CREATE|SELECT|INSERT|UPDATE|DELETE FROM|NOT NULL|INTEGER|PRIMARY KEY|PRAGMA|ORDER BY|GROUP BY|LEFT JOIN)\b')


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


def metinler_py(t):
    """Python kaynağı: ast ile dize sabitleri ve f-string'ler ({ifade} → {n}); belge dizeleri atlanır."""
    import ast
    agac = ast.parse(t)
    belge = set()
    for d in ast.walk(agac):
        if isinstance(d, (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) and d.body:
            ilk = d.body[0]
            if isinstance(ilk, ast.Expr) and isinstance(getattr(ilk, 'value', None), ast.Constant):
                belge.add(id(ilk.value))
    ic = set()
    for d in ast.walk(agac):
        if isinstance(d, ast.JoinedStr):
            for v in d.values:
                ic.add(id(v))
    for d in ast.walk(agac):
        if isinstance(d, ast.JoinedStr):
            n, parca = 0, []
            for v in d.values:
                if isinstance(v, ast.Constant):
                    parca.append(str(v.value))
                else:
                    parca.append('{%d}' % n); n += 1
            for satir in ''.join(parca).split('\n'):
                yield satir.strip()
        elif isinstance(d, ast.Constant) and isinstance(d.value, str) and id(d) not in belge and id(d) not in ic:
            for satir in d.value.split('\n'):
                yield satir.strip()


def metinler_html(t):
    t = re.sub(r'<!--.*?-->', '', t, flags=re.S)
    t = re.sub(r'<(script|style)\b.*?</\1>', '', t, flags=re.S | re.I)
    for m in re.finditer(r'\b(placeholder|title|aria-label|alt|content|data-ipucu)="([^"]+)"', t):
        if m.group(1) != 'content' or 'description' in t[max(0, m.start() - 80):m.start()]:
            yield m.group(2).strip()
    for m in re.finditer(r'<title>(.*?)</title>', t, re.S):
        yield m.group(1).strip()
    govde = re.sub(r'<title>.*?</title>', '', t, flags=re.S)
    for parca in re.split(r'<[^>]*>', govde):
        for satir in parca.split('\n'):
            s = re.sub(r'\s+', ' ', satir).strip()
            s = s.replace('&amp;', '&').replace('&nbsp;', ' ').replace('&lt;', '<').replace('&gt;', '>')
            if s:
                yield s


def arayuz_metni(s, ayar):
    # Bütün kelimeleri projenin CSS'inde sınıf olan dize sınıf listesidir ('dugme kucuk ikincil')
    if ayar.get('_siniflar') and all(k in ayar['_siniflar'] for k in s.split() if not re.fullmatch(r'\{\d+\}', k)):
        return False
    if not s or not HARF.search(s) or len(s) < 2:
        return False
    if s in ayar.get('dokunma', []) or any(re.search(d, s) for d in ayar.get('dokunma_desen', [])):
        return False
    if ' ' not in s and ('/' in s or ':' in s or '$' in s) and not (TR.search(s) and re.fullmatch(r'[^\s/:$]+:', s)):
        return False  # yol, anahtar ya da biçim dizesi: api/{0}, pin:{0} ("Amaç:" gibi Türkçe etiket hariç)
    if KOD.search(re.sub(r'\{\d+\}', '', s)):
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


def sozluk_oku(yol):
    if not os.path.exists(yol):
        return {}
    t = open(yol, encoding='utf-8').read()
    return json.loads(t[t.index('{'):t.rindex('}') + 1])


def tara(kok='.'):
    ayar = json.load(open(os.path.join(kok, 'ceviri.json'), encoding='utf-8'))
    sozluk = sozluk_oku(os.path.join(kok, ayar['sozluk']))
    ayar['_siniflar'] = set()
    for css in glob.glob(os.path.join(kok, '**/*.css'), recursive=True):
        if 'node_modules' not in css:
            ayar['_siniflar'] |= set(re.findall(r'\.([a-zA-Z][\w-]*)', open(css, encoding='utf-8').read()))
    anahtar = set(sozluk) | {k[7:] for k in sozluk if k.startswith('@parca:')}
    anahtar_kirp = {k.strip() for k in anahtar} | {numarasiz(k.strip()) for k in anahtar}
    bul = {}
    for desen in ayar['kaynaklar']:
        for yol in sorted(glob.glob(os.path.join(kok, desen), recursive=True)):
            if 'node_modules' in yol or os.path.isdir(yol):
                continue
            t = open(yol, encoding='utf-8').read()
            uret = metinler_html(t) if yol.endswith('.html') else metinler_py(t) if yol.endswith('.py') else metinler_js(t)
            for s in uret:
                if arayuz_metni(s, ayar) and s not in anahtar_kirp and numarasiz(s) not in anahtar_kirp:
                    bul.setdefault(s, os.path.relpath(yol, kok))
    bos = [k for k, v in sozluk.items() if not str(v).strip()]
    # Tek kelimelik parça girdisi başka kelimenin içinde de değişir: "@parca:satır" → "Sipariş satırı" "Sipariş rowsı" olur (WDL, Aralık 2026)
    bos += ['%s (tek kelimelik parça: başka kelimenin içinde de değişir; desen kullan)' % k for k in sozluk
            if k.startswith('@parca:') and ' ' not in k[7:].strip() and not re.search(r'[^\w]', k[7:].strip())]
    return bul, bos


def main():
    bul, bos = tara()
    if '--iskelet' in sys.argv:
        print(json.dumps({k: '' for k in bul}, ensure_ascii=False, indent=1))
        return
    if bos:
        print(f'Sözlükte boş çeviri: {len(bos)}'); [print('  ', k) for k in bos[:20]]
    if bul:
        print(f'Çevrilmemiş arayüz metni: {len(bul)} (ceviri/en.js\'e ekle ya da ceviri.json "dokunma"ya yaz)')
        for s, y in list(bul.items())[:60]:
            print(f'  {y}: {s[:100]}')
    if bul or bos:
        sys.exit(1)
    print('Çeviri tam: kaynaktaki her arayüz metninin İngilizcesi var.')


if __name__ == '__main__':
    main()
