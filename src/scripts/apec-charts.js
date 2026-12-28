// APEC 各頁共用的圖：議題與論壇圖、圓環圖、直條圖、經濟體／國家／組織關係圖（W-0460-14）。經濟體往來圖在 apec-matrix.js。
// 議題與論壇圖、圓環圖、關係圖放在頁面下方、預設收合：清單與按鈕一開始就備好，圖等展開、量得到寬度才畫。
// 不用套件、不連外；資料由各頁傳入，文字一律用 textContent，連結只接受 https。樣式在 src/styles/apec-charts.css。
import { byPair, why } from '../lib/apec-ties.js';
import { byTouch, tuck } from './apec-more.js';

const $ = (i) => document.getElementById(i);
const el = (t, c, x) => { const n = document.createElement(t); if (c) n.className = c; if (x != null) n.textContent = x; return n; };
const add = (p, ...k) => (p.append(...k), p);
const s = (t, a, ...k) => { const n = document.createElementNS('http://www.w3.org/2000/svg', t); for (const x in a) n.setAttribute(x, a[x]); n.append(...k); return n; };
const link = (t, u) => { const a = el('a', '', t); if (u.startsWith('https://')) a.href = u; return a; };
const press = (box, items, now, fn) => box.replaceChildren(...items.map(([t, v]) => { const b = el('button', '', t); b.type = 'button'; b.setAttribute('aria-pressed', v === now); b.onclick = () => fn(v); return b; }));
const calm = matchMedia('(prefers-reduced-motion: reduce)').matches;
// 圖在收合區裡時，收著不畫（量到的寬度是 0 或不可靠），展開那一刻才畫；之後寬度變了才重畫
const watch = (box, fn) => { let w = 0, t = 0; const fold = box.closest?.('details'); const go = () => { if (fold && !fold.open) return; const n = Math.round(box.clientWidth) - (innerWidth > 820 ? 16 : 8); if (n > 0 && n !== w) { w = n; fn(n); } }; go(); const sizes = new ResizeObserver(() => { clearTimeout(t); t = setTimeout(go, 150); }); sizes.observe(box); fold?.addEventListener('toggle', go); };

// 圖裡的字級（和 apec-charts.css 的 .ac svg text 同一個算法），用來留文字的位置
const glyph = () => (globalThis.getComputedStyle ? Math.min(16, Math.max(13, parseFloat(getComputedStyle(document.documentElement).fontSize) * .875)) : 14);

// 手指點圖：圓點小又靠得近，取 24px 內最近的一個；附近沒有圓點就照常點線或名稱。dots 每個要有 x、y、r、go
const nearTap = (svg, W, H, dots) => svg.addEventListener?.('click', (e) => { if (!byTouch(e) || e.target.closest?.('.gn2 text')) return; const b = svg.getBoundingClientRect(), px = (e.clientX - b.left) * W / b.width, py = (e.clientY - b.top) * H / b.height, [n, d] = dots.map((n) => [n, Math.hypot(n.x - px, n.y - py) - n.r]).sort((x, y) => x[1] - y[1])[0] || []; if (n && d <= 24) { e.stopPropagation(); n.go(); } }, true);

// 滑過或點到有 data-tip 的圖形就顯示說明
const tip = el('div', 'ac-tip'); tip.hidden = true; document.body.append(tip);
addEventListener('pointerover', (e) => { const n = e.target.closest?.('[data-tip]'); tip.hidden = !n; if (n) tip.textContent = n.dataset.tip; });
addEventListener('pointermove', (e) => { if (tip.hidden) return; tip.style.left = Math.max(8, Math.min(e.clientX + 14, innerWidth - tip.offsetWidth - 8)) + 'px'; tip.style.top = Math.max(8, e.clientY - tip.offsetHeight - 12) + 'px'; });
addEventListener('scroll', () => { tip.hidden = true; }, { passive: true });

// 右側清單共用：一列一條，或一份份文件
const rows = (q, color) => { const m = Math.max(1, ...q.map((x) => x[1])); return add(el('ul', 'ac-list'), ...q.map(([t, n, fn, label]) => { const b = el(fn ? 'button' : 'div', 'ac-item'), g = el('span', 'ac-bar'), i = el('i'); if (fn) { b.type = 'button'; b.onclick = fn; } i.style.width = n / m * 100 + '%'; if (color) i.style.background = color; g.append(i); return add(el('li'), add(b, el('span', '', t), g, el('em', '', label || n))); })); };
const docs = (list, make) => { const u = el('ul', 'ac-docs'), out = el('div'); const items = list.map(make); u.append(...items); out.append(u); if (list.length > 8) { const b = el('button', 'ac-btn', `再看 ${list.length - 8} 筆`); b.type = 'button'; tuck(items, 8, b); out.append(b); } return out; };
const back = (t, fn) => { const b = el('button', 'ac-btn', t); b.type = 'button'; b.onclick = fn; return b; };

/** 把網站的資料檔轉成圖用的欄位 */
export const shape = {
  cosponsor: (c) => c.map((x) => [x.y, x.p, x.c, x.s, x.self]),
  events: (e) => e.filter((v) => v.k < 2).map((v) => [v.d, v.k, v.t, v.a, v.st, v.u, v.tp || []]),
  cases: (c) => c.filter((r) => r[0] >= 2022).map((r) => [r[0], r[1], r[4], r[5], r[6], r[7], r[8], r[9], r[14]]),
};

/** 議題與論壇圖：左邊議題、右邊分組與論壇，線寬是案件數 */
export function flow({ eco, forums, issues, cases: K }) {
  const nm = (i) => eco[i];
  const short = Object.fromEntries(forums.map(([k, v]) => [k, v.replace(/工作小組$|政策夥伴關係$|指導小組$|委員會$/, '')]));
  const col = [['CBN', '能力建構'], ['LSPN', '勞動與社會保障'], ['EDNET', '教育'], ['跨分組', ''], ...forums.slice(1, 10).map(([k]) => [k, short[k]]), ['其他', '論壇']];
  const at = (r) => (r[1] === 0 ? r[7] - 1 : r[1] < 10 ? r[1] + 3 : 13);
  const F = issues.flatMap((_, i) => col.map((_, j) => ({ i, j, q: K.filter((r) => r[6].includes(i + 1) && at(r) === j) }))).filter((f) => f.q.length);
  const ST = ['未獲原則核定', '已獲原則核定', '執行中', '已完成', '已撤案', '核定後撤銷', '狀態未載明'];
  const sum = (fn) => F.filter(fn).reduce((n, f) => n + f.q.length, 0), name = (j) => (j === 13 ? '其他論壇' : col[j][0]);
  // 分組與論壇的件數不重複：一件案子歸兩個議題就有兩條線，sum() 會算兩次（畫線的高度仍用 sum）
  const unique = (j) => new Set(F.filter((f) => f.j === j).flatMap((f) => f.q)).size;
  let pick = null, svg;
  const same = (f) => !pick || ((pick.i == null || f.i === pick.i) && (pick.j == null || f.j === pick.j));
  const caseRow = (r) => add(el('li'), add(el('p'), link(r[2], `https://pdb.apec.org/Lists/${r[8][0] === 'p' ? 'Proposals' : 'Concept%20Notes'}/DispForm.aspx?ID=${r[8].slice(1)}`)), el('p', 'sub', [r[0], forums[r[1]][0] + (r[7] ? `（${col[r[7] - 1][0]}）` : ''), '提案：' + (r[3].map(nm).join('、') || '未載明'), ST[r[5]]].join('・')));
  const choose = (p) => { pick = p; show(); };
  function draw(W) {
    const slim = W < 600, fs = glyph(), xl = slim ? Math.max(...issues.map((t) => t.length)) * fs + 10 : 158 * Math.max(1, fs / 14), xr = W - (slim ? 4.6 * fs : 196 * Math.max(1, fs / 14)), gap = slim ? 2 : 12, top = 10;
    // 手機上每個名稱至少留 44px 高，手指才點得準；圖因此高一點
    const total = sum(() => true), ln = issues.map((_, i) => sum((f) => f.i === i)), rn = col.map((_, j) => sum((f) => f.j === j)), k = (slim ? 300 : 620 - gap * (col.length - 1)) / total;
    const pad = (n) => (slim ? Math.max(0, 44 - n * k) / 2 : 0), need = (q, g) => q.reduce((h, n) => h + n * k + pad(n) * 2 + g, -g), gl_ = slim ? gap : gap * 1.3, H = slim ? Math.round(Math.max(need(ln, gl_), need(rn, gap)) + top * 2) : 640;
    const stack = (q, g) => { let y = (H - need(q, g)) / 2; return q.map((n) => { const at = y + pad(n); y = at + n * k + pad(n) + g; return at; }); }, yl = stack(ln, gl_), yr = stack(rn, gap);
    const ol = [...yl], or = [...yr], gl = s('g', {}), gn = s('g', {});
    F.forEach((f) => { const h = f.q.length * k, a = ol[f.i] + h / 2, b = or[f.j] + h / 2, m = (xl + xr) / 2; ol[f.i] += h; or[f.j] += h;
      f.e = s('path', { class: 'fl', d: `M${xl + 6} ${a}C${m} ${a} ${m} ${b} ${xr - 6} ${b}`, 'stroke-width': Math.max(1.2, h), stroke: f.j < 4 ? 'var(--mark)' : 'var(--alt)', 'data-tip': `${issues[f.i]}・${name(f.j)}：${f.q.length} 件` }); f.e.onclick = () => choose({ i: f.i, j: f.j }); gl.append(f.e); });
    nodes = [];
    const node = (key, v, x, y0, n, t1, t2, right, cases = n) => { const h = Math.max(2, n * k), g = s('g', { class: 'fn', 'data-tip': `${t1}${t2 ? ' ' + t2 : ''}：${cases} 件${cases < n ? `（不重複；連線合計 ${n} 件）` : ''}` },s('rect', { x: right ? x - 6 : 0, y: y0 + h / 2 - Math.max(h + (slim ? 0 : 6), slim ? 44 : 24) / 2, width: right ? W - x + 6 : x + 6, height: Math.max(h + (slim ? 0 : 6), slim ? 44 : 24), fill: 'transparent' }), s('rect', { class: 'b', x: right ? x - 6 : x, y: y0, width: 6, height: h }));
      const tx = s('text', { x: right ? x + 7 : x - 7, y: y0 + h / 2 + 4.5, 'text-anchor': right ? 'start' : 'end' }); tx.textContent = t1; if (t2 && !slim) { const u = s('tspan', { dx: 6 }); u.style.fill = 'var(--sub)'; u.textContent = t2; tx.append(u); } g.append(tx); g.onclick = () => choose(pick && pick[key] === v && pick[key === 'i' ? 'j' : 'i'] == null ? null : { [key]: v }); nodes.push({ key, v, g }); gn.append(g); };
    issues.forEach((t, i) => node('i', i, xl, yl[i], sum((f) => f.i === i), t, '', false)); col.forEach(([t, u], j) => node('j', j, xr, yr[j], sum((f) => f.j === j), t, u, true, unique(j)));
    svg = s('svg', { viewBox: `0 0 ${W} ${H}`, height: H, role: 'img', 'aria-label': '十個議題和各分組、論壇的案件數，旁邊清單有同樣的內容' }, gl, gn); $('flow-box').replaceChildren(svg); show();
  }
  let nodes = [];
  function show() {
    svg?.classList.toggle('dim', !!pick); F.forEach((f) => f.e?.classList.toggle('on', !!pick && same(f)));
    nodes.forEach((n) => { n.g.classList.toggle('on', F.some((f) => f[n.key] === n.v && same(f) && pick)); n.g.classList.toggle('me', !!pick && pick[n.key] === n.v); });
    const B = $('flow-side'), sel = F.filter(same);
    B.setAttribute('aria-live', pick ? 'polite' : 'off');// 預設清單很長，讀屏不必整串重唸
    if (!pick) { const q = issues.map((t, i) => [t, sum((f) => f.i === i), () => choose({ i })]).sort((a, b) => b[1] - a[1]); B.replaceChildren(el('h3', '', '各議題的案件數'), el('p', 'sub', '一件案子最多歸兩個議題。點一列看有哪些論壇。'), rows(q), el('h3', '', '從分組或論壇看'), add(el('ul', 'ac-pick'), ...col.map((_, j) => { const b = el('button', 'ac-btn', `${name(j)} ${unique(j)} 件`); b.type = 'button'; b.onclick = () => choose({ j }); return add(el('li'), b); }))); return; }
    if (pick.i != null && pick.j != null) { const q = [...sel[0].q].sort((a, b) => b[0] - a[0]); B.replaceChildren(el('h3', '', `${issues[pick.i]}・${name(pick.j)}：${q.length} 件`), docs(q, caseRow), back(`回到${issues[pick.i]}`, () => choose({ i: pick.i })), back('看全部', () => choose(null))); return; }
    const byI = pick.i != null, q = [...sel].sort((a, b) => b.q.length - a.q.length).map((f) => [byI ? name(f.j) + (f.j !== 13 && f.j !== 3 && f.j > 3 ? ' ' + col[f.j][1] : '') : issues[f.i], f.q.length, () => choose({ i: f.i, j: f.j })]);
    const outs = byI ? new Set(K.filter((r) => r[6].includes(pick.i + 1) && r[1]).map((r) => r[1])).size : 0;
    B.replaceChildren(el('h3', '', byI ? issues[pick.i] : `${name(pick.j)}${pick.j === 3 ? '（同時屬於兩個以上分組）' : pick.j === 13 ? '' : ' ' + col[pick.j][1]}：${unique(pick.j)} 件`), el('p', 'sub', byI ? `HRDWG 之外，還有 ${outs} 個論壇在做。點一列看案件。` : `在做這些議題，點一列看案件。件數不重複；一件案子最多歸兩個議題，下面各列相加可能大於 ${unique(pick.j)}。`), rows(q), back('看全部', () => choose(null)));
  }
  show();
  watch($('flow-box'), draw);
}

/** 圓環圖與三張直條圖，跟著同一個經濟體與年份；回傳 (經濟體, 起始年) 的重畫函式 */
export function economy({ eco, names, cosponsor: C, meet, pick }) {
  const nm = (i) => eco[i][0], isEco = new Map(eco.map((e, i) => [e[1], i])), zn = (n) => (isEco.has(n) ? nm(isEco.get(n)) : names[n] || n);
  let sel = -1, vs = -1, from = 2022, mode = 'co', W = 0, E = null; const PL = { 2022: '近五年', 2017: '近十年', 2006: '2006 年起' };
  const Q = () => C.filter((c) => c[0] >= from), count = (a, b) => Q().filter((c) => c[1].includes(a) && c[2].includes(b)).length, prop = (i) => Q().filter((c) => c[1].includes(i)).length;
  const met = (i) => E.filter((v) => +v[0].slice(0, 4) >= from && v[3].includes(eco[i][1]));
  // 清單與切換鈕：收合、還沒畫圖時也要齊全
  function ring() {
    $('net-body').hidden = sel < 0; $('net-none').hidden = sel >= 0; $('net-h').textContent = sel < 0 ? '一個經濟體和誰互動' : `${nm(sel)}和誰互動`; if (sel < 0) return;
    const o = eco.map((_, i) => i).filter((i) => i !== sel), ev = mode === 'ev' ? met(sel) : [];
    // 標題依目前模式寫結論；沒有往來就維持中性寫法。聯署只算 HRDWG，會談與協議的起始年不早於資料最早的一年
    if (mode === 'ev') {
      const who = new Set(ev.flatMap((v) => v[3]).filter((n) => n !== eco[sel][1])).size;
      if (who) $('net-h').textContent = `${nm(sel)}自 ${Math.max(from, Math.min(...E.map((v) => +v[0].slice(0, 4))))} 年起的會談與協議，收錄到 ${who} 個對象`;
    } else {
      const tied = o.filter((i) => count(i, sel) + count(sel, i) > 0).length;
      if (tied) $('net-h').textContent = `${nm(sel)}自 ${from} 年起和 ${tied} 個經濟體有 HRDWG 聯署往來`;
    }
    const val = o.map((i) => (mode === 'ev' ? [ev.filter((v) => v[3].includes(eco[i][1])).length, 0] : [count(i, sel), count(sel, i)]));
    if (W > 0) circle(o, val); aside(o, val, ev);
  }
  function circle(o, val) {
    const slim = W < 560, H = Math.round(slim ? W * 1.3 : Math.min(W * .84, 600)), R = Math.min(W / 2 - (slim ? 88 : 125) * Math.max(1, glyph() / 14), H / 2 - 36), V = slim ? H / 2 - 36 : R, cx = W / 2, cy = H / 2, top = Math.max(5, ...val.flat()), gl = s('g', { fill: 'none', 'stroke-linecap': 'round', 'stroke-opacity': .75 }), gn = s('g', {}), dots = [];
    // 透明的點擊圓最大只到隔壁的一半，彼此不蓋住
    const spot = o.map((_, k) => { const a = -Math.PI / 2 + k * 2 * Math.PI / o.length; return [R * Math.cos(a), V * Math.sin(a)]; }), room = Math.min(22, ...spot.map(([x, y], k) => { const [p, q] = spot[(k + 1) % spot.length]; return Math.hypot(x - p, y - q) / 2; }));
    o.forEach((i, k) => {
      const a = -Math.PI / 2 + k * 2 * Math.PI / o.length, c = Math.cos(a), n = Math.sin(a), x = cx + R * c, y = cy + V * n, [out, inn] = val[k];
      [[out, '--mark', 1, mode === 'ev' ? `${nm(sel)}與${nm(i)}：${out} 筆會談或協議` : `${nm(sel)}聯署${nm(i)}的案：${out} 案`], [inn, '--alt', -1, `${nm(i)}聯署${nm(sel)}的案：${inn} 案`]].forEach(([v, color, d, t]) => { if (v) gl.append(s('path', { d: `M${cx} ${cy}Q${(cx + x) / 2 - n * 20 * d} ${(cy + y) / 2 + c * 20 * d} ${x} ${y}`, stroke: `var(${color})`, 'stroke-width': 1.5 + v / top * (slim ? 8 : 11), 'data-tip': t })); });
      const mid = Math.abs(c) < .1, t = s('text', { x: cx + (R + 13) * c, y: cy + (V + 13) * n + 4.5 + (mid ? n * 5 : 0), 'text-anchor': mid ? 'middle' : c > 0 ? 'start' : 'end' }); t.textContent = nm(i); if (!(out + inn)) t.style.fill = 'var(--sub)';
      const g = s('g', { class: 'gn2', 'data-tip': `換成${nm(i)}` }, s('circle', { cx: x, cy: y, r: room, fill: 'transparent' }), s('circle', { cx: x, cy: y, r: out + inn ? 6 : 4, fill: out + inn ? 'var(--ink)' : 'var(--rule)', stroke: 'var(--card)', 'stroke-width': 2 }), t); g.style.cursor = 'pointer'; g.onclick = () => pick(i); gn.append(g); dots.push({ x, y, r: 0, go: g.onclick });
    });
    // 名稱長、圖又窄時分兩行，框才不會蓋到左右兩邊的圓點
    const me = nm(sel), cut = me.length * 8 + 21 > R ? me.length >> 1 : 0, lines = cut ? [me.slice(0, cut), me.slice(cut)] : [me], tall = lines.length * 20 + 14;
    const w = Math.max(...lines.map((x) => x.length)) * 16 + (cut ? 16 : 26), t = lines.map((x, k) => { const n = s('text', { x: cx, y: cy + 5.5 + (k - (lines.length - 1) / 2) * 20, 'text-anchor': 'middle' }); n.textContent = x; n.style.cssText = 'font-weight:700;font-size:16px'; return n; });
    const S = s('svg', { viewBox: `0 0 ${W} ${H}`, height: H, role: 'img', 'aria-label': `${nm(sel)}與其他經濟體的往來，旁邊清單有同樣的內容` }, gl, gn, s('rect', { x: cx - w / 2, y: cy - tall / 2, width: w, height: tall, rx: 4, fill: 'var(--card)', stroke: 'var(--mark)', 'stroke-width': 1.5 }), ...t);
    nearTap(S, W, H, dots); $('net-box').replaceChildren(S);
  }
  function aside(o, val, ev) {
    $('net-s').textContent = mode === 'ev' ? '線越粗，共同參加的會談與協議越多，含多邊場合，不分層級。點外圈的名字換一個經濟體。' : '線越粗案件越多。點外圈的名字換一個經濟體。';
    press($('net-m'), [['提案聯署', 'co'], ['會談與協議', 'ev']], mode, async (v) => { if (v === 'ev' && !E) E = await meet(); mode = v; ring(); });
    const B = $('net-side'), swap = (n) => () => pick(n);
    if (mode === 'ev') { const T = {}; ev.forEach((v) => v[3].forEach((n) => { if (n !== eco[sel][1]) T[n] = (T[n] || 0) + 1; })); const q = Object.entries(T).sort((a, b) => b[1] - a[1]).slice(0, 10).map(([n, v]) => [zn(n), v, isEco.has(n) ? swap(isEco.get(n)) : null]); B.replaceChildren(el('h3', '', `${nm(sel)}的會談與協議對象`), q.length ? rows(q) : el('p', 'sub', '這段期間沒有收錄。'), el('p', 'sub', '含非 APEC 國家與國際組織。')); return; }
    const box = (t, color, k, den, none) => { const q = o.map((i, x) => [nm(i), val[x][k], swap(i), `${val[x][k]}／${den(i)} 案`]).filter((x) => x[1]).sort((a, b) => b[1] - a[1]), h = add(el('p', 'ac-key'), add(el('b'), Object.assign(el('i'), { style: `background:var(${color})` }), t)); return add(el('div'), h, q.length ? rows(q.slice(0, 5), `var(${color})`) : el('p', 'sub', none), q.length > 5 ? el('p', 'sub', `另有 ${q.length - 5} 個經濟體`) : ''); };
    B.replaceChildren(box(`${nm(sel)}聯署過誰的案`, '--mark', 0, prop, PL[from] + '沒有聯署別人的案。'), box(`誰聯署過${nm(sel)}的案`, '--alt', 1, () => prop(sel), prop(sel) ? '提案沒有其他經濟體聯署。' : PL[from] + '沒有提出有列聯署方的 HRDWG 案。'), el('p', 'sub', '右邊數字是聯署案數／提案方提出且有列聯署方的 HRDWG 案數。'));
  }
  const col = (t, v, top, foot, note, color) => { const d = el('div'), b = el('span', 'base'), u = el('u'); d.dataset.tip = note; u.style.height = v ? Math.max(3, v / top * 100) + '%' : '0'; if (color) u.style.background = color; b.append(u); return add(d, el('b', '', t), b, el('span', 'n', foot)); };
  const span = (by, co, T) => T.map((x) => { const q = C.filter((c) => c[0] >= x.a && c[0] <= x.z && c[1].includes(by)); return `${q.filter((c) => c[2].includes(co)).length}／${q.length}`; }).join('、');
  function bars() {
    const one = sel >= 0, avg = (q) => (q.reduce((n, c) => n + c[2].length, 0) / q.length).toFixed(1);
    $('b-year-h').textContent = one ? '每年聯署幾案' : '每年有幾案列出聯署方'; $('b-long-h').textContent = one ? '聯署了全部案件的幾成' : '平均每案有幾個經濟體聯署';
    const Y = []; for (let y = from; y <= Math.max(...C.map((c) => c[0])); y++) Y.push(y); const v = Y.map((y) => C.filter((c) => c[0] === y && (!one || c[2].includes(sel))).length), m = Math.max(1, ...v), many = Y.length > 5;
    // 標題照目前的年份與經濟體寫結論；最多的年份並列時退回中性寫法
    const since = C.filter((c) => c[0] >= from), mine = since.filter((c) => c[2].includes(sel)).length, best = v.filter((x) => x === m).length === 1 ? Y[v.indexOf(m)] : 0;
    $('bars-h').textContent = one ? `${nm(sel)}自 ${from} 年起聯署 ${mine} 件 HRDWG 案，占有列聯署方案件的 ${since.length ? Math.round((mine / since.length) * 100) : 0}%` : best ? `HRDWG 列出聯署方的案，${best} 年最多，有 ${m} 件` : '全部經濟體的 HRDWG 聯署變化';
    $('b-year').className = 'ac-cols' + (many ? ' many' : '');$('b-year').replaceChildren(...Y.map((y, k) => col(v[k], v[k], m, Y.length > 10 ? (y % 5 === 0 ? `'${String(y).slice(2)}` : '') : many ? `'${String(y).slice(2)}` : y, `${y} 年：全部 ${C.filter((c) => c[0] === y).length} 案${one ? `，聯署 ${v[k]} 案` : ''}`)));
    const T = [[2006, 2011], [2012, 2016], [2017, 2021], [2022, 2026]].map(([a, z]) => { const q = C.filter((c) => c[0] >= a && c[0] <= z), n = q.filter((c) => c[2].includes(sel)).length; return { a, z, n, t: q.length, r: one ? Math.round(n / q.length * 100) : +avg(q) }; });
    $('b-long').replaceChildren(...T.map((x) => col(one ? x.r + '%' : x.r.toFixed(1), x.r, one ? 70 : 12, `${x.a}～${String(x.z).slice(2)}`, `${x.a}～${x.z} 年：全部 ${x.t} 案，${one ? `聯署 ${x.n} 案` : `平均 ${x.r} 個經濟體聯署`}`)));
    const A = C.filter((c) => c[0] >= 2022 && !c[4]), no = A.filter((c) => c[3] === 0), X = [4, 5, 6, 7, 8, 9, 10, 11], g = [[A.filter((c) => c[3] !== 0), '已獲原則核定', '--mark'], [no, '未獲原則核定', '--alt']], top = Math.max(...g.flatMap(([q]) => X.map((x) => q.filter((c) => c[2].length === x).length)));
    $('b-key').replaceChildren(...g.map(([q, t, c]) => add(el('span'), Object.assign(el('i'), { style: `background:var(${c})` }), `${t} ${q.length} 案`)));
    $('b-hist').replaceChildren(...X.map((x) => { const d = el('div'), b = el('span', 'base'), n = g.map(([q]) => q.filter((c) => c[2].length === x).length); d.dataset.tip = `${x} 個經濟體聯署：已獲核定 ${n[0]} 案，未獲核定 ${n[1]} 案`; b.style.cssText = 'grid-template-columns:1fr 1fr;gap:2px;align-items:end'; n.forEach((v, i) => { const u = el('u'); u.style.cssText = `height:${v / top * 100}%;width:100%;background:var(${g[i][2]})`; b.append(u); }); return add(d, el('b', '', n.join('/')), b, el('span', 'n', x)); }));
    $('b-note').textContent = `第三張橫軸是聯署的經濟體數，不含自籌案，共 ${A.length} 案；直條上方是「已獲／未獲」的案數。` + (one && vs >= 0 ? `四段時期，${nm(sel)}聯署${nm(vs)}的案依序是 ${span(vs, sel, T)}，${nm(vs)}聯署${nm(sel)}的案依序是 ${span(sel, vs, T)}（聯署數／有列聯署方的提案數）。` : '');
  }
  watch($('net-box'), (w) => { W = w; ring(); });
  return (i, y, v) => { sel = i; vs = v; from = y; ring(); bars(); };
}

/** 經濟體、國家與組織的關係圖：力導向，線越粗筆數越多。docs 是 apec-ties.js 的 tieDocs()，配對規則不寫在這裡 */
export function relation(id, { eco, names, themes, docs: ties }) {
  const isEco = new Map(eco.map((e, i) => [e[1], i])), zn = (n) => (isEco.has(n) ? eco[isEco.get(n)][0] : names[n] || n), year = +new Date().toLocaleDateString('en-CA', { timeZone: 'Asia/Taipei' }).slice(0, 4);
  const D = ties.map((x) => ({ a: x.a, d: x.d, y: x.y, t: x.t, u: x.ev.at(-1)[2], tp: x.th, mu: x.mu, k: [x.kind, x.st, x.kind === '備忘錄' && `最近一次 ${x.dl}`, why(x) && '往來圖不計數'].filter(Boolean).join('・') }));
  let chip = '', from = 0, pick = null, line = null, prev = null, N = [], L = [], S, W = 0, H = 0, raf = 0, heat = 0, drag = null;
  const box = $(id + '-box'), side = $(id + '-side');
  function build() {
    const m = byPair(D.filter((d) => (!chip || d.tp.includes(chip)) && d.y.some((y) => y >= from))), deg = new Map(), old = new Map(N.map((x) => [x.id, x]));
    for (const k of m.keys()) k.split('|').forEach((x) => deg.set(x, (deg.get(x) || 0) + 1));
    N = [...deg].sort((a, b) => b[1] - a[1] || (a[0] < b[0] ? -1 : 1)).map(([n, g], i) => { const o = old.get(n), t = i * 2.4, r = 26 * Math.sqrt(i); return { id: n, deg: g, r: 5 + Math.sqrt(g) * 2.6, x: o ? o.x : W / 2 + r * Math.cos(t), y: o ? o.y : H / 2 + r * Math.sin(t) * .8, vx: 0, vy: 0, nb: new Set() }; });
    const at = new Map(N.map((x) => [x.id, x])); L = [...m].map(([k, q]) => { const [a, b] = k.split('|').map((x) => at.get(x)); a.nb.add(b.id); b.nb.add(a.id); return { a, b, q }; });
    if (pick && !at.has(pick)) pick = null; line = prev = null;
  }
  function step(h) {
    const far = Math.min(W, H) / 5.2;
    for (let i = 0; i < N.length; i++) for (let j = i + 1; j < N.length; j++) { const a = N[i], b = N[j]; let dx = a.x - b.x, dy = a.y - b.y; const q = dx * dx + dy * dy || 1, d = Math.sqrt(q), gap = a.r + b.r + 16, f = Math.min(far * far * 1.1 / q, 6) * h + (d < gap ? (gap - d) * .4 : 0); dx *= f / d; dy *= f / d; a.vx += dx; a.vy += dy; b.vx -= dx; b.vy -= dy; }
    L.forEach(({ a, b }) => { const dx = b.x - a.x, dy = b.y - a.y, d = Math.hypot(dx, dy) || 1, f = (d - far) / d * .5 * h / Math.sqrt(Math.min(a.deg, b.deg)); a.vx += dx * f; a.vy += dy * f; b.vx -= dx * f; b.vy -= dy * f; });
    N.forEach((n) => { n.vx += (W / 2 - n.x) * .035 * h; n.vy += (H / 2 - n.y) * .05 * h; if (n !== drag) { n.x += n.vx; n.y += n.vy; } n.vx *= .55; n.vy *= .55; n.x = Math.max(n.r + 26, Math.min(W - n.r - 26, n.x)); n.y = Math.max(n.r + 6, Math.min(H - n.r - 20, n.y)); });
  }
  function place() {
    L.forEach((l) => { const d = `M${l.a.x} ${l.a.y}L${l.b.x} ${l.b.y}`; l.e.setAttribute('d', d); l.hit.setAttribute('d', d); });
    N.forEach((n) => n.g.setAttribute('transform', `translate(${n.x.toFixed(1)} ${n.y.toFixed(1)})`));
  }
  function run(h) { heat = Math.max(heat, h); if (raf) return; const f = () => { raf = 0; step(heat); place(); heat *= .965; if (heat > .02 || drag) raf = requestAnimationFrame(f); }; raf = requestAnimationFrame(f); }
  function draw() {
    cancelAnimationFrame(raf); raf = 0; const gl = s('g', {}), gn = s('g', {}), top = W < 560 ? 9 : 26;
    L.forEach((l) => { l.e = s('path', { class: 'gl', 'stroke-width': Math.min(1 + l.q.length * 1.1, 8) }); l.hit = s('path', { class: 'gh', 'data-tip': `${zn(l.a.id)}與${zn(l.b.id)}：${l.q.length} 筆` }); l.hit.onclick = () => { line = l; prev = pick; pick = null; show(); }; gl.append(l.e, l.hit); });
    N.forEach((n, i) => {
      n.g = s('g', { class: 'gn' + (isEco.has(n.id) ? ' eco' : '') + (i < top ? ' top' : ''), 'data-tip': `${zn(n.id)}：和 ${n.deg} 個對象有往來` });
      const t = s('text', { y: n.r + 13, 'text-anchor': 'middle', class: 'halo' }); t.textContent = zn(n.id);
      n.g.append(s('circle', { r: Math.max(n.r, 14), class: 'pad' }), s('circle', { r: n.r }), t); gn.prepend(n.g);
      n.g.onpointerdown = (e) => { let moved = false; const x0 = e.clientX, y0 = e.clientY; if (e.pointerType !== 'mouse') return; e.preventDefault(); n.g.setPointerCapture(e.pointerId); n.g.onpointermove = (p) => { if (!moved && Math.hypot(p.clientX - x0, p.clientY - y0) < 4) return; moved = true; drag = n; const b = S.getBoundingClientRect(); n.x = (p.clientX - b.left) * W / b.width; n.y = (p.clientY - b.top) * H / b.height; run(.35); }; n.g.onpointerup = n.g.onpointercancel = () => { n.g.onpointermove = n.g.onpointerup = n.g.onpointercancel = null; drag = null; n.moved = moved; }; };
      n.go = n.g.onclick = () => { if (n.moved) { n.moved = false; return; } line = null; pick = pick === n.id ? null : n.id; show(); };
    });
    S = s('svg', { viewBox: `0 0 ${W} ${H}`, height: H, role: 'img', 'aria-label': `${N.length} 個經濟體、國家或組織，${L.length} 組關係，旁邊清單有同樣的內容` }, gl, gn); box.replaceChildren(S);
    nearTap(S, W, H, N);
    heat = 0; for (let i = 0; i < (calm ? 320 : 220); i++) step(Math.max(.03, 1 - i / 320)); place(); if (!calm) run(.3);
  }
  function show() {
    const f = pick && N.find((n) => n.id === pick); S?.classList.toggle('focus', !!(f || line)); box.classList.toggle('focus', !!(f || line));
    if (S) { N.forEach((n) => { n.g.classList.toggle('on', f ? n === f || f.nb.has(n.id) : !!line && (line.a === n || line.b === n)); n.g.classList.toggle('me', n === f); }); L.forEach((l) => l.e.classList.toggle('on', f ? l.a === f || l.b === f : l === line)); }
    side.setAttribute('aria-live', 'polite');
    if (line) { const q = [...line.q].sort((x, y) => (x.d < y.d ? 1 : -1)); side.replaceChildren(el('h3', '', `${zn(line.a.id)}與${zn(line.b.id)}：${q.length} 筆`), docs(q, (d) => add(el('li'), el('p', 'sub n', d.d.replaceAll('-', '/')), add(el('p'), link(d.t, d.u)), el('p', 'sub', (d.mu ? '' : `${zn(d.a[0])} → ${zn(d.a[1])}・`) + d.k))), back('返回', () => { pick = prev; line = prev = null; show(); })); return; }
    if (f) { const q = L.filter((l) => l.a === f || l.b === f).sort((x, y) => y.q.length - x.q.length); side.replaceChildren(el('h3', '', `${zn(f.id)}：${q.length} 個對象`), el('p', 'sub', q.length ? '數字是筆數，點一列看文件。' : '這個條件下沒有收錄。'), rows(q.map((l) => [zn((l.a === f ? l.b : l.a).id), l.q.length, () => { prev = f.id; line = l; pick = null; show(); }])), back('看全部', () => { pick = null; show(); })); return; }
    // 不做「對象最多的」排行：各地收錄深度不同，不能比。名單固定順序：APEC 經濟體照 APEC 順序，其餘照英文名
    const at = (n) => (isEco.has(n.id) ? isEco.get(n.id) : eco.length);
    const list = [...N].sort((a, b) => at(a) - at(b) || (a.id < b.id ? -1 : 1)).map((n) => { const b = el('button', 'ac-btn', zn(n.id)); b.type = 'button'; b.onclick = () => { pick = n.id; show(); }; return add(el('li'), b); });
    side.setAttribute('aria-live', 'off');// 名單很長，讀屏不必整串重唸
    side.replaceChildren(el('h3', '', '選一個看往來對象'), el('p', 'sub', '點名稱，或點圖上的圓點。APEC 經濟體在前，照 APEC 順序。'), add(el('ul', 'ac-pick'), ...list));
  }
  function all() {
    build(); const kinds = themes.filter((t) => D.some((d) => d.tp.includes(t)));
    press($(id + '-chips'), [['全部主題', ''], ...kinds.map((t) => [t, t])], chip, (v) => { chip = v === chip ? '' : v; all(); });
    press($(id + '-year'), [['全部年份', 0], ['近十年', year - 9], ['近五年', year - 4]], from, (v) => { from = v; all(); });
    const h = $(id + '-h'); // 呼叫端沒放標題元素時略過
    if (h) h.textContent = !chip && !from && L.length ? `經濟體、國家與組織的關係圖：${N.length} 個對象、${L.length} 組關係` : '經濟體、國家與組織的關係圖';
    $(id + '-n').textContent = `目前 ${N.length} 個經濟體、國家或組織，${L.length} 組關係。`; if (W) draw(); show();
  }
  all();
  watch(box, (w) => { W = w; H = w < 560 ? Math.round(w * 1.25) : Math.round(Math.min(w * .82, 620)); N = []; all(); });
}
