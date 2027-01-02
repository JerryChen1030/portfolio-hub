import re
import sys
import unittest
from pathlib import Path

T = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(T))
from check_added_lines import findings  # noqa: E402
from check_feed import WORKNOTE  # noqa: E402


class AddedLines(unittest.TestCase):
    def test_clean_article(self):
        self.assertEqual(findings('+++ b/x\n+  "url": "https://a.gov.tw/tmp/02-2380-1234/x",\n+  "summary": "2026-12-10 共 1,500 人"\n-a@b.tw\n a@b.tw'), [])

    def test_each_rule_blocks(self):
        for text, name in (("聯絡 a@b.gov.tw", "email"), ("電話：02-2380-1234", "phone"), ("sk-" + "a1" * 10, "secret"),
                           ("A123456789", "national_id"), ("C:/AI/state", "local_path")):
            self.assertEqual(findings("+" + text), [name], text)

    def test_secret_inside_a_url_still_blocks(self):
        self.assertEqual(findings("+https://x.tw/?k=ghp_" + "a1" * 10), ["secret"])

    def test_gate_paths_match_the_path_guard(self):
        ok = re.compile(re.search(r"^OK='(.*)'$", (T / "article_gate.sh").read_text(encoding="utf-8"), re.M)[1])
        for p in ("src/data/entries.json", "src/data/edition.json", "src/content/note/a.md", "content/inbox/drafts/a.md"):
            self.assertTrue(ok.match(p), p)
        for p in ("src/data/feed-vm.json", "src/data/taxonomy.ts", "src/content/note/a/b.md", ".github/workflows/x.yml", "tools/check_feed.py", "content/inbox/drafts/a.md.sh"):
            self.assertFalse(ok.match(p), p)


class NewsWording(unittest.TestCase):
    def test_ordinary_news_is_not_a_working_note(self):
        for s in ("實際調幅仍待勞動部核定公告", "工會指控資方違法解僱", "外界評價兩極", "以主管機關公告為準", "部長強調技能的重要性", "資料庫收錄三千筆職缺", "夜市是觀光亮點", "此則公告自1月起生效"):
            self.assertIsNone(WORKNOTE.search(s), s)

    def test_internal_wording_still_blocks(self):
        for s in ("待補", "本署業務", "日期未載", "優先級 P1", "擁有者裁決", "建議我國參考", "據標題推測", "收錄日", "此則的看點不在名額，而在承辦方式", "這則公告的重點"):
            self.assertIsNotNone(WORKNOTE.search(s), s)


if __name__ == "__main__":
    unittest.main()
