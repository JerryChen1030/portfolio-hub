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

from test_apec_economy import Tree

ROOT = Path(__file__).resolve().parents[2]
LOAD = lambda f: json.loads((ROOT / "src/data" / f).read_text(encoding="utf-8"))
CASES, FEED, MOU = LOAD("apec-cases.json"), LOAD("feed-events.json"), LOAD("apec-mou.json")
ZH, EN = CASES["e"], CASES["en"]
AT = {n: i for i, n in enumerate(EN)}
PAGE = ROOT / "dist/apec/bilateral/index.html"
COUNTED = {"現行", "運作中", "已簽、尚未生效", "現況未載明", "已簽署", "已批准", "已生效", "已展延"}
ORGS = {"ASEAN", "APEC", "ILO", "EU", "EFTA", "G20", "OECD", "IOM", "BRICS"}


def recount():
    """不看網站程式，照頁面「怎麼算」寫的規則重算。回傳 {組: [(標題, 計不計數)]}。"""
    docs = [({AT[p["s"]], AT[p["r"]]}, f"{p['p']}：{p['t']}", p["st"] in COUNTED, p) for p in MOU["pacts"] if p["s"] in AT and p["r"] in AT]
    memos = list(docs)
    for v in FEED["events"]:
        a = {AT[x] for x in v["a"] if x in AT}
        if v["k"] > 1 or len(a) < 2 or len(v["a"]) > 3 or "多邊" in (v.get("fm") or []) or (len(v["a"]) == 3 and set(v["a"]) & ORGS):
            continue
        day = v["d"]
        near = lambda d: d == day and len(day) == 10 or (d[:7] == day[:7] and 7 in (len(d), len(day)))
        if v["k"] == 1 and len(v["a"]) == 2 and any(pair == a and any(e[2] == v["u"] or near(e[0]) for e in p["e"]) for pair, _, _, p in memos):
            continue
        docs.append((a, v["t"], v["k"] == 0 or v["st"] in COUNTED, None))      # 會談都算；協議看現況
    out = defaultdict(list)
    for a, title, ok, _ in docs:
        for k in combinations(sorted(a), 2):
            out[k].append((title, ok))
    return out, sum(ok for _, _, ok, _ in docs)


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
                n = sum(ok for _, ok in q)
                low, up = cells[j, i], cells[i, j]
                self.assertTrue(low.text == str(n) if n else low.text in ("洽", "告", "失") if q else low.text == "")
                n, m = self.share(i, j)
                want = "–" if not m else "0" if not n else f"{n}案" if m < 10 else f"{int(n * 100 / m + .5)}%"
                self.assertEqual(up.text, want)
                for c in (low, up):
                    self.assertTrue(c.attrs["aria-label"].startswith(f"{ZH[i]}與{ZH[j]}："))

    def test_totals_and_the_static_list(self):
        pairs = {k: sum(ok for _, ok in q) for k, q in self.ties.items()}
        line = self.web.find(lambda n: n.attrs.get("id") == "web-n")[0].text
        self.assertIn(f"目前 {sum(1 for n in pairs.values() if n)} 組、{self.total} 筆往來", line)
        side = self.web.find(lambda n: n.attrs.get("id") == "web-side")[0]
        listed = {}
        for box in side.find(lambda n: n.tag == "div" and n.cls("still")):
            links = box.find(lambda n: n.tag == "a")
            self.assertTrue(all(a.attrs["href"].startswith("https://") for a in links))
            listed[box.find(lambda n: n.tag == "b")[0].text] = sorted(a.text for a in links)
        self.assertEqual(listed, {f"{ZH[i]}－{ZH[j]}": sorted(t for t, _ in q) for (i, j), q in self.ties.items()})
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
