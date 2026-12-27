"""備忘錄資料：缺口說明與卡片寫的「沒有查到」，不能和資料矛盾。

gaps 第三欄是條件 [接收方, 派遣方, 項目, 欄位]，代表資料裡不該有的東西；* 是任何值。
欄位：空字串＝整份協議；e:起..迄＝這段期間的時間點；d:開頭＝寫到日的時間點；其他＝該欄有值。
"""
import copy
import json
import re
import unittest
from pathlib import Path

DATA = json.loads((Path(__file__).resolve().parents[2] / "src/data/apec-mou.json").read_text(encoding="utf-8"))
MISSING = re.compile("沒有查到|未查到|待查|只查到")


def hit(pact, field):
    dates = [e[0] for e in pact["e"]]
    if not field:
        return True
    if field.startswith("e:"):
        start, end = field[2:].split("..")
        return any(start <= d <= end for d in dates)
    if field.startswith("d:"):
        return any(d.startswith(field[2:]) and len(d) == 10 for d in dates)
    return bool(pact.get(field))


def conflicts(data):
    out = []
    for name, text, *rest in data["gaps"]:
        rules = rest[0] if rest else []
        if MISSING.search(text) and not rules:
            out.append(f"{name}：寫了沒有查到，卻沒有比對條件")
        for r, s, p, field in rules:
            for x in data["pacts"]:
                if r in ("*", x["r"]) and s in ("*", x["s"]) and p in ("*", x["p"]) and hit(x, field):
                    out.append(f"{name}：與 {x['r']}|{x['s']}|{x['p']} 的「{field or '整份'}」矛盾")
    for x in data["pacts"]:
        if x.get("ef") and re.search("生效日(都)?(未|沒有)查到", x["t"] + x.get("n", "")):
            out.append(f"{x['r']}|{x['s']}|{x['p']}：有生效日卻寫未查到")
    return out


class GapTest(unittest.TestCase):
    def test_gaps_match_data(self):
        self.assertEqual(conflicts(DATA), [])

    def test_names_are_known(self):
        """名稱打錯，條件就永遠不會命中。沒有收錄的國家只能用在「整份」條件。"""
        feed = json.loads((Path(__file__).resolve().parents[2] / "src/data/feed-events.json").read_text(encoding="utf-8"))
        known = {x[k] for x in DATA["pacts"] for k in "rs"} | set(feed["names"]) | set(DATA["names"]) | {"*"}
        known |= {a for e in feed["events"] for a in e["a"]}
        for name, _, *rest in DATA["gaps"]:
            for r, s, p, field in rest[0] if rest else []:
                self.assertIn(r, known, name)
                if field:
                    self.assertIn(s, known, name)
                    if r != "New Zealand":
                        self.assertTrue(any(r == x["r"] and s == x["s"] and p in ("*", x["p"]) for x in DATA["pacts"]), (name, r, s, p))

    def test_contradiction_is_caught(self):
        new = {"p": "測試", "t": "測試", "e": [["2020-01-01", "簽署", "https://example.org", "官方"]]}
        for r, s in (("Japan", "New Zealand"), ("Chinese Taipei", "Mongolia")):
            data = copy.deepcopy(DATA)
            data["pacts"].append({"r": r, "s": s, **new})
            self.assertEqual(len(conflicts(data)), 1, (r, s))
        data = copy.deepcopy(DATA)
        next(x for x in data["pacts"] if (x["r"], x["s"]) == ("Russia", "India"))["ef"] = "2026-12-01"
        self.assertEqual(len(conflicts(data)), 2)
        data = copy.deepcopy(DATA)
        data["gaps"].append(["測試", "沒有查到"])
        self.assertEqual(len(conflicts(data)), 1)


# 各國讀者都會看：不用單方立場或簡稱；機關名稱開頭要寫是哪一個經濟體的
BIASED = re.compile("來臺|訪臺|臺方|我方|我國|沙國|菲國|菲勞|越勞|印勞|健保|(?:^|[。；，、：（])(?:勞動部|行政院|立法院|外交部)")

# 官方文件的正式名稱含「中華臺北」時，把全名列在這裡並註明理由。目前沒有任何一份需要
OFFICIAL_TITLES: tuple[str, ...] = ()


def texts(value):
    if isinstance(value, str):
        return [] if value.startswith("https://") else [value]
    if isinstance(value, dict):
        value = list(value.values())
    return [t for x in value for t in texts(x)] if isinstance(value, list) else []


class WordingTest(unittest.TestCase):
    def test_neutral_wording(self):
        self.assertEqual([t for t in texts(DATA) if BIASED.search(t)], [])

    def test_body_text_says_taiwan(self):
        """內文講到臺灣就寫「臺灣」；參與方欄位與 gaps 的標籤照 APEC 官方名稱，不在檢查範圍。"""
        body = [g[1] for g in DATA["gaps"]] + texts(DATA["notes"])
        body += [t for p in DATA["pacts"] for k, v in p.items() if k not in ("r", "s") for t in texts(v)]
        for name in OFFICIAL_TITLES:
            body = [t.replace(name, "") for t in body]
        self.assertEqual([t for t in body if "中華臺北" in t], [])

    def test_biased_wording_is_caught(self):
        for t in ("印度勞工來臺工作", "簽署。勞動部說明", "行政院同意備查", "沒有健保資格"):
            self.assertTrue(BIASED.search(t), t)
        for t in ("臺灣勞動部說明", "由雇用勞動部協議", "泰國外交部新聞稿"):
            self.assertFalse(BIASED.search(t), t)


if __name__ == "__main__":
    unittest.main()
