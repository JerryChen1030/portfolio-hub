"""Structure and required links of the OECD catalogue (src/data/oecd-catalogue.json)."""
import datetime as dt
import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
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


if __name__ == "__main__":
    unittest.main()
