// 混合圖的資料規則與篩選行為。執行：node --test tools/tests/apec_flow.test.mjs。不用任何套件。
import assert from 'node:assert/strict';
import test from 'node:test';
import { agreementFlow, issueForum } from '../../src/lib/apec-flow.js';

const pact = (s, r, more = {}) => ({ p: '移工引進', c: ['勞工派遣與接收'], st: '現行', s, r, e: [['2020-01-01', '簽署', 'https://a.example/1', '官方']], ...more });
const names = { Japan: '日本', 'Viet Nam': '越南', Philippines: '菲律賓', Angola: '安哥拉' };

test('派遣圖：已失效、洽商中、已屆滿、互惠與其他類別不畫；同一份資料每次畫出來一樣', () => {
  const q = [pact('Viet Nam', 'Japan'), pact('Viet Nam', 'Japan'), pact('Philippines', 'Japan'), pact('Viet Nam', 'Angola', { mu: 1 }), ...['已失效', '洽商中', '已屆滿、洽簽新約'].map((st) => pact('Viet Nam', 'Angola', { st })), pact('Viet Nam', 'Angola', { c: ['社會保險'] })];
  const f = agreementFlow(q, names);
  assert.deepEqual(f.counts, { all: 7, off: 3, mutual: 1, drawn: 3, pairs: 2, places: 3 });
  assert.deepEqual(f.bands.map((b) => [b.ends, b.w]), [['Philippines|Japan', 1.6], ['Viet Nam|Japan', 3.2]]);
  assert.deepEqual(f.regions, ['東南亞', '東北亞']);
  assert.ok(f.groups.find((g) => g.nodes[0].side === 's').x < f.groups.find((g) => g.nodes[0].side === 'r').x);
  assert.deepEqual(agreementFlow(q, names), f);
});

test('沒有地區或沒有中文名稱的國家，要讓建置失敗', () => {
  assert.throws(() => agreementFlow([pact('Atlantis', 'Japan')], names), /REGIONS 缺少「Atlantis」/);
  assert.throws(() => agreementFlow([pact('Nepal', 'Japan')], names), /沒有中文名稱/);
});

test('議題圖：只算 2022 年起，共同案件不到 5 件的不畫線但留在表格', () => {
  const row = (y, f, i) => { const r = Array(16).fill(''); r[0] = y; r[1] = f; r[8] = i; return r; };
  const f = issueForum([...Array.from({ length: 5 }, () => row(2023, 0, [1, 2])), row(2024, 1, [1, 3]), row(2020, 0, [1, 2]), row(2023, 1, [])], [['HRDWG', '人力'], ['PPWE', '婦女']], ['甲', '乙', '丙']);
  assert.deepEqual(f.counts, { cases: 7, tagged: 6, multi: 6, ties: 2, shown: 1 });
  assert.deepEqual(f.rows.map((r) => [r.total, r.shared]), [[6, [['乙', 5], ['丙', 1]]], [5, [['甲', 5]]], [1, [['甲', 1]]]]);
});

/* 最小的假 DOM */
class El {
  constructor(dataset = {}, more = {}) { this.dataset = dataset; this.on = {}; this.attrs = {}; this.cls = new Set(); this.hidden = false; this.classList = { toggle: (c, v) => (v ? this.cls.add(c) : this.cls.delete(c)) }; Object.assign(this, more); }
  addEventListener(t, f) { this.on[t] = f; }
  setAttribute(k, v) { this.attrs[k] = v; }
  getBoundingClientRect() { return this.rect || { left: 480, width: 40 }; }
  querySelector() { return this; }
}
test('篩選：選單、地區按鈕、點圖三種都讓線和表格一起變；再點一次取消；自己打開的表格才收起', async () => {
  globalThis.document = { querySelectorAll: () => [] }; globalThis.addEventListener = () => {};
  const { mixed } = await import('../../src/scripts/apec-flow.js');
  const line = [new El({ k: 'V|J|@東南亞|@東北亞', ends: 'V|J' }), new El({ k: 'V|A|@東南亞|@非洲', ends: 'V|A' })];
  const item = [['V', '@東南亞'], ['J', '@東北亞'], ['A', '@非洲'], ['M', '@非洲']].map(([n, g]) => new El({ n, g }));
  const row = [new El({ row: '2', k: line[0].dataset.k }), new El({ row: '1', k: line[1].dataset.k })];
  const chip = ['', '@非洲'].map((region) => new El({ region }));
  const label = { V: '越南：派出 3 份', J: '日本：接收 2 份', A: '安哥拉', M: '其他' };
  const select = Object.defineProperty(new El({}, { value: '' }), 'selectedOptions', { get() { return [{ dataset: { label: label[this.value] } }]; } });
  const say = new El(), fold = new El({}, { open: false }), box = new El({}, { rect: { left: 10, width: 300 }, scrollLeft: 0 });
  const root = new El({ all: '全部：3 份' }, { querySelectorAll: (q) => ({ '.line': line, '.item': item, '[data-row]': row, '[data-region]': chip })[q], querySelector: (q) => ({ select, '.mixed-n': say, details: fold, '.mixed-box': box })[q] });
  mixed(root);
  const state = () => [line.map((l) => l.cls.has('on')), item.filter((n) => n.cls.has('on')).map((n) => n.dataset.n).join(''), row.map((r) => r.hidden), say.textContent, fold.open];
  select.value = 'J'; select.on.change();
  assert.deepEqual(state(), [[true, false], 'VJ', [false, true], '日本：接收 2 份', true]);
  assert.equal(box.scrollLeft, 340);
  chip[1].on.click();
  assert.deepEqual(state(), [[false, true], 'VAM', [true, false], '非洲：派出或接收共 1 份、1 組', true]);
  assert.deepEqual([select.value, ...chip.map((c) => c.attrs['aria-pressed'])], ['', 'false', 'true']);
  item[0].on.click();
  assert.deepEqual([select.value, state()[1], row.some((r) => r.hidden)], ['V', 'VJA', false]);
  item[0].on.click();
  assert.deepEqual(state(), [[false, false], '', [false, false], '全部：3 份', false]);
  assert.deepEqual([root.cls.has('picked'), chip[0].attrs['aria-pressed']], [false, 'true']);
  fold.open = true;
  item[1].on.keydown({ key: 'Enter', preventDefault() {} }); item[1].on.keydown({ key: ' ', preventDefault() {} });
  assert.equal(fold.open, true);
});
