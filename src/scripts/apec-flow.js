// 混合圖的篩選（src/components/ApecFlow.astro）：選國家、按地區、點圖，圖和表格一起只留相關的。資料都已印在頁面上。
const keys = (n) => n.dataset.k.split('|');
export function mixed(root) {
  const all = (q) => [...root.querySelectorAll(q)], one = (q) => root.querySelector(q);
  const lines = all('.line'), items = all('.item'), rows = all('[data-row]'), chips = all('[data-region]');
  const select = one('select'), say = one('.mixed-n'), fold = one('details'), box = one('.mixed-box');
  let now = '', opened = false;
  const narrow = () => !!globalThis.matchMedia?.('(max-width:820px)').matches; // 窄螢幕上表格排在圖的上面
  function show(key, open = true) {
    now = key;
    const region = key.startsWith('@'), on = new Set([key]);
    root.classList.toggle('picked', !!key);
    for (const l of lines) { const yes = !!key && keys(l).includes(key); l.classList.toggle('on', yes); if (yes) l.dataset.ends.split('|').forEach((k) => on.add(k)); }
    for (const n of items) { n.classList.toggle('on', on.has(n.dataset.n) || (region && n.dataset.g === key)); n.setAttribute('aria-pressed', String(n.dataset.n === key)); }
    for (const r of rows) r.hidden = !!key && !keys(r).includes(key);
    for (const c of chips) c.setAttribute('aria-pressed', String(c.dataset.region === (region ? key : '') && (region || !key)));
    select.value = region ? '' : key;
    const left = rows.filter((r) => !r.hidden);
    say.textContent = !key ? root.dataset.all : region ? `${key.slice(1)}：派出或接收共 ${left.reduce((n, r) => n + Number(r.dataset.row), 0)} 份、${left.length} 組，區內往來只算一次` : select.selectedOptions[0].dataset.label;
    // 選了就把表格打開；取消選取時，只收起自己打開的
    if (key && !fold.open && open) { fold.open = true; opened = true; } else if (!key && opened) { fold.open = false; opened = false; }
  }
  // 直接點圖時，窄螢幕不展開表格，免得正在看的圖被往下推
  const toggle = (key) => show(key === now ? '' : key, !narrow());
  // 從選單選的：窄螢幕上把圖滑到那一個的位置
  select.addEventListener('change', () => {
    show(select.value);
    const r = items.find((n) => n.dataset.n === now)?.querySelector('circle').getBoundingClientRect(), b = box.getBoundingClientRect();
    if (r) box.scrollLeft += r.left + r.width / 2 - b.left - b.width / 2;
  });
  chips.forEach((c) => c.addEventListener('click', () => show(c.dataset.region)));
  items.forEach((n) => {
    n.setAttribute('role', 'button'); n.setAttribute('tabindex', '0'); n.setAttribute('aria-pressed', 'false');
    n.addEventListener('click', () => toggle(n.dataset.n));
    n.addEventListener('keydown', (e) => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); toggle(n.dataset.n); } });
  });
  addEventListener('pageshow', () => { if (select.value && select.value !== now) show(select.value); }); // 上一頁回來時，瀏覽器會還原選單
}
document.querySelectorAll('.mixed').forEach(mixed);
