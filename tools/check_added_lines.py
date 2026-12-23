"""Read a diff on stdin; exit 1 when an added line holds a key, ID number, email, phone or local path (names only are printed)."""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from check_feed import EMAIL, LOCAL_PATH, NATIONAL_ID, PHONE, SECRET  # noqa: E402

RULES = {"secret": SECRET, "national_id": NATIONAL_ID, "email": EMAIL, "phone": PHONE, "local_path": LOCAL_PATH}
URL = re.compile(r"https?://[^\s\"')\]]+")   # digits and paths inside a web address are not a phone or a local path


def findings(diff):
    added = [x[1:] for x in diff.splitlines() if x.startswith("+") and not x.startswith("+++")]
    return sorted({n for x in added for n, rx in RULES.items()
                   if rx.search(x if n in ("secret", "national_id", "email") else URL.sub("", x))})


if __name__ == "__main__":
    bad = findings(sys.stdin.buffer.read().decode("utf-8", "replace"))
    print("check_added_lines:", "FAIL " + " ".join(bad) if bad else "PASS")
    sys.exit(1 if bad else 0)
