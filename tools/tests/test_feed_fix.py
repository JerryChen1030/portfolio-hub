"""Tests for the corrections that every importer applies last (W-0460-16)."""
import contextlib
import copy
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import auto_muse_feed  # noqa: E402
import feed_fix  # noqa: E402
import feed_text  # noqa: E402
import import_apec_pubs  # noqa: E402
import source_dates  # noqa: E402
from check_feed import norm_url  # noqa: E402

try:
    import openpyxl
except ImportError:         # the runner of the content check has no openpyxl; the xlsx importers are not used there either
    openpyxl = None

POVERTY = "https://www.ilo.org/resource/article/can-philippines-make-its-poverty-gains-last"
WRONG = "菲律賓貧困人口比例從二零二三年十五點五成下降至二零二五年九點七成。國際勞工組織指出要維持成果。"


def entry(**kw):
    return {"id": "wk-1", "kind": "news", "line": "gov", "tags": ["就業服務"], "doc_type": "新聞", "date": "2026-12-10",
            "source": "example.org", "title": "標題", "summary": "", "url": "https://example.org/a", **kw}


def rule(text, field="summary", **kw):
    return feed_text.tidy(entry(**{field: text, **kw}))[field]


class TextRules(unittest.TestCase):
    def test_numerals(self):
        self.assertEqual(rule("二零二五年訓練八百人", title="日本訓練"), "2025年訓練800人")
        self.assertEqual(rule("百分之二十的勞工受惠", title="日本會議"), "20%的勞工受惠")

    def test_names_that_hold_a_numeral_or_an_economy_stay(self):
        for s in ("台灣國際勞工協會與中國醫藥大學合作", "三方協商", "一對一指導"):
            self.assertEqual(rule(s, title="臺灣合作"), s)

    def test_point_of_view(self):
        self.assertEqual(rule("我國與越南簽署", title="越南簽署"), "臺灣與越南簽署")
        self.assertEqual(rule("MOU夥伴VDAB公布比利時職缺", "title"), "VDAB公布比利時職缺")
        self.assertNotIn("臺灣", rule("全球平均為5%，不能直接解讀成臺灣的情況。", title="國際勞工組織報告"))

    def test_a_second_run_changes_nothing(self):
        for s in ("我國二零二五年職安法修正，罰三十萬元", "中國與韓國簽署", "民國115年勞基法修正"):
            once = feed_text.tidy(entry(title="勞動部公告", summary=s, line="tw", url="https://udn.com/a"))
            self.assertEqual(feed_text.tidy(copy.deepcopy(once)), once)


class SummaryCheck(unittest.TestCase):
    def held(self, title, summary, **kw):
        return bool(feed_text.summary_problem(entry(title=title, summary=summary, **kw)))

    def test_repeats_the_title(self):
        self.assertTrue(self.held("臺南勞工局身障汽車美容訓練班學員結訓", "臺南勞工局辦理身障汽車美容訓練班，學員已結訓。"))
        self.assertTrue(self.held("勞保費率明年調升", "勞保費率明年調升。"))

    def test_new_facts_pass(self):
        self.assertFalse(self.held("臺南勞工局身障汽車美容訓練班學員結訓",
                                   "訓練為期4個月，由瑞復益智中心承辦，學員以消防局的火災勘查車實作，11月26日結訓。"))
        self.assertFalse(self.held("Heat at work", "本指引提供室內與戶外工作場所管理熱壓力的組織及技術措施。"))

    def test_tools_are_one_line_by_design(self):
        self.assertFalse(self.held("ripgrep", "快速搜尋。", kind="tool"))


class Apply(unittest.TestCase):
    def test_fix_date_and_held_summary(self):
        a = entry(id="wk-a", url="https://example.org/a/", summary="舊的摘要", region="日本")
        b = entry(id="wk-b", url="https://example.org/b", title="勞保費率明年調升", summary="勞保費率明年調升。")
        fixes = {norm_url(a["url"]): {"set": {"summary": "", "title": "新標題", "region": ""}}}
        dates = {norm_url(a["url"]): {"date": "2026-11-04", "via": "url"}, norm_url(b["url"]): {"kind": "captured", "via": "none"}}
        rows, rep = feed_fix.apply([a, b], fixes, dates)
        self.assertEqual((rows[0]["title"], rows[0]["summary"], rows[0]["date"]), ("新標題", "", "2026-11-04"))
        self.assertNotIn("region", rows[0])
        self.assertEqual((rows[1]["dateKind"], rows[1]["date"], rows[1]["summary"]), ("captured", "2026-12-10", ""))
        self.assertEqual([h["id"] for h in rep["held"]], ["wk-b"])
        self.assertEqual([r["url"] for r in rows], [a["url"], b["url"]])         # links are never touched

    def test_category_fix(self):
        a = entry(region="日本")
        fixes = {norm_url(a["url"]): {"set": {"line": "tw", "tags": ["社會保障"], "doc_type": "統計數據"}}}
        for _ in range(2):          # the second run is what the next import does to the file
            rows, _rep = feed_fix.apply([a], fixes, {})
        self.assertEqual((rows[0]["line"], rows[0]["tags"], rows[0]["doc_type"]), ("tw", ["社會保障"], "統計數據"))
        self.assertNotIn("region", rows[0])

    def test_unknown_field_is_an_error(self):
        with self.assertRaises(ValueError):
            feed_fix.apply([entry()], {norm_url("https://example.org/a"): {"set": {"url": "x"}}}, {})

    def test_files_in_the_repository_are_up_to_date(self):
        with contextlib.redirect_stdout(io.StringIO()) as out, contextlib.redirect_stderr(io.StringIO()), \
                mock.patch.object(sys.stdout, "reconfigure", create=True), mock.patch.object(sys.stderr, "reconfigure", create=True):
            code = feed_fix.main(["--check"])
        self.assertEqual(code, 0, "run: python -I tools/feed_fix.py\n" + out.getvalue())


class Importers(unittest.TestCase):
    """Each importer, run on input that still has the error, writes the corrected text."""

    def setUp(self):
        d = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)      # openpyxl keeps a read-only file open on Windows
        self.addCleanup(d.cleanup)
        self.dir = Path(d.name)
        quiet = contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO())
        for q in quiet:
            q.__enter__()
            self.addCleanup(q.__exit__, None, None, None)
        for s in (sys.stdout, sys.stderr):
            s.reconfigure = lambda **kw: None

    def out(self, module, name):
        p = self.dir / name
        for k, v in (("OUT", p), ("ROOT", self.dir)):
            m = mock.patch.object(module, k, v)
            m.start()
            self.addCleanup(m.stop)
        return p

    def good(self, path, url=POVERTY):
        e = next(e for e in json.loads(path.read_text(encoding="utf-8")) if e["url"] == url)
        self.assertIn("15.5%", e["summary"])
        self.assertNotIn("成下降", e["summary"])

    def sheet(self, name, tabs):
        wb = openpyxl.Workbook()
        wb.remove(wb.active)
        for tab, rows in tabs.items():
            ws = wb.create_sheet(tab)
            for r in rows:
                ws.append(r)
        wb.save(self.dir / name)
        return str(self.dir / name)

    @unittest.skipUnless(openpyxl, "openpyxl is not installed")
    def test_weekly_report(self):
        import import_weekly_report as m
        p = self.out(m, "feed-weekly.json")
        head = ["日期", "標題", "摘要", "發布機構", "文件類型", "主題領域", "地區／組織", "網址"]
        m.main(self.sheet("w.xlsx", {"動態": [head, ["2026-11-26", "菲律賓貧困改善的可持續性", WRONG, "ILO", "新聞報導", "就業服務與勞動市場", "ILO", POVERTY]], "報告": [head]}))
        self.good(p)

    @unittest.skipUnless(openpyxl, "openpyxl is not installed")
    def test_research(self):
        import import_research as m
        p = self.out(m, "feed-research.json")
        stars = self.sheet("s.xlsx", {"全部清單": [["分類", "完整名稱 (owner/repo)", "最後更新"]]})
        papers = self.sheet("a.xlsx", {"全部清單": [["分類", "完整編號 (arXiv)", "公告日期", "論文", "官方標題 (Title)", "論文簡介（依摘要整理）", "主分類", "作者"],
                                                    ["Memory & RAG", "2609.23315", "2026-09-22", "圖記憶", "Graph Memory", "回答「圖記憶值不值得」。", "cs.DB", "A"]]})
        with mock.patch.object(sys, "argv", ["x", stars, papers]):
            m.main()
        self.assertIn("102萬個節點", json.loads(p.read_text(encoding="utf-8"))[0]["summary"])

    def test_muse_daily_update(self):
        p = self.out(auto_muse_feed, "feed-muse.json")
        p.write_text("[]\n", encoding="utf-8")
        x = {"kind": "entry", "title": "菲律賓貧困改善的可持續性", "url": POVERTY, "summary": WRONG, "source": "ilo.org", "date": "2026-12-20",
             "region": "國際", "line": "intl", "tags": ["就業服務"], "doc_type": "新聞"}
        (self.dir / "x.json").write_text(json.dumps([x], ensure_ascii=False), encoding="utf-8")
        self.assertEqual(auto_muse_feed.main([str(self.dir / "x.json"), "--today", "2026-12-26"]), 0)
        self.good(p)
        self.assertEqual(json.loads(p.read_text(encoding="utf-8"))[0]["date"], "2026-11-26")          # the day the ILO published it

    def test_apec_publications(self):
        p = self.out(import_apec_pubs, "feed-apec.json")
        url = next(u for u, z in json.loads(import_apec_pubs.ZH.read_text(encoding="utf-8")).items() if "asia-pacific-cross-border-higher" in u)
        (self.dir / "c.json").write_text(json.dumps([{"title": "T", "abstract": "A", "date_text": "December 2019", "url": url}]), encoding="utf-8")
        import_apec_pubs.build(self.dir / "c.json")
        self.assertIn("資料蒐集困難", json.loads(p.read_text(encoding="utf-8"))[0]["summary"])


class PageDates(unittest.TestCase):
    def test_where_a_date_is_read(self):
        for page, url, want in (
            ("", "https://a.example/2026/11/04/x", ("url", "2026-11-04")),
            ('<script type="application/ld+json">{"@type":"NewsArticle","datePublished":"2026-11-05T09:00:00+09:00"}</script>', "https://a.kr/x", ("jsonld", "2026-11-05")),
            ('<meta property="article:published_time" content="2026-09-29">', "https://a.example/x", ("meta", "2026-09-29")),
            ("<h1>Peer review</h1><p>29 September 2026</p>", "https://a.example/x", ("page", "2026-09-29")),
        ):
            got = [(v, d.isoformat()) for v, d in source_dates.candidates(page, url) if d]
            self.assertEqual(got[0], want)

    def test_taiwanese_yahoo_states_utc(self):
        page = '<script type="application/ld+json">{"datePublished": "2026-12-14T20:10:00.000Z"}</script>'
        got = [d.isoformat() for _, d in source_dates.candidates(page, "https://tw.news.yahoo.com/x-201000819.html") if d]
        self.assertEqual(got, ["2026-12-15"])

    def test_utc_stamp_is_moved_to_the_local_day(self):
        self.assertEqual(source_dates.parse("2026-11-04T23:30:00Z", 9).isoformat(), "2026-11-05")


if __name__ == "__main__":
    unittest.main()
