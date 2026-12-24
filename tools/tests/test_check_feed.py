"""Tests for tools/check_feed.py and tools/auto_muse_feed.py (W-0430). Run: python -m unittest discover -s tools/tests"""
import datetime as dt
import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import auto_muse_feed  # noqa: E402
import check_feed  # noqa: E402
import import_vm_brief  # noqa: E402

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
        out, unclassified, skipped, _ = auto_muse_feed.build(export, current, TODAY, refresh=True)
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
        out, _, _, _ = auto_muse_feed.build(export, current, TODAY, refresh=True)
        self.assertEqual([(e["kind"], e["title"]) for e in out], [("report", "r")])

    def test_future_year_only_is_skipped(self):
        current = [item(1, id="m001", kind="report")]
        export = [{"kind": "report", "url": "https://example.org/a/1", "title": "r", "summary": "s",
                   "published": "2027", "institution": "WEF"}]
        out, _, skipped, _ = auto_muse_feed.build(export, current, TODAY)
        self.assertEqual(out, [])
        self.assertEqual(len(skipped), 1)


class AutoMuseSelfClassifiedTest(unittest.TestCase):
    """New urls that carry their own classification (owner choice 2026-12-16)."""

    @classmethod
    def setUpClass(cls):
        cls.tax = auto_muse_feed.load_taxonomy()

    def new(self, **kw):
        x = {"kind": "entry", "url": "https://example.org/new", "title": "新條目", "summary": "s",
             "date": "2026-12-12", "source": "ILO", "line": "intl", "tags": ["勞動市場統計"], "doc_type": "研究報告"}
        x.update(kw)
        return x

    def run_one(self, x, current=None):
        current = current if current is not None else [item(1, id="m010")]
        return auto_muse_feed.build([x], current, TODAY, self.tax)

    def test_valid_own_class_is_added_with_next_id(self):
        out, unclassified, _, selfc = self.run_one(self.new())
        self.assertEqual(unclassified, [])
        new = [e for e in out if e["url"] == "https://example.org/new"]
        self.assertEqual(len(new), 1)
        self.assertEqual((new[0]["id"], new[0]["line"], new[0]["tags"], new[0]["doc_type"]),
                         ("m011", "intl", ["勞動市場統計"], "研究報告"))
        self.assertNotIn("region", new[0])
        self.assertEqual([c["id"] for c in selfc], ["m011"])

    def test_two_new_items_get_consecutive_ids(self):
        a, b = self.new(), self.new(url="https://example.org/new2")
        out, _, _, selfc = auto_muse_feed.build([a, b], [item(1, id="m010")], TODAY, self.tax)
        self.assertEqual([c["id"] for c in selfc], ["m011", "m012"])

    def test_gov_region_kept_and_validated(self):
        out, unclassified, _, _ = self.run_one(self.new(line="gov", region="日本"))
        self.assertEqual(unclassified, [])
        self.assertEqual([e.get("region") for e in out if e["url"].endswith("/new")], ["日本"])
        for line, region, want in (("gov", "菲律賓", "東南亞"), ("gov", "比利時", "歐盟成員國"), ("gov", "火星", None),
                                   ("intl", "日本", None)):
            out, unclassified, _, selfc = self.run_one(self.new(line=line, region=region))
            self.assertEqual((unclassified, len(selfc)), ([], 1))
            self.assertEqual([e.get("region") for e in out if e["url"].endswith("/new")], [want])

    def test_existing_entry_is_left_as_it_is(self):
        current = [item(1, id="m010", summary="站上讀過並清理過的摘要。")]
        x = self.new(url="https://example.org/a/1", title="匯出標題", summary="風險低。匯出摘要。")
        self.assertEqual(self.run_one(x, current)[0], current)

    def test_advice_and_notes_are_cut_from_a_new_summary(self):
        x = self.new(summary="韓國公布新制。台灣可比照先審後補。公告未載名額。明年上路；引用時以時程為限。來源：ILO")
        out, _, _, _ = self.run_one(x)
        self.assertEqual([e["summary"] for e in out if e["url"].endswith("/new")], ["韓國公布新制。明年上路。"])
        out, unclassified, _, _ = self.run_one(self.new(summary="台灣可比照。"))
        self.assertEqual(len(unclassified), 1)

    def test_hand_made_class_and_skip_list(self):
        x = {k: v for k, v in self.new().items() if k not in ("line", "tags", "doc_type")}
        c = {"https://www.example.org/new/": {"line": "intl", "tags": ["就業服務"], "doc_type": "新聞"}}
        out, unclassified, _, _ = auto_muse_feed.build([x], [], TODAY, self.tax, c)
        self.assertEqual((len(out), unclassified), (1, []))
        out, unclassified, skipped, _ = auto_muse_feed.build([x], [], TODAY, self.tax, c, [x["url"]])
        self.assertEqual((out, unclassified, len(skipped)), ([], [], 1))

    def test_advice_blocks_the_check(self):
        self.assertIn("worknote", checks([item(1, summary="台灣可參考此作法。")])[1])
        self.assertEqual(checks([item(1, summary="性別中立職務評價制度上路。")])[1], [])

    def test_invalid_values_fall_back_to_unclassified(self):
        bads = [
            self.new(line="xx"),
            self.new(doc_type="影片"),          # in ALL_DOC_TYPES but not a feed doc type
            self.new(tags=["不存在的標籤"]),
            self.new(tags=[]),
            self.new(tags="勞動市場統計"),
            self.new(tags=["勞動市場統計", "勞動市場統計"]),
            self.new(tags=["勞動市場統計", "就業服務", "創業", "社會保障", "青年就業"]),
            {k: v for k, v in self.new().items() if k != "line"},
        ]
        for x in bads:
            out, unclassified, _, selfc = self.run_one(x)
            self.assertEqual(len(unclassified), 1, x)
            self.assertEqual(selfc, [], x)
            self.assertFalse([e for e in out if e.get("url") == "https://example.org/new"], x)

    def test_existing_url_keeps_site_class_over_export_class(self):
        current = [item(1, id="m010", line="tw", tags=["a"], doc_type="政策計畫")]
        x = self.new(url="https://example.org/a/1/", line="aitech", tags=["AI 代理"], doc_type="新聞")
        out, _, _, selfc = auto_muse_feed.build([x], current, TODAY, self.tax)
        self.assertEqual((out[0]["id"], out[0]["line"], out[0]["doc_type"]), ("m010", "tw", "政策計畫"))
        self.assertEqual(selfc, [])

    def test_without_taxonomy_new_urls_stay_unclassified(self):
        out, unclassified, _, selfc = auto_muse_feed.build([self.new()], [item(1, id="m010")], TODAY)
        self.assertEqual((len(unclassified), selfc), (1, []))


class ImportVmBriefTest(unittest.TestCase):
    """Only items whose fact check passed may reach the public site (2026-12-22)."""

    def run_days(self, items, faith, gate="PASS", current=(), skip=()):
        with tempfile.TemporaryDirectory() as t:
            d = Path(t) / "2026-12-15"
            d.mkdir()
            (d / "gate_report.json").write_text(json.dumps({"overall": gate}), encoding="utf-8")
            sel = {"selected": items}
            if faith is not None:
                sel["faith"] = faith
            (d / "selection.json").write_text(json.dumps(sel), encoding="utf-8")
            cls = {f"https://example.org/n/{i}": {"line": "intl", "tags": [], "doc_type": "新聞"} for i in range(9)}
            return import_vm_brief.build(Path(t), cls, list(current), TODAY, skip)

    def brief(self, i, extra=""):
        return {"id": f"2026-12-15#{i}", "url": f"https://example.org/n/{i}", "title": f"標題{i}", "source_name": "ILO",
                "summary": "【ILO 12月14日】國際勞工組織發布新的就業展望，說明各國青年就業情形與技能需求變化，並列出後續工作重點。" + extra}

    def test_only_checked_items_are_taken(self):
        items = [self.brief(i) for i in range(5)]
        faith = {"details": [{"idx": 0, "verdict": "符合", "kept": True}, {"idx": 1, "verdict": "無法檢查", "kept": False},
                             {"idx": 2, "verdict": "不符", "kept": False}, {"idx": 3, "verdict": "符合", "kept": True}],
                 "annotated": {"3": "x"}}
        out, _, _ = self.run_days(items, faith)
        self.assertEqual([e["url"] for e in out], ["https://example.org/n/0"])
        self.assertEqual(self.run_days(items, None)[0], [])
        self.assertEqual(self.run_days(items, faith, gate="FAIL")[0], [])

    def test_a_bad_item_goes_and_the_rest_stays(self):
        items = [self.brief(0, "評級：P0。"), self.brief(1), self.brief(2, "聯絡 02-2345-6789。"), self.brief(3, "sk-or-v1-" + "a" * 30)]
        faith = {"details": [{"idx": i, "verdict": "符合", "kept": True} for i in range(4)]}
        out, skipped, _ = self.run_days(items, faith)
        self.assertEqual([e["url"] for e in out], ["https://example.org/n/1"])
        self.assertEqual(len(skipped), 3)

    def test_site_entries_stay_and_skip_list_is_honoured(self):
        faith = {"details": [{"idx": 0, "verdict": "符合", "kept": True}, {"idx": 1, "verdict": "符合", "kept": True}]}
        old = item(1, id="vm-old", url="https://www.example.org/n/0/")
        out, _, unclassified = self.run_days([self.brief(0), self.brief(1)], faith, current=[old], skip=["https://example.org/n/1"])
        self.assertEqual((out, unclassified), ([old], []))


class BothPassedTest(unittest.TestCase):
    """Items outside the brief reach the site only when both checkers passed that very summary (DR-20261001-987)."""
    DAY = "2026-12-15"
    SUM = "國際勞工組織發布新的就業展望，說明各國青年就業情形與技能需求變化，並列出後續工作重點與時程安排。"

    def draft(self, i, **k):
        return {"line": "cross", "title": f"國際勞工組織發布青年就業展望{i}", "summary": self.SUM, "url": f"https://www.example.org/c/{i}/?utm_source=x",
                "source_name": "國際勞工組織", "source_date": "2026-12-14", "topic": "青年就業", **k}

    def run_day(self, drafts, states, check=None, selected=(), faith=None, day_in_file=None, current=(), not_selected=(), place="workspace"):
        with tempfile.TemporaryDirectory() as t:
            root = Path(t)
            out, full, dr = root / "brief" / "out" / self.DAY, root / "full_list" / self.DAY, root / place / "fiveline" / "drafts" / self.DAY
            for p in (out, full, dr):
                p.mkdir(parents=True)
            (out / "gate_report.json").write_text('{"overall": "PASS"}', encoding="utf-8")
            (out / "selection.json").write_text(json.dumps({"selected": list(selected), "not_selected": list(not_selected), "faith": faith}), encoding="utf-8")
            (dr / "items.json").write_text(json.dumps(drafts), encoding="utf-8")
            rows = [{"k": import_vm_brief.url_key(str(d["url"])), "h": hashlib.sha256(d["summary"].encode()).hexdigest()[:16], "state": s} for d, s in zip(drafts, states)]
            if check != "missing":
                (full / "item_check.json").write_text(check or json.dumps({"day": day_in_file or self.DAY, "items": rows}), encoding="utf-8")
            return import_vm_brief.build(root / "brief" / "out", {}, list(current), TODAY, auto=import_vm_brief.classify)

    def test_only_both_passed(self):
        out, _, _ = self.run_day([self.draft(i) for i in range(4)], ["兩位都過", "可疑", "只有一位核過", "沒核到"])
        self.assertEqual([(e["title"][-1], e["line"], e["tags"], e["date"]) for e in out], [("0", "intl", ["青年就業"], "2026-12-14")])
        self.assertEqual(checks(out)[1], [])

    def test_day_off_drafts_are_found(self):
        self.assertEqual(len(self.run_day([self.draft(0)], ["兩位都過"], place="weekend")[0]), 1)

    def test_summary_changed_after_the_check(self):
        d = self.draft(0)
        rows = json.dumps({"day": self.DAY, "items": [{"k": "example.org/c/0", "h": hashlib.sha256(b"old").hexdigest()[:16], "state": "兩位都過"}]})
        self.assertEqual(self.run_day([d], [None], check=rows)[0], [])

    def test_no_file_broken_file_or_another_day(self):
        for k in ({"check": "missing"}, {"check": "{"}, {"check": "[]"}, {"check": '{"day": "2026-12-15", "items": [1]}'}, {"day_in_file": "2026-12-14"}):
            self.assertEqual(self.run_day([self.draft(0)], ["兩位都過"], **k)[0], [], k)

    def test_note_sentence_is_cut_and_a_secret_drops_the_item(self):
        out, skipped, _ = self.run_day([self.draft(0, summary=self.SUM + "可供我國參考。"), self.draft(1, summary=self.SUM + "sk-or-v1-" + "a" * 30)], ["兩位都過"] * 2)
        self.assertEqual([e["summary"] for e in out], [self.SUM])
        self.assertEqual(len(skipped), 1)

    def test_brief_says_wrong_wins_and_no_url_twice(self):
        sel = [{"id": f"{self.DAY}#{i}", "url": f"https://example.org/c/{i}", "title": "國際勞工組織談青年就業", "summary": self.SUM, "source_name": "ILO"} for i in range(3)]
        faith = {"details": [{"idx": 0, "verdict": "符合", "kept": True}, {"idx": 1, "verdict": "不符", "kept": False}, {"idx": 2, "verdict": "無法檢查", "kept": False}]}
        out, _, _ = self.run_day([self.draft(i) for i in range(3)], ["兩位都過"] * 3, selected=sel, faith=faith)
        self.assertEqual(sorted(e["url"].split("/c/")[1][0] for e in out), ["0", "2"])

    def test_what_the_brief_dropped_does_not_come_back(self):
        left = [{"id": f"{self.DAY}#{i}", "url": f"https://example.org/c/{i}", "title": "t", "reason": r} for i, r in enumerate(
            ("個資或機密：phone", "禁用詞：待補", "忠實度複核剔除：第一位不符；第二位不符", "同類則數已滿", "x", "禁用詞：ChatGPT", "內容命中 SECRET_RE"))]
        out, skipped, _ = self.run_day([self.draft(i) for i in range(7)], ["兩位都過"] * 7, not_selected=left, faith={"hard_dropped": {"4": "部分不符"}})
        self.assertEqual([e["url"].split("/c/")[1][0] for e in out], ["3", "5"])
        self.assertEqual(len(skipped), 5)

    def test_one_broken_record_costs_only_itself(self):
        bad = [self.draft(1, title=None), self.draft(2, url=5), self.draft(3, url="https://[bad/a"), self.draft(4, summary="")]
        self.assertEqual([e["title"][-1] for e in self.run_day([self.draft(0), *bad], ["兩位都過"] * 5)[0]], ["0"])

    def test_same_page_twice_in_a_day(self):
        twin = self.draft(0, url="https://example.org/c/0?utm_source_platform=x")
        out, _, _ = self.run_day([self.draft(0), twin], ["兩位都過"] * 2)
        self.assertEqual(checks(out)[1], [])

    def test_the_brief_goes_first_when_there_are_too_many(self):
        sel = [{"id": f"{self.DAY}#0", "url": "https://example.org/b/0", "title": "國際勞工組織談青年就業", "summary": self.SUM, "source_name": "ILO"}]
        n = check_feed.MAX_ADDED
        out, _, _ = self.run_day([self.draft(i) for i in range(n)], ["兩位都過"] * n, selected=sel, faith={"details": [{"idx": 0, "verdict": "符合", "kept": True}]})
        self.assertIn("https://example.org/b/0", [e["url"] for e in out])
        self.assertEqual(len(out), n)

    def test_judgement_sentence_is_cut(self):
        for s in ("這項做法可作為我國推動定額進用的參考。", "輿情風險等級為中。", "供臺灣政策參考。", "與勞發署就業服務業務直接相關。"):
            self.assertEqual([e["summary"] for e in self.run_day([self.draft(0, summary=self.SUM + s)], ["兩位都過"])[0]], [self.SUM], s)
        self.assertEqual(import_vm_brief.clean("會議時間未載明於公告。"), "會議時間未載明於公告。")

    def test_never_more_than_the_gate_allows(self):
        out, skipped, _ = self.run_day([self.draft(i) for i in range(check_feed.MAX_ADDED + 5)], ["兩位都過"] * (check_feed.MAX_ADDED + 5))
        self.assertEqual((len(out), len(skipped)), (check_feed.MAX_ADDED, 5))


if __name__ == "__main__":
    unittest.main()
