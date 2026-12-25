"""Tests for tools/check_events.py and tools/import_events.py (W-0460-03)."""
import copy
import datetime as dt
import itertools
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import check_events as C  # noqa: E402
import import_events as I  # noqa: E402

TODAY = dt.date(2026, 12, 25)
OLD = dict(d="2026-08-24", k=2, t="越南國會通過修正海外契約勞工法", s="臨時會期通過，明年三月一日生效。", a=["Viet Nam"], lv="國會", st="已通過", src="媒體", u="https://example.org/old")
NEW = dict(d="2026-12-21", k=1, t="越南與韓國簽署勞工派遣合作備忘錄", s="兩國勞動部長在首爾簽署派遣勞工的備忘錄。", a=["Viet Nam", "Korea"], lv="部長級", st="已簽署", src="官方", u="https://www.moel.go.kr/1", auto=1)
BASE = dict(checked="2026-12-25", names={"ILO": "國際勞工組織"}, gaps={}, events=[OLD])


def head(*new, **kw):
    h = copy.deepcopy(BASE)
    h["events"] = list(new) + h["events"]
    h.update(kw)
    return h


class Check(unittest.TestCase):
    def test_good(self):
        self.assertEqual(C.check(head(NEW), BASE, TODAY), ([], 1))

    def test_every_field(self):
        cases = {"fields": [dict(auto=0), dict(x=1)], "field types": [dict(k="1"), dict(k=True), dict(t=3)], "kind, stage": [dict(k=3), dict(st="已通過"), dict(lv="司局級"), dict(src="部落格")],
                 "actors": [dict(a=[]), dict(a=["Viet Nam", "Atlantis"]), dict(a=["ILO"]), dict(a=["Viet Nam"]), dict(a=["Viet Nam", "Viet Nam"]), dict(a="Viet Nam")],
                 "date": [dict(d="2026-12-26"), dict(d="2026-09-01"), dict(d="2026-02-30"), dict(d="21 Dec")],
                 "link": [dict(u="http://a.org/1"), dict(u="https://1.2.3.4/x"), dict(u="https://a:b@c.org/"), dict(u="https://localhost/x"), dict(u="javascript:alert(1)"), dict(u="https://a.org/\"x"), dict(u="https://a.org:8443/")],
                 "text length": [dict(t="短"), dict(s="太短"), dict(t="Viet Nam and Korea sign", s="a memorandum on workers")], "simplified": [dict(t="越南与韩国签订劳动合作备忘录")],
                 "link, markup": [dict(s="兩國勞動部長在首爾簽署<b>備忘錄</b>。"), dict(s="兩國勞動部長在首爾簽署備忘錄 www.x.org"), dict(s="兩國勞動部長在首爾\u202e簽署派遣勞工備忘錄。")],
                 "email": [dict(s="兩國勞動部長在首爾簽署備忘錄，聯絡 a@b.org")], "phone": [dict(s="兩國勞動部長在首爾簽署備忘錄，電話：02-2771-2171")]}
        for want, many in cases.items():
            for kw in many:
                with self.subTest(want=want, kw=kw):
                    self.assertTrue(any(want in x for x in C.check(head({**NEW, **kw}), BASE, TODAY)[0]))

    def test_meeting_needs_a_vice_minister(self):
        self.assertTrue(C.item_problem({**NEW, "k": 0, "st": "已舉行", "lv": "政府"}, {}, TODAY))

    def test_only_adding_is_allowed(self):
        for h in (head(NEW, names={}), head(NEW, gaps={"Japan": "x"}), dict(head(NEW), more=1), dict(BASE, events=[NEW]), dict(BASE, events=[NEW, {**OLD, "t": "改過的標題"}]), head(NEW, OLD)):
            self.assertTrue(any("changed_other" in x for x in C.check(h, BASE, TODAY)[0]))

    def test_none_and_too_many(self):
        self.assertTrue(C.check(BASE, BASE, TODAY)[0])
        many = [{**NEW, "u": f"https://a.org/{n}", "t": f"越南與韓國簽署勞工合作備忘錄之{n}"} for n in range(21)]
        self.assertIn("added: 21", C.check(head(*many), BASE, TODAY)[0][0])

    def test_duplicates(self):
        self.assertTrue(any("duplicate" in x for x in C.check(head(NEW, {**NEW, "t": "另一個夠長的標題在這裡"}), BASE, TODAY)[0]))
        self.assertTrue(any("duplicate" in x for x in C.check(head({**NEW, "u": OLD["u"]}), BASE, TODAY)[0]))


class Import(unittest.TestCase):
    def test_adds_skips_and_refuses(self):
        f = copy.deepcopy(BASE)
        r = I.merge(f, [NEW, {**NEW, "u": "https://other.org/2", "d": "2026-12-22"}, {**NEW, "u": "http://x.org"}, "junk"], TODAY, 20)
        self.assertEqual((r["added"], r["same"], len(r["refused"])), (1, 1, 2))
        self.assertEqual([v["u"] for v in f["events"]], [NEW["u"], OLD["u"]])
        self.assertEqual(C.check(f, BASE, TODAY)[0], [])
        self.assertEqual(I.merge(f, [NEW], TODAY, 20)["added"], 0)

    def test_limit(self):
        f = copy.deepcopy(BASE)
        self.assertEqual(I.merge(f, [{**NEW, "a": ["Viet Nam", e], "u": f"https://a.org/{n}"} for n, e in enumerate(C.ECONOMIES[:9])], TODAY, 3)["added"], 3)

    def test_economies_match_the_page(self):
        import json
        page = json.loads((I.ROOT / "src/data/apec-cosponsor.json").read_text(encoding="utf-8"))
        self.assertEqual([e[1] for e in page["e"]], list(C.ECONOMIES))


def git(cwd, *args):
    return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.org", "-c", "core.autocrlf=false", *args], cwd=cwd, capture_output=True, check=True)


class Withdrawn(unittest.TestCase):
    """B2: what the owner took down stays down."""
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.repo = Path(self.tmp.name)
        git(self.repo, "init", "-q")
        (self.repo / "src/data").mkdir(parents=True)
        self.a = {**NEW, "u": "https://a.org/1"}
        self.b = {**NEW, "u": "https://b.org/2", "t": "越南與日本簽署技能培育合作備忘錄", "a": ["Viet Nam", "Japan"], "d": "2026-12-10"}
        self.c = {**NEW, "u": "https://c.org/3", "t": "越南國會通過修正職業安全衛生法", "k": 2, "a": ["Viet Nam"], "lv": "國會", "st": "已通過", "d": "2026-12-01"}

    def tearDown(self):
        self.tmp.cleanup()

    def commit(self, events, msg):
        (self.repo / C.FILE).write_text(json.dumps({**BASE, "events": events}, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
        git(self.repo, "add", "-A")
        git(self.repo, "commit", "-q", "-m", msg)

    def test_taken_down_items_are_found_in_the_history(self):
        self.commit([self.a, self.b, self.c], "one")
        self.commit([self.a, {**self.c, "t": "越南國會通過修正職業安全衛生法（改）"}], "owner removes b and edits c's title")
        self.commit([self.a], "owner removes c")
        self.commit([self.a, {**self.c, "t": "越南國會通過修正職業安全衛生法（改）"}], "owner brings c back")
        gone = C.withdrawn("HEAD", cwd=self.repo)
        self.assertEqual([v["u"] for v in gone], [self.b["u"]])           # c is back, a was never removed

    def test_an_edited_title_with_the_same_link_is_not_taken_down(self):
        self.commit([self.a, self.c], "one")
        self.commit([self.a, {**self.c, "t": "越南國會通過修正職安法並增訂事故通報"}], "title edited")
        self.assertEqual(C.withdrawn("HEAD", cwd=self.repo), [])

    def test_newest_version_of_a_removed_item_is_kept_and_other_branches_do_not_count(self):
        self.commit([self.a, self.b], "one")
        self.commit([self.a, {**self.b, "t": "越南與日本簽署技能培育合作備忘錄之二"}], "edited")
        self.commit([self.a], "removed")
        git(self.repo, "branch", "side")
        self.assertEqual([v["t"] for v in C.withdrawn("HEAD", cwd=self.repo)], ["越南與日本簽署技能培育合作備忘錄之二"])
        git(self.repo, "checkout", "-q", "-b", "closed-pr")
        self.commit([self.a, {**self.c, "u": "https://never-merged.org/9"}], "a PR branch that was never merged")
        git(self.repo, "checkout", "-q", "side")
        self.assertEqual([v["u"] for v in C.withdrawn("side", cwd=self.repo)], [self.b["u"]])

    def test_unreadable_history_fails_closed(self):
        with self.assertRaises(ValueError):
            C.withdrawn("HEAD", cwd=self.repo)                             # no commit at all
        self.commit([self.a], "one")
        with self.assertRaises(ValueError):
            C.withdrawn("no-such-ref", cwd=self.repo)

    def test_blocked_by_link_by_event_and_by_skip_list(self):
        self.commit([self.a, self.b], "one"); self.commit([self.a], "removed b")
        gone = C.withdrawn("HEAD", cwd=self.repo)
        again = {**self.b}
        other_link_same_event = {**self.b, "u": "https://elsewhere.org/77", "d": "2026-12-11"}
        different = {**self.b, "u": "https://elsewhere.org/78", "t": "越南與日本社會保險年金互通", "a": ["Viet Nam", "Japan", "Korea"]}
        self.assertTrue(C.blocked(again, gone)); self.assertTrue(C.blocked(other_link_same_event, gone)); self.assertEqual(C.blocked(different, gone), "")
        self.assertTrue(C.blocked(self.a, [], [self.a["u"]])); self.assertEqual(C.blocked(self.a, [], ["https://x.org/"]), "")

    def test_check_refuses_a_withdrawn_item_and_the_import_leaves_it_out(self):
        self.commit([self.a, self.b], "one"); self.commit([self.a], "removed b")
        gone = C.withdrawn("HEAD", cwd=self.repo)
        h = {**BASE, "events": [self.b, OLD]}
        self.assertTrue(any(x.startswith("withdrawn") for x in C.check(h, BASE, TODAY, gone)[0]))
        self.assertFalse(any(x.startswith("withdrawn") for x in C.check(h, BASE, TODAY)[0]))
        f = copy.deepcopy(BASE)
        r = I.merge(f, [self.b, NEW], TODAY, 20, gone)
        self.assertEqual((r["added"], len(r["refused"])), (1, 1)); self.assertIn("taken down", r["refused"][0])
        f = copy.deepcopy(BASE)
        r = I.merge(f, [NEW], TODAY, 20, [], [NEW["u"]]); self.assertEqual((r["added"], len(r["refused"])), (0, 1))

    def test_import_main_reads_history_and_the_skip_files(self):
        shutil.copytree(Path(C.__file__).parent, self.repo / "tools", ignore=shutil.ignore_patterns("__pycache__", "tests"))
        self.commit([self.a, self.b], "one"); self.commit([self.a], "removed b")
        (self.repo / "tools/events_skip.json").write_text(json.dumps([{"u": "https://skipped.org/5", "reason": "owner"}]), encoding="utf-8")
        git(self.repo, "add", "-A"); git(self.repo, "commit", "-q", "-m", "skip list")
        src = self.repo / "in.json"
        closed = self.repo / "closed.json"
        src.write_text(json.dumps([self.b, {**NEW, "u": "https://skipped.org/5", "t": "越南與寮國簽署勞動與有功人員合作備忘錄", "a": ["Viet Nam", "Lao PDR"]},
                                   {**NEW, "u": "https://closed.org/6", "t": "越南與泰國簽署勞工保護合作備忘錄", "a": ["Viet Nam", "Thailand"]},
                                   {**NEW, "u": "https://fresh.org/7", "t": "越南與紐西蘭簽署季節工作合作備忘錄", "a": ["Viet Nam", "New Zealand"]}], ensure_ascii=False), encoding="utf-8")
        closed.write_text(json.dumps(["https://closed.org/6"]), encoding="utf-8")
        p = subprocess.run([sys.executable, "-I", "tools/import_events.py", str(src), "--skip", str(closed), "--base-ref", "HEAD", "--today", "2026-12-25"], cwd=self.repo, capture_output=True)
        self.assertEqual(p.returncode, 0, p.stderr)
        r = json.loads(p.stdout.decode("utf-8").strip().splitlines()[-1])
        self.assertEqual((r["added"], len(r["refused"])), (1, 3))
        added = json.loads((self.repo / C.FILE).read_text(encoding="utf-8"))["events"]
        self.assertEqual(sorted(v["u"] for v in added), [self.a["u"], "https://fresh.org/7"])
        for bad in (["--base-ref", "no-such-ref"], ["--skip", str(self.repo / "missing.json")]):          # an unreadable history or skip file stops everything
            p = subprocess.run([sys.executable, "-I", "tools/import_events.py", str(src), "--base-ref", "HEAD", "--today", "2026-12-25"] + bad[:2], cwd=self.repo, capture_output=True)
            self.assertEqual(p.returncode, 2, bad)

    def test_the_skip_file_in_the_repo_is_a_valid_empty_list(self):
        self.assertEqual(C.load_skip(), [])
        for text, ok in (("[]", True), ('[{"u": "https://a.org/1", "reason": "x"}]', True), ('["https://a.org/1"]', True), ("{}", False), ("[{}]", False), ("[1]", False), ("not json", False)):
            p = self.repo / "s.json"; p.write_text(text, encoding="utf-8")
            if ok:
                self.assertIsInstance(C.load_skip(p), list)
            else:
                self.assertRaises(ValueError, C.load_skip, p)


class SiteText(unittest.TestCase):
    def good(self, **kw):
        return C.item_problem({**NEW, **kw}, {}, TODAY)

    def test_more_simplified_characters_and_china_taiwan_wording(self):
        self.assertEqual(self.good(), "")
        for t in ("越南与日本签订技能培育合作备忘录", "越南阅读经济环计实项领导织合作備忘錄", "越南與中國台灣簽署勞工合作備忘錄", "越南與台灣省簽署勞工合作備忘錄", "越南與臺灣地區簽署勞工合作備忘錄"):
            with self.subTest(t):
                self.assertTrue(self.good(t=t), t)
        self.assertGreaterEqual(len(C.SIMPLE_CHARS), 200)
        self.assertEqual(self.good(t="越南與中國、臺灣簽署勞工合作備忘錄"), "")

    def test_no_traditional_character_is_in_the_list(self):
        for c in C.SIMPLE_CHARS:
            with self.assertRaises(UnicodeEncodeError):
                c.encode("big5")

    def test_published_items_are_not_flagged(self):
        feed = json.loads((I.ROOT / C.FILE).read_text(encoding="utf-8"))
        for v in feed["events"]:
            self.assertIsNone(C.SIMPLIFIED.search(v["t"] + v["s"]), v["t"])

    def test_control_and_surrogate_characters_are_refused(self):
        for s in ("兩國勞動部長在首爾簽署派遣勞工的備忘錄。" + chr(0xd83d), "兩國勞動部長在首爾簽署\x00派遣勞工的備忘錄。", "兩國勞動部長在首爾簽署\n派遣勞工的備忘錄。", "兩國勞動部長在首爾簽署\x7f派遣勞工的備忘錄。"):
            with self.subTest(repr(s)):
                self.assertTrue(self.good(s=s))


class SameEvent(unittest.TestCase):
    def test_import_and_check_share_one_same(self):
        self.assertIs(I.same, C.same)

    def test_the_158_published_items(self):
        feed = json.loads((I.ROOT / C.FILE).read_text(encoding="utf-8"))["events"]
        self.assertGreaterEqual(len(feed), 158)
        for a, b in itertools.combinations(feed, 2):
            if a["u"] != b["u"] or a["d"] != b["d"]:
                self.assertFalse(C.same(a, b), (a["t"], b["t"]))      # a page that records two stages is two events, not one

    def test_common_words_do_not_make_two_laws_one(self):
        L = lambda t, u: dict(d="2026-12-10", k=2, t=t, a=["Viet Nam"], u=u)
        self.assertFalse(C.same(L("越南國會通過修正職業安全衛生法", "https://a/1"), L("越南國會通過修正就業法", "https://a/2")))
        self.assertTrue(C.same(L("越南國會通過修正職業安全衛生法", "https://a/1"), L("越南通過職業安全衛生法修正", "https://a/2")))

    def test_import_does_not_add_a_second_report_of_the_same_page(self):
        f = copy.deepcopy(BASE)
        self.assertEqual(I.merge(f, [{**NEW, "d": "2026-12-22"}], TODAY, 20)["added"], 1)
        again = {**NEW, "d": "2026-12-23"}                                   # same link, other day: the page is already on the list, so it is not added again
        self.assertEqual(I.merge(f, [again], TODAY, 20)["same"], 1)


if __name__ == "__main__":
    unittest.main()
