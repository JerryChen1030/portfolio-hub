// 清單時間段與排序的純函式（src/lib/daterange.js）。跑法：node --test tools/tests/daterange.test.mjs
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { span, cleanDay, effective, overlaps, cuts, preset, sortItems, starCount, readState, writeState, rangeText, wholeYears, yearText } from '../../src/lib/daterange.js';

test('三種日期精度各自涵蓋的天數', () => {
  assert.deepEqual(span('2026-03-05'), ['2026-03-05', '2026-03-05']);
  assert.deepEqual(span('2026-02'), ['2026-02-01', '2026-02-28']);
  assert.deepEqual(span('2024-02'), ['2024-02-01', '2024-02-29']);
  assert.deepEqual(span('2026'), ['2026-01-01', '2026-12-31']);
  assert.deepEqual(span('2026/9'), ['2026-09-01', '2026-09-30']);
  assert.deepEqual(span('2026-9-16..2026-9-20'), ['2026-09-16', '2026-09-20']);
  for (const bad of ['', undefined, '日期未公布', '2026-13', '2026-02-30', '26-01-01']) assert.equal(span(bad), null, String(bad));
});

test('有重疊就算符合', () => {
  const r = { from: '2026-03-10', to: '2026-03-20' };
  assert.ok(overlaps('2026-03-10', r));
  assert.ok(overlaps('2026-03-20', r));
  assert.ok(!overlaps('2026-03-09', r));
  assert.ok(!overlaps('2026-03-21', r));
  assert.ok(overlaps('2026-03', r));
  assert.ok(!overlaps('2026-02', r));
  assert.ok(overlaps('2026', r));
  assert.ok(!overlaps('2025', r));
  assert.ok(overlaps('2026-03-19..2026-03-25', r));
});

test('跨年', () => {
  const r = { from: '2025-12-20', to: '2026-01-05' };
  for (const d of ['2025-12-31', '2026-01-01', '2025-12', '2026-01', '2025', '2026']) assert.ok(overlaps(d, r), d);
  for (const d of ['2025-12-19', '2026-01-06', '2025-11', '2026-02', '2024', '2027']) assert.ok(!overlaps(d, r), d);
});

test('只填一邊、兩邊都沒填', () => {
  assert.ok(overlaps('2026-05-01', { from: '2026-05-01', to: '' }));
  assert.ok(overlaps('2030', { from: '2026-05-01', to: '' }));
  assert.ok(!overlaps('2026-04-30', { from: '2026-05-01', to: '' }));
  assert.ok(overlaps('1999', { from: '', to: '2026-05-01' }));
  assert.ok(!overlaps('2026-05-02', { from: '', to: '2026-05-01' }));
  assert.ok(overlaps('日期未公布', { from: '', to: '' }));
  assert.ok(!overlaps('日期未公布', { from: '2026-01-01', to: '' }));
});

test('起訖顛倒就對調，不合法的值忽略', () => {
  assert.deepEqual(effective({ from: '2026-05-10', to: '2026-05-01' }), { from: '2026-05-01', to: '2026-05-10', swapped: true });
  assert.deepEqual(effective({ from: '2026-05-01', to: '2026-05-01' }), { from: '2026-05-01', to: '2026-05-01', swapped: false });
  assert.deepEqual(effective({ from: 'abc', to: '2026-02-30' }), { from: '', to: '', swapped: false });
  // 年份打到一半（0002、0202）不當成起日。
  assert.equal(cleanDay('0202-01-01'), '');
  assert.equal(cleanDay('2026-1-1'), '');
  assert.equal(cleanDay('2026-12-27'), '2026-12-27');
});

test('切到只知年月的條目才需要說明', () => {
  const r = { from: '2026-03-15', to: '2026-04-30' };
  assert.ok(cuts('2026-03', r));
  assert.ok(cuts('2026', r));
  assert.ok(!cuts('2026-04', r), '整個月都在範圍內');
  assert.ok(!cuts('2026-01', r), '沒有重疊');
  assert.ok(!cuts('2026-03-20', r), '有完整日期');
  assert.ok(!cuts('2026-09-16..2026-09-20', r));
});

test('快選以資料最新一天往回算', () => {
  assert.deepEqual(preset('7', '2026-12-27'), { from: '2026-12-21', to: '2026-12-27' });
  assert.deepEqual(preset('30', '2026-12-27'), { from: '2026-11-28', to: '2026-12-27' });
  assert.deepEqual(preset('90', '2026-01-15'), { from: '2025-10-18', to: '2026-01-15' });
  assert.deepEqual(preset('year', '2026-12-27'), { from: '2026-01-01', to: '2026-12-27' });
});

test('排序：新到舊、舊到新，同日期維持原次序', () => {
  const list = ['2026-01-02:a', '2026:b', '2026-01-02:c', '2025-12-31:d', '2026-01:e'].map((s) => { const [date, id] = s.split(':'); return { date, id }; });
  const ids = (sort) => sortItems(list, sort).map((x) => x.id).join('');
  assert.equal(ids('new'), 'aceb' + 'd');
  assert.equal(ids('old'), 'dbeac');
  assert.equal(list.map((x) => x.id).join(''), 'abcde', '不改原陣列');
  // 沒補零的月份（2026/9 與 2026/11）也要排對。
  assert.deepEqual(sortItems(['2026/9', '2026/11'], 'new', (d) => d), ['2026/11', '2026/9']);
});

test('星數排序', () => {
  assert.equal(starCount('★14,564｜Python｜MIT'), 14564);
  assert.equal(starCount('Python'), 0);
  assert.equal(starCount(undefined), 0);
  const list = [{ id: 'a', stars: 5 }, { id: 'b', stars: 100 }, { id: 'c' }, { id: 'd', stars: 5 }];
  assert.equal(sortItems(list, 'stars').map((x) => x.id).join(''), 'badc');
});

test('網址參數：讀寫與忽略不合法值', () => {
  assert.deepEqual(readState(new URLSearchParams('from=2026-01-01&to=nope&sort=stars')), { from: '2026-01-01', to: '', sort: 'new' });
  assert.deepEqual(readState(new URLSearchParams('sort=stars'), ['new', 'old', 'stars']), { from: '', to: '', sort: 'stars' });
  const p = new URLSearchParams('e=3&from=2020-01-01&sort=old');
  assert.equal(writeState(p, { from: '', to: '2026-12-27', sort: 'new' }).toString(), 'e=3&to=2026-12-27');
  // 起年比訖年晚：對調之後仍是整年，不會切到頭尾兩年
  const years = wholeYears(effective({ from: '2012-01-01', to: '1990-12-31' }));
  assert.deepEqual(years, { from: '1990-01-01', to: '2012-12-31', swapped: true });
  assert.equal(cuts('1990', years, '2026-12-26'), false);
  // 預設不是「最新在前」的清單：選了最新在前要留在網址裡，重新整理才不會跑掉
  assert.equal(writeState(new URLSearchParams(), { from: '', to: '', sort: 'new' }, 'code').toString(), 'sort=new');
  assert.equal(writeState(new URLSearchParams('sort=new'), { from: '', to: '', sort: 'code' }, 'code').toString(), '');
});

test('畫面上的起訖日文字', () => {
  assert.equal(rangeText({ from: '2026-01-01', to: '2026-12-27' }), '2026/01/01 到 2026/12/27');
  assert.equal(rangeText({ from: '2026-01-01', to: '' }), '2026/01/01 以後');
  assert.equal(rangeText({ from: '', to: '2026-12-27' }), '2026/12/27 以前');
  assert.equal(rangeText({ from: '', to: '' }), '');
});

test('訖日不早於資料最新一天時，只知年月的條目只看起日', () => {
  const r = { from: '2026-11-26', to: '2026-12-25' };
  assert.ok(!cuts('2026-12', r, '2026-12-25'), '整個十二月都不早於起日');
  assert.ok(cuts('2026-11', r, '2026-12-25'));
  assert.ok(cuts('2026', r, '2026-12-25'));
  // 訖日在資料最新一天之前：可能比訖日晚，仍不能確定。
  assert.ok(cuts('2026-06', { from: '2026-06-15', to: '2026-06-15' }, '2026-12-25'));
  assert.ok(cuts('2026-06', { from: '', to: '2026-06-15' }, '2026-12-25'));
});

test('只標年份的清單：快選與起訖日用整年', () => {
  assert.deepEqual(preset('1y', '2026-12-26'), { from: '2026-01-01', to: '2026-12-31' });
  assert.deepEqual(preset('5y', '2026-12-26'), { from: '2022-01-01', to: '2026-12-31' });
  assert.deepEqual(preset('10y', '2026-12-26'), { from: '2017-01-01', to: '2026-12-31' });
  assert.deepEqual(wholeYears({ from: '2026-12-20', to: '', sort: 'new' }), { from: '2026-01-01', to: '', sort: 'new' });
  assert.deepEqual(wholeYears({ from: '', to: '2024-03-05' }), { from: '', to: '2024-12-31' });
  assert.equal(yearText({ from: '2022-01-01', to: '2026-12-31' }), '2022～2026 年');
  assert.equal(yearText({ from: '2026-01-01', to: '2026-12-31' }), '2026 年');
  assert.equal(yearText({ from: '2022-01-01', to: '' }), '2022 年以後');
  assert.equal(yearText({ from: '', to: '2022-12-31' }), '2022 年以前');
  assert.equal(yearText({ from: '', to: '' }), '');
});
