"""Find the date the original article was published, for the links of a feed file (W-0460-16).

Muse and the weekly report sometimes give the day an item was collected instead of the day it was published. This tool
reads each page once and writes what it finds to tools/feed_dates.json, which feed_fix.py applies after every import, so
the corrected date survives a rebuild:

  {"<normalized url>": {"date": "2026-11-04", "via": "jsonld"}}       the page (or its address) states the day it was published
  {"<normalized url>": {"kind": "captured", "via": "none"}}           no date found anywhere: the site shows it as 收錄日

Where a date is taken from, in this order: url (/2026/11/04/ or 20261104 in the address), jsonld (datePublished), meta
(article:published_time and similar), page (the line under the headline, a date next to 發布日期, 등록일, Published ..., or <time>).
A date after the day the site first had the item (git history) is an update or an event, and is not used.
When no page date is found and the weekly report has the same link with an earlier full date, that date is used (via: weekly).

It asks politely: robots.txt is honoured, one request per host at a time, at least 1.2 seconds apart, and a host that
refuses four times in a row is left alone. Nothing is done to get around a refusal.

Usage: python -I tools/source_dates.py <cache folder> [--feed src/data/feed-muse.json] [--limit N]
Only links that are not in tools/feed_dates.json yet are read. The cache folder keeps the pages and must be outside the repository.
"""
import argparse
import datetime as dt
import hashlib
import html
import json
import re
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
import urllib.robotparser
import zlib
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import quote, urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parent))
from check_feed import norm_url, taipei_today  # noqa: E402
from feed_text import TW_HOST  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
DATES = ROOT / "tools" / "feed_dates.json"
UA = "Mozilla/5.0 (compatible; portfolio-hub-importer)"
MON = {m: i for i, m in enumerate("jan feb mar apr may jun jul aug sep oct nov dec".split(), 1)}
MONTH = r"(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\.?"
ZONE = {"tw": 8, "hk": 8, "mo": 8, "cn": 8, "sg": 8, "my": 8, "ph": 8, "kr": 9, "jp": 9, "vn": 7, "th": 7, "id": 7}
META = ("article:published_time", "og:article:published_time", "og:published_time", "datepublished", "pubdate", "publishdate", "publish-date", "publish_date",
        "publication_date", "dc.date.issued", "dcterms.issued", "dc.date.created", "dcterms.created", "dcterms.date", "dc.date", "parsely-pub-date", "sailthru.date",
        "citation_publication_date", "citation_online_date", "article.published", "date")
LABEL = (r"(?:發布日期|發佈日期|發布時間|發佈時間|公告日期|刊登日期|發稿時間|上版日期|掲載日|公開日|公表日|報道発表日|등록일|게시일|입력|작성일|발행일자?|보도일|승인|"
         r"Published(?:\s+on)?|Posted(?:\s+on)?|Publication date|Date published|Release date|Release Date|Issued|Publié le|Date de publication|Ban hành|Ngày ban hành|발표일|배포일)")


def _day(y, m, d):
    try:
        x = dt.date(int(y), int(m), int(d))
    except ValueError:
        return None
    return x if 1995 <= x.year <= 2100 else None


def parse(s, zone=None):
    """The first full date in a piece of text. A UTC time stamp is moved to the site's own time zone when that is known."""
    s = str(s)
    m = re.search(r"(?<!\d)((?:19|20)\d\d)-(\d\d)-(\d\d)T(\d\d):\d\d(?::\d\d(?:\.\d+)?)?(?:Z|[+-]00:?00)(?!\d)", s)
    if m and zone is not None and _day(*m.groups()[:3]):
        return (dt.datetime(*map(int, m.groups())) + dt.timedelta(hours=zone)).date()
    for rx in (r"(?<!\d)((?:19|20)\d\d)\s*[-/.年년]\s*(\d{1,2})\s*[-/.月월]\s*(\d{1,2})(?!\d)", r"(?<!\d)((?:19|20)\d\d)([01]\d)([0-3]\d)(?!\d)"):
        for m in re.finditer(rx, s):
            if _day(*m.groups()):
                return _day(*m.groups())
    m = re.search(r"(?<!\d)(\d{1,2})(?:st|nd|rd|th)?\s+" + MONTH + r",?\s+((?:19|20)\d\d)", s, re.I)
    if m:
        return _day(m[3], MON[m[2][:3].lower()], m[1])
    m = re.search(MONTH + r"\s+(\d{1,2})(?:st|nd|rd|th)?,?\s+((?:19|20)\d\d)", s, re.I)
    if m:
        return _day(m[3], MON[m[1][:3].lower()], m[2])
    m = re.search(r"令和\s*(\d{1,2})\s*年\s*(\d{1,2})\s*月\s*(\d{1,2})\s*日", s)
    if m:
        return _day(2018 + int(m[1]), m[2], m[3])
    m = re.search(r"(?<!\d)(1[01]\d)\s*[-/.年]\s*(\d{1,2})\s*[-/.月]\s*(\d{1,2})(?!\d)", s)       # 民國
    if m and zone == 8:
        return _day(1911 + int(m[1]), m[2], m[3])
    return None


def from_url(url):
    p = urlsplit(url).path
    m = (re.search(r"/((?:20)\d\d)/(\d\d?)/(\d\d?)(?:/|$|[-_.])", p) or re.search(r"(?<!\d)(20\d\d)[-_](\d\d)[-_](\d\d)(?!\d)", p)
         or re.search(r"(?<!\d)(20[12]\d)([01]\d)([0-3]\d)(?=\d{0,8}(?:\D|$))", p))
    return _day(*m.groups()) if m else None


def plain(page):
    s = re.sub(r"(?is)<(script|style|noscript)\b.*?</\1>", " ", page)
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", s)))


def candidates(page, url):
    """[(via, date), ...] in order of trust."""
    host = (urlsplit(url).hostname or "").lower()
    zone = ZONE.get(host.rsplit(".", 1)[-1], 8 if TW_HOST.search(host) else None)      # tw.news.yahoo.com states UTC
    out = [("url", from_url(url))]
    ld = " ".join(re.findall(r"(?is)<script[^>]*application/ld\+json[^>]*>(.*?)</script>", page))
    article = re.search(r'"@type"\s*:\s*\[?\s*"[A-Za-z]*(?:Article|Posting|Report)"', ld)
    for m in re.finditer(r'"datePublished"\s*:\s*"([^"]+)"', ld[article.start():] if article else ld):
        out.append(("jsonld", parse(m[1], zone)))
        break
    metas = {}
    for tag in re.findall(r"(?is)<meta\b[^>]*>", page):
        k = re.search(r"(?i)\b(?:property|name|itemprop)\s*=\s*[\"']?([^\"'\s>]+)", tag)
        v = re.search(r"(?i)\bcontent\s*=\s*(?:\"([^\"]*)\"|'([^']*)')", tag)
        if k and v:
            metas.setdefault(k[1].lower(), v[1] or v[2] or "")
    for k in META:
        if parse(metas.get(k, ""), zone):
            out.append(("meta", parse(metas[k], zone)))
            break
    text = plain(page)
    tail = page[page.lower().rfind("<h1"):] if "<h1" in page.lower() else ""
    if tail:                                                             # the date line under the headline
        out.append(("page", parse(plain(re.sub(r"(?is)^.*?</h1>", "", tail, count=1)[:4000])[:220], zone)))
    m = re.search(r"(?is)<title\b[^>]*>(.*?)</title>", page)
    name = re.split(r"\s[|\-–:]\s|\s*\|\s*", html.unescape(m[1]).strip())[0][:60] if m else ""
    if len(name) > 7:
        for m in list(re.finditer(re.escape(name), text))[:5]:
            out.append(("page", parse(text[m.end():m.end() + 160], zone) or parse(text[max(0, m.start() - 40):m.start()], zone)))
    for m in list(re.finditer(LABEL + r"\s*[:：|]?\s*(.{0,40})", text))[:6]:
        dmy = re.match(r"[^0-9]{0,5}(\d{1,2})/(\d{1,2})/(20\d\d)", m[1])
        out.append(("page", _day(dmy[3], dmy[2], dmy[1]) if dmy else parse(m[1], zone)))
    m = re.search(r"(?is)<time\b[^>]*datetime\s*=\s*[\"']([^\"']+)", page)
    if m:
        out.append(("page", parse(m[1], zone)))
    return [(v, d) for v, d in out if d]


def published(page, url, not_after):
    """(via, date) of the first believable date: not after the day the site first had the item, and, when it is only read off the
    page text, not more than 90 days before that (an older one belongs to the page template or to a standing page)."""
    return next(((v, d) for v, d in candidates(page, url) if d <= not_after and (v != "page" or (not_after - d).days <= 90)), None)


def first_seen(path):
    """{normalized url: day the link first appeared in the feed file}, from the git history."""
    def git(*a):
        return subprocess.run(["git", *a], cwd=ROOT, capture_output=True).stdout.decode("utf-8", "replace")
    seen = {}
    for line in reversed(git("log", "--format=%H %cs", "--", path).splitlines()):
        rev, day = line.split()
        try:
            rows = json.loads(git("show", f"{rev}:{path}"))
        except ValueError:
            continue
        for e in rows:
            seen.setdefault(norm_url(e.get("url") or ""), dt.date.fromisoformat(day))
    return seen


def decode(raw, ctype=""):
    m = re.search(r"charset=([\w-]+)", ctype) or re.search(rb"charset=[\"']?([\w-]+)", raw[:3000])
    enc = (m[1].decode() if m and isinstance(m[1], bytes) else m[1] if m else "utf-8")
    try:
        return raw.decode(enc, "replace")
    except LookupError:
        return raw.decode("utf-8", "replace")


def get(url, cap=6_000_000):
    req = urllib.request.Request(quote(url, safe="%/:=&?~#+!$,;'@()*[]"), headers={
        "User-Agent": UA, "Accept": "text/html,application/xhtml+xml,application/pdf,*/*", "Accept-Encoding": "gzip", "Accept-Language": "en,zh-TW;q=0.8"})
    with urllib.request.urlopen(req, timeout=25) as r:
        b = r.read(cap)
        return r.status, r.headers.get("Content-Type", ""), zlib.decompressobj(31).decompress(b) if r.headers.get("Content-Encoding") == "gzip" else b


def fetch_all(urls, cache):
    """Pages into cache/pages, one line per url into cache/index.json. Returns the index."""
    (cache / "pages").mkdir(parents=True, exist_ok=True)
    f = cache / "index.json"
    idx = json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}
    lock, todo = threading.Lock(), {}
    for u in urls:
        if u not in idx:
            todo.setdefault(urlsplit(u).netloc, []).append(u)

    def host(h, us):
        rp, refused = urllib.robotparser.RobotFileParser(), 0
        try:
            rp.parse(get(f"{urlsplit(us[0]).scheme}://{h}/robots.txt")[2].decode("utf-8", "replace").splitlines())
        except Exception:                                # no robots.txt: nothing is forbidden
            rp = None
        for u in us:
            time.sleep(1.2)
            if rp and not rp.can_fetch("portfolio-hub-importer", u):
                rec = {"st": "robots"}
            elif refused >= 4:
                rec = {"st": "host-skip"}
            else:
                try:
                    st, ct, b = get(u)
                    (cache / "pages" / hashlib.sha1(u.encode()).hexdigest()[:14]).write_bytes(b)
                    rec, refused = {"st": st, "ct": ct}, 0
                except urllib.error.HTTPError as e:
                    rec = {"st": e.code}
                    refused += e.code in (401, 403, 406, 429, 503)
                except Exception as e:
                    rec = {"st": type(e).__name__}
                    refused += 1
            with lock:
                idx[u] = rec

    with ThreadPoolExecutor(24) as ex:
        list(ex.map(lambda kv: host(*kv), todo.items()))
    f.write_text(json.dumps(idx, ensure_ascii=False, indent=0), encoding="utf-8")
    return idx


def save(known, path=DATES):
    """One line per link, so a later run shows as a short diff."""
    rows = ",\n".join(f" {json.dumps(k, ensure_ascii=False)}: {json.dumps(v, ensure_ascii=False)}" for k, v in sorted(known.items()))
    path.write_text("{\n" + rows + "\n}\n", encoding="utf-8", newline="\n")


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("cache", type=Path)
    ap.add_argument("--feed", default="src/data/feed-muse.json")
    ap.add_argument("--limit", type=int, default=10**6)
    a = ap.parse_args(argv)
    sys.stdout.reconfigure(encoding="utf-8")
    if ROOT in a.cache.resolve().parents:
        ap.error("the cache folder must be outside the repository")
    known = json.loads(DATES.read_text(encoding="utf-8")) if DATES.exists() else {}
    feed = [e for e in json.loads((ROOT / a.feed).read_text(encoding="utf-8")) if e.get("url") and norm_url(e["url"]) not in known][: a.limit]
    weekly = {norm_url(e["url"]): e["date"] for e in json.loads((ROOT / "src/data/feed-weekly.json").read_text(encoding="utf-8")) if e.get("url")}
    seen = first_seen(a.feed)
    idx = fetch_all([e["url"] for e in feed], a.cache)
    count = {}
    for e in feed:
        k, u = norm_url(e["url"]), e["url"]
        have = e["date"] if len(e["date"]) == 10 else ""
        limit = seen.get(k, taipei_today())
        f, hit = a.cache / "pages" / hashlib.sha1(u.encode()).hexdigest()[:14], None
        if idx[u]["st"] == 200 and "pdf" not in idx[u].get("ct", "").lower() and f.exists():
            hit = published(decode(f.read_bytes(), idx[u].get("ct", "")), u, limit)
        elif from_url(u) and from_url(u) <= limit:          # the page did not open, its address still states the day
            hit = "url", from_url(u)
        w = weekly.get(k, "")
        if hit:
            known[k] = {"date": hit[1].isoformat(), "via": hit[0]}
        elif len(w) == 10 and have and w < have:
            known[k] = {"date": w, "via": "weekly"}
        elif have:
            known[k] = {"kind": "captured", "via": "none"}
        else:
            continue
        count[known[k]["via"]] = count.get(known[k]["via"], 0) + 1
    save(known)
    print(f"source_dates: {len(feed)} links read, {count}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
