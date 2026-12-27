"""Build the OECD catalogue (src/data/oecd-catalogue.json) from the list of labour-related OECD links.

Usage: python -I tools/build_oecd_catalogue.py <list.json> [--check]
  <list.json>: [{"date", "title", "url", ...}, ...]. It is not kept in the repository.
  --check writes nothing and exits 1 when the catalogue would change.

What is dropped is decided here by the address (reason()) and, publication by publication, in tools/oecd_fixes.json:
  "english_in_catalogue"  {"<other-language url>": "<url of the English edition>"}. The entry is dropped only when the English
                          edition is in the catalogue; otherwise the other-language entry stays.
  "editions"              {"<listed url>": {entry}}: the English edition on the OECD site, shown in place of the listed link.
  "duplicates"            {"<url>": "<url of the same publication that stays>"}
  "set"                   {"<url>": {"title", "type", "tags", ...}}: corrections, applied last.
The Chinese title, type and tags of an item come from the current catalogue. A link that is new in the list has none yet:
give it a title and a type under "set", or the build stops and names it.
"""
import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "src" / "data" / "oecd-catalogue.json"
FIXES = ROOT / "tools" / "oecd_fixes.json"

OTHER_LANGUAGE = "目錄內已有英文版的其他語言版本"
DUPLICATE = "同一份的重複網址"
ORDER = ["主題介紹頁", "活動訊息", "新聞稿、致詞與公告", "部落格文章", "指標與資料說明頁", "組織與計畫介紹頁", "影片",
         "標示已停用的資料集", OTHER_LANGUAGE, DUPLICATE]
FIELDS = ("date", "title", "orig", "type", "url", "tags")
PAGES = (
    (r"^https://(video\.oecd|oecdtv\.oecd)\.", "影片"),
    (r"^https://(www\.)?oecd-events\.org/", "活動訊息"),
    (r"/blogs/", "部落格文章"),
    (r"/events/", "活動訊息"),
    (r"/about/news/", "新聞稿、致詞與公告"),
    (r"/(about|networks)/", "組織與計畫介紹頁"),
    (r"/(topics|themes|temas)/", "主題介紹頁"),
    (r"/data/(indicators|dashboards|insights/data-explainers)[/.]", "指標與資料說明頁"),
)


def reason(item):
    """Why a listed link is not a publication or a dataset; '' when it is one."""
    url = item["url"]
    if "data-explorer." in url:
        return "標示已停用的資料集" if re.search(r"deprecated|discontinued", item["title"], re.I) else ""
    return next((why for rx, why in PAGES if re.search(rx, url)), "")


def build(listed, memory, fixes):
    """The catalogue. memory: the entries of the catalogue as it is now; their titles, types and tags are kept."""
    known = {e["url"]: e for e in memory}
    editions, sets = fixes.get("editions", {}), fixes.get("set", {})
    dups, pairs = fixes.get("duplicates", {}), fixes.get("english_in_catalogue", {})
    here = {x["url"] for x in listed if not reason(x)}
    rows, removed, missing = {}, dict.fromkeys(ORDER, 0), []
    for x in listed:
        url = x["url"]
        why = reason(x) or (DUPLICATE if dups.get(url) in here or url in rows else "")
        if why:
            removed[why] += 1
            continue
        if url in editions:
            e = dict(editions[url])
        else:
            old = known.get(url, {})
            e = {"date": x["date"], "title": old.get("title"), "orig": old.get("orig", x["title"]), "type": old.get("type"),
                 "url": url, "tags": old.get("tags", [])}
        e.update(sets.get(e["url"], {}))
        if e["url"] in rows:                       # two listed links lead to one English edition
            removed[DUPLICATE] += 1
            continue
        rows[e["url"]] = e
    for url, english in pairs.items():
        if url in rows and english in rows:
            del rows[url]
            removed[OTHER_LANGUAGE] += 1
    missing = [u for u, e in rows.items() if not e["title"] or not e["type"]]
    if missing:
        raise ValueError("no Chinese title or type for:\n  " + "\n  ".join(missing))
    items = sorted(({k: e[k] for k in FIELDS} for e in rows.values()), key=lambda e: e["date"], reverse=True)
    return {"updated": items[0]["date"] if items else "", "input": len(listed),
            "removed": [[why, n] for why, n in removed.items() if n], "items": items}


def text(data):
    """One item a line, so that a change shows as one line."""
    one = lambda v: json.dumps(v, ensure_ascii=False, separators=(",", ":"))
    head = json.dumps({k: v for k, v in data.items() if k != "items"}, ensure_ascii=False)
    return head[:-1] + ', "items": [\n' + ",\n".join(one(e) for e in data["items"]) + "\n]}\n"


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("list", type=Path)
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args(argv)
    sys.stdout.reconfigure(encoding="utf-8")
    before = OUT.read_text(encoding="utf-8")
    after = text(build(json.loads(a.list.read_text(encoding="utf-8")), json.loads(before)["items"],
                       json.loads(FIXES.read_text(encoding="utf-8"))))
    if a.check:
        print("same" if after == before else "changed")
        return int(after != before)
    OUT.write_text(after, encoding="utf-8", newline="\n")
    print(f"{OUT.name}: {after.count(chr(10)) - 2} items")
    return 0


if __name__ == "__main__":
    sys.exit(main())
