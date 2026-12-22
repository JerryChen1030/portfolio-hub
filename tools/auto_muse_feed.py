"""Rebuild src/data/feed-muse.json from a Muse hub export without a hand-made classification (W-0430).

The manual importer (import_hub_export.py) needs a classification file keyed by export position
(m001, m002, ...), made on the PC. The scheduled workflow has no such file, so this tool keys on
the original-article url instead:

  - an export item whose url is already on the site leaves that entry as it is: the site text was
    read and cleaned by hand (PR #27), the export text was not. --refresh takes the export text again;
  - an export item with a new url that carries its own line, tags and doc_type (Muse writes them,
    owner choice 2026-12-16) is added with the next free id when every value is in
    src/data/taxonomy.ts; it is listed under "self_classified" in the report. A region is a detail:
    country names are mapped to REGIONS, and one that does not fit is left out, not a reason to
    refuse the item. --classes <json> gives {url: {line, tags, doc_type, region}} made by hand;
  - an export item with a new url and no valid classification of its own is classified by the rules
    in muse_classify.py (backtest 2026-12-22 on the 187 site items the first version had not been
    tuned on: 137 classified, line and region right in 130); it is listed under "self_classified" with "by": "rule";
  - sentences of a new item that carry advice or working notes (check_feed.WORKNOTE) are removed;
  - a starred GitHub project comes as kind "tool" with its own tags; one that is in feed-research.json already
    is skipped (owner, 2026-12-22: Muse writes them, the site publishes them). News takes the daily limit first;
  - a url listed in tools/feed_skip.json was read and left out on purpose, and is not reported again;
  - a new item in which check_feed finds something (an address, a key, a working note) or that the rules
    cannot place is left out and listed under "unclassified";
    the workflow opens one issue a day for those, the other items go live (owner choice 2026-12-22:
    the owner only sees items that fail a gate);
  - a site entry whose url is no longer in the export is dropped (counted as deleted; check_feed
    stops the merge when more than 5 are deleted). A starred project stays: a day on which the stars could
    not be read must not empty the tools page;
  - site entries without a url are kept as they are (they cannot be matched).

Filters are the same as import_hub_export.py: public fields only, report wins over an entry with
the same url, items without a usable date and items dated after --today are skipped.

Usage:
  python -I tools/auto_muse_feed.py <hub-export.json> [--today YYYY-MM-DD] [--report <out.json>]
                                    [--classes <classes.json>] [--refresh]
  python -I tools/auto_muse_feed.py --list-new <report.json> --seen <text file>
      prints one markdown line for each unclassified item whose url is not in the text file yet

Exit code: 0 written (see the report for unclassified items), 2 the input could not be read.
"""
import argparse
import datetime as dt
import json
import re
import sys
from pathlib import Path
from urllib.parse import quote

sys.path.insert(0, str(Path(__file__).resolve().parent))
from check_feed import WORKNOTE, item_findings, norm_url, taipei_today  # noqa: E402
from import_hub_export import norm_date, short_source  # noqa: E402
from muse_classify import classify as rule_class  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "src" / "data" / "feed-muse.json"
TAXONOMY = ROOT / "src" / "data" / "taxonomy.ts"
SKIP = ROOT / "tools" / "feed_skip.json"
RESEARCH = ROOT / "src" / "data" / "feed-research.json"
FAILED = "檢查未過："
MAX_NEW = 50        # below check_feed.MAX_ADDED; the rest of a large export waits for the next day
REGION_OF = {"澳洲": "澳紐", "紐西蘭": "澳紐", "加拿大": "其他", "印度": "其他", "中國": "其他"}
REGION_OF.update(dict.fromkeys(("菲律賓", "越南", "印尼", "泰國", "馬來西亞", "柬埔寨", "緬甸", "寮國"), "東南亞"))
REGION_OF.update(dict.fromkeys(("德國", "法國", "比利時", "荷蘭", "義大利", "西班牙", "愛爾蘭", "芬蘭", "瑞典", "丹麥",
                                "奧地利", "波蘭", "葡萄牙", "希臘", "捷克", "匈牙利"), "歐盟成員國"))


def clean_url(url):
    """The url with spaces and angle brackets encoded, so it is one word in the feed and in an issue."""
    return re.sub(r"[\s<>]", lambda m: quote(m.group()), str(url or "").strip())


def clean_summary(text):
    """Drop the sentences that carry advice, working notes or a trailing source line."""
    parts = re.split(r"(?<=[。；])", str(text or "").strip())
    kept = [s for s in parts if s.strip() and not WORKNOTE.search(s) and not re.match(r"\s*來源[：:]", s)]
    out = "".join(kept).strip()
    return out[:-1] + "。" if out.endswith("；") else out


def load_taxonomy(path=TAXONOMY):
    """Line ids, tag names, regions and doc types from taxonomy.ts (the site's own list)."""
    t = path.read_text(encoding="utf-8")
    lines = set(re.findall(r"\{ id: '([a-z]+)', name:", t))
    tags = set(re.findall(r"\{ name: '([^']+)', slug: '[a-z0-9-]+' \}", t))

    def const_list(name):
        m = re.search(r"export const " + name + r" = \[([^\]]*)\]", t)
        return set(re.findall(r"'([^']+)'", m.group(1))) if m else set()

    tax = {"lines": lines, "tags": tags, "regions": const_list("REGIONS"), "doc_types": const_list("DOC_TYPES")}
    if not all(tax.values()):
        raise ValueError("taxonomy.ts could not be read: " + ",".join(k for k, v in tax.items() if not v))
    return tax


def own_class(x, tax):
    """The export item's own classification when every value is valid, else None."""
    line, tags, doc_type, region = x.get("line"), x.get("tags"), x.get("doc_type"), x.get("region")
    if isinstance(tags, list):
        tags = [str(g) for g in tags]
        if len(set(tags)) != len(tags):
            return None
        site = {t.replace(" ", ""): t for t in tax["tags"]}         # "AI代理" is the site's "AI 代理"
        tags = list(dict.fromkeys(site.get(g.replace(" ", ""), g) for g in tags))
    if x.get("kind") == "tool":
        line, doc_type = "aitech", "工具"
    if line not in tax["lines"] or doc_type not in tax["doc_types"] | {"工具"} or (doc_type == "工具") != (x.get("kind") == "tool"):
        return None
    if not isinstance(tags, list) or not 1 <= len(tags) <= 4:
        return None
    if not all(g in tax["tags"] for g in tags):
        return None
    region = REGION_OF.get(region, region) if line == "gov" else None
    if region not in tax["regions"]:
        region = None
    c = {"line": line, "tags": list(tags), "doc_type": doc_type}
    if region:
        c["region"] = region
    return c


def build(export, current, today, tax=None, classes=None, skip=(), refresh=False, known=()):
    classes = {norm_url(clean_url(u)): c for u, c in (classes or {}).items()}
    skip = {norm_url(clean_url(u)) for u in skip}
    known = {norm_url(u).lower() for u in known}
    by_url = {}
    for e in current:
        if e.get("url"):
            by_url.setdefault(norm_url(e["url"]), e)
    report_urls = {norm_url(clean_url(x["url"])) for x in export if x.get("kind") == "report" and x.get("url")}
    out, unclassified, skipped, used = [], [], [], set()
    tools = {k.lower(): k for k, e in by_url.items() if e.get("kind") == "tool"}
    self_classified = []
    next_id = 1 + max((int(e["id"][1:]) for e in current if re.match(r"^m\d+$", str(e.get("id", "")))), default=0)
    for x in sorted(export, key=lambda x: x.get("kind") == "tool"):
        url = clean_url(x.get("url"))
        if not re.match(r"^https?://", url):
            skipped.append((x.get("title", ""), "沒有原文網址"))
            continue
        key = norm_url(url)
        tool = x.get("kind") == "tool"
        if tool and key.lower() in known:
            skipped.append((url, "工具已在站上"))
            continue
        if tool:                            # GitHub names ignore case
            key = tools.setdefault(key.lower(), key)
        if x.get("kind") == "entry" and key in report_urls:
            skipped.append((url, "與報告同網址，留報告"))
            continue
        date = norm_date(x.get("published") if x.get("kind") == "report" else x.get("date"))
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
        if old is not None and not refresh:
            used.add(key)
            out.append(old)
            continue
        if old is None and key in skip:
            skipped.append((url, "讀過後決定不放"))
            continue
        summary = str(x.get("summary") or "").strip()
        title = str(x.get("title") or (x.get("original_title") if tool else "") or "").strip()
        extra = {k: str(x[k]).strip()[:120] for k in ("original_title", "note") if x.get(k)} if tool else {}
        if old is None:
            summary = clean_summary(summary)
            by_hand = key in classes
            c = own_class({**x, **classes.get(key, {})}, tax) if tax and summary else None
            by, reason = "hand" if by_hand else "muse", "沒有分類" if summary else "沒有可用的摘要"
            if c is None and tax and summary:
                guess, why = (None, "工具沒有可用的標籤") if tool else rule_class(x)
                c = own_class(guess, tax) if guess else None
                by, reason = "rule", why or "分類不在網站清單內"
            if not title:
                c, reason = None, "沒有標題"
            if not by_hand:     # with or without a class: nobody reads the item, or its line in the issue, before it is public
                bad = item_findings({**extra, "kind": x.get("kind"), "url": url, "date": date, "title": title, "summary": summary,
                                     "source": short_source(x.get("institution") if x.get("kind") == "report" else x.get("source"))},
                                    today)
                if bad:
                    c, reason = None, FAILED + "、".join(sorted({b[0] for b in bad}))
            if c is None:
                unclassified.append({"url": url, "title": title, "date": date, "reason": reason})
                continue
            if len(self_classified) >= MAX_NEW and not by_hand:
                skipped.append((url, "今天的新條目已達上限，下次再加"))
                continue
            old = dict(c, id=f"m{next_id:03d}")
            next_id += 1
            self_classified.append({"id": old["id"], "url": url, "date": date, "line": c["line"], "by": by})
        used.add(key)
        e = {
            "id": old["id"],
            "kind": {"report": "report", "tool": "tool"}.get(x.get("kind"), "news"),
            "line": old["line"],
            "tags": old["tags"],
            "doc_type": old["doc_type"],
            "date": date,
            "source": "GitHub" if tool else short_source(x.get("institution") if x.get("kind") == "report" else x.get("source")),
            "title": title,
            "summary": summary,
        }
        if old.get("region"):
            e["region"] = old["region"]
        e.update(extra)
        e["url"] = url
        out.append(e)
    out.extend(e for e in current if not e.get("url") or (e.get("kind") == "tool" and norm_url(e["url"]) not in used
                                                          and norm_url(e["url"]).lower() not in known))
    place = {e["id"]: n for n, e in enumerate(current) if e.get("id")}   # keep the file order, so a diff shows the news
    out.sort(key=lambda e: place.get(e["id"], len(place)))
    out.sort(key=lambda e: e["date"], reverse=True)
    return out, unclassified, skipped, self_classified


def list_new(report, seen, limit=60000):
    """Markdown lines for the unclassified items that no earlier issue has listed.

    The repository is public, so the title of an item that failed a check (it may hold an address) is not shown.
    What does not fit in one issue is listed by the next run."""
    listed = {norm_url(u) for u in re.findall(r"(https?://[^\s<>]+)[ \t\r]*$", seen, re.M)}      # the last word; a title may hold a url too
    lines, size = [], 0
    for u in report["unclassified"]:
        if norm_url(u["url"]) in listed:
            continue
        why = u.get("reason", "")
        title = "" if why.startswith(FAILED) else " ".join(u["title"].replace("@", "＠").split()) + " "
        line = f'- {u["date"]} {title}[{why}] {u["url"]}'
        size += len(line) + 1
        if size > limit:
            break
        lines.append(line)
    return lines


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("export", nargs="?")
    ap.add_argument("--list-new", metavar="REPORT")
    ap.add_argument("--seen")
    ap.add_argument("--today")
    ap.add_argument("--report")
    ap.add_argument("--classes")
    ap.add_argument("--refresh", action="store_true")
    a = ap.parse_args(argv)
    sys.stdout.reconfigure(encoding="utf-8")
    if a.list_new:
        report = json.loads(Path(a.list_new).read_text(encoding="utf-8"))
        for line in list_new(report, Path(a.seen).read_text(encoding="utf-8") if a.seen else ""):
            print(line)
        return 0
    if not a.export:
        ap.error("an export file is needed")
    try:
        export = json.loads(Path(a.export).read_text(encoding="utf-8"))
        current = json.loads(OUT.read_text(encoding="utf-8"))
        today = dt.date.fromisoformat(a.today) if a.today else taipei_today()
        classes = json.loads(Path(a.classes).read_text(encoding="utf-8")) if a.classes else {}
        skip = json.loads(SKIP.read_text(encoding="utf-8")) if SKIP.exists() else {}
        known = [e["url"] for e in json.loads(RESEARCH.read_text(encoding="utf-8")) if e.get("kind") == "tool" and e.get("url")]
        if not isinstance(classes, dict) or not isinstance(skip, dict):
            raise ValueError("classes and skip must be JSON objects")
        if not isinstance(export, list) or not isinstance(current, list):
            raise ValueError("expected JSON lists")
    except (OSError, ValueError) as exc:
        print(f"auto_muse_feed: cannot read input: {exc}", file=sys.stderr)
        return 2
    out, unclassified, skipped, self_classified = build(export, current, today, load_taxonomy(),
                                                         classes, skip, a.refresh, known)
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    rep = {"written": len(out), "unclassified": unclassified, "self_classified": self_classified,
           "skipped": len(skipped)}
    if a.report:
        Path(a.report).write_text(json.dumps(rep, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"auto_muse_feed: wrote {len(out)} entries; self-classified {len(self_classified)}; "
          f"unclassified {len(unclassified)}; skipped {len(skipped)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
