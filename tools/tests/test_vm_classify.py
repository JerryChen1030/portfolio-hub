"""Tests for tools/vm_classify.py and import_vm_brief --auto (W-0430)."""
import datetime as dt
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import import_vm_brief  # noqa: E402
import vm_classify  # noqa: E402

LONG = "說明各地執行情形、適用對象與後續工作，並列出主管機關公布的時程與聯繫窗口資訊，相關文件已放在主管機關網站供各界參考。"


def it(title, source="中央社", line="sentiment", summary=LONG):
    return {"title": title, "source_name": source, "line": line, "summary": summary}


class ClassifyTest(unittest.TestCase):
    def got(self, *a, **k):
        c, why = vm_classify.classify(it(*a, **k))
        return (c["line"], c["region"], c["tags"], c["doc_type"]) if c else why

    def test_clear_items(self):
        self.assertEqual(self.got("某縣工地倒塌 勞檢處勒令停工"), ("tw", None, ["職業安全衛生"], "新聞"))
        self.assertEqual(self.got("某國擴大社會保障", "國際勞工組織", "cross"), ("intl", None, ["社會保障"], "新聞"))
        self.assertEqual(self.got("首爾市通過身障就業條例", "韓國Ablenews", "wda"), ("gov", "韓國", ["身心障礙就業"], "法規"))

    def test_no_topic_or_person_is_held(self):
        """Owner, 2026-12-22: public news is summarised as it is."""
        for title in ("立委要求放寬移工規定", "網友批移工政策", "50歲男子工地墜落 勒令停工"):
            self.assertEqual(self.got(title)[0], "tw", title)

    def test_a_name_that_holds_a_country_is_at_home(self):
        for title in ("韓國瑜主持協商 最低工資法修正案過關", "中國醫藥大學附醫護理師加班爭議"):
            self.assertEqual(self.got(title)[:2], ("tw", None), title)
        self.assertEqual(self.got("韓國調升最低工資")[:2], ("gov", "韓國"))

    def test_unsure_items_are_held(self):
        self.assertEqual(self.got("越南籍移工在臺灣受傷"), "分不出是國內還是外國")
        self.assertEqual(self.got("某項會議下週舉行", "未知媒體", "cross"), "分不出主題線")
        self.assertEqual(self.got("某項會議下週舉行"), "沒有對應的標籤")

    def test_every_value_is_in_the_site_taxonomy(self):
        ts = (Path(__file__).resolve().parents[2] / "src/data/taxonomy.ts").read_text(encoding="utf-8")
        for value in [t for t, _ in vm_classify.TAGS] + [r for _, r in vm_classify.COUNTRY] + ["法規", "統計數據", "新聞"]:
            self.assertIn(f"'{value}'", ts)


class AutoImportTest(unittest.TestCase):
    def run_one(self, verdict, title, auto):
        with tempfile.TemporaryDirectory() as t:
            d = Path(t) / "2026-12-15"
            d.mkdir()
            (d / "gate_report.json").write_text('{"overall": "PASS"}', encoding="utf-8")
            i = dict(it(title, summary="【中央社 12月14日】" + LONG), id="2026-12-15#0", url="https://example.org/n/0")
            faith = {"details": [{"idx": 0, "verdict": verdict, "kept": verdict == "符合"}]}
            (d / "selection.json").write_text(json.dumps({"selected": [i], "faith": faith}), encoding="utf-8")
            return import_vm_brief.build(Path(t), {}, [], dt.date(2026, 12, 16), auto=vm_classify.classify if auto else None)

    def test_the_day_of_publication_or_the_day_of_the_brief(self):
        for text, want in (("【中央社 12月9日】某事", ("2026-12-09", True)), ("公視新聞於2026-11-03報導，某事", ("2026-11-03", True)), ("12月10日，兩個機構簽約", ("2026-12-11", False)),
                           ("勞動部預定2026-12-20公布名單，某事", ("2026-12-11", False)), ("某部將於2026-12-20發布報告", ("2026-12-11", False)),
                           ("原定2026-12-01公布的報告延後", ("2026-12-11", False)), ("某局擬2026-12-20公布", ("2026-12-11", False)), ("【勞動部預定12月10日】某事", ("2026-12-11", False))):
            self.assertEqual(import_vm_brief.article_date(text, "2026-12-11"), want)

    def test_auto_takes_only_checked_and_clear_items(self):
        clear = "某縣工地倒塌 勞檢處勒令停工"
        self.assertEqual(len(self.run_one("符合", clear, True)[0]), 1)
        self.assertEqual(self.run_one("符合", clear, False)[0], [])
        self.assertEqual(self.run_one("部分不符", clear, True)[0], [])
        self.assertEqual(len(self.run_one("符合", "立委要求放寬移工規定", True)[0]), 1)
        out, _, held = self.run_one("符合", "越南籍移工在臺灣受傷", True)
        self.assertEqual((out, held[0]["why"]), ([], "分不出是國內還是外國"))


if __name__ == "__main__":
    unittest.main()
