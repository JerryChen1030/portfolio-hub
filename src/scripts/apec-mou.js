// /apec/ 的「勞務備忘錄」區塊：對照表加清單。資料在 src/data/apec-mou.json，建置時由 src/lib/apec.ts 檢查。
import data from '../data/apec-mou.json';
export const mouNames = data.names;
const P = data.pacts, LIM = 8;
const last = (p) => p.e.filter((e) => e[0] <= today).map((e) => e[0]).pop() || p.e[0][0];
const today = new Date().toLocaleDateString('en-CA', { timeZone: 'Asia/Taipei' });
// ar＝沒有通知就自動延長，不算快到期
const soon = (p) => { if (!p.x || p.ar) return false; const [y, m, d] = p.x.split('-').map(Number), [a, b, c] = today.split('-').map(Number), n = (y - a) * 12 + m - b; return (n > 0 || (n === 0 && (d || 31) >= c)) && n <= 18; };

/** h：apec.js 的小工具；h.zn 英文名轉中文，h.sel() 目前選的經濟體（英文名）。回傳重畫函式。 */
export function mou({ $, el, add, go, zn, sel }) {
  let mode = sel() ? 'sel' : 'all', cell = null;
  const modes = [['sel', ''], ['soon', '一年半內到期'], ['mu', '雙向協定'], ['all', '全部']];
  const has = (p, n) => p.r === n || p.s === n;
  const pick = () => cell ? P.filter((p) => p.r === cell[0] && p.s === cell[1]) : mode === 'all' ? P : mode === 'soon' ? P.filter(soon) : mode === 'mu' ? P.filter((p) => p.mu) : P.filter((p) => has(p, sel()));

  const sl = (d) => d.replaceAll('-', '/');
  // 效期一行：ef 生效日、tm 期限、rn 延長規定、x 到期日、xc 到期日是推算的
  const term = (p) => {
    const a = [p.ef && `${sl(p.ef)} 生效`, p.tm && (/^[0-9]/.test(p.tm) ? `期限 ${p.tm}` : p.tm), p.rn, p.x && (p.x < today && p.x.length === 10 ? `已於 ${sl(p.x)} 期滿` : `${p.xc ? '依條文推算，' : ''}${p.ar ? '這一期' : ''}到 ${sl(p.x)}${soon(p) ? '，一年半內到期' : ''}`)].filter(Boolean);
    return `效期：${a.length ? a.join('；') : '未查到'}${a.length && !p.tm && !p.x ? '；期限未查到' : ''}`;
  };
  function card(p) {
    const li = el('li', 'mou'), hd = el('div', 'mou-h'), ev = el('ol', 'mou-e');
    add(hd, el('b', '', p.mu ? `${zn(p.r)}、${zn(p.s)}` : `${zn(p.s)} → ${zn(p.r)}`), el('span', 'tag', p.p), el('span', 'st' + (p.st === '現行' ? ' on' : ''), p.st));
    p.e.forEach(([d, t, u, k]) => { const a = el('a', '', t); go(a, u); a.setAttribute('aria-label', `${d} ${t}，來源：${k}`); add(ev, add(el('li'), el('span', 'n', d.replaceAll('-', '/')), a, el('span', 'sub', k))); });
    add(li, hd, el('p', '', p.t), el('p', 'mou-t', term(p)), ev);
    if (p.q) { const q = el('p', 'sub mou-q', '條文與佐證：'); p.q.forEach(([t, u, k], i) => { const a = el('a', '', t); go(a, u); add(q, i ? '、' : '', a, `（${k}）`); }); li.append(q); }
    return li;
  }
  function list() {
    const L = pick().slice().sort((a, b) => mode === 'soon' && !cell ? (a.x < b.x ? -1 : 1) : last(a) < last(b) ? 1 : -1), u = el('ul', 'mous'), box = $('mou-list');
    $('mou-c').textContent = cell ? `${zn(cell[1])}派遣到${zn(cell[0])}：${L.length} 份` : `${mode === 'sel' ? zn(sel()) : modes.find((m) => m[0] === mode)[1]}：${L.length} 份${mode === 'sel' && L.some((p) => p.mu) ? `，含雙向 ${L.filter((p) => p.mu).length} 份` : ''}`;
    L.forEach((p, i) => { const c = card(p); c.hidden = i >= LIM; u.append(c); });
    box.replaceChildren(L.length ? u : el('p', 'sub', '目前沒有收錄，不代表沒有簽過。'));
    if (L.length > LIM) { const m = el('button', 'more-btn', `再看 ${L.length - LIM} 份`); m.type = 'button'; m.onclick = () => { u.querySelectorAll('li').forEach((x) => { x.hidden = false; }); m.remove(); }; box.append(m); }
    document.querySelectorAll('#mou-seg button').forEach((b) => { b.setAttribute('aria-pressed', !cell && b.dataset.m === mode); if (b.dataset.m === 'sel') { b.hidden = !sel(); b.textContent = sel() ? zn(sel()) : ''; } });
    document.querySelectorAll('#mou-mx td').forEach((t) => t.classList.toggle('pick', !!cell && t.dataset.r === cell[0] && t.dataset.s === cell[1]));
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
        if (q.length) { const b = el('button', '', q.length); b.type = 'button'; b.title = `${zn(s)} → ${zn(r)}：${q.map((p) => p.p).join('、')}`; b.setAttribute('aria-label', b.title); b.onclick = () => { cell = cell && cell[0] === r && cell[1] === s ? null : [r, s]; list(); }; c.style.background = `color-mix(in srgb,var(--mark) ${14 + Math.min(q.length, mx) / mx * 46}%,var(--card))`; c.append(b); }
        c.dataset.r = r; c.dataset.s = s; tr.append(c);
      });
      bd.append(tr);
    });
    $('mou-mx').replaceChildren(add(el('thead'), hd), bd);
    const rest = S.length - 16;
    if (rest > 0) { const m = el('button', 'more-btn', `再看 ${rest} 列`); m.type = 'button'; m.onclick = () => { bd.querySelectorAll('tr').forEach((t) => { t.hidden = false; }); m.remove(); }; $('mou-more').replaceChildren(m); }
  }
  $('mou-n').textContent = `${P.length} 份協議、${P.reduce((n, p) => n + p.e.length, 0)} 個時間點，${P.filter((p) => p.tm || p.x).length} 份查到期限規定，${data.checked.replaceAll('-', '/')} 查證`;
  modes.forEach(([k, t]) => { const b = el('button', '', t); b.type = 'button'; b.dataset.m = k; b.onclick = () => { mode = k; cell = null; list(); }; $('mou-seg').append(b); });
  data.gaps.forEach(([w, t]) => $('mou-gap').append(add(el('li'), el('b', '', w), `：${t}`)));
  table();
  return (changed) => { if (changed) { cell = null; mode = sel() ? 'sel' : 'all'; } list(); };
}
