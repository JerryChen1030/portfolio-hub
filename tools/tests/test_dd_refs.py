"""Links of the due diligence page (W-0467): cited documents in the comparison column, and link labels.

The linker is the JavaScript module the page itself uses, so node runs it here.
"""
import json
import re
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "src" / "data"

# Words that name a document. One left outside a link, and not part of a listed generic phrase, fails.
DOCWORD = re.compile(
    r"公約|議定書|建議書|條約|宣言|指導原則|綱領|指引|指令|協定|指標|倡議|原則|標準|規範|計畫|GRI|SDG"
    r"|(?<![A-Za-z0-9])[CPR]\d{3}|第\s*\d{1,3}(?:\s*、\s*\d{1,3})*\s*號"
)

RUNNER = """
import { linkify } from %s;
let raw = '';
for await (const chunk of process.stdin) raw += chunk;
const { texts, instruments, refs, items } = JSON.parse(raw);
process.stdout.write(JSON.stringify(texts.map(([text, self]) => linkify(text, { instruments, refs, items, self }))));
"""


def load(name):
    return json.loads((DATA / name).read_text(encoding="utf-8"))


def linkify(texts):
    """texts is a list of (text, row index)."""
    script = RUNNER % json.dumps((ROOT / "src" / "lib" / "ddRefs.mjs").as_uri())
    payload = {
        "texts": texts,
        "instruments": [{"code": x["code"], "url": x["url"]} for x in load("ilo_instruments.json")["instruments"]],
        "refs": load("due-diligence-refs.json")["refs"],
        "items": load("due-diligence.json")["items"],
    }
    done = subprocess.run(
        ["node", "--input-type=module", "-e", script],
        input=json.dumps(payload), capture_output=True, encoding="utf-8", check=True,
    )
    return json.loads(done.stdout)


class ComparisonColumn(unittest.TestCase):
    def test_every_cited_document_is_linked(self):
        items = load("due-diligence.json")["items"]
        generic = load("due-diligence-refs.json")["generic"]
        problems = []
        for row, out in zip(items, linkify([(x["i"], k) for k, x in enumerate(items)])):
            self.assertEqual("".join(s["t"] for s in out["segments"]), row["i"], row["n"])
            if out["missing"]:
                problems.append((row["n"], "no address for", out["missing"]))
            for part in (s["t"] for s in out["segments"] if "href" not in s):
                for phrase in generic:
                    part = part.replace(phrase, " ")
                found = [m.group(0) for m in DOCWORD.finditer(part)]
                if found:
                    problems.append((row["n"], "not linked", found))
        self.assertEqual(problems, [])

    def test_table_points_at_real_rows_and_codes(self):
        names = {x["n"] for x in load("due-diligence.json")["items"]}
        codes = {x["code"] for x in load("ilo_instruments.json")["instruments"]}
        for ref in load("due-diligence-refs.json")["refs"]:
            self.assertEqual(sum(k in ref for k in ("row", "url", "code")), 1, ref)
            if "row" in ref:
                self.assertIn(ref["row"], names)
            if "code" in ref:
                self.assertIn(ref["code"], codes)
            if "url" in ref:
                self.assertTrue(ref["url"].startswith("https://"), ref)

    def test_instrument_numbers(self):
        cases = {
            "可對照 ILO 第 100、111、190 號公約": ["C100", "C111", "C190"],
            "對應第 29 號公約及其議定書": ["C029", "P029"],
            "可對照第 111 號公約及第 162 號建議書": ["C111", "R162"],
            "條文引用 ILO 第 29 號與第 182 號公約": ["C029", "C182"],
            "可對照 ILO 第 193 號《平臺經濟尊嚴勞動公約》": ["C193"],
            "對應 ILO 第 188 號漁撈工作公約": ["C188"],
            "基本公約與 P029": [None, "P029"],
        }
        codes = {x["url"]: x["code"] for x in load("ilo_instruments.json")["instruments"]}
        for (text, want), out in zip(cases.items(), linkify([(t, 0) for t in cases])):
            got = [codes.get(s["href"]) for s in out["segments"] if "href" in s]
            self.assertEqual((got, out["missing"]), (want, []), text)

    def test_law_articles_and_official_letter_numbers_are_not_instruments(self):
        texts = [
            "就業服務法第 46 條第 1 項第 8 款至第 11 款",
            "總統華總一義字第 11200069341 號令修正公布",
            "勞職授字第 123 號函，公約施行法另有規定",
            "行政院第 29 號公告，公約另訂",
            "公報第 29 號",
        ]
        for text, out in zip(texts, linkify([(t, 0) for t in texts])):
            self.assertEqual([s for s in out["segments"] if "href" in s], [], text)
            self.assertEqual(out["missing"], [], text)

    def test_unknown_number_is_reported(self):
        self.assertEqual(linkify([("可對照 ILO 第 999 號公約", 0)])[0]["missing"], ["C999"])


class LinkLabels(unittest.TestCase):
    def test_every_extra_link_has_its_own_name(self):
        labels = load("due-diligence-link-labels.json")
        used = set()
        for row in load("due-diligence.json")["items"] + load("due-diligence-tools.json")["items"]:
            links = row.get("links", [])
            for url in links:
                self.assertIn(url, labels, row["n"])
            names = [labels[url] for url in links]
            self.assertEqual(len(names), len(set(names)), f"{row['n']}: {names}")
            used.update(links)
        self.assertEqual(sorted(set(labels) - used), [])


if __name__ == "__main__":
    unittest.main()
