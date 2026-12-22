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
        self.assertEqual(self.line(item("最低工資明年調升", "https://udn.com/n/1")), ("tw", None))
        self.assertEqual(self.line(item("越南調升區域最低工資", "https://udn.com/n/2")), ("gov", "東南亞"))
        self.assertEqual(self.line(item("就業服務措施更新", "https://www.mom.gov.sg/x")), ("gov", "新加坡"))
        self.assertEqual(self.line(item("歐盟草案禁演算法解僱", "https://news.example/x")), ("aiwork", None))

    def test_unclear_items_wait_for_the_owner(self):
        for x in (item("嘉義工廠爆炸 印尼移工不治", "https://news.ltn.com.tw/1"),   # Taiwan or Indonesia
                  item("國家工資委員會核定最低工資"),                               # no country anywhere
                  item("立委質詢最低工資", "https://udn.com/n/3"),                  # party politics
                  item("韓國舉辦年度會議", summary="會議順利結束。")):              # no topic
            c, why = classify(x)
            self.assertIsNone(c, x["title"])
            self.assertTrue(why)


class Build(unittest.TestCase):
    def setUp(self):
        self.tax = auto_muse_feed.load_taxonomy()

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
        self.assertEqual(len(auto_muse_feed.list_new(report, "")), 2)
        lines = auto_muse_feed.list_new(report, "- 2026-12-20 甲 [r] https://example.org/1\n")
        self.assertEqual(lines, ["- 2026-12-21 乙 [r] https://example.org/2"])


if __name__ == "__main__":
    unittest.main()
