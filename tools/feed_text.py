"""Text rules that every feed importer applies before it writes its file (W-0460-16).

The site is read in many economies, so a reader must be able to tell where an item is from and what its numbers mean:
  - Chinese numerals that are quantities, years, dates or percentages become Arabic numerals (numbers());
  - Republic of China years and Japanese era years become common-era years, local short names of laws are written out;
  - an item about Taiwan that only says 勞動部, 立法院 or a city name says 臺灣 as well, and its amounts say 新臺幣;
  - 我國 and 我方 become 臺灣; plain text says 臺灣 and 中國大陸, names of organisations and documents stay as they are;
  - summary_problem() says why a summary is not good enough to show: it repeats the title, adds almost nothing, or is only a slogan.

A rule that is not sure changes nothing: text in quotation marks or title marks, names of organisations, numbers given as "forty or fifty"
and legal terms such as 非我國籍 stay as they are.
Every rule gives the same result when it is applied again. tidy() never changes source, url, date or original_title.
What a rule cannot decide is returned by warnings(), it is not changed.
"""
import re
from urllib.parse import urlsplit

QUOTED = re.compile("「[^」]*」|『[^』]*』|《[^》]*》|〈[^〉]*〉|“[^”]*”")


def outside_quotes(rule, t):
    """rule(t) with every quotation and document title put back as it was."""
    kept = []
    t = rule(QUOTED.sub(lambda m: kept.append(m[0]) or chr(0xE000 + len(kept) - 1), t))
    return re.sub("[\ue000-\uf8ff]", lambda m: kept[ord(m[0]) - 0xE000], t)


# ---- numerals -------------------------------------------------------------------------------------------------
DIG = {c: i for i, c in enumerate("零一二三四五六七八九")} | {"〇": 0, "兩": 2}
D = "零〇一二兩三四五六七八九"
UNIT = ("年|月|日|人|名|位|件|元|歲|家|宗|場|期|次|小時|項|個|款|天|週|班|所|份|倍|萬|億|筆|處|公斤|公里|公噸|英鎊|美元|歐元|日圓|韓元|越南盾|"
        "分鐘|張|座|間|床|堂|校|國|課|種|梯次|人次|點")
NUM = rf"[{D}十][{D}十百千萬億]*(?:點[{D}]+)?"


def value(s):
    """The number a Chinese numeral stands for; None when it is not one."""
    s, _, frac = s.partition("點")
    if frac and not all(c in DIG for c in frac):
        return None
    if all(c in DIG for c in s):
        n = int("".join(str(DIG[c]) for c in s)) if s else 0
    else:
        n = part = last = 0
        for c in s:
            if c in DIG:
                last = DIG[c]
            elif c in "十百千":
                part += (last or (1 if c == "十" and not part else 0)) * {"十": 10, "百": 100, "千": 1000}[c]
                last = 0
            elif c in "萬億":
                n = (n + part + last) * {"萬": 10**4, "億": 10**8}[c] if c == "億" else n + (part + last) * 10**4
                part = last = 0
            else:
                return None
        n += part + last
    return n + float("0." + "".join(str(DIG[c]) for c in frac)) if frac else n


def show(s):
    """45萬9,500 for 四十五萬九千五百; None when the numeral is not one."""
    v = value(s)
    if v is None:
        return None
    if isinstance(v, float):
        return f"{v:.{len(s.partition('點')[2])}f}"
    out = ""
    if v >= 10**8:
        out, v = f"{v // 10**8:,}億", v % 10**8
    if v >= 10**4:
        out, v = out + f"{v // 10**4:,}萬", v % 10**4
    return out + (f"{v:,}" if v or not out else "")


def numbers(s):
    """Years, dates, percentages and counts of two or more characters. One-character counts (三名) and article numbers (第四十六條) stay."""
    s = re.sub(r"(?<![0-9,.])([0-9]{1,3})萬0,?([0-9]{3})(?![0-9,])", lambda m: f"{int(m[1]) * 10000 + int(m[2]):,}", s)                    # 3萬0,900
    if not re.search(f"[{D}十]", s):
        return s
    plain = lambda t: "".join(str(DIG[c]) for c in t)
    s = re.sub(rf"(?<![{D}十百千萬])[一二][零〇九][零〇一二三四五六七八九]{{2}}(?![{D}十百千萬點])", lambda m: plain(m[0]), s)                    # 二零二六
    s = re.sub(rf"([廿卅])(?=[{D}]?(?:{UNIT}))", lambda m: {"廿": "二十", "卅": "三十"}[m[1]], s)
    s = re.sub(rf"(率[^，。；]{{0,8}}[至為達])([{D}十百]+(?:點[{D}]+)?)百分[點比]", lambda m: f"{m[1]}{show(m[2])}%" if show(m[2]) else m[0], s)     # a rate, not a difference
    s = re.sub(rf"([{D}十百]+(?:點[{D}]+)?)百分[點比]", lambda m: f"{show(m[1])}個百分點" if show(m[1]) else m[0], s)
    s = re.sub(r"百分之百", "100%", s)
    s = re.sub(rf"百分之([{D}十百]+(?:點[{D}]+)?)", lambda m: f"{show(m[1])}%" if show(m[1]) else m[0], s)
    s = re.sub(rf"(?<![{D}十百千萬第個每])([{D}十]{{1,3}})至([{D}十]{{1,3}})月(?!餘)", lambda m: f"{show(m[1])}至{show(m[2])}月", s)
    s = re.sub(rf"(?<![{D}十百千萬個每單])((?!兩)[{D}十]{{1,3}})月(?:([{D}十]{{1,3}})日)?",
               lambda m: f"{show(m[1])}月" + (f"{show(m[2])}日" if m[2] else "") if 1 <= (value(m[1]) or 0) <= 12 and (len(m[1]) == 1 or "十" in m[1] or re.match(rf"[{D}十]{{1,3}}[日至到、]", m.string[m.end():])) else m[0], s)
    s = re.sub(rf"(?<=[0-9]月)([{D}十]{{1,3}})([至到、])([{D}十]{{1,3}})日", lambda m: f"{show(m[1])}{m[2]}{show(m[3])}日", s)
    s = re.sub(rf"(?<![{D}十百千萬第零〇])([{D}]{{3,}})(?=萬|億|{UNIT}|[至到])", lambda m: plain(m[1]), s)                                      # 九九九四人

    def count(m):
        t = m[1]
        if re.search("[一二兩三四五六七八九]{2}[十百千萬億]|十[一二三四五六七八九]{2}", t):          # 四五十, 十七八: not one number
            return m[0]
        if len(t) < 2 or not re.search("[十百千萬億點]", t):
            return m[0]
        w = re.fullmatch(rf"(.*點[{D}]+)([萬億])", t)
        return show(w[1]) + w[2] if w else show(t) or m[0]
    s = re.sub(rf"(?<![{D}十百千萬億點第數幾0-9])({NUM}[萬億]?)(?=(?:多|餘)?(?:{UNIT})|[至到][{D}十0-9])(?!分之|大)", count, s)
    return s


# ---- where an item is from --------------------------------------------------------------------------------------
TW = "臺灣|台灣|中華民國|中華[臺台]北|全臺|全台|臺方|在臺|在台|訪臺|駐臺|來臺"
ABROAD = ("日本|韓國|南韓|中國|香港|澳門|越南|菲律賓|菲國|印尼|泰國|馬來西亞|新加坡|柬埔寨|緬甸|寮國|汶萊|印度|孟加拉|尼泊爾|斯里蘭卡|巴基斯坦|蒙古|澳洲|紐西蘭|美國|全美|加拿大|墨西哥|"
          "智利|秘魯|巴西|英國|英格蘭|蘇格蘭|威爾斯|愛爾蘭|德國|法國|荷蘭|比利時|瑞士|奧地利|義大利|西班牙|葡萄牙|瑞典|挪威|丹麥|芬蘭|波蘭|捷克|歐盟|歐洲|ILO|國際勞工組織|OECD|聯合國|世界銀行|APEC|"
          "東協|G20|全球|世界|亞洲|亞太|非洲|各國|俄羅斯|南非|沙烏地|科威特|阿聯|以色列|烏克蘭|土耳其|美光")
CITY = ("(?<!大)(?<!中華)(?:臺|台)(?:北|中|南|東)(?=[市縣，、（]|$)|新北市?|桃園市?|高雄市?|基隆市?|新竹[市縣]?|嘉義[市縣]?|嘉市|南市|北市|中市|高市|苗栗縣?|彰化縣?|南投縣?|雲林縣?|屏東縣?|宜蘭縣?|花蓮縣?|"
        "澎湖縣?|(?<!大)(?<!中華)(?:臺|台)(?:北|中|南)")
# words that only make sense for Taiwan, whatever else the text says
ONLY_TW = (r"勞發署|勞動力發展署|[高中北南桃新]分署|(?:高屏澎東|中彰投|雲嘉南|桃竹苗|北基宜花金馬)分署|立法院|勞保局|勞動部勞工保險局|衛福部|國發會|(?<!疲)勞保(?!護|障)|就安基金|就業安定基金|"
           + CITY)
BODY = r"(?<![國本南越賓尼亞坡門港洲蘭用生日韓美英德法旦蘭])勞動部|(?<![國本南越賓尼亞坡門港洲蘭])(?:外交部|教育部|經濟部|行政院|監察院|審計部|漁業署|職安署|移民署|農業部)"
TW_HOST = re.compile(r"\.tw$|(?:^|\.)(?:udn\.com|storm\.mg|ettoday\.net|nownews\.com|n\.yam\.com|tw\.news\.yahoo\.com|tw\.stock\.yahoo\.com|today\.line\.me|setn\.com|mirrormedia\.mg|cnyes\.com|"
                     r"bnext\.com\.tw|ctinews\.com|ctwant\.com|fclnews\.com|taiwanhot\.net|taisounds\.com|peopo\.org|nextapple\.com|newstaiwan\.net|taiwanreports\.com|tyenews\.com|i-meihua\.com|"
                     r"thehubnews\.net|contentplatform\.info|epochtimes\.com|chinatimes\.com|juksy\.com|life\.tw|migrant\.tw|pchome\.com\.tw)$")
HOSTS = {"mo": "澳門", "hk": "香港", "be": "比利時", "uk": "英國", "au": "澳洲", "nz": "紐西蘭", "sg": "新加坡", "my": "馬來西亞", "ph": "菲律賓", "th": "泰國", "id": "印尼", "vn": "越南", "kr": "韓國",
         "jp": "日本", "de": "德國", "fr": "法國", "nl": "荷蘭", "ie": "愛爾蘭", "ca": "加拿大", "ch": "瑞士", "at": "奧地利", "se": "瑞典", "no": "挪威", "dk": "丹麥", "fi": "芬蘭", "es": "西班牙",
         "it": "義大利", "pt": "葡萄牙", "pl": "波蘭", "cl": "智利", "pe": "秘魯", "mx": "墨西哥", "br": "巴西", "in": "印度", "bd": "孟加拉"}
COIN = {"香港": "港元", "澳門": "澳門元", "新加坡": "新加坡元", "澳洲": "澳元", "加拿大": "加元", "紐西蘭": "紐元", "美國": "美元"}
ANY = re.compile("|".join((TW, ABROAD, "國際|多國|[一-鿿]{2,4}(?:尼亞|維亞|斯坦|共和國)|哥倫比亞|阿根廷|埃及|約旦|卡達|阿曼|肯亞|迦納|烏干達|冰島|希臘|匈牙利|拉丁美洲|中東|加州|紐約|德州|北歐|瓦隆|布魯塞爾|倫敦|首爾|東京|大阪|京都|釜山|昆士蘭|新南威爾斯|維多利亞州|安大略|魁北克|卑詩")))
HAS_TW = re.compile(TW)


def host_of(e):
    return (urlsplit(str(e.get("url") or e.get("u") or "")).hostname or "").lower()


def is_tw(e):
    """An item about Taiwan: the site put it on the Taiwan line, or a Taiwan outlet writes about a body or a place in Taiwan."""
    text = e["title"] + (e.get("summary") or "")
    if e.get("region") in ("日本", "韓國", "歐盟成員國", "澳紐"):
        return False
    if e.get("line") == "tw":
        return bool(HAS_TW.search(text) or re.search(ONLY_TW + "|" + BODY, text) or not re.search(ABROAD, text))
    return bool(TW_HOST.search(host_of(e)) and (HAS_TW.search(text) or re.search(ONLY_TW + "|" + BODY, text)))


def economy(e):
    """The one economy an item without any name in its text is about; '' when that cannot be told."""
    if is_tw(e):
        return "臺灣"
    h = host_of(e)
    if h.endswith(".gov"):
        return "美國"
    if re.search(r"(?:^|\.)(?:gov|go|gob|gouv)\.[a-z]{2}$|(?:^|\.)canada\.ca$", h):
        return HOSTS.get(h.rsplit(".", 1)[-1], "")
    if e.get("region") in ("日本", "韓國"):
        return e["region"]
    return HOSTS.get(h.rsplit(".", 1)[-1], "") if e.get("line") == "gov" else ""

# 校名裡的地名（國立臺南大學）不是「哪個經濟體」的位置，不在前面插「臺灣」。
SCHOOL = re.compile(r"(?:市立|縣立)?(?:科技|師範|藝術|體育|教育|海洋)?(?:大學|高級中學|高中|高工|高商|高職|國中|國小|專科學校)(?![生小畢])")


def in_school_name(t, m):
    return t[:m.start()].endswith(("國立", "市立", "私立", "縣立")) or bool(SCHOOL.match(t, m.end()))


def say_where(e):
    """Put the economy in front of the body or city that the reader cannot place."""
    where = economy(e)
    if not where:
        return
    if where == "臺灣":
        for f in ("title", "summary"):
            t = e.get(f) or ""
            if t and not HAS_TW.search(t):
                names = ONLY_TW.replace(r"|(?<!疲)勞保(?!護|障)|就安基金|就業安定基金", "") + "|" + BODY
                m = next((x for x in re.finditer(names, t) if not in_school_name(t, x)), None)
                if m and re.match("外交部|教育部|經濟部", m[0]) and re.search(ABROAD, t):
                    continue                                              # another economy's ministry
                if m and re.search(rf"(?:{ABROAD.replace('|美光', '')}|斯坦|尼亞|維亞|共和國|[一-鿿]國)$", t[:m.start()]):
                    continue                                              # 緬甸勞動部
                if m and re.search("[一-鿿A-Za-z]$", t[:m.start()]) and re.match(rf"(?:{CITY})[一-鿿]{{0,4}}(?:{ORG}|廠)", t[m.start():]):
                    e[f] = "臺灣：" + t if f == "title" else t              # 美光桃園工會: the city is inside a name
                elif m and t[:m.start()].count("「") > t[:m.start()].count("」"):
                    e[f] = "臺灣：" + t if f == "title" else t              # a quotation is not changed
                elif m:
                    e[f] = t[:m.start()] + "臺灣" + t[m.start():]
    elif where == "澳門":
        for f in ("title", "summary"):
            if e.get(f) and "澳門" not in e[f]:
                e[f] = re.sub("特區政府|勞工(?:事務)?局|統計局", lambda m: "澳門" + m[0], e[f], count=1)
    foreign = re.search("[぀-ヿ가-힯]", e["title"]) or not re.search("[一-鿿]{4}", e["title"])
    if foreign and not re.search(r"\.gov$|\.(?:gov|go|gob|gouv)\.[a-z]{2}$", host_of(e)):
        return                      # an original title: only a government site tells where it is from
    if not ANY.search(e["title"] + (e.get("summary") or "")):
        e["title"] = f"{where}：{e['title']}"


# ---- money ---------------------------------------------------------------------------------------------------
CUR = re.compile(r"新臺幣|新台幣|台幣|臺幣|NT\$|美元|美金|港元|港幣|澳門元|澳門幣|澳元|澳幣|加元|加幣|新元|新加坡元|新幣|坡幣|人民幣|歐元|日圓|日元|韓元|韓圜|韓幣|令吉|泰銖|披索|越南盾|印尼盾|紐元|英鎊|盧比")
AMOUNT = "[0-9][0-9,.]*(?:[兆億萬千百]+[0-9,]*)*(?:多|餘)?"
MONEY = re.compile(rf"(?<![0-9.,兆億萬千百])(?<![0-9兆億萬千百][至到－～〜~-])(?:{AMOUNT}[至到－～〜~-])?{AMOUNT}元(?![旦素件月老化宵])")


def currency(e):
    """新臺幣 in front of the first amount of a title and of a summary; other economies: 澳元, 港元 ... on every amount."""
    text = e["title"] + (e.get("summary") or "")
    if not MONEY.search(text) or CUR.search(re.sub("新臺幣|新台幣|台幣|臺幣", "", text)):
        return
    if is_tw(e):
        if re.search(ABROAD, re.sub(rf"(?:{ABROAD})(?:籍|裔|商|移工|家事|女|看護|技師|技術|勞工|人)", "", text)):       # who, not where
            return
        for f in ("title", "summary"):
            if e.get(f) and not CUR.search(e[f]):
                e[f] = outside_quotes(lambda t: MONEY.sub(lambda m: "新臺幣" + m[0], t, count=1), e[f])
        return
    if CUR.search(text):
        return
    named = {k for k in COIN if k in text}
    where = named.pop() if len(named) == 1 else economy(e) if not named else ""
    if where in COIN and not HAS_TW.search(text):
        for f in ("title", "summary"):
            if e.get(f):
                e[f] = outside_quotes(lambda t: MONEY.sub(lambda m: m[0][:-1] + COIN[where], t), e[f])


# ---- short names, eras, wording ----------------------------------------------------------------------------------
SHORT = [(r"勞保就保", "勞工保險與就業保險"), (r"勞退勞保", "勞工退休金與勞工保險"), (r"職安法", "職業安全衛生法"), (r"勞基法", "勞動基準法"), (r"就服法", "就業服務法"), (r"性工法|性平法(?=修)", "性別平等工作法"), (r"強積金", "強制性公積金"),
         (r"(?<!疲)勞保局", "勞工保險局"), (r"(?<!疲)勞保(?!護|障)", "勞工保險"), (r"勞退基金", "勞工退休基金"), (r"(?<![外移])勞退(?:金|(?![出回休]))", "勞工退休金"),
         (r"(?<![成造])就保(?!護|障|持|留|密)", "就業保險"), (r"勞發署", "勞動力發展署"), (r"高分署", "高屏澎東分署"), (r"職災保險", "職業災害保險"), (r"災保(?=申報|[，。、])", "職業災害保險")]
ORG = "協會|工會|聯盟|基金會|促進會|公司|學會|聯合會|總會|總盟|商會|中心|陣線|鬥陣|智庫|事務所|大學|銀行|積體電路|高鐵|中油|松下|美光|電力|就業通|就業服務網|觀光研訓院|雲報|華語"
CN_NAME = ("大陸|醫藥|醫大|信託|時報|日報|勞工通訊|人民|家|外交部|財政部|人社部|人力資源|商務部|教育部|國務院|國家|全國|人大|最高|貿促會|副總理|駐|科學院|疾病|航空|國民黨|鋼鐵|石油|電視|廣播|人壽|青年救國團|"
           "[^，。、；：:「」（）()\\s的與在及對和於]{0,6}(?:大學|學院|中心|集團|基金|" + ORG.replace("公司|", "") + ")|擔任2026年亞太經合組織")
NOT_CN = "(?<![國高集初途心空發其文研版南])(?<![臺台](?=中國(?:[小中際稅立美]|民[中小運]|家歌)))中國(?!際|小|中生|中學|內(?![地蒙陸])|語)"            # 國中國小, 高中國中生, 集中國內, 年中國際


# Republic of China years. Not a year when one of these stands before it: 第110年會, 投保滿112年, 創立115年
ROC, NOT_YEAR = "1[01][0-9]", "第共逾達約近滿續立保過了"
AND = "(?:[、及和至到－～〜~-](?:民國)?)"
YEARS = re.compile(rf"(?<![0-9,.{NOT_YEAR}]){ROC}(?:年度?)?(?:{AND}{ROC}(?:年度?)?)*{AND}{ROC}(?=年(?!來|以上|以下|的?歷史|會|慶|校慶))")      # 113年、114年及115年
NOT_YEARS = re.compile(rf"[{NOT_YEAR}]{ROC}(?:年度?)?(?:{AND}{ROC}(?:年度?)?)*{AND}$")                                             # 滿110年至(115年)
FOREIGN_SPEAKER = re.compile(rf"(?:{ABROAD})[^，。；]{{0,14}}(?:表示|指出|說|稱|強調|宣布|認為|呼籲)[^。；]*我[國方]")      # 越南總理表示我國: not Taiwan


def wording(e, f, t):
    tw = is_tw(e)
    if f == "summary":
        t = re.sub(r"^(1[0-2]|[1-9])(月[0-9]{1,2}日，)(1[0-2]|[1-9])(月[0-9]{1,2}日，)", lambda m: m[3] + m[4] if m[1] == m[3] else m[1] + m[2], t)      # report date, then event date
        t = re.sub(r"(^|，)主體(?=[一-鿿])", r"\1", t)
        t = re.sub(r"(?<=[。；）])\s*(?:資料)?來源[：:][^。]{0,160}。?$", "", t)        # the source is a field of its own
        t = re.sub(r"(?<=。)\s*[a-z0-9.-]+\.[a-z]{2,}(?:/[!-~]*)?$", "", t)      # a source address left at the end
        t = re.sub(r"，?不[能可宜]直接(?:等同|解讀成|套用到?|推論到?)[^，。；]*(?:臺灣|台灣|我國)[^，。；]*", "", t)
    if (tw or e.get("line") == "tw") and not FOREIGN_SPEAKER.search(t):
        t = re.sub(r"(?<![自非])我國(?!際)(?:籍)?", lambda m: "臺灣籍" if m[0].endswith("籍") else "臺灣", t)
        t = re.sub("(?<![自敵])我方", "臺灣", t)
    t = re.sub(r"^MOU ?夥伴[：:｜|]? ?", "", t)                    # how the weekly report files it, not part of the news
    if re.search("ILO|國際勞工組織", e["title"] + (e.get("summary") or "")):                    # the ILO's own Chinese documents say 總幹事
        t = re.sub(r"(?:(?<=ILO)|(?<=ILO )|(?<=ILO的)|(?<=國際勞工組織)|(?<=國際勞工組織的)|(?<=選舉新任)|(?<=選任下一任)|(?<=：下任)|(?<=舉行下任))(?:副(?=秘書長))?秘書長|秘書長(?= ?(?:Gilbert|Houngbo|洪博))", lambda m: m[0].replace("秘書長", "總幹事"), t)
    t = re.sub(r"(?:中華)?民國 ?([0-9]{2,3})(?=年)((?:年[0-9]{1,2}月[0-9日底初中]{0,4}[至到－～〜~-])(1[01][0-9])(?=年))?", lambda m: f"{int(m[1]) + 1911}" + (m[2][:-3] + str(int(m[3]) + 1911) if m[2] else ""), t)
    if tw:
        t = re.sub(r"(?<![0-9,.第共逾達約近滿])(1[01][0-9])(年[^，。；、0-9]{0,4}[至到－～〜~-](?:民國)?)(1[01][0-9])(?=年)",
                   lambda m: str(int(m[1]) + 1911) + m[2].replace("民國", "") + str(int(m[3]) + 1911), t)                # 113年至115年: both ends or none
        t = re.sub(r"本國(?:籍)?(勞工|員工|看護|受僱者)", r"臺灣籍\1", t)
        t = re.sub(r"本國(?=及外[國籍])|本國籍", "臺灣籍", t)
        # a bare 115年 may be a duration (創立115年, 投保112年以上): changed when a month, a season or a word like 自 says that it is a date,
        # or when it is last year, this year or next year for this item
        y = int(str(e.get("date") or "0")[:4] or 0) - 1911
        def is_year(n, before, after):
            return (abs(int(n) - y) <= 1 or re.match(r"年(?:度|[0-9]{1,2}月|前[0-9一二三]季|第[0-9一二三四]季|[上下]半年|全年|底)", after) or re.search("[自由較]$", before)) and not NOT_YEARS.search(before)

        def years(m):                                                     # years in one list are changed together or not at all
            if not any(is_year(n[0], m.string[:m.start() + n.start()], m.string[m.start() + n.end():]) for n in re.finditer(ROC, m[0])):
                return m[0]
            return re.sub(ROC, lambda n: str(int(n[0]) + 1911), m[0].replace("民國", ""))
        t = YEARS.sub(years, t)
        t = re.sub(rf"(?<![0-9,.{NOT_YEAR}])({ROC})(?=年(?!來|以上|以下|間|的?歷史|會|慶|校慶))",
                   lambda m: str(int(m[1]) + 1911) if is_year(m[1], m.string[:m.start()], m.string[m.end():]) else m[0], t)
    if not re.search("[぀-ヿ]", t) or f == "summary":
        t = re.sub(r"(?<![「『《])令和(元|[0-9]{1,2})年", lambda m: f"{2018 + (1 if m[1] == '元' else int(m[1]))}年", t)
        t = re.sub(r"(20[0-9]{2})年(度?)[（(]\1(?:年度?)?[）)]", r"\1年\2", t)
    for rx, full in SHORT:
        if full not in t:
            t = re.sub(rx, full, t, count=1)
    t = re.sub("新?台幣", "新臺幣", t)
    t = re.sub(rf"台灣(?![^，。、；：:「」（）()\s]{{0,12}}(?:{ORG}))", "臺灣", t)
    t = re.sub(rf"{NOT_CN}(?!{CN_NAME})", "中國大陸", t)
    return t


def tidy(e):
    """All text rules on one entry (title and summary only). The entry is changed in place and returned."""
    if e.get("kind") in ("tool", "paper") and str(e.get("id", "")).startswith(("gh-", "arxiv-")):
        return e                    # names and technical descriptions: nothing here is about an economy
    for f in ("title", "summary"):
        if e.get(f):
            e[f] = outside_quotes(lambda t: wording(e, f, numbers(t)), e[f])
        if e.get(f) and is_tw(e):                                         # the name of an event keeps its 115年, the year is added after it
            e[f] = re.sub(r"(「(1[01][0-9])年[^」，。；]{2,40}」)(?!（20)", lambda m: f"{m[1]}（{int(m[2]) + 1911}年）", e[f])
    currency(e)
    say_where(e)
    for f in ("title", "summary"):
        if e.get(f):                                                      # 臺灣台中市, 臺灣高市 -> 臺灣臺中市, 臺灣高雄市
            t = re.sub("臺灣台(?=[北中南東])", "臺灣臺", e[f])
            e[f] = re.sub("臺灣([北中南高])市", lambda m: f"臺灣{'高雄' if m[1] == '高' else '臺' + m[1]}市", t)
    return e


OUTLET = re.compile(r"^[\w一-鿿]{1,6}(?:日報|時報|晚報|週刊|新聞網|電視臺|電視台|通訊社|新聞|報)$")


def warnings(e):
    """What a reader may not understand and no rule can put right. Printed by the importers, never blocks an item."""
    out, text = [], e["title"] + (e.get("summary") or "")
    if e.get("kind") in ("tool",) or str(e.get("id", "")).startswith("arxiv-"):
        return out
    if OUTLET.match(e["title"]):
        out.append("標題只有媒體名稱")
    if MONEY.search(text) and not CUR.search(text):
        out.append("金額沒有幣別")
    if e.get("line") in ("gov", "tw") and not ANY.search(text):
        out.append("看不出是哪個經濟體")
    return out


# ---- is the summary worth showing ----------------------------------------------------------------------------------
LEAD = re.compile(r"^(?:據?[^，。]{0,40}(?:報導|標題|新聞指出)[^，。]{0,4}，|[0-9]{1,2}月[0-9]{1,2}日，|(?:[0-9]{4}年)?[0-9]{1,2}月[0-9]{1,2}日，|(?:臺灣|台灣|日本|韓國|香港|澳門|越南|美國)，)+")
HEADLINE_ONLY = re.compile(r"標題(?:指|顯示|載明|內容|報導|，)|標題.{0,6}(?:指出|顯示)|節錄僅|僅有標題")
SLOGAN = re.compile("致力|持續|推動|提升|強化|共創|攜手|打造|展現|促進|落實|深化|優化|完善|積極|高度重視|支持|關注|加強|協助|接軌")
FACT = re.compile(r"[0-9][0-9,.]*[兆億萬千百]*(?:多|餘)?(?:%|個百分點|美元|歐元|英鎊|韓元|日圓|元|人|家|名|歲|件|位|場|座|處|倍|小時|天|週|個月)")
# words that only say that something was published or reported: they are not facts about the subject
FILL = re.compile("發布|公布|公開|出版|刊出|刊登|探討|研究|報告|工作論文|文件|摘要|媒體|報導|指出|表示|被|有關|關於|相關|美國國家經濟研究局|世界銀行(?:政策)?|經濟合作暨發展組織|[（(][A-Za-z0-9 .-]+[）)]|之|的|一則|一份|一篇|該|此")


def core(s):
    return re.sub(r"[^0-9A-Za-z一-鿿぀-ヿ가-힯]", "", s.replace("台", "臺")).lower()


def added(title, summary):
    """How many characters of the summary are not in the title: every run of two or more characters that the title has is taken away."""
    t, s, n, i = core(title), core(summary), 0, 0
    while i < len(s):
        k = 0
        while i + k < len(s) and s[i:i + k + 1] in t:
            k += 1
        if k >= 2:
            i += k
        else:
            n, i = n + 1, i + 1
    return n


def summary_problem(e):
    """Why this summary should not be shown yet; '' when it may. News, reports and papers only: a tool is one line by design."""
    s, t = (e.get("summary") or "").strip(), e.get("title") or ""
    if not s or e.get("kind") not in ("news", "report", "paper"):
        return ""
    body = LEAD.sub("", s)
    curated = str(e.get("id", "")).startswith(("apec-", "arxiv-"))            # one line written for the site, with the title translated beside it
    if not re.search("[一-鿿]{4}", t):
        curated = True                                                        # the summary tells what a title in another language says
    body = body if curated else FILL.sub("", body)
    new, size = added(t, body), len(core(body))
    known = set(re.findall(r"[0-9]+(?:[.,][0-9]+)*", t))
    facts = {x for x in FACT.findall(body) if re.match(r"[0-9.,]*[0-9]", x)[0] not in known}
    if core(s) == core(t):
        return "和標題相同"
    if HEADLINE_ONLY.search(s) and new < 35:
        return "只依標題寫成"
    if new < (8 if curated or facts else 16) or (not curated and new < 24 and new < 0.62 * size and not facts):
        return "扣掉標題後沒有新的事實"
    if not facts and new < 60 and len(SLOGAN.findall(body)) >= 3 and len(SLOGAN.findall(body)) * 14 > new:
        return "只有泛論"
    return ""
