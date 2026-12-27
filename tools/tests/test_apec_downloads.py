"""/about/ 的資料集總覽與下載檔：筆數對得上、每一列有原始連結與來源類型、CSV 有 BOM 而且不會被當成公式。

需要 node；檢查下載檔的部分需要先 npm run build。
"""
import csv
import io
import json
import re
import unittest

from test_apec_bridges import CASES, DIST, FEED, INSIGHTS, MOU, ROOT, load, main_of, node, page

# 代碼：(原始連結欄, 來源類型欄, 從資料檔算出的筆數；None＝由別的測試或資料流決定)
SETS = {
    "entries": ("原始連結", "來源", None),  # 每日條目只有來源名稱與文件類型
    "oecd-publications": ("原始連結", "來源類型", None),
    "ilo-instruments": ("原始連結", "來源類型", len(list((ROOT / "src/content/ilo").glob("*.md")))),
    "due-diligence": ("原始連結", "來源類型", len(load("due-diligence")["items"])),
    "due-diligence-tools": ("原始連結", "來源類型", len(load("due-diligence-tools")["items"])),
    "apec-cases": ("原始連結", "來源類型", len(CASES["c"])),
    "apec-concept-notes": ("url", "source_type", INSIGHTS["notes"]["n"]),
    "apec-talks": ("原始連結", "來源類型", len(FEED["events"])),
    "apec-memos": ("原始連結", "來源類型", len(MOU["pacts"])),
    "apec-commitments": ("原始連結", "來源類型", len(INSIGHTS["commitments"])),
    "apec-guidance": ("原始連結", "來源類型", len(load("apec-hrdwg")["tasks"])),
}


def rows(key):
    text = (DIST / f"download/{key}.csv").read_bytes().decode("utf-8")
    assert text.startswith("\ufeff"), f"{key}.csv 沒有 BOM"
    return list(csv.DictReader(io.StringIO(text[1:], newline="")))


class Writer(unittest.TestCase):
    """CSV 的寫法，不需要建置。"""

    def test_formulas_are_neutralised_and_numbers_are_not(self):
        got = node()["csv"]
        self.assertEqual(got["cells"], ["'=1+1", "'+886", "'-x", "'@y", "-5", '"甲,""乙""\n丙"', "x|y", ""])
        self.assertEqual(got["bom"], 0xFEFF)
        self.assertEqual(got["back"]["f"], '甲,"乙"\n丙')


@unittest.skipUnless((DIST / "download/entries.csv").exists(), "還沒 npm run build，沒有 dist/ 可檢查")
class Downloads(unittest.TestCase):
    def test_csv_and_json_carry_the_same_rows_with_link_and_source(self):
        for key, (link, kind, _) in SETS.items():
            with self.subTest(key):
                got = rows(key)
                doc = json.loads((DIST / f"download/{key}.json").read_text(encoding="utf-8"))
                self.assertEqual(len(got), len(doc["rows"]))
                self.assertEqual(list(got[0]), doc["columns"])
                self.assertEqual([r for r in got if not re.match(r"https?://", r[link]) or not r[kind]][:3], [])
                self.assertEqual([v for r in got for v in r.values() if v[:1] in ("=", "+", "-", "@") and not re.fullmatch(r"-?[\d.]+", v)][:3], [])

    def test_about_counts_match_the_data(self):
        main = main_of(page("about"))
        shown = {tr.attrs["data-set"]: int(tr.find(lambda n: "data-count" in n.attrs)[0].text.replace(",", "")) for tr in main.find(lambda n: "data-set" in n.attrs)}
        self.assertEqual(sorted(shown), sorted(SETS))
        for key, (_, _, n) in SETS.items():
            with self.subTest(key):
                if n is not None:
                    self.assertEqual(shown[key], n)
                if key != "apec-memos":  # 備忘錄一份有多列
                    self.assertEqual(shown[key], len(rows(key)))
        hrefs = {a.attrs.get("href") for a in main.find(lambda n: n.tag == "a")}
        for key in SETS:
            self.assertLessEqual({f"/download/{key}.json", f"/download/{key}.csv"}, hrefs)

    def test_no_sample_entries_are_downloadable(self):
        sample = {e["id"] for e in load("entries") if isinstance(e, dict) and e.get("sample")}
        self.assertEqual(sample & {r["編號"] for r in rows("entries")}, set())

    def test_about_keeps_privacy_technical_details_and_limits(self):
        text = main_of(page("about")).text
        for s in ("沒有登入、廣告、瀏覽統計，也不使用 cookie。", "內容安全政策只允許本站自己的程式執行。", "清單頁先送出前 50 則",
                  "摘要可能有錯。引用數字或法規前，請以原文為準。", "不代表任何機關的立場", "ILO 文書例外", "不是新聞照片",
                  "檢索日", "更正與版本紀錄", "查核與品質標準", "已知偏差與限制"):
            with self.subTest(s):
                self.assertIn(s, text)


if __name__ == "__main__":
    unittest.main()
