"""21 個經濟體專頁：筆數從資料檔獨立重算、往來對象和關係圖逐一比對、建置出來的 HTML 逐頁檢查。

前兩組只要有 node 就能跑。HTML 那一組讀 dist/，要先 npm run build；沒有 dist/ 時略過。
"""
import json
import re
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
STATES = ["未獲原則核定", "已獲原則核定", "執行中", "已完成", "已撤案", "核定後撤銷", "狀態未載明"]


def mine(e):
    return [r for r in ROWS if r[0] >= 2022 and (e in r[5] or e in r[6])]


def shares(proposer, cosigner):
    """合作對象：所有論壇列有聯署方的案。回傳 分子、分母、HRDWG 分子、HRDWG 分母。"""
    q = [r for r in ROWS if r[0] >= 2022 and r[6] and proposer in r[5]]
    y = [r for r in q if cosigner in r[6]]
    return len(y), len(q), sum(r[1] == 0 for r in y), sum(r[1] == 0 for r in q)


def by_year(rows):
    return sorted(rows, key=lambda r: (-r[0], r[1] != 0))


def listed(e):
    """專頁案件區由上到下：全部提案，再來聯署的前 20 件。"""
    rows = by_year(mine(e))
    return [r for r in rows if e in r[5]], [r for r in rows if e in r[6]][:20]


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
                proposed, cosigned = listed(e)
                self.assertEqual(page["cases"], [url(r) for r in proposed + cosigned])
                events = [v for v in FEED["events"] if EN[e] in v["a"]]
                self.assertEqual(page["kinds"], [sum(v["k"] == k for v in events) for k in range(3)])
                self.assertEqual(sorted(page["events"]), sorted(v["u"] for v in events))
                self.assertEqual(page["pacts"], sum(EN[e] in (p["r"], p["s"]) for p in MOU["pacts"]))
                for key, get in (("gave", lambda k: shares(k, e)), ("got", lambda k: shares(e, k))):
                    want = sorted(([k, *get(k)] for k in range(21) if k != e and get(k)[0]), key=lambda x: (-x[1], x[0]))
                    self.assertEqual(page[key], want, key)
                self.assertEqual(page["own"], [shares(e, e)[1], shares(e, e)[3]])

    def test_lists_beside_the_ring_chart(self):
        """圓環圖旁的清單：分子、分母只看 HRDWG 列有聯署方的案，各列前 5 名。空清單的文字不在這裡驗。"""
        for y in (2022, 2017, 2006):
            pool = [r for r in ROWS if r[0] >= y and r[1] == 0 and r[6]]
            of = [sum(a in r[5] for r in pool) for a in range(21)]
            n = lambda a, b: sum(a in r[5] and b in r[6] for r in pool)
            for e in range(21):
                with self.subTest(economy=ZH[e], since=y):
                    gave, got = self.seen["rings"][str(y)][e]
                    self.assertEqual((gave["head"], got["head"]), (f"{ZH[e]}聯署過誰的案", f"誰聯署過{ZH[e]}的案"))
                    for box, num, den in ((gave, lambda k: n(k, e), lambda k: of[k]), (got, lambda k: n(e, k), lambda k: of[e])):
                        top = sorted((k for k in range(21) if k != e and num(k)), key=lambda k: -num(k))[:5]
                        self.assertEqual(box["rows"], [[ZH[k], f"{num(k)}／{den(k)} 案"] for k in top])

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
                shown = page.find(lambda n: "data-tally" in n.attrs)
                self.assertNotIn("0", [n.text for n in shown])  # 沒有筆數的寫「未收錄」
                tally = {n.attrs["data-tally"]: 0 if n.text == "未收錄" else int(n.text) for n in shown}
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
                    self.assertEqual(rows, [(ZH[k], f"{n}／{of} 件（HRDWG {hn}／{hof}）") for k, n, of, hn, hof in want[key]], key)
                blocks = page.find(lambda n: "data-partner" in n.attrs)
                self.assertEqual([b.attrs["data-partner"] for b in blocks], [p["name"] for p in want["partners"]])
                for b, p in zip(blocks, want["partners"]):
                    self.assertEqual([self.https(n)[0] for n in self.items(b, "doc")], p["urls"])

    def one(self, node, pred):
        found = node.find(pred)
        self.assertEqual(len(found), 1)
        return found[0]

    def test_proposal_and_cosign_numbers(self):
        for e, page in enumerate(self.pages):
            with self.subTest(economy=ZH[e]):
                p = [r for r in ROWS if r[0] >= 2022 and e in r[5]]
                c = [r for r in ROWS if r[0] >= 2022 and e in r[6]]
                h = lambda q: sum(r[1] == 0 for r in q)
                line = self.one(page, lambda n: "data-counts" in n.attrs).text
                self.assertEqual(line, f"提案 {len(p)} 件（其中 HRDWG {h(p)} 件）；聯署 {len(c)} 件（其中 HRDWG {h(c)} 件）")
                self.assertEqual(self.one(page, lambda n: "data-total" in n.attrs).text, str(len(mine(e))))

    def test_each_case_says_what_the_data_says(self):
        """案名、連結、放在提案還是聯署那一段、年份、論壇、狀態、提案方與聯署方名單。"""
        names = lambda ids: "、".join(ZH[k] for k in ids)
        for e, page in enumerate(self.pages):
            if not mine(e):
                continue
            for key, label, rows in zip("pc", ("提案", "聯署"), listed(e)):
                with self.subTest(economy=ZH[e], part=label):
                    block = self.one(page, lambda n: n.attrs.get("data-cases") == key)
                    count = sum(e in r[5 if key == "p" else 6] for r in mine(e))
                    self.assertEqual(self.one(block, lambda n: n.tag == "h3").text, f"{ZH[e]}{label}的案件（{count} 件）")
                    got = []
                    for li in self.items(block, "case"):
                        got.append((self.https(li)[0], *[p.text for p in li.find(lambda n: n.tag == "p")]))
                    want = []
                    for r in rows:
                        with_ = "" if key == "c" else (f"聯署方：{names(r[6])}" if r[6] else "未列聯署方")
                        want.append((url(r), r[4], r[3], f"{r[0]}・{CASES['f'][r[1]][0]}・{STATES[r[7]]}",
                                     "・".join(x for x in (f"提案方：{names(r[5]) or '未載明'}", with_, "來源：官方") if x)))
                    self.assertEqual(got, want)

    def test_gap_note_is_the_data_text(self):
        for e, page in enumerate(self.pages):
            gap = FEED["gaps"].get(EN[e])
            want = re.sub(r"另見下方(「[^」]*」)?", "另見下方「政府間勞務備忘錄」", gap) if gap else "尚未另外記錄。"
            self.assertEqual(self.one(page, lambda n: "data-gap" in n.attrs).text, "已知缺口：" + want, ZH[e])

    def test_event_text_and_partner_totals(self):
        for e, page in enumerate(self.pages):
            with self.subTest(economy=ZH[e]):
                by_url = {}
                for v in FEED["events"]:
                    if EN[e] in v["a"]:
                        by_url.setdefault(v["u"], []).append([KINDS[v["k"]], v["d"].replace("-", "/"), v["t"], v["s"]])
                got = {}
                for li in self.items(self.section(e, "talks"), "event"):
                    head = li.find(lambda n: n.tag == "span")
                    body = li.find(lambda n: n.tag == "p")
                    got.setdefault(self.https(li)[0], []).append([head[0].text, head[1].text, body[1].text, body[2].text])
                self.assertEqual({u: sorted(x) for u, x in got.items()}, {u: sorted(x) for u, x in by_url.items()})
                for b in page.find(lambda n: "data-partner" in n.attrs):
                    summary = b.find(lambda n: n.tag == "summary")[0].find(lambda n: n.cls("sub"))[0].text.strip()
                    self.assertEqual(summary, f"{len(self.items(b, 'doc'))} 筆", b.attrs["data-partner"])

    def test_memo_status_summary_matches_the_cards(self):
        for e, want in enumerate(self.seen["pages"]):
            if not want["pacts"]:
                continue
            with self.subTest(economy=ZH[e]):
                mou = self.section(e, "mou")
                cards = mou.find(lambda n: n.tag == "li" and n.cls("mou"))
                states = [c.find(lambda n: n.tag == "span" and n.cls("st"))[0].text for c in cards]
                line = self.one(mou, lambda n: "data-mou-summary" in n.attrs).text
                pairs = [x.rsplit(" ", 1) for x in line.removeprefix("現況：").removesuffix("。").split("；")]
                self.assertEqual({s: int(n) for s, n in pairs}, {s: states.count(s) for s in states})
                # 篩選鈕的序號和卡片上的 data-s 對得起來
                for card, s in zip(cards, states):
                    self.assertEqual(pairs[int(card.attrs["data-s"])][0], s)
                over = [bool(re.match(r"已失效|已屆滿", s)) for s in states]
                self.assertEqual(over, sorted(over))  # 已失效的排最後
                self.assertEqual(bool(mou.find(lambda n: n.attrs.get("id") == "mou-rest")), len(cards) > 10)

    def test_the_fixed_wording_is_the_same_for_every_economy(self):
        """名稱和數字換掉之後，各區的標題和說明 21 頁必須一字不差：不能只替某個經濟體多寫或少寫一句。"""
        seen = set()
        for e, page in enumerate(self.pages):
            text = []
            for n in page.find(lambda n: n.tag == "section"):
                intro = [p for p in n.kids if isinstance(p, Node) and p.tag == "p" and p.cls("sub")]
                text += [x.text for x in n.find(lambda x: x.tag == "h2") + intro]
            seen.add(tuple(re.sub(r"\d+", "0", t.replace(ZH[e], "○")) for t in text))
        self.assertEqual(len(seen), 1, seen)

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
                for n in self.pages[e].find(lambda n: "data-none" in n.attrs):
                    self.assertEqual(n.text, self.seen["none"])
                empty = lambda node: bool(node.find(lambda n: "data-empty" in n.attrs))
                self.assertEqual(empty(self.section(e, "cases")), not want["total"])
                self.assertEqual(empty(self.section(e, "talks")), not sum(want["kinds"]))
                self.assertEqual(empty(self.section(e, "mou")), not want["pacts"])
                self.assertEqual(empty(self.section(e, "with")), not want["partners"])
                lists = {n.attrs["data-list"]: n for n in self.pages[e].find(lambda n: "data-list" in n.attrs)}
                for key in ("gave", "got"):
                    self.assertEqual(bool(lists[key].find(lambda n: "data-none" in n.attrs)), not want[key])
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
