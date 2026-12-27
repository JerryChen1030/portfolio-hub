// /apec/ 的「勞務備忘錄」區塊：對照表加清單。資料在 src/data/apec-mou.json，建置時由 src/lib/apec.ts 檢查。
import data from '../data/apec-mou.json';
import { sortItems } from '../lib/daterange.js';
export const mouNames = data.names;
const P = data.pacts, LIM = 8;
const last = (p) => p.e.filter((e) => e[0] <= today).map((e) => e[0]).pop() || p.e[0][0];
const today = new Date().toLocaleDateString('en-CA', { timeZone: 'Asia/Taipei' });
// 到期日在一年半內。ar＝沒有通知就自動延長（2＝條文寫的那一次延長已用掉），不算快到期
const near = (p) => { if (!p.x) return false; const [y, m = 12, d] = p.x.split('-').map(Number), [a, b, c] = today.split('-').map(Number), n = (y - a) * 12 + m - b; return (n > 0 || (n === 0 && (d || 31) >= c)) && n <= 18; };
const soon = (p) => !p.ar && near(p);
const past = (p) => !!p.x && p.x < today.slice(0, p.x.length);
// 期限過了、又不會自動延長的，不再顯示「現行」。卡片與下載檔（datasets.ts）共用這兩支
export const state =(p) => p.st === '現行' && past(p) && p.ar !== 1 ? '期限已過，現況待查' : p.st + (p.st === '運作中' ? '（依官方頁）' : '');
const live = (p) => /^(現行|運作中)/.test(state(p));
const BASIS = { 甲: '在載明的期限內', 乙: '條文寫明由一方通知才終止，或會自動延長；沒有查到終止' };
/** 「現行」「運作中」的依據；其他現況回傳空字串 */
export const basis = (p) => (p.b && live(p) ? p.w || BASIS[past(p) ? '乙' : p.b] : '');

/** h：apec.js 的小工具；h.zn 英文名轉中文，h.sel() 目前選的經濟體（英文名），h.tr 時間段與排序，h.cat() 只列的類別。回傳重畫函式。 */
export function mou({ $, el, add, go, zn, sel, tr, cat = () => '', dropCat = () => {} }) {
  let mode = sel() ? 'sel' : 'all', cell = null;
  const modes = [['sel', ''], ['soon', '一年半內到期'], ['mu', '雙向協定'], ['all', '全部']];
  const has = (p, n) => p.r === n || p.s === n;
  const chosen = () => cell ? P.filter((p) => p.r === cell[0] && p.s === cell[1]) : mode === 'all' ? P : mode === 'soon' ? P.filter(soon) : mode === 'mu' ? P.filter((p) => p.mu) : P.filter((p) => has(p, sel()));
  const pick = () => (cat() ? chosen().filter((p) => (p.c || []).includes(cat())) : chosen());
  // 網址指定類別時，清單上方寫明並給取消鈕
  const note = () => {
    const n = $('mou-cat');
    n.hidden = !cat();
    if (!cat()) return;
    const b = el('button', 'more-btn', '取消類別篩選'); b.type = 'button'; b.onclick = () => { dropCat(); list(); };
    n.replaceChildren(el('span', '', `只列類別「${cat()}」的備忘錄`), b);
  };
  // 三組現況，可複選，預設全列。「運作中（依官方頁）」併在現行這一組，鈕上分開寫件數
  const GROUPS = [['on', '現行'], ['na', '現況未載明'], ['other', '其他']], off = new Set(), chips = [];
  const group = (p) => (live(p) ? 'on' : state(p) === '現況未載明' ? 'na' : 'other');

  const sl = (d) => d.length === 4 ? `${d} 年` : d.replaceAll('-', '/');
  // 效期一行：ef 生效日、tm 期限、rn 延長規定、x 到期日、xc 到期日是推算的
  const term = (p) => {
    const a = [p.ef && `${sl(p.ef)} 生效`, p.tm && (/^\d/.test(p.tm) && !/^\d{4} 年/.test(p.tm) ? `期限 ${p.tm}` : p.tm), p.rn, p.x && (past(p) ? (p.ar ? `上一期到 ${sl(p.x)}，${p.ar === 2 ? '條文只寫延長一次，之後' : '條文規定自動延長，'}是否延長未查到` : `已於 ${sl(p.x)} 期滿`) : `${p.xc ? `${p.xb || '依條文推算'}，` : ''}${p.ar ? '這一期' : ''}到 ${sl(p.x)}${near(p) ? (p.ar ? '，這一期將滿' : '，一年半內到期') : ''}`)].filter(Boolean);
    return `效期：${a.length ? a.join('；') : '未查到'}${a.length && !p.tm && !p.x ? '；期限未查到' : ''}`;
  };
  const refs = (h, Q) => { const q = el('p', 'sub mou-q', h); Q.forEach(([t, u, k], i) => { const a = el('a', '', t); go(a, u); add(q, i ? '、' : '', a, `（${k}）`); }); return q; };
  function card(p) {
    const li = el('li', 'mou'), hd = el('div', 'mou-h'), ev = el('ol', 'mou-e');
    add(hd, el('b', '', p.mu ? `${zn(p.r)}、${zn(p.s)}` : `${zn(p.s)} → ${zn(p.r)}`), el('span', 'tag', p.p), el('span', 'st' + (live(p) ? ' on' : ''), state(p)));
    p.e.forEach(([d, t, u, k]) => { const a = el('a', '', t); go(a, u); a.setAttribute('aria-label', `${d} ${t}，來源：${k}`); add(ev, add(el('li'), el('span', 'n', d.replaceAll('-', '/')), a, el('span', 'sub', k))); });
    const more = add(el('details', 'mou-d'), el('summary', '', `說明與來源（${p.e.length + (p.q || []).length} 個連結）`));
    if (p.n) more.append(el('p', '', p.n));
    if (basis(p)) more.append(el('p', 'sub', `現況依據：${basis(p)}。`));
    more.append(ev);
    if (p.q) more.append(refs('條文與佐證：', p.q));
    add(li, hd, el('p', '', p.t), el('p', 'mou-t', term(p)), more);
    return li;
  }
  function list() {
    // 任一個時間點落在時間段內就列入。「一年半內到期」固定依到期日由近到遠。
    const inRange = pick().filter((p) => p.e.some((e) => tr.match(e[0]))), kept = inRange.filter((p) => !off.has(group(p)));
    const L = mode === 'soon' && !cell ? sortItems(kept, 'old', (p) => p.x) : sortItems(kept, tr.sort(), last), u = el('ul', 'mous'), box = $('mou-list');
    chips.forEach(([k, t, b]) => {
      const q = inRange.filter((p) => group(p) === k), run = q.filter((p) => p.st === '運作中').length;
      b.textContent = k === 'on' ? `${t} ${q.length - run}＋運作中（依官方頁）${run}` : `${t} ${q.length}`;
      b.setAttribute('aria-pressed', !off.has(k));
    });
    const hid = inRange.length - L.length;
    $('mou-c').textContent = `${cell ? `${zn(cell[1])}派遣到${zn(cell[0])}：${L.length} 份` : `${mode === 'sel' ? zn(sel()) : modes.find((m) => m[0] === mode)[1]}：${L.length} 份${mode === 'sel' && L.some((p) => p.mu) ? `，含雙向 ${L.filter((p) => p.mu).length} 份` : ''}`}${hid ? `（另有 ${hid} 份的現況沒有勾選）` : ''}`;
    L.forEach((p, i) => { const c = card(p); c.hidden = i >= LIM; u.append(c); });
    box.replaceChildren(L.length ? u : el('p', 'sub', hid ? '勾選的現況裡沒有，上面的鈕可以加回其他現況。' : `${tr.own() ? '這個時間段' : '目前'}沒有收錄，不代表沒有簽過。`));
    if (L.length > LIM) { const m = el('button', 'more-btn', `再看 ${L.length - LIM} 份`); m.type = 'button'; m.onclick = () => { u.querySelectorAll('li').forEach((x) => { x.hidden = false; }); m.remove(); }; box.append(m); }
    const notes = data.notes.filter((n) => L.some((p) => p.r === n.r && p.p === n.p));
    if (notes.length) { const d = add(el('details', 'mou-d'), el('summary', '', `共用註記（${notes.length}）`)); notes.forEach((n) => add(d, el('p', '', `${zn(n.r)}${n.p}：${n.t}`), refs('來源：', n.q))); box.append(d); }
    document.querySelectorAll('#mou-seg button').forEach((b) => { b.setAttribute('aria-pressed', !cell && b.dataset.m === mode); if (b.dataset.m === 'sel') { b.hidden = !sel(); b.textContent = sel() ? zn(sel()) : ''; } });
    document.querySelectorAll('#mou-mx td').forEach((t) => t.classList.toggle('pick', !!cell && t.dataset.r === cell[0] && t.dataset.s === cell[1]));
    note();
  }
  function table() {
    const one = P.filter((p) => !p.mu), cnt = (k) => { const c = {}; one.forEach((p) => { c[p[k]] = (c[p[k]] || 0) + 1; }); return Object.entries(c).sort((a, b) => b[1] - a[1] || (a[0] < b[0] ? -1 : 1)); };
    const two = (n) => P.filter((p) => p.mu && has(p, n)).length;
    const R = cnt('r').filter((x) => x[1] > 1).map((x) => x[0]), sent = Object.fromEntries(cnt('s')), S = [...new Set([...Object.keys(sent), ...P.filter((p) => p.mu).flatMap((p) => [p.r, p.s])])].map((n) => [n, sent[n] || 0]).sort((a, b) => b[1] + two(b[0]) - a[1] - two(a[0]) || (a[0] < b[0] ? -1 : 1)), mx = 4, hd = el('tr'), bd = el('tbody');
    add(hd, el('td', 'self'), ...R.map((r) => el('th', '', zn(r))));
    S.forEach(([s, n], i) => {
      const tr = add(el('tr'), el('th', '', `${zn(s)}（${[n || '', two(s) ? `雙向 ${two(s)}` : ''].filter(Boolean).join('＋')}）`)); tr.hidden = i >= 16;
      R.forEach((r) => {
        const q = one.filter((p) => p.r === r && p.s === s), c = el('td', q.length ? '' : 'off');
        if (q.length) { const b = el('button', '', q.length); b.type = 'button'; b.title = `${zn(s)} → ${zn(r)}：${q.map((p) => p.p).join('、')}`; b.setAttribute('aria-label', b.title); b.onclick = () => { cell = cell && cell[0] === r && cell[1] === s ? null : [r, s]; dropCat(); list(); }; c.style.background = `color-mix(in srgb,var(--mark) ${14 + Math.min(q.length, mx) / mx * 46}%,var(--card))`; c.append(b); }
        c.dataset.r = r; c.dataset.s = s; tr.append(c);
      });
      bd.append(tr);
    });
    $('mou-mx').replaceChildren(add(el('thead'), hd), bd);
    const rest = S.length - 16;
    if (rest > 0) { const m = el('button', 'more-btn', `再看 ${rest} 列`); m.type = 'button'; m.onclick = () => { bd.querySelectorAll('tr').forEach((t) => { t.hidden = false; }); m.remove(); }; $('mou-more').replaceChildren(m); }
  }
  const NOTERM = '條文沒有寫明期限', num = (s) => P.filter((p) => state(p).startsWith(s)).length;
  $('mou-n').textContent = `${P.length} 份協議、${P.reduce((n, p) => n + p.e.length, 0)} 個時間點，${P.filter((p) => p.x || (p.tm && p.tm !== NOTERM)).length} 份查到期限規定，${P.filter((p) => p.tm === NOTERM).length} 份條文沒有寫期限；現行 ${num('現行')} 份、運作中（依官方頁）${num('運作中')} 份、現況未載明 ${num('現況未載明')} 份，${data.checked.replaceAll('-', '/')} 查證`;
  modes.forEach(([k, t]) => { const b = el('button', '', t); b.type = 'button'; b.dataset.m = k; b.onclick = () => { mode = k; cell = null; list(); }; $('mou-seg').append(b); });
  GROUPS.forEach(([k, t]) => { const b = el('button', '', t); b.type = 'button'; b.onclick = () => { if (off.has(k)) off.delete(k); else off.add(k); list(); }; chips.push([k, t, b]); $('mou-st').append(b); });
  data.gaps.forEach(([w, t]) => $('mou-gap').append(add(el('li'), el('b', '', w), `：${t}`)));
  table();
  return (changed) => { if (changed) { cell = null; mode = sel() ? 'sel' : 'all'; } list(); };
}
