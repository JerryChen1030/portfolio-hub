"""21 個經濟體專頁：筆數從資料檔獨立重算、往來對象和關係圖逐一比對、建置出來的 HTML 逐頁檢查。

前兩組只要有 node 就能跑。HTML 那一組讀 dist/，要先 npm run build；沒有 dist/ 時略過。
"""
import json
import subprocess
import unittest
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
LOAD = lambda f: json.loads((ROOT / "src/data" / f).read_text(encoding="utf-8"))
CASES, FEED, MOU = LOAD("apec-cases.json"), LOAD("feed-events.json"), LOAD("apec-mou.json")
ROWS, ZH, EN = CASES["c"], CASES["e"], CASES["en"]
DIST = ROOT / "dist/apec/economies"
KINDS = ["會談", "協議", "法規"]
HEADINGS = ["提案與聯署的案件", "合作對象", "會談、協議與法規", "政府間勞務備忘錄", "往來對象"]


def mine(e):
    return [r for r in ROWS if r[0] >= 2022 and (e in r[5] or e in r[6])]


def shares(proposer, cosigner):
    q = [r for r in ROWS if r[0] >= 2022 and r[1] == 0 and r[6] and proposer in r[5]]
    return sum(cosigner in r[6] for r in q), len(q)


def url(r):
    kind = "Proposals" if r[14][0] == "p" else "Concept%20Notes"
    return f"https://pdb.apec.org/Lists/{kind}/DispForm.aspx?ID={r[14][1:]}"


class Node:
    def __init__(self, tag, attrs, parent=None):
        self.tag, self.attrs, self.kids, self.parent = tag, dict(attrs), [], parent

    def walk(self):
        yield self
        for k in self.kids:
            if isinstance(k, Node):
                yield from k.walk()

    def find(self, pred):
        return [n for n in self.walk() if pred(n)]

    def cls(self, name):
        return name in (self.attrs.get("class") or "").split()

    @property
    def text(self):
        return "".join(k if isinstance(k, str) else k.text for k in self.kids)


class Tree(HTMLParser):
    VOID = {"meta", "link", "br", "input", "img", "hr"}

    def __init__(self, text):
        super().__init__()
        self.root = self.at = Node("root", [])
        self.feed(text)

    def handle_starttag(self, tag, attrs):
        n = Node(tag, attrs, self.at)
        self.at.kids.append(n)
        if tag not in self.VOID:
            self.at = n

    def handle_endtag(self, tag):
        n = self.at
        while n.parent and n.tag != tag:
            n = n.parent
        if n.parent:
            self.at = n.parent

    def handle_data(self, data):
        self.at.kids.append(data)


def run_node():
    r = subprocess.run(["node", str(ROOT / "tools/tests/apec_economy.mjs")], capture_output=True, encoding="utf-8", timeout=240)
    if r.returncode:
        raise AssertionError(r.stderr[-3000:])
    return json.loads(r.stdout)


class ApecEconomyContent(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.seen = run_node()

    def test_one_fixed_code_per_economy(self):
        slugs = self.seen["slugs"]
        self.assertEqual(list(slugs), EN)
        self.assertEqual(len(set(slugs.values())), 21)
        self.assertEqual((slugs["Chinese Taipei"], slugs["Hong Kong, China"]), ("chinese-taipei", "hong-kong-china"))
        for s in slugs.values():
            self.assertRegex(s, r"^[a-z]+(-[a-z]+)*$")

    def test_counts_match_the_data_files(self):
        for e, page in enumerate(self.seen["pages"]):
            with self.subTest(economy=ZH[e]):
                rows = mine(e)
                self.assertEqual(page["total"], len(rows))
                self.assertEqual(page["cases"], [url(r) for r in sorted(rows, key=lambda r: -r[0])[:20]])
                events = [v for v in FEED["events"] if EN[e] in v["a"]]
                self.assertEqual(page["kinds"], [sum(v["k"] == k for v in events) for k in range(3)])
                self.assertEqual(sorted(page["events"]), sorted(v["u"] for v in events))
                self.assertEqual(page["pacts"], sum(EN[e] in (p["r"], p["s"]) for p in MOU["pacts"]))
                for key, get in (("gave", lambda k: shares(k, e)), ("got", lambda k: shares(e, k))):
                    want = sorted(([k, *get(k)] for k in range(21) if k != e and get(k)[0]), key=lambda x: (-x[1], x[0]))
                    self.assertEqual(page[key], want, key)
                self.assertEqual(page["own"], shares(e, e)[1])

    def test_partners_equal_the_relation_chart(self):
        """關係圖算得出的每一組，專頁都要有，筆數和連結一樣；反過來也一樣。"""
        chart = {}
        for pair in self.seen["pairs"]:
            names, count = pair["head"].rsplit("：", 1)
            a, b = names.split("與")
            self.assertEqual(int(count.split()[0]), len(pair["urls"]), pair["head"])
            chart[frozenset((a, b))] = sorted(pair["urls"])
        self.assertGreater(len(chart), 100)
        differences = []
        for e, page in enumerate(self.seen["pages"]):
            want = {next(iter(k - {ZH[e]})): v for k, v in chart.items() if ZH[e] in k}
            got = {p["zh"]: sorted(p["urls"]) for p in page["partners"]}
            differences += [(ZH[e], n) for n in set(want) | set(got) if want.get(n) != got.get(n)]
        self.assertEqual(differences, [])


@unittest.skipUnless((DIST / "australia/index.html").exists(), "還沒 npm run build，沒有 dist/ 可檢查")
class ApecEconomyPages(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.seen = run_node()
        cls.raw = [(DIST / cls.seen["slugs"][n] / "index.html").read_text(encoding="utf-8") for n in EN]
        cls.pages = [Tree(t).root for t in cls.raw]

    def section(self, e, name):
        return self.pages[e].find(lambda n: n.tag == "section" and n.attrs.get("id") == name)[0]

    def items(self, node, kind):
        return node.find(lambda n: n.attrs.get("data-item") == kind)

    def https(self, node):
        return [n.attrs["href"] for n in node.find(lambda n: n.tag == "a") if n.attrs.get("href", "").startswith("https://")]

    def test_exactly_21_pages_under_300_kb(self):
        self.assertEqual(sorted(p.name for p in DIST.iterdir() if p.is_dir()), sorted(self.seen["slugs"].values()))
        for e, text in enumerate(self.raw):
            self.assertLessEqual(len(text.encode("utf-8")), 300_000, ZH[e])

    def test_same_sections_in_the_same_order(self):
        for e, page in enumerate(self.pages):
            self.assertEqual([n.text for n in page.find(lambda n: n.tag == "h2")], HEADINGS, ZH[e])
            self.assertEqual([n.text for n in page.find(lambda n: n.tag == "h1")], [ZH[e]])
            self.assertIn("沒有收錄，不代表沒有發生。", page.text)
            self.assertEqual(len(page.find(lambda n: n.tag == "nav" and n.cls("step"))[0].find(lambda n: n.tag == "a")), 3)

    def test_every_section_lists_what_the_data_has(self):
        for e, want in enumerate(self.seen["pages"]):
            with self.subTest(economy=ZH[e]):
                page = self.pages[e]
                tally = {n.attrs["data-tally"]: int(n.text) for n in page.find(lambda n: "data-tally" in n.attrs)}
                self.assertEqual(tally, {"案件": want["total"], **dict(zip(KINDS, want["kinds"])), "備忘錄": want["pacts"]})
                cases = self.items(self.section(e, "cases"), "case")
                self.assertEqual([self.https(n)[0] for n in cases], want["cases"])
                events = self.items(self.section(e, "talks"), "event")
                self.assertEqual([self.https(n)[0] for n in events], want["events"])
                self.assertEqual([sum(n.attrs["data-k"] == str(k) for n in events) for k in range(3)], want["kinds"])
                self.assertEqual(len(self.section(e, "mou").find(lambda n: n.tag == "li" and n.cls("mou"))), want["pacts"])
                lists = {n.attrs["data-list"]: n for n in page.find(lambda n: "data-list" in n.attrs)}
                for key in ("gave", "got"):
                    rows = [(li.find(lambda n: n.tag == "a")[0].text, li.find(lambda n: n.tag == "span")[0].text) for li in lists[key].find(lambda n: n.tag == "li")]
                    self.assertEqual(rows, [(ZH[k], f"{n}／{of} 件") for k, n, of in want[key]], key)
                blocks = page.find(lambda n: "data-partner" in n.attrs)
                self.assertEqual([b.attrs["data-partner"] for b in blocks], [p["name"] for p in want["partners"]])
                for b, p in zip(blocks, want["partners"]):
                    self.assertEqual([self.https(n)[0] for n in self.items(b, "doc")], p["urls"])

    def test_every_record_has_a_link_and_a_source_type(self):
        for e, page in enumerate(self.pages):
            for n in page.find(lambda n: "data-item" in n.attrs):
                self.assertTrue(self.https(n), (ZH[e], n.text[:60]))
                self.assertRegex(n.text, r"來源：\S+")
            for card in page.find(lambda n: n.tag == "li" and n.cls("mou")):
                steps = card.find(lambda n: n.tag == "ol")[0].find(lambda n: n.tag == "li")
                self.assertTrue(steps, (ZH[e], card.text[:60]))
                for li in steps:
                    self.assertTrue(self.https(li), (ZH[e], li.text))
                    self.assertTrue(li.find(lambda n: n.tag == "span" and n.cls("sub"))[0].text, (ZH[e], li.text))

    def test_empty_sections_stay_and_say_the_same_thing(self):
        for e, want in enumerate(self.seen["pages"]):
            with self.subTest(economy=ZH[e]):
                for n in self.pages[e].find(lambda n: "data-empty" in n.attrs or n.cls("none")):
                    self.assertEqual(n.text, self.seen["empty"])
                empty = lambda node: bool(node.find(lambda n: "data-empty" in n.attrs))
                self.assertEqual(empty(self.section(e, "cases")), not want["total"])
                self.assertEqual(empty(self.section(e, "talks")), not sum(want["kinds"]))
                self.assertEqual(empty(self.section(e, "mou")), not want["pacts"])
                self.assertEqual(empty(self.section(e, "with")), not want["partners"])
                lists = {n.attrs["data-list"]: n for n in self.pages[e].find(lambda n: "data-list" in n.attrs)}
                for key in ("gave", "got"):
                    self.assertEqual(empty(lists[key]), not want[key])
                if sum(want["kinds"]):  # 有事件但某一類是 0：篩那一類時顯示同一句
                    self.assertEqual(len(self.section(e, "talks").find(lambda n: n.cls("none"))), want["kinds"].count(0))

    def test_findable_and_linked(self):
        sitemap = (ROOT / "dist/sitemap.xml").read_text(encoding="utf-8")
        home = (ROOT / "dist/apec/index.html").read_text(encoding="utf-8")
        headers = (ROOT / "dist/_headers").read_text(encoding="utf-8")
        titles = set()
        for e, page in enumerate(self.pages):
            path = f"/apec/economies/{self.seen['slugs'][EN[e]]}/"
            self.assertIn(path + "</loc>", sitemap)
            self.assertIn(f'href="{path}"', home)
            title = page.find(lambda n: n.tag == "title")[0].text
            self.assertTrue(title.startswith(ZH[e]), title)
            titles.add(title)
            self.assertTrue(page.find(lambda n: n.tag == "meta" and n.attrs.get("name") == "description")[0].attrs["content"].startswith(ZH[e]))
            ld = json.loads(page.find(lambda n: n.attrs.get("type") == "application/ld+json")[0].text)
            self.assertTrue(ld["url"].endswith(path), ld["url"])
        self.assertEqual(len(titles), 21)
        self.assertLessEqual(max(map(len, headers.splitlines())), 2000)  # Cloudflare 一行的上限


if __name__ == "__main__":
    unittest.main()
