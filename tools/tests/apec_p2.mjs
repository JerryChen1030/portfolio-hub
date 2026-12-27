// 給 test_apec_bridges.py、test_apec_downloads.py 用：直接執行網站的橋接、CSV 與會談頁程式，把結果印成 JSON。
// 不用任何套件，不需要先安裝或建置。
import { readFileSync } from 'node:fs';
import { register } from 'node:module';
import { BRIDGES, checkBridges } from '../../src/lib/apec-bridges.js';
import { cell, toCsv, parseCsv } from '../../src/lib/csv.js';

const json = (f) => JSON.parse(readFileSync(new URL(`../../src/data/${f}`, import.meta.url), 'utf8'));
const data = { cases: json('apec-cases.json'), feed: json('feed-events.json'), mou: json('apec-mou.json'), insights: json('apec-insights.json') };

/* 漏網要讓建置失敗：拿掉一組裡的類別，或資料裡多出新類別 */
const fails = (d, groups = BRIDGES) => { try { checkBridges(d, groups); return ''; } catch (e) { return e.message; } };
const without = (key, value) => BRIDGES.map((g) => ({ ...g, [key]: g[key].filter((x) => x !== value) }));
const mutations = {
  ok: fails(data),
  issue: fails(data, without('issues', 8)),
  theme: fails({ ...data, feed: { ...data.feed, themes: [...data.feed.themes, '新主題'] } }),
  memo: fails({ ...data, mou: { ...data.mou, pacts: [...data.mou.pacts, { c: ['新類別'] }] } }),
  pledge: fails({ ...data, insights: { ...data.insights, topics: [...data.insights.topics, '新承諾'] } }),
  stale: fails(data, BRIDGES.map((g, i) => (i ? g : { ...g, themes: [...g.themes, '不存在'] }))),
};

const sample = [{ a: '=1+1', b: '+886', c: '-x', d: '@y', e: -5, f: '甲,"乙"\n丙', g: ['x', 'y'], h: '' }];
const cols = Object.keys(sample[0]);
const csv = { cells: cols.map((c) => cell(sample[0][c])), back: parseCsv(toCsv(cols, sample)).rows[0], bom: toCsv(cols, sample).charCodeAt(0) };

/* 會談頁讀網址參數：橋接連結帶的主題、層級、備忘錄類別 */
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

class El {
  constructor(tag = 'div') { this.tag = tag; this.children = []; this.attrs = {}; this.style = {}; this.own = ''; this.value = ''; this.dataset = {}; this.hidden = false; this.clientWidth = 0; this.classList = { add() {}, toggle() {} }; }
  append(...k) { this.children.push(...k); }
  prepend(...k) { this.children.unshift(...k); }
  replaceChildren(...k) { this.own = ''; this.children = k; }
  remove() {}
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
const bar = () => {
  const kids = Object.fromEntries(['[name=from]', '[name=to]', '[name=sort]', '.tr-line', '.tr-clear'].map((k) => [k, new El()])), n = new El();
  kids['[name=sort]'].options = ['new', 'old'].map((value) => ({ value }));
  n.dataset = { anchor: '2026-12-31' };
  n.querySelector = (k) => kids[k];
  n.querySelectorAll = () => [];
  return n;
};
let timeBar, saved = '';
Object.assign(globalThis, {
  document: { getElementById: $, createElement: (t) => new El(t), createElementNS: (_, t) => new El(t), body: new El('body'), activeElement: null, querySelectorAll: () => [], querySelector: (s) => (s === '[data-tr]' ? timeBar : new El('button')) },
  history: { replaceState: (a, b, url) => { saved = decodeURIComponent(url); } },
  matchMedia: () => ({ matches: true }), addEventListener() {}, requestAnimationFrame: () => 0, cancelAnimationFrame() {}, innerWidth: 1280,
  ResizeObserver: class { observe() {} },
});
let run = 0;
async function page(search) {
  ids.clear();
  timeBar = bar();
  saved = '';
  globalThis.location = { search, pathname: '/apec/bilateral/', hash: '' };
  $('eco').dataset.names = JSON.stringify([data.cases.e, data.cases.en]);
  await import(new URL(`../../src/scripts/apec-bilateral.js?run=${++run}`, import.meta.url));
}
const items = () => all($('evsec'), (n) => n.tag === 'li').length;
const title = () => all($('evsec'), (n) => n.tag === 'h2')[0].textContent;
const memos = () => all($('mou-list'), (n) => n.tag === 'li' && n.className === 'mou').length;
const params = {};
await page(`?th=${encodeURIComponent('移工')}&lv=all`);
params.theme = { items: items(), title: title(), memos: memos(), note: $('mou-cat').hidden };
await page(`?th=${encodeURIComponent('亂填')}&mc=${encodeURIComponent('亂填')}`);
params.bad = { title: title(), memos: memos(), note: $('mou-cat').hidden };
await page(`?mc=${encodeURIComponent('家事勞工')}`);
params.memo = { memos: memos(), note: $('mou-cat').textContent, hidden: $('mou-cat').hidden };
all($('mou-cat'), (n) => n.tag === 'button')[0].onclick();
params.cleared = { memos: memos(), hidden: $('mou-cat').hidden, url: saved };

process.stdout.write(JSON.stringify({ bridges: BRIDGES, mutations, csv, params }));
