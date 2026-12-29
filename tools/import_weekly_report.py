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
    "https://www.tdm.com.mo/pt/news-detail/1250100?SpecialId=APEC2026": "同一篇文章的另一個網址",
    "https://www.tdm.com.mo/pt/news-detail/1250100?SpecialId=hengqin_5th_anniversary": "同一篇文章的另一個網址",
    "https://go.seoul.co.kr/news/prnewsView.php?id=454499&section=b_sec_1&page=117": "舊新聞稿（預告 11 月 6 日的研討會），同一事件已收兩則預告",
    "https://tw.news.yahoo.com/%E4%B8%8A%E8%A1%97%E8%A6%81%E6%B1%82%E5%AE%8C%E6%95%B4%E4%BC%91%E5%81%87%E5%8D%BB%E8%A2%AB%E5%96%8A%E4%B8%8D%E7%88%BD%E5%B0%B1%E9%9B%A2%E9%96%8B-%E7%A7%BB%E5%B7%A5%E4%BB%A3%E8%A1%A8-%E5%8F%B0%E7%81%A3%E5%8F%AA%E8%A6%81%E6%88%91%E5%80%91%E4%BB%98%E5%87%BA%E5%8B%9E%E5%8A%9B%E5%97%8E-130500873.html": "12/20 北車集會與勞動部回應的重複報導；同一事件保留關鍵評論網 271865（雙方訴求、勞動部四項方向與失聯移工減少人數）",
    "https://www.fountmedia.io/article/456406": "12/20 北車集會與勞動部回應的重複報導；同一事件保留關鍵評論網 271865（雙方訴求、勞動部四項方向與失聯移工減少人數）",
    "https://mknews.com.tw/2026/12/1038232/": "12/20 北車集會與勞動部回應的重複報導；同一事件保留關鍵評論網 271865（雙方訴求、勞動部四項方向與失聯移工減少人數）",
    "https://news.tvbs.com.tw/politics/4068298": "12/20 北車集會與勞動部回應的重複報導；同一事件保留關鍵評論網 271865（雙方訴求、勞動部四項方向與失聯移工減少人數）",
    "https://tw.stock.yahoo.com/news/%E5%A4%96%E7%B1%8D%E7%9C%8B%E8%AD%B7%E6%9C%88%E8%96%AA2%E8%90%AC%E5%85%83%EF%BC%81%E7%A7%BB%E5%B7%A5%E5%96%8A%E5%8A%A0%E8%96%AA%E3%80%81%E9%9B%87%E4%B8%BB%E6%86%82%E8%B2%A0%E6%93%94%E5%8A%A0%E9%87%8D-%E5%8B%9E%E5%8B%95%E9%83%A8%E6%8F%AD4%E5%A4%A7%E6%94%B9%E9%9D%A9%E6%96%B9%E5%90%91-071639900.html": "12/20 北車集會與勞動部回應的重複報導；同一事件保留關鍵評論網 271865（雙方訴求、勞動部四項方向與失聯移工減少人數）",
    "https://newtalk.tw/news/view/2026-12-20/1077928": "12/20 北車集會與勞動部回應的重複報導；同一事件保留關鍵評論網 271865（雙方訴求、勞動部四項方向與失聯移工減少人數）",
    "https://finance.ettoday.net/news/3291961": "12/20 北車集會與勞動部回應的重複報導；同一事件保留關鍵評論網 271865（雙方訴求、勞動部四項方向與失聯移工減少人數）",
    "https://www.storm.mg/article/11192680": "12/20 北車集會與勞動部回應的重複報導；同一事件保留關鍵評論網 271865（雙方訴求、勞動部四項方向與失聯移工減少人數）",
    "https://news.tvbs.com.tw/life/4067974": "12/20 北車集會與勞動部回應的重複報導；同一事件保留關鍵評論網 271865（雙方訴求、勞動部四項方向與失聯移工減少人數）",
    "https://www.socialfocus.co.kr/news/articleView.html?idxno=24562": "韓國身障僱用公團與電梯安全公團簽約，同一事件保留에이블뉴스 235337",
    "https://www.imedialife.co.kr/news/articleView.html?idxno=71999": "韓國身障僱用公團與電梯安全公團簽約，同一事件保留에이블뉴스 235337",
    "https://go.seoul.co.kr/news/prnewsView.php?id=462668": "韓國身障僱用公團與電梯安全公團簽約，同一事件保留에이블뉴스 235337",
    "https://www.cna.com.tw/news/aloc/202612140173.aspx": "臺中市裁罰證券公司孕期考績，同一事件保留蕃新聞 20261215404216",
    "https://news.cts.com.tw/cts/general/202612/202612143111928.html": "臺中市裁罰證券公司孕期考績，同一事件保留蕃新聞 20261215404216",
    "https://udn.com/news/story/7269/9939902": "臺中市裁罰證券公司孕期考績，同一事件保留蕃新聞 20261215404216",
    "https://m.joongdo.co.kr/view.php?key=20261216010005373": "身障僱用公團忠南支部合作備忘錄，同一事件保留에이블뉴스 235319",
    "https://ec.ltn.com.tw/article/paper/1783158": "營造業增額移工案，同一事件另有一則內容更完整的條目",
    "https://money.udn.com/money/story/7307/9953323": "營造業增額移工案，同一事件另有一則內容更完整的條目",
    "https://stock.ltn.com.tw/article/fdwrabknff9u": "勞保紓困貸款首日，同一事件另有一則內容更完整的條目",
    "https://inews.setn.com/news/1957893": "勞保紓困貸款首日，同一事件另有一則內容更完整的條目",
    "https://news.tvbs.com.tw/life/4067330": "勞保紓困貸款首日，同一事件另有一則內容更完整的條目",
    "https://news.tvbs.com.tw/local/4065745": "鄰里糾紛或網紅發言，和勞動政策關聯弱",
    "https://news.tvbs.com.tw/entertainment/variety/4068609": "鄰里糾紛或網紅發言，和勞動政策關聯弱",
    "https://www.etnews.com/tools/image_popup.html?v=bjQ5VkNYY2dLZTZMZFBUbmNzandvWmpGcjBTK1pHYm1CUVRXR0pTMldlYVZkdE5JeGJVUFVVNURJN04rbmhKTVpaWi83c0FOL3NKSTVITFl0VU41R0MzcEI0WFpicVdYVGRNSzlId0ZVbWQ1QUUzckdHRzNqd20xMGtxaXBmaDVrOVlNRTczQVc5NGNlK0ZsWnNSWTJubTFIdDJWWHpIcTA4UjJpZVZ2ekovaWJOSER0SG9NRzFtUkY0ZEw4RFRTNTFGYTRIS2U1cmV1MVYzOW9zaUpXRGhoQk4xVEtrbUowL3RaZzBObUJYbXUycVNEdjUrOGJ6Z0dZbVBWL3Z2Q0tTVlBoOEVQVmJTek5sZllVYXRvcFBNYUpaS0JTZURFSVZwUXlVVXhhQUNKdlFjSkhzck1OU0dwcWZlTUI2OEYrcGNOZW9SMlhudTlSN3MxZVlPMFVUQ0VBUTFMMTB6L2dKQVhSb1NJNHBuQWZmSlZWalozK3RhY25rOUp6amZkUlJBQkVMQjBHNkhvQWFaMGZNcFJnTWhEdWE4dTE2TTcrOFZOMW42OWRuM2lCZUtBSUlGTWs1K2hacDF2YXA0YUxIZllJTzkrV1JHeVVxRm9LdHY3ei9qenIxVVNoQ1YwSWlxWWQ4VjgyOUtZbWw2RXhvblFhVlRUQ2xHODZweUtuVEFpL1VvR2lKWVlrWWdBYUswYjlFaTB5TWRMcmttRmRsb0lyRTJZcmF6MDhlSE95VFBxS0IxeXQyVFNiZDNVR2s4YjNsTG05Vy9ScXlMVGJZUTdjbDN0NXhGQm5YWDE3aUxucVdrdzJHNEd6N2lLZGpCemlsT1kwQmJzV2IyaGV5R3ZFaERXOVdHeHZPWllKU0d2WGNzSHRHcDJjeXBHUkkwNUxWNVVzYkk9": "連到圖片彈出頁，找不到原報導",
}

# 週報給的是轉址或連不到原文的網址，換成原報導。
REPLACE_URLS = {
    "https://news.google.com/rss/articles/CBMiU0FVX3lxTE41bE1FZDZyRlVYRFNNTGxFT3ZGLVlHRzd0YS1ld1cyaExjaE5HNUVVNzJ6dF9xWkdSeXBQSU9xejN2XzVCSm1tZHFjVHBvZmtlSC130gFYQVVfeXFMUHRmMzFlLWJ2Yzc1R1ZxSGRDeVRYZzE3NURyQzJNSzBPMkFwMW5kb1NJdnVSUlNISmlyeWlTUml3dzliTHBaVnVIQUtKdFJSQ0JRcnpETjRRRA?oc=5":
        "https://news.ltn.com.tw/news/life/paper/1782455",
    # 原連結的頁面查不到摘要裡的 696 人次與逾1,300人次
    "https://www.allnews.tw/news/98308": "https://www.ettoday.net/news/20261217/3290678.htm",
    # 原連結的頁面夾著未改完的校稿註記，數字改以中央社為準
    "https://mypeoplevol.com/2026/politics/124234/": "https://www.cna.com.tw/news/aipl/202612210116.aspx",
}
# 「數位與AI」主題裡也有和 AI 無關的數位議題（電子化發薪、自營者資料庫），標題或摘要有 AI 字樣才進 AI 與工作。
AI_WORDS = re.compile(r"(?<![A-Za-z])AI(?![A-Za-z])|人工智慧|人工智能|生成式|機器學習|演算法|ChatGPT|GenAI|AIGC|OpenAI|大型語言模型|機器人")


def line_for(regions, topics, text):
    if "台灣" in regions:
        return "tw"
    if "數位與AI" in topics and AI_WORDS.search(text):
        return "aiwork"
    if INTL & set(regions) or {"APEC運作與會議", "國際組織動態"} & set(topics):
        return "intl"
    return "gov"


def tags_for(title, topics):
    tags = [TAG[t] for t in topics if t in TAG]
    if re.search(r"懷孕|孕期|安胎|產假|性平法|婦女|女性|(?<!跨)性別|育嬰|媽媽|母性", title) and "青年" not in title:
        tags = ["婦女就業" if t == "青年就業" else t for t in tags]      # 週報的主題是「青年與婦女」
    if re.search(r"身心障礙|身障", title):
        tags.append("身心障礙就業")
    if "危險作業" in title:
        tags = [t for t in tags if t != "就業服務"] + ["職業安全衛生"]
    return list(dict.fromkeys(tags)) or ["就業服務"]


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
    url = REPLACE_URLS.get(url, url)
    key = url                                      # 編號照原欄位算，拆網址不會讓舊條目換編號
    url = re.split(r"[;；|\s]+(?=https?://)", url)[0]   # 同一欄放了兩個網址時取第一個，否則連結打不開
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
    line = line_for(regions, topics, title + "\n" + str(r["摘要"] or ""))      # 直接相接會讓「…AI」＋「AI…」認不出來
    tags = tags_for(title, topics)
    doc_type = DOC.get(str(r["文件類型"] or "").strip(), "新聞" if kind == "news" else "研究報告")
    e = {
        "id": "wk-" + hashlib.sha1(key.encode("utf-8")).hexdigest()[:12],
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
    import openpyxl  # 只在匯入時需要，測試規則時不必安裝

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
