// 經濟體專頁（/apec/economies/<代碼>/）的內容。21 個經濟體走同一支，不替任何一個寫例外。
// 資料由呼叫端傳入，tools/tests 可以直接用 node 執行。提案數、聯署數與分母一律由 apec-counts.js 算。
import { DEFAULT_FROM, counts, involved, partnerShare } from './apec-counts.js';
import { byPair, tieDocs, why } from './apec-ties.js';
import { TOPIC_SLUGS } from './apec-topics.js';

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

/** 往來對象：會談、協議、備忘錄依對象彙整，配對規則在 apec-ties.js。已失效、洽商中與個案公告照列，另註明往來圖不計數 */
const partnersOf = (me, docs) => [...byPair(docs.filter((d) => d.a.includes(me)))].map(([key, q]) => [key.split('|'), q]).filter(([names]) => names.includes(me)).map(([names, q]) => ({
  name: names.find((n) => n !== me),
  docs: q.map((d) => ({ date: d.d, kind: d.kind, title: d.t, u: d.ev.at(-1)[2], src: d.ev.at(-1)[3], note: [d.kind === '備忘錄' ? `最近一次：${d.dl}` : d.st, why(d) && `${why(d)}，往來圖不計數`].filter(Boolean).join('・') })),
}));

/** @param i 經濟體在 apec-cases.json 的 e／en 裡的序號 */
export function economy(i, { cases, feed, mou, laws }) {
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
  const partners = partnersOf(en, tieDocs({ events: feed.events, pacts: mou.pacts }))
    .sort((a, b) => b.docs.length - a.docs.length || order(a.name) - order(b.name) || (a.name < b.name ? -1 : 1))
    .map((x) => ({ ...x, zh: zh(x.name), isEconomy: cases.en.includes(x.name) }));

  return {
    i, en, zh: cases.e[i],
    counts: counts(rows, i), total: all.length, proposed, cosigned, forums,
    // [議題序號, 件數]：提案或聯署過的案件依議題分。議題照固定順序，不依件數排
    topics: TOPIC_SLUGS.map((_, k) => [k, all.filter((r) => r[8].includes(k + 1)).length]).filter((x) => x[1]),
    gave, got, ownSigned: own.of, ownSignedH: own.hof,
    events, kindCounts: KINDS.map((_, k) => events.filter((v) => v.k === k).length),
    pacts, partners,
    // 現行主要勞動法規：每頁同樣幾項、同樣順序，查不到的也列
    laws: laws.laws.filter((v) => v.e === en).sort((a, b) => a.p - b.p).map((v) => ({ ...v, topic: laws.topics[v.p] })),
    gap: feed.gaps[en] || '',
  };
}
