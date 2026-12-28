"""/apec/insights/：頁面數字和資料檔一致、能從公開 CSV 重算的都重算、36 項承諾的格式、頁面用字。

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
          "concept_note_status", "apec_funding_usd", "co_funding_usd", "url"]
CUTS = [(1, 3), (4, 6), (7, 9), (10, 12), (13, 99)]
# 頁面不用的字樣（編輯規則）。倍數、英文字、經濟體名稱另有正面表列，見下面三個測試
BANNED = [r"[一二三四五六七八九十兩]+倍", "低於趨勢", "複雜模型比較好", "子基金", "重送案增加聯署", "逾期", "造成", "多半找不到", "所有政策文件", "提高勝算", "台灣",
          "掛鉤", "額度", "快取", "審查鬆緊", "兩位查核者", r"\b[A-Z]{1,2}-\d{4}"]
# 中文段落裡可以出現的英文字
LATIN = {"APEC", "HRDWG", "Approved", "In", "Principle", "co", "sponsor", "forum", "concept", "note", "session", "CSV", "MB", "url", "AUC", "Benjamini", "Hochberg", "AI", "p", "q", "PDF", "D", "A", "B", "English", "summary",
         # 方法名稱（W-0460-24：文章要列出試過與沒試過的方法）
         "Mantel", "Haenszel", "QAP", "TF", "IDF", "XGBoost", "LightGBM", "CatBoost", "SHAP", "E", "Brier"}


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
        self.assertTrue(all(r["url"] == "https://pdb.apec.org/Lists/Concept%20Notes/DispForm.aspx?ID=" + r["id"] for r in self.rows))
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
        self.assertEqual([c["id"] for c in ITEMS if c["g"][0] != c["g"][1]], [3, 10, 30, 31, 32, 34])
        self.assertTrue(all(c["id"] in D["rejudged"] and c["was"] != c["g"] for c in ITEMS if "was" in c))
        agreed = Counter(c["g"][0] for c in ITEMS if c["g"][0] == c["g"][1])
        self.assertEqual([agreed[g] for g in range(6)], [7, 10, 6, 3, 4, 0])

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
        m, p, ml, hr = D["model"], D["pairs"], D["ml"], D["model"]["hr"]
        due = [c for c in ITEMS if c["report"] and all(g in (2, 3) for g in c["g"])]
        self.assertEqual((sum(c["report"] for c in ITEMS), len(due), sum(c["g"] == [3, 3] for c in due)), (22, 8, 2))
        for s in (f"共 {D['notes']['n']:,} 件，獲核定的占 {D['notes']['rate']:g}%",
                  f"勝算 {m['cosponsor']['or']} 倍（95% 區間 {m['cosponsor']['ci'][0]:.2f}～{m['cosponsor']['ci'][1]:.2f}",
                  f"勝算 {m['past']['or']} 倍", f"能比較的只有 {hr[0]['n']} 件", f"全期 {hr[2]['or']} 倍，p={hr[2]['p']}，q={hr[2]['q']}，{hr[2]['n']} 件、{hr[2]['groups']} 組",
                  f"逐一拿掉一個來估，是 {m['cosponsor']['ciEconomy'][0]:.2f}～{m['cosponsor']['ciEconomy'][1]:.2f}",
                  f"共 {D['notes']['compared']:,} 件、{D['notes']['groups']} 組", f"那樣是 {p['plan']['groups']} 組", f"兩邊都校正 p={p['plan']['both']}",
                  f"猜對 {ml['acc'][0]}%", f"也猜對 {ml['acc'][1]}%", f"檢查的 {len(D['policy']['items'])} 個主題", f"共 {D['policy']['total']:,} 件",
                  "30 項相同，6 項不同。其中 12 項在 2026/12/27 重新判過，7 項的判定因此改變", "要求回報進度的有 22 項，其中 8 項期限還沒到。兩份判定都是達成的有 2 項；另有 5 項找不到公開後續或看不出進展，其中 2 項還沒到期",
                  "不是全部承諾", "先由 AI 分兩輪", "由兩個沒看過原判定的 AI 重新查證", "HRDWG 從 2017 年切開"):
            self.assertIn(s, self.text)
        self.assertEqual(self.table("policy"), [[x["k"], x["doc"], str(x["y"])] + [f"{a}／{b:,} 件" for a, b in (x["before"], x["after"])] for x in D["policy"]["items"]])
        for x in D["policy"]["items"]:
            self.assertEqual(x["before"][1] + x["after"][1], D["policy"]["total"])

    def test_prediction_section_shows_the_data_file(self):
        ml = D["ml"]
        f3 = lambda v: f"{v:.3f}".replace("-", "−")
        base = [m for m in ml["models"] if m.get("base")]
        tries = [m for m in ml["models"] if not m.get("base")]
        self.assertEqual((len(base), [m["auc"] for m in ml["models"]]), (1, sorted((m["auc"] for m in ml["models"]), reverse=True)))
        self.assertEqual((ml["auc"], ml["acc"], ml["aucDiff"]), ([tries[0]["auc"], base[0]["auc"]], [tries[0]["acc"], base[0]["acc"]], tries[0]["diff"]), "舊欄位要和排行同一批數字")
        verdict = lambda m: "比較基準" if m.get("base") else "較差" if m["diff"][1] < 0 else "略高" if m["diff"][0] > 0 else "分不出高下"
        want = [[m["k"] + ("＊" if m["round"] >= 3 else ""), f3(m["auc"]), "～".join(map(f3, m["ci"])), "～".join(map(f3, m["diff"])) if "diff" in m else "－", verdict(m), f3(m["within"]), "～".join(map(f3, m["wdiff"])) if "wdiff" in m else "－", f3(m["brier"]), f"{m['acc']:.1f}%", f"{f3(m['hr'])}（{'～'.join(map(f3, m['hrci']))}）"] for m in ml["models"]]
        self.assertEqual(self.table("models"), want)
        want = [[g["k"], "有" if g["ci"][0] >= .01 else "極小" if g["ci"][0] > 0 else "看不出", g["parts"], f3(g["only"]), f3(g["drop"]), "～".join(map(f3, g["ci"])), f"{g['yrs']}／10"] for g in ml["groups"]]
        self.assertEqual(self.table("power"), want)
        self.assertEqual([r[1:] for r in self.table("bins")], [[f"{b[i]:.1f}%" for b in ml["bins"]] for i in (0, 1)])
        self.assertEqual(sum(b[2] for b in ml["bins"]), ml["n"])
        # 只有貝氏階層模型的差距不含 0，而且多重比較校正後含 0；變了，文章結論要改
        self.assertEqual([m["k"] for m in tries if m["diff"][0] > 0], ["貝氏階層模型"], "勝過簡單模型的做法變了，文章結論要改")
        adj = ml["hier"]["adj"]
        self.assertEqual(adj["tries"], len(tries), "校正時算進去的做法數要和排行相同")
        self.assertTrue(adj["ci"][0] < 0 < adj["ci"][1] and adj["brierCi"][0] > 0, "校正後的結果變了，文章結論要改")
        up, sharp = ([m["k"] for m in tries if f(m)] for f in (lambda m: m["wdiff"][0] > 0, lambda m: m["bdiff"][1] < 0))
        self.assertEqual(set(up) & set(sharp), {"貝氏階層模型"}, "同時贏兩項次要指標的做法變了，文章說法要改")
        for k in up + sharp:
            self.assertIn(f"「{k}」", self.section("predict").text)
        self.assertIn(f"{len(tries)} 種做法，排先後沒有一種明顯勝過兩個條件", self.section("predict").text)

    def test_borrowing_for_hrdwg_is_reported_with_its_limits(self):
        h, text = D["ml"]["hier"], self.section("cases").text
        two = lambda v: f"{v:.2f}"
        alone, borrowed, without = h["rows"]
        for r in h["rows"]:
            self.assertIn(r["k"] + two(r["or"]), text)
        for r in (borrowed, h["six"][1], *h["past"]):
            self.assertIn("～".join(map(two, r["ci"])), text)
        for v in (f"{h['n'][2]} 個論壇的 {h['n'][1]:,} 件", f"仍有 {h['false'][1]}% 判成有", f"是 {h['false'][0]}%", f"中位是 {h['median'][0]} 個"):
            self.assertIn(v, text)
        # 後來加做、主要是借來的、結論不變：三句話不能掉
        for v in ("看過前面全部結果之後才加做，不是獨立驗證", "答案主要是借來的", "自己的證據仍然不足"):
            self.assertIn(v, text)
        self.assertEqual(h["n"][0] + h["n"][1], D["notes"]["compared"])
        self.assertTrue(alone["ci"][0] <= 1.02 and borrowed["ci"][0] > 1 and without["ci"][0] > 1)

    def test_where_the_hierarchical_gain_comes_from(self):
        """拆解的說法跟著數字走：排序靠多加的條件、機率誤差靠分層；HRDWG 變差的結果也要寫出來。"""
        h, m = D["ml"]["hier"], next(r for r in D["ml"]["models"] if r["k"] == "貝氏階層模型")
        text = self.section("predict").text
        self.assertTrue(h["fixed"]["vsSimple"][0] > 0 and h["fixed"]["diff"][0] < 0 and h["fixed"]["brierDiff"][1] < 0)
        self.assertTrue(h["noSlope"]["hrDiff"][1] < 0 and h["noSlope"]["hr"] > m["hr"])
        for v in ("排序的提升多半在加條件時就出現", "機率誤差變小主要來自前一層", f"不加這一層是 {h['noSlope']['hr']:.3f}，加了是 {m['hr']:.3f}", "沒有做多重比較校正"):
            self.assertIn(v, text)
        # 對「沒有明顯勝過」不利的兩個結果，也要寫在頁面上
        j = h["adj"]
        self.assertTrue(j["ci"][0] < 0 < j["fineCi"][0] < 0.001 and 0 < j["splitCi"][0] < 0.001)
        self.assertIn(f"共 {j['splitTries']} 種一起校正，排序仍略高於簡單模型（差距 {j['splitCi'][0]}～{j['splitCi'][1]:.3f}）", text)
        self.assertIn(f"校正後的差距是 {j['fineCi'][0]}～{j['fineCi'][1]:.3f}，剛好不含 0", self.section("method").text)

    def test_methods_tried_and_not_tried_do_not_overlap(self):
        done, todo = ([r[0] for r in self.table(k)] for k in ("done", "untried"))
        self.assertGreaterEqual(min(len(done), len(todo)), 10)
        self.assertEqual(set(done) & set(todo), set())
        self.assertTrue([x for x in done if "貝氏階層模型" in x])
        self.assertFalse([x for x in todo if "階層模型" in x])
        for w in ("XGBoost", "SHAP", "工具變數"):
            self.assertFalse([x for x in done if w in x], w)

    def test_pairs_follow_the_current_site_data(self):
        """雙邊文件（兩方的協議與備忘錄，不含會談）的組數與互相聯署件數，用網站現在的三個資料檔重算。"""
        cases, feed, mou = (json.loads((ROOT / f"src/data/{f}.json").read_text(encoding="utf-8")) for f in ("apec-cases", "feed-events", "apec-mou"))
        name = {e: i for i, e in enumerate(cases["en"])}
        docs = [{p["r"], p["s"]} for p in mou["pacts"]] + [set(v["a"]) for v in feed["events"] if v["k"] == 1 and len(v["a"]) == 2]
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
        v, before = D["pairs"]["versions"], D["pairs"]["before"]
        self.assertLessEqual(abs(len(yes) - v[0]["groups"]), 8, "收錄的組數變多，檢定表要重算")
        self.assertEqual([x["k"] for x in v], ["全部文件", "不含社會保險協定", "只看社會保險協定"])
        for s in (f"仍有差別（p={v[0]['both']:g}）", f"就不明顯了（p={v[1]['both']:g}）", f"看不出來（p={v[2]['strata']:g}）", f"只收錄到 {before['groups']} 組，兩邊都校正後 p={before['both']:g}"):
            self.assertIn(s, self.section("pairs").text)
        self.assertTrue(v[0]["both"] < 0.05 < v[1]["both"] and v[2]["strata"] > 0.05 > v[1]["strata"], "檢定結果變了，頁面的說法要改")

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
                for s in [c["p"], c["q"], *c["why"]] + ([] if same else [f"第一份判定：{GRADES[c['g'][0]]}", f"第二份判定：{GRADES[c['g'][1]]}"]) + (["重判過，原本是" + "和".join(f"「{GRADES[g]}」" for g in dict.fromkeys(c["was"]))] if "was" in c else []):
                    self.assertIn(s, li.text)
        tally = {n.attrs["data-count"]: int(n.text) for n in self.main.find(lambda n: "data-count" in n.attrs)}
        self.assertEqual(tally, Counter(k for k, _ in found.values()))
        width = {a.attrs["href"][3:]: float(re.search(r"width:([\d.]+)%", a.find(lambda n: n.tag == "u")[0].attrs["style"])[1]) for a in self.section("follow").find(lambda n: n.tag == "a" and n.cls("hb"))}
        for k, n in tally.items():
            self.assertAlmostEqual(width[k], 100 * n / len(ITEMS), places=3, msg="長條滿格要等於 36 項")

    def outside_follow(self):
        """承諾清單以外的文字：只留每一節的文字，不含英文摘要。"""
        en = self.main.find(lambda n: n.attrs.get("id") == "english")[0].text
        return [self.section(k).text.replace(en, " ") for k in ("top", "design", "cases", "predict", "pairs", "papers", "tried", "meaning", "limits", "method")]

    def test_every_multiple_comes_from_the_data_file(self):
        nums = set()
        def walk(v):
            if isinstance(v, dict): [walk(x) for x in v.values()]
            elif isinstance(v, list): [walk(x) for x in v]
            elif isinstance(v, (int, float)): nums.add(float(v))
        walk(D["model"])
        walk(D["policy"]["trend"])
        walk(D["ml"]["hier"])
        found = [float(x) for x in re.findall(r"([\d.]+) 倍", " ".join(self.outside_follow()))]
        self.assertGreater(len(found), 8)
        self.assertEqual([x for x in found if x not in nums], [])

    def test_no_economy_is_singled_out(self):
        cases = json.loads((ROOT / "src/data/apec-cases.json").read_text(encoding="utf-8"))
        text = " ".join(self.outside_follow())
        self.assertEqual([z for z in cases["e"] if z in text], [])
        self.assertEqual({z for z in cases["e"] if z in self.section("follow").text}, {"中華臺北"})

    def test_only_expected_english_words(self):
        self.assertEqual(set(re.findall(r"[A-Za-z]+", " ".join(self.outside_follow()))) - LATIN, set())

    def test_words_not_used_are_absent(self):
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
