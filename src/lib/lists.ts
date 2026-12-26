// 清單頁共用：每份清單先在網頁裡放前 FIRST 則，其餘放進 /data/<清單>.<內容雜湊>.json，捲到底、篩選或搜尋時才下載（W-0464）。
// JSON 裡放的是同一個 FeedItem 產生的 HTML，版面只有一份樣板。
import { createHash } from 'node:crypto';
import { experimental_AstroContainer as AstroContainer } from 'astro/container';
import FeedItem from '../components/FeedItem.astro';
import { ALL_TAGS } from '../data/taxonomy';
import { EDITION, ENTRIES, FEED_KINDS, dayLabel, ofKind, type Entry } from './entries';
import { monthKey } from './month';

export const FIRST = 50;

// 首頁只放最近 30 天的動態；更早的動態依月份放在 /archive/（2026-12-22 站主同意）。
export const RECENT_DAYS = 30;
const feed = ofKind(...FEED_KINDS);
export const newest = feed.find((e) => e.date.length === 10)?.date ?? EDITION.date;
const since = new Date(newest + 'T00:00:00Z');
since.setUTCDate(since.getUTCDate() - (RECENT_DAYS - 1));
const cutoff = since.toISOString().slice(0, 10);

const months = [...new Set(feed.map((e) => monthKey(e.date)))];
export const LISTS: Record<string, Entry[]> = {
  home: feed.filter((e) => e.date >= cutoff),
  report: ofKind('report'), paper: ofKind('paper'), tool: ofKind('tool'), video: ofKind('video'), note: ofKind('note'),
  ...Object.fromEntries(ALL_TAGS.map((t) => [`topic-${t.slug}`, ENTRIES.filter((e) => e.tags.includes(t.name))])),
  ...Object.fromEntries(months.map((m) => [`month-${m}`, feed.filter((e) => monthKey(e.date) === m)])),
};

const container = AstroContainer.create();
const rendered = new Map<string, Promise<string>>();
const html = (e: Entry) => {
  if (!rendered.has(e.id)) rendered.set(e.id, container.then((c) => c.renderToString(FeedItem, { props: { entry: e } })).then((s) => s.replace(/^<!DOCTYPE html>/i, '').trim()));
  return rendered.get(e.id)!;
};

const files = new Map<string, Promise<{ name: string; body: string }>>();
/** 清單第 FIRST 則以後的條目。每筆是 [主題線, 標籤, 地區, 文件類型, 日期, 日期標題, HTML]。 */
export function rest(list: string) {
  if (!files.has(list)) files.set(list, Promise.all(LISTS[list].slice(FIRST).map(async (e) => [e.line, e.tags.join('|'), e.region ?? '', e.doc_type, e.date, dayLabel(e.date), await html(e)])).then((rows) => {
    const body = JSON.stringify(rows);
    return { body, name: `${list}.${createHash('sha256').update(body).digest('hex').slice(0, 10)}` };
  }));
  return files.get(list)!;
}
