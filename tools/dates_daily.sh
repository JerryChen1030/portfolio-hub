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
#   - a dates PR is open (two of them would change the same lines), or one of today was closed without merging (the owner said no)
#   - automatic merging is on and today's Muse or VM PR is open: its gate refuses a feed file that changed on main after it was made
# Any failed check or command ends with an error and nothing is pushed or merged.
set -euo pipefail

OK='^(tools/feed_dates|src/data/feed-(muse|vm|weekly|apec|research))\.json$'

only_allowed() {   # every path of `git status` must be one of the files above
  local other
  other="$(git status --porcelain --no-renames --untracked-files=all | cut -c4- | grep -vE "$OK" || true)"
  if [ -n "$other" ]; then echo "::error::dates_daily: other files changed: $(tr '\n' ' ' <<< "$other")"; exit 1; fi
}

main() {
  if [ "${GITHUB_ACTIONS:-}" != true ]; then echo "dates_daily: only for the workflow; it discards local changes" >&2; exit 2; fi
  local day branch n prs merged_or_open f sha pr
  day="$(TZ=Asia/Taipei date +%Y%m%d)"

  prs="$(gh pr list --state all --limit 200 --json headRefName,state --jq '.[] | select(.headRefName | startswith("auto/")) | "\(.headRefName) \(.state)"')"
  if grep -qE '^auto/dates-[^ ]+ OPEN$' <<< "$prs"; then
    echo "::warning::dates_daily: a dates PR is still open; new links wait until it is merged or closed"; exit 0
  fi
  if grep -qE "^auto/dates-$day[^ ]* CLOSED\$" <<< "$prs"; then
    echo "dates_daily: a dates PR of today was closed without merging; not opening another"; exit 0
  fi
  if [ "${FEED_AUTOMERGE:-off}" = on ] && grep -qE "^auto/(muse|vm)-$day OPEN\$" <<< "$prs"; then
    echo "::notice::dates_daily: a feed PR of today is still open; the dates wait for the next run"; exit 0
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

  merged_or_open="$(cut -d' ' -f1 <<< "$prs"; git ls-remote --heads origin "auto/dates-$day*" | sed 's#.*refs/heads/##')"
  branch="auto/dates-$day" n=2
  while grep -qxF "$branch" <<< "$merged_or_open"; do branch="auto/dates-$day-$n"; n=$((n + 1)); done

  python3 -I - "$RUNNER_TEMP/feed_fix.json" > "$RUNNER_TEMP/dates_pr.md" <<'PY'
import json, sys
sys.stdout.reconfigure(encoding="utf-8")
print("Publication dates read from the original pages, and the corrections that follow from them (W-0460-16). Made by tools/dates_daily.sh.")
rep = json.load(open(sys.argv[1], encoding="utf-8"))
gone = [f"- {name} {w['id']}: {w['was']}" for name, r in rep.items() for w in r["warnings"] if "was" in w]
if gone:
    print("\nThe summary started with a day later than the article; the day was taken away:\n" + "\n".join(gone))
PY
  git add -- tools/feed_dates.json src/data/feed-muse.json src/data/feed-vm.json src/data/feed-weekly.json src/data/feed-apec.json src/data/feed-research.json
  git commit -q -m "feed(dates): publication dates $day (W-0460-16)"
  sha="$(git rev-parse HEAD)"
  git push -q origin "$sha:refs/heads/$branch"
  if ! gh pr create --base main --head "$branch" --title "feed(dates): $day" --body-file "$RUNNER_TEMP/dates_pr.md"; then
    echo "::error::gh pr create failed; check Settings > Actions > General > 'Allow GitHub Actions to create and approve pull requests'"; exit 1
  fi
  pr="$(gh pr list --state open --head "$branch" --json number --jq '.[0].number')"
  if [ "${FEED_AUTOMERGE:-off}" = on ] && gh pr merge "$pr" --squash --match-head-commit "$sha"; then
    echo "dates_daily: merged #$pr ($sha)"; exit 0
  fi
  gh label create needs-owner --color B60205 --description "Automated PR that needs the owner" 2>/dev/null || true
  gh pr edit "$pr" --add-label needs-owner
  if [ "${FEED_AUTOMERGE:-off}" = on ]; then echo "::error::dates_daily: #$pr passed every check but could not be merged"; exit 1; fi
  echo "dates_daily: #$pr passed every check; automatic merge is off, so the owner merges"
}

main "$@"          # read as a whole before anything is checked out
