"""勞工派遣協議圖與議題共同案件圖：數字由測試自己從資料檔重算，再和建置出來的 HTML 比；圖上的圓與名稱不重疊；篩選實際跑一次。"""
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
    start = text.index(f' id="{box}"')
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
        cls.pacts, cls.issues = part("bilateral", "flow-pacts"), part("", "ring")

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
        shown = Counter(re.sub(r"<[^>]+>", "", unescape(x)) for x in re.findall(r"<li(?:\s[^>]*)?>.*?</li>", self.pacts, re.S))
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
        self.assertIn(f"{len(labels)} 個國家、地區或國家群、{len(want)} 組派出與接收", page)
        self.assertRegex(page, f"收錄 {len(all_)} 份.*圖上是 {sum(out.values())} 份.*的 {len(all_) - len(live)} 份.*的 {mutual} 份")

    def test_issue_ring_matches_a_recount(self):
        rows = [r for r in CASES["c"] if r[0] >= 2022]
        tagged = [set(r[8]) for r in rows if r[8]]
        total, alone = Counter(i for t in tagged for i in t), Counter(i for t in tagged if len(t) == 1 for i in t)
        shared = Counter(k for t in tagged for k in combinations(sorted(t), 2))
        ribbons = re.findall(r'(<path class="rib[^>]*>)<title>(.*?)</title>', self.issues)
        self.assertEqual({(int(attr(t, "data-a")), int(attr(t, "data-b"))): int(attr(t, "data-n")) for t, _ in ribbons}, dict(shared))
        self.assertEqual(sorted(re.findall(r'<text class="many"[^>]*>(\d+) 件', self.issues)), sorted(str(n) for n in shared.values() if n >= 15))
        zh = {int(attr(t, "data-i")): attr(t, "data-name") for t in re.findall(r'<g class="seg"[^>]*>', self.issues)}
        self.assertEqual(set(zh), set(total))
        for tag, title in ribbons:
            a, b = int(attr(tag, "data-a")), int(attr(tag, "data-b"))
            self.assertEqual(unescape(title), f"{zh[a]}、{zh[b]}：{shared[a, b]} 件")
        for tag in re.findall(r'<g class="seg"[^>]*>', self.issues):
            i = int(attr(tag, "data-i"))
            self.assertEqual(attr(tag, "aria-label"), f"{zh[i]}：共 {total[i]} 件，其中 {total[i] - alone[i]} 件也屬於其他議題")
        got = re.findall(r"<tr data-row.*?</tr>", self.issues, re.S)
        self.assertEqual(len(got), 10)
        for row in got:
            i, cells = int(attr(row, "data-k")), [unescape(re.sub(r"<[^>]+>", "", c)) for c in re.findall(r"<t[dh].*?</t[dh]>", row, re.S)]
            self.assertEqual(cells[:3], [zh[i], str(total[i]), str(alone[i])])
            self.assertEqual(sorted(cells[3].split("、")), sorted(f"{zh[b if a == i else a]} {n}" for (a, b), n in shared.items() if i in (a, b)))
        page = (ROOT / "dist/apec/index.html").read_text(encoding="utf-8")
        self.assertIn(f"{len(rows)} 件裡，{len(tagged)} 件歸在這十個議題，其中 {sum(len(t) > 1 for t in tagged)} 件", re.sub(r"<[^>]+>", "", page))

    def test_nothing_overlaps_or_leaves_the_drawing(self):
        html = self.pacts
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
        r = subprocess.run(["node", "--test", *(str(ROOT / f"tools/tests/apec_{k}.test.mjs") for k in ("flow", "ring"))], capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(r.returncode, 0, r.stdout[-3000:])


if __name__ == "__main__":
    unittest.main()
