"""把 Muse 看板的公開匯出（hub-export-*.json）轉成網站條目 src/data/feed-muse.json。

用法：
    python -I tools/import_hub_export.py <hub-export.json> <classification.json> [--today YYYY-MM-DD]

- classification.json：{"<id>": {"line", "tags", "region", "doc_type"}}，id 依匯出檔順序為 m001、m002……
  分類值必須在 src/data/taxonomy.ts 的清單內（建置時 src/lib/entries.ts 會再檢查一次）。
- 只收公開欄位：標題、摘要、來源、日期、原文網址；不收 note、feed_date、translation_url 等內部欄位。
- 同一個原文網址同時出現在事件與報告時，留報告那筆。
- 日期晚於 --today（預設今天）的條目不收，列在 stderr 供人工確認。
"""
import argparse
import datetime as dt
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from feed_fix import write_feed  # noqa: E402

sys.stdout.reconfigure(encoding="utf-8")
sys.stderr.reconfigure(encoding="utf-8")

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "src" / "data" / "feed-muse.json"


def norm_date(raw):
    """回傳 YYYY-MM-DD、YYYY-MM 或 YYYY；無法辨識時回傳 None。"""
    if not raw:
        return None
    s = str(raw).strip()
    m = re.match(r"^(\d{4})-(\d{2})-(\d{2})", s)
    if m:
        try:
            return dt.date.fromisoformat(m.group(0)).isoformat()
        except ValueError:
            return None
    m = re.match(r"^(\d{4})-(\d{2})$", s)
    if m and 1 <= int(m.group(2)) <= 12:  # 「2025-26」是年度，不是月份
        return s
    m = re.match(r"^(\d{4})", s)  # 例如 2025-26 取前面的年份
    return m.group(1) if m else None


def short_source(src):
    if not src:
        return "來源未標"
    s = str(src).strip()
    return re.sub(r"^www\.", "", s)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("export")
    ap.add_argument("classification")
    ap.add_argument("--today", default=dt.date.today().isoformat())
    ap.add_argument("--exclude", help="JSON {id: 原因}；品質有問題、待來源修正的條目不上網站")
    a = ap.parse_args()

    data = json.loads(Path(a.export).read_text(encoding="utf-8"))
    cls = json.loads(Path(a.classification).read_text(encoding="utf-8"))
    excl = json.loads(Path(a.exclude).read_text(encoding="utf-8")) if a.exclude else {}
    report_urls = {x["url"] for x in data if x["kind"] == "report" and x.get("url")}

    out, skipped = [], []
    for i, x in enumerate(data, 1):
        mid = f"m{i:03d}"
        c = cls.get(mid)
        if c is None:
            skipped.append((mid, "沒有分類結果"))
            continue
        if mid in excl:
            skipped.append((mid, "排除：" + excl[mid]))
            continue
        if x["kind"] == "entry" and x.get("url") in report_urls:
            skipped.append((mid, "與報告同網址，留報告"))
            continue
        date = norm_date(x.get("date") if x["kind"] == "entry" else x.get("published"))
        if not date:
            skipped.append((mid, "沒有日期"))
            continue
        if len(date) == 10 and date > a.today:
            skipped.append((mid, f"日期 {date} 晚於 {a.today}"))
            continue
        url = x.get("url") or None
        if url and not re.match(r"^https?://", url):
            url = None
        e = {
            "id": mid,
            "kind": "report" if x["kind"] == "report" else "news",
            "line": c["line"],
            "tags": c["tags"],
            "doc_type": c["doc_type"],
            "date": date,
            "source": short_source(x.get("source") if x["kind"] == "entry" else x.get("institution")),
            "title": x["title"].strip(),
            "summary": (x.get("summary") or "").strip(),
        }
        if c.get("region"):
            e["region"] = c["region"]
        if url:
            e["url"] = url
        out.append(e)

    out.sort(key=lambda e: e["date"], reverse=True)
    write_feed(OUT, out)
    print(f"wrote {len(out)} entries to {OUT.relative_to(ROOT)}; skipped {len(skipped)}")
    for mid, why in skipped:
        print(f"  skip {mid}: {why}", file=sys.stderr)


if __name__ == "__main__":
    main()
