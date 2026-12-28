"""/about/ 的資料集總覽與下載檔：筆數對得上、每一列有原始連結與來源類型、CSV 有 BOM 而且不會被當成公式。

需要 node；檢查下載檔的部分需要先 npm run build。
"""
import csv
import io
import json
import re
import unittest
from datetime import datetime, timedelta, timezone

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
    "apec-laws": ("原始連結", "來源類型", sum("u" in v for v in load("apec-laws")["laws"])),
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

    def test_memo_file_uses_the_page_state_and_marks_two_way_and_computed_expiry(self):
        got = rows("apec-memos")
        today = datetime.now(timezone(timedelta(hours=8))).strftime("%Y-%m-%d")
        basis = {"甲": "在載明的期限內", "乙": "條文寫明由一方通知才終止，或會自動延長；沒有查到終止"}
        at = 0
        for p in MOU["pacts"]:
            notes = [n for n in MOU["notes"] if n["r"] == p["r"] and n["p"] == p["p"]]
            size = len(p["e"]) + len(p.get("q") or []) + sum(len(n["q"]) for n in notes)
            mine, at = got[at : at + size], at + size
            past = bool(p.get("x")) and p["x"] < today[: len(p["x"])]
            state = "期限已過，現況待查" if p["st"] == "現行" and past and p.get("ar") != 1 else p["st"] + ("（依官方頁）" if p["st"] == "運作中" else "")
            why = (p.get("w") or basis["乙" if past else p["b"]]) if p.get("b") and state.startswith(("現行", "運作中")) else ""
            r = mine[0]
            with self.subTest(pact=(p["r"], p["s"], p["p"])):
                self.assertEqual((r["現況"], r["現況依據"]), (state, why))
                self.assertIn(p.get("n") or "", r["註記"])
                self.assertEqual("依條文推算" in r["到期日依據"], bool(p.get("xc")))
                self.assertEqual([r[k].endswith("（雙向）") for k in ("接收方", "派遣方")], [bool(p.get("mu"))] * 2)
                self.assertEqual(r["雙向"], "是，不分派遣與接收" if p.get("mu") else "")
        self.assertEqual(at, len(got))

    def test_about_states_one_entry_count_and_names_links_back_to_this_site(self):
        text = main_of(page("about")).text
        self.assertIn(f"共 {len(rows('entries')):,} 則條目", text)
        own = sum("portfolio-hub" in r[link] and "github.com" not in r[link] for key, (link, _, _) in SETS.items() for r in rows(key))
        self.assertIn(f"其中 {own} 列" if own else "連到原始網頁", text)
        self.assertIn("其他論壇只收 2022 年起", text)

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
