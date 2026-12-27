"""Structure and required links of the OECD catalogue (src/data/oecd-catalogue.json)."""
import datetime as dt
import json
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
import build_oecd_catalogue as build  # noqa: E402
TYPES = {"研究報告", "工作論文／政策簡報", "統計資料集", "統計發布", "OECD 出版品"}
TAG_NAMES = set(re.findall(r"name: '([^']+)', slug:", (ROOT / "src" / "data" / "taxonomy.ts").read_text(encoding="utf-8")))


class OecdCatalogueTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = json.loads((ROOT / "src" / "data" / "oecd-catalogue.json").read_text(encoding="utf-8"))
        cls.items = cls.data["items"]

    def test_fields(self):
        for e in self.items:
            self.assertEqual({"date", "title", "orig", "type", "url", "tags"}, set(e), e)
            self.assertEqual(e["date"], dt.date.fromisoformat(e["date"]).isoformat())
            self.assertRegex(e["title"], r"[一-鿿]", e["url"])
            self.assertTrue(e["orig"].strip(), e["url"])
            self.assertIn(e["type"], TYPES, e["url"])
            self.assertLessEqual(set(e["tags"]), TAG_NAMES, e["url"])

    def test_every_item_links_to_oecd(self):
        for e in self.items:
            self.assertRegex(e["url"], r"^https://([a-z-]+\.)?(oecd|sigmaweb)\.org/", e["title"])

    def test_no_duplicate_link_or_title_on_a_day(self):
        urls = [e["url"] for e in self.items]
        self.assertEqual(len(urls), len(set(urls)))
        keys = [(e["date"], e["title"], e["type"]) for e in self.items]
        self.assertEqual(len(keys), len(set(keys)))

    def test_counts_add_up_and_newest_first(self):
        self.assertEqual(self.data["input"], len(self.items) + sum(n for _, n in self.data["removed"]))
        dates = [e["date"] for e in self.items]
        self.assertEqual(dates, sorted(dates, reverse=True))
        self.assertEqual(self.data["updated"], dates[0])


class OecdBuildTest(unittest.TestCase):
    """tools/build_oecd_catalogue.py on a made-up list, and the catalogue against tools/oecd_fixes.json."""

    BASE = "https://www.oecd.org/en/publications/"

    def listed(self, *urls):
        return [{"date": "2026-01-02", "title": "T " + u, "url": u} for u in urls]

    def known(self, url):
        return {"date": "2026-01-02", "title": "標題", "orig": "T " + url, "type": "研究報告", "url": url, "tags": []}

    def test_pages_that_are_not_publications_are_dropped(self):
        for path, why in (("en/topics/x.html", "主題介紹頁"), ("en/blogs/2026/x.html", "部落格文章"), ("en/events/x.html", "活動訊息"),
                          ("en/about/news/x.html", "新聞稿、致詞與公告"), ("en/about/projects/x.html", "組織與計畫介紹頁"),
                          ("en/data/indicators/x.html", "指標與資料說明頁"), ("en/data/datasets/x.html", ""), ("en/publications/x.html", "")):
            self.assertEqual(build.reason({"url": "https://www.oecd.org/" + path, "title": "x"}), why, path)

    def test_another_language_stays_unless_the_english_edition_is_listed(self):
        fr, en = self.BASE + "a_1-fr.html", self.BASE + "a_1-en.html"
        fixes = {"english_in_catalogue": {fr: en}}
        alone = build.build(self.listed(fr), [self.known(fr)], fixes)
        both = build.build(self.listed(fr, en), [self.known(fr), self.known(en)], fixes)
        self.assertEqual([e["url"] for e in alone["items"]], [fr])
        self.assertEqual([e["url"] for e in both["items"]], [en])
        self.assertEqual(both["removed"], [[build.OTHER_LANGUAGE, 1]])

    def test_edition_and_correction_survive_a_rebuild(self):
        fr, en = self.BASE + "b_2-fr.html", self.BASE + "b_2-en.html"
        fixes = {"editions": {fr: self.known(en)}, "set": {en: {"title": "改過的標題"}}}
        once = build.build(self.listed(fr), [], fixes)
        self.assertEqual(build.build(self.listed(fr), once["items"], fixes), once)
        self.assertEqual([(e["url"], e["title"]) for e in once["items"]], [(en, "改過的標題")])

    def test_a_new_link_without_a_title_stops_the_build(self):
        with self.assertRaises(ValueError):
            build.build(self.listed(self.BASE + "new_3-en.html"), [], {})

    def test_the_catalogue_follows_the_fixes(self):
        fixes = json.loads((ROOT / "tools" / "oecd_fixes.json").read_text(encoding="utf-8"))
        items = {e["url"]: e for e in json.loads((ROOT / "src" / "data" / "oecd-catalogue.json").read_text(encoding="utf-8"))["items"]}
        for other, english in fixes["english_in_catalogue"].items():
            self.assertIn(english, items, other)
            self.assertNotIn(other, items)
        for listed, entry in fixes["editions"].items():
            self.assertIn(entry["url"], items, listed)
            self.assertNotIn(listed, items)
        for url, change in fixes["set"].items():
            self.assertEqual({k: items[url][k] for k in change}, change, url)


if __name__ == "__main__":
    unittest.main()
