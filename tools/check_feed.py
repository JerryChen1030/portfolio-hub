"""Check an automated feed update before it may merge without the owner (W-0430).

Checks one feed file (src/data/feed-vm.json or src/data/feed-muse.json) as it is on the PR head,
against the same file on the base commit:

  missing_url      url empty or not http(s)
  duplicate_url    the same normalized url twice in the file
  missing_date     date empty on an item whose kind is not "report"
  bad_date         date present but not YYYY, YYYY-MM or YYYY-MM-DD
  future_date      date later than today (Asia/Taipei), compared at the date's own precision
  email            e-mail address pattern in title, summary or source
  phone            phone number pattern in title, summary or source
  local_path       local or server path pattern in any text field
  worknote         internal working-note wording in title, summary or source
  added > 60, deleted > 5   (one PR is one source and one day)

The content checks run on items that are new or changed in this PR, so an older item that the
owner already merged does not block every later automated update; duplicate_url runs on the whole
file. Older findings are still counted and printed as "baseline" for the owner to see.

Usage:
  python -I tools/check_feed.py <feed path> [--base-ref <git ref>] [--today YYYY-MM-DD] [--json <out>]

Exit code: 0 all checks pass, 1 a check failed, 2 the input could not be read.
"""
import argparse
import datetime as dt
import json
import re
import subprocess
import sys
from pathlib import Path

ALLOWED_FILES = ("src/data/feed-vm.json", "src/data/feed-muse.json")
MAX_ADDED = 60
MAX_DELETED = 5
TEXT_FIELDS = ("title", "summary", "source")

EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}")
# Phone patterns need a leading + or 0, or a label, so dates (2026-12-10), years and counts
# (1,500) do not match. Same idea as the 12/14 manual check.
PHONE = re.compile(
    r"(?<![\d.])\+\d{1,3}[\s-]?\(?\d{1,4}\)?[\s-]?\d{3,4}[\s-]?\d{3,4}(?!\d)"
    r"|(?<![\d.,])\(?0\d{1,2}\)?[\s-]\d{3,4}[\s-]?\d{4}(?![\d,])"
    r"|(?<!\d)09\d{2}-?\d{3}-?\d{3}(?!\d)"
    r"|\(0\d{1,2}\)\d{6,8}(?!\d)"
    r"|(?<![\d.,])0[2-8]\d{7,8}(?![\d,])"
    r"|(?:電話|傳真|手機|Tel\.?|TEL|Phone|Fax)\s*[:：]\s*[\d+(]"
)
LOCAL_PATH = re.compile(
    r"(?<![A-Za-z])[A-Za-z]:[\\/]"
    r"|\\\\[A-Za-z0-9_.-]+\\"
    r"|file://"
    r"|(?<![A-Za-z0-9.])/(?:srv|home|tmp|Users|mnt|var|etc)/"
    r"|OneDrive"
    r"|WDA_KNOWLEDGE_ROOT|WDA_WORKFILES_ROOT"
)
# Working-note wording that must not reach the public site (same list as the 12/14 scan_final).
WORKNOTE = re.compile(
    r"待補|待確認|待查|待核|仍待|輿情|風險[：:【\s]*[低中高]|[低中高]風險[。；]|部方|單一媒體|單一來源"
    r"|週掃|晨掃|收錄|官方原文|本則|本件|來源為|本署|業務單位|業務相關|重要性|需留意|須留意|值得關注"
    r"|對我國|啟示|本地驗證|分開判讀|應分清|未見新增|底本|其餘內容|核心結論|為準|投資依據|參考性資訊"
    r"|未載|做了什麼|據標題|報導標題|來源品質|宜待|個人說法|僅見|已報過|評價|指控|未覓得|取得核對"
)
DATE = re.compile(r"^(\d{4})(?:-(\d{2})(?:-(\d{2}))?)?$")


def taipei_today():
    return (dt.datetime.now(dt.timezone.utc) + dt.timedelta(hours=8)).date()


TRACKING = re.compile(r"^(utm_[a-z]+|fbclid|gclid|mc_cid|mc_eid|ref|ref_src|spm)$", re.I)


def norm_url(url):
    """Same article, same key: scheme, www., tracking parameters, trailing / and index pages ignored."""
    u = url.strip().split("#", 1)[0]
    m = re.match(r"^https?://([^/?]+)([^?]*)(?:\?(.*))?$", u, re.I)
    if not m:
        return u
    host = m.group(1).lower()
    host = host[4:] if host.startswith("www.") else host
    path = re.sub(r"/(index|default)\.(html?|php|aspx?)$", "", m.group(2), flags=re.I).rstrip("/")
    params = sorted(p for p in (m.group(3) or "").split("&") if p and not TRACKING.match(p.split("=", 1)[0]))
    return f"https://{host}{path}" + ("?" + "&".join(params) if params else "")


def parse_date(s):
    """Return (precision, tuple) or None when the format is wrong."""
    m = DATE.match(s)
    if not m:
        return None
    y, mo, d = m.group(1), m.group(2), m.group(3)
    try:
        if d:
            dt.date(int(y), int(mo), int(d))
            return 3, (int(y), int(mo), int(d))
        if mo:
            if not 1 <= int(mo) <= 12:
                return None
            return 2, (int(y), int(mo))
        return 1, (int(y),)
    except ValueError:
        return None


def is_future(parsed, today):
    prec, val = parsed
    ref = (today.year, today.month, today.day)[:prec]
    return val > ref


def load_items(text, label):
    data = json.loads(text)
    if not isinstance(data, list) or not all(isinstance(e, dict) for e in data):
        raise ValueError(f"{label}: expected a JSON list of objects")
    return data


def git_show(ref, path):
    r = subprocess.run(["git", "show", f"{ref}:{path}"], capture_output=True)
    if r.returncode != 0:
        return None
    return r.stdout.decode("utf-8")


def item_findings(e, today):
    found = []
    kind = str(e.get("kind", ""))
    url = str(e.get("url") or "")
    if not re.match(r"^https?://\S+$", url.strip()):
        found.append(("missing_url", url))
    date = str(e.get("date") or "").strip()
    if not date:
        if kind != "report":
            found.append(("missing_date", ""))
    else:
        parsed = parse_date(date)
        if parsed is None:
            found.append(("bad_date", date))
        elif is_future(parsed, today):
            found.append(("future_date", date))
    for f in TEXT_FIELDS:
        v = str(e.get(f) or "")
        for name, rx in (("email", EMAIL), ("phone", PHONE), ("worknote", WORKNOTE)):
            m = rx.search(v)
            if m:
                found.append((name, f"{f}: {v[max(0, m.start() - 20):m.end() + 10]}"))
    for f, v in e.items():
        if isinstance(v, str):
            m = LOCAL_PATH.search(v)
            if m:
                found.append(("local_path", f"{f}: {v[max(0, m.start() - 20):m.end() + 10]}"))
    return found


def check(head_items, base_items, today):
    base_by_id = {str(e.get("id")): e for e in base_items}
    head_ids = [str(e.get("id")) for e in head_items]
    result = {"counts": {}, "findings": [], "baseline": [], "added": 0, "deleted": 0, "changed": 0}
    if len(set(head_ids)) != len(head_ids) or any(i in ("", "None") for i in head_ids):
        result["findings"].append({"check": "bad_id", "id": "*", "detail": "ids missing or not unique"})
    added = [i for i in head_ids if i not in base_by_id]
    deleted = [i for i in base_by_id if i not in set(head_ids)]
    result["added"], result["deleted"] = len(added), len(deleted)
    touched = set(added)
    for e in head_items:
        i = str(e.get("id"))
        if i in base_by_id and base_by_id[i] != e:
            touched.add(i)
            result["changed"] += 1
    for e in head_items:
        i = str(e.get("id"))
        for name, detail in item_findings(e, today):
            rec = {"check": name, "id": i, "detail": detail}
            (result["findings"] if i in touched else result["baseline"]).append(rec)
    seen = {}
    for e in head_items:
        u = norm_url(str(e.get("url") or ""))
        if u:
            seen.setdefault(u, []).append(str(e.get("id")))
    for u, ids in seen.items():
        if len(ids) > 1:
            result["findings"].append({"check": "duplicate_url", "id": ",".join(ids), "detail": u})
    if len(added) > MAX_ADDED:
        result["findings"].append({"check": "too_many_added", "id": "*", "detail": f"{len(added)} > {MAX_ADDED}"})
    if len(deleted) > MAX_DELETED:
        result["findings"].append({"check": "too_many_deleted", "id": "*", "detail": f"{len(deleted)} > {MAX_DELETED}"})
    for rec in result["findings"]:
        result["counts"][rec["check"]] = result["counts"].get(rec["check"], 0) + 1
    result["status"] = "FAIL" if result["findings"] else "PASS"
    return result


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("feed")
    ap.add_argument("--base-ref")
    ap.add_argument("--today")
    ap.add_argument("--json")
    a = ap.parse_args(argv)
    sys.stdout.reconfigure(encoding="utf-8")
    path = a.feed.replace("\\", "/")
    if path not in ALLOWED_FILES:
        print(f"check_feed: {path} is not one of {', '.join(ALLOWED_FILES)}", file=sys.stderr)
        return 2
    try:
        head_items = load_items(Path(path).read_text(encoding="utf-8"), "head")
        base_text = git_show(a.base_ref, path) if a.base_ref else None
        base_items = load_items(base_text, "base") if base_text else []
        today = dt.date.fromisoformat(a.today) if a.today else taipei_today()
    except (OSError, ValueError) as exc:
        print(f"check_feed: cannot read input: {exc}", file=sys.stderr)
        return 2
    r = check(head_items, base_items, today)
    r.update({"file": path, "today": today.isoformat(), "items": len(head_items)})
    if a.json:
        Path(a.json).write_text(json.dumps(r, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"check_feed {path}: {r['status']}  items {len(head_items)}  added {r['added']}  "
          f"deleted {r['deleted']}  changed {r['changed']}  baseline findings {len(r['baseline'])}")
    # Only check names and ids go to the (public) log; details stay in the --json file.
    for rec in r["findings"]:
        print(f"  FAIL {rec['check']} [{rec['id']}]")
    return 1 if r["findings"] else 0


if __name__ == "__main__":
    sys.exit(main())
