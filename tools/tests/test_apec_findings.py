"""各 APEC 總覽頁首的三條「核心發現」與結論式標題：數字從資料檔獨立重算，不點名任何經濟體。

需要先 npm run build。
"""
import unittest
from itertools import combinations

from test_apec_bridges import CASES, DIST, FEED, INSIGHTS, MOU, main_of, page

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


@unittest.skipUnless((DIST / "apec/methodology/index.html").exists(), "還沒 npm run build，沒有 dist/ 可檢查")
class Findings(unittest.TestCase):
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
            "apec/insights": [f"{INSIGHTS['notes']['n']:,} 件概念文件", f"兩輪判定不同的 {sum(c['g'][0] != c['g'][1] for c in INSIGHTS['commitments'])} 項"],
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
