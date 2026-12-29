// 議題專頁（/apec/topics/<代碼>/）的內容。十個議題走同一支，不替任何一個寫例外。
// 用 .js 是讓測試可以直接用 node 執行；資料由呼叫端傳入。議題名稱與定義在 apec-cases.ts 的 ISSUES。
import { DEFAULT_FROM, inPeriod } from './apec-counts.js';
import { sortItems } from './daterange.js';

/** 網址代碼，順序同 apec-cases.ts 的 ISSUES */
export const TOPIC_SLUGS = [
  'ai-digital-skills', 'green-skills', 'vocational-training-recognition', 'schools-higher-education', 'youth',
  'women', 'persons-with-disabilities', 'ageing-care', 'sme-entrepreneurship', 'labour-protection-employment-services',
];
export const topicPage = (i) => `/apec/topics/${TOPIC_SLUGS[i]}/`;
export const TOPIC_CASE_LIMIT = 20;
const NETS = [['CBN', '能力建構分組'], ['LSPN', '勞動與社會保障分組'], ['EDNET', '教育分組'], ['跨分組', '同時屬於兩個以上分組']];
export const STATES = ['未獲原則核定', '已獲原則核定', '執行中', '已完成', '已撤案', '核定後撤銷', '狀態未載明'];
const byYear = (a, b) => b[0] - a[0] || (a[1] !== 0) - (b[1] !== 0);
export const caseUrl = (id) => `https://pdb.apec.org/Lists/${id[0] === 'p' ? 'Proposals' : 'Concept%20Notes'}/DispForm.aspx?ID=${Number(id.slice(1))}`;

/** 對應檔指到的政策指引。找不到那一筆、或依據的字句不在原文裡，就讓建置失敗 */
export function topicTasks(tasks, rules) {
  const found = rules.map((x) => {
    const hit = tasks.filter((t) => t.d === x.d && t.by === x.by && t.t === x.t && t.p === x.p);
    if (hit.length !== 1) throw new Error(`apec-topic-tasks.json 對不到唯一一筆政策指引：${x.d} ${x.t} ${x.p}`);
    if (!x.w?.length || x.w.some((w) => !`${hit[0].t}${hit[0].s}`.includes(w))) throw new Error(`apec-topic-tasks.json 依據的字句不在原文裡：${x.d} ${x.t} ${x.p}`);
    return x.pp ? { ...hit[0], p: x.pp } : hit[0];
  });
  return sortItems(found, 'new', (t) => t.d);
}

/** @param i 議題在 ISSUES 裡的序號（0 起）。件數一律是 2022 年起、所有論壇 */
export function topic(i, { cases, tasks, map }) {
  const rows = inPeriod(cases.c, DEFAULT_FROM).filter((r) => r[8].includes(i + 1)).sort(byYear);
  const count = (get) => rows.filter(get).length;
  const nets = NETS.map(([name, full], k) => ({ name, full, n: count((r) => r[1] === 0 && r[9] === k + 1), key: `n${k + 1}` }));
  // 總表只能單獨篩前九個論壇；其他的沒有連結
  const others = cases.f.map(([name, full], k) => ({ name, full, k, n: k ? count((r) => r[1] === k) : 0, key: k < 10 ? `f${k}` : '' })).filter((x) => x.n).sort((a, b) => b.n - a.n || a.k - b.k);
  const economies = (col) => cases.e.map((name, k) => ({ name, k, n: count((r) => r[col].includes(k)) })).filter((x) => x.n).sort((a, b) => b.n - a.n || a.k - b.k);
  return {
    i, total: rows.length, hrdwg: count((r) => r[1] === 0), nets, others,
    proposers: economies(5), cosigners: economies(6),
    tasks: topicTasks(tasks, map.topics[TOPIC_SLUGS[i]]),
    latest: rows.slice(0, TOPIC_CASE_LIMIT).map((r) => ({
      year: r[0], forum: cases.f[r[1]][0], title: r[4], en: r[3], url: caseUrl(r[14]), state: STATES[r[7]],
      proposers: r[5].map((k) => cases.e[k]), cosigners: r[6].map((k) => cases.e[k]),
    })),
  };
}
