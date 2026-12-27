import raw from '../data/entries.json';
import museFeed from '../data/feed-muse.json';
import researchFeed from '../data/feed-research.json';
import vmFeed from '../data/feed-vm.json';
import weeklyFeed from '../data/feed-weekly.json';
import apecFeed from '../data/feed-apec.json';
import edition from '../data/edition.json';
import { LINES, ALL_TAGS, REGIONS, ALL_DOC_TYPES, KINDS, type Kind, type LineId } from '../data/taxonomy';

export const DATE_KINDS = ['published', 'captured'] as const;
export type DateKind = (typeof DATE_KINDS)[number];

export interface Entry {
  id: string;
  kind: Kind;
  line: LineId;
  tags: string[];
  region?: string;
  doc_type: string;
  date: string; // YYYY-MM-DD、YYYY-MM 或 YYYY
  dateKind?: DateKind; // 缺省 published；captured 表示 date 是收錄日（常設頁）
  title: string;
  original_title?: string;
  summary?: string;
  why?: string;
  judge?: string;
  source: string;
  url?: string;
  note?: string;
  note_slug?: string;
  image?: { src: string; alt: string; credit: string };
  sample?: boolean;
}

const lineIds = new Set(LINES.map((l) => l.id));
const tagNames = new Set(ALL_TAGS.map((t) => t.name));
const regions = new Set<string>(REGIONS);
const docTypes = new Set<string>(ALL_DOC_TYPES);
const kinds = new Set<string>(KINDS);

// 建置時檢查：分類值打錯、示例沒標示、缺必要欄位，一律讓建置失敗。
function check(e: Entry): Entry {
  const bad = (msg: string) => { throw new Error(`entries.json ${e.id}: ${msg}`); };
  if (!e.id || !e.title || !e.source || !e.date) bad('缺少 id、title、source 或 date');
  if (!kinds.has(e.kind)) bad(`kind 不在清單：${e.kind}`);
  if (!lineIds.has(e.line)) bad(`line 不在清單：${e.line}`);
  if (!docTypes.has(e.doc_type)) bad(`doc_type 不在清單：${e.doc_type}`);
  for (const t of e.tags) if (!tagNames.has(t)) bad(`議題標籤不在清單：${t}`);
  if (e.region && !regions.has(e.region)) bad(`region 不在清單：${e.region}`);
  if (e.region && e.line !== 'gov') bad('region 只用於 gov');
  if (!/^\d{4}(-(0[1-9]|1[0-2])(-(0[1-9]|[12]\d|3[01]))?)?$/.test(e.date)) bad(`date 格式錯誤：${e.date}`);
  if (e.dateKind !== undefined && !(DATE_KINDS as readonly string[]).includes(e.dateKind)) bad(`dateKind 不在清單：${e.dateKind}`);
  if (e.url && !/^https?:\/\//.test(e.url)) bad('url 必須是 http 或 https');
  // 公開 repo：示例資料必須在標題標明，避免被當成真實公告。
  if (e.sample && !e.title.startsWith('（示例）')) bad('示例資料標題必須以「（示例）」開頭');
  if (e.sample && e.url) bad('示例資料不得連到真實網址');
  return e;
}

// 手寫條目（entries.json）加上 Muse 看板公開匯出（feed-muse.json，由 tools/import_hub_export.py 產生）。
// 同一個原文網址出現兩次時，留有摘要的那筆；都有摘要就留 Muse 那筆（資料較新）。
const ids = new Set<string>();
// 順序決定同網址時誰留下：Muse 看板 → VM 日報公開事實 → 幕僚週報公開事實 → APEC HRDWG 出版品 → 研究整理 → 手寫。
const all = [...(museFeed as Entry[]), ...(vmFeed as Entry[]), ...(weeklyFeed as Entry[]), ...(apecFeed as Entry[]), ...(researchFeed as Entry[]), ...(raw as Entry[])].map((e) => {
  if (ids.has(e.id)) throw new Error(`重複 id：${e.id}`);
  ids.add(e.id);
  return check(e);
});
const byUrl = new Map<string, Entry>();
const merged: Entry[] = [];
for (const e of all) {
  if (!e.url) { merged.push(e); continue; }
  const key = e.url.replace(/^https?:\/\//, '').replace(/\/$/, '');
  const prev = byUrl.get(key);
  if (!prev) { byUrl.set(key, e); merged.push(e); continue; }
  if (!prev.summary && e.summary) { merged[merged.indexOf(prev)] = e; byUrl.set(key, e); }
}
export const ENTRIES: Entry[] = merged.sort((a, b) => (a.date < b.date ? 1 : a.date > b.date ? -1 : 0));

export const EDITION = edition as {
  date: string; sample: boolean; headline: string; more: string; picks: string[]; recommended: string[];
};

export const byId = (id: string) => {
  const e = ENTRIES.find((x) => x.id === id);
  if (!e) throw new Error(`edition.json 指到不存在的條目：${id}`);
  return e;
};

export const ofKind = (...k: Kind[]) => ENTRIES.filter((e) => k.includes(e.kind));

// 動態頁收新聞、報告、筆記；論文（數量大）、影片、工具只在自己的分頁、主題頁與右欄。
export const FEED_KINDS: Kind[] = ['news', 'report', 'note'];

const WD = ['日', '一', '二', '三', '四', '五', '六'];
export function dayLabel(date: string): string {
  const p = date.split('-').map(Number);
  if (p.length === 3) {
    const wd = new Date(Date.UTC(p[0], p[1] - 1, p[2])).getUTCDay();
    return `${p[1]} 月 ${p[2]} 日（${WD[wd]}）`;
  }
  if (p.length === 2) return `${p[0]} 年 ${p[1]} 月`;
  return `${p[0]} 年`;
}
// 清單的日期標題：和資料最新一天不同年的日期要寫出年份，跨年瀏覽才不會混淆。
export const headingLabel = (date: string, anchor: string) =>
  date.length === 10 && date.slice(0, 4) !== anchor.slice(0, 4) ? `${date.slice(0, 4)} 年 ${dayLabel(date)}` : dayLabel(date);
export function shortDate(date: string): string {
  const p = date.split('-').map(Number);
  if (p.length === 3) return `${p[1]} 月 ${p[2]} 日`;
  if (p.length === 2) return `${p[0]} 年 ${p[1]} 月`;
  return `${p[0]} 年`;
}

// 顯示用日期：dateKind 為 captured（常設頁）時加「收錄日」標籤，其餘與 shortDate 相同。
export function dateLabel(date: string, kind?: DateKind): string {
  return kind === 'captured' ? `收錄日 ${shortDate(date)}` : shortDate(date);
}

// arXiv 的日期是公告日，不是研究完成或期刊刊登的日期，顯示時寫明。
export const isArxiv = (e: Entry) => e.source.startsWith('arXiv');
export function entryDate(e: Entry): string {
  return isArxiv(e) ? `arXiv 公告日 ${shortDate(e.date)}` : dateLabel(e.date, e.dateKind);
}

// 工具依星數排時沒有日期標題，每則要寫出年份和日期種類。GitHub 專案的日期是匯入時的最後更新日。
export function toolDate(e: Entry): string {
  const [y, m, d] = e.date.split('-').map(Number);
  const day = `${y} 年${m ? ` ${m} 月` : ''}${d ? ` ${d} 日` : ''}`;
  return `${e.dateKind === 'captured' ? '收錄日' : e.source === 'GitHub' ? '最後更新' : '發布日'} ${day}`;
}

export function entryHref(e: Entry): string {
  if (e.note_slug) return `/notes/${e.note_slug}/`;
  if (e.url) return e.url;
  return `/#${e.id}`;
}

export function countTags(list: Entry[]): Map<string, number> {
  const m = new Map<string, number>();
  for (const e of list) for (const t of e.tags) m.set(t, (m.get(t) ?? 0) + 1);
  return m;
}
