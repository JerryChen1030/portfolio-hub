// OECD 出版品目錄（/reports/oecd/）。只有日期、中文標題、原文標題、類型與原文連結，沒有摘要，
// 所以不併進 ENTRIES 與「報告精讀」。清單的分批載入與篩選沿用 lists.ts／feed.js 的作法：
// 網頁裡放前 FIRST 筆，其餘放進 /data/oecd.<內容雜湊>.json。
import { createHash } from 'node:crypto';
import { experimental_AstroContainer as AstroContainer } from 'astro/container';
import catalogue from '../data/oecd-catalogue.json';
import OecdItem from '../components/OecdItem.astro';
import { dayLabel } from './entries';
import { FIRST } from './lists';

export interface OecdEntry { date: string; title: string; orig: string; type: string; url: string; tags: string[] }

export const OECD: OecdEntry[] = catalogue.items;
export const OECD_INPUT: number = catalogue.input;
export const OECD_REMOVED = catalogue.removed as [string, number][];
export const OECD_UPDATED: string = catalogue.updated;
const LANGS: Record<string, string> = { fr: '法文版', lv: '拉脫維亞文版', es: '西班牙文版', de: '德文版', it: '義大利文版', pt: '葡萄牙文版', ja: '日文版', ko: '韓文版', bg: '保加利亞文版' };
/** 網址最後是 -fr.html 這類代碼時，回傳語言代碼與標示；英文版回傳 undefined。 */
export const oecdLang = (url: string) => {
  const code = url.match(/-([a-z]{2})\.html$/)?.[1];
  return code && LANGS[code] ? { code, label: LANGS[code] } : undefined;
};
/** 目錄跨十年，日期標題要帶年份。 */
export const oecdDay = (date: string) => `${date.slice(0, 4)} 年 ${dayLabel(date)}`;
export const oecdId =(e: OecdEntry) => `oecd-${createHash('sha256').update(e.url).digest('hex').slice(0, 12)}`;

let file: Promise<{ name: string; body: string }> | undefined;
/** 第 FIRST 筆以後。格式與 lists.ts 的 rest() 相同：[主題線, 標籤, 地區, 文件類型, 日期, 日期標題, HTML]。 */
export function oecdRest() {
  return (file ??= AstroContainer.create().then(async (c) => {
    const rows = await Promise.all(OECD.slice(FIRST).map(async (e) => {
      const html = (await c.renderToString(OecdItem, { props: { entry: e } })).replace(/^<!DOCTYPE html>/i, '').trim();
      return ['intl', e.tags.join('|'), '', e.type, e.date, oecdDay(e.date), html];
    }));
    const body = JSON.stringify(rows);
    return { body, name: `oecd.${createHash('sha256').update(body).digest('hex').slice(0, 10)}` };
  }));
}
