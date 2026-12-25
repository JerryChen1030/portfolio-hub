"""Check an automated update of src/data/feed-events.json before it may merge without the owner (W-0460-03).

Compared with the same file on the base commit, an automated update may only ADD items:
  changed_other    names, gaps or checked differ, or an existing item was changed, removed or doubled
  added            more than 20 new items, or none
  item             a new item has a wrong field (see item_problem): kind, level, stage, source type and actors come from fixed
                   lists, date is within the last 70 days, link is https on a public host, texts are short Traditional Chinese
                   (no simplified characters, no "China Taiwan" wording) without e-mail, phone, ID, key, link, markup,
                   control or surrogate characters, and it carries auto=1 so the page can say so
  duplicate        two items with the same link (after norm_url), or the same date and title
  withdrawn        the owner took this item down before: it was once on the base ref and is not any more (see withdrawn()),
                   or it is on the manual list tools/events_skip.json. The same link (norm_url: host case, trailing slash, utm_* and lang
                   parameters, fragment ignored), the same event (same()), or the same day with a party in common (whatever the kind) is refused.
                   An item whose title was edited but whose link is still on the page was not taken down.
  link host        (when the caller passes sites, as main() does with SOURCE_SITES) a new item must link to one of the sites the VM job reads

Usage: python -I tools/check_events.py [<path>] --base-ref <git ref> [--today YYYY-MM-DD]
Exit code: 0 pass, 1 a check failed, 2 input not readable (including a history that cannot be read: a shallow clone fails closed).
Output is ASCII only (non-ASCII is escaped), so a console with a narrow code page cannot crash it.
"""
import argparse
import datetime as dt
import json
import re
import subprocess
import sys
from pathlib import Path
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

sys.path.insert(0, str(Path(__file__).resolve().parent))
import check_feed  # noqa: E402  same patterns for e-mail, phone, ID and keys

ROOT = Path(__file__).resolve().parents[1]
FILE = "src/data/feed-events.json"
SKIP_FILE = "tools/events_skip.json"
MAX_ADDED, DAYS = 20, 70
KEYS = ("d", "k", "t", "s", "a", "lv", "st", "src", "u", "auto")
THEMES = ("移工", "身障", "高齡", "青年", "性別", "技能與職訓", "社會保險", "工資與工時", "職業安全", "就業服務", "勞資關係", "AI與數位")      # same list as "themes" in feed-events.json
FORMS = ("雙邊", "多邊", "第三地", "視訊")
OPT = {"tp": (THEMES, 3), "fm": (FORMS, 3)}                          # optional: what the event is about; how a meeting was held
ECONOMIES = ("Australia", "Brunei Darussalam", "Canada", "Chile", "China", "Hong Kong, China", "Indonesia", "Japan", "Korea", "Malaysia", "Mexico", "New Zealand",
             "Papua New Guinea", "Peru", "Philippines", "Russia", "Singapore", "Chinese Taipei", "Thailand", "United States", "Viet Nam")
LEVELS = ("元首或總理", "部長級", "副部長級", "國會", "政府")
STAGES = {0: ("已舉行",), 1: ("已宣布", "已簽署", "已生效", "已展延"), 2: ("已宣布", "已生效", "草案審議", "已通過", "已頒布")}
SOURCES = ("官方", "國際組織", "官媒", "媒體")
# the sites apec_events.py can produce a link on: site() of each url in the VM job's sources.json (a test on the VM side keeps this list equal to it)
SOURCE_SITES = ("baochinhphu.vn", "bernama.com", "federalregister.gov", "govt.nz", "ilo.org", "info.gov.hk", "kemnaker.go.id", "mhlw.go.jp", "mintrab.gob.cl", "moel.go.kr", "mof.gov.bn", "moha.gov.vn",
                "mol.gov.tw", "mom.gov.sg", "pna.gov.ph", "postcourier.com.pg", "prd.go.th", "wda.gov.tw", "www.gob.mx", "www.gob.pe", "www.gov.cn")
HOST = re.compile(r"(?!\d+(?:\.\d+)*$)(?:[a-z0-9-]+\.)+[a-z]{2,}")
# text with control characters (newline included), zero-width and direction marks, or lone surrogates
BAD_TEXT = re.compile("[<>\x00-\x1f\x7f-\x9f" + chr(0x200b) + "-" + chr(0x200f) + chr(0x202a) + "-" + chr(0x202e) + chr(0x2066) + "-" + chr(0x2069)
                      + chr(0xd800) + "-" + chr(0xdfff) + chr(0xfeff) + chr(0xad) + chr(0x2028) + chr(0x2029) + chr(0x2060) + "-" + chr(0x2064) + "]|https?:|www\\.")


# ---- text rules begin (host apec_events.py and site tools/check_events.py keep this block identical)
SIMPLE_CHARS = "皑蔼碍爱袄奥坝罢摆败颁办绊帮绑镑谤剥饱宝报鲍辈贝钡狈备惫绷笔毕毙币闭边编贬变辩辫标鳖别瘪濒滨宾摈饼拨钵铂驳补财参残惭惨灿苍舱仓沧厕侧册测层诧搀掺蝉馋谗缠铲产阐颤场尝长偿肠畅钞车彻尘陈衬撑称惩诚骋迟驰耻齿炽冲宠畴踌筹绸橱厨锄雏础储处传疮闯创锤纯绰辞词赐聪葱囱从丛凑蹿窜错达带贷担单郸掸胆惮诞弹当挡荡档捣岛祷导盗灯邓敌涤递缔颠点垫电钓调谍叠钉顶锭订丢东动栋冻犊独读赌镀锻断缎兑队对顿钝夺堕鹅额讹恶饿尔饵贰发罚阀珐矾钒烦贩饭访纺飞诽废费纷坟奋愤粪枫锋风疯冯缝讽凤肤辐抚辅赋负讣妇缚该钙盖秆赣冈刚钢纲岗镐搁鸽阁铬个给龚宫巩贡钩沟购够蛊顾剐关观馆惯贯广规归龟闺轨诡贵刽辊滚锅国过骇韩汉号阂鹤贺横恒轰鸿红壶护沪户哗华画话欢环还缓换唤痪焕涣黄谎挥辉毁贿秽会烩汇讳诲绘荤浑获货祸击积饥迹讥鸡绩缉辑级挤蓟剂济计记际继纪夹荚颊贾钾驾歼监坚笺间艰缄检碱硷拣捡简俭减槛鉴践贱见键舰剑饯渐溅涧将浆蒋桨奖讲酱胶浇骄娇搅铰矫侥脚饺缴绞轿较阶节结诫届紧锦仅谨进晋烬尽劲荆茎鲸经颈静镜径痉竞净纠厩旧驹举锯惧剧鹃绢觉决诀绝钧军骏开凯颗壳课垦恳抠库裤块侩宽矿旷况亏岿窥馈溃扩阔莱来赖蓝栏拦篮阑兰澜谰揽览懒缆烂滥捞劳涝乐镭垒类泪鲤礼丽厉励砾历傈沥隶俩联莲连镰涟敛脸链恋炼练粮凉两辆谅疗辽镣猎临邻鳞凛赁龄铃灵领馏刘龙聋咙笼垄拢陇楼娄搂篓芦卢颅庐炉掳卤虏鲁赂禄录陆驴吕铝侣屡缕虑滤绿峦挛孪滦乱抡轮伦仑沦纶论萝罗逻锣箩骡骆络妈玛码蚂马骂吗买麦卖迈脉瞒馒蛮满谩猫锚铆贸酶没镁门闷们锰梦谜弥觅幂绵缅庙灭悯闽鸣铭谬谋亩呐钠纳难挠脑恼闹馁内拟腻撵酿鸟聂啮镊镍柠狞拧钮纽脓浓农疟诺欧鸥殴呕沤盘庞抛赔喷鹏骗飘频贫凭评泼颇铺谱脐齐骑岂启弃讫牵钎铅迁签谦钱钳潜浅谴堑枪呛墙蔷强抢锹桥乔侨翘窍窃钦亲寝轻氢倾顷请庆琼穷趋区躯驱龋颧权劝却鹊让饶绕热韧认纫荣绒软锐闰润萨鳃赛叁伞丧骚扫涩杀刹纱筛删闪陕赡缮墒伤赏烧绍赊摄慑设绅审婶肾渗声绳师狮湿诗时蚀实识驶势释饰视试寿兽枢输书赎属术树竖数帅双谁税顺说硕烁丝饲耸怂颂讼诵擞苏诉肃虽随绥岁孙损笋缩琐锁獭挞酞态摊贪瘫滩坛谭谈叹汤烫涛绦讨腾誊锑题屉条贴铁厅烃铜统头秃图团颓蜕脱鸵驮驼椭袜弯湾顽韦违围为潍维苇伟伪纬谓卫温闻纹稳问挝蜗涡窝卧呜钨乌诬无芜吴坞雾务误锡牺袭习铣戏细虾辖峡侠狭厦吓锨鲜纤贤衔闲显险现献县馅宪线厢镶乡详响项萧嚣销晓啸协挟胁谐写泻谢锌衅兴汹锈绣虚嘘须许叙绪续轩悬选癣绚学勋询寻驯训讯逊压鸦鸭哑亚讶阉烟盐严颜阎艳厌砚谚验鸯杨扬疡阳养样瑶摇尧遥窑谣药爷页业叶医铱颐遗仪蚁艺亿忆义诣议谊译绎荫阴银饮隐樱婴鹰应缨莹萤营荧蝇赢颖哟拥痈咏忧邮铀犹诱舆鱼渔娱屿语狱誉预驭鸳渊辕园员圆缘远约跃钥粤悦阅郧匀陨运蕴酝晕韵杂灾载攒暂赞赃脏凿枣责择则泽贼赠轧铡闸栅诈斋债毡盏斩辗崭栈战绽张涨帐账胀赵蛰辙锗这贞针侦诊镇阵挣睁狰争帧郑证织职执纸挚掷帜质滞钟终肿众诌轴皱昼骤猪诸诛烛瞩嘱贮铸驻专砖转赚桩装妆壮状锥赘坠缀谆浊兹资渍踪综总纵邹诅组钻"      # 常見的簡體專用字：GB2312 一級字裡 Big5 寫不出來的，繁體不會用到
NOT_TW = ("中國台灣", "中國臺灣", "台灣省", "臺灣省", "台灣地區", "臺灣地區")      # 把臺灣寫成中國的一部分（TW_RX 另收中間夾空白、點、軟連字號、「的」「之」的寫法）
GAP = "[\\s·・" + chr(0xad) + chr(0x2060) + "]*"
TW_RX = ("中國(?:大陸|所屬)?" + GAP + "(?:的|之)?" + GAP + "[台臺](?:灣|北)|[台臺]灣\\s*[（(]\\s*中國|[台臺]灣當局"
         "|[台臺]灣\\s*[,，]\\s*中國(?:大陸(?![、與和及])|(?!大陸)(?![、與和及]))")
INVISIBLE = re.compile("[" + chr(0xad) + chr(0x2060) + "-" + chr(0x2064) + chr(0x200b) + "-" + chr(0x200f) + chr(0xfeff) + "]")
SIMPLE_RE = re.compile("[" + SIMPLE_CHARS + "]|" + "|".join(NOT_TW) + "|" + TW_RX)
CJK = chr(0x4e00) + "-" + chr(0x9fff)


class _Plain:
    """比對前先去掉軟連字號、U+2060、零寬字，免得用它們把字拆開。"""

    def __init__(self, rx):
        self.rx = rx

    def search(self, s):
        return self.rx.search(INVISIBLE.sub("", str(s)))


SIMPLE = _Plain(SIMPLE_RE)
TITLES = "副部長|部長|副總理|總理|副總統|總統|副首相|首相|副主席|主席|副署長|署長|局長|大使|大臣|次長|司長|廳長|省長|市長|議長|秘書長|理事長|會長"
NOT_NAME = "級會談議晤見面核定出席簽署簽訂簽字在於與和及或的將已並也還是有可須應批准主持參加參與召開舉行通過公布發布提出回應認為呼籲同意決定任命接見致訪率共同聯席團等們為對向就從由以當如若但而即則才都各每另該其本此間之雙宣聲辦府院室部署局廳處組課班政黨委員代隊員工作業"
NOT_NAME_W = ("進行|交換|換文|視訊|重申|承諾|確認|互訪|歡迎|啟動|敲定|重啟|表示|表達|強調|指出|宣示|批准|訪問|視察|致詞|發表|討論|商討|洽談|磋商|協商|呼籲|要求|希望|期待|預計|續簽|續約|延長|擴大|推動|促進|落實|檢討|審議|宣告|聯合|赴|前往|正式|透過|首次|再度|兩度|重點|親自|獲|最終")
TITLED_A = re.compile(rf"(?:{TITLES})(?!{NOT_NAME_W}|[{NOT_NAME}])([{CJK}]{{2,4}})(?=[，、於在與和表指出說稱。；\s]|宣布|簽署|出席|會見|強調|$)")      # 職稱後面直接接 2 到 4 個字再接虛詞或動詞：像人名
TITLED_A2 = re.compile(rf"(?:{TITLES})(?!{NOT_NAME_W}|[{NOT_NAME}])([{CJK}]{{5,6}})(?=宣布|簽署|出席|會見|表示|指出|說|稱)")      # 音譯的長名字（5、6 個字），後面一定接這幾個動詞
TITLED_B = re.compile(rf"([{CJK}]{{2,12}})(?:總統|部長|總理|主席|首相)(?![府級團選院])")                                                             # 人名接職稱：李在明總統
TITLED_C = re.compile(rf"(?:{TITLES})\s*[（(]([{CJK}]{{2,4}}(?:[、，,及和與][{CJK}]{{2,4}})*)[）)]")                                       # 職稱（人名、人名）
LATIN_NAME = r"[A-Z][a-z']+(?:-[A-Za-z']+)?(?:[\s\-]+[A-Z][a-z']+(?:-[A-Za-z']+)?)+"
TITLED_D = (re.compile(rf"(?:{TITLES})\s*[（(]?\s*({LATIN_NAME})"), re.compile(rf"({LATIN_NAME})\s*[（(]?\s*(?:{TITLES})"))   # 職稱旁兩個以上大寫開頭的拉丁字
LATIN_OK = ("Viet Nam", "Hong Kong", "New Zealand", "Papua New Guinea", "United States", "Chinese Taipei", "Brunei Darussalam", "South Korea", "United Kingdom", "Saudi Arabia", "South Africa", "Sri Lanka", "Costa Rica")
STOPW = ("勞動", "勞工", "勞務", "人力", "外交", "金融", "財政", "經濟", "教育", "衛生", "國防", "農業", "林業", "工業", "商業", "貿易", "能源", "交通", "內政", "司法", "社會", "移民", "就業", "技能", "職訓", "科技", "文化", "觀光",
         "環境", "國土", "公共", "兩國", "雙方", "各國", "該國", "外國", "本國", "新任", "現任", "前任", "首席", "常務", "政務", "國務", "行政", "立法", "地方", "中央", "聯邦", "峰會", "委員會", "會議", "大會", "部門", "石油", "高層",
         "高階", "高級", "雙邊", "多邊", "國會", "立法院", "通過", "修正", "簽署", "合作", "協議", "備忘錄", "成員", "全體", "各部", "各自", "主管", "相關", "有關", "專責", "負責", "資深", "常任", "主要", "國家", "政府", "聯合",
         "共同", "輪值", "高官", "官員", "官方", "代理", "常駐", "特使", "特別", "全權", "與", "和", "及", "安全", "事務", "任命", "全球", "許可", "白宮")
LEADERS = ("川普", "習近平", "普丁", "普京", "石破茂", "高市早苗", "李在明", "馬可仕", "普拉伯沃", "安華", "安瓦爾", "黃循財", "阿努廷", "佩東坦", "蘇林", "范明政", "艾班尼斯", "拉克森", "卡尼", "薛恩鮑姆",
           "賴清德", "李家超", "哈山納爾", "馬拉佩", "博魯阿爾特", "博里奇", "拜登", "岸田文雄", "尹錫悅", "李強(?![調度烈])")      # 現任元首與總理的常見譯名：寫了人名就不收，不管有沒有接職稱
LEADER_RX = re.compile("|".join(LEADERS))
SURNAMES = "金李朴崔鄭姜趙尹張林韓吳申徐權黃安宋柳洪全高文孫梁曹白許南沈盧河郭成車朱禹具辛任田閔劉陳王楊周馬胡何羅謝唐馮鄧彭曾蕭董潘袁蔡蔣余杜葉程魏蘇呂丁姚鍾譚陸范汪廖石賈夏方鄒熊孟秦邱侯江薛閻段雷龍黎史陶賀毛郝顧龔邵萬錢嚴賴阮武莫孔湯向常溫康施牛樊葛邢易喬伍龐顏倪莊聶章魯嶽翟殷詹歐耿關蘭焦俞左甘祝包寧符舒柯紀梅童凌山佐鈴渡吉松岡藤橋岸菅麻"
NOT_NAME_END = "部府院署局會級處所團盟"


def _name_before(ctx):
    """職稱前面連著的中文字裡，有沒有像人名的 2 到 4 個字（姓開頭）；先把國名與機關、職務用語切掉。"""
    for w in sorted(STOPW + PLACES + tuple(TITLES.split("|")), key=len, reverse=True):
        ctx = ctx.replace(w, "|")
    tail = ctx.rsplit("|", 1)[-1].rstrip("副")
    for k in (4, 3, 2):
        s = tail[-k:]
        if len(s) == k and s[0] in SURNAMES and s[-1] not in "方國" and not any(c in NOT_NAME_END for c in s):         # 越方、孟國這類簡稱不是人名
            return s
    return ""


def _name_in_parens(inner):
    for n in re.split("[、，,及和與]", inner):
        if n and n not in PLACES and not n.endswith(tuple(NOT_NAME_END)) and not any(w in n for w in STOPW if len(w) > 1):
            return n
    return ""


class _Person:
    """標題或摘要像是寫了人的姓名（只寫職務才行）。回傳第一個命中的 re.Match，沒有就回 None。"""

    def search(self, s):
        s = str(s)
        m = LEADER_RX.search(s)
        if m:
            return m
        m = TITLED_A.search(s) or TITLED_A2.search(s)
        if m:
            return m
        for m in TITLED_B.finditer(s):
            if _name_before(m[1]):
                return m
        for m in TITLED_C.finditer(s):
            if _name_in_parens(m[1]):
                return m
        for rx in TITLED_D:
            for m in rx.finditer(s):
                if not any(m[1].startswith(p) for p in LATIN_OK):
                    return m
        return None


TITLED = _Person()
# ---- text rules end
SIMPLIFIED = SIMPLE


# ---- same() begin (host apec_events.py and site tools/check_events.py keep this block identical)
PLACES = ("巴布亞紐幾內亞", "巴布亞新幾內亞", "沙烏地阿拉伯", "歐洲自由貿易聯盟", "經濟合作暨發展組織", "國際勞工組織", "國際移民組織", "金磚國家", "印度尼西亞", "澳大利亞", "馬來西亞",
          "羅馬尼亞", "保加利亞", "阿爾巴尼亞", "烏茲別克", "斯里蘭卡", "巴基斯坦", "哥倫比亞", "中華臺北", "中華台北", "中國大陸", "新加坡", "菲律賓", "紐西蘭", "加拿大", "墨西哥", "俄羅斯",
          "義大利", "西班牙", "葡萄牙", "比利時", "奧地利", "匈牙利", "孟加拉", "柬埔寨", "東帝汶", "東協", "歐盟", "越南", "韓國", "日本", "中國", "臺灣", "台灣", "香港", "泰國", "美國",
          "智利", "秘魯", "印尼", "巴紐", "澳洲", "汶萊", "寮國", "德國", "印度", "英國", "巴西", "南非", "科威特", "緬甸", "阿聯", "芬蘭", "法國", "荷蘭", "瑞士", "波蘭", "捷克", "丹麥", "挪威",
          "土耳其", "以色列", "約旦", "卡達", "埃及", "摩洛哥", "尼泊爾", "蒙古")
COMMON = ("國會", "立法院", "通過", "修正", "修訂", "簽署", "頒布", "公布", "生效", "法", "協議", "備忘錄", "合作")
STRIP = tuple(sorted(PLACES + COMMON, key=len, reverse=True))
LAW_STAGES = ("已通過", "已頒布", "已生效")


def core(t):
    """標題去掉國名與共通字之後，只留下字與數字。"""
    for w in STRIP:
        t = t.replace(w, "")
    return "".join(c for c in t if c.isalnum())


def bigrams(s):
    return {s[i:i + 2] for i in range(len(s) - 1)}


def day_of(d):
    return dt.date.fromisoformat(d if len(d) == 10 else d + "-15")


def same(a, b):
    """同一件事。同一個網頁：日期也相同才算（同一頁記了兩個階段，不算）。其餘：類別相同、參與方有交集、日期差 5 天內（只有年月的 20 天內）。
    法規與政策還要標題去掉國名與共通字後相似；同一部法從通過到頒布或生效，45 天內也算。
    會談與協議還要雙邊對雙邊或多邊對多邊、參與方重疊至少兩方且占聯集六成，而且標題去掉國名與共通字後不是明顯不同。"""
    if a["u"] == b["u"]:
        return a["d"] == b["d"]
    if a["k"] != b["k"] or not set(a["a"]) & set(b["a"]):
        return False
    gap = abs((day_of(a["d"]) - day_of(b["d"])).days)
    exact = len(a["d"]) == len(b["d"]) == 10
    ca, cb = core(a["t"]), core(b["t"])
    p, q = bigrams(ca), bigrams(cb)
    if a["k"] == 2:
        if not (p and q and len(p & q) >= 0.4 * min(len(p), len(q))):
            return False
        return gap <= (5 if exact else 20) or (exact and gap <= 45 and a.get("st") in LAW_STAGES and b.get("st") in LAW_STAGES and a["st"] != b["st"])
    x, y = len(a["a"]), len(b["a"])
    if gap > (5 if exact else 20) or not (x == y == 2 or (x >= 3 and y >= 3)):
        return False
    u, v = set(a["a"]), set(b["a"])
    if len(u & v) < 2 or len(u & v) < 0.6 * len(u | v):
        return False
    return not (len(ca) >= 4 and len(cb) >= 4 and len(p & q) < 0.25 * min(len(p), len(q)))
# ---- same() end


def site(h):
    """Same rule as apec_events.site(): the registrable-looking tail of a host name (three labels under gov, go, gob, com, co, org, or)."""
    p = (h or "").lower().split(".")
    n = 3 if len(p) > 2 and p[-2] in ("gov", "go", "gob", "com", "co", "org", "or") else 2
    return ".".join(p[-n:])


def norm_url(u):
    """For comparing links: host in lower case, no trailing slash, no fragment, no utm_* or lang parameters. Anything that is not a link comes back as it is."""
    if not isinstance(u, str):
        return ""
    try:
        p = urlsplit(u.strip())
        q = sorted((k, v) for k, v in parse_qsl(p.query, keep_blank_values=True) if not (k.lower().startswith("utm_") or k.lower() == "lang"))
        return urlunsplit((p.scheme.lower(), p.netloc.lower(), p.path.rstrip("/"), urlencode(q), ""))
    except ValueError:
        return u.strip()


def show(x, n=120):
    """ASCII-only text for the console and the log."""
    return ascii(str(x)[:n])[1:-1]


def taipei_today():
    return dt.datetime.now(dt.timezone(dt.timedelta(hours=8))).date()


def item_problem(v, names, today, sites=None):
    """Why this new item may not go up; empty when it may. With sites, the link must be on one of them."""
    if not set(KEYS) <= set(v) <= set(KEYS) | set(OPT) or v["auto"] != 1:
        return "fields"
    for k, (names_, most) in OPT.items():
        x = v.get(k, [])
        if not isinstance(x, list) or len(x) > most or any(not isinstance(y, str) or y not in names_ for y in x) or len(set(x)) != len(x) or (k == "fm" and x and v["k"] != 0):
            return "themes or meeting form"
    if not all(isinstance(v[k], str) for k in ("d", "t", "s", "lv", "st", "src", "u")) or not isinstance(v["k"], int) or isinstance(v["k"], bool):
        return "field types"
    if v["k"] not in STAGES or v["st"] not in STAGES[v["k"]] or v["lv"] not in LEVELS or v["src"] not in SOURCES:
        return "kind, stage, level or source type"
    if v["k"] == 0 and v["lv"] not in LEVELS[:3]:
        return "meeting level"
    a = v["a"]
    if not isinstance(a, list) or not 1 <= len(a) <= 25 or any(not isinstance(x, str) for x in a) or len(set(a)) != len(a) or any(x not in ECONOMIES and x not in names for x in a):
        return "actors"
    if not any(x in ECONOMIES for x in a) or (v["k"] < 2 and len(a) < 2):
        return "actors: no APEC economy, or one side only"
    m = re.fullmatch(r"(20[0-9]{2})-([0-9]{2})(?:-([0-9]{2}))?", v["d"])
    try:
        d = dt.date(int(m[1]), int(m[2]), int(m[3] or 1))
    except (TypeError, ValueError):
        return "date"
    if d > today or (today - d).days > DAYS + (0 if m[3] else 31):
        return "date out of range"
    try:
        u = urlsplit(v["u"])
        port = u.port
    except ValueError:
        return "link"
    if u.scheme != "https" or u.username is not None or port or not HOST.fullmatch(u.hostname or "") or re.search(r"[\s<>\"'\\]", v["u"]) or len(v["u"]) > 500:
        return "link"
    if sites is not None and site(u.hostname) not in sites:
        return "link host is not one of the source sites"
    text = v["t"] + "\n" + v["s"]
    if not 6 <= len(v["t"]) <= 40 or not 10 <= len(v["s"]) <= 120 or len(re.findall("[" + chr(0x4e00) + "-" + chr(0x9fff) + "]", text)) < 14:
        return "text length or language"
    if SIMPLIFIED.search(text):
        return "simplified characters or China-Taiwan wording"
    if TITLED.search(text):
        return "looks like a person's name (use the position only)"
    if BAD_TEXT.search(v["t"] + v["s"]):
        return "link, markup, control or surrogate characters in text"
    for n, p in (("email", check_feed.EMAIL), ("phone", check_feed.PHONE), ("local_path", check_feed.LOCAL_PATH), ("secret", check_feed.SECRET), ("national_id", check_feed.NATIONAL_ID)):
        if p.search(text):
            return n
    return ""


def load_skip(path=None):
    """Links the owner does not want, from tools/events_skip.json ([{"u": link, "reason": text}, ...]) or a file in the same shape (plain link strings also work).
    A missing default file is an empty list; a file that cannot be read raises ValueError, so the caller stops instead of letting items through."""
    p = Path(path) if path else ROOT / SKIP_FILE
    if not p.exists():
        if path:
            raise ValueError(f"skip file not found: {p}")
        return []
    try:
        d = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        raise ValueError(f"skip file not readable: {type(e).__name__}") from e
    if not isinstance(d, list):
        raise ValueError("skip file is not a list")
    out = []
    for x in d:
        u = x.get("u") if isinstance(x, dict) else x
        if not isinstance(u, str) or not u:
            raise ValueError("skip entry without a link")
        out.append(u)
    return out


def withdrawn(ref, cwd=None):
    """Items that were once on `ref` (any earlier commit that touched the file) and are not on it now: the owner took them down.
    Matched by link, so an item whose title was edited but whose link is still there is not counted. Needs the full history:
    a failure raises (ValueError or CalledProcessError) and the caller must stop."""
    cwd = cwd or ROOT
    if subprocess.run(["git", "rev-parse", "--is-shallow-repository"], cwd=cwd, capture_output=True, check=True).stdout.decode().strip() == "true":
        raise ValueError("shallow clone: the history is incomplete, so what was taken down cannot be known")

    def events(rev):
        p = subprocess.run(["git", "show", f"{rev}:{FILE}"], cwd=cwd, capture_output=True)
        if p.returncode:
            return None
        try:
            d = json.loads(p.stdout.decode("utf-8"))
        except ValueError:
            return None
        return d["events"] if isinstance(d, dict) and isinstance(d.get("events"), list) else None

    now = events(ref)
    if now is None:
        raise ValueError(f"cannot read {FILE} at {ref}")
    revs = subprocess.run(["git", "rev-list", "--full-history", ref, "--", FILE], cwd=cwd, capture_output=True, check=True).stdout.decode().split()      # full history: a merge that kept the owner's version must not hide the commit that added an item
    have = {norm_url(v["u"]) for v in now if isinstance(v, dict) and isinstance(v.get("u"), str)}
    gone = {}
    for r in revs:                                    # newest first, so the newest version of a removed item is the one kept
        for v in events(r) or []:
            if isinstance(v, dict) and isinstance(v.get("u"), str) and norm_url(v["u"]) not in have and norm_url(v["u"]) not in gone:
                gone[norm_url(v["u"])] = v
    return list(gone.values())


def blocked(v, gone=(), skip=()):
    """Why the owner does not want this item back (empty when it may go on): on the manual list, or the same link, the same event, or the same day
    with a party in common (whatever the kind) as a taken-down item. Links are compared with norm_url."""
    nu = norm_url(v.get("u"))
    if nu and nu in {norm_url(x) for x in skip}:
        return "on tools/events_skip.json"
    for x in gone:
        try:
            if norm_url(x["u"]) == nu or same(v, x):
                return "taken down before"
            if x["d"] == v["d"] and set(x["a"]) & set(v["a"]):
                return "taken down before (same day, same party)"
        except (KeyError, TypeError, ValueError, AttributeError):
            continue
    return ""


def check(head, base, today, gone=(), skip=(), sites=None):
    out = []
    if set(head) != set(base) or any(head[k] != base[k] for k in base if k != "events"):
        out.append("changed_other: names, gaps or checked differ")
    dump = lambda v: json.dumps(v, ensure_ascii=False, sort_keys=True)
    old, new = [dump(v) for v in base["events"]], [dump(v) for v in head["events"]]
    if any(new.count(x) != old.count(x) for x in set(old)):
        out.append("changed_other: an existing item was changed, removed or doubled")
    add = [v for v, x in zip(head["events"], new) if x not in set(old)]
    if not 1 <= len(add) <= MAX_ADDED:
        out.append(f"added: {len(add)} new items (1 to {MAX_ADDED} allowed)")
    for v in add:
        why = item_problem(v, base["names"], today, sites) if isinstance(v, dict) else "not an object"
        if why:
            out.append(f"item: {why}: {show(v)}")
        elif blocked(v, gone, skip):
            out.append(f"withdrawn: {blocked(v, gone, skip)}: {show(v.get('u'))}")
    for key in (lambda v: norm_url(v["u"]), lambda v: (v["d"], v["t"])):
        fresh = {str(key(v)) for v in add if isinstance(v, dict) and {"u", "d", "t"} <= set(v)}
        every = [str(key(v)) for v in head["events"] if isinstance(v, dict) and {"u", "d", "t"} <= set(v)]
        out += [f"duplicate: {show(x)}" for x in sorted(fresh) if every.count(x) > 1]
    return out, len(add)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("path", nargs="?", default=FILE)
    p.add_argument("--base-ref", required=True)
    p.add_argument("--today", type=dt.date.fromisoformat, default=taipei_today())
    a = p.parse_args()
    try:
        head = json.loads(Path(a.path).read_text(encoding="utf-8"))
        base = json.loads(subprocess.run(["git", "show", f"{a.base_ref}:{FILE}"], cwd=ROOT, capture_output=True, check=True).stdout.decode("utf-8"))
        assert isinstance(head, dict) and isinstance(head["events"], list)
        gone, skip = withdrawn(a.base_ref), load_skip()
    except (OSError, ValueError, KeyError, AssertionError, subprocess.CalledProcessError) as e:
        print(f"check_events: cannot read input: {type(e).__name__}: {show(e, 200)}")
        return 2
    out, n = check(head, base, a.today, gone, skip, SOURCE_SITES)
    print("\n".join(out) if out else f"check_events: PASS, {n} new item(s)")
    return 1 if out else 0


if __name__ == "__main__":
    sys.exit(main())
