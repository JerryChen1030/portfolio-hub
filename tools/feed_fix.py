"""Corrections that must survive a rebuild of the feed files (W-0460-16).

feed-muse.json, feed-vm.json, feed-weekly.json, feed-apec.json and feed-research.json are written by importers. A correction made
in those files is lost the next time an importer runs, so corrections live here and every importer calls apply() last:

  tools/feed_fixes.json   {"<normalized url>": {"set": {"title": ..., "summary": ..., "source": ...}, "why": "..."}}
                          text read against the original article by a person or by Claude; "summary": "" takes a bad summary away.
                          "line", "tags" and "doc_type" correct the category; they are set before the text rules run, and a line
                          other than "gov" has no region
  tools/feed_dates.json   {"<normalized url>": {"date": "2026-11-04", "via": ...} or {"kind": "captured", ...}}   (source_dates.py)
  tools/feed_text.py      rules for numerals, economies, currencies and short names; not run on a field that a fix has set
  summary_problem()       a summary that repeats the title or says nothing is not shown; the entry itself stays

Nothing here removes an entry or changes its link. apply() gives the same result when it is run again.

Usage: python -I tools/feed_fix.py [--check] [--report <out.json>]
  applies everything to the feed files as they are (no importer input needed); --check writes nothing and exits 1 when a file would change.
"""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from check_feed import norm_url  # noqa: E402
from feed_text import say_where, summary_problem, tidy, warnings  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
FIXES, DATES = ROOT / "tools" / "feed_fixes.json", ROOT / "tools" / "feed_dates.json"
FEEDS = {"muse": 1, "vm": 1, "weekly": 2, "apec": 1, "research": 1}         # file -> JSON indent, as its importer writes it
CATEGORY = ("line", "tags", "doc_type")
FIELDS = {"title", "summary", "source", "region", *CATEGORY}                   # "region": "" takes a wrong region away


def load(path):
    d = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    if not isinstance(d, dict):
        raise ValueError(f"{path.name}: expected a JSON object")
    return d


def apply(entries, fixes=None, dates=None):
    """The entries with every correction applied, and {"held": summaries not shown, "warnings": things to look at}."""
    fixes = load(FIXES) if fixes is None else fixes
    dates = load(DATES) if dates is None else dates
    held, warn = [], []
    for e in entries:
        key = norm_url(str(e.get("url") or ""))
        fix = fixes.get(key, {}).get("set", {})
        if set(fix) - FIELDS:
            raise ValueError(f"feed_fixes.json {key}: only {', '.join(sorted(FIELDS))} can be set")
        e.update({k: fix[k] for k in CATEGORY if k in fix})                    # the text rules read the line
        tidy(e)
        e.update({k: v for k, v in fix.items() if k not in CATEGORY})
        if fix.get("region") == "" or ("line" in fix and e["line"] != "gov"):
            e.pop("region", None)
        day = dates.get(key)
        if day and day.get("date"):
            e["date"] = day["date"]
            e.pop("dateKind", None)
        elif day and day.get("kind") == "captured":
            e["dateKind"] = "captured"
        why = summary_problem(e) if "summary" not in fix else ""
        if why:
            held.append({"id": e["id"], "url": e.get("url"), "title": e["title"], "why": why, "summary": e["summary"]})
            e["summary"] = ""
            if "title" not in fix:
                say_where(e)                # the economy may have been named in the summary only
        if not e.get("summary"):
            e.pop("summary", None) if e["id"].startswith("apec-") else e.update(summary="")
        warn += [{"id": e["id"], "title": e["title"], "what": w} for w in warnings(e)]
    return entries, {"held": held, "warnings": warn}


def say(rep):
    """The importer's own log line."""
    n = {}
    for w in rep["warnings"]:
        n[w["what"]] = n.get(w["what"], 0) + 1
    print(f"feed_fix: summaries held back {len(rep['held'])}; warnings {n}")
    for h in rep["held"]:
        print(f"  held {h['id']}: {h['why']}", file=sys.stderr)


def render(path, entries):
    """The text of a feed file after apply(), and the report."""
    rows, rep = apply(entries)
    weekly = path.stem == "feed-weekly"
    rows.sort(key=(lambda e: (e["date"], e["id"])) if weekly else (lambda e: e["date"]), reverse=True)
    return json.dumps(rows, ensure_ascii=False, indent=FEEDS[path.stem.removeprefix("feed-")]) + "\n", rep


def write_feed(path, entries):
    """How every importer writes its feed file."""
    text, rep = render(path, entries)
    path.write_text(text, encoding="utf-8", newline="\n")
    say(rep)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--report", type=Path)
    a = ap.parse_args(argv)
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    changed, rep = [], {}
    for name in FEEDS:
        f = ROOT / "src" / "data" / f"feed-{name}.json"
        before = f.read_text(encoding="utf-8")
        after, rep[name] = render(f, json.loads(before))
        if after != before:
            changed.append(name)
            if not a.check:
                f.write_text(after, encoding="utf-8", newline="\n")
        print(name, "changed" if after != before else "same", end="; ")
        say(rep[name])
    if a.report:
        a.report.write_text(json.dumps(rep, ensure_ascii=False, indent=1), encoding="utf-8")
    return 1 if a.check and changed else 0


if __name__ == "__main__":
    sys.exit(main())
