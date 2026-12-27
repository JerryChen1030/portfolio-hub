// 清單頁共用：每份清單先在網頁裡放前 FIRST 則，其餘放進 /data/<清單>.<內容雜湊>.json，捲到底、篩選或搜尋時才下載（W-0464）。
// JSON 裡放的是同一個 FeedItem 產生的 HTML，版面只有一份樣板。
import { createHash } from 'node:crypto';
import { experimental_AstroContainer as AstroContainer } from 'astro/container';
import FeedItem from '../components/FeedItem.astro';
import { ALL_TAGS } from '../data/taxonomy';
import { span, starCount } from './daterange.js';
import { EDITION, ENTRIES, FEED_KINDS, headingLabel, ofKind, type Entry } from './entries';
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
  // 和時間段「近 30 天」的總則數同一口徑：只知道年或月、可能早於起日的不列。
  home: feed.filter((e) => span(e.date)![0] >= cutoff),
  // 全部動態：首頁選了時間段才下載。
  all: feed,
  report: ofKind('report'), paper: ofKind('paper'), tool: ofKind('tool'), video: ofKind('video'), note: ofKind('note'),
  ...Object.fromEntries(ALL_TAGS.map((t) => [`topic-${t.slug}`, ENTRIES.filter((e) => e.tags.includes(t.name))])),
  ...Object.fromEntries(months.map((m) => [`month-${m}`, feed.filter((e) => monthKey(e.date) === m)])),
};

/** 這份清單資料最新的一天（時間段快選的基準）與最早的一天。 */
// 一般是最新那筆完整日期；清單最新的部分只知道年月時，取那段期間的最後一天（不超過全站最新）。
export function anchorOf(list: string) {
  const first = LISTS[list][0], full = LISTS[list].find((e) => e.date.length === 10)?.date;
  if (!first) return newest;
  const [start, end] = span(first.date)!;
  return full && full >= start ? full : end < newest ? end : newest;
}
export const earliestOf = (list: string) => span(LISTS[list].at(-1)!.date)![0];
export const homeFrom = cutoff;
// 網頁裡已經有幾則；全部動態接在首頁網頁裡那幾則之後。
export const inlineCount = (list: string) => (list === 'all' ? Math.min(FIRST, LISTS.home.length) : FIRST);

const container = AstroContainer.create();
const rendered = new Map<string, Promise<string>>();
const html = (e: Entry) => {
  if (!rendered.has(e.id)) rendered.set(e.id, container.then((c) => c.renderToString(FeedItem, { props: { entry: e } })).then((s) => s.replace(/^<!DOCTYPE html>/i, '').trim()));
  return rendered.get(e.id)!;
};

const files = new Map<string, Promise<{ name: string; body: string }>>();
/** 清單不在網頁裡的條目。每筆是 [主題線, 標籤, 地區, 文件類型, 日期, 日期標題, HTML, 星數, 是否收錄日]。 */
export function rest(list: string) {
  if (!files.has(list)) files.set(list, Promise.all(LISTS[list].slice(inlineCount(list)).map(async (e) => [e.line, e.tags.join('|'), e.region ?? '', e.doc_type, e.date, headingLabel(e.date, anchorOf(list)), await html(e), starCount(e.note), e.dateKind === 'captured' ? 1 : 0])).then((rows) => {
    const body = JSON.stringify(rows);
    return { body, name: `${list}.${createHash('sha256').update(body).digest('hex').slice(0, 10)}` };
  }));
  return files.get(list)!;
}
