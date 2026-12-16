"""Rebuild src/data/feed-muse.json from a Muse hub export without a hand-made classification (W-0430).

The manual importer (import_hub_export.py) needs a classification file keyed by export position
(m001, m002, ...), made on the PC. The scheduled workflow has no such file, so this tool keys on
the original-article url instead:

  - an export item whose url is already on the site keeps that entry's id, line, tags, doc_type
    and region; title, summary, source and date are refreshed from the export;
  - an export item with a new url has no classification: it is left out and listed under
    "unclassified" for the owner (the PR is then marked needs-owner and not merged automatically);
  - a site entry whose url is no longer in the export is dropped (counted as deleted; check_feed
    stops the merge when more than 5 are deleted);
  - site entries without a url are kept as they are (they cannot be matched).

Filters are the same as import_hub_export.py: public fields only, report wins over an entry with
the same url, items without a usable date and items dated after --today are skipped.

Usage:
  python -I tools/auto_muse_feed.py <hub-export.json> [--today YYYY-MM-DD] [--report <out.json>]

Exit code: 0 written (see the report for unclassified items), 2 the input could not be read.
"""
import argparse
import datetime as dt
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from check_feed import norm_url, taipei_today  # noqa: E402
from import_hub_export import norm_date, short_source  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "src" / "data" / "feed-muse.json"


def build(export, current, today):
    by_url = {}
    for e in current:
        if e.get("url"):
            by_url.setdefault(norm_url(e["url"]), e)
    report_urls = {norm_url(x["url"]) for x in export if x.get("kind") == "report" and x.get("url")}
    out, unclassified, skipped, used = [], [], [], set()
    for x in export:
        url = str(x.get("url") or "").strip()
        if not re.match(r"^https?://", url):
            skipped.append((x.get("title", ""), "沒有原文網址"))
            continue
        key = norm_url(url)
        if x.get("kind") == "entry" and key in report_urls:
            skipped.append((url, "與報告同網址，留報告"))
            continue
        date = norm_date(x.get("date") if x.get("kind") == "entry" else x.get("published"))
        if not date:
            skipped.append((url, "沒有日期"))
            continue
        if date > today.isoformat()[: len(date)]:
            skipped.append((url, f"日期 {date} 晚於 {today.isoformat()}"))
            continue
        if key in used:
            skipped.append((url, "匯出內重複網址"))
            continue
        old = by_url.get(key)
        if old is None:
            unclassified.append({"url": url, "title": str(x.get("title", "")).strip(), "date": date})
            continue
        used.add(key)
        e = {
            "id": old["id"],
            "kind": "report" if x.get("kind") == "report" else "news",
            "line": old["line"],
            "tags": old["tags"],
            "doc_type": old["doc_type"],
            "date": date,
            "source": short_source(x.get("source") if x.get("kind") == "entry" else x.get("institution")),
            "title": str(x.get("title", "")).strip(),
            "summary": str(x.get("summary") or "").strip(),
        }
        if old.get("region"):
            e["region"] = old["region"]
        e["url"] = url
        out.append(e)
    out.extend(e for e in current if not e.get("url"))
    out.sort(key=lambda e: e["date"], reverse=True)
    return out, unclassified, skipped


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("export")
    ap.add_argument("--today")
    ap.add_argument("--report")
    a = ap.parse_args(argv)
    sys.stdout.reconfigure(encoding="utf-8")
    try:
        export = json.loads(Path(a.export).read_text(encoding="utf-8"))
        current = json.loads(OUT.read_text(encoding="utf-8"))
        today = dt.date.fromisoformat(a.today) if a.today else taipei_today()
        if not isinstance(export, list) or not isinstance(current, list):
            raise ValueError("expected JSON lists")
    except (OSError, ValueError) as exc:
        print(f"auto_muse_feed: cannot read input: {exc}", file=sys.stderr)
        return 2
    out, unclassified, skipped = build(export, current, today)
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    rep = {"written": len(out), "unclassified": unclassified, "skipped": len(skipped)}
    if a.report:
        Path(a.report).write_text(json.dumps(rep, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"auto_muse_feed: wrote {len(out)} entries; unclassified {len(unclassified)}; skipped {len(skipped)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
