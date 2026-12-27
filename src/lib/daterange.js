// 清單的時間段與排序：只有純函式，建置、瀏覽器與 node 測試共用。
// 日期有三種精度：YYYY、YYYY-MM、YYYY-MM-DD；也接受以斜線分隔，以及「起..訖」的會期。

const pad = (n) => String(n).padStart(2, '0');
const lastDay = (y, m) => new Date(Date.UTC(y, m, 0)).getUTCDate();

const parts = (s) => {
  const x = /^(\d{4})(?:[-/](\d{1,2})(?:[-/](\d{1,2}))?)?$/.exec(s);
  if (!x) return null;
  const [y, m, d] = x.slice(1).map((v) => (v === undefined ? undefined : Number(v)));
  if (m !== undefined && (m < 1 || m > 12)) return null;
  if (d !== undefined && (d < 1 || d > lastDay(y, m))) return null;
  return { y, m, d };
};

/** 一筆日期涵蓋的第一天與最後一天（YYYY-MM-DD）；看不懂回傳 null。 */
export function span(date) {
  const [a, b = a] = String(date ?? '').split('..');
  const x = parts(a), z = parts(b);
  if (!x || !z) return null;
  const m = z.m ?? 12;
  return [`${x.y}-${pad(x.m ?? 1)}-${pad(x.d ?? 1)}`, `${z.y}-${pad(m)}-${pad(z.d ?? lastDay(z.y, m))}`];
}

/** 網址或輸入框的起訖日：只收真的存在、1900～2100 年的 YYYY-MM-DD，其餘當沒填。 */
export const cleanDay = (s) => (/^\d{4}-\d{2}-\d{2}$/.test(s ?? '') && parts(s) && s >= '1900' && s < '2101' ? s : '');

/** 整理起訖日：不合法的忽略；起日比訖日晚就對調。 */
export function effective({ from, to } = {}) {
  const a = cleanDay(from), b = cleanDay(to), swapped = !!a && !!b && a > b;
  return swapped ? { from: b, to: a, swapped } : { from: a, to: b, swapped };
}

/** 條目的日期範圍與所選範圍有重疊就算符合；沒選的那一邊不設限。 */
export function overlaps(date, { from, to } = {}) {
  if (!from && !to) return true;
  const s = span(date);
  return !!s && (!from || s[1] >= from) && (!to || s[0] <= to);
}

/**
 * 只知道年或月的條目，而且所選範圍只切到它的一部分：符合，但不能確定在不在這段期間（畫面要另外算、另外說明）。
 * latest 是資料最新一天：訖日不早於它時，條目不會比訖日晚，只看起日那一邊。
 */
export function cuts(date, range, latest = '9999-12-31') {
  const x = parts(String(date));
  if (!x || x.d !== undefined || !overlaps(date, range)) return false;
  const [a, b] = span(date);
  return (!!range.from && a < range.from) || (!!range.to && range.to < latest && b > range.to);
}

/** 快選：'7'、'30'、'90'（含當天往回算）、'year'（當年 1 月 1 日起），或整年的 '1y'、'5y'、'10y'。anchor 是資料最新一天。 */
export function preset(name, anchor) {
  if (name === 'year') return { from: `${anchor.slice(0, 4)}-01-01`, to: anchor };
  if (name.endsWith('y')) {
    const y = Number(anchor.slice(0, 4));
    return { from: `${y - Number(name.slice(0, -1)) + 1}-01-01`, to: `${y}-12-31` };
  }
  const d = new Date(`${anchor}T00:00:00Z`);
  d.setUTCDate(d.getUTCDate() - (Number(name) - 1));
  return { from: d.toISOString().slice(0, 10), to: anchor };
}

// 排序鍵保留精度：'2026' 排在 '2026-01' 之前（舊到新），和建置時的字串排序一致。
const key = (date) => String(date).split('..')[0].split(/[-/]/).map((v, i) => (i ? pad(v) : v)).join('-');
const by = (a, b) => (a < b ? -1 : a > b ? 1 : 0);

/** 回傳排好的新陣列。'new' 最新在前、'old' 最舊在前、'stars' 星數多到少；同值保留原本次序。 */
export function sortItems(items, sort, date = (x) => x.date, star = (x) => x.stars ?? 0) {
  if (sort === 'stars') return [...items].sort((a, b) => star(b) - star(a));
  if (sort === 'old') return [...items].sort((a, b) => by(key(date(a)), key(date(b))));
  return [...items].sort((a, b) => by(key(date(b)), key(date(a))));
}

/** 工具條目的星數寫在 note 裡，例如「★14,564｜Python」。 */
export const starCount = (note) => Number(/★\s*([\d,]+)/.exec(note ?? '')?.[1]?.replace(/,/g, '') ?? 0);

/** 讀網址參數 from、to、sort；不合法的值忽略。sorts 的第一個是預設排序。 */
export function readState(params, sorts = ['new', 'old']) {
  const sort = params.get('sort');
  return { from: cleanDay(params.get('from')), to: cleanDay(params.get('to')), sort: sorts.includes(sort) ? sort : sorts[0] };
}

/** 寫回網址參數；空值與預設排序不寫。 */
export function writeState(params, { from, to, sort }, usual = 'new') {
  for (const [k, v] of [['from', from], ['to', to], ['sort', sort === usual ? '' : sort]]) {
    if (v) params.set(k, v); else params.delete(k);
  }
  return params;
}

export const slash = (day) => day.replaceAll('-', '/');

export function rangeText({ from, to }) {
  if (from && to) return `${slash(from)} 到 ${slash(to)}`;
  if (from) return `${slash(from)} 以後`;
  return to ? `${slash(to)} 以前` : '';
}

/** 資料只標年份的清單：起訖日一律補成整年。 */
export const wholeYears = (s) => ({ ...s, from: s.from && `${s.from.slice(0, 4)}-01-01`, to: s.to && `${s.to.slice(0, 4)}-12-31` });

export function yearText({ from, to }) {
  const a = from.slice(0, 4), b = to.slice(0, 4);
  if (a && b) return a === b ? `${a} 年` : `${a}～${b} 年`;
  if (a) return `${a} 年以後`;
  return b ? `${b} 年以前` : '';
}
