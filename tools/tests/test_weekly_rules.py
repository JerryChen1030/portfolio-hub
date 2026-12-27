"""Rules of the weekly report import and of the shared text rules, with the cases that went wrong once."""
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
import import_weekly_report as weekly  # noqa: E402
from feed_text import tidy  # noqa: E402


def entry(title, summary="", line="tw", url="https://www.cna.com.tw/news/x.aspx"):
    return {"id": "wk-test", "kind": "news", "line": line, "title": title, "summary": summary, "url": url}


class TextRuleTest(unittest.TestCase):
    def test_an_amount_is_not_split_by_its_currency(self):
        for text, want in (("臺灣最低工資調升至3萬900元", "臺灣最低工資調升至新臺幣3萬900元"),
                           ("臺灣最低工資調到30,900元", "臺灣最低工資調到新臺幣30,900元"),
                           ("臺灣每人補助2至3萬元", "臺灣每人補助新臺幣2至3萬元")):
            self.assertEqual(tidy(entry(text))["title"], want)

    def test_a_city_inside_a_school_name_gets_no_economy(self):
        got = tidy(entry("國立臺南大學與104人力銀行合作建置求職專區"))["title"]
        self.assertIn("國立臺南大學", got)
        self.assertNotIn("臺灣臺南大學", got)
        self.assertIn("臺灣臺南市", tidy(entry("臺南市勞工局公布名單"))["title"])

    def test_japanese_labour_council_is_not_a_taiwanese_worker(self):
        for name in ("日本勞政審彙整意見書", "日本勞動政策審議會彙整意見書"):
            self.assertEqual(tidy(entry(name, line="gov", url="https://advance-news.co.jp/x"))["title"], name)
            self.assertEqual(tidy(entry(name))["title"], name)


class ImportRuleTest(unittest.TestCase):
    def test_ai_line_needs_ai_wording(self):
        topics = ["數位與AI"]
        self.assertEqual(weekly.line_for(["ILO"], topics, "衣索比亞園藝業推動數位薪資發放", "2026-12-14"), "intl")
        self.assertEqual(weekly.line_for(["ILO"], topics, "雇主運用AI的指引", "2026-12-14"), "aiwork")
        self.assertEqual(weekly.line_for(["ILO"], topics, "數位技能研究", "2026-12-01"), "aiwork")   # earlier entries stay
        self.assertEqual(weekly.line_for(["台灣"], topics, "AI 指引", "2026-12-14"), "tw")

    def test_topic_tags_read_the_title(self):
        self.assertEqual(weekly.tags_for("臺中市勞工局因懷孕請假考績乙等裁罰證券公司", ["勞動條件與平等", "青年與婦女"]), ["勞動條件與工時", "婦女就業"])
        self.assertEqual(weekly.tags_for("青年與懷孕員工座談", ["青年與婦女"]), ["青年就業"])
        self.assertIn("身心障礙就業", weekly.tags_for("韓國身心障礙者僱用公團與電梯安全公團簽署協議", ["職業訓練與技能"]))
        self.assertEqual(weekly.tags_for("臺灣勞動部明年起要求指定危險作業開工前通報", ["就業服務與勞動市場"]), ["職業安全衛生"])
        self.assertEqual(weekly.tags_for("其他消息", []), ["就業服務"])


class WeeklyDataTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = json.loads((ROOT / "src" / "data" / "feed-weekly.json").read_text(encoding="utf-8"))

    def one(self, part):
        hits = [e for e in self.rows if part in e["url"]]
        self.assertEqual(len(hits), 1, part)
        return hits[0]

    def test_dates_are_those_of_the_original_reports(self):
        for part, date in (("id=427330", "2026-05-20"), ("news-detail/1252635", "2026-10-21"), ("news-detail/1250100", "2026-10-14"),
                           ("finance.biggo.com/news/03469a19", "2026-10-15")):
            self.assertEqual(self.one(part)["date"], date, part)

    def test_topic_tags_of_items_once_tagged_wrong(self):
        for part in ("id=427330", "socialfocus.co.kr/news/articleView.html?idxno=24562", "imedialife.co.kr/news/articleView.html?idxno=71999"):
            tags = self.one(part)["tags"]
            self.assertIn("身心障礙就業", tags, part)
            self.assertNotIn("跨國勞動力與移工", tags, part)
        for part in ("Article/20261222595578", "uid=3&pid=1056895"):
            self.assertEqual(self.one(part)["tags"], ["職業安全衛生"], part)
        for part in ("Article/20261215404216", "aloc/202612140173", "story/7269/9939902"):
            self.assertIn("婦女就業", self.one(part)["tags"], part)
            self.assertNotIn("青年就業", self.one(part)["tags"], part)
        for part in ("m00363/20261215", "money/4064948"):
            self.assertNotIn("就業服務", self.one(part)["tags"], part)

    def test_no_amount_is_split_by_its_currency(self):
        for e in self.rows:
            self.assertNotRegex(e["title"] + e.get("summary", ""), "[萬億千]新臺幣[0-9]", e["url"])


if __name__ == "__main__":
    unittest.main()
