// 資料集下載：/download/<代碼>.json 與 .csv，建置時由 src/lib/datasets.ts 產生。
// 不放在 /data/ 底下：那裡的檔名帶內容雜湊、快取一年，這裡的網址固定。
import type { APIRoute } from 'astro';
import { datasets } from '../../lib/datasets';
import { toCsv } from '../../lib/csv.js';

export async function getStaticPaths() {
  const all = await datasets(new URL(import.meta.env.SITE));
  return all.flatMap((d) => [
    { params: { file: `${d.key}.json` }, props: { type: 'application/json', body: JSON.stringify({ name: d.name, count: d.count, unit: d.unit, period: d.period, columns: d.cols, rows: d.rows }) } },
    { params: { file: `${d.key}.csv` }, props: { type: 'text/csv', body: toCsv(d.cols, d.rows) } },
  ]);
}
export const GET: APIRoute = ({ props }) => new Response(props.body, { headers: { 'Content-Type': `${props.type}; charset=utf-8` } });
