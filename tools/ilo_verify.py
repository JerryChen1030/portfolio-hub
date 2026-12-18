#!/usr/bin/env python3
"""驗收 dist/standards/ 的文書頁：數量、雜訊字樣、殘留 **、標題層級、雙重編號。

用法：python -I tools/ilo_verify.py [dist 資料夾]
"""
import re
import sys
from pathlib import Path

DIST = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent.parent / 'dist'
std = DIST / 'standards'
pages = sorted(p for p in std.iterdir() if p.is_dir())
print('文書頁數：', len(pages))

BAD = ['Display in', 'Hide text', 'See related', 'See Related', 'Go to article', 'Key Information']
problems = {}
for d in pages:
    html = (d / 'index.html').read_text(encoding='utf-8')
    m = re.search(r'<article[^>]*id="main".*?</article>', html, re.S)
    art = m.group(0) if m else ''
    text = re.sub(r'<[^>]+>', ' ', art)
    issues = []
    for b in BAD:
        if b in text:
            issues.append('字樣:' + b)
    if '**' in text:
        issues.append('殘留**x%d' % text.count('**'))
    if re.search(r'#A\d+', art):
        issues.append('殘留#A錨點')
    if 'normlex.ilo.org/dyn/nrmlx_en/f?p=NORMLEXPUB:12100:0::NO::P12100_INSTRUMENT_ID' in art.split('ilo-body')[-1] and '#A' in art:
        issues.append('內部錨點連結')
    lv = [int(x) for x in re.findall(r'<h([1-6])[ >]', art)]
    if lv.count(1) != 1:
        issues.append('H1數=%d' % lv.count(1))
    for a, b in zip(lv, lv[1:]):
        if b - a > 1:
            issues.append('標題跳級%d->%d' % (a, b))
            break
    dbl = re.findall(r'<li>\s*(?:<p>)?\s*(?:<strong>)?\s*\d+\\?\.\s', art)
    if dbl:
        issues.append('疑似雙重編號x%d' % len(dbl))
    if issues:
        problems[d.name] = issues
print('有問題的頁：', len(problems))
for k, v in list(problems.items())[:60]:
    print(' ', k, v)

broken = set()
for f in std.rglob('index.html'):
    for h in re.findall(r'href="(/standards/[^"#?]*)"', f.read_text(encoding='utf-8')):
        if not (DIST / h.strip('/') / 'index.html').exists():
            broken.add(h)
print('站內 /standards/ 壞連結：', sorted(broken) or '無')

for code in ['c193', 'r208', 'p029', 'mlc-2006', 'r053', 'c001']:
    p = std / code / 'index.html'
    print(code, '存在' if p.exists() else '缺', p.stat().st_size if p.exists() else 0)

total = sum(f.stat().st_size for f in DIST.rglob('*') if f.is_file())
print('dist 總大小 MB：', round(total / 1048576, 2))
print('standards 大小 MB：', round(sum(f.stat().st_size for f in std.rglob('*') if f.is_file()) / 1048576, 2))
