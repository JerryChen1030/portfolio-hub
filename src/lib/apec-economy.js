// 經濟體專頁（/apec/economies/<代碼>/）的內容。21 個經濟體走同一支，不替任何一個寫例外。
// 資料由呼叫端傳入，tools/tests 可以直接用 node 執行。提案數、聯署數與分母一律由 apec-counts.js 算。
import { DEFAULT_FROM, counts, involved, partnerShare } from './apec-counts.js';

export const CASE_LIMIT = 20;
export const EMPTY = '目前沒有收錄，不代表沒有發生。';
/** 案件清單與合作對象是查全部收錄案件算出來的，空的就是沒有這類案件，不用 EMPTY 那一句 */
export const NONE = '本站收錄的 APEC 案件中沒有這類案件。';
export const KINDS = ['會談', '協議', '法規'];
const STATES = ['未獲原則核定', '已獲原則核定', '執行中', '已完成', '已撤案', '核定後撤銷', '狀態未載明'];
const newest = (a, b) => (a.date < b.date ? 1 : a.date > b.date ? -1 : 0);
// 依年份新到舊，同年先列 HRDWG（資料庫只有年份可排）
const byYear = (a, b) => b[0] - a[0] || (a[1] !== 0) - (b[1] !== 0);
const caseUrl = (id) => `https://pdb.apec.org/Lists/${id[0] === 'p' ? 'Proposals' : 'Concept%20Notes'}/DispForm.aspx?ID=${id.slice(1)}`;

/** 缺口文字裡「另見下方」指的是備忘錄那一區；拆成前後段，頁面在中間放連到該區的連結 */
export const gapParts = (text) => text.split(/另見下方(?:「[^」]*」)?/);

/**
 * 往來對象：會談、協議、備忘錄依對象彙整。組合規則和 apec-charts.js 的 relation() 相同：
 * 四方以上的會議不拆成兩兩；和備忘錄同一天簽或同一個網頁的協議是同一件事，不多算一筆。
 */
function partnersOf(me, events, pacts) {
  const D = pacts.map((p) => {
    const e = p.e.at(-1);
    return { pact: p, a: [p.s, p.r], date: e[0], kind: '備忘錄', title: `${p.p}：${p.t}`, u: e[2], src: e[3], note: `最近一次：${e[1]}` };
  });
  for (const v of events) {
    if (v.k > 1 || v.a.length < 2 || v.a.length > 3) continue;
    const same = v.k === 1 && D.some((x) => x.pact && x.a.every((n) => v.a.includes(n)) && x.pact.e.some((e) => e[2] === v.u || (e[0] === v.d && v.d.length === 10)));
    if (!same) D.push({ a: v.a, date: v.d, kind: KINDS[v.k], title: v.t, u: v.u, src: v.src, note: v.st });
  }
  const m = new Map();
  for (const d of D) {
    if (!d.a.includes(me)) continue;
    for (const x of d.a) {
      if (x === me) continue;
      if (!m.has(x)) m.set(x, []);
      m.get(x).push(d);
    }
  }
  return [...m].map(([name, docs]) => ({ name, docs: docs.sort(newest) }));
}

/** @param i 經濟體在 apec-cases.json 的 e／en 裡的序號 */
export function economy(i, { cases, feed, mou }) {
  const en = cases.en[i], rows = cases.c;
  const names = { ...feed.names, ...mou.names };
  const zh = (n) => { const k = cases.en.indexOf(n); return k < 0 ? (names[n] || n) : cases.e[k]; };

  const all = [...involved(rows, i)].sort(byYear);
  const row = (r) => ({
    year: r[0], forum: cases.f[r[1]][0], title: r[4], en: r[3], url: caseUrl(r[14]), state: STATES[r[7]],
    proposers: r[5].map((k) => cases.e[k]), cosigners: r[6].map((k) => cases.e[k]),
  });
  const proposed = all.filter((r) => r[5].includes(i)).map(row);
  const cosigned = all.filter((r) => r[6].includes(i)).map(row);
  const forums = [...new Set(all.map((r) => r[1]))].sort((a, b) => a - b).map((k) => cases.f[k]);

  // 合作對象：所有論壇。n 是分子，of 是分母（提案方提出且有列聯署方的案）；hn、hof 是其中 HRDWG
  const rank = (get) => cases.e.map((_, k) => ({ k, ...get(k) })).filter((x) => x.k !== i && x.n).sort((a, b) => b.n - a.n || a.k - b.k);
  const gave = rank((k) => partnerShare(rows, k, i, DEFAULT_FROM));
  const got = rank((k) => partnerShare(rows, i, k, DEFAULT_FROM));
  const own = partnerShare(rows, i, i, DEFAULT_FROM);

  const events = feed.events.filter((v) => v.a.includes(en)).map((v) => ({ ...v, date: v.d, others: v.a.filter((x) => x !== en).map(zh) })).sort(newest);
  const pacts = mou.pacts.filter((p) => p.r === en || p.s === en);
  const order = (n) => { const k = cases.en.indexOf(n); return k < 0 ? cases.en.length : k; };
  const partners = partnersOf(en, feed.events, mou.pacts)
    .sort((a, b) => b.docs.length - a.docs.length || order(a.name) - order(b.name) || (a.name < b.name ? -1 : 1))
    .map((x) => ({ ...x, zh: zh(x.name), isEconomy: cases.en.includes(x.name) }));

  return {
    i, en, zh: cases.e[i],
    counts: counts(rows, i), total: all.length, proposed, cosigned, forums,
    gave, got, ownSigned: own.of, ownSignedH: own.hof,
    events, kindCounts: KINDS.map((_, k) => events.filter((v) => v.k === k).length),
    pacts, partners,
    gap: feed.gaps[en] || '',
  };
}
