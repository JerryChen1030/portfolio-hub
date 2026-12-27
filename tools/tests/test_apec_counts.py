"""APEC 提案數、聯署數：全站同一個口徑。這裡從資料檔獨立重算 21 個經濟體，再對頁面程式實際寫出的文字。"""
import json
import re
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATA = json.loads((ROOT / "src/data/apec-cases.json").read_text(encoding="utf-8"))
ROWS, ZH = DATA["c"], DATA["e"]
YEARS = (2022, 2017, 2006)


def recount(e, y):
    """提案＝列為提案方；聯署＝列為聯署方；不論有沒有列聯署方、狀態與論壇。"""
    p = [r for r in ROWS if r[0] >= y and e in r[5]]
    c = [r for r in ROWS if r[0] >= y and e in r[6]]
    return len(p), sum(r[1] == 0 for r in p), len(c), sum(r[1] == 0 for r in c)


def pool(y):
    return [r for r in ROWS if r[0] >= y and r[1] == 0 and r[6]]


def numbers(text):
    """畫面上固定寫法裡的四個數字。"""
    p = re.search(r"提案 (\d+) 件（其中 HRDWG (\d+) 件）", text)
    c = re.search(r"聯署 (\d+) 件（其中 HRDWG (\d+) 件）", text)
    return tuple(int(x) for x in p.groups() + c.groups())


class ApecCounts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        r = subprocess.run(["node", str(ROOT / "tools/tests/apec_pages.mjs")], capture_output=True, encoding="utf-8", timeout=240)
        if r.returncode:
            raise AssertionError(r.stderr[-3000:])
        cls.seen = json.loads(r.stdout)

    def test_every_place_shows_the_same_numbers(self):
        for y in YEARS:
            for e in range(21):
                with self.subTest(economy=ZH[e], since=y):
                    want = recount(e, y)
                    page3, page2 = self.seen["economies"][str(y)]["eco"][e], self.seen["projects"][str(y)][e]
                    self.assertEqual(numbers(page3["tile"]), want)
                    self.assertEqual(numbers(page3["panel"]), want)
                    self.assertEqual(numbers(page2["line"]), want)
                    self.assertTrue(page3["big"].startswith(ZH[e] + str(want[2])), page3["big"])  # 方格大字是聯署數
                    # 案件總表照參與方式篩出來的件數，就是同一個數
                    for key, n in zip(("p", "ph", "c", "ch"), want):
                        m = re.match(r"共 (\d+) 件", page2[key])
                        self.assertEqual(int(m.group(1)) if m else 0, n, key)
                    both = sum(r[0] >= y and (e in r[5] or e in r[6]) for r in ROWS)
                    self.assertIn(f"共 {both} 件", page3["panel"])
                    self.assertIn(f"共 {both} 件", page2["all"])

    def test_other_forums_coverage_is_said_next_to_long_periods(self):
        """其他論壇只收 2022 年起：選近十年、2006 年起時數字旁要講，2022 年起不講。"""
        self.assertEqual(min(r[0] for r in ROWS if r[1] != 0), 2022)
        for y in YEARS:
            seen = self.seen["economies"][str(y)]
            texts = [seen["panel"], *(x["panel"] for x in seen["eco"]), *(x["line"] for x in self.seen["projects"][str(y)])]
            texts += [x["all"] for x in self.seen["projects"][str(y)] if x["all"].startswith("共")]
            for t in texts:
                self.assertEqual("其他論壇只收 2022 年起" in t, y < 2022, (y, t[:80]))
            for x in self.seen["projects"][str(y)]:  # 只看 HRDWG 時不需要
                self.assertNotIn("其他論壇只收", x["ph"] + x["ch"])

    def test_top_lists(self):
        for y in YEARS:
            text = self.seen["economies"][str(y)]["panel"]
            for label, at in (("提案最多：", 0), ("聯署最多：", 2)):
                part = text.split(label)[1].split("。")[0].split("；")
                self.assertGreaterEqual(len(part), 5)
                best = sorted((recount(e, y)[at] for e in range(21)), reverse=True)
                for item, n in zip(part, best):
                    e = next(i for i, z in enumerate(ZH) if item.startswith(z))
                    want = recount(e, y)
                    self.assertEqual(want[at], n, item)
                    self.assertIn(f"{want[at]} 件（其中 HRDWG {want[at + 1]} 件）", item)

    def test_shares_use_their_own_denominator(self):
        for y in YEARS:
            q = pool(y)
            of = [sum(e in r[5] for r in q) for e in range(21)]
            share = lambda a, b: sum(a in r[5] and b in r[6] for r in q)
            seen = self.seen["economies"][str(y)]
            self.assertEqual(sorted(x["head"] for x in seen["matrix"]), sorted(f"{ZH[e]}（{of[e]}）" for e in range(21) if of[e]))
            for row in seen["matrix"]:
                a = next(i for i, z in enumerate(ZH) if row["head"].startswith(z + "（"))
                for b, title in enumerate(row["titles"]):
                    if a != b:
                        self.assertEqual(title, f"{ZH[a]}提出且有列聯署方的 HRDWG 案 {of[a]} 件，{ZH[b]}聯署其中 {share(a, b)} 件")
            for e in range(21):
                v = (e + 1) % 21
                for a, b in ((v, e), (e, v)):
                    line = f"{ZH[a]}提出且有列聯署方的 HRDWG 案 {of[a]} 件中，{ZH[b]}聯署 {share(a, b)} 件" if of[a] else f"{ZH[a]}沒有提出有列聯署方的 HRDWG 案"
                    self.assertIn(line, seen["eco"][e]["panel"])

    def test_charts_get_the_cosponsored_hrdwg_cases(self):
        self.assertEqual(self.seen["chart"], len(pool(2006)))

    def test_one_source_and_one_module(self):
        self.assertFalse((ROOT / "src/data/apec-cosponsor.json").exists())
        self.assertEqual(len(DATA["en"]), 21)
        src = {p.relative_to(ROOT).as_posix(): p.read_text(encoding="utf-8") for p in (ROOT / "src").rglob("*") if p.suffix in (".js", ".ts", ".astro")}
        self.assertEqual([k for k, v in src.items() if "apec-cosponsor" in v], [])
        for name in ("src/scripts/apec-economies.js", "src/scripts/apec-cases.js"):
            self.assertIn("lib/apec-counts.js", src[name])
        method = re.search(r"METHOD = '([^']+)'", src["src/lib/apec-counts.js"]).group(1)
        self.assertLessEqual(method.count("。"), 3)
        for name in ("src/pages/apec/economies/index.astro", "src/pages/apec/projects/index.astro"):
            self.assertIn("{METHOD}", src[name])


if __name__ == "__main__":
    unittest.main()
