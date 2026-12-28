"""各 APEC 總覽頁首的三條「核心發現」與結論式標題：數字從資料檔獨立重算，不點名任何經濟體。

需要先 npm run build。
"""
import unittest
from collections import Counter
from itertools import combinations

from test_apec_bridges import CASES, DIST, FEED, INSIGHTS, MOU, main_of, node, page

PAGES = ("apec", "apec/projects", "apec/economies", "apec/bilateral", "apec/insights")
RECENT = [r for r in CASES["c"] if r[0] >= 2022]
HR_SIGNED = [r for r in RECENT if r[1] == 0 and r[6]]


def findings(path):
    box = main_of(page(path)).find(lambda n: n.attrs.get("id") == "findings")[0]
    return [li.text for li in box.find(lambda n: n.tag == "li")]


def heading(path, hid):
    return main_of(page(path)).find(lambda n: n.attrs.get("id") == hid)[0].text


def memo_live():
    def past(p):
        return bool(p.get("x")) and p["x"] < MOU["checked"][: len(p["x"])]

    return sum(p["st"] == "運作中" or (p["st"] == "現行" and not (past(p) and p.get("ar") != 1)) for p in MOU["pacts"])


class Titles(unittest.TestCase):
    """圖表與清單標題要寫明母體（執行網站程式，不需要建置）。"""

    def test_bar_titles_say_hrdwg(self):
        t = node()["titles"]
        by_year = {}
        for r in CASES["c"]:
            if r[0] >= 2022 and r[1] == 0 and r[6]:
                by_year[r[0]] = by_year.get(r[0], 0) + 1
        top = max(by_year.values())
        first = [y for y, n in by_year.items() if n == top]
        want = f"HRDWG 列出聯署方的案，{first[0]} 年最多，有 {top} 件" if len(first) == 1 else "全部經濟體的 HRDWG 聯署變化"
        self.assertEqual(t["none"]["bars"], want)
        self.assertIn("件 HRDWG 案", t["co"]["bars"])

    def test_ring_title_follows_the_mode(self):
        t = node()["titles"]
        japan = CASES["en"].index("Japan")
        signed = [r for r in CASES["c"] if r[0] >= 2022 and r[1] == 0 and r[6]]
        ties = {c for r in signed if japan in r[5] for c in r[6]} | {p for r in signed if japan in r[6] for p in r[5]}
        self.assertEqual(t["co"]["ring"], f"{CASES['e'][japan]}自 2022 年起和 {len(ties - {japan})} 個經濟體有 HRDWG 聯署往來")
        first = min(int(e["d"][:4]) for e in FEED["events"] if e["k"] < 2)
        for key, start in (("ev", 2022), ("evAll", first)):
            with self.subTest(key):
                who = {n for e in FEED["events"] if e["k"] < 2 and int(e["d"][:4]) >= start and "Japan" in e["a"] for n in e["a"]} - {"Japan"}
                self.assertEqual(t[key]["ring"], f"{CASES['e'][japan]}自 {start} 年起的會談與協議，收錄到 {len(who)} 個對象")
                self.assertNotIn("聯署", t[key]["ring"])

    def test_talk_list_titles_name_the_pool_and_level(self):
        h = node()["heads"]
        for key in ("all", "one"):
            with self.subTest(key):
                if "最多" in h[key]:
                    self.assertRegex(h[key], r"：收錄的 \d+ 筆（部長級以上）裡，.+最多（\d+ 筆）$")
        # 三類筆數由資料重算：只有一類最多才寫結論，並列時只寫範圍（apec-bilateral.js 的寫法）
        pool = [e for e in FEED["events"] if e["k"] == 2 or e["lv"] not in ("副部長級", "司局級")]
        name = dict(enumerate(("會談", "協議", "法規與政策")))
        (k, top), (_, second) = Counter(e["k"] for e in pool).most_common(2)
        self.assertEqual(h["all"].partition("：")[2], f"收錄的 {len(pool)} 筆（部長級以上）裡，{name[k]}最多（{top} 筆）" if top > second else "")
        theme = node()["params"]["theme"]["title"]
        if "最多" in theme:
            self.assertIn("筆（全部層級）裡", theme)

    def test_tied_second_memo_categories_are_all_listed(self):
        got = node()["tied"]
        for name in "甲乙丙":
            self.assertIn(f"類別列「{name}」", got)


@unittest.skipUnless((DIST / "apec/methodology/index.html").exists(), "還沒 npm run build，沒有 dist/ 可檢查")
class Findings(unittest.TestCase):
    def test_wording_years_and_the_static_bar_title(self):
        classified = sum(bool(r[8]) for r in RECENT)
        self.assertIn(f"{classified} 件歸入本站的 10 類議題（一件最多兩類），另有 {len(RECENT) - classified} 件不屬於這 10 類", findings("apec")[1])
        first, second, third = findings("apec/insights")
        self.assertTrue(first.endswith("這不代表因果。"))
        years = [int(c["y"]) for c in INSIGHTS["commitments"]]
        self.assertIn(f"（{min(years)}～{max(years)} 年）", second)
        self.assertTrue(third.startswith("2022 年起"))
        self.assertIn("HRDWG", heading("apec/economies", "bars-h"))

    def test_three_on_each_page_without_naming_an_economy(self):
        for p in PAGES:
            with self.subTest(p):
                got = findings(p)
                self.assertEqual(len(got), 3)
                text = "".join(got)
                self.assertEqual([z for z in CASES["e"] if z in text], [])

    def test_numbers_are_recounted_from_the_data(self):
        n, hr = len(RECENT), sum(r[1] == 0 for r in RECENT)
        pairs = {frozenset((a, b)) for r in HR_SIGNED for a in r[5] for b in r[6] if a != b}
        both = {(a, b) for r in HR_SIGNED for a in r[5] for b in r[6] if a != b}
        two_way = sum((a, b) in both and (b, a) in both for a, b in combinations(range(21), 2))
        kinds = [sum(e["k"] == k for e in FEED["events"]) for k in range(3)]
        want = {
            "apec": [f"收錄 {n} 件", f"（HRDWG）{hr} 件"],
            "apec/projects": [f"執行中或已完成的有 {sum(r[7] in (2, 3) for r in RECENT)} 件", f"列有聯署方的 {sum(bool(r[6]) for r in RECENT)} 件"],
            "apec/economies": [f"HRDWG 的 {hr} 件裡，{len(HR_SIGNED)} 件列有聯署方", f"配對有 {len(pairs)} 組（全部 210 組），其中 {two_way} 組"],
            "apec/bilateral": [f"收錄 {len(MOU['pacts'])} 份", f"現行或運作中 {memo_live()} 份", f"會談 {kinds[0]}、協議 {kinds[1]}、法規與政策 {kinds[2]}"],
            "apec/insights": [f"{INSIGHTS['notes']['n']:,} 件概念文件", f"兩份判定不同的 {sum(c['g'][0] != c['g'][1] for c in INSIGHTS['commitments'])} 項"],
        }
        for p, parts in want.items():
            text = "".join(findings(p))
            for s in parts:
                with self.subTest(page=p, text=s):
                    self.assertIn(s, text)
        self.assertEqual(heading("apec/economies", "mx-h"), f"提案與聯署對照表：{len(pairs)} 組有聯署往來，{two_way} 組是雙向")
        self.assertRegex(heading("apec/bilateral", "web-h"), r"^經濟體往來圖：210 組裡，\d+ 組收錄到雙邊往來$")


if __name__ == "__main__":
    unittest.main()
