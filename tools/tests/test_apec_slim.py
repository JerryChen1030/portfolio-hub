"""會談頁精簡與議題與論壇圖：收合後每一筆仍到得了、三組現況加起來是全部、分組與論壇的件數不重複。

頁面程式用 tools/tests/apec_slim.mjs 的假 DOM 實際跑；件數由這裡從資料檔獨立重算。只要有 node 就能跑。
"""
import json
import re
import subprocess
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
LOAD = lambda f: json.loads((ROOT / "src/data" / f).read_text(encoding="utf-8"))
CASES, FEED, MOU = LOAD("apec-cases.json"), LOAD("feed-events.json"), LOAD("apec-mou.json")
ROWS, ZH, EN, PACTS = CASES["c"], CASES["e"], CASES["en"], MOU["pacts"]
TODAY = datetime.now(timezone(timedelta(hours=8))).strftime("%Y-%m-%d")
LOW = ("副部長級", "司局級")


def state(p):
    """備忘錄卡片上的現況：期限過了又不會自動延長的「現行」不再寫現行。"""
    if p["st"] == "現行" and p.get("x") and p["x"] < TODAY[: len(p["x"])] and p.get("ar") != 1:
        return "期限已過，現況待查"
    return p["st"] + ("（依官方頁）" if p["st"] == "運作中" else "")


def group(s):
    return 0 if s.startswith(("現行", "運作中")) else 1 if s == "現況未載明" else 2


def numbers(chips):
    """三個鈕上的件數：[現行, 運作中, 現況未載明, 其他]。"""
    on = re.fullmatch(r"現行 (\d+)＋運作中（依官方頁）(\d+)", chips[0]["text"])
    na = re.fullmatch(r"現況未載明 (\d+)", chips[1]["text"])
    other = re.fullmatch(r"其他 (\d+)", chips[2]["text"])
    return [int(on[1]), int(on[2]), int(na[1]), int(other[1])]


class ApecSlim(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        r = subprocess.run(["node", str(ROOT / "tools/tests/apec_slim.mjs")], capture_output=True, encoding="utf-8", timeout=240)
        if r.returncode:
            raise AssertionError(r.stderr[-3000:])
        cls.seen = json.loads(r.stdout)

    def check_events(self, groups, wanted):
        """每一類先列 3 筆（不到 3 筆全列），按「再看」後全部出現；列出來的就是資料裡該有的那些。"""
        self.assertEqual(len(groups), 3)
        for k, g in enumerate(groups):
            want = [v for v in wanted if v["k"] == k]
            self.assertEqual(sorted(g["urls"]), sorted(v["u"] for v in want))
            self.assertEqual(g["shown"], min(3, len(want)))
            self.assertEqual(g["after"], len(want))
            self.assertEqual(g["more"], f"再看 {len(want) - 3} 筆" if len(want) > 3 else "")
            self.assertEqual(g["dates"], sorted(g["dates"], reverse=True))  # 先列的是最新的

    def test_every_event_is_still_reachable(self):
        since = [v for v in FEED["events"] if v["d"] >= "2016"]
        top = [v for v in since if not (v["k"] < 2 and v.get("lv") in LOW)]
        self.assertLess(len(top), len(since))
        self.check_events(self.seen["all"]["events"], top)
        self.check_events(self.seen["levels"], since)
        self.assertEqual([g["full"] for g in self.seen["all"]["events"]], [[], [], []])  # 沒選經濟體，不連專頁

    def test_a_picked_economy_links_to_its_full_list(self):
        for e, page in enumerate(self.seen["eco"]):
            with self.subTest(economy=ZH[e]):
                want = [v for v in FEED["events"] if v["d"] >= "2016" and EN[e] in v["a"] and not (v["k"] < 2 and v.get("lv") in LOW)]
                if not page["events"]:
                    self.assertEqual(want, [])
                    continue
                self.check_events(page["events"], want)
                for g in page["events"]:
                    self.assertEqual(len(g["full"]), 1)
                    self.assertRegex(g["full"][0], r"^/apec/economies/[a-z-]+/#talks$")

    def test_three_status_groups_add_up_to_the_total(self):
        pages = [(None, self.seen["all"]["memos"])] + [(EN[e], p["memos"]) for e, p in enumerate(self.seen["eco"])]
        for eco, m in pages:
            with self.subTest(economy=eco or "全部"):
                want = [state(p) for p in PACTS if eco is None or eco in (p["r"], p["s"])]
                on, run, na, other = numbers(m["chips"])
                self.assertEqual(on + run + na + other, len(want))
                self.assertEqual([on + run, na, other], [sum(group(s) == k for s in want) for k in range(3)])
                self.assertEqual(run, want.count("運作中（依官方頁）"))
                self.assertEqual([c["on"] for c in m["chips"]], ["true"] * 3)  # 預設三組都列
                self.assertEqual(sorted(m["states"]), sorted(want))
                self.assertEqual(m["after"], len(want))  # 按「再看」後每一份都在
                self.assertNotIn("現行", m["modes"])

    def test_each_group_alone_and_none(self):
        everything = sorted(u for urls in self.seen["all"]["memos"]["urls"] for u in urls)
        got = []
        for k, one in enumerate(self.seen["only"]):
            self.assertTrue(one["states"])
            self.assertEqual({group(s) for s in one["states"]}, {k})
            self.assertEqual([c["on"] for c in one["chips"]], ["true" if i == k else "false" for i in range(3)])
            self.assertEqual(sum(numbers(one["chips"])), len(PACTS))  # 沒勾的那組件數照樣看得到
            self.assertIn(f"另有 {len(PACTS) - len(one['states'])} 份的現況沒有勾選", one["head"])
            got += [u for urls in one["urls"] for u in urls]
        self.assertEqual(sorted(got), everything)  # 三組合起來就是全部
        self.assertEqual(sum(len(x["states"]) for x in self.seen["only"]), len(PACTS))
        self.assertEqual(self.seen["none"]["cards"], 0)
        self.assertIn("勾選的現況裡沒有", self.seen["none"]["text"])

    def test_swipe_hint_only_when_it_overflows(self):
        self.assertEqual([h["hidden"] for h in self.seen["hint"]], [True, False, True, True])
        self.assertIn("可左右滑動", self.seen["hint"][1]["text"])

    def test_forum_nodes_count_each_case_once(self):
        recent = [r for r in ROWS if r[0] >= 2022 and r[8]]
        column = lambda r: r[9] - 1 if r[1] == 0 else r[1] + 3 if r[1] < 10 else 13
        nodes = self.seen["nodes"]
        self.assertEqual(len(nodes), 10 + 14)
        for i, node in enumerate(nodes[:10]):  # 議題節點本來就不重複
            n = sum(i + 1 in r[8] for r in recent)
            self.assertEqual(node["tip"], f"議題{i + 1}：{n} 件")
        more = 0
        for j, node in enumerate(nodes[10:]):
            q = [r for r in recent if column(r) == j]
            unique, links = len({r[14] for r in q}), sum(len(r[8]) for r in q)
            with self.subTest(node=node["tip"]):
                shown = f"：{unique} 件" + (f"（不重複；連線合計 {links} 件）" if links > unique else "")
                self.assertTrue(node["tip"].endswith(shown), shown)
                self.assertTrue(node["side"].endswith(f"：{unique} 件"), node["side"])
                self.assertEqual(node["sum"], links)
            more += links > unique
        self.assertGreater(more, 0)


if __name__ == "__main__":
    unittest.main()
