// /apec/ 的「國與國連結圖」：點是國家或國際組織，線是兩方之間的會談、協議與備忘錄，越粗越多份。不連外、不用套件。
import data from '../data/apec-mou.json';
// 備忘錄的種類 → 事件用的主題，讓同一排篩選兩種資料都能用；「勞動合作」範圍太廣，不歸主題。
const TOPIC = { 特定技能: ['移工'], 技能實習: ['移工', '技能與職訓'], 育成就勞: ['移工', '技能與職訓'], 職業訓練: ['技能與職訓'], 船員培訓: ['技能與職訓'], 社會保險互免: ['社會保險'], 勞動合作: [] };
const NS = 'http://www.w3.org/2000/svg';

/** ev：事件陣列；eco：21 個經濟體的英文名；其餘同 mou()。回傳 focus(英文名)。 */
export function graph({ $, el, add, go, zn, ev, eco, themes }) {
  const calm = matchMedia('(prefers-reduced-motion: reduce)').matches, isEco = new Set(eco), year = +new Date().getFullYear();
  const docs = data.pacts.map((p) => { const e = p.e.at(-1); return { p, a: [p.s, p.r], d: e[0], y: p.e.map((x) => +x[0].slice(0, 4)), t: `${p.p}：${p.t}`, u: e[2], tp: [...(TOPIC[p.p] || ['移工'])], k: `備忘錄・${p.st}・最近一次 ${e[1]}`, mu: p.mu }; });
  // 四方以上的會議不拆成兩兩；和備忘錄同一天簽或同一個網頁的協議是同一件事，只併主題、不多算一筆。
  ev.filter((v) => v.k < 2 && v.a.length > 1 && v.a.length < 4).forEach((v) => {
    const same = v.k === 1 && docs.find((d) => d.p && d.a.every((x) => v.a.includes(x)) && d.p.e.some((e) => e[2] === v.u || (e[0] === v.d && v.d.length === 10)));
    if (same) same.tp = [...new Set([...same.tp, ...(v.tp || [])])];
    else docs.push({ a: v.a, d: v.d, y: [+v.d.slice(0, 4)], t: v.t, u: v.u, tp: v.tp || [], k: ['會談', '協議'][v.k] + '・' + v.st, mu: 1 });
  });
  let topic = '', from = 0, pick = null, line = null, N = [], L = [], S, W = 0, H = 0, raf = 0, heat = 0, drag = null;

  function build() {
    const m = new Map(), n = new Map(), old = new Map(N.map((x) => [x.id, x]));
    docs.filter((d) => (!topic || d.tp.includes(topic)) && d.y.some((y) => y >= from)).forEach((d) => {
      for (let i = 0; i < d.a.length; i++) for (let j = i + 1; j < d.a.length; j++) { const k = [d.a[i], d.a[j]].sort().join('|'); if (!m.has(k)) m.set(k, []); m.get(k).push(d); }
    });
    for (const k of m.keys()) k.split('|').forEach((x) => n.set(x, (n.get(x) || 0) + 1));
    N = [...n].sort((a, b) => b[1] - a[1] || (a[0] < b[0] ? -1 : 1)).map(([id, deg], i) => { const o = old.get(id), t = i * 2.4, r = 26 * Math.sqrt(i); return { id, deg, r: 5 + Math.sqrt(deg) * 2.6, x: o ? o.x : W / 2 + r * Math.cos(t), y: o ? o.y : H / 2 + r * Math.sin(t) * .8, vx: 0, vy: 0, nb: new Set() }; });
    const at = new Map(N.map((x) => [x.id, x]));
    L = [...m].map(([k, q]) => { const [a, b] = k.split('|').map((x) => at.get(x)); a.nb.add(b.id); b.nb.add(a.id); return { a, b, q }; });
    if (pick && !at.has(pick)) pick = null;
    line = null;
  }
  // 一步：點與點互斥、線拉近、往中心收，再把重疊的推開、留在框內。
  function step(h) {
    const far = Math.min(W, H) / 5.2;
    for (let i = 0; i < N.length; i++) for (let j = i + 1; j < N.length; j++) {
      const a = N[i], b = N[j]; let dx = a.x - b.x, dy = a.y - b.y, q = dx * dx + dy * dy || 1; const s = Math.sqrt(q), gap = a.r + b.r + 16, f = Math.min(far * far * 1.1 / q, 6) * h + (s < gap ? (gap - s) * .4 : 0);
      dx *= f / s; dy *= f / s; a.vx += dx; a.vy += dy; b.vx -= dx; b.vy -= dy;
    }
    L.forEach(({ a, b }) => { const dx = b.x - a.x, dy = b.y - a.y, s = Math.hypot(dx, dy) || 1, f = (s - far) / s * .5 * h / Math.sqrt(Math.min(a.deg, b.deg)); a.vx += dx * f; a.vy += dy * f; b.vx -= dx * f; b.vy -= dy * f; });
    N.forEach((n) => {
      n.vx += (W / 2 - n.x) * .035 * h; n.vy += (H / 2 - n.y) * .05 * h;
      if (n !== drag) { n.x += n.vx; n.y += n.vy; }
      n.vx *= .55; n.vy *= .55; n.x = Math.max(n.r + 26, Math.min(W - n.r - 26, n.x)); n.y = Math.max(n.r + 6, Math.min(H - n.r - 20, n.y));
    });
  }
  const s = (t, a) => { const n = document.createElementNS(NS, t); for (const k in a) n.setAttribute(k, a[k]); return n; };
  function place() {
    L.forEach((l) => { for (const e of [l.e, l.hit]) { e.setAttribute('x1', l.a.x); e.setAttribute('y1', l.a.y); e.setAttribute('x2', l.b.x); e.setAttribute('y2', l.b.y); } });
    N.forEach((n) => n.g.setAttribute('transform', `translate(${n.x.toFixed(1)} ${n.y.toFixed(1)})`));
  }
  function run(h) { heat = Math.max(heat, h); if (raf) return; const f = () => { raf = 0; step(heat); place(); heat *= .965; if (heat > .02 || drag) raf = requestAnimationFrame(f); }; raf = requestAnimationFrame(f); }
  function draw() {
    S = s('svg', { viewBox: `0 0 ${W} ${H}`, width: W, height: H, role: 'img', 'aria-label': `連結圖：${N.length} 個國家或組織、${L.length} 組關係。右側清單有同樣的內容。` });
    const gl = s('g', {}), gn = s('g', {});
    L.forEach((l) => {
      l.e = s('line', { class: 'gl', 'stroke-width': Math.min(1 + l.q.length * 1.1, 8) }); l.hit = s('line', { class: 'gh' });
      const t = s('title', {}); t.textContent = `${zn(l.a.id)}與${zn(l.b.id)}：${l.q.length} 筆`; l.hit.append(t); l.hit.onclick = () => { line = l; pick = null; show(); }; gl.append(l.e, l.hit);
    });
    const top = W < 560 ? 9 : 26;
    N.forEach((n, i) => {
      n.g = s('g', { class: 'gn' + (isEco.has(n.id) ? ' eco' : '') + (i < top ? ' top' : '') }); const x = s('text', { y: n.r + 13, 'text-anchor': 'middle' }), t = s('title', {});
      x.textContent = zn(n.id); t.textContent = `${zn(n.id)}：和 ${n.deg} 個對象有往來`; n.g.append(s('circle', { r: Math.max(n.r, 11), class: 'pad' }), s('circle', { r: n.r }), x, t); gn.prepend(n.g);
      n.g.onpointerdown = (e) => {
        let moved = false; const x0 = e.clientX, y0 = e.clientY;
        if (e.pointerType !== 'mouse') return;
        e.preventDefault(); n.g.setPointerCapture(e.pointerId);
        n.g.onpointermove = (v) => { if (!moved && Math.hypot(v.clientX - x0, v.clientY - y0) < 4) return; moved = true; drag = n; const b = S.getBoundingClientRect(); n.x = (v.clientX - b.left) * W / b.width; n.y = (v.clientY - b.top) * H / b.height; run(.35); };
        n.g.onpointerup = n.g.onpointercancel = () => { n.g.onpointermove = n.g.onpointerup = n.g.onpointercancel = null; drag = null; n.moved = moved; };
      };
      n.g.onclick = () => { if (n.moved) { n.moved = false; return; } line = null; pick = pick === n.id ? null : n.id; show(); };
    });
    S.append(gl, gn); $('g-box').replaceChildren(S);
    heat = 0; for (let i = 0; i < (calm ? 320 : 120); i++) step(Math.max(.03, 1 - i / 320)); place(); if (!calm) run(.6);
  }
  function show() {
    const f = pick && N.find((n) => n.id === pick);
    S.classList.toggle('focus', !!(f || line));
    N.forEach((n) => { n.g.classList.toggle('on', f ? n === f || f.nb.has(n.id) : !!line && (line.a === n || line.b === n)); n.g.classList.toggle('me', n === f); });
    L.forEach((l) => l.e.classList.toggle('on', f ? l.a === f || l.b === f : l === line));
    const B = $('g-side'), back = (t) => { const b = el('button', 'more-btn', t); b.type = 'button'; b.onclick = () => { if (line && line.from) { pick = line.from; line.from = null; } else pick = null; line = null; show(); }; return b; };
    const rows = (q) => q.map(([t, n, mx, fn]) => { const b = el('button', 'g-row'), g = el('span', 'bar'), i = el('i'); b.type = 'button'; i.style.width = n / mx * 100 + '%'; g.append(i); b.onclick = fn; return add(el('li'), add(b, el('span', '', t), g, el('span', 'n', n))); });
    if (line) {
      const u = el('ul', 'cases'); [...line.q].sort((x, y) => (x.d < y.d ? 1 : -1)).forEach((d) => { const w = el('p'), a = el('a', '', d.t); go(a, d.u); w.append(a); u.append(add(el('li'), el('p', 'sub n', d.d.replaceAll('-', '/')), w, el('p', 'sub', (d.mu ? '' : `${zn(d.a[0])} → ${zn(d.a[1])}・`) + d.k))); });
      B.replaceChildren(el('h3', '', `${zn(line.a.id)}與${zn(line.b.id)}：${line.q.length} 筆`), u, back('返回'));
    } else if (f) {
      const q = L.filter((l) => l.a === f || l.b === f).sort((x, y) => y.q.length - x.q.length), mx = q[0].q.length;
      B.replaceChildren(el('h3', '', `${zn(f.id)}：${q.length} 個對象`), el('p', 'sub', '數字是筆數，點一列看文件。'), add(el('ul', 'g-list'), ...rows(q.map((l) => [zn((l.a === f ? l.b : l.a).id), l.q.length, mx, () => { l.from = f.id; line = l; pick = null; show(); }]))), back('看全部'));
    } else {
      B.replaceChildren(el('h3', '', '對象最多的'), el('p', 'sub', '數字是對象數，點一列或點圖上的圓點。'), add(el('ul', 'g-list'), ...rows(N.slice(0, 12).map((n) => [zn(n.id), n.deg, N[0].deg, () => { pick = n.id; show(); }]))));
    }
  }
  function bar() {
    const btn = (x, on, fn) => { const b = el('button', '', x); b.type = 'button'; b.setAttribute('aria-pressed', on); b.onclick = () => { fn(); all(); }; return b; }, has = new Set(docs.flatMap((d) => d.tp));
    $('g-topic').replaceChildren(btn('全部主題', !topic, () => { topic = ''; }), ...themes.filter((t) => has.has(t)).map((t) => btn(t, t === topic, () => { topic = t === topic ? '' : t; })));
    $('g-year').replaceChildren(...[['全部年份', 0], ['近十年', year - 9], ['近五年', year - 4]].map(([t, y]) => btn(t, from === y, () => { from = y; })));
  }
  function all() { build(); bar(); $('g-n').textContent = `${N.length} 個國家或組織、${L.length} 組關係。`; draw(); show(); }
  const size = () => { const w = Math.round($('g-box').clientWidth); if (!w || w === W) return; W = w; H = w < 560 ? Math.round(w * 1.25) : Math.round(Math.min(w * .82, 620)); N = []; all(); };
  size(); let t = 0; new ResizeObserver(() => { clearTimeout(t); t = setTimeout(size, 150); }).observe($('g-box'));
}
