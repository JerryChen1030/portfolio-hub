// 時間段與排序控制項（src/components/TimeRange.astro）的行為，各清單共用。
import { effective, overlaps, cuts, preset, readState, writeState, rangeText, wholeYears, yearText, slash, sortItems } from '../lib/daterange.js';

/** onChange：使用者改了時間段或排序。沒有控制項的頁面回傳 null。 */
export function timeRange(onChange, root = document.querySelector('[data-tr]')) {
  if (!root) return null;
  const from = root.querySelector('[name=from]'), to = root.querySelector('[name=to]'), sort = root.querySelector('[name=sort]');
  const line = root.querySelector('.tr-line'), clear = root.querySelector('.tr-clear'), quick = [...root.querySelectorAll('[data-preset]')];
  const { anchor, defFrom = '', defText, allFrom = '' } = root.dataset;
  const sorts = [...sort.options].map((o) => o.value);
  // 資料只標年份的清單：兩格是年份選單，網址與比對仍用整年的起訖日。
  const yearly = 'yearly' in root.dataset;
  // 網址帶了選單以外的年份時，收進選單的最早與最新年，畫面和實際篩選才會一致。
  const span = yearly ? [...from.options].map((o) => o.value).filter(Boolean).sort() : [];
  const fit = (d) => (d && (d.slice(0, 4) < span[0] ? span[0] + d.slice(4) : d.slice(0, 4) > span.at(-1) ? span.at(-1) + d.slice(4) : d));
  const snap = (s) => { if (!yearly) return s; const w = wholeYears(s); return { ...w, from: fit(w.from), to: fit(w.to) }; };
  let state = snap(readState(new URLSearchParams(location.search), sorts)), wait = 0;

  const own = () => !!(state.from || state.to);
  // 兩格都空白就用這一頁的預設範圍。
  const range = () => (own() ? (yearly ? wholeYears : (r) => r)(effective(state)) : { from: defFrom, to: '', swapped: false });
  const target = (name) => (name === 'all' ? { from: allFrom, to: '' } : preset(name, anchor));
  const isAll = () => !!allFrom && state.from === allFrom && !state.to;
  const label = () => (isAll() ? '全部' : yearly ? yearText(range()) : rangeText(range()));
  // 讀兩格目前的值。
  const typed = () => {
    clearTimeout(wait); wait = 0;
    const day = (el, end) => (yearly && el.value ? `${el.value}-${end}` : el.value);
    const { from: a, to: b } = readState(new URLSearchParams({ from: day(from, '01-01'), to: day(to, '12-31') }), sorts);
    return { from: a, to: b };
  };

  // 正在打字的日期欄不覆寫，否則年份打到一半會被清掉。
  const paint = (force) => {
    for (const [el, v] of [[from, state.from], [to, state.to]]) if (force || document.activeElement !== el) el.value = yearly ? v.slice(0, 4) : v;
    sort.value = state.sort;
    quick.forEach((b) => { const t = target(b.dataset.preset); b.setAttribute('aria-pressed', String(state.from === t.from && state.to === t.to)); });
    clear.hidden = !own() && state.sort === sorts[0];
  };

  /**
   * 更新說明列。dates 是目前列出條目的日期；captured 是其中標「收錄日」的則數；extra 是額外的一句。
   * apart：清單把不能確定的條目另外列在最後、不算進總數（主要清單頁）。
   */
  const note = (dates = [], captured = 0, extra = '', apart = false) => {
    const r = range();
    const all = `時間段：全部（${yearly ? yearText({ from: allFrom, to: anchor }) : `${slash(allFrom)} 到 ${slash(anchor)}`}）`;
    const text = [isAll() ? all : !own() && defText ? defText : `時間段：${label() || '全部'}`];
    if (r.swapped) text.push(yearly ? '起年比訖年晚，已自動對調' : '起日比訖日晚，已自動對調');
    const unsure = dates.filter((d) => cuts(d, r, anchor));
    if (unsure.length) {
      const years = unsure.filter((d) => d.length === 4).length, months = unsure.length - years;
      const kinds = [years && `只知道年份 ${years} 則`, months && `只知道月份 ${months} 則`].filter(Boolean).join('、');
      text.push(apart ? `另有 ${unsure.length} 則不確定是否在這段期間（${kinds}），列在清單最後，沒有算進總則數和各選項的數字` : `其中 ${unsure.length} 筆只知道年或月，不確定是否在這段期間，也一併列出`);
    }
    if (captured && own()) text.push(`其中 ${captured} 則標「收錄日」，是用收錄日篩選，不是發布日`);
    if (extra) text.push(extra);
    line.textContent = `${text.join('。')}。`;
  };

  const set = (next, force = true) => { state = snap({ ...state, ...next }); paint(force); };
  const changed = (next, force) => { set(next, force); note(); onChange(); };

  quick.forEach((b) => b.addEventListener('click', () => changed(target(b.dataset.preset), true)));
  clear.addEventListener('click', () => { changed({ from: '', to: '', sort: sorts[0] }, true); quick[0].focus(); });
  // 剛填的日期還在等待中就改排序時，先收下日期，不要被舊值蓋掉。
  sort.addEventListener('change', () => changed({ ...(wait ? typed() : {}), sort: sort.value }, false));
  [from, to].forEach((el) => el.addEventListener('input', () => {
    clearTimeout(wait);
    wait = setTimeout(() => {
      const next = typed();
      if (next.from !== state.from || next.to !== state.to) changed(next, false);
    }, 400);
  }));

  paint(true); note(); root.hidden = false;
  return {
    own, range, note, set, label, allFrom, anchor,
    sort: () => state.sort,
    sortLabel: () => (state.sort === sorts[0] ? '' : sort.selectedOptions[0].textContent),
    reset: () => { clearTimeout(wait); wait = 0; set({ from: '', to: '', sort: sorts[0] }); note(); },
    match: (date) => overlaps(date, range()),
    unsure: (date) => cuts(date, range(), anchor),
    params: (p) => writeState(p, state, sorts[0]),
    /** 只改網址裡的 from、to、sort，其他參數保留。 */
    save: () => { const p = writeState(new URLSearchParams(location.search), state, sorts[0]).toString(); history.replaceState(null, '', location.pathname + (p ? `?${p}` : '') + location.hash); },
  };
}

/** 網頁裡現成的清單：box 底下帶 data-date 的項目依時間段顯示、依排序重排。回傳重畫函式，它回傳顯示中的日期。 */
export function domList(tr, box, empty) {
  const items = [...box.querySelectorAll(':scope > [data-date]')];
  return () => {
    const shown = [];
    sortItems(items, tr.sort(), (el) => el.dataset.date).forEach((el) => {
      el.hidden = !tr.match(el.dataset.date);
      if (!el.hidden) shown.push(el.dataset.date);
      box.append(el);
    });
    if (empty) empty.hidden = shown.length > 0;
    return shown;
  };
}
