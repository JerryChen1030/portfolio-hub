"""Add the VM's checked events to src/data/feed-events.json (the /apec/ page). W-0460-03.

Input: events_auto.json written by the VM job apec_events.py (each item passed its own rules and two model reviewers).
Only adds: items already on the page are never changed or removed, an event the page already has (same link by check_events.norm_url, or check_events.same()) is skipped,
an item check_events.py would refuse (including a link that is not on a source site) is left out here instead of stopping the rest, and so is anything the owner took down before:
  - items that were once on --base-ref and are not any more (check_events.withdrawn), and links on tools/events_skip.json
  - links in the file given with --skip (the owner's PC passes the links added by closed, unmerged auto/events-* PRs)

Usage: python -I tools/import_events.py <events_auto.json> [--max 20] [--today YYYY-MM-DD] [--skip <file>] [--base-ref origin/main]
Prints one JSON line {"added": n, "same": n, "refused": [...]}, ASCII only (non-ASCII is escaped, so a narrow console code page cannot crash it). Exit code: 0 done, 2 input, history or skip list not readable (nothing is written).
"""
import argparse
import datetime as dt
import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import check_events  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
same = check_events.same         # one definition, shared with the checker


def merge(feed, new, today, limit, gone=(), skip=(), sites=None):
    add, dup, no = [], 0, []
    for v in new:
        if len(add) >= limit:
            break
        why = check_events.item_problem(v, feed["names"], today, sites) if isinstance(v, dict) else "not an object"
        if not why:
            why = check_events.blocked(v, gone, skip)
        if why:
            no.append(f"{check_events.show(v.get('u', '') if isinstance(v, dict) else v)}: {why}")
        elif any(check_events.norm_url(v["u"]) == check_events.norm_url(x["u"]) or same(v, x) for x in feed["events"] + add):
            dup += 1
        else:
            add.append({k: v[k] for k in check_events.KEYS} | {k: v[k] for k in check_events.OPT if v.get(k)})
    feed["events"] = sorted(feed["events"] + add, key=lambda v: v["d"], reverse=True)
    return {"added": len(add), "same": dup, "refused": no}


def main():
    p = argparse.ArgumentParser()
    p.add_argument("src", type=Path)
    p.add_argument("--max", type=int, default=check_events.MAX_ADDED)
    p.add_argument("--today", type=dt.date.fromisoformat, default=check_events.taipei_today())
    p.add_argument("--skip", type=Path, default=None)
    p.add_argument("--base-ref", default="origin/main")
    a = p.parse_args()
    f = ROOT / check_events.FILE
    try:
        feed, new = json.loads(f.read_text(encoding="utf-8")), json.loads(a.src.read_text(encoding="utf-8"))
        assert isinstance(new, list)
        gone = check_events.withdrawn(a.base_ref)
        skip = check_events.load_skip() + (check_events.load_skip(a.skip) if a.skip else [])
    except (OSError, ValueError, AssertionError, subprocess.CalledProcessError) as e:
        print(f"import_events: cannot read input: {type(e).__name__}", file=sys.stderr)
        return 2
    r = merge(feed, new, a.today, a.max, gone, skip, check_events.SOURCE_SITES)
    if r["added"]:
        f.write_text(json.dumps(feed, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(r, ensure_ascii=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
