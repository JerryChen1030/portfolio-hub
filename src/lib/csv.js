// 下載檔的 CSV 寫法與讀法。用 .js 是讓測試可以直接用 node 執行。

/** 文字開頭是 = + - @（或 tab、換行）時，Excel 可能當成公式執行，前面加一個單引號。數字照原樣 */
export function cell(v) {
  let s = v == null ? '' : Array.isArray(v) ? v.join('|') : String(v);
  if (typeof v !== 'number' && /^[=+\-@\t\r]/.test(s)) s = `'${s}`;
  return /[",\r\n]/.test(s) ? `"${s.replaceAll('"', '""')}"` : s;
}

/** 開頭加 BOM，Excel 才會用 UTF-8 開 */
export const toCsv = (cols, rows) => `\ufeff${[cols.map(cell), ...rows.map((r) => cols.map((c) => cell(r[c])))].map((r) => r.join(',')).join('\r\n')}\r\n`;

/** 讀本站 public/ 裡的 CSV（RFC 4180），回傳 { cols, rows } */
export function parseCsv(text) {
  const out = [];
  let row = [], v = '', quoted = false;
  const s = text.replace(/^\ufeff/, '');
  for (let i = 0; i < s.length; i++) {
    const c = s[i];
    if (quoted) {
      if (c !== '"') v += c;
      else if (s[i + 1] === '"') { v += '"'; i++; }
      else quoted = false;
    } else if (c === '"') quoted = true;
    else if (c === ',') { row.push(v); v = ''; }
    else if (c === '\n') { row.push(v.replace(/\r$/, '')); out.push(row); row = []; v = ''; }
    else v += c;
  }
  if (v || row.length) { row.push(v); out.push(row); }
  const [cols, ...rest] = out;
  return { cols, rows: rest.map((r) => Object.fromEntries(cols.map((k, i) => [k, r[i] ?? '']))) };
}
