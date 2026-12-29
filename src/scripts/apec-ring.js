// 議題共同案件圖的點選（src/components/ApecRing.astro）：點帶子、點議題或用選單，下面列出案件。資料第一次點選才下載。
import { inPeriod } from '../lib/apec-counts.js';
import { STATES, caseUrl } from '../lib/apec-topics.js';

/** 一個議題的案件，依交叉的另一個議題分組：多的在前，「只屬於這個議題」（0）排最後 */
export function groupsOf(rows, id) {
  const own = rows.filter((r) => r[8].includes(id)), to = new Map();
  for (const r of own) for (const k of r[8].length > 1 ? r[8].filter((x) => x !== id) : [0]) to.set(k, [...(to.get(k) || []), r]);
  return { own, groups: [...to].sort((a, b) => !a[0] - !b[0] || b[1].length - a[1].length || a[0] - b[0]) };
}
export const between = (rows, a, b) => rows.filter((r) => r[8].includes(a) && r[8].includes(b));

const el = (tag, text, cls) => { const n = document.createElement(tag); if (text != null) n.textContent = text; if (cls) n.className = cls; return n; };
export function start(root, load) {
  const all = (q) => [...root.querySelectorAll(q)], one = (q) => root.querySelector(q), narrow = () => !!globalThis.matchMedia?.('(max-width:820px)').matches;
  const segs = all('.seg'), ribs = all('.rib'), select = one('select'), say = one('.ring-say'), docs = one('.ring-docs'), box = one('.mixed-box'), hint = say.textContent;
  const name = new Map(segs.map((s) => [Number(s.dataset.i), s.dataset.name]));
  let now = '', data;
  const rows = async () => { data ??= await load(); return inPeriod(data.c).filter((r) => r[8].length).sort((a, b) => b[0] - a[0] || (a[2] < b[2] ? -1 : 1)); };
  function item(r) {
    const li = el('li'), box = el('div'), a = el('a', r[4]), en = el('p', r[3]), who = (x) => x.map((i) => data.e[i]).join('、');
    a.href = caseUrl(r[14]); en.lang = 'en';
    box.append(a, en, el('p', `${data.f[r[1]].join(' ')}・${r[2]}`), el('p', `提案：${who(r[5]) || '未載明'}${r[6].length ? `・聯署：${who(r[6])}` : ''}`));
    li.append(el('b', r[0]), box, el('span', STATES[r[7]], 'st'));
    return li;
  }
  const list = (q) => { const u = el('ul'); u.append(...q.map(item)); return u; };
  /** key：''、'3'（議題）或 '3-8'（兩個議題） */
  async function show(key) {
    now = key;
    const [a, b] = key.split('-').map(Number), on = new Set([a, b]);
    root.classList.toggle('picked', !!key);
    for (const r of ribs) { const x = Number(r.dataset.a), y = Number(r.dataset.b), yes = !!key && (b ? x === a && y === b : x === a || y === a); r.classList.toggle('on', yes); if (yes) on.add(x).add(y); }
    for (const s of segs) { s.classList.toggle('on', on.has(Number(s.dataset.i))); s.setAttribute('aria-pressed', String(s.dataset.i === key)); }
    select.value = b ? '' : key;
    docs.replaceChildren();
    if (!key) { say.textContent = hint; return; }
    say.textContent = '讀取案件中…';
    let q;
    try { q = await rows(); } catch { if (now === key) { show(''); say.textContent = '案件清單沒有載入成功，請再點一次；還是不行就重新整理頁面。同樣的件數在下面的表格裡。'; } return; }
    if (now !== key) return; // 等資料時又點了別的
    if (b) { const c = between(q, a, b); say.textContent = `同時屬於「${name.get(a)}」和「${name.get(b)}」：${c.length} 件`; docs.replaceChildren(list(c)); return; }
    const { own, groups } = groupsOf(q, a);
    say.textContent = `${name.get(a)}：共 ${own.length} 件，其中 ${own.filter((r) => r[8].length > 1).length} 件也屬於其他議題`;
    docs.replaceChildren(...groups.map(([k, c], i) => { const d = el('details'); d.open = i === 0 && !narrow(); d.append(el('summary', `${k ? `同時屬於「${name.get(k)}」` : '只屬於這個議題'}：${c.length} 件`), list(c)); return d; }));
  }
  const toggle = (key) => show(key === now ? '' : key);
  // 件數的字蓋在帶子上，點字等於點那條帶子
  all('[data-a]').forEach((r) => r.addEventListener('click', () => toggle(`${r.dataset.a}-${r.dataset.b}`)));
  segs.forEach((s) => {
    s.setAttribute('role', 'button'); s.setAttribute('tabindex', '0'); s.setAttribute('aria-pressed', 'false');
    s.addEventListener('click', () => toggle(s.dataset.i));
    s.addEventListener('keydown', (e) => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); toggle(s.dataset.i); } });
  });
  select.addEventListener('change', async () => {
    await show(select.value);
    const r = segs.find((s) => s.dataset.i === now)?.getBoundingClientRect(), b = box.getBoundingClientRect();
    if (r) box.scrollLeft += r.left + r.width / 2 - b.left - b.width / 2;
    if (now && narrow()) say.scrollIntoView({ block: 'start' }); // 手機上圖很高，選了直接到清單
  });
  box.scrollLeft = (box.scrollWidth - box.clientWidth) / 2; // 放不下時先看到圖的中間
  addEventListener('pageshow', () => { if (select.value && select.value !== now) show(select.value); }); // 上一頁回來時，瀏覽器會還原選單
  return show;
}
if (globalThis.document) { const root = document.getElementById('ring'); if (root) start(root, async () => (await import('../data/apec-cases.json')).default); }
