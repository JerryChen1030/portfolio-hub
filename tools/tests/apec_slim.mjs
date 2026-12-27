// 給 test_apec_slim.py 用：用最小的假 DOM 實際跑 /apec/bilateral/ 的頁面程式與議題與論壇圖，把畫面上有什麼印成 JSON。
// 往來矩陣和國與國關係圖換成空殼（另有自己的測試）。不用任何套件，不需要先安裝或建置。
import { readFileSync } from 'node:fs';
import { register } from 'node:module';

const hooks = `
import { readFile } from 'node:fs/promises';
const STUB = { charts: 'export const relation=()=>{};', matrix: 'export const tieMatrix=()=>{};' };
export async function resolve(spec, ctx, next) {
  if (ctx.parentURL && ctx.parentURL.includes('apec-bilateral.js')) {
    if (spec.endsWith('/apec-charts.js')) return { url: 'stub:charts', shortCircuit: true };
    if (spec.endsWith('/apec-matrix.js')) return { url: 'stub:matrix', shortCircuit: true };
  }
  return next(spec, ctx);
}
export async function load(url, ctx, next) {
  if (url.startsWith('stub:')) return { format: 'module', source: STUB[url.slice(5)], shortCircuit: true };
  if (!url.endsWith('.json')) return next(url, ctx);
  const text = await readFile(new URL(url), 'utf8');
  const named = Object.keys(JSON.parse(text)).map((k) => 'export const ' + k + '=d[' + JSON.stringify(k) + '];').join('');
  return { format: 'module', source: 'const d=' + text + ';export default d;' + named, shortCircuit: true };
}`;
register('data:text/javascript,' + encodeURIComponent(hooks));

const json = (f) => JSON.parse(readFileSync(new URL(`../../src/data/${f}`, import.meta.url), 'utf8'));
const cases = json('apec-cases.json');

class El {
  constructor(tag = 'div') { this.tag = tag; this.children = []; this.attrs = {}; this.style = {}; this.own = ''; this.value = ''; this.dataset = {}; this.hidden = false; this.clientWidth = 0; this.parent = null; this.classList = { add() {}, toggle() {} }; }
  adopt(k) { k.forEach((c) => { if (c instanceof El) c.parent = this; }); return k; }
  append(...k) { this.children.push(...this.adopt(k)); }
  prepend(...k) { this.children.unshift(...this.adopt(k)); }
  replaceChildren(...k) { this.own = ''; this.children = this.adopt(k); }
  remove() { const p = this.parent; if (p) p.children.splice(p.children.indexOf(this), 1); this.parent = null; }
  setAttribute(k, v) { this.attrs[k] = String(v); }
  addEventListener() {}
  focus() {}
  closest() { return null; }
  get firstChild() { return this.children[0]; }
  set textContent(v) { this.own = String(v); this.children = []; }
  get textContent() { return this.own + this.children.map((c) => (typeof c === 'string' ? c : c.textContent)).join(''); }
  *walk() { yield this; for (const c of this.children) if (c instanceof El) yield* c.walk(); }
  querySelectorAll(s) { return [...this.walk()].filter((n) => n !== this && n.tag === s); }
}
const ids = new Map();
const $ = (i) => { if (!ids.has(i)) ids.set(i, new El()); return ids.get(i); };
const all = (n, f) => [...n.walk()].filter(f);
const buttons = (i) => all($(i), (n) => n.tag === 'button');
globalThis.document = {
  getElementById: $, createElement: (t) => new El(t), createElementNS: (_, t) => new El(t), body: new El('body'), activeElement: null,
  querySelectorAll: (s) => (s === '#mou-seg button' ? buttons('mou-seg') : []),
};
globalThis.history = { replaceState() {} };
globalThis.matchMedia = () => ({ matches: true });
globalThis.addEventListener = () => {};
globalThis.requestAnimationFrame = () => 0;
globalThis.cancelAnimationFrame = () => {};
globalThis.innerWidth = 1280;
// 時間段控制項（TimeRange.astro 印出來的欄位），讓頁面程式跑真正的 time-range.js。預設全部、新到舊
const bar = () => {
  const kids = Object.fromEntries(['[name=from]', '[name=to]', '[name=sort]', '.tr-line', '.tr-clear'].map((k) => [k, new El()])), n = new El();
  kids['[name=sort]'].options = ['new', 'old'].map((value) => ({ value }));
  n.dataset = { anchor: '2026-12-31' };
  n.querySelector = (k) => kids[k];
  n.querySelectorAll = () => [];
  return n;
};
let timeBar = bar();
globalThis.document.querySelector = (s) => (s === '[data-tr]' ? timeBar : new El('button'));
const resized = [];
globalThis.ResizeObserver = class { constructor(f) { this.f = f; } observe() { resized.push(this.f); } };
const out = {};

/* 雙邊頁：沒選經濟體，和每一個經濟體各跑一次 */
const links = (n) => all(n, (x) => x.tag === 'a' && x.href).map((x) => x.href);
function events() {
  const groups = all($('evsec'), (n) => n.className === 'evs')[0]?.children || [];
  return groups.map((g) => {
    const items = all(g, (n) => n.tag === 'li'), more = all(g, (n) => n.tag === 'button' && n.className === 'more-btn')[0];
    const before = { total: items.length, shown: items.filter((n) => !n.hidden).length, more: more?.textContent || '', urls: items.map((li) => links(li)[0]), dates: items.map((li) => li.children[0].textContent) };
    if (more) { more.scrollIntoView = () => {}; more.onclick(); }
    return { ...before, after: items.filter((n) => !n.hidden).length, full: all(g, (n) => n.className === 'full').flatMap(links) };
  });
}
const cards = () => all($('mou-list'), (n) => n.tag === 'li' && n.className === 'mou');
const stateOf = (li) => all(li, (n) => String(n.className).split(' ')[0] === 'st')[0].textContent;
const chips = () => buttons('mou-st').map((b) => ({ text: b.textContent, on: b.attrs['aria-pressed'] }));
function memos() {
  const list = cards(), more = all($('mou-list'), (n) => n.tag === 'button' && n.className === 'more-btn')[0];
  const before = { head: $('mou-c').textContent, chips: chips(), states: list.map(stateOf), shown: list.filter((n) => !n.hidden).length, modes: buttons('mou-seg').filter((b) => !b.hidden).map((b) => b.textContent) };
  if (more) more.onclick();
  return { ...before, after: list.filter((n) => !n.hidden).length, urls: list.map(links) };
}
let run = 0;
async function page(search) {
  ids.clear();
  timeBar = bar();
  globalThis.location = { search, pathname: '/apec/bilateral/', hash: '' };
  $('eco').dataset.names = JSON.stringify([cases.e, cases.en]);
  await import(new URL(`../../src/scripts/apec-bilateral.js?run=${++run}`, import.meta.url));
}
await page('');
const every = () => buttons('mou-seg').find((b) => b.textContent === '全部').onclick();
every();
out.all = { events: events(), memos: memos() };
// 全部層級：會談與協議連副部長級與司局級一起列
const level = all($('evsec'), (n) => n.tag === 'button' && n.textContent.startsWith('全部層級'))[0];
level.onclick();
out.levels = events();
// 三組現況：一次只留一組，再全部取消
const toggle = (k) => buttons('mou-st')[k].onclick();
out.only = [0, 1, 2].map((keep) => {
  [0, 1, 2].filter((k) => k !== keep).forEach(toggle);
  const r = memos();
  [0, 1, 2].filter((k) => k !== keep).forEach(toggle);
  return { head: r.head, chips: r.chips, states: r.states, urls: r.urls };
});
[0, 1, 2].forEach(toggle);
out.none = { head: $('mou-c').textContent, cards: cards().length, text: $('mou-list').textContent };
out.eco = [];
for (let e = 0; e < cases.e.length; e++) {
  await page(`?e=${e}`);
  out.eco.push({ events: events(), memos: memos() });
}

/* 可左右滑動：只在內容比外框寬時出現 */
const { scrollHint } = await import('../../src/scripts/scroll-hint.js');
let hint;
const box = Object.assign(new El(), { scrollWidth: 300, clientWidth: 300, before(n) { hint = n; } });
box.append(new El('table'));
resized.length = 0;
scrollHint(box);
const seen = () => ({ hidden: hint.hidden, text: hint.textContent });
out.hint = [seen()];
for (const [scroll, client] of [[640, 300], [300, 300], [301, 300]]) {
  Object.assign(box, { scrollWidth: scroll, clientWidth: client });
  resized.forEach((f) => f());
  out.hint.push(seen());
}

/* 議題與論壇圖：展開後讀每個節點的說明 */
const { flow, shape } = await import('../../src/scripts/apec-charts.js');
ids.clear();
$('flow-box').clientWidth = 900;
flow({ eco: cases.e, forums: cases.f, issues: Array.from({ length: 10 }, (_, i) => `議題${i + 1}`), cases: shape.cases(cases.c) });
const nodes = all($('flow-box'), (n) => n.attrs.class === 'fn');
out.nodes = nodes.map((n) => {
  n.onclick();
  const r = { tip: n.attrs['data-tip'], side: all($('flow-side'), (x) => x.tag === 'h3')[0].textContent, sum: all($('flow-side'), (x) => x.tag === 'em').reduce((t, x) => t + Number(x.textContent), 0) };
  n.onclick();
  return r;
});

process.stdout.write(JSON.stringify(out));
