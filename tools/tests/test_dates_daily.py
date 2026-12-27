"""Tests for the daily check of publication dates (W-0460-16): the late day in a summary, the time limit, the files it may change."""
import contextlib
import copy
import io
import json
import re
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

T = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(T))
import feed_fix  # noqa: E402
import source_dates  # noqa: E402

URL = "https://example.org/a"
WHAT = "摘要開頭的日期晚於刊登日，已拿掉"


def run(summary, published, fixes=None, dates=None, **kw):
    e = {"id": "vm-1", "kind": "news", "line": "gov", "tags": ["就業服務"], "doc_type": "新聞", "date": "2026-12-24",
         "source": "example.org", "title": "標題", "summary": summary, "url": URL, **kw}
    dates = {URL: {"date": published, "via": "meta"}} if dates is None else dates
    rows, rep = feed_fix.apply([e], fixes or {}, dates)
    again, second = feed_fix.apply(copy.deepcopy(rows), fixes or {}, dates)
    return rows[0]["summary"], [w["was"] for w in rep["warnings"] if w["what"] == WHAT], again == rows and not any(w["what"] == WHAT for w in second["warnings"])


class LateDay(unittest.TestCase):
    # what the VM wrote on 2026-12-26 and 27, with the day of each original article
    REAL = (
        ("12月3日", "2026-09-03", "南韓政府於第11次公共機構運營委員會審議通過「公共機構功能改革推動方案」，將中小風險企業部轄下身障企業綜合支援中心移入勞動部轄下韓國身心障礙者就業公團。"),
        ("12月7日", "2026-10-08", "韓國，韓國身心障礙者就業公團釜山地區本部與釜山廣域市運輸事業組合簽訂合作備忘錄，推動釜山法人計程車業界擴大身障者僱用並支持穩定職場適應。"),
        ("12月18日", "2023-11-26", "韓國首爾，韓國身心障礙者僱用公團（한국장애인고용공단）辦理第4屆身心障礙者職業能力評估師2級資格檢定。本次檢定共計有293人報考，最終159人順利通過檢定。"),
    )

    def test_old_news_loses_the_day_of_the_brief(self):
        for day, published, rest in self.REAL:
            self.assertEqual(run(f"{day}，{rest}", published), (rest, [day], True))

    def test_something_still_to_come_keeps_its_day(self):
        for s in ("12月10日，勞動部將舉辦就業博覽會，現場提供2,000個職缺。", "12月10日，將於高雄舉行徵才活動，共有50家廠商。", "12月10日，國際勞工組織預定在馬尼拉召開會議。",
                  "12月10日，該會擬提出修正草案並徵詢外界意見。", "12月10日，新制起施行，適用全體受僱者。", "12月10日，最低工資調整起實施。", "12月10日，移工新規定生效，雇主須重新申報。"):
            self.assertEqual(run(s, "2026-12-03"), (s, [], True))

    def test_a_day_the_article_could_know_is_kept(self):
        for s, published in (("12月2日，總統府公布就業保險法修正。", "2026-12-24"), ("12月25日，勞動部公布統計結果。", "2026-12-24"),       # the next day: time zone
                             ("12月20日，勞動部公布統計結果。", "2027-01-05"), ("12月24日，勞動部公布統計結果。", "2026-12-24")):
            self.assertEqual(run(s, published), (s, [], True))

    def test_over_the_turn_of_the_year(self):
        self.assertEqual(run("1月30日，勞動部公布統計結果。", "2026-12-30")[1], ["1月30日"])
        self.assertEqual(run("2月29日，勞動部公布統計結果。", "2027-02-01")[1], [])            # no such day in 2027

    def test_without_a_published_day_nothing_is_taken(self):
        s = "12月30日，勞動部公布統計結果。"
        for dates in ({}, {URL: {"kind": "captured", "via": "none"}}, {URL: {"date": "2026-09", "via": "page"}}):
            self.assertEqual(run(s, "", dates=dates, date="2026-09-03")[:2], (s, []))

    def test_a_summary_written_by_hand_is_left_alone(self):
        s = "12月30日，勞動部公布統計結果。"
        self.assertEqual(run("別的摘要。", "2026-09-03", fixes={URL: {"set": {"summary": s}}}), (s, [], True))

    def test_the_feed_files_are_already_corrected(self):
        for name in feed_fix.FEEDS:
            rows = json.loads((feed_fix.ROOT / "src" / "data" / f"feed-{name}.json").read_text(encoding="utf-8"))
            self.assertEqual([w for w in feed_fix.apply(rows)[1]["warnings"] if w["what"] == WHAT], [], name)


class DailyRun(unittest.TestCase):
    """source_dates.main() on an empty cache, as on a fresh runner; no page is really asked for."""

    def go(self, known, answer, seen="2026-12-27", minutes="1"):
        with tempfile.TemporaryDirectory() as tmp:
            root, cache = Path(tmp) / "repo", Path(tmp) / "cache"
            (root / "src/data").mkdir(parents=True)
            rows = [{"id": f"m{i}", "url": f"https://h{i}.example/x", "date": "2026-12-26", "title": f"標題{i}"} for i in (1, 2)]
            (root / "src/data/feed-vm.json").write_text(json.dumps(rows), encoding="utf-8")
            (root / "src/data/feed-weekly.json").write_text("[]", encoding="utf-8")
            (root / "dates.json").write_text(json.dumps(known), encoding="utf-8")
            day, asked = source_dates.dt.date.fromisoformat, []

            def get(url):
                if url.endswith("robots.txt"):
                    raise OSError
                asked.append(url)
                return answer(url)
            with mock.patch.multiple(source_dates, ROOT=root, DATES=root / "dates.json", get=get, taipei_today=lambda: day("2026-12-27"),
                                     first_seen=lambda path: {r["url"]: day(seen) for r in rows}), \
                    mock.patch.object(source_dates, "save", lambda k: source_dates.__dict__["_saved"].append(k)), \
                    mock.patch.object(source_dates, "_saved", [], create=True) as saved, \
                    mock.patch.object(source_dates.time, "sleep"), contextlib.redirect_stdout(io.StringIO()), \
                    mock.patch.object(sys.stdout, "reconfigure", create=True):
                source_dates.main([str(cache), "--feed", "src/data/feed-vm.json", "--minutes", minutes])
            return sorted(asked), saved[0]

    PAGE = staticmethod(lambda url: (200, "text/html", b'<meta property="article:published_time" content="2026-12-20">'))

    @staticmethod
    def silent(url):
        raise TimeoutError

    def test_only_links_not_checked_yet_are_read(self):
        asked, known = self.go({"https://h1.example/x": {"kind": "captured", "via": "none"}}, self.PAGE)
        self.assertEqual(asked, ["https://h2.example/x"])
        self.assertEqual(known["https://h2.example/x"]["date"], "2026-12-20")

    def test_a_year_without_a_day_is_looked_up_once_and_stays_unmarked(self):
        known = self.go({}, lambda url: (200, "text/html", b"<p>no date</p>"))[1]
        self.assertEqual(len(known), 2)
        rows, _ = feed_fix.apply([{"id": "m1", "url": "https://h1.example/x", "date": "2026", "title": "標題1", "summary": "", "line": "intl", "kind": "report"}], {}, known)
        self.assertEqual((rows[0]["date"], "dateKind" in rows[0]), ("2026", False))

    def test_what_the_time_did_not_allow_is_not_written_down(self):
        self.assertEqual(self.go({}, self.PAGE, minutes="0"), ([], {}))

    def test_a_page_that_did_not_answer_is_asked_again_for_a_week(self):
        known = self.go({}, self.silent)[1]
        self.assertEqual({k: known["https://h1.example/x"][k] for k in ("kind", "again")}, {"kind": "captured", "again": "TimeoutError"})
        self.assertEqual(self.go(known, self.PAGE)[1]["https://h1.example/x"], {"date": "2026-12-20", "via": "meta", "for": ["標題1"]})
        self.assertEqual(self.go(known, self.PAGE, seen="2026-12-19")[0], [])

    def test_a_refusal_is_an_answer(self):
        self.assertEqual([source_dates.silent(s) for s in (200, 403, 404, "robots", 429, 503, "TimeoutError", "host-skip")], [False] * 4 + [True] * 4)

    def test_a_page_sent_drop_by_drop_is_given_up(self):
        class Slow(io.BytesIO):
            headers, status = {}, 200

            def read1(self, n=-1):
                time.sleep(0.01)
                return b"x"
        with mock.patch.object(source_dates.urllib.request, "urlopen", lambda *a, **k: Slow()), self.assertRaises(TimeoutError):
            source_dates.get("https://example.org/", seconds=0.05)


class Workflow(unittest.TestCase):
    def test_the_step_comes_after_the_gates_and_always_runs(self):
        text = (T.parent / ".github/workflows/feed-auto.yml").read_text(encoding="utf-8")
        steps = re.split(r"(?m)^      - ", text)
        at = [next(i for i, s in enumerate(steps) if key in s) for key in ("feed_gate.sh muse", "feed_gate.sh vm", "feed_gate.sh events", "bash tools/dates_daily.sh")]
        self.assertEqual(at, sorted(at))
        self.assertIn("if: always()", steps[at[3]])
        self.assertRegex(steps[at[3]], r"timeout-minutes: \d+")
        self.assertNotIn("continue-on-error", steps[at[3]])

    def test_script_and_path_guard_allow_the_same_files(self):
        sh = re.search(r"^OK='(.*)'$", (T / "dates_daily.sh").read_text(encoding="utf-8"), re.M)[1]
        js = re.search(r"^AUTO_FEEDS\['auto/dates-'\] = /(.*)/;", (T / "content_path_guard.mjs").read_text(encoding="utf-8"), re.M)[1].replace("\\/", "/")
        for rx in (sh, js):
            for p in ["tools/feed_dates.json"] + [f"src/data/feed-{n}.json" for n in feed_fix.FEEDS]:
                self.assertTrue(re.search(rx, p), p)
            for p in ("tools/feed_fixes.json", "tools/feed_exceptions.json", "tools/feed_fix.py", "src/data/entries.json", "src/data/feed-events.json", "src/data/feed-vm.json.sh", "x/tools/feed_dates.json"):
                self.assertFalse(re.search(rx, p), p)


if __name__ == "__main__":
    unittest.main()
