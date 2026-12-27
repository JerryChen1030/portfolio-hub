"""十個 APEC 議題專頁：頁面都在、件數從資料檔獨立重算、政策指引只用首頁那一份、其他頁連得到。

讀 dist/，要先 npm run build；沒有 dist/ 時略過。
"""
import json
import unittest
from pathlib import Path

from test_apec_economy import Tree

ROOT = Path(__file__).resolve().parents[2]
LOAD = lambda f: json.loads((ROOT / "src/data" / f).read_text(encoding="utf-8"))
CASES, HRDWG, MAP = LOAD("apec-cases.json"), LOAD("apec-hrdwg.json"), LOAD("apec-topic-tasks.json")
ROWS, ZH, EN, FORUMS = CASES["c"], CASES["e"], CASES["en"], CASES["f"]
DIST = ROOT / "dist/apec"
# 議題順序與名稱（apec-cases.ts 的 ISSUES，資料檔的議題欄就是這個順序的 1～10）
TOPICS = [
    ("ai-digital-skills", "AI 與數位技能"), ("green-skills", "綠色技能"), ("vocational-training-recognition", "職訓與技能認可"),
    ("schools-higher-education", "學校與高等教育"), ("youth", "青年"), ("women", "婦女"), ("persons-with-disabilities", "身心障礙者"),
    ("ageing-care", "高齡與照顧"), ("sme-entrepreneurship", "中小企業與創業"), ("labour-protection-employment-services", "勞動保障與就業服務"),
]
STATES = ["未獲原則核定", "已獲原則核定", "執行中", "已完成", "已撤案", "核定後撤銷", "狀態未載明"]
NONE = "沒有收錄，不代表沒有發生。"


def of(i):
    return [r for r in ROWS if r[0] >= 2022 and i + 1 in r[8]]


def url(r):
    kind = "Proposals" if r[14][0] == "p" else "Concept%20Notes"
    return f"https://pdb.apec.org/Lists/{kind}/DispForm.aspx?ID={int(r[14][1:])}"


def read(path):
    return Tree((DIST / path / "index.html").read_text(encoding="utf-8")).root


def one(node, pred):
    found = node.find(pred)
    assert len(found) == 1, len(found)
    return found[0]


def links(node):
    return [a.attrs.get("href", "") for a in node.find(lambda n: n.tag == "a")]


def section(page, name):
    return one(page, lambda n: n.tag == "section" and n.attrs.get("id") == name)


def table(node):
    """[(列名, 件數, 連結)]"""
    out = []
    for tr in one(node, lambda n: n.tag == "tbody").find(lambda n: n.tag == "tr"):
        head, cell = one(tr, lambda n: n.tag == "th"), one(tr, lambda n: n.tag == "td")
        out.append((head.text, int(cell.text), (links(cell) or [""])[0]))
    return out


@unittest.skipUnless((DIST / "topics/youth/index.html").exists(), "還沒 npm run build，沒有 dist/ 可檢查")
class ApecTopicPages(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pages = [read(f"topics/{slug}") for slug, _ in TOPICS]

    def test_exactly_ten_pages_with_the_same_sections(self):
        self.assertEqual(sorted(p.name for p in (DIST / "topics").iterdir() if p.is_dir()), sorted(s for s, _ in TOPICS))
        sitemap = (ROOT / "dist/sitemap.xml").read_text(encoding="utf-8")
        for (slug, name), page in zip(TOPICS, self.pages):
            with self.subTest(topic=name):
                self.assertIn(f"/apec/topics/{slug}/</loc>", sitemap)
                self.assertEqual(one(page, lambda n: n.tag == "h1").text, name)
                self.assertEqual([n.text for n in page.find(lambda n: n.tag == "h2")], ["領袖與部長政策指引", "哪些分組與論壇在做", "常提案與常聯署的經濟體", "案件清單"])
                main = one(page, lambda n: n.attrs.get("id") == "main")  # 沒有 JavaScript 也讀得到
                self.assertEqual(main.find(lambda n: n.tag == "script" or "hidden" in n.attrs), [])
                self.assertEqual(one(page, lambda n: n.tag == "a" and n.attrs.get("aria-current") == "page" and n.attrs.get("href") == "/apec/projects/").text, "議題與案件")

    def test_totals_and_forum_table(self):
        for i, page in enumerate(self.pages):
            with self.subTest(topic=TOPICS[i][1]):
                q = of(i)
                self.assertEqual(int(one(page, lambda n: "data-total" in n.attrs).text), len(q))
                self.assertEqual(int(one(page, lambda n: "data-hrdwg" in n.attrs).text), sum(r[1] == 0 for r in q))
                nets, others = [table(t) for t in section(page, "forums").find(lambda n: n.tag == "table")]
                self.assertEqual([n for _, n, _ in nets], [sum(r[1] == 0 and r[9] == k for r in q) for k in (1, 2, 3, 4)])
                want = {f"{a} {full}": sum(r[1] == k for r in q) for k, (a, full) in enumerate(FORUMS) if k}
                self.assertEqual({label: n for label, n, _ in others}, {k: v for k, v in want.items() if v})
                self.assertEqual(sum(n for _, n, _ in nets + others), len(q))
                self.assertEqual([n for _, n, _ in others], sorted((n for _, n, _ in others), reverse=True))
                for k, (_, n, href) in enumerate(nets):
                    self.assertEqual(href, f"/apec/projects/?i={i + 1}&fo=n{k + 1}#cases" if n else "")
                index = {f"{a} {full}": k for k, (a, full) in enumerate(FORUMS)}
                for label, _, href in others:
                    self.assertEqual(href, f"/apec/projects/?i={i + 1}&fo=f{index[label]}#cases" if index[label] < 10 else "")

    def test_proposers_and_cosigners(self):
        for i, page in enumerate(self.pages):
            with self.subTest(topic=TOPICS[i][1]):
                self.assertIn("件數多寡不代表重視程度。", section(page, "who").text)
                for key, col in (("p", 5), ("c", 6)):
                    box = one(page, lambda n: n.attrs.get("data-list") == key)
                    got = [(li.find(lambda n: n.tag == "a")[0].text, li.find(lambda n: n.tag == "span")[0].text) for li in box.find(lambda n: n.tag == "li")]
                    count = [sum(e in r[col] for r in of(i)) for e in range(21)]
                    want = [(ZH[e], f"{count[e]} 件") for e in sorted(range(21), key=lambda e: (-count[e], e)) if count[e]]
                    self.assertEqual(got, want)

    def test_latest_twenty_cases_and_the_link_to_the_full_list(self):
        for i, page in enumerate(self.pages):
            with self.subTest(topic=TOPICS[i][1]):
                box = section(page, "cases")
                rows = sorted(of(i), key=lambda r: (-r[0], r[1] != 0))[:20]
                items = box.find(lambda n: n.attrs.get("data-item") == "case")
                self.assertEqual(len(items), min(20, len(of(i))))
                got = [(links(li)[0], li.find(lambda n: n.tag == "a")[0].text, li.find(lambda n: n.tag == "p")[2].text) for li in items]
                self.assertEqual(got, [(url(r), r[4], f"{r[0]}・{FORUMS[r[1]][0]}・{STATES[r[7]]}") for r in rows])
                for li in items:
                    self.assertTrue(li.text.endswith("來源：官方"))
                self.assertIn(f"/apec/projects/?i={i + 1}#cases", links(box))

    def test_guidance_is_only_what_the_home_page_has(self):
        self.assertEqual(list(MAP["topics"]), [s for s, _ in TOPICS])
        for i, page in enumerate(self.pages):
            with self.subTest(topic=TOPICS[i][1]):
                rules, box = MAP["topics"][TOPICS[i][0]], section(page, "guidance")
                want = []
                for x in rules:
                    t = one_task(x)
                    self.assertTrue(x["w"])
                    for w in x["w"]:
                        self.assertIn(w, t["t"] + t["s"])
                    want.append((t["u"], t["t"], t["s"]))
                items = box.find(lambda n: n.attrs.get("data-item") == "task")
                got = [(links(li)[0], li.find(lambda n: n.tag == "a")[0].text, li.find(lambda n: n.tag == "p")[2].text) for li in items]
                self.assertEqual(sorted(got), sorted(want))
                self.assertEqual(sorted(li.find(lambda n: n.tag == "p")[0].text.split("・", 2)[2] for li in items), sorted(x.get("pp", x["p"]) for x in rules))
                for li in items:
                    self.assertTrue(links(li)[0].startswith("https://www.apec.org/"))
                    self.assertTrue(li.text.endswith("來源：官方"))
                self.assertEqual([n.text for n in box.find(lambda n: "data-empty" in n.attrs)], [] if rules else [NONE])

    def test_other_pages_link_to_the_topics(self):
        projects, home = read("projects"), read("")
        for i, (slug, name) in enumerate(TOPICS):
            row = one(projects, lambda n: n.tag == "th" and bool(n.find(lambda b: b.tag == "button" and b.attrs.get("data-i") == str(i + 1) and b.attrs.get("data-f") == "")))
            self.assertEqual(links(row), [f"/apec/topics/{slug}/"], name)
            self.assertIn(f"/apec/topics/{slug}/", links(home), name)

    def test_economy_pages_list_their_topics(self):
        slugs = sorted(p.name for p in (DIST / "economies").iterdir() if p.is_dir())
        self.assertEqual(len(slugs), 21)
        for e in range(21):
            page = read(f"economies/{EN[e].lower().replace(',', '').replace(' ', '-')}")
            mine = [r for r in ROWS if r[0] >= 2022 and (e in r[5] or e in r[6])]
            count = [sum(k + 1 in r[8] for r in mine) for k in range(10)]
            with self.subTest(economy=ZH[e]):
                boxes = page.find(lambda n: "data-topics" in n.attrs)
                got = [(links(li)[0], li.text) for box in boxes for li in box.find(lambda n: n.tag == "li")]
                self.assertEqual(got, [(f"/apec/topics/{s}/", f"{name} {count[k]} 件") for k, (s, name) in enumerate(TOPICS) if count[k]])


def one_task(x):
    found = [t for t in HRDWG["tasks"] if all(t[k] == x[k] for k in ("d", "by", "t", "p"))]
    assert len(found) == 1, x
    return found[0]


if __name__ == "__main__":
    unittest.main()
