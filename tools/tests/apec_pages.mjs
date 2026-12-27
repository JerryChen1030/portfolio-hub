// 給 test_apec_counts.py 用：用最小的假 DOM 實際跑 /apec/economies/ 和 /apec/projects/ 的頁面程式，
// 把畫面上的文字印成 JSON。圖（apec-charts.js）換成空殼，只記下傳給它的資料。不用任何套件。
import { register } from 'node:module';

const hooks = `
import { readFile } from 'node:fs/promises';
const STUB = 'export const shape={cosponsor:(x)=>x,cases:(x)=>x,events:(x)=>x,pacts:(x)=>x};export const economy=(o)=>{globalThis.chartData=o.cosponsor;return()=>{}};export const flow=()=>{};';
export async function resolve(spec, ctx, next) { return spec.endsWith('/apec-charts.js') ? { url: 'stub:charts', shortCircuit: true } : next(spec, ctx); }
export async function load(url, ctx, next) {
  if (url === 'stub:charts') return { format: 'module', source: STUB, shortCircuit: true };
  if (!url.endsWith('.json')) return next(url, ctx);
  const text = await readFile(new URL(url), 'utf8');
  const named = Object.keys(JSON.parse(text)).map((k) => 'export const ' + k + '=d[' + JSON.stringify(k) + '];').join('');
  return { format: 'module', source: 'const d=' + text + ';export default d;' + named, shortCircuit: true };
}`;
register('data:text/javascript,' + encodeURIComponent(hooks));

class El {
  constructor() { this.children = []; this.own = ''; this.value = ''; this.options = []; this.style = {}; this.dataset = {}; this.hidden = false; this.classList = { add() {}, toggle() {} }; }
  append(...k) { this.children.push(...k); }
  replaceChildren(...k) { this.own = ''; this.children = k; }
  setAttribute() {}
  addEventListener() {}
  focus() {}
  get firstChild() { return this.children[0]; }
  get textContent() { return this.own + this.children.map((c) => (typeof c === 'string' ? c : c.textContent)).join(''); }
  set textContent(v) { this.own = String(v); this.children = []; }
}
let ids;
const $ = (i) => { if (!ids.has(i)) ids.set(i, new El()); return ids.get(i); };
// 時間段控制項（TimeRange.astro 印出來的欄位），讓頁面程式跑真正的 time-range.js。
let bar;
const timeBar = (defFrom) => {
  const kids = Object.fromEntries(['[name=from]', '[name=to]', '[name=sort]', '.tr-line', '.tr-clear'].map((k) => [k, new El()])), n = new El();
  const years = [{ value: '' }, ...Array.from({ length: 21 }, (_, i) => ({ value: String(2026 - i) }))];
  kids['[name=from]'].options = kids['[name=to]'].options = years;
  kids['[name=sort]'].options = ['new', 'old'].map((value) => ({ value })); kids['[name=sort]'].selectedOptions = [new El()];
  n.dataset = { anchor: '2026-12-31', defFrom, allFrom: '2006-01-01', yearly: '' };
  n.querySelector = (k) => kids[k]; n.querySelectorAll = () => [];
  return n;
};
globalThis.document = { getElementById: $, createElement: () => new El(), querySelectorAll: () => [], querySelector: (k) => (k === '[data-tr]' ? bar : null), activeElement: null };
globalThis.history = { replaceState() {} };

let run = 0;
async function page(script, search) {
  ids = new Map();
  globalThis.location = { search, pathname: '/', hash: '' };
  bar = timeBar(script === 'apec-cases.js' ? '2022-01-01' : '');
  await import(new URL(`../../src/scripts/${script}?run=${++run}`, import.meta.url));
}

const out = { economies: {}, projects: {} };
for (const y of [2022, 2017, 2006]) {
  await page('apec-economies.js', `?y=${y}`);
  const all = { panel: $('panel').textContent, matrix: $('mx').children[1].children.map((r) => ({ head: r.children[0].textContent, titles: r.children.slice(1).map((c) => c.title || '') })), eco: [] };
  for (let e = 0; e < 21; e++) {
    await page('apec-economies.js', `?e=${e}&y=${y}&vs=${(e + 1) % 21}`);
    all.eco.push({ tile: $('grid').children[e].title, big: $('grid').children[e].textContent, panel: $('panel').textContent });
  }
  out.economies[y] = all;
  out.projects[y] = [];
  for (let e = 0; e < 21; e++) {
    const q = `?e=${e}&y=${y === 2006 ? 'all' : y}`, r = {};
    for (const [k, extra] of [['all', ''], ['p', '&r=p'], ['c', '&r=c'], ['ph', '&r=p&fo=h'], ['ch', '&r=c&fo=h']]) {
      await page('apec-cases.js', q + extra);
      r[k] = $('n').textContent;
      r.line = $('eco-n').textContent;
    }
    out.projects[y].push(r);
  }
}
out.chart = globalThis.chartData.length;
process.stdout.write(JSON.stringify(out));
