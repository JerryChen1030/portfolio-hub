"""Rule-based line / tags / region / doc_type for one daily brief item (W-0430). No model, no network.

classify(item) returns (classification, None), or (None, reason) when the item must wait for the site owner.
It is used by the unattended import, so when in doubt it holds the item back.
"""
import re

# Items a person should read before they go public: party politics, opinion pieces, private individuals.
HOLD = [
    ("政黨或政治人物", r"國民黨|民進黨|民眾黨|時代力量|黨團|立委|議員|卓榮泰|黃國昌|賴清德|選舉|參選|質詢"),
    ("攻防或評論", r"投書|社論|轟|怒批|痛批|批評|說謊|抨擊|論戰|網友|酸|引學者質疑"),
    ("個別當事人", r"\d+歲(?:男|女|婦|翁|嫗)|墜樓|輕生|吸毒|性侵|命案|咬傷|涉嫌|遭起訴|判刑"),
]
SOURCE_LINE = [
    (r"國際勞工組織|APEC秘書處|OECD|世界銀行|歐盟執委會|聯合國", ("intl", None)),
    (r"韓國", ("gov", "韓國")), (r"日本|厚生勞動省|NHK", ("gov", "日本")),
    (r"香港政府|澳門特別行政區政府", ("gov", "其他")),
]
COUNTRY = [
    (r"韓國|首爾|釜山|京畿道", "韓國"), (r"日本|東京", "日本"), (r"新加坡", "新加坡"), (r"美國", "美國"), (r"英國", "英國"),
    (r"澳洲|紐西蘭", "澳紐"), (r"菲律賓|越南|印尼|泰國|馬來西亞|緬甸|柬埔寨|寮國", "東南亞"),
    (r"德國|法國|荷蘭|比利時|西班牙|義大利|波蘭|瑞典|丹麥|芬蘭", "歐盟成員國"), (r"香港|澳門|中國|印度|加拿大", "其他"),
]
TAGS = [
    ("身心障礙就業", r"身障|身心障礙|殘障|重度障礙|發展障礙"),
    ("職業安全衛生", r"職災|職安|工安|職業安全|勒令停工|工業意外|中毒|化學品|壓死|捲夾|倒塌|職場暴力"),
    ("跨國勞動力與移工", r"移工|外勞|外籍勞工|看護工|海外勞工"),
    ("職業訓練與技能", r"職訓|職業訓練|訓練|技能"),
    ("就業服務", r"就業服務|僱用獎助|媒合|求職|徵才|公共職缺"),
    ("青年就業", r"青年"), ("中高齡就業", r"中高齡|高齡就業|退休再就業"), ("婦女就業", r"婦女|懷孕|育嬰|性別平等|性平法"),
    ("社會保障", r"社會保障|社會保護|退休金|強積金|勞退|勞保|健保"),
    ("勞資關係", r"工會|罷工|勞資|團體協約"),
    ("勞動條件與工時", r"工時|最低工資|基本工資|工資|加班|勞動條件|職場霸凌"),
    ("勞動市場統計", r"失業率|就業人數|勞參率"),
    ("AI 與就業法規", r"人工智慧法|AI 法|AI法規"),
]
MAX_TAGS = 2


def classify(item):
    title = str(item.get("title") or "")
    body = re.sub(r"^【[^】]*】", "", str(item.get("summary") or ""))
    source, text = str(item.get("source_name") or ""), title + "\n" + body
    for name, rx in HOLD:
        if re.search(rx, text):
            return None, name
    where = next((v for rx, v in SOURCE_LINE if re.search(rx, source)), None)
    if where is None and re.search(r"APEC|亞太經合|國際勞工組織|\bILO\b", title):
        where = ("intl", None)
    if where is None:
        region = next((r for rx, r in COUNTRY if re.search(rx, title)), None)
        if region and re.search(r"臺灣|台灣|勞動部|移工", title):
            return None, "分不出是國內還是外國"        # e.g. Indonesian worker accident in Chiayi
        where = ("gov", region) if region else ("tw", None) if item.get("line") == "sentiment" else None
    if where is None:
        return None, "分不出主題線"
    # the title decides; the summary is used only when the title names no topic
    tags = [t for t, rx in TAGS if re.search(rx, title)] or [t for t, rx in TAGS if re.search(rx, body)]
    if not tags:
        return None, "沒有對應的標籤"
    doc = "法規" if re.search(r"條例|修法|法案|草案", title) else "統計數據" if re.search(r"統計", title) else "新聞"
    return {"line": where[0], "region": where[1], "tags": tags[:MAX_TAGS], "doc_type": doc}, None
