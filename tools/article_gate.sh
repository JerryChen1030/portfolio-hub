#!/usr/bin/env bash
# Merge gate for article pull requests. Runs from main inside article-auto.yml; reads the pull request, never runs it.
# Merges (squash, pinned to the checked head) when ALL hold: a branch of this repository (no fork), not a draft, only the
# four article paths changed, the content-check job is green on this head, no conflict, and no key, ID number, email,
# phone or local path in the added lines. Site programs always wait for the owner.
set -euo pipefail
OK='^(src/data/(entries|edition)\.json|src/content/note/[^/]+\.md|content/inbox/drafts/[^/]+\.md)$'
gh pr list --state open --limit 50 --json number,isDraft,isCrossRepository,headRefName,headRefOid \
  --jq '.[] | select((.isDraft or .isCrossRepository or (.headRefName | startswith("auto/"))) | not) | "\(.number) \(.headRefOid)"' > "$RUNNER_TEMP/prs"
while read -r pr sha; do
  git fetch -q origin main "pull/$pr/head"
  files="$(git diff --name-only --no-renames "origin/main...$sha")"
  if [ -z "$files" ] || grep -qvE "$OK" <<< "$files"; then echo "#$pr: not an article-only change, the owner merges"; continue; fi
  state="$(gh api "repos/$GITHUB_REPOSITORY/commits/$sha/check-runs?check_name=check" --jq '[.check_runs[] | select(.app.slug == "github-actions")] | sort_by(.started_at) | last | .conclusion // "none"')"
  if [ "$state" != success ]; then echo "#$pr: content-check is $state"; continue; fi
  if ! git diff -U0 "origin/main...$sha" | python3 -I tools/check_added_lines.py; then
    gh label create needs-owner --color B60205 --description "Automated PR that needs the owner" 2>/dev/null || true
    gh pr edit "$pr" --add-label needs-owner; continue
  fi
  gh pr merge "$pr" --squash --match-head-commit "$sha" && echo "#$pr: merged $sha" || echo "::warning::#$pr could not be merged (conflict or a newer push)"
done < "$RUNNER_TEMP/prs"
