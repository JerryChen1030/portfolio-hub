// 建置時檢查 apec-insights.json（/apec/insights/ 的數字與 36 項承諾）：格式錯就讓建置失敗。
// 數字是一次算好的靜態結果，沒有自動更新；tools/tests/test_apec_insights.py 會從公開的 CSV 重算能重算的部分。
import data from '../data/apec-insights.json';

type Link = [string, string];
export interface Commitment { id: number; y: number; lv: string; tp: number; doc: string; u: string; q: string; p: string; g: [number, number]; /** 重判前的兩份判定，和現在不同才有 */ was?: [number, number]; report: boolean; why: string[]; note?: string; ev: Link[]; seen?: Link[] }

const NOT_FOUND = data.grades.indexOf('找不到公開後續');
export const commitments = data.commitments as unknown as Commitment[];

const https = (u: string) => /^https:\/\/[^\s"<>]+$/.test(u);
if (commitments.length !== 36 || commitments.some((c, i) => c.id !== i + 1)) throw new Error('apec-insights.json：承諾要剛好 36 項，編號 1～36 依序');
for (const c of commitments) {
  const bad = (m: string) => { throw new Error(`apec-insights.json 第 ${c.id} 項：${m}`); };
  if (!c.p || !c.doc || !c.q || !c.lv || !(c.y >= 2010 && c.y <= 2024)) bad('缺少承諾、出處、原文、層級，或年份超出範圍');
  if (!https(c.u)) bad('承諾原文要有 https 連結');
  if (c.g.length !== 2 || c.g.some((g) => !data.grades[g])) bad('判定值不在清單內');
  if (c.was && (c.was.length !== 2 || c.was.some((g) => !data.grades[g]) || String(c.was) === String(c.g) || !data.rejudged.includes(c.id))) bad('was 只給重判後改變的項目');
  if (!data.topics[c.tp]) bad('主題不在清單內');
  if (c.why.length !== (c.g[0] === c.g[1] ? 1 : 2) || c.why.some((w) => !w)) bad('判定相同寫一句依據，判定不同寫兩句');
  for (const [t, u] of [...c.ev, ...(c.seen ?? [])]) if (!t || !https(u)) bad(`連結格式錯誤：${u}`);
  // 找不到後續的，列查過的文件；其他判定一定要有證據連結
  if (c.g.every((g) => g === NOT_FOUND) ? !c.seen?.length || c.ev.length : !c.ev.length) bad('缺少後續證據，或缺少查過的文件');
}

const same = commitments.filter((c) => c.g[0] === c.g[1]);
/** 兩份判定相同的項數 */
export const agreed = same.length;
/** 依判定分組；兩份判定不同的自成一組，放最後 */
export const groups = [
  ...data.grades.map((name, g) => ({ key: String(g), name, items: same.filter((c) => c.g[0] === g) })),
  { key: 'd', name: '兩份判定不同', items: commitments.filter((c) => c.g[0] !== c.g[1]) },
].filter((g) => g.items.length);

// 兩份判定都是達成、內容是交出報告、計畫、路徑圖或架構的
if (data.delivered.some((id) => !same.some((c) => c.id === id && c.g[0] === 0))) throw new Error('apec-insights.json：delivered 只能放兩份判定都是達成的項目');

const sum = (rows: { n: number }[]) => rows.reduce((n, r) => n + r.n, 0);
if (sum(data.tiers) !== data.notes.n || sum(data.years) !== data.notes.n) throw new Error('apec-insights.json：分級或各年件數加起來不等於總件數');
for (const t of [...data.tiers, ...data.years]) if (Math.abs((100 * t.ok) / t.n - t.rate) > 0.051) throw new Error(`apec-insights.json：核定率和件數對不上：${JSON.stringify(t)}`);

export default data;
