"""Tests for tools/check_feed.py and tools/auto_muse_feed.py (W-0430). Run: python -m unittest discover -s tools/tests"""
import datetime as dt
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import auto_muse_feed  # noqa: E402
import check_feed  # noqa: E402

TODAY = dt.date(2026, 12, 16)


def item(i, **kw):
    e = {"id": f"t{i}", "kind": "news", "line": "intl", "tags": ["x"], "doc_type": "新聞",
         "date": "2026-12-10", "source": "ILO", "title": f"標題 {i}",
         "summary": "國際勞工組織發布新的就業展望摘要。", "url": f"https://example.org/a/{i}"}
    e.update(kw)
    return e


def checks(head, base=None):
    r = check_feed.check(head, base or [], TODAY)
    return r, sorted({f["check"] for f in r["findings"]})


class CheckFeedTest(unittest.TestCase):
    def test_clean_pass(self):
        r, c = checks([item(1), item(2)])
        self.assertEqual(r["status"], "PASS")
        self.assertEqual(c, [])

    def test_missing_url(self):
        self.assertIn("missing_url", checks([item(1, url="")])[1])
        self.assertIn("missing_url", checks([item(1, url="ftp://x/y")])[1])

    def test_duplicate_url_normalized(self):
        _, c = checks([item(1, url="https://Example.org/a/1/"), item(2, url="https://example.org/a/1#x")])
        self.assertIn("duplicate_url", c)

    def test_duplicate_url_variants(self):
        a = check_feed.norm_url("https://www.example.org/news/1?utm_source=x&id=7")
        for b in ("http://example.org/news/1?id=7", "https://example.org/news/1/?id=7&fbclid=z",
                  "https://example.org/news/1/index.html?id=7", "https://EXAMPLE.org/news/1?id=7#top"):
            self.assertEqual(a, check_feed.norm_url(b), b)
        self.assertNotEqual(check_feed.norm_url("https://example.org/a?id=1"),
                            check_feed.norm_url("https://example.org/a?id=2"))

    def test_missing_date_only_for_non_report(self):
        self.assertIn("missing_date", checks([item(1, date="")])[1])
        self.assertEqual(checks([item(1, date="", kind="report")])[1], [])

    def test_future_date_each_precision(self):
        self.assertIn("future_date", checks([item(1, date="2026-12-17")])[1])
        self.assertIn("future_date", checks([item(1, date="2027")])[1])
        self.assertIn("future_date", checks([item(1, date="2027-01")])[1])
        self.assertEqual(checks([item(1, date="2026-12-16")])[1], [])
        self.assertEqual(checks([item(1, date="2026")])[1], [])

    def test_bad_date(self):
        self.assertIn("bad_date", checks([item(1, date="2026/12/10")])[1])
        self.assertIn("bad_date", checks([item(1, date="2026-02-30")])[1])

    def test_email(self):
        self.assertIn("email", checks([item(1, summary="聯絡 someone@example.gov.tw 詢問。")])[1])

    def test_phone_and_not_dates_or_numbers(self):
        self.assertIn("phone", checks([item(1, summary="電話：02-2345-6789")])[1])
        self.assertIn("phone", checks([item(1, summary="請洽 +886 2 2345 6789")])[1])
        self.assertIn("phone", checks([item(1, summary="手機0912-345-678")])[1])
        self.assertIn("phone", checks([item(1, summary="受理電話044-202-7296")])[1])
        self.assertIn("phone", checks([item(1, summary="請洽(02)23456789")])[1])
        self.assertIn("phone", checks([item(1, summary="請洽 0223456789 詢問")])[1])
        self.assertEqual(checks([item(1, summary="經費 12023456789 元，編號 2023456789。")])[1], [])
        clean = "2026-12-10 公布，1,500 多家雇主、2.17 億個工作、0.5%，年增 6.9%。"
        self.assertEqual(checks([item(1, summary=clean)])[1], [])

    def test_local_path(self):
        for s in ("見 C:\\AI\\state\\x", "放在 /srv/wda/out", "G:/OneDrive/x", "file:///tmp/a"):
            self.assertIn("local_path", checks([item(1, summary=s)])[1], s)
        self.assertEqual(checks([item(1, url="https://example.org/home/news")])[1], [])

    def test_worknote(self):
        for s in ("部方回應待補。", "本則為單一媒體報導。", "風險：中", "10/8 已貼群組，風險：中。"):
            self.assertIn("worknote", checks([item(1, summary=s)])[1], s)

    def test_only_touched_items_block(self):
        old = item(1, summary="部方回應待補。")
        r, c = checks([old, item(2)], base=[old])
        self.assertEqual(c, [])
        self.assertEqual(len(r["baseline"]), 1)
        changed = dict(old, title="新標題")
        self.assertIn("worknote", checks([changed], base=[old])[1])

    def test_added_and_deleted_limits(self):
        base = [item(i) for i in range(10)]
        self.assertEqual(checks(base[5:], base=base)[1], [])          # 5 deleted is fine
        self.assertIn("too_many_deleted", checks(base[6:], base=base)[1])
        head = base + [item(100 + i) for i in range(60)]
        self.assertEqual(checks(head, base=base)[1], [])               # 60 added is fine
        self.assertIn("too_many_added", checks(head + [item(999)], base=base)[1])

    def test_bad_id(self):
        self.assertIn("bad_id", checks([item(1), item(1, url="https://example.org/z")])[1])

    def test_cli_rejects_other_files(self):
        self.assertEqual(check_feed.main(["src/data/entries.json"]), 2)


class FeedExceptionsTest(unittest.TestCase):
    PHONE_TEXT = "受理電話044-202-7296，期限內提出。"

    def ex(self, i="t1", chk="phone", field="summary", text="044-202-7296"):
        return {(i, chk, field, check_feed.match_hash(text))}

    def run_with(self, head, exceptions, base=None):
        r = check_feed.check(head, base or [], TODAY, exceptions)
        return r, sorted({f["check"] for f in r["findings"]})

    def test_exact_entry_excepts_the_finding(self):
        r, c = self.run_with([item(1, summary=self.PHONE_TEXT)], self.ex())
        self.assertEqual(c, [])
        self.assertEqual([x["check"] for x in r["excepted"]], ["phone"])
        self.assertEqual(r["unused_exceptions"], [])

    def test_changed_text_wrong_id_or_field_is_flagged_again(self):
        self.assertIn("phone", self.run_with([item(1, summary="受理電話044-202-7297")], self.ex())[1])
        self.assertIn("phone", self.run_with([item(2, summary=self.PHONE_TEXT)], self.ex())[1])
        self.assertIn("phone", self.run_with([item(1, title=self.PHONE_TEXT)], self.ex())[1])

    def test_second_match_in_same_field_still_blocks(self):
        two = self.PHONE_TEXT + "另洽 02-2345-6789。"
        self.assertIn("phone", self.run_with([item(1, summary=two)], self.ex())[1])

    def test_entry_does_not_cover_other_checks(self):
        s = self.PHONE_TEXT + "聯絡 someone@example.gov.tw。"
        self.assertEqual(self.run_with([item(1, summary=s)], self.ex())[1], ["email"])

    def test_unused_entry_is_reported(self):
        r, c = self.run_with([item(1)], self.ex())
        self.assertEqual(c, [])
        self.assertEqual(len(r["unused_exceptions"]), 1)

    def test_load_rejects_malformed_files(self):
        import json
        import tempfile
        good = {"id": "m1", "check": "phone", "field": "summary", "match_sha256_16": "0123456789abcdef",
                "reason": "r", "approved": "owner"}
        bad_rows = [dict(good, check="missing_url"), dict(good, match_sha256_16="XYZ"),
                    dict(good, extra="x"), {k: v for k, v in good.items() if k != "approved"},
                    dict(good, reason=" ")]
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "feed_exceptions.json"
            p.write_text(json.dumps({"exceptions": [good]}), encoding="utf-8")
            self.assertEqual(len(check_feed.load_exceptions(p)), 1)
            for row in bad_rows:
                p.write_text(json.dumps({"exceptions": [row]}), encoding="utf-8")
                with self.assertRaises(ValueError, msg=str(row)):
                    check_feed.load_exceptions(p)
            p.write_text("[]", encoding="utf-8")
            with self.assertRaises(ValueError):
                check_feed.load_exceptions(p)
            self.assertEqual(check_feed.load_exceptions(Path(d) / "absent.json"), set())

    def test_committed_exceptions_file_loads_and_covers_m250(self):
        ex = check_feed.load_exceptions()
        self.assertIn(("m250", "phone", "summary", check_feed.match_hash("044-202-7296")), ex)


class AutoMuseFeedTest(unittest.TestCase):
    def test_keeps_classification_by_url_and_lists_new(self):
        current = [item(1, id="m010", line="tw", tags=["a"], doc_type="政策計畫", region="日本")]
        export = [
            {"kind": "entry", "url": "https://example.org/a/1/", "title": "新標題", "summary": "新摘要",
             "date": "2026-12-11", "source": "ILO"},
            {"kind": "entry", "url": "https://example.org/new", "title": "新條目", "summary": "s",
             "date": "2026-12-12", "source": "ILO"},
            {"kind": "entry", "url": "https://example.org/future", "title": "f", "summary": "s",
             "date": "2026-12-20", "source": "ILO"},
        ]
        out, unclassified, skipped = auto_muse_feed.build(export, current, TODAY)
        self.assertEqual(len(out), 1)
        e = out[0]
        self.assertEqual((e["id"], e["line"], e["tags"], e["doc_type"], e["region"]),
                         ("m010", "tw", ["a"], "政策計畫", "日本"))
        self.assertEqual((e["title"], e["date"]), ("新標題", "2026-12-11"))
        self.assertEqual([u["url"] for u in unclassified], ["https://example.org/new"])
        self.assertEqual(len(skipped), 1)

    def test_report_wins_over_entry_with_same_url(self):
        current = [item(1, id="m001", kind="report")]
        export = [
            {"kind": "entry", "url": "https://example.org/a/1", "title": "e", "summary": "s",
             "date": "2026-12-11", "source": "ILO"},
            {"kind": "report", "url": "https://example.org/a/1", "title": "r", "summary": "s",
             "published": "2026-12-01", "institution": "ILO"},
        ]
        out, _, _ = auto_muse_feed.build(export, current, TODAY)
        self.assertEqual([(e["kind"], e["title"]) for e in out], [("report", "r")])

    def test_future_year_only_is_skipped(self):
        current = [item(1, id="m001", kind="report")]
        export = [{"kind": "report", "url": "https://example.org/a/1", "title": "r", "summary": "s",
                   "published": "2027", "institution": "WEF"}]
        out, _, skipped = auto_muse_feed.build(export, current, TODAY)
        self.assertEqual(out, [])
        self.assertEqual(len(skipped), 1)


if __name__ == "__main__":
    unittest.main()
