"""Data checks for the Taiwan rows of src/data/due-diligence.json (W-0467)."""
import json
import re
import unittest
from pathlib import Path

DATA = Path(__file__).resolve().parents[2] / "src" / "data" / "due-diligence.json"
FORCES = {"law", "soon", "soft", "draft"}
FIELDS = ("g", "n", "b", "f", "y", "w", "k", "r", "s", "i", "u")
# 法規官方全名照原文寫；只有這裡列名的名稱可以含「我國」。
OFFICIAL_TITLES = ("境外僱用非我國籍船員許可及管理辦法",)
BASIS = Path(__file__).with_name("due_diligence_universal.json")
UNIVERSAL = re.compile(r"一律|不適用|不包含|不算|不在本法範圍|所有|任何|不分|不限|全體|各業")
# 依據要寫得出條、款、點、要點，或引一句官方原文。
CLAUSE = re.compile(r"第\s*\d+\s*[條款點項]|要點（|「.+」")
# 民國年是 100 到 129 這種三位數接「年」；本頁給各國讀者看，一律用西元。
ROC_YEAR = re.compile(r"民國|(?<![\d,.])1[0-2]\d\s*(?:年|學年)")


class TaiwanRows(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        data = json.loads(DATA.read_text(encoding="utf-8"))
        cls.rows = [i for i in data["items"] if i["p"] == "臺灣"]

    def test_fields_present(self):
        self.assertTrue(self.rows)
        for row in self.rows:
            for key in FIELDS:
                self.assertTrue(row.get(key), f"{row.get('n')}: 缺 {key}")

    def test_url_is_https(self):
        for row in self.rows:
            self.assertTrue(row["u"].startswith("https://"), row["n"])

    def test_extra_links(self):
        for row in self.rows:
            if "links" not in row:
                continue
            links = row["links"]
            self.assertIsInstance(links, list, row["n"])
            self.assertTrue(links, row["n"])
            self.assertEqual(len(links), len(set(links)), row["n"])
            self.assertNotIn(row["u"], links, row["n"])
            for url in links:
                self.assertTrue(url.startswith("https://"), row["n"])

    def test_universal_statements_cite_a_clause(self):
        # 「不適用」「一律」這類全稱說法最容易寫過頭：每一處都要在對照檔列出依據與本列掛出的網址。
        basis = json.loads(BASIS.read_text(encoding="utf-8"))
        for row in self.rows:
            text = " ".join(row[key] for key in ("n", "w", "s", "k", "r", "i"))
            for word in sorted(set(UNIVERSAL.findall(text))):
                entry = basis.get(row["n"], {}).get(word)
                self.assertIsNotNone(entry, f"{row['n']}: 「{word}」沒有依據")
                self.assertRegex(entry["ref"], CLAUSE, row["n"])
                self.assertIn(entry["u"], [row["u"], *row.get("links", [])], row["n"])

    def test_force_is_known(self):
        for row in self.rows:
            self.assertIn(row["f"], FORCES, row["n"])

    def test_wording_for_international_readers(self):
        for row in self.rows:
            text = " ".join(str(v) for k, v in row.items() if k not in ("u", "links"))
            for title in OFFICIAL_TITLES:
                text = text.replace(title, "")
            self.assertIsNone(ROC_YEAR.search(text), f"{row['n']}: 用了民國年")
            for word in ("我國", "本部", "國內"):
                self.assertNotIn(word, text, f"{row['n']}: 用了「{word}」")

    def test_names_are_unique(self):
        names = [row["n"] for row in self.rows]
        self.assertEqual(len(names), len(set(names)))



class SourceIsStated(unittest.TestCase):
    """Rows whose document is not on the issuer's own site, or is not law yet, say so (W-0460-19)."""

    def setUp(self):
        self.items = json.loads(DATA.read_text(encoding="utf-8"))["items"]

    def test_documents_kept_by_a_third_party(self):
        rows = [i for i in self.items if i["u"].startswith("https://globalnaps.org/")]
        self.assertTrue(rows)
        for row in rows:
            self.assertIn("第三方", row["s"], row["n"])

    def test_drafts_are_called_drafts(self):
        for row in self.items:
            if row["f"] == "draft" and row["p"] == "亞太與美洲":
                self.assertTrue(row["s"].startswith("草案，沒有拘束力"), row["n"])


class TimeRange(unittest.TestCase):
    """The years the page gives its time range control (W-0468-01)."""
    PAGE = DATA.parents[2] / "dist" / "standards" / "due-diligence" / "index.html"

    @unittest.skipUnless(PAGE.exists(), "the site has not been built")
    def test_rows_carry_their_last_year_in_the_original_order(self):
        page = self.PAGE.read_text(encoding="utf-8")
        rows = re.findall(r'<(?:article|details) class="dd-item" id="dd-(\d+)" data-f="\w+"(?: data-date(?:="(\d*)")?)?', page)
        items = json.loads(DATA.read_text(encoding="utf-8"))["items"]
        self.assertEqual([int(k) for k, _ in rows], list(range(len(items))))
        self.assertEqual([year for _, year in rows], [(re.findall(r"\d{4}", x["y"]) or [""])[-1] for x in items])
        self.assertRegex(page, r"<fieldset[^>]*data-yearly[^>]* hidden")          # shown by the script only


if __name__ == "__main__":
    unittest.main()
