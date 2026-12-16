#!/usr/bin/env bash
# Merge gate for one automated feed branch (W-0430). Runs from a checkout of main, inside the
# feed-auto workflow; the gate's own code always comes from main, never from the branch.
#
# Usage: tools/feed_gate.sh <vm|muse> <branch> [auto_muse_feed report.json]
#
# Merges (squash) only when ALL hold, and only when the repo variable FEED_AUTOMERGE is "on":
#   1. the branch changes exactly one file, src/data/feed-<source>.json
#   2. the branch is auto/<source>-<today, Asia/Taipei, YYYYMMDD>
#   3. no PR from this branch was merged before (one merge per source per day)
#   4. no open PR from a non-auto branch changes the same file
#   5. tools/check_feed.py passes (run from main against the branch's file)
#   6. npm run build passes with main plus the branch's file
#   7. auto_muse_feed left no unclassified item (muse only)
# Otherwise the PR stays open with the label needs-owner and a comment that lists the reasons.
set -euo pipefail

SRC="${1:?source vm|muse}"
BRANCH="${2:?branch}"
REPORT="${3:-}"
case "$SRC" in vm|muse) ;; *) echo "feed_gate: unknown source $SRC" >&2; exit 2 ;; esac
FILE="src/data/feed-$SRC.json"
TODAY="$(TZ=Asia/Taipei date +%Y%m%d)"
reasons=()

git fetch -q origin main "refs/heads/$BRANCH:refs/remotes/origin/$BRANCH"
HEAD_SHA="$(git rev-parse "origin/$BRANCH")"

changed="$(git diff --name-only --no-renames "origin/main...origin/$BRANCH")"
if [ "$changed" != "$FILE" ]; then
  reasons+=("changes other files than $FILE: $(echo "$changed" | tr '\n' ' ')")
fi
if [ "$BRANCH" != "auto/$SRC-$TODAY" ]; then
  reasons+=("branch is not auto/$SRC-$TODAY")
fi
merged="$(gh pr list --state merged --head "$BRANCH" --json number --jq 'length')"
open_pr="$(gh pr list --state open --head "$BRANCH" --json number --jq 'length')"
if [ "$merged" != "0" ] && [ "$open_pr" = "0" ] && \
   git diff --quiet origin/main "origin/$BRANCH" -- "$FILE"; then
  echo "feed_gate: $BRANCH was already merged and has nothing new; done"
  exit 0
fi
if [ "$merged" != "0" ]; then
  reasons+=("a PR from $BRANCH was already merged today")
fi
manual="$(gh pr list --state open --json headRefName,files \
  --jq "[.[] | select(.headRefName | startswith(\"auto/\") | not) | select(any(.files[]; .path == \"$FILE\"))] | length")"
if [ "$manual" != "0" ]; then
  reasons+=("an open non-auto PR also changes $FILE")
fi

if [ "$changed" = "$FILE" ]; then
  git show "origin/$BRANCH:$FILE" > "$FILE"
  if ! python3 tools/check_feed.py "$FILE" --base-ref origin/main | tee "$RUNNER_TEMP/check_feed_$SRC.txt"; then
    reasons+=("check_feed failed (see the workflow log)")
  fi
  if ! npm run build > "$RUNNER_TEMP/build_$SRC.txt" 2>&1; then
    tail -40 "$RUNNER_TEMP/build_$SRC.txt"
    reasons+=("npm run build failed")
  fi
  git checkout -- "$FILE"
fi
if [ -n "$REPORT" ] && [ -f "$REPORT" ]; then
  n="$(python3 -c 'import json,sys; print(len(json.load(open(sys.argv[1], encoding="utf-8"))["unclassified"]))' "$REPORT")"
  if [ "$n" != "0" ]; then
    reasons+=("$n new Muse item(s) have no classification and were left out; classify them by hand")
  fi
fi

pr="$(gh pr list --state open --head "$BRANCH" --json number --jq '.[0].number // empty')"
if [ -z "$pr" ]; then
  gh pr create --base main --head "$BRANCH" --title "feed($SRC): $TODAY" \
    --body "Automated $FILE update (W-0430). Merged by the feed-auto workflow only when every gate in tools/feed_gate.sh passes."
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
body="feed_gate did not merge this PR:"
for r in "${reasons[@]}"; do body+=$'\n'"- $r"; done
gh pr comment "$pr" --body "$body"
echo "$body"
