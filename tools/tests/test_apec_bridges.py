"""六組議題橋接與方法論頁：沒有一類漏網、件數從資料檔獨立重算、原有的限制說明都搬到了方法論頁。

需要 node；檢查網頁的部分需要先 npm run build。
"""
import json
import subprocess
import unittest
from functools import lru_cache
from pathlib import Path

from test_apec_economy import Tree

ROOT = Path(__file__).resolve().parents[2]
DIST = ROOT / "dist"


def load(name):
    return json.loads((ROOT / f"src/data/{name}.json").read_text(encoding="utf-8"))


CASES, FEED, MOU, INSIGHTS = (load(n) for n in ("apec-cases", "feed-events", "apec-mou", "apec-insights"))


@lru_cache(maxsize=None)
def node():
    r = subprocess.run(["node", str(ROOT / "tools/tests/apec_p2.mjs")], capture_output=True, encoding="utf-8", timeout=240)
    if r.returncode:
        raise AssertionError(r.stderr)
    return json.loads(r.stdout)


def page(path):
    return Tree((DIST / path / "index.html").read_text(encoding="utf-8")).root


def main_of(root):
    return root.find(lambda n: n.attrs.get("id") == "main")[0]


class Mapping(unittest.TestCase):
    """對應表本身，不需要建置。"""

    def test_every_case_with_an_issue_is_in_a_group(self):
        groups = node()["bridges"]
        self.assertEqual(len(groups), 6)
        issues = {i for g in groups for i in g["issues"]}
        self.assertEqual(issues, set(range(1, 11)))
        self.assertEqual([r[2] for r in CASES["c"] if r[8] and not set(r[8]) & issues], [])

    def test_every_theme_memo_category_and_pledge_topic_is_mapped(self):
        groups = node()["bridges"]
        for key, used in (("themes", {t for e in FEED["events"] for t in e.get("tp") or []} | set(FEED["themes"])),
                          ("memos", {c for p in MOU["pacts"] for c in p.get("c") or []}),
                          ("pledges", set(INSIGHTS["topics"]))):
            with self.subTest(key):
                self.assertEqual({x for g in groups for x in g[key]}, used)

    def test_a_new_or_dropped_category_stops_the_build(self):
        m = node()["mutations"]
        self.assertEqual(m["ok"], "")
        for key, word in (("issue", "8"), ("theme", "新主題"), ("memo", "新類別"), ("pledge", "新承諾"), ("stale", "不存在")):
            with self.subTest(key):
                self.assertIn(word, m[key])

    def test_bridge_links_set_the_filters_on_the_talks_page(self):
        p = node()["params"]
        moved = sum("移工" in (e.get("tp") or []) for e in FEED["events"])
        self.assertEqual(p["theme"]["items"], moved)
        self.assertIn("移工事件", p["theme"]["title"])
        self.assertTrue(p["theme"]["note"])
        self.assertEqual((p["bad"]["memos"], p["bad"]["note"]), (len(MOU["pacts"]), True))
        self.assertNotIn("亂填", p["bad"]["title"])
        self.assertEqual(p["memo"]["memos"], sum("家事勞工" in (x.get("c") or []) for x in MOU["pacts"]))
        self.assertFalse(p["memo"]["hidden"])
        self.assertIn("家事勞工", p["memo"]["note"])
        self.assertEqual((p["cleared"]["memos"], p["cleared"]["hidden"]), (len(MOU["pacts"]), True))
        self.assertNotIn("mc=", p["cleared"]["url"])


@unittest.skipUnless((DIST / "apec/methodology/index.html").exists(), "還沒 npm run build，沒有 dist/ 可檢查")
class Pages(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root = page("apec/methodology")
        cls.main = main_of(cls.root)

    def test_group_counts_are_recounted_from_the_data(self):
        topics = [INSIGHTS["topics"][c["tp"]] for c in INSIGHTS["commitments"]]
        boxes = {n.attrs["data-group"]: n for n in self.main.find(lambda n: "data-group" in n.attrs)}
        self.assertEqual(sorted(boxes), sorted(g["key"] for g in node()["bridges"]))
        for g in node()["bridges"]:
            want = {
                "cases": sum(bool(set(r[8]) & set(g["issues"])) for r in CASES["c"]),
                "events": sum(bool(set(e.get("tp") or []) & set(g["themes"])) for e in FEED["events"]),
                "pacts": sum(bool(set(p.get("c") or []) & set(g["memos"])) for p in MOU["pacts"]),
                "pledges": sum(t in g["pledges"] for t in topics),
            }
            with self.subTest(g["name"]):
                got = {n.attrs["data-n"]: int(n.text) for n in boxes[g["key"]].find(lambda n: "data-n" in n.attrs)}
                self.assertEqual(got, want)

    def test_cases_without_an_issue_are_listed_and_add_up(self):
        none = {n.attrs["data-none"]: int(n.text) for n in self.main.find(lambda n: "data-none" in n.attrs)}
        self.assertEqual(none["cases"], sum(not r[8] for r in CASES["c"]))
        self.assertEqual(none["events"], sum(not e.get("tp") for e in FEED["events"]))
        self.assertEqual(none["pacts"], sum(not p.get("c") for p in MOU["pacts"]))
        self.assertEqual(none["cases"] + sum(bool(r[8]) for r in CASES["c"]), len(CASES["c"]))

    def test_the_method_and_limitation_text_is_all_here(self):
        text = self.main.text
        for s in ("讀取日", "HRDWG）自 2006 年起", "一致 88%（kappa 0.86）", "一致 90%（kappa 0.85）", "會談與備忘錄沒有做過一致率統計",
                  "2021 年以前的案件沒有分類", "中文案名是本站翻譯，不是官方譯名", "沒有列名不等於拒絕", "提案數多寡也不代表關係好壞",
                  "兩個時期的聯署數不宜直接比較", "日期與金額是官方頁寫的預計值", "由兩個模型各自分類，不一致的再由第三個裁定",
                  "標「自動整理」的由程式收錄並通過兩道檢查", "預設不列這兩級", "筆數多寡也不代表關係好壞", "2026 年分組會議的公開紀錄還沒找到",
                  "再由另一位查核員重新核對", "該頁標示 2026 年 7 月更新"):
            with self.subTest(s):
                self.assertIn(s, text)
        links = [a.attrs.get("href", "") for a in self.main.find(lambda n: n.tag == "a")]
        self.assertTrue(any(u.startswith("https://www.apec.org/docs/default-source/aboutus/") for u in links))
        self.assertEqual(self.main.find(lambda n: n.tag == "script" or "hidden" in n.attrs), [])

    def test_measured_batches_memo_gaps_and_checked_date_are_readable(self):
        text = self.main.text
        for s in ("是量測值，不隨網站更新變動", "收錄前的 491 件候選案件", "當時 2022 年起的 134 件", "逐件對過官方頁", "不代表表現高低"):
            with self.subTest(s):
                self.assertIn(s, text)
        gaps = self.main.find(lambda n: "data-gaps" in n.attrs)[0].find(lambda n: n.tag == "li")
        self.assertEqual(len(gaps), len(MOU["gaps"]))
        self.assertTrue(page("apec").find(lambda n: n.attrs.get("id") == "economies"))

    def test_coverage_table_equals_an_independent_recount(self):
        laws, cov = load("apec-laws")["laws"], load("apec-coverage")["searched"]
        rows = {n.attrs["data-cov"]: [int(td.text) for td in n.find(lambda x: x.tag == "td")] for n in self.main.find(lambda n: "data-cov" in n.attrs)}
        self.assertEqual(list(rows), CASES["en"])
        for i, e in enumerate(CASES["en"]):
            with self.subTest(e):
                recent = [r for r in CASES["c"] if r[0] >= 2022]
                kinds = [v["k"] for v in FEED["events"] if e in v["a"]]
                self.assertEqual(rows[e], [sum(i in r[5] for r in recent), sum(i in r[6] for r in recent), sum(v["e"] == e and "u" in v for v in laws),
                                           *(kinds.count(k) for k in range(3)), sum(e in (p["r"], p["s"]) for p in MOU["pacts"])])
                self.assertEqual(set(cov[e]), {"會談", "協議", "修法", "備忘錄"})
                box = self.main.find(lambda n: n.attrs.get("data-searched") == e)[0].text
                for area, (result, where) in cov[e].items():
                    self.assertIn(f"{area}：{result}。查過：{where}", box)
        self.assertIn("不評價各經濟體", self.main.text)

    def test_every_apec_page_and_the_sitemap_lead_here(self):
        self.assertIn("/apec/methodology/</loc>", (DIST / "sitemap.xml").read_text(encoding="utf-8"))
        for p in ("apec", "apec/projects", "apec/economies", "apec/bilateral", "apec/insights", "apec/economies/chile", "apec/topics/women"):
            with self.subTest(p):
                self.assertIn('href="/apec/methodology/"', (DIST / p / "index.html").read_text(encoding="utf-8"))

    def test_topic_pages_point_to_their_group(self):
        groups = node()["bridges"]
        for i, slug in ((0, "ai-digital-skills"), (5, "women"), (7, "ageing-care")):
            with self.subTest(slug):
                got = [n.attrs["data-bridge"] for n in main_of(page(f"apec/topics/{slug}")).find(lambda n: "data-bridge" in n.attrs)]
                self.assertEqual(got, [g["key"] for g in groups if i + 1 in g["issues"]])


if __name__ == "__main__":
    unittest.main()
