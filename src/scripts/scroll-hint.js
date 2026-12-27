// 寬表格：內容超出可見寬度時，在上方顯示「可左右滑動」；沒有超出就不顯示。
// box 是會左右捲動的外框，裡面第一個元素是表格。
export function scrollHint(box) {
  const hint = document.createElement('p');
  hint.className = 'sub swipe';
  hint.textContent = '← 可左右滑動 →';
  hint.hidden = true;
  box.before(hint);
  const check = () => { hint.hidden = box.scrollWidth - box.clientWidth <= 1; };
  // 外框變寬窄、表格內容長出來，都要重看
  const sizes = new ResizeObserver(check);
  sizes.observe(box);
  if (box.firstElementChild) sizes.observe(box.firstElementChild);
  check();
}
