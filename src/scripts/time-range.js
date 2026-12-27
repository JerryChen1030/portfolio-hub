// 時間段與排序控制項（src/components/TimeRange.astro）的行為，各清單共用。
import { effective, overlaps, cuts, preset, readState, writeState, rangeText, slash, sortItems } from '../lib/daterange.js';

/** onChange：使用者改了時間段或排序。沒有控制項的頁面回傳 null。 */
export function timeRange(onChange, root = document.querySelector('[data-tr]')) {
  if (!root) return null;
  const from = root.querySelector('[name=from]'), to = root.querySelector('[name=to]'), sort = root.querySelector('select');
  const line = root.querySelector('.tr-line'), clear = root.querySelector('.tr-clear'), quick = [...root.querySelectorAll('[data-preset]')];
  const { anchor, defFrom = '', defText, allFrom = '' } = root.dataset;
  const sorts = [...sort.options].map((o) => o.value);
  let state = readState(new URLSearchParams(location.search), sorts), wait;

  const own = () => !!(state.from || state.to);
  // 兩格都空白就用這一頁的預設範圍。
  const range = () => (own() ? effective(state) : { from: defFrom, to: '', swapped: false });
  const target = (name) => (name === 'all' ? { from: allFrom, to: '' } : preset(name, anchor));

  // 正在打字的日期欄不覆寫，否則年份打到一半會被清掉。
  const paint = (force) => {
    for (const [el, v] of [[from, state.from], [to, state.to]]) if (force || document.activeElement !== el) el.value = v;
    sort.value = state.sort;
    quick.forEach((b) => { const t = target(b.dataset.preset); b.setAttribute('aria-pressed', String(state.from === t.from && state.to === t.to)); });
    clear.hidden = !own() && state.sort === sorts[0];
  };

  /** 更新說明列。dates 是目前列出條目的日期；captured 表示裡面有收錄日條目；extra 是額外的一句。 */
  const note = (dates = [], captured = false, extra = '') => {
    const r = range(), all = !!allFrom && state.from === allFrom && !state.to;
    const text = [all ? `時間段：全部（${slash(allFrom)} 到 ${slash(anchor)}）` : !own() && defText ? defText : `時間段：${rangeText(r) || '全部'}`];
    if (r.swapped) text.push('起日比訖日晚，已自動對調');
    if (dates.some((d) => cuts(d, r))) text.push('只知道年或月的條目也列入');
    if (captured && own()) text.push('標「收錄日」的條目，是用收錄日篩選，不是發布日');
    if (extra) text.push(extra);
    line.textContent = `${text.join('。')}。`;
  };

  const set = (next, force = true) => { state = { ...state, ...next }; paint(force); };
  const changed = (next, force) => { set(next, force); note(); onChange(); };

  quick.forEach((b) => b.addEventListener('click', () => changed(target(b.dataset.preset), true)));
  clear.addEventListener('click', () => { changed({ from: '', to: '', sort: sorts[0] }, true); quick[0].focus(); });
  sort.addEventListener('change', () => changed({ sort: sort.value }, false));
  [from, to].forEach((el) => el.addEventListener('input', () => {
    clearTimeout(wait);
    wait = setTimeout(() => {
      const next = readState(new URLSearchParams({ from: from.value, to: to.value }), sorts);
      if (next.from !== state.from || next.to !== state.to) changed({ from: next.from, to: next.to }, false);
    }, 400);
  }));

  paint(true); note(); root.hidden = false;
  return {
    own, range, note, set,
    sort: () => state.sort,
    sortLabel: () => (state.sort === sorts[0] ? '' : sort.selectedOptions[0].textContent),
    reset: () => { clearTimeout(wait); set({ from: '', to: '', sort: sorts[0] }); note(); },
    match: (date) => overlaps(date, range()),
    params: (p) => writeState(p, state),
    /** 只改網址裡的 from、to、sort，其他參數保留。 */
    save: () => { const p = writeState(new URLSearchParams(location.search), state).toString(); history.replaceState(null, '', location.pathname + (p ? `?${p}` : '') + location.hash); },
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
