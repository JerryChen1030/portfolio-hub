#!/usr/bin/env python3
"""ILO 文書全文清理：讀 NORMLEX 抓回的 Markdown，只去雜訊、不改條文，輸出到 src/content/ilo/。

用法：python -I tools/ilo_clean.py <來源資料夾> [輸出資料夾]
來源資料夾需含 manifest.csv 與各文書 .md。輸出預設為本 repo 的 src/content/ilo/。
規則與例外見 tools/ILO_FULLTEXT_NOTES.md。
"""
import csv
import hashlib
import json
import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
SRC = Path(sys.argv[1])
OUT = Path(sys.argv[2]) if len(sys.argv) > 2 else REPO / 'src' / 'content' / 'ilo'

# 17 份整段被 ** 包住的建議書
WRAPPED = {'R053', 'R055', 'R057', 'R060', 'R071', 'R077', 'R087', 'R088', 'R101',
           'R109', 'R112', 'R117', 'R119', 'R123', 'R127', 'R150', 'R196'}

report = {'sha_mismatch': [], 'wrapped_done': [], 'dbl_items': 0, 'dbl_nested': 0, 'dbl_renumbered': [],
          'dbl_breaks': [], 'dbl_nested_breaks': [], 'tail_max': 0, 'tail_lines_total': 0, 'no_tail': [],
          'links_internal': 0, 'links_plain': 0, 'headings_remapped': [], 'h1_demoted': [],
          'mlc_b5': False, 'key_info': 0, 'no_keyinfo': []}


def slug_of(code):
    return re.sub(r'[^a-z0-9]+', '-', code.lower()).strip('-')


# 站內文書 ID 對照（取自清單頁資料的 NORMLEX 網址）
data = json.loads((REPO / 'src' / 'data' / 'ilo_instruments.json').read_text(encoding='utf-8'))
ID2SLUG = {}
for ins in data['instruments']:
    m = re.search(r'INSTRUMENT_ID:(\d+)', ins['url'])
    if m:
        ID2SLUG[m.group(1)] = slug_of(ins['code'])

LINK = re.compile(r'\[((?:\\.|[^\[\]\\])*)\]\((https?://normlex\.ilo\.org[^)\s]*)\)')


def rewrite_links(line):
    def sub(m):
        text, url = m.group(1), m.group(2)
        mid = re.search(r'P(?:12100|91)_INSTRUMENT_ID:(\d+)', url)
        if mid and '#' not in url and mid.group(1) in ID2SLUG:
            report['links_internal'] += 1
            return '[%s](/standards/%s/)' % (text, ID2SLUG[mid.group(1)])
        if '#A' in url:
            # 頁內錨點：離開 NORMLEX 頁面後無作用，改純文字
            report['links_plain'] += 1
            return text
        # 其餘 NORMLEX 外部頁（例如 MLC 修正案、List Countries）：保留為外連
        report['links_external'] = report.get('links_external', 0) + 1
        return m.group(0)
    return LINK.sub(sub, line)


FM_LINE = re.compile(r'^([A-Za-z_]+): (.*)$')


def parse_fm(text):
    lines = text.split('\n')
    assert lines[0].strip() == '---', 'no frontmatter'
    end = lines.index('---', 1)
    fm = {}
    for l in lines[1:end]:
        m = FM_LINE.match(l)
        if not m:
            continue
        v = m.group(2).strip()
        if v.startswith('"'):
            v = json.loads(v)
        fm[m.group(1)] = v
    return fm, lines[end + 1:]


CUT = re.compile(r'^\**\s*#{1,6}\s*\**\s*(see related|key information)\b', re.I)


def parse_key_info(tail, fm):
    n = 0
    notes = []
    for l in tail:
        s = l.strip().replace('**', '').strip()
        if not s:
            continue
        m = re.search(r'Entry into force:\s*([^)]+)\)', s)
        if s.startswith('#') and m:
            fm['entry_into_force'] = m.group(1).strip()
            n += 1
        elif s.startswith('Adoption:'):
            fm['adoption'] = s[len('Adoption:'):].strip()
            n += 1
        elif s.startswith('Status:'):
            n += 1  # 頁面不用 key_status，不寫入 frontmatter（狀態以 status 欄為準）
        elif (s.startswith('#') or s.startswith('[') or s.startswith('|') or s.lower().startswith('see further')
              or s.lower().startswith('see also')):
            continue
        elif len(s) < 160:
            notes.append(s)
    if notes:
        fm['key_notes'] = notes
    report['key_info'] += 1 if n else 0
    return n


DBL = re.compile(r'^(?P<ind> *)(?:\*\*)?(?P<outer>\d+)\.\s+(?P<real>\d+)\\?\.(?:\*\*)?(?:\s+(?P<text>.*))?$')
# R067 附件：「1. **9\. The contingency…**」——粗體夾在外層序號與條號之間。把條號移到 ** 外面再交給 DBL，保留粗體、不改文字。
DBL_BOLD = re.compile(r'^(?P<ind> *)(?P<outer>\d+)\.\s+\*\*(?P<real>\d+)\\?\.\s+(?P<text>.*)$')


def _unbold_number(l):
    m = DBL_BOLD.match(l)
    if not m:
        return l
    report['dbl_bold'] = report.get('dbl_bold', 0) + 1
    return '%s%s. %s. **%s' % (m.group('ind'), m.group('outer'), m.group('real'), m.group('text'))


def fix_double_numbering(lines, code):
    out = []
    stack = []  # (indent, pad)
    last_real = {}
    skip_blank = False
    for l in lines:
        if not l.strip():
            if skip_blank:
                skip_blank = False
                continue
            out.append('')
            continue
        skip_blank = False
        l = _unbold_number(l)
        n = len(l) - len(l.lstrip(' '))
        while stack and n <= stack[-1][0]:
            stack.pop()
        p = sum(x[1] for x in stack)
        m = DBL.match(l)
        if m:
            real = m.group('real')
            outer = m.group('outer')
            marker = '%s. ' % real
            pad = len(marker) - len('%s. ' % outer)
            text = m.group('text') or ''
            report['dbl_items'] += 1
            if n > 0:
                report['dbl_nested'] += 1
            if real != outer.lstrip('0') and real != outer:
                if code not in report['dbl_renumbered']:
                    report['dbl_renumbered'].append(code)
            # 編號不連續：頂層插入註解切開清單，讓每份清單的起始號碼生效
            prev = last_real.get(n)
            if prev is not None and int(real) != prev + 1:
                if n == 0:
                    while out and out[-1] == '':
                        out.pop()
                    out.extend(['', '<!-- -->', ''])
                    report['dbl_breaks'].append('%s:%s->%s' % (code, prev, real))
                else:
                    report['dbl_nested_breaks'].append('%s:%s->%s' % (code, prev, real))
            last_real[n] = int(real)
            for k in [k for k in last_real if k > n]:
                del last_real[k]
            if n == 0 and out and out[-1] != '' and not out[-1].startswith(' ') and not DBL.match(out[-1]) \
                    and not re.match(r'^\d+\. ', out[-1]):
                out.append('')
            out.append(' ' * (n + p) + marker + text if text else ' ' * (n + p) + '%s.' % real)
            stack.append((n, pad))
            if not text:
                skip_blank = True
        else:
            if n == 0:
                last_real.clear()
            out.append(' ' * max(0, n + p) + l.lstrip(' ') if n + p >= 0 else l)
    return out


def fix_orphan_labels(lines, code):
    """來源把「(q)」這種項目標籤獨立成一行、其子項縮排 5 格而被當成程式碼區塊（只見於 R167）：
    標籤併入清單項，子項因此回到巢狀。不改任何文字。"""
    out = []
    i = 0
    while i < len(lines):
        l = lines[i]
        if re.match(r'^\([a-zA-Z0-9]+\)\s*$', l):
            j = i + 1
            while j < len(lines) and not lines[j].strip():
                j += 1
            if j < len(lines) and re.match(r'^ {5}- ', lines[j]):
                out.append('   - ' + l.strip())
                report.setdefault('orphan_labels', []).append('%s:%s' % (code, l.strip()))
                i = j
                continue
        out.append(l)
        i += 1
    return out


def normalize_headings(lines, code):
    """內文不留 H1（頁面標題才是 H1）；其餘層級壓成連續，避免跳級。"""
    # 依原層級的包含關係重排：新層級 = 祖先數 + 2（H2 起），不會跳級；同層維持同層
    stack = []
    changed = False
    for i, l in enumerate(lines):
        m = re.match(r'^(#{1,6})(\s+\S.*)$', l)
        if not m:
            continue
        lv = len(m.group(1))
        if lv == 1 and code not in report['h1_demoted']:
            report['h1_demoted'].append(code)
        while stack and stack[-1] >= lv:
            stack.pop()
        new = min(6, len(stack) + 2)
        stack.append(lv)
        if new != lv:
            changed = True
        lines[i] = '#' * new + m.group(2)
    if changed:
        report['headings_remapped'].append(code)


MLC_NOTE = ('此附錄為表格範本，版面無法以文字重現，請見 NORMLEX 原文：[%s](%s)。')


def mlc_special(lines, fm):
    # 狀態標題行抽成 frontmatter 後移除
    for i, l in enumerate(lines):
        if l.startswith('## (Entry into force'):
            m = re.search(r'Entry into force:\s*([^)]+)\)', l)
            if m:
                fm['entry_into_force'] = m.group(1).strip()
            m = re.search(r'Adoption:\s*(.*?)\s+-\s+Status:', l)
            if m:
                fm['adoption'] = m.group(1).strip()
            m = re.search(r'\)\.(Convention may be denounced:.*)$', l)
            if m:
                fm['key_notes'] = [m.group(1).strip()]
            del lines[i]
            break
    # 「MLC, 2006 Contents」目錄：NORMLEX 頁內導覽，連結已無作用，整段移除（不是條文）
    s = next((i for i, l in enumerate(lines) if re.match(r'^#+\s*MLC, 2006 Contents\s*$', l)), None)
    if s is not None:
        e = next((i for i in range(s + 1, len(lines)) if re.match(r'^#+\s', lines[i])), len(lines))
        del lines[s:e]
        report['mlc_toc_removed'] = True
    # 附錄 B5-I：PDF 抽字錯亂的範例宣告，整段改為一行說明
    start = next((i for i, l in enumerate(lines) if l.strip() == '### Appendix B5-I'), None)
    if start is not None:
        url = ''
        for l in lines[start:start + 6]:
            m = re.match(r'Source:\s*(\S+)', l)
            if m:
                url = m.group(1)
        end = len(lines)
        lines[start:end] = ['### Appendix B5-I', '', MLC_NOTE % ('NORMLEX 附錄 B5-I', url or fm['source_url']), '']
        report['mlc_b5'] = True


def clean(code, fm, body):
    # 去掉緊接 frontmatter 的 H1（頁面自己顯示標題）
    lines = list(body)
    while lines and not lines[0].strip():
        lines.pop(0)
    if lines and re.match(r'^# ', lines[0]):
        lines.pop(0)
    # 尾段
    cut = next((i for i, l in enumerate(lines) if CUT.match(l)), None)
    if cut is None:
        report['no_tail'].append(code)
        tail = []
    else:
        tail = lines[cut:]
        lines = lines[:cut]
        report['tail_max'] = max(report['tail_max'], len(tail))
        report['tail_lines_total'] += len(tail)
        if not parse_key_info(tail, fm):
            report['no_keyinfo'].append(code)
    # 雜訊行
    out = []
    for l in lines:
        s = l.strip()
        if re.match(r'^\**Display in:', s) or s.startswith('**Go to article**') or s.startswith('**:**') \
                or '[Hide text](' in s:
            continue
        out.append(l)
    lines = out
    # 整段被 ** 包住的建議書：拆掉 **
    if code in WRAPPED:
        lines = [re.sub(r'\*\*', '', re.sub(r'(?<=\S)\*{4}', ' ', l)) for l in lines]
        report['wrapped_done'].append(code)
    else:
        lines = [re.sub(r'(?<=\S)\*{4}(?=\S)', ' ', l) for l in lines]
    lines = [rewrite_links(l) for l in lines]
    if code.startswith('MLC'):
        mlc_special(lines, fm)  # 在連結改寫之後：附錄說明裡的 NORMLEX 原文連結要保留
    lines = fix_orphan_labels(lines, code)
    lines = fix_double_numbering(lines, code)
    normalize_headings(lines, code)
    text = '\n'.join(lines)
    text = re.sub(r'[ \t]+\n', '\n', text)
    text = re.sub(r'\n{3,}', '\n\n', text).strip() + '\n'
    return text


def emit_fm(fm):
    order = ['code', 'type', 'category', 'year', 'title', 'subject', 'subcategory', 'status', 'adoption',
             'entry_into_force', 'key_notes', 'source', 'source_url', 'fetched_at']
    keys = [k for k in order if k in fm] + [k for k in fm if k not in order]
    return '---\n' + '\n'.join('%s: %s' % (k, json.dumps(fm[k], ensure_ascii=False)) for k in keys) + '\n---\n'


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    rows = list(csv.DictReader(open(SRC / 'manifest.csv', encoding='utf-8-sig', newline='')))
    done = 0
    for r in rows:
        if r['status'] != 'success':
            continue
        raw = (SRC / r['file']).read_bytes()
        if hashlib.sha256(raw).hexdigest() != r['sha256']:
            report['sha_mismatch'].append(r['code'])
            continue
        text = raw.decode('utf-8').replace('\r\n', '\n')
        fm, body = parse_fm(text)
        fm['title'] = fm['title'].replace('\\[', '[').replace('\\]', ']')
        code = fm['code']
        md = clean(code, fm, body)
        (OUT / (slug_of(code) + '.md')).write_text(emit_fm(fm) + md, encoding='utf-8', newline='\n')
        done += 1
    report['written'] = done
    print(json.dumps(report, ensure_ascii=False, indent=1))


if __name__ == '__main__':
    main()
