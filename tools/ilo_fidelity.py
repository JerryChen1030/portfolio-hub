#!/usr/bin/env python3
"""條文逐字檢查：清理前後必須一致（去掉雜訊段與連結網址之後）。

兩項檢查：
1. 英文字母序列：只比 A-Za-z，確認沒有字被改掉或漏掉。
2. 數字序列：來源先依 ilo_clean 的規則把雙重編號的外層序號拿掉（直接呼叫 ilo_clean.fix_double_numbering，
   不另寫一套），再與輸出逐份比對全部數字序列（連結網址排除）。

只有 MLC（mlc-2006）列已知例外：目錄、狀態標題行與附錄 B5-I 依清理規則移除或替換，兩項都不比。

用法：python -I tools/ilo_fidelity.py <來源資料夾> [輸出資料夾]
"""
import csv
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ilo_clean  # noqa: E402  (同一個雙重編號函式；匯入時只讀 sys.argv[1] 與站內清單，不寫檔)

SRC = Path(sys.argv[1])
OUT = Path(sys.argv[2]) if len(sys.argv) > 2 else Path(__file__).resolve().parent.parent / 'src' / 'content' / 'ilo'
CUT = re.compile(r'^\**\s*#{1,6}\s*\**\s*(see related|key information)\b', re.I)
KNOWN_EXCEPTIONS = {'mlc-2006'}


def body(text):
    lines = text.replace('\r\n', '\n').split('\n')
    end = lines.index('---', 1)
    return lines[end + 1:]


def strip_links(lines):
    t = '\n'.join(lines)
    t = re.sub(r'\]\([^)]*\)', ']', t)  # 連結網址
    return re.sub(r'https?://\S+', '', t)


def letters(lines):
    return re.sub(r'[^A-Za-z]', '', strip_links(lines))


def numbers(lines):
    return re.findall(r'\d+', strip_links(lines))


def first_diff(a, b):
    for i, (x, y) in enumerate(zip(a, b)):
        if x != y:
            return i
    return min(len(a), len(b))


bad_letters = []
bad_numbers = []
skipped = []
n = 0
for r in csv.DictReader(open(SRC / 'manifest.csv', encoding='utf-8-sig', newline='')):
    if r['status'] != 'success':
        continue
    code = r['code']
    slug = re.sub(r'[^a-z0-9]+', '-', code.lower()).strip('-')
    o = body((SRC / r['file']).read_text(encoding='utf-8'))
    while o and not o[0].strip():
        o.pop(0)
    if o and o[0].startswith('# '):
        o.pop(0)
    cut = next((i for i, l in enumerate(o) if CUT.match(l)), None)
    if cut is not None:
        o = o[:cut]
    o = [l for l in o if not re.match(r'^\**Display in:', l.strip()) and not l.strip().startswith('**Go to article**')
         and not l.strip().startswith('**:**') and '[Hide text](' not in l]
    c = body((OUT / (slug + '.md')).read_text(encoding='utf-8'))
    n += 1
    if slug in KNOWN_EXCEPTIONS:
        skipped.append(code)
        continue
    a, b = letters(o), letters(c)
    if a != b:
        bad_letters.append((code, len(a), len(b)))
    # 數字：來源先去掉雙重編號的外層序號
    o2 = ilo_clean.fix_double_numbering(list(o), code)
    na, nb = numbers(o2), numbers(c)
    if na != nb:
        i = first_diff(na, nb)
        bad_numbers.append((code, len(na), len(nb), '第 %d 個數字起不同：來源 %s／輸出 %s' % (
            i, na[max(0, i - 2):i + 3], nb[max(0, i - 2):i + 3])))
print('檢查', n, '份；已知例外略過', skipped)
print('字母序列不一致', len(bad_letters), '份')
for x in bad_letters:
    print(' ', x)
print('數字序列不一致', len(bad_numbers), '份')
for x in bad_numbers:
    print(' ', x)
