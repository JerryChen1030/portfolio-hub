// APEC 提案數、聯署數的唯一算法。各頁、瀏覽器端與 tools/tests 都讀這一支，不要各自數。
// 用 .js 是讓測試可以直接用 node 執行。rows 是 src/data/apec-cases.json 的 c：
// r[0] 年、r[1] 論壇（0 是 HRDWG）、r[5] 提案方、r[6] 聯署方。

export const DEFAULT_FROM = 2022;
/** HRDWG 以外的論壇，本站只收這一年起的案件 */
export const OTHER_FROM = 2022;
/** 起始年早於 OTHER_FROM 時，要在數字旁邊講的一句（不含句號）；否則是空字串 */
export const coverage = (from) => (from < OTHER_FROM ? `其他論壇只收 ${OTHER_FROM} 年起` : '');

export const inPeriod = (rows, from = DEFAULT_FROM) => rows.filter((r) => r[0] >= from);

/** 一個經濟體：提案 p（其中 HRDWG ph）、聯署 c（其中 HRDWG ch）。不論有沒有列聯署方、審查狀態。 */
export function counts(rows, eco, from) {
  const q = inPeriod(rows, from), p = q.filter((r) => r[5].includes(eco)), c = q.filter((r) => r[6].includes(eco));
  const h = (x) => x.filter((r) => r[1] === 0).length;
  return { p: p.length, ph: h(p), c: c.length, ch: h(c) };
}

/** 提案或聯署過的案件 */
export const involved = (rows, eco, from) => inPeriod(rows, from).filter((r) => r[5].includes(eco) || r[6].includes(eco));

export const proposalText = (n) => `提案 ${n.p} 件（其中 HRDWG ${n.ph} 件）`;
export const cosignText = (n) => `聯署 ${n.c} 件（其中 HRDWG ${n.ch} 件）`;

/** 比例、對照表與聯署圖的母體：HRDWG 且有列聯署方的案 */
export const signed = (rows, from) => inPeriod(rows, from).filter((r) => r[1] === 0 && r[6].length);

/** cosigner 聯署 proposer 幾件：n 是分子，of 是分母（proposer 提出且有列聯署方的案） */
export function share(rows, proposer, cosigner, from) {
  const q = signed(rows, from).filter((r) => r[5].includes(proposer));
  return { n: q.filter((r) => r[6].includes(cosigner)).length, of: q.length };
}

/** 經濟體專頁的合作對象：所有論壇列有聯署方的案。n／of 是全部，hn／hof 是其中 HRDWG */
export function partnerShare(rows, proposer, cosigner, from) {
  const q = inPeriod(rows, from).filter((r) => r[6].length && r[5].includes(proposer));
  const y = q.filter((r) => r[6].includes(cosigner));
  return { n: y.length, of: q.length, hn: y.filter((r) => r[1] === 0).length, hof: q.filter((r) => r[1] === 0).length };
}

/** 頁尾的口徑說明 */
export const METHOD = '提案數是 APEC 專案資料庫把該經濟體列為提案方的件數，不論有沒有列聯署方、也不論審查結果；聯署數是列為聯署方的件數。HRDWG 收 2006 年起的案件，其他論壇只收 2022 年以來與人力有關的案件，預設看 2022 年起。「A 聯署 B 幾件」這類比例的分母只算 B 提出且有列聯署方的案，和提案數不同：總覽頁的比例、對照表和圖只算 HRDWG，各經濟體專頁的合作對象算所有論壇，並另列其中的 HRDWG。';
