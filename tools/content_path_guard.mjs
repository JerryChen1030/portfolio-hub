// Content path guard: PRs from agent content branches (claude/duet-*, claude/muse-*)
// may only change article files. Everything else (site structure, code, config) is
// maintained in Claude Code on other branches.
// Usage: node tools/content_path_guard.mjs <head-branch> <base-sha> <head-sha>
import { execFileSync } from 'node:child_process';

const [branch, base, head] = process.argv.slice(2);
if (!branch || !base || !head) {
  console.error('usage: content_path_guard.mjs <head-branch> <base-sha> <head-sha>');
  process.exit(2);
}

const AGENT_PREFIXES = ['claude/duet-', 'claude/muse-'];
// W-0430: automated feed branches may change only their own feed file.
const AUTO_FEEDS = { 'auto/vm-': /^src\/data\/feed-vm\.json$/, 'auto/muse-': /^src\/data\/feed-muse\.json$/,
  'auto/events-': /^src\/data\/feed-events\.json$/ };   // W-0460-03: the /apec/ page
AUTO_FEEDS['auto/dates-'] = /^(?:tools\/feed_dates|src\/data\/feed-(?:muse|vm|weekly|apec|research))\.json$/;   // W-0460-16: tools/dates_daily.sh
const autoPrefix = Object.keys(AUTO_FEEDS).find((p) => branch.startsWith(p));
if (!autoPrefix && !AGENT_PREFIXES.some((p) => branch.startsWith(p))) {
  console.log(`not an agent content branch (${branch}); path guard skipped`);
  process.exit(0);
}

const ALLOWED = autoPrefix
  ? [AUTO_FEEDS[autoPrefix]]
  : [
      /^src\/data\/entries\.json$/,
      /^src\/data\/edition\.json$/,
      /^src\/content\/note\/[^/]+\.md$/,
      /^content\/inbox\/drafts\/[^/]+\.md$/,
    ];

const out = execFileSync('git', ['diff', '--name-only', '--no-renames', `${base}...${head}`], {
  encoding: 'utf8',
});
const files = out.split('\n').map((s) => s.trim()).filter(Boolean);
const blocked = files.filter((f) => !ALLOWED.some((re) => re.test(f)));

console.log(`branch ${branch}: ${files.length} changed file(s)`);
if (blocked.length) {
  console.error('These files are outside the article paths. Ask for this change in Claude Code instead:');
  for (const f of blocked) console.error(`  - ${f}`);
  process.exit(1);
}
console.log('path guard: PASS');
