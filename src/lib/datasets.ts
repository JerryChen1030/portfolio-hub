// 可下載的資料集。/about/ 的總覽表和 /download/ 的 JSON、CSV 由這一份產生，筆數每次建置重算。
// 每一列都要有原始連結（或本站頁面）與來源類型，缺了就讓建置失敗。
import { readFileSync } from 'node:fs';
import { getCollection } from 'astro:content';
import { ENTRIES } from './entries';
import { OECD, OECD_UPDATED } from './oecd';
import { STATUS, TYPE, standardHref } from './ilo';
import { parseCsv } from './csv.js';
import { caseUrl } from './apec-bridges.js';
import { basis, state } from '../scripts/apec-mou.js';
import { ISSUES, NETS } from './apec-cases';
import { LINE_NAME } from '../data/taxonomy';
import cases from '../data/apec-cases.json';
import feed from '../data/feed-events.json';
import mou from '../data/apec-mou.json';
import laws from '../data/apec-laws.json';
import insights from '../data/apec-insights.json';
import hrdwg from '../data/apec-hrdwg.json';
import dd from '../data/due-diligence.json';
import ddTools from '../data/due-diligence-tools.json';

export interface Dataset {
  key: string; name: string; page: string;
  /** 總覽表寫的筆數與單位；rows 是下載檔的列數，兩者可能不同（備忘錄一份有多列） */
  count: number; unit: string; period: string; update: string;
  cols: string[]; rows: Record<string, unknown>[];
  /** 哪一欄是原始連結、哪一欄是來源類型 */
  link: string; kind: string;
}

const KIND_NAME: Record<string, string> = { news: '新聞', report: '報告', paper: '論文', video: '影片', tool: '工具', note: '筆記' };
const FORCE: Record<string, string> = { law: '有拘束力', soon: '已通過，義務還沒開始', soft: '沒有拘束力', draft: '草案、談判中或尚未生效' };
const CASE_STATES = ['未獲原則核定', '已獲原則核定', '執行中', '已完成', '已撤案', '核定後撤銷', '狀態未載明'];
const EVENT_KINDS = ['會談', '協議', '法規與政策'];

// 盡職調查清單沒有來源類型欄，依網域判定；認不得的寫「其他」，不當成官方
const INTL = /(^|\.)(ilo\.org|oecd\.org|ohchr\.org|asean\.org)$/;
const OFFICIAL = /(\.gov(\.[a-z]{2})?|\.go\.jp|(^|\.)europa\.eu|\.admin\.ch|(^|\.)(parl\.ca|gesetze-im-internet\.de|assemblee-nationale\.fr|rijksoverheid\.nl|parliament\.nz|baochinhphu\.vn|gob\.pe))$/;
function hostKind(url: string, site: URL) {
  const { hostname: host, pathname } = new URL(url);
  if (INTL.test(host) || (host === site.hostname && pathname.startsWith('/standards/'))) return '國際組織'; // 站內的勞動標準頁是 ILO 文書全文
  if (OFFICIAL.test(host)) return '官方';
  if (/(^|\.)lovdata\.no$/.test(host)) return '法規資料庫';
  return /(^|\.)globalnaps\.org$/.test(host) ? '研究機構' : '其他';
}

const slash = (d: string) => d.replaceAll('-', '/');
const span = (dates: string[]) => { const q = [...dates].sort(); return q.length ? `${slash(q[0].slice(0, 10))}～${slash(q.at(-1)!.slice(0, 10))}` : '無'; };
const years = (ys: number[]) => `${Math.min(...ys)}～${Math.max(...ys)} 年`;
const obj = (cols: string[], v: unknown[]) => Object.fromEntries(cols.map((c, i) => [c, v[i] ?? '']));

let cache: Promise<Dataset[]> | undefined;

export function datasets(site: URL): Promise<Dataset[]> {
  return (cache ??= build(site));
}

async function build(site: URL): Promise<Dataset[]> {
  const abs = (p: string) => (p.startsWith('/') ? new URL(p, site).href : p);
  const out: Dataset[] = [];
  const add = (d: Omit<Dataset, 'count' | 'rows'> & { count?: number; values: unknown[][] }) => {
    const { values, ...rest } = d;
    const rows = values.map((v) => obj(d.cols, v));
    for (const r of rows) if (!r[d.link] || !r[d.kind]) throw new Error(`datasets.ts ${d.key}：有一列缺原始連結或來源類型：${JSON.stringify(r).slice(0, 120)}`);
    out.push({ ...rest, rows, count: d.count ?? rows.length });
  };

  const entries = ENTRIES.filter((e) => !e.sample);
  add({
    key: 'entries', name: '每日動態、報告、論文與工具', page: '/', unit: '則', update: '每天', period: span(entries.map((e) => e.date)),
    cols: ['編號', '類型', '日期', '日期種類', '主題線', '議題標籤', '地區', '文件類型', '來源', '中文標題', '原文標題', '摘要', '原始連結'], link: '原始連結', kind: '來源', // 每日條目沒有「官方、媒體」分類，只有來源名稱與文件類型
    values: entries.map((e) => [e.id, KIND_NAME[e.kind], e.date, e.dateKind === 'captured' ? '收錄日' : '刊登日', LINE_NAME[e.line], e.tags, e.region, e.doc_type, e.source, e.title, e.original_title, e.summary, e.url ?? abs(e.note_slug ? `/notes/${e.note_slug}/` : `/#${e.id}`)]),
  });

  add({
    key: 'oecd-publications', name: 'OECD 勞動相關出版品目錄', page: '/reports/oecd/', unit: '則', update: `不定期匯入，最近一次 ${slash(OECD_UPDATED.slice(0, 10))}`, period: span(OECD.map((e) => e.date)),
    cols: ['日期', '中文標題', '原文標題', '類型', '來源類型', '原始連結'], link: '原始連結', kind: '來源類型',
    values: OECD.map((e) => [e.date, e.title, e.orig, e.type, '國際組織', e.url]),
  });

  const ilo = (await getCollection('ilo')).map((x) => x.data).sort((a, b) => a.code.localeCompare(b.code, 'en', { numeric: true }));
  add({
    key: 'ilo-instruments', name: 'ILO 公約、議定書與建議書', page: '/standards/', unit: '份', update: `自 ILO NORMLEX 抓取，最近一次 ${slash(ilo.map((x) => x.fetched_at.slice(0, 10)).sort().at(-1)!)}`, period: years(ilo.map((x) => +x.year).filter(Boolean)),
    cols: ['編號', '文書類型', '分類', '年份', '名稱', '現行狀態', '本站全文頁', '來源類型', '原始連結'], link: '原始連結', kind: '來源類型',
    values: ilo.map((x) => [x.code, TYPE[x.type] ?? x.type, x.category, x.year, x.title, STATUS[x.status]?.[0] ?? x.status, abs(standardHref(x.code)), '國際組織', x.source_url]),
  });

  add({
    key: 'due-diligence', name: '企業人權盡職調查的國際準則與各國法律', page: '/standards/due-diligence/', unit: '份', update: `人工查證，查證日 ${slash(dd.as_of)}`, period: `查證日 ${slash(dd.as_of)} 的狀態`,
    cols: ['國家或組織', '名稱', '原文名', '機關', '效力', '年份', '適用對象', '要求', '現況', '與國際標準的關係', '補充連結', '來源類型', '原始連結'], link: '原始連結', kind: '來源類型',
    values: (dd.items as any[]).map((i) => [i.p, i.n, i.o, i.b, FORCE[i.f], i.y, i.w, i.r, i.s, i.i, (i.links ?? []).map(abs), hostKind(abs(i.u), site), abs(i.u)]),
  });

  add({
    key: 'due-diligence-tools', name: '企業人權調查工具、指標與揭露標準', page: '/standards/due-diligence-tools/', unit: '項', update: `人工查證，查證日 ${slash(ddTools.as_of)}`, period: `查證日 ${slash(ddTools.as_of)} 的版本`,
    cols: ['步驟', '名稱', '原文名', '機構', '版本', '拿得到什麼', '怎麼用', '中文版', '費用', '更新與限制', '來源類型', '原始連結'], link: '原始連結', kind: '來源類型',
    values: (ddTools.items as any[]).map((i) => [i.g, i.n, i.o, i.b, i.v, i.get, i.use, i.zh, i.fee, i.s, '發布機構網頁', abs(i.u)]),
  });

  const caseRows = cases.c as unknown as any[][];
  add({
    key: 'apec-cases', name: 'APEC 人力相關案件', page: '/apec/projects/', unit: '件', update: `自 APEC 專案資料庫讀取，讀取日 ${slash(cases.at)}`,
    period: `${years(caseRows.map((r) => r[0]))}（其他論壇只收 ${Math.min(...caseRows.filter((r) => r[1] > 0).map((r) => r[0]))} 年起）`,
    cols: ['年', '論壇', '編號', '中文案名（本站翻譯）', '英文案名', '提案方', '聯署方', '狀態', '議題', 'HRDWG 分組', '來源類型', '原始連結'], link: '原始連結', kind: '來源類型',
    values: caseRows.map((r) => [r[0], cases.f[r[1]][0], r[2], r[4], r[3], r[5].map((k: number) => cases.e[k]), r[6].map((k: number) => cases.e[k]), CASE_STATES[r[7]], r[8].map((i: number) => ISSUES[i - 1][0]), NETS[r[9]], '官方', caseUrl(r)]),
  });

  // public/ 的檔不經打包，建置時從專案根目錄直接讀
  const notes = parseCsv(readFileSync('public/apec/insights/apec-concept-notes.csv', 'utf8'));
  add({
    key: 'apec-concept-notes', name: 'APEC 概念文件（案件分析用）', page: '/apec/insights/', unit: '件', update: `一次抓取（${slash(insights.captured)}），不自動更新`, period: `${insights.notes.years.join('～')} 年`,
    cols: [...notes.cols, 'source_type'], link: 'url', kind: 'source_type',
    values: notes.rows.map((r: Record<string, string>) => [...notes.cols.map((c: string) => r[c]), '官方']),
  });

  const zh = (n: string) => { const k = cases.en.indexOf(n); return k < 0 ? (feed.names as Record<string, string>)[n] ?? (mou.names as Record<string, string>)[n] ?? n : cases.e[k]; };
  const events = feed.events as any[];
  add({
    key: 'apec-talks', name: 'APEC 經濟體的勞動會談、協議與法規', page: '/apec/bilateral/', unit: '筆', update: `程式收錄與逐筆核對並用，核對日 ${slash(feed.checked)}`, period: span(events.map((v) => v.d)),
    cols: ['日期', '類別', '標題', '摘要', '參與方', '層級', '進展', '主題', '收錄方式', '另見', '來源類型', '原始連結'], link: '原始連結', kind: '來源類型',
    values: events.map((v) => [v.d, EVENT_KINDS[v.k], v.t, v.s, v.a.map(zh), v.lv, v.st, v.tp, v.auto ? '自動整理' : '', v.m, v.src, v.u]),
  });

  // 查不到的格子沒有連結，只在專頁列出，不放進下載檔
  const lawRows = (laws.laws as any[]).filter((v) => v.u);
  add({
    key: 'apec-laws', name: 'APEC 經濟體現行主要勞動法規', page: '/apec/#economies', unit: '部', update: `人工核對後更新，核對日 ${slash(laws.checked)}`, period: `查證日 ${slash(laws.checked)} 的狀態`,
    cols: ['經濟體', '項目', '結論', '中文名稱（本站翻譯）', '原文名稱', '制定', '最近修正', '修正內容', '重點', '修正的連結', '來源類型', '原始連結'], link: '原始連結', kind: '來源類型',
    values: lawRows.map((v) => [zh(v.e), laws.topics[v.p], v.st, v.n, v.o, v.y, v.a, v.an, v.s, v.au, v.src, v.u]),
  });

  const memoRows: unknown[][] = [];
  for (const p of mou.pacts as any[]) {
    // 現況與依據用頁面卡片同一支函式；雙向協定沒有派遣與接收之分，兩方欄都加註
    const side = (n: string) => (p.mu ? `${zh(n)}（雙向）` : zh(n));
    const shared = (mou.notes as any[]).filter((n) => n.r === p.r && n.p === p.p);
    const head = [side(p.r), side(p.s), p.p, p.c, state(p), basis(p), [p.n, ...shared.map((n) => n.t)].filter(Boolean).join(' '), p.mu ? '是，不分派遣與接收' : '', p.t, p.ef, p.x, p.xc ? `依條文推算${p.xb ? `：${p.xb}` : ''}` : ''];
    for (const [d, t, u, k] of p.e) memoRows.push([...head, '時間點', d, t, k, u]);
    for (const [t, u, k] of p.q ?? []) memoRows.push([...head, '條文或佐證', '', t, k, u]);
    for (const [t, u, k] of shared.flatMap((n) => n.q)) memoRows.push([...head, '共用註記的來源', '', t, k, u]);
  }
  add({
    key: 'apec-memos', name: '政府間勞務備忘錄', page: '/apec/bilateral/#mou', unit: '份', count: mou.pacts.length, update: `人工核對後更新，核對日 ${slash(mou.checked)}`, period: span(mou.pacts.flatMap((p: any) => p.e.map((x: string[]) => x[0]))),
    cols: ['接收方', '派遣方', '制度別', '類別', '現況', '現況依據', '註記', '雙向', '說明', '生效日', '到期日', '到期日依據', '紀錄種類', '日期', '事件', '來源類型', '原始連結'], link: '原始連結', kind: '來源類型',
    values: memoRows,
  });

  add({
    key: 'apec-commitments', name: 'APEC 人力資源承諾與後續查核', page: '/apec/insights/#follow', unit: '項', update: `一次查核，連結查核日 ${slash(insights.checked)}`, period: years(insights.commitments.map((c) => c.y)),
    cols: ['編號', '年', '層級', '主題', '承諾（本站改寫）', '英文原句', '出處文件', '第一份判定', '第二份判定', '重判前的判定', '後續證據', '查過的文件', '來源類型', '原始連結'], link: '原始連結', kind: '來源類型',
    values: (insights.commitments as any[]).map((c) => [c.id, c.y, c.lv, insights.topics[c.tp], c.p, c.q, c.doc, insights.grades[c.g[0]], insights.grades[c.g[1]], (c.was ?? []).map((g: number) => insights.grades[g]), c.ev.map((x: string[]) => x.join(' ')), (c.seen ?? []).map((x: string[]) => x.join(' ')), '官方', c.u]),
  });

  add({
    key: 'apec-guidance', name: 'APEC 領袖與部長會議政策指引（人力資源）', page: '/apec/', unit: '筆', update: `人工核對，核對日 ${slash(hrdwg.at)}`, period: years(hrdwg.tasks.map((t) => +t.d.slice(0, 4))),
    cols: ['時間', '會議', '文件', '段落', '指引內容', '對應分組', '文件明列 HRDWG', '來源類型', '原始連結'], link: '原始連結', kind: '來源類型',
    values: (hrdwg.tasks as any[]).map((t) => [t.d, t.by, t.t, t.p, t.s, t.n, t.x ? '是' : '', '官方', t.u]),
  });

  return out;
}
