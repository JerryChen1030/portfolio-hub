#!/usr/bin/env bash
# Merge gate for one automated feed branch (W-0430). Runs from a checkout of main, inside the
# feed-auto workflow; the gate's own code always comes from main, never from the branch.
#
# Usage: tools/feed_gate.sh <vm|muse|events> <branch>
#
# Stops quietly when a PR from the branch was closed without merging (the owner said no), or was
# merged and the branch has no newer commit.
# Merges (squash, pinned to the checked head) only when ALL hold, and only when the repo variable
# FEED_AUTOMERGE is "on":
#   1. the branch changes exactly one file, src/data/feed-<source>.json
#   2. the branch is auto/<source>-<today, Asia/Taipei, YYYYMMDD>
#   3. the feed file did not change on main since the branch was made (what was checked is what gets merged;
#      main may have moved in other files)
#   4. no PR from this branch was merged before (one merge per source per day)
#   5. no open PR from a non-auto branch changes the same file
#   6. tools/check_feed.py passes (events: tools/check_events.py; both run from main against the branch's file)
#   7. npm run build passes with main plus the branch's file
#   8. the branch head commit has an "unclassified=N" line (muse; written by the workflow). Those N items
#      were left out of the file and are listed in one issue; they do not stop the rest. The line is a format check,
#      not proof of who made the branch: anyone who can push to this repository can write it.
# Otherwise the PR stays open with the label needs-owner and one comment per head commit with the reasons.
set -euo pipefail

SRC="${1:?source vm|muse|events}"
BRANCH="${2:?branch}"
CHECK=tools/check_feed.py
case "$SRC" in vm|muse) ;; events) CHECK=tools/check_events.py ;; *) echo "feed_gate: unknown source $SRC" >&2; exit 2 ;; esac
FILE="src/data/feed-$SRC.json"
TODAY="$(TZ=Asia/Taipei date +%Y%m%d)"
reasons=()

git fetch -q origin main "refs/heads/$BRANCH:refs/remotes/origin/$BRANCH"
HEAD_SHA="$(git rev-parse "origin/$BRANCH")"

closed="$(gh pr list --state closed --head "$BRANCH" --json state --jq '[.[] | select(.state == "CLOSED")] | length')"
if [ "$closed" != "0" ]; then
  echo "feed_gate: a PR from $BRANCH was closed without merging; not reopening"
  exit 0
fi
merged_same="$(gh pr list --state merged --head "$BRANCH" --json headRefOid --jq "[.[] | select(.headRefOid == \"$HEAD_SHA\")] | length")"
if [ "$merged_same" != "0" ]; then
  echo "feed_gate: $BRANCH at $HEAD_SHA was already merged; done"
  exit 0
fi

changed="$(git diff --name-only --no-renames "origin/main...origin/$BRANCH")"
if [ "$changed" != "$FILE" ]; then
  reasons+=("changes other files than $FILE: $(echo "$changed" | tr '\n' ' ')")
fi
if [ "$BRANCH" != "auto/$SRC-$TODAY" ]; then
  reasons+=("branch is not auto/$SRC-$TODAY")
fi
mb="$(git merge-base origin/main "origin/$BRANCH" || true)"
if [ -z "$mb" ]; then
  reasons+=("branch has no common history with main")
elif ! git diff --quiet "$mb" origin/main -- "$FILE"; then
  reasons+=("$FILE changed on main after the branch was made; what was checked may differ from the merge result")
fi
merged="$(gh pr list --state merged --head "$BRANCH" --json number --jq 'length')"
if [ "$merged" != "0" ]; then
  reasons+=("a PR from $BRANCH was already merged today; one merge per source per day")
fi
manual="$(gh pr list --state open --json headRefName,files \
  --jq "[.[] | select(.headRefName | startswith(\"auto/\") | not) | select(any(.files[]; .path == \"$FILE\"))] | length")"
if [ "$manual" != "0" ]; then
  reasons+=("an open non-auto PR also changes $FILE")
fi

if [ "$changed" = "$FILE" ]; then
  git show "origin/$BRANCH:$FILE" > "$FILE"
  if ! python3 "$CHECK" "$FILE" --base-ref origin/main; then
    reasons+=("$(basename "$CHECK" .py) failed (check names and ids are in the workflow log)")
  fi
  if ! npm run build > "$RUNNER_TEMP/build_$SRC.txt" 2>&1; then
    tail -40 "$RUNNER_TEMP/build_$SRC.txt"
    reasons+=("npm run build failed")
  fi
  git checkout -- "$FILE"
fi
if [ "$SRC" = "muse" ]; then
  n="$(git log -1 --format=%B "origin/$BRANCH" | sed -nE 's/^unclassified=([0-9]+)$/\1/p' | head -n 1)"
  if [ -z "$n" ]; then
    reasons+=("head commit has no unclassified=N line (not made by feed-auto)")
  elif [ "$n" != "0" ]; then
    echo "feed_gate: $n new Muse item(s) were left out and are listed in an issue"
  fi
fi

pr="$(gh pr list --state open --head "$BRANCH" --json number --jq '.[0].number // empty')"
if [ -z "$pr" ]; then
  if ! gh pr create --base main --head "$BRANCH" --title "feed($SRC): $TODAY" \
      --body "Automated $FILE update (W-0430, W-0460). Merged by the feed-auto workflow only when every gate in tools/feed_gate.sh passes."; then
    echo "::error::gh pr create failed; check Settings > Actions > General > 'Allow GitHub Actions to create and approve pull requests'"
    exit 1
  fi
  pr="$(gh pr list --state open --head "$BRANCH" --json number --jq '.[0].number')"
fi

if [ "${#reasons[@]}" -eq 0 ] && [ "${FEED_AUTOMERGE:-off}" = "on" ]; then
  if gh pr merge "$pr" --squash --match-head-commit "$HEAD_SHA"; then
    echo "feed_gate: merged #$pr ($HEAD_SHA)"
    exit 0
  fi
  reasons+=("gh pr merge failed (branch protection or a newer push)")
fi
if [ "${#reasons[@]}" -eq 0 ]; then
  reasons+=("all gates passed; automatic merge is off (FEED_AUTOMERGE is not on), so the owner merges")
fi
gh label create needs-owner --color B60205 --description "Automated PR that needs the owner" 2>/dev/null || true
gh pr edit "$pr" --add-label needs-owner
marker="<!-- feed_gate $HEAD_SHA -->"
body="$marker"$'\n'"feed_gate did not merge this PR (head ${HEAD_SHA:0:7}):"
for r in "${reasons[@]}"; do body+=$'\n'"- $r"; done
seen="$(gh pr view "$pr" --json comments --jq "[.comments[] | select(.body | startswith(\"$marker\"))] | length")"
if [ "$seen" = "0" ]; then
  gh pr comment "$pr" --body "$body"
fi
echo "$body"
