// 收合的圖：網址或頁內連結指到它（例如 #nations、#net、#flow）時自動展開並捲過去。
// 要排在各頁自己的程式之前載入：有的頁面一開始就會改寫網址，之後就讀不到 # 後面的字。
const calm = matchMedia('(prefers-reduced-motion: reduce)').matches;

function reveal(hash, smooth) {
  let n = null;
  try { n = hash.length > 1 && document.getElementById(decodeURIComponent(hash.slice(1))); } catch { /* 網址裡有無法解碼的字 */ }
  if (!n) return;
  const folds = [n.querySelector(':scope > details.ac-fold')];
  for (let d = n.closest('details'); d; d = d.parentElement?.closest('details')) folds.push(d);
  if (!folds.some(Boolean)) return;
  folds.forEach((d) => { if (d) d.open = true; });
  n.scrollIntoView({ behavior: smooth && !calm ? 'smooth' : 'auto' });
  if (smooth) return;
  // 剛載入時上面的清單還會長高：三秒內跟著校正位置，讀者一動手就停
  const keep = new ResizeObserver(() => n.scrollIntoView()), stop = () => keep.disconnect();
  keep.observe(document.body);
  setTimeout(stop, 3000);
  ['wheel', 'touchstart', 'pointerdown', 'keydown'].forEach((t) => addEventListener(t, stop, { once: true, passive: true }));
}

reveal(location.hash);
addEventListener('hashchange', () => reveal(location.hash, true));
// 已經在同一個錨點時再點一次連結，不會有 hashchange
document.addEventListener('click', (e) => {
  const a = e.target.closest?.('a[href*="#"]');
  if (a && a.pathname === location.pathname && a.hash === location.hash) reveal(a.hash, true);
});
