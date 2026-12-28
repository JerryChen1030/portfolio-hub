// 六組議題橋接：只用來跨頁跳轉，把本站四套分類對在一起。原分類不合併、不改。
// 四套：案件十類（apec-cases.ts 的 ISSUES，序號 1～10）、會談十二類（feed-events.json 的 themes）、
// 備忘錄類別（apec-mou.json 每份的 c）、承諾七類主題（apec-insights.json 的 topics）。
// 用 .js 是讓測試可以直接用 node 執行；資料由呼叫端傳入。

/** why：為什麼這樣分，寫在方法頁 */
export const BRIDGES = [
  { key: 'skills', name: '技能數位與教育', issues: [1, 2, 3, 4], themes: ['技能與職訓', 'AI與數位'], memos: ['技能與職業訓練'], pledges: ['教育與跨境流動', '技能、職訓與服務業', '數位技能'],
    why: '數位技能、綠色技能、職訓認可與學校高教談的都是技能怎麼養成，所以放在一起；學校與高等教育因此併入這一組。' },
  { key: 'migration', name: '移工流動', issues: [], themes: ['移工'], memos: ['勞工派遣與接收', '移工權益保護', '家事勞工'], pledges: [],
    why: '案件十類裡沒有移工這一類，所以這一組沒有案件，只有會談與備忘錄。' },
  { key: 'care', name: '高齡照顧', issues: [8], themes: ['高齡'], memos: [], pledges: [],
    why: '備忘錄與承諾沒有對應的類別。家事勞工放在移工流動，不重複列。' },
  { key: 'inclusion', name: '性別與身障包容', issues: [6, 7], themes: ['性別', '身障'], memos: [], pledges: ['婦女', '身心障礙'],
    why: '兩者都是特定族群的就業與參與。身心障礙者因此併入這一組，組名一併寫出身障。' },
  { key: 'labour', name: '勞動保障', issues: [10], themes: ['社會保險', '工資與工時', '職業安全', '就業服務', '勞資關係'], memos: ['社會保險協定'], pledges: ['包容成長與非正式經濟', '就業政策與會議機制'],
    why: '承諾裡的非正式經濟、公共就業服務與就業政策放在這一組，是本站的歸類。' },
  { key: 'sme-youth', name: '中小微青年', issues: [5, 9], themes: ['青年'], memos: [], pledges: [],
    why: '備忘錄與承諾沒有對應的類別。' },
];

export const ISSUE_COUNT = 10;

/** 任何一類沒有對到組、或對到的名稱在資料裡不存在，就讓建置失敗 */
export function checkBridges({ cases, feed, mou, insights }, groups = BRIDGES) {
  const bad = (m) => { throw new Error(`apec-bridges.js ${m}`); };
  const used = (k) => new Set(groups.flatMap((g) => g[k]));
  const issues = used('issues');
  for (let i = 1; i <= ISSUE_COUNT; i++) if (!issues.has(i)) bad(`案件議題 ${i} 沒有對到任何一組`);
  for (const r of cases.c) for (const i of r[8]) if (!issues.has(i)) bad(`案件 ${r[2]} 的議題 ${i} 沒有對到任何一組`);
  for (const [label, key, have] of [
    ['會談主題', 'themes', [...feed.themes, ...feed.events.flatMap((v) => v.tp || [])]],
    ['備忘錄類別', 'memos', mou.pacts.flatMap((p) => p.c || [])],
    ['承諾主題', 'pledges', insights.topics],
  ]) {
    const map = used(key), real = new Set(have);
    for (const x of real) if (!map.has(x)) bad(`${label}「${x}」沒有對到任何一組`);
    for (const x of map) if (!real.has(x)) bad(`${label}「${x}」在資料裡不存在`);
  }
}

/** 每一組的件數（同一筆在一組裡只算一次，可以同時在兩組），加上另列的未分類 */
export function bridgeStats(data, groups = BRIDGES) {
  checkBridges(data, groups);
  const { cases, feed, mou, insights } = data;
  const count = (list, pred) => list.filter(pred).length;
  const topics = insights.commitments.map((c) => insights.topics[c.tp]);
  const rows = groups.map((g) => ({
    ...g,
    cases: cases.c.filter((r) => r[8].some((i) => g.issues.includes(i))),
    events: feed.events.filter((v) => (v.tp || []).some((t) => g.themes.includes(t))),
    pacts: mou.pacts.filter((p) => (p.c || []).some((c) => g.memos.includes(c))),
    pledgeCount: count(topics, (t) => g.pledges.includes(t)),
    issueCounts: g.issues.map((i) => ({ i, n: count(cases.c, (r) => r[8].includes(i)) })),
    themeCounts: g.themes.map((t) => ({ t, n: count(feed.events, (v) => (v.tp || []).includes(t)) })),
    memoCounts: g.memos.map((c) => ({ c, n: count(mou.pacts, (p) => (p.c || []).includes(c)) })),
  }));
  const noIssue = cases.c.filter((r) => !r[8].length);
  return {
    groups: rows,
    none: {
      cases: noIssue,
      old: count(noIssue, (r) => r[0] < 2022),
      recent: noIssue.filter((r) => r[0] >= 2022),
      events: feed.events.filter((v) => !(v.tp || []).length),
      pacts: mou.pacts.filter((p) => !(p.c || []).length),
    },
  };
}

export const talkHref = (theme) => `/apec/bilateral/?th=${encodeURIComponent(theme)}&lv=all#evsec`;
export const memoHref = (cat) => `/apec/bilateral/?mc=${encodeURIComponent(cat)}#mou`;
export const caseUrl = (r) => `https://pdb.apec.org/Lists/${r[14][0] === 'p' ? 'Proposals' : 'Concept%20Notes'}/DispForm.aspx?ID=${Number(r[14].slice(1))}`;
