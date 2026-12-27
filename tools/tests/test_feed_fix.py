"""Tests for the corrections that every importer applies last (W-0460-16)."""
import contextlib
import copy
import io
import json
import re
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
        self.assertEqual(rule("我國與越南簽署", title="越南簽署", line="tw", url="https://udn.com/a"), "臺灣與越南簽署")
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

    def test_category_of_another_title_changes_nothing(self):
        plain = feed_fix.apply([entry(region="日本")], {}, {})[0][0]
        fixes = {norm_url(plain["url"]): {"for": ["另一個標題"], "set": {"line": "tw", "tags": ["社會保障"], "region": ""}}}
        rows, rep = feed_fix.apply([entry(region="日本")], fixes, {})
        self.assertEqual(rows[0], plain)
        self.assertEqual(rep["stale"][0]["what"], ["text"])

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


def tw(text, field="summary", **kw):
    """The rule on a field of an item on the Taiwan line."""
    return rule(text, field, **{"line": "tw", "url": "https://udn.com/a", "title": "勞動部公告", **kw})


class ReviewCases(unittest.TestCase):
    """Every input that the independent review of 2026-12-27 saw damaged, and the text it must give."""

    def test_amount_after_to(self):
        for text, want in (("最低工資調高到3萬5,000元", "最低工資調高到新臺幣3萬5,000元"), ("時薪至205元", "時薪至新臺幣205元"), ("月薪調至3萬900元", "月薪調至新臺幣3萬900元"),
                           ("每月2萬至3萬元", "每月新臺幣2萬至3萬元"), ("每月2萬～3萬元", "每月新臺幣2萬～3萬元"), ("調升至3萬0,900元", "調升至新臺幣30,900元"), ("由2萬0,008元起", "由新臺幣20,008元起")):
            with self.subTest(text):
                self.assertEqual(tw(text), want)

    def test_china_inside_another_word(self):
        for s in ("國中國小學生參訪", "高中國中生體驗課程", "集中國內資源", "年中國際會議"):
            with self.subTest(s):
                self.assertEqual(tw(s), s)

    def test_names_of_organisations(self):
        for s in ("中國文化大學", "中國科技大學", "中國生產力中心", "中國國民黨", "中國輸出入銀行", "中國鋼鐵"):
            with self.subTest(s):
                self.assertEqual(tw(s + "參加座談"), s + "參加座談")
        self.assertEqual(rule("美光桃園工會罷工", "title", line="tw", url="https://udn.com/a"), "臺灣：美光桃園工會罷工")
        self.assertEqual(rule("赴中國工作的韓國人", title="韓國統計"), "赴中國大陸工作的韓國人")          # plain text still changes

    def test_two_numbers_side_by_side_are_not_one(self):
        for s in ("四五十人", "二三十名", "三四百家", "十七八歲"):
            with self.subTest(s):
                self.assertEqual(rule(f"約有{s}參加", title="日本會議"), f"約有{s}參加")

    def test_a_duration_is_not_a_year(self):
        for s in ("創立115年", "第110年會", "連續100年", "投保112年以上"):
            with self.subTest(s):
                self.assertEqual(tw(s), s)
        self.assertEqual(tw("民國114年1月至115年7月"), "2025年1月至2026年7月")
        for text, want in (("113年至115年共訓練3萬人", "2024年至2026年共訓練3萬人"), ("自113年度至115年度辦理", "自2024年度至2026年度辦理"), ("113年～115年", "2024年～2026年")):
            with self.subTest(text):
                self.assertEqual(tw(text), want)

    def test_years_in_a_list_change_together(self):
        for text, want in (("113年、114年及115年共補助3案", "2024年、2025年及2026年共補助3案"), ("110年和115年各辦1次", "2021年和2026年各辦1次"), ("112、113及114年度辦理", "2023、2024及2025年度辦理")):
            with self.subTest(text):
                self.assertEqual(tw(text), want)
                self.assertEqual(tw(want), want)
        for text in ("投保滿110年至115年", "第110年至115年", "投保滿110年、114年及115年", "105年、108年各辦1次"):
            with self.subTest(text):
                self.assertEqual(tw(text), text)

    def test_an_event_name_keeps_its_year(self):
        self.assertEqual(tw("北分署辦理「115年產業趨勢高峰論壇」，主題為AI。"), "臺灣北分署辦理「115年產業趨勢高峰論壇」（2026年），主題為AI。")

    def test_a_source_after_a_bracket(self):
        self.assertEqual(tw("考核獲獎。（另有 1 家報導）來源：報新聞（2026-11-25）"), "考核獲獎。（另有 1 家報導）")

    def test_head_of_the_ilo(self):
        self.assertEqual(rule("ILO秘書長Houngbo表示支持", title="ILO聲明"), "ILO總幹事Houngbo表示支持")
        self.assertEqual(rule("ILO副秘書長表示支持", title="ILO聲明"), "ILO副總幹事表示支持")
        self.assertEqual(rule("國際勞工組織的秘書長與國際勞工組織副秘書長出席", title="ILO聲明"), "國際勞工組織的總幹事與國際勞工組織副總幹事出席")
        self.assertEqual(rule("越南工商會秘書長表示支持ILO計畫", title="越南會議"), "越南工商會秘書長表示支持ILO計畫")

    def test_whose_country(self):
        self.assertEqual(rule("越南總理表示我國將擴大派遣", title="越南勞務", line="intl"), "越南總理表示我國將擴大派遣")
        self.assertEqual(tw("越南總理表示我國將擴大派遣", title="越南勞務"), "越南總理表示我國將擴大派遣")
        for s in ("自我國際化", "僱用非我國籍船員", "臺灣學者說「我國應該檢討」"):
            with self.subTest(s):
                self.assertEqual(tw(s), s)

    def test_a_ministry_of_another_economy(self):
        for s in ("緬甸勞動部", "孟加拉勞動部", "柬埔寨勞動部"):
            with self.subTest(s):
                self.assertNotIn("臺灣", tw(s + "公布名單", title=s + "公布名單"))

    def test_a_quotation_and_a_title_mark_stay(self):
        for s in ("「中國二零二五年我國」與《台幣三十萬元》", ):
            self.assertEqual(tw(s), s)


class DatesAndStale(unittest.TestCase):
    U = norm_url("https://example.org/a")

    def one(self, e, fixes=None, dates=None):
        rows, rep = feed_fix.apply([entry(**e)], fixes or {}, dates or {})
        return rows[0], rep

    def test_the_day_in_the_summary_follows_the_date(self):
        s = "內容是新的訓練辦法，課程為期4個月，由3所學校辦理，11月起招生，費用全免。"
        for text, want in ((f"ILO12月10日公布，{s}", f"ILO12月3日公布，{s}"), (f"Kislap12月10日報導，{s}", f"Kislap報導，{s}")):
            row, rep = self.one({"summary": text}, dates={self.U: {"date": "2026-12-03", "via": "jsonld"}})
            self.assertEqual((row["summary"], rep["warnings"] and [w for w in rep["warnings"] if "發布日" in w["what"]]), (want, []))
            again, _ = feed_fix.apply([copy.deepcopy(row)], {}, {self.U: {"date": "2026-12-03", "via": "jsonld"}})
            self.assertEqual(again[0], row)

    def test_a_summary_with_another_day_is_reported(self):
        _, rep = self.one({"summary": "ILO於2026年11月30日發布新的訓練辦法，課程為期4個月，由3所學校辦理，費用全免。"})
        self.assertIn("摘要開頭的發布日和日期欄不同", [w["what"] for w in rep["warnings"]])

    def test_new_content_at_the_same_link_does_not_get_the_old_correction(self):
        rules = {self.U: {"set": {"title": "舊標題（更正）", "summary": ""}, "for": ["舊的標題內容"]}}, {self.U: {"date": "2026-01-02", "for": ["舊的標題內容"]}}
        row, rep = self.one({"title": "今年度全新公告內容"}, *rules)
        self.assertEqual((row["title"], row["date"], rep["stale"][0]["what"]), ("今年度全新公告內容", "2026-12-10", ["text", "date"]))
        row, rep = self.one({"title": "舊的標題內容"}, *rules)
        self.assertEqual((row["title"], row["date"], rep["stale"]), ("舊標題（更正）", "2026-01-02", []))
        row, rep = self.one({"title": "美國：舊的標題內容"}, {}, rules[1])                 # the economy was put in front by say_where()
        self.assertEqual((row["date"], rep["stale"]), ("2026-01-02", []))

    def test_a_muse_item_without_a_checked_date_says_so(self):
        self.assertEqual(self.one({"id": "m900"})[0]["dateKind"], "captured")
        self.assertNotIn("dateKind", self.one({"id": "m900"}, dates={self.U: {"date": "2026-12-03"}})[0])
        self.assertNotIn("dateKind", self.one({"id": "wk-900"})[0])

    def test_a_year_or_a_month_is_never_a_day_of_collection(self):
        for day in ("2017", "2026-11"):
            for dates in ({}, {self.U: {"kind": "captured", "via": "none"}}):
                with self.subTest(day, dates=dates):
                    self.assertNotIn("dateKind", self.one({"id": "m900", "date": day}, dates=dates)[0])

    def test_a_dead_link_is_replaced_and_stays_replaced(self):
        rules = {self.U: {"set": {"title": "標題二"}, "link": "https://example.org/new.pdf"}}
        row, _ = self.one({}, rules)
        self.assertEqual((row["url"], row["title"]), ("https://example.org/new.pdf", "標題二"))
        self.assertEqual(feed_fix.apply([copy.deepcopy(row)], rules, {})[0][0], row)

    def test_a_missing_or_empty_file_stops_the_run(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "x.json"
            with self.assertRaises(FileNotFoundError):
                feed_fix.load(p)
            p.write_text("{}", encoding="utf-8")
            with self.assertRaises(ValueError):
                feed_fix.load(p)
            for name in ("FIXES", "DATES"):
                with mock.patch.object(feed_fix, name, Path(d) / "none.json"), self.assertRaises(FileNotFoundError):
                    feed_fix.apply([entry()])


class SiteData(unittest.TestCase):
    DATA = Path(feed_fix.__file__).resolve().parents[1] / "src" / "data"
    WORDS = ("來臺", "訪臺", "臺方", "我方", "我國", "沙國", "菲國", "菲勞(?!工)", "越勞(?!工)", "印勞(?!工)", "勞發署", "勞福局")       # 臺越勞工合作會議 is the name of a meeting

    def test_events_use_neutral_words(self):
        """The owner, 2026-12-27: the economy pages say 臺灣, 赴臺灣, 菲律賓勞工 and full names."""
        head = json.loads((self.DATA / "feed-events.json").read_text(encoding="utf-8"))
        for v in head["events"]:
            for w in self.WORDS:
                with self.subTest(v["t"], word=w):
                    self.assertNotRegex(v["t"] + "\n" + v["s"], w)
        self.assertFalse([w for w in self.WORDS if re.search(w, json.dumps(head["gaps"], ensure_ascii=False))])

    def test_second_links(self):
        for v in json.loads((self.DATA / "feed-events.json").read_text(encoding="utf-8"))["events"]:
            for u in v.get("m", []):
                self.assertTrue(u.startswith("https://") and u != v["u"], v["t"])

    def test_ratifications_say_in_force_after_twelve_months(self):
        """An ILO instrument is in force for a member twelve months after the ratification is registered."""
        head = json.loads((self.DATA / "feed-events.json").read_text(encoding="utf-8"))
        for v in head["events"]:
            if "ILO" in v["a"] and "批准" in v["t"] and v["st"] in ("已批准", "已生效"):
                with self.subTest(v["t"]):
                    self.assertEqual(v["st"], "已生效" if f"{int(v['d'][:4]) + 1}{v['d'][4:]}" <= head["checked"] else "已批准")

    def test_total_cost_of_apec_projects(self):
        rows = {r[14]: r for r in json.loads((self.DATA / "apec-cases.json").read_text(encoding="utf-8"))["c"]}
        self.assertEqual([rows[k][15] for k in ("p7115", "p6344", "p6500", "c6039")], [60000, 227000, 50000, 125000])
        self.assertEqual(rows["c6039"][12], 90000)
        for r in rows.values():
            self.assertTrue(len(r) == 15 or (len(r) == 16 and isinstance(r[15], int) and r[15] > r[12])
                            or (len(r) == 17 and (r[15] == 0 or r[15] > r[12]) and r[16]), r[2])       # the 17th column: subjects shown on the official page


class SourceNames(unittest.TestCase):
    def test_host_becomes_the_publisher(self):
        names = {"cna.com.tw": "中央社"}
        for source, url, want in (
            ("www.cna.com.tw", "https://www.cna.com.tw/news/1.aspx", "中央社"),
            ("cna.com.tw", "https://www.cna.com.tw/news/1.aspx", "中央社"),
            ("unknown.example", "https://unknown.example/1", "unknown.example"),
            ("行政院主計總處", "https://www.cna.com.tw/news/1.aspx", "行政院主計總處"),
            ("www.cna.com.tw", "https://other.example/1", "www.cna.com.tw"),
        ):
            e = {"source": source, "url": url}
            feed_fix.name_source(e, names)
            self.assertEqual(e["source"], want)


class PageDates(unittest.TestCase):
    def test_where_a_date_is_read(self):
        for page, url, want in (
            ("", "https://a.example/2026/11/04/x", ("url", "2026-11-04")),
            ("", "https://www.info.gov.hk/gia/general/202612/24/P2026122300228.htm", ("url", "2026-12-24")),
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
