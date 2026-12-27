"""把 Oracle VM 每日幕僚日報中「可公開的事實」轉成網站條目 src/data/feed-vm.json。

擁有者 2026-12-13 裁決：日報公開，但只放公開事實——只取通過發布檢查（gate_report overall = PASS）
那一天的已選條目，且只取標題、原文網址、來源名稱、摘要；不收評級、優先級、分司段落、選稿理由與任何內部備註。

日報自 2026-12-22 起，沒核對到的條目也會發給站主本人並註明，所以「整天 PASS」不再代表每則都核對過。
這裡只收複核判「符合」的條目；帶內部用語、判讀、個資、金鑰的條目只剔除那一則（規則在 check_feed.py）。
站上已有的條目原樣保留，不因某天的資料夾不在就消失。

2026-12-24 起（擁有者 2026-12-23 裁決 DR-20261001-987「核對通過的全部上站」）：沒入選日報的，只要每則核對的結果是
「兩位都過」、而且摘要在核對之後沒改過，也收（帶內部用語的那一句剪掉）。資料在 <brief/out 的上兩層>/full_list/<日>/item_check.json 與
workspace/fiveline/drafts/<日>/items.json（放假日在 weekend/fiveline/drafts）；少一個就只收日報入選的。日報自己判不符、或因個資與禁用詞剔除的，不從這裡進。
發布檢查沒過的那一天整天不收，這一條不變。

用法：
    python -I tools/import_vm_brief.py <brief/out 資料夾> <classification.json> [--auto] [--report <out.json>]

- brief/out/<YYYY-MM-DD>/ 需有 selection.json 與 gate_report.json。
- classification.json：{"<原文網址>": {"line", "tags", "region", "doc_type"}}；沒有分類的條目不收（列在 stderr）。
- 摘要清掉日報模板的佔位字（「M月D日」「地點未載」「日期未載」「（發布）」與開頭的【來源 日期】）；清完少於 40 字的不收。
"""
import argparse
import hashlib
import json
import re
import sys
from pathlib import Path
from urllib.parse import urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parent))
from check_feed import MAX_ADDED, item_findings, load_exceptions, norm_url, taipei_today  # noqa: E402
from auto_muse_feed import clean_summary  # noqa: E402
from feed_fix import write_feed  # noqa: E402
import muse_classify  # noqa: E402
import vm_classify  # noqa: E402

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
    s = re.sub(r"(地點|日期|時間)未載(?!明|於)[，、；。]?|官方原文待補(?!充)[。；]?", "", s)
    s = re.sub(r"^主體", "", s)
    s = re.sub(r"^[，、\s]+", "", s)
    s = re.sub(r"，{2,}", "，", s)
    return EMAIL.sub("", s).strip()


def classify(it):
    """兩套規則：日報入選的先用日報那套，其餘先用 Muse 那套（看網址，國別較準）；一套分不出來換另一套，都不行才留給站主。"""
    vm, muse = vm_classify.classify(it), muse_classify.classify({**it, "source": it.get("source_name"), "theme": it.get("topic")})
    first, second = (muse, vm) if it.get("both") else (vm, muse)
    return first if first[0] else second


PLANNED = re.compile("預定|將|原定|擬")


def article_date(summary, brief_date):
    """(日期, 是不是刊登日)。從【來源 12月9日】或「某新聞於2026-11-03報導」取；取不到就用日報日期，那只是收錄日。
    日期前面有「預定、將、原定、擬」的是還沒發生的事，不是刊登日，不採用。"""
    iso = re.match(r"^([^。，]{0,30}?)(20\d\d-\d\d-\d\d)(?:報導|發布|公布)", summary.strip())
    if iso and not PLANNED.search(iso.group(1)):
        return iso.group(2), True
    m = re.match(r"^【([^】]*?)(\d{1,2})月(\d{1,2})日】", summary.strip())
    if not m or PLANNED.search(m.group(1)):
        return brief_date, False
    y = int(brief_date[:4])
    mo, d = int(m.group(2)), int(m.group(3))
    if mo > int(brief_date[5:7]):  # 跨年（12 月日報引用 1 月以後不可能，反之亦然）
        y -= 1
    return f"{y:04d}-{mo:02d}-{d:02d}", True


def checked_items(sel):
    """這一天複核判「符合」的條目編號（selection.json 的 id 在 # 後面的數字）。查不到複核明細就一則都不收。"""
    faith = sel.get("faith")
    details = faith.get("details") if isinstance(faith, dict) else None
    noted = (faith.get("annotated") or {}) if isinstance(faith, dict) else {}
    return {str(d.get("idx")) for d in details or [] if isinstance(d, dict)
            and d.get("verdict") == "符合" and d.get("kept") is True and str(d.get("idx")) not in noted}


def url_key(u):
    """每則核對用的網址鍵，和主機的 full_list.key 相同（那邊改了這裡要跟著改）。"""
    try:
        p = urlsplit(u.strip())
    except ValueError:      # 一個壞網址不該讓整天停下
        return u.strip()
    q = "&".join(sorted(x for x in p.query.split("&") if x and not re.match(r"utm_|fbclid|gclid", x)))
    return re.sub(r"^www\.", "", p.netloc.lower()) + p.path.rstrip("/") + ("?" + q if q else "") + ("#" + p.fragment if p.fragment else "")


def both_passed(root, day):
    """這一天沒入選日報、但兩位核對都過的條目。檔不在、讀不懂、日期不對：一則都不收，日報入選的照舊。"""
    try:
        chk = json.loads((root / "full_list" / day / "item_check.json").read_text(encoding="utf-8"))
        work, off = (root / p / "fiveline" / "drafts" / day / "items.json" for p in ("workspace", "weekend"))      # 放假日的稿放在另一處
        drafts = json.loads((off if off.exists() and not work.exists() else work).read_text(encoding="utf-8"))
        ok = {(r.get("k"), r.get("h")) for r in chk["items"] if isinstance(r, dict) and r.get("state") == "兩位都過"} if chk["day"] == day else set()
        good = [it for it in drafts if isinstance(it, dict) and all(isinstance(it.get(k), str) and it[k].strip() for k in ("url", "title", "summary"))
                and url_key(it["url"]) != it["url"].strip()]      # 網址解析不了的不收
        return [{**it, "both": True, "id": day + "-c" + hashlib.sha256(norm_url(it["url"]).encode()).hexdigest()[:8]} for it in good
                if (url_key(it["url"]), hashlib.sha256(it["summary"].encode("utf-8", "replace")).hexdigest()[:16]) in ok]
    except FileNotFoundError:
        return []
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as e:
        print(f"  {day} 每則核對的檔讀不懂（{type(e).__name__}），只收日報入選的", file=sys.stderr)
        return []


def refused(sel):
    """日報自己說不能發的網址：核對判不符，或因個資、機密、內部用語剔除。只是提到 AI 產品名的（日報自己的禁用詞）照收。"""
    faith = sel.get("faith") if isinstance(sel.get("faith"), dict) else {}
    wrong = {str(d.get("idx")) for d in faith.get("details") or [] if isinstance(d, dict) and d.get("verdict") in ("不符", "部分不符")}
    wrong |= {k for k, why in (faith.get("hard_dropped") or {}).items() if "不符" in str(why)}
    return {url_key(str(it.get("url") or "")) for it in sel.get("selected", []) + (sel.get("not_selected") or [])
            if str(it.get("id", "")).rsplit("#", 1)[-1] in wrong
            or ("summary" not in it and re.search(r"個資|機密|內容命中|忠實度.*不符|禁用詞：(?:待補|風險等級|輿情風險|官方原文|P\d)", str(it.get("reason"))))}


def build(out_dir, cls, current, today, skip=(), exceptions=frozenset(), auto=None):
    skip = {norm_url(u) for u in skip}
    out, skipped, unclassified = list(current), [], []
    have = {norm_url(e["url"]) for e in current if e.get("url")}
    todo, more = [], []      # 日報入選的先收，才輪到其餘；超過一次的上限時，被留到下次的是其餘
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
        todo += [(day, it, checked) for it in sel.get("selected", [])]
        no = refused(sel)
        for it in both_passed(out_dir.resolve().parents[1], day.name):
            if url_key(it["url"]) in no:
                skipped.append((day.name, it["id"], "日報核對或檢查已剔除"))
            else:
                more.append((day, it, ()))
    for day, it, checked in todo + more:
        url = (it.get("url") or "").strip()
        if not url or norm_url(url) in have or norm_url(url) in skip:
            continue
        if not it.get("both") and str(it.get("id", "")).rsplit("#", 1)[-1] not in checked:
            skipped.append((day.name, it.get("id"), "沒有核對通過"))
            continue
        c, why = cls.get(url), "沒有分類"
        if not c and auto:
            c, why = auto(it)
        if not c:
            if url not in [u["url"] for u in unclassified]:
                unclassified.append({"day": day.name, "url": url, "title": it.get("title"), "why": why})
            skipped.append((day.name, it.get("id"), why))
            continue
        summ = clean(it.get("summary") or "")
        summ = clean_summary(summ) if it.get("both") else summ      # 沒入選日報的：帶內部用語的那一句剪掉，其餘照收
        if len(summ) < 40:
            skipped.append((day.name, it.get("id"), f"摘要清理後只剩 {len(summ)} 字"))
            continue
        given = next((d for d in (it.get("source_date"), it.get("date")) if re.fullmatch(r"\d{4}-\d\d-\d\d", str(d))), None)
        date, known = (given, True) if given else article_date(it.get("summary") or "", day.name)
        e = {
            "id": "vm-" + re.sub(r"[^0-9a-z]+", "-", str(it.get("id", "")).lower()).strip("-"),
            "kind": "news", "line": c["line"], "tags": c["tags"], "doc_type": c["doc_type"],
            "date": date,
            "source": str(it.get("source_name") or "").strip() or "來源未標",
            "title": str(it.get("title") or "").strip(), "summary": summ, "url": url,
        }
        if not known:
            e["dateKind"] = "captured"
        if c.get("region"):
            e["region"] = c["region"]
        bad = sorted({name for name, _, key in item_findings(e, today)     # 站主核可的例外（feed_exceptions.json）不算
                      if not (key and {(e["id"], name, key[0], h) for h in key[1]} <= exceptions)})
        if bad:
            skipped.append((day.name, it.get("id"), "檢查不過：" + "、".join(bad)))
            continue
        if len(out) - len(current) >= MAX_ADDED:      # 一次超過上限整批會被擋；剩的下次再收
            skipped.append((day.name, it.get("id"), "這次已達上限，下次再收"))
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
    write_feed(OUT, out)
    if a.report:
        Path(a.report).write_text(json.dumps({"added": len(out) - len(current), "unclassified": unclassified},
                                             ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"wrote {len(out)} entries ({len(out) - len(current)} new) to {OUT.relative_to(ROOT)}")
    for d, i, why in skipped:
        print(f"  skip {d} {i}: {why}", file=sys.stderr)


if __name__ == "__main__":
    main()
