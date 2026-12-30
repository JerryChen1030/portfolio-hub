"""Rule-based line / tags / region / doc_type for a Muse export item without its own classification (W-0430).

No model, no network. classify(item) returns (classification, None), or (None, reason) when the item must
wait for the site owner. Muse sends a theme, a region and the source; the site needs its own line, tags and
document type. Rules are tried from the most certain signal to the least certain one, and when the country
or the topic cannot be told the item is held back.
"""
import re
from urllib.parse import urlsplit

from vm_classify import NOT_A_COUNTRY, TAGS

INTL_HOST = re.compile(r"(?:^|\.)(?:ilo\.org|oecd\.org|apec\.org|asean\.org|worldbank\.org|un\.org|unesco\.org|unicef\.org|"
                       r"undp\.org|iom\.int|europa\.eu|coe\.int|imf\.org|adb\.org|worldskills\.org|weforum\.org|ituc-csi\.org)$")
INTL_NAME = re.compile(r"國際勞工(?!協會)|(?<![A-Z])(?:ILO|OECD|APEC|EU)(?![A-Z])|世界銀行|歐盟|歐洲議會|東協(?!廣場)|ASEAN|聯合國|Cedefop|Eurofound|WorldSkills", re.I)
TW_HOST = re.compile(r"\.tw$|(?:^|\.)(?:udn\.com|yam\.com|chinatimes\.com|ltn\.com\.tw|storm\.mg|ettoday\.net|setn\.com|"
                     r"mirrormedia\.mg|thenewslens\.com|cw\.com\.tw)$")
TW_TITLE = re.compile(r"臺灣|台灣|勞動部|勞保|勞退|立法院|立院|行政院|全民健保|職安署|勞發署|身權法|就保法|勞工局|勞動局|社會局"
                      r"|勞資爭議|(?:台|臺|新)北|桃園|(?:台|臺)中市|(?:台|臺)南|高雄|基隆|新竹|苗栗|彰化|(?<!越)南投(?!資)|雲林|嘉義|屏東|宜蘭|花蓮|(?:台|臺)東|澎湖|金門|馬祖")
COUNTRY = [
    ("韓國", r"韓國|南韓|(?:日|美|赴|在|中)韓|(?:^|[\s：:，、「（(])韓|首爾|釜山|京畿道|僱用勞動部"), ("日本", r"日本|厚勞省|厚生勞動省|東京"), ("新加坡", r"新加坡|星國|獅城"),
    ("英國", r"英國|蘇格蘭|威爾斯|北愛"), ("美國", r"美國|加州|紐約|德州|白宮"), ("澳紐", r"澳洲|紐西蘭|新南威爾斯|昆士蘭|維多利亞州"),
    ("東南亞", r"菲律賓|越南|印尼|泰國|馬來西亞|大馬(?!路|士革)|緬甸|柬埔寨|寮國"),
    ("歐盟成員國", r"德國|法國|荷蘭|比利時|瓦隆|西班牙|義大利|波蘭|瑞典|丹麥|芬蘭|愛爾蘭|奧地利|葡萄牙|希臘|捷克|匈牙利|立陶宛|愛沙尼亞"),
    ("其他", r"香港|澳門|中國|印度(?!尼)|加拿大|挪威|瑞士|烏克蘭|黎巴嫩|蒙古|南非|巴西|墨西哥|土耳其|沙烏地|孟加拉"),
]
HOST_COUNTRY = [("韓國", r"\.kr$"), ("日本", r"\.jp$"), ("新加坡", r"\.sg$"), ("英國", r"\.uk$"), ("美國", r"\.gov$"),
                ("澳紐", r"\.(?:au|nz)$"), ("東南亞", r"\.(?:ph|vn|id|th|my|kh|la|mm)$"),
                ("歐盟成員國", r"\.(?:de|fr|nl|be|es|it|pl|se|dk|fi|ie|at|pt|gr|cz|hu)$"), ("其他", r"\.(?:hk|mo|cn|in|ca|no|ch)$")]
AI = re.compile(r"\bAI\b|(?<![A-Za-z])AI(?![A-Za-z])|人工智慧|演算法|平台工作|腦部數據")
AI_TAGS = [
    ("AI 與就業法規", r"草案|指令|法案|法規|禁|指引|規範"), ("職場監控與演算法管理", r"演算法|監控|腦部|情緒|解僱"),
    ("平台與零工經濟", r"平台工作|零工|外送"), ("再訓練與轉職", r"培訓|訓練|素養|轉職|再培訓"), ("職務與技能需求", r"職務|技能|需求|工作|業務|生產力|採用|就業"),
]
EXTRA_TAGS = [
    ("技能檢定與職能", r"檢定|證照|職能|資格|評鑑|認證|技能競賽|WorldSkills"), ("創業", r"創業|新創"), ("職業安全衛生", r"熱危害|高溫|石綿|過勞|重大災害|職業災害|安全衛生|安全保健|安全經理|(?:職業|勞動|產業|職場)安全"),
    ("勞資關係", r"社會對話|勞工代表|勞動法院"), ("勞動市場統計", r"調查|統計|成長率|就業率|職缺(?:數|升|降|增|減)|薪資成長|求人倍率|(?:職員|勞工|就業者|人員|人力)約?\s*[\d.,]+\s*萬人"),
    ("社會保障", r"年金|津貼|給付|保險|社會安全|照顧"), ("勞動條件與工時", r"薪資|薪酬|彈性工作|遠距|解僱|休假|假期|實質勞動|同酬|勤務間隔|休息時|非正規|(?:監督|稽查|檢查).{0,12}違法"),
    ("婦女就業", r"女性|性別|母性|產假|育嬰|育兒"), ("青年就業", r"青少年|學徒|實習|畢業生|年輕"), ("中高齡就業", r"退休年齡|再就業|高齡|銀髮"),
    ("身心障礙就業", r"障礙者|障害者|無障礙|庇護|殘疾"), ("跨國勞動力與移工", r"外國人|移民|簽證|仲介|招募費|海外就業|技能實習|育成就勞"),
    ("職業訓練與技能", r"培訓|技職|人才|職業教育|TVET|學習|再訓練"), ("就業服務", r"就業支持|就業中心|職涯|公共就業|雇主補助|僱用補助"),
]
THEME_TAG = {"身障就業": "身心障礙就業", "身心障礙就業": "身心障礙就業", "技能培訓與職涯": "職業訓練與技能", "技能發展": "職業訓練與技能",
             "移工與外國人就業": "跨國勞動力與移工", "移工與國際合作": "跨國勞動力與移工", "勞動基準與保障": "勞動條件與工時"}
MAX_TAGS = 3


def place(text):
    """(position, region) of the country named first, or None."""
    text = NOT_A_COUNTRY.sub(lambda m: "＿" * len(m.group()), text)
    found = [(m.start(), region) for region, rx in COUNTRY for m in [re.search(rx, text)] if m]
    return min(found) if found else None


def country(text):
    hit = place(text)
    return hit[1] if hit else None


def line_of(item):
    """(line, region) or (None, reason)."""
    title = str(item.get("title") or "")
    host = (urlsplit(str(item.get("url") or "")).hostname or "").lower()
    source = str(item.get("source") or item.get("institution") or "")
    said = str(item.get("region") or "")
    if INTL_HOST.search(host) or INTL_NAME.search(source):
        return "intl", None
    hit, body = place(title), INTL_NAME.search(title)
    named = hit[1] if hit and not (body and body.start() < hit[0]) else None      # "OECD ... Australia" is OECD news
    if TW_HOST.search(host) or said in ("台灣", "臺灣"):
        home = TW_TITLE.search(title)
        if hit and (home or re.search(r"移工|外籍|外勞|看護|籍", title)):
            return None, "分不出是國內還是外國"        # e.g. an Indonesian worker's accident in Chiayi
        if named:
            return "gov", named
        if body and not home:
            return "intl", None
        if home or said in ("台灣", "臺灣"):
            abroad = said not in ("", "None", "國際", "台灣", "臺灣")                  # "Ministry of Labor" abroad
            return (None, "分不出是國內還是外國") if abroad else ("tw", None)
        if country(said):
            return "gov", country(said)
        # a country named only in the summary may be a comparison, so it can hold an item but not place it
        summary = str(item.get("summary") or "")
        ours = TW_TITLE.search(summary) and not country(summary)
        return ("tw", None) if ours else (None, "分不出是國內還是外國")
    if named:
        return "gov", named
    if INTL_NAME.search(title):
        return "intl", None
    region = country(said) or country(source) or next((r for r, rx in HOST_COUNTRY if re.search(rx, host)), None)
    return ("gov", region) if region else (None, "分不出國家或主題線")


def tags_of(item, line):
    title, theme = str(item.get("title") or ""), str(item.get("theme") or "")
    out = []
    if line == "aiwork":
        out = [t for t, rx in AI_TAGS if re.search(rx, title)]
    else:
        first = THEME_TAG.get(theme)
        hits = [t for t, rx in TAGS + EXTRA_TAGS if re.search(rx, title)]
        out = ([first] if first and (first in hits or theme != "勞動基準與保障") else []) + hits
        if not out:
            body = str(item.get("summary") or "")[:120]
            out = [t for t, rx in TAGS + EXTRA_TAGS if re.search(rx, body)][:1]
    return list(dict.fromkeys(out))[:MAX_TAGS]


def doc_type_of(item):
    title = str(item.get("title") or "")
    if item.get("kind") == "report" or item.get("type") == "政策報告" or re.search(r"研究簡報|白皮書|研究報告|論文", title):
        return "研究報告"
    if re.search(r"條例|修法|修正案|法案|草案|(?<!立)法院|判決|三讀|議定|指令|費率|入法|法定", title):
        return "法規"
    if re.search(r"統計|調查顯示|實態調查|失業率|就業率|成長率|經濟活動|求人倍率|約[\d.,]+萬人", title):
        return "統計數據"
    if re.search(r"計畫|方案|補助|策略|路線圖|徵選|招募|受理|編列|戰略|預算", title):
        return "政策計畫"
    return "新聞"


def classify(item):
    text = str(item.get("title") or "")
    line, region = line_of(item)
    if line is None:
        return None, region
    if line != "tw" and AI.search(text) and (item.get("theme") == "AI與勞動" or re.search(r"演算法|腦部|解僱|平台工作", text)):
        if tags_of(item, "aiwork"):                       # AI named in passing has no tag of that line: it stays with its country
            line, region = "aiwork", None
    tags = tags_of(item, line)
    if not tags:
        return None, "沒有對應的標籤"
    return {"line": line, "region": region, "tags": tags, "doc_type": doc_type_of(item)}, None
