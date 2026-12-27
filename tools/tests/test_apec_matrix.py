"""經濟體往來圖：配對規則的單元測試、網頁上的數字從資料檔獨立重算、沒有 JavaScript 也讀得到、三張圖預設收合。

規則那一組只要有 node。HTML 那一組讀 dist/，要先 npm run build；沒有 dist/ 時略過。
"""
import json
import re
import subprocess
import unittest
from collections import defaultdict
from itertools import combinations
from pathlib import Path

from test_apec_economy import ORGS, Tree, recount_ties

ROOT = Path(__file__).resolve().parents[2]
LOAD = lambda f: json.loads((ROOT / "src/data" / f).read_text(encoding="utf-8"))
CASES, FEED, MOU = LOAD("apec-cases.json"), LOAD("feed-events.json"), LOAD("apec-mou.json")
ZH, EN = CASES["e"], CASES["en"]
AT = {n: i for i, n in enumerate(EN)}
PAGE = ROOT / "dist/apec/bilateral/index.html"
def recount():
    """只看 21 個經濟體（重算本身是 test_apec_economy.recount_ties）。回傳 {組: [(標題, 計不計數, 年份, 最近一次日期)]} 與計數的總筆數。"""
    out, total = defaultdict(list), 0
    for names, title, ok, years, last, _ in recount_ties():
        a = sorted(AT[x] for x in names if x in AT)
        if len(a) < 2:
            continue
        total += ok
        for k in combinations(a, 2):
            out[k].append((title, ok, years, last))
    return out, total


class TieRules(unittest.TestCase):
    def test_rules_in_node(self):
        r = subprocess.run(["node", "--test", str(ROOT / "tools/tests/apec_ties.test.mjs")], capture_output=True, encoding="utf-8", timeout=240)
        self.assertEqual(r.returncode, 0, r.stdout[-4000:] + r.stderr[-2000:])

    def test_every_acronym_in_the_name_list_is_a_known_organisation(self):
        """名單裡新增全大寫縮寫的組織時，apec-ties.js 的 ORGS 要跟著加，否則三方場合會被拆開。"""
        src = (ROOT / "src/lib/apec-ties.js").read_text(encoding="utf-8")
        self.assertEqual(set(re.findall(r"'([^']+)'", re.search(r"ORGS = new Set\(\[(.*?)\]", src)[1])), ORGS)
        self.assertEqual({n for n in {**FEED["names"], **MOU["names"]} if re.fullmatch(r"[A-Z0-9]{2,}", n)} - ORGS, set())


@unittest.skipUnless(PAGE.exists(), "還沒 npm run build，沒有 dist/ 可檢查")
class MatrixPage(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.raw = PAGE.read_text(encoding="utf-8")
        cls.page = Tree(cls.raw).root
        cls.web = cls.page.find(lambda n: n.attrs.get("id") == "web")[0]
        cls.ties, cls.total = recount()
        cls.rows = [r for r in CASES["c"] if r[0] >= 2022 and r[1] == 0 and r[6]]

    def share(self, i, j):
        n = sum(p in r[5] and c in r[6] for r in self.rows for p, c in ((i, j), (j, i)))
        return n, sum((i in r[5]) + (j in r[5]) for r in self.rows)

    def test_every_cell_without_javascript(self):
        cells = {(int(n.attrs["data-r"]), int(n.attrs["data-c"])): n for n in self.web.find(lambda n: n.tag == "td" and "data-r" in n.attrs)}
        self.assertEqual(len(cells), 21 * 20)
        for i, j in combinations(range(21), 2):
            with self.subTest(pair=f"{ZH[i]}－{ZH[j]}"):
                q = self.ties.get((i, j), [])
                n = sum(d[1] for d in q)
                low, up = cells[j, i], cells[i, j]
                self.assertTrue(low.text == str(n) if n else low.text in ("洽", "告", "失") if q else low.text == "")
                n, m = self.share(i, j)
                want = "–" if not m else "0" if not n else f"{n}案" if m < 10 else f"{int(n * 100 / m + .5)}%"
                self.assertEqual(up.text, want)
                for c in (low, up):
                    self.assertTrue(c.attrs["aria-label"].startswith(f"{ZH[i]}與{ZH[j]}："))

    def test_marks_latest_usual_and_one_way_in_every_cell(self):
        """近五年的點、最近一次、平常約幾成、單向：逐格從資料檔重算，和靜態畫面整句比對。"""
        cells = {(int(n.attrs["data-r"]), int(n.attrs["data-c"])): n for n in self.web.find(lambda n: n.tag == "td" and "data-r" in n.attrs)}
        year = int(min(FEED["checked"], MOU["checked"])[:4])      # 「近五年」從資料日期那一年往回算
        half_up = lambda x: int(x + .5)

        def usual(p):
            """p 平常聯署他方提案的比例。"""
            q = [r for r in self.rows if p not in r[5]]
            return sum(p in r[6] for r in q) / len(q)

        rate = [usual(p) for p in range(21)]
        of = [sum(p in r[5] for r in self.rows) for p in range(21)]
        seen = defaultdict(int)
        for i, j in combinations(range(21), 2):
            who = f"{ZH[i]}與{ZH[j]}："
            docs = [d for d in self.ties.get((i, j), []) if d[1]]
            if docs:
                low, n = cells[j, i], len(docs)
                fresh = any(y >= year - 4 for d in docs for y in d[2])
                last = max(d[3] for d in docs)
                seen["new" if fresh else "old"] += 1
                with self.subTest(pair=who, side="雙邊"):
                    self.assertEqual(low.attrs["class"].split(), [f"a{min(n, 4)}"] + (["new"] if fresh else []))
                    self.assertEqual(low.attrs["aria-label"], f"{who}雙邊往來 {n} 筆，最近一次 {last[:7].replace('-', '/')}")
            ab = sum(i in r[5] and j in r[6] for r in self.rows)
            ba = sum(j in r[5] and i in r[6] for r in self.rows)
            n, m = ab + ba, of[i] + of[j]
            one = n > 0 and not (ab and ba)
            if not m:
                text = "兩方都沒有提案可算"
            elif not n:
                text = f"兩方合計提 {m} 案，對方都沒有聯署"
            elif m < 10:
                text = f"兩方合計提 {m} 案，對方聯署 {n} 案，不到 10 案不算比例"
            else:
                text = f"提案聯署 {half_up(n * 100 / m)}%，平常約 {half_up((of[i] * rate[j] + of[j] * rate[i]) / m * 100)}%"
                seen["pct"] += 1
            seen["one"] += one
            with self.subTest(pair=who, side="聯署"):
                self.assertEqual(cells[i, j].attrs["aria-label"], who + text + ("，單向" if one else ""))
        self.assertTrue(all(seen[k] for k in ("new", "old", "pct", "one")), dict(seen))      # 每一種都真的比到

    def test_the_example_is_a_pair_with_both_numbers(self):
        """舉例那一句由資料挑：左下、右上都有數字的組裡筆數最多的。"""
        count = lambda k: sum(d[1] for d in self.ties.get(k, []))
        i, j = max((k for k in combinations(range(21), 2) if count(k) and self.share(*k)[0]), key=count)      # 一樣多時取固定順序最前的
        line = [p.text for p in self.web.find(lambda n: n.tag == "p") if p.text.startswith("例：")]
        self.assertEqual(len(line), 1)
        self.assertTrue(line[0].startswith(f"例：{ZH[i]}－{ZH[j]}，左下的 {count((i, j))} 是 {count((i, j))} 筆雙邊往來；"), line[0])

    def test_hints_that_need_javascript_are_marked(self):
        hints = [n.text for n in self.web.find(lambda n: n.cls("need-js"))]
        self.assertEqual(len(hints), 2)
        rest = self.web.text
        for h in hints:
            rest = rest.replace(h, "")
        self.assertNotIn("點一格", rest)
        self.assertNotIn("選一個經濟體，", rest)

    def test_totals_and_the_static_list(self):
        pairs = {k: sum(d[1] for d in q) for k, q in self.ties.items()}
        line = self.web.find(lambda n: n.attrs.get("id") == "web-n")[0].text
        self.assertIn(f"目前 {sum(1 for n in pairs.values() if n)} 組、{self.total} 筆往來", line)
        side = self.web.find(lambda n: n.attrs.get("id") == "web-side")[0]
        listed = {}
        for box in side.find(lambda n: n.tag == "div" and n.cls("still")):
            links = box.find(lambda n: n.tag == "a")
            self.assertTrue(all(a.attrs["href"].startswith("https://") for a in links))
            listed[box.find(lambda n: n.tag == "b")[0].text] = sorted(a.text for a in links)
        self.assertEqual(listed, {f"{ZH[i]}－{ZH[j]}": sorted(d[0] for d in q) for (i, j), q in self.ties.items()})
        shares = [k for k in combinations(range(21), 2) if self.share(*k)[0]]
        self.assertEqual(sum(len(u.find(lambda n: n.tag == "li")) for u in side.find(lambda n: n.tag == "ul" and n.cls("still"))), len(shares))

    def test_embedded_data_is_not_a_script_the_browser_may_run(self):
        data = self.web.find(lambda n: n.tag == "script")
        self.assertEqual([n.attrs.get("type") for n in data], ["application/json"])
        self.assertEqual(len(json.loads(data[0].text)["cosign"]["c"]), len(self.rows))

    def test_old_wording_is_gone(self):
        self.assertNotIn("線一樣粗", self.page.text)
        self.assertNotIn("這兩張關係圖", self.page.text)
        self.assertNotIn("台灣", self.web.text)

    def test_three_charts_are_folded_at_the_bottom(self):
        for path, name, ids in (("bilateral", "nations", ("chips", "year", "box", "side")), ("economies", "net", ("m", "box", "side", "none", "body")), ("projects", "flow", ("box", "side"))):
            with self.subTest(page=path):
                root = Tree((ROOT / f"dist/apec/{path}/index.html").read_text(encoding="utf-8")).root
                sections = [n for n in root.find(lambda n: n.tag == "section")]
                self.assertEqual(sections[-2].attrs.get("id"), name)      # 最後一塊是方法論
                self.assertNotIn("hidden", sections[-2].attrs)
                fold = sections[-2].find(lambda n: n.tag == "details")[0]
                self.assertNotIn("open", fold.attrs)
                self.assertTrue(fold.find(lambda n: n.tag == "summary")[0].find(lambda n: n.tag == "h2"))
                for i in ids:
                    self.assertEqual(len(fold.find(lambda n: n.attrs.get("id") == f"{name}-{i}")), 1, i)


if __name__ == "__main__":
    unittest.main()
