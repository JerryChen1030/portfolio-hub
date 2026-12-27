"""把幕僚週報（xlsx）中「可公開的事實」轉成網站條目 src/data/feed-weekly.json。

擁有者 2026-12-14 裁決：週報比照日報公開，只放公開事實——只取「動態」「報告」兩表裡附原文網址的條目，
且只取標題、原文網址、發布機構、摘要、日期；不收重要性、建議業務單位、關鍵字，也不讀「長官摘要」等其他工作表。

用法：
    python -I tools/import_weekly_report.py <週報.xlsx>

需要 openpyxl（只在匯入時用，網站建置不需要）。
"""
import hashlib
import re
import sys
from pathlib import Path

import openpyxl

sys.path.insert(0, str(Path(__file__).resolve().parent))
from feed_fix import write_feed  # noqa: E402

sys.stdout.reconfigure(encoding="utf-8")
sys.stderr.reconfigure(encoding="utf-8")
ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "src" / "data" / "feed-weekly.json"
EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
DATE = re.compile(r"^\d{4}(-(0[1-9]|1[0-2])(-(0[1-9]|[12]\d|3[01]))?)?$")  # 同網站 entries.ts 的日期規則

SHEETS = {"動態": "news", "報告": "report"}
KEEP = ("日期", "標題", "摘要", "發布機構", "文件類型", "主題領域", "地區／組織", "網址")

INTL = {"ILO", "OECD", "APEC", "聯合國體系", "世界銀行", "亞洲開發銀行", "國際組織（其他）"}
REGION = {"日本": "日本", "韓國": "韓國", "東南亞": "東南亞", "歐盟／歐洲": "歐盟成員國", "大洋洲": "澳紐"}
TAG = {
    "就業服務與勞動市場": "就業服務",
    "職業訓練與技能": "職業訓練與技能",
    "教育": "職業訓練與技能",
    "勞動條件與平等": "勞動條件與工時",
    "企業責任與供應鏈": "勞動條件與工時",
    "身障就業": "身心障礙就業",
    "跨國勞動力": "跨國勞動力與移工",
    "數位與AI": "職務與技能需求",
    "職業安全衛生": "職業安全衛生",
    "社會保險與退休": "社會保障",
    "勞資關係": "勞資關係",
    "青年與婦女": "青年就業",
    "人口與高齡": "中高齡就業",
    "綠色轉型": "再訓練與轉職",
    "非正規就業": "平台與零工經濟",
}
DOC = {
    "新聞報導": "新聞", "官方新聞稿": "新聞", "活動訊息": "新聞",
    "政策文件": "政策計畫", "計畫文件": "政策計畫", "標準與指引": "政策計畫",
    "法規與判決": "法規",
    "研究報告": "研究報告", "會議文件": "研究報告", "工作論文／政策簡報": "論文",
    "統計發布": "統計數據",
}


PLACEHOLDER = {"", "待確認", "待補", "未知", "None", "原文新聞媒體（詳來源品質）", "原文新聞媒體"}


# 週報摘要裡夾帶的內部判讀與工作註記。遇到第一個含這些字的句子，就從那句起全部截掉。
# 句型：週報對條目本身的自述、風險等級、作業評語。
META = re.compile(r"^(本則|本件|本案|此為|此則|以上為|以上|屬(?!於))|風險[：:【\s]*[低中高]|[低中高]風險[。；]|風險(等級)?[：:]|僅見|已報過|前已於|評價(正面|負面)|之指控|未另取得|未覓得|未使用需|業務相關|非APEC之|為準[。；]?$|仍待|與上則|屬部方|同一議題|待.{0,8}(確認|公布|提案|覆核)")
INTERNAL = re.compile(r"單一媒體|來源品質|低風險|高風險|可供(臺灣|台灣|我國)|宜待|待官方|官方資料確認|後續確認|個人說法|非官方發布|待補|待確認|待查|待核|未能確認|輿情|風險等級|部方回應|僅見單一媒體|單一來源|週掃|晨掃|收錄項目|官方原文|原始新聞稿|本則依|來源為|建議本署|本署|本部會|業務單位|業務關聯|重要性|需留意|須留意|宜留意|值得關注|可供參考|供本|對我國|意涵|啟示|須本地驗證|須分開判讀|應分清|未見新增|底本|其餘內容|核心結論|以原文為準|投資依據|參考性資訊")
TEMPLATE = re.compile(r"未載|做了什麼|M月D日|^據標題|報導標題|^發布者：|^時間：")
RESTATE = re.compile(r"^據標題|報導標題")
FIELD = re.compile(r"^(發布者|時間|核心結論)：[^；]*；?")
MAXSENT, MAXLEN = 4, 280
# mddb.apec.org 會議文件有公開也有限閱，未逐份確認前不收（W-0436 審查，2026-12-14）。
EXCLUDE_HOSTS = ("mddb.apec.org",)
# 不收的單一網址（tools/feed_skip.json 是 muse 那條線的清單，裡面有週報線已上站的網址，所以不共用）。
SKIP_URLS = {
    "https://0916776467.posu.tw/uninews_view.php?new_sn=153345": "非新聞媒體的轉貼站，網域是電話號碼；同一事件已收另一家",
    "https://www.tdm.com.mo/pt/news-detail/1250100?SpecialId=2026_asian_game": "同一篇文章的另一個網址",
}


def cut_internal(s):
    parts = re.split(r"(?<=[。！？；;])", s)
    keep = []
    for x in parts:
        if INTERNAL.search(x) or META.search(x.strip()):
            break
        keep.append(x)
    return "".join(keep).rstrip("；; ")


def clean(summary):
    """清掉 VM 模板的佔位字，規則同 tools/import_vm_brief.py。"""
    s = str(summary or "").strip()
    s = re.sub(r"^【[^】]{1,40}】", "", s)
    s = s.replace("（發布）", "")
    s = re.sub(r"M月D日，?", "", s)
    s = re.sub(r"(地點|日期)未載[，。]?", "", s)
    s = re.sub(r"[^。！？]{0,12}(待確認|待補)。?\s*$", "", s)  # 結尾的工作註記，例如「官方原文待補。」
    s = re.sub(r"^主體", "", s)
    s = re.sub(r"^[，、\s]+", "", s)
    s = re.sub(r"，{2,}", "，", s)
    s = FIELD.sub("", s)
    s = cut_internal(EMAIL.sub("", s).strip())
    s = "".join(re.split(r"(?<=[。！？])", s)[:MAXSENT])[:MAXLEN]
    s = s.rstrip("，、；;：: ")
    if len(s) < 20 or TEMPLATE.search(s):
        return ""
    return s


def split(v):
    return [x.strip() for x in re.split(r"[、;；,，]", str(v or "")) if x.strip()]


def to_entry(kind, r):
    url = str(r["網址"]).strip()
    title = str(r["標題"] or "").strip()
    date = str(r["日期"] or "")[:10]
    if not url.startswith(("http://", "https://")) or not title or not DATE.match(date):
        return None, "缺網址、標題或日期格式不符"
    if re.search(r"待核|待確認|待補|待查", title):
        return None, "標題含作業註記"
    title = title.replace("本署", "勞動部勞動力發展署")
    if TEMPLATE.search(title):
        return None, "標題是模板殘骸"
    text = title + str(r["摘要"] or "")
    if re.search(r"勞動力發展署|本署|分署|就業中心", text) and re.search(r"霸凌|申訴|指控|弊|違失|懲處|爭議|糾紛|投訴", text):
        return None, "本機關負面事件，待擁有者決定"
    if any(h in url for h in EXCLUDE_HOSTS):
        return None, "來源網域未確認公開"
    if url in SKIP_URLS:
        return None, SKIP_URLS[url]
    if RESTATE.search(str(r["摘要"] or "")):
        return None, "摘要只是重述標題"
    topics, regions = split(r["主題領域"]), split(r["地區／組織"])
    if "台灣" in regions:
        line = "tw"
    elif "數位與AI" in topics:
        line = "aiwork"
    elif INTL & set(regions) or {"APEC運作與會議", "國際組織動態"} & set(topics):
        line = "intl"
    else:
        line = "gov"
    tags = list(dict.fromkeys(TAG[t] for t in topics if t in TAG)) or ["就業服務"]
    doc_type = DOC.get(str(r["文件類型"] or "").strip(), "新聞" if kind == "news" else "研究報告")
    e = {
        "id": "wk-" + hashlib.sha1(url.encode("utf-8")).hexdigest()[:12],
        "kind": "paper" if doc_type == "論文" else kind,
        "line": line,
        "tags": tags,
        "doc_type": doc_type,
        "date": date,
        "source": src if (src := str(r["發布機構"] or "").strip()) not in PLACEHOLDER else re.sub(r"^https?://([^/]+).*", r"\1", url),
        "title": EMAIL.sub("", title).strip(),
        "summary": clean(r["摘要"]),
        "url": url,
    }
    if line == "gov":
        e["region"] = next((REGION[x] for x in regions if x in REGION), "其他")
    return e, None


def main(xlsx):
    wb = openpyxl.load_workbook(xlsx, read_only=True)
    out, seen, skipped = [], set(), 0
    for sheet, kind in SHEETS.items():
        rows = list(wb[sheet].iter_rows(values_only=True))
        head = list(rows[0])
        idx = {k: head.index(k) for k in KEEP}
        for raw in rows[1:]:
            if not raw[idx["網址"]]:
                continue
            e, why = to_entry(kind, {k: raw[i] for k, i in idx.items()})
            if not e:
                skipped += 1
                print(f"略過（{why}）：{str(raw[idx['標題']])[:40]}", file=sys.stderr)
                continue
            if e["url"] in seen:
                continue
            seen.add(e["url"])
            out.append(e)
    out.sort(key=lambda e: (e["date"], e["id"]), reverse=True)
    write_feed(OUT, out)
    print(f"寫入 {len(out)} 則到 {OUT.relative_to(ROOT)}；略過 {skipped} 則")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])
