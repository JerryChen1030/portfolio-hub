"""把 Oracle VM 每日幕僚日報中「可公開的事實」轉成網站條目 src/data/feed-vm.json。

擁有者 2026-12-13 裁決：日報公開，但只放公開事實——只取通過發布檢查（gate_report overall = PASS）
那一天的已選條目，且只取標題、原文網址、來源名稱、摘要；不收評級、優先級、分司段落、選稿理由與任何內部備註。

日報自 2026-12-22 起，沒核對到的條目也會發給站主本人並註明，所以「整天 PASS」不再代表每則都核對過。
這裡只收複核判「符合」的條目；帶內部用語、判讀、個資、金鑰的條目只剔除那一則（規則在 check_feed.py）。
站上已有的條目原樣保留，不因某天的資料夾不在就消失。

用法：
    python -I tools/import_vm_brief.py <brief/out 資料夾> <classification.json> [--auto] [--report <out.json>]

- brief/out/<YYYY-MM-DD>/ 需有 selection.json 與 gate_report.json。
- classification.json：{"<原文網址>": {"line", "tags", "region", "doc_type"}}；沒有分類的條目不收（列在 stderr）。
- 摘要清掉日報模板的佔位字（「M月D日」「地點未載」「日期未載」「（發布）」與開頭的【來源 日期】）；清完少於 40 字的不收。
"""
import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from check_feed import item_findings, load_exceptions, norm_url, taipei_today  # noqa: E402
from vm_classify import classify  # noqa: E402

sys.stdout.reconfigure(encoding="utf-8")
sys.stderr.reconfigure(encoding="utf-8")
ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "src" / "data" / "feed-vm.json"
SKIP = ROOT / "tools" / "feed_skip.json"   # read and left out on purpose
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


def checked_items(sel):
    """這一天複核判「符合」的條目編號（selection.json 的 id 在 # 後面的數字）。查不到複核明細就一則都不收。"""
    faith = sel.get("faith")
    details = faith.get("details") if isinstance(faith, dict) else None
    noted = (faith.get("annotated") or {}) if isinstance(faith, dict) else {}
    return {str(d.get("idx")) for d in details or [] if isinstance(d, dict)
            and d.get("verdict") == "符合" and d.get("kept") is True and str(d.get("idx")) not in noted}


def build(out_dir, cls, current, today, skip=(), exceptions=frozenset(), auto=None):
    skip = {norm_url(u) for u in skip}
    out, skipped, unclassified = list(current), [], []
    have = {norm_url(e["url"]) for e in current if e.get("url")}
    for day in sorted(p for p in out_dir.iterdir() if p.is_dir() and re.match(r"^\d{4}-\d{2}-\d{2}$", p.name)):
        gate_p, sel_p = day / "gate_report.json", day / "selection.json"
        if not gate_p.exists() or not sel_p.exists():
            continue
        gate = json.loads(gate_p.read_text(encoding="utf-8"))
        if gate.get("overall") != "PASS":
            skipped.append((day.name, "*", f"發布檢查 {gate.get('overall')}，整天不收"))
            continue
        sel = json.loads(sel_p.read_text(encoding="utf-8"))
        checked = checked_items(sel)
        for it in sel.get("selected", []):
            url = (it.get("url") or "").strip()
            if not url or norm_url(url) in have or norm_url(url) in skip:
                continue
            if str(it.get("id", "")).rsplit("#", 1)[-1] not in checked:
                skipped.append((day.name, it.get("id"), "沒有核對通過"))
                continue
            c, why = cls.get(url), "沒有分類"
            if not c and auto:
                c, why = auto(it)
            if not c:
                unclassified.append({"day": day.name, "url": url, "title": it.get("title"), "why": why})
                skipped.append((day.name, it.get("id"), why))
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
            bad = sorted({name for name, _, key in item_findings(e, today)     # 站主核可的例外（feed_exceptions.json）不算
                          if not (key and {(e["id"], name, key[0], h) for h in key[1]} <= exceptions)})
            if bad:
                skipped.append((day.name, it.get("id"), "檢查不過：" + "、".join(bad)))
                continue
            have.add(norm_url(url))
            out.append(e)
    out.sort(key=lambda e: e["date"], reverse=True)
    return out, skipped, unclassified


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("out_dir")
    ap.add_argument("classification")
    ap.add_argument("--report")
    ap.add_argument("--auto", action="store_true", help="沒有分類的條目用 vm_classify.py 的規則分；分不出來或要人看的不收")
    a = ap.parse_args(argv)
    cls = json.loads(Path(a.classification).read_text(encoding="utf-8"))
    current = json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else []
    out, skipped, unclassified = build(Path(a.out_dir), cls, current, taipei_today(),
                                       json.loads(SKIP.read_text(encoding="utf-8")) if SKIP.exists() else {},
                                       load_exceptions(), classify if a.auto else None)
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    if a.report:
        Path(a.report).write_text(json.dumps({"added": len(out) - len(current), "unclassified": unclassified},
                                             ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"wrote {len(out)} entries ({len(out) - len(current)} new) to {OUT.relative_to(ROOT)}")
    for d, i, why in skipped:
        print(f"  skip {d} {i}: {why}", file=sys.stderr)


if __name__ == "__main__":
    main()
