"""/apec/insights/：頁面數字和資料檔一致、能從公開 CSV 重算的都重算、36 項承諾的格式、已收回的說法不出現。

資料檔那一組直接跑。HTML 那一組讀 dist/，要先 npm run build；沒有 dist/ 時略過。
"""
import csv
import json
import re
import unittest
from collections import Counter, defaultdict
from itertools import combinations
from pathlib import Path
from statistics import median

from test_apec_economy import Tree

ROOT = Path(__file__).resolve().parents[2]
D = json.loads((ROOT / "src/data/apec-insights.json").read_text(encoding="utf-8"))
ITEMS, GRADES = D["commitments"], D["grades"]
CSV = ROOT / "public" / D["csv"].lstrip("/")
PAGE = ROOT / "dist/apec/insights/index.html"
FIELDS = ["id", "year", "session", "forum", "title", "proposing_economies", "cosponsoring_economies", "topics",
          "concept_note_status", "apec_funding_usd", "co_funding_usd"]
CUTS = [(1, 3), (4, 6), (7, 9), (10, 12), (13, 99)]
# 複核後收回的說法、查核過程的備註、工單編號格式，都不能上頁
BANNED = [r"(?<![\d.])8(\.\d+)? 倍", "八倍", "低於趨勢", "複雜模型比較好", "日本", "子基金", "重送案增加聯署", "逾期", "造成", "多半找不到", "所有政策文件", "提高勝算", "台灣",
          r"[Ff]irecrawl", "WebFetch", "hook", "掛鉤", "額度", "快取", "pypdf", r"\b[A-Z]{1,2}-\d{4}"]


def load():
    with open(CSV, encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    return rows, [len(r["cosponsoring_economies"].split("|")) if r["cosponsoring_economies"] else 0 for r in rows], [r["concept_note_status"] == "Approved In-Principle" for r in rows]


def solve(a, b):
    """高斯消去法解小型聯立方程式。"""
    n = len(b)
    m = [r[:] + [v] for r, v in zip(a, b)]
    for i in range(n):
        p = max(range(i, n), key=lambda k: abs(m[k][i]))
        m[i], m[p] = m[p], m[i]
        for k in range(n):
            if k != i:
                f = m[k][i] / m[i][i]
                m[k] = [x - f * y for x, y in zip(m[k], m[i])]
    return [m[i][n] / m[i][i] for i in range(n)]


class InsightsData(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows, cls.n, cls.ok = load()

    def test_csv_has_only_public_fields(self):
        self.assertEqual(list(self.rows[0]), FIELDS)
        self.assertEqual(len({r["id"] for r in self.rows}), D["notes"]["n"])
        self.assertLess(CSV.stat().st_size, 1_500_000)

    def test_counts_recomputed_from_the_csv(self):
        self.assertEqual((len(self.rows), sum(self.ok), len({r["forum"] for r in self.rows})), (D["notes"]["n"], D["notes"]["approved"], D["notes"]["forums"]))
        for t, (a, z) in zip(D["tiers"], CUTS):
            hit = [k for n, k in zip(self.n, self.ok) if a <= n <= z]
            self.assertEqual((t["n"], t["ok"], t["rate"]), (len(hit), sum(hit), round(100 * sum(hit) / len(hit), 1)), t["t"])
        years = Counter(int(r["year"]) for r in self.rows)
        passed = Counter(int(r["year"]) for r, k in zip(self.rows, self.ok) if k)
        self.assertEqual([(y["y"], y["n"], y["ok"]) for y in D["years"]], [(y, years[y], passed[y]) for y in sorted(years)])
        groups = defaultdict(list)
        for r, k in zip(self.rows, self.ok):
            groups[r["forum"], r["year"], r["session"]].append(k)
        mixed = [g for g in groups.values() if 0 < sum(g) < len(g)]
        self.assertEqual((sum(map(len, mixed)), len(mixed)), (D["notes"]["compared"], D["notes"]["groups"]))
        self.assertEqual(sum(n >= 10 for n in self.n), D["model"]["knot"]["n"])

    def test_gap_within_the_same_forum_and_session(self):
        """圖上的差距：組內去平均的線性機率模型，重新算一次。"""
        groups = defaultdict(list)
        for r, n, k in zip(self.rows, self.n, self.ok):
            groups[r["forum"], r["year"], r["session"]].append([float(a <= n <= z) for a, z in CUTS[1:]] + [float(k)])
        a, b = [[0.0] * 4 for _ in range(4)], [0.0] * 4
        for g in groups.values():
            mean = [sum(c) / len(g) for c in zip(*g)]
            for row in g:
                v = [x - m for x, m in zip(row, mean)]
                for i in range(4):
                    b[i] += v[i] * v[4]
                    for j in range(4):
                        a[i][j] += v[i] * v[j]
        for t, gap in zip(D["tiers"][1:], solve(a, b)):
            self.assertAlmostEqual(t["gap"], 100 * gap, delta=0.06, msg=t["t"])
            self.assertTrue(t["ci"][0] < t["gap"] < t["ci"][1])

    def test_36_commitments_are_complete(self):
        self.assertEqual([c["id"] for c in ITEMS], list(range(1, 37)))
        for c in ITEMS:
            with self.subTest(id=c["id"]):
                for u in [c["u"]] + [u for _, u in c["ev"] + c.get("seen", [])]:
                    self.assertRegex(u, r"^https://[^\s\"<>]+$")
                self.assertEqual(len(c["g"]), 2)
                self.assertTrue(all(0 <= g < len(GRADES) for g in c["g"]))
                self.assertIn(c["tp"], range(len(D["topics"])))
                self.assertEqual(len(c["why"]), 1 + (c["g"][0] != c["g"][1]))
        self.assertEqual([c["id"] for c in ITEMS if c["g"][0] != c["g"][1]], [3, 6, 10, 30])
        agreed = Counter(c["g"][0] for c in ITEMS if c["g"][0] == c["g"][1])
        self.assertEqual([agreed[g] for g in range(6)], [9, 8, 5, 5, 5, 0])

    def test_checks_run_at_build_time(self):
        self.assertIn("lib/apec-insights'", (ROOT / "src/pages/apec/insights/index.astro").read_text(encoding="utf-8"))


@unittest.skipUnless(PAGE.exists(), "還沒 npm run build，沒有 dist/ 可檢查")
class InsightsPage(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.html = PAGE.read_text(encoding="utf-8")
        cls.root = Tree(cls.html).root
        cls.main = cls.root.find(lambda n: n.attrs.get("id") == "main")[0]
        cls.text = cls.main.text

    def section(self, name):
        return self.main.find(lambda n: n.tag == "section" and n.attrs.get("id") == name)[0]

    def table(self, name):
        body = self.main.find(lambda n: n.tag == "table" and n.attrs.get("id") == name)[0].find(lambda n: n.tag == "tbody")[0]
        return [[c.text for c in tr.find(lambda n: n.tag in ("th", "td"))] for tr in body.find(lambda n: n.tag == "tr")]

    def test_tables_show_the_data_file(self):
        want = [[t["t"], f"{t['n']:,}", f"{t['ok']:,}", f"{t['rate']:.1f}%", f"+{t['gap']:.1f} 點 （{t['ci'][0]:.1f}～{t['ci'][1]:.1f}）" if "gap" in t else "比較基準"] for t in D["tiers"]]
        self.assertEqual(self.table("tiers"), want)
        want = [[str(y["y"]), str(y["n"]), str(y["ok"]), f"{y['rate']:.1f}%", f"{y['model']:.1f}%" if "model" in y else "－"] for y in D["years"]]
        self.assertEqual(self.table("years"), want)

    def test_sentences_show_the_data_file(self):
        m, p, ml = D["model"], D["pairs"], D["ml"]
        for s in (f"共 {D['notes']['n']:,} 件，獲核定的占 {D['notes']['rate']:g}%",
                  f"勝算 {m['cosponsor']['or']} 倍（95% 區間 {m['cosponsor']['ci'][0]:.2f}～{m['cosponsor']['ci'][1]:.2f}",
                  f"勝算 {m['past']['or']} 倍", f"能比較的只有 {m['hr'][0]['n']} 件",
                  f"共 {D['notes']['compared']:,} 件、{D['notes']['groups']} 組", f"當時是 {p['groups']} 組", f"只有 {p['older']['groups']} 組的版本",
                  f"猜對 {ml['acc'][0]}%", f"也猜對 {ml['acc'][1]}%", f"檢查的 {D['policy']['topics']} 個主題",
                  "32 項判定相同，4 項不同", "兩位都判達成的只有 2 項；另有 7 項找不到公開後續或進度"):
            self.assertIn(s, self.text)

    def test_pairs_follow_the_current_site_data(self):
        """雙邊文件的組數與互相聯署件數，用網站現在的三個資料檔重算。"""
        cases, feed, mou = (json.loads((ROOT / f"src/data/{f}.json").read_text(encoding="utf-8")) for f in ("apec-cases", "feed-events", "apec-mou"))
        name = {e: i for i, e in enumerate(cases["en"])}
        docs = [{p["r"], p["s"]} for p in mou["pacts"]] + [set(v["a"]) for v in feed["events"] if v["k"] in (0, 1) and len(v["a"]) <= 3]
        linked = {pair for d in docs for pair in combinations(sorted(name[x] for x in d if x in name), 2)}
        rows = [r for r in cases["c"] if r[0] >= 2022]
        count = Counter(pair for r in rows for pair in {tuple(sorted((a, b))) for a in r[5] for b in r[6] if a != b})
        yes, no = ([count[p] for p in combinations(range(21), 2) if (p in linked) == want] for want in (True, False))
        self.assertEqual(len(yes) + len(no), 210)
        bars = [n.text for n in self.section("pairs").find(lambda n: n.cls("hb"))]
        self.assertEqual(bars, [f"{t}{len(v)} 組{round(sum(v) / len(v) + 1e-9, 1):g}" for t, v in (("有雙邊文件", yes), ("沒有收錄到", no))])
        for s in (f"2022 年起與人力有關的 {len(rows)} 件案件，其中 {sum(bool(r[6]) for r in rows)} 件", f"有文件 {median(yes):g} 件，沒有 {median(no):g} 件"):
            self.assertIn(s, self.section("pairs").text)
        self.assertGreater(sum(yes) / len(yes), sum(no) / len(no), "有文件的組不再較多，頁面的說法要改")

    def test_every_commitment_is_listed_with_its_links(self):
        found = {}
        for grp in self.main.find(lambda n: n.cls("grp")):
            for li in grp.find(lambda n: n.tag == "li"):
                found[int(li.attrs["data-id"])] = (grp.attrs["data-g"], li)
        self.assertEqual(sorted(found), list(range(1, 37)))
        for c in ITEMS:
            with self.subTest(id=c["id"]):
                key, li = found[c["id"]]
                same = c["g"][0] == c["g"][1]
                self.assertEqual(key, str(c["g"][0]) if same else "d")
                self.assertEqual([a.attrs["href"] for a in li.find(lambda n: n.tag == "a")], [c["u"]] + [u for _, u in c["ev"] + c.get("seen", [])])
                for s in [c["p"], c["q"], *c["why"]] + ([] if same else [f"查核者一：{GRADES[c['g'][0]]}", f"查核者二：{GRADES[c['g'][1]]}"]):
                    self.assertIn(s, li.text)
        tally = {n.attrs["data-count"]: int(n.text) for n in self.main.find(lambda n: "data-count" in n.attrs)}
        self.assertEqual(tally, Counter(k for k, _ in found.values()))

    def test_withdrawn_claims_and_internal_words_are_absent(self):
        raw = self.html.split('id="main"', 1)[1].split("<footer", 1)[0]
        for w in BANNED:
            self.assertIsNone(re.search(w, re.sub(r'href="[^"]*"', "", raw)), w)
        for w in ("經濟體之間有差別", "不能預測單一案件", "多半依據 APEC 自己的文件", "是勝算的倍數，不是核定率", "不代表沒有文件"):
            self.assertIn(w, self.text)

    def test_reads_without_javascript(self):
        self.assertEqual(self.main.find(lambda n: n.tag == "script" and n.attrs.get("type") != "application/ld+json"), [])
        self.assertEqual(self.main.find(lambda n: "hidden" in n.attrs), [])
        self.assertLess(len(self.html.encode("utf-8")), 200_000)

    def test_findable_and_linked(self):
        self.assertIn("/apec/insights/</loc>", (ROOT / "dist/sitemap.xml").read_text(encoding="utf-8"))
        for p in ("", "projects/", "economies/", "bilateral/", "economies/chile/"):
            self.assertIn('href="/apec/insights/"', (ROOT / "dist/apec" / p / "index.html").read_text(encoding="utf-8"), p)
        ld = json.loads(self.root.find(lambda n: n.attrs.get("type") == "application/ld+json")[0].text)
        self.assertTrue(ld["url"].endswith("/apec/insights/"))
        self.assertTrue((ROOT / "dist" / ld["hasPart"]["distribution"]["contentUrl"].split("/", 3)[3]).exists())
        self.assertTrue(self.root.find(lambda n: n.tag == "title")[0].text.startswith("APEC 案件與承諾"))
        about = self.root.find(lambda n: n.tag == "meta" and n.attrs.get("name") == "description")[0].attrs["content"]
        self.assertIn("36 項", about)
        ids = {n.attrs["id"] for n in self.root.find(lambda n: "id" in n.attrs)}
        for a in self.main.find(lambda n: n.tag == "a" and n.attrs.get("href", "").startswith("#")):
            self.assertIn(a.attrs["href"][1:], ids)


if __name__ == "__main__":
    unittest.main()
