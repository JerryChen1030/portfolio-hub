"""兩張混合圖：數字由測試自己從資料檔重算，再和建置出來的 HTML 比；圖上的圓與名稱不重疊；篩選實際跑一次。"""
import json
import math
import re
import subprocess
import unittest
from collections import Counter, defaultdict
from html import unescape
from itertools import combinations
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MOU = json.loads((ROOT / "src/data/apec-mou.json").read_text(encoding="utf-8"))
CASES = json.loads((ROOT / "src/data/apec-cases.json").read_text(encoding="utf-8"))
OFF = ("已失效", "洽商中", "已屆滿、洽簽新約")
attr = lambda tag, name: unescape(re.search(rf'\b{name}="([^"]*)"', tag)[1])


def part(page, box):
    text = (ROOT / "dist/apec" / page / "index.html").read_text(encoding="utf-8")
    start = text.index(f'<div class="mixed" id="{box}"')
    return text[start:text.index("</details>", start)]


def discs(html):
    """圖上每個大圓與小圓（x, y, r）"""
    big, small = [], []
    for tag in re.findall(r"<circle[^>]*>", html):
        (big if 'class="big"' in tag else small).append(tuple(float(attr(tag, k)) for k in ("cx", "cy", "r")))
    return big, small


@unittest.skipUnless((ROOT / "dist/apec/bilateral/index.html").exists(), "還沒 npm run build，沒有 dist/ 可檢查")
class ApecFlow(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pacts, cls.issues = part("bilateral", "flow-pacts"), part("", "flow-issues")

    def test_agreements_match_a_recount(self):
        all_ = [p for p in MOU["pacts"] if "勞工派遣與接收" in (p.get("c") or [])]
        live = [p for p in all_ if p["st"] not in OFF]
        want = defaultdict(list)
        for p in live:
            if not p.get("mu"):
                want[p["s"], p["r"]].append(p["e"][-1][2])
        self.assertGreater(len(want), 50)
        lines = [tag for tag in re.findall(r"<path[^>]*>", self.pacts)]
        self.assertEqual(sorted(attr(t, "data-ends") for t in lines), sorted("|".join(k) for k in want))
        got = {}
        for row in re.findall(r"<tr data-row.*?</tr>", self.pacts, re.S):
            keys = attr(row, "data-k").split("|")
            urls = [unescape(u) for u in re.findall(r'<a href="([^"]+)"', row)]
            self.assertEqual(int(attr(row, "data-row")), len(urls))
            self.assertTrue(all(u.startswith("https://") for u in urls))
            got[keys[0], keys[1]] = sorted(urls)
        self.assertEqual(got, {k: sorted(v) for k, v in want.items()})
        # 讀者看到的字：列首與線的方向、每份的現況、日期與來源類型
        zh = {**MOU.get("names", {}), **{attr(t, "data-n"): attr(t, "aria-label").split("：")[0] for t in re.findall(r"<g[^>]*data-n[^>]*>", self.pacts)}}
        shown = Counter(re.sub(r"<[^>]+>", "", unescape(x)) for x in re.findall(r"<li[^>]*>.*?</li>", self.pacts, re.S))
        self.assertEqual(shown, Counter(f'{p["p"]}（{p["st"]}；{p["e"][-1][0]} {p["e"][-1][1]}；{p["e"][-1][3]}）' for p in live if not p.get("mu")))
        for row in re.findall(r"<tr data-row.*?</tr>", self.pacts, re.S):
            s, r = attr(row, "data-k").split("|")[:2]
            self.assertIn(f"{zh[s]} → {zh[r]}</th>", unescape(row))
        for tag, title in re.findall(r"(<path[^>]*>)<title>(.*?)</title>", self.pacts, re.S):
            s, r = attr(tag, "data-ends").split("|")
            self.assertEqual(unescape(title), f"{zh[s]} → {zh[r]}：{len(want[s, r])} 份")
        out, into = Counter(), Counter()
        for (s, r), v in want.items():
            out[s] += len(v)
            into[r] += len(v)
        labels = {attr(t, "data-n"): attr(t, "aria-label") for t in re.findall(r"<g[^>]*data-n[^>]*>", self.pacts)}
        self.assertEqual(set(labels), set(out) | set(into))
        for n, label in labels.items():
            self.assertTrue(label.endswith(f"：派出 {out[n]} 份、接收 {into[n]} 份"), label)
        # 地區標題是全區合計，不是只算圓內的國家
        region = defaultdict(Counter)
        for t in re.findall(r"<g[^>]*data-n[^>]*>", self.pacts):
            region[attr(t, "data-g")[1:]].update(派出=out[attr(t, "data-n")], 接收=into[attr(t, "data-n")])
        heads = re.findall(r'<text class="name"[^>]*>(\S+?)　(派出|接收) (\d+) 份</text>', self.pacts)
        self.assertGreater(len(heads), 10)
        self.assertEqual([h for h in heads if region[h[0]][h[1]] != int(h[2])], [])
        page = (ROOT / "dist/apec/bilateral/index.html").read_text(encoding="utf-8")
        mutual = sum(bool(p.get("mu")) for p in live)
        self.assertIn(f"{len(labels)} 個國家或地區、{len(want)} 組派出與接收", page)
        self.assertRegex(page, f"收錄 {len(all_)} 份.*圖上是 {sum(out.values())} 份.*的 {len(all_) - len(live)} 份.*的 {mutual} 份")

    def test_issues_match_a_recount(self):
        rows = [r for r in CASES["c"] if r[0] >= 2022]
        tagged = [set(r[8]) for r in rows if r[8]]
        total = Counter(i for t in tagged for i in t)
        shared = Counter(k for t in tagged for k in combinations(sorted(t), 2))
        forum = Counter((i, CASES["f"][r[1]][0]) for r in rows for i in set(r[8]))
        self.assertEqual(sorted(attr(t, "data-ends") for t in re.findall(r"<path[^>]*>", self.issues)), sorted(f"{a}|{b}" for (a, b), n in shared.items() if n >= 5))
        got = re.findall(r"<tr data-row.*?</tr>", self.issues, re.S)
        self.assertEqual(len(got), 10)
        for row in got:
            i = int(attr(row, "data-k"))
            self.assertEqual(int(attr(row, "data-row")), total[i])
            cells = [re.sub(r"<[^>]+>", "", c) for c in re.findall(r"<td.*?</td>", row, re.S)]
            self.assertEqual(cells[0], str(total[i]))
            self.assertEqual(sorted(cells[1].split("、")), sorted(f"{f} {n}" for (k, f), n in forum.items() if k == i))
            self.assertEqual(sorted(int(x.rsplit(" ", 1)[1]) for x in cells[2].split("、")), sorted(n for k, n in shared.items() if i in k))
        page = (ROOT / "dist/apec/index.html").read_text(encoding="utf-8")
        self.assertIn(f"{len(rows)} 件裡，{len(tagged)} 件歸在這十個議題，其中 {sum(len(t) > 1 for t in tagged)} 件", re.sub(r"<[^>]+>", "", page))

    def test_nothing_overlaps_or_leaves_the_drawing(self):
        for name, html in (("pacts", self.pacts), ("issues", self.issues)):
            with self.subTest(chart=name):
                x0, y0, w, h = map(float, re.search(r'viewBox="([^"]+)"', html)[1].split())
                big, small = discs(html)
                for x, y, r in big:
                    self.assertTrue(x0 <= x - r and x + r <= x0 + w and y0 + 20 <= y - r and y + r <= y0 + h, (x, y, r))
                for q, gap in ((big, 20), (small, 0)):
                    for a, b in combinations(q, 2):
                        self.assertGreater(math.dist(a[:2], b[:2]), a[2] + b[2] + gap, (a, b))
                for x, y, r in small:
                    self.assertEqual(sum(math.dist((x, y), c[:2]) + r <= c[2] for c in big), 1, (x, y))

    def test_no_ranking_between_countries(self):
        """各地收錄深度不同，不能比高低：派遣圖這一段不寫誰最多。"""
        page = (ROOT / "dist/apec/bilateral/index.html").read_text(encoding="utf-8")
        start = page.index('id="nations"')
        self.assertNotIn("最多", re.sub(r"<[^>]+>", "", page[start:page.index("</section>", start)]).replace("以", ""))

    def test_filter_in_node(self):
        r = subprocess.run(["node", "--test", str(ROOT / "tools/tests/apec_flow.test.mjs")], capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(r.returncode, 0, r.stdout[-3000:])


if __name__ == "__main__":
    unittest.main()
