"""Tests for the rule-based classification of Muse items and the once-only list for the owner."""
import datetime as dt
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import auto_muse_feed  # noqa: E402
from muse_classify import classify  # noqa: E402
from vm_classify import hold_reason  # noqa: E402

TODAY = dt.date(2026, 12, 22)


def item(title, url="https://example.org/a", **kw):
    x = {"kind": "entry", "title": title, "url": url, "summary": "主管機關公布新的作法。", "source": "example.org",
         "date": "2026-12-20", "region": "國際", "theme": "國際勞動政策", "type": "事件"}
    return {**x, **kw}


class Classify(unittest.TestCase):
    def line(self, x):
        c, why = classify(x)
        self.assertIsNotNone(c, why)
        return c["line"], c["region"]

    def test_line_and_region(self):
        self.assertEqual(self.line(item("ILO 公布2027年最低工資調查", "https://www.ilo.org/x")), ("intl", None))
        self.assertEqual(self.line(item("韓國調升2027年最低工資")), ("gov", "韓國"))
        self.assertEqual(self.line(item("最低工資明年調升", "https://udn.com/n/1", summary="勞動部公布新的最低工資。")), ("tw", None))
        self.assertEqual(self.line(item("OECD調查澳洲職業訓練參與", "https://news.example/o")), ("intl", None))
        self.assertEqual(self.line(item("德國聯邦勞動部公布最低工資調整", "https://news.example/d")), ("gov", "歐盟成員國"))
        self.assertEqual(self.line(item("加州速食業最低工資調升至20美元", "https://udn.com/n/4", region="美國")), ("gov", "美國"))
        self.assertEqual(self.line(item("台商擴大越南投資 當地最低工資調漲", "https://udn.com/n/14")), ("gov", "東南亞"))
        self.assertEqual(self.line(item("日韓擴大青年就業合作", "https://news.example/k")), ("gov", "韓國"))
        self.assertEqual(self.line(item("越南調升區域最低工資", "https://udn.com/n/2")), ("gov", "東南亞"))
        self.assertEqual(self.line(item("就業服務措施更新", "https://www.mom.gov.sg/x")), ("gov", "新加坡"))
        self.assertEqual(self.line(item("歐盟草案禁演算法解僱", "https://news.example/x")), ("aiwork", None))

    def test_unclear_items_wait_for_the_owner(self):
        for x in (item("嘉義工廠爆炸 印尼移工不治", "https://news.ltn.com.tw/1"),   # Taiwan or Indonesia
                  item("國家工資委員會核定最低工資"),                               # no country anywhere
                  item("立委質詢最低工資", "https://udn.com/n/3"),                  # party politics
                  item("越南籍看護工工時過長 高雄勞工局開罰", "https://udn.com/n/5"),
                  item("中國醫藥大學附醫護理師加班爭議", "https://udn.com/n/6", summary="院方說明加班情形。"),
                  item("最低工資明年調升", "https://udn.com/n/7", summary="新的金額公布。"),    # home or abroad
                  item("聯邦勞動部擬調高加班費門檻", "https://udn.com/n/9", region="美國"),
                  item("勞動部公布11月就業報告 失業率升至4.6%", "https://udn.com/n/10", region="美國"),
                  item("中高齡就業獎助加碼", "https://udn.com/n/11", summary="政府參考日本作法，加碼補助雇主。"),
                  item("中國生產力中心開辦中高齡職訓班", "https://udn.com/n/12"),
                  item("清潔隊員大馬路上中暑 高溫作業規定上路", "https://udn.com/n/13"),
                  item("韓國舉辦年度會議", summary="會議順利結束。")):              # no topic
            c, why = classify(x)
            self.assertIsNone(c, x["title"])
            self.assertTrue(why)


class Hold(unittest.TestCase):
    def test_politics_and_private_people_are_held_in_title_or_summary(self):
        for title, summary in (("勞動部預告最低工資法修正草案", "國民黨黨團批評修法討好財團。"),
                               ("勞動部說明職災補償", "45歲男子墜樓。"),
                               ("藍委批勞動部最低工資審議黑箱", ""),
                               ("嘉義45歲王姓工人遭機台捲夾身亡 職安署勒令停工", ""),
                               ("韓國瑜主持協商 最低工資法修正案過關", ""),
                               ("韓姓工人工安意外", "職安署調查中。"),
                               ("高雄超商店員遭到45歲男子攻擊 勞工局：屬職場暴力", ""),
                               ("高雄工安意外-32歲女遭捲夾", ""),
                               ("桃園52歲林男遭機台捲夾 勞檢處勒令停工", ""),
                               ("高雄王姓作業員遭捲夾", ""),
                               ("高雄勞工局會同陳姓負責人勘查 職災現場勒令停工", ""),
                               ("藍白聯手通過勞退修正 綠營嗆提釋憲", ""),
                               ("全產總批最低工資漲幅太低", ""),
                               ("高雄 45 歲男子遭機台夾傷 職安署調查", ""),
                               ("法院判雇主賠陳男300萬 職災補償爭議落幕", ""),
                               ("桃園32歲作業員遭機台夾傷 勞檢處勒令停工", ""),
                               ("高雄50多歲男子遭機台捲夾", ""),
                               ("柯文哲談勞保改革 稱政府撥補不足", ""),
                               ("工商團體嗆勞動部 最低工資審議形同虛設", ""),
                               ("移工團體批勞動部放任仲介剝削", "")):
            self.assertTrue(hold_reason(title, summary), title)

    def test_accidents_and_offices_are_held_only_at_home(self):
        for title in ("外送員過勞猝死 平台超時派單", "市長談外送平台納管"):
            self.assertTrue(hold_reason(title, "", True), title)
            self.assertIsNone(hold_reason(title, "", False), title)

    def test_ordinary_policy_news_is_not_held(self):
        for title in ("新加坡2029年退休年齡升至65歲、再就業年齡升至70歲", "立法院三讀就保法修正，失業給付等待期縮短為7天",
                      "韓國總統批准最低工資調升", "育兒留停放寬至9歲前",
                      "英國16至24歲女性未就業比率上升", "英國 16 至 24 歲女性未就業比率上升", "允許男女同等請育嬰假", "韓國執政黨提出退休年齡修正案", "新加坡55歲以上員工公積金費率調升",
                      "歐洲議會批准平台工作指令", "工會批准團體協約", "藍白領移工人數公布", "百姓就業信心調查", "15歲至24歲男性失業率下降"):
            self.assertIsNone(hold_reason(title, ""), title)


class Build(unittest.TestCase):
    def setUp(self):
        self.tax = auto_muse_feed.load_taxonomy()

    def one(self, x, classes=None):
        return auto_muse_feed.build([x], [], TODAY, self.tax, classes)

    def test_own_class_does_not_skip_the_hold(self):
        own = {"line": "tw", "tags": ["勞動條件與工時"], "doc_type": "新聞"}
        x = item("立委質詢最低工資", "https://udn.com/n/8", **own)
        out, left, _, _ = self.one(x)
        self.assertEqual((out, len(left)), ([], 1))
        out, left, _, selfc = self.one(x, {x["url"]: own})      # read and classified by hand
        self.assertEqual((len(out), left, selfc[0]["by"]), (1, [], "hand"))

    def test_an_item_that_fails_a_check_does_not_stop_the_others(self):
        bad = item("韓國調升最低工資 專家：值得關注", "https://example.org/b")
        out, left, _, _ = auto_muse_feed.build([bad, item("韓國調升2027年最低工資")], [], TODAY, self.tax)
        self.assertEqual(([e["url"] for e in out], [u["url"] for u in left]), (["https://example.org/a"], ["https://example.org/b"]))

    def test_advice_in_either_spelling_is_removed(self):
        x = item("韓國調升2027年最低工資", summary="韓國公布2027年最低工資。臺灣可參考韓國作法。我國宜及早因應。韓國作法可供臺灣參考。值得我國借鏡。我國亦應檢討。我國應徵詢工會意見。臺灣政府也應檢討。我國可望明年上路。我國應屆畢業生人數減少。")
        self.assertEqual(self.one(x)[0][0]["summary"], "韓國公布2027年最低工資。我國可望明年上路。我國應屆畢業生人數減少。")

    def test_a_large_export_is_spread_over_days(self):
        many = [item("韓國調升2027年最低工資", f"https://example.org/{n}") for n in range(auto_muse_feed.MAX_NEW + 5)]
        out, left, skipped, _ = auto_muse_feed.build(many, [], TODAY, self.tax)
        self.assertEqual((len(out), left, len(skipped)), (auto_muse_feed.MAX_NEW, [], 5))

    def test_a_space_in_the_url_is_encoded(self):
        out = self.one(item("韓國調升2027年最低工資", "https://example.org/a b.pdf"))[0]
        self.assertEqual(out[0]["url"], "https://example.org/a%20b.pdf")

    def test_rule_class_goes_live_and_the_rest_is_listed(self):
        export = [item("韓國調升2027年最低工資", "https://example.org/1"), item("國家工資委員會核定最低工資", "https://example.org/2")]
        out, left, _, selfc = auto_muse_feed.build(export, [], TODAY, self.tax)
        self.assertEqual([(e["url"], e["line"], e["region"]) for e in out], [("https://example.org/1", "gov", "韓國")])
        self.assertEqual(selfc[0]["by"], "rule")
        self.assertEqual([u["url"] for u in left], ["https://example.org/2"])
        self.assertTrue(left[0]["reason"])

    def test_every_rule_result_is_in_the_site_taxonomy(self):
        import muse_classify as mc
        tags = {t for t, _ in mc.TAGS + mc.EXTRA_TAGS + mc.AI_TAGS} | set(mc.THEME_TAG.values())
        self.assertLessEqual(tags, self.tax["tags"])
        self.assertLessEqual({r for r, _ in mc.COUNTRY + mc.HOST_COUNTRY}, self.tax["regions"])

    def test_an_item_is_listed_only_once(self):
        report = {"unclassified": [{"date": "2026-12-20", "title": "甲", "url": "https://example.org/1", "reason": "r"},
                                   {"date": "2026-12-21", "title": "乙", "url": "https://example.org/2", "reason": "r"}]}
        lines = auto_muse_feed.list_new(report, "")
        self.assertEqual(lines, ["- 2026-12-20 https://example.org/1", "- 2026-12-21 https://example.org/2"])   # no title: public repo
        self.assertEqual(auto_muse_feed.list_new(report, "- 2026-12-20 https://example.org/1\n"), lines[1:])
        self.assertEqual(auto_muse_feed.list_new(report, "", limit=50), lines[:1])
        self.assertEqual(auto_muse_feed.list_new(report, lines[0], limit=50), lines[1:])        # the next run lists the rest


if __name__ == "__main__":
    unittest.main()
