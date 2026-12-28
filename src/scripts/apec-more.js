// 「再看幾筆」收起來的清單：頁內搜尋（Ctrl+F）找得到，找到時整份展開、按鈕收掉。
// 原生 <details> 瀏覽器會自己處理，不用這支。被篩選掉的項目是刻意不列，不經過這裡。
// 還不支援的瀏覽器（Safari）退回一般的隱藏，按鈕照常可用。
export const TUCKED = typeof HTMLElement !== 'undefined' && 'onbeforematch' in HTMLElement.prototype ? 'until-found' : true;

/** items 只先列前 keep 個，其餘收起來；按下 button，或搜尋、連結找到其中一個時，全部展開。不用收就回傳 null */
export function tuck(items, keep, button) {
  const rest = items.slice(keep);
  if (!rest.length) return null;
  const open = () => { rest.forEach((n) => { n.hidden = false; }); button.remove(); };
  rest.forEach((n) => { n.hidden = TUCKED; n.addEventListener?.('beforematch', open); });
  // 按鈕會消失，鍵盤焦點接到第一個新出現的連結
  button.onclick = () => { open(); rest[0].querySelector?.('a, button')?.focus({ preventScroll: true }); };
  return button;
}

/** 這一下是不是手指（或筆）點的。鍵盤觸發的 detail 是 0，不算 */
export const byTouch = (e) => e.detail !== 0 && (e.pointerType ? e.pointerType !== 'mouse' : matchMedia('(pointer: coarse)').matches);
