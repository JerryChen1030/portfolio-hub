#!/usr/bin/env bash
# Daily check of publication dates (W-0460-16). The last step of the feed-auto workflow, on main as the gates left it.
#
#   source_dates.py   reads the original page of every Muse and VM link that has not been checked yet
#   feed_fix.py       applies the dates and all other corrections to the feed files
#
# Nothing changed: stops. Otherwise the change is checked (allowed files only, check_feed.py, unit tests, build), pushed as
# auto/dates-<YYYYMMDD> and opened as a PR. It is merged only when FEED_AUTOMERGE is "on"; otherwise the owner merges.
#
# Second run of the day: a branch name is used once. When today's was merged, the next one is auto/dates-<YYYYMMDD>-2, -3 ...
# It waits for the next run, without an error, while
#   - the owner closed one of today without merging, or automatic merging is off and a dates PR is open
#   - automatic merging is on and today's Muse or VM branch is not merged yet: its gate refuses a feed file that changed on main
#     after it was made. This is looked at again just before the push.
# While automatic merging is on, a dates PR that is still open is closed (label superseded) and everything is done again from main,
# so only what was just checked is ever merged.
# An open PR made by hand that changes one of the same files: the dates PR is opened and left to the owner; the next run makes it again.
# PRs from forks are not looked at: anybody could open one with any branch name.
# Any failed check or command ends with an error and nothing is pushed or merged.
set -euo pipefail
shopt -s inherit_errexit          # a failed gh inside $( ) stops the run instead of reading as "no PR"

OK='^(tools/feed_dates|src/data/feed-(muse|vm|weekly|apec|research))\.json$'

only_allowed() {   # every path of `git status` must be one of the files above
  local other
  other="$(git status --porcelain --no-renames --untracked-files=all | cut -c4- | grep -vE "$OK" || true)"
  if [ -n "$other" ]; then echo "::error::dates_daily: other files changed: $(tr '\n' ' ' <<< "$other")"; exit 1; fi
}

FILES=(tools/feed_dates.json src/data/feed-{muse,vm,weekly,apec,research}.json)
DAY="$(TZ=Asia/Taipei date +%Y%m%d)"
AUTO="${FEED_AUTOMERGE:-off}"

pull_requests() {   # "<branch> <state> <number>" of the automated PRs of this repository; one this script closed itself is SUPERSEDED
  gh pr list --state all --limit 200 --json headRefName,state,number,isCrossRepository,labels \
    --jq '.[] | select((.isCrossRepository | not) and (.headRefName | startswith("auto/"))) | "\(.headRefName) \(if .state == "CLOSED" and any(.labels[]; .name == "superseded") then "SUPERSEDED" else .state end) \(.number)"'
}

feed_waiting() {   # today's Muse or VM branch that its gate has not merged yet and the owner has not closed
  local prs heads b
  prs="$(pull_requests)"
  heads="$(git ls-remote --heads origin "auto/muse-$DAY" "auto/vm-$DAY")"
  for b in "auto/muse-$DAY" "auto/vm-$DAY"; do
    if grep -q "refs/heads/$b\$" <<< "$heads" && ! grep -qE "^$b (MERGED|CLOSED) " <<< "$prs"; then echo "$b"; fi
  done
}

main() {
  if [ "${GITHUB_ACTIONS:-}" != true ]; then echo "dates_daily: only for the workflow; it discards local changes" >&2; exit 2; fi
  local branch n prs open waiting taken files why f sha pr

  prs="$(pull_requests)"
  if grep -qE "^auto/dates-$DAY[^ ]* CLOSED " <<< "$prs"; then
    echo "dates_daily: a dates PR of today was closed without merging; not opening another"; exit 0
  fi
  open="$(grep -E '^auto/dates-[^ ]+ OPEN ' <<< "$prs" | cut -d' ' -f3 || true)"
  if [ "$AUTO" = on ]; then
    waiting="$(feed_waiting)"
    if [ -n "$waiting" ]; then echo "::notice::dates_daily: not merged yet: $(tr '\n' ' ' <<< "$waiting"); the dates wait for the next run"; exit 0; fi
    gh label create superseded --color CCCCCC --description "Closed by the workflow, which made a new one" 2>/dev/null || true
    for pr in $open; do
      gh pr edit "$pr" --add-label superseded          # first: closed without it would read as the owner's no
      gh pr close "$pr" --comment "Not merged in its own run. Closed by tools/dates_daily.sh, which does the check again from the current main."
    done
  elif [ -n "$open" ]; then
    echo "::warning::dates_daily: #$(tr '\n' ' ' <<< "$open")is still open; new links wait until it is merged or closed"; exit 0
  fi

  git fetch -q origin main
  git checkout -q -f --detach origin/main          # an earlier step may have stopped half way
  only_allowed
  for f in muse vm; do
    python3 -I tools/source_dates.py "$RUNNER_TEMP/dates-$f" --feed "src/data/feed-$f.json" --minutes 4
  done
  python3 -I tools/feed_fix.py --report "$RUNNER_TEMP/feed_fix.json"
  only_allowed
  if git diff --quiet; then echo "dates_daily: nothing to correct"; exit 0; fi
  git diff --stat

  for f in muse vm; do python3 -I tools/check_feed.py "src/data/feed-$f.json" --base-ref origin/main; done
  if ! npm run build > "$RUNNER_TEMP/build_dates.txt" 2>&1; then
    tail -40 "$RUNNER_TEMP/build_dates.txt"; echo "::error::dates_daily: npm run build failed"; exit 1
  fi
  python3 -m unittest discover -s tools/tests          # after the build: some of them read dist/
  only_allowed

  if [ "$AUTO" = on ]; then
    waiting="$(feed_waiting)"
    if [ -n "$waiting" ]; then echo "::notice::dates_daily: $(tr '\n' ' ' <<< "$waiting")came in meanwhile; the dates wait for the next run"; exit 0; fi
  fi
  git fetch -q origin main
  if ! git diff --quiet HEAD origin/main -- "${FILES[@]}"; then echo "::notice::dates_daily: the feed files changed on main meanwhile; the dates wait for the next run"; exit 0; fi

  taken="$(cut -d' ' -f1 <<< "$prs"; git ls-remote --heads origin "auto/dates-$DAY*" | sed 's#.*refs/heads/##')"
  branch="auto/dates-$DAY" n=2
  while grep -qxF "$branch" <<< "$taken"; do branch="auto/dates-$DAY-$n"; n=$((n + 1)); done

  python3 -I - "$RUNNER_TEMP/feed_fix.json" > "$RUNNER_TEMP/dates_pr.md" <<'PY'
import json, sys
sys.stdout.reconfigure(encoding="utf-8")
print("Publication dates read from the original pages, and the corrections that follow from them (W-0460-16). Made by tools/dates_daily.sh.")
rep = json.load(open(sys.argv[1], encoding="utf-8"))
late = [f"- {name} {w['id']}: {w['was']}, {w['what']}" for name, r in rep.items() for w in r["warnings"] if "was" in w]
if late:
    print("\nThe summary starts with a day later than the article (31 days or more: the day was taken away; less: please look):\n" + "\n".join(late))
PY
  git add -- "${FILES[@]}"
  git commit -q -m "feed(dates): publication dates $DAY (W-0460-16)"
  sha="$(git rev-parse HEAD)"
  git push -q origin "$sha:refs/heads/$branch"
  if ! gh pr create --base main --head "$branch" --title "feed(dates): $DAY" --body-file "$RUNNER_TEMP/dates_pr.md"; then
    echo "::error::gh pr create failed; check Settings > Actions > General > 'Allow GitHub Actions to create and approve pull requests'"; exit 1
  fi
  pr="$(pull_requests | grep -E "^$branch OPEN " | cut -d' ' -f3)"

  why="automatic merge is off"
  if [ "$AUTO" = on ]; then
    files="$(gh pr list --state open --limit 200 --json headRefName,isCrossRepository,files \
      --jq '.[] | select((.isCrossRepository | not) and (.headRefName | startswith("auto/") | not)) | .files[].path')"
    why="an open PR made by hand changes one of the same files"
    if ! grep -qE "$OK" <<< "$files"; then
      if gh pr merge "$pr" --squash --match-head-commit "$sha"; then echo "dates_daily: merged #$pr ($sha)"; exit 0; fi
      echo "::error::dates_daily: #$pr passed every check but could not be merged; the next run makes a new one"; exit 1
    fi
  fi
  gh label create needs-owner --color B60205 --description "Automated PR that needs the owner" 2>/dev/null || true
  gh pr edit "$pr" --add-label needs-owner
  echo "::notice::dates_daily: #$pr passed every check; $why, so the owner merges"
}

main "$@"          # read as a whole before anything is checked out
