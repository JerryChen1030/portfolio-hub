"""Tests for the daily check of publication dates (W-0460-16): the late day in a summary, the time limit, the files it may change."""
import contextlib
import copy
import gzip
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
import urllib.error
from pathlib import Path
from unittest import mock

T = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(T))
import feed_fix  # noqa: E402
import source_dates  # noqa: E402

URL = "https://example.org/a"
WHAT = "摘要開頭的日期晚於刊登日，已拿掉"
LOOK = "摘要開頭的日期晚於刊登日，請看原文"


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
        for day, published, rest in self.REAL[:2]:
            self.assertEqual(run(f"{day}，{rest}", published), (rest, [day], True))
        day, published, rest = self.REAL[2]              # 22 days: could be a notice sent before the exam, so it is only listed
        self.assertEqual(run(f"{day}，{rest}", published), (f"{day}，{rest}", [], True))

    def test_something_still_to_come_keeps_its_day(self):
        for s in ("12月10日，勞動部將舉辦就業博覽會，現場提供2,000個職缺。", "12月10日，將於高雄舉行徵才活動，共有50家廠商。", "12月10日，國際勞工組織預定在馬尼拉召開會議。",
                  "12月10日，該會擬提出修正草案並徵詢外界意見。", "12月10日，新制起施行，適用全體受僱者。", "12月10日，最低工資調整起實施。", "12月10日，移工新規定生效，雇主須重新申報。"):
            self.assertEqual(run(s, "2026-12-03"), (s, [], True))

    def test_a_notice_sent_before_the_event_keeps_its_day(self):
        # the examples of the review of 2026-12-27: nothing is taken away, near or far
        for s in ("12月10日，勞動部訂於臺北舉辦就業博覽會。", "12月10日，就業博覽會在高雄登場，現場提供2,000個職缺。", "12月31日，補助申請截止，雇主應於期限前送件。",
                  "12月10日，勞動部舉辦說明會，將邀請雇主參加。", "12月10日，勞動部舉辦說明會。即日起開放報名。", "12月10日，職業訓練課程開跑。", "12月10日，技能競賽定於臺中舉行。"):
            self.assertEqual(run(s, "2026-12-03"), (s, [], True))
            if "將邀請" not in s:
                self.assertEqual(run(s, "2026-10-03"), (s, [], True))

    def test_up_to_thirty_days_is_only_listed(self):
        s = "12月10日，96名菲律賓青年完成訓練。"
        for published, what in (("2026-12-09", []), ("2026-12-08", [LOOK]), ("2026-11-10", [LOOK]), ("2026-11-09", [WHAT])):
            e = {"id": "m1", "kind": "news", "line": "intl", "tags": [], "doc_type": "新聞", "date": "2026-12-24", "source": "example.org", "title": "標題", "summary": s, "url": URL}
            rows, rep = feed_fix.apply([e], {}, {URL: {"date": published, "via": "meta"}})
            self.assertEqual([w["what"] for w in rep["warnings"] if "was" in w], what, published)
            self.assertEqual(rows[0]["summary"] == s, what != [WHAT], published)

    def test_a_vm_item_that_could_not_be_read_keeps_its_date(self):
        def kind(i, **why):
            e = {"id": i, "kind": "news", "line": "gov", "tags": [], "doc_type": "新聞", "date": "2026-12-24", "source": "example.org", "title": "標題", "summary": "", "url": URL}
            return feed_fix.apply([e], {}, {URL: {"kind": "captured", "via": "none", **why}})[0][0].get("dateKind")
        self.assertEqual([kind("vm-1", refused=True), kind("vm-1", again=True), kind("vm-1"), kind("m1", refused=True), kind("m1", again=True)],
                         [None, None, "captured", "captured", "captured"])

    def test_a_day_the_article_could_know_is_kept(self):
        for s, published in (("12月2日，總統府公布就業保險法修正。", "2026-12-24"), ("12月25日，勞動部公布統計結果。", "2026-12-24"),       # the next day: time zone
                             ("12月20日，勞動部公布統計結果。", "2027-01-05"), ("12月3日，法院判決雇主敗訴。", "2027-03-10"), ("12月24日，勞動部公布統計結果。", "2026-12-24")):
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

    def go(self, known, answer, *more, seen="2026-12-27", minutes="1", robots=404):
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
                    raise urllib.error.HTTPError(url, robots, "", {}, None) if robots else TimeoutError
                asked.append(url)
                return answer(url)
            with mock.patch.multiple(source_dates, ROOT=root, DATES=root / "dates.json", get=get, taipei_today=lambda: day("2026-12-27"),
                                     first_seen=lambda path: {r["url"]: day(seen) for r in rows}), \
                    mock.patch.object(source_dates, "save", lambda k: source_dates.__dict__["_saved"].append(k)), \
                    mock.patch.object(source_dates, "_saved", [], create=True) as saved, \
                    mock.patch.object(source_dates.time, "sleep"), contextlib.redirect_stdout(io.StringIO()), \
                    mock.patch.object(sys.stdout, "reconfigure", create=True):
                source_dates.main([str(cache), "--feed", "src/data/feed-vm.json", "--minutes", minutes, *more])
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
        self.assertEqual({k: known["https://h1.example/x"][k] for k in ("kind", "again")}, {"kind": "captured", "again": True})
        self.assertEqual(self.go(known, self.PAGE)[1]["https://h1.example/x"], {"date": "2026-12-20", "via": "meta", "for": ["標題1"]})
        self.assertEqual(self.go(known, self.PAGE, seen="2026-12-19")[0], [])

    def test_one_bad_page_does_not_stop_the_others(self):
        def broken(page, url, limit):
            if "h1" in url:
                raise ValueError
            return real(page, url, limit)
        real = source_dates.published
        with mock.patch.object(source_dates, "published", broken):
            known = self.go({}, self.PAGE)[1]
        self.assertEqual(known["https://h1.example/x"], {"kind": "captured", "via": "none", "again": True, "for": ["標題1"]})
        self.assertEqual(known["https://h2.example/x"]["date"], "2026-12-20")

    def test_odd_pages_are_read(self):
        z = source_dates
        self.assertEqual(z.published('<meta property="article:published_time" content="2026-12-20T24:00:00Z">', "https://a.gov.tw/x", z.dt.date(2026, 12, 27)), ("meta", z.dt.date(2026, 12, 20)))
        for name in ("idna", "undefined", "no-such"):
            self.assertEqual(z.decode("é".encode(), f"text/html; charset={name}"), "é")
        t = time.monotonic()
        z.plain("<script>" * 180_000)
        self.assertLess(time.monotonic() - t, 5)

    def test_a_small_file_that_unpacks_to_a_huge_one_is_cut(self):
        class Page(io.BytesIO):
            headers, status = {"Content-Encoding": "gzip"}, 200
        with mock.patch.object(source_dates.urllib.request, "urlopen", lambda *a, **k: Page(gzip.compress(bytes(5_000_000)))):
            self.assertEqual(len(source_dates.get("https://example.org/", cap=100_000)[2]), 100_000)

    def test_robots_txt_that_refuses_or_does_not_answer(self):
        for code, mark in ((401, "refused"), (403, "refused"), (429, "again"), (503, "again"), (None, "again")):
            asked, known = self.go({}, self.PAGE, robots=code)
            self.assertEqual((asked, known["https://h1.example/x"].get(mark)), ([], True), code)
        self.assertEqual(len(self.go({}, self.PAGE, robots=410)[0]), 2)

    def test_a_refused_page_is_asked_again_only_by_hand(self):
        def no(url):
            raise urllib.error.HTTPError(url, 403, "", {}, None)
        known = self.go({}, no)[1]
        self.assertEqual(known["https://h1.example/x"], {"kind": "captured", "via": "none", "refused": True, "for": ["標題1"]})
        self.assertEqual(self.go(copy.deepcopy(known), self.PAGE)[0], [])
        self.assertEqual(self.go(known, self.PAGE, "--refused")[1]["https://h1.example/x"]["date"], "2026-12-20")

    def test_a_page_that_is_gone_is_marked_too(self):
        for code in (404, 410):
            def gone(url):
                raise urllib.error.HTTPError(url, code, "", {}, None)
            self.assertEqual(self.go({}, gone)[1]["https://h1.example/x"], {"kind": "captured", "via": "none", "refused": True, "for": ["標題1"]})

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


def find_bash():
    """Git's own bash on Windows, where plain "bash" may be another system."""
    git = shutil.which("git")
    near = [p / "bin/bash.exe" for p in Path(git).resolve().parents] if git and os.name == "nt" else []
    return next((str(p) for p in near if p.exists()), None if os.name == "nt" else shutil.which("bash"))


GH = r"""
import json, os, shutil, subprocess, sys
from pathlib import Path
S, a = Path(os.environ["SIM"]), sys.argv[1:]
with open(S / "log", "a", encoding="utf-8") as f:
    f.write("gh " + " ".join([*a[:2], a[-1]] if a[1] == "edit" else a[:3]) + "\n")
prs = json.loads((S / "prs").read_text())
if a[:2] == ["pr", "list"]:
    rows = [p for p in prs if "all" in a or p["state"] == "OPEN"]
    if shutil.which("jq"):          # on the runner: the filter of the script itself
        sys.exit(subprocess.run(["jq", "-r", a[a.index("--jq") + 1]], input=json.dumps(rows).encode()).returncode)
    for p in rows:
        auto = p["headRefName"].startswith("auto/")
        if not p["isCrossRepository"] and auto == ("all" in a):
            print(p["headRefName"], "SUPERSEDED" if p["state"] == "CLOSED" and {"name": "superseded"} in p["labels"] else p["state"], p["number"]) if auto else print(*[f["path"] for f in p["files"]], sep="\n")
elif a[:2] == ["pr", "create"]:
    head = (S / "pushed").read_text().split()
    prs.append({"headRefName": a[a.index("--head") + 1], "state": "OPEN", "number": 50, "headRefOid": head[0], "isCrossRepository": False, "files": [], "labels": []})
    (S / "prs").write_text(json.dumps(prs))
elif a[:2] in (["pr", "edit"], ["pr", "close"]):
    for p in prs:
        if str(p["number"]) == a[2]:
            p.update({"labels": [{"name": a[-1]}]} if a[1] == "edit" else {"state": "CLOSED"})
    (S / "prs").write_text(json.dumps(prs))
elif a[:2] == ["pr", "merge"] and (S / "no_merge").exists():
    sys.exit(1)
"""
GIT = """
import os, subprocess, sys
from pathlib import Path
S, a = Path(os.environ["SIM"]), sys.argv[1:]
if a[0] == "push":          # written down, not done
    with open(S / "log", "a", encoding="utf-8") as f:
        f.write("push " + a[-1].split("refs/heads/")[1] + "\\n")
    (S / "pushed").write_text(a[-1].split(":")[0])
    sys.exit(0)
sys.exit(subprocess.run([os.environ["REAL_GIT"], *a]).returncode)
"""


@unittest.skipUnless(find_bash(), "no bash")
class Script(unittest.TestCase):
    """tools/dates_daily.sh itself, in a small repository; gh, npm, git push and the Python tools it calls are stand-ins."""
    SOURCE = "import json, pathlib\npathlib.Path('tools/feed_dates.json').write_text('{\"new\": 1}\\n')\n"

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        cls.root = Path(cls.tmp.name)
        cls.git(cls.root, "init", "-q", "-b", "main", "seed")
        seed = cls.root / "seed"
        for p in ("tools/tests", "src/data", "bin"):
            ((cls.root if p == "bin" else seed) / p).mkdir(parents=True)
        for n in feed_fix.FEEDS:
            (seed / f"src/data/feed-{n}.json").write_text("[]\n", newline="\n")
        (seed / "tools/feed_dates.json").write_text("{}\n", newline="\n")
        (seed / "tools/dates_daily.sh").write_bytes((T / "dates_daily.sh").read_bytes().replace(b"\r\n", b"\n"))
        (seed / "tools/source_dates.py").write_text(cls.SOURCE)
        (seed / "tools/feed_fix.py").write_text("import pathlib, sys\npathlib.Path(sys.argv[2]).write_text('{}')\n")
        (seed / "tools/check_feed.py").write_text("import pathlib, sys\nsys.exit('bad' in pathlib.Path(sys.argv[1]).read_text())\n")
        (seed / "tools/tests/test_x.py").write_text("import unittest\n\n\nclass X(unittest.TestCase):\n    def test(self):\n        pass\n")
        (seed / ".gitignore").write_text("__pycache__/\n")
        cls.git(seed, "add", "-A")
        cls.git(seed, "commit", "-q", "-m", "one")
        py = Path(sys.executable).as_posix()
        for name, code in (("gh", GH), ("git", GIT)):
            (cls.root / f"{name}.py").write_text(code, encoding="utf-8")
            (cls.root / "bin" / name).write_text(f'#!/usr/bin/env bash\nexec "{py}" "{(cls.root / name).as_posix()}.py" "$@"\n', newline="\n")
        (cls.root / "bin/python3").write_text(f'#!/usr/bin/env bash\nexec "{py}" "$@"\n', newline="\n")
        (cls.root / "bin/npm").write_text("#!/usr/bin/env bash\nexit 0\n", newline="\n")
        for f in (cls.root / "bin").iterdir():
            f.chmod(0o755)
        cls.day = (source_dates.dt.datetime.now(source_dates.dt.timezone.utc) + source_dates.dt.timedelta(hours=8)).strftime("%Y%m%d")

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    @staticmethod
    def git(cwd, *a):
        return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.org", "-c", "core.autocrlf=false", *a], cwd=cwd, capture_output=True, check=True, text=True).stdout.strip()

    def go(self, automerge, *prs, branches=(), no_merge=False, change=None):
        """The script on a fresh clone. prs: (branch, state[, fork[, changed file]]). Returns (exit code, what it pushed, merged and labelled, output)."""
        sim = Path(tempfile.mkdtemp(dir=self.root))
        self.git(self.root, "clone", "-q", "--bare", "seed", str(sim / "origin.git"))
        self.git(sim, "clone", "-q", "origin.git", "work")
        for k, v in (("user.name", "t"), ("user.email", "t@example.org"), ("core.autocrlf", "false")):
            self.git(sim / "work", "config", k, v)
        head = self.git(sim / "work", "rev-parse", "HEAD")
        for b in branches:
            self.git(sim / "origin.git", "branch", b)
        if change:                      # what the date check does instead
            self.git(self.root, "clone", "-q", str(sim / "origin.git"), str(sim / "edit"))
            (sim / "edit/tools/source_dates.py").write_text(self.SOURCE + change)
            self.git(sim / "edit", "commit", "-qam", "two")
            self.git(sim / "origin.git", "fetch", "-q", str(sim / "edit"), "main:main")
        (sim / "prs").write_text(json.dumps([{"headRefName": b, "state": "CLOSED" if st == "SUPERSEDED" else st, "number": 40 + i, "headRefOid": head, "isCrossRepository": bool(more and more[0]), "labels": [{"name": "superseded"}] if st == "SUPERSEDED" else [],
                                              "files": [{"path": p} for p in more[1:]]} for i, (b, st, *more) in enumerate(prs)]))
        if no_merge:
            (sim / "no_merge").touch()
        bash = find_bash()
        env = {**os.environ, "SIM": sim.as_posix(), "REAL_GIT": shutil.which("git"), "GITHUB_ACTIONS": "true", "RUNNER_TEMP": sim.as_posix(), "FEED_AUTOMERGE": automerge, "PYTHONUTF8": "1"}
        r = subprocess.run([bash, "-c", 'b="$1"; if command -v cygpath >/dev/null; then b="$(cygpath "$b")"; fi; PATH="$b:$PATH"; exec bash tools/dates_daily.sh', "x", (self.root / "bin").as_posix()],
                           cwd=sim / "work", env=env, capture_output=True, text=True, encoding="utf-8", errors="replace")
        log = (sim / "log").read_text(encoding="utf-8").splitlines()
        return r.returncode, [re.sub(r"^gh pr ", "", x).split(" ")[0] + " " + x.split()[-1] for x in log if re.match("push|gh pr (merge|edit|close)", x)], r.stdout + r.stderr

    def check(self, want, *a, **k):
        code, did, out = self.go(*a, **k)
        self.assertEqual((code, did), want, out)

    def test_automatic_merging_off_leaves_it_to_the_owner(self):
        self.check((0, [f"push auto/dates-{self.day}", "edit needs-owner"]), "off")

    def test_automatic_merging_on_merges(self):
        self.check((0, [f"push auto/dates-{self.day}", "merge 50"]), "on")
        self.check((0, [f"push auto/dates-{self.day}-2", "merge 50"]), "on", (f"auto/dates-{self.day}", "MERGED"))
        self.check((1, [f"push auto/dates-{self.day}", "merge 50"]), "on", no_merge=True)

    def test_an_open_dates_pr_waits_or_is_made_again(self):
        pr, b = ("auto/dates-20261201", "OPEN"), ["auto/dates-20261201"]
        self.check((0, []), "off", pr, branches=b)
        again = ["edit superseded", "close 40"]
        self.check((0, [*again, f"push auto/dates-{self.day}", "merge 50"]), "on", pr, branches=b)
        # made this morning, then the VM came in first and was merged: the next run does it again under a new name
        mine, vm = f"auto/dates-{self.day}", f"auto/vm-{self.day}"
        self.check((0, []), "on", (mine, "OPEN"), (vm, "OPEN"), branches=[mine, vm])
        self.check((0, [*again, f"push {mine}-2", "merge 50"]), "on", (mine, "OPEN"), (vm, "MERGED"), branches=[mine, vm])

    def test_closed_today_is_a_no(self):
        self.check((0, []), "on", (f"auto/dates-{self.day}", "CLOSED"))
        self.check((0, [f"push auto/dates-{self.day}-2", "merge 50"]), "on", (f"auto/dates-{self.day}", "SUPERSEDED"))

    def test_a_feed_that_fails_its_check_is_not_pushed(self):
        for n in ("muse", "vm"):
            self.check((1, []), "on", change=f"pathlib.Path('src/data/feed-{n}.json').write_text('bad')\n")

    def test_another_file_changed_means_nothing_is_pushed(self):
        self.check((1, []), "on", change="pathlib.Path('tools/other.py').write_text('x')\n")

    def test_todays_feed_branch_goes_first(self):
        vm = f"auto/vm-{self.day}"
        self.check((0, []), "on", branches=[vm])                                       # pushed, no PR yet
        self.check((0, [f"push auto/dates-{self.day}", "merge 50"]), "on", (vm, "MERGED"), branches=[vm])
        # it arrives while the pages are being read
        late = f"import os, subprocess\nsubprocess.run([os.environ['REAL_GIT'], '--git-dir', os.environ['SIM'] + '/origin.git', 'branch', '-f', '{vm}', 'main'], check=True)\n"
        self.check((0, []), "on", change=late)

    def test_main_moved_while_the_pages_were_read(self):
        def moved(path):
            return ("import os, subprocess\nS, G = os.environ['SIM'], os.environ['REAL_GIT']\n"
                    "if pathlib.Path(S, 'other').exists():          # it is called for each feed\n    raise SystemExit\n"
                    "subprocess.run([G, 'clone', '-q', S + '/origin.git', S + '/other'], check=True)\n"
                    f"pathlib.Path(S, 'other', '{path}').write_text('[1]\\n')\n"
                    "g = [G, '-C', S + '/other', '-c', 'user.name=t', '-c', 'user.email=t@example.org']\n"
                    "subprocess.run([*g, 'add', '-A'], check=True)\nsubprocess.run([*g, 'commit', '-qm', 'three'], check=True)\nsubprocess.run([G, '--git-dir', S + '/origin.git', 'fetch', '-q', S + '/other', 'main:main'], check=True)\n")
        self.check((0, []), "on", change=moved("src/data/feed-vm.json"))
        self.check((0, [f"push auto/dates-{self.day}", "merge 50"]), "on", change=moved("README.md"))

    def test_forks_do_not_count_and_a_pr_made_by_hand_does(self):
        mine = [f"push auto/dates-{self.day}", "merge 50"]
        self.check((0, mine), "on", ("auto/dates-x", "OPEN", True), (f"auto/dates-{self.day}", "CLOSED", True), ("patch-1", "OPEN", True, "src/data/feed-vm.json"))
        self.check((0, mine), "on", ("claude/x", "OPEN", False, "README.md"))
        self.check((0, [mine[0], "edit needs-owner"]), "on", ("claude/x", "OPEN", False, "README.md", "src/data/feed-vm.json"))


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
