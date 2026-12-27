// 雙邊往來的配對規則（src/lib/apec-ties.js）、對照矩陣（src/lib/apec-matrix.js），
// 以及圖收合、沒有寬度時旁邊的清單與按鈕是否照樣齊全（src/scripts/apec-charts.js）。
// 執行：node --test tools/tests/apec_ties.test.mjs（test_apec_matrix.py 也會呼叫它）。不用任何套件。
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';
import { byPair, counted, tieDocs, why } from '../../src/lib/apec-ties.js';
import { cosign, matrix } from '../../src/lib/apec-matrix.js';

const json = (f) => JSON.parse(readFileSync(new URL(`../../src/data/${f}`, import.meta.url), 'utf8'));
const cases = json('apec-cases.json'), feed = json('feed-events.json'), mou = json('apec-mou.json');

const memo = (o = {}) => ({ r: 'A', s: 'B', p: '項目', t: '說明', st: '現行', c: [], e: [['2020-05-06', '簽署', 'https://m.example/1', '官方']], ...o });
const event = (o = {}) => ({ d: '2024-03-02', k: 1, t: '標題', a: ['A', 'B'], st: '已簽署', src: '官方', u: 'https://e.example/1', ...o });
const run = (events, pacts = []) => tieDocs({ events, pacts });

test('不計數的狀態：已失效、洽商中、已屆滿洽簽、只有已宣布；其餘計數', () => {
  for (const [st, n, reason] of [['現行', 1, ''], ['運作中', 1, ''], ['現況未載明', 1, ''], ['已簽、尚未生效', 1, ''], ['已失效', 0, '已失效'], ['洽商中', 0, '洽商中'], ['已屆滿、洽簽新約', 0, '洽商中']]) {
    const d = run([], [memo({ st })]);
    assert.deepEqual([d.filter(counted).length, why(d[0])], [n, reason], st);
  }
  for (const [st, n] of [['已簽署', 1], ['已批准', 1], ['已生效', 1], ['已展延', 1], ['已宣布', 0]]) assert.equal(run([event({ st })]).filter(counted).length, n, st);
  assert.equal(run([event({ k: 0, st: '已舉行' })]).filter(counted).length, 1);
  assert.throws(() => run([event({ st: '沒見過' })]));
  assert.throws(() => run([], [memo({ st: '沒見過' })]));
});

test('三方協定拆成三組、標三方；四方以上、多邊場合、三方裡有國際組織的不拆；法規不算', () => {
  const three = run([event({ a: ['A', 'B', 'C'] })]);
  assert.deepEqual([...byPair(three).keys()].sort(), ['A|B', 'A|C', 'B|C']);
  assert.equal(three[0].tri, true);
  for (const v of [{ a: ['A', 'B', 'C', 'D'] }, { k: 0, fm: ['多邊'] }, { k: 0, fm: ['多邊', '視訊'] }, { a: ['A', 'B', 'APEC'] }, { k: 2 }, { a: ['A'] }]) assert.equal(run([event(v)]).length, 0, JSON.stringify(v));
  assert.deepEqual([...byPair(run([event({ a: ['A', 'ILO'] })])).keys()], ['A|ILO']); // 兩方的照列
});

test('同一件事只算一筆，另一則公告與它的連結都留著', () => {
  const same = (v, p) => { const d = run([event(v)], [memo(p)]); return [d.length, d[0].ex.length || d.at(-1).ex.length]; };
  const month = { e: [['2020-05', '簽署', 'https://m.example/1', '官方']] };
  assert.deepEqual(same({ d: '2020-05-06' }), [1, 1]); // 兩邊都寫到日且同一天
  assert.deepEqual(same({ d: '2020-05', u: 'https://m.example/1' }, month), [1, 1]); // 都只寫到月、同月、同一個網頁
  assert.deepEqual(same({ d: '2020-05' }, month), [2, 0]); // 都只寫到月、同月，網頁不同
  assert.deepEqual(same({ d: '2020-06', u: 'https://m.example/1' }, month), [2, 0]); // 同網頁、不同月
  assert.deepEqual(same({ u: 'https://m.example/1' }), [2, 0]); // 只有網頁相同
  assert.deepEqual(same({ d: '2020-05', u: 'https://m.example/1' }), [2, 0]); // 一邊寫到日、一邊只寫到月
  assert.deepEqual(same({ d: '2020-05-06', u: 'https://m.example/1' }, month), [2, 0]);
  assert.deepEqual(same({ d: '2020-05-07' }), [2, 0]); // 兩邊都寫了日、不同天
  assert.deepEqual(same({ d: '2020-05-06' }, { e: [['2020', '簽署', 'https://m.example/1', '官方']] }), [2, 0]); // 只知道年份，不算
  assert.deepEqual(same({ d: '2020-05-06', k: 0 }), [2, 0]); // 會談不是文件
  assert.deepEqual(same({ d: '2020-05-06', a: ['A', 'B', 'C'] }), [2, 0]); // 三方協定不併進兩方備忘錄
  const d = run([event({ d: '2020-05-06', m: ['https://n.example/2'] })], [memo({ q: [['條文', 'https://q.example/', '官方']] })])[0];
  assert.deepEqual([d.ev[0][2], d.ex[0][2], ...d.lk.map((x) => x[1])], ['https://m.example/1', 'https://e.example/1', 'https://q.example/', 'https://n.example/2']);
});

test('最近一次不看終止與洽商的紀錄；續簽多次只算一筆', () => {
  const [d] = run([], [memo({ e: [['2010', '首簽', 'https://m.example/1', '官方'], ['2015-01-01', '續簽', 'https://m.example/2', '官方'], ['2020-01-01', '終止', 'https://m.example/3', '官方']] })]);
  assert.deepEqual([d.d, d.dl, d.y, d.ev.length], ['2015-01-01', '續簽', [2010, 2015, 2020], 3]);
});

test('網站資料：每一則兩方協議、會談、備忘錄的連結都在，沒有漏掉', () => {
  const docs = tieDocs({ events: feed.events, pacts: mou.pacts });
  const got = new Set(docs.flatMap((d) => [...d.ev.map((e) => e[2]), ...d.lk.map((x) => x[1]), ...d.ex.map((x) => x[2])]));
  const want = [...mou.pacts.flatMap((p) => [...p.e.map((e) => e[2]), ...(p.q || []).map((q) => q[1])]), ...feed.events.filter((v) => v.k < 2 && v.a.length === 2 && !(v.fm || []).includes('多邊')).flatMap((v) => [v.u, ...(v.m || [])])];
  assert.deepEqual(want.filter((u) => !got.has(u)), []);
});

test('矩陣：篩選只影響雙邊往來；各級的組數加起來就是全部', () => {
  const M = matrix({ zh: cases.e, en: cases.en, docs: tieDocs({ events: feed.events, pacts: mou.pacts }), cosign: cosign(cases), date: feed.checked });
  assert.equal(M.pairs.length, (cases.e.length * (cases.e.length - 1)) / 2);
  const all = M.totals();
  assert.equal(M.tieTiers().slice(0, 4).reduce((n, [, q]) => n + q.length, 0), all.pairs);
  assert.equal(M.shareTiers().reduce((n, [, q]) => n + q.length, 0), M.pairs.filter(([i, j]) => M.share(i, j).n).length);
  const parts = ['會談', '協議', '備忘錄'].map((kind) => M.totals({ kind }).docs);
  assert.equal(parts.reduce((a, b) => a + b), all.docs);
  assert.ok(M.totals({ from: M.year - 4 }).docs < all.docs);
  for (const [i, j] of M.pairs) {
    const b = M.share(i, j), text = M.cellUp(i, j).text;
    if (b.t > 0 && b.t < 4) assert.ok({ 1: (x) => x < 25, 2: (x) => x >= 25 && x < 50, 3: (x) => x >= 50 }[b.t](parseInt(text, 10)), `${M.name(i, j)} ${text}`); // 顯示的百分比和顏色分級對得上
  }
});

test('對照表：點格子時清單完全不在視窗內才捲動；清單頭尾各有「回到對照表」', async (t) => {
  // 借用幾個全域物件，測完還原：同一檔後面的收合測試有自己的一套
  const saved = ['document', 'addEventListener', 'innerWidth', 'innerHeight'].map((k) => [k, globalThis[k]]);
  t.after(() => saved.forEach(([k, v]) => { globalThis[k] = v; }));
  class Box {
    constructor(tag) { Object.assign(this, { tag, children: [], attrs: {}, style: {}, dataset: {}, on: {}, own: '', scrolled: 0, focused: 0, rect: { top: 0, bottom: 0 }, classList: { add() {}, remove() {}, toggle() {} } }); }
    append(...k) { this.children.push(...k); }
    replaceChildren(...k) { this.children = k; }
    setAttribute(k, v) { this.attrs[k] = String(v); }
    addEventListener(t, f) { this.on[t] = f; }
    closest() { return this; }
    focus() { this.focused += 1; }
    scrollIntoView() { this.scrolled += 1; }
    getBoundingClientRect() { return this.rect; }
    set textContent(v) { this.own = String(v); this.children = []; }
    get textContent() { return this.own + this.children.map((c) => (typeof c === 'string' ? c : c.textContent)).join(''); }
    *walk() { yield this; for (const c of this.children) if (c instanceof Box) yield* c.walk(); }
    querySelector(s) { return [...this.walk()].find((n) => (s === 'h3' ? n.tag === 'h3' : n.attrs['aria-pressed'] === 'true')) || null; }
  }
  const found = {}, N = cases.e.length, at = [...cases.e.keys()], mx = new Box('table');
  const cell = (r, c) => Object.assign(new Box(r < 0 || c < 0 ? 'th' : 'td'), { dataset: { r: String(r), c: String(c), ...(r < 0 || c < 0 ? { h: String(Math.max(r, c)) } : {}) } });
  const cells = [...at.map((c) => cell(-1, c)), ...at.flatMap((r) => [cell(r, -1), ...at.filter((c) => c !== r).map((c) => cell(r, c))])];
  mx.querySelectorAll = (s) => (s === 'th' ? cells.filter((n) => n.tag === 'th') : cells);
  mx.parentElement = new Box('div');
  found['web-mx'] = mx;
  found['web-data'] = Object.assign(new Box('script'), { own: JSON.stringify({ date: feed.checked, cosign: cosign(cases) }) });
  Object.assign(globalThis, { document: { getElementById: (i) => (found[i] ||= new Box('div')), createElement: (t) => new Box(t), body: new Box('body') }, addEventListener() {}, innerWidth: 1000, innerHeight: 900 });
  const { tieMatrix } = await import('../../src/scripts/apec-matrix.js');
  tieMatrix({ zh: cases.e, en: cases.en, docs: tieDocs({ events: feed.events, pacts: mou.pacts }) });
  const side = found['web-side'], back = () => [...side.walk()].filter((n) => n.tag === 'button' && n.textContent === '回到對照表');
  const one = cells.find((n) => n.tag === 'td' && +n.dataset.r > +n.dataset.c);
  assert.equal(cells.length, N * N + N);
  assert.deepEqual([side.scrolled, back().length], [0, 2]);
  for (const [top, bottom, want] of [[850, 2000, 0], [-500, 300, 0], [950, 2000, 1], [-900, -10, 2]]) {
    side.rect = { top, bottom };
    mx.on.click({ target: one });
    assert.equal(side.scrolled, want, `清單在 ${top}～${bottom}`);
    assert.deepEqual([side.children[0].textContent, back().length], ['回到對照表', 2]);
  }
  back()[0].onclick();
  assert.deepEqual([mx.parentElement.scrolled, one.focused], [1, 1]);
});

/* 收合：最小的假 DOM，圖框在收著的 details 裡、量到的寬度是 0 */
class El {
  constructor(tag) { this.tag = tag; this.children = []; this.attrs = {}; this.style = {}; this.own = ''; this.dataset = {}; this.clientWidth = 0; this.classList = { add() {}, toggle() {} }; }
  append(...k) { this.children.push(...k); }
  prepend(...k) { this.children.unshift(...k); }
  replaceChildren(...k) { this.children = k; }
  setAttribute(k, v) { this.attrs[k] = String(v); }
  closest(t) { return t === 'details' ? fold : null; }
  set textContent(v) { this.own = String(v); this.children = []; }
  get textContent() { return this.own + this.children.map((c) => (typeof c === 'string' ? c : c.textContent)).join(''); }
  *walk() { yield this; for (const c of this.children) if (c instanceof El) yield* c.walk(); }
}
const fold = { open: false, on: [], addEventListener(t, f) { if (t === 'toggle') this.on.push(f); } };
const show = (open, width) => { fold.open = open; Object.keys(ids).filter((k) => k.endsWith('-box')).forEach((k) => { ids[k].clientWidth = width; }); fold.on.forEach((f) => f()); };
const ids = {};
Object.assign(globalThis, {
  document: { getElementById: (i) => (ids[i] ||= new El('div')), createElement: (t) => new El(t), createElementNS: (_, t) => new El(t), body: new El('body') },
  matchMedia: () => ({ matches: true }), addEventListener() {}, ResizeObserver: class { observe() {} }, requestAnimationFrame: () => 0, cancelAnimationFrame() {}, innerWidth: 1280,
});
const items = (id) => [...ids[id].walk()].filter((n) => /(^| )ac-item( |$)/.test(n.className || '')).length;
const drawn = (id) => ids[id].children.length;

test('三張圖收合時不畫，旁邊的清單與按鈕照樣完整；展開才畫', async () => {
  const { economy, flow, relation, shape } = await import('../../src/scripts/apec-charts.js');
  const { signed } = await import('../../src/lib/apec-counts.js');
  const eco = cases.e.map((n, i) => [n, cases.en[i]]), docs = tieDocs({ events: feed.events, pacts: mou.pacts }), picked = [];
  relation('nations', { eco, names: { ...feed.names, ...mou.names }, themes: feed.themes, docs });
  const redraw = economy({ eco, names: {}, pick: (i) => picked.push(i), meet: async () => shape.events(feed.events), cosponsor: shape.cosponsor(signed(cases.c, 2006).map((r) => ({ y: r[0], p: r[5], c: r[6], s: r[7], self: r[13] }))) });
  flow({ eco: cases.e, forums: cases.f, issues: Array.from({ length: 10 }, (_, i) => `議題${i + 1}`), cases: shape.cases(cases.c) });
  redraw(-1, 2022, -1);
  assert.deepEqual([ids['net-body'].hidden, ids['net-none'].hidden], [true, false]); // 還沒選經濟體
  const busiest = cases.e.map((_, i) => signed(cases.c).filter((r) => r[6].includes(i)).length).reduce((m, n, i, q) => (n > q[m] ? i : m), 0);
  redraw(busiest, 2022, -1);
  assert.deepEqual([ids['net-body'].hidden, ids['net-none'].hidden], [false, true]);

  assert.deepEqual(['nations-box', 'net-box', 'flow-box'].map(drawn), [0, 0, 0]);
  assert.match(ids['nations-n'].textContent, /目前 \d+ 個經濟體、國家或組織，\d+ 組關係。/);
  // 不做跨經濟體排行（收錄深度不同）：列出全部對象、固定順序、不寫筆數
  const names = [...ids['nations-side'].walk()].filter((n) => n.tag === 'button').map((n) => n.textContent);
  assert.equal(items('nations-side'), 0);
  assert.equal(names.length, +/目前 (\d+) 個/.exec(ids['nations-n'].textContent)[1]);
  const present = cases.e.filter((n) => names.includes(n)); // APEC 經濟體照 APEC 順序排在最前面
  assert.ok(present.length > 0);
  assert.deepEqual(names.slice(0, present.length), present);
  assert.doesNotMatch(ids['nations-side'].textContent, /最多/);
  assert.equal(ids['nations-year'].children.length, 3);
  assert.equal(items('flow-side'), 10);
  assert.ok(items('net-side') > 0);
  assert.equal(ids['net-m'].children.length, 2);
  // 收合時清單照樣能點
  [...ids['nations-side'].walk()].find((n) => n.onclick).onclick();
  assert.match(ids['nations-side'].textContent, /：\d+ 個對象/);
  [...ids['flow-side'].walk()].find((n) => n.onclick).onclick();
  assert.match(ids['flow-side'].textContent, /看全部/);
  await ids['net-m'].children[1].onclick();
  assert.match(ids['net-side'].textContent, /的會談與協議對象/);
  assert.deepEqual(['nations-box', 'net-box', 'flow-box'].map(drawn), [0, 0, 0]);

  show(false, 900); // 有的瀏覽器收著也量得到寬度，仍然不畫
  assert.deepEqual(['nations-box', 'net-box', 'flow-box'].map(drawn), [0, 0, 0]);
  show(true, 900);
  assert.deepEqual(['nations-box', 'net-box', 'flow-box'].map(drawn), [1, 1, 1]);
  assert.match(ids['net-box'].children[0].attrs.viewBox, /^0 0 884 \d+$/);
  assert.ok(items('nations-side') + items('flow-side') + items('net-side') > 0);
});
