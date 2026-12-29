// 議題共同案件圖（/apec/）：外圈是議題、長度是件數，中間的帶子連到同時出現的議題。
// 建置時算好、直接印成 SVG，不用套件；同一份資料每次畫出來都一樣。點選後的案件清單在 src/scripts/apec-ring.js。
import { inPeriod } from './apec-counts.js';

/** 兩個議題共同的案件至少這麼多，帶子用藍色並寫上件數 */
export const STRONG = 15;
export const FONT = 15;
const R = 236, BAND = 16, GAP = 0.055, TAU = 2 * Math.PI;
const f1 = (x) => +x.toFixed(1);
const at = (r, t) => `${f1(r * Math.cos(t))} ${f1(r * Math.sin(t))}`;
const arc = (a, b, r1 = R, r2 = R + BAND) => { const big = +(b - a > Math.PI); return `M${at(r2, a)}A${r2} ${r2} 0 ${big} 1 ${at(r2, b)}L${at(r1, b)}A${r1} ${r1} 0 ${big} 0 ${at(r1, a)}Z`; };

/** 排議題的順序：關係多的靠近、帶子少交叉。從每個議題各試一次，兩兩對調到不能再好 */
function arrange(ids, ties) {
  const n = ids.length;
  const cost = (o) => {
    const p = new Map(o.map((id, i) => [id, i])), L = ties.map((t) => [...[p.get(t.a), p.get(t.b)].sort((x, y) => x - y), t.n]);
    let c = 0;
    L.forEach(([a, b, v], i) => {
      c += v * Math.min(b - a, n - b + a) * 0.6;
      for (const [x, y, u] of L.slice(0, i)) if ((a < x && x < b) !== (a < y && y < b) && new Set([a, b, x, y]).size === 4) c += Math.sqrt(v * u);
    });
    return c;
  };
  let best = null;
  for (let s = 0; s < n; s++) {
    const o = ids.map((_, i) => ids[(i * (s % 2 ? 1 : n - 1) + s) % n]);
    let c = cost(o);
    for (let go = true; go;) {
      go = false;
      for (let x = 0; x < n; x++) for (let y = 0; y < x; y++) {
        [o[x], o[y]] = [o[y], o[x]];
        const z = cost(o);
        if (z < c - 1e-9) { c = z; go = true; } else [o[x], o[y]] = [o[y], o[x]];
      }
    }
    if (!best || c < best.c - 1e-9) best = { c, o };
  }
  return best ? best.o : [];
}

/** @param rows apec-cases.json 的 c；issues 議題名稱。年份口徑和 /apec/ 的議題表一樣，2022 年起 */
export function issueRing(rows, issues) {
  const q = inPeriod(rows).filter((r) => r[8].length);
  if (q.some((r) => r[8].length > 2)) throw new Error('議題共同案件圖：有案件超過兩個議題，外圈長度會重複計算，要先改版面算法');
  const nodes = issues.map((name, i) => {
    const own = q.filter((r) => r[8].includes(i + 1));
    return { id: i + 1, i, name, total: own.length, alone: own.filter((r) => r[8].length === 1).length };
  });
  const ties = [];
  for (const a of nodes) for (const b of nodes) if (a.id < b.id) { const n = q.filter((r) => r[8].includes(a.id) && r[8].includes(b.id)).length; if (n) ties.push({ a: a.id, b: b.id, n }); }
  const of = (id) => ties.filter((t) => t.a === id || t.b === id).map((t) => [t.a === id ? t.b : t.a, t.n]);
  const seen = nodes.filter((n) => n.total), size = (n) => n.alone + of(n.id).reduce((t, x) => t + x[1], 0);
  const order = arrange(seen.map((n) => n.id), ties), place = new Map(order.map((id, i) => [id, i]));
  const unit = (TAU - GAP * order.length) / seen.reduce((t, n) => t + size(n), 0);
  // 每段弧上，去各議題的帶子照環上的先後排，「只屬於這個議題」放中間，帶子才不會自己打結
  const slot = new Map(), arcs = [];
  let t = -Math.PI / 2;
  for (const id of order) {
    const n = nodes[id - 1], from = t, near = of(id).sort((x, y) => ((place.get(id) - place.get(x[0]) + order.length) % order.length) - ((place.get(id) - place.get(y[0]) + order.length) % order.length));
    near.splice(near.length >> 1, 0, [0, n.alone]);
    for (const [to, k] of near) { slot.set(`${id}-${to}`, [t, t + k * unit]); t += k * unit; }
    const mid = (from + t) / 2, c = Math.cos(mid), s = Math.sin(mid), flat = Math.abs(c) < 0.3, own = slot.get(`${id}-0`);
    arcs.push({ id, name: n.name, total: n.total, label: `${n.name}：共 ${n.total} 件，其中 ${n.total - n.alone} 件也屬於其他議題`, d: arc(from, t), own: n.alone ? arc(...own) : '', x: f1((R + 34) * c), y: f1((R + 34) * s + (flat ? 12 : 8) * s - 3), anchor: flat ? 'middle' : c > 0 ? 'start' : 'end' });
    t += GAP;
  }
  const r = R - 3, name = (id) => nodes[id - 1].name;
  // 寬的先畫、細的後畫，細帶子才點得到
  const ribbons = [...ties].sort((x, y) => y.n - x.n || x.a - y.a || x.b - y.b).map((k) => {
    const [a1, a2] = slot.get(`${k.a}-${k.b}`), [b1, b2] = slot.get(`${k.b}-${k.a}`), m = (a1 + a2) / 2, w = (b1 + b2) / 2;
    return { ...k, strong: k.n >= STRONG, title: `${name(k.a)}、${name(k.b)}：${k.n} 件`, d: `M${at(r, a1)}A${r} ${r} 0 0 1 ${at(r, a2)}Q0 0 ${at(r, b1)}A${r} ${r} 0 0 1 ${at(r, b2)}Q0 0 ${at(r, a1)}Z`, x: f1((R / 4) * (Math.cos(m) + Math.cos(w))), y: f1((R / 4) * (Math.sin(m) + Math.sin(w)) + 5) };
  });
  return {
    width: 880, viewBox: '-440 -300 880 610', arcs, ribbons,
    rows: nodes.map((n) => ({ ...n, shared: of(n.id).map(([to, k]) => [name(to), k]).sort((x, y) => y[1] - x[1]) })),
    counts: { cases: inPeriod(rows).length, tagged: q.length, multi: q.filter((x) => x[8].length > 1).length, pairs: ties.length },
  };
}
