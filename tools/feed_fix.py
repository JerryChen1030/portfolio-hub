"""Corrections that must survive a rebuild of the feed files (W-0460-16).

feed-muse.json, feed-vm.json, feed-weekly.json, feed-apec.json and feed-research.json are written by importers. A correction made
in those files is lost the next time an importer runs, so corrections live here and every importer calls apply() last:

  tools/feed_fixes.json   {"<normalized url>": {"set": {"title": ..., "summary": ..., "source": ...}, "why": "...", "for": [titles]}}
                          text read against the original article by a person or by Claude; "summary": "" takes a bad summary away.
                          "line", "tags" and "doc_type" correct the category; they are set before the text rules run, and a line
                          other than "gov" has no region
  tools/feed_dates.json   {"<normalized url>": {"date": "2026-11-04", "via": ..., "for": [titles]} or {"kind": "captured", ...}}   (source_dates.py; "note": how a date was worked out)
  tools/feed_text.py      rules for numerals, economies, currencies and short names; not run on a field that a fix has set
  tools/source_names.json {"<host without www.>": "<name of the publisher>"}: a source that is only the host of the link is shown by its name;
                          a host that is not in the list stays as it is
  summary_problem()       a summary that repeats the title or says nothing is not shown; the entry itself stays

"for" holds the titles the correction was made for. When an importer brings another title for the same link (a standing page with new
content), the old correction is not applied and the entry is reported as "stale": read the page again and renew the correction.
These files must exist: without them an importer would write every corrected error back, so a missing file stops the run.
A Muse item whose link is not in feed_dates.json yet has only the day it was collected; it is marked "captured" until source_dates.py has run.
A year or a month (2017, 2026-11) is when the document came out, never a day of collection, and is not marked.
A summary that starts with "<source> 12月8日報導" where that is the day the item was collected follows the corrected date.
A summary that starts with "12月3日，" where the article came out 31 days or more before that, and nothing in it says the event was still to come,
has the month of the daily brief instead of its own: the day is taken away, the right month is not guessed, and the entry is listed in "warnings".
A day 2 to 30 days later may be a real one (a notice sent before the event), so it is only listed.
A VM item whose page could not be read ("again" or "refused" in feed_dates.json) keeps the date the VM gave.

Nothing here removes an entry. A link is changed only when it is dead and the rule gives "link": the same document at another official address.
apply() gives the same result when it is run again.

Usage: python -I tools/feed_fix.py [--check] [--report <out.json>]
  applies everything to the feed files as they are (no importer input needed); --check writes nothing and exits 1 when a file would change.
"""
import argparse
import datetime as dt
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from check_feed import norm_url  # noqa: E402
from feed_text import HOSTS, core, host_of, say_where, summary_problem, tidy, warnings  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
FIXES, DATES, NAMES = (ROOT / "tools" / f"{n}.json" for n in ("feed_fixes", "feed_dates", "source_names"))
FEEDS = {"muse": 1, "vm": 1, "weekly": 2, "apec": 1, "research": 1}         # file -> JSON indent, as its importer writes it
CATEGORY = ("line", "tags", "doc_type")
FIELDS = {"title", "summary", "source", "region", *CATEGORY}                   # "region": "" takes a wrong region away


LEAD_DAY = re.compile(r"^([^。]{0,45}?)(?:於 ?)?(?:20[0-9]{2}年)?(1[0-2]|[1-9])月([0-9]{1,2})日(?:更新)?(報導|發布|公布|更新|發表|刊出|刊登)")


LATE_DAY = re.compile(r"^\s*((1[0-2]|0?[1-9])\s*月\s*(3[01]|[12][0-9]|0?[1-9])\s*日)\s*[，,]\s*")
# said of something still to come. "，將…移入" after what was decided only moves the object forward, so a 將 behind a comma counts before a verb or a day only
TO_COME = re.compile(r"^將|(?<!，)將|，將(?:於|在|自|從|舉|召|開|實施|施行|生效|上路|啟|辦|推出|公布|發布)|預定|預計|預告|(?<![模虛比])擬|計畫於|[起始](?:施行|實施|適用)|生效|上路|即將|[訂定]於|登場|截止|報名|開跑")


def load(path):
    if not path.exists():
        raise FileNotFoundError(f"{path} is missing: without it the corrections made by hand would be lost, so nothing is written")
    d = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(d, dict) or not d:
        raise ValueError(f"{path.name}: expected a JSON object with entries")
    return d


def loose(title):
    return re.sub("臺灣|新臺幣|大陸|(?:澳門|新加坡|[港澳加紐美])(?=元)|(?<=澳)門", "", core(title))


def is_for(rule, e, fix):
    """Whether the correction was made for this content. e: the entry after tidy()."""
    if "for" not in rule:
        return True
    known = {loose(tidy({**e, "title": t})["title"]) for t in rule["for"]} | {loose(fix.get("title") or "")} - {""}
    title = loose(e["title"])
    return title in known or any(title == where + t for where in ("美國", "臺灣", *HOSTS.values()) for t in known)      # say_where() may have put 美國： in front


def follow_date(e, was):
    """The day an item was collected, written in its summary as the day of publication: the corrected day, or none for a news report."""
    m = LEAD_DAY.match(e.get("summary") or "")
    if m and len(was) == 10 and (was != e["date"] or e.get("dateKind") == "captured") and (int(m[2]), int(m[3])) == (int(was[5:7]), int(was[8:])):
        known = e.get("dateKind") != "captured" and len(e["date"]) == 10
        day = f"{int(e['date'][5:7])}月{int(e['date'][8:])}日" if known and m[4] not in ("報導", "更新") else ""
        e["summary"] = m[1].rstrip() + day + m[4] + e["summary"][m.end():]


def late_day(e):
    """(the day a summary starts with, how many days after publication it is) when that is more than one day, or None. The day is taken away from 31 days on."""
    m = LATE_DAY.match(e.get("summary") or "")
    if not m or len(e["date"]) != 10 or TO_COME.search(e["summary"][m.end():]):
        return None
    out, days = dt.date.fromisoformat(e["date"]), {}
    for y in (out.year - 1, out.year, out.year + 1):
        try:
            days[y] = (dt.date(y, int(m[2]), int(m[3])) - out).days
        except ValueError:                      # 2月29日
            continue
    if -180 <= days.get(out.year - 1, -999) <= 0:
        return None                             # published in the first months of a year about something late in the year before
    late = days.get(out.year, 0)
    if late < -183 and days.get(out.year + 1, 0) <= 92:
        late = days.get(out.year + 1, 0)
    if late > 30:
        e["summary"] = e["summary"][m.end():]
    return (m[1], late) if late > 1 else None


def name_source(e, names):
    """The publisher's name in place of a source that is only the host name of the link."""
    host = host_of(e).removeprefix("www.")
    if str(e.get("source") or "").lower().removeprefix("www.") == host and host in names:
        e["source"] = names[host]


def lead_differs(e):
    """The summary gives another day of publication than the date of the entry."""
    m = LEAD_DAY.match(e.get("summary") or "")
    return bool(m and len(e["date"]) == 10 and (int(m[2]), int(m[3])) != (int(e["date"][5:7]), int(e["date"][8:])))


def apply(entries, fixes=None, dates=None):
    """The entries with every correction applied, and {"held": summaries not shown, "warnings": things to look at,
    "stale": entries whose correction was made for another title and was not applied}."""
    fixes = load(FIXES) if fixes is None else fixes
    dates = load(DATES) if dates is None else dates
    names = load(NAMES)
    fixes = fixes | {norm_url(r["link"]): r for r in fixes.values() if "link" in r}
    held, warn, stale = [], [], []
    for e in entries:
        key = norm_url(str(e.get("url") or ""))
        fix = fixes.get(key, {}).get("set", {})
        if set(fix) - FIELDS:
            raise ValueError(f"feed_fixes.json {key}: only {', '.join(sorted(FIELDS))} can be set")
        before = dict(e)
        e.update({k: fix[k] for k in CATEGORY if k in fix})                    # the text rules read the line
        tidy(e)
        was, day = e["date"], dates.get(key)
        old = [n for n, r in (("text", fixes.get(key)), ("date", day)) if r and not is_for(r, e, fix)]
        if old:
            stale.append({"id": e["id"], "url": e.get("url"), "title": e["title"], "what": old})
            fix, day = {} if "text" in old else fix, None if "date" in old else day
            if "text" in old:
                e.clear()
                e.update(before)
                tidy(e)
        e.update({k: v for k, v in fix.items() if k not in CATEGORY})
        name_source(e, names)
        if fix and fixes[key].get("link"):
            e["url"] = fixes[key]["link"]
        if fix.get("region") == "" or ("line" in fix and e["line"] != "gov"):
            e.pop("region", None)
        if day and day.get("date"):
            e["date"] = day["date"]
            e.pop("dateKind", None)
        elif len(e["date"]) == 10 and ((day and day.get("kind") == "captured" and not (e["id"].startswith("vm-") and day.keys() & {"again", "refused"})) or (not day and re.fullmatch("m[0-9]+", e["id"]))):
            e["dateKind"] = "captured"
        if day and "summary" not in fix:
            follow_date(e, was)
        late = late_day(e) if day and day.get("date") and "summary" not in fix else None
        if late:
            warn.append({"id": e["id"], "title": e["title"], "what": "摘要開頭的日期晚於刊登日，" + ("已拿掉" if late[1] > 30 else "請看原文"), "was": late[0]})
        why = summary_problem(e) if "summary" not in fix else ""
        if why:
            held.append({"id": e["id"], "url": e.get("url"), "title": e["title"], "why": why, "summary": e["summary"]})
            e["summary"] = ""
            if "title" not in fix:
                say_where(e)                # the economy may have been named in the summary only
        if not e.get("summary"):
            e.pop("summary", None) if e["id"].startswith("apec-") else e.update(summary="")
        if lead_differs(e):
            warn.append({"id": e["id"], "title": e["title"], "what": "摘要開頭的發布日和日期欄不同"})
        warn += [{"id": e["id"], "title": e["title"], "what": w} for w in warnings(e)]
    return entries, {"held": held, "warnings": warn, "stale": stale}


def say(rep):
    """The importer's own log line."""
    n = {}
    for w in rep["warnings"]:
        n[w["what"]] = n.get(w["what"], 0) + 1
    print(f"feed_fix: summaries held back {len(rep['held'])}; warnings {n}; corrections not applied because the title changed {len(rep['stale'])}")
    for h in rep["stale"]:
        print(f"  stale {h['id']} ({'+'.join(h['what'])}): {h['title']} {h['url']}", file=sys.stderr)
    for h in rep["held"]:
        print(f"  held {h['id']}: {h['why']}", file=sys.stderr)


def render(path, entries):
    """The text of a feed file after apply(), and the report."""
    rows, rep = apply(entries)
    weekly = path.stem == "feed-weekly"
    rows.sort(key=(lambda e: (e["date"], e["id"])) if weekly else (lambda e: e["date"]), reverse=True)
    return json.dumps(rows, ensure_ascii=False, indent=FEEDS[path.stem.removeprefix("feed-")]) + "\n", rep


def write_feed(path, entries):
    """How every importer writes its feed file."""
    text, rep = render(path, entries)
    path.write_text(text, encoding="utf-8", newline="\n")
    say(rep)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--report", type=Path)
    a = ap.parse_args(argv)
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    changed, rep = [], {}
    for name in FEEDS:
        f = ROOT / "src" / "data" / f"feed-{name}.json"
        before = f.read_text(encoding="utf-8")
        after, rep[name] = render(f, json.loads(before))
        if after != before:
            changed.append(name)
            if not a.check:
                f.write_text(after, encoding="utf-8", newline="\n")
        print(name, "changed" if after != before else "same", end="; ")
        say(rep[name])
    if a.report:
        a.report.write_text(json.dumps(rep, ensure_ascii=False, indent=1), encoding="utf-8")
    return 1 if a.check and changed else 0


if __name__ == "__main__":
    sys.exit(main())
