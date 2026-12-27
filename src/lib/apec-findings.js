// APEC 各總覽頁首的「核心發現」與圖表的結論式標題。數字一律由資料算出，不寫死。
// 只陳述資料看得出來的事，附分母與期間；不評價、不排名任何經濟體，不推論因果。
// 結論不成立時（例如並列、或沒有資料）標題退回中性寫法。用 .js 是讓測試與瀏覽器端都能用。
import { DEFAULT_FROM, inPeriod, signed } from './apec-counts.js';

export const pct = (n, of) => `${of ? Math.round((100 * n) / of) : 0}%`;
const day = (d) => d.replaceAll('-', '/');
const median = (v) => { const s = [...v].sort((a, b) => a - b), h = s.length >> 1; return !s.length ? 0 : s.length % 2 ? s[h] : (s[h - 1] + s[h]) / 2; };
export const periodText = (cases) => `${DEFAULT_FROM}～${cases.at.slice(0, 4)} 年`;
const quoted = (q) => q.map((x) => `「${x}」`).join('和');

/** 2022 年起，每個議題的件數與其中 HRDWG 件數。names 是十類名稱 */
const byIssue = (cases, names) => {
  const rows = inPeriod(cases.c);
  return names.map((name, i) => { const q = rows.filter((r) => r[8].includes(i + 1)); return { name, i, n: q.length, h: q.filter((r) => r[1] === 0).length }; });
};

export function homeFindings(cases, names) {
  const rows = inPeriod(cases.c), n = rows.length, h = rows.filter((r) => r[1] === 0).length;
  const forums = new Set(rows.filter((r) => r[1] > 0).map((r) => r[1])).size;
  const issues = byIssue(cases, names), top = Math.max(...issues.map((x) => x.n)), first = issues.filter((x) => x.n === top);
  const wide = issues.filter((x) => x.n >= 20).sort((a, b) => a.h / a.n - b.h / b.n || b.n - a.n)[0];
  const sorted = rows.filter((r) => r[8].length).length, rest = n - sorted;
  const out = [
    `${periodText(cases)}，本站收錄 ${n} 件與人力有關的 APEC 案件：人力資源發展工作小組（HRDWG）${h} 件（${pct(h, n)}），另外 ${forums} 個論壇 ${n - h} 件。`,
    `同一批案件裡，${sorted} 件歸入本站的 ${names.length} 類議題（一件最多兩類）${rest ? `，另有 ${rest} 件不屬於這 ${names.length} 類` : ''}。件數最多的是${quoted(first.map((x) => x.name))}：${top} 件，占 ${n} 件的 ${pct(top, n)}。`,
  ];
  if (wide) out.push(`「${wide.name}」的 ${wide.n} 件裡，HRDWG 有 ${wide.h} 件（${pct(wide.h, wide.n)}），其餘 ${wide.n - wide.h} 件在其他論壇。`);
  return out;
}

export function projectFindings(cases, names) {
  const rows = inPeriod(cases.c), n = rows.length, at = day(cases.at);
  const run = rows.filter((r) => r[7] === 2 || r[7] === 3).length, ok = rows.filter((r) => r[7] === 1).length;
  const co = rows.filter((r) => r[6].length), mid = median(co.map((r) => r[6].length));
  const sorted = rows.filter((r) => r[8].length), two = sorted.filter((r) => r[8].length === 2), pairs = new Map();
  for (const r of two) { const k = [...r[8]].sort((a, b) => a - b).join(','); pairs.set(k, (pairs.get(k) || 0) + 1); }
  const most = Math.max(0, ...pairs.values()), tops = [...pairs].filter(([, v]) => v === most).map(([k]) => k.split(',').map((i) => `「${names[i - 1]}」`).join('和'));
  return [
    `${periodText(cases)}的 ${n} 件裡，官方資料庫列為執行中或已完成的有 ${run} 件（${pct(run, n)}），列為已獲原則核定的有 ${ok} 件（${pct(ok, n)}）。這是 ${at} 讀到的狀態。`,
    `同一批 ${n} 件裡，列有聯署方的 ${co.length} 件（${pct(co.length, n)}）；這 ${co.length} 件的聯署經濟體數，中位數是 ${mid} 個。`,
    `${periodText(cases)}有分類的 ${sorted.length} 件裡，同時歸兩類的 ${two.length} 件（${pct(two.length, sorted.length)}）${most ? `；最常一起出現的是${tops.join('，以及')}，${most} 件` : ''}。`,
  ];
}

/** 有聯署往來的經濟體配對：any 至少一邊聯署過對方的案，both 兩邊都聯署過。size 是經濟體數 */
export function reciprocity(rows, size) {
  const to = new Set();
  for (const r of rows) for (const p of r[5]) for (const c of r[6]) if (p !== c) to.add(`${p}>${c}`);
  let any = 0, both = 0;
  for (let a = 0; a < size; a++) for (let b = a + 1; b < size; b++) {
    const x = to.has(`${a}>${b}`), y = to.has(`${b}>${a}`);
    any += x || y; both += x && y;
  }
  return { any, both, all: (size * (size - 1)) / 2 };
}

export function economyFindings(cases) {
  const rows = inPeriod(cases.c), of = (col) => new Set(rows.flatMap((r) => r[col])).size;
  const hr = rows.filter((r) => r[1] === 0), co = signed(cases.c), mid = median(co.map((r) => r[6].length)), total = cases.e.length, R = reciprocity(co, total);
  return [
    `${periodText(cases)}，${total} 個經濟體中有 ${of(5)} 個提過案、${of(6)} 個聯署過案（所有收錄的論壇，共 ${rows.length} 件）。`,
    `同一期間 HRDWG 的 ${hr.length} 件裡，${co.length} 件列有聯署方（${pct(co.length, hr.length)}）；這 ${co.length} 件的聯署經濟體數，中位數是 ${mid} 個。`,
    `這 ${co.length} 件裡，有聯署往來的經濟體配對有 ${R.any} 組（全部 ${R.all} 組），其中 ${R.both} 組兩邊都聯署過對方的案。`,
  ];
}

/** 備忘錄在核對日的現況：現行或運作中／現況未載明／其他。期限過了又不自動延長的「現行」算其他，和頁面卡片一致 */
export function memoStatus(mou) {
  const past = (p) => !!p.x && p.x < mou.checked.slice(0, p.x.length);
  const live = mou.pacts.filter((p) => p.st === '運作中' || (p.st === '現行' && !(past(p) && p.ar !== 1))).length;
  const unknown = mou.pacts.filter((p) => p.st === '現況未載明').length;
  return { n: mou.pacts.length, live, unknown, other: mou.pacts.length - live - unknown };
}

export function bilateralFindings({ feed, mou }) {
  const S = memoStatus(mou), E = feed.events, k = (x) => E.filter((v) => v.k === x).length;
  const cats = new Map();
  for (const p of mou.pacts) for (const c of p.c || []) cats.set(c, (cats.get(c) || 0) + 1);
  // 取前兩名；第二名並列的一起列
  const ranked = [...cats].sort((a, b) => b[1] - a[1]), cut = ranked[1]?.[1] ?? 0, top = ranked.filter((x) => x[1] >= cut);
  const none = mou.pacts.filter((p) => !(p.c || []).length).length, since = Math.min(...E.map((v) => +v.d.slice(0, 4)));
  return [
    `政府間勞務備忘錄收錄 ${S.n} 份（${day(mou.checked)} 核對）：現行或運作中 ${S.live} 份（${pct(S.live, S.n)}），現況未載明 ${S.unknown} 份（${pct(S.unknown, S.n)}），其他 ${S.other} 份。現況未載明不代表已失效。`,
    `會談、協議與法規收錄 ${E.length} 筆（${since} 年起到 ${day(feed.checked)}，含各層級）：會談 ${k(0)}、協議 ${k(1)}、法規與政策 ${k(2)}。`,
    `${S.n} 份備忘錄裡，${top.map(([c, n]) => `類別列「${c}」的 ${n} 份（${pct(n, S.n)}）`).join('、')}；一份可以有多個類別，${none} 份沒有類別。`,
  ];
}

/** now 是 apec-pairs.js 的 pairStats() */
export function insightFindings(d, now) {
  const n = d.notes, t = d.tiers, lo = t[0], hi = t.at(-1), C = d.commitments;
  const all = (g) => C.filter((c) => c.g[0] === g && c.g[1] === g).length, split = C.filter((c) => c.g[0] !== c.g[1]).length;
  const none = d.grades.indexOf('找不到公開後續');
  const level = (t) => (t.endsWith('以上') ? `${t.replace(/\s*以上$/, '')} 個以上` : `${t} 個`);
  const made = C.map((c) => +c.y);
  return [
    `${n.years.join('～')} 年的 ${n.n.toLocaleString('en-US')} 件概念文件（${n.forums} 個論壇），獲原則核定的占 ${n.rate}%。分級來看，聯署 ${level(lo.t)}的核定 ${lo.rate}%，聯署 ${level(hi.t)}的 ${hi.rate}%（實際比例，沒有校正）。逐年預測時，能額外提高預測力的是${d.ml.groups.filter((g) => g.ci[0] >= 0.01).map((g) => g.k).join('和')}這${d.ml.groups.filter((g) => g.ci[0] >= 0.01).length === 2 ? '兩' : '幾'}組條件。這不代表因果。`,
    `挑出來查的 ${C.length} 項人力資源承諾（${Math.min(...made)}～${Math.max(...made)} 年），兩輪查核都判「達成」的 ${all(0)} 項、都判「找不到公開後續」的 ${all(none)} 項，兩輪判定不同的 ${split} 項。`,
    `${DEFAULT_FROM} 年起與人力有關的 ${now.cases} 件案件：有收錄雙邊勞動文件的 ${now.yes.n} 組經濟體，平均互相聯署 ${now.yes.mean} 件；沒有收錄到的 ${now.no.n} 組，平均 ${now.no.mean} 件。這只是描述差異，不代表簽了文件就會互相聯署。`,
  ];
}

/* ---------- 結論式標題 ---------- */

/** 總覽頁「跨論壇議題分布」 */
export function crossTitle(cases, names) {
  const q = byIssue(cases, names), more = q.filter((x) => x.n - x.h > x.h).length;
  return more ? `${q.length} 類議題中，${more} 類在其他論壇的案件比 HRDWG 多` : '跨論壇議題分布';
}

/** 「議題與論壇對照表」：件數最多的議題只有一類時才寫結論 */
export function matrixTitle(cases, names) {
  const q = byIssue(cases, names).sort((a, b) => b.n - a.n);
  return q[0].n > q[1].n ? `${periodText(cases)}案件最多的議題是「${q[0].name}」，${q[0].n} 件` : '議題與論壇對照表';
}

/** 「議題與論壇圖」 */
export function flowTitle(cases, names) {
  return byIssue(cases, names).every((x) => x.n > x.h) ? `${names.length} 類議題都不只在 HRDWG 做` : '議題與論壇圖';
}

/** 提案與聯署對照表；rows 是目前年份、HRDWG 且有列聯署方的案 */
export function reciprocityTitle(rows, size) {
  const R = reciprocity(rows, size);
  return R.any ? `提案與聯署對照表：${R.any} 組有聯署往來，${R.both} 組是雙向` : '提案與聯署對照表';
}

export function memoTitle(mou) {
  const S = memoStatus(mou);
  return `政府間勞務備忘錄：全部 ${S.n} 份中，${S.live} 份現行或運作中`;
}

/** 經濟體往來圖：只有沒篩選時寫結論；S 是圖目前的條件 */
export function tieTitle(M, S) {
  const filtered = !!S && (!!S.kind || !!S.from || (S.eco ?? -1) >= 0), n = filtered ? 0 : M.totals(S || {}).pairs;
  return n ? `經濟體往來圖：${M.pairs.length} 組裡，${n} 組收錄到雙邊往來` : '經濟體往來圖';
}
