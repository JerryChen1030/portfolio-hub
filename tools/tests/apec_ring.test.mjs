// 議題共同案件圖：資料規則、點選後列出的案件。執行：node --test tools/tests/apec_ring.test.mjs。不用任何套件。
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';
import { issueRing } from '../../src/lib/apec-ring.js';
import { start } from '../../src/scripts/apec-ring.js';

const row = (y, i, no = 'A') => { const r = Array(16).fill(''); Object.assign(r, { 0: y, 1: 0, 2: no, 3: 'Title', 4: '案名', 5: [0], 6: [1], 7: 2, 8: i, 14: 'c12' }); return r; };
const data = { e: ['甲國', '乙國'], f: [['HRDWG', '人力']], c: [...Array.from({ length: 5 }, (_, k) => row(2023, [1, 2], `A${k}`)), row(2024, [1, 3]), row(2025, [1]), row(2020, [1, 2]), row(2023, [])] };

test('只算 2022 年起；件數、只屬於一個議題的件數、共同件數都對；每次畫出來一樣', () => {
  const g = issueRing(data.c, ['甲', '乙', '丙', '丁']);
  assert.deepEqual(g.counts, { cases: 8, tagged: 7, multi: 6, pairs: 2 });
  assert.deepEqual(g.rows.map((r) => [r.total, r.alone, r.shared]), [[7, 1, [['乙', 5], ['丙', 1]]], [5, 0, [['甲', 5]]], [1, 0, [['甲', 1]]], [0, 0, []]]);
  assert.deepEqual([g.arcs.length, g.ribbons.map((r) => r.n)], [3, [5, 1]]); // 沒有案件的議題不畫
  assert.ok(!JSON.stringify(g).includes('NaN'));
  assert.deepEqual(issueRing(data.c, ['甲', '乙', '丙', '丁']), g);
  assert.doesNotThrow(() => issueRing([], ['甲']));
  assert.throws(() => issueRing([row(2023, [1, 2, 3])], ['甲', '乙', '丙']), /超過兩個議題/);
});

class El {
  constructor(tag, dataset = {}) { Object.assign(this, { tag, dataset, on: {}, attrs: {}, kids: [], cls: new Set(), textContent: '', value: '' }); this.classList = { toggle: (c, v) => (v ? this.cls.add(c) : this.cls.delete(c)) }; }
  getBoundingClientRect() { return { left: 0, width: 0 }; }
  addEventListener(t, f) { this.on[t] = f; }
  setAttribute(k, v) { this.attrs[k] = v; }
  append(...k) { this.kids.push(...k); }
  replaceChildren(...k) { this.kids = k; }
  find(tag) { return this.kids.flatMap((k) => [...(k.tag === tag ? [k] : []), ...k.find(tag)]); }
}
const page = (issues, ties, load) => {
  globalThis.document = { createElement: (t) => new El(t) }; const win = {}; globalThis.addEventListener = (t, f) => { win[t] = f; };
  const segs = issues.map(([i, name]) => new El('g', { i: String(i), name })), ribs = ties.map(([a, b]) => new El('path', { a: String(a), b: String(b) }));
  const select = new El('select'), say = new El('p'), docs = new El('div'), root = new El('div'); say.textContent = '提示';
  root.querySelectorAll = (q) => ({ '.seg': segs, '.rib': ribs, '[data-a]': ribs })[q]; root.querySelector = (q) => ({ select, '.mixed-box': new El('div'), '.ring-say': say, '.ring-docs': docs })[q];
  return { segs, ribs, select, say, docs, root, win, show: start(root, load) };
};
const settled = () => new Promise((r) => setTimeout(r));

test('點帶子列出兩個議題共同的案件；點議題依交叉的議題分組；再點一次收起；選單同樣有效', async () => {
  let loads = 0;
  const p = page([[1, '甲'], [2, '乙'], [3, '丙']], [[1, 2], [1, 3]], async () => { loads++; return data; });
  p.ribs[0].on.click(); await settled();
  assert.equal(p.say.textContent, '同時屬於「甲」和「乙」：5 件');
  assert.deepEqual([p.docs.find('li').length, p.docs.find('a')[0].href], [5, 'https://pdb.apec.org/Lists/Concept%20Notes/DispForm.aspx?ID=12']);
  assert.deepEqual(p.docs.find('p').slice(0, 3).map((x) => x.textContent), ['Title', 'HRDWG 人力・A0', '提案：甲國・聯署：乙國']);
  assert.deepEqual(p.segs.map((s) => s.cls.has('on')), [true, true, false]);
  p.segs[0].on.click(); await settled();
  assert.deepEqual([p.say.textContent, p.select.value], ['甲：共 7 件，其中 6 件也屬於其他議題', '1']);
  assert.deepEqual(p.docs.find('summary').map((x) => x.textContent), ['同時屬於「乙」：5 件', '同時屬於「丙」：1 件', '只屬於這個議題：1 件']);
  assert.deepEqual(p.docs.kids.map((d) => d.open), [true, false, false]);
  p.segs[0].on.keydown({ key: 'Enter', preventDefault() {} }); await settled();
  assert.deepEqual([p.say.textContent, p.docs.kids.length, p.root.cls.has('picked')], ['提示', 0, false]);
  p.select.value = '3'; await p.select.on.change();
  assert.deepEqual([p.docs.find('li').length, p.segs[2].attrs['aria-pressed'], loads], [1, 'true', 1]);
});

test('資料下載失敗要說出來，再點一次會重試；等資料時改點別的，以後點的為準', async () => {
  let bad = true;
  const p = page([[1, '甲'], [2, '乙'], [3, '丙']], [[1, 2]], async () => { if (bad) throw new Error('offline'); return data; });
  p.segs[0].on.click(); await settled();
  assert.match(p.say.textContent, /沒有載入成功/);
  assert.deepEqual([p.segs[0].attrs['aria-pressed'], p.select.value], ['false', '']);
  bad = false;
  p.segs[0].on.click(); await settled();
  assert.match(p.say.textContent, /^甲：共 7 件/);
  let give;
  const w = page([[1, '甲'], [3, '丙']], [], () => new Promise((r) => { give = r; }));
  w.segs[0].on.click(); w.segs[0].on.click(); give(data); await settled(); // 資料還沒到就取消
  assert.deepEqual([w.say.textContent, w.docs.kids.length], ['提示', 0]);
  w.select.value = '3'; w.win.pageshow(); await settled(); // 上一頁回來，瀏覽器還原了選單
  assert.match(w.say.textContent, /^丙：共 1 件/);
});

test('正式資料：每種組合與每個議題點開後的件數，都等於圖上的數字', async () => {
  const real = JSON.parse(readFileSync(new URL('../../src/data/apec-cases.json', import.meta.url), 'utf-8')), names = Array.from({ length: 10 }, (_, i) => `議題${i + 1}`), g = issueRing(real.c, names);
  const p = page(g.arcs.map((a) => [a.id, a.name]), g.ribbons.map((r) => [r.a, r.b]), async () => real);
  assert.ok(g.ribbons.length > 20);
  // 弧長、帶子兩端的寬度都和件數成比例
  const turn = (d, k) => { const [x1, y1, x2, y2] = d.match(new RegExp(`^M(\\S+) (\\S+)A${k} ${k} 0 \\d 1 ([^\\sL Q]+) ([^\\sLQ]+)`)).slice(1).map(Number); return (Math.atan2(y2, x2) - Math.atan2(y1, x1) + 4 * Math.PI) % (2 * Math.PI); };
  const one = g.arcs.reduce((t, a) => t + turn(a.d, 252), 0) / g.arcs.reduce((t, a) => t + a.total, 0);
  for (const a of g.arcs) assert.ok(Math.abs(turn(a.d, 252) / one - a.total) < 0.2, a.name);
  for (const r of g.ribbons) { const [, end] = r.d.match(/Q0 0 (.*?)Q0 0/); for (const d of [r.d, `M${end}L`]) assert.ok(Math.abs(turn(d, 233) / one - r.n) < 0.2, r.title); }
  for (const r of g.ribbons) { await p.show(`${r.a}-${r.b}`); assert.equal(p.docs.find('li').length, r.n, r.title); }
  for (const a of g.arcs) { await p.show(String(a.id)); assert.ok(p.say.textContent.includes(`共 ${a.total} 件`)); assert.equal(new Set(p.docs.find('a').map((x) => x.href)).size, a.total, a.name); }
});
