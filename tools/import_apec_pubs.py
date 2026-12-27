"""APEC 人力資源發展工作小組（HRDWG）公開出版品 → src/data/feed-apec.json。

兩步：
  python tools/import_apec_pubs.py fetch <快取檔>
      讀 apec.org 出版品列表 API（只取 HRDWG 群組），再逐篇讀出版品單頁，
      只留單頁上「Published Under」寫 Human Resources Development Working Group 的，
      取標題、類型、月份、摘要、網址存到快取檔（快取不進 repo）。
  python tools/import_apec_pubs.py build <快取檔>
      合併 tools/apec_pubs_zh.json（中文標題與摘要，以網址為鍵）產出 feed。
      沒有中文對照的出版品，標題用英文原名、摘要留空。

只收 www.apec.org/publications 的公開頁面；mddb.apec.org 不收。
"""
import hashlib
import html
import json
import re
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from feed_fix import write_feed  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
ZH = ROOT / 'tools' / 'apec_pubs_zh.json'
OUT = ROOT / 'src' / 'data' / 'feed-apec.json'
BASE = 'https://www.apec.org'
API = BASE + '/apecapi/publication/getpublications'
HRDWG_GROUP = '2192c038-c122-49b4-a13d-66a3a0a3ba5b'  # 出版品列表「Groups」篩選的 HRDWG 選項值
HRDWG_NAME = 'Human Resources Development Working Group'
UA = 'Mozilla/5.0 (compatible; portfolio-hub-importer)'
MONTHS = {m: i for i, m in enumerate(
    ['January', 'February', 'March', 'April', 'May', 'June', 'July',
     'August', 'September', 'October', 'November', 'December'], 1)}

# 英文關鍵字 → 議題標籤（taxonomy.ts 既有名稱）。比對標題與摘要。
TAG_RULES = [
    (r'disabilit', '身心障礙就業'),
    (r'\bolder\b|ageing|aging|elderly|silver', '中高齡就業'),
    (r'\byouth|young people|graduates?', '青年就業'),
    (r'\bwomen\b|gender|female', '婦女就業'),
    (r'migra|cross-border labou?r|foreign workers', '跨國勞動力與移工'),
    (r'entrepreneur|start-?ups?|\bMSMEs?\b|\bSMEs?\b', '創業'),
    (r'statistic|labou?r market (data|information)|indicator', '勞動市場統計'),
    (r'social (protection|security|safety net)|unemployment insurance|pension', '社會保障'),
    (r'occupational (safety|health)|workplace safety', '職業安全衛生'),
    (r'working conditions|working hours|decent work|wages?\b', '勞動條件與工時'),
    (r'qualification|competenc|certification|recognition of skills|occupational standards', '技能檢定與職能'),
    (r'employment services|job matching|public employment|career guidance', '就業服務'),
    (r're-?skill|up-?skill|lifelong learning|re-?employment', '再訓練與轉職'),
    (r'platform (work|economy|workers)|gig economy|gig work', '平台與零工經濟'),
    (r'\bAI\b|artificial intelligence|automation', '職務與技能需求'),
    (r'skill|training|TVET|vocational|education|human capital|talent', '職業訓練與技能'),
]


def get(url):
    req = urllib.request.Request(url, headers={'User-Agent': UA})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read().decode('utf-8')


def text(fragment):
    s = re.sub(r'<br\s*/?>|</p>|</li>', '\n', fragment)
    s = html.unescape(re.sub(r'<[^>]+>', '', s)).replace('\xa0', ' ')
    return '\n'.join(' '.join(line.split()) for line in s.split('\n') if line.strip())


def detail(url):
    s = get(url)
    m = re.search(r'<p class="title">Published Under</p>\s*<p class="stat">(.*?)</p>', s, re.S)
    under = text(m.group(1)) if m else ''
    m = re.search(r'eyd-publication-details__content-typedate">\s*<p class="type">(.*?)</p>.*?<p class="date">(.*?)</p>', s, re.S)
    ptype, pdate = (text(m.group(1)), text(m.group(2))) if m else ('', '')
    m = re.search(r'<h5>(.*?)</h5>', s[s.find('eyd-publication-details__content-title'):], re.S)
    title = text(m.group(1)) if m else ''
    m = re.search(r'eyd-publication-details__body-publication-info">.*?<section class="eyd-rte">(.*?)</section>', s, re.S)
    abstract = text(m.group(1)) if m else ''
    return {'url': url, 'title': title, 'type': ptype, 'date_text': pdate,
            'published_under': under, 'abstract': abstract}


def fetch(cache):
    items, page, total_pages = [], 1, 1
    while page <= total_pages:
        q = urllib.parse.urlencode({'page': page, 'group': HRDWG_GROUP})
        d = json.loads(get(f'{API}?{q}'))
        total_pages = d.get('totalpages', 1)
        items += d.get('items', [])
        page += 1
        time.sleep(1)
    seen, out, skipped = set(), [], []
    for it in items:
        url = urllib.parse.urljoin(BASE, it['url'])
        if url in seen:
            continue
        seen.add(url)
        if not url.startswith(BASE + '/publications/'):
            skipped.append((url, '不是 apec.org 出版品頁'))
            continue
        rec = detail(url)
        time.sleep(1)
        if HRDWG_NAME not in rec['published_under']:
            skipped.append((url, f"Published Under 不是 HRDWG：{rec['published_under']!r}"))
            continue
        out.append(rec)
    Path(cache).write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding='utf-8')
    print(f'列表 {len(items)} 筆，收 {len(out)} 筆，略過 {len(skipped)} 筆')
    for u, why in skipped:
        print('  略過', u, why)


def month(date_text):
    m = re.match(r'([A-Za-z]+)\s+(\d{4})$', date_text.strip())
    if m and m.group(1) in MONTHS:
        return f'{m.group(2)}-{MONTHS[m.group(1)]:02d}'
    m = re.search(r'(\d{4})', date_text)
    return m.group(1) if m else ''


def tags(rec):
    hay = rec['title'] + ' ' + rec['abstract']
    out = []
    for pat, tag in TAG_RULES:
        if re.search(pat, hay, re.I) and tag not in out:
            out.append(tag)
    return out[:3]


def fix_mojibake(s):
    # 部分舊出版品頁面把 UTF-8 當 cp1252 存（例如 â€™），能還原就還原。
    if 'â€' not in s:
        return s
    try:
        return s.encode('cp1252').decode('utf-8')
    except (UnicodeEncodeError, UnicodeDecodeError):
        pass
    # 右雙引號的第三個位元組 0x9d 在 cp1252 沒有字，頁面上只剩「â€」，逐一對照替換。
    for bad, good in (('â€œ', '“'), ('â€™', '’'), ('â€˜', '‘'), ('â€“', '–'), ('â€”', '—'), ('â€', '”')):
        s = s.replace(bad, good)
    return s


def build(cache):
    recs = json.loads(Path(cache).read_text(encoding='utf-8'))
    for r in recs:
        r['title'] = fix_mojibake(r['title'])
        r['abstract'] = fix_mojibake(r['abstract'])
    zh = json.loads(ZH.read_text(encoding='utf-8')) if ZH.exists() else {}
    feed, missing = [], 0
    for r in recs:
        date = month(r['date_text'])
        if not date or not r['title']:
            print('  缺日期或標題，不收', r['url'])
            continue
        z = zh.get(r['url'], {})
        if not z:
            missing += 1
        e = {
            'id': 'apec-' + hashlib.sha1(r['url'].encode()).hexdigest()[:12],
            'kind': 'report',
            'line': 'intl',
            'tags': tags(r),
            'doc_type': '研究報告',
            'date': date,
            'title': z.get('title') or r['title'],
            'original_title': r['title'],
            'source': 'APEC 人力資源發展工作小組',
            'url': r['url'],
        }
        if z.get('summary'):
            e['summary'] = z['summary']
        feed.append(e)
    feed.sort(key=lambda e: e['date'], reverse=True)
    write_feed(OUT, feed)
    print(f'feed {len(feed)} 筆，缺中文對照 {missing} 筆 → {OUT.relative_to(ROOT)}')


if __name__ == '__main__':
    if len(sys.argv) != 3 or sys.argv[1] not in ('fetch', 'build'):
        sys.exit(__doc__)
    {'fetch': fetch, 'build': build}[sys.argv[1]](sys.argv[2])
