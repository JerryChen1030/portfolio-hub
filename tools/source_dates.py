"""Find the date the original article was published, for the links of a feed file (W-0460-16).

Muse and the weekly report sometimes give the day an item was collected instead of the day it was published. This tool
reads each page once and writes what it finds to tools/feed_dates.json, which feed_fix.py applies after every import, so
the corrected date survives a rebuild:

  {"<normalized url>": {"date": "2026-11-04", "via": "jsonld"}}       the page (or its address) states the day it was published
  {"<normalized url>": {"kind": "captured", "via": "none"}}           no date found anywhere: the site shows it as 收錄日
  {... "via": "none", "again": true}                                  the page did not answer or could not be read; it is asked again for a week after the link came in
  {... "via": "none", "refused": true}                                the site or its robots.txt said no; asked again only with --refused (another machine may be let in)

Where a date is taken from, in this order: released ("Publicly Released: ..."), label (the one date next to 發布日期, 등록일,
Publication date ...), jsonld (datePublished), meta (article:published_time and
similar), url (/2026/11/04/ or 20261104 in the address), page (the line under the headline, a date next to 發布日期, 등록일,
Published ..., or <time>). An address often holds the day the text was filed: when the page says a day one or two later, the page is right.
A time stamp in UTC is moved to the place of publication (site_zone()).
The page of an event tells when the event was announced, not when anything was published, so it is not used.
A date after the day the site first had the item (git history) is an update or an event, and is not used.
When no page date is found and the weekly report has the same link with an earlier full date, that date is used (via: weekly).

It asks politely: robots.txt is honoured (a refusal of robots.txt itself is a no for the host; no answer: not this time), one request per host at a time, at least 1.2 seconds apart, and a host that
refuses four times in a row is left alone. Nothing is done to get around a refusal.

Usage: python -I tools/source_dates.py <cache folder> [--feed src/data/feed-muse.json] [--limit N] [--minutes M] [--refused]
Only links that are not in tools/feed_dates.json yet are read (and those marked "again"). No page is asked for after M minutes; what is
left is not written down and is read by the next run. tools/dates_daily.sh runs this every day. The cache folder keeps the pages and must be outside the repository.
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
UA = "Mozilla/5.0 (compatible; link-check)"
MON = {m: i for i, m in enumerate("jan feb mar apr may jun jul aug sep oct nov dec".split(), 1)}
MONTH = r"(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\.?"
# hours ahead of UTC where the site is published; an hour of summer time is ignored
ZONE = {"tw": 8, "hk": 8, "mo": 8, "cn": 8, "sg": 8, "my": 8, "ph": 8, "kr": 9, "jp": 9, "vn": 7, "th": 7, "id": 7, "in": 5.5, "bd": 6, "au": 10, "nz": 12, "uk": 0, "ie": 0, "pt": 0,
        "ca": -5, "gov": -5, "mil": -5, "pe": -5, "cl": -4, "br": -3, "mx": -6,
        **dict.fromkeys("eu de fr be nl ch at it es se no dk pl cz".split(), 1), "fi": 2}
HOST_ZONE = {"weforum.org": 1, "ilo.org": 1, "oecd.org": 1, "unesco.org": 1, "iom.int": 1, "who.int": 1, "newerakorea.com": 9, "asean.org": 7, "adb.org": 8, "scmp.com": 8, "straitstimes.com": 8, "channelnewsasia.com": 8,
             "bernama.com": 8, "brookings.edu": -5, "worldbank.org": -5, "imf.org": -5}
LANG_ZONE = {"ko": 9, "ja": 9, "zh": 8, "vi": 7, "th": 7, "id": 7, "ms": 8, "de": 1, "it": 1, "nl": 1, "pl": 1, "sv": 1, "da": 1, "nb": 1, "no": 1, "fi": 2}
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
    if m and zone is not None and _day(*m.groups()[:3]) and int(m[4]) < 24:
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
    m = (re.search(r"/(20\d\d)([01]\d)/([0-3]\d)/", p)                                      # info.gov.hk: the number after it is the day before
         or re.search(r"/((?:20)\d\d)/(\d\d?)/(\d\d?)(?:/|$|[-_.])", p) or re.search(r"(?<!\d)(20\d\d)[-_](\d\d)[-_](\d\d)(?!\d)", p)
         or re.search(r"(?<!\d)(20[12]\d)([01]\d)([0-3]\d)(?=\d{0,8}(?:\D|$))", p))
    return _day(*m.groups()) if m else None


def plain(page):
    s = re.sub(r"(?is)<(script|style|noscript)\b.*?(?:</\1>|\Z)", " ", page)
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", s)))


def site_zone(page, url):
    """Hours ahead of UTC at the place of publication: from the country domain, a known site, or the language of the page. None: not known."""
    host = (urlsplit(url).hostname or "").lower()
    known = next((z for h, z in HOST_ZONE.items() if host == h or host.endswith("." + h)), ZONE.get(host.rsplit(".", 1)[-1], 8 if TW_HOST.search(host) else None))      # tw.news.yahoo.com states UTC
    m = re.search(r"(?is)<html\b[^>]*\blang\s*=\s*[\"']?([a-z]{2})", page[:5000])
    return known if known is not None else LANG_ZONE.get(m[1].lower()) if m else None


def stamp(s, zone):
    """The day of a machine-readable date, in the zone of the site."""
    m = re.search(r"((?:19|20)\d\d)-(\d\d)-(\d\d)[T ](\d\d):(\d\d)(?::\d\d(?:\.\d+)?)?\s*(Z|[+-]\d\d:?\d\d)(?!\d)", str(s))
    if not m or zone is None or not _day(*m.groups()[:3]) or int(m[4]) > 23 or int(m[5]) > 59:
        return parse(s, zone)
    given = dt.datetime(*map(int, m.groups()[:5]))
    local = given + dt.timedelta(hours=zone)
    if local.date() == given.date() or not re.fullmatch(r"Z|[+-]00:?00", m[6]):          # its own offset: already the time of the place
        return given.date()
    return local.date()


def candidates(page, url):
    """[(via, date), ...] in order of trust."""
    if re.search(r"/events?/", urlsplit(url).path):
        return []
    zone, text = site_zone(page, url), plain(page)
    m = re.search(r"Publicly Released:?\s*(.{0,24})", text)
    out = [("released", parse(m[1]))] if m else []
    said = {_day(d[3], d[2], d[1]) if (d := re.match(r"[^0-9]{0,5}(\d{1,2})/(\d{1,2})/(20\d\d)", x)) else parse(x, zone) for x in re.findall(LABEL + r"\s*[:：|]?\s*(.{0,24})", text)} - {None}
    if len(said) == 1:                                                   # the page says in words when it was published, and says it once
        out.append(("label", said.pop()))
    ld = " ".join(re.findall(r"(?is)<script[^>]*application/ld\+json[^>]*>(.*?)</script>", page))
    article = re.search(r'"@type"\s*:\s*\[?\s*"[A-Za-z]*(?:Article|Posting|Report)"', ld)
    for m in re.finditer(r'"datePublished"\s*:\s*"([^"]+)"', ld[article.start():] if article else ld):
        out.append(("jsonld", stamp(m[1], zone)))
        break
    metas = {}
    for tag in re.findall(r"(?is)<meta\b[^>]*>", page):
        k = re.search(r"(?i)\b(?:property|name|itemprop)\s*=\s*[\"']?([^\"'\s>]+)", tag)
        v = re.search(r"(?i)\bcontent\s*=\s*(?:\"([^\"]*)\"|'([^']*)')", tag)
        if k and v:
            metas.setdefault(k[1].lower(), v[1] or v[2] or "")
    for k in META:
        if parse(metas.get(k, "")):
            out.append(("meta", stamp(metas[k], zone)))
            break
    out.append(("url", from_url(url)))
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
        out.append(("page", stamp(m[1], zone)))
    urls = [(v, d) for v, d in out if v == "url" and d]
    if urls and zone is None:                                            # UTC stamp, place not known: the address has the local day
        out = [urls[0] if v in ("jsonld", "meta") and d and (urls[0][1] - d).days == 1 else (v, d) for v, d in out]
    if urls:                                                             # filed late in the evening, published the next day
        later = [d for v, d in out if v == "page" and d and 0 < (d - urls[0][1]).days <= 2]
        out = [("page", later[0]) if x == urls[0] and later else x for x in out]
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
    except (LookupError, UnicodeError):      # an unknown name, or one that is no text encoding (idna, undefined)
        return raw.decode("utf-8", "replace")


def get(url, cap=6_000_000, seconds=60):
    """One page. A server that sends it drop by drop is given up after `seconds`."""
    req = urllib.request.Request(quote(url, safe="%/:=&?~#+!$,;'@()*[]"), headers={
        "User-Agent": UA, "Accept": "text/html,application/xhtml+xml,application/pdf,*/*", "Accept-Encoding": "gzip", "Accept-Language": "en,zh-TW;q=0.8"})
    with urllib.request.urlopen(req, timeout=25) as r:
        b, end = b"", time.monotonic() + seconds
        while len(b) < cap and (part := r.read1(min(65536, cap - len(b)))):
            b += part
            if time.monotonic() > end:
                raise TimeoutError
        return r.status, r.headers.get("Content-Type", ""), zlib.decompressobj(31).decompress(b, cap) if r.headers.get("Content-Encoding") == "gzip" else b


def fetch_all(urls, cache, until=float("inf")):
    """Pages into cache/pages, one line per url into cache/index.json. Returns the index; a url that was not asked for before
    `until` (time.monotonic()) is not in it."""
    (cache / "pages").mkdir(parents=True, exist_ok=True)
    f = cache / "index.json"
    idx = json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}
    idx = {u: r for u, r in idx.items() if r["st"] == 200}              # what failed is asked for again
    lock, todo = threading.Lock(), {}
    for u in urls:
        if u not in idx:
            todo.setdefault(urlsplit(u).netloc, []).append(u)

    def host(h, us):
        rp, refused, no = urllib.robotparser.RobotFileParser(), 0, None
        if time.monotonic() >= until:
            return
        try:
            rp.parse(get(f"{urlsplit(us[0]).scheme}://{h}/robots.txt")[2].decode("utf-8", "replace").splitlines())
        except Exception as e:                           # 404 and the like: no robots.txt, nothing is forbidden
            rp, code = None, getattr(e, "code", 599)
            no = "robots" if code in (401, 403) else "robots-later" if code == 429 or code >= 500 else None
        for u in us:
            if not no:
                time.sleep(1.2)
            if time.monotonic() >= until:
                return
            if no or (rp and not rp.can_fetch("link-check", u)):
                rec = {"st": no or "robots"}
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


REFUSED = (401, 403, 406, "robots")


def silent(st):
    """The page did not answer this time, or was not asked for (host-skip). A refusal (401, 403, 406, robots) is an answer."""
    return st != "robots" and (not isinstance(st, int) or st == 429 or st >= 500)


def save(known, path=DATES):
    """One line per link, so a later run shows as a short diff."""
    rows = ",\n".join(f" {json.dumps(k, ensure_ascii=False)}: {json.dumps(v, ensure_ascii=False)}" for k, v in sorted(known.items()))
    path.write_text("{\n" + rows + "\n}\n", encoding="utf-8", newline="\n")


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("cache", type=Path)
    ap.add_argument("--feed", default="src/data/feed-muse.json")
    ap.add_argument("--limit", type=int, default=10**6)
    ap.add_argument("--minutes", type=float, default=float("inf"))
    ap.add_argument("--refused", action="store_true")
    a = ap.parse_args(argv)
    until = time.monotonic() + 60 * a.minutes
    sys.stdout.reconfigure(encoding="utf-8")
    if ROOT in a.cache.resolve().parents:
        ap.error("the cache folder must be outside the repository")
    known = json.loads(DATES.read_text(encoding="utf-8")) if DATES.exists() else {}
    seen, today = first_seen(a.feed), taipei_today()

    def due(k):
        return k not in known or (a.refused and "refused" in known[k]) or ("again" in known[k] and (today - seen.get(k, today)).days < 7)
    feed = [e for e in json.loads((ROOT / a.feed).read_text(encoding="utf-8")) if e.get("url") and due(norm_url(e["url"]))][: a.limit]
    weekly = {norm_url(e["url"]): e["date"] for e in json.loads((ROOT / "src/data/feed-weekly.json").read_text(encoding="utf-8")) if e.get("url")}
    idx = fetch_all([e["url"] for e in feed], a.cache, until)
    count, left = {}, [e for e in feed if e["url"] not in idx]
    for e in feed:
        if e["url"] not in idx:
            continue
        k, u = norm_url(e["url"]), e["url"]
        have = e["date"] if len(e["date"]) == 10 else ""
        limit = seen.get(k, today)
        f, hit, st = a.cache / "pages" / hashlib.sha1(u.encode()).hexdigest()[:14], None, idx[u]["st"]
        if st == 200 and "pdf" not in idx[u].get("ct", "").lower() and f.exists():
            try:
                hit = published(decode(f.read_bytes(), idx[u].get("ct", ""))[:1_500_000], u, limit)
            except Exception as x:                          # one bad page must not stop the others
                st = type(x).__name__
        elif from_url(u) and from_url(u) <= limit:          # the page did not open, its address still states the day
            hit = "url", from_url(u)
        w = weekly.get(k, "")
        if hit:
            known[k] = {"date": hit[1].isoformat(), "via": hit[0]}
        elif len(w) == 10 and have and w < have:
            known[k] = {"date": w, "via": "weekly"}
        else:                                               # an entry with a year or a month keeps it unmarked, see feed_fix.py
            known[k] = {"kind": "captured", "via": "none"} | ({"again": True} if silent(st) else {"refused": True} if st in REFUSED else {})
        if st != 200:
            print(f"  {st}: {u}")
        known[k]["for"] = [e["title"]]                      # the content this date belongs to, see feed_fix.py
        count[known[k]["via"]] = count.get(known[k]["via"], 0) + 1
    save(known)
    print(f"source_dates: {len(feed) - len(left)} links read, {count}; {len(left)} left for the next run")
    return 0


if __name__ == "__main__":
    sys.exit(main())
