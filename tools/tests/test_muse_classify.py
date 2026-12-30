"""Tests for the rule-based classification of Muse items and the once-only list for the owner."""
import datetime as dt
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import auto_muse_feed  # noqa: E402
from muse_classify import classify  # noqa: E402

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

    def test_disaster_and_rest_interval_get_a_tag(self):
        self.assertEqual(classify(item("韓國發布2026重大災害事故白皮書", "https://moel.go.kr/x"))[0]["tags"], ["職業安全衛生"])
        self.assertEqual(classify(item("日本擬把勤務間隔改為措施義務", "https://news.example/j"))[0]["tags"], ["勞動條件與工時"])

    def test_unclear_items_wait_for_the_owner(self):
        for x in (item("嘉義工廠爆炸 印尼移工不治", "https://news.ltn.com.tw/1"),   # Taiwan or Indonesia
                  item("國家工資委員會核定最低工資"),                               # no country anywhere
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


class Build(unittest.TestCase):
    def setUp(self):
        self.tax = auto_muse_feed.load_taxonomy()

    def one(self, x, classes=None):
        return auto_muse_feed.build([x], [], TODAY, self.tax, classes)

    def test_politics_and_people_in_the_news_go_live(self):
        """Owner, 2026-12-22: public news is summarised as it is."""
        for title in ("立委質詢最低工資 勞動部回應", "高雄45歲王姓工人遭機台夾傷 勞檢處勒令停工", "工會批勞動部最低工資審議"):
            out, left, _, _ = self.one(item(title, "https://udn.com/n/8", region="台灣"))
            self.assertEqual((len(out), left), (1, []), title)

    def test_hand_made_class_is_marked(self):
        x = item("國家工資委員會核定最低工資")
        own = {"line": "gov", "tags": ["勞動條件與工時"], "doc_type": "新聞"}
        self.assertEqual(self.one(x, {x["url"]: own})[3][0]["by"], "hand")

    def test_starred_projects(self):
        x = {"kind": "tool", "title": "demo", "original_title": "Owner/demo", "url": "https://github.com/Owner/demo",
             "date": "2026-12-20", "summary": "把長文件切成段落並建立索引的工具。", "tags": ["AI代理", "檢索與知識管理"], "note": "★1,200｜Python｜MIT"}
        e = self.one(x)[0][0]
        self.assertEqual((e["kind"], e["line"], e["doc_type"], e["tags"], e["source"], e["note"], e["original_title"]),
                         ("tool", "aitech", "工具", ["AI 代理", "檢索與知識管理"], "GitHub", "★1,200｜Python｜MIT", "Owner/demo"))
        out, left, skipped, _ = auto_muse_feed.build([x], [], TODAY, self.tax, known=["https://github.com/owner/demo"])
        self.assertEqual((out, left, len(skipped)), ([], [], 1))         # on the site already, whatever the case
        out, left, _, _ = self.one({**x, "tags": ["不存在"]})
        self.assertEqual((out, left[0]["reason"]), ([], "工具沒有可用的標籤"))
        self.assertEqual(self.one(item("韓國調升最低工資", line="gov", tags=["勞動條件與工時"], doc_type="工具"))[3][0]["by"], "rule")

    def test_the_text_of_a_starred_project_is_checked_too(self):
        good = {"kind": "tool", "title": "demo", "original_title": "Owner/demo", "url": "https://github.com/Owner/demo",
                "date": "2026-12-20", "summary": "把長文件切成段落並建立索引的工具。", "tags": ["AI 代理"], "note": "★1,200｜Python｜MIT"}
        news = item("韓國調升2027年最低工資")
        for note in ("★1,200｜a@example.org", "安裝到 /home/user/ 後執行", "★1,200｜本署業務單位可用"):
            out, left, _, _ = auto_muse_feed.build([{**good, "note": note}, news], [], TODAY, self.tax)
            self.assertEqual(([e["url"] for e in out], [u["url"] for u in left]), ([news["url"]], [good["url"]]), note)
            self.assertTrue(left[0]["reason"].startswith(auto_muse_feed.FAILED), note)
            self.assertNotIn("demo [", auto_muse_feed.list_new({"unclassified": left}, "")[0])
        self.assertEqual(self.one({**good, "title": ""})[0][0]["title"], "Owner/demo")
        self.assertEqual(self.one({**good, "title": "", "original_title": ""})[1][0]["reason"], "沒有標題")
        self.assertEqual(self.one({**good, "tags": ["AI代理", "AI 代理"]})[0][0]["tags"], ["AI 代理"])
        twice = [good, {**good, "url": "https://github.com/owner/demo"}]
        self.assertEqual(len(auto_muse_feed.build(twice, [], TODAY, self.tax)[0]), 1)

    def test_starred_projects_stay_and_come_after_the_news(self):
        def star(n):
            return {"kind": "tool", "title": f"p{n}", "url": f"https://github.com/o/p{n}", "date": "2026-12-20",
                    "summary": "把長文件切成段落並建立索引的工具。", "tags": ["AI 代理"]}
        news = item("韓國調升2027年最低工資")
        site = auto_muse_feed.build([star(n) for n in range(7)], [], TODAY, self.tax)[0]
        out = auto_muse_feed.build([news], site, TODAY, self.tax)[0]          # a day without any star in the export
        self.assertEqual(len(out), 8)
        self.assertEqual({e["id"] for e in site} - {e["id"] for e in out}, set())
        self.assertEqual(len(auto_muse_feed.build([news], site, TODAY, self.tax, known=["https://github.com/o/P1"])[0]), 7)
        many = [star(n) for n in range(auto_muse_feed.MAX_NEW + 5)] + [news]
        out = auto_muse_feed.build(many, [], TODAY, self.tax)[0]
        self.assertEqual((len(out), sum(e["kind"] == "news" for e in out)), (auto_muse_feed.MAX_NEW, 1))

    def test_the_title_of_an_unplaced_item_is_checked_before_it_is_listed(self):
        left = self.one(item("國家工資委員會公告 洽詢電話：02-1234-5678"))[1]
        self.assertEqual(left[0]["reason"], "檢查未過：phone")
        self.assertNotIn("1234", auto_muse_feed.list_new({"unclassified": left}, "")[0])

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

    def test_titles_that_were_left_out_on_20261225_and_26(self):
        import muse_classify as mc
        host = {"jp": "https://www.mhlw.go.jp/stf/x.html", "kr": "https://moel.go.kr/x"}
        for title, url, want in (("日本2026年11月有效求人倍率1.20倍，較前月升0.01點", host["jp"], ("日本", ["勞動市場統計"], "統計數據")),
                                 ("2025年日本照護職員約215.2萬人，較前年增2.6萬人", host["jp"], ("日本", ["勞動市場統計"], "統計數據")),
                                 ("韓國公共部門200處監督162處違法，364日契約查獲345件", host["kr"], ("韓國", ["勞動條件與工時"], "新聞"))):
            c, reason = mc.classify(item(title, url))
            self.assertIsNone(reason, title)
            self.assertEqual((c["region"], c["tags"], c["doc_type"]), want)

    def test_a_vacancy_count_is_labour_market_statistics(self):
        import muse_classify as mc
        c, reason = mc.classify(item("澳洲2026年11月網路職缺升至202,900個，物流自動化先補人而非取代人", "https://www.jobsandskills.gov.au/data/internet-vacancy-index"))
        self.assertIsNone(reason)
        self.assertEqual((c["line"], c["region"], c["tags"]), ("gov", "澳紐", ["勞動市場統計"]))

    def test_titles_that_were_left_out_on_20261228(self):
        import muse_classify as mc
        kr = "https://moel.go.kr/x"
        for title, theme, url, want in (
                ("韓國性別平等委員會首提政策建議，涵蓋AI人事偏誤與勞動安全性別差異", "AI與勞動", kr, ("gov", "韓國", ["婦女就業", "職業安全衛生"])),
                ("韓國預告修正產業安全保健法施行令，高風險業種安全經理專任門檻降至200人", "", kr, ("gov", "韓國", ["職業安全衛生"]))):
            c, reason = mc.classify(dict(item(title, url), theme=theme))
            self.assertIsNone(reason, title)
            self.assertEqual((c["line"], c["region"], c["tags"]), want)

    def test_every_rule_result_is_in_the_site_taxonomy(self):
        import muse_classify as mc
        tags = {t for t, _ in mc.TAGS + mc.EXTRA_TAGS + mc.AI_TAGS} | set(mc.THEME_TAG.values())
        self.assertLessEqual(tags, self.tax["tags"])
        self.assertLessEqual({r for r, _ in mc.COUNTRY + mc.HOST_COUNTRY}, self.tax["regions"])

    def test_an_item_is_listed_only_once(self):
        report = {"unclassified": [{"date": "2026-12-20", "title": "甲", "url": "https://example.org/1", "reason": "r"},
                                   {"date": "2026-12-21", "title": "乙", "url": "https://example.org/2", "reason": "r"}]}
        lines = auto_muse_feed.list_new(report, "")
        self.assertEqual(lines, ["- 2026-12-20 甲 [r] https://example.org/1", "- 2026-12-21 乙 [r] https://example.org/2"])
        report["unclassified"][0].update(title="寄信到 a@example.org", reason="檢查未過：email")
        self.assertEqual(auto_muse_feed.list_new(report, "")[0], "- 2026-12-20 [檢查未過：email] https://example.org/1")
        report["unclassified"][0].update(title="甲", reason="r")
        self.assertEqual(auto_muse_feed.list_new(report, "- 2026-12-20 https://example.org/1\n"), lines[1:])
        self.assertEqual(auto_muse_feed.list_new(report, "- 2026-12-19 見 https://example.org/1 [r] https://example.org/9\r\n"), lines)
        self.assertEqual(auto_muse_feed.list_new(report, "", limit=50), lines[:1])
        self.assertEqual(auto_muse_feed.list_new(report, lines[0], limit=50), lines[1:])        # the next run lists the rest


if __name__ == "__main__":
    unittest.main()
