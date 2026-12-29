// 兩張混合圖（圓打包、力導向、流向帶）的資料與版面：勞工派遣與接收協議圖（/apec/bilateral/）、議題與論壇圖（/apec/）。
// 建置時算好、直接印成 SVG，不用套件；同一份資料每次畫出來都一樣。用 .js 是讓測試可以直接用 node 執行。
// 互動只有篩選，在 src/scripts/apec-flow.js：圖形與表格列的 data-k 是用「|」隔開的代碼，地區代碼前面加「@」。
import { inPeriod } from './apec-counts.js';

export const FLOW_CLASS = '勞工派遣與接收';
/** 不在效期內或還沒簽的，不畫 */
export const NOT_DRAWN = ['已失效', '洽商中', '已屆滿、洽簽新約'];
/** 議題圖：兩個議題共同的案件至少這麼多才畫線，全部列在表格裡 */
export const MIN_SHARED = 5;
const REGIONS = {
  東南亞: ['Brunei Darussalam', 'Cambodia', 'Indonesia', 'Lao PDR', 'Malaysia', 'Myanmar', 'Philippines', 'Singapore', 'Thailand', 'Timor-Leste', 'Viet Nam'],
  東北亞: ['China', 'Chinese Taipei', 'Hong Kong, China', 'Japan', 'Korea', 'Mongolia'],
  南亞: ['Bangladesh', 'Bhutan', 'India', 'Nepal', 'Pakistan', 'Sri Lanka'],
  中亞與俄羅斯: ['Kazakhstan', 'Kyrgyz Republic', 'Russia', 'Tajikistan', 'Uzbekistan'],
  中東: ['Bahrain', 'Israel', 'Jordan', 'Kuwait', 'Oman', 'Qatar', 'Saudi Arabia', 'United Arab Emirates'],
  歐洲: ['Albania', 'Austria', 'Belarus', 'Finland', 'Germany', 'Italy', 'Romania', 'Slovakia', 'Ukraine'],
  大洋洲: ['Australia', 'Fiji', 'Kiribati', 'Nauru', 'New Zealand', 'Papua New Guinea', 'Samoa', 'Solomon Islands', 'Tonga', 'Tuvalu', 'Vanuatu'],
  美洲: ['Canada', 'Caribbean', 'Chile', 'El Salvador', 'Guatemala', 'Honduras', 'Mexico', 'Peru', 'United States'],
  非洲: ['Angola'],
};
const regionOf = new Map(Object.entries(REGIONS).flatMap(([k, v]) => v.map((n) => [n, k])));

/** 圖裡的字級（圖自己的單位）。整張圖的寬度用 rem，瀏覽器字級放大時圖和字一起放大 */
export const FONT = 14;
const f1 = (x) => +x.toFixed(1);
const sum = (list, get) => list.reduce((t, x) => t + get(x), 0);
const byId = (a, b) => (a.id < b.id ? -1 : 1);
const textWidth = (s) => [...s].reduce((t, c) => t + (c.charCodeAt(0) > 255 ? FONT : FONT * 0.6), 0);

/** 圓打包：一組裡的圓連同名稱排進一個大圓，彼此不重疊 */
function pack(g) {
  const put = [];
  for (const n of g.nodes.sort((a, b) => b.n - a.n || byId(a, b))) {
    const w = textWidth(n.name);
    n.inside = w < n.r * 1.35;
    n.hw = Math.max(n.r, n.inside ? 0 : w / 2) + 4; n.up = n.r + 3; n.down = n.r + (n.inside ? 3 : FONT + 5);
    let best = null;
    for (let d = 0; !best; d += 3) for (let k = 0; k < 40; k++) {
      const a = (k / 40) * 2 * Math.PI, x = Math.cos(a) * d, y = Math.sin(a) * d, far = Math.hypot(x, y * 1.05);
      if (put.every((p) => Math.abs(p.x - x) > p.hw + n.hw || (y > p.y ? y - n.up > p.y + p.down : y + n.down < p.y - p.up)) && (!best || far < best[2])) best = [x, y, far];
    }
    [n.x, n.y] = best; put.push(n);
  }
  const corners = put.flatMap((n) => [[n.x - n.hw, n.y - n.up], [n.x + n.hw, n.y - n.up], [n.x - n.hw, n.y + n.down], [n.x + n.hw, n.y + n.down]]);
  const reach = (x, y) => Math.max(...corners.map(([a, b]) => Math.hypot(a - x, b - y)));
  let cx = 0, cy = 0;
  for (let s = 40; s > 0.2; s *= 0.8) for (const [dx, dy] of [[s, 0], [-s, 0], [0, s], [0, -s]]) if (reach(cx + dx, cy + dy) < reach(cx, cy)) { cx += dx; cy += dy; }
  for (const n of put) { n.x -= cx; n.y -= cy; }
  g.R = Math.max(reach(cx, cy) + 2, textWidth(g.title) / 2);
}

/** 力導向：各組被自己的起點與連線拉著，互相推開。擠不下就把畫布加高再排一次 */
function settle(groups, links, W, H, home, columns) {
  for (let tries = 0; tries < 20; tries++, H += 60) {
    groups.forEach((g) => { [g.x, g.y] = home(g, H); });
    for (let t = 0; t < 900; t++) {
      const cool = 1 - t / 900;
      for (const g of groups) { const [x, y] = home(g, H); g.vx = (x - g.x) * 0.05; g.vy = (y - g.y) * 0.004; }
      for (const [a, b, w] of links) {
        const dy = (b.y - a.y) * 0.0012 * w * cool, dx = columns ? 0 : (b.x - a.x) * 0.0006 * w * cool;
        a.vy += dy; b.vy -= dy; a.vx += dx; b.vx -= dx;
      }
      for (const g of groups) { g.x += g.vx; g.y += g.vy; }
      for (let q = 0; q < 6; q++) {
        for (const a of groups) for (const b of groups) if (a !== b) {
          const dx = b.x - a.x || 0.1, dy = b.y - a.y || 0.1, d = Math.hypot(dx, dy), push = (a.R + b.R + 46 - d) / 2;
          if (push > 0) { a.x -= (dx / d) * push; a.y -= (dy / d) * push; b.x += (dx / d) * push; b.y += (dy / d) * push; }
        }
        for (const g of groups) { g.x = Math.min(W - g.R, Math.max(g.R, g.x)); g.y = Math.min(H - g.R, Math.max(g.R + 26, g.y)); }
      }
    }
    if (groups.every((a) => groups.every((b) => a === b || Math.hypot(a.x - b.x, a.y - b.y) > a.R + b.R + 20))) break;
  }
  for (const g of groups) for (const n of g.nodes) { n.X = g.x + n.x; n.Y = g.y + n.y; }
  const top = Math.min(...groups.map((g) => g.y - g.R)) - 28, bottom = Math.max(...groups.map((g) => g.y + g.R)) + 6;
  return { width: W, height: Math.ceil(bottom - top), viewBox: `0 ${f1(top)} ${W} ${Math.ceil(bottom - top)}` };
}
const shapes = (groups) => groups.map((g) => ({
  key: g.key, title: g.title, x: f1(g.x), y: f1(g.y), r: f1(g.R), ty: f1(g.y - g.R - 8),
  nodes: g.nodes.map((n) => ({ key: n.id, side: n.side, name: n.name, label: n.label, x: f1(n.X), y: f1(n.Y), r: f1(n.r), inside: n.inside, ty: f1(n.inside ? n.Y + 5 : n.Y + n.r + FONT) })),
}));

/** 勞工派遣與接收協議：左邊派出、右邊接收。@param names 名稱轉中文 */
export function agreementFlow(pacts, names) {
  const all = pacts.filter((p) => (p.c || []).includes(FLOW_CLASS));
  const off = all.filter((p) => NOT_DRAWN.includes(p.st)), live = all.filter((p) => !NOT_DRAWN.includes(p.st));
  const mutual = live.filter((p) => p.mu), use = live.filter((p) => !p.mu);
  const N = new Map(), E = new Map();
  for (const p of use) {
    for (const [id, k] of [[p.s, 'out'], [p.r, 'in']]) {
      if (!regionOf.has(id)) throw new Error(`src/lib/apec-flow.js 的 REGIONS 缺少「${id}」，請補上它的地區`);
      if (!names[id]) throw new Error(`apec-flow.js：「${id}」沒有中文名稱`);
      if (!N.has(id)) N.set(id, { id, name: names[id], region: regionOf.get(id), out: 0, in: 0 });
      N.get(id)[k]++;
    }
    const key = `${p.s}|${p.r}`;
    if (!E.has(key)) E.set(key, { s: p.s, r: p.r, pacts: [] });
    E.get(key).pacts.push(p);
  }
  const nodes = [...N.values()], edges = [...E.values()], groups = new Map();
  for (const n of nodes) {
    n.n = n.out + n.in; n.r = 5.3 * Math.sqrt(n.n); n.side = n.out >= n.in ? 's' : 'r'; n.label = `${n.name}：派出 ${n.out} 份、接收 ${n.in} 份`;
    const id = n.side + n.region;
    if (!groups.has(id)) groups.set(id, { id, key: `@${n.region}`, side: n.side, nodes: [] });
    n.g = groups.get(id); n.g.nodes.push(n);
  }
  const G = [...groups.values()].sort(byId);
  // 標題是全區合計，不只圓內的國家：泰國排在派出那邊，它接收的份數也算進東南亞的接收
  const total = (g, k) => sum(nodes.filter((n) => `@${n.region}` === g.key), (n) => n[k]);
  for (const g of G) { g.title = `${g.key.slice(1)}　${g.side === 's' ? `派出 ${total(g, 'out')}` : `接收 ${total(g, 'in')}`} 份`; pack(g); }
  const between = new Map();
  for (const e of edges) { const a = N.get(e.s).g, b = N.get(e.r).g, k = `${a.id}|${b.id}`; if (a !== b) between.set(k, [a, b, (between.get(k)?.[2] || 0) + e.pacts.length]); }
  const column = { s: [], r: [] };
  for (const g of [...G].sort((a, b) => b.R - a.R || byId(a, b))) column[g.side].push(g);
  const W = 1084;
  const home = (g, H) => { const c = column[g.side], i = c.indexOf(g); return [g.side === 's' ? (i % 2 ? 300 : 120) : (i % 2 ? W - 300 : W - 120), (H * (i + 0.7)) / (c.length + 0.4)]; };
  const size = settle(G, [...between.values()], W, 1000, home, true);
  // 流向帶：每個圓上照對方的高低疊放，像桑基圖那樣不互相交叉
  const U = 1.6;
  for (const n of nodes) {
    const ends = edges.flatMap((e) => [...(e.s === n.id ? [[e, 'ys', N.get(e.r).Y]] : []), ...(e.r === n.id ? [[e, 'yr', N.get(e.s).Y]] : [])]).sort((a, b) => a[2] - b[2]);
    let y = n.Y - (U * n.n) / 2;
    for (const [e, k] of ends) { const w = U * e.pacts.length; e[k] = y + w / 2; y += w; }
  }
  const bands = edges.sort((a, b) => a.pacts.length - b.pacts.length || (a.s + a.r < b.s + b.r ? -1 : 1)).map((e) => {
    const a = N.get(e.s), b = N.get(e.r), dx = Math.abs(b.X - a.X) < 200 ? (b.X > a.X ? 60 : -60) : (b.X - a.X) / 2;
    return {
      ends: `${a.id}|${b.id}`, key: [...new Set([a.id, b.id, `@${a.region}`, `@${b.region}`])].join('|'), title: `${a.name} → ${b.name}：${e.pacts.length} 份`, w: f1(U * e.pacts.length),
      // 尾端差 0.1：完全水平的線會讓漸層的範圍高度變成 0 而畫不出來
      d: `M${f1(a.X)} ${f1(e.ys)}C${f1(a.X + dx)} ${f1(e.ys)} ${f1(b.X - dx)} ${f1(e.yr)} ${f1(b.X)} ${f1(e.yr + 0.1)}`, x1: f1(a.X), y1: f1(a.Y), x2: f1(b.X), y2: f1(b.Y),
    };
  });
  const zh = (a, b) => a.localeCompare(b, 'en');
  const rows = [...edges].sort((a, b) => zh(a.r, b.r) || zh(a.s, b.s)).map((e) => ({
    key: bands.find((x) => x.ends === `${e.s}|${e.r}`).key, from: names[e.s], to: names[e.r],
    pacts: e.pacts.map((p) => { const last = p.e.at(-1); return { name: p.p, state: p.st, date: last[0], act: last[1], url: last[2], source: last[3] }; }),
  }));
  return {
    ...size, groups: shapes(G), bands, rows,
    regions: Object.keys(REGIONS).filter((k) => nodes.some((n) => n.region === k)),
    places: nodes.sort((a, b) => zh(a.id, b.id)).map((n) => ({ key: n.id, name: n.name, label: n.label })),
    counts: { all: all.length, off: off.length, mutual: mutual.length, drawn: use.length, pairs: edges.length, places: nodes.length },
  };
}

/** 議題（大圓）、論壇（小圓）與同時屬於兩個議題的案件（連線）。年份口徑和 /apec/ 的議題表一樣，2022 年起 */
export function issueForum(rows, forums, issues) {
  const q = inPeriod(rows).filter((r) => r[8].length), id = (i) => String(i + 1);
  const G = issues.map((name, i) => {
    const own = q.filter((r) => r[8].includes(i + 1)), count = new Map();
    for (const r of own) count.set(r[1], (count.get(r[1]) || 0) + 1);
    const g = { id: id(i), key: id(i), i, name, total: own.length, title: `${name}　${own.length} 件` };
    g.nodes = [...count].map(([k, n]) => ({ id: `${g.id}-${k}`, k, n, r: 5.6 * Math.sqrt(n), side: k ? 's' : 'r', name: forums[k][0], full: forums[k][1] }));
    pack(g);
    return g;
  });
  const shared = [];
  for (const a of G) for (const b of G) if (a.i < b.i) { const n = q.filter((r) => r[8].includes(a.i + 1) && r[8].includes(b.i + 1)).length; if (n) shared.push([a, b, n]); }
  const order = [...G].sort((a, b) => b.total - a.total || a.i - b.i), W = 1084;
  const home = (g, H) => { const i = order.indexOf(g), t = i * 2.4; return i ? [W / 2 + Math.cos(t) * 370, H / 2 + Math.sin(t) * 290] : [W / 2, H / 2]; };
  const size = settle(G, shared, W, 860, home, false);
  const ties = shared.filter((x) => x[2] >= MIN_SHARED).sort((x, y) => x[2] - y[2]).map(([a, b, n]) => {
    const d = Math.hypot(b.x - a.x, b.y - a.y), ux = (b.x - a.x) / d, uy = (b.y - a.y) / d;
    return { ends: `${a.key}|${b.key}`, key: `${a.key}|${b.key}`, w: f1(n * 0.9), title: `${a.name}、${b.name}：${n} 件同時屬於兩類`, d: `M${f1(a.x + ux * a.R)} ${f1(a.y + uy * a.R)}L${f1(b.x - ux * b.R)} ${f1(b.y - uy * b.R)}` };
  });
  return {
    ...size, groups: shapes(G), ties,
    rows: G.map((g) => ({
      key: g.key, i: g.i, name: g.name, total: g.total,
      forums: [...g.nodes].sort((a, b) => b.n - a.n || a.k - b.k).map((n) => ({ name: n.name, full: n.full, n: n.n })),
      shared: shared.filter(([a, b]) => a === g || b === g).map(([a, b, n]) => [a === g ? b.name : a.name, n]).sort((x, y) => y[1] - x[1]),
    })),
    counts: { cases: inPeriod(rows).length, tagged: q.length, multi: q.filter((r) => r[8].length > 1).length, ties: shared.length, shown: ties.length },
  };
}
