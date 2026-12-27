// 21 個經濟體兩兩配對：本站有沒有收錄雙邊勞動文件、互相聯署幾件。/apec/insights/ 用，每次建置重算，不寫死。
// 配對規則和 apec-charts.js 的 relation() 相同：會談與協議超過三方的不拆成兩兩；備忘錄不分現況。
import { inPeriod } from './apec-counts.js';

const mean = (v) => v.reduce((n, x) => n + x, 0) / v.length;
const median = (v) => { const s = [...v].sort((a, b) => a - b), h = s.length >> 1; return s.length % 2 ? s[h] : (s[h - 1] + s[h]) / 2; };

/** 互相聯署：A 提案而 B 聯署，加上 B 提案而 A 聯署；同一案最多算一次 */
export function pairStats({ cases, feed, mou }) {
  const E = cases.en, all = inPeriod(cases.c), signed = all.filter((r) => r[6].length);
  const linked = new Set();
  const link = (names) => { for (const a of names) for (const b of names) linked.add(`${E.indexOf(a)}|${E.indexOf(b)}`); };
  for (const p of mou.pacts) link([p.r, p.s]);
  for (const v of feed.events) if (v.k < 2 && v.a.length < 4) link(v.a);
  const yes = [], no = [];
  for (let i = 0; i < E.length; i++) for (let j = i + 1; j < E.length; j++) {
    const n = signed.filter((r) => (r[5].includes(i) && r[6].includes(j)) || (r[5].includes(j) && r[6].includes(i))).length;
    (linked.has(`${i}|${j}`) ? yes : no).push(n);
  }
  const of = (v) => ({ n: v.length, mean: Math.round(10 * mean(v)) / 10, median: median(v) });
  return { cases: all.length, signed: signed.length, yes: of(yes), no: of(no) };
}
