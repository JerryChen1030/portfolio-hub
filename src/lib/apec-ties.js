// 雙邊往來的配對規則，只寫在這裡：經濟體往來圖、國與國關係圖、經濟體專頁的「往來對象」共用，一律通用，不替任何經濟體寫例外。
// 分析頁（/apec/insights/）用 apec-pairs.js：那裡只問「有沒有文件」，不算會談、三方不拆，口徑刻意不同，不要合併。
// 用 .js 是讓測試可以直接用 node 執行；資料由呼叫端傳入。

/** 國際組織與集團。兩方的（例如某國與 ILO 簽備忘錄）照列；三方裡有它就是多邊場合，不拆 */
export const ORGS = new Set(['ASEAN', 'APEC', 'ILO', 'EU', 'EFTA', 'G20', 'OECD', 'IOM', 'BRICS']);

// 現況分五種：s 有效或已簽、o 現況未載明（這兩種計數）；x 已失效、t 洽商中、n 只有公告（這三種照列，不計數）
const PACT = { 現行: 's', 運作中: 's', '已簽、尚未生效': 's', 現況未載明: 'o', 已失效: 'x', 洽商中: 't', '已屆滿、洽簽新約': 't' };
const DEAL = { 已簽署: 's', 已批准: 's', 已生效: 's', 已展延: 's', 已宣布: 'n' };
const THEME = { 勞工派遣與接收: '移工', 移工權益保護: '移工', 家事勞工: '移工', 技能與職業訓練: '技能與職訓', 社會保險互免: '社會保險' };
const NOT_LATEST = ['終止', '洽商']; // 備忘錄的這兩種紀錄不當作「最近一次往來」
const full = (d) => d.length === 10;
const host = (u) => new URL(u).hostname.replace(/^www\./, '');

/** 算不算進筆數 */
export const counted = (d) => d.g === 's' || d.g === 'o';
/** 不計數的原因；計數的回傳空字串 */
export const why = (d) => ({ x: '已失效', t: '洽商中', n: '只有公告' })[d.g] || '';

/** 多邊場合：標了「多邊」、四方以上，或三方裡有國際組織。不拆成兩兩 */
export const multilateral = (v) => v.a.length > 3 || (v.fm || []).includes('多邊') || (v.a.length === 3 && v.a.some((n) => ORGS.has(n)));

/** 同一件事：同一對、只有兩方，而且同一個網頁、同一天，或同年同月而其中一邊沒寫到日 */
const sameDeal = (p, v) => v.k === 1 && v.a.length === 2 && v.a.includes(p.r) && v.a.includes(p.s)
  && p.e.some((e) => e[2] === v.u || (e[0] === v.d && full(v.d)) || (e[0].slice(0, 7) === v.d.slice(0, 7) && v.d.length >= 7 && e[0].length >= 7 && !(full(e[0]) && full(v.d))));

/**
 * 往來文件，新到舊。每筆：
 * a 各方（英文名；備忘錄是 [派遣方, 接收方]）、kind 會談／協議／備忘錄、g 現況（見上）、st 現況原文、t 標題、
 * d 最近一次日期、dl 那一次是什麼、y 有往來的年份、th 主題、mu 不分派遣與接收、tri 三方、
 * ev 各次紀錄 [日期, 名稱, 連結, 來源]、lk 另附連結 [名稱, 連結]、ex 同一件事的其他公告 [日期, 標題, 連結, 來源]
 */
export function tieDocs({ events, pacts }) {
  const memos = pacts.map((p) => {
    if (!PACT[p.st]) throw new Error(`apec-ties.js：沒見過的備忘錄現況 ${p.st}`);
    const last = p.e.filter((e) => !NOT_LATEST.includes(e[1])).at(-1) || p.e.at(-1);
    return {
      a: [p.s, p.r], kind: '備忘錄', g: PACT[p.st], st: p.st, t: `${p.p}：${p.t}`, d: last[0], dl: last[1], y: [...new Set(p.e.map((e) => +e[0].slice(0, 4)))],
      th: [...new Set((p.c || []).map((c) => THEME[c]))], mu: !!p.mu, tri: false, ev: p.e, lk: (p.q || []).map((q) => [q[0], q[1]]), ex: [], pact: p,
    };
  });
  const rest = [];
  for (const v of events) {
    if (v.k > 1 || v.a.length < 2 || multilateral(v)) continue;
    const more = (v.m || []).map((u) => [host(u), u]), same = memos.find((d) => sameDeal(d.pact, v));
    if (same) {
      same.ex.push([v.d, v.t, v.u, v.src]);
      same.lk.push(...more);
      same.th = [...new Set([...same.th, ...(v.tp || [])])];
      continue;
    }
    if (v.k === 1 && !DEAL[v.st]) throw new Error(`apec-ties.js：沒見過的協議現況 ${v.st}`);
    rest.push({ a: v.a, kind: ['會談', '協議'][v.k], g: v.k ? DEAL[v.st] : 's', st: v.st, t: v.t, d: v.d, dl: '', y: [+v.d.slice(0, 4)], th: v.tp || [], mu: true, tri: v.a.length === 3, ev: [[v.d, '', v.u, v.src]], lk: more, ex: [] });
  }
  return [...memos.map(({ pact, ...d }) => d), ...rest].sort((a, b) => (a.d < b.d ? 1 : a.d > b.d ? -1 : 0));
}

export const pairKey = (a, b) => [a, b].sort().join('|');

/** 依對象分組：Map(「甲|乙」→ 文件)。三方協定在三組各出現一次。only 限定哪些名稱要配對 */
export function byPair(docs, only = () => true) {
  const m = new Map();
  for (const d of docs) {
    const a = d.a.filter(only);
    for (let i = 0; i < a.length; i++) for (let j = i + 1; j < a.length; j++) {
      const k = pairKey(a[i], a[j]);
      if (!m.has(k)) m.set(k, []);
      m.get(k).push(d);
    }
  }
  return m;
}
