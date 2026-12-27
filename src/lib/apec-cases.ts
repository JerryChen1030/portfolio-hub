// APEC 官方專案資料庫的案件（src/data/apec-cases.json）：建置時檢查，並算出「議題 × 論壇」對照表。
import raw from '../data/apec-cases.json';

// 每列：年、論壇、編號、英文案名、中文案名、提案方、聯署方、狀態、議題、分組、開始、完成、經費、自籌、官方頁（p 計畫書／c 概念文件＋編號）、總經費（自籌案的計畫經費，或補助案的 APEC 經費＋共同出資；0 或沒有這一欄＝官方頁金額為 0，或補助案沒有共同出資）、官方頁標示的主題（有標才有這一欄）
type Row = [number, number, string, string, string, number[], number[], number, number[], number, string, string, number, number, string, number?, string[]?];
export const ISSUES: [string, string][] = [
  ['AI 與數位技能', '人的數位與 AI 能力、AI 對工作的影響'], ['綠色技能', '能源轉型與綠色產業需要的技能與就業'], ['職訓與技能認可', '技職教育、學徒制、職能標準、證照與資歷互認'], ['學校與高等教育', '教師、課程、STEM、大學合作'], ['青年', '青年就業與培力'],
  ['婦女', '婦女就業、創業與職場平等'], ['身心障礙者', '就業、無障礙與輔助科技'], ['高齡與照顧', '高齡勞工、銀髮經濟、照顧工作'], ['中小企業與創業', '中小企業與創業者的人才培育'], ['勞動保障與就業服務', '社會保障、職業安全、非正式就業、公共就業服務'],
];
export const NETS = ['', 'CBN', 'LSPN', 'EDNET', '跨分組'];
// 官方頁本身就把完成日寫得比開始日早的案件：照原文登，清單上加註。其他案件出現這種情形就是抓錯，讓建置失敗。
const ODD_DATES = ['ATCWG_101_2024A', 'CN_OFWG_201_2023', 'HRD 05 2019S', 'HRD 09 2018S'];
const rows = raw.c as unknown as Row[];
if (raw.en.length !== raw.e.length || raw.en.some((n) => !n)) throw new Error('apec-cases.json 經濟體英文名稱要和中文一一對應');
for (const r of rows) {
  const bad = (m: string) => { throw new Error(`apec-cases.json ${r[2]} ${r[3]}: ${m}`); };
  if (!(r[0] >= 2006 && r[0] <= 2035) || !raw.f[r[1]]) bad('年份或論壇錯誤');
  if (!r[3] || !r[4]) bad('缺少案名');
  if (!r[5].every((i) => raw.e[i]) || !r[6].every((i) => raw.e[i])) bad('經濟體錯誤');
  if (!(r[7] >= 0 && r[7] <= 6) || !r[8].every((i) => i >= 1 && i <= ISSUES.length) || NETS[r[9]] === undefined) bad('狀態或議題錯誤');
  if (r[10] && r[11] && r[10] > r[11] && !ODD_DATES.includes(r[2])) bad('完成日早於開始日');
  if (!/^[pc]\d+$/.test(r[14])) bad('官方頁編號錯誤');
  if (r[15] && !(Number.isInteger(r[15]) && r[15] > r[12] && (r[13] || r[12]))) bad('總經費錯誤');
  if (r[16] !== undefined && !(r[16].length && r[16].every((t) => typeof t === 'string' && t))) bad('主題欄錯誤');
}
export const forums = raw.f as [string, string][];
export const at = raw.at;
export const total = rows.length;
export const hrdwg = rows.filter((r) => r[1] === 0).length;
const recent = rows.filter((r) => r[0] >= 2022);
// 欄：HRDWG 的四類，再來是這些議題上案件最多的論壇；其餘併成「其他」。
export const cols = [...NETS.slice(1).map((n, i) => ({ k: `n${i + 1}`, n, full: i < 3 ? 'HRDWG 的分組' : 'HRDWG，同時屬於兩個以上分組' })),
  ...forums.slice(1, 10).map(([n, full], i) => ({ k: `f${i + 1}`, n, full })), { k: 'fx', n: '其他', full: forums.slice(10).map((f) => f[1]).join('、') }];
const col = (r: Row) => (r[1] === 0 ? `n${r[9]}` : r[1] < 10 ? `f${r[1]}` : 'fx');
export const matrix = ISSUES.map((_, i) => { const q = recent.filter((r) => r[8].includes(i + 1)); return { total: q.length, cells: cols.map((c) => q.filter((r) => col(r) === c.k).length) }; });
export const otherForums = new Set(recent.filter((r) => r[1] > 0).map((r) => r[1])).size;
export const crossCount = recent.filter((r) => r[1] > 0).length;
export const recentHrdwg = recent.filter((r) => r[1] === 0).length;
