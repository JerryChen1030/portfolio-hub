"""把 Oracle VM 每日幕僚日報中「可公開的事實」轉成網站條目 src/data/feed-vm.json。

擁有者 2026-12-13 裁決：日報公開，但只放公開事實——只取通過發布檢查（gate_report overall = PASS）
那一天的已選條目，且只取標題、原文網址、來源名稱、摘要；不收評級、優先級、分司段落、選稿理由與任何內部備註。

用法：
    python -I tools/import_vm_brief.py <brief/out 資料夾> <classification.json>

- brief/out/<YYYY-MM-DD>/ 需有 selection.json 與 gate_report.json。
- classification.json：{"<原文網址>": {"line", "tags", "region", "doc_type"}}；沒有分類的條目不收（列在 stderr）。
- 摘要清掉日報模板的佔位字（「M月D日」「地點未載」「日期未載」「（發布）」與開頭的【來源 日期】）；清完少於 40 字的不收。
"""
import json
import re
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
sys.stderr.reconfigure(encoding="utf-8")
ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "src" / "data" / "feed-vm.json"
EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")


def clean(summary):
    s = summary.strip()
    s = re.sub(r"^【[^】]{1,40}】", "", s)            # 開頭【來源 日期】
    s = s.replace("（發布）", "")
    s = re.sub(r"M月D日，?", "", s)
    s = re.sub(r"(地點|日期)未載[，。]?", "", s)
    s = re.sub(r"^主體", "", s)
    s = re.sub(r"^[，、\s]+", "", s)
    s = re.sub(r"，{2,}", "，", s)
    return EMAIL.sub("", s).strip()


def article_date(summary, brief_date):
    """從【來源 12月9日】取月日，年份用日報日期；取不到就用日報日期。"""
    m = re.match(r"^【[^】]*?(\d{1,2})月(\d{1,2})日】", summary.strip())
    if not m:
        return brief_date
    y = int(brief_date[:4])
    mo, d = int(m.group(1)), int(m.group(2))
    if mo > int(brief_date[5:7]):  # 跨年（12 月日報引用 1 月以後不可能，反之亦然）
        y -= 1
    return f"{y:04d}-{mo:02d}-{d:02d}"


def main():
    out_dir, cls_path = Path(sys.argv[1]), Path(sys.argv[2])
    cls = json.loads(cls_path.read_text(encoding="utf-8"))
    out, skipped = [], []
    for day in sorted(p for p in out_dir.iterdir() if p.is_dir() and re.match(r"^\d{4}-\d{2}-\d{2}$", p.name)):
        gate_p, sel_p = day / "gate_report.json", day / "selection.json"
        if not gate_p.exists() or not sel_p.exists():
            continue
        gate = json.loads(gate_p.read_text(encoding="utf-8"))
        if gate.get("overall") != "PASS":
            skipped.append((day.name, "*", f"發布檢查 {gate.get('overall')}，整天不收"))
            continue
        for it in json.loads(sel_p.read_text(encoding="utf-8")).get("selected", []):
            url = (it.get("url") or "").strip()
            c = cls.get(url)
            if not c:
                skipped.append((day.name, it.get("id"), "沒有分類"))
                continue
            summ = clean(it.get("summary") or "")
            if len(summ) < 40:
                skipped.append((day.name, it.get("id"), f"摘要清理後只剩 {len(summ)} 字"))
                continue
            e = {
                "id": "vm-" + re.sub(r"[^0-9a-z]+", "-", str(it.get("id", "")).lower()).strip("-"),
                "kind": "news", "line": c["line"], "tags": c["tags"], "doc_type": c["doc_type"],
                "date": article_date(it.get("summary") or "", day.name),
                "source": str(it.get("source_name") or "").strip() or "來源未標",
                "title": str(it.get("title") or "").strip(), "summary": summ, "url": url,
            }
            if c.get("region"):
                e["region"] = c["region"]
            out.append(e)
    out.sort(key=lambda e: e["date"], reverse=True)
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(f"wrote {len(out)} entries to {OUT.relative_to(ROOT)}")
    for d, i, why in skipped:
        print(f"  skip {d} {i}: {why}", file=sys.stderr)


if __name__ == "__main__":
    main()
